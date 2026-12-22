#! /usr/bin/env python3
#
# @hwut {
#     title:      "Plan form: nodes, links, exclusions, laws at the door"
#     choices {
#         closure { requirements: ["engine.orchestrator.plan.misdep_marked", "engine.orchestrator.plan.construction_laws"] }
#         derived { requirements: ["engine.orchestrator.plan.derived_tables"] }
#         nodes   { requirements: ["engine.orchestrator.plan.node_kinds"] }
#         refused { requirements: ["engine.orchestrator.plan.construction_laws"] }
#         run-plan { requirements: ["engine.orchestrator.plan.construction_laws", "engine.orchestrator.plan.node_kinds"] }
#         stage   { requirements: ["engine.orchestrator.plan.provision_stage"] }
#     }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE FORM -- nodes, links, exclusion sets, and the construction
         laws of 'CTestPlan'.

CHOICES: nodes, derived, refused, closure, run-plan;

DESCRIPTION:

nodes    the three node kinds, their names, and the annotations a TEST
         node carries: '[MISDEP]', provenance, 'implied_by'.

derived  the tables 'CTestPlan' derives at construction: before_db,
         supports_db, supporter_db; and 'exclusion_sets_of'.

refused  every construction law, violated one at a time: the plan never
         comes into being, the message names the offender.

closure  the R-35 closure asserted by the form: an ordering link may
         leave a [MISDEP] node for a [MISDEP] node alone; and a cycle
         in the ordering links is refused, naming its members.

run-plan the form as THE RUN PLAN uses it (spec/49, 2026-12-06): a node
         carries its directory and its key is (directory, name); the
         FRAME node; an ordering link may join any two nodes (law iii
         widened); every node ranked or none, no rank twice (law ix);
         no SUPPORTS link across directories (law x); an exclusion set
         covers its own directory alone.
         MEASURED before (07afff0): an ordering link ending at a BUILD
         node was refused ("both ends must be TEST nodes"); the choice
         'refused' showed it and shows the widened law now.
______________________________________________________________________________
"""
import sys
from config import HwutRunner                                # noqa: F401

from hwut.engine.orchestrator.plan.form import (E_ProvisionStage,
                                                CExclusionSet, CPlanLink,
                                               CTask, CTestPlan,
                                               E_LinkKind, E_TaskKind,
                                               E_Provenance)


def banner(label):
    """RETURN: None. Section heading."""
    print()
    print("--- %s ---" % label)


def small_plan():
    """
    RETURN: CTestPlan, the standing example: two applications, one
            build, one living (interactive) application, one implied
            case, one [MISDEP] pair, one exclusion set.
    """
    node_list = [
        CTask.build("make"),
        CTask.test("test-a.py", "one"),
        CTask.test("test-a.py", "two"),
        CTask.test("test-i.py", "x", living_f=True),
        CTask.test("test-i.py", "y", living_f=True),
        CTask.test("test-b.py", None,
                       provenance = E_Provenance.IMPLIED,
                       implied_by = "test-a.py one"),
        CTask.test("test-c.py", None, misdep_f=True),
        CTask.test("test-d.py", None, misdep_f=True),
    ]
    link_list = [
        CPlanLink(E_LinkKind.ORDERING, "test-b.py",    "test-a.py one"),
        CPlanLink(E_LinkKind.ORDERING, "test-c.py",    "test-d.py"),
        CPlanLink(E_LinkKind.SUPPORTS, "build[make]",  "test-a.py one"),
        CPlanLink(E_LinkKind.SUPPORTS, "build[make]",  "test-a.py two"),
    ]
    exclusion_list = [
        CExclusionSet(("test-a.py", "test-i.py x")),
    ]
    return CTestPlan(node_list, link_list, exclusion_list)


def test_nodes():
    """RETURN: None. The three kinds, names and annotations."""
    banner("names, one per kind")
    for node in (CTask.test("t.py", "one"),
                 CTask.test("t.py", None),
                 CTask.build("make all"),
                 CTask.deploy("t.py"),
                 CTask.frame("d/TEST", "on_entry", "true")):
        print("    %-20s %s" % (node.name(), node.kind.name))

    banner("a LIVING application: no node for its process (W-4)")
    from dataclasses import replace
    for node in (CTask.test("i.py", "x", living_f=True),
                 replace(CTask.test("i.py", "y", living_f=True),
                         directory="d/TEST"),
                 replace(CTask.test("t.py", "one"),
                         directory="d/TEST"),
                 replace(CTask.build("make"), directory="d/TEST")):
        print("    %-6s %-12s living_f=%-5s chunk_key=%s"
              % (node.kind.name, node.name(), node.living_f,
                 node.chunk_key()))
    print("    kinds: %s" % ", ".join(kind.name for kind in E_TaskKind))

    banner("the TEST node's annotations")
    named   = CTask.test("t.py", "one")
    implied = CTask.test("u.py", None,
                             provenance = E_Provenance.IMPLIED,
                             implied_by = "t.py one")
    misdep  = CTask.test("v.py", None, misdep_f=True)
    for node in (named, implied, misdep):
        print("    %-10s provenance=%-8s implied_by=%-10s misdep_f=%s"
              % (node.name(), node.provenance.name,
                 node.implied_by, node.misdep_f))

    banner("provenance and implied_by contradict: refused")
    try:
        CTask.test("t.py", "one", implied_by="u.py")
    except AssertionError as error:
        print("REFUSED: %s" % error)
    try:
        CTask.test("t.py", "one",
                       provenance=E_Provenance.IMPLIED)
    except AssertionError as error:
        print("REFUSED: %s" % error)


def test_derived():
    """RETURN: None. The derived tables of the standing example."""
    plan = small_plan()
    banner("the plan")
    print("%d node(s):" % len(plan))
    for node in plan:
        print("    %s" % node.name())

    banner("before_db")
    for name in sorted(plan.before_db):
        print("    %-16s <- %s"
              % (name, ", ".join(plan.before_db[name])))

    banner("supports_db")
    for name in sorted(plan.supports_db):
        print("    %-20s ==> %s"
              % (name, ", ".join(plan.supports_db[name])))

    banner("supporter_db")
    for name in sorted(plan.supporter_db):
        print("    %-16s <== %s"
              % (name, ", ".join(plan.supporter_db[name])))

    banner("exclusion_sets_of")
    for name in ("test-a.py one", "test-a.py two", "test-i.py x",
                 "test-i.py y", "build[make]", "no-such-node"):
        set_list = plan.exclusion_sets_of(name)
        text = "; ".join("{ %s }" % ", ".join(x.member_tuple)
                         for x in set_list) or "-"
        print("    %-16s %s" % (name, text))


def test_refused():
    """RETURN: None. Every construction law, violated one at a time."""
    a   = CTask.test("a.py", "one")
    b   = CTask.test("b.py", None)
    mk  = CTask.build("make")

    def refused(label, node_list, link_list=(), exclusion_list=()):
        banner(label)
        try:
            CTestPlan(node_list, link_list, exclusion_list)
            print("NOT REFUSED -- a law is broken")
        except AssertionError as error:
            print("REFUSED: %s" % error)

    refused("two nodes of one name",
            [a, CTask.test("a.py", "one")])
    refused("a link source naming no node",
            [a], [CPlanLink(E_LinkKind.ORDERING, "ghost.py", "a.py one")])
    refused("a link target naming no node",
            [a], [CPlanLink(E_LinkKind.ORDERING, "a.py one", "ghost.py")])
    banner("an ordering link whose end is a BUILD node: law (iii) "
           "widened, it stands")
    plan = CTestPlan([a, mk], [CPlanLink(E_LinkKind.ORDERING,
                                         "build[make]", "a.py one")])
    print("before_db: %s" % plan.before_db)
    refused("a supports link whose source is a TEST node",
            [a, b],
            [CPlanLink(E_LinkKind.SUPPORTS, "b.py", "a.py one")])
    refused("a supports link whose target is a BUILD node",
            [a, mk],
            [CPlanLink(E_LinkKind.SUPPORTS, "build[make]", "build[make]")])
    dep = CTask.deploy("a.py")
    refused("a deploy supporting a choice of another file",
            [CTask.test("b.py", "one"), dep],
            [CPlanLink(E_LinkKind.SUPPORTS, "deploy[a.py]", "b.py one")])
    refused("a deploy supporting a deploy",
            [dep, CTask.deploy("b.py")],
            [CPlanLink(E_LinkKind.SUPPORTS, "deploy[a.py]",
                       "deploy[b.py]")])
    refused("an exclusion member naming only a DEPLOY node",
            [a, CTask.deploy("c.py")], (), [CExclusionSet(("c.py",))])
    refused("an exclusion member covering no TEST node",
            [a], (), [CExclusionSet(("a.py one", "ghost.py"))])
    refused("an exclusion member naming only a BUILD node",
            [a, mk], (), [CExclusionSet(("build[make]",))])


def test_closure():
    """RETURN: None. The R-35 closure and the cycle assertion."""
    banner("[MISDEP] -> non-[MISDEP]: refused")
    m = CTask.test("m.py", None, misdep_f=True)
    a = CTask.test("a.py", None)
    try:
        CTestPlan([m, a],
                  [CPlanLink(E_LinkKind.ORDERING, "m.py", "a.py")])
        print("NOT REFUSED -- a law is broken")
    except AssertionError as error:
        print("REFUSED: %s" % error)

    banner("[MISDEP] -> [MISDEP]: stands")
    n = CTask.test("n.py", None, misdep_f=True)
    plan = CTestPlan([m, n],
                     [CPlanLink(E_LinkKind.ORDERING, "m.py", "n.py")])
    print("%d node(s); before_db: %s"
          % (len(plan),
             {k: list(v) for k, v in plan.before_db.items()}))

    banner("a cycle in the ordering links: refused, members named")
    a = CTask.test("a.py", None)
    b = CTask.test("b.py", None)
    c = CTask.test("c.py", None)
    try:
        CTestPlan([a, b, c],
                  [CPlanLink(E_LinkKind.ORDERING, "a.py", "b.py"),
                   CPlanLink(E_LinkKind.ORDERING, "b.py", "c.py"),
                   CPlanLink(E_LinkKind.ORDERING, "c.py", "a.py")])
        print("NOT REFUSED -- a law is broken")
    except AssertionError as error:
        print("REFUSED: %s" % error)




def test_run_plan():
    """RETURN: None. The form as the run plan uses it: directory, key,
    FRAME, rank, and the laws (iii) widened, (ix), (x)."""
    from dataclasses import replace

    def refused(label, node_list, link_list=(), exclusion_list=()):
        banner(label)
        try:
            CTestPlan(node_list, link_list, exclusion_list)
            print("NOT REFUSED -- a law is broken")
        except AssertionError as error:
            print("REFUSED: %s" % error)

    banner("keys: the name alone, or (directory, name)")
    bare = CTask.test("a.py", "one")
    x_a  = replace(bare, directory="x/TEST")
    y_a  = replace(bare, directory="y/TEST")
    x_mk = replace(CTask.build("make"), directory="x/TEST")
    for node in (bare, x_a, y_a, x_mk):
        print("    %-6s %r" % (node.kind.name, node.key()))

    banner("the FRAME node")
    entry = CTask.frame("x/TEST", "on_entry", "./setup.sh")
    leave = CTask.frame("x/TEST", "on_exit", "./clean.sh")
    for node in (entry, leave):
        print("    %-6s name %r key %r command %r stage %r"
              % (node.kind.name, node.name(), node.key(), node.command,
                 node.provision_stage()))
    try:
        CTask.frame("x/TEST", "on_pause", "true")
        print("NOT REFUSED -- a law is broken")
    except AssertionError as error:
        print("REFUSED: %s" % error)

    banner("one name in two directories; the frame around one of them")
    plan = CTestPlan(
        [entry, x_mk, x_a, leave, y_a],
        [CPlanLink(E_LinkKind.ORDERING, entry.key(), x_mk.key()),
         CPlanLink(E_LinkKind.ORDERING, entry.key(), x_a.key()),
         CPlanLink(E_LinkKind.SUPPORTS, x_mk.key(), x_a.key()),
         CPlanLink(E_LinkKind.ORDERING, x_mk.key(), leave.key()),
         CPlanLink(E_LinkKind.ORDERING, x_a.key(), leave.key()),
         CPlanLink(E_LinkKind.ORDERING, leave.key(), y_a.key())])
    for node in plan:
        print("    %r" % (node.key(),))
        print("        after:        %s"
              % list(plan.before_db.get(node.key(), ())))
        print("        supported by: %s"
              % list(plan.supporter_db.get(node.key(), ())))

    refused("two nodes of one key",
            [x_a, replace(bare, directory="x/TEST")])
    refused("a [MISDEP] test before a healthy test: the closure holds",
            [replace(x_a, misdep_f=True), y_a],
            [CPlanLink(E_LinkKind.ORDERING, x_a.key(), y_a.key())])
    banner("a [MISDEP] test before its directory's on_exit: stands")
    plan = CTestPlan([replace(x_a, misdep_f=True), leave],
                     [CPlanLink(E_LinkKind.ORDERING, x_a.key(),
                                leave.key())])
    print("before_db: %s" % plan.before_db)

    refused("law (ix): one node ranked, one not",
            [replace(x_a, rank=0), y_a])
    refused("law (ix): one rank twice",
            [replace(x_a, rank=3), replace(y_a, rank=3)])
    banner("law (ix): every node ranked, no rank twice: stands")
    plan = CTestPlan([replace(x_a, rank=1), replace(y_a, rank=0)])
    print("ranks: %s" % [(node.key(), node.rank) for node in plan])

    refused("law (x): a SUPPORTS link across directories",
            [x_mk, y_a],
            [CPlanLink(E_LinkKind.SUPPORTS, x_mk.key(), y_a.key())])
    refused("a cycle through a frame, members named",
            [entry, x_a],
            [CPlanLink(E_LinkKind.ORDERING, entry.key(), x_a.key()),
             CPlanLink(E_LinkKind.ORDERING, x_a.key(), entry.key())])

    banner("an exclusion set covers its own directory alone")
    plan = CTestPlan([x_a, y_a], (),
                     [CExclusionSet(("a.py",), directory="x/TEST")])
    for node in plan:
        print("    %r: %i set(s)"
              % (node.key(), len(plan.exclusion_sets_of(node.key()))))
    refused("an exclusion member covering no TEST node of its directory",
            [y_a], (), [CExclusionSet(("a.py",), directory="x/TEST")])


def test_stage():
    """THE PROVISION LADDER (P-18): 'provision_stage()' is DERIVED from
    the kind, stored nowhere -- a TEST is the case itself on the
    EXECUTE rung."""
    build   = CTask.build("make lib")
    deploy  = CTask.deploy("test-app.py")
    test    = CTask.test("test-app.py", "one")
    for node in (build, deploy, test):
        print("    %-22s %-8s -> %s"
              % (node.name(), node.kind.name,
                 node.provision_stage().name))
    print("    the ladder's rungs: %s"
          % ", ".join(stage.name for stage in E_ProvisionStage))


if __name__ == "__main__":
    HwutRunner(sys.argv,
               "Plan form: nodes, links, exclusions, laws at the door;", {
        "nodes":   test_nodes,
        "derived": test_derived,
        "refused": test_refused,
        "run-plan": test_run_plan,
        "stage":    test_stage,
        "closure": test_closure,
    }).run()
