"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHAT SEVERAL HOSTS SAY OF ONE CASE, AND THE ONE LINE THAT IS BOOKED
         (spec/63 section 15; R-3, D-57, D-60; ruled 2026-12-26, 12:22 and
         12:34). A run that reads the reports of its hosts ('--reports')
         reads EVERY report before it books the first case, so that the fold
         is in hand for whoever books: a report, a wire, this host.

    "A case reported more than once on the same revision and the same hwut IS
    booked: false beats true; only all true is true."

    report_fold_of(parts, hosts, own)   the fold of a run, every report read
    CReportFold(host_order)
        .heard(host, record)       a 'platform.record' of the host 'host'
        .held_f(record)            another host said something of this case
        .shown_f(host, event)      whether this host's event of a case is
                                   the one the run shows
        .folded_tuple()            per case the one record that is booked
        .again_tuple()             the cases of this run that are shown
                                   again, as a report has them

THE FOLD OF A CASE THAT n HOSTS REPORT:
    verdict     true where every record says true; false, else
    the record  all true: the one of the first host. Else THE LOUDEST REASON
                among the false ones ('first_by_precedence', as hwut folds
                reasons anyway); among equals, the first host
    'env'       every pair '<toolbox>,<host>', joined by '+', each once: the
                record's own first where it is false -- who was red is the
                first --, then in the order of the hosts
    a further   'subjects', file by file: true where every record says true;
    file        a file that the booked record has green and another has red
                is red, with that other record's findings of it
"The order of the hosts" is the order of the hosts file; who is not in it --
this host -- comes after.

A CASE THAT ONE HOST REPORTS (D-57) is its record, as it came: whose part of
the run it was is no question here.

WHAT THE RUN SHOWS OF A CASE THAT SEVERAL REPORT: one host's events, those of
the host whose record is booked -- so that RESULTS and the book say the same.
A case that the run RUNS ITSELF, here or over a wire, is shown as it runs; a
report's events of it are held back. WHAT IS BOOKED IS SHOWN (spec/63 E-58):
where the record that is booked for such a case is a report's and says what
the run did not show -- red where the run saw green, or anything where the
run has no record of its own --, the run shows the case AGAIN at its end, by
the events of that report ('again_tuple'). The last word shown on a case is
the one of the book; RESULTS counts that.
______________________________________________________________________________
"""
import os
from dataclasses import dataclass

from ...operations.report import first_by_precedence
from ...platforms.report  import task_of
from .host_record         import fault_of, outcome_of

ENV_JOIN = "+"


def case_key(record):
    """RETURN: (str, str, str or None), the case that the 'platform.record'
    'record' is of: directory below the root, test, choice."""
    return record.get("directory"), record.get("test"), record.get("choice")


def report_fold_of(part_tuple, hosts, own_iterable=()):
    """
    RETURN: CReportFold, every record of every report of the run -- of the
            parts 'part_tuple' ('host_part.host_part_tuple') whose host
            answers by a report, 'hosts' the CHosts of the run;
            'own_iterable': the cases that this host runs itself, each
            (directory, task);
            None, where the run reads no reports.
    """
    if hosts is None or hosts.reports is None: return None
    fold = CReportFold([host.name for host in hosts.host_tuple])
    own_list = list(own_iterable)
    for name, host, case_tuple, _ in part_tuple:
        if not hasattr(host, "record_tuple"):
            #  A HOST WITH A WIRE runs its cases in this run.
            own_list += [(os.path.dirname(test),
                          task_of(os.path.basename(test), choice))
                         for test, choice in case_tuple]
            continue
        for record in host.record_tuple(): fold.heard(name, record, True)
    fold.own_set = frozenset(own_list)
    return fold


@dataclass(frozen=True)
class CAgain:
    """A case that is shown again, as it is booked: 'task' in 'directory';
    'host' whose record is booked, 'good_f' its verdict; 'ran_f': the run
    has a record of its own of the case, and that one is green;
    'event_tuple' what the report of 'host' says of how the case went."""
    directory:   str
    task:        str
    host:        str
    good_f:      bool
    ran_f:       bool
    event_tuple: tuple


class CReportFold:
    """The records of a run by case; 'host_order' the names of the hosts of
    the hosts file, in its order."""

    def __init__(self, host_order=()):
        self._rank_db   = {name: rank for rank, name in enumerate(host_order)}
        self._db        = {}           # case -> list of (host, record)
        self._report_db = {}           # case -> the host whose events of it
                                       # are shown, among those that report
        self._reported  = set()        # the hosts that answer by a report
        self._event_db  = {}           # (host, directory, task) -> what its
                                       # report says of how the case went
        self.own_set    = frozenset()  # (directory, task): what the run
                                       # runs itself, here or over a wire

    def heard(self, host, record, reported_f=False):
        """
        RETURN: bool, True where the record 'record' of the host 'host' is
                among those of its case now -- a second one of the same host
                for the same case in the place of the first;
                False, where it is no record: it is not taken, and whoever
                books it alone says why ('host_record.fault_of').
        'reported_f': the host answers by a report.
        """
        if fault_of(record) is not None: return False
        if reported_f: self._reported.add(host)
        said_list = self._db.setdefault(case_key(record), [])
        said_list[:] = [said for said in said_list if said[0] != host]
        said_list.append((host, record))
        return True

    def shown_f(self, host, event):
        """
        RETURN: bool, True where the event 'event' of a case, out of the
                report of the host 'host', is one that the run shows: no
                other host speaks of the case, or this one's record is the
                one that is booked. False for a case that the run runs
                itself.
        """
        directory, task = event.get("directory"), event.get("task")
        self._event_db.setdefault((host, directory, task), []).append(event)
        if (directory, task) in self.own_set: return False
        key = next((key for key in self._db
                    if key[0] == directory
                    and task_of(key[1], key[2]) == task), None)
        if key is None: return True
        if key not in self._report_db:
            self._report_db[key] = self._folded(
                [said for said in self._db[key]
                 if said[0] in self._reported])[1][0]
        return self._report_db[key] == host

    def again_tuple(self):
        """
        RETURN: tuple of CAgain, per case that the run ran itself -- or was
                to run -- where the record that is booked is a report's and
                says what the run did not show: red where the run saw green,
                or anything where the run has no record of its own.

        WHAT IS BOOKED IS SHOWN (spec/63 E-58). The run shows of such a case
        the events of the report, after its own: the last word on a case is
        the one of the book, and that is what is counted.
        """
        found = []
        for key, said_list in sorted(self._db.items(), key=str):
            directory, task = key[0], task_of(key[1], key[2])
            if (directory, task) not in self.own_set: continue
            booked, host_tuple = self._folded(said_list)
            if host_tuple[0] not in self._reported: continue
            ran    = [outcome_of(record).result.verdict
                      for host, record in said_list
                      if host not in self._reported]
            good_f = bool(outcome_of(booked).result.verdict)
            if ran and (not all(ran) or good_f): continue
            found.append(CAgain(
                directory, task, host_tuple[0], good_f, bool(ran),
                tuple(self._event_db.get((host_tuple[0], directory, task),
                                         ()))))
        return tuple(found)

    def held_f(self, record):
        """RETURN: bool, True where a host said something of the case of
        'record' already."""
        return case_key(record) in self._db

    def folded_tuple(self):
        """RETURN: tuple of (dict, tuple of str), per case, in the order of
        the cases: the record that is booked for it, and the hosts that
        reported it, the one of the record first."""
        return tuple(self._folded(said_list)
                     for _, said_list in sorted(self._db.items(), key=str))

    def _folded(self, said_list):
        """RETURN: (dict, tuple of str), the fold of the records 'said_list'
        of one case, of (host, record): what is booked, and by whom it was
        said."""
        said_list = sorted(said_list, key=lambda said: self._rank_db.get(
                                          said[0], len(self._rank_db)))
        if len(said_list) == 1:
            return said_list[0][1], (said_list[0][0],)
        result_list = [outcome_of(record).result for _, record in said_list]
        red_list    = [index for index, result in enumerate(result_list)
                       if not result.verdict]
        first = 0
        if red_list:
            loudest = first_by_precedence([result_list[index].report
                                           for index in red_list])
            first   = next(index for index in red_list
                           if result_list[index].report is loudest)
        order = [first] + [index for index in range(len(said_list))
                           if index != first]
        booked = dict(said_list[first][1])
        booked["env"] = ENV_JOIN.join(dict.fromkeys(
                            str(said_list[index][1].get("env"))
                            for index in order))
        _files_folded(booked, [said_list[index][1] for index in order[1:]])
        return booked, tuple(said_list[index][0] for index in order)


def _files_folded(booked, other_list):
    """RETURN: None. 'subjects' and 'findings' of the record 'booked' say of
    every further file what all records say together: a file that 'booked'
    has green and a record of 'other_list' has red is red, with that
    record's findings of it."""
    if not booked.get("subjects"): return
    subject_db = dict(booked["subjects"])
    finding_list = list(booked.get("findings") or ())
    for other in other_list:
        for subject, good_f in (other.get("subjects") or {}).items():
            if good_f or not subject_db.get(subject, False): continue
            subject_db[subject] = False
            finding_list += [finding for finding
                             in (other.get("findings") or ())
                             if finding.get("subject") == subject]
    booked["subjects"], booked["findings"] = subject_db, finding_list
