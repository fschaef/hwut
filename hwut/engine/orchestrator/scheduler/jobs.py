"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE JOBS OF THE TOOLS -- who may use a tool that bounds its use
         ('jobs' in 'HWUT_ROOT/toolbox.conf'; intend/63 H-28, spec/63 section
         13): a board, a licence.

    jobs = tool_jobs_of({"de10": 1}, plan)
    if jobs.free_f(key, state): jobs.take(key)
    ...
    jobs.give(key, state)

A TASK HOLDS ONE JOB of every bounded tool that it needs, all at once or none
(D-19): a test, a handler, and the deploy of a test. A build needs none.

A DEPLOY CHANGES THE TOOL FOR EVERYBODY -- it flashes the board. From its start
to the end of the last test that it serves the tool is its application's ALONE
(D-18). MEASURED before (a519c43c): a board was flashed for d2 while the test of
d1 waited for a slow one; it ran on the image of d2.

NOBODY WAITS WHILE HOLDING A TOOL ALONE: the deploy starts once all else has
ended that its tests depend on. What depends on them in turn cannot have; where
that needs the tool itself, one deploy cannot serve ('conflict_list'). Where
two applications with DIFFERENT tools depend on each other, nothing would start:
then the rule is dropped, not the ownership ('let_go').

THE BUDGET ('budget.py') is another matter: a task holds a job of this host as
well.
______________________________________________________________________________
"""
from dataclasses import dataclass

from .budget     import CBudget
from .state      import TERMINAL_SET
from ..plan.form import E_TaskKind


@dataclass(frozen=True, slots=True)
class CAlone:
    """An application that has tools alone from its deploy on."""
    tool_tuple:  tuple            # the tools
    member_set:  frozenset        # keys: the deploy, the tests it serves that
                                  # need a tool of these
    before_set:  frozenset        # keys: what must have ended before the deploy


class CToolJobs:
    """The jobs held of the tools of one run."""

    def __init__(self, limit_db, need_db, alone_db):
        """'limit_db' tool -> its 'jobs'; 'need_db' task key -> tuple of the
        tools it holds a job of; 'alone_db' key of a deploy -> CAlone."""
        self.budget_db = {name: CBudget(n) for name, n in limit_db.items()}
        self.need_db   = need_db
        self.alone_db  = alone_db
        self.owner_db  = {}            # tool -> CAlone that has it now
        self.strict_f  = True          # False: 'let_go' was called

    def free_f(self, key, state):
        """RETURN: bool, True where the task 'key' may take its jobs now;
        'state' the CPlanState of the run."""
        name_tuple = self.need_db.get(key, ())
        if not name_tuple: return True
        self._release(state)
        for name in name_tuple:
            owner = self.owner_db.get(name)
            if owner is not None and key not in owner.member_set: return False
            if not self.budget_db[name].free_f():                 return False
        alone = self.alone_db.get(key)
        if alone is None: return True
        if any(self.budget_db[name].held_n for name in alone.tool_tuple):
            return False
        return not self.strict_f \
               or all(state.state(other) in TERMINAL_SET
                      for other in alone.before_set)

    def take(self, key):
        """RETURN: None. The jobs of the task 'key' are held; the tools are its
        application's alone, where it is a deploy."""
        for name in self.need_db.get(key, ()):
            self.budget_db[name].take_f()
        alone = self.alone_db.get(key)
        if alone is None: return
        self.owner_db.update({name: alone for name in alone.tool_tuple})

    def give(self, key):
        """RETURN: None. The jobs that the task 'key' took are given back."""
        for name in self.need_db.get(key, ()):
            self.budget_db[name].give()

    def let_go(self):
        """RETURN: None. A deploy waits no more for what its tests depend on.
        For a run in which nothing else could start; raises RuntimeError where
        that was not enough."""
        if not self.strict_f:
            raise RuntimeError("the tools hold each other: %s"
                               % ", ".join("'%s'" % name
                                           for name in sorted(self.owner_db)))
        self.strict_f = False

    def _release(self, state):
        """RETURN: None. A tool whose application has no task left that needs
        it is nobody's alone."""
        for name, alone in list(self.owner_db.items()):
            if all(state.state(key) in TERMINAL_SET
                   for key in alone.member_set): del self.owner_db[name]


def tool_jobs_of(limit_db, plan):
    """RETURN: CToolJobs, for the CTestPlan 'plan' and the tools 'limit_db',
    name -> the number of its jobs."""
    need_db  = _need_db(limit_db, plan)
    alone_db = {}
    for node in plan:
        if node.kind is not E_TaskKind.DEPLOY: continue
        name_tuple = need_db.get(node.key(), ())
        if not name_tuple: continue
        member_set, _, before_set = _around(plan, node, need_db)
        alone_db[node.key()] = CAlone(name_tuple, member_set, before_set)
    return CToolJobs(limit_db, need_db, alone_db)


def conflict_list(limit_db, plan):
    """
    RETURN: list of (str, str, str), every case where one deploy cannot serve:
            the application that has a tool alone, the task that its tests
            depend on and that needs the tool too, the tool -- while that task
            waits for a test of the application; empty where there is none.
    """
    need_db, result = _need_db(limit_db, plan), []
    for node in plan:
        if node.kind is not E_TaskKind.DEPLOY: continue
        _, between_set, _ = _around(plan, node, need_db)
        result += [(node.file, plan.node(key).name(), name)
                   for key in sorted(between_set, key=str)
                   for name in need_db.get(key, ())
                   if name in need_db.get(node.key(), ())]
    return result


def _need_db(limit_db, plan):
    """RETURN: dict, task key -> tuple of the tools of 'limit_db' that it holds
    a job of: a test and a handler what they need, a deploy what its tests
    need. The choices of one living application need what any of them needs:
    they travel together."""
    need_db, chunk_db = {}, {}
    for node in plan:
        name_tuple = tuple(n for n in node.unit_tuple if n in limit_db)
        if name_tuple: need_db[node.key()] = name_tuple
        if node.chunk_key() is not None:
            chunk_db.setdefault(node.chunk_key(), []).append(node.key())
    group_list = [(key_list, key_list) for key_list in chunk_db.values()]
    group_list += [(plan.supports_db.get(node.key(), ()), (node.key(),))
                   for node in plan if node.kind is E_TaskKind.DEPLOY]
    for source_iterable, target_iterable in group_list:
        name_tuple = tuple(dict.fromkeys(
            name for key in source_iterable for name in need_db.get(key, ())))
        if name_tuple:
            need_db.update({key: name_tuple for key in target_iterable})
    return need_db


def _around(plan, deploy, need_db):
    """
    RETURN: [0] frozenset, the keys of 'deploy' and of the tests it serves
                that need one of its tools
            [1] set, the keys of what must run between two of them: these
                depend on it, and it waits for one of them
            [2] frozenset, the keys of what else they depend on.
    """
    member_set     = _member_set(plan, deploy, need_db)
    wait_db, by_db = _wait_db(plan, deploy, need_db), {}
    for key, other_set in wait_db.items():
        for other in other_set: by_db.setdefault(other, set()).add(key)
    between_set = (_reached(member_set, wait_db) & _reached(member_set, by_db)) \
                  - member_set
    return member_set, between_set, frozenset(
               key for member in member_set for key in _direct(plan, member)
               if key not in member_set and key not in between_set)


def _reached(key_set, next_db):
    """RETURN: set, the keys reached from 'key_set' by one step or more in
    'next_db', key -> set of keys."""
    result, work_list = set(), list(key_set)
    while work_list:
        for key in next_db.get(work_list.pop(), ()):
            if key in result: continue
            result.add(key)
            work_list.append(key)
    return result


def _wait_db(plan, deploy, need_db):
    """
    RETURN: dict, task key -> set of the keys that it waits for.

    ANOTHER APPLICATION THAT HAS A TOOL OF 'deploy' ALONE runs whole, before
    or after: what one of its tests waits for, all of it waits for.
    """
    wait_db = {node.key(): set(_direct(plan, node.key())) for node in plan}
    for node in plan:
        if node.kind is not E_TaskKind.DEPLOY or node is deploy \
           or not set(need_db.get(node.key(), ())) \
                  & set(need_db[deploy.key()]): continue
        group   = _member_set(plan, node, need_db)
        waiting = {k for key in group for k in _direct(plan, key)} - group
        for key in group: wait_db[key] = waiting
    return wait_db


def _direct(plan, key):
    """RETURN: tuple, the keys that the task 'key' waits for itself."""
    return tuple(plan.before_db.get(key, ())) \
           + tuple(plan.supporter_db.get(key, ()))


def _member_set(plan, deploy, need_db):
    """RETURN: frozenset, the keys of 'deploy' and of the tests it serves that
    need a bounded tool."""
    return frozenset((deploy.key(),)) | frozenset(
               key for key in plan.supports_db.get(deploy.key(), ())
               if key in need_db)
