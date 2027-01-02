#! /usr/bin/env python3
#
# @hwut {
#     title:    "What the cases of an earlier run took: read out of its report, weighed for the next cut"
#     choices {
#         read   { requirements: ["engine.orchestrator.plan.share_weight"] }
#         weight { requirements: ["engine.orchestrator.plan.share_weight"] }
#         packed { requirements: ["services.run.indirect_durations"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'duration.py' (spec/88 3.11), asked directly.

CHOICES: read, weight, packed;

read    FROM 'run-begun' TO 'run-ended' of a test and of a build, over
        midnight too. The last of two counts. None for a case that was
        skipped, that never ended, that ended without having begun, whose
        instant does not read; a line that is no event is passed over. The
        names of one directory, as the order of a plan asks for them.
weight  A CASE WEIGHS WHAT IT TOOK, and the build of its test
        application; one that was not measured the mean of the others; none
        measured: no weights; never less than 1. TOGETHER, and beside a case
        that stands already: a build weighs once on a host.
packed  ONE LINE OF TEXT, and back: two digits of each duration are kept. Cut,
        changed, of another head, of another shape, or so small that it unpacks
        to a flood: it says nothing. FILLED: of a case that both know, the first
        one's word.
______________________________________________________________________________
"""
import base64
import re
import sys
import zlib

import config                                              # noqa: F401

from hwut.engine.orchestrator.plan.duration import (CDurations,
                                                        durations_of,
                                                        packed_of, unpacked)


def event(kind, when, task, task_kind="TEST", directory="d/TEST", **key_db):
    """RETURN: dict, the line of a report for an event of the run."""
    return {"kind": "run.event",
            "event": {"kind": kind, "when": when, "directory": directory,
                      "task": task, "task_kind": task_kind, **key_db}}


def pair(begun, ended, task, *word_tuple, **key_db):
    """RETURN: list of dict, the two lines of a task that ran."""
    return [event("run-begun", begun, task, *word_tuple),
            event("run-ended", ended, task, *word_tuple, **key_db)]


def test_read():
    """RETURN: None. See the head of this file."""
    T = "2027-01-01T10:00:%s+00:00"
    durations = durations_of(
        [{"kind": "report.head", "host": "r1"},
         {"kind": "platform.record", "test": "test-a.sh"},
         {"kind": "run.event", "event": "no event"}]
        + pair(T % "00.000", T % "01.500", "test-a.sh x")
        + pair(T % "00.000", T % "00.250", "test-a.sh y z")
        + pair("2026-12-31T23:59:59.000+00:00",
               "2027-01-01T00:00:03.000+00:00", "test-b.sh")
        + pair(T % "00.000", T % "05.000", "test-twice.sh")
        + pair(T % "10.000", T % "12.000", "test-twice.sh")
        + pair(T % "00.000", T % "08.000", "build[make test-c.c]", "BUILD")
        + pair(T % "08.000", T % "09.000", "test-c.c", "TEST", "e/TEST")
        + pair(T % "00.000", T % "00.000", "test-skipped.sh", skipped=True)
        + pair(T % "00.000", "no instant", "test-when.sh")
        + pair(T % "00.000", T % "01.000", "on_entry", "FRAME")
        + [event("run-begun", T % "00.000", "test-stopped.sh"),
           event("run-ended", T % "01.000", "test-from-nowhere.sh")])
    print("the cases, in milliseconds:")
    for (test, choice), took in sorted(durations.case_db.items(), key=str):
        print("    %-22s %-4s %6i" % (test, choice, took))
    print("the builds: %s" % durations.build_db)
    for directory in ("d/TEST", "./e/TEST", "f/TEST"):
        print("the names in '%s': %s"
              % (directory, durations.name_db(directory)))


def test_weight():
    """RETURN: None. See the head of this file."""
    def shown(title, durations, *case_tuple):
        """RETURN: None. What each of the cases weighs, with its build; all
        together; and the last where the first stands already."""
        print("--- %s" % title)
        weights = durations.weights(case_tuple)
        if weights is None:
            print("    no weights")
            return
        for case in case_tuple:
            print("    %-8s %-4s %6i" % (*case, weights.of((case,))))
        print("    together      %6i" % weights.of(case_tuple))
        print("    the last, beside the first %6i"
              % weights.of(case_tuple[-1:], case_tuple[:1]))

    durations = CDurations({("d/a", "x"): 100, ("d/a", "y"): 300,
                            ("d/c", "x"): 200, ("d/c", "y"): 200},
                           {"d/c": 1000})
    shown("measured, all of them; 'd/c' has a build of 1000", durations,
          ("d/a", "x"), ("d/a", "y"), ("d/c", "x"), ("d/c", "y"))
    shown("one of 'd/c' asked for: the build is its", durations,
          ("d/c", "x"))
    shown("'d/new' was not measured: the mean of 100 and 300", durations,
          ("d/a", "x"), ("d/a", "y"), ("d/new", None))
    shown("none of them was measured", durations, ("d/new", "x"),
          ("d/new", "y"))
    shown("below a millisecond a part: never less than 1",
          CDurations({("d/a", None): 0}), ("d/a", None))


def test_packed():
    """RETURN: None. See the head of this file."""
    durations = CDurations({("d/a", "x"): 12345, ("d/a", "y z"): 7,
                            ("d/b", None): 999}, {"d/c": 1050})
    text = packed_of(durations)
    print("one line, of these signs alone: %s"
          % bool(re.fullmatch(r"hwut-durations-1:[A-Za-z0-9+/=]+", text)))
    print("back: %s" % unpacked(text + "\n"))
    print("none, back: %s" % unpacked(packed_of(CDurations())))

    def made(content):
        """RETURN: str, the bytes 'content' packed as 'packed_of' packs."""
        return "hwut-durations-1:" + base64.b64encode(
                                         zlib.compress(content)).decode()
    for title, said in (
            ("cut", text[:-8]), ("changed", text.replace(":", ":A")),
            ("another head", text.replace("-1:", "-2:")), ("nothing", ""),
            ("no JSON", made(b"$(rm it)")), ("a list", made(b"[]")),
            ("no number", made(b'{"cases":{"a":{"":"5"}},"builds":{}}')),
            ("a name of two lines",
             made(b'{"cases":{"a\\nb":{"":5}},"builds":{}}')),
            ("a flood", made(b" " * (1 << 27)))):
        print("    %-20s %s" % (title, unpacked(said)))
    print("filled: %s" % durations.filled_by(
          CDurations({("d/a", "x"): 1, ("d/new", None): 2}, {"d/new": 3})))


{"read": test_read, "weight": test_weight, "packed": test_packed}[sys.argv[1]]()
print("<hwut-end>")
