#! /usr/bin/env python3
#
# @hwut {
#     title:    "The plan as data and back: written as JSON, read to an equal plan, what is no plan refused"
#     choices {
#         own     { requirements: ["engine.orchestrator.plan.plan_as_data"] }
#         form    { requirements: ["engine.orchestrator.plan.plan_as_data"] }
#         refused { requirements: ["engine.orchestrator.plan.plan_as_data"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'plan_data.py' (intend/82 H-1), asked directly: a 'CTestPlan'
         written as what JSON holds and read back.

CHOICES: own, form, refused;

own      hwut's OWN RUN PLAN -- the tree this page stands in, every case of
         it, as 'hwut.plan' draws it -- written as JSON text, read back:
         the nodes in their order, the links, the exclusion sets and what a
         plan derives from them are equal; written again, the text is the
         same. No number of the tree is printed but that it is no small
         one: the page says of the tree of any day that it comes back whole.
form     THE FORM, ON A PLAN OF EVERY KIND OF NODE: a run plan of one
         directory -- the steps of a toolbox, the gate, the frame, a build,
         a deploy, four tests (one implied, one [MISDEP], two of a living
         application) -- as its JSON says it, a node and a link per line.
         The keys of a node are the fields of 'CTask' but 'payload'. Read
         back, it is equal.
refused  WHAT IS NO PLAN IS REFUSED, WITH WHAT IS WRONG AND WHERE (spec/63
         R-1: "Nothing that is read may execute."): the plan of 'form',
         each time with one thing wrong -- a key missing, one too many
         ('payload'), a value of another type, a kind that is none of
         hwut's, a field that the node's kind does not carry, a node its
         constructor refuses, a key of a node that is none, and what the
         laws of 'CTestPlan' refuse (a link to no node, a key twice).
______________________________________________________________________________
"""
import copy
import json
import os
import sys
from dataclasses import fields, replace

import config                                              # noqa: F401

from hwut.engine.orchestrator.plan           import plan_data
from hwut.engine.orchestrator.plan.form      import (CExclusionSet, CPlanLink,
                                                      CTask, CTestPlan,
                                                      E_LinkKind,
                                                      E_Provenance,
                                                      E_TaskKind)

D = "alpha/TEST"


def small_plan():
    """RETURN: CTestPlan, a run plan of the one directory 'D' that holds a
    node of every kind, links of both kinds and one exclusion set."""
    step, test = CTask.step, CTask.test
    node_list = [
        step(E_TaskKind.CHECK, "lab"),
        step(E_TaskKind.SETUP, "lab"),
        step(E_TaskKind.LAUNCH, "lab", 1),
        CTask.phony(),
        CTask.frame(D, "on_entry", ("sh", "up.sh"), ("launch[lab 1]",)),
        replace(CTask.build("all"), directory=D),
        replace(CTask.deploy("test-a.sh"), directory=D),
        replace(test("test-a.sh", "x", living_f=True, platform="lab",
                     unit_tuple=("launch[lab 1]",)), directory=D),
        replace(test("test-a.sh", "y", living_f=True, platform="lab"),
                directory=D),
        replace(test("test-b.sh", None, provenance=E_Provenance.IMPLIED,
                     implied_by="test-a.sh x"), directory=D),
        replace(test("test-c.sh", None, misdep_f=True), directory=D),
        CTask.frame(D, "on_exit", "sh down.sh"),
        step(E_TaskKind.SHUTDOWN, "lab", 1),
        step(E_TaskKind.TEARDOWN, "lab"),
    ]
    node_list = [replace(node, rank=rank)
                 for rank, node in enumerate(node_list)]
    order, supports = E_LinkKind.ORDERING, E_LinkKind.SUPPORTS
    link_list = [
        CPlanLink(order,    "check[lab]",       "setup[lab]"),
        CPlanLink(supports, "launch[lab 1]",    (D, "test-a.sh x")),
        CPlanLink(order,    (D, "on_entry"),    (D, "test-a.sh x")),
        CPlanLink(supports, (D, "build[all]"),  (D, "deploy[test-a.sh]")),
        CPlanLink(supports, (D, "deploy[test-a.sh]"), (D, "test-a.sh x")),
        CPlanLink(order,    (D, "test-b.sh"),   (D, "test-a.sh x")),
        CPlanLink(order,    (D, "test-a.sh y"), (D, "on_exit")),
    ]
    return CTestPlan(node_list, link_list,
                     [CExclusionSet(("test-a.sh x", "test-b.sh"), D)])


def round_trip(plan):
    """RETURN: (CTestPlan, str), 'plan' written as JSON text and read back,
    and that text."""
    text = json.dumps(plan_data.data_of(plan), sort_keys=True)
    return plan_data.plan_of(json.loads(text)), text


def equal_shown(plan, back, text):
    """RETURN: None. What of 'plan' the plan 'back', read from 'text', holds
    equal -- a word per part, no number."""
    def word(equal_f): return "equal" if equal_f else "DIFFERENT"
    print("    nodes, in their order        %s"
          % word(back.node_tuple == plan.node_tuple))
    print("    links                        %s"
          % word(back.link_tuple == plan.link_tuple))
    print("    exclusion sets               %s"
          % word(back.exclusion_tuple == plan.exclusion_tuple))
    print("    what a plan derives          %s"
          % word(back.before_db == plan.before_db
                 and back.supports_db == plan.supports_db
                 and back.supporter_db == plan.supporter_db))
    print("    written again                %s"
          % ("the same text" if round_trip(back)[1] == text
             else "ANOTHER TEXT"))
    print("    a payload came back          %s"
          % ("no" if all(node.payload is None for node in back) else "YES"))


def test_own():
    from hwut.engine.bookkeeper.traces             import duration_db_of
    from hwut.engine.orchestrator.plan.run_plan    import run_plan_of
    from hwut.engine.orchestrator.plan.wish        import parse_wish
    from hwut.engine.orchestrator.run.orchestrate  import orchestrate
    from hwut.engine.orchestrator.run.strategy     import DEFAULT_STRATEGY
    top = os.path.dirname(os.path.abspath(__file__))
    while not os.path.isdir(os.path.join(top, "HWUT_ROOT")):
        top = os.path.dirname(top)
    wish, _rest = parse_wish([])
    tree_plan   = orchestrate(top, wish)
    plan = run_plan_of(tree_plan, DEFAULT_STRATEGY,
                       lambda where: duration_db_of(os.path.normpath(
                           os.path.join(tree_plan.root, where))))
    back, text = round_trip(plan)
    print("hwut's own run plan, written as JSON and read back:")
    print("    more than a thousand nodes   %s"
          % ("yes" if len(plan) > 1000 else "NO"))
    equal_shown(plan, back, text)


def test_form():
    plan = small_plan()
    data = plan_data.data_of(plan)
    print("--- the keys of a plan: %s" % ", ".join(data))
    print("--- nodes")
    for node in data["nodes"]: print("    %s" % json.dumps(node))
    print("--- links")
    for link in data["links"]: print("    %s" % json.dumps(link))
    print("--- exclusions")
    for exclusion in data["exclusions"]:
        print("    %s" % json.dumps(exclusion))
    field_list = [field.name for field in fields(CTask)]
    print("--- the fields of 'CTask' that are no key of a node: %s"
          % ", ".join(name for name in field_list
                      if name not in data["nodes"][0]))
    print("--- the keys of a node that are no field of 'CTask': %s"
          % (", ".join(key for key in data["nodes"][0]
                       if key not in field_list) or "none"))
    print("--- read back:")
    back, text = round_trip(plan)
    equal_shown(plan, back, text)


def test_refused():
    good = plan_data.data_of(small_plan())

    def said(title, change):
        """RETURN: None. What 'plan_of' says to the good plan's data after
        'change' was done to it."""
        data = copy.deepcopy(good)
        data = change(data) or data
        try:
            plan_data.plan_of(data)
            print("%-42s TAKEN" % title)
        except ValueError as error:
            print("%-42s %s" % (title, error))

    def node(index, **key_db):
        return lambda data: data["nodes"][index].update(key_db)

    def link(index, **key_db):
        return lambda data: data["links"][index].update(key_db)

    said("as it is",                       lambda data: None)
    print("--- the form")
    said("a list",                         lambda data: data["nodes"])
    said("no 'links'",                     lambda data: data.pop("links") and None)
    said("a key 'cycle_link_tuple'",       lambda data: data.update(cycle_link_tuple=[]))
    said("a node that is a list",          lambda data: data["nodes"].append([]))
    said("a node with a 'payload'",        node(7, payload="os.system"))
    said("a node without 'rank'",          lambda data: data["nodes"][7].pop("rank") and None)
    said("a rank that is a text",          node(7, rank="7"))
    said("a rank that is 'true'",          node(7, rank=True))
    said("a unit that is a number",        node(7, unit_tuple=[1]))
    said("a command of numbers",           node(4, command=[1, 2]))
    print("--- kinds that are none of hwut's")
    said("a node of kind 'PICKLE'",        node(7, kind="PICKLE"))
    said("a provenance 'GUESSED'",         node(7, provenance="GUESSED"))
    said("a link of kind 'FEEDS'",         link(0, kind="FEEDS"))
    print("--- a node as no constructor makes it")
    said("a BUILD node with a file",       node(5, file="test-a.sh"))
    said("a step with a directory",        node(0, directory=D))
    said("a PHONY node with tools",        node(3, unit_tuple=["launch[lab 1]"]))
    said("a frame of the role 'between'",  node(4, role="between"))
    said("a LAUNCH without its instance",  node(2, instance=None))
    said("IMPLIED, by nobody",             node(9, implied_by=None))
    print("--- links and exclusion sets")
    said("a source of three words",        link(1, source=["a", "b", "c"]))
    said("a target [directory, 7]",        link(1, target=[D, 7]))
    said("a member that is a number",
         lambda data: data["exclusions"][0].update(member_tuple=[7]))
    said("an exclusion set without directory",
         lambda data: data["exclusions"][0].pop("directory") and None)
    print("--- the laws of the plan")
    said("a link to no node",              link(1, target=[D, "test-z.sh"]))
    said("a node twice",
         lambda data: data["nodes"].append(dict(data["nodes"][7], rank=99)))
    said("two nodes of one rank",          node(7, rank=0))
    said("a member that covers no test",
         lambda data: data["exclusions"][0].update(member_tuple=["test-z.sh"]))


if __name__ == "__main__":
    {"own": test_own, "form": test_form, "refused": test_refused}[sys.argv[1]]()
    print("<hwut-end>")
