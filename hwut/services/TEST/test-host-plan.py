#! /usr/bin/env python3
#
# @hwut {
#     title:      "The plan of another host is made here: equal to the one that host makes from the wish"
#     choices {
#         equal  { requirements: ["engine.orchestrator.run.host_plan_made_here"] }
#         shares { requirements: ["engine.orchestrator.run.host_plan_made_here"] }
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

CHOICES: equal, shares;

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
    r1 { }
    r3 { }
}
toolboxes { lab: [ "r1" ], rig: [ "r3" ] }
'''
HOSTS_REPORTED = '''hosts {
    r1 { kind: "github.action", runner: "ubuntu-latest" }
    r2 { kind: "github.action", runner: "ubuntu-latest" }
}
toolboxes { lab: [ "r1", "r2" ] }
'''
FRAME = 'hwut {\n    on_entry: "$( true )"\n    on_exit: "$( true )"\n}\n'


def project(hosts, test_tuple):
    """RETURN: str, the root of the project of this page, entered; the tools
    'far' and 'deep' stand on the PATH."""
    before = spread.TOOLS
    spread.TOOLS = before.replace(
        'probe: "hwut-far" }',
        'probe: "hwut-far", launch: "$( true )", alive: "$( true )" }')
    assert spread.TOOLS != before
    try:
        root = spread.project(hosts, test_tuple)
    finally:
        spread.TOOLS = before
    for directory in ("two", "three"):
        if not os.path.isdir(os.path.join(root, directory, "TEST")): continue
        with open(os.path.join(root, directory, "TEST", "hwut.conf"),
                  "w") as handle:
            handle.write(FRAME)
    tool_dir = os.path.join(root, "tools")
    os.makedirs(tool_dir)
    for tool in ("far", "deep"):
        path = os.path.join(tool_dir, "hwut-" + tool)
        with open(path, "w") as handle:
            handle.write("#! /bin/sh\necho %s\n" % tool)
        os.chmod(path, 0o755)
    os.environ["PATH"] = tool_dir + os.pathsep + os.environ["PATH"]
    os.chdir(root)
    return root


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
    project(HOSTS_ONE, tests)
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
                    wish, hosts=handed(order["toolbox_host"],
                                       order["local_absent"]))
        there = plan_of(orchestrate(".", far, here=name))
        a, b  = plan_data.data_of(here), plan_data.data_of(there)
        print("    the plan that %s makes from the wish: nodes %s, links %s, "
              "exclusion sets %s"
              % (name, *("equal" if a[key] == b[key] else "DIFFERENT"
                         for key in ("nodes", "links", "exclusions"))))


def test_shares():
    tests = tuple(test for test in spread.TEST_TUPLE
                  if test[3] == "far" or test[3] is None)
    project(HOSTS_REPORTED, tests)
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


if __name__ == "__main__":
    before = os.getcwd()
    try:
        {"equal": test_equal, "shares": test_shares}[sys.argv[1]]()
    finally:
        root = os.getcwd()
        os.chdir(before)
        if root != before: remove_tree(root, ignore_errors=True)
    print("<hwut-end>")
