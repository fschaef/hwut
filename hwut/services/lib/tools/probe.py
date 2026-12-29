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
    which may fetch an image, and take minutes --, its 'launch', the probes of
    what it holds, its 'shutdown' and 'teardown'. Remote hosts are not asked
    here.

    EXIT 0, all asked answer; 4, one does not: a run would skip the cases that
    need it. What is promised at all: 'hwut.tools.list'."""


def _said(write, name, lacking):
    """RETURN: bool, True where the tool 'name' lacks nothing; writes its
    line, 'lacking' (tuple of str) what its probe misses."""
    write("    %-14s %s" % (name, "ready" if not lacking
                            else "NO ANSWER: %s" % ", ".join(lacking)))
    return not lacking


def _held_ready_f(root, box, tool_db, source, asked_tuple, write):
    """RETURN: bool, True where the tool 'source' of 'tool_db', launched for it
    and shut down again, answers for every one of 'asked_tuple'; a line per
    tool. The places it stands in ('CTool.outer_tuple') are launched around
    it."""
    around_list, down = [], None
    unit = LaunchedTool(tool_db[source], root, asked_tuple=asked_tuple,
                        toolbox=box)
    try:
        for name in tool_db[source].outer_tuple:
            outer = LaunchedTool(tool_db[name], root)
            down  = _down_text(outer, write)
            if down is not None:
                down = "it stands in '%s', which does not start: %s" \
                       % (name, down)
                break
            around_list.append(outer)
        if down is None: down = _down_text(unit, write)
        if down is not None:
            _said(write, source, (down,))
            for name in asked_tuple:
                write("      %-12s not asked" % name)
            return False
        #  THE LAUNCH ASKS NOTHING OF WHAT THE TOOL HOLDS (spec/63 D-61);
        #  this face is there to ask.
        unit.asked()
        _said(write, source, ())
        around_list.append(unit)
        return all([_said(lambda line: write("  " + line), name,
                          unit.lacking_db.get(name, ()))
                    for name in asked_tuple])
    finally:
        for each in reversed(around_list):
            ended = each.ended()
            if not ended.good_f:
                write("    %-14s NOT SHUT DOWN: %s"
                      % (each.name, ended.remedy))


def _down_text(unit, write):
    """RETURN: str, why the LaunchedTool 'unit' does not start; None, where it
    was set up and launched."""
    started = unit.provided(lambda line: write("    " + line))
    if started.good_f: started = unit.launch()
    return None if started.good_f else started.remedy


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
            ready_f = _held_ready_f(root, box, tool_db, source, asked,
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

    def wanted_f(name):
        """RETURN: bool, True where 'name' was asked for, or a namespace that
        it is in."""
        return not name_list or any(name == each or name.startswith(each + ".")
                                    for each in name_list)

    for box, spec in defined:
        ready_f = _box_ready_f(root, box, spec, tool_db,
                               wanted_f, write) and ready_f
    for name in name_list:
        if promise_list(defined, name) or tool_db.get(name) is not None \
           and (tool_db[name].held_tuple or tool_db[name].namespace_f):
            continue
        write("%s: no toolbox promises it" % name)
        ready_f = False
    return E_ExitCode.OK if ready_f else E_ExitCode.INCOMPLETE


if __name__ == "__main__":
    sys.exit(guarded("hwut.tools.probe", main, sys.argv[1:]))
