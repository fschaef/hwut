"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE CUT OF A RUN AMONG THE HOSTS OF A TOOLBOX, BEFORE IT STARTS
         (spec/63 section 15, D-42, D-43; intend/78: "aus einem Guss" -- hwut
         cuts the work by the tools that a case needs). A hosts file may give
         a toolbox several hosts:

    toolboxes { linux: [ "r3", "r4", "r5" ] }

         EVERY HOST OF THE LIST HAS ITS SHARE (S-5d; until then a run with
         a wire took the first of them, D-31). A run with a wire hands each
         host the plan of its share; a host that is reached by no wire is
         handed it as a file, before anything runs: 'hwut.plan <hosts file>
         --shares=<directory>'.

    WHO MAY TAKE A CASE   the hosts that stand in the list of EVERY toolbox
                          that its tools are taken from, in the order of the
                          first of them
    THE UNIT              a test application with its choices, and with it
                          every application of its directory that
                          'dependency' ties to it: one build, one order
    THE RULE              the unit with the most cases first, to the host
                          with the fewest so far; equal: by path, and by the
                          order of the list

IT READS NOTHING THAT A CHECKOUT DOES NOT HOLD: no duration, no verdict of
before. Whoever cuts again from the same tree and the same hosts file -- the
run that collects what the hosts report -- cuts alike.

    share_tuple_of(box_db, tie_db, hosts)    the shares, one per host
______________________________________________________________________________
"""
import os
from dataclasses import dataclass

from .wish import LOCAL_PLATFORM


@dataclass(frozen=True)
class CShare:
    """What one host is handed: 'host', its name; 'toolbox_tuple', the
    toolboxes that it has to provide for its cases, sorted; 'case_tuple', its
    cases -- (test below the root of the run, choice) --, sorted."""
    host:          str
    toolbox_tuple: tuple = ()
    case_tuple:    tuple = ()


def share_tuple_of(box_db, tie_db, hosts):
    """
    RETURN: tuple of CShare, one per host that the hosts file 'hosts' names
            in the list of a toolbox whose cases are cut here, in the order
            the file names them -- also one with no case.

    'box_db':  case -> the toolboxes that its tools are taken from; a case is
               (test below the root of the run, choice). EVERY CASE IN IT HAS
               A HOST THAT MAY TAKE IT: the gate of the run hands in no other
               ('run/case_place.py'); one without a place is not cut, it is
               said.
    'tie_db':  directory below that root -> its 'dependency', Target ->
               tuple of Target.
    """
    #  'local' BEHIND ANOTHER HOST TAKES NO SHARE YET (S-5d): its cases
    #  would have to enter the plan of this host after the cut.
    list_db = {box: tuple(name for name in name_tuple
                          if name != LOCAL_PLATFORM)
               for box, name_tuple in hosts.toolbox_tuple}
    unit_db = {}                           # (who may take it, unit) -> cases
    for case, box_tuple in box_db.items():
        may_tuple = _may_take(box_tuple, list_db)
        unit_db.setdefault((may_tuple, _unit_of(case, tie_db)),
                           []).append(case)
    case_db = {name: [] for name in _named(box_db, list_db)}
    for (may_tuple, _), case_list in sorted(
            unit_db.items(), key=lambda item: (-len(item[1]), item[0][1])):
        #  THE FEWEST SO FAR; among equals 'min' takes the first of the list.
        case_db[min(may_tuple, key=lambda name: len(case_db[name]))] \
            += case_list
    return tuple(
        CShare(name,
               tuple(sorted({box for case in case_list
                             for box in box_db[case]})),
               tuple(sorted(case_list, key=_case_key)))
        for name, case_list in case_db.items())


def _case_key(case):
    """RETURN: tuple of str, what the cases of a share are sorted by: the
    test, then the choice -- none before any."""
    return case[0], case[1] or ""


def _may_take(box_tuple, list_db):
    """RETURN: tuple of str, the hosts that stand in the list of every
    toolbox of 'box_tuple', in the order of the first of them."""
    first, *rest = (list_db[box] for box in box_tuple)
    return tuple(name for name in first
                 if all(name in name_tuple for name_tuple in rest))


def _named(box_db, list_db):
    """RETURN: list of str, the hosts of the lists of the toolboxes that
    'box_db' names, each once, in the order the hosts file states them."""
    used_set = {box for box_tuple in box_db.values() for box in box_tuple}
    return list(dict.fromkeys(name for box, name_tuple in list_db.items()
                              if box in used_set for name in name_tuple))


def _unit_of(case, tie_db):
    """
    RETURN: (str, str), the unit of 'case': its directory, and the first by
            name of the applications that 'dependency' ties to its own --
            its own, where none is tied.
    """
    directory, file = os.path.split(case[0])
    tied_set, front = {file}, [file]
    edge_list = [(target.file, needed.file)
                 for target, needed_tuple in tie_db.get(directory, {}).items()
                 for needed in needed_tuple]
    while front:
        name = front.pop()
        for one, other in edge_list:
            for found in ((other,) if one == name else ())  \
                         + ((one,) if other == name else ()):
                if found not in tied_set:
                    tied_set.add(found); front.append(found)
    return directory, min(tied_set)
