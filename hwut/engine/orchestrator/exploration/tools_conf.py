"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'HWUT_ROOT/tools.conf' READ -- what a tool is, how one sees that it
         is there, how it is called (spec/63 section 4; intend/63 H-26, H-27,
         H-30, H-42).

    erlang { doc: \"\"\"Erlang/OTP.\"\"\"  probe: ["escript", "erlc"]
             call: "escript" }

    rig    { doc: \"\"\"The Linux rig, a container.\"\"\"
             given { in: "podman exec -i -w %{directory} rig-%{run}" }
             probe:    "podman"
             launch:   "$( podman run ... )"
             alive:    "$( podman exec rig-%{run} true )"
             shutdown: "$( podman rm -f rig-%{run} )"
             tools { erlang { probe: $"$( {in} which escript erlc )"
                              call:  $"{in} escript" } } }

    key       value                           meaning
    probe     a name, a list, or a "$( )"     MANDATORY: is it there?
    doc       text                            MANDATORY at the top level
    call      words, no "$( )"                how it is started
    jobs      a number >= 1                   how many cases use it at the same
                                              time; without it no bound (H-28)
    setup, launch                             a "$( )": once per run, before
    shutdown, teardown                        the first case, after the last
    alive     a "$( )"                        does it STAND, after its launch?
    tools     { <name> { probe, doc, call } } what the tool holds

'probe' AND 'alive' (intend/80 F-4, ruled 2026-12-27): 'probe' says whether
the tool CAN BE HAD and is asked before its launch; a probe of names -- the
word 'podman' -- still answers when what was launched is gone. 'alive' says
whether it STANDS and is asked after its launch, where a case that takes a
tool through it ends red. A TOOL THAT HOLDS OTHERS AND STATES 'launch' STATES
'alive'; without a 'launch' there is nothing to ask it of.

A name in a probe is a PROGRAM, found as a call of it would be found, or
'library:<x>', a shared library. A held tool holds nothing (spec D-7); one
name may stand at the top level and in a holder (D-8) -- in ONE TOOLBOX a
tool has one way of access all the same ('plan/bubble.py', intend/80 F-5).

The variables of hwut in 'call', a probe's "$( )" and the scripts are kept as
written ('CText'); they are put in where they are used.
______________________________________________________________________________
"""
import copy
import os
import re
from dataclasses import dataclass

from ....auxiliary               import command
from ....auxiliary.hwucon_facade import (CText, ListNode, ObjectNode,
                                         ScalarNode, call_f, call_line,
                                         read_text, tool_path_of)
from ....auxiliary.no_entry      import TOOLBOX_FILE_NAME, TOOLS_FILE_NAME
from .              import variables
from .fault                      import E_FaultKind, Fault, Position
from .toolbox_tree               import HERE

TOOLS_CONF_NAME   = TOOLS_FILE_NAME
TOOLBOX_CONF_NAME = TOOLBOX_FILE_NAME

#  THE SCRIPTS A TOOL MAY STATE, in the order they are taken.
SCRIPT_KEY_TUPLE = ("setup", "launch", "shutdown", "teardown")
ALIVE_KEY        = "alive"
KEY_TUPLE        = ("probe", "doc", "call", "jobs") + SCRIPT_KEY_TUPLE \
                   + (ALIVE_KEY, "tools")
HELD_KEY_TUPLE   = ("probe", "doc", "call")

#  A TOOL'S NAME stands in '%{call.<name>}' and in lists: one bare word.
_NAME_RE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_+-]*\Z")


@dataclass(frozen=True, slots=True)
class CTool:
    """One tool of 'tools.conf'."""
    name:          str
    program_tuple: tuple        = ()     # the names of its probe; empty
                                         # where the probe is a call
    probe_call:    CText | None = None   # the line inside the probe's
                                         # '$( )'; None where it names
                                         # programs
    call:          CText | None = None   # how it is started; None: it
                                         # offers no call
    doc:           str | None   = None
    script_db:     tuple        = ()     # of (script key, CText of the
                                         # line inside its '$( )')
    held_tuple:    tuple        = ()     # of CTool, what it holds
    jobs:          int | None   = None   # how many cases use it at the same
                                         # time; None: no bound
    alive:         CText | None = None   # the line inside the '$( )' that
                                         # says whether it stands, after its
                                         # launch; None: it states none
    #  OF 'toolbox.conf' ALONE ('toolbox_conf.py'):
    namespace_f:   bool         = False  # a place: a namespace with an inside
    outer_tuple:   tuple        = ()     # of str, the places around it, the
                                         # outermost first

    def script(self, key):
        """RETURN: CText, the line of the script 'key' ('launch');
        None where the tool states none."""
        return dict(self.script_db).get(key)

    def held(self, name):
        """RETURN: CTool, the tool 'name' it holds; None, where it holds
        none of that name. Of a place of 'toolbox.conf' a tool is named by its
        path; a bare name means the one that stands directly in it, as long
        as '%{call.<tool>}' is written (spec/85 3.9)."""
        inner = "%s.%s" % (self.name, name)
        return next((tool for tool in self.held_tuple
                     if tool.name in (name, inner)), None)


#  ONE 'tools.conf', READ ONCE (spec/63 D-70). A planning asks for the tools
#  of a root once per case and more; MEASURED 2026-12-27 on hwut's own tree:
#  5079 times, each a parse of 4.6 ms -- 17 of the 19 seconds of a planning.
#  What was read is remembered per file, and answered again as long as
#  NOTHING THAT DECIDES THE READING has moved: the file's text (read each
#  time: 0.01 ms), the variants selected, the tables it is read with (the
#  root's declaration is a new object where 'setup.conf' moved).
#      path -> (text, variant set, the tables, tool_db, faults, triggered)
_READ_DB = {}


def tool_db_of(root):
    """
    RETURN: [0] dict, name -> CTool, as 'HWUT_ROOT/tools.conf' of the
                project's 'root' defines them, in its order; a CToolTree,
                where 'HWUT_ROOT/toolbox.conf' stands: THE FILE RULES WHERE
                IT STANDS (intend/85 law 17); empty where neither does.
            [1] list[Fault], every fault of the file; one, where both stand.
            Both are the caller's own: what it does to them reaches nobody.

    The file is parsed where its text, the selected variants or the tables
    it is read with differ from the last time; else the remembered reading
    is answered ('_READ_DB'), and the variants whose sections applied in it
    are noted as applied again ('command.variants_idle_note' asks).

    Raises OSError and UnicodeDecodeError where the file stands and cannot
    be read.
    """
    from .toolbox_conf import read_toolbox
    tools_path, tree_path = (os.path.join(root, *name.split("/"))
                             for name in (TOOLS_CONF_NAME, TOOLBOX_CONF_NAME))
    if not os.path.isfile(tree_path):
        if not os.path.isfile(tools_path): return {}, []
        return _remembered(root, tools_path, TOOLS_CONF_NAME, read_tools)
    tool_db, fault_list = _remembered(root, tree_path, TOOLBOX_CONF_NAME,
                                      read_toolbox)
    if os.path.isfile(tools_path):
        fault_list.append(Fault(
            E_FaultKind.VOCABULARY, TOOLS_CONF_NAME, Position(1, 1),
            "stands beside '%s' => one file says what the tools are: remove "
            "'%s'" % (TOOLBOX_CONF_NAME, TOOLS_CONF_NAME)))
    return tool_db, fault_list


def _remembered(root, path, name, read):
    """RETURN: (dict, list[Fault]), as 'tool_db_of': the file 'path' of the
    project's 'root', said as 'name', which 'read' reads."""
    with open(path, encoding="utf-8") as handle: text = handle.read()
    reading = command.project_reading(root)
    known   = _READ_DB.get(os.path.abspath(path))
    if known is None or known[0] != text \
       or known[1] != reading["variant_set"] \
       or len(known[2]) != len(reading["given"]) \
       or any(a is not b for a, b in zip(known[2], reading["given"])):
        #  The sections that apply in THIS text: gathered apart, so that a
        #  remembered reading can say them again.
        applied = set()
        tool_db, fault_list = read(text, name,
                                   **dict(reading, triggered=applied))
        known = (text, set(reading["variant_set"]), tuple(reading["given"]),
                 tool_db, tuple(fault_list), frozenset(applied))
        _READ_DB[os.path.abspath(path)] = known
    reading["triggered"].update(known[5])
    return copy.copy(known[3]), list(known[4])


def call_word_db(tool_db, source_tuple, values):
    """
    RETURN: [0] dict, tool -> tuple of str, the words that start it.
            [1] dict, tool -> tuple of str, the words that ask for it, where
                its probe is a call.
            A tool of 'toolbox.conf' stands under its path, and under its bare
            name too: so '%{call.<tool>}' and the framework of a build find it
            in the place of the case. Of two of one name the one that stands
            directly in the place.

    'source_tuple' is of (tool, source): 'source' the name of the tool of
    'tool_db' that holds it, HERE where it is that of the top level. A tool
    that its source defines without a call is in neither. 'values' (CValues)
    knows root, directory and run.
    """
    call_db, probe_db = {}, {}
    direct_list = []           # names; those directly in their place last
    for name, source in source_tuple:
        holder = tool_db.get(source)
        tool   = tool_db.get(name) if source == HERE \
                 else None if holder is None else holder.held(name)
        if tool is None: continue
        for db, text in ((call_db, tool.call), (probe_db, tool.probe_call)):
            if text is not None:
                db[name] = tuple(command.filled_word_list(text.raw, values))
        outer, _dot, _bare = name.rpartition(".")
        direct_list.insert(0 if outer != ("" if source == HERE else source)
                           else len(direct_list), name)
    for name in direct_list:
        for db in (call_db, probe_db):
            if name in db: db[name.rpartition(".")[2]] = db[name]
    return call_db, probe_db


def read_tools(text, file, **reading):
    """
    RETURN: [0] dict, name -> CTool of every tool that 'text' defines and
                that reads without fault.
            [1] list[Fault], every fault, 'file' the name they carry.

    'reading' as 'command.project_reading' answers it: the variant of this
    system decides what '@OS.<SYSTEM> { }' adapts.
    """
    document, parse_fault_list = read_text(text, file, **reading)
    reader = Reader(file)
    for fault in parse_fault_list:
        reader.fault(E_FaultKind[fault.kind.name], fault.position,
                     fault.message)
    return reader.tool_db(document, KEY_TUPLE, ""), reader.fault_list


class Reader:
    """Turns the tree of a 'tools.conf' into CTool records; what does not
    read is a Fault in 'fault_list', and its tool is left out."""
    NAME_DB = variables.NAME_DB        # key -> the variables it knows

    def __init__(self, file):
        self.file       = file
        self.fault_list = []

    def fault(self, kind, position, message):
        """RETURN: None. The fault is noted."""
        self.fault_list.append(Fault(kind, self.file,
                                     Position(position.line, position.column),
                                     message))
        return None

    def tool_db(self, node, key_tuple, holder):
        """RETURN: dict, name -> CTool of each entry of 'node' that reads;
        'key_tuple' the keys a tool may state there, 'holder' the name of
        the tool that holds them, '' at the top level."""
        db = {}
        for entry in node.entry_list:
            tool = self._tool(entry, key_tuple, holder)
            if tool is not None: db[tool.name] = tool
        return db

    def _tool(self, entry, key_tuple, holder):
        """RETURN: CTool of the 'entry'; None where it has a fault."""
        said = "tool '%s'" % entry.key if not holder \
               else "tool '%s' of '%s'" % (entry.key, holder)
        if not _NAME_RE.match(entry.key):
            return self.fault(E_FaultKind.VOCABULARY, entry.key_position,
                              "%s: a tool's name is one word of letters, "
                              "digits, '_', '+', '-'" % said)
        if not isinstance(entry.node, ObjectNode):
            return self.fault(E_FaultKind.TYPE, entry.key_position,
                              "%s must be an object: %s { probe: ... }"
                              % (said, entry.key))
        before  = len(self.fault_list)
        found   = {}
        for inner in entry.node.entry_list:
            if inner.key not in key_tuple:
                self._refused_key(inner, said, key_tuple, holder)
                continue
            found[inner.key] = _KEY_READER_DB[inner.key](self, inner, said)
        self._owed(entry, said, found,
                   ("probe",) if holder else ("probe", "doc"))
        if not holder: self._alive_checked(entry, said, found)
        if len(self.fault_list) != before: return None
        return self._record(entry.key, found)

    def _owed(self, entry, said, found, key_tuple):
        """RETURN: None. A fault per key of 'key_tuple' that the 'entry',
        'found' its keys as read, does not state."""
        for key in key_tuple:
            if key not in found:
                self.fault(E_FaultKind.VOCABULARY, entry.key_position,
                           "%s states no '%s': %s" % (said, key,
                                                      _WHY_DB[key]))

    @staticmethod
    def _record(name, found, **more):
        """RETURN: CTool 'name' out of its keys as read, 'found'; 'more' its
        fields that no key states."""
        program_tuple, probe_call = found.get("probe", ((), None))
        return CTool(name          = name,
                     program_tuple = program_tuple,
                     probe_call    = probe_call,
                     call          = found.get("call"),
                     doc           = found.get("doc"),
                     script_db     = tuple((key, found[key])
                                           for key in SCRIPT_KEY_TUPLE
                                           if key in found),
                     held_tuple    = found.get("tools", ()),
                     jobs          = found.get("jobs"),
                     alive         = found.get(ALIVE_KEY), **more)

    def _alive_checked(self, entry, said, found):
        """RETURN: None. A fault where the tool of 'entry', 'found' its keys
        as read, holds tools and states 'launch' and no 'alive'; and where it
        states 'alive' and no 'launch'."""
        if "launch" in found and found.get("tools") \
           and ALIVE_KEY not in found:
            self.fault(E_FaultKind.VOCABULARY, entry.key_position,
                       "%s holds tools and states 'launch' and no 'alive': "
                       "how does one see that it stands, after its launch? "
                       "=> alive: \"$( ... )\"" % said)
        if ALIVE_KEY in found and "launch" not in found:
            self.fault(E_FaultKind.VOCABULARY, entry.key_position,
                       "%s states 'alive' and no 'launch': nothing of it is "
                       "launched that could stand" % said)

    def _refused_key(self, inner, said, key_tuple, holder):
        """RETURN: None. The fault of a key no tool states there."""
        if inner.key == "at_once":
            text = "%s: 'at_once' is 'jobs' now => jobs: %s" \
                   % (said, getattr(inner.node, "value", 1))
        elif holder and inner.key in KEY_TUPLE:
            text = "%s: '%s' belongs to the tool that holds it: a held " \
                   "tool states %s" % (said, inner.key, ", ".join(key_tuple))
        else:
            text = "%s: unknown key '%s' -- %s" % (said, inner.key,
                                                   ", ".join(key_tuple))
        self.fault(E_FaultKind.VOCABULARY, inner.key_position, text)

    def _text(self, entry, said):
        """RETURN: str, the value of 'entry'; None, a fault, where it is no
        text or an empty one."""
        value = entry.node.value if isinstance(entry.node, ScalarNode) \
                else None
        if isinstance(value, str) and value.strip(): return value
        return self.fault(E_FaultKind.TYPE, entry.key_position,
                          "%s: '%s' must be a text, not empty"
                          % (said, entry.key))

    def _line(self, entry, said):
        """RETURN: CText, the line inside the one '$( )' of 'entry';
        None, a fault, where its value is no such call."""
        return self._line_at(entry.node, entry, said)

    def _line_at(self, node, entry, said):
        """RETURN: CText, the line inside the one '$( )' that is the value of
        'node', which stands under 'entry'; None, a fault, else."""
        text = getattr(node, "value", None)
        if not isinstance(text, str) or not text.strip():
            return self.fault(E_FaultKind.TYPE, entry.key_position,
                              "%s: '%s' must be a text, not empty"
                              % (said, entry.key))
        try:
            line = call_line(text, chain_f=False)
        except command.CommandRefused as refusal:
            return self.fault(E_FaultKind.TYPE, entry.key_position,
                              "%s: '%s': %s" % (said, entry.key, refusal))
        if line is not None and tool_path_of(line) is not None:
            return self.fault(E_FaultKind.TYPE, entry.key_position,
                              "%s: '%s' is no place for a tool call: it says "
                              "how the tool, or the host, is reached => "
                              "\"$( ... )\"" % (said, entry.key))
        if line is not None: return self._checked(entry, said, line)
        return self.fault(E_FaultKind.TYPE, entry.key_position,
                          "%s: '%s' is a call -- write \"$( %s )\""
                          % (said, entry.key, text.strip()))

    def _checked(self, entry, said, line):
        """RETURN: CText, the command line 'line' of 'entry'; None, a fault,
        where it holds shell syntax or a variable that does not hold there."""
        text = CText(line)
        try:
            command.word_list(line)
            refusal = variables.unknown_text(entry.key, text, self.NAME_DB)
        except command.CommandRefused as error:
            refusal = "'%s': %s" % (entry.key, " ".join(str(error).split()))
        if refusal is None: return text
        return self.fault(E_FaultKind.TYPE, entry.key_position,
                          "%s: %s" % (said, refusal))

    def _call(self, entry, said):
        """RETURN: CText, the words that start the tool; None, a fault,
        where they are none or stand in '$( )'."""
        text = self._text(entry, said)
        if text is None: return None
        if not call_f(text): return self._checked(entry, said, text.strip())
        return self.fault(E_FaultKind.TYPE, entry.key_position,
                          "%s: 'call' is the words before the arguments, "
                          "without '$( )': whoever calls writes that"
                          % said)

    def _probe(self, entry, said):
        """RETURN: (tuple of str, None), the programs named;
                   ((), CText), the line of a probe that is a call;
                   ((), None), a fault."""
        node = entry.node
        if isinstance(node, ScalarNode) and isinstance(node.value, str) \
           and call_f(node.value):
            return (), self._line(entry, said)
        item_list = node.item_list if isinstance(node, ListNode) else [node]
        name_list = [getattr(item, "value", None) for item in item_list]
        if name_list and all(isinstance(name, str)
                             and name and not re.search(r"[\s,]", name)
                             and not call_f(name) for name in name_list):
            return tuple(name_list), None
        self.fault(E_FaultKind.TYPE, entry.key_position,
                   "%s: 'probe' is a program's name, a list of names, or "
                   "one \"$( )\"" % said)
        return (), None

    def _jobs(self, entry, said):
        """RETURN: int, how many cases may use the tool at the same time;
        None, a fault, where the value is no number >= 1."""
        value = getattr(entry.node, "value", None)
        if isinstance(value, int) and not isinstance(value, bool) \
           and value >= 1: return value
        return self.fault(E_FaultKind.TYPE, entry.key_position,
                          "%s: 'jobs' is a number >= 1" % said)

    def _tools(self, entry, said):
        """RETURN: tuple of CTool, what the tool holds."""
        if isinstance(entry.node, ObjectNode):
            return tuple(self.tool_db(entry.node, HELD_KEY_TUPLE,
                                      said.split("'")[1]).values())
        self.fault(E_FaultKind.TYPE, entry.key_position,
                   "%s: 'tools' must be an object: "
                   "tools { <name> { probe, call } }" % said)
        return ()


_KEY_READER_DB = dict({key: Reader._line
                       for key in SCRIPT_KEY_TUPLE + (ALIVE_KEY,)},
                      probe=Reader._probe, doc=Reader._text,
                      call=Reader._call, jobs=Reader._jobs,
                      tools=Reader._tools)
_WHY_DB = {
    "probe": "how does one see that it is there?",
    "doc":   "what is it?",
}
