==============================================================================
orchestrator/plan -- THE TEST PLAN
==============================================================================

This component holds the TEST PLAN and the units that make one: the FORM
(nodes, links, exclusion sets, 'CTestPlan', the printer), the WISH, and the
DETERMINATION that emits a plan out of a wish. Executing a plan is the
scheduler's (orchestrator/scheduler); running a test is test_run's.

The plan stands between determination and the scheduler:

    wish + ExplorationResult          CTestPlan            executions
              |                           |                     |
              v                           v                     v
    +-----------------+        +--------------------+       +---------+
    | DETERMINATION   |------->| SCHEDULER          |------>| test_run|
    | emits the plan  |        | reads and obeys it |       |         |
    +-----------------+        +--------------------+       +---------+

The plan is an INSTRUCTION TO THE SCHEDULER. It states constraints and
admissions, never a total order; the scheduler decides at run time what to
dispatch out of the remaining satisfied work. The plan holds selected test
work only; 'on_entry' and 'on_exit' are the scheduler's frame around it.


1  THE NODES  (form.py)
______________________________________________________________________________

The kinds of a directory's plan -- one class, three constructors -- are
below; the run plan adds the FRAME (U-45) and, for every platform other
than 'local' an application runs on, its STEPS (spec/50 section 4; plan
P-28): 'CTask.step(kind, platform, instance)' for CHECK, SETUP,
LAUNCH, SHUTDOWN (TEARDOWN: no kind asks one yet) and 'CTask.phony()'
for the one 'start-tests' gate. A step carries no directory; it may
support any task (laws iv and x narrowed). Built by
'run_plan.platform_step_of', ranked first.

Three kinds, one class, three constructors:

    CTask.test(file, choice, ...)     one (file, choice) call;
                                          'choice' is 'None' for the
                                          choice-less application
    CTask.build(action, ...)          one build action, collected from
                                          test_run's multi-builder
    CTask.deploy(file, ...)           one application's deploy (o-47)

A TEST node of an interactive application carries 'living_f': ONE
process serves the file's choices. There is no node for that process;
'chunk_key()' answers (directory, file) for such a node and 'None' for
every other -- the scheduler cuts chunks by it (scheduler S-8).

'name()' is the node's identity, unique per plan:

    TEST        'file'  or  'file choice'      -- the target form
    BUILD       'build[action]'
    DEPLOY      'deploy[file]'

A TEST node carries:

    misdep_f     the dependencies cannot be met: the node is never
                 dispatched and is reported as FAILURE
    provenance   NAMED -- the wish named it; IMPLIED -- implication
                 closure over 'dependency' added it
    implied_by   the target that required it; 'None' on a NAMED node

'payload' holds the constructor's own object; the form never reads it and
the printer never prints it.


2  THE LINKS  (form.py)
______________________________________________________________________________

    ORDERING    'x -> y'      TEST -> TEST. 'x' runs to completion before
                              'y' starts. The verdict of 'x' does not
                              enter.
    SUPPORTS    'w ==> t'     BUILD/DEPLOY ==> TEST, and BUILD ==>
                              DEPLOY. The verdict-carrying link: 'w'
                              broken, 't' FAILS -- it does not wait --
                              and what 't' supports fails with it.

A DEPLOY node supports the choices of its own file alone.


3  THE EXCLUSION SETS  (form.py)
______________________________________________________________________________

'CExclusionSet(member_tuple)': at most one member stands at a time. A
member is a target: 'file' -- covering every choice of that file -- or
'file choice'. A member naming a file, or a choice of it, covers that
file's DEPLOY node too: a flash touches the board its tests touch
(spec/26 section 16). The order in which the scheduler admits the members is the
scheduler's own, timing-driven decision.


4  CONSTRUCTION LAWS  (form.py)
______________________________________________________________________________

'CTestPlan(node_list, link_list, exclusion_list)' refuses at the door, by
name:

    - two nodes of one key (the name; in the run plan, section 10,
      directory and name)
    - a link endpoint naming no node
    - a SUPPORTS link whose source is not BUILD/DEPLOY, or whose
      target is not TEST -- save a BUILD supporting a DEPLOY
    - a DEPLOY supporting a choice of another file
    - a cycle in the ORDERING links -- resolved before the plan exists;
      asserted here
    - an ORDERING link leaving a [MISDEP] TEST node for a non-[MISDEP]
      TEST node
    - an exclusion member covering no TEST node of the plan
    - some nodes ranked and others not, or one rank twice
    - a SUPPORTS link crossing directories

An ORDERING link may join any two nodes.

Derived at construction, deterministic:

    before_db       key -> keys that run to completion first
    supports_db     BUILD/DEPLOY key -> keys it supports
    supporter_db    TEST/DEPLOY key -> keys supporting it


5  THE PRINT  (printer.py)
______________________________________________________________________________

'print_plan(plan)' emits the canonical text -- what the service 'hwut.plan'
prints. One-way: a print is never read back as input. Order is construction
order throughout. Sections print '(none)' where empty.

    TEST PLAN: 4 task(s), 2 link(s), 1 exclusion set(s)
    NODES
        build[make]     BUILD
        t.py one        TEST
        t.py two        TEST     [MISDEP]
        u.py            TEST     <= required by t.py one
    LINKS
        u.py -> t.py one
        build[make] ==> t.py one
    EXCLUSIONS
        { t.py, u.py }


6  THE WISH  (wish.py)
______________________________________________________________________________

'parse_wish(argv)' reads the selection keywords off a command line and hands
back a 'Wish' and the arguments that are none of them.

    --fail              the last recorded run's verdict was negative
    --pass              the last recorded run's verdict was positive
    --since=<point>     the last recorded run lies AT or AFTER the
                        point; a case never run is not wanted
    --until=<point>     the last recorded run lies BEFORE the point,
                        and a case never run is wanted too
    --glob <target>     the target form with fnmatch's '*', '?' and
                        '[ ]' in either member; may stand several times.
                        A path member is matched level by level: '*'
                        inside one level, '**' any number (E-206)
    --toolbox <path>    the case REQUIRES that element of 'toolbox.conf': a
                        tool, or anything in a namespace ('required.py');
                        what is required: section 11
    --exclude-toolbox <path>   it does not
    --host <name>       the case is of that host: in a face that runs, or shows
                        what a run would do ('cut_f'), the one that the cut
                        gives it to; else the one that made its last verdict
    --exclude-host <name>      it is not

A <point> is a SPAN back from now -- a number and one of 's', 'm', 'h',
'd' -- or an ANCHOR reckoned in UTC: 'today', 'yesterday' (that day,
00:00), 'last-week' (Monday of the week before), 'last-month' (the 1st of
the month before), a weekday (the most recent such day, today counted), a
month (the 1st of the most recent such month, this one counted).
'cutoff_instant(spec, now)' answers the instant a point names.

Several '--glob' occurrences hold ONE question and are OR'ed among themselves,
and so are several '--toolbox' and several '--host'; keywords of different
kinds are AND'ed. A wish stating nothing wants everything; 'str(wish)' writes
it back as a command line.

A path that 'toolbox.conf' has not, 'local' as a toolbox, and in a run a
'--host' that the hosts file has not are refused where the project is at hand
('required.refusal_text').

WishError, naming the argument: an unreadable point; '--glob', '--since' or
'--until' without a value; '--fail' beside '--pass'; a span pair whose
'--since'/'--until' window is empty.

The cases a wish selects are answered by 'CTestTaskListQuery'
(exploration/task_list_query.py), an ordinary 'CTestTaskList'. Its domain is
what the directory offers; the Bookkeeper answers the base questions about
those cases and is handed in, never constructed there. A case the base has
never recorded has no last run: '--until=' alone among the base questions
wants it.


7  DETERMINATION  (determine.py)
______________________________________________________________________________

    determine(app_set, task_list, build_interview=None)
        -> (CTestPlan, list[str])

The steps, in order: SELECT through 'task_list.get_test_cases'; IMPLICATION
CLOSURE over 'dependency' to a fixed point, each implied case marked with
the first target that required it; the BUILD INTERVIEW, whose actions become
BUILD nodes with supports links; one DEPLOY node per application stating
'deploy', supported by the BUILD nodes building it and supporting the
file's TEST nodes (intend/26 o-47); 'living_f' on the TEST nodes of an
interactive file (P-24: no node for its process); ORDERING
links out of 'dependency' restricted to what stands in the plan; the
collision group as an exclusion set, pruned to the members covering a TEST
node and dropped where fewer than two remain; and one exclusion set per extra
output file ('output') that two or more TEST nodes write: they never run at
once, and the author states nothing.

Node order: BUILD nodes, then DEPLOY nodes, then TEST
nodes in selection
order. An empty selection yields an empty plan and a report.

'I_BuildInterview.actions(case_list)' answers '(action name, ((file,
choice), ...))'. 'SpecificationBuildInterview' is the answer the
specification alone gives: one action per (file, framework) met, named
'<framework> <file>'.


8  THE TREE PLAN  (tree.py)
______________________________________________________________________________

'CTreePlan' holds one entry per test directory of a tree, in walk order:
the directory (relative to the plan's root), its CTestPlan, its frame
('on_entry'/'on_exit'), the reports determination made, and the faults
exploration met there. Directories run serially; each entry stands alone.

'determine_tree(tree_exploration, wish, bookkeeper_factory)' determines
every entry; the factory takes a directory and answers ITS Bookkeeper --
made above, handed down, required where the wish asks the base.

'print_tree_plan(tree_plan)' writes the walk's faults, then per entry a
heading '[ <directory> ]', its faults and reports, and its canonical plan.


9  THE PROVISION LADDER  (P-18)
______________________________________________________________________________

'E_ProvisionStage' names the rungs by which a test's output comes to
exist: ACQUIRE (the empty rung), BUILD, DEPLOY, EXECUTE.
'CTask.provision_stage()' derives a node's rung from its kind.
Determination is organised by the ladder: 'provision_build.py' raises
BUILD nodes from the interview; 'provision_deploy.py' raises a DEPLOY node
per application stating 'deploy'; 'determine.py' raises the
TEST nodes, walks, closes and assembles. The scheduler is stage-blind.

THE GATE (E-41). 'determine(app_set, task_list, admit=)' asks
'admit(test, choice)' for every selected case; a reason refuses the
case, which enters no plan, and '(name, reason)' is the third return
value. 'tree.admit_of(directory)' is the one gate: None where
'bookkeeper.nominal_stands_f(directory, test, choice)' -- a nominal of
the case, or the choice-less nominal every choice shares, in GOOD/ --
and 'NOT_ACCEPTED_REASON' else. 'hwut.run' (determine_tree) and
'hwut.plan' ask the same gate. 'CTreePlanEntry.refused_tuple' carries
exploration's refusals followed by the gate's.


10  THE RUN PLAN  (run_plan.py)
______________________________________________________________________________

'run_plan_of(tree_plan, strategy, duration_db_of)' joins the directories'
plans into ONE CTestPlan for the run:

    nodes       every node of every directory, 'directory' set; its key
                is (directory, name). Exclusion sets carry their
                directory and cover its nodes alone.
    the frame   a FRAME node per stated 'on_entry' and 'on_exit'
                ('CTask.frame'): 'on_entry -> T' and 'T -> on_exit'
                for every node T of the directory, ORDERING links. A
                directory whose plan holds no node gets none.
    ranks       every node's position in one sort of the whole plan;
                the admissible node of LOWEST rank starts.
    strategy    E_RunStrategy.BIG_CHUNK_FIRST: ranks by the longest
                expected duration (the application weighing most first,
                its choices together, the unmeasured last); what a node
                waits for -- its supporters, the nodes it is ordered
                after -- is ranked before it; 'on_entry' ranked just
                before its directory's first node, 'on_exit' just after
                its last; no link injected.
                E_RunStrategy.LINEAR: ranks by name; ORDERING links
                injected until one flow remains -- directories in name
                order, a topological order inside, the frame included;
                no trace is read.

'duration_db_of(directory)' answers node name -> milliseconds for a
root-relative directory.


11  THE PLACE OF A CASE  (place.py)
______________________________________________________________________________

    place_of(decision, app_set, test, choice)   before anything is started
    handler_place_of(decision, spec, role, ...) the same of a handler
    place_after(place, unit_iterable, started)  once its tools are launched
        -> CPlace(name, source_tuple, reason, text, unit_tuple, host)
    configuration_f(place)                      nowhere, by a fault of the
                                                configuration

Every face that starts a case asks these, 'hwut.run' and 'hwut.play'. THE PATH
OF A TOOL SAYS THE PLACE, nothing is searched (intend/85). 'name' is the ONE
place that serves the case ('toolbox.box_of'): 'local', this machine, or a
namespace of 'HWUT_ROOT/toolbox.conf' that is one of its own; its NOTE is
counted under it. 'source_tuple' pairs the path of each tool with the place
that has it; 'unit_tuple' is what must be launched for the case, the outer
place first. 'reason' None: the case runs. Else it runs nowhere, 'reason' is
an E_NoPlace and 'text' says it to a reader: the run skips the case, the play
answers ERROR -- or, where 'configuration_f' says so, both REFUSE.

WHAT A CASE NEEDS ('need.py') is what its calls name and what 'tools:' states,
of its language, its directory, its header, its choice; the 'make' of the
place where it is built; and the tools of the handlers that prepare it,
'on_entry' and 'on_before_test': where one is not to be had the case is
untested, no failure.

ONE PLACE SERVES A CASE (intend/80 F-3), its build and its start: all calls of an
application and all tools that a case states are of one place.
    NOT_DEFINED       'toolbox.conf' has no such tool
    NO_ONE_TOOLBOX    tools of two places
    STARTED_ELSEWHERE built in a place, and started by a line that names no call
                      of the same place; a handler alike. The text is the line
                      to write: '%( dev.execute ./x.exe )'
These are FAULTS OF THE CONFIGURATION ('configuration_f'): the gate of the run
('run/case_place.py') turns them into a refusal of the tree, before anything
runs. No fault of it:
    NOT_PROMISED      no host, or no single one, provides the tools
    PROMISE_BROKEN    the probe of one does not answer on the host

ONE CASE, ONE HOST ('toolbox.host_tuple_of'): the first in the hosts file that
provides EVERY tool the case needs, or the one that the cut says (section 12);
'local' without a hosts file, and for a case that needs no tool.
'--exclude-host' takes hosts out ('taken_out_f'): what only such ones could
run is outside the run.

The decision of the DIRECTORY comes first and is 'bubble.py''s
('governing_decision', 'decider').

______________________________________________________________________________
12  THE SHARES OF THE HOSTS  (share.py, duration.py)
______________________________________________________________________________

    share_tuple_of(need_db, tie_db, order, weights=None)
        -> (CShare(host, toolbox_tuple, case_tuple), ...)
    share_tuple_read(cut, need_db)      the cut that was written, for this run
    durations_of(message_tuple)         what an earlier run took: CDurations

THE CUT OF A RUN AMONG ITS HOSTS (spec/63 D-43), where several provide what a
case needs. 'need_db' says per case of another host which hosts those are and
of which place its tools ('CNeed'), 'tie_db' per directory what ties its cases:
'dependency', and a test to itself that is 'interactive'; both are filled by the gate of the run ('run/case_place.py'), so
'hwut.plan' and 'hwut.run' cut the same. 'order' is that of the hosts file.

    WHO MAY TAKE A CASE   a host that provides EVERY tool it needs
    THE UNIT              a test application with all its choices, and the
                          applications of its directory that 'dependency'
                          ties to it: what is tied is not torn apart
    THE RULE              the largest unit first, to the host with the fewest
                          cases; equal units by path, equal hosts by the
                          order of the list

WEIGHED BY TIME (spec/88 3.11), where the run is told what the cases took in an
earlier one ('hwut.plan --durations=<file>', 'CHosts.durations'; a report, or the
one line of 'duration.packed_of', by which 'hwut.run.indirect' sends them along;
of several files the first that knows a case): in the place
of the number of cases stands the sum of their weights -- a case's duration, the
mean for one that was not measured --, and the build of a test application once
on every host that has a case of it. A UNIT WHOSE CASES TOOK LONGER THAN AN EVEN
SHARE IS DIVIDED (spec/88 3.13), as far as 'tie_db' lets it: a build ties
nothing. The load of a host is not asked. The same tree, hosts, selection and
durations give the same shares, in whatever order the cases are asked. A host
that provides nothing the run needs is not in the cut; one that gets no case
is, with none. A case that no host may take is in no share; who writes the
shares says so ('services/plan.py', '"no_place"').

______________________________________________________________________________
13  THE PLAN AS DATA  (plan_data.py)
______________________________________________________________________________

    data_of(plan)   -> dict        what 'json.dumps' takes
    plan_of(data)   -> CTestPlan   raises ValueError: what is wrong, where
    fault_of(data)  -> None | str

A PLAN TRAVELS AS WHAT JSON HOLDS (intend/82 H-1), and comes back equal:

    {"nodes":      [<node>, ...],        in the plan's own order
     "links":      [{"kind", "source", "target"}, ...],
     "exclusions": [{"member_tuple", "directory"}, ...]}

    <node>   every field of 'CTask' under its own name, but 'payload';
             'kind' and 'provenance' by the name of their value; a tuple as
             a list
    a key    of a node: its name, or [directory, name] in the run plan

'payload' and 'cycle_link_tuple' do not travel. The order of the nodes and
the rank of each are the plan's: reading makes neither anew.

READING IS BY THE CONSTRUCTORS OF 'CTask', node by node; a field that the
node's kind does not carry is a fault, not dropped. No name of a class is
read from the data, nothing of it is run. The table of the keys and their
types is held by 'protocol/data_form.fault_of_keys', as a host's record is
('run/host_record.py'). The laws of section 4 are asked last and said as
"a law of the plan is broken: ...".

MEASURED (hwut's own tree, 3472 nodes, 7060 links): 1.9 MB as text; written
in 0.03 s, read in 0.14 s.

______________________________________________________________________________
14  ONE PLANNER  (ruled 2026-12-31)
______________________________________________________________________________

'hwut.plan' AND 'hwut.run' ARE ONE SYSTEM, not two that do nearly the same.
hwut.plan asks the orchestrator for the plan and stops there; hwut.run goes
on and operates it.

    the wish, the tree
          |
          |  orchestrate(...)      what is wanted, where it runs, the cut
          v                        among the hosts
      CTreePlan
          |
          |  plan_made_of(...)     the order
          v
      CTestPlan
          |
          +--> hwut.plan             draws it
          +--> hwut.plan --json      writes it, a plan for each host
          +--> hwut.run              operates it

Both functions stand in 'run/orchestrate.py'; what they call stands here. A
host that is handed a plan ('hwut.run.remote_agent', the daemon) makes none of
its own: it builds the same cases by 'orchestrate', holds them to the plan, and
runs them in the plan's order.

A FACE THAT PLANS CALLS THESE TWO. None joins, ranks or cuts for itself: two
planners would drift apart, and the plan shown would not be the plan run.
Held by 'services/TEST/test-host-plan.py one-place'.
