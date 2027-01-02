==============================================================================
orchestrator/run -- THE OUTER FACE AND THE REPORT STREAM
==============================================================================

This component is the orchestrator's OUTER FACE: one call takes a root and
a wish, and what comes back is a QUEUE of report events. Determination and
execution stand behind it; consumers -- a TUI, a web server, a customer
application -- read the queue and are unknown to everything behind it.

    orchestrate(root, wish)                 -> CTreePlan     (plan/tree.py)
    orchestrator(root, wish, dispatcher_factory,
                 worker_max_n=None, clock=None,
                 strategy=None)                 -> asyncio.Queue

'orchestrator' explores the tree, determines the plans, and sets a
CTreeScheduler running as an asyncio task. Determination happens before the
first event: a refused wish raises at the call. The queue carries the
events of 'vocabulary.py'; one 'None' after 'tree-done' closes it.

WHOSE FAILURE IT IS (intend/80; the table: 'protocol/failure_class.py',
which the display reads too -- the two sets below are made from it, spec/63
D-69):

    the configuration's   'CONFIGURATION_SET'. A 'hwut.conf' or
                          'HWUT_ROOT/setup.conf' that the walk read and that
                          does not read: 'orchestrate()' raises, every
                          fault with its file, before anything runs
                          ('conf_unread_tuple'). A test whose own header
                          does not read: no case -- the event 'refused' by
                          name, what the book holds of it said vanished,
                          the run goes on; the face ends 2.
    the host's            'PROVISION_SET': an interpreter, a tool, room on
                          the disk before a case and under it. Skipped,
                          never booked, one NOTE per place and cause.
    the test's            every other report: FAIL, booked.


1  THE VOCABULARY  (vocabulary.py)
______________________________________________________________________________

One flat JSON-able dict per event; every event carries 'format' (integer),
'kind' (plain string) and 'when' (ISO-8601 UTC). The kinds:

    tree-begun  dir-begun  frame  run-begun  run-ended
    fault  report  dir-done  dir-left  tree-done

'run-ended' carries 'verdict' -- WHY it ended so: ok, test-failed,
build-failed, launch-failed, unsupported, misdep, open-ended -- and
'cause', the node whose breaking failed this one, where one did. A
'run-ended' may arrive without a 'run-begun': a node that never dispatched
ends without starting.

THE PROMISE: fields are only ever added; kinds are never removed; a
consumer ignores unknown kinds and fields and reads an unknown verdict as
not-ok. 'format_text()' prints the whole description. 'event(kind, when,
**fields)' builds one event and ASSERTS it against the table: a wrong
event is the emitter's defect, named at emission.


2  THE TREE SCHEDULER  (orchestrate.py)
______________________________________________________________________________

'CTreeScheduler(dispatcher_factory, worker_max_n, clock, strategy).run(
tree_plan, queue)' emits 'tree-begun' with the directory list in walk
order and the walk's own faults, joins the directories' plans into ONE run
plan under the STRATEGY (section 2a; plan/run_plan.py), and runs it through
one CWorkflowScheduler (scheduler/workflow.py) under ONE host-global budget
of 'worker_max_n' jobs ('None' is no bound); frame scripts, builds, session
launches and tests each take one job. 'tree-done' follows; one 'None'
closes the queue.

ONE RUN IS A CTreeRun: what the run knows while it goes -- the work of its
directories, its platforms and those that broke, what could not be provided
for, the task that ended it at its first failure -- and what it says at its
end. The scheduler makes one per 'run' and keeps no state of a run itself.
The workflow scheduler calls its 'dispatcher_of', 'notify', 'broke' and
'settle'; a directory's work calls back 'skipped_f' and 'provision_note'.

    CTreeRun(owner, tree_plan, queue)
        .run()                announced, planned, run, 'tree-done', None
        .notify(kind, node, ...)   a platform's step: 'step_notify'; else
                              the directory's work hears it
        .probed(node, fields) THE ERROR CHECKER (spec/63 D-61; intend/80
                              F-4): a case that ended red -- a test, or its
                              build -- asks its way from the top:
                              the holder, and the tools it took from it. A
                              tool that lacks makes the case the platform's:
                              'tool-not-provided', skipped, not booked. A
                              holder that is gone is NOT FUNCTIONAL: what
                              waits for it is withdrawn. Nothing is asked of
                              a launched tool before that.

A DIRECTORY IS A UNIT OF TEST DESIGN. Each is a CDirectoryWork -- what is
the directory's: its report, its dispatcher, its lock, 'dir-begun' and
'dir-done':

    CDirectoryWork(root, entry, dispatcher_factory, node_tuple)
        .directory            root-relative
        .begin(emit)          when the first of its tasks is about to start
        .notify(kind, node, ...)   per task, as the scheduler says it
        .end() -> CDirDone    when its last task stands terminal

'begin' emits the entry's faults and reports, 'dir-begun', one 'run-ended'
per case that is terminal before anything runs, and constructs the
directory's dispatcher -- 'dispatcher_factory' takes the absolute directory
path and the entry and answers its I_Dispatcher; bookkeeper, store and the
directory lock live in that dispatcher. 'notify' translates 'started' and
'ended' into 'run-begun' and 'run-ended'; a FRAME task says 'frame'. 'end'
closes the dispatcher and emits its notices and 'dir-done'.

A directory with nothing to run begins and ends before the first task
starts, in the tree's order. A door that does not open (a held lock) and a
dispatcher that RAISES become a 'fault' and a 'dir-done good=false'; the
directory's remaining tasks are withdrawn, counted nowhere; the others run
on.

Across directories, the ORDER of events is not promised: 'dir-begun' of
one directory may follow 'run-begun' of another. 'clock' answers the
'when' string and is a parameter so that a test may state it. Event
'directory' fields are RELATIVE to the root; no event carries a
machine-chosen path.


2a THE STRATEGY  (strategy.py)
______________________________________________________________________________

A strategy acts on the run plan before the scheduler starts: it fixes every
task's rank and, under 'linear', injects ordering links. E_RunStrategy:

    BIG_CHUNK_FIRST  'big-chunk-first', 'b'   the face's default: the
                     longest expected duration first, across every
                     directory; an application's choices together; the
                     unmeasured last
    LINEAR           'linear', 'l'            one task at a time,
                     directories in name order, name order inside; no
                     trace read. '--deterministic' is this.

'words_of(spec)' reads the value of '--strategy=' and answers the
strategy, or a refusal: an empty word, two different strategies, an
unknown word, a RETIRED word ('successor', 'parallel', 'bundled',
'longest-first', 'shortest-first', 'name-sorted', 'plan-order' and their
shorthands). 'orchestrator(strategy=None)' is LINEAR. 'sort_key_of' and
CRITERIA_DB are the criteria a rank is sorted by.


3  THE SUMMARY  (summary.py)
______________________________________________________________________________

'fold(events) -> CRunSummary' -- a pure function over the stream; the
stream is the one carrier of the run's truth, and whoever wants the whole
at the end folds it. 'drain(queue)' reads to the closing 'None' and folds.
CRunSummary holds the verdicts per (directory, node), the causes, the
frames, faults, reports, per-directory goodness, and 'tree-done's own
'good_f'/'fail_n'.


4  THE RECEIVER  (receiver.py)
______________________________________________________________________________

'CRunReportReceiver' -- derive, override what you care about, hand
'receive' the queue. Every 'on_<kind>' is a concrete no-op with NAMED
parameters (the vocabulary's fields; optionals default to 'None'; newer
fields are dropped before the call). The catch-alls take '**fields':

    on_any(kind, **fields)      every event, raw, before its handler
    on_unknown(kind, **fields)  a kind the vocabulary does not carry
    on_misfit(kind, **fields)   a known kind whose structure does not
                                fit -- required field missing or badly
                                typed, or no dict at all


5  THE REAL DISPATCHER  (dispatcher.py, adapter.py)
______________________________________________________________________________

'TestRunDispatcher(directory, entry, record=None, bookkeeper=None)' is
the WORKSHOP of one directory: what outlives a chunk -- the
configurations, one Store, a standing session, room held on the disk --
and the doors onto operations: 'run_test_held' per choice, 'build_action'
per BUILD node, a MultiExecute per session with the choice's own
ChoiceExecute plugged as the provision. 'record' is the store knob (n-1).
The operation's own word for a failure travels on the task's CRecord;
the tree scheduler puts it on the wire as 'run-ended.report' (O-6).

A DISPATCHER PER CHUNK: 'for_chunk(chunk)' answers the dispatcher the
scheduler is handed -- the ready-made 'RunScriptDispatcher' for a FRAME
task ('on_entry', 'on_exit': each '$( )' of the handler, supervised, in
the directory, no shell), a
'CChunkDispatcher' over the workshop else -- made when the chunk is about
to start and gone after it.

THE BOOK AND THE LOCK ARE THE ORCHESTRATOR'S. Handed a 'bookkeeper', the
dispatcher takes no lock and writes no book: it reads nominals and
writes candidates through it, and 'record_of(node)' answers a CRecord
(scheduler/scheduler.py) per test run -- verdict, report, detail, the
candidates written, and 'booking(bookkeeper)', which writes the book's
row and answers the register's NOTE where it has one. CDirectoryWork
makes the bookkeeper, holds its lock from 'begin' to 'end', and books
each record as its 'ended' arrives. Made WITHOUT a bookkeeper, the
dispatcher makes its own, takes the lock at construction (DirectoryBusy
refused at the door) and books each run itself.

'test_run_dispatcher_factory(record=)' yields the factory
'orchestrator()' consumes: callable(directory, entry, bookkeeper=None)
-> dispatcher, with 'bookkeeper_of(directory, entry)' answering the
directory's Bookkeeper. A factory without 'bookkeeper_of' (a test's
double, the coverage run) is called with (directory, entry) and keeps
what it keeps.

'adapter.py' maps exploration's resolved CTestApp onto operations'
TestConfiguration: language -> interpreter argv, stated build ->
BuildConfig under the '<framework> <file>' action name, caps folded
onto procsitter's defaults, a stated pype -> the stdout canonicaliser.
Unmapped statements are refused by name, never guessed into defaults.

'TEST/test-endtoend.py' drives the whole over REAL processes -- bash
under procsitter, a real make, a real pype filter, two live sessions
over the stdin/stdout protocol -- and blesses the stream byte for
byte; the pype leg's green verdict is the proof the filter ran.


6  THE TRANSLATION  (adapter.py)
______________________________________________________________________________

'test_configuration_of(app, directory)' answers operations'
TestConfiguration; 'naming_of(app)' answers the bookkeeper's
NamingConfig. The mapping, stated parameter -> owner:

    build, language     source kind, interpreter, BuildConfig
    execute             the call itself; the source kind decides
                        nothing where it stands
    caps                procsitter's configuration, folded onto its
                        own defaults
    pype                the stdout canonicaliser of the choice
    numeric, eq_pattern, nothing, analogy, constraints, comment,
    slash_eqv, whitespace_eqv
                        compare's Configuration, per choice; None
                        where nothing is stated
    same                the bookkeeper's naming law (nominal only)
    interactive         the session capability

An unknown language and a marker pair that is not a pair are refused
by name. 'TEST/test-adapter.py' sweeps every declared parameter and
names any that reaches nothing.

==============================================================================
THE PART OF ANOTHER HOST -- 'host_part.py'
==============================================================================

A case that another host provides for ('hwut.run <hosts file>') is no task of
this host's run plan: the cases of one host are one PART, and EVERY HOST HAS
ITS PLAN, made here ('CTreePlan.host_plan_of', 'plan_made_of'; intend/82
H-2). 'CHostPart' is the PROXY of a host: it walks the host through its steps
('platforms/host.py'), beside the plan of this host, and HANDS IT ITS PLAN,
as data, with what governs the run ('order_of'). The host there selects
nothing: it builds its tree entries for the cases of the plan, places them on
its own tools, and operates the handed nodes in the handed order
('orchestrate.handed_of') -- as this host's run does with its own. Its events
come into this queue, its records are booked here once the part has ended.

A HOST THAT DOES NOT TAKE ITS PLAN -- its tree does not hold it as handed, or
it is no plan -- ran nothing: that is the host's failure (NOT FUNCTIONAL, its
cases skipped and not booked, exit 4), as a host that fell silent.

A HOST THAT ANSWERS BY A REPORT ('hwut.run <hosts file> --reports=<dir>';
spec/63 D-55) is a part as well, walked through the same steps
('platforms/reported_host.py') -- asked of its report, nothing started. Its
cases are its SHARE of the cut ('plan/share.py'), whose plan 'hwut.plan
--json' wrote for it. WITHOUT A HOSTS FILE ('hwut.run --plan=<file>
--reports=<dir>', spec/88 3.3) the plan file says the hosts, and the cases of
the run ('CHosts.case_set'): no other case is in.

A CASE THAT RUNS NOWHERE NEEDS NO HOST: one that no GOOD file lets run is said
by the run that cuts, as in a run of one machine, and is in no share
('case_place.CCasePlaces.gate').

WHOSE CASES ARE WANTED -- '--host', '--exclude-host' -- IS ASKED OF THE CUT
('orchestrate'). '--exclude-host': it is made without the host, and another
that provides the same has its cases; where the cut is read, its share is out.
'--host': it is made as ever, and the shares of the others are emptied after
it. What is out is not asked for, no result, not counted; and no other host
takes over what a named one leaves.

WHAT SEVERAL HOSTS SAY OF ONE CASE -- 'report_fold.py' (R-3, D-57, D-60).
The reports are read before the run starts ('report_fold_of'), so that the
fold is in hand for the one that books: the bookkeeper's side of the run
('run_book.CRunBook', intend/82 H-4). A case that a report speaks of is
booked ONCE: false beats true, the booked record is the loudest reason,
'env' names every pair '<toolbox>,<host>' joined by '+'. It is booked WHEN
THE ONE WHOSE EVENTS THE STREAM SHOWS HAS SPOKEN -- this run's own record of
a case that it runs itself, here or over a wire; of a case that only reports
speak of, the record of the report that is booked --, and what is still
owed when the run closes, then ('closed'). THE BOOK OF A DIRECTORY of which only
reports speak is written once, when its last case is in ('written'; spec/88
3.15; TEST: 'test-run-book-written.py'). The run shows one host's events
of a case. WHAT IS BOOKED IS SHOWN: where the run ran a case green itself
and a report has it red, the book says red, and the bookkeeper's side says
the case again right there, as it is booked, with a NOTE; RESULTS counts
the last word on a case (TEST: 'test-report_fold.py',
'test-run-book-fold.py', 'services/TEST/test-reports.py').

A RECORD IS DATA -- 'host_record.py'. A host says of a case what the book is
owed, key by key ('record_of'): the two reports, the subjects, the findings
with their remarks, the cost of its process. No object travels. Here
'outcome_of' lays the line into an Outcome by hwut's own constructors, and
'booked()' books it as a case that ran here; verdict and report are derived
here, not sent. What is no record is refused with what is wrong, not booked,
and nothing of it is loaded or run (TEST: 'test-host_record.py';
'test-ssh-host.py finding', 'hostile').

==============================================================================
THIS COMPONENT IS OPERATIONAL ONLY
==============================================================================

A LAW, not an observation: nothing here renders. No 'print', no
'.write()', no format string aimed at a human, no '__pretty__', and no
import of 'display'. This component RUNS things and EMITS events; what
those events look like is decided elsewhere.

The direction of the dependency, tree-wide:

    orchestrator/run  --emits-->  the queue  --read by-->  display
                                                              |
    a service face composes both -----------------------------+

'display' imports this component's 'vocabulary', 'receiver' and
'summary'. Nothing here imports 'display' back. A service face
importing both is the intended -- and only -- exception.

The one accumulation that legitimately lives here is 'summary.fold()',
because 'CRunSummary' answers an OPERATIONAL question: did anything
fail, i.e. what is the exit status. It carries no text and names no
English. The presentation model is display's, and is a different shape
for a different question (adm/WORK/gathered/05-todo-1-tree-model.txt).

The law is cheap to keep and easy to lose: one 'print()' left behind
after debugging breaks it silently. 'TEST/' does not police this;
review does.
