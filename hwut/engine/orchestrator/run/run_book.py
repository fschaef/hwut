"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE BOOKKEEPER'S SIDE OF ONE RUN (intend/82 H-4; ruled 2026-12-28,
         "(b)": the bookkeeper books when the event arrives and says its own
         lines on the bus). Every record of a case, of whatever host, is
         handed to ONE object, 'CRunBook.heard'; it books, and what the
         booking has to say goes into the run's stream by the run's own
         'emit':

    report   "REGISTERED <case>: ..."   the register had no entry for the
                                        case and has one now (E-41)
    fault    "the record of '<case>' from host '<host>' was not booked:
              ..."                      the booking raised
    platform-failed (the host's)        what came back is no record, or of
                                        no directory of this run

ONE FUNCTION BOOKS, 'dispatcher._booking', for every host. THE CARRIER
DIFFERS: a case of this host comes as its CRecord, the Outcome as it lives; a
case of another host as its 'platform.record', data ('host_record.py'), laid
into an Outcome by hwut's own constructors. Nothing of what comes back is
loaded or run (U-32).

'dir-done' MEANS "RAN"; "BOOKED" IS SAID HERE. A booking that raised fails no
directory: it is a fault of the run, said where it happened; the run ends 1
by it, as by any fault.
______________________________________________________________________________
"""
import os

from .dispatcher  import _booking, bookkeeper_of
from .host_record import outcome_of


class CRunBook:
    """The bookkeeper's side of the run of 'tree_plan'; 'emit' says an event
    of that run."""

    def __init__(self, tree_plan, emit):
        self._tree_plan = tree_plan
        self._emit      = emit

    def heard(self, host, directory, record, bookkeeper=None):
        """
        RETURN: None. The record of one case that the host 'host' ran in
                'directory' is in the book, and what the booking had to say
                is in the stream. 'record' is a CRecord -- with
                'bookkeeper', THE ONE of its directory for this run (B-30)
                -- or a 'platform.record'.

        What is no record, or of no directory of this run, is the host's
        failure: said, not booked.
        """
        if isinstance(record, dict):
            booking = self._booking_of(host, record)
            name    = _case_said(record.get("test"), record.get("choice"))
        else:
            booking = lambda: record.booking(bookkeeper)        # noqa: E731
            name    = _case_said(record.test, record.choice)
        if booking is None: return
        try:
            notice = booking()
        except Exception as error:                      # noqa: BLE001
            self._emit("fault", directory=directory,
                       text="the record of '%s' from host '%s' was not "
                            "booked: %s: %s"
                            % (name, host, type(error).__name__, error))
            return
        if notice is not None:
            self._emit("report", directory=directory, text=notice)

    def _booking_of(self, host, message):
        """RETURN: callable, that books the 'platform.record' 'message' of
        the host 'host' and answers its NOTE; None, where 'message' is no
        record or of no directory of this run -- said as the host's
        failure."""
        try:
            outcome = outcome_of(message)
        except Exception as error:                      # noqa: BLE001
            #  DATA COMING BACK IS UNTRUSTED (U-32): what is no record is
            #  the host's failure. Nothing of it is loaded or run.
            self._host_failed(host, "its record of '%s' may not be read "
                              "(%s); not booked"
                              % (message.get("test"), error))
            return None
        tree_plan = self._tree_plan
        entry = next((entry for entry in tree_plan
                      if entry.directory == message.get("directory")), None)
        if entry is None:
            self._host_failed(host, "its record of '%s' is of '%s', no "
                              "directory of this run; not booked => run "
                              "where its share was cut"
                              % (message.get("test"),
                                 message.get("directory")))
            return None
        path = os.path.normpath(os.path.join(tree_plan.root, entry.directory))
        return lambda: _booking(bookkeeper_of(path, entry), outcome,
                                message.get("test"), message.get("choice"))

    def _host_failed(self, host, text):
        """RETURN: None. The failure of the host 'host' is in the stream."""
        self._emit("platform-failed", name=host, step="active", host=True,
                   failure="NOT FUNCTIONAL", text=text)


def _case_said(test, choice):
    """RETURN: str, the case of 'test' and 'choice' as a run names it."""
    return "%s" % test if choice is None else "%s %s" % (test, choice)
