"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHAT THIS DESK KNOWS OF HOW LONG THE CASES TAKE, for a run on the
         machines of a service (spec/88 3.14): it goes along with the start,
         and the cut there weighs by it ('plan/duration.py').

    durations = known(project, directory)
    kept(directory, durations, dialect, system)

IT STANDS IN THE TRACES, 'TEST/TMP/hwut-traces.csv' ('bookkeeper/traces.py'):
the machines of a service are a machine class like any other,
'service-github-linux'. Who asks what THIS machine took passes them over.

OF A CASE THAT RAN ON A SERVICE that time counts, the one of the last day where
it ran on several; of another one what it took here. The cut asks only how the
times stand to one another.

A DURATION IS A HINT: traces that cannot be read say nothing, such as cannot be
written are no fault of the run.
______________________________________________________________________________
"""
import os

from ....engine.bookkeeper import roster, traces
from ....engine.orchestrator.plan.duration import CDurations

SERVICE_MARK = "service-"
RUN, BUILD   = "Run", "Build"


def known(project, directory):
    """RETURN: CDurations, what the cases below 'directory' took, named from
    there; an empty one, where nothing is known. 'project': the one that it
    stands in."""
    case_db, build_db = {}, {}
    directory = os.path.realpath(directory)
    for entry in roster.entry_tuple(project):
        place = os.path.relpath(
                    os.path.realpath(roster.directory_of(project, entry)),
                    directory).replace(os.sep, "/")
        if _outside_f(place): continue
        for (test, choice, operation), took in _took_db_of(
                os.path.join(directory, place)).items():
            test = os.path.normpath(os.path.join(place, test)) \
                          .replace(os.sep, "/")
            if operation == RUN: case_db[(test, choice or None)] = took
            else:                build_db[test] = max(took,
                                                      build_db.get(test, 0))
    return CDurations(case_db, build_db)


def kept(directory, durations, dialect, system):
    """RETURN: None. What the cases below 'directory' took on the machines of
    the service 'dialect' that run 'system', 'durations', stands in the traces
    of their directories -- of those that are here."""
    place_db = {}
    for (test, choice), took in durations.case_db.items():
        place, name = os.path.split(test)
        place_db.setdefault(place, {})[(name, choice or "", RUN)] = took
    for test, took in durations.build_db.items():
        place, name = os.path.split(test)
        place_db.setdefault(place, {})[(name, "", BUILD)] = took
    for place, took_db in place_db.items():
        whole = os.path.join(directory, place)
        if _outside_f(place) or not os.path.isdir(whole): continue
        traces.TraceDb(whole).note_all(
            "%s%s-%s" % (SERVICE_MARK, dialect, system), took_db)


def _outside_f(place):
    """RETURN: bool, True where the relative path 'place' leads out."""
    return os.path.isabs(place) \
           or os.path.normpath(place).split(os.sep)[0] == os.pardir


def _took_db_of(directory):
    """RETURN: dict, (test, choice or "", RUN or BUILD) -> int, milliseconds:
    what stands in the traces of the test directory 'directory', by the rule at
    the head of this file."""
    here, rank_db, took_db = traces.system_key(), {}, {}
    for (system, *key), row in traces.TraceDb(directory).read().items():
        service_f = system.startswith(SERVICE_MARK)
        if not service_f and system != here or key[2] not in (RUN, BUILD):
            continue
        try:    took = round(float(row["duration_ms"]))
        except  (ValueError, OverflowError): continue
        key, rank = tuple(key), (service_f, row["day"])
        if took <= 0 or key in rank_db and rank < rank_db[key]: continue
        rank_db[key], took_db[key] = rank, took
    return took_db
