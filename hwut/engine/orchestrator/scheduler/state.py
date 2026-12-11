"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE STATE OF A PLAN UNDER EXECUTION -- who has ended, who may
         start now. A state machine and nothing else: it runs nothing,
         waits for nothing, and knows no clock.

The scheduler asks 'ready()' and is told which nodes MAY start; which
of them it starts, and in which order, is the scheduler's own judgement
(P-3). It reports back with 'started()' and 'ended()'.

    PENDING     not started; may or may not be ready
    RUNNING     started, not ended
    ENDED_GOOD  ended, the work stood
    ENDED_BAD   ended, the work did not stand -- a test's verdict is
                negative, a build or a deploy broke
    UNSUPPORTED terminal without running: a supporter ended BAD (P-5)
    MISDEP      terminal without running: the dependencies cannot be
                met (P-6) -- reported as FAILURE
    WITHDRAWN   terminal without a verdict: nobody could carry the work
                out (the door of its directory did not open, its
                dispatcher broke) -- not a failure of the test, said
                as a fault by whoever withdrew it

A TERMINAL state satisfies an ordering link, whatever it says: the link
is ordering, not success (R-33), and a node that will never run must not
hold its dependants for ever.
______________________________________________________________________________
"""
from bisect import insort
from enum   import Enum, auto

from ..plan.form import E_TaskKind


class E_TaskState(Enum):
    PENDING     = auto()
    RUNNING     = auto()
    ENDED_GOOD  = auto()
    ENDED_BAD   = auto()
    UNSUPPORTED = auto()
    MISDEP      = auto()
    WITHDRAWN   = auto()


TERMINAL_SET = (E_TaskState.ENDED_GOOD, E_TaskState.ENDED_BAD,
                E_TaskState.UNSUPPORTED, E_TaskState.MISDEP,
                E_TaskState.WITHDRAWN)

FAILURE_SET  = (E_TaskState.ENDED_BAD, E_TaskState.UNSUPPORTED,
                E_TaskState.MISDEP)


class CPlanState:
    """The states of one plan's nodes, and the readiness rules over
    them. Construction settles the [MISDEP] nodes at once: they are
    terminal before anything runs."""

    def __init__(self, plan):
        """
        RETURN: CPlanState over 'plan', every node PENDING except the
                [MISDEP] ones, which stand terminal as MISDEP.
        """
        self.plan     = plan
        self.state_db = {}
        for node in plan:
            self.state_db[node.key()] = (E_TaskState.MISDEP
                                          if node.misdep_f
                                          else E_TaskState.PENDING)
        #  WHO WAITS ON WHAT, COUNTED. The run plan holds every node of
        #  the tree; asking each of them at every start whether it may
        #  start was measured at 7.4 s of the scheduler's own time over
        #  2882 nodes (2026-12-07). '_wait_n' is how many of a node's
        #  ordering sources are not terminal plus how many of its
        #  supporters have not ended GOOD; '_free_list' the PENDING nodes
        #  waiting on nothing, as plan indices in plan order.
        self._index_db = {node.key(): index
                          for index, node in enumerate(plan)}
        self._key_list = [node.key() for node in plan]
        self._after_db = {}
        for target, source_tuple in plan.before_db.items():
            for source in source_tuple:
                self._after_db.setdefault(source, []).append(target)
        self._wait_n = {}
        for key in self._key_list:
            self._wait_n[key] = \
                sum(1 for source in plan.before_db.get(key, ())
                    if self.state_db[source] not in TERMINAL_SET) \
                + sum(1 for source in plan.supporter_db.get(key, ())
                      if self.state_db[source]
                         is not E_TaskState.ENDED_GOOD)
        self._free_list = [index for index, key in enumerate(self._key_list)
                           if self.state_db[key] is E_TaskState.PENDING
                           and self._wait_n[key] == 0]
        #  ONLY A NODE SOME EXCLUSION SET COVERS is asked about its set.
        self._exclusion_db = {}
        if plan.exclusion_tuple:
            for key in self._key_list:
                set_tuple = plan.exclusion_sets_of(key)
                if set_tuple: self._exclusion_db[key] = set_tuple

    # -- reading -------------------------------------------------------
    def state(self, name):
        """
        RETURN: E_TaskState, the state of that node / None, where the
                name names no node of the plan.
        """
        return self.state_db.get(name)

    def running(self):
        """
        RETURN: tuple of str, the names now RUNNING, in plan order.
        """
        return tuple(node.key() for node in self.plan
                     if self.state_db[node.key()] is E_TaskState.RUNNING)

    def done_f(self):
        """
        RETURN: bool, True where every node stands terminal -- nothing
                is running and nothing can still start.
        """
        return all(state in TERMINAL_SET
                   for state in self.state_db.values())

    def stuck_f(self):
        """
        RETURN: bool, True where nothing runs, nothing is ready, and
                nodes remain PENDING -- a state the construction laws
                of a plan make unreachable; asked so a scheduler need
                never spin.
        """
        return (not self.running()) and (not self.ready()) \
               and not self.done_f()

    def ready(self):
        """
        RETURN: tuple of str, every PENDING node that MAY start now, in
                plan order: its ordering sources stand terminal, its
                supporters ended GOOD, and no member of an exclusion set
                covering it is RUNNING.

        Which of them starts, and in which order, is the scheduler's
        own decision; this answer states admission, never choice.
        """
        key_list = self._key_list
        if not self._exclusion_db:
            return tuple(key_list[index] for index in self._free_list)
        return tuple(key_list[index] for index in self._free_list
                     if not self._excluded_f(key_list[index]))

    def failure_db(self):
        """
        RETURN: dict, name -> E_TaskState, every node whose state is a
                failure: ENDED_BAD, UNSUPPORTED or MISDEP. Empty where
                the run stood entirely.
        """
        return {name: state for name, state in self.state_db.items()
                if state in FAILURE_SET}

    # -- writing -------------------------------------------------------
    def joins_f(self, name, chunk):
        """
        RETURN: bool, True where the PENDING node may travel in the
                SEQUENTIAL chunk whose tasks so far are 'chunk', behind
                them: it is ready, or would be once they have ended --
                each of its ordering sources stands terminal or is one of
                them, its supporters ended GOOD, and no member of an
                exclusion set covering it is RUNNING save them.
                False, else.

        One after another in one chunk IS the order an ordering link
        asks for, and never 'at the same time' (S-8).
        """
        return self._ready_f(self.plan.node(name), frozenset(chunk))

    def started(self, name, chunk=()):
        """
        RETURN: None. Marks the node RUNNING; with 'chunk', as the next
                task of the sequential chunk holding those tasks
                ('joins_f').

        Raises AssertionError where the node is not PENDING, or is not
        ready -- a scheduler starting what may not start is a defect
        named here, not a riddle downstream.
        """
        node = self.plan.node(name)
        assert node is not None, "'%s' names no node of the plan" % name
        assert self.state_db[name] is E_TaskState.PENDING, \
               "'%s' is %s, not PENDING" \
               % (name, self.state_db[name].name)
        assert self._ready_f(node, frozenset(chunk)), \
               "'%s' is not ready to start" % name
        self.state_db[name] = E_TaskState.RUNNING
        index = self._index_db[name]
        if index in self._free_list: self._free_list.remove(index)

    def ended(self, name, good_f):
        """
        RETURN: tuple of str, the names driven terminal by this ending
                besides the node itself -- the nodes left UNSUPPORTED
                where a BUILD or DEPLOY node ended BAD (P-5),
                and those THEY supported in turn (a build broken leaves
                its deploy and the deploy's tests unsupported, o-47);
                empty else.

        Raises AssertionError where the node is not RUNNING.
        """
        assert self.state_db.get(name) is E_TaskState.RUNNING, \
               "'%s' is %s, not RUNNING" \
               % (name, self.state_db.get(name)
                        and self.state_db[name].name)
        self.state_db[name] = (E_TaskState.ENDED_GOOD if good_f
                               else E_TaskState.ENDED_BAD)
        self._settled(name)
        if good_f: return ()

        node = self.plan.node(name)
        if node.kind is E_TaskKind.TEST: return ()

        unsupported = []
        work_list   = [name]
        while work_list:
            source = work_list.pop(0)
            for target in self.plan.supports_db.get(source, ()):
                if self.state_db[target] is not E_TaskState.PENDING:
                    continue
                self.state_db[target] = E_TaskState.UNSUPPORTED
                self._settled(target)
                unsupported.append(target)
                work_list.append(target)
        return tuple(unsupported)

    def withdrawn(self, name):
        """
        RETURN: tuple, the keys driven terminal: the node itself,
                WITHDRAWN -- nobody can carry its work out; no verdict
                is said -- and every PENDING node it supports, and
                theirs in turn: what stands on work that never happened
                is withdrawn with it.

        Raises AssertionError where the node is neither PENDING nor
        RUNNING.
        """
        assert self.state_db.get(name) in (E_TaskState.PENDING,
                                           E_TaskState.RUNNING), \
               "'%s' is %s, neither PENDING nor RUNNING" \
               % (name, self.state_db.get(name)
                        and self.state_db[name].name)
        self.state_db[name] = E_TaskState.WITHDRAWN
        self._settled(name)
        withdrawn = [name]
        work_list = [name]
        while work_list:
            source = work_list.pop(0)
            for target in self.plan.supports_db.get(source, ()):
                if self.state_db[target] is not E_TaskState.PENDING:
                    continue
                self.state_db[target] = E_TaskState.WITHDRAWN
                self._settled(target)
                withdrawn.append(target)
                work_list.append(target)
        return tuple(withdrawn)

    # -- the rules -----------------------------------------------------
    def _settled(self, name):
        """
        RETURN: None. The node of 'name' has just reached a TERMINAL
                state: it leaves the free list where it stood there, and
                what waited on it waits on one thing less -- an ordering
                dependant whatever the state says (R-33), a supported
                node where the state is ENDED_GOOD. A PENDING node left
                waiting on nothing enters the free list, in plan order.
        """
        index = self._index_db[name]
        if index in self._free_list: self._free_list.remove(index)
        target_list = list(self._after_db.get(name, ()))
        if self.state_db[name] is E_TaskState.ENDED_GOOD:
            target_list.extend(self.plan.supports_db.get(name, ()))
        for target in target_list:
            self._wait_n[target] -= 1
            if self._wait_n[target] != 0:                          continue
            if self.state_db[target] is not E_TaskState.PENDING:   continue
            insort(self._free_list, self._index_db[target])

    def _excluded_f(self, name):
        """
        RETURN: bool, True where a member of an exclusion set covering
                the node is RUNNING: the node may not start beside it.
        """
        for exclusion in self._exclusion_db.get(name, ()):
            for other in self.plan:
                if other.key() == name:              continue
                if not exclusion.covers(other):       continue
                if self.state_db[other.key()] is E_TaskState.RUNNING:
                    return True
        return False

    def _ready_f(self, node, chunk=frozenset()):
        """
        RETURN: bool, True where the PENDING node may start now -- or,
                with 'chunk', behind the tasks of that sequential chunk
                ('joins_f').
        """
        name = node.key()
        if self.state_db[name] is not E_TaskState.PENDING: return False

        for source in self.plan.before_db.get(name, ()):
            if source in chunk:                            continue
            if self.state_db[source] not in TERMINAL_SET: return False

        for supporter in self.plan.supporter_db.get(name, ()):
            if self.state_db[supporter] is not E_TaskState.ENDED_GOOD:
                return False

        for exclusion in self.plan.exclusion_sets_of(name):
            for other in self.plan:
                if other.key() == name:              continue
                if other.key() in chunk:              continue
                if not exclusion.covers(other):       continue
                if self.state_db[other.key()] is E_TaskState.RUNNING:
                    return False
        return True
