"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE WHOLE REPORT OF A RUN, 'hwut.run --whole-report=<file>' (spec/88
         4.1): ONE FILE from which the run can be shown and booked elsewhere,
         without a plan and without a test run. It has the form of the report
         of a host ('engine/platforms/report.py'), one JSON object per line:

    report.head       the host that booked ('local'), the revision, the
                      version of hwut, its compare, the form of a record
    run.event         every event of the run, as its display got it
    case.output       what a red case printed: per file that does not match,
                      and 'stderr'; before the record of the case
    platform.record   every record AS IT WAS BOOKED, of whatever host: one per
                      case, also where several runners reported it
    plan.done         the exit of the run. Without it the file was cut

    refusal_of(path)              why the file may not be written; None
    CWholeReport(path, revision)  the file, open
        .event(item)              an event of the run
        .booked(message)          a record or an output, as it was booked
        .ended(code)              the last line; the file is closed
        .dropped()                nothing was run: no file is left

WHO READS IT: 'playback.py', which shows and books the run elsewhere.

IT STANDS OUTSIDE THE TREE: a file written into the tree makes the revision
'<commit>+changes'.
______________________________________________________________________________
"""
import json
import os

from ....engine.platforms import LOCAL, report


def refusal_of(path):
    """RETURN: None, where the whole report of a run may be written to 'path';
    str, else: why not, with the remedy. A file that is no report is not
    written over."""
    if os.path.isdir(path):
        return "'--whole-report': '%s' is a directory => a file" % path
    if os.path.lexists(path):
        found = report.report_read(path)
        if found is None or found.fault is not None:
            return "'--whole-report': '%s' stands and is no report => " \
                   "another name" % path
    try:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "a", encoding="utf-8", newline="\n"): pass
    except OSError as error:
        return "'--whole-report': '%s' cannot be written: %s" \
               % (path, error.strerror)
    return None


class CWholeReport:
    """The file 'path', which takes the whole report of a run on the revision
    'revision': its head stands in it."""

    def __init__(self, path, revision):
        self._path   = path
        self._handle = open(path, "w", encoding="utf-8", newline="\n")
        self._line(report.head_of(LOCAL, (), revision))

    def event(self, item):
        """RETURN: None. The event 'item' (dict) of the run is in the file."""
        self._line({"kind": report.EVENT_KIND, "event": item})

    def booked(self, message):
        """RETURN: None. 'message', a 'platform.record' as it was booked or a
        'case.output', is in the file."""
        self._line(message)

    def ended(self, code):
        """RETURN: None. The run ended with the exit status 'code': the file
        says so and is whole."""
        self._line({"kind": report.DONE_KIND, "exit": int(code)})
        self._handle.close()

    def dropped(self):
        """RETURN: None. Nothing was run: the file is gone."""
        self._handle.close()
        os.remove(self._path)

    def _line(self, message):
        """RETURN: None. 'message' is a line of the file, whole, on the
        disk."""
        self._handle.write(json.dumps(message, default=str) + "\n")
        self._handle.flush()
