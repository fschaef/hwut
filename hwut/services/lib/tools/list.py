"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.tools.list' COMMAND LINE (intend/63 H-39): which toolboxes
         there are, what each promises, what each tool is and who holds it.
         IT READS THE FILES AND STARTS NOTHING: its page is the same on every
         host.
______________________________________________________________________________
"""
import sys
import textwrap

from   ..._exit import E_ExitCode, guarded
from   ..        import hosts_word
from   ._line   import read
from ....engine.orchestrator.exploration.hosts_conf import HostsRefused
from ....engine.orchestrator.exploration.tools_conf import (
                                          HERE, TOOLBOX_CONF_NAME, tool_db_of)
from ....engine.orchestrator.plan.toolbox import defined_of

USAGE = "usage: hwut.tools.list [<hosts file>] [<tool>...] [--help]"
HELP = """hwut.tools.list -- the toolboxes, their tools, and who holds a tool

    hwut.tools.list             every toolbox, then every tool
    hwut.tools.list <tool>...   those tools alone
    hwut.tools.list <hosts file> ...
                                the same, and the hosts that provide each
                                toolbox, as 'hwut.run <hosts file>' takes them

    'HWUT_ROOT/toolbox.conf' says what there is. A TOOL is named by its path,
    'make', 'dev.gcc': what it is, how one sees it ('probe') and how it is
    started ('call'). A TOOLBOX is this machine, 'local', or a namespace that is
    a place of its own, 'dev': a promise, its tools are there.

    Per tool: what it is, then who promises it -- 'local (here)', 'dev (in
    dev)' --, and its call there. 'jobs' is how many cases use it at a time,
    where that is bounded.
    Nothing is started: whether a tool answers now is 'hwut.tools.probe'; who
    needs it is 'hwut.tools.dependencies'."""
"""The page of '--help'."""


def promise_list(defined, name):
    """RETURN: list of str, the toolbox that the tool 'name' is in; empty,
    where 'defined', the definitions, have none."""
    return [box for box, spec in defined if name in spec["tools"]]


def _tool_at(tool_db, name, source):
    """RETURN: CTool, the tool 'name' as 'source' defines it; None, where it
    does not."""
    if source == HERE: return tool_db.get(name)
    holder = tool_db.get(source)
    return None if holder is None else holder.held(name)


def doc_of(tool_db, name):
    """RETURN: str, what 'toolbox.conf' says about the tool 'name', on one line,
    wherever it is defined; '' where it says nothing."""
    text = next((tool.doc for tool in [tool_db.get(name)]
                 + [holder.held(name) for holder in tool_db.values()]
                 if tool is not None and tool.doc), "")
    return " ".join(text.split())


def name_tuple_of(tool_db):
    """RETURN: tuple of str, every tool 'toolbox.conf' defines, once: those of
    its top level in its order, then those only held by one."""
    return tuple(dict.fromkeys(
        list(tool_db) + [held.name for tool in tool_db.values()
                         for held in tool.held_tuple]))


def _box_line_list(defined, tool_db):
    """RETURN: list of str, the toolboxes and what each names."""
    line_list = ["TOOLBOXES"]
    for box, spec in defined:
        #  THE TOOLS OF ONE BOX BY WHO PROVIDES THEM: most are one group.
        group_db = {}
        for tool in spec["tools"]:
            group_db.setdefault(spec["host_db"][tool], []).append(tool)
        whole_f = len(group_db) == 1
        line_list.append("    %s%s" % (box, _host_text(next(iter(group_db)))
                                            if whole_f else ""))
        for name_tuple, tool_list in group_db.items():
            head = ("here" if box == HERE else "in %s" % box) \
                   + ("" if whole_f else _host_text(name_tuple))
            line_list += textwrap.wrap("%s: %s" % (head,
                                                   ", ".join(tool_list)),
                                       78, initial_indent=" " * 8,
                                       subsequent_indent=" " * 12)
        if not spec["tools"]: line_list.append("        nothing")
    return line_list


def _host_text(name_tuple):
    """RETURN: str, ", on host 'r1', 'r2'", the hosts 'name_tuple' behind what
    they provide; '', where it is this host alone."""
    if name_tuple == (HERE,): return ""
    return ", on no host" if not name_tuple \
           else ", on host %s" % ", ".join("'%s'" % name
                                           for name in name_tuple)


def _tool_line_list(defined, tool_db, name):
    """RETURN: list of str, the tool 'name': what it is, who promises it, and
    how it is called there."""
    line_list = textwrap.wrap(doc_of(tool_db, name), 78,
                              initial_indent="    %-14s " % name,
                              subsequent_indent=" " * 19) \
                or ["    %s" % name]
    found = promise_list(defined, name)
    if tool_db.get(name) is not None and tool_db[name].jobs is not None:
        line_list.append("%19sjobs: %i" % ("", tool_db[name].jobs))
    if tool_db.get(name) is not None \
       and tool_db[name].namespace_f:
        line_list += textwrap.wrap(
            "holds: " + ", ".join(held.name
                                  for held in tool_db[name].held_tuple), 78,
            initial_indent=" " * 19, subsequent_indent=" " * 23)
        return line_list
    for box in found:
        tool = _tool_at(tool_db, name, box)
        call = "" if tool is None or tool.call is None \
               else ": %s" % tool.call.raw
        line_list.append("%19s%s (%s)%s" % (
            "", box, "here" if box == HERE else "in %s" % box, call))
    if not found: line_list.append("%19sno toolbox promises it" % "")
    return line_list


def main(argv=None, write=None):
    """
    RETURN: E_ExitCode, OK where the page was written; REFUSED where a word
            of the line is not taken; FAULT where 'toolbox.conf' does not read.
    """
    if write is None: write = print
    try:
        hosts_file, argv = hosts_word.split(sys.argv[1:] if argv is None
                                            else argv)
        code, root, name_list, _ = read(argv, "hwut.tools.list", USAGE, HELP,
                                        write)
        if code is not None: return code
        hosts = None if hosts_file is None \
                else hosts_word.read(hosts_file, root)
    except HostsRefused as refusal:
        write("REFUSED: %s" % refusal)
        return E_ExitCode.REFUSED
    tool_db = tool_db_of(root)[0]
    defined = defined_of(root, hosts)
    if not name_list:
        for line in _box_line_list(defined, tool_db): write(line)
        write("")
        write("TOOLS (%s)" % TOOLBOX_CONF_NAME)
    for name in name_list or name_tuple_of(tool_db):
        for line in _tool_line_list(defined, tool_db, name): write(line)
    return E_ExitCode.OK


if __name__ == "__main__":
    sys.exit(guarded("hwut.tools.list", main, sys.argv[1:]))
