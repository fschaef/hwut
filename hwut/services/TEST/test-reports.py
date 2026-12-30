#! /usr/bin/env python3
#
# @hwut {
#     title:    "hwut.run <hosts file> --reports: the hosts report, one run books"
#     choices {
#         collected { requirements: ["services.run.reports_collected", "engine.orchestrator.exploration.host_answers_by_report"] }
#         red       { requirements: ["services.run.reports_collected"] }
#         missing   { requirements: ["services.run.report_not_taken"] }
#         other     { requirements: ["services.run.report_not_taken"] }
#         cut       { requirements: ["services.run.report_not_taken"] }
#         twice     { requirements: ["engine.orchestrator.run.reported_more_than_once"] }
#         foreign   { requirements: ["engine.orchestrator.run.reported_more_than_once"] }
#         own       { requirements: ["engine.orchestrator.run.reported_more_than_once"] }
#         shares    { requirements: ["services.run.cut_read"] }
#         excluded  { requirements: ["services.run.report_host_excluded"] }
#         host-report { requirements: ["services.report.host_alone"] }
#         refused   { requirements: ["services.run.reports_refused"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE RUN THAT BOOKS WHAT ITS HOSTS REPORTED (spec/63 section 15,
         S-5b3; D-55, D-57, D-60, R-3). "the runners only report, they do
         not write verdicts" (ruled 2026-12-26, 07:54).

The project of 'spread.py', its four hosts of the kind 'github.action', and
without the test of the tool that no toolbox holds:

    lab on r1, r2    one/TEST a x, y, z + b;   two/TEST c p, q + d;
                     three/TEST e
    rig on r3, r4    three/TEST f
    this host        four/TEST g

A choice cuts the shares ('hwut.plan --shares'), lets hosts report
('hwut.run.remote_agent'), and then calls

    hwut.run ci.conf --reports=reports --shares=shares

What is printed of it: its exit, RESULTS, its NOTEs, the cases that it showed
(from its events, in order of their names: the reports are read side by side),
and every line of every 'BOOK/hwut-verdicts.csv' -- test, choice, verdict,
'env', report.

CHOICES: collected, red, missing, other, cut, twice, foreign, own, shares,
         excluded, refused;

collected r1, r2, r3 report their shares; r4 has no case. Every case is
          shown once and booked HERE: 'env' says the toolbox and the host
          that ran it. No 'BOOK/' stood before. 'matrix.json' names the
          runner of each host.
red       one case of r1 is red in its report: FAIL here, 'false' in the
          book, exit 1.
missing   r3 never reported: its NOTE, its case skipped and not booked, exit
          4; the others are booked.
other     the report of r3 is of another hwut; of another revision; of
          another host; no report at all: each time its NOTE, and nothing of
          it is booked.
cut       the report of r1 ends behind its second case, without
          'plan.done': NOT FUNCTIONAL, the cases that ended in it are booked,
          the rest skipped. Then it ends behind the record of a red case,
          before the line that says the case ended: A CASE IS REPORTED WHERE
          ITS END STANDS -- that case is skipped, nothing false is booked
          that the run did not show.
twice     A CASE REPORTED MORE THAN ONCE: r2 reports the share of r1 beside
          its own. All true: true, 'env' names both, in the order of the
          hosts file. One of them red at r1: false, r1 first. Red at r2 and
          green at r1: false, r2 first. The run shows each case once, as it
          is booked.
foreign   r1 never reports, r2 reports the share of r1 too: a case that is
          reported by a host whose part it is not, once, is booked. The NOTE
          of r1 counts no case as skipped.
own       r1 reports a case that this host runs itself: one line, 'env'
          names both. Then the same with that case red at r1 and green here:
          the book says false; the run shows the case again, as r1 has it,
          says so, and RESULTS counts it as failed -- WHAT IS BOOKED IS
          SHOWN (spec/63 E-58; measured before: "10 ok, 0 fail" over that
          false line). A case shown more than once stands on one line, in
          the order in which it was shown.
shares    THE CUT IS READ, NOT MADE AGAIN (spec/63 o-24 (a), read out of
          intend/82 H-2: the plan that a host was handed is the one
          statement of what it has). The shares are cut and reported; the
          report of r1 ends behind its second case; then the hosts file is
          TURNED ROUND ('lab: [ "r2", "r1" ]'). The run still holds r1 to
          what it was handed: its two cases that are not reported are
          untested. MEASURED before (main c17d7476, which cut again from
          the file as it then stood): "RESULTS: 8 ok, 0 fail", "0 case(s)
          skipped" -- two cases that were handed and never ran were in no
          count. Then what is refused, exit 2, before anything is read or
          run: '--reports' without '--shares'; '--shares' without a hosts
          file; what is no directory; a share of no host of the file; a
          share that does not read; and a cut that leaves a case of this
          run to nobody (the share of r2 taken away).
host-report  'hwut.report --host <host>' NAMES THE DIRECTORIES OF THAT HOST
          ALONE (the list of errors, D-139; note of intend/85: "a test left
          out is not asked for: not run, not counted, not said"). Every
          host reported, the run booked; '--host r1': the directory r1 ran
          in, its cases, one line in SUMMARY.
          MEASURED before (main 62441451): the three directories of the
          other hosts beside it, each with a head and '(no case selected
          here)', each with a line '0 [OK]' in SUMMARY.

excluded  '--exclude-host <host>' TAKES OUT A HOST THAT ANSWERS BY A REPORT
          (ruled 2026-12-29; the book's D-134). Its share is out of the
          run: its cases are not asked for -- no result, not counted, no
          NOTE --, its report is not read, and the run ends 0 where the
          rest is green. The other hosts of its list keep their shares.
          The project's register holds every case (all reported and
          collected once; then the verdicts of that run are taken away, as
          on a new revision). Then: r2 never reports -- exit 4, and the
          NOTE names the remedy; with '--exclude-host r2' -- "6 ok", exit
          0, six lines booked; THE GATE still finds the four cases
          untested on the revision, NO-GO, exit 4: that is the gate's
          word, not the run's. r2 reports and is taken out all the same:
          nothing of its report is read. r1, THE FIRST OF ITS LIST, is
          taken out: r2 keeps its share.
          MEASURED before (main 1061a727): with '--exclude-host r2' the
          run said what it says without it -- "4 untested", the NOTE, exit
          4 --, and with r2's report standing it booked r2's cases ("10
          ok"): a host that is not the first of its list was not taken
          out at all. With '--exclude-host r1' the whole toolbox went, and
          the report of r2 was called NOT FUNCTIONAL ("its record of
          'test-c.sh' is of 'two/TEST', no directory of this run"), exit 4.
refused   '--reports' without a hosts file; a hosts file without a host that
          answers by a report; what is no directory; a report of no host of
          the file; hosts that answer by a report and no '--reports'.
          And WHAT A HOST IS TOLD BESIDE ITS PLAN (intend/82 H-2; spec/63
          D-77): what governs the run and where the toolboxes are taken
          from -- no selection (the plan names the cases), not '--reports'
          and not '--jobs', which stand here; read back there, it is the
          same. MEASURED before (main 82ed9996): the command line itself,
          without '--reports' and '--jobs'.
______________________________________________________________________________
"""
import json
import os
import re
import subprocess
import sys

import config

from hwut.auxiliary.remove_tree         import remove_tree
from hwut.engine.platforms.identity     import identity
from hwut.engine.orchestrator.plan.wish import Wish
from hwut.services                      import run as run_face
from hwut.services.gate                 import main as gate_main
from hwut.services.plan                 import main as plan_main

from spread import (TEST_TUPLE, agent, book_shown, crafted_share, project,
                    said)

HOSTS = '''hosts {
    r1 { kind: "github.action", provides: [ "lab" ] }
    r2 { kind: "github.action", runner: "ubuntu-22.04", provides: [ "lab" ] }
    r3 { kind: "github.action", provides: [ "rig" ] }
    r4 { kind: "github.action", provides: [ "rig" ] }
    local { provides: [ "own" ] }
}
'''
TESTS = tuple(test for test in TEST_TUPLE if test[3] != "lost")
GOOD_B = "one/TEST/GOOD/test-b.sh.txt"
GOOD_G = "four/TEST/GOOD/test-g.sh.txt"


def cut(own_f=False):
    """RETURN: str, the root of a new project with its shares cut; what the
    cut said is not printed. 'own_f': 'test-g.sh' needs the tool 'own', of
    this machine: another host could have it too."""
    root = project(HOSTS, TESTS if not own_f else
                   tuple(test[:3] + ("own",) if test[1] == "test-g.sh"
                         else test for test in TESTS))
    before = os.getcwd()
    os.chdir(root)
    try:
        plan_main(["ci.conf", "--shares=shares"], write=lambda line: None)
    finally:
        os.chdir(before)
    return root


def reported(root, host, toolboxes, also=None, red=None):
    """RETURN: None. The host 'host' with 'toolboxes' operated the plan of
    its share and reported -- or a plan CRAFTED for it of what 'also' names,
    one after another: a share ('.plan.json') or a case; what the cut would
    not hand it ('spread.crafted_share') --; 'red': a GOOD file that differs
    while it runs, so that its case is red in the report."""
    share = "shares/%s.plan.json" % host if also is None \
            else crafted_share(root, host, toolboxes, also)
    if red: written(root, red, "another\n<hwut-end>\n")
    try:
        agent(root, host, toolboxes, "--plan", share,
              "--reports=reports", "--jobs=1", tool_tuple=("far", "deep"))
    finally:
        if red: written(root, red, "<hwut-end>\n")


def written(root, name, text):
    """RETURN: None. The file 'name' of 'root' holds 'text'."""
    with open(os.path.join(root, name), "w") as handle: handle.write(text)


def doctored(root, host, head_db=None, line_n=None, text=None):
    """RETURN: None. The report of 'host' with its head changed by 'head_db',
    cut to its first 'line_n' lines, or holding 'text' and no more."""
    path = os.path.join(root, "reports", "%s.report" % host)
    line_list = open(path).read().splitlines()
    if head_db is not None:
        line_list[0] = json.dumps(dict(json.loads(line_list[0]), **head_db))
    if line_n is not None: line_list = line_list[:line_n]
    written(root, path, text if text is not None
                        else "\n".join(line_list) + "\n")


def collected(root, *word_tuple, book_f=True):
    """RETURN: None. 'hwut.run' with 'word_tuple' -- none: 'ci.conf
    --reports=reports --shares=shares' -- in 'root': what the head of this
    file says is printed of it."""
    word_list = list(word_tuple or ("ci.conf", "--reports=reports",
                                    "--shares=shares"))
    events    = os.path.join(root, "events.jsonl")
    done = subprocess.run(
        [os.path.join(config.HWUT_DIRECTORY, "bin", "hwut.run"), *word_list,
         "--plain", "--jobs=1", "--events", events],
        cwd=root, capture_output=True, text=True,
        timeout=600,    # a wall clock stops what never ends: wide
        env=dict(os.environ,
                 PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY)))
    print("$ hwut.run %s   [exit %i]" % (" ".join(word_list), done.returncode))
    said_list = [line for line in (done.stdout + done.stderr).splitlines()
                 if re.match(r"(RESULTS:|NOTE: |REFUSED)", line)
                 and "verdicts for" not in line]
    for line in sorted(said_list, key=lambda line: (line[:4] == "NOTE", line)):
        #  NO FACT OF THE DAY IN A GOOD: seconds; the version of this hwut.
        line = line.replace("this is %s" % identity()["version"],
                            "this is <this hwut>")
        print("    %s" % re.sub(r", [\d.]+ \[sec\].*$", "", line))
    case_db = {}
    if os.path.exists(events):
        #  '<seconds>:run-ended:<directory>,<task>,<kind>,<good>,<verdict>,..'
        for line in open(events):
            word_list = line.rstrip("\n").split(":", 2)
            if len(word_list) == 3 and word_list[1] == "run-ended":
                field_list = word_list[2].split(",")
                case_db.setdefault("%s %s" % (field_list[0], field_list[1]),
                                   []).append(field_list[4])
        os.remove(events)
    for case, verdict_list in sorted(case_db.items()):
        print("    shown   %s: %s" % (case, ", then ".join(verdict_list)))
    if book_f: book_shown(root)


def all_reported(root, **word_db):
    """RETURN: None. r1, r2 and r3 reported their shares; 'word_db' what
    'reported' is told beyond that for r1."""
    reported(root, "r1", "lab", **word_db)
    reported(root, "r2", "lab")
    reported(root, "r3", "rig")


def test_host_report():
    """RETURN: None. See the head of this file."""
    import contextlib
    import io
    root = cut()
    with contextlib.redirect_stdout(io.StringIO()):
        all_reported(root)
        collected(root)
    done = subprocess.run(
        [os.path.join(config.HWUT_DIRECTORY, "bin", "hwut.report"),
         "--host", "r1", "--plain"],
        cwd=root, capture_output=True, text=True, timeout=600,
        env=dict(os.environ,
                 PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY)))
    print("$ hwut.report --host r1   [exit %i]" % done.returncode)
    for line in done.stdout.splitlines():
        if re.search(r"TEST|selected here|RESULTS|\[OK\]|tests\)", line):
            print("    %s" % re.sub(r"\s+\d+y\d+m\d+d \d+h\d+$", "",
                                    line.rstrip()))
    remove_tree(root)


def test_collected():
    """RETURN: None. See the head of this file."""
    root = project(HOSTS, TESTS)
    said(root, plan_main, "ci.conf", "--shares=shares")
    with open(os.path.join(root, "shares", "matrix.json")) as handle:
        for entry in json.load(handle):
            print("    matrix  %s" % json.dumps(entry, sort_keys=True))
    all_reported(root)
    print("directories 'BOOK' before the run that books: %i"
          % sum(1 for _, dir_list, _ in os.walk(root) if "BOOK" in dir_list))
    collected(root)
    remove_tree(root)


def test_red():
    """RETURN: None. See the head of this file."""
    root = cut()
    all_reported(root, red=GOOD_B)
    collected(root)
    remove_tree(root)


def test_missing():
    """RETURN: None. See the head of this file."""
    root = cut()
    reported(root, "r1", "lab")
    reported(root, "r2", "lab")
    collected(root)
    remove_tree(root)


def test_other():
    """RETURN: None. See the head of this file."""
    for title, change_db in (
            ("of another hwut",     {"head_db": {"version": "1.9.9"}}),
            ("of another revision", {"head_db": {"revision": "elsewhere"}}),
            ("of another host",     {"head_db": {"host": "r9"}}),
            ("of records in a form that this hwut does not read",
                                    {"head_db": {"record": 1}}),
            ("no report",           {"text": "this is no report\n"})):
        root = cut()
        all_reported(root)
        doctored(root, "r3", **change_db)
        print("--- the report of r3: %s" % title)
        collected(root)
        remove_tree(root)


def test_cut():
    """RETURN: None. See the head of this file."""
    def line_of(root, kind, nth):
        """RETURN: int, the number of the line of the report of r1 in 'root'
        that is the 'nth' of 'kind': a record, or the end of a case."""
        found_n = 0
        path    = os.path.join(root, "reports", "r1.report")
        for number, line in enumerate(open(path), 1):
            message = json.loads(line)
            found_n += kind in (message.get("kind"),
                                (message.get("event") or {}).get("kind"))
            if found_n == nth: return number

    print("--- the report of r1 ends behind its second case")
    root = cut()
    all_reported(root)
    doctored(root, "r1", line_n=line_of(root, "run-ended", 2))
    collected(root)
    remove_tree(root)
    print("--- its fourth case is red; the report ends behind the record of "
          "that case, before the line that says it ended")
    root = cut()
    all_reported(root, red=GOOD_B)
    doctored(root, "r1", line_n=line_of(root, "platform.record", 4))
    collected(root)
    remove_tree(root)


def test_twice():
    """RETURN: None. See the head of this file."""
    both = ["shares/r2.plan.json", "shares/r1.plan.json"]
    for title, red_db in (("all true", {}),
                          ("red at r1, green at r2", {"r1": GOOD_B}),
                          ("green at r1, red at r2", {"r2": GOOD_B})):
        root = cut()
        reported(root, "r1", "lab", red=red_db.get("r1"))
        reported(root, "r2", "lab", also=both, red=red_db.get("r2"))
        reported(root, "r3", "rig")
        print("--- r2 reports the share of r1 too: %s" % title)
        collected(root)
        remove_tree(root)


def test_foreign():
    """RETURN: None. See the head of this file."""
    root = cut()
    reported(root, "r2", "lab", also=["shares/r2.plan.json",
                                      "shares/r1.plan.json"])
    reported(root, "r3", "rig")
    collected(root)
    remove_tree(root)


def test_own():
    """RETURN: None. See the head of this file."""
    for title, red in (("green at r1, green here", None),
                       ("red at r1, green here",   GOOD_G)):
        root = cut(own_f=True)
        reported(root, "r1", "lab,local",
                 also=["shares/r1.plan.json", "four/TEST/test-g.sh"], red=red)
        reported(root, "r2", "lab")
        reported(root, "r3", "rig")
        print("--- r1 reports a case of this host too: %s" % title)
        collected(root)
        remove_tree(root)


def test_shares():
    """RETURN: None. See the head of this file."""
    print("--- the hosts file is turned round after the cut; the report of "
          "r1 ends behind its second case")
    root = cut()
    all_reported(root)
    number = 0
    for number, line in enumerate(open(os.path.join(root, "reports",
                                                    "r1.report")), 1):
        event = json.loads(line).get("event") or {}
        if event.get("kind") == "run-ended" and event.get("task", "") \
                                                    .endswith(" y"): break
    doctored(root, "r1", line_n=number)
    written(root, "ci.conf", HOSTS.replace("r1", "r0")
                              .replace("r2", "r1").replace("r0", "r2"))
    collected(root, book_f=False)
    print("--- refused")
    written(root, "ci.conf", HOSTS)
    reports = ("ci.conf", "--reports=reports")
    collected(root, *reports, book_f=False)
    collected(root, "--shares=shares", book_f=False)
    collected(root, *reports, "--shares=nowhere", book_f=False)
    written(root, "shares/r9.plan.json", "{}\n")
    collected(root, *reports, "--shares=shares", book_f=False)
    os.remove(os.path.join(root, "shares", "r9.plan.json"))
    kept = open(os.path.join(root, "shares", "r2.plan.json")).read()
    written(root, "shares/r2.plan.json", "{}\n")
    collected(root, *reports, "--shares=shares", book_f=False)
    os.remove(os.path.join(root, "shares", "r2.plan.json"))
    collected(root, *reports, "--shares=shares", book_f=False)
    written(root, "shares/r2.plan.json", kept)
    remove_tree(root)


def test_excluded():
    """RETURN: None. See the head of this file."""
    def report_moved(host, back_f=False):
        """RETURN: None. The report of 'host' is taken away -- or back."""
        name = os.path.join(root, "reports", "%s.report" % host)
        os.replace(*((name + ".kept", name) if back_f
                     else (name, name + ".kept")))

    print("--- every host reports, the run collects: the register holds "
          "every case")
    root = cut()
    all_reported(root)
    collected(root, book_f=False)
    for directory, _, name_list in os.walk(root):
        if os.path.basename(directory) == "BOOK" \
           and "hwut-verdicts.csv" in name_list:
            os.remove(os.path.join(directory, "hwut-verdicts.csv"))
    base = ("ci.conf", "--reports=reports", "--shares=shares")
    print("--- r2 never reported")
    report_moved("r2")
    collected(root, *base, book_f=False)
    print("--- r2 never reported; it is taken out")
    collected(root, *base, "--exclude-host", "r2")
    print("--- 'hwut.gate' after it")
    said(root, gate_main)
    print("--- r2 reported; it is taken out all the same")
    report_moved("r2", back_f=True)
    collected(root, *base, "--exclude-host", "r2", book_f=False)
    print("--- r1, the first of its list, never reported; it is taken out")
    report_moved("r1")
    collected(root, *base, "--exclude-host", "r1", book_f=False)
    remove_tree(root)


def test_refused():
    """RETURN: None. See the head of this file."""
    root = cut()
    all_reported(root)
    plain = 'hosts {\n    pc { provides: [ "lab" ] }\n}\n'
    written(root, "wire.conf", plain)
    collected(root, "--reports=reports", book_f=False)
    collected(root, "wire.conf", "--reports=reports", book_f=False)
    collected(root, "ci.conf", "--reports=nowhere", book_f=False)
    written(root, "reports/r9.report", "")
    collected(root, "ci.conf", "--reports=reports", book_f=False)
    collected(root, "ci.conf")
    remove_tree(root)
    #  WHAT A HOST IS TOLD BESIDE ITS PLAN ('run.far_db_of'), AND READ BACK
    #  THERE ('run.handed_request_of'): no selection, no '--reports', no
    #  '--jobs' -- those stand here.
    request = run_face.Request(
        wish      = Wish(fail_f=True, glob_tuple=("test-c*",),
                         toolbox_tuple=("lab",),
                         ignored_cap_tuple=("memory_mb",)),
        execution = run_face.Execution(worker_max_n=2,
                                       lenient_tuple=("build",),
                                       abort_on_fail_f=True),
        variant   = "OPT.O3")
    told = run_face.far_db_of(request)
    print("of a run '--fail --glob test-c* --toolbox lab --ignore=memory_mb "
          "--jobs=2 --lenient=build --abort-on-first-fail --variant=OPT.O3' "
          "a host is told beside its plan:")
    print("    %s" % ", ".join("%s: %s" % (key, json.dumps(value))
                               for key, value in sorted(told["run"].items())
                               if value))
    there = run_face.handed_request_of(
                dict(json.loads(json.dumps(told)),
                     provides=["lab.far", "lab.execute"]), "r1")
    print("    read back there: the same of the run: %s; nothing selected: "
          "%s; its jobs its own: %s; who provides what: %s"
          % (run_face.far_db_of(there) == told,
             not (there.wish.fail_f or there.wish.glob_tuple),
             there.execution.worker_max_n != 2 or os.cpu_count() == 2,
             there.wish.hosts.provide_tuple))


{"collected": test_collected, "host-report": test_host_report, "red": test_red, "missing": test_missing,
 "other": test_other, "cut": test_cut, "twice": test_twice,
 "foreign": test_foreign, "own": test_own, "shares": test_shares,
 "excluded": test_excluded,
 "refused": test_refused}[sys.argv[1]]()
print("<hwut-end>")
