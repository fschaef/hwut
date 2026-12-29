#! /usr/bin/env python3
#
# @hwut {
#     title:        "The bookkeeper's side of a run that reads reports: a case that several speak of is booked once, when its last word is in"
#     requirements: ["engine.orchestrator.run.book_hears_every_record", "engine.orchestrator.run.reported_more_than_once"]
#     choices:      ["reports", "own", "owed"]
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'run_book.CRunBook' where the run reads the reports of its hosts
         (intend/82 H-4c; ruled 2026-12-28, "(b)": the bookkeeper books
         when the event arrives and says its own lines on the bus, AS THEY
         COME). The object alone, with the fold of what the reports say
         ('report_fold.CReportFold'): WHEN a case is booked, as what, and
         what the stream is told then. What is booked is printed as
         'BOOKED', in its place among the events.

         MEASURED before (main 0c6bb8b7): every case of the fold was booked
         at the end of the run, in a second place ('_reports_booked'), and
         what the book says against the stream was said there.

CHOICES: reports, own, owed;

reports    a case that ONLY reports speak of (r1 green, r2 red): booked
           as the fold of both -- red, 'env' naming both --, once, when the
           record of r2 is heard: the stream shows such a case out of the
           report whose record is booked, and a case is said before it is
           booked. No event of the bookkeeper's.
own        a case that this run runs itself and r1 reports too. A report's
           record alone books nothing: the run's word is waited for. With
           the run's own record the case is booked, once. Green here and
           red at r1: booked red, shown AGAIN ('run-begun', 'run-ended')
           and a NOTE says why. Green at both: booked, nothing more said.
owed       a case that this run was to run and did not: its report is in
           the book when the run closes ('closed'), and the case is shown
           as the report has it; closing twice books nothing twice.
______________________________________________________________________________
"""
import sys
from types import SimpleNamespace

import config                                                # noqa: F401

import hwut.engine.orchestrator.run.run_book as run_book
from hwut.engine.operations.report            import E_TestRunResult
from hwut.engine.orchestrator.run.report_fold import CReportFold
from hwut.engine.orchestrator.run.run_book    import CRunBook

OK  = E_TestRunResult.OK.value
NEQ = E_TestRunResult.NOT_EQUIVALENT_WITH_NOMINAL.value

said_list = []


def emit(kind, **field_db):
    """RETURN: None. The event is among what the stream was told."""
    said_list.append((kind, field_db))


def booking(bookkeeper, outcome, test, choice):
    """RETURN: None, no NOTE. What was to be booked is among what the stream
    was told, in its place."""
    said_list.append(("BOOKED", {"case":    test,
                                 "verdict": outcome.result.verdict,
                                 "env":     outcome.env}))


def record(host, test, comparison=OK):
    """RETURN: dict, the 'platform.record' that the host 'host' of the
    toolbox 'lab' writes of the case 'test' in 'one/TEST'."""
    return {"kind": "platform.record", "directory": "one/TEST", "test": test,
            "choice": None, "provision": OK, "comparison": comparison,
            "subjects": {"stdout": comparison == OK}, "findings": [],
            "recorded": [], "stderr_ignored": False, "env": "lab,%s" % host,
            "cost": None}


def run_book_of(report_list, own=()):
    """RETURN: CRunBook, of a run over 'one/TEST' that read the reports
    'report_list' -- (host, record) each -- before it began, and runs the
    cases 'own' itself."""
    fold = CReportFold(["local"] + sorted({host for host, _ in report_list}))
    for host, said in report_list: fold.heard(host, said, True)
    fold.own_set = frozenset(("one/TEST", test) for test in own)
    plan = Plan([SimpleNamespace(directory="one/TEST")])
    plan.report_fold = fold
    return CRunBook(plan, emit)


class Plan(list):
    root        = "/nowhere"
    report_fold = None


def step(title):
    """RETURN: None. What the stream was told since the last step is
    printed under 'title'."""
    print("--- %s" % title)
    for kind, field_db in said_list:
        print("    %s: %s" % (kind, ", ".join(
              "%s=%s" % item for item in sorted(field_db.items()))))
    if not said_list: print("    nothing")
    del said_list[:]


run_book._booking      = booking
run_book.bookkeeper_of = lambda path, entry: None
choice = sys.argv[1]
if choice == "reports":
    r1, r2 = record("r1", "test-a.sh"), record("r2", "test-a.sh", NEQ)
    book = run_book_of([("r1", r1), ("r2", r2)])
    book.heard("r1", "one/TEST", r1)
    step("the record of r1 is heard")
    book.heard("r2", "one/TEST", r2)
    step("the record of r2 is heard: the case is booked, as the fold")
    book.heard("r1", "one/TEST", r1)
    step("the record of r1 is heard once more")
    book.closed()
    step("the run closes")
elif choice == "own":
    for title, comparison in (("red at r1", NEQ), ("green at r1", OK)):
        r1 = record("r1", "test-a.sh", comparison)
        book = run_book_of([("r1", r1)], own=["test-a.sh"])
        book.heard("r1", "one/TEST", r1)
        step("%s: the record of r1 is heard" % title)
        book.heard("local", "one/TEST", record("local", "test-a.sh"))
        step("%s: this run's own record is heard, green" % title)
        book.closed()
        step("%s: the run closes" % title)
        print("    red, as booked and not shown before: %i" % book.red_n)
elif choice == "owed":
    r1 = record("r1", "test-a.sh", NEQ)
    book = run_book_of([("r1", r1)], own=["test-a.sh"])
    book.heard("r1", "one/TEST", r1)
    step("the record of r1 is heard; this run never runs the case")
    book.closed()
    step("the run closes")
    book.closed()
    step("the run closes again")
if choice != "own":
    print("red, as booked and not shown before: %i" % book.red_n)
print("<hwut-end>")
