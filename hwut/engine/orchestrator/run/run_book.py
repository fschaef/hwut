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

WHO WANTS THE WHOLE RUN AS DATA HANDS IN A 'booked_sink' (spec/88 4.1): it
hears every record AS IT WAS BOOKED, and before a red one what the case printed
-- 'platform.record' and 'case.output', of whatever host.
______________________________________________________________________________
"""
import os

from ...platforms.report import task_of
from .dispatcher         import _booking, bookkeeper_of, verdict_named
from .host_record        import outcome_of, output_tuple_of, record_of
from .report_fold        import case_key


class CRunBook:
    """The bookkeeper's side of the run of 'tree_plan'; 'emit' says an event
    of that run. 'booked_sink', a callable (dict), is told what was booked,
    as data; None: nobody asks."""

    def __init__(self, tree_plan, emit, booked_sink=None):
        self._tree_plan   = tree_plan
        self._emit        = emit
        self._booked_sink = booked_sink
        self._output_db   = {}         # (host, case) -> its 'case.output's,
                                       # until the case is booked
        #  WHERE THE RUN READS THE REPORTS OF ITS HOSTS: what every host
        #  said, by case (a CReportFold); the cases of it that are booked;
        #  and those booked red that the stream had not shown red.
        self._fold       = getattr(tree_plan, "report_fold", None)
        self._booked_set = set()
        self.red_n       = 0
        self._book_db    = {}          # directory -> the Bookkeeper by which
                                       # the cases of other hosts are booked
        self._owed_db    = self._owed_of_reports()

    def heard(self, host, directory, record, bookkeeper=None,
              output_tuple=()):
        """
        RETURN: None. The record of one case that the host 'host' ran in
                'directory' is in the book, and what the booking had to say
                is in the stream. 'record' is a CRecord -- with
                'bookkeeper', THE ONE of its directory for this run (B-30)
                -- or a 'platform.record', before which its host sent
                'output_tuple', what the case printed.

        What is no record, or of no directory of this run, is the host's
        failure: said, not booked.

        A CASE THAT A REPORT SPEAKS OF TOO is booked ONCE, as the fold of
        all that was said of it ('report_fold.py'; spec/63 R-3), WHEN THE
        ONE WHOSE EVENTS THE STREAM SHOWS HAS SPOKEN: this run's own record
        of a case that it runs itself; of a case that only reports speak
        of, the record of the report that is booked. What is still owed
        when the run ends, then ('closed').
        """
        if self._booked_sink is not None:
            if not isinstance(record, dict):
                output_tuple = output_tuple_of(
                    directory, record,
                    os.path.join(self._tree_plan.root, directory))
            self._output_db[(host, _key_of(directory, record))] = output_tuple
        if self._folded_f(host, directory, record): return
        self._booked_as_is(host, directory, record, bookkeeper)

    def _booked_as_is(self, host, directory, record, bookkeeper=None):
        """RETURN: None. As 'heard', for a record that is booked as it is:
        no report speaks of its case, or it is the fold of its case."""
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
        self._handed_on(host, directory, record)

    def _handed_on(self, host, directory, record):
        """RETURN: None. Whoever wants the run as data was told the record
        'record' of the host 'host', which is in the book now, and before it
        what its case printed."""
        if self._booked_sink is None: return
        for message in self._output_db.pop(
                           (host, _key_of(directory, record)), ()):
            self._booked_sink(message)
        self._booked_sink(record if isinstance(record, dict)
                          else record_of(directory, record))

    def output_refused(self, host, fault):
        """RETURN: None. What the host 'host' sent as the output of a case is
        none, 'fault' says why: its failure is in the stream."""
        self._host_failed(host, "the output of a case may not be read (%s); "
                                "left out" % fault)

    def _folded_f(self, host, directory, record):
        """RETURN: bool, True where the record 'record' of the host 'host' is
        one of a case that a report speaks of too: it is with the others
        now, and the case is booked as their fold where this is the word
        of the one whose events the stream shows."""
        fold = self._fold
        if fold is None: return False
        message = record if isinstance(record, dict) \
                  else record_of(directory, record)
        if not (fold.held_f(message) and fold.heard(host, message)):
            return False
        key = case_key(message)
        if (key[0], task_of(key[1], key[2])) in fold.own_set:
            due_f = not fold.reported_f(host)
        else:
            due_f = fold.folded_of(key)[1][0] == host
        if due_f: self._fold_booked(key)
        return True

    def closed(self):
        """RETURN: None. The run has ended: every case of the fold that is
        not booked yet -- one that this run was to run and did not -- is
        booked, as the reports have it."""
        if self._fold is not None:
            for key in self._fold.case_tuple(): self._fold_booked(key)
        self.written()

    def _owed_of_reports(self):
        """RETURN: dict, directory -> int, how many cases the reports of the
        other hosts hold of it: of the directories of which this run runs none
        itself. THEIR BOOK IS WRITTEN ONCE, when the last one is in
        (spec/88 3.15): the records stand in the reports, and what is lost
        with this process is read again."""
        if self._fold is None: return {}
        own_set = {directory for directory, _ in self._fold.own_set}
        owed_db = {}
        for directory, _, _ in self._fold.case_tuple():
            if directory not in own_set:
                owed_db[directory] = owed_db.get(directory, 0) + 1
        return owed_db

    def _bookkeeper_of(self, path, entry):
        """RETURN: Bookkeeper, the one of the directory 'entry' at 'path' for
        the cases of other hosts; it gathers, where more than one is owed.
        Raises what 'gather' raises."""
        found = self._book_db.get(entry.directory)
        if found is None:
            found = bookkeeper_of(path, entry)
            if self._owed_db.get(entry.directory, 0) > 1: found.gather()
            self._book_db[entry.directory] = found
        return found

    def written(self, directory=None):
        """RETURN: None. What was gathered of 'directory' -- None: of every
        one -- stands in its book. Where it cannot be written, it is said:
        none of its cases is booked."""
        for name in [directory] if directory is not None \
                    else list(self._book_db):
            book = self._book_db.get(name)
            if book is None or not book.gathering_f(): continue
            try:
                book.written()
            except Exception as error:                  # noqa: BLE001
                self._emit("fault", directory=name,
                           text="the records of '%s' were not booked: %s: %s"
                                % (name, type(error).__name__, error))

    def _fold_booked(self, key):
        """RETURN: None. The case 'key' of the fold is in the book, once;
        where the book then says what the stream did not show, it is said
        again as it is booked (spec/63 E-58)."""
        if key in self._booked_set: return
        self._booked_set.add(key)
        booked, host_tuple = self._fold.folded_of(key)
        self._booked_as_is(host_tuple[0], key[0], booked)
        if key[0] in self._owed_db:
            self._owed_db[key[0]] -= 1
            if not self._owed_db[key[0]]: self.written(key[0])
        again = self._fold.again_of(key)
        if again is None: return
        report = outcome_of(booked).result.report.value
        extra  = {} if again.good_f else {"report": report}
        self._emit("run-begun", directory=again.directory, task=again.task,
                   task_kind="TEST")
        self._emit("run-ended", directory=again.directory, task=again.task,
                   task_kind="TEST", good=again.good_f,
                   verdict=verdict_named("ok" if again.good_f
                                         else "test-failed", again.good_f,
                                         report), **extra)
        if again.good_f: return
        self.red_n += 1
        if again.ran_f:
            self._emit("warning",
                       text="NOTE: '%s' in '%s' was ok as this run ran it "
                            "and failed on host '%s': booked as failed, and "
                            "shown again as that host has it."
                            % (again.task, again.directory, again.host))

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
        return lambda: _booking(self._bookkeeper_of(path, entry), outcome,
                                message.get("test"), message.get("choice"))

    def _host_failed(self, host, text):
        """RETURN: None. The failure of the host 'host' is in the stream."""
        self._emit("platform-failed", name=host, step="active", host=True,
                   failure="NOT FUNCTIONAL", text=text)


def _key_of(directory, record):
    """RETURN: (str, str, str or None), the case of 'record', a CRecord of
    the directory 'directory' or a 'platform.record': directory, test,
    choice."""
    return case_key(record) if isinstance(record, dict) \
           else (directory, record.test, record.choice)


def _case_said(test, choice):
    """RETURN: str, the case of 'test' and 'choice' as a run names it."""
    return "%s" % test if choice is None else "%s %s" % (test, choice)
