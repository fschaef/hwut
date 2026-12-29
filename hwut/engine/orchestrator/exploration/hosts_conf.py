"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE HOSTS FILE (intend/63 H-3, H-11 to H-13; spec/63 section 14):
         which hosts there are, and which toolbox is on which. It is no part
         of the project: 'hwut.run <file>' names it; any name, any directory.

    hosts     { <name> { kind  "ssh"   how the host is reached; none stated:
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
                         takes its own keys and 'kind', no other: nothing
                         of it is started from here.
    toolboxes { <toolbox>: [ "<host>", ... ] }   in the order of preference;
                         hosts with a wire, or hosts that answer by a
                         report: one list does not hold both

THE NAME OF A HOST is what ssh is given. 'local' is this host: it is not
defined, it may stand in a list. A toolbox that the file does not name is on
'local'; so is a case that needs no tool, unless the toolbox 'local' is sent.

VARIABLES of a script: '%{root}', '%{run}', '%{revision}', and
'%{script.<file>}' -- a file beside the hosts file: hwut sends it, and puts in
where it stands there.

    told_f(path)            whether a word of the command line is such a file
    read_hosts(text, ...)   CHosts and the faults
______________________________________________________________________________
"""
import os
from dataclasses import dataclass, field

from ....auxiliary               import command
from ....auxiliary.hwucon_facade import (ListNode, ObjectNode, read_file,
                                         read_text)
from ....auxiliary.shown_path    import shown_path
from ...platforms                import KIND_DEFAULT, kind_key_db, live_f
from .                           import variables
from .fault                      import E_FaultKind
from .tools_conf                 import SCRIPT_KEY_TUPLE, Reader
from .tree_explorer              import ROOT_CONF_NAME

#  THE HOST ITSELF: the reserved name.
LOCAL        = "local"
#  THE KEYS OF EVERY HOST; those of its kind stand before them ('key_tuple_of').
KIND_KEY     = "kind"
COMMON_TUPLE = ("root", "jobs") + SCRIPT_KEY_TUPLE
TOP_TUPLE    = ("hosts", "toolboxes")


def key_tuple_of(kind):
    """RETURN: tuple of str, the keys that a host of the kind 'kind' may
    state, in the order a remedy names them: 'kind', those of the kind alone,
    those of every host."""
    return (KIND_KEY,) + kind_key_db()[kind] \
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
    toolbox_tuple: tuple = ()         # of (toolbox, tuple of host names)
    reports:       str | None = None  # where the hosts that answer by a
                                      # report left theirs, for the run that
                                      # reads them ('--reports'); None: this
                                      # run reads none
    #  THE CUT AS IT WAS WRITTEN ('hwut.plan --shares'), read for the run
    #  that is told where it stands ('--shares'): per host its name, the
    #  toolboxes of its share and its cases -- (test below the root of the
    #  run, choice). None: this run makes the cut ('plan/share.py').
    cut:           tuple | None = None
    #  WHAT THE HOST 'local' LACKS, as it said when it handed another host
    #  its part ('handed'): that host chooses the toolbox of a case as it was
    #  chosen there. Empty in a hosts file that was read.
    local_absent:  tuple = ()

    def host(self, name):
        """RETURN: CHost, the one of that name; None, else."""
        return next((h for h in self.host_tuple if h.name == name), None)

    def host_of(self, toolbox):
        """RETURN: str, the name of the host that the toolbox 'toolbox' is on:
        the first of its list; 'local', where the file does not name it."""
        return dict(self.toolbox_tuple).get(toolbox, (LOCAL,))[0]

    def reported_tuple(self):
        """RETURN: tuple of str, the hosts that answer by a report, in the
        order of the file."""
        return tuple(host.name for host in self.host_tuple
                     if not live_f(host.kind))

    def live_f(self, name):
        """RETURN: bool, True where a wire leads to the host 'name', or it is
        this host; False where it answers by a report."""
        host = self.host(name)
        return host is None or live_f(host.kind)

    def note_tuple(self):
        """RETURN: tuple of str, a NOTE per toolbox in whose list 'local'
        stands behind another host: this host takes no share of its cases
        yet (S-5d); every other host of the list has one."""
        return tuple("NOTE  toolbox '%s': 'local' takes no share of its "
                     "cases yet; %s %s them (intend/63 S-5d)"
                     % (box, ", ".join("'%s'" % n for n in name_tuple
                                       if n != LOCAL),
                        "has" if len(name_tuple) == 2 else "have")
                     for box, name_tuple in self.toolbox_tuple
                     if LOCAL in name_tuple[1:])

    def host_db_for(self, name, box_iterable):
        """RETURN: dict, per toolbox of 'box_iterable' the host that it is
        on AS THE HOST 'name' IS HANDED THE HOSTS WITH ITS PART (spec/63
        S-5d): a toolbox whose list names 'name' is on it; every other on
        the first of its list; one that the file does not name on
        'local'."""
        list_db = dict(self.toolbox_tuple)
        return {box: LOCAL if box not in list_db
                     else name if name in list_db[box] else list_db[box][0]
                for box in box_iterable}


def handed(toolbox_host_db, local_absent=()):
    """
    RETURN: CHosts, the hosts as another host is HANDED them with its part
            (spec/50 s.9): 'toolbox_host_db' says which toolbox is on which
            host, 'local_absent' the tools that the host 'local' lacks. No
            file stands behind it.
    """
    return CHosts("(handed)",
                  tuple(CHost(name)
                        for name in dict.fromkeys(toolbox_host_db.values())
                        if name != LOCAL),
                  tuple((box, (host,))
                        for box, host in toolbox_host_db.items()),
                  local_absent=tuple(local_absent))


class HostsRefused(Exception):
    """The hosts file is not taken: its text is one line per reason."""


def told_f(path):
    """
    RETURN: bool, True where 'path' is a hosts file: it reads as HWUCON and
            has 'hosts' or 'toolboxes' at its top; or it ends in '.conf' and
            does not read -- its faults are said, not passed over.
    """
    if not os.path.isfile(path): return False
    conf_f = path.endswith(".conf")
    try:
        document, fault_list = read_file(path, path,
                                         **command.system_reading())
    except (OSError, UnicodeDecodeError):
        return conf_f
    if fault_list: return conf_f
    return any(document.get(key) is not None for key in TOP_TUPLE)


def hosts_of(path, defined_name_tuple):
    """
    RETURN: CHosts, the file 'path', read for a project whose toolboxes are
            'defined_name_tuple'.
    Raises HostsRefused with every fault of it.
    """
    try:
        with open(path, encoding="utf-8") as handle: text = handle.read()
    except (OSError, UnicodeDecodeError) as error:
        raise HostsRefused("the hosts file '%s' cannot be read: %s"
                           % (shown_path(path), error)) from None
    hosts, fault_list = read_hosts(text, path, defined_name_tuple,
                                   **command.system_reading())
    if fault_list:
        raise HostsRefused(("\n" + " " * 9).join(
                               dict.fromkeys(map(str, fault_list))))
    return hosts


def read_hosts(text, file, defined_name_tuple, **reading):
    """
    RETURN: [0] CHosts, what 'text' states and reads without fault
            [1] list[Fault], every fault; 'file' the name they carry, and
                whose directory holds the scripts to be sent.
    """
    document, parse_fault_list = read_text(text, file, **reading)
    reader = _HostsReader(file, defined_name_tuple)
    for fault in parse_fault_list:
        reader.fault(E_FaultKind[fault.kind.name], fault.position,
                     fault.message)
    return reader.hosts(document), reader.fault_list


@dataclass(slots=True)
class _Found:
    """What stands under 'hosts' and 'toolboxes', as it is read."""
    host_list:    list = field(default_factory=list)
    name_set:     set  = field(default_factory=set)    # with a fault too
    toolbox_list: list = field(default_factory=list)


class _HostsReader(Reader):
    """Turns the tree of a hosts file into a CHosts."""
    NAME_DB = variables.HOST_NAME_DB

    def __init__(self, file, defined_name_tuple):
        Reader.__init__(self, file)
        self.defined = tuple(defined_name_tuple)

    def hosts(self, document):
        """RETURN: CHosts, what stands in 'document'."""
        found = _Found()
        if document is None: return CHosts(self.file)
        for entry in document.entry_list:
            if entry.key not in TOP_TUPLE:
                self.fault(E_FaultKind.VOCABULARY, entry.key_position,
                           "a hosts file states %s, not '%s'"
                           % (" and ".join("'%s'" % k for k in TOP_TUPLE),
                              entry.key))
            elif not isinstance(entry.node, ObjectNode):
                self.fault(E_FaultKind.TYPE, entry.key_position,
                           "'%s' must be an object: %s { ... }"
                           % (entry.key, entry.key))
            elif entry.key == "hosts":
                for each in entry.node.entry_list: self._host(each, found)
        toolboxes = document.get("toolboxes")
        if toolboxes is not None and isinstance(toolboxes.node, ObjectNode):
            for each in toolboxes.node.entry_list: self._toolbox(each, found)
        hosts = CHosts(self.file, tuple(found.host_list),
                       tuple(found.toolbox_list))
        self._lists_checked(hosts, toolboxes)
        return hosts

    def _lists_checked(self, hosts, toolboxes):
        """RETURN: None. A list of 'hosts' (a CHosts) that names hosts with a
        wire beside hosts that answer by a report is a fault, said at
        'toolboxes'."""
        for box, name_tuple in hosts.toolbox_tuple:
            wired  = [name for name in name_tuple if hosts.live_f(name)]
            silent = [name for name in name_tuple if not hosts.live_f(name)]
            if not wired or not silent: continue
            self.fault(E_FaultKind.VOCABULARY, toolboxes.key_position,
                       "toolbox '%s': '%s' answers by a report, '%s' is "
                       "reached from here; a list holds hosts of one sort"
                       % (box, silent[0], wired[0]))

    def _host(self, entry, found):
        """RETURN: None. The host of 'entry' is among 'found'."""
        said   = "host '%s'" % entry.key
        found.name_set.add(entry.key)
        if entry.key == LOCAL:
            return self.fault(E_FaultKind.VOCABULARY, entry.key_position,
                              "'hosts': 'local' is this host; it is not "
                              "defined")
        if entry.key.startswith("-") or not entry.key.strip():
            return self.fault(E_FaultKind.VOCABULARY, entry.key_position,
                              "%s: ssh takes no such name" % said)
        if not isinstance(entry.node, ObjectNode):
            return self.fault(E_FaultKind.TYPE, entry.key_position,
                              "%s must be an object: %s { }"
                              % (said, entry.key))
        value_db, before = {}, len(self.fault_list)
        kind      = self._kind(entry, said)
        key_tuple = key_tuple_of(kind or KIND_DEFAULT)
        for inner in entry.node.entry_list:
            if inner.key == KIND_KEY: continue
            if inner.key not in key_tuple:
                self.fault(E_FaultKind.VOCABULARY, inner.key_position,
                           "%s: '%s' is no key => %s"
                           % (said, inner.key, ", ".join(key_tuple)))
                continue
            value_db[inner.key] = _HOST_READER_DB[inner.key](self, inner, said)
        if len(self.fault_list) != before: return None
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

    def _toolbox(self, entry, found):
        """RETURN: None. The toolbox of 'entry' and its hosts are among
        'found'."""
        said = "toolbox '%s'" % entry.key
        if entry.key not in self.defined and entry.key != LOCAL:
            return self.fault(
                E_FaultKind.VOCABULARY, entry.key_position,
                "%s is not defined => 'toolboxes { }' of '%s': %s"
                % (said, ROOT_CONF_NAME,
                   ", ".join(self.defined) or "none is defined"))
        node_list = entry.node.item_list if isinstance(entry.node, ListNode) \
                    else [entry.node]
        name_list = [getattr(node, "value", None) for node in node_list]
        if not name_list:
            return self.fault(E_FaultKind.TYPE, entry.key_position,
                              "%s names no host" % said)
        if not all(isinstance(name, str) for name in name_list):
            return self.fault(E_FaultKind.TYPE, entry.key_position,
                              "%s: a list of the names of hosts" % said)
        for name in name_list:
            if name == LOCAL or name in found.name_set: continue
            self.fault(E_FaultKind.VOCABULARY, entry.key_position,
                       "%s names the host '%s'; 'hosts { }' does not define "
                       "it" % (said, name))
        found.toolbox_list.append((entry.key, tuple(dict.fromkeys(name_list))))
        return None


_HOST_READER_DB = dict({key: _HostsReader._script for key in SCRIPT_KEY_TUPLE},
                       user=_HostsReader._text, key=_HostsReader._text,
                       runner=_HostsReader._text,
                       root=_HostsReader._text, jobs=_HostsReader._jobs,
                       port=_HostsReader._port)
