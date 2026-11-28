#! /usr/bin/env python3
#
# @hwut {
#     title      = "Plan state: admission, supports, exclusion, ordering"
#     choices {
#         admission { features = ["engine.orchestrator.scheduler.readiness_admission", "engine.orchestrator.scheduler.misdep_never_dispatched"] }
#         chain     { features = ["engine.orchestrator.scheduler.supports_transitive"] }
#         exclusion { features = ["engine.orchestrator.scheduler.exclusion_set"] }
#         ordering  { features = ["engine.orchestrator.scheduler.ordering_link"] }
#         supports  { features = ["engine.orchestrator.scheduler.supports_carry_verdict"] }
#     }
#     interactive = true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE STATE MACHINE -- who may start now, and what an ending
         drives terminal.

CHOICES: admission, supports, exclusion, ordering, chain;

DESCRIPTION:

admission  the states at construction: [MISDEP] terminal before
           anything runs; who is ready and who is not.

supports   a BUILD node ending BAD leaves the TEST nodes it supports
           UNSUPPORTED, named at the ending; a BUILD node ending GOOD
           admits them.

exclusion  a member of an exclusion set standing RUNNING withholds
           admission from the others, and returns it at the ending.

ordering   a terminal state satisfies an ordering link, whatever it
           says -- the link is ordering, not success.
______________________________________________________________________________
"""
import sys
from config import HwutRunner                                # noqa: F401

from hwut.engine.orchestrator.plan.form import (CExclusionSet, CPlanLink,
                                                CPlanNode, CTestPlan,
                                                E_LinkKind)
from hwut.engine.orchestrator.scheduler.state import CPlanState


def banner(label):
    """RETURN: None. Section heading."""
    print()
    print("--- %s ---" % label)


def show(state):
    """RETURN: None. Every node's state, then who may start now."""
    for node in state.plan:
        print("    %-22s %s" % (node.name(),
                                state.state(node.name()).name))
    print("    ready: %s" % (", ".join(state.ready()) or "-"))


def test_admission():
    """RETURN: None. The states at construction."""
    plan = CTestPlan([CPlanNode.build("make"),
                      CPlanNode.test("a.py", "one"),
                      CPlanNode.test("a.py", "two"),
                      CPlanNode.test("z.py", None, misdep_f=True)],
                     [CPlanLink(E_LinkKind.SUPPORTS, "build[make]",
                                "a.py one")])
    state = CPlanState(plan)
    banner("at construction")
    show(state)
    print("    done_f=%s stuck_f=%s" % (state.done_f(), state.stuck_f()))

    banner("the build starts")
    state.started("build[make]")
    show(state)

    banner("starting what is not ready: refused")
    try:
        state.started("a.py one")
    except AssertionError as error:
        print("REFUSED: %s" % error)


def test_supports():
    """RETURN: None. A supporter ending, both ways."""
    def plan_of():
        return CTestPlan([CPlanNode.build("make"),
                          CPlanNode.test("a.py", "one"),
                          CPlanNode.test("a.py", "two")],
                         [CPlanLink(E_LinkKind.SUPPORTS, "build[make]",
                                    "a.py one"),
                          CPlanLink(E_LinkKind.SUPPORTS, "build[make]",
                                    "a.py two")])

    banner("the build stands")
    state = CPlanState(plan_of())
    state.started("build[make]")
    print("    ended() named: %s"
          % (", ".join(state.ended("build[make]", True)) or "-"))
    show(state)

    banner("the build breaks")
    state = CPlanState(plan_of())
    state.started("build[make]")
    print("    ended() named: %s"
          % (", ".join(state.ended("build[make]", False)) or "-"))
    show(state)
    print("    done_f=%s" % state.done_f())
    print("    failures: %s"
          % ", ".join("%s=%s" % (name, node_state.name)
                      for name, node_state
                      in sorted(state.failure_db().items())))


def test_chain():
    """RETURN: None. build ==> deploy ==> tests: a break anywhere
    leaves everything below it unsupported (intend/26 o-47)."""
    def plan_of():
        return CTestPlan([CPlanNode.build("make"),
                          CPlanNode.deploy("a.py"),
                          CPlanNode.test("a.py", "one"),
                          CPlanNode.test("a.py", "two")],
                         [CPlanLink(E_LinkKind.SUPPORTS, "build[make]",
                                    "deploy[a.py]"),
                          CPlanLink(E_LinkKind.SUPPORTS, "build[make]",
                                    "a.py one"),
                          CPlanLink(E_LinkKind.SUPPORTS, "build[make]",
                                    "a.py two"),
                          CPlanLink(E_LinkKind.SUPPORTS, "deploy[a.py]",
                                    "a.py one"),
                          CPlanLink(E_LinkKind.SUPPORTS, "deploy[a.py]",
                                    "a.py two")])

    banner("the build stands: the deploy is ready, the tests are not")
    state = CPlanState(plan_of())
    state.started("build[make]")
    state.ended("build[make]", True)
    print("    ready: %s" % ", ".join(state.ready()))

    banner("the build breaks")
    state = CPlanState(plan_of())
    state.started("build[make]")
    print("    ended() named: %s"
          % (", ".join(state.ended("build[make]", False)) or "-"))
    show(state)

    banner("the deploy breaks")
    state = CPlanState(plan_of())
    state.started("build[make]")
    state.ended("build[make]", True)
    state.started("deploy[a.py]")
    print("    ended() named: %s"
          % (", ".join(state.ended("deploy[a.py]", False)) or "-"))
    show(state)
    print("    done_f=%s" % state.done_f())


def test_exclusion():
    """RETURN: None. A running member withholds admission."""
    plan = CTestPlan([CPlanNode.test("net.py", None),
                      CPlanNode.test("port.py", "one"),
                      CPlanNode.test("port.py", "two"),
                      CPlanNode.test("free.py", None)],
                     (),
                     [CExclusionSet(("net.py", "port.py two"))])
    state = CPlanState(plan)
    banner("nothing runs")
    show(state)

    banner("'net.py' runs")
    state.started("net.py")
    show(state)

    banner("'net.py' ends")
    state.ended("net.py", True)
    show(state)


def test_ordering():
    """RETURN: None. A terminal state satisfies the link, whatever it
    says."""
    plan = CTestPlan([CPlanNode.test("a.py", None),
                      CPlanNode.test("b.py", None)],
                     [CPlanLink(E_LinkKind.ORDERING, "a.py", "b.py")])

    banner("'a.py' runs: 'b.py' waits")
    state = CPlanState(plan)
    state.started("a.py")
    show(state)

    banner("'a.py' ends BAD: 'b.py' is admitted all the same")
    state.ended("a.py", False)
    show(state)


if __name__ == "__main__":
    HwutRunner(sys.argv,
               "Plan state: admission, supports, exclusion, ordering;", {
        "admission": test_admission,
        "supports":  test_supports,
        "exclusion": test_exclusion,
        "ordering":  test_ordering,
        "chain":     test_chain,
    }).run()
