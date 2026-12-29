#! /usr/bin/env python3
#
# @hwut {
#     title:      "The cut among hosts with a wire: every host of a list has its share (S-5d)"
#     choices {
#         cut   { requirements: ["engine.orchestrator.run.wired_hosts_share"] }
#         local { requirements: ["engine.orchestrator.run.wired_hosts_share", "services.run.cut_read"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE CUT OF A RUN AMONG HOSTS THAT ARE REACHED BY A WIRE (spec/63
         S-5d, D-79; intend/82: "which host has a case is the plan's").
         ONE CUTTER FOR EVERY HOST: the hosts of the list of a toolbox share
         its cases by the rule that cuts the shares of 'hwut.plan --shares'
         ('plan/share.py'), and each is handed the plan of its share.

THE PROJECT   that of 'spread.framed_project'. THE HOSTS are of the kind
              'loop' ('spread.Loop'): hwut's daemon on this machine, each
              host its own tree. No ssh.

CHOICES: cut, local;

cut      'lab' on r1 AND r2, 'rig' on r3. What the run determines: the part
         of each host and the nodes of its plan. Then 'hwut.run ci.conf':
         every case is booked HERE, under the host of its share -- 'env'
         says toolbox and host.
         MEASURED before (main a85738b9): r1 had the eight cases of 'lab',
         and the run said "NOTE  toolbox 'lab' on 'r1'; 'r2' not used yet".
local    'lab' on r1 and, behind it, on 'local': THIS HOST TAKES ITS SHARE
         (spec/63 E-132, D-88). The cut deals the eight cases of 'lab'
         among r1 and this host; this host is determined a second time,
         with its share, and runs it: booked under 'lab,local'.
         MEASURED before (main c17d7476): "NOTE  toolbox 'lab': 'local'
         takes no share of its cases yet; 'r1' has them", and r1 ran all
         eight.
         Then THE CUT WRITTEN AND READ BACK (spec/63 D-87): 'hwut.plan
         ci.conf --shares=shares' writes a file for 'local' as for every
         host with cases, names what is this host's without a cut, and no
         job for 'local' in 'matrix.json'; 'hwut.run ci.conf
         --shares=shares' reads the cut -- for the hosts with a wire and
         for this one -- and books as before.
______________________________________________________________________________
"""
import dataclasses
import json
import os
import sys
import tempfile

import config
import spread

from hwut.auxiliary.remove_tree               import remove_tree
from hwut.engine.orchestrator.plan.wish       import parse_wish
from hwut.engine.orchestrator.run.orchestrate import orchestrate, plan_made_of
from hwut.engine.orchestrator.run.strategy    import E_RunStrategy
from hwut.services                            import run as run_face
from hwut.services.lib                        import hosts_word
from hwut.services.plan                       import main as plan_main

#  'r3' provides 'rig'; who provides 'lab', each scene says.
HOST  = '    %s { kind: "loop", jobs: 1, root: "%s/%s"%s }\n'
LOCAL = '    local { provides: [ "lab" ] }\n'


def hosts_text(far, lab):
    """RETURN: str, the hosts file of this page: r1, r2, r3 below 'far', then
    this host; 'lab' is of the names of those that provide the toolbox
    'lab', in the order of the file."""
    provided_db = {name: "lab" for name in lab}
    provided_db["r3"] = "rig"
    return "hosts {\n%s%s}\n" % (
        "".join(HOST % (name, far, name,
                        ', provides: [ "%s" ]' % provided_db[name]
                        if name in provided_db else "")
                for name in ("r1", "r2", "r3")),
        LOCAL if "local" in lab else "")


#  WHAT THE PAGE LEAVES BEHIND, to be removed at its end.
LEFT_LIST = []

spread.loop_kind_stood()
os.environ["PYTHONPATH"] = os.path.dirname(config.HWUT_DIRECTORY)


def world(lab):
    """RETURN: (Wish, CTreePlan), the project of this page, entered,
    the toolbox 'lab' provided by the hosts 'lab': the wish of a run over its hosts
    file, and what that run determines."""
    tests = tuple(test for test in spread.TEST_TUPLE if test[3] != "lost")
    far   = tempfile.mkdtemp(prefix="hwut_loop_")
    LEFT_LIST.append(far)
    root  = spread.framed_project(hosts_text(far, lab), tests)
    spread.loop_trees_stood(root, far, ("r1", "r2", "r3"))
    wish, _rest = parse_wish([])
    near = dataclasses.replace(wish, hosts=hosts_word.read("ci.conf", "."))
    return near, orchestrate(".", near)


def parts_shown(tree_plan):
    """RETURN: None. The part of every host of 'tree_plan': its cases, the
    nodes of its plan; and the NOTEs of the determination."""
    for line in tree_plan.warning_tuple: print("    %s" % line)
    for name, _host, case_tuple, order in tree_plan.host_part_tuple:
        plan = plan_made_of(tree_plan.host_plan_of(name),
                            E_RunStrategy.LINEAR)
        print("--- the part of %s: %i case(s), a plan of %i node(s); it is "
              "handed the toolboxes as: %s"
              % (name, len(case_tuple), len(plan),
                 ", ".join("%s on %s" % pair
                           for pair in order["toolbox_host"].items())))
        for test, choice in case_tuple:
            print("        %s%s" % (test, " %s" % choice if choice else ""))


def ran(near):
    """RETURN: None. 'hwut.run ci.conf' of the wish 'near': its exit, and
    every verdict line of the tree."""
    event_list = []
    tally = run_face.do(
        run_face.Request(wish=near, execution=run_face.Execution(
                             worker_max_n=1, strategy=E_RunStrategy.LINEAR)),
        sink=event_list.append)
    note_list = sorted(event["text"] for event in event_list
                       if event.get("kind") in ("fault", "platform-failed"))
    print("--- 'hwut.run ci.conf': exit %i; faults and NOTEs of hosts: %s"
          % (run_face.exit_code_of(tally), note_list or "none"))
    spread.book_shown(".")


def test_cut():
    near, tree_plan = world(("r1", "r2"))
    parts_shown(tree_plan)
    ran(near)


def test_local():
    near, tree_plan = world(("r1", "local"))
    parts_shown(tree_plan)
    ran(near)
    print("--- 'hwut.plan ci.conf --shares=shares'")
    plan_main(["ci.conf", "--shares=shares"],
              write=lambda line: print("    %s" % line))
    print("    files: %s" % ", ".join(sorted(os.listdir("shares"))))
    with open(os.path.join("shares", "matrix.json")) as handle:
        print("    jobs of 'matrix.json': %s"
              % ", ".join(job["host"] for job in json.load(handle)))
    print("--- 'hwut.run ci.conf --shares=shares': the cut is read")
    ran(dataclasses.replace(near, hosts=hosts_word.with_shares(
                                      near.hosts, "ci.conf", "shares")))


if __name__ == "__main__":
    before = os.getcwd()
    try:
        {"cut": test_cut, "local": test_local}[sys.argv[1]]()
    finally:
        root = os.getcwd()
        os.chdir(before)
        if root != before: LEFT_LIST.append(root)
        for path in LEFT_LIST: remove_tree(path, ignore_errors=True)
    print("<hwut-end>")
