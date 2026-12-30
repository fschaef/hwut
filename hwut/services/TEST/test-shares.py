#! /usr/bin/env python3
#
# @hwut {
#     title:      "A run cut over the hosts of a hosts file: the shares, and the report of a host"
#     choices {
#         cut           { requirements: ["services.plan.shares_written", "engine.orchestrator.plan.share_cut"] }
#         alike         { requirements: ["engine.orchestrator.plan.share_cut"] }
#         wish          { requirements: ["services.plan.shares_written"] }
#         refused       { requirements: ["services.plan.shares_written"] }
#         report        { requirements: ["services.run.remote_agent_reports"] }
#         absent        { requirements: ["services.run.remote_agent_reports"] }
#         agent-refused { requirements: ["services.run.remote_agent_refused"] }
#         not-its-own   { requirements: ["services.run.remote_agent_refused", "services.run.remote_agent_reports"] }
#         caps          { requirements: ["engine.orchestrator.run.caps_of_a_host", "services.run.share_says_what_a_wire_brings"] }
#         lacking       { requirements: ["services.run.share_says_what_a_wire_brings"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwut.plan <hosts file> --shares=<directory>' (spec/63 section 15,
         D-42, D-43): the cases that other hosts run, cut among ALL the hosts
         of their toolboxes, written per host as THE PLAN OF ITS SHARE
         (intend/82 H-2; spec/63 D-77: '<host>.plan.json'). Nothing starts.
         MEASURED before (main 82ed9996): a share was a wishlist,
         '<host>.txt'; the host planned again from it.

THE PROJECT   the place 'lab' has the tool 'far', 'rig' the tool 'deep';
              the hosts file puts 'lab' on r1 and r2, 'rig' on r3 and r4.

    one/TEST     test-a.sh x y z   far     } 'dependency' ties b to a:
                 test-b.sh         far     } ONE UNIT of four cases
    two/TEST     test-c.sh p q     far
                 test-d.sh         far
    three/TEST   test-e.sh         far
                 test-f.sh         deep
    four/TEST    test-g.sh         --      needs no tool: this host
                 test-h.sh         lost    a tool that this host lacks

         'hwut.run.remote_agent <host> <toolboxes> --plan <share>
         --reports=<directory>' (D-44, R-2): the host operates the plan of
         its share and REPORTS; it writes no verdict.

CHOICES: cut, alike, wish, refused, report, absent, agent-refused,
         not-its-own, caps, lacking;

cut       what the face says, and every file it writes. The unit of four
          goes first, to r1; the next largest to the host with the fewest;
          'test-f.sh' to the first host of 'rig', r4 gets none and no file;
          the case without a place in 'none.txt' under its reason, exit 4.
alike     cut twice: the same files, byte for byte. (The run that collects
          what the hosts report does not cut again: it reads these files,
          spec/63 D-87.) And A SHARE IS A PLAN: read back
          ('share_file.read'), it is one of its host, and its cases are as
          many as the cut says.
caps      the limits that a host states stand in its share (intend/85 law 31):
          r1 states 10 s, 'test-b.sh' of its share 1 s and sleeps 2 s: ok
          there. r2 states none.
wish      the wish narrows the cut: 'test-c*' alone; a wish that leaves no
          case to another host: exit 3.
refused   '--shares' without a hosts file; into a directory that holds
          something; two hosts files. Each before anything is read.
report    r1 runs its share -- 'test-b.sh' is made red on purpose --: what
          the face says, exit 0 WITH THE RED CASE IN IT; its report, line by
          line: the head, the events by kind, every record, 'plan.done' last;
          every record is one that the run that books can read; and NO
          'BOOK/' stands in the tree afterwards.
absent    r3 runs its share and lacks the tool: exit 4, the report whole,
          no record in it.
agent-refused
          no words; no plan; a toolbox that the project does not define; a
          share that does not stand, that is no JSON, that is no share, that
          is of another form of the talk, whose plan is none; a plan that
          names a case this tree does not hold (no report is left); a report
          that stands already.
not-its-own
          r1 is handed the share of r3: the file says whose it is -- refused
          before anything runs, no report is made.
          MEASURED before (main 82ed9996): a share was a list of cases; r1
          read r3's, found none of its own after planning, and removed the
          report it had begun.
lacking   THE SHARE SAYS WHAT A WIRE BRINGS BESIDE THE PLAN (spec/63 D-91):
          this machine promises the tool 'lost' and lacks it. The share of r1
          says what r1 provides; r1
          places every case of its plan as it was placed here and runs it.
          MEASURED before (main 2d6c835a, and on GitHub, 'census-hosts' of
          2026-12-29: 'iverilog', promised here and in a container): the
          share said neither, the agent took 'local' to lack nothing, placed
          the case there, and REFUSED its whole share -- "the plan that was
          handed over names '...'; this tree does not hold it" --, 74 cases
          for one.
______________________________________________________________________________
"""
import json
import os
import sys

import config                                                # noqa: F401

from hwut.auxiliary.remove_tree                  import remove_tree
from hwut.engine.orchestrator.plan               import plan_data
from hwut.engine.orchestrator.plan.form          import E_TaskKind
from hwut.services.lib                           import share_file
from hwut.services.plan                          import main as plan_main

import spread
from spread import (HOSTS, TEST_TUPLE, agent, project, slowed,     # noqa: F401
                    report_shown, said, shown)


def test_cut():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "ci.conf", "--shares=shares")
    shown(root, "shares")
    remove_tree(root)


def test_alike():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "ci.conf", "--shares=first")
    said(root, plan_main, "ci.conf", "--shares=second")
    text_db = {directory: {name: open(os.path.join(root, directory,
                                                   name)).read()
                           for name in sorted(os.listdir(
                               os.path.join(root, directory)))}
               for directory in ("first", "second")}
    print("cut twice, the same files with the same bytes: %s"
          % (text_db["first"] == text_db["second"]))
    case_n_db = {entry["host"]: entry["cases"]
                 for entry in json.loads(text_db["first"]["matrix.json"])}
    for host in ("r1", "r2"):
        share = share_file.read(os.path.join(root, "first",
                                             share_file.NAME % host), host)
        plan  = plan_data.plan_of(share["plan"])
        print("the share of %s, read back: a plan of its host, its cases as "
              "many as the cut says: %s"
              % (host, sum(1 for node in plan
                           if node.kind is E_TaskKind.TEST)
                       == case_n_db[host]))
    remove_tree(root)


def test_wish():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "ci.conf", "--shares=shares", "--glob", "test-c*")
    shown(root, "shares")
    said(root, plan_main, "ci.conf", "--shares=none-of-it", "--glob",
         "test-g*")
    remove_tree(root)


def test_refused():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "--shares=shares")
    os.makedirs(os.path.join(root, "full"))
    open(os.path.join(root, "full", "r1.plan.json"), "w").close()
    said(root, plan_main, "ci.conf", "--shares=full")
    with open(os.path.join(root, "ci-2.conf"), "w") as handle:
        handle.write(HOSTS)
    said(root, plan_main, "ci.conf", "ci-2.conf", "--shares=shares")
    print("written by a refused call: %s"
          % os.path.exists(os.path.join(root, "shares")))
    remove_tree(root)


def book_n(root):
    """RETURN: int, how many directories 'BOOK' stand below 'root'."""
    return sum("BOOK" in name_list for _, name_list, _ in os.walk(root))


def test_report():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "ci.conf", "--shares=shares")
    with open(os.path.join(root, "one", "TEST", "GOOD", "test-b.sh.txt"),
              "w") as handle:
        handle.write("another line\n<hwut-end>\n")
    agent(root, "r1", "lab", "--plan", "shares/r1.plan.json",
          "--reports=reports", "--jobs=1")
    report_shown(root, "reports/r1.report")
    print("directories 'BOOK' in the tree afterwards: %i" % book_n(root))
    remove_tree(root)


def test_absent():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "ci.conf", "--shares=shares")
    agent(root, "r3", "rig", "--plan", "shares/r3.plan.json",
          "--reports=reports", "--jobs=1")
    report_shown(root, "reports/r3.report")
    remove_tree(root)


def test_agent_refused():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "ci.conf", "--shares=shares")
    with open(os.path.join(root, "shares", "r1.plan.json")) as handle:
        good = json.load(handle)

    def share_written(name, **key_db):
        """RETURN: None. The share of r1 as the file 'name', with 'key_db'
        in place of what it says."""
        with open(os.path.join(root, name), "w") as handle:
            json.dump(dict(good, **key_db), handle)

    with open(os.path.join(root, "empty.txt"), "w") as handle:
        handle.write("# nothing\n")
    share_written("other-kind.json", kind="hwut.report")
    share_written("older.json", record=2)
    share_written("no-plan.json", plan={"nodes": []})
    foreign = json.loads(json.dumps(good["plan"]))
    for node in foreign["nodes"]:
        if node["file"] == "test-b.sh": node["file"] = "test-z.sh"
    for link in foreign["links"]:
        for end in (link["source"], link["target"]):
            if end[1] == "test-b.sh": end[1] = "test-z.sh"
    share_written("foreign.json", plan=foreign)
    own = ("--plan", "shares/r1.plan.json", "--reports=reports")
    agent(root)
    agent(root, "r1", "lab", "--reports=reports")
    agent(root, "r1", "labb", *own)
    for name in ("none.json", "empty.txt", "other-kind.json", "older.json",
                 "no-plan.json", "foreign.json"):
        agent(root, "r1", "lab", "--plan", name, "--reports=reports")
    report_shown(root, "reports/r1.report")
    agent(root, "r1", "lab", *own, "--jobs=1")
    agent(root, "r1", "lab", *own, "--jobs=1")
    remove_tree(root)


def test_not_its_own():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "ci.conf", "--shares=shares")
    agent(root, "r1", "lab", "--plan", "shares/r3.plan.json",
          "--reports=reports", "--jobs=1")
    report_shown(root, "reports/r1.report")
    remove_tree(root)


def test_lacking():
    """RETURN: None. See the head of this file."""
    root = project(test_tuple=tuple(test for test in TEST_TUPLE
                                    if test[3] in ("lab.far", "lost")))
    said(root, plan_main, "ci.conf", "--shares=shares")
    with open(os.path.join(root, "shares", "r1.plan.json")) as handle:
        share = json.load(handle)
    print("the share of r1: provides %s; %i case(s)"
          % (json.dumps(share["provides"]),
             sum(1 for node in share["plan"]["nodes"]
                 if node["kind"] == "TEST")))
    agent(root, "r1", "lab", "--plan", "shares/r1.plan.json",
          "--reports=reports", "--jobs=1")
    report_shown(root, "reports/r1.report")
    remove_tree(root)


def test_caps():
    """RETURN: None. See the head of this file."""
    root = project(HOSTS.replace("    r1 { ",
                                 "    r1 { caps { timeout_sec: 10 }, "))
    slowed(root, "one/TEST/test-b.sh")
    said(root, plan_main, "ci.conf", "--shares=shares")
    for host in ("r1", "r2"):
        with open(os.path.join(root, "shares", "%s.plan.json" % host)) as handle:
            print("the share of %s: caps %s"
                  % (host, json.dumps(json.load(handle)["caps"])))
    agent(root, "r1", "lab", "--plan", "shares/r1.plan.json",
          "--reports=reports", "--jobs=1")
    report_shown(root, "reports/r1.report")
    remove_tree(root)


{"cut": test_cut, "alike": test_alike, "wish": test_wish,
 "refused": test_refused, "report": test_report, "absent": test_absent,
 "agent-refused": test_agent_refused,
 "not-its-own": test_not_its_own,
 "lacking": test_lacking, "caps": test_caps}[sys.argv[1]]()
print("<hwut-end>")
