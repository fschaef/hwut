#! /usr/bin/env python3
#
# @hwut {
#     title:      "The plan of another host is made here: equal to the one that host makes from the wish"
#     choices {
#         equal  { requirements: ["engine.orchestrator.run.host_plan_made_here"] }
#         shares { requirements: ["engine.orchestrator.run.host_plan_made_here"] }
#         one-place { requirements: ["engine.orchestrator.run.host_plan_made_here"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'CTreePlan.host_plan_of' (intend/82 H-2; spec/63 D-75, E-104: ONE
         PLAN PER HOST, 'local' is one). The orchestrator makes the plan of
         the part of every other host itself; it does not leave it to that
         host to plan again from the wish.

THE PROJECT   that of 'spread.py', and: the tool 'far' of the toolbox 'lab'
              is LAUNCHED (it has a 'launch'), 'two/TEST' and 'three/TEST'
              have a frame, and 'three/TEST' has a case on each of two hosts.

CHOICES: equal, shares, one-place;

equal    the hosts file puts 'lab' on r1 and 'rig' on r3. The plan of
         'local', and the plan MADE HERE for r1 and for r3: every node with
         its rank, its platform and what is launched for it -- the frame of
         'three/TEST' stands in both, the steps of 'far' in the plan of r1
         alone and in none of 'local'. Then THE PLAN THAT THE HOST MAKES
         TODAY, from the wish and on its own tools (the tools stand on this
         machine's PATH for it): its nodes, links and exclusion sets are
         those of the plan made here.
         MEASURED before (main dbec2757): no plan of another host existed
         here -- its part was a list of (test, choice).
shares   'lab' on r1 and r2, which answer by a report: the plan made here
         for the SHARE of each ('host_plan_of(name, case_tuple)') -- the
         cases of 'lab' are in one of the two and in no other; what
         'dependency' ties stays in one plan, with its link.
one-place  ONE PLANNER for 'hwut.plan' and 'hwut.run' (plan/README section
         14): who calls each step of planning, read from hwut's sources, the
         test directories aside. A face that plans calls 'orchestrate' and
         'plan_made_of' and no step below them.
______________________________________________________________________________
"""
import dataclasses
import os
import sys

import config                                                    # noqa: F401
import spread

from hwut.auxiliary.remove_tree                         import remove_tree
from hwut.engine.orchestrator.exploration.hosts_conf    import handed
from hwut.engine.orchestrator.plan                      import plan_data
from hwut.engine.orchestrator.plan.form                 import E_TaskKind
from hwut.engine.orchestrator.plan.run_plan             import run_plan_of
from hwut.engine.orchestrator.plan.wish                 import parse_wish
from hwut.engine.orchestrator.run.orchestrate           import orchestrate
from hwut.engine.orchestrator.run.strategy              import E_RunStrategy
from hwut.services.lib                                  import hosts_word

HOSTS_ONE = '''hosts {
    r1 { provides: [ "lab" ] }
    r3 { provides: [ "rig" ] }
}
'''
HOSTS_REPORTED = '''hosts {
    r1 { kind: "github.action", runner: "ubuntu-latest", provides: [ "lab" ] }
    r2 { kind: "github.action", runner: "ubuntu-latest", provides: [ "lab" ] }
}
'''

def plan_of(tree_plan):
    """RETURN: CTestPlan, the run plan of 'tree_plan' in the tree's own
    order: no duration of a machine enters."""
    return run_plan_of(tree_plan, E_RunStrategy.LINEAR, lambda directory: {})


def shown(title, plan):
    """RETURN: None. The nodes of 'plan' under 'title': rank, kind, where,
    name, platform, what is launched for it."""
    print("--- %s: %i node(s), %i link(s)"
          % (title, len(plan), len(plan.link_tuple)))
    for node in plan:
        print("    %2i %-8s %-11s %-14s %-6s %s"
              % (node.rank, node.kind.name, node.directory or "-",
                 node.name(), node.platform or "-",
                 ", ".join(node.unit_tuple) or "-"))


def test_equal():
    tests = tuple(test for test in spread.TEST_TUPLE if test[3] != "lost")
    spread.framed_project(HOSTS_ONE, tests)
    wish, _rest = parse_wish([])
    near = dataclasses.replace(wish, hosts=hosts_word.read("ci.conf", "."))
    tree_plan = orchestrate(".", near)
    shown("local", plan_of(tree_plan))
    for name, _host, _case_tuple, order in tree_plan.host_part_tuple:
        here = plan_of(tree_plan.host_plan_of(name))
        shown("made here for %s" % name, here)
        #  WHAT THE DAEMON OF THAT HOST DOES TODAY: handed the hosts and
        #  the wish, it determines again, on its own tools.
        far   = dataclasses.replace(
                    wish, hosts=handed(name, order["provides"]))
        there = plan_of(orchestrate(".", far, here=name))
        a, b  = plan_data.data_of(here), plan_data.data_of(there)
        print("    the plan that %s makes from the wish: nodes %s, links %s, "
              "exclusion sets %s"
              % (name, *("equal" if a[key] == b[key] else "DIFFERENT"
                         for key in ("nodes", "links", "exclusions"))))


def test_shares():
    tests = tuple(test for test in spread.TEST_TUPLE
                  if test[3] == "lab.far" or test[3] is None)
    spread.framed_project(HOSTS_REPORTED, tests)
    wish, _rest = parse_wish([])
    near = dataclasses.replace(wish, hosts=hosts_word.read("ci.conf", "."))
    tree_plan = orchestrate(".", near)
    seen_db = {}
    for share in tree_plan.share_tuple:
        plan = plan_of(tree_plan.host_plan_of(share.host, share.case_tuple))
        shown("made here for the share of %s" % share.host, plan)
        for link in plan.link_tuple:
            if isinstance(link.source, tuple) and "test-b.sh" in link.target:
                print("    link: %s -> %s" % (link.source[1], link.target[1]))
        for node in plan:
            if node.kind is E_TaskKind.TEST:
                seen_db.setdefault(node.key(), []).append(share.host)
    print("--- the cases of 'lab': %i, each in the plan of one host: %s"
          % (len(seen_db),
             "yes" if all(len(host_list) == 1
                          for host_list in seen_db.values()) else "NO"))


def test_one_place():
    """RETURN: None. Prints per step of planning the functions that call it:
    'file: function', in hwut's own sources."""
    import ast
    from hwut.services import plan
    top      = os.path.dirname(os.path.dirname(os.path.abspath(plan.__file__)))
    step_db  = {name: set() for name in ("orchestrate", "plan_made_of",
                                         "determine_tree", "share_tuple_of",
                                         "run_plan_of")}
    for part in ("engine", "services"):
        for directory, name_list, file_list in os.walk(
                                                  os.path.join(top, part)):
            name_list[:] = sorted(set(name_list) - {"TEST", "__pycache__"})
            for name in file_list:
                if not name.endswith(".py"): continue
                path = os.path.join(directory, name)
                with open(path, encoding="utf-8") as handle:
                    tree = ast.parse(handle.read())
                said = os.path.relpath(path, top).replace(os.sep, "/")
                _callers_noted(tree, said, "", step_db)
    for step, caller_set in step_db.items():
        print("%s, called by" % step)
        for caller in sorted(caller_set): print("    %s" % caller)


def _callers_noted(node, path, function, step_db):
    """RETURN: None. Enters into 'step_db' every function below 'node' that
    calls one of its steps, as 'path: function'."""
    import ast
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        function = node.name
    if isinstance(node, ast.Call):
        name = getattr(node.func, "id", getattr(node.func, "attr", None))
        if name in step_db: step_db[name].add("%s: %s" % (path, function))
    for child in ast.iter_child_nodes(node):
        _callers_noted(child, path, function, step_db)


if __name__ == "__main__":
    before = os.getcwd()
    try:
        {"equal": test_equal, "shares": test_shares,
         "one-place": test_one_place}[sys.argv[1]]()
    finally:
        root = os.getcwd()
        os.chdir(before)
        if root != before: remove_tree(root, ignore_errors=True)
    print("<hwut-end>")
