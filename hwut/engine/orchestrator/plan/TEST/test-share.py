#! /usr/bin/env python3
#
# @hwut {
#     title:    "The cut of a run among the hosts of a toolbox: who may take a case, the unit, the rule"
#     choices {
#         rule  { requirements: ["engine.orchestrator.plan.share_cut"] }
#         unit  { requirements: ["engine.orchestrator.plan.share_cut"] }
#         hosts { requirements: ["engine.orchestrator.plan.share_cut"] }
#         weight { requirements: ["engine.orchestrator.plan.share_weight"] }
#         divide { requirements: ["engine.orchestrator.plan.share_divided"] }
#         read  { requirements: ["services.run.cut_read"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'share.py' (spec/63 section 15, D-43), asked directly.

CHOICES: rule, unit, hosts, weight, divide, read;

rule    THE LARGEST UNIT FIRST, TO THE HOST WITH THE FEWEST: seven
        applications of 5, 3, 3, 2, 1, 1, 1 cases over three hosts. Equal
        units go by path, equal hosts by the order of the file. Asked with
        the cases in another order: the same shares.
unit    AN APPLICATION STAYS WHOLE, and so does what 'dependency' ties to
        it: a chain a -> b -> c of one directory is one unit; the same
        names in another directory are not tied.
hosts   WHO MAY TAKE A CASE: a host that provides EVERY tool it needs. A case
        of 'far' and 'deep' goes only to the host that has both; a host that
        may take no case of the run is not named at all; one that gets no
        case is named with none. 'local' behind another host takes its share;
        no two hosts need to provide the same.
weight  EACH CASE WEIGHS WHAT THE CUT IS TOLD (spec/88 3.11): five cases of 1
        and two of 9 each. By the number, 'five' goes first, and both of 9
        to the other host; by the weights each host gets one of 9. What is
        tied weighs together.
        MEASURED before (census-hosts of 2027-01-01): 153 cases each, 18
        runners took 49 to 107 s, one 376 s.
divide  A TEST HEAVIER THAN AN EVEN SHARE (spec/88 3.13), over three hosts:
        divided among its choices; without durations whole; whole, where
        every choice is tied to the others; two choices that 'dependency'
        names stay together, the others do not; a test that is no heavier
        than a share stays whole; a build weighs on each host that gets a
        part; where the build is what weighs, nothing is divided.
        MEASURED before (census-hosts of 2027-01-02): one test of 786 s in
        23 choices, a share 247 s: its host took 194 s, the others 51 to 100.
read    THE CUT AS IT WAS WRITTEN, HELD TO A RUN ('share_tuple_read'; spec/63
        o-24 (a), D-87): a run that reads the cut and asks for all of it,
        for less, and for a case that no share holds.
______________________________________________________________________________
"""
import sys

import config                                              # noqa: F401

from hwut.engine.orchestrator.exploration.configuration_tree import Target
from hwut.engine.orchestrator.plan.duration                  import CWeights
from hwut.engine.orchestrator.plan.share                     import (CNeed,
                                                                share_tuple_of,
                                                                share_tuple_read)


ORDER = ("r1", "r2", "r3", "r4", "r9", "local")


def cases(directory, test, n, host_tuple=("r1", "r2"), box_tuple=("lab",)):
    """RETURN: dict, the 'n' choices of 'test' in 'directory', each with the
    toolboxes 'box_tuple' and the hosts 'host_tuple' that provide its tools;
    one case without a choice, where 'n' is 0."""
    path = "%s/TEST/%s" % (directory, test)
    return {(path, None if n == 0 else "c%i" % i): CNeed(box_tuple, host_tuple)
            for i in range(max(n, 1))}


def shown(title, share_tuple):
    """RETURN: None. The shares 'share_tuple' under 'title': per host its
    toolboxes, how many cases, and its applications with their counts."""
    print("--- %s" % title)
    for share in share_tuple:
        count_db = {}
        for test, _ in share.case_tuple:
            count_db[test] = count_db.get(test, 0) + 1
        print("    %-3s %-9s %2i  %s"
              % (share.host, ",".join(share.toolbox_tuple) or "-",
                 len(share.case_tuple),
                 "  ".join("%s x%i" % (test.replace("/TEST/", "/"), n)
                           for test, n in sorted(count_db.items()))))


def test_rule():
    """RETURN: None. See the head of this file."""
    need_db = {}
    for directory, test, n in (("d", "five", 5), ("d", "three-b", 3),
                               ("c", "three-a", 3), ("d", "two", 2),
                               ("d", "one-c", 0), ("b", "one-b", 0),
                               ("a", "one-a", 0)):
        need_db.update(cases(directory, test, n, ("r1", "r2", "r3")))
    first = share_tuple_of(need_db, {}, ORDER)
    shown("5, 3, 3, 2, 1, 1, 1 over r1, r2, r3", first)
    turned = share_tuple_of(dict(reversed(list(need_db.items()))), {}, ORDER)
    print("the cases asked in the opposite order, the same shares: %s"
          % (first == turned))


def test_unit():
    """RETURN: None. See the head of this file."""
    need_db = {}
    for directory, test, n in (("d", "a", 2), ("d", "b", 0), ("d", "c", 0),
                               ("d", "alone", 3), ("e", "a", 0),
                               ("e", "b", 0)):
        need_db.update(cases(directory, test, n))
    tie_db = {"d/TEST": {Target("b"): (Target("a", "c0"),),
                         Target("c"): (Target("b"),)}}
    shown("in d: b after a, c after b; in e: nothing tied",
          share_tuple_of(need_db, tie_db, ORDER))
    shown("the same without 'dependency'",
          share_tuple_of(need_db, {}, ORDER))


def test_hosts():
    """RETURN: None. See the head of this file."""
    need_db = {}
    need_db.update(cases("d", "plain", 4, ("r1", "r2", "r3")))
    need_db.update(cases("d", "both", 2, ("r3",)))
    need_db.update(cases("d", "deep-only", 0, ("r3", "r4")))
    shown("'far' on r1, r2, r3; 'deep' on r3, r4; r9 may take none",
          share_tuple_of(need_db, {}, ORDER))
    shown("one case, two hosts",
          share_tuple_of(cases("d", "one", 0), {}, ORDER))
    shown("this host behind r1",
          share_tuple_of(cases("d", "one", 0, ("r1", "local"))
                         | cases("e", "two", 0, ("r1", "local")), {}, ORDER))
    shown("two places: each host is told what of it it needs",
          share_tuple_of(cases("d", "a", 2, ("r1",), ("lab",))
                         | cases("d", "b", 1, ("r1",), ("lab", "rig"))
                         | cases("e", "c", 1, ("r2",), ("rig",)), {}, ORDER))


def test_weight():
    """RETURN: None. See the head of this file."""
    need_db = {}
    need_db.update(cases("d", "five", 5))
    need_db.update(cases("d", "slow-a", 0))
    need_db.update(cases("d", "slow-b", 0))
    weights = CWeights({case: 9 if "slow" in case[0] else 1
                        for case in need_db})
    shown("by the number", share_tuple_of(need_db, {}, ORDER))
    first = share_tuple_of(need_db, {}, ORDER, weights)
    shown("'slow-a' and 'slow-b' weigh 9, the others 1", first)
    shown("'slow-b' after 'slow-a': one unit of 18",
          share_tuple_of(need_db, {"d/TEST": {Target("slow-b"):
                                              (Target("slow-a"),)}},
                         ORDER, weights))


def test_divide():
    """RETURN: None. See the head of this file."""
    three   = ("r1", "r2", "r3")
    need_db = {}
    need_db.update(cases("d", "heavy", 6, three))
    need_db.update(cases("d", "light", 3, three))
    case_db = {case: 10 if "heavy" in case[0] else 2 for case in need_db}
    def divided(title, tie_db, weights):
        """RETURN: None. The shares, and what each weighs."""
        share_tuple = share_tuple_of(need_db, {"d/TEST": tie_db}, ORDER,
                                     weights)
        shown(title, share_tuple)
        print("    weighs: %s" % ", ".join(
            "%s %i" % (share.host, (weights or CWeights(case_db))
                                   .of(share.case_tuple))
            for share in share_tuple))
        for share in share_tuple:
            print("    %s heavy: %s" % (share.host, " ".join(
                choice for test, choice in share.case_tuple
                if "heavy" in test) or "-"))
    weights, whole = CWeights(case_db), Target("heavy")
    divided("'heavy' 60, 'light' 6: a share is 22", {}, weights)
    divided("no durations", {}, None)
    divided("one process serves all of 'heavy'", {whole: (whole,)}, weights)
    divided("'c5' after 'c0', 'c0' after 'c3'",
            {Target("heavy", "c5"): (Target("heavy", "c0"),),
             Target("heavy", "c0"): (Target("heavy", "c3"),)}, weights)
    divided("'light c1' after every choice of 'heavy'",
            {Target("light", "c1"): (whole,)}, weights)
    divided("'heavy' has a build of 15", {},
            CWeights(case_db, {"d/TEST/heavy": 15}))
    divided("'heavy' has a build of 300", {},
            CWeights(case_db, {"d/TEST/heavy": 300}))


def test_read():
    """RETURN: None. THE CUT AS IT WAS WRITTEN, HELD TO A RUN
    ('share_tuple_read'; spec/63 o-24 (a), D-87): a host has of its share
    what the run asks for. The cut was made for d/plain (four cases) and
    d/both (two) over r1 and r2. A run that asks for all of it has the cut
    as it was written. A run that asks for less -- d/plain alone -- holds
    each host to what of its share that is. A run that asks for MORE -- a
    case 'd/new' that no share holds -- has it left over: the caller
    refuses the run by it."""
    need_db = {}
    need_db.update(cases("d", "plain", 4))
    need_db.update(cases("d", "both", 2))
    written = share_tuple_of(need_db, {}, ORDER)
    cut     = tuple((share.host, share.toolbox_tuple, share.case_tuple)
                    for share in written)
    for title, asked_db in (
            ("the run asks for what was cut", need_db),
            ("the run asks for d/plain alone", cases("d", "plain", 4)),
            ("the run asks for d/new too",
             {**need_db, **cases("d", "new", 0)})):
        share_tuple, left_tuple = share_tuple_read(cut, asked_db)
        shown(title, share_tuple)
        print("    as it was written: %s; left to nobody: %s"
              % (share_tuple == written, list(left_tuple)))


{"rule": test_rule, "unit": test_unit, "hosts": test_hosts,
 "weight": test_weight, "divide": test_divide,
 "read": test_read}[sys.argv[1]]()
print("<hwut-end>")
