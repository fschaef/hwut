"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE CUT OF A RUN AMONG THE HOSTS OF A TOOLBOX, BEFORE IT STARTS
         (spec/63 section 15, D-42, D-43; intend/78: "aus einem Guss" -- hwut
         cuts the work by the tools that a case needs). A hosts file may give
         a toolbox several hosts:

    hosts { r3 { provides: [ "linux" ] }, r4 { provides: [ "linux" ] },
            r5 { provides: [ "linux" ] } }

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
before.

THE CUT IS MADE ONCE (spec/63 o-24 (a), read out of intend/82 H-2: the plan
that a host was handed is the one statement of what it has). The run that
collects what the hosts report does not cut again: it READS the cut that was
written, where it is told where the shares stand ('--shares').

    share_tuple_of(box_db, tie_db, hosts)    the shares, one per host: made
    share_tuple_read(cut, box_db)            the shares as they were
                                             written, held to this run
______________________________________________________________________________
"""
import os
from dataclasses import dataclass, replace



@dataclass(frozen=True)
class CShare:
    """What one host is handed: 'host', its name; 'toolbox_tuple', the
    toolboxes that it has to provide for its cases, sorted; 'case_tuple', its
    cases -- (test below the root of the run, choice) --, sorted.
    WHAT THE HOST MUST KNOW TO PLACE THEM AS THEY WERE PLACED WHERE THE CUT
    WAS MADE, as a wire brings it ('run/host_part.py'): 'toolbox_host', of
    (toolbox, host), which toolbox is on which host as this host is handed
    them; 'local_absent', the tools that the host 'local' promises and
    lacks."""
    host:          str
    toolbox_tuple: tuple = ()
    case_tuple:    tuple = ()
    toolbox_host:  tuple = ()
    local_absent:  tuple = ()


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
    #  'local' IS A HOST OF A LIST AS EVERY OTHER (spec/63 E-132): behind
    #  another host it takes its share; the run that cuts determines this
    #  host a second time with it ('run/orchestrate.py').
    list_db = dict(hosts.toolbox_tuple)
    unit_db = {}                           # (who may take it, unit) -> cases
    for case, box_tuple in box_db.items():
        may_tuple = _may_take(box_tuple, list_db)
        #  NOBODY IS LEFT TO TAKE IT: it is in no share; who cuts says so.
        if not may_tuple: continue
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


def share_tuple_read(cut, box_db):
    """
    RETURN: (tuple of CShare, tuple), the shares of the cut that was written
            -- 'cut': per host (its name, the toolboxes of its share, its
            cases) -- as THIS run takes them, in the order of 'cut'; and the
            cases of this run that no share holds, sorted.

    'box_db': the cases of this run that are another host's, as for
    'share_tuple_of'. A HOST HAS OF ITS SHARE WHAT THIS RUN ASKS FOR: a case
    of a share that is none of 'box_db' -- outside the selection of this
    run, or this host's own -- is not expected of its host. A case that no
    share holds was handed to nobody: the caller refuses the run by it.
    """
    share_tuple = tuple(
        CShare(host, tuple(toolbox_tuple),
               tuple(sorted((case for case in case_tuple if case in box_db),
                            key=_case_key)))
        for host, toolbox_tuple, case_tuple in cut)
    held_set = {case for share in share_tuple for case in share.case_tuple}
    return share_tuple, tuple(sorted((case for case in box_db
                                      if case not in held_set),
                                     key=_case_key))


def without_hosts(hosts, out_set):
    """RETURN: CHosts, 'hosts' with the hosts 'out_set' in no list of a
    toolbox: who cuts with it hands them nothing."""
    return replace(hosts, toolbox_tuple=tuple(
        (box, tuple(name for name in name_tuple if name not in out_set))
        for box, name_tuple in hosts.toolbox_tuple))


def may_take_tuple(box_tuple, hosts):
    """RETURN: tuple of str, the hosts of 'hosts' that may take a case whose
    tools are taken from the toolboxes 'box_tuple': those that stand in
    the list of every one of them."""
    return _may_take(box_tuple, dict(hosts.toolbox_tuple))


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
