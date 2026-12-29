#! /usr/bin/env python3
#
# @hwut {
#     title:    "The cut of a run among the hosts of a toolbox: who may take a case, the unit, the rule"
#     choices {
#         rule  { requirements: ["engine.orchestrator.plan.share_cut"] }
#         unit  { requirements: ["engine.orchestrator.plan.share_cut"] }
#         hosts { requirements: ["engine.orchestrator.plan.share_cut"] }
#         read  { requirements: ["services.run.cut_read"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'share.py' (spec/63 section 15, D-43), asked directly.

CHOICES: rule, unit, hosts, read;

rule    THE LARGEST UNIT FIRST, TO THE HOST WITH THE FEWEST: seven
        applications of 5, 3, 3, 2, 1, 1, 1 cases over three hosts. Equal
        units go by path, equal hosts by the order of the list. Asked with
        the cases in another order: the same shares.
unit    AN APPLICATION STAYS WHOLE, and so does what 'dependency' ties to
        it: a chain a -> b -> c of one directory is one unit; the same
        names in another directory are not tied.
hosts   WHO MAY TAKE A CASE: a host of the list of EVERY toolbox that its
        tools are taken from. A case of two toolboxes goes only where both
        lists name the host; a host whose toolbox has no case of the run is
        not named at all; one that gets no case is named with none.
read    THE CUT AS IT WAS WRITTEN, HELD TO A RUN ('share_tuple_read'; spec/63
        o-24 (a), D-87): a run that reads the cut and asks for all of it,
        for less, and for a case that no share holds.
______________________________________________________________________________
"""
import sys

import config                                              # noqa: F401

from hwut.engine.orchestrator.exploration.configuration_tree import Target
from hwut.engine.orchestrator.exploration.hosts_conf         import (CHost,
                                                                     CHosts)
from hwut.engine.orchestrator.plan.share                     import (
                                                                share_tuple_of,
                                                                share_tuple_read)


def hosts_of(**list_db):
    """RETURN: CHosts, a hosts file that gives each toolbox of 'list_db' its
    list of hosts."""
    name_list = list(dict.fromkeys(name for name_tuple in list_db.values()
                                   for name in name_tuple))
    return CHosts("x.conf", tuple(CHost(name) for name in name_list),
                  tuple(list_db.items()))


def cases(directory, test, n, box_tuple=("lab",)):
    """RETURN: dict, the 'n' choices of 'test' in 'directory', each with the
    toolboxes 'box_tuple'; one case without a choice, where 'n' is 0."""
    path = "%s/TEST/%s" % (directory, test)
    return {(path, None if n == 0 else "c%i" % i): tuple(box_tuple)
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
    box_db = {}
    for directory, test, n in (("d", "five", 5), ("d", "three-b", 3),
                               ("c", "three-a", 3), ("d", "two", 2),
                               ("d", "one-c", 0), ("b", "one-b", 0),
                               ("a", "one-a", 0)):
        box_db.update(cases(directory, test, n))
    hosts = hosts_of(lab=("r1", "r2", "r3"))
    first = share_tuple_of(box_db, {}, hosts)
    shown("5, 3, 3, 2, 1, 1, 1 over r1, r2, r3", first)
    turned = share_tuple_of(dict(reversed(list(box_db.items()))), {}, hosts)
    print("the cases asked in the opposite order, the same shares: %s"
          % (first == turned))


def test_unit():
    """RETURN: None. See the head of this file."""
    box_db = {}
    for directory, test, n in (("d", "a", 2), ("d", "b", 0), ("d", "c", 0),
                               ("d", "alone", 3), ("e", "a", 0),
                               ("e", "b", 0)):
        box_db.update(cases(directory, test, n))
    tie_db = {"d/TEST": {Target("b"): (Target("a", "c0"),),
                         Target("c"): (Target("b"),)}}
    shown("in d: b after a, c after b; in e: nothing tied",
          share_tuple_of(box_db, tie_db, hosts_of(lab=("r1", "r2"))))
    shown("the same without 'dependency'",
          share_tuple_of(box_db, {}, hosts_of(lab=("r1", "r2"))))


def test_hosts():
    """RETURN: None. See the head of this file."""
    box_db = {}
    box_db.update(cases("d", "plain", 4))
    box_db.update(cases("d", "both", 2, ("lab", "rig")))
    box_db.update(cases("d", "rig-only", 0, ("rig",)))
    shown("lab on r1, r2, r3; rig on r3, r4; 'idle' on r9 has no case",
          share_tuple_of(box_db, {}, hosts_of(lab=("r1", "r2", "r3"),
                                              rig=("r3", "r4"),
                                              idle=("r9",))))
    shown("one case, two hosts",
          share_tuple_of(cases("d", "one", 0), {},
                         hosts_of(lab=("r1", "r2"))))


def test_read():
    """RETURN: None. THE CUT AS IT WAS WRITTEN, HELD TO A RUN
    ('share_tuple_read'; spec/63 o-24 (a), D-87): a host has of its share
    what the run asks for. The cut was made for d/plain (four cases) and
    d/both (two) over r1 and r2. A run that asks for all of it has the cut
    as it was written. A run that asks for less -- d/plain alone -- holds
    each host to what of its share that is. A run that asks for MORE -- a
    case 'd/new' that no share holds -- has it left over: the caller
    refuses the run by it."""
    box_db = {}
    box_db.update(cases("d", "plain", 4))
    box_db.update(cases("d", "both", 2))
    written = share_tuple_of(box_db, {}, hosts_of(lab=("r1", "r2")))
    cut     = tuple((share.host, share.toolbox_tuple, share.case_tuple)
                    for share in written)
    for title, asked_db in (
            ("the run asks for what was cut", box_db),
            ("the run asks for d/plain alone", cases("d", "plain", 4)),
            ("the run asks for d/new too",
             {**box_db, **cases("d", "new", 0)})):
        share_tuple, left_tuple = share_tuple_read(cut, asked_db)
        shown(title, share_tuple)
        print("    as it was written: %s; left to nobody: %s"
              % (share_tuple == written, list(left_tuple)))


{"rule": test_rule, "unit": test_unit, "hosts": test_hosts,
 "read": test_read}[sys.argv[1]]()
print("<hwut-end>")
