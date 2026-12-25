==============================================================================
orchestrator/scheduler -- EXECUTING A TEST PLAN
==============================================================================

This component EXECUTES a test plan (orchestrator/plan): it obeys the plan's
constraints and hands every piece of work to a dispatcher. No process is
started here; running is test_run's, reached through the dispatcher.

    CTestPlan               CRunReport
        |                        ^
        v                        |
    +----------------------------------+       +--------------+
    | SCHEDULER  (workflow.py)         |------>| I_Dispatcher |---> test_run
    |   asks CPlanState who MAY start, |       +--------------+
    |   lowest rank, the FIRST ending  |
    +----------------------------------+


1  THE STATE MACHINE  (state.py)
______________________________________________________________________________

'CPlanState(plan)' holds one state per node and the readiness rules over
them. It runs nothing and knows no clock.

    PENDING RUNNING ENDED_GOOD ENDED_BAD UNSUPPORTED MISDEP WITHDRAWN

A node is named by its key ('CTask.key()'). 'withdrawn(key)' drives a
node terminal that nobody can carry out, and what it supports with it; it
is no failure. [MISDEP] nodes stand terminal at construction. 'ready()' answers every
PENDING node whose ordering sources stand terminal, whose supporters ended
GOOD, and no member of whose exclusion sets is RUNNING -- admission, never
choice. 'started(name)' refuses a node that is not ready. 'ended(name,
good_f)' answers the nodes it left UNSUPPORTED: a BUILD or DEPLOY
node ending BAD fails what it supports, and what that supports in
turn -- a build broken leaves its deploy and the deploy's tests (o-47). A TERMINAL state satisfies an
ordering link, whatever it says. 'failure_db()' names every node whose
state is ENDED_BAD, UNSUPPORTED or MISDEP.


2  THE WORKFLOW SCHEDULER  (workflow.py)
______________________________________________________________________________

'CWorkflowScheduler(dispatcher_of, budget, notify, settle, broke)
.run(plan)' is a coroutine answering a 'CRunReport'. It executes the ONE
plan of a run (orchestrator/plan, section 10) and knows no directory and
no platform.

    dispatch  readiness is asked anew before EVERY start; the admissible
              node of LOWEST RANK starts (plan order where the plan
              ranks no node); the loop awaits the FIRST ending, not a
              wave. No strategy is asked: rank and links are the plan's.
    who       'dispatcher_of(node)' answers the I_Dispatcher of the
              CHUNK that is this node, asked when it is about to start;
              the node goes to 'run(chunk)' and comes back as a CRecord.
              'None' WITHDRAWS the node -- no start, no job, no verdict
              -- and what it supports with it. A dispatcher that RAISES,
              or answers no record, withdraws its node likewise and
              'broke(node, error)' is told; without 'broke' the
              exception goes up.
    frame     a FRAME node is a task like any other; its ending is
              said, nothing waits on its success.
    budget    how many nodes stand at once: a number, a CBudget
              (budget.py) shared with whoever holds it, 'None' for no
              bound; a bound below one is refused. A FRAME node takes a
              job like any other.
    tool jobs ('jobs.py') a tool with 'jobs: <n>' is used by n tasks at a
              time, tests and handlers; a task takes the jobs of all its
              tools at once or none. A deploy has its tools ALONE to the
              last test it serves, and starts once all else has ended that
              these wait for.
    notify    'started' (node), 'ended' (node, state, cause, record),
              'withdrawn' (node).
    settle    a coroutine awaited after every batch of endings and
              withdrawals, before the next start.
    chunks    a task whose 'chunk_key()' is not None (a choice of a
              LIVING application) travels with every other task of
              that key admissible at that moment: ONE SEQUENTIAL chunk
              in rank order, ONE job, one dispatcher -- admissible
              now, or once the chunk's earlier tasks have ended
              ('CPlanState.joins_f': an ordering link or an exclusion
              set between two tasks of one chunk is kept by their
              sequence). A task of the key waiting on anything else
              travels in a later chunk
              -- later: no second chunk of a key starts while one
              runs. Each member is recorded, announced and counted as
              it ends; every other task is a chunk of one (S-8)

'CBudget(limit)' (budget.py) is the count of work standing at once:
'take_f() -> bool' now or nothing, 'await take()' when free, 'give()',
'await changed()' resolves on the next give, '.peak' the most ever held.
A bound below one is refused.

'I_Dispatcher' (scheduler.py) is the seam to the world: 'run(chunk)', an
async iterator answering one 'CRecord' per task of the chunk, and
'abort(key)'. A failure is a value -- a record whose 'good_f' is False --
never an exception. A dispatcher takes no lock, writes no book, decides no order.

'CRecord': name, good_f, report, detail, out_db (the candidates written),
test, choice, booking (what the book is owed, for whoever keeps it),
label, exit (how a frame script ended).

'CDoorDispatcher' is the base for a dispatcher written as one coroutine
per kind of work -- 'run_script(role, command)', 'run_build(node)',
'run_deploy(node)', 'open_session(node)', 'run_test(node)', each
answering a bool; its 'run(chunk)' is made from them, and each record
from the door's answer and the implementer's 'record_of', 'report_of',
'detail_of', 'label_of', 'frame_exit_db' where it has them. A chunk of a
LIVING application is opened by 'open_session(first)', served task by
task by 'run_test', and let go of by 'close_session(first)' -- inside
'run(chunk)', whatever happens; where it does not open, every task of
the chunk answers a failed record (the implementer's
'session_refused(first, node)' gives it its report). 'run_deploy'
alone has a body (it answers False: a dispatcher that knows no deploy
cannot stand one).

'CRunReport' (scheduler.py) carries the state of every node, the FRAME
nodes among them, and what was dispatched in start order, by key.
'failure_db()' names the nodes that failed.
