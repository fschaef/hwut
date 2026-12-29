#! /usr/bin/env python3
#
# @hwut {
#     title:      "Run plan: one plan for the run, frame, ranks, linear"
#     choices {
#         joined { requirements: ["engine.orchestrator.plan.tree_plan", "engine.orchestrator.plan.node_kinds"] }
#         ranks  { requirements: ["engine.orchestrator.plan.deterministic_plan"] }
#         linear { requirements: ["engine.orchestrator.plan.deterministic_plan"] }
#         steps  { requirements: ["engine.orchestrator.plan.tree_plan", "engine.orchestrator.plan.node_kinds"] }
#         nested { requirements: ["engine.orchestrator.plan.tree_plan", "engine.orchestrator.plan.node_kinds"] }
#     }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE RUN PLAN (spec/49 sections 3, 4; U-45, U-46, U-56, U-68) --
         the directories' plans joined into ONE, the frame as FRAME
         nodes on ordering links, every node ranked, and 'linear' by
         injected links.

CHOICES: joined, ranks, linear, steps, nested;

DESCRIPTION:

The tree: 'alpha' with a frame, a build, a dependency and an exclusion
set; 'beta' without a frame, holding an application of the same name
as one of alpha's; 'delta' with 'on_exit' alone; 'gamma' whose
selection is empty.

joined   the nodes in plan order with their keys, the links, the
         exclusion sets: the frame around its directory's nodes, no
         FRAME node where the directory holds no node (C-3), one name
         in two directories.

ranks    'big chunk first' over stated durations: the application
         weighing most first, its choices together, the unmeasured
         last; WHAT A NODE WAITS FOR IS RANKED BEFORE IT (P-23): the
         build before the test it serves, the test another is ordered
         after before that one; 'on_entry' ranked just before its
         directory's first node, 'on_exit' just after its last. And
         the flow those ranks give at one job: the admissible node of
         lowest rank, step by step -- 'test-b.py', the heaviest (5000
         ms), starts as soon as its frame, the build and the test it
         is ordered after have gone.
         MEASURED 2026-12-06 on 07afff0, before the per-directory
         'Scheduler' went: over the 72 directory plans of hwut's own
         tree, four traces each, both criteria records, 22768
         placements -- the rank by the SORT ALONE chooses what
         'Scheduler._selected' chose, step by step, without exception.
         MEASURED 2026-12-07 with that sort alone on this page:
         'test-b.py' started SEVENTH of ten, behind the measured tests
         of the other directories: its build had no duration and
         ranked last.

steps    THE PLATFORMS' STEPS (spec/50 section 4; plan/50 PF-3, P-D9 ..
         P-D12): beta's applications on 'linux', the others on 'local'.
         check[linux], start-tests, setup[linux], launch[linux 1],
         shutdown[linux 1] ranked FIRST (D-7); check -> start-tests,
         check ==> setup ==> launch ==> beta's tests (and shutdown);
         start-tests ==> every other node; beta's tests -> shutdown. A
         check that fails takes its own platform alone (run O-59:
         'check ==> start-tests ==> setup' before). The flow at one
         job: the check and the gate, the setup and launch at once,
         then the rest; shutdown after beta's last test. No platform
         other than 'local': no step at all.
         MEASURED before (07afff0 + bundle 22): setup in 'orchestrate',
         launch in 'orchestrator()', shutdown at the run's end -- none
         of them in the plan.

nested   A PLACE INSIDE ANOTHER (intend/85 law 19; spec/85 5.2): 'lab.dev' is
         asked, set up and launched once 'lab' stands, and is gone before
         'lab' goes; the tests that need neither do not wait for it. The
         links between the two, and the order at one job. MEASURED before
         (main 2d6c835a): two chains without a link, both launched at once.

linear   the links 'linear' injects and the one flow they leave: at
         every step exactly ONE node is admissible; directories in name
         order, name order inside, the frame included; no trace is
         read (the durations stated under 'ranks' change nothing).
______________________________________________________________________________
"""
import os
import sys
import tempfile
from dataclasses import replace
from config import HwutRunner                                # noqa: F401

from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.engine.orchestrator.exploration.tree_explorer import explore_tree
from hwut.support.test_writing.python.script_runner import tree_boundary  # noqa: E402
from hwut.engine.orchestrator.plan.form     import CTestPlan, E_LinkKind
from hwut.engine.orchestrator.plan.run_plan import (platform_step_of,
                                                    run_plan_of)
from hwut.engine.orchestrator.plan.tree     import determine_tree
from hwut.engine.orchestrator.plan.wish     import Wish
from hwut.engine.orchestrator.run.strategy  import E_RunStrategy


DURATION_DB = {
    "alpha/TEST": {"test-a.py one": 300.0, "test-a.py two": 400.0,
                   "test-b.py": 5000.0},
    "beta/TEST":  {"test-a.py": 900.0, "test-z.py": 100.0},
    "delta/TEST": {},
}


def banner(label):
    """RETURN: None. Section heading."""
    print()
    print("--- %s ---" % label)


def tree_plan_of():
    """
    RETURN: [0] CTreePlan  the determined tree: alpha, beta, delta,
                           gamma.
            [1] str        the root, for the caller to remove.
    """
    root = tempfile.mkdtemp(prefix="hwut_runplan_")
    tree_boundary(root)
    file_db = {
        "alpha/TEST/hwut.conf":
            'hwut {\n'
            '    on_entry: "$( ./setup.sh )"\n'
            '    on_exit:  "$( ./clean.sh )"\n'
            '    dependency { "test-b.py": ["test-a.py one"] }\n'
            '    collision:  ["test-a.py two", "test-b.py"]\n'
            '}\n',
        "alpha/TEST/test-a.py":
            '# @hwut { title: "A", build { framework: "make", target: "app" }\n'
            '#         choices: ["one", "two"] }\n',
        "alpha/TEST/test-b.py":  '# @hwut { title: "B" }\n',
        "beta/TEST/test-a.py":   '# @hwut { title: "A of beta" }\n',
        "beta/TEST/test-z.py":   '# @hwut { title: "Z" }\n',
        "delta/TEST/hwut.conf":  'hwut { on_exit: "$( ./clean.sh )" }\n',
        "delta/TEST/test-d.py":  '# @hwut { title: "D" }\n',
        "gamma/TEST/hwut.conf":  'hwut { on_entry: "$( ./setup.sh )" }\n',
        "gamma/TEST/helper.py":  '# no test\n',
        "alpha/TEST/GOOD/test-a.py--one.txt": "",
        "alpha/TEST/GOOD/test-a.py--two.txt": "",
        "alpha/TEST/GOOD/test-b.py.txt":      "",
        "beta/TEST/GOOD/test-a.py.txt":       "",
        "beta/TEST/GOOD/test-z.py.txt":       "",
        "delta/TEST/GOOD/test-d.py.txt":      "",
    }
    for relative, content in file_db.items():
        path = os.path.join(root, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as _fh:
            _fh.write(content)
    return determine_tree(explore_tree(root), Wish()), root


def spelt(key):
    """RETURN: str, 'directory: name'; a platform's step, which serves
    the tree, by its name alone."""
    return key if isinstance(key, str) else "%s: %s" % key


def print_nodes(plan):
    """RETURN: None. The nodes in plan order: rank, kind, key."""
    for node in plan:
        print("    rank %2i  %-7s %s" % (node.rank, node.kind.name,
                                         spelt(node.key())))


def print_links(link_list):
    """RETURN: None. The links, as the plan holds them."""
    for link in link_list:
        arrow = "->" if link.kind is E_LinkKind.ORDERING else "==>"
        print("    %s %s %s" % (spelt(link.source), arrow,
                                spelt(link.target)))


def flow_of(plan):
    """
    RETURN: list of (key, int), the flow at ONE job with every node
            ending good: the admissible node of lowest rank, step by
            step, and how many nodes were admissible at that step.
    """
    state = {node.key(): ("MISDEP" if node.misdep_f else "PENDING")
             for node in plan}

    def ready_f(node):
        key = node.key()
        return state[key] == "PENDING" \
               and all(state[source] != "PENDING"
                       for source in plan.before_db.get(key, ())) \
               and all(state[source] == "GOOD"
                       for source in plan.supporter_db.get(key, ()))

    flow = []
    while any(value == "PENDING" for value in state.values()):
        ready_list = [node for node in plan if ready_f(node)]
        node = min(ready_list, key=lambda node: node.rank)
        state[node.key()] = "GOOD"
        flow.append((node.key(), len(ready_list)))
    return flow


def duration_db_of(directory):
    """RETURN: dict, the stated durations of 'directory'."""
    return DURATION_DB.get(directory, {})


def test_joined():
    """RETURN: None. The joined plan: nodes, links, exclusion sets."""
    tree_plan, root = tree_plan_of()
    try:
        banner("the directories of the tree plan, and their frames")
        for entry in tree_plan:
            print("    %-11s nodes %i  on_entry %r  on_exit %r"
                  % (entry.directory, len(entry.plan), entry.on_entry,
                     entry.on_exit))
        plan = run_plan_of(tree_plan, E_RunStrategy.BIG_CHUNK_FIRST,
                           lambda directory: {})
        banner("the nodes of the run plan, plan order")
        for node in plan:
            print("    %-7s %s" % (node.kind.name, spelt(node.key())))
        banner("the links")
        print_links(plan.link_tuple)
        banner("the exclusion sets")
        for exclusion in plan.exclusion_tuple:
            print("    %s: %s" % (exclusion.directory,
                                  list(exclusion.member_tuple)))
        for node in plan:
            set_n = len(plan.exclusion_sets_of(node.key()))
            if set_n: print("        covers %s" % spelt(node.key()))
    finally:
        remove_tree(root, ignore_errors=True)


def test_ranks():
    """RETURN: None. 'big chunk first': ranks and the flow at one job."""
    tree_plan, root = tree_plan_of()
    try:
        banner("the stated durations [ms]")
        for directory in sorted(DURATION_DB):
            for name, duration in sorted(DURATION_DB[directory].items()):
                print("    %s: %-14s %6.0f" % (directory, name, duration))
        plan = run_plan_of(tree_plan, E_RunStrategy.BIG_CHUNK_FIRST,
                           duration_db_of)
        banner("big chunk first: the ranks")
        print_nodes(plan)
        banner("no link is injected")
        bare = run_plan_of(tree_plan, E_RunStrategy.BIG_CHUNK_FIRST,
                           lambda directory: {})
        print("    links with durations %i, without %i"
              % (len(plan.link_tuple), len(bare.link_tuple)))
        banner("the flow at one job: lowest rank of the admissible")
        for key, ready_n in flow_of(plan):
            print("    %-36s (of %i admissible)" % (spelt(key), ready_n))
    finally:
        remove_tree(root, ignore_errors=True)


def test_linear():
    """RETURN: None. 'linear': the injected links, the one flow."""
    tree_plan, root = tree_plan_of()
    try:
        asked = []

        def traced(directory):
            asked.append(directory)
            return duration_db_of(directory)

        plan  = run_plan_of(tree_plan, E_RunStrategy.LINEAR, traced)
        bare  = run_plan_of(tree_plan, E_RunStrategy.BIG_CHUNK_FIRST,
                            lambda directory: {})
        banner("linear: the ranks")
        print_nodes(plan)
        banner("the links 'linear' injected")
        standing = set((link.kind, link.source, link.target)
                       for link in bare.link_tuple)
        print_links([link for link in plan.link_tuple
                     if (link.kind, link.source, link.target)
                        not in standing])
        banner("the one flow")
        flow = flow_of(plan)
        for key, ready_n in flow:
            print("    %-36s (of %i admissible)" % (spelt(key), ready_n))
        print("    more than one admissible at any step: %s"
              % any(ready_n != 1 for _, ready_n in flow))
        banner("no trace is read")
        print("    directories asked for durations: %s" % asked)
    finally:
        remove_tree(root, ignore_errors=True)


class Stand:
    """A platform as the run plan sees it: its name."""
    def __init__(self, name):
        """RETURN: None. The name kept."""
        self.name = name


def test_steps():
    """RETURN: None. The platforms' steps in the run plan."""
    tree_plan, root = tree_plan_of()
    try:
        bare = run_plan_of(tree_plan, E_RunStrategy.BIG_CHUNK_FIRST,
                           duration_db_of)
        on_linux = replace(tree_plan, platform_tuple=(Stand("linux"),),
                           entry_tuple=tuple(
            replace(entry, plan=type(entry.plan)(
                [replace(node, platform="linux",
                         unit_tuple=("linux",))
                 if entry.directory == "beta/TEST" else node
                 for node in entry.plan],
                entry.plan.link_tuple, entry.plan.exclusion_tuple))
            for entry in tree_plan))
        plan = run_plan_of(on_linux, E_RunStrategy.BIG_CHUNK_FIRST,
                           duration_db_of)
        banner("beta on linux: the ranks")
        print_nodes(plan)
        banner("the links of the steps")
        standing = set((link.kind, link.source, link.target)
                       for link in bare.link_tuple)
        print_links([link for link in plan.link_tuple
                     if (link.kind, link.source, link.target)
                        not in standing])
        banner("the flow at one job")
        for key, ready_n in flow_of(plan):
            print("    %-36s (of %i admissible)" % (spelt(key), ready_n))
        banner("'local' alone")
        print("    steps: %s" % [node.name() for node in bare
                                 if node.directory is None])
    finally:
        remove_tree(root, ignore_errors=True)


def test_nested():
    """RETURN: None. A place inside another: the links of their steps."""
    def of(key):
        """RETURN: str, whose step 'key' is: 'launch[lab 1]' -> 'lab'."""
        return key.partition("[")[2].split(" ")[0].rstrip("]")

    for title, name_tuple, teardown_set in (
            ("'lab.dev' stands in 'lab'", ("lab", "lab.dev"), ()),
            ("'lab.dev' has a teardown", ("lab", "lab.dev"), ("lab.dev",)),
            ("named the other way round", ("lab.dev", "lab"), ()),
            ("three deep, the one between without a life",
             ("a", "a.b.c"), ()),
            ("'lab' and 'labor.dev' have nothing to do with each other",
             ("lab", "labor.dev"), ())):
        banner(title)
        step_list, link_list = platform_step_of(name_tuple, [], [],
                                                frozenset(teardown_set))
        plan = CTestPlan([replace(node, rank=i)
                          for i, node in enumerate(step_list)], link_list, [])
        print_links([link for link in link_list
                     if of(link.source) != of(link.target)])
        print("    one after the other:")
        for key, _ready_n in flow_of(plan): print("        %s" % spelt(key))


if __name__ == "__main__":
    HwutRunner(sys.argv,
               "Run plan: one plan for the run, frame, ranks, linear;", {
        "joined": test_joined,
        "ranks":  test_ranks,
        "linear": test_linear,
        "steps":  test_steps,
        "nested": test_nested,
    }).run()
