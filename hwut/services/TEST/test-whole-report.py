#! /usr/bin/env python3
#
# @hwut {
#     title:   "hwut.run --whole-report: a run as one file; what a red case printed comes home"
#     choices {
#         plain   { requirements: ["services.run.whole_report"] }
#         runners { requirements: ["services.run.whole_report", "engine.orchestrator.run.output_of_a_red_case"] }
#         output  { requirements: ["engine.orchestrator.run.output_of_a_red_case"] }
#         form    { requirements: ["engine.orchestrator.run.output_of_a_red_case"] }
#         refused { requirements: ["services.run.whole_report"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE WAY BACK OF A RUN (spec/88 4.1, 4.2): the whole report
         ('services/lib/run/whole_report.py') and what a red case printed
         ('case.output', 'engine/orchestrator/run/host_record.py').

THE PROJECT   that of 'spread.py' with the directories 'one' and 'two', without
              a hosts file. Two cases are red: 'one/TEST/test-b.sh' prints
              other than its GOOD file says; 'two/TEST/test-e.sh' speaks on
              stderr and breaks down.

CHOICES: plain, runners, output, form, refused;

plain     'hwut.run --whole-report=<file>' on this machine: the file reads as a
          report that is whole; its head says 'local'; every event of the
          run is in it, in order, as '--events' has them; one record per
          line of the books, with the same verdict; the output of the two
          red cases and of no other; the exit.
runners   The same tree cut among two runners: each puts the output of its red
          cases into its report. The file of the run that books holds the
          records and the outputs of the plain run: 'env' alone differs.
output    What is sent of a red case: a file that does not match, by its name,
          and not one that matches; stderr where it spoke; bytes that are no
          text; of a green case nothing, its stderr too.
form      What is no 'case.output' is refused, with what is wrong. In the
          report of a runner: the host's failure, a NOTE, exit 4; its case
          is booked all the same.
refused   The file is a directory, stands and is no report: refused, exit 2,
          nothing run, the file as it was. A report of before is written
          over. A run that is refused leaves none.
______________________________________________________________________________
"""
import csv
import json
import os
import subprocess
import sys
import tempfile
from types import SimpleNamespace

import config                                                     # noqa F401

from hwut.auxiliary.remove_tree                 import remove_tree
from hwut.engine.orchestrator.run               import host_record
from hwut.engine.platforms                      import report
from hwut.services._launch                      import face_argv, face_env
from hwut.services.plan                         import main as plan_main

from spread import TEST_TUPLE, agent, project, said, tool_directory

GOOD_B = "one/TEST/GOOD/test-b.sh.txt"


def red_project():
    """RETURN: str, the root of the project that the head of this file
    describes."""
    root = project("hosts { }\n", tuple(test for test in TEST_TUPLE
                                        if test[0] in ("one", "two")))
    os.remove(os.path.join(root, "ci.conf"))
    written(root, GOOD_B, "another\n<hwut-end>\n")
    path = "two/TEST/test-e.sh"
    written(root, path, '#! /bin/sh\n# @hwut { title: "breaks down", execute: '
                        '"%( lab.far ./test-e.sh )" }\n'
                        'echo "no such device" >&2\nexit 3\n')
    os.chmod(os.path.join(root, path), 0o755)
    written(root, "two/TEST/GOOD/test-e.sh.txt", "<hwut-end>\n")
    return root


def written(root, name, text):
    """RETURN: None. The file 'name' of 'root' holds 'text'."""
    with open(os.path.join(root, name), "w") as handle: handle.write(text)


def run(root, *word_tuple):
    """RETURN: None. 'hwut.run' with 'word_tuple' in 'root', the tools of the
    project on its PATH; its exit and what it refused or noted is printed."""
    env = dict(face_env())
    env["PATH"] = tool_directory(root, ("far", "deep")) + os.pathsep \
                  + env.get("PATH", os.environ["PATH"])
    done = subprocess.run(
        face_argv("hwut.run") + [*word_tuple, "--plain", "--jobs=1",
                                 "--strategy=linear"],
        cwd=root, capture_output=True, text=True,
        timeout=600,    # a wall clock stops what never ends: wide
        env=env)
    print("$ hwut.run %s   [exit %i]" % (" ".join(word_tuple),
                                         done.returncode))
    for line in (done.stdout + done.stderr).splitlines():
        if line.startswith(("REFUSED", "NOTE: host")): print("    %s" % line)


def books_of(root):
    """RETURN: list of tuple, sorted: every line of the books of 'root': the
    directory, the test, the choice, whether it is good."""
    line_list = []
    for directory, _, name_list in os.walk(root):
        if "hwut-verdicts.csv" not in name_list: continue
        with open(os.path.join(directory, "hwut-verdicts.csv")) as handle:
            for row in csv.DictReader(handle, delimiter=";"):
                line_list.append((
                    os.path.relpath(os.path.dirname(directory), root),
                    row["test"], row["choice"] or "-",
                    row["verdict"] == "true"))
    return sorted(line_list)


def of_kind(found, kind):
    """RETURN: list of dict, the lines of the kind 'kind' of the CReport
    'found'."""
    return [message for message in found.message_tuple
            if message["kind"] == kind]


def records_of(found):
    """RETURN: list of tuple, sorted: every record of the CReport 'found', as
    'books_of' has a line of a book."""
    return sorted((message["directory"], message["test"],
                   message["choice"] or "-",
                   bool(host_record.outcome_of(message).result.verdict))
                  for message in of_kind(found, report.RECORD_KIND))


def outputs_of(found):
    """RETURN: list of tuple, sorted: every output of the CReport 'found':
    the directory, the test, the choice, the file, the text."""
    return sorted((message["directory"], message["test"],
                   message["choice"] or "-", message["subject"],
                   message["text"])
                  for message in of_kind(found, report.OUTPUT_KIND))


def shown(root, name):
    """RETURN: CReport, what the file 'name' of 'root' holds; its head, its
    records, its outputs and its last line are printed."""
    path  = os.path.join(root, name)
    found = report.report_read(path)
    print("--- %s: %s" % (name, found.fault or "a report"))
    print("    head: host %s, toolboxes %s, revision %s; ends with "
          "'plan.done': %s"
          % (found.head["host"], ",".join(found.head["toolboxes"]) or "none",
             found.head["revision"], found.whole_f))
    for directory, test, choice, good_f in records_of(found):
        print("    record  %-10s %-10s %-2s %s"
              % (directory, test, choice, "ok" if good_f else "red"))
    for directory, test, choice, subject, text in outputs_of(found):
        print("    output  %-10s %-10s %-2s %s: %s"
              % (directory, test, choice, subject, json.dumps(text)))
    with open(path) as handle:
        print("    last:   %s" % handle.read().splitlines()[-1])
    return found


def test_plain():
    """RETURN: None. See the head of this file."""
    root = red_project()
    run(root, "--whole-report=whole.report", "--events", "events.txt")
    found      = shown(root, "whole.report")
    event_list = [message["event"] for message
                  in of_kind(found, report.EVENT_KIND)]
    with open(os.path.join(root, "events.txt")) as handle:
        #  '<seconds>:<kind>:...'
        kind_list = [line.split(":", 2)[1] for line in handle]
    print("its events are those of '--events', in order: %s"
          % ([event["kind"] for event in event_list] == kind_list))
    print("its records are the lines of the books: %s"
          % (records_of(found) == books_of(root)))
    remove_tree(root)


def test_runners():
    """RETURN: None. See the head of this file."""
    plain = red_project()
    run(plain, "--whole-report=whole.report")
    root = red_project()
    said(root, plan_main, "--runners=ci:2", "--json=plan.json")
    for host in ("ci-1", "ci-2"):
        agent(root, host, "--plan=plan.json", "--reports=reports", "--jobs=1")
        found = report.report_read(os.path.join(root, "reports",
                                                "%s.report" % host))
        for line in outputs_of(found):
            print("    output  %s" % " ".join(line[:4]))
    run(root, "--plan=plan.json", "--reports=reports",
        "--whole-report=whole.report")
    found = shown(root, "whole.report")
    other = report.report_read(os.path.join(plain, "whole.report"))
    print("its records are the lines of the books: %s"
          % (records_of(found) == books_of(root)))
    print("its records are those of the plain run: %s"
          % (records_of(found) == records_of(other)))
    print("its outputs are those of the plain run: %s"
          % (outputs_of(found) == outputs_of(other)))
    print("every record is of a runner: %s"
          % all(message["env"].split(",")[1].startswith("ci-")
                for message in of_kind(found, report.RECORD_KIND)))
    remove_tree(plain)
    remove_tree(root)


def test_output():
    """RETURN: None. See the head of this file."""
    place = tempfile.mkdtemp(prefix="hwut_output_")
    os.makedirs(os.path.join(place, "OUT"))

    def record(verdict, subject_db, recorded_db):
        """RETURN: what 'output_tuple_of' reads of a CRecord: a case
        'test-a.sh x' with that verdict, the files that were compared --
        None: none was -- and those that were recorded."""
        return SimpleNamespace(
            test="test-a.sh", choice="x",
            outcome=SimpleNamespace(
                recorded_db=recorded_db,
                result=SimpleNamespace(
                    verdict=verdict,
                    comparison=None if subject_db is None else
                               SimpleNamespace(
                                   subject_verdict_db=subject_db))))

    def printed(title, *word_tuple):
        """RETURN: None. What is sent of the record of 'word_tuple'."""
        print("## %s" % title)
        message_tuple = host_record.output_tuple_of(
                            "one/TEST", record(*word_tuple), place)
        for message in message_tuple:
            there = json.loads(json.dumps(message))
            print("    %-10s %s%s"
                  % (there["subject"], json.dumps(there["text"]),
                     "" if host_record.fault_of_output(there) is None
                     else " -- NOT READ"))
        if not message_tuple: print("    nothing")
    both = {"stdout": "a\n", "log.txt": "b\n"}
    printed("green", True, {"stdout": True, "log.txt": True}, both)
    printed("one file of two is red", False,
            {"stdout": True, "log.txt": False}, both)
    printed("nothing was compared, one file was recorded", False, None,
            {"stdout": "half\n"})
    printed("nothing was recorded", False, {"stdout": False}, None)
    with open(os.path.join(place, "OUT", "test-a.sh--x.err"), "wb") as handle:
        handle.write(b"no such device \xff\n")
    printed("it spoke on stderr, and no text alone", False, None, None)
    printed("green, and it spoke on stderr", True, {"stdout": True}, both)
    remove_tree(place)


def test_form():
    """RETURN: None. See the head of this file."""
    good = {"kind": "case.output", "directory": "one/TEST",
            "test": "test-b.sh", "choice": None, "subject": "stdout",
            "text": "x\n"}
    for title, message in (
            ("as it is written",    good),
            ("another kind",        dict(good, kind="platform.record")),
            ("no text",             dict(good, text=None)),
            ("a test of no name",   dict(good, test=["a"])),
            ("a key left out",      {key: value for key, value in good.items()
                                     if key != "subject"}),
            ("a key too many",      dict(good, path="/etc/x")),
            ("no object",           "x")):
        print("  %-20s %s" % (title, host_record.fault_of_output(message)
                                     or "read"))
    root = red_project()
    said(root, plan_main, "--runners=ci:1", "--json=plan.json")
    agent(root, "ci-1", "--plan=plan.json", "--reports=reports", "--jobs=1")
    path = os.path.join(root, "reports", "ci-1.report")
    with open(path) as handle: line_list = handle.read().splitlines()
    for index, line in enumerate(line_list):
        message = json.loads(line)
        if message["kind"] == "case.output" and message["test"] == "test-b.sh":
            line_list[index] = json.dumps(dict(message, text=["x"]))
    written(root, "reports/ci-1.report", "\n".join(line_list) + "\n")
    run(root, "--plan=plan.json", "--reports=reports",
        "--whole-report=whole.report")
    found = report.report_read(os.path.join(root, "whole.report"))
    print("its records are the lines of the books: %s, %i"
          % (records_of(found) == books_of(root), len(records_of(found))))
    print("outputs: %s" % ", ".join("%s %s" % (line[1], line[3])
                                    for line in outputs_of(found)))
    remove_tree(root)


def test_refused():
    """RETURN: None. See the head of this file."""
    root = red_project()

    def stands(name):
        """RETURN: None. Whether the file 'name' stands and how it begins."""
        path = os.path.join(root, name)
        if not os.path.exists(path):
            print("    %s: does not stand" % name)
            return
        with open(path) as handle:
            print("    %s begins with: %s" % (name, handle.read(12)))
    run(root, "--whole-report=one")
    written(root, "mine.txt", "my own words\n")
    run(root, "--whole-report=mine.txt")
    stands("mine.txt")
    print("books written: %i" % len(books_of(root)))
    run(root, "--whole-report=out/whole.report", "test-nothing.sh")
    stands("out/whole.report")
    run(root, "--whole-report=out/whole.report", "--glob", "test-b.sh")
    run(root, "--whole-report=out/whole.report", "--glob", "test-d.sh")
    shown(root, "out/whole.report")
    run(root, "nowhere/TEST/test-a.sh", "--whole-report=refused.report")
    stands("refused.report")
    remove_tree(root)


{"plain": test_plain, "runners": test_runners, "output": test_output,
 "form": test_form, "refused": test_refused}[sys.argv[1]]()
print("<hwut-end>")
