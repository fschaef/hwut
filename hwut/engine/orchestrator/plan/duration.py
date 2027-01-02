"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHAT THE CASES OF AN EARLIER RUN TOOK, for the cut of the next one
         (spec/88 3.11) and for the order in which a host runs its share.

    durations = durations_of(report.message_tuple)
    durations.weights(cases)          CWeights, for the cut
    durations.name_db(directory)      'test-a.sh x' -> milliseconds, for the
                                      order ('run_plan.py')

THE SOURCE is the whole report of a run, or the report of one host
('engine/platforms/report.py'): from the 'run-begun' of a task to its
'run-ended' -- what it kept a place of the host busy, its comparison too. Of a
case that is said twice, the last. A case that was skipped has none.

CASES WEIGH their durations, and with them the builds of their test
applications, each once on the host that has one of its cases. A CASE THAT WAS
NOT MEASURED weighs the mean of those that were. Where none was there are no
weights: the number of cases decides.

A DURATION IS A HINT: it says nothing of a verdict, and another one makes
another cut of the same cases.
______________________________________________________________________________
"""
import os
from dataclasses import dataclass, field
from datetime    import datetime

EVENT_KIND = "run.event"


@dataclass(frozen=True)
class CDurations:
    """What an earlier run took, in milliseconds: 'case_db', per case -- (test
    below the root, choice or None); 'build_db', per test application below
    the root, its build."""
    case_db:  dict = field(default_factory=dict)
    build_db: dict = field(default_factory=dict)

    def weights(self, case_iterable):
        """
        RETURN: CWeights, what the cases 'case_iterable' weigh in a cut;
                None, where none of them was measured.
        """
        case_list  = list(case_iterable)
        known_list = [self.case_db[case] for case in case_list
                      if case in self.case_db]
        if not known_list: return None
        mean = sum(known_list) // len(known_list)
        return CWeights({case: max(1, self.case_db.get(case, mean))
                         for case in case_list}, self.build_db)

    def name_db(self, directory):
        """RETURN: dict, per measured case of 'directory' (below the root) the
        name of its node in a plan, 'test-a.sh x' -> float, milliseconds, as
        'bookkeeper/traces.duration_db_of' answers it."""
        directory = os.path.normpath(directory).replace(os.sep, "/")
        return {" ".join(filter(None, (os.path.basename(test), choice))):
                    float(duration)
                for (test, choice), duration in self.case_db.items()
                if (os.path.dirname(test) or ".") == directory}


@dataclass(frozen=True)
class CWeights:
    """What the cases of a cut weigh, in milliseconds: 'case_db', per case, at
    least 1; 'build_db', per test application that has one, its build."""
    case_db:  dict
    build_db: dict = field(default_factory=dict)

    def of(self, case_iterable, standing_iterable=()):
        """RETURN: int, what the cases 'case_iterable' weigh on one host: each,
        and the build of each of their tests once -- none for a test of which
        the host has a case already, in 'standing_iterable'."""
        case_list = list(case_iterable)
        build_set = {test for test, _ in case_list if test in self.build_db}
        if build_set:
            build_set -= {test for test, _ in standing_iterable}
        return self.of_cases(case_list) \
               + sum(map(self.build_db.__getitem__, build_set))

    def of_cases(self, case_iterable):
        """RETURN: int, what the cases 'case_iterable' weigh without any
        build: what a cut can divide."""
        return sum(map(self.case_db.__getitem__, case_iterable))


def durations_of(message_iterable):
    """
    RETURN: CDurations, what the tasks took of which the lines
            'message_iterable' (dict) of a report say that they began and that
            they ended. What is no such line, or none that reads, is passed
            over: a duration is a hint.
    """
    begun_db, case_db, build_db = {}, {}, {}
    for message in message_iterable:
        event = message.get("event")
        if message.get("kind") != EVENT_KIND or not isinstance(event, dict):
            continue
        key, when = _task_of(event), _instant_of(event)
        if key is None or when is None: continue
        if event["kind"] == "run-begun": begun_db[key] = when
        elif key in begun_db and not event.get("skipped"):
            took = max(1, round((when - begun_db.pop(key)) * 1000))
            test, choice, build_f = key
            if build_f: build_db[test]          = took
            else:       case_db[(test, choice)] = took
    return CDurations(case_db, build_db)


def _task_of(event):
    """RETURN: (str, str or None, bool), what the event 'event' says began or
    ended: the test below the root, its choice, True for the build of that
    test ('build[<framework> <file>]', 'plan/provision_build.py'); None, where
    it is another event."""
    directory, task = event.get("directory"), event.get("task")
    if event.get("kind") not in ("run-begun", "run-ended") \
       or not isinstance(directory, str) or not isinstance(task, str):
        return None
    build_f = event.get("task_kind") == "BUILD"
    if build_f:
        file, choice = task.removesuffix("]").partition(" ")[2], None
    elif event.get("task_kind") == "TEST":
        file, _, choice = task.partition(" ")
    else:
        return None
    return (os.path.normpath(os.path.join(directory, file))
                   .replace(os.sep, "/"), choice or None, build_f)


def _instant_of(event):
    """RETURN: float, the seconds since the epoch that 'event' says; None,
    where it says no instant."""
    try:
        return datetime.fromisoformat(str(event.get("when"))).timestamp()
    except ValueError:
        return None
