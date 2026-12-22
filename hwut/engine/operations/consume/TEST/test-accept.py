#! /usr/bin/env python3
#
# @hwut {
#     title:      "Accept: write the nominal"
#     choices {
#         all_or_nothing { requirements: ["engine.operations.consume.accept_all_or_nothing"] }
#         initiate       { requirements: ["engine.operations.consume.initiate_stores_session_stream"] }
#         ledger         { requirements: ["engine.operations.consume.acceptance_booked_undated"] }
#         pulls_run      { requirements: ["engine.operations.consume.accept_pulls_provision"] }
#         stderr         { requirements: ["engine.operations.consume.accept_refuses_undeclared_stderr", "engine.operations.consume.stderr_stain_cleared"] }
#         take_dump      { requirements: ["engine.operations.consume.dump_replaces_nominal"] }
#         the_loop       { requirements: ["engine.operations.consume.dump_replaces_nominal", "engine.operations.consume.verdict_from_comparison"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*"] }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

ACCEPT: WRITE THE NOMINAL.

    UNIT     'Accept' -- the last step of the run -> diff -> promote loop.
             Content production is external; this stores a complete dump.

    CAUSAL CONTRACT
             a handed dump is stored wholesale; a step naming no dump
             PULLS provision; what is stored becomes the nominal that
             later comparisons read.

    CONSISTENCY CONTRACT
             acceptance is ALL OR NOTHING -- a dump that cannot be read
             leaves NOTHING written, so a test is never half accepted;
             provision is pulled ONCE however many subjects need it.
______________________________________________________________________________
"""
import asyncio
import os
import sys
import tempfile
from   types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))

from   config import HwutRunner                                  # noqa F401,E402

from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.engine.operations.result import E_TestRunResult  # noqa E402
from hwut.engine.procsitter.api import ProcsitterConfig # noqa E402
from hwut.engine.operations.consume.accept import (Accept,       # noqa E402
                                                     AcceptConfig,
                                                     AcceptStep,
                                                     E_AcceptMode)
from hwut.engine.operations.configuration import (              # noqa E402
                                                   TestConfiguration,
                                                   TestChoiceConfiguration,
                                                   E_SourceKind)
from hwut.engine.operations.consume.equivalence_check import (            # noqa E402
                                                              EquivalenceCheck,
                                                              EquivalenceCheckConfig)
from hwut.engine.operations.nominal import (BytesNominal, # noqa E402
                                                   RecordNominal)
from hwut.engine.operations.run.core import Run            # noqa E402
from hwut.engine.bookkeeper.api import (    # noqa E402
                                                   Bookkeeper)
from hwut.engine.bookkeeper.api import Store          # noqa E402
from hwut.engine.bookkeeper.api import (STAIN_STDERR_WORD,  # noqa E402
                                         stain_text)


def _check(pair_list):
    """RETURN: True, every claim held; False, at least one did not."""
    ok = True
    for holds, claim in pair_list:
        print("  %s: %s" % ("OK  " if holds else "FAIL", claim))
        if not holds: ok = False
    return ok


def _verdict(ok, sentence):
    """RETURN: None. Prints the one closing line HWUT greps for."""
    print("%s: %s" % ("SUCCESS" if ok else "FAILURE", sentence))


def _place(body):
    """RETURN: str, a fresh test directory holding 'demo.py', which
               ends its stdout with the terminal token (R-70)."""
    directory = tempfile.mkdtemp(prefix="hwut_acc_")
    with open(os.path.join(directory, "demo.py"), "w") as fh:
        fh.write(body + "print('<hwut-end>')\n")
    return directory


def _configuration(directory):
    """RETURN: TestConfiguration, an INTERPRETED test in 'directory'."""
    return TestConfiguration(
        source_file    = "demo.py",
        source_kind    = E_SourceKind.INTERPRETED,
        test_directory = directory,
        caps           = ProcsitterConfig(max_wall_clock_sec=20.0),
        interpreter    = ["python3", "-u"],
        choice_db      = {None: TestChoiceConfiguration()})


def test_take_dump():
    """A complete dump is stored WHOLESALE: the nominal becomes exactly
    what was handed over, not a merge of it with what was there."""
    directory = tempfile.mkdtemp(prefix="hwut_acc_")
    store     = Store(Bookkeeper(directory))
    store.accept("demo", None, "stdout", "the OLD nominal\n")
    result = asyncio.run(Accept(AcceptConfig(
        "demo", {"stdout": AcceptStep(dump=BytesNominal("the NEW dump\n"))}),
        store).run())
    stored = open(store.nominal_path("demo", None, "stdout")).read()

    print("INSPECT: report = %s" % result.report)
    print("         stored = %r" % stored)
    ok = _check([
        (result.verdict is True,
         "acceptance succeeded"),
        (stored == "the NEW dump\n",
         "the nominal is REPLACED wholesale, not merged"),
        (result.accepted_db == {"stdout": "the NEW dump\n"},
         "and the result says exactly what was stored"),
    ])
    remove_tree(directory, ignore_errors=True)
    _verdict(ok, "a dump replaces the nominal, wholesale.")


def test_pulls_provision():
    """A step naming no dump has an UNMET PRECONDITION, so provision
    activates.

    Formerly exercised with 'stdout' AND 'stderr' as the two subjects
    pulling one provision. STDERR IS NEVER A SUBJECT (E-5): the
    fixture that named it is a fixture that named an impossible thing,
    not a defect the removal exposed. A second REAL subject needs a
    file, which needs the 'output' parameter (adm/WORK/gathered/
    0w-todo-1-output-subjects.txt) -- not yet built. Reduced to the one subject that still
    stands; re-widen to two once a file subject exists."""
    directory = _place("print('to stdout')\n")
    store  = Store(Bookkeeper(directory))
    result = asyncio.run(Accept(AcceptConfig(
        "demo",
        {"stdout": AcceptStep()},
        groundwork=Run(_configuration(directory))), store).run())

    print("INSPECT: report        = %s" % result.report)
    print("         accepted      = %s" % sorted(result.accepted_db))
    print("         stdout stored = %r"
          % open(store.nominal_path("demo", None, "stdout")).read())
    print("         provision run = %s (records: %i)"
          % (result.provision is not None,
             len(result.provision.records) if result.provision else 0))
    ok = _check([
        (result.verdict is True,
         "acceptance succeeded without any dump being handed over"),
        (sorted(result.accepted_db) == ["stdout"],
         "the one subject was accepted"),
        (result.provision is not None
             and len(result.provision.records) == 1,
         "provision ran ONCE, one attribution record"),
    ])
    remove_tree(directory, ignore_errors=True)
    _verdict(ok, "an unmet precondition pulls provision.")


def test_all_or_nothing():
    """A dump that cannot be read leaves NOTHING written. A half-accepted
    test would hold new behaviour against old nominals on the subjects
    that were missed, and report the difference as a fault of the code."""
    directory = tempfile.mkdtemp(prefix="hwut_acc_")
    store     = Store(Bookkeeper(directory))
    result = asyncio.run(Accept(AcceptConfig("demo", {
        "stdout": AcceptStep(dump=BytesNominal("this one is readable\n")),
        "stderr": AcceptStep(dump=RecordNominal("/nowhere/no-such-dump")),
    }), store).run())

    print("INSPECT: report            = %s" % result.report)
    print("         accepted          = %s" % result.accepted_db)
    print("         readable one kept = %s"
          % store.nominal_path("demo", None, "stdout").exists())
    ok = _check([
        (result.verdict is False,
         "acceptance failed"),
        (result.accepted_db == {},
         "nothing was stored"),
        (not store.nominal_path("demo", None, "stdout").exists(),
         "not even the subject whose dump WAS readable"),
        (result.report is E_TestRunResult.RECORDING_MISSING,
         "and the report names the missing dump"),
    ])
    remove_tree(directory, ignore_errors=True)
    _verdict(ok, "all or nothing -- never half a nominal.")


def test_the_loop_closes():
    """THE POINT OF ALL OF IT: run -> differ -> accept -> run -> pass.
    Acceptance is what turns a failing test into a passing one, and
    nothing else in the component may."""
    directory = _place("print('behaviour version one')\n")
    store     = Store(Bookkeeper(directory))

    def check():
        """RETURN: TestResult, of one EquivalenceCheck over a fresh Run."""
        return asyncio.run(EquivalenceCheck(EquivalenceCheckConfig(
            name       = "demo",
            groundwork = Run(_configuration(directory)),
            subjects   = {"stdout": RecordNominal(
                              store.nominal_path("demo", None,
                                                 "stdout"))}
        )).run())

    before = check()
    asyncio.run(Accept(AcceptConfig(
        "demo", {"stdout": AcceptStep()},
        groundwork=Run(_configuration(directory))), store).run())
    after = check()

    with open(os.path.join(directory, "demo.py"), "w") as fh:
        fh.write("print('behaviour version TWO')\nprint('<hwut-end>')\n")
    changed = check()

    print("INSPECT: before acceptance -> verdict %-5s report %s"
          % (before.verdict, before.report))
    print("         after acceptance  -> verdict %-5s report %s"
          % (after.verdict, after.report))
    print("         behaviour changed -> verdict %-5s report %s"
          % (changed.verdict, changed.report))
    ok = _check([
        (before.verdict is False
             and before.report is E_TestRunResult.NOMINAL_FILE_NOT_FOUND,
         "with no nominal yet, the test fails and says why"),
        (after.verdict is True,
         "acceptance makes it pass"),
        (changed.verdict is False
             and changed.report is E_TestRunResult.NOT_EQUIVALENT_WITH_NOMINAL,
         "and a change of behaviour makes it fail again"),
    ])
    remove_tree(directory, ignore_errors=True)
    _verdict(ok, "run -> differ -> accept -> pass -> change -> differ.")


def test_initiate_needs_its_session():
    """INITIATE takes its dump from an external session. Without one
    there is nothing to store, and that is reported rather than
    silently falling back to the current output."""
    directory = tempfile.mkdtemp(prefix="hwut_acc_")
    store     = Store(Bookkeeper(directory))

    class Session:
        async def collect(self, subject_name):
            """RETURN: str, the final plain nominal stream of a session."""
            return "merged by an external session\n"

    with_session = asyncio.run(Accept(AcceptConfig(
        "demo", {"stdout": AcceptStep(mode=E_AcceptMode.INITIATE,
                                      interaction=Session())}), store).run())
    without = asyncio.run(Accept(AcceptConfig(
        "other", {"stdout": AcceptStep(mode=E_AcceptMode.INITIATE)}),
        store).run())

    print("INSPECT: with a session -> %s, stored %r"
          % (with_session.report,
             open(store.nominal_path("demo", None, "stdout")).read()))
    print("         without one   -> %s, stored anything: %s"
          % (without.report, store.nominal_path("other", None, "stdout").exists()))
    ok = _check([
        (with_session.verdict is True,
         "the session's final stream becomes the nominal"),
        (without.verdict is False,
         "without a session, acceptance fails"),
        (not store.nominal_path("other", None, "stdout").exists(),
         "and does NOT fall back to the current output"),
    ])
    remove_tree(directory, ignore_errors=True)
    _verdict(ok, "INITIATE stores its session's stream, or nothing.")




def test_ledger():
    """NO INSTANT OF ACCEPTANCE (B-25): an acceptance is a DECISION,
    and the book holds what was decided -- not when. When a nominal was
    blessed is history, and history is the configuration management
    system's: the book is versioned beside its nominals (B-24), so git
    holds every acceptance dated and attributed."""
    directory  = tempfile.mkdtemp(prefix="hwut_acc_")
    bookkeeper = Bookkeeper(directory)

    def accept_entry():
        """RETURN: dict, the book's entry after one recorded
        acceptance."""
        result = SimpleNamespace(name="demo", verdict=True,
                                 report="accepted",
                                 provision=SimpleNamespace(records=()))
        configuration = _configuration(directory)
        entry = bookkeeper.record(result, configuration,
                                  SimpleNamespace(name="NOMINAL"),
                                  choice_name=None)
        return entry

    first  = accept_entry()
    second = accept_entry()
    with open(bookkeeper.book_path, encoding="utf-8") as fh:
        header = [line for line in fh.read().splitlines()
                  if not line.startswith("#")][0]

    print("INSPECT: after the FIRST accept : %s" % sorted(first))
    print("         after a RE-ACCEPT      : %s" % sorted(second))
    print("         book header            : %s" % header)
    ok = _check([
        (sorted(first) == ["report", "verdict"],
         "an acceptance writes the decision and nothing else"),
        (first == second,
         "a re-accept writes the same entry: nothing in it depends on "
         "WHEN"),
        ("accept" not in header,
         "the book has no column of acceptance instants: git dates "
         "each one (B-25)"),
        ("when" not in first and "when" not in second,
         "the run's own instant is an OBSERVATION and is not in the "
         "book (E-20)"),
    ])
    remove_tree(directory, ignore_errors=True)
    _verdict(ok, "the accept writes what was decided; when is git's.")




def test_stderr():
    """THE SECOND QUESTION (services E-110, E-136). Whether a word on
    stderr is an error is the TEST'S OWN declaration, 'tolerance {
    stderr_ignored = true }', handed to the ceremony as
    'stderr_ignored_f'. A stream with words and NO declaration stops
    the ceremony: 'unexpected-stderr', nothing written at all -- the
    book's stain cell included.

    THE STAIN 'stderr-untolerated' IS A RUN'S MARK. An acceptance that
    STANDS takes it away; a refused one leaves it; tolerance itself is
    no stain and leaves no trace.

    STDERR IS NEVER SUBJECT TO TESTING (E-5): no reading ever records
    the stream itself."""
    def accepted(ignored_f, stderr_text, stained_f=False):
        """RETURN: (AcceptResult, the book's stain cell afterwards,
        stderr nominal exists)."""
        directory  = tempfile.mkdtemp(prefix="hwut_acc_")
        bookkeeper = Bookkeeper(directory)
        store      = Store(bookkeeper)
        if stained_f:
            bookkeeper.note_stain_keyword("demo", None, STAIN_STDERR_WORD,
                                          True)
        result     = asyncio.run(Accept(
            AcceptConfig(
                name       = "demo",
                subjects   = {"stdout": AcceptStep()},
                groundwork = _Provided({
                    "stdout": BytesNominal("the behaviour\n"),
                    "stderr": BytesNominal(stderr_text)}),
                stderr_ignored_f = ignored_f),
            store).run())
        state = (result, stain_text(bookkeeper.stain("demo", None)),
                 store.nominal_path("demo", None, "stderr").exists())
        remove_tree(directory, ignore_errors=True)
        return state

    print("         %-10s %-8s %-9s %-20s %-20s %s"
          % ("tolerated", "stderr", "stained", "report", "stain after",
             "nominal file"))
    outcome_db = {}
    for ignored_f in (False, True):
        for label, text in (("silent", ""),
                            ("spoke",  "a warning nobody blessed\n")):
            for stained_f in (False, True):
                result, stain, nominal_f = accepted(ignored_f, text,
                                                    stained_f)
                outcome_db[(ignored_f, label, stained_f)] = \
                    (result, stain, nominal_f)
                print("         %-10s %-8s %-9s %-20s %-20s %s"
                      % ("yes" if ignored_f else "no", label,
                         "yes" if stained_f else "no",
                         result.report.value, stain or "(clean)",
                         nominal_f))

    refused = outcome_db[(False, "spoke", False)][0]
    ok = _check([
        (refused.report is E_TestRunResult.UNEXPECTED_STDERR,
         "a stream with words and no tolerance REFUSES the ceremony"),
        (not refused.accepted_db,
         "and nothing at all is written -- not even the stdout that "
         "was fine"),
        (not outcome_db[(False, "spoke", False)][1]
         and outcome_db[(False, "spoke", True)][1] == STAIN_STDERR_WORD,
         "a refused acceptance neither sets the stain nor clears it"),
        (all(outcome_db[key][0].verdict and not outcome_db[key][1]
             for key in outcome_db if key[:2] != (False, "spoke")),
         "every acceptance that stands leaves the cell clean"),
        (not outcome_db[(True, "spoke", False)][1],
         "tolerated stderr is no stain"),
        (not any(nominal_f for _, _, nominal_f in outcome_db.values()),
         "no reading ever records the stream"),
    ])
    _verdict(ok, "the test declares; the ceremony refuses, or stands "
                "and clears.")


class _Provided:
    """A groundwork over a made delivery -- what a run would hand in."""
    def __init__(self, reader_db):
        from hwut.engine.operations.run.core import Subjects
        from hwut.engine.operations.report import Provision as ProvisionRecord
        self.subjects = Subjects(reader_db,
                                 ProvisionRecord(report=E_TestRunResult.OK))
    async def provide(self, stop_event=None):
        return self.subjects


if __name__ == "__main__":
    HwutRunner(
        argv       = sys.argv,
        title      = "Accept: write the nominal",
        choice_map = {
            "stderr":         test_stderr,
            "ledger":         test_ledger,
            "take_dump":      test_take_dump,
            "pulls_run":      test_pulls_provision,
            "all_or_nothing": test_all_or_nothing,
            "the_loop":       test_the_loop_closes,
            "initiate":       test_initiate_needs_its_session,
        },
        happy      = "SUCCESS.*",
    ).run()
