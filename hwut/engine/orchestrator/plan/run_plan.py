"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE RUN PLAN -- the ONE plan of a run (spec/49 section 3; U-46,
         U-56), joined from the plans determination made per directory.

    run_plan_of(tree_plan, strategy, duration_db_of) -> CTestPlan

    1. every node of every directory's plan, its 'directory' set; its
       links and exclusion sets with it;
    2. the FRAME (U-45): per directory stating 'on_entry' a FRAME node
       and 'on_entry -> T' for every node T of the directory; per
       directory stating 'on_exit' a FRAME node and 'T -> on_exit'.
       ORDERING links: the frame carries no verdict. A directory whose
       plan holds no node gets no FRAME node;
    3. the strategy's injected links -- 'linear' alone injects any;
    4. the ranks: every node's position in ONE sort of the whole plan;
    5. THE PLATFORMS' STEPS (spec/50 section 4; plan/50 PF-3), for every
       platform other than 'local' a TEST node runs on:

           check(P) -> start-tests                      (one start-tests)
           check(P) ==> setup(P) ==> launch(P 1)
           launch(P 1) ==> every task bound to P        TEST on P, and
                                                        what supports it
           start-tests ==> every other task             (the FRAME too)
           every task bound to P -> shutdown(P 1)       ('==>' launch too)

       Every check ends before a test starts; a check that fails takes
       its own platform's steps and tests with it, nothing else (ruled
       2026-12-11, run O-59: 'check ==> start-tests' before, and one
       platform not available skipped every case of the tree).
       Ranked BEFORE every other node (D-7): a container's setup starts
       at once and the local tests fill the rest. 'local' is a platform
       like every other (run O-57): its steps are planned where its entry
       states a script, a test naming no platform bound to it; with no
       script, none -- its steps pass. One instance per platform (P-D10).

           setup(P) ==> teardown(P), shutdown(P 1) -> teardown(P)
                                     where the entry states a 'teardown'
                                     script (U-8; run O-56) -- else none

       A PLACE INSIDE ANOTHER (intend/85 law 19; spec/85 5.2), 'lab.dev' in
       'lab', stands on it:
           launch(lab 1) ==> check(lab.dev)
           shutdown(lab.dev 1) -> shutdown(lab 1)       its teardown too
       and no 'check(lab.dev) -> start-tests': a test that needs neither
       would wait for the launch of 'lab'.

THE SCHEDULER READS THE RANK AND THE LINKS, NOTHING ELSE (U-68). A later
pre-processor may rewrite ranks or add links between this function and
the scheduler.

    'big chunk first'   ranks by the LONGEST_FIRST criteria record; no
                        link injected. WHAT A NODE WAITS FOR IS RANKED
                        BEFORE IT, not by its own duration: its
                        supporters (BUILD, DEPLOY) and the
                        nodes it is ordered after stand just before it
                        where they do not stand earlier already;
                        'on_entry' just before the first-ranked node of
                        its directory, 'on_exit' just after its last.
                        Ranked by their own durations -- a build has
                        none -- they would hold the heavy test behind
                        them back until every lighter test of the run
                        had gone.
    'linear'            ranks by NAME_SORTED, and ORDERING links are
                        injected until ONE flow remains: directories in
                        name order; inside a directory a topological
                        order, ties broken by rank; one link from each
                        node to the next, the frame included. A
                        [MISDEP] node stands terminal before the run and
                        is no member of the flow.
______________________________________________________________________________
"""
from dataclasses import replace

from .form           import (CExclusionSet, CPlanLink, CTask, CTestPlan,
                             E_LinkKind, E_TaskKind)
from ..run.strategy  import (E_RunStrategy, RUN_STRATEGY_ORDER_DB,
                             sort_key_of)


def run_plan_of(tree_plan, strategy, duration_db_of):
    """
    RETURN: CTestPlan, the run plan of 'tree_plan' under 'strategy': the
            nodes of every directory keyed (directory, name), the FRAME
            nodes, the strategy's injected links, every node ranked.

    'strategy'        an E_RunStrategy.
    'duration_db_of'  root-relative directory -> dict, node name ->
                      milliseconds last measured there
                      ('traces.duration_db_of' over the absolute path);
                      asked once per directory, and not at all under
                      'linear', which reads no trace.
    """
    node_list, link_list, exclusion_list = joined_of(tree_plan)
    selection_order = RUN_STRATEGY_ORDER_DB[strategy]
    if strategy is E_RunStrategy.LINEAR:
        duration_db = {}
    else:
        duration_db = {}
        for entry in tree_plan:
            for name, duration in duration_db_of(entry.directory).items():
                duration_db[(entry.directory, name)] = duration
    rank_db = rank_db_of(node_list, selection_order, duration_db,
                         () if strategy is E_RunStrategy.LINEAR
                         else link_list)
    if strategy is E_RunStrategy.LINEAR:
        link_list = link_list + linear_link_list(node_list, link_list,
                                                 rank_db)
    platform_tuple = tuple(getattr(tree_plan, "platform_tuple", ()))
    step_list, step_link_list = platform_step_of(
        tuple(platform.name for platform in platform_tuple),
        node_list, link_list,
        frozenset(platform.name for platform in platform_tuple
                  if (getattr(platform, "spec", None) or {}).get("teardown")))
    #  THE STEPS RANK FIRST (D-7), in the order they were made.
    shift = len(step_list)
    ranked_list = [replace(node, rank=index)
                   for index, node in enumerate(step_list)] \
                  + [replace(node, rank=rank_db[node.key()] + shift)
                     for node in node_list]
    return CTestPlan(ranked_list, link_list + step_link_list,
                     exclusion_list)


def bound_db_of(name_tuple, node_list, link_list):
    """
    RETURN: dict, node key -> list of the names of 'name_tuple' the node is
            BOUND to: the 'unit_tuple' of a node, and that of each node it
            supports -- a build, a deploy (a board's flash), with what
            supports them in turn ('link_list''s SUPPORTS links). A node
            bound to none is not a key.
    """
    supporter_db = {}
    for link in link_list:
        if link.kind is E_LinkKind.SUPPORTS:
            supporter_db.setdefault(link.target, []).append(link.source)
    bound_db = {}
    for node in node_list:
        for name in node.unit_tuple:
            if name not in name_tuple: continue
            work_list = [node.key()]
            while work_list:
                key = work_list.pop()
                if name in bound_db.setdefault(key, []): continue
                bound_db[key].append(name)
                work_list.extend(supporter_db.get(key, ()))
    return bound_db


def platform_step_of(platform_name_tuple, node_list, link_list,
                     teardown_set=frozenset()):
    """
    RETURN: [0] list of CTask   the steps of every platform of
                                    'platform_name_tuple' and
                                    the one 'start-tests'; none at all
                                    where no platform stands;
            [1] list of CPlanLink   their links to each other and to the
                                    nodes of 'node_list' (section 5 of
                                    the module's head).

    A platform of 'teardown_set' -- its entry states a 'teardown'
    script -- has a TEARDOWN step after its shutdown (U-8); no other has.

    A task is BOUND to P where its 'unit_tuple' names P, or where it
    supports one -- a build or deploy of such an application, with
    what supports them in turn ('link_list').
    """
    name_tuple = tuple(dict.fromkeys(
        name for name in platform_name_tuple if name is not None))
    if not name_tuple: return [], []
    bound_db = bound_db_of(name_tuple, node_list, link_list)
    gate = CTask.phony()
    step_list, step_link_list = [], []
    for name in name_tuple:
        check    = CTask.step(E_TaskKind.CHECK, name)
        setup    = CTask.step(E_TaskKind.SETUP, name)
        launch   = CTask.step(E_TaskKind.LAUNCH, name, 1)
        shutdown = CTask.step(E_TaskKind.SHUTDOWN, name, 1)
        step_list += [check, setup, launch, shutdown]
        outer = _outer_of(name, name_tuple)
        step_link_list += [
            CPlanLink(E_LinkKind.ORDERING, check.key(), gate.key())
            if outer is None else
            CPlanLink(E_LinkKind.SUPPORTS,
                      CTask.step(E_TaskKind.LAUNCH, outer, 1).key(),
                      check.key()),
            CPlanLink(E_LinkKind.SUPPORTS, check.key(), setup.key()),
            CPlanLink(E_LinkKind.SUPPORTS, setup.key(), launch.key()),
            CPlanLink(E_LinkKind.SUPPORTS, launch.key(), shutdown.key())]
        if name in teardown_set:
            teardown = CTask.step(E_TaskKind.TEARDOWN, name)
            step_list.append(teardown)
            step_link_list += [
                CPlanLink(E_LinkKind.SUPPORTS, setup.key(), teardown.key()),
                CPlanLink(E_LinkKind.ORDERING, shutdown.key(),
                          teardown.key())]
        if outer is not None:
            last = teardown if name in teardown_set else shutdown
            step_link_list.append(CPlanLink(
                E_LinkKind.ORDERING, last.key(),
                CTask.step(E_TaskKind.SHUTDOWN, outer, 1).key()))
        for node in node_list:
            if name not in bound_db.get(node.key(), ()): continue
            step_link_list += [
                CPlanLink(E_LinkKind.SUPPORTS, launch.key(), node.key()),
                CPlanLink(E_LinkKind.ORDERING, node.key(), shutdown.key())]
    step_list.insert(len(name_tuple), gate)       # after the checks
    step_list = [s for s in step_list if s.kind is E_TaskKind.CHECK] \
                + [gate] + [s for s in step_list
                            if s.kind not in (E_TaskKind.CHECK,
                                              E_TaskKind.PHONY)]
    step_link_list += [CPlanLink(E_LinkKind.SUPPORTS, gate.key(), node.key())
                       for node in node_list if node.key() not in bound_db]
    return step_list, step_link_list


def _outer_of(name, name_tuple):
    """RETURN: str, the innermost place of 'name_tuple' that the place 'name'
    stands in, as its path says: 'lab' for 'lab.dev'; None, where it stands in
    none of them."""
    outer = name.rpartition(".")[0]
    while outer and outer not in name_tuple:
        outer = outer.rpartition(".")[0]
    return outer or None


def joined_of(tree_plan):
    """
    RETURN: [0] list of CTask       every node of every directory's
                                        plan with its directory set, in
                                        walk order; a directory's FRAME
                                        nodes around its own.
            [1] list of CPlanLink       the directories' links, by key,
                                        and the frame's ORDERING links.
            [2] list of CExclusionSet   the directories' exclusion sets,
                                        each bound to its directory.

    No rank is set and no strategy has spoken.
    """
    node_list, link_list, exclusion_list = [], [], []
    for entry in tree_plan:
        directory = entry.directory
        own_list  = [replace(node, directory=directory)
                     for node in entry.plan]
        #  NO NODE, NO FRAME (spec/49 C-3): nothing runs there, and an
        #  entry script would prepare for nothing.
        if not own_list: continue
        if entry.on_entry is not None:
            frame = CTask.frame(directory, "on_entry", entry.on_entry,
                                _handler_unit_tuple(entry, "on_entry"))
            node_list.append(frame)
            link_list.extend(CPlanLink(E_LinkKind.ORDERING,
                                       frame.key(), node.key())
                             for node in own_list)
        node_list.extend(own_list)
        link_list.extend(CPlanLink(link.kind,
                                   (directory, link.source),
                                   (directory, link.target))
                         for link in entry.plan.link_tuple)
        if entry.on_exit is not None:
            frame = CTask.frame(directory, "on_exit", entry.on_exit,
                                _handler_unit_tuple(entry, "on_exit"))
            node_list.append(frame)
            link_list.extend(CPlanLink(E_LinkKind.ORDERING,
                                       node.key(), frame.key())
                             for node in own_list)
            if entry.on_entry is not None:
                link_list.append(CPlanLink(E_LinkKind.ORDERING,
                                           (directory, "on_entry"),
                                           frame.key()))
        exclusion_list.extend(CExclusionSet(exclusion.member_tuple,
                                            directory=directory)
                              for exclusion in entry.plan.exclusion_tuple)
    return node_list, link_list, exclusion_list


def _handler_unit_tuple(entry, role):
    """RETURN: tuple of str, the tools to be launched before the handler
    'role' of the directory of 'entry' runs."""
    place_of = getattr(entry, "handler_place_of", None)
    return () if place_of is None else place_of(role).unit_tuple


def rank_db_of(node_list, selection_order, duration_db, link_list=()):
    """
    RETURN: dict, node key -> int, the rank of every node of
            'node_list': its position in ONE ascending sort of the whole
            list by the criteria record of 'selection_order'
            ('strategy.sort_key_of'), the list index as the candidate's
            plan index. The scheduler starts the admissible node of
            LOWEST rank. Every node has one and no two are equal.

    'duration_db'  node key -> milliseconds last measured; a key absent
                   is 'not measured'.
    'link_list'    the plan's links. Where given, a node PULLS what it
                   waits for: every node it is ordered after or
                   supported by is ranked before it -- just before it,
                   where the sort had put it later. No link given: the
                   sort alone.

    THE FRAME IS RANKED BY ITS DIRECTORY, not by a duration it does not
    have: 'on_entry' just before the first-ranked node of its directory,
    'on_exit' just after its last.
    """
    work_list = [(index, node) for index, node in enumerate(node_list)
                 if node.kind is not E_TaskKind.FRAME]
    #  AN APPLICATION WEIGHS THE SUM OF ITS CHOICES and its choices go
    #  together (O-32) -- inside its own directory: two directories may
    #  hold applications of one name.
    first_db, sum_db = {}, {}
    for index, node in work_list:
        app = _application_of(node)
        first_db.setdefault(app, index)
        weight = duration_db.get(node.key())
        if weight is not None: sum_db[app] = sum_db.get(app, 0) + weight

    def app_of(pair):
        app = _application_of(node_list[pair[0]])
        return sum_db.get(app), first_db[app]

    key_of = sort_key_of(selection_order, duration_db.get, app_of)
    sorted_list = sorted(((index, node.key()) for index, node in work_list),
                         key=key_of)
    order_list  = _pulled([key for _, key in sorted_list], link_list)

    #  THE FRAME NODES, each beside its directory's own.
    first_of, last_of = {}, {}
    for position, key in enumerate(order_list):
        first_of.setdefault(key[0], position)
        last_of[key[0]] = position
    before_db, after_db = {}, {}
    for node in node_list:
        if node.kind is not E_TaskKind.FRAME: continue
        if node.role == "on_entry":
            before_db[first_of[node.directory]] = node.key()
        else:
            after_db[last_of[node.directory]] = node.key()
    result_list = []
    for position, key in enumerate(order_list):
        if position in before_db: result_list.append(before_db[position])
        result_list.append(key)
        if position in after_db:  result_list.append(after_db[position])
    assert len(result_list) == len(node_list) == len(set(result_list)), \
           "the rank order holds %i keys for %i nodes" \
           % (len(result_list), len(node_list))
    return {key: rank for rank, key in enumerate(result_list)}


def _pulled(order_list, link_list):
    """
    RETURN: list of node keys, 'order_list' with every node's
            predecessors -- the sources of its ORDERING and SUPPORTS
            links, and theirs in turn -- standing BEFORE it: a
            predecessor the order put later is moved to just before the
            node that waits for it, predecessors among themselves in
            the order's own sequence. A node not in 'order_list' (a
            FRAME node) is no one's predecessor here.
    """
    position_db = {key: position for position, key in enumerate(order_list)}
    source_db   = {}
    for link in link_list:
        if link.source in position_db and link.target in position_db:
            source_db.setdefault(link.target, []).append(link.source)
    for source_list in source_db.values():
        source_list.sort(key=position_db.__getitem__)
    placed_set, result = set(), []
    for key in order_list:
        #  Depth first, a node after its predecessors: 'stack' holds a
        #  node and how many of its predecessors have been looked at.
        stack = [[key, 0]]
        while stack:
            node, done_n = stack[-1]
            if node in placed_set:
                stack.pop()
                continue
            source_list = source_db.get(node, ())
            if done_n < len(source_list):
                stack[-1][1] += 1
                if source_list[done_n] not in placed_set:
                    stack.append([source_list[done_n], 0])
                continue
            placed_set.add(node)
            result.append(node)
            stack.pop()
    return result


def linear_link_list(node_list, link_list, rank_db):
    """
    RETURN: list of CPlanLink, the ORDERING links 'linear' injects so
            that ONE flow remains (U-56): one link from each node to the
            next of the sequence -- directories in name order; inside a
            directory 'on_entry' first, 'on_exit' last, between them a
            topological order of its nodes over the links that stand,
            ties broken by rank. A link that stands already is not
            repeated. A [MISDEP] node is terminal before the run and no
            member of the sequence.
    """
    sequence = linear_sequence(node_list, link_list, rank_db)
    standing = {(link.source, link.target) for link in link_list
                if link.kind is E_LinkKind.ORDERING}
    return [CPlanLink(E_LinkKind.ORDERING, source, target)
            for source, target in zip(sequence, sequence[1:])
            if (source, target) not in standing]


def linear_sequence(node_list, link_list, rank_db):
    """
    RETURN: list of node keys, the one flow of 'linear': every node that
            is not [MISDEP], directory by directory in name order, each
            directory's nodes in a topological order over the standing
            links (ORDERING and SUPPORTS alike), the lowest rank first
            among those whose predecessors are placed.

    WHAT A DEPLOY SERVES FOLLOWS IT, before anything else that is free: a
    deploy changes its tool for everybody, and the tool is its
    application's alone from the deploy to the last test it serves
    ('scheduler/jobs.py', D-18). MEASURED before (main 62441451; the list
    of errors, D-126): two deployed applications of one directory on a tool
    with 'jobs: 1' -- the flow put both deploys before the first test, the
    second deploy could never have the tool, and the run broke off.
    """
    directory_db = {}
    for node in node_list:
        if node.misdep_f: continue
        directory_db.setdefault(node.directory, []).append(node.key())
    before_db = {}
    for link in link_list:
        before_db.setdefault(link.target, set()).add(link.source)
    served_db = _deploy_served_db(node_list, link_list)

    sequence = []
    for directory in sorted(directory_db):
        pending, owed = set(directory_db[directory]), set()
        while pending:
            ready_list = [key for key in pending
                          if not (before_db.get(key, set()) & pending)]
            assert ready_list, \
                   "'%s': no node of %s is free of predecessors" \
                   % (directory, sorted(pending))
            key = min(ready_list,
                      key=lambda k: (k not in owed, rank_db[k]))
            sequence.append(key)
            pending.discard(key)
            owed.discard(key)
            owed |= served_db.get(key, set()) & pending
    return sequence


def _deploy_served_db(node_list, link_list):
    """RETURN: dict, key of a DEPLOY node -> set of the keys it SUPPORTS:
    the tests that run on what it put in place."""
    deploy_set = {node.key() for node in node_list
                  if node.kind is E_TaskKind.DEPLOY}
    served_db  = {}
    for link in link_list:
        if link.kind is E_LinkKind.SUPPORTS and link.source in deploy_set:
            served_db.setdefault(link.source, set()).add(link.target)
    return served_db


def _application_of(node):
    """
    RETURN: tuple, (directory, application) -- the application a node
            belongs to for the weight of O-32: the file of a TEST node;
            any other node is its own application, by its name.
    """
    if node.kind is E_TaskKind.TEST: return (node.directory, node.file)
    return (node.directory, node.name())
