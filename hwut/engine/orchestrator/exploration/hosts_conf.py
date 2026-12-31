"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE HOSTS FILE (intend/63 H-3, H-11 to H-13; spec/63 section 14):
         which hosts there are, and what each provides. It is no part of the
         project: 'hwut.run <file>' names it; any name, any directory.
         'hosts { }' IS ALL THAT IT HOLDS (intend/85, laws 23 to 26).

    hosts     { <name> { caps { timeout_sec: 900 }       what a case gets there,
                                       if it does not ask for more; as in a
                                       test's 'caps'
                         provides [ "<path>", ... ]      what stands on it:
                                       'make', 'dev.gcc', a tool; 'dev', every
                                       tool in the namespace
                         kind  "ssh"   how the host is reached; none stated:
                                       by ssh. The kinds are those of
                                       'engine/platforms' ('link.py')
                         user  "..."   port <n>   key "..."      the login of
                                       the kind 'ssh': the keys are the kind's
                         runner "..."  of the kind 'github.action': what the
                                       workflow's 'runs-on' gets
                         root  "..."   where the project stands there; none
                                       stated: the path it has here
                         jobs  <n>     cases at the same time there; none
                                       stated: its cores
                         setup, launch, shutdown, teardown       its bring-up
                                       and its way back: "$( ... )" or a list
                                       of them, run there, in 'root', no shell
                                       in between } }
                         A KIND THAT ANSWERS BY A REPORT ('github.action')
                         takes its own keys, 'kind' and 'provides', no
                         other: nothing of it is started from here.

WHO PROVIDES A TOOL: the hosts that say so, IN THE ORDER OF THE FILE -- that is
the order of preference. They have a wire, or they answer by a report: the
hosts of one tool are of one sort.

THE NAME OF A HOST is what ssh is given. 'local' is this host: it states
'provides' and 'caps', nothing else, and is no name in a 'provides': its tools are named
there. WHAT NO HOST PROVIDES, NO HOST HAS: a tool that no entry names is not on
'local' either. A case that needs no tool runs on 'local'.

VARIABLES of a script: '%{root}', '%{run}', '%{revision}', and
'%{script.<file>}' -- a file beside the hosts file: hwut sends it, and puts in
where it stands there.

    told_f(path)            whether a word of the command line is such a file
    read_hosts(text, ...)   CHosts and the faults
    handed(name, tools)     the hosts as a host is handed them: no file
    runners_provided(...)   runners as a plan file says them
    runners_of(name, n, tree)
                            n RUNNERS, ALL ALIKE: no file (spec/88 3.1)
______________________________________________________________________________
"""
import os
from dataclasses import dataclass, field, replace

from ....auxiliary               import command
from ....auxiliary.hwucon_facade import (ListNode, ObjectNode, read_file,
                                         read_text)
from ....auxiliary.shown_path    import shown_path
from ...platforms                import KIND_DEFAULT, kind_key_db, live_f
from .                           import variables
from .fault                      import E_FaultKind
from .validator                  import caps_of
from .tools_conf                 import (SCRIPT_KEY_TUPLE,
                                         TOOLBOX_CONF_NAME, Reader)

#  THE HOST ITSELF: the reserved name.
LOCAL        = "local"
#  THE KEYS OF EVERY HOST; those of its kind stand before them ('key_tuple_of').
KIND_KEY     = "kind"
COMMON_TUPLE = ("root", "jobs") + SCRIPT_KEY_TUPLE
PROVIDES_KEY = "provides"
CAPS_KEY     = "caps"
TOP_TUPLE    = ("hosts",)
#  THE SECTION OF BEFORE: toolbox -> hosts. It is refused with the lines to
#  write at the hosts.
SECTION_BEFORE = "toolboxes"


def key_tuple_of(kind):
    """RETURN: tuple of str, the keys that a host of the kind 'kind' may
    state, in the order a remedy names them: 'provides', 'caps', 'kind', those of the
    kind alone, those of every host that is reached from here."""
    return (PROVIDES_KEY, CAPS_KEY, KIND_KEY) + kind_key_db()[kind] \
           + (COMMON_TUPLE if live_f(kind) else ())
SCRIPT_MARK  = "script."


@dataclass(frozen=True, slots=True)
class CHost:
    """One host of the file."""
    name:      str
    kind:      str | None = None      # None: the one of 'KIND_DEFAULT'
    user:      str | None = None
    port:      int | None = None
    key:       str | None = None
    runner:    str | None = None
    root:      str | None = None
    jobs:      int | None = None
    script_db: tuple      = ()        # of (step, tuple of CText)
    provides:  tuple      = ()        # of str: the tools, each by its path
    #  A RUNNER ('runners_of'): it answers by a report, whatever its kind.
    runner_f:  bool       = False

    def live_f(self):
        """RETURN: bool, True where a wire leads to this host: it is started
        from here; False: it answers by a report."""
        return not self.runner_f and live_f(self.kind)

    def script_tuple(self, step):
        """RETURN: tuple of CText, the lines of the step 'step', in order;
        empty, where it states none."""
        return dict(self.script_db).get(step, ())

    def sent_file_tuple(self):
        """RETURN: tuple of str, the files that '%{script.<file>}' names in
        its lines, each once."""
        return tuple(dict.fromkeys(
            name[len(SCRIPT_MARK):] for _, line_tuple in self.script_db
            for line in line_tuple for name, _ in line.name_tuple()
            if name.startswith(SCRIPT_MARK)))


@dataclass(frozen=True, slots=True)
class CHosts:
    """A hosts file, read."""
    file:          str
    host_tuple:    tuple = ()         # of CHost
    #  WHO PROVIDES WHAT: per host that provides anything, 'local' among them,
    #  its tools, each by its path; in the order of the file.
    provide_tuple: tuple = ()         # of (host, tuple of tools)
    #  WHAT A CASE GETS ON A HOST, if it does not ask for more: of (host, Caps),
    #  those that state it, 'local' among them (intend/85 law 31).
    caps_tuple:    tuple = ()
    #  WHO MAY TAKE A CASE THAT NEEDS NO TOOL: of str, the names, in the order
    #  of preference. With a hosts file it runs on 'local'; among runners any
    #  of them takes it (spec/88 3.2).
    toolless_tuple: tuple = (LOCAL,)
    reports:       str | None = None  # where the hosts that answer by a
                                      # report left theirs, for the run that
                                      # reads them ('--reports'); None: this
                                      # run reads none
    #  THE CUT AS IT WAS WRITTEN ('hwut.plan --json'), read for the run
    #  that is told where it stands ('--plan'): per host its name, the
    #  toolboxes of its share and its cases -- (test below the root of the
    #  run, choice). None: this run makes the cut ('plan/share.py').
    cut:           tuple | None = None
    #  WHICH CASES THE RUN HAS, where the hosts come from a plan file and
    #  from no hosts file: a frozenset of such cases (spec/88 3.3). None: the
    #  wish says it.
    case_set:      frozenset | None = None

    def host(self, name):
        """RETURN: CHost, the one of that name; None, else."""
        return next((h for h in self.host_tuple if h.name == name), None)

    def provider_tuple(self, tool):
        """RETURN: tuple of str, the names of the hosts that provide the tool
        'tool', in the order of the file; empty, where none does."""
        return tuple(name for name, tool_tuple in self.provide_tuple
                     if tool in tool_tuple)

    def tools_of(self, name):
        """RETURN: tuple of str, the tools that the host 'name' provides."""
        return dict(self.provide_tuple).get(name, ())

    def caps_of(self, name):
        """RETURN: Caps that the host 'name' states; None, where none."""
        return dict(self.caps_tuple).get(name)

    def reported_tuple(self):
        """RETURN: tuple of str, the hosts that answer by a report, in the
        order of the file."""
        return tuple(host.name for host in self.host_tuple
                     if not host.live_f())

    def live_f(self, name):
        """RETURN: bool, True where a wire leads to the host 'name', or it is
        this host; False where it answers by a report."""
        host = self.host(name)
        return host is None or host.live_f()

    def with_local_first(self):
        """RETURN: CHosts, the same with 'local' before every other host that
        provides what it does: as 'local' places the cases of its share."""
        return replace(self, provide_tuple=tuple(sorted(
            self.provide_tuple, key=lambda pair: pair[0] != LOCAL)))


def handed(name, tool_iterable, caps=None, toolless_f=False):
    """
    RETURN: CHosts, the hosts as the host 'name' is HANDED them with its part
            (spec/50 s.9): it provides the tools 'tool_iterable', and every
            other tool is somewhere else; it states 'caps' (Caps or None).
            'toolless_f': the cases of its part that need no tool run on it;
            else such a case is somewhere else, on the 'local' of who cut.
            No file stands behind it.
    """
    return CHosts("(handed)", (CHost(name),), ((name, tuple(tool_iterable)),),
                  () if caps is None else ((name, caps),),
                  (name,) if toolless_f else (LOCAL,))


def runners_of(name, number, tree):
    """
    RETURN: CHosts, 'number' hosts, '<name>-1' to '<name>-<number>', ALL ALIKE:
            each provides every tool of the CToolTree 'tree' and takes cases
            that need none; each answers by a report. 'local' is none of
            them: no case is its own.
            No file stands behind it (spec/88 3.1, 3.2).
    """
    tool_tuple = tree.path_tuple()
    return runners_provided("(runners)",
                            [("%s-%i" % (name, k), tool_tuple, None)
                             for k in range(1, number + 1)])


def runners_provided(file, runner_iterable):
    """
    RETURN: CHosts, the runners of 'runner_iterable', of (name, the tools it
            provides, the Caps it states or None), as 'runners_of' makes
            them; 'file' is what a refusal names for them.
    """
    runner_tuple = tuple((name, tuple(tool_iterable), caps)
                         for name, tool_iterable, caps in runner_iterable)
    return CHosts(file,
                  tuple(CHost(name, provides=tool_tuple, runner_f=True)
                        for name, tool_tuple, _ in runner_tuple),
                  tuple((name, tool_tuple)
                        for name, tool_tuple, _ in runner_tuple),
                  tuple((name, caps) for name, _, caps in runner_tuple
                        if caps is not None),
                  toolless_tuple=tuple(name for name, _, _ in runner_tuple))


class HostsRefused(Exception):
    """The hosts file is not taken: its text is one line per reason."""


def told_f(path):
    """
    RETURN: bool, True where 'path' is a hosts file: it reads as HWUCON and
            has 'hosts' at its top -- or 'toolboxes', the section of before,
            which is refused as such; or it ends in '.conf' and does not
            read -- its faults are said, not passed over.
    """
    if not os.path.isfile(path): return False
    conf_f = path.endswith(".conf")
    try:
        document, fault_list = read_file(path, path,
                                         **command.system_reading())
    except (OSError, UnicodeDecodeError):
        return conf_f
    if fault_list: return conf_f
    return any(document.get(key) is not None
               for key in TOP_TUPLE + (SECTION_BEFORE,))


def hosts_of(path, tree):
    """
    RETURN: CHosts, the file 'path', read for a project whose toolbox is the
            CToolTree 'tree'.
    Raises HostsRefused with every fault of it.
    """
    try:
        with open(path, encoding="utf-8") as handle: text = handle.read()
    except (OSError, UnicodeDecodeError) as error:
        raise HostsRefused("the hosts file '%s' cannot be read: %s"
                           % (shown_path(path), error)) from None
    hosts, fault_list = read_hosts(text, path, tree,
                                   **command.system_reading())
    if fault_list:
        raise HostsRefused(("\n" + " " * 9).join(
                               dict.fromkeys(map(str, fault_list))))
    return hosts


def read_hosts(text, file, tree, **reading):
    """
    RETURN: [0] CHosts, what 'text' states and reads without fault
            [1] list[Fault], every fault; 'file' the name they carry, and
                whose directory holds the scripts to be sent.
    """
    document, parse_fault_list = read_text(text, file, **reading)
    reader = _HostsReader(file, tree)
    for fault in parse_fault_list:
        reader.fault(E_FaultKind[fault.kind.name], fault.position,
                     fault.message)
    return reader.hosts(document), reader.fault_list


@dataclass(slots=True)
class _Found:
    """What stands under 'hosts', as it is read."""
    host_list:    list = field(default_factory=list)
    #  WHAT EACH HOST PROVIDES, 'local' too, in the order of the file: of
    #  (host, tuple of tools, where its 'provides' stands).
    provide_list: list = field(default_factory=list)
    caps_list:    list = field(default_factory=list)   # of (host, Caps)


class _HostsReader(Reader):
    """Turns the tree of a hosts file into a CHosts."""
    NAME_DB = variables.HOST_NAME_DB

    def __init__(self, file, tree):
        Reader.__init__(self, file)
        self.tree = tree

    def hosts(self, document):
        """RETURN: CHosts, what stands in 'document'."""
        found = _Found()
        if document is None: return CHosts(self.file)
        for entry in document.entry_list:
            if entry.key == SECTION_BEFORE:
                self.fault(E_FaultKind.VOCABULARY, entry.key_position,
                           _before_text(entry.node))
            elif entry.key not in TOP_TUPLE:
                self.fault(E_FaultKind.VOCABULARY, entry.key_position,
                           "a hosts file states 'hosts' and nothing else, "
                           "not '%s'" % entry.key)
            elif not isinstance(entry.node, ObjectNode):
                self.fault(E_FaultKind.TYPE, entry.key_position,
                           "'%s' must be an object: %s { ... }"
                           % (entry.key, entry.key))
            else:
                for each in entry.node.entry_list: self._host(each, found)
        hosts = CHosts(self.file, tuple(found.host_list),
                       tuple((name, tool_tuple) for name, tool_tuple, _
                             in found.provide_list),
                       tuple(found.caps_list))
        self._sorts_checked(hosts, found)
        return hosts

    def _sorts_checked(self, hosts, found):
        """RETURN: None. A tool of 'hosts' (a CHosts) that a host with a wire
        provides beside one that answers by a report is a fault, said where
        the second of the two says 'provides'; once per two hosts."""
        position_db = {name: position
                       for name, _, position in found.provide_list}
        said_set    = set()
        for tool in dict.fromkeys(tool for _, tool_tuple in hosts.provide_tuple
                                  for tool in tool_tuple):
            name_tuple = hosts.provider_tuple(tool)
            wired  = [name for name in name_tuple if hosts.live_f(name)]
            silent = [name for name in name_tuple if not hosts.live_f(name)]
            if not wired or not silent \
               or (silent[0], wired[0]) in said_set: continue
            said_set.add((silent[0], wired[0]))
            later = max(wired[0], silent[0], key=name_tuple.index)
            self.fault(E_FaultKind.VOCABULARY, position_db[later],
                       "tool '%s': '%s' answers by a report, '%s' is "
                       "reached from here; the hosts of a tool are of one "
                       "sort" % (tool, silent[0], wired[0]))

    def _host(self, entry, found):
        """RETURN: None. The host of 'entry' is among 'found'."""
        said   = "host '%s'" % entry.key
        if entry.key.startswith("-") or not entry.key.strip():
            return self.fault(E_FaultKind.VOCABULARY, entry.key_position,
                              "%s: ssh takes no such name" % said)
        if not isinstance(entry.node, ObjectNode):
            return self.fault(E_FaultKind.TYPE, entry.key_position,
                              "%s must be an object: %s { }"
                              % (said, entry.key))
        value_db, before = {}, len(self.fault_list)
        #  'local' IS THIS HOST: nothing reaches it, nothing brings it up.
        #  What it provides and what a case gets on it is all there is to say.
        local_f   = entry.key == LOCAL
        kind      = None if local_f else self._kind(entry, said)
        key_tuple = (PROVIDES_KEY, CAPS_KEY) if local_f \
                    else key_tuple_of(kind or KIND_DEFAULT)
        for inner in entry.node.entry_list:
            if inner.key == KIND_KEY and not local_f: continue
            if inner.key not in key_tuple:
                self.fault(E_FaultKind.VOCABULARY, inner.key_position,
                           "%s: '%s' is no key => %s"
                           % (said, inner.key, ", ".join(key_tuple)))
                continue
            value_db[inner.key] = _HOST_READER_DB[inner.key](self, inner, said)
        if len(self.fault_list) != before: return None
        stated = entry.node.get(PROVIDES_KEY)
        if stated is not None:
            found.provide_list.append((entry.key, value_db[PROVIDES_KEY],
                                       stated.key_position))
        caps = value_db.pop(CAPS_KEY, None)
        if caps is not None: found.caps_list.append((entry.key, caps))
        if local_f: return None
        found.host_list.append(CHost(
            entry.key, kind,
            script_db=tuple((key, value_db.pop(key))
                            for key in SCRIPT_KEY_TUPLE if key in value_db),
            **value_db))
        return None

    def _kind(self, entry, said):
        """RETURN: str, the kind that the host of 'entry' states, one that
        hwut knows; None, where it states none -- or one that is unknown, a
        fault: its keys are then read as those of 'KIND_DEFAULT'."""
        stated = entry.node.get(KIND_KEY)
        if stated is None: return None
        value = getattr(stated.node, "value", None)
        if isinstance(value, str) and value in kind_key_db(): return value
        return self.fault(E_FaultKind.VOCABULARY, stated.key_position,
                          "%s: 'kind' is one of: %s"
                          % (said, ", ".join(kind_key_db())))

    def _port(self, entry, said):
        """RETURN: int, a port; None, a fault, where it is none."""
        value = getattr(entry.node, "value", None)
        if isinstance(value, int) and not isinstance(value, bool) \
           and 0 < value < 65536: return value
        return self.fault(E_FaultKind.TYPE, entry.key_position,
                          "%s: 'port' is a number from 1 to 65535" % said)

    def _script(self, entry, said):
        """RETURN: tuple of CText, the lines of a step: one "$( )" or a list
        of them; a fault for each that is none, and for a file to be sent
        that does not stand beside the hosts file."""
        node_list = entry.node.item_list if isinstance(entry.node, ListNode) \
                    else [entry.node]
        if not node_list:
            self.fault(E_FaultKind.TYPE, entry.key_position,
                       "%s: '%s' is an empty list" % (said, entry.key))
        line_list = []
        for node in node_list:
            line = self._line_at(node, entry, said)
            if line is not None: line_list.append(line)
        for line in line_list: self._files_checked(line, entry, said)
        return tuple(line_list)

    def _files_checked(self, line, entry, said):
        """RETURN: None. A fault per file that the CText 'line' sends and
        that does not stand beside the hosts file."""
        for name, _ in line.name_tuple():
            if not name.startswith(SCRIPT_MARK): continue
            file = name[len(SCRIPT_MARK):]
            if "/" not in file and "\\" not in file and os.path.isfile(
                    os.path.join(os.path.dirname(self.file) or ".", file)):
                continue
            self.fault(E_FaultKind.VOCABULARY, entry.key_position,
                       "%s: '%s' sends '%s'; no such file stands beside the "
                       "hosts file" % (said, entry.key, file))

    def _caps(self, entry, said):
        """RETURN: Caps that the host states, read as a test's; None, a
        fault, where it is no scope."""
        return caps_of(entry, self.file, self.fault_list)

    def _provides(self, entry, said):
        """RETURN: tuple of str, the tools that the host provides, each once:
        those that its paths name, one path or a list of them; a fault for
        what is no path."""
        node_list = entry.node.item_list if isinstance(entry.node, ListNode) \
                    else [entry.node]
        path_list = [getattr(node, "value", None) for node in node_list]
        if not all(isinstance(path, str) for path in path_list):
            self.fault(E_FaultKind.TYPE, entry.key_position,
                       "%s: 'provides' is a list of paths in '%s'"
                       % (said, TOOLBOX_CONF_NAME))
            return ()
        return tuple(dict.fromkeys(tool for path in path_list
                                   for tool in self._tools_at(path, entry,
                                                              said)))

    def _tools_at(self, path, entry, said):
        """RETURN: tuple of str, the tools that the path 'path' of a
        'provides' names: that tool, or every tool in that namespace, any
        depth; empty, a fault, where it names neither."""
        if self.tree.tool(path) is not None: return (path,)
        if path and path in self.tree.namespace_db:
            return self.tree.below(path)
        self.fault(E_FaultKind.VOCABULARY, entry.key_position,
                   "%s provides '%s'; %s"
                   % (said, path, self._local_text() if path == LOCAL
                                  else self.tree.fault_text(path)))
        return ()

    def _local_text(self):
        """RETURN: str, why 'local' is no path, and what to write: its tools
        are those of the outer toolbox, each by its name."""
        tool_tuple = tuple(path for path, tool in self.tree.items()
                           if not tool.namespace_f)
        return "'local' is a host, no path in '%s' => %s" % (
                   TOOLBOX_CONF_NAME,
                   "provides: [ %s ]" % ", ".join('"%s"' % tool
                                                  for tool in tool_tuple)
                   if tool_tuple else "nothing: a test that needs no tool "
                                      "runs on 'local'")


def _before_text(node):
    """RETURN: str, why 'toolboxes { }' of a hosts file is refused, with the
    lines to write at the hosts in its place, as far as 'node', what stands
    under it, reads."""
    list_db = {}
    for entry in getattr(node, "entry_list", ()):
        item_list = entry.node.item_list if isinstance(entry.node, ListNode) \
                    else [entry.node]
        for item in item_list:
            name = getattr(item, "value", None)
            if isinstance(name, str):
                list_db.setdefault(name, []).append(entry.key)
    line_list = ['%s { provides: [ %s ] }'
                 % (name, ", ".join('"%s"' % box for box in box_list))
                 for name, box_list in list_db.items()]
    return "'toolboxes' is no section of a hosts file: a host says what it " \
           "provides => hosts { %s }" \
           % ("; ".join(line_list) or '<host> { provides: [ "<path>" ] }')


_HOST_READER_DB = dict({key: _HostsReader._script for key in SCRIPT_KEY_TUPLE},
                       provides=_HostsReader._provides,
                       caps=_HostsReader._caps,
                       user=_HostsReader._text, key=_HostsReader._text,
                       runner=_HostsReader._text,
                       root=_HostsReader._text, jobs=_HostsReader._jobs,
                       port=_HostsReader._port)
