#! /usr/bin/env python3
#
# @hwut {
#     title:      "Determination: a wish and a directory become a plan"
#     choices {
#         closure       { requirements: ["engine.orchestrator.plan.dependency_closure"] }
#         deploy        { requirements: ["engine.orchestrator.plan.deploy_node"] }
#         deterministic { requirements: ["engine.orchestrator.plan.deterministic_plan"] }
#         empty         { requirements: ["engine.orchestrator.plan.empty_selection_reported"] }
#         misdep        { requirements: ["engine.orchestrator.plan.misdep_marked"] }
#         pruned        { requirements: ["engine.orchestrator.plan.lone_exclusion_dropped"] }
#         one-file      { requirements: ["engine.orchestrator.plan.one_writer_of_a_file"] }
#         whole         { requirements: ["engine.orchestrator.plan.determined"] }
#         platform      { requirements: ["engine.orchestrator.plan.determined"] }
#     }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: DETERMINATION -- a wish and a directory turned into a plan,
         shown through the canonical print.

CHOICES: whole, closure, pruned, one-file, empty, misdep, deterministic,
         deploy, platform;

DESCRIPTION:

whole    the whole directory: builds, a session, ordering links out of
         'dependency', the collision group as an exclusion set.

closure  a wish naming ONE dependant: what it requires enters the plan
         by implication, marked with the target that required it, and
         the implication runs to a fixed point through a chain.

pruned   a wish naming part of a collision group: a group left with one
         member constrains nothing and is dropped; a group keeping two
         stands.

one-file TWO CASES THAT WRITE ONE FILE MAY NOT RUN AT ONCE (the list of
         errors, D-128): 'output: ["<stdout>", "result.json"]' on a test
         with two choices and on a second test -- one exclusion set of the
         three cases; a file with one writer, and stdout, make none. The
         author states no 'collision'.
         MEASURED before (main 62441451): no exclusion set; two choices
         under '--jobs=2' in a scratch project: one of them 'no-output
         [FAIL]', another one from run to run; with the set: '2 ok', three
         runs of three.

platform (plan/50 PF-2; spec/50 section 3, U-72; plan P-25) THE PLATFORM
         OF A TEST APPLICATION ON ITS TEST NODES: 'place_of(file, choice)'
         handed down, every case carries its answer: what must be launched
         for it, and as its platform the first of these, else its toolbox
         (spec/63 section 5); no 'place_of', no platform ('None'); the
         canonical print is the same either way.
         MEASURED before (07afff0 + bundle 19): a node knew no platform.

empty    a wish matching nothing: an empty plan and a report, not a
         refusal.

misdep   an unsatisfiable case: marked in the plan, its dependant
         likewise, and the ordering link between them stands while a
         link out of the closure is never offered.

deterministic  the same wish on the same directory, determined ten
         times: one print, byte for byte.
______________________________________________________________________________
"""
import os
import sys
from types import SimpleNamespace
import tempfile
from config import HwutRunner                                # noqa: F401

from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.engine.orchestrator.exploration.explorer import explore
from hwut.engine.orchestrator.exploration.task_list_query import \
                                                         CTestTaskListQuery
from hwut.engine.orchestrator.plan.determine import determine
from hwut.engine.orchestrator.plan.printer import print_plan
from hwut.engine.orchestrator.plan.wish import Wish


CONF = ('hwut {\n'
        '    collision:  ["test-net.py", "test-port.py two"]\n'
        '    dependency { "test-b.py":     ["test-a.py one"]\n'
        '                 "test-c.py":     ["test-b.py"]\n'
        '                 "test-lost.py":  ["test-ghost.py"]\n'
        '                 "test-heir.py":  ["test-lost.py"] }\n'
        '}\n')

FILE_DB = {
    "hwut.conf":     CONF,
    "test-a.py":     '# @hwut { title: "A", build { framework: "make", target: "app" }\n'
                     '#        choices: ["one", "two"] }\n',
    "test-b.py":     '# @hwut { title: "B" }\n',
    "test-c.py":     '# @hwut { title: "C" }\n',
    "test-i.py":     '# @hwut { title: "I", interactive: true\n'
                     '#        choices: ["x", "y"] }\n',
    "test-net.py":   '# @hwut { title: "Net" }\n',
    "test-port.py":  '# @hwut { title: "Port", choices: ["one", "two"] }\n',
    "test-lost.py":  '# @hwut { title: "Lost" }\n',
    "test-heir.py":  '# @hwut { title: "Heir" }\n',
}


def banner(label):
    """RETURN: None. Section heading."""
    print()
    print("--- %s ---" % label)


def build_directory():
    """
    RETURN: [0] CTestAppSet  the directory of FILE_DB, explored.
            [1] str          the directory, for the caller to remove.
    """
    directory = tempfile.mkdtemp(prefix="hwut_determine_")
    for name, content in FILE_DB.items():
        with open(os.path.join(directory, name), "w") as fh:
            fh.write(content)
    return explore(directory).app_set, directory


def determined(app_set, wish):
    """RETURN: None. Prints the wish, the reports and the plan."""
    plan, report_list, _refused = determine(app_set,
                                  CTestTaskListQuery(wish))
    print("WISH: %s" % wish)
    for report in report_list:
        print("REPORT: %s" % report)
    print_plan(plan)


def test_whole():
    """RETURN: None. The whole directory."""
    app_set, directory = build_directory()
    try:
        banner("everything the directory offers")
        determined(app_set, Wish())
    finally:
        remove_tree(directory, ignore_errors=True)


def test_platform():
    """RETURN: None. The platform of each application on its TEST nodes."""
    app_set, directory = build_directory()
    try:
        first = sorted(app_set.app_db)[0]
        print_db = {}
        for title, place_of in (
                ("no 'place_of'", None),
                ("'%s' on linux, the others local" % first,
                 lambda file, _choice: SimpleNamespace(
                     name="linux" if file == first else "local",
                     frame_unit_tuple=(),
                     unit_tuple=("rig",) if file == first else ()))):
            plan, _report, _refused = determine(
                app_set, CTestTaskListQuery(Wish()), place_of=place_of)
            banner(title)
            for node in plan:
                if node.kind.name != "TEST": continue
                print("    %-24s %s%s" % (node.name(), node.platform,
                                          "".join(" waits for %s" % name
                                                  for name in node.unit_tuple)))
            line_list = []
            print_plan(plan, line_list.append)
            print_db[title] = line_list
        banner("the canonical print")
        print("    the same with and without: %s"
              % (len({tuple(v) for v in print_db.values()}) == 1))
    finally:
        remove_tree(directory, ignore_errors=True)


def test_closure():
    """RETURN: None. Implication, marked, to a fixed point."""
    app_set, directory = build_directory()
    try:
        banner("'test-b.py' alone: 'test-a.py one' enters by implication")
        determined(app_set, Wish(glob_tuple=("test-b.py",)))

        banner("'test-c.py' alone: the chain runs to its end")
        determined(app_set, Wish(glob_tuple=("test-c.py",)))
    finally:
        remove_tree(directory, ignore_errors=True)


def test_pruned():
    """RETURN: None. A collision group pruned to the plan."""
    app_set, directory = build_directory()
    try:
        banner("both members stand: the group stands")
        determined(app_set, Wish(glob_tuple=("test-net.py",
                                             "test-port.py *")))

        banner("one member stands: the group constrains nothing")
        determined(app_set, Wish(glob_tuple=("test-net.py",)))
    finally:
        remove_tree(directory, ignore_errors=True)


def test_one_file():
    """RETURN: None. The cases that write one extra file: an exclusion set."""
    directory = tempfile.mkdtemp(prefix="hwut_determine_")
    for name, content in (
            ("test-w.py", '# @hwut { title: "W", choices: ["a", "b"]\n'
                          '#        output: ["<stdout>", "result.json"] }\n'),
            ("test-v.py", '# @hwut { title: "V"\n'
                          '#        output: ["<stdout>", "result.json"] }\n'),
            ("test-u.py", '# @hwut { title: "U"\n'
                          '#        output: ["<stdout>", "own.json"] }\n'),
            ("test-t.py", '# @hwut { title: "T", choices: ["a", "b"] }\n')):
        with open(os.path.join(directory, name), "w") as fh:
            fh.write(content)
    try:
        banner("three cases write 'result.json', one writes 'own.json'")
        determined(explore(directory).app_set, Wish())
    finally:
        remove_tree(directory, ignore_errors=True)


def test_empty():
    """RETURN: None. A wish matching nothing."""
    app_set, directory = build_directory()
    try:
        banner("a glob matching nothing")
        determined(app_set, Wish(glob_tuple=("test-*.pt",)))
    finally:
        remove_tree(directory, ignore_errors=True)


def test_misdep():
    """RETURN: None. Unsatisfiable cases in the plan."""
    app_set, directory = build_directory()
    try:
        banner("'test-lost.py' names a target the directory lacks")
        determined(app_set, Wish(glob_tuple=("test-lost.py",
                                             "test-heir.py")))
    finally:
        remove_tree(directory, ignore_errors=True)


DEPLOY_FILE_DB = {
    "hwut.conf":     'hwut { collision: ["test-board.py", "test-other.py"] }\n',
    "test-board.py": '# @hwut { title: "Board", build { framework: "make", target: "app" }\n'
                     '#        deploy: "$( python3 flash.py uut.img )"\n'
                     '#        choices: ["one", "two"] }\n',
    "test-copy.py":  '# @hwut { title: "Copy"\n'
                     '#        deploy { flash: "$( cp app /tmp/x )" } }\n',
    "test-other.py": '# @hwut { title: "Other" }\n',
}


def test_deploy():
    """RETURN: None. An application stating 'deploy': one DEPLOY node,
    the build feeding it, its tests fed by it, the collision covering
    it; an application deploying without a build."""
    directory = tempfile.mkdtemp(prefix="hwut_determine_")
    try:
        for name, content in DEPLOY_FILE_DB.items():
            with open(os.path.join(directory, name), "w") as fh:
                fh.write(content)
        app_set = explore(directory).app_set
        banner("deploy: build ==> deploy ==> tests")
        plan, report_list, _refused = determine(app_set,
                                                CTestTaskListQuery(Wish()))
        for report in report_list:
            print("REPORT: %s" % report)
        print_plan(plan)
        banner("the exclusion covers the deploy")
        for name in ("deploy[test-board.py]", "deploy[test-copy.py]"):
            print("    %-22s %s"
                  % (name, "; ".join("{ %s }" % ", ".join(x.member_tuple)
                                     for x in plan.exclusion_sets_of(name))
                           or "-"))
        banner("stages")
        for node in plan:
            print("    %-26s %s" % (node.name(),
                                    node.provision_stage().name))
    finally:
        remove_tree(directory, ignore_errors=True)


def test_deterministic():
    """RETURN: None. Ten determinations, one print."""
    app_set, directory = build_directory()
    try:
        text_set = set()
        line_list = []
        for _ in range(10):
            plan, _report, _refused = determine(app_set, CTestTaskListQuery(Wish()))
            line_list = []
            print_plan(plan, line_list.append)
            text_set.add("\n".join(line_list))
        banner("ten determinations of one directory")
        print("    distinct prints: %d" % len(text_set))
        print("    lines of the one print: %d" % len(line_list))
    finally:
        remove_tree(directory, ignore_errors=True)


if __name__ == "__main__":
    HwutRunner(sys.argv,
               "Determination: a wish and a directory become a plan;", {
        "whole":         test_whole,
        "closure":       test_closure,
        "pruned":        test_pruned,
        "one-file":      test_one_file,
        "empty":         test_empty,
        "misdep":        test_misdep,
        "deterministic": test_deterministic,
        "deploy":        test_deploy,
        "platform":      test_platform,
    }).run()
