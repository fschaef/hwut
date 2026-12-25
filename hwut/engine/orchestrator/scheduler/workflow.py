"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE WORKFLOW SCHEDULER (spec/49 section 5; U-46, U-47, U-53) --
         the unit that EXECUTES the one plan of a run. It manages
         computing capacity over a forest of tasks. It knows NO
         directory and NO platform: a task's directory is a field it
         hands on, never one it reads.

    the loop        while a job is free and a task is admissible: start
                    the admissible task of LOWEST RANK; await the first
                    ending; record it; repeat until every task stands
                    terminal. No strategy is asked: the rank and the
                    links are the plan's (U-68).
    admission       CPlanState: ordering sources terminal, supporters
                    ended GOOD, no member of a covering exclusion set
                    running.
    supports law    a BUILD or DEPLOY task ending BAD leaves what it
                    supports UNSUPPORTED, and theirs in turn (P-5,
                    o-47).
    [MISDEP]        never started, terminal before the run (P-6).
    the frame       a FRAME task is a task: 'on_entry' and 'on_exit'
                    hang on ordering links and go through the
                    dispatcher's 'run_script'. NO VERDICT (2026-10-17):
                    its ending is said, nothing waits on its success.
    chunks          a chunk is ONE task -- or, for the choices of one
                    LIVING application (a task's 'chunk_key', U-54),
                    every choice admissible when the first of them
                    starts: ONE SEQUENTIAL chunk, rank order, ONE job.
                    A choice that is not admissible then (it waits on
                    another, or an exclusion set covers it and a
                    running one) travels in a later chunk -- LATER:
                    one living application is one process, so while a
                    chunk of it runs no other chunk of it starts. A
                    result does not depend on the chunk it travelled
                    in (U-53).
    who does it     'dispatcher_of(task)' answers the I_Dispatcher that
                    carries a chunk out, asked of the chunk's first task
                    when it is about to start: A DISPATCHER PER CHUNK
                    (spec/49 W-3). The chunk goes to 'run(chunk)' and
                    each task comes back as a CRecord, recorded as it
                    arrives. 'None' is nobody: the task is WITHDRAWN --
                    terminal, no verdict, no job taken -- and what it
                    supports with it. A dispatcher that RAISES, or ends
                    without a record for a task, withdraws what it had
                    not answered the same way; the one who made it says
                    why.
    settle          an optional coroutine awaited after every batch of
                    endings, BEFORE the next start: whoever owns
                    something the ended tasks held (a directory's lock,
                    its book) lets go of it there.

THE BUDGET (budget.py) bounds how many tasks stand at once; 'None' is no
bound. A FRAME task takes a job like any other.
THE JOBS OF THE TOOLS ('jobs.py'): a tool that bounds its use, a board's one
-- a task that needs it holds one of them besides its job of the budget, and
waits where none is free.
______________________________________________________________________________
"""
import asyncio

from .budget      import CBudget, budget_of
from .jobs        import CToolJobs
from .scheduler   import CRunReport, I_Dispatcher
from .state       import CPlanState, E_TaskState


class CGoing:
    """What a run holds while it goes on."""

    def __init__(self, rank_of, dispatched):
        self.rank_of    = rank_of            # key -> its rank
        self.dispatched = dispatched         # keys, in start order
        self.held_db    = {}                 # asyncio.Task -> the key whose
                                             # tool jobs it holds
        self.busy_set   = set()              # chunk keys with a chunk running
        self.progress   = asyncio.Event()    # a record arrived in a chunk


class CWorkflowScheduler:
    """Executes ONE plan. One scheduler serves one run; 'run()' is a
    coroutine and may be driven by 'asyncio.run'."""

    def __init__(self, dispatcher_of, budget=None, notify=None,
                 settle=None, broke=None, tool_jobs=None):
        """
        RETURN: CWorkflowScheduler, ready to run a plan.

        'dispatcher_of'  task (CTask) -> I_Dispatcher carrying it
                         out, or None where nobody can. Asked once per
                         task, when the task is about to start.
        'budget'         how many tasks may stand at once: a number, a
                         CBudget shared with whoever else holds it, or
                         'None' for no bound.
        'notify'         an observer, 'notify(kind, **fields)'; 'None'
                         is nobody listening. The kinds:
                             'started'    node -- when the task's
                                          own work begins: for a later
                                          task of a chunk, when the
                                          task before it has answered
                             'ended'      node, state, cause, record
                                          -- 'cause' the key of the
                                          BUILD or DEPLOY task
                                          whose breaking left this one
                                          UNSUPPORTED, 'None' else;
                                          'record' the CRecord the
                                          dispatcher answered, 'None'
                                          for a task that never ran
                             'withdrawn'  node
                         Every value is the plan's own object.
        'settle'         a coroutine function without arguments, awaited
                         after every batch of endings and withdrawals,
                         before the next start; 'None' is nothing to
                         settle.
        'broke'          'broke(node, error)', told where the
                         dispatcher of 'node' RAISED; the task is
                         withdrawn. 'None': the exception goes up.
        'tool_jobs'      the CToolJobs of the run ('jobs.py'): a task that
                         needs a bounded tool -- a board -- holds a job of
                         it AND one of 'budget'. 'None': no tool is bounded.

        Raises AssertionError where 'budget' is a number below one.
        """
        assert isinstance(budget, CBudget) or budget is None \
               or budget >= 1, \
               "budget is %r; a bound below one schedules nothing" % budget
        self.dispatcher_of = dispatcher_of
        self.budget        = budget_of(budget)
        self.notify        = notify or (lambda kind, **fields: None)
        self.settle        = settle
        self.broke         = broke
        self.tool_jobs     = tool_jobs or CToolJobs({}, {}, {})
        #  'abort': which PENDING tasks still run (None: no abort).
        self._abort_keep   = None
        self._task_set     = set()

    async def run(self, plan):
        """
        RETURN: CRunReport, the state of every task of 'plan' after the
                run and what was started, in start order. 'entry_f' and
                'exit_f' are 'None': the frame's tasks stand in
                'state_db' like every other.

        Nothing raises out of a task's work: a failure is a state, a
        raising dispatcher a withdrawal.
        """
        state      = CPlanState(plan)
        self._live = (plan, state)      # for 'withdraw_supported'
        dispatched = []
        going      = CGoing(_rank_db(plan).__getitem__, dispatched)
        task_set   = self._task_set     # asyncio.Task, one per chunk
        while not state.done_f():
            settle_f = self._abort_keep is not None \
                       and self._withdrawn_by_abort(plan, state)
            settle_f = self._started_all(plan, state, going) or settle_f
            if settle_f and self.settle is not None: await self.settle()

            if not task_set and not state.ready():
                #  Nothing runs and nothing may start, budget or no
                #  budget: every task stands terminal -- or the plan
                #  violates its own construction laws.
                assert not state.stuck_f(), \
                       "the plan is stuck: %s remain(s) pending" \
                       % ", ".join(sorted(
                             str(key) for key, node_state
                             in state.state_db.items()
                             if node_state is E_TaskState.PENDING))
                break

            if not task_set and self.budget.free_f():
                #  READY TASKS, NOTHING RUNS: one is ready since the settling,
                #  or the tools hold each other.
                if not any(self.tool_jobs.free_f(key, state)
                           for key in state.ready()):
                    self.tool_jobs.let_go()
                continue

            #  The wait ends on a chunk's end, on a record arriving
            #  inside a chunk (what waited on that task may start), or
            #  on a job another holder gave back to the shared budget.
            changed = self.budget.changed()
            arrived = asyncio.ensure_future(going.progress.wait())
            done_set, _ = await asyncio.wait(
                              list(task_set) + [changed, arrived],
                              return_when=asyncio.FIRST_COMPLETED)
            changed.cancel()
            arrived.cancel()
            going.progress.clear()
            for task in done_set & task_set:
                task_set.discard(task)
                self.budget.give()
                self.tool_jobs.give(going.held_db.pop(task))
                task.result()           # a raise without 'broke' goes up
            if self.settle is not None: await self.settle()

        return CRunReport(entry_f    = None,
                          exit_f     = None,
                          state_db   = dict(state.state_db),
                          dispatched = tuple(dispatched))

    def _withdrawn_by_abort(self, plan, state):
        """RETURN: bool, True where a task was withdrawn: the run ends here
        ('abort'), and what has not started goes, but what the keeper holds
        back."""
        result = False
        for key in list(state.state_db):
            #  (asked NOW: one may have gone with an earlier one)
            if state.state_db[key] is not E_TaskState.PENDING: continue
            if self._abort_keep(plan.node(key)):               continue
            self._withdraw(plan, state, key)
            result = True
        return result

    def _started_all(self, plan, state, going):
        """RETURN: bool, True where a task was withdrawn, nobody being there
        to do it; whatever may start now has started, 'going' the CGoing of
        the run."""
        result = False
        #  READINESS IS ASKED ANEW BEFORE EVERY START: starting one member of
        #  an exclusion set withdraws admission from the others.
        while self.budget.free_f():
            ready_tuple = tuple(
                key for key in state.ready()
                if plan.node(key).chunk_key() not in going.busy_set
                and self.tool_jobs.free_f(key, state))
            if not ready_tuple: break
            key        = min(ready_tuple, key=going.rank_of)
            node       = plan.node(key)
            dispatcher = self.dispatcher_of(node)
            if dispatcher is None:
                self._withdraw(plan, state, key)
                result = True
                continue
            assert isinstance(dispatcher, I_Dispatcher), \
                   "'dispatcher_of' answered a %s for '%s'" \
                   % (type(dispatcher).__name__, node.name())
            self.budget.take_f()
            self.tool_jobs.take(key)
            state.started(key)
            chunk = [key] + self._chunk_rest(plan, state, node, going.rank_of)
            going.dispatched.append(key)
            self.notify("started", node=node)
            if node.chunk_key() is not None:
                going.busy_set.add(node.chunk_key())
            task = asyncio.ensure_future(
                       self._work(dispatcher, plan, state, chunk,
                                  going.dispatched, going.progress,
                                  going.busy_set))
            self._task_set.add(task)
            going.held_db[task] = key
        return result

    def _chunk_rest(self, plan, state, node, rank_of):
        """
        RETURN: list of task keys, the FURTHER tasks of the chunk that
                begins with the just-started 'node', in rank order, each
                marked started: the choices of the same living
                application ('chunk_key') that are admissible now, or
                will be once the chunk's earlier tasks have ended
                ('CPlanState.joins_f') -- asked anew after each.
                [], for a node that is a chunk of its own.
        """
        chunk_key = node.chunk_key()
        if chunk_key is None: return []
        #  ONE AFTER ANOTHER IS WHAT AN ORDERING LINK ASKS FOR: a choice
        #  waiting on an earlier task of this very chunk joins it.
        #  MEASURED (2026-12-07): under 'linear', whose links chain the
        #  tasks, every choice travelled alone and the application was
        #  launched once per choice.
        chunk  = [node.key()]
        member = [other.key() for other in plan
                  if other.chunk_key() == chunk_key]
        while True:
            more = [key for key in member if state.joins_f(key, chunk)]
            if not more: return chunk[1:]
            key = min(more, key=rank_of)
            state.started(key, chunk)
            chunk.append(key)

    def withdraw_supported(self, key, keep):
        """
        RETURN: tuple, the keys WITHDRAWN: every PENDING task the task
                'key' supports for which 'keep(node)' is False, and what
                those support in turn -- one 'withdrawn' notification
                each. Empty where no plan runs.

        For an observer that learns, while the plan runs, that the work
        'key' stood for is gone (a platform no longer functional, spec/50
        section 6): what still waits on it will not be done. A task
        already RUNNING ends as it ends.
        """
        live = getattr(self, "_live", None)
        if live is None: return ()
        plan, state = live
        withdrawn = []
        for target in plan.supports_db.get(key, ()):
            if state.state_db[target] is not E_TaskState.PENDING: continue
            if keep(plan.node(target)):                          continue
            for name in state.withdrawn(target):
                withdrawn.append(name)
                self.notify("withdrawn", node=plan.node(name))
        return tuple(withdrawn)

    def abort(self, keep):
        """
        RETURN: int, the number of OTHER chunks at work that were told
                to stop.

        THE RUN ENDS: every other chunk at work is cancelled -- its
        dispatcher ends its processes as it does where the run is
        interrupted -- and its open tasks are withdrawn; the chunk that
        calls (from its own 'notify') takes no further task; every
        PENDING task for which 'keep(node)' is False is withdrawn before
        the next start. What 'keep' holds back (a platform's SHUTDOWN)
        still runs. One 'withdrawn' notification each.
        """
        self._abort_keep = keep
        own       = asyncio.current_task()
        running_n = 0
        for task in self._task_set:
            if task.done() or task is own: continue
            task.cancel()
            running_n += 1
        return running_n

    def _withdraw(self, plan, state, key):
        """
        RETURN: None. The task of 'key' is WITHDRAWN, and what it
                supports with it; one 'withdrawn' notification each.
        """
        for withdrawn in state.withdrawn(key):
            self.notify("withdrawn", node=plan.node(withdrawn))

    async def _work(self, dispatcher, plan, state, chunk, dispatched,
                    progress, busy_set):
        """
        RETURN: None. The chunk went to its dispatcher; each task's
                CRecord was recorded AS IT ARRIVED -- the state, the
                'ended' notification, the tasks its failure leaves
                UNSUPPORTED -- and the chunk's next task announced as
                started. A task the dispatcher left unanswered, by
                raising or by ending early, is WITHDRAWN and 'broke'
                told.

        Raises what the dispatcher raised, or AssertionError for a
        missing record, where no 'broke' is given.
        """
        pending   = list(chunk)
        name_db   = {plan.node(key).name(): key for key in chunk}
        begun     = {chunk[0]}
        chunk_key = plan.node(chunk[0]).chunk_key()

        def announce():
            if not pending or pending[0] in begun: return
            begun.add(pending[0])
            dispatched.append(pending[0])
            self.notify("started", node=plan.node(pending[0]))

        error    = None
        iterator = dispatcher.run(tuple(plan.node(key) for key in chunk))
        try:
            async for record in iterator:
                key = name_db.get(record.name)
                assert key in pending, \
                       "the dispatcher answered a record for '%s', which " \
                       "is no open task of its chunk" % record.name
                pending.remove(key)
                unsupported = state.ended(key, bool(record.good_f))
                self.notify("ended", node=plan.node(key),
                            state=state.state(key), cause=None,
                            record=record)
                for target in unsupported:
                    self.notify("ended", node=plan.node(target),
                                state=state.state(target), cause=key,
                                record=None)
                if self._abort_keep is not None:
                    #  THE RUN ENDED WITH THIS RECORD OR BESIDE IT
                    #  ('abort'): the chunk takes no further task.
                    close = getattr(iterator, "aclose", None)
                    if close is not None: await close()
                    for key in list(pending):
                        if state.state(key) is E_TaskState.RUNNING:
                            self._withdraw(plan, state, key)
                    busy_set.discard(chunk_key)
                    progress.set()
                    return
                announce()
                progress.set()
            assert not pending, \
                   "the dispatcher of '%s' answered no record" \
                   % plan.node(pending[0]).name()
        except asyncio.CancelledError:
            #  'abort' stopped this chunk; anybody else's cancel goes up.
            if self._abort_keep is None: raise
            busy_set.discard(chunk_key)
            for key in list(pending):
                if state.state(key) is E_TaskState.RUNNING:
                    self._withdraw(plan, state, key)
            progress.set()
            return
        except Exception as raised:                     # noqa: BLE001
            error = raised
        busy_set.discard(chunk_key)
        if error is not None:
            if self.broke is not None and pending:
                self.broke(plan.node(pending[0]), error)
            for key in list(pending):
                if state.state(key) is E_TaskState.RUNNING:
                    self._withdraw(plan, state, key)
            if self.broke is None or not pending: raise error
        progress.set()


def _rank_db(plan):
    """
    RETURN: dict, task key -> the number the scheduler orders by: the
            task's rank, or its plan index where the plan ranks no task
            (a directory's own plan: plan order).
    """
    return {node.key(): (index if node.rank is None else node.rank)
            for index, node in enumerate(plan)}
