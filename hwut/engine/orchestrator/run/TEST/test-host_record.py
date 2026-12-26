#! /usr/bin/env python3
#
# @hwut {
#     title:      "The record of a case that a host ran: data, and nothing that is read is run"
#     choices {
#         line    { requirements: ["engine.orchestrator.run.host_record_data"] }
#         refused { requirements: ["engine.orchestrator.run.host_record_data"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'host_record.py' (spec/63 section 15; R-1, 2026-12-26): a host says
         of a case what the book is owed, AS DATA; the run that handed the
         case out lays the line into an Outcome and books it.

CHOICES: line, refused;

line      three Outcomes, as a run makes them -- green with a further file
          and the cost of its process; red with two findings of a constraint,
          one of them with a value that has a unit; a build that failed, so
          that nothing was compared. For each: the line as it travels, and
          what the book reads of the Outcome that comes back -- the same as
          of the one that went.
refused   what is no record, and what is said of it: a key missing, one too
          many (the pickle of the form before), a value of another type, a
          token that is none of hwut's, parts that do not fit. An Outcome is
          never made of it.
______________________________________________________________________________
"""
import json
import sys

import config                                              # noqa: F401

from hwut.engine.compare.engine.constraints     import ConstraintFinding
from hwut.engine.operations.report              import (Comparison, Provision,
                                                        TestResult)
from hwut.engine.operations.result              import E_TestRunResult
from hwut.engine.operations.session             import E_Goal, Outcome
from hwut.engine.orchestrator.run               import host_record
from hwut.engine.orchestrator.scheduler.scheduler import CRecord
from hwut.engine.procsitter.procsitter          import (E_Containment,
                                                        ProcsitterResult)


class CConfiguration:
    """What a run holds of a test where it writes a record: its name, and a
    great deal that does not travel."""
    def __init__(self, key_name):
        self.key_name = key_name
        self.much     = object()          # no data: it must not be asked for


def process(created_tuple=()):
    """RETURN: ProcsitterResult, a process that ended well and left
    'created_tuple' behind."""
    return ProcsitterResult(
        containment=E_Containment.OK_COMPLETED, exit_code=0,
        wall_clock_sec=0.25, cpu_time_sec=0.125, peak_memory_mb=4.5,
        unenforced=(), stderr_last_100_lines="not for the book\n",
        peak_pids=2, peak_disk_mb=0.0, created_tuple=created_tuple)


def outcome_tuple():
    """RETURN: tuple of (str, Outcome), the three Outcomes of 'line', each
    with what it is."""
    def made(result, recorded_db, choice, stderr_ignored_f=False):
        return Outcome(result=result, recorded_db=recorded_db,
                       pending=(CConfiguration(result.name), E_Goal.VERDICT,
                                choice, stderr_ignored_f),
                       env="lab,pc-lab3")
    green = TestResult(
        "shop.py",
        Provision(records=(process(("stock.csv",)),),
                  resolution=("python3 -> /usr/bin/python3",)),
        Comparison({"stdout": True, "stock.csv": True}))
    finding_tuple = (
        ConstraintFinding("OUTPUT", "violated", "speed < 10 m/s", "speed",
                          value="12 m/s", line_n=3,
                          value_db={"speed": "12 m/s"}),
        ConstraintFinding("GOOD", "unbound", "load < 5", "load"))
    red = TestResult(
        "drive.py", Provision(records=(process(),)),
        Comparison({"stdout": False}, E_TestRunResult.CONSTRAINT,
                   {"stdout": finding_tuple}, "said at the run"))
    unbuilt = TestResult(
        "engine.c", Provision(E_TestRunResult.BUILD_FAILED,
                              detail="said at the run"))
    return (("green, a further file", made(green, {"stdout": "the text\n",
                                                  "stock.csv": "a;b\n"},
                                          "report", True)),
            ("red, two findings",     made(red, {"stdout": "the text\n"},
                                          None)),
            ("not built",             made(unbuilt, None, "fast")))


def read_of(outcome):
    """RETURN: list of str, what the book reads of 'outcome', line by line."""
    result, comparison = outcome.result, outcome.result.comparison
    record_tuple = tuple(result.provision.records)
    line_list = [
        "test %s, choice %s, goal %s, env %s, stderr ignored %s"
        % (outcome.pending[0].key_name, outcome.pending[2],
           outcome.pending[1], outcome.env, outcome.pending[3]),
        "verdict %s, report %s" % (result.verdict, result.report),
        "subjects %s" % (None if comparison is None
                         else sorted(comparison.subject_verdict_db.items())),
        "recorded %s" % sorted(outcome.recorded_db or ())]
    for subject, finding_tuple in sorted(
            (comparison.finding_db if comparison else {}).items()):
        line_list.extend("finding in %s, %s, line %s: %s"
                         % (subject, finding.side, finding.line_n,
                            finding.remark()) for finding in finding_tuple)
    if record_tuple:
        last = record_tuple[-1]
        line_list.append("cost %s s, cpu %s s, %s MB, %s pids, disk %s MB, "
                         "stayed %s"
                         % (last.wall_clock_sec, last.cpu_time_sec,
                            last.peak_memory_mb, last.peak_pids,
                            last.peak_disk_mb, list(last.created_tuple)))
    return line_list


def test_line():
    """RETURN: None. See the head of this file."""
    same_n = 0
    for title, outcome in outcome_tuple():
        record = CRecord(name="x", good_f=outcome.verdict,
                         test=outcome.result.name, choice=outcome.pending[2],
                         outcome=outcome)
        message = host_record.record_of("d/TEST", record)
        text    = json.dumps(message, sort_keys=True)
        back    = host_record.outcome_of(json.loads(text))
        print("--- %s" % title)
        for key in sorted(message):
            print("    %-15s %s" % (key, json.dumps(message[key],
                                                    sort_keys=True)))
        for line in read_of(back): print("  back: %s" % line)
        same_n += read_of(back) == read_of(outcome)
        for word in ("not for the book", "the text", "said at the run",
                     "python3 ->", "much"):
            if word in text: print("  FAIL: '%s' travels" % word)
    print("the book reads of the Outcome that came back what it read of the "
          "one that went: %i of 3" % same_n)


def test_refused():
    """RETURN: None. See the head of this file."""
    title, outcome = outcome_tuple()[1]
    record = CRecord(name="x", good_f=False, test=outcome.result.name,
                     choice=None, outcome=outcome)
    good = host_record.record_of("d/TEST", record)

    def with_(**change_db):
        return dict(good, **change_db)

    def without(key):
        return {k: v for k, v in good.items() if k != key}

    finding = dict(good["findings"][0])
    for title, message in (
            ("the line as it is",                 good),
            ("no object",                         ["platform.record"]),
            ("a key missing",                     without("cost")),
            ("the pickle of the form before",     with_(outcome="gASV...")),
            ("another kind",                      with_(kind="run.event")),
            ("a report that is none of hwut's",   with_(provision="fine")),
            ("a number for a bool",               with_(stderr_ignored=1)),
            ("a subject that is no bool",         with_(subjects={"a": "y"})),
            ("subjects without a comparison",     with_(comparison=None)),
            ("a finding with a key too many",
             with_(findings=[dict(finding, value="12 m/s")])),
            ("a finding on no side",
             with_(findings=[dict(finding, side="LEFT")])),
            ("a line that is no number",
             with_(findings=[dict(finding, line="3")])),
            ("a cost that lacks a number",        with_(cost={"created": []})),
            ("a file that is no name",
             with_(cost=dict(good["cost"], created=[1])))):
        try:
            host_record.outcome_of(json.loads(json.dumps(message)))
            said = "read"
        except ValueError as error:
            said = "REFUSED: %s" % error
        print("%-34s %s" % (title, said))


{"line": test_line, "refused": test_refused}[sys.argv[1]]()
print("<hwut-end>")
