"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE REPORT OF A HOST, AS A FILE (spec/63 section 15, D-53): what a
         host without a wire says of its part of a run -- the lines that the
         daemon of an ssh host says on its wire, under one head line.

    <directory>/<host>.report

    {"kind": "report.head", "host", "toolboxes", "revision", "version",
     "compare", "record"}          who reports, and what it was measured on
    {"kind": "run.event", ...}     } as on a wire
    {"kind": "platform.record"..}  }
    {"kind": "case.output", ...}   } what a red case printed (spec/88 4.2)
    {"kind": "plan.done", "exit"}  its last line: without it the report was cut

    path_of(directory, host)       where the report of a host stands
    report_read(path)              a CReport; None, where no file stands
    hwut_fault_of(head)            why a report is not of this hwut; None
    head_of(host, boxes, revision) the head line of a report written here
    ReportLink                     the link to a runner, which answers by one:
                                   what 'link.py' asks of every kind, ASKED OF
                                   ITS REPORT, as if it had just answered

WHO WRITES IT: 'hwut.run.remote_agent' ('services/lib/run/remote_agent.py').
WHO READS IT: the run that books, by 'reported_host.py'. NOTHING OF IT IS
EXECUTED: a line is JSON or it is no line of a report (U-32).

THE WHOLE REPORT of a run has the same form (spec/88 4.1): the events of the
run, its records AS THEY WERE BOOKED, 'plan.done' with the exit of the run;
'hwut.run --whole-report' writes it ('services/lib/run/whole_report.py').
______________________________________________________________________________
"""
import json
import os
from dataclasses import dataclass

from .identity import RECORD_FORM, identity
from ...auxiliary.shown_path import shown_path
from .link     import Link

SUFFIX      = ".report"
HEAD_KIND   = "report.head"
DONE_KIND   = "plan.done"
RECORD_KIND = "platform.record"
EVENT_KIND  = "run.event"
OUTPUT_KIND = "case.output"

#  THE KEYS OF THE HEAD LINE, each with the type of its value.
_HEAD_DB = {"kind": str, "host": str, "toolboxes": list, "revision": str,
            "version": str, "compare": str, "record": int}


@dataclass(frozen=True, slots=True)
class CReport:
    """A report, read."""
    path:          str
    head:          dict | None = None  # None: 'fault' says why
    message_tuple: tuple = ()          # of dict, what follows the head, up
                                       # to 'plan.done' and without it
    whole_f:       bool  = False       # it ends with 'plan.done'
    fault:         str | None = None   # why it is no report, one line


def path_of(directory, host):
    """RETURN: str, where the report of the host 'host' stands in
    'directory'."""
    return os.path.join(directory, host + SUFFIX)


def head_of(host, toolbox_iterable, revision):
    """RETURN: dict, the head line of the report that 'host' writes with this
    hwut: of the toolboxes 'toolbox_iterable', measured on the revision
    'revision'."""
    return dict({"kind": HEAD_KIND, "host": host,
                 "toolboxes": list(toolbox_iterable), "revision": revision,
                 "record": RECORD_FORM}, **identity())


def hwut_fault_of(head):
    """RETURN: None, where the report with the head line 'head' was written by
    this hwut, with records in the form that this hwut reads (U-61, D-59);
    str, else: what it is of, said after the word for the report."""
    here = identity()
    if head["version"] != here["version"]:
        return "is of hwut %s, this is %s" % (head["version"],
                                              here["version"])
    if head["compare"] != here["compare"]:
        return "is of a hwut that compares in another way ('compare' %s, " \
               "here %s)" % (head["compare"][:12], here["compare"][:12])
    if head["record"] != RECORD_FORM:
        return "holds records of form %i, this hwut reads form %i" \
               % (head["record"], RECORD_FORM)
    return None


def report_read(path):
    """
    RETURN: CReport, what the file 'path' holds -- 'fault' set where it is no
            report: its head is none, or a line of it is no JSON object;
            None, where no file stands there.
    """
    if not os.path.isfile(path): return None
    message_list = []
    try:
        with open(path, encoding="utf-8") as handle:
            line_list = handle.read().splitlines()
    except (OSError, UnicodeDecodeError) as error:
        return CReport(path, fault="cannot be read (%s)"
                                   % str(error).splitlines()[0])
    for number, line in enumerate(line_list, 1):
        if not line.strip(): continue
        message = _object_of(line)
        if message is None:
            return CReport(path, fault="is no report: line %i is no JSON "
                                       "object" % number)
        message_list.append(message)
    fault = _fault_of_head(message_list[0] if message_list else None)
    if fault is not None: return CReport(path, fault=fault)
    done = next((index for index, message in enumerate(message_list)
                 if message.get("kind") == DONE_KIND), None)
    body = tuple(message_list[1:done])
    return CReport(path, message_list[0],
                   body if done is not None else _ended_tuple(body),
                   done is not None)


def task_of(test, choice):
    """RETURN: str, the name of the case 'test' 'choice' as an event of a run
    names its task."""
    return test if choice is None else "%s %s" % (test, choice)


def _ended_tuple(message_tuple):
    """
    RETURN: tuple of dict, the lines 'message_tuple' of a report that was
            cut, without the records and outputs of the cases whose end the
            cut took.

    A CASE IS REPORTED WHERE ITS END STANDS. A run writes of a case that it
    began, its record, that it ended. A record without the third would be
    booked and shown by nobody: the book would say false where the run
    showed no failure (measured 2026-12-26, a report cut behind a red
    record: "9 ok, 0 fail" over a false line). Such a case counts as not
    reported; the NOTE of its host counts it.
    """
    ended_set = set()
    for message in message_tuple:
        event = message.get("event")
        if message.get("kind") == EVENT_KIND and isinstance(event, dict) \
           and event.get("kind") == "run-ended":
            ended_set.add((event.get("directory"), event.get("task")))
    return tuple(
        message for message in message_tuple
        if message.get("kind") not in (RECORD_KIND, OUTPUT_KIND)
        or (message.get("directory"),
            task_of(message.get("test"), message.get("choice"))) in ended_set)


def _object_of(line):
    """RETURN: dict, the JSON object that 'line' is; None, where it is
    none."""
    try:
        message = json.loads(line)
    except ValueError:
        return None
    return message if isinstance(message, dict) else None


def _fault_of_head(head):
    """RETURN: None, where 'head' is the head line of a report; str, else:
    what is wrong with it, one line."""
    if head is None: return "is empty"
    if head.get("kind") != HEAD_KIND:
        return "does not begin with a '%s' line" % HEAD_KIND
    for key, kind in _HEAD_DB.items():
        if not isinstance(head.get(key), kind) \
           or isinstance(head.get(key), bool):
            return "has a head without '%s'" % key
    return None


class ReportLink(Link):
    """The host 'host' (a CHost) as one that answers by a report; 'directory'
    is where its report stands -- said by the run that reads it, before it
    asks anything."""

    def __init__(self, host, root):
        Link.__init__(self, host, root)
        self.directory = None
        self._report   = None          # CReport, once it was read
        self._read_f   = False

    def path(self):
        """RETURN: str, where the report of this host stands."""
        return path_of(self.directory, self.name)

    def report(self):
        """RETURN: CReport, the report of this host, read once; None, where
        no file stands."""
        if not self._read_f:
            self._report, self._read_f = report_read(self.path()), True
        return self._report

    def fault_of_reach(self):
        """RETURN: None, where the report of this host stands, is one, and
        its head names this host; str, else: why not, one line."""
        report = self.report()
        #  SAID WITH '/' on every system (measured on Windows:
        #  "no report 'reports\\r-2.report'").
        said   = shown_path(self.path())
        if report is None: return "no report '%s'" % said
        if report.fault is not None:
            return "its report '%s' %s" % (said, report.fault)
        if report.head["host"] != self.name:
            return "the report '%s' is of host '%s'" \
                   % (said, report.head["host"])
        return None

    def fault_of_hwut(self):
        """RETURN: None, where the report was written by this hwut, with
        records in the form that this hwut reads (U-61, D-59); str, else."""
        fault = hwut_fault_of(self.report().head)
        return None if fault is None else "its report %s" % fault

    def fault_of_root(self):
        """RETURN: None: where its project stands is the host's own
        affair -- nothing is put there from here."""
        return None

    def sent(self, local, directory, target):
        """RETURN: str: no file is brought to a host that no wire leads
        to."""
        return "cannot be sent: no wire leads to a host that answers by a " \
               "report"

    def removed(self, directory):
        """RETURN: None. Nothing was brought there."""
        return None

    def daemon_argv(self, *word_tuple):
        """RETURN: empty list: no daemon is started on a host that answers
        by a report."""
        return []

