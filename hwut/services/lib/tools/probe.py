"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.tools.probe' COMMAND LINE (intend/63 H-39): what stands
         ready NOW. Every promised tool is asked by its 'probe:'; a tool that
         holds others is launched, the held ones are asked in it, and it is
         shut down again -- by the module that launches it for a run
         ('engine/platforms/launched_tool.py').
______________________________________________________________________________
"""
import sys

from   ..._exit import E_ExitCode, guarded
from   ._line   import read
from   .list    import promise_list
from ....engine.orchestrator.exploration.tools_conf import HERE, tool_db_of
from ....engine.orchestrator.plan.toolbox import defined_of, lacking_of
from ....engine.platforms import LaunchedTool

USAGE = "usage: hwut.tools.probe [<tool>...] [--help]"
HELP = """hwut.tools.probe -- which of the promised tools answer now

    hwut.tools.probe            every tool that a toolbox promises
    hwut.tools.probe <tool>...  those alone; a tool that holds others stands
                                for all it holds

    Per toolbox, each tool: 'ready', or 'NO ANSWER' and what its probe misses.
    A TOOL THAT HOLDS OTHERS IS STARTED for it, as for a run: its 'setup' --
    which may build an image, and take minutes --, its 'launch', the probes of
    what it holds, its 'shutdown'. Boards and remote hosts are not asked here.

    EXIT 0, all asked answer; 4, one does not: a run would skip the cases that
    need it. What is promised at all: 'hwut.tools.list'."""


def _said(write, name, lacking):
    """RETURN: bool, True where the tool 'name' lacks nothing; writes its
    line, 'lacking' (tuple of str) what its probe misses."""
    write("    %-14s %s" % (name, "ready" if not lacking
                            else "NO ANSWER: %s" % ", ".join(lacking)))
    return not lacking


def _held_ready_f(root, box, tool, asked_tuple, write):
    """RETURN: bool, True where the tool 'tool', launched for it and shut
    down again, answers for every one of 'asked_tuple'; a line per tool."""
    unit = LaunchedTool(tool, root, lambda: lacking_of(tool.name, root),
                        asked_tuple, toolbox=box)
    started = unit.provided(lambda line: write("    " + line))
    if started.good_f: started = unit.launch()
    if not _said(write, tool.name, () if started.good_f
                                   else (started.remedy,)):
        for name in asked_tuple:
            write("      %-12s not asked" % name)
        return False
    try:
        ready_list = [_said(lambda line: write("  " + line), name,
                            unit.lacking_db.get(name, ()))
                      for name in asked_tuple]
    finally:
        ended = unit.shutdown()
    if not ended.good_f:
        write("    %-14s NOT SHUT DOWN: %s" % (tool.name, ended.remedy))
    return all(ready_list)


def _box_ready_f(root, box, spec, tool_db, wanted_f, write):
    """RETURN: bool, True where every tool that 'wanted_f' takes of the
    toolbox 'box', whose entry is 'spec', answers; a line per tool."""
    ask_list = [(source, tuple(name for name in tool_tuple
                               if wanted_f(name) or wanted_f(source)))
                for source, tool_tuple in spec["source_tuple"]]
    ready_f  = True
    if any(asked for _, asked in ask_list): write(box)
    for source, asked in ask_list:
        if not asked: continue
        if source == HERE:
            for name in asked:
                ready_f = _said(write, name, lacking_of(name, root)) \
                          and ready_f
        else:
            ready_f = _held_ready_f(root, box, tool_db[source], asked,
                                    write) and ready_f
    return ready_f


def main(argv=None, write=None):
    """
    RETURN: E_ExitCode, OK where every tool asked answers; INCOMPLETE where
            one does not, or no toolbox promises it; REFUSED and FAULT as
            'hwut.tools.list'.
    """
    if write is None: write = print
    code, root, name_list, _ = read(sys.argv[1:] if argv is None else argv,
                                    "hwut.tools.probe", USAGE, HELP, write)
    if code is not None: return code
    tool_db = tool_db_of(root)[0]
    defined = defined_of(root)
    ready_f = True
    for box, spec in defined:
        if "source_tuple" not in spec:
            write("%s\n    not asked: a %s" % (box, spec.get("kind")))
            continue
        ready_f = _box_ready_f(root, box, spec, tool_db,
                               lambda name: not name_list
                                            or name in name_list,
                               write) and ready_f
    for name in name_list:
        if promise_list(defined, name) or tool_db.get(name) is not None \
           and tool_db[name].held_tuple: continue
        write("%s: no toolbox promises it" % name)
        ready_f = False
    return E_ExitCode.OK if ready_f else E_ExitCode.INCOMPLETE


if __name__ == "__main__":
    sys.exit(guarded("hwut.tools.probe", main, sys.argv[1:]))
