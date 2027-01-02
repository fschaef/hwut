#! /usr/bin/env python3
#
# @hwut {
#     title:      "A run cut over the hosts of a hosts file: the plan file, and the report of a host"
#     choices {
#         cut           { requirements: ["services.plan.plan_file_written", "engine.orchestrator.plan.share_cut"] }
#         alike         { requirements: ["engine.orchestrator.plan.share_cut"] }
#         wish          { requirements: ["services.plan.plan_file_written"] }
#         durations     { requirements: ["services.plan.cut_by_durations"] }
#         divided       { requirements: ["services.plan.cut_by_durations", "engine.orchestrator.plan.share_divided"] }
#         refused       { requirements: ["services.plan.plan_file_written"] }
#         nowhere       { requirements: ["services.plan.runs_nowhere_needs_no_host"] }
#         tree          { requirements: ["services.plan.page"] }
#         report        { requirements: ["services.run.remote_agent_reports"] }
#         absent        { requirements: ["services.run.remote_agent_reports"] }
#         agent-refused { requirements: ["services.run.remote_agent_refused"] }
#         no-share      { requirements: ["services.run.remote_agent_refused", "services.run.remote_agent_reports"] }
#         caps          { requirements: ["engine.orchestrator.run.caps_of_a_host", "services.run.share_says_what_a_wire_brings"] }
#         lacking       { requirements: ["services.run.share_says_what_a_wire_brings"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwut.plan <hosts file> --json=<file>' (spec/88 3.6 to 3.10; the cut:
         spec/63 D-42, D-43): the cases that other hosts run, cut among ALL
         the hosts of their toolboxes, written into ONE FILE, in it for each
         host THE PLAN OF ITS SHARE (intend/82 H-2). Nothing starts.
         MEASURED before (main af2ff65b): a file for each host, one that
         listed them for a workflow, one for the cases without a place.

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

         'hwut.run.remote_agent <host> --plan=<file> --reports=<directory>'
         (D-44, R-2; spec/88 3.8): the host takes what stands under its
         name, operates that plan and REPORTS; it writes no verdict.

CHOICES: cut, alike, wish, durations, divided, refused, nowhere, tree, report, absent, agent-refused,
         no-share, caps, lacking;

cut       what the face says, and what the file holds. The unit of four
          goes first, to r1; the next largest to the host with the fewest;
          'test-f.sh' to the first host of 'rig'; r4 gets none and has NO
          SECTION: the names below 'hosts' are the hosts to be started;
          the case without a place under 'no_place', exit 4.
alike     cut twice: the same file, byte for byte; the second time over the
          first. (The run that collects what the hosts report does not cut
          again: it reads this file, spec/63 D-87.) And A SHARE IS A PLAN:
          read back ('plan_file.share_of'), its cases are as many as the
          cut says.
caps      the limits that a host states stand in its share (intend/85 law 31):
          r1 states 10 s, 'test-b.sh' of its share 1 s and sleeps 2 s: ok
          there. r2 states none.
wish      the wish narrows the cut: 'test-c*' alone; a wish that leaves no
          case to another host: exit 3.
durations '--durations=<file>', the whole report of an earlier run (spec/88
          3.11). 'test-d.sh' took 59 s there and the seven others 1 to 7 s;
          'test-e.sh' was not measured: it weighs the mean. The cut goes by
          the seconds and says them for every host, how many cases were
          measured, and that 'test-d.sh' alone takes longer than a share. The
          plan of r2 is ranked by them too: 'test-c.sh q' before 'p'. A file
          that does not stand, one that is no report, and a report in which
          no case ran: a NOTE, and the cut 'cut' shows. Without '--json': a
          refusal.
divided   Four runners; 'test-many.sh' took 80 s in four choices, and so
          it is divided among them (spec/88 3.13). 'test-live.sh' took 60 s:
          one process serves its choices ('interactive'), it stays whole.
          Without durations both stay whole.
refused   '--json' without the hosts of a run; over a file that is no plan
          file, which stays as it is; two hosts files; the words that are
          gone, '--shares' and '--format'. Each before anything is read.
nowhere   A CASE THAT RUNS NOWHERE NEEDS NO HOST: 'two/TEST/test-n.sh' has no
          GOOD file and needs a tool of r-1 and r-2. It is in nobody's share
          and stands under 'refused'. The run that books says it, as a run
          of one machine does: "no GOOD file", counted as failed, exit 1.
          MEASURED before (main af2ff65b): the cut gave it to r1, r1 did not
          run it, and the run that books was refused WHOLE, exit 2: "1
          case(s) of this run is in no share".
tree      '--tree' draws what 'hwut.plan' draws without a word; '--tree=json'
          gives it as data, in the envelope of every face; another word is
          refused (spec/88 3.9).
report    r1 runs its share -- 'test-b.sh' is made red on purpose --: what
          the face says, exit 0 WITH THE RED CASE IN IT; its report, line by
          line: the head, the events by kind, every record, 'plan.done' last;
          every record is one that the run that books can read; and NO
          'BOOK/' stands in the tree afterwards.
absent    r3 runs its share and lacks the tool: exit 4, the report whole,
          no record in it.
agent-refused
          no words; no plan; the toolboxes said as they were once; a
          toolbox that the project does not define; a plan file that does
          not stand, that is no JSON, that is none, that is of another form
          of the talk; a share whose plan is none; one that names a case
          this tree does not hold (no report is left); a report that stands
          already.
no-share  r4 has no case, r9 is no host: the file has nothing for them, and
          says for whom it has -- refused before anything runs, no report
          is made.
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
from hwut.engine.orchestrator.plan.duration      import CDurations, packed_of
from hwut.services.lib                           import plan_file
from hwut.services.plan                          import main as plan_main
from hwut.services.run                           import main as run_main

from spread import (HOSTS, TEST_TUPLE, agent, plan_shown, project, slowed,
                    report_shown, said)


def share_of(root, host):
    """RETURN: dict, what 'plan.json' in 'root' has for 'host'."""
    with open(os.path.join(root, "plan.json")) as handle:
        return json.load(handle)["hosts"][host]


def test_cut():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "ci.conf", "--json=plan.json")
    plan_shown(root, "plan.json")
    remove_tree(root)


def test_alike():
    """RETURN: None. See the head of this file."""
    root = project()
    text_list = []
    for _ in range(2):
        said(root, plan_main, "ci.conf", "--json=plan.json")
        with open(os.path.join(root, "plan.json")) as handle:
            text_list.append(handle.read())
    print("cut twice, the same bytes: %s" % (text_list[0] == text_list[1]))
    document = plan_file.read(os.path.join(root, "plan.json"))
    for host in document["hosts"]:
        print("the share of %s, read back: %i case(s)"
              % (host, len(plan_file.case_tuple_of(
                               plan_file.share_of(document, host,
                                                  "plan.json")))))
    remove_tree(root)


def test_wish():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "ci.conf", "--json=plan.json", "--glob", "test-c*")
    plan_shown(root, "plan.json")
    said(root, plan_main, "ci.conf", "--json=none-of-it.json", "--glob",
         "test-g*")
    remove_tree(root)


def line(**message):
    """RETURN: str, 'message' as a line of a report."""
    return json.dumps(message) + "\n"


HEAD = line(kind="report.head", host="local", toolboxes=[], revision="r",
            version="v", compare="c", record=plan_file.RECORD_FORM)
DONE = line(kind="plan.done", exit=0)


def ran(directory, task, seconds):
    """RETURN: str, the two lines of a test of 'directory' that took
    'seconds'."""
    return "".join(line(kind="run.event", event=dict(
                       kind=kind, directory=directory + "/TEST", task=task,
                       task_kind="TEST",
                       when="2027-01-01T10:00:%02i+00:00" % second))
                   for kind, second in (("run-begun", 0),
                                        ("run-ended", seconds)))


def test_durations():
    """RETURN: None. See the head of this file."""
    root = project()
    head, done = HEAD, DONE
    for name, text in (
            ("whole.report", head + ran("two", "test-d.sh", 59)
                             + ran("two", "test-c.sh p", 1)
                             + ran("two", "test-c.sh q", 7)
                             + ran("one", "test-a.sh x", 2)
                             + ran("one", "test-a.sh y", 3)
                             + ran("one", "test-a.sh z", 4)
                             + ran("one", "test-b.sh", 3)
                             + ran("three", "test-f.sh", 5) + done),
            ("broken.report", "no JSON\n"), ("empty.report", head + done)):
        with open(os.path.join(root, name), "w") as handle: handle.write(text)
    def order_said(host):
        """RETURN: None. The tests of the plan of 'host', by their rank."""
        node_list = [node for node in share_of(root, host)["plan"]["nodes"]
                     if node["kind"] == "TEST"]
        print("    the plan of %s: %s" % (host, ", ".join(
              " ".join(filter(None, (node["file"], node["choice"])))
              for node in sorted(node_list, key=lambda n: n["rank"]))))
    said(root, plan_main, "ci.conf", "--json=plan.json",
         "--durations=whole.report")
    order_said("r2")
    for name in ("absent", "broken", "empty"):
        said(root, plan_main, "ci.conf", "--json=plan.json",
             "--durations=%s.report" % name)
    said(root, plan_main, "--durations=whole.report")
    #  WHAT A DESK SENT, and what it does not know by the report behind it: the
    #  hundred seconds of 'test-a.sh x' are the desk's.
    for name, text in (
            ("desk.durations", packed_of(CDurations(
                {("one/TEST/test-a.sh", "x"): 100000}))),
            ("cut.durations", packed_of(CDurations(
                {("one/TEST/test-a.sh", "x"): 100000}))[:-8])):
        with open(os.path.join(root, name), "w") as handle: handle.write(text)
        said(root, plan_main, "ci.conf", "--json=plan.json",
             "--durations=%s" % name, "--durations=whole.report")
    remove_tree(root)


def test_divided():
    """RETURN: None. See the head of this file."""
    four = ("1", "2", "3", "4")
    root = project(test_tuple=(("one", "test-a.sh", (), None),
                               ("one", "test-b.sh", (), None),
                               ("two", "test-many.sh", four, None),
                               ("two", "test-few.sh", ("1", "2"), None),
                               ("three", "test-live.sh", four, None)))
    live = os.path.join(root, "three", "TEST", "test-live.sh")
    with open(live) as handle: text = handle.read()
    with open(live, "w") as handle:
        handle.write(text.replace("@hwut {", "@hwut { interactive: true,"))
    with open(os.path.join(root, "whole.report"), "w") as handle:
        handle.write(HEAD + ran("one", "test-a.sh", 2)
                     + ran("one", "test-b.sh", 1)
                     + "".join(ran("two", "test-many.sh " + choice, 20)
                               + ran("three", "test-live.sh " + choice, 15)
                               for choice in four)
                     + ran("two", "test-few.sh 1", 3)
                     + ran("two", "test-few.sh 2", 3) + DONE)
    for word_tuple in ((), ("--durations=whole.report",)):
        said(root, plan_main, "--runners=ci:4", "--json=plan.json",
             *word_tuple)
        with open(os.path.join(root, "plan.json")) as handle:
            host_db = json.load(handle)["hosts"]
        for host in host_db:
            print("    %s: %s" % (host, ", ".join(
                " ".join(filter(None, (node["file"], node["choice"])))
                for node in share_of(root, host)["plan"]["nodes"]
                if node["kind"] == "TEST")))
    remove_tree(root)


def test_refused():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "--json=plan.json")
    with open(os.path.join(root, "mine.json"), "w") as handle:
        handle.write("{}\n")
    said(root, plan_main, "ci.conf", "--json=mine.json")
    with open(os.path.join(root, "mine.json")) as handle:
        print("the file afterwards: %s" % handle.read().strip())
    with open(os.path.join(root, "ci-2.conf"), "w") as handle:
        handle.write(HOSTS)
    said(root, plan_main, "ci.conf", "ci-2.conf", "--json=plan.json")
    said(root, plan_main, "ci.conf", "--shares=shares")
    said(root, plan_main, "ci.conf", "--format=json")
    print("written by a refused call: %s"
          % os.path.exists(os.path.join(root, "plan.json")))
    remove_tree(root)


def test_nowhere():
    """RETURN: None. See the head of this file."""
    root = project(HOSTS, tuple(test for test in TEST_TUPLE
                                if test[0] in ("one", "two")))
    path = os.path.join(root, "two", "TEST", "test-n.sh")
    with open(path, "w") as handle:
        handle.write('#! /bin/sh\n# @hwut { title: "no nominal", '
                     'execute: "%( lab.far ./test-n.sh )" }\n'
                     'echo "<hwut-end>"\n')
    os.chmod(path, 0o755)
    said(root, plan_main, "--runners=r:2", "--json=plan.json")
    plan_shown(root, "plan.json")
    for host in ("r-1", "r-2"):
        agent(root, host, "--plan=plan.json", "--reports=reports", "--jobs=1")
    line_list = []
    before = os.getcwd()
    os.chdir(root)
    try:
        code = run_main(["--plan=plan.json", "--reports=reports", "--plain",
                         "--jobs=1"], write=line_list.append)
    finally:
        os.chdir(before)
    print("$ hwut.run --plan=plan.json --reports=reports   [exit %i]" % code)
    for line in line_list:
        if "no GOOD" in line or line.startswith(("RESULTS", "REFUSED")):
            print("    %s" % line.strip().split("  ||")[0]
                                 .split(" [sec]")[0].rsplit(", ", 1)[0])
    remove_tree(root)


def test_tree():
    """RETURN: None. See the head of this file."""
    root = project(test_tuple=tuple(test for test in TEST_TUPLE
                                    if test[0] in ("one", "four")))
    said(root, plan_main, "ci.conf", "--tree")
    text_list, before = [], os.getcwd()
    os.chdir(root)
    try:
        for word_list in ([], ["--tree"], ["--tree=json"]):
            line_list = []
            plan_main(["ci.conf", *word_list], write=line_list.append)
            text_list.append("\n".join(line_list))
    finally:
        os.chdir(before)
    print("without a word the same: %s" % (text_list[0] == text_list[1]))
    document = json.loads(text_list[2])
    print("as data: format %s, face %s, %i test(s), %i row(s)"
          % (document["format"], document["face"], document["test_n"],
             len(document["row_tuple"])))
    said(root, plan_main, "ci.conf", "--tree=xml")
    remove_tree(root)


def book_n(root):
    """RETURN: int, how many directories 'BOOK' stand below 'root'."""
    return sum("BOOK" in name_list for _, name_list, _ in os.walk(root))


def test_report():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "ci.conf", "--json=plan.json")
    with open(os.path.join(root, "one", "TEST", "GOOD", "test-b.sh.txt"),
              "w") as handle:
        handle.write("another line\n<hwut-end>\n")
    agent(root, "r1", "--plan=plan.json",
          "--reports=reports", "--jobs=1")
    report_shown(root, "reports/r1.report")
    print("directories 'BOOK' in the tree afterwards: %i" % book_n(root))
    remove_tree(root)


def test_absent():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "ci.conf", "--json=plan.json")
    agent(root, "r3", "--plan=plan.json",
          "--reports=reports", "--jobs=1")
    report_shown(root, "reports/r3.report")
    remove_tree(root)


def test_agent_refused():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "ci.conf", "--json=plan.json")
    with open(os.path.join(root, "plan.json")) as handle:
        good = json.load(handle)

    def file_written(name, share=None, **key_db):
        """RETURN: None. 'plan.json' as the file 'name', with 'key_db' in
        place of what it says, or 'share' in place of what the share of r1
        says."""
        document = dict(json.loads(json.dumps(good)), **key_db)
        document["hosts"]["r1"].update(share or {})
        with open(os.path.join(root, name), "w") as handle:
            json.dump(document, handle)

    with open(os.path.join(root, "empty.txt"), "w") as handle:
        handle.write("# nothing\n")
    file_written("other-kind.json", kind="hwut.report")
    file_written("older.json", record=2)
    file_written("no-plan.json", {"plan": {"nodes": []}})
    file_written("no-box.json",  {"toolboxes": ["labb"]})
    foreign = json.loads(json.dumps(good["hosts"]["r1"]["plan"]))
    for node in foreign["nodes"]:
        if node["file"] == "test-b.sh": node["file"] = "test-z.sh"
    for link in foreign["links"]:
        for end in (link["source"], link["target"]):
            if end[1] == "test-b.sh": end[1] = "test-z.sh"
    file_written("foreign.json", {"plan": foreign})
    own = ("--plan=plan.json", "--reports=reports")
    agent(root)
    agent(root, "r1", "--reports=reports")
    agent(root, "r1", "lab", *own)
    for name in ("no-box.json", "none.json", "empty.txt", "other-kind.json",
                 "older.json", "no-plan.json", "foreign.json"):
        agent(root, "r1", "--plan=%s" % name, "--reports=reports")
    report_shown(root, "reports/r1.report")
    agent(root, "r1", *own, "--jobs=1")
    agent(root, "r1", *own, "--jobs=1")
    remove_tree(root)


def test_no_share():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "ci.conf", "--json=plan.json")
    for host in ("r4", "r9"):
        agent(root, host, "--plan=plan.json", "--reports=reports", "--jobs=1")
        report_shown(root, "reports/%s.report" % host)
    remove_tree(root)


def test_lacking():
    """RETURN: None. See the head of this file."""
    root = project(test_tuple=tuple(test for test in TEST_TUPLE
                                    if test[3] in ("lab.far", "lost")))
    said(root, plan_main, "ci.conf", "--json=plan.json")
    share = share_of(root, "r1")
    print("the share of r1: provides %s; %i case(s)"
          % (json.dumps(share["provides"]),
             sum(1 for node in share["plan"]["nodes"]
                 if node["kind"] == "TEST")))
    agent(root, "r1", "--plan=plan.json",
          "--reports=reports", "--jobs=1")
    report_shown(root, "reports/r1.report")
    remove_tree(root)


def test_caps():
    """RETURN: None. See the head of this file."""
    root = project(HOSTS.replace("    r1 { ",
                                 "    r1 { caps { timeout_sec: 10 }, "))
    slowed(root, "one/TEST/test-b.sh")
    said(root, plan_main, "ci.conf", "--json=plan.json")
    for host in ("r1", "r2"):
        print("the share of %s: caps %s"
              % (host, json.dumps(share_of(root, host)["caps"])))
    agent(root, "r1", "--plan=plan.json",
          "--reports=reports", "--jobs=1")
    report_shown(root, "reports/r1.report")
    remove_tree(root)


{"cut": test_cut, "alike": test_alike, "wish": test_wish,
 "refused": test_refused, "report": test_report, "absent": test_absent,
 "agent-refused": test_agent_refused, "nowhere": test_nowhere,
 "tree": test_tree, "durations": test_durations, "divided": test_divided,
 "no-share": test_no_share,
 "lacking": test_lacking, "caps": test_caps}[sys.argv[1]]()
print("<hwut-end>")
