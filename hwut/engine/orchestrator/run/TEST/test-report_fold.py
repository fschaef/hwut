#! /usr/bin/env python3
#
# @hwut {
#     title:      "What several hosts say of one case, and the one record that is booked"
#     choices {
#         verdict { requirements: ["engine.orchestrator.run.reported_more_than_once"] }
#         loudest { requirements: ["engine.orchestrator.run.reported_more_than_once"] }
#         files   { requirements: ["engine.orchestrator.run.reported_more_than_once"] }
#         shown   { requirements: ["engine.orchestrator.run.reported_more_than_once"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'report_fold.py' (spec/63 section 15; R-3, D-57, D-60), asked
         directly, with records as a host writes them ('host_record.py').
         "A case reported more than once on the same revision and the same
         hwut IS booked: false beats true; only all true is true."
         (ruled 2026-12-26, 12:22.)

The hosts file names r1, r2, r3, in that order.

CHOICES: verdict, loudest, files, shown;

verdict   one host; three, all true; one red among them, at r3, at r2; the
          same host twice: its second record stands. Each time what is
          booked: verdict, report, 'env', and by whom it was said.
          What is no record is not taken.
loudest   THE REPORT OF A CASE THAT IS RED AT SEVERAL HOSTS (D-60): the
          loudest reason among the red ones, by the order in which hwut
          folds reasons anyway; among equals the first host. Its findings
          are those of the record whose reason it is.
files     A FURTHER FILE OF THE CASE: red where one host has it red, with
          that host's findings of it.
shown     WHAT THE RUN SHOWS of a case that several report: the events of
          the host whose record is booked; of a case that the run runs
          itself: none of a report. And the cases that are shown again, as
          a report has them (spec/63 E-58): one that the run saw green and
          a report has red, and one that the run was to run and has no
          record of.
______________________________________________________________________________
"""
import sys

import config                                                # noqa: F401

from hwut.engine.operations.report              import E_TestRunResult
from hwut.engine.orchestrator.run.host_record   import outcome_of
from hwut.engine.orchestrator.run.report_fold   import CReportFold

OK  = E_TestRunResult.OK.value
NEQ = E_TestRunResult.NOT_EQUIVALENT_WITH_NOMINAL.value


def record(host, test="test-a.sh", choice=None, provision=OK, comparison=OK,
           subjects=None, findings=()):
    """RETURN: dict, the 'platform.record' that the host 'host' of the
    toolbox 'lab' writes of the case 'test' 'choice' in 'one/TEST'."""
    if comparison is not None and subjects is None:
        subjects = {"stdout": comparison == OK}
    return {"kind": "platform.record", "directory": "one/TEST", "test": test,
            "choice": choice, "provision": provision,
            "comparison": comparison, "subjects": subjects,
            "findings": list(findings), "recorded": [],
            "stderr_ignored": False, "env": "lab,%s" % host, "cost": None}


def finding(subject, remark):
    """RETURN: dict, a finding of 'subject' as a record holds it."""
    return {"subject": subject, "side": "OUTPUT", "line": 1,
            "remark": remark}


def folded(title, *said_tuple, own=()):
    """RETURN: CReportFold of the records 'said_tuple', each (host, record),
    hosts r1 to r3 answering by a report; what it books is printed under
    'title'."""
    fold = CReportFold(["r1", "r2", "r3"])
    for host, said in said_tuple:
        taken_f = fold.heard(host, said, host.startswith("r"))
        if not taken_f: print("    not taken: what '%s' said" % host)
    fold.own_set = frozenset(own)
    print("--- %s" % title)
    for booked, host_tuple in map(fold.folded_of, fold.case_tuple()):
        result = outcome_of(booked).result
        print("    %-12s %-5s %-28s env %-22s said by %s"
              % (" ".join(filter(None, (booked["test"], booked["choice"]))),
                 str(bool(result.verdict)).lower(), result.report.value,
                 booked["env"], ", ".join(host_tuple)))
        for name, good_f in sorted((booked["subjects"] or {}).items()):
            print("        %-10s %s%s" % (name, "ok" if good_f else "RED",
                  "".join("; " + f["remark"] for f in booked["findings"]
                          if f["subject"] == name)))
    return fold


def test_verdict():
    """RETURN: None. See the head of this file."""
    folded("one host", ("r2", record("r2")))
    folded("three, all true",
           ("r3", record("r3")), ("r1", record("r1")), ("r2", record("r2")))
    folded("red at r3",
           ("r1", record("r1")), ("r2", record("r2")),
           ("r3", record("r3", comparison=NEQ)))
    folded("red at r2",
           ("r1", record("r1")), ("r2", record("r2", comparison=NEQ)),
           ("r3", record("r3")))
    folded("r2 twice, red then green: its second record stands",
           ("r1", record("r1")), ("r2", record("r2", comparison=NEQ)),
           ("r2", record("r2")))
    folded("this host, which the hosts file does not name, comes last",
           ("local", record("local")), ("r2", record("r2")))
    folded("what is no record",
           ("r1", record("r1")), ("r2", {"kind": "platform.record"}))


def test_loudest():
    """RETURN: None. See the head of this file."""
    quiet = record("r1", comparison=NEQ,
                   findings=[finding("stdout", "line 1 differs")])
    for reason in (E_TestRunResult.BUILD_FAILED,
                   E_TestRunResult.UNEXPECTED_STDERR):
        loud = record("r2", provision=reason.value, comparison=None)
        folded("r1 '%s', r2 '%s'" % (NEQ, reason.value),
               ("r1", quiet), ("r2", loud))
    grew = E_TestRunResult.NOT_EQUIVALENT_GREW.value
    folded("r1 '%s', r2 '%s': the second is the louder" % (grew, NEQ),
           ("r1", record("r1", comparison=grew)),
           ("r2", record("r2", comparison=NEQ)))
    folded("the same reason at r1 and r3: the first host",
           ("r3", record("r3", comparison=NEQ,
                         findings=[finding("stdout", "said by r3")])),
           ("r1", quiet))


def test_files():
    """RETURN: None. See the head of this file."""
    folded("'stdout' red at r1; 'log.txt' red at r2 alone",
           ("r1", record("r1", comparison=NEQ,
                         subjects={"stdout": False, "log.txt": True},
                         findings=[finding("stdout", "r1: line 3")])),
           ("r2", record("r2", comparison=NEQ,
                         subjects={"stdout": True, "log.txt": False},
                         findings=[finding("log.txt", "r2: line 9")])))
    folded("all green at r1; 'log.txt' red at r2: r2 is the record",
           ("r1", record("r1", subjects={"stdout": True, "log.txt": True})),
           ("r2", record("r2", comparison=NEQ,
                         subjects={"stdout": True, "log.txt": False},
                         findings=[finding("log.txt", "r2: line 9")])))


def test_shown():
    """RETURN: None. See the head of this file."""
    def shown(fold, test="test-a.sh"):
        event = {"kind": "run-ended", "directory": "one/TEST", "task": test}
        print("    the run shows the events of '%s' out of the report of: %s"
              % (test, ", ".join(host for host in ("r1", "r2", "r3")
                                 if fold.shown_f(host, event)) or "no host"))
        for again in filter(None, map(fold.again_of, fold.case_tuple())):
            print("    shown again, as '%s' has it (%s; %s): %s %s"
                  % (again.host, "ok" if again.good_f else "failed",
                     "green as the run ran it" if again.ran_f
                     else "no record of the run's own", again.directory,
                     again.task))

    shown(folded("all true", ("r2", record("r2")), ("r1", record("r1"))))
    shown(folded("red at r2",
                 ("r1", record("r1")), ("r2", record("r2", comparison=NEQ))))
    fold = folded("a case that no report holds", ("r1", record("r1")))
    shown(fold, "test-z.sh")
    own = [("one/TEST", "test-a.sh")]
    shown(folded("this host runs it too, green; green at r1",
                 ("r1", record("r1")), ("local", record("local")), own=own))
    shown(folded("this host runs it too, green; red at r1",
                 ("r1", record("r1", comparison=NEQ)),
                 ("local", record("local")), own=own))
    shown(folded("this host runs it too, red; red at r1",
                 ("r1", record("r1", comparison=NEQ)),
                 ("local", record("local", comparison=NEQ)), own=own))
    shown(folded("this host was to run it and has no record; green at r1",
                 ("r1", record("r1")), own=own))
    shown(folded("this host was to run it and has no record; red at r1",
                 ("r1", record("r1", comparison=NEQ)), own=own))


{"verdict": test_verdict, "loudest": test_loudest, "files": test_files,
 "shown": test_shown}[sys.argv[1]]()
print("<hwut-end>")
