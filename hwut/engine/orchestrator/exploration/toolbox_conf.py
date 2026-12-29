"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'HWUT_ROOT/toolbox.conf' READ -- the one tree of tools and namespaces
         (intend/85 laws 17 to 22, 29; spec/85 sections 2 and 3).

    toolbox {
        make { doc: "GNU make of this machine."  probe: "make"  call: "make" }
        dev  {
            doc:      "The compilers, in a container."
            given     { in: $"podman exec -i -w %{{directory}} dev-%{{run}}" }
            probe:    "podman"
            launch, alive, shutdown, ...
            toolbox {
                gcc     { probe: $"$( {in} which gcc )"  call: $"{in} gcc" }
                execute { probe: $"$( {in} true )"       call: $"{in}" }
            }
        }
    }

    A NAMESPACE has a 'toolbox' of its own; every other entry is a TOOL.

    entry       keys
    tool        probe, doc, call; at this machine also jobs and the scripts
    namespace   toolbox, doc, probe, jobs, the scripts, alive

    A PATH is the names from the outer toolbox down, with dots: 'make',
    'dev.gcc'. The inner word 'toolbox' is not in it.

    THE PLACE OF A TOOL is the innermost namespace around it that has a LIFE
    -- a script -- or a START WORD, the tool 'execute': who says "start this
    inside me" has an inside. A namespace with neither is a GROUPING, a name
    and a scope for its variables; its tools are where it is.

    A TOOL NAMES ITS ARGUMENTS IN ITS CALL: a '%{name}' that is no word of
    hwut is one ('variables.argument_name_tuple').

WHAT IS HANDED ON has the form of 'tools.conf' (CToolTree): the tools of this
machine under their paths, and each place under its path, its tools held by it
-- under THEIR paths. So who reads the one reads the other.
______________________________________________________________________________
"""
from ....auxiliary.hwucon_facade import ObjectNode, read_text
from .              import variables
from .fault         import E_FaultKind, Position
from .tools_conf    import (ALIVE_KEY, HERE, SCRIPT_KEY_TUPLE,
                            _KEY_READER_DB, _NAME_RE, Reader)

OUTER_WORD = "toolbox"
#  THE START WORD of a namespace: its call starts, inside it, the program that
#  follows (intend/85 o-1, ruled 2026-12-29).
START_WORD = "execute"

_TOOL_KEY_TUPLE      = ("probe", "doc", "call")
_HERE_KEY_TUPLE      = _TOOL_KEY_TUPLE + ("jobs",) + SCRIPT_KEY_TUPLE \
                       + (ALIVE_KEY,)
_NAMESPACE_KEY_TUPLE = (OUTER_WORD, "doc", "probe", "jobs") \
                       + SCRIPT_KEY_TUPLE + (ALIVE_KEY,)


class CToolTree(dict):
    """The tools of a 'toolbox.conf', key -> CTool: a tool of this machine
    under its path, a place under its path. 'namespace_db' is path of a
    namespace -> tuple of str, the paths of what stands directly in it; ''
    is the outer toolbox."""

    def __init__(self, *argument):
        dict.__init__(self, *argument)
        self.namespace_db = {"": ()}

    def place(self, path):
        """RETURN: str, the place of the tool 'path': the path of a
        namespace, HERE for this machine; None, where no tool has the path."""
        if path in self: return None if self[path].namespace_f else HERE
        return next((name for name, tool in self.items()
                     if tool.namespace_f
                     and any(held.name == path for held in tool.held_tuple)),
                    None)

    def tool(self, path):
        """RETURN: CTool, the tool 'path'; None, where there is none."""
        place = self.place(path)
        return None if place is None else self[path] if place == HERE \
               else self[place].held(path)

    def path_tuple(self):
        """RETURN: tuple of str, the path of every tool: those of this
        machine, then those of each place."""
        return tuple(path for path, tool in self.items()
                     if not tool.namespace_f) \
               + tuple(held.name for tool in self.values()
                       if tool.namespace_f for held in tool.held_tuple)

    def box_tuple(self):
        """RETURN: tuple of (str, tuple of str), what 'toolboxes { }' of
        'setup.conf' says for a 'tools.conf': 'local' and the tools of this
        machine, then each place."""
        return ((HERE, tuple(path for path, tool in self.items()
                             if not tool.namespace_f)),) \
               + tuple((path, (path,)) for path, tool in self.items()
                       if tool.namespace_f)

    def fault_text(self, path):
        """RETURN: str, why 'path' names no tool, and what stands there;
        None, where it names one. NOTHING IS TAKEN FOR IT (law 6): a tool of
        its name elsewhere is said."""
        if self.place(path) is not None: return None
        if path in self.namespace_db:
            return "'%s' is a namespace => one of: %s" \
                   % (path, self._names(path))
        outer, _dot, name = path.rpartition(".")
        while outer not in self.namespace_db:
            #  THE FIRST PART THAT IS NOT THERE is what is wrong.
            outer, _dot, name = outer.rpartition(".")
        said = "'%s' has no '%s'" % (outer, name) if outer \
               else "no '%s' in the outer toolbox" % name
        last = path.rpartition(".")[2]
        near = [each for each in self.path_tuple()
                if each.rpartition(".")[2] == last]
        if near:
            return "%s; '%s' is one" % (said, "' or '".join(near))
        return "%s => one of: %s" % (said, self._names(outer))

    def _names(self, path):
        """RETURN: str, the paths of what stands in the namespace 'path'."""
        return ", ".join(self.namespace_db[path]) or "nothing stands there"


def read_toolbox(text, file, **reading):
    """
    RETURN: [0] CToolTree, every tool and place of 'text' that reads without
                fault.
            [1] list[Fault], every fault, 'file' the name they carry.

    'reading' as 'tools_conf.read_tools'.
    """
    document, parse_fault_list = read_text(text, file, **reading)
    reader = _TreeReader(file)
    for fault in parse_fault_list:
        reader.fault(E_FaultKind[fault.kind.name], fault.position,
                     fault.message + _doubled_brace_text(fault.message))
    outer = None
    for entry in document.entry_list:
        if entry.key == OUTER_WORD: outer = entry
        else:
            reader.fault(E_FaultKind.VOCABULARY, entry.key_position,
                         "'%s' stands beside 'toolbox': the file holds that "
                         "one word => write it inside" % entry.key)
    if outer is None and not reader.fault_list:
        reader.fault(E_FaultKind.VOCABULARY, Position(1, 1),
                     "states no 'toolbox' => toolbox { <tool> { doc: ..., "
                     "probe: ..., call: ... } }")
    if outer is not None: reader.toolbox(outer, "", ())
    return reader.tree, reader.fault_list


def _doubled_brace_text(message):
    """RETURN: str, the remedy to add to the 'message' of the parser where it
    looked for a word of hwut among the keys of the file; '', else."""
    for name in variables.HWUT_WORD_TUPLE:
        if message.startswith("'{%s}': no key" % name):
            return " => hwut's own word is written '%%{{%s}}' in a $\"...\"" \
                   % name
    return ""


class _TreeReader(Reader):
    """Fills 'tree' out of the toolbox of a 'toolbox.conf'; what does not read
    is a Fault, and its entry is left out."""

    def __init__(self, file):
        Reader.__init__(self, file)
        self.tree = CToolTree()

    def toolbox(self, entry, path, outer_tuple):
        """
        RETURN: list of CTool, the tools in the toolbox 'entry' of the
                namespace 'path' that are at its place: its own, and those
                of its groupings. Every place in it is entered in 'tree',
                around it the places 'outer_tuple'.
        """
        self.tree.namespace_db.setdefault(path, ())
        if not isinstance(entry.node, ObjectNode):
            self.fault(E_FaultKind.TYPE, entry.key_position,
                       "%s'toolbox' must be an object: toolbox { <tool> { "
                       "probe, call } }" % ("'%s': " % path if path else ""))
            return []
        found = []
        for inner in entry.node.entry_list:
            found += self._entry(inner, path, outer_tuple)
        if not path:
            for tool in found: self.tree[tool.name] = tool
        return found

    def _entry(self, entry, outer, outer_tuple):
        """RETURN: list of CTool, as 'toolbox', for the one 'entry' of the
        namespace 'outer'."""
        path = "%s.%s" % (outer, entry.key) if outer else entry.key
        if not self._named_f(entry, path): return []
        key_set = {inner.key for inner in entry.node.entry_list}
        if OUTER_WORD in key_set:
            return self._namespace(entry, path, outer_tuple)
        here_f    = not outer_tuple
        key_tuple = _HERE_KEY_TUPLE if here_f else _TOOL_KEY_TUPLE
        said      = "tool '%s'" % path
        before    = len(self.fault_list)
        found     = self._found(entry, said, key_tuple)
        self._owed(entry, said, found,
                   ("probe",) if outer else ("probe", "doc"))
        self._alive_checked(entry, said, found)
        if len(self.fault_list) != before: return []
        self._entered(outer, path)
        return [self._record(path, found)]

    def _named_f(self, entry, path):
        """RETURN: bool, True where the 'entry' has a name that a path can
        hold and is an object; a fault, else."""
        if not _NAME_RE.match(entry.key) or entry.key == OUTER_WORD:
            self.fault(E_FaultKind.VOCABULARY, entry.key_position,
                       "'%s': a name in a toolbox is one word of letters, "
                       "digits, '_', '+', '-', and not 'toolbox'" % path)
        elif entry.key == HERE:
            self.fault(E_FaultKind.VOCABULARY, entry.key_position,
                       "'%s': 'local' is a host, and no name in a toolbox "
                       "=> the tools of this machine stand in the outer "
                       "toolbox itself" % path)
        elif not isinstance(entry.node, ObjectNode):
            self.fault(E_FaultKind.TYPE, entry.key_position,
                       "'%s' must be an object: a tool, %s { probe: ..., "
                       "call: ... }, or a namespace, %s { toolbox { } }"
                       % (path, entry.key, entry.key))
        else: return True
        return False

    def _entered(self, outer, path):
        """RETURN: None. 'path' stands in the namespace 'outer'."""
        self.tree.namespace_db[outer] = self.tree.namespace_db.get(outer, ()) \
                                        + (path,)

    def _found(self, entry, said, key_tuple):
        """RETURN: dict, key -> what was read, of the keys of 'entry', which
        are to be of 'key_tuple'; 'toolbox' is left to the caller."""
        found = {}
        for inner in entry.node.entry_list:
            if inner.key == OUTER_WORD: continue
            if inner.key in key_tuple:
                found[inner.key] = _READER_DB[inner.key](self, inner, said)
            else:
                self._refused_key(inner, said, key_tuple, "")
        return found

    def _refused_key(self, inner, said, key_tuple, holder):
        """RETURN: None. The fault of a key that does not stand there."""
        text = None
        if inner.key == "tools":
            text = "%s: 'tools' is 'toolbox' now, at every level" % said
        elif inner.key == "call" and OUTER_WORD in key_tuple:
            text = "%s has a 'call' beside its 'toolbox': a tool is called, " \
                   "a namespace holds tools => one of the two" % said
        elif inner.key in _HERE_KEY_TUPLE:
            text = "%s: '%s' belongs to the namespace around it" \
                   % (said, inner.key)
        if text is None:
            Reader._refused_key(self, inner, said, key_tuple, holder)
        else:
            self.fault(E_FaultKind.VOCABULARY, inner.key_position, text)

    def _namespace(self, entry, path, outer_tuple):
        """RETURN: list of CTool, as '_entry': the tools of the namespace
        'path', where it is a grouping; none, where it is a place: it is
        entered in the tree."""
        said   = "namespace '%s'" % path
        before = len(self.fault_list)
        found  = self._found(entry, said, _NAMESPACE_KEY_TUPLE)
        inner  = next(each for each in entry.node.entry_list
                      if each.key == OUTER_WORD)
        self._entered(path.rpartition(".")[0], path)
        life_f = any(key in found for key in SCRIPT_KEY_TUPLE)
        place_f = life_f or isinstance(inner.node, ObjectNode) \
                            and any(each.key == START_WORD
                                    for each in inner.node.entry_list)
        self._owed(entry, said, found,
                   (("probe",) if life_f else ())
                   + (("doc",) if "." not in path else ()))
        self._alive_checked(entry, said, dict(found, tools=True))
        if not place_f:
            for key in ("probe", "jobs"):
                if key in found:
                    self.fault(E_FaultKind.VOCABULARY, entry.key_position,
                               "%s states '%s', and has neither a script nor "
                               "a tool 'execute': nothing of it is ever asked "
                               "or bounded => say it at its tools"
                               % (said, key))
            return self.toolbox(inner, path, outer_tuple)
        #  THE OUTER PLACE IS ENTERED BEFORE THE INNER ONE.
        self.tree[path] = None
        held = self.toolbox(inner, path, outer_tuple + (path,))
        if len(self.fault_list) != before: del self.tree[path]
        else:
            self.tree[path] = self._record(path, dict(found,
                                                      tools=tuple(held)),
                                           namespace_f=True,
                                           outer_tuple=outer_tuple)
        return []

    def _called(self, entry, said):
        """RETURN: CText, the words that start the tool, an argument at each
        '%{name}' that is no word of hwut; None, a fault, else."""
        known, value = self.NAME_DB, getattr(entry.node, "value", None)
        self.NAME_DB = dict(known, call=variables.HWUT_WORD_TUPLE
                                        + variables.argument_name_tuple(value))
        try:     return self._call(entry, said)
        finally: self.NAME_DB = known


_READER_DB = dict(_KEY_READER_DB, call=_TreeReader._called)
