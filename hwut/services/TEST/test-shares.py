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
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwut.plan <hosts file> --shares=<directory>' (spec/63 section 15,
         D-42, D-43): the cases that other hosts run, cut among ALL the hosts
         of their toolboxes, written per host as a wishlist. Nothing starts.

THE PROJECT   the toolbox 'lab' serves the tool 'far', 'rig' the tool 'deep';
              the hosts file puts 'lab' on r1 and r2, 'rig' on r3 and r4.

    one/TEST     test-a.sh x y z   far     } 'dependency' ties b to a:
                 test-b.sh         far     } ONE UNIT of four cases
    two/TEST     test-c.sh p q     far
                 test-d.sh         far
    three/TEST   test-e.sh         far
                 test-f.sh         deep
    four/TEST    test-g.sh         --      needs no tool: this host
                 test-h.sh         lost    a tool that no toolbox holds

         'hwut.run.remote_agent <host> <toolboxes> --wishlist <share>
         --reports=<directory>' (D-44, R-2): the host runs its share and
         REPORTS; it writes no verdict.

CHOICES: cut, alike, wish, refused, report, absent, agent-refused,
         not-its-own;

cut       what the face says, and every file it writes. The unit of four
          goes first, to r1; the next largest to the host with the fewest;
          'test-f.sh' to the first host of 'rig', r4 gets none and no file;
          the case without a place in 'none.txt' under its reason, exit 4.
alike     cut twice: the same files, byte for byte -- the run that collects
          what the hosts report cuts again. And A SHARE IS A WISHLIST: the
          cut of 'hwut.plan --wishlist <share>' holds its cases, no other.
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
          no words; no wishlist; a toolbox that the project does not define;
          a wishlist that cannot be read, that is empty, that names no case
          of this tree (no report is left); a report that stands already.
not-its-own
          r1 is handed the share of r3: no case of it is r1's -- refused, no
          report is left. Its own share and r3's in one list: it runs its
          own, and NAMES the case it did not run.
______________________________________________________________________________
"""
import os
import sys

import config                                                # noqa: F401

from hwut.auxiliary.remove_tree                  import remove_tree
from hwut.services.plan                          import main as plan_main

from spread import (HOSTS, TEST_TUPLE, agent, project,     # noqa: F401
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
    for host in ("r1", "r2"):
        again = "again-%s" % host
        said(root, plan_main, "ci.conf", "--wishlist", "first/%s.txt" % host,
             "--shares=%s" % again)
        cut_list = sorted(
            line for name in os.listdir(os.path.join(root, again))
            if name.endswith(".txt")
            for line in open(os.path.join(root, again,
                                          name)).read().splitlines())
        print("the share of %s, read as a wishlist and cut again: its cases, "
              "and no other: %s"
              % (host, cut_list == sorted(
                     text_db["first"]["%s.txt" % host].splitlines())))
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
    open(os.path.join(root, "full", "r1.txt"), "w").close()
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
    agent(root, "r1", "lab", "--wishlist", "shares/r1.txt",
          "--reports=reports", "--jobs=1")
    report_shown(root, "reports/r1.report")
    print("directories 'BOOK' in the tree afterwards: %i" % book_n(root))
    remove_tree(root)


def test_absent():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "ci.conf", "--shares=shares")
    agent(root, "r3", "rig", "--wishlist", "shares/r3.txt",
          "--reports=reports", "--jobs=1")
    report_shown(root, "reports/r3.report")
    remove_tree(root)


def test_agent_refused():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "ci.conf", "--shares=shares")
    for name, text in (("empty.txt", "# nothing\n"),
                       ("foreign.txt", "nine/TEST/test-z.sh\n")):
        with open(os.path.join(root, name), "w") as handle:
            handle.write(text)
    share = ("--wishlist", "shares/r1.txt", "--reports=reports")
    agent(root)
    agent(root, "r1", "lab", "--reports=reports")
    agent(root, "r1", "labb", *share)
    agent(root, "r1", "lab", "--wishlist", "none.txt", "--reports=reports")
    agent(root, "r1", "lab", "--wishlist", "empty.txt", "--reports=reports")
    agent(root, "r1", "lab", "--wishlist", "foreign.txt", "--reports=reports")
    report_shown(root, "reports/r1.report")
    agent(root, "r1", "lab", *share, "--jobs=1")
    agent(root, "r1", "lab", *share, "--jobs=1")
    remove_tree(root)


def test_not_its_own():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "ci.conf", "--shares=shares")
    agent(root, "r1", "lab", "--wishlist", "shares/r3.txt",
          "--reports=reports", "--jobs=1")
    report_shown(root, "reports/r1.report")
    with open(os.path.join(root, "both.txt"), "w") as handle:
        for name in ("r1", "r3"):
            with open(os.path.join(root, "shares", name + ".txt")) as share:
                handle.write(share.read())
    agent(root, "r1", "lab", "--wishlist", "both.txt", "--reports=reports",
          "--jobs=1")
    report_shown(root, "reports/r1.report")
    remove_tree(root)


{"cut": test_cut, "alike": test_alike, "wish": test_wish,
 "refused": test_refused, "report": test_report, "absent": test_absent,
 "agent-refused": test_agent_refused,
 "not-its-own": test_not_its_own}[sys.argv[1]]()
print("<hwut-end>")
