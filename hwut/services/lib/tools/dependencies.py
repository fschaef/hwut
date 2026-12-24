"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.tools.dependencies' COMMAND LINE (intend/63 H-39): which
         test runs need which tool, which tools a test run needs, and where
         the need is stated -- the language, the directory, the test, the
         choice, a handler. It explores the tree and runs nothing.
______________________________________________________________________________
"""
import sys
from collections import namedtuple

from   ..._exit import E_ExitCode, guarded
from   ._line   import read
from   .list    import name_tuple_of, promise_list
from ....auxiliary.shown_path import shown_path
from ....engine.orchestrator.exploration.task_list import SelectionError
from ....engine.orchestrator.exploration.tools_conf import tool_db_of
from ....engine.orchestrator.plan.toolbox import defined_of
from ....engine.orchestrator.plan.wish import parse_wish

USAGE = "usage: hwut.tools.dependencies [<tool>...] [--runs] [--help]"
HELP = """hwut.tools.dependencies -- which test runs need which tool

    hwut.tools.dependencies             per tool, who needs it, below here
    hwut.tools.dependencies <tool>...   those tools alone
    --runs                              the other way round: per test run, the
                                        tools it needs and where each need is
                                        stated

    A NEED IS STATED ('tools: [ ... ]') by a language of 'HWUT_ROOT/setup.conf',
    by a directory's 'hwut.conf' -- it holds below it --, by a test's header, by
    one of its choices, or by a handler. A run needs the tools of all of them.

    After the tools: those that NOBODY NEEDS below here, and the test runs that
    find NO PLACE, for no toolbox promises a tool they need. A test run is a
    test with one of its choices."""

#  ONE NEED: the tool, who states it, where that stands; 'run' the test run
#  that has it, None for a handler.
CNeed = namedtuple("CNeed", "tool by where run")


def _stated_list(app_set, app, choice, file):
    """RETURN: list of (str, str, str), (tool, who states it, where) of the
    case 'file' 'choice' of the application 'app', beside its directory's."""
    setup = (app_set.directory_spec.language_setup or {}).get(app.language)
    parameters = app.choice_db.get(choice)
    return [(tool, "language", app.language)
            for tool in (() if setup is None else setup.tools)] \
           + [(tool, "test", file)
              for tool in getattr(app.root, "requires", None) or ()] \
           + [(tool, "choice", "%s %s" % (file, choice))
              for tool in getattr(parameters, "requires", None) or ()
              if choice is not None]


def need_list_of(tree_plan):
    """RETURN: list of CNeed, every need of every test run and handler of the
    CTreePlan 'tree_plan', each tool of a run once: the outermost statement
    of it."""
    need_list = []
    for entry in tree_plan:
        spec = entry.app_set.directory_spec
        directory_list = [(tool, "directory", entry.directory)
                          for tool in spec.requires_tuple or ()]
        for file, app in entry.app_set.app_db.items():
            for choice in app.choice_db:
                run = "%s/%s%s" % (entry.directory, file,
                                   "" if choice is None else " %s" % choice)
                seen = {}
                for tool, by, where in directory_list + _stated_list(
                        entry.app_set, app, choice, file):
                    if by in ("test", "choice"):
                        where = "%s/%s" % (entry.directory, where)
                    seen.setdefault(tool, CNeed(tool, by, where, run))
                need_list += seen.values()
        need_list += [CNeed(tool, "handler", "%s %s" % (entry.directory, role),
                            None)
                      for role, handler in (spec.handler_db or {}).items()
                      for tool in handler.tools]
    return need_list


def _write_by_tool(need_list, name_tuple, write):
    """RETURN: None. Per tool of 'name_tuple' that is needed: how many runs
    need it, and per statement of the need how many of them."""
    for name in name_tuple:
        mine = [need for need in need_list if need.tool == name]
        if not mine: continue
        write("%-14s %i run(s)" % (name, sum(1 for n in mine if n.run)))
        count_db = {}
        for need in mine:
            key = (need.by, need.where)
            count_db[key] = count_db.get(key, 0) + (need.run is not None)
        for (by, where), count in count_db.items():
            write("    %-10s %s%s" % (by, where, "" if by == "handler"
                                      else "  (%i)" % count))


def _write_by_run(need_list, wanted_set, write):
    """RETURN: None. Per test run that needs a tool of 'wanted_set': its
    tools and who states each."""
    run_db = {}
    for need in need_list:
        if need.run is not None:
            run_db.setdefault(need.run, []).append(need)
    for run, mine in run_db.items():
        if not any(need.tool in wanted_set for need in mine): continue
        write("%s: %s" % (run, ", ".join("%s (%s)" % (need.tool, need.by)
                                         for need in mine)))


def _write_rest(need_list, known_tuple, defined, write):
    """RETURN: None. The tools nobody needs, and the runs without a place."""
    needed = {need.tool for need in need_list}
    idle   = [name for name in known_tuple
              if name not in needed and promise_list(defined, name)]
    write("NOBODY NEEDS: %s" % (", ".join(idle) or "none"))
    lost = {need.run: need.tool for need in need_list
            if need.run is not None and not promise_list(defined, need.tool)}
    write("NO PLACE: %s" % ("none" if not lost else "%i run(s)" % len(lost)))
    for run, tool in lost.items():
        write("    %s: no toolbox promises '%s'" % (run, tool))


def main(argv=None, write=None):
    """
    RETURN: E_ExitCode, OK where the page was written; REFUSED where a word
            of the line is not taken or the configuration refuses the tree;
            FAULT where 'tools.conf' does not read, or a file below here.
    """
    from ....engine.orchestrator.run.orchestrate import orchestrate
    if write is None: write = print
    code, root, name_list, given = read(
        sys.argv[1:] if argv is None else argv, "hwut.tools.dependencies",
        USAGE, HELP, write, frozenset(("--runs",)))
    if code is not None: return code
    try:
        tree_plan = orchestrate(".", parse_wish([])[0])
    except SelectionError as error:
        write("REFUSED: %s" % shown_path(str(error)))
        return E_ExitCode.REFUSED
    fault_list = list(tree_plan.fault_tuple) \
                 + [fault for entry in tree_plan for fault in entry.fault_tuple]
    for fault in fault_list: write("ERROR %s" % fault)
    need_list   = need_list_of(tree_plan)
    known_tuple = name_tuple_of(tool_db_of(root)[0])
    if given: _write_by_run(need_list, set(name_list or known_tuple), write)
    else:     _write_by_tool(need_list, name_list or known_tuple, write)
    if not name_list: _write_rest(need_list, known_tuple, defined_of(root),
                                  write)
    return E_ExitCode.FAULT if fault_list else E_ExitCode.OK


if __name__ == "__main__":
    sys.exit(guarded("hwut.tools.dependencies", main, sys.argv[1:]))
