#! /usr/bin/env python3
#
# @hwut {
#     title:        "The bookkeeper's side of a run: one place books every host's records and says what the booking has to say"
#     requirements: ["engine.orchestrator.run.book_hears_every_record"]
#     choices:      ["said", "raised", "no-record", "elsewhere"]
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'run_book.CRunBook' (intend/82 H-4; ruled 2026-12-28, "(b)": the
         bookkeeper books when the event arrives and says its own lines on
         the bus). The object alone: what it is handed, and what it puts
         into the stream. That a run hands it every record -- of this host
         AFTER the case's 'run-ended', of another host as data -- the pages
         'test-endtoend.py stream' and 'services/TEST/test-plan-handed.py
         alike' show.

CHOICES: said, raised, no-record, elsewhere;

said       a record of this host whose booking answers a NOTE (the register
           had no entry): one 'report' with it; one whose booking answers
           none: nothing.
raised     a booking that raises: ONE 'fault' of its directory, naming the
           case, the host and the error; nothing is raised to who handed
           the record in -- the directory that ran the case does not fail
           by it, the run ends 1 by the fault. MEASURED before (main
           0c6bb8b7): the directory broke, its 'run-ended' was not said.
no-record  what comes back from another host and is no record: the HOST'S
           failure ('platform-failed', NOT FUNCTIONAL), nothing booked,
           nothing raised.
elsewhere  a record of a directory that is none of this run: the host's
           failure, with the way out.
______________________________________________________________________________
"""
import sys
from types import SimpleNamespace

from hwut.engine.orchestrator.run.run_book import CRunBook

said_list = []


def emit(kind, **field_db):
    said_list.append((kind, field_db))


def record(test, choice, booking):
    return SimpleNamespace(test=test, choice=choice, booking=booking)


def raising(bookkeeper):
    raise OSError("no room left on the device")


class Plan(list):
    root = "/nowhere"


book = CRunBook(Plan([SimpleNamespace(directory="one/TEST")]), emit)
choice = sys.argv[1]
if choice == "said":
    book.heard("local", "one/TEST",
               record("test-a.sh", "x", lambda bookkeeper: "REGISTERED "
                      "test-a.sh x: ..."), "the bookkeeper of one/TEST")
    book.heard("local", "one/TEST",
               record("test-b.sh", None, lambda bookkeeper: None), None)
elif choice == "raised":
    book.heard("local", "one/TEST", record("test-a.sh", "x", raising), None)
    book.heard("local", "one/TEST", record("test-b.sh", None, raising), None)
elif choice == "no-record":
    book.heard("r1", "one/TEST", {"kind": "platform.record",
                                  "directory": "one/TEST",
                                  "test": "test-a.sh"})
elif choice == "elsewhere":
    import hwut.engine.orchestrator.run.run_book as run_book
    run_book.outcome_of = lambda message: "an outcome"
    book.heard("r1", "nine/TEST", {"kind": "platform.record",
                                   "directory": "nine/TEST",
                                   "test": "test-z.sh", "choice": None})

for kind, field_db in said_list:
    print("%s:" % kind)
    for key, value in sorted(field_db.items()):
        print("    %-10s %s" % (key, value))
print("said: %i" % len(said_list))
print("<hwut-end>")
