"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE CUT OF A RUN AMONG ITS HOSTS, BEFORE IT STARTS
         (spec/63 section 15, D-42, D-43; intend/78: "aus einem Guss" -- hwut
         cuts the work by the tools that a case needs). A hosts file may give
         a tool several hosts:

    hosts { r3 { provides: [ "dev" ] }, r4 { provides: [ "dev" ] },
            r5 { provides: [ "dev.gcc", "dev.make" ] } }

         EVERY ONE OF THEM HAS ITS SHARE (S-5d; until then a run with
         a wire took the first of them, D-31). A run with a wire hands each
         host the plan of its share; a host that is reached by no wire is
         handed it in a file, before anything runs: 'hwut.plan <hosts file>
         --json=<file>'.

    WHO MAY TAKE A CASE   the hosts that provide EVERY tool it needs, in the
                          order of the hosts file ('toolbox.host_tuple_of')
    THE UNIT              a test application with its choices, and with it
                          every application of its directory that
                          'dependency' ties to it: one build, one order
    DIVIDED               is a unit whose cases took longer than an even
                          share, where NOTHING TIES its choices (spec/88
                          3.13): no 'dependency' that names them, no process
                          that serves them all ('interactive'). A build ties
                          nothing: each host that gets a part builds, and the
                          build weighs on each
    THE RULE              the heaviest unit first, to the host with the least
                          so far; equal: by path, and by the order of the
                          hosts file
    THE WEIGHT            of a case: what it took in an earlier run, where the
                          cut is told ('hwut.plan --durations', spec/88 3.11;
                          'duration.py'); else each weighs the same, the
                          number of cases decides, and no unit is divided

IT READS NO VERDICT OF BEFORE, and a duration only where one is handed in: the
cut is made once and carried, nobody has to make it a second time.

THE CUT IS MADE ONCE (spec/63 o-24 (a), read out of intend/82 H-2: the plan
that a host was handed is the one statement of what it has). The run that
collects what the hosts report does not cut again: it READS the cut that was
written, where it is told where the plan stands ('--plan').

    share_tuple_of(need_db, tie_db, order, weights)
                                             the shares, one per host: made
    share_tuple_read(cut, need_db)           the shares as they were
                                             written, held to this run
______________________________________________________________________________
"""
import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class CShare:
    """What one host is handed: 'host', its name; 'toolbox_tuple', the
    toolboxes that it has to provide for its cases, sorted; 'case_tuple', its
    cases -- (test below the root of the run, choice) --, sorted.
    WHAT THE HOST MUST KNOW TO PLACE THEM AS THEY WERE PLACED WHERE THE CUT
    WAS MADE, as a wire brings it ('run/host_part.py'): 'handed_db', the
    tools that the hosts file says it has and the limits it states."""
    host:          str
    toolbox_tuple: tuple = ()
    case_tuple:    tuple = ()
    handed_db:     dict = field(default_factory=dict)


@dataclass(frozen=True)
class CNeed:
    """What a case asks of a host: 'box_tuple', the toolboxes that its tools
    are in; 'host_tuple', the hosts that provide them all, in the order of
    the hosts file."""
    box_tuple:  tuple = ()
    host_tuple: tuple = ()


def share_tuple_of(need_db, tie_db, order, weights=None):
    """
    RETURN: tuple of CShare, one per host that may take a case of 'need_db',
            in the order of 'order', the names of the hosts -- also one that
            comes out with no case.

    'need_db': case -> CNeed; a case is (test below the root of the run,
               choice). EVERY CASE IN IT HAS A HOST THAT MAY TAKE IT: the
               gate of the run hands in no other ('run/case_place.py'); one
               without a place is not cut, it is said.
    'tie_db':  directory below that root -> what ties its cases: Target ->
               tuple of Target, its 'dependency'; and a target that stands
               for itself, where all its cases stay together.
    'weights': CWeights ('duration.py') of the cases of 'need_db'; None: each
               weighs one.
    """
    #  'local' IS A HOST AS EVERY OTHER (spec/63 E-132): behind another host
    #  it takes its share; the run that cuts determines this host a second
    #  time with it ('run/orchestrate.py').
    unit_db = {}                           # (who may take it, unit) -> cases
    for case, need in need_db.items():
        unit_db.setdefault((need.host_tuple, _unit_of(case, tie_db)),
                           []).append(case)
    may_set = {name for need in need_db.values() for name in need.host_tuple}
    case_db = {name: [] for name in order if name in may_set}
    load_db = dict.fromkeys(case_db, 0)

    def weight_of(case_list, name=None):
        """RETURN: int, what the cases 'case_list' weigh together; on the host
        'name', with what it has already: a build that stands there is made
        once."""
        return len(case_list) if weights is None \
               else weights.of(case_list, () if name is None
                                          else case_db[name])

    part_list = [(may_tuple, unit, case_list)
                 for (may_tuple, unit), case_list in unit_db.items()]
    if weights is not None:
        even      = sum(weight_of(part[2]) for part in part_list) \
                    / max(1, len(case_db))
        part_list = [(may_tuple, unit, part)
                     for may_tuple, unit, case_list in part_list
                     for part in (_parts_of(case_list, tie_db)
                                  if weights.of_cases(case_list) > even
                                  else (case_list,))]
    for may_tuple, _, case_list in sorted(
            part_list, key=lambda part: (-weight_of(part[2]), part[1],
                                         min(map(_case_key, part[2])))):
        #  THE LEAST WITH IT; among equals 'min' takes the first of the file.
        name = min(may_tuple, key=lambda name: load_db[name]
                                               + weight_of(case_list, name))
        load_db[name] += weight_of(case_list, name)
        case_db[name] += case_list
    return tuple(
        CShare(name,
               tuple(sorted({box for case in case_list
                             for box in need_db[case].box_tuple})),
               tuple(sorted(case_list, key=_case_key)))
        for name, case_list in case_db.items())


def share_tuple_read(cut, need_db):
    """
    RETURN: (tuple of CShare, tuple), the shares of the cut that was written
            -- 'cut': per host (its name, the toolboxes of its share, its
            cases) -- as THIS run takes them, in the order of 'cut'; and the
            cases of this run that no share holds, sorted.

    'need_db': the cases of this run that are another host's, as for
    'share_tuple_of'. A HOST HAS OF ITS SHARE WHAT THIS RUN ASKS FOR: a case
    of a share that is none of 'need_db' -- outside the selection of this
    run, or this host's own -- is not expected of its host. A case that no
    share holds was handed to nobody: the caller refuses the run by it.
    """
    share_tuple = tuple(
        CShare(host, tuple(toolbox_tuple),
               tuple(sorted((case for case in case_tuple if case in need_db),
                            key=_case_key)))
        for host, toolbox_tuple, case_tuple in cut)
    held_set = {case for share in share_tuple for case in share.case_tuple}
    return share_tuple, tuple(sorted((case for case in need_db
                                      if case not in held_set),
                                     key=_case_key))


def _case_key(case):
    """RETURN: tuple of str, what the cases of a share are sorted by: the
    test, then the choice -- none before any."""
    return case[0], case[1] or ""


def _parts_of(case_list, tie_db):
    """
    RETURN: list of list, the cases 'case_list' of one unit, divided as far as
            'tie_db' lets them: what it ties stands in one part.
    """
    directory = os.path.dirname(case_list[0][0])
    part_list = [[case] for case in case_list]

    def named_f(target, case):
        """RETURN: bool, True where 'target' names 'case', or its test."""
        return target.file == os.path.basename(case[0]) \
               and target.choice in (None, case[1])
    for target, needed_tuple in tie_db.get(directory, {}).items():
        tied_list = [part for part in part_list
                     if any(named_f(each, case) for case in part
                            for each in (target, *needed_tuple))]
        if len(tied_list) < 2: continue
        part_list = [part for part in part_list if part not in tied_list] \
                    + [sum(tied_list, [])]
    return part_list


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
