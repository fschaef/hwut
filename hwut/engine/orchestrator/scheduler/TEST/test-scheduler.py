#! /usr/bin/env python3
#
# @hwut {
#     title:      "Scheduler: the plan executed, trace and report"
#     choices {
#         budget    { requirements: ["engine.orchestrator.scheduler.shared_budget"] }
#         build     { requirements: ["engine.orchestrator.scheduler.supports_carry_verdict"] }
#         chunk     { requirements: ["engine.orchestrator.scheduler.run_report"] }
#         exclusion { requirements: ["engine.orchestrator.scheduler.exclusion_set"] }
#         frame     { requirements: ["engine.orchestrator.scheduler.frame_scripts", "engine.orchestrator.scheduler.run_report"] }
#         misdep    { requirements: ["engine.orchestrator.scheduler.misdep_never_dispatched", "engine.orchestrator.scheduler.run_report"] }
#         ordering  { requirements: ["engine.orchestrator.scheduler.ordering_link"] }
#         parallel  { requirements: ["engine.orchestrator.scheduler.concurrent_dispatch"] }
#         rank      { requirements: ["engine.orchestrator.scheduler.node_selection_order"] }
#         session   { requirements: ["engine.orchestrator.scheduler.session_lifecycle"] }
#         withdrawn { requirements: ["engine.orchestrator.scheduler.run_report"] }
#         tool-jobs { requirements: ["engine.orchestrator.exploration.tool_jobs"] }
#         workers   { requirements: ["engine.orchestrator.scheduler.worker_bound"] }
#     }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE WORKFLOW SCHEDULER -- the execution of the run plan, shown
         as the trace of what it handed to the dispatcher. A directory's
         plan is joined into a run plan of one directory ('run_plan'),
         as the orchestrator does it; the frame is FRAME tasks there.

The dispatcher here is a TICK DISPATCHER: a piece of work of 'n' ticks
yields to the loop 'n' times. No clock, no process, no wall time -- the
trace is the scheduler's decisions and nothing else.

CHOICES: parallel, ordering, exclusion, build, session, frame, misdep,
         workers, budget, rank, withdrawn, chunk;

DESCRIPTION:

parallel   three tests of different length, nothing standing between
           them: all three start at once, and they end in the order
           their lengths dictate -- the scheduler waits for the FIRST
           ending, not for a wave.

ordering   'b.py' waits for 'a.py' to run to completion; 'a.py' ending
           BAD releases it all the same.

exclusion  a collision group: its members never overlap, while a test
           outside it runs beside them.

build      a build serving two choices: broken, the choices FAIL
           without being dispatched; standing, they run.

session    A LIVING APPLICATION (spec/49 W-4; U-54, ruling 2026-12-07:
           no SESSION node, no session event): the choices admissible
           when the first of them starts travel as ONE SEQUENTIAL
           chunk on ONE job -- opened once, served one after another,
           let go of; another test runs beside it. A choice that
           waited travels in a chunk of its own, AFTER the first: one
           application, one process at a time. A choice waiting on an
           EARLIER TASK OF ITS OWN CHUNK travels in it: one after
           another is what the link asks for (MEASURED on the first
           draft of W-4: under 'linear' every choice travelled alone,
           one launch per choice). An application that
           does not stand: every choice of its chunk failed, nothing
           is closed.
           MEASURED before (07afff0 + W-3): 'session[i.py]' was a node
           of the plan; its two choices stood at once ("standing: 2")
           and a session that did not launch left them UNSUPPORTED.

frame      'on_entry' failing stops the run before any dispatch;
           'on_exit' runs in either case.

misdep     a [MISDEP] node is never dispatched and stands as a
           FAILURE; its [MISDEP] dependant likewise.

workers    the same plan under one worker and under no bound: the same
           work, a different amount of it standing at once.
budget     TWO directories in ONE plan under one CBudget (spec/49,
           2026-12-06; before: two schedulers sharing the budget): with
           one job, nothing ever stands beside anything else -- frame
           scripts included (O-12); with two jobs two stand at once,
           the admissible task of lowest rank first, whatever its
           directory; the budget's own peak says so.

rank       THE SCHEDULER STARTS THE ADMISSIBLE TASK OF LOWEST RANK and
           asks nobody (U-68): three directories, the ranks rewritten
           after the join -- the hook of a later pre-processor -- and
           the flow at one job follows them, a link permitting. And
           'settle': awaited after every batch of endings, BEFORE the
           next start.

chunk      A DISPATCHER PER CHUNK (spec/49 W-3; U-52): 'dispatcher_of' is
           asked once per task and answers a dispatcher of its own for
           it; the task goes to 'run(chunk)' and comes back as a
           CRecord, which the 'ended' notification carries -- verdict,
           report, detail; a task that never ran (UNSUPPORTED) carries
           none. A dispatcher that answers NO record for its chunk is
           a broken dispatcher: its task is withdrawn.
           MEASURED before (07afff0 + W-2): one dispatcher served every
           task through six coroutines, each answering a bool.

tool-jobs  A TOOL THAT BOUNDS ITS USE ('jobs.py', spec/63 D-18, D-19), four
           jobs of this host: one job, two tests, never two at once; two
           jobs, two at once; a deploy has its tool alone to its last
           test, a licence of two jobs too; it starts once all else has
           ended that its tests wait for; two applications with two tools
           that wait for each other run; with ONE tool they cannot: named.

withdrawn  NOBODY TO DO IT (spec/49, plan P-C4): 'dispatcher_of'
           answering None withdraws the task -- no start, no job, no
           verdict -- and what it supports with it; an ordering
           dependant runs. A dispatcher that RAISES withdraws its task
           the same way and 'broke' is told; without 'broke' the
           exception goes up.
______________________________________________________________________________
"""
import asyncio
import sys
from config import HwutRunner                                # noqa: F401

from hwut.engine.orchestrator.plan.form import (CExclusionSet, CPlanLink,
                                                    CTask, CTestPlan,
                                                    E_LinkKind)
from types import SimpleNamespace

from hwut.engine.orchestrator.plan.run_plan import run_plan_of
from hwut.engine.orchestrator.run.strategy import E_RunStrategy
from hwut.engine.orchestrator.scheduler.budget import CBudget
from hwut.engine.orchestrator.scheduler.jobs import (conflict_list,
                                                         tool_jobs_of)
from hwut.engine.orchestrator.scheduler.scheduler import CDoorDispatcher
from hwut.engine.orchestrator.scheduler.state import E_TaskState
from hwut.engine.orchestrator.scheduler.workflow import CWorkflowScheduler


class TickDispatcher(CDoorDispatcher):
    """A dispatcher without a world: a piece of work of 'n' ticks
    yields to the event loop 'n' times, then answers what it was told
    to answer. Every act is written to the trace as it happens."""

    def __init__(self, tick_db=None, verdict_db=None, standing_max_n=0):
        """
        RETURN: TickDispatcher.

        'tick_db'     node name or script role -> ticks of work; one
                      tick where a name is absent.
        'verdict_db'  node name or script role -> the answer; True
                      where a name is absent.
        """
        self.tick_db        = tick_db or {}
        self.verdict_db     = verdict_db or {}
        self.trace_list     = []
        self.standing_n     = 0
        self.standing_max_n = standing_max_n

    def _note(self, text):
        """RETURN: None. One line of the trace."""
        self.trace_list.append(text)

    async def _work(self, kind, key):
        """
        RETURN: bool, what the dispatcher was told to answer for that
                key, after its ticks have passed.
        """
        self.standing_n     += 1
        self.standing_max_n  = max(self.standing_max_n, self.standing_n)
        self._note("%-6s %-22s start   (standing: %d)"
                   % (kind, key, self.standing_n))
        for _ in range(self.tick_db.get(key, 1)):
            await asyncio.sleep(0)
        answer = self.verdict_db.get(key, True)
        self.standing_n -= 1
        self._note("%-6s %-22s end     %s"
                   % (kind, key, "good" if answer else "BAD"))
        return answer

    async def run_script(self, role, command):
        """RETURN: bool, what the frame script answers."""
        return await self._work("script", role)

    async def run_build(self, node):
        """RETURN: bool, what the build answers."""
        return await self._work("build", node.name())

    async def open_session(self, node):
        """RETURN: bool, whether the living application stands."""
        return await self._work("open", "living[%s]" % node.file)

    async def close_session(self, node):
        """RETURN: None. Notes the closing."""
        self._note("close  living[%s]" % node.file)

    async def run_test(self, node):
        """RETURN: bool, the verdict of the test."""
        return await self._work("test", node.name())


def banner(label):
    """RETURN: None. Section heading."""
    print()
    print("--- %s ---" % label)


def run_plan(directory_db):
    """
    RETURN: CTestPlan, the run plan of the given directories -- name ->
            (plan, on_entry, on_exit) -- as the orchestrator joins it:
            FRAME tasks around each directory's own, every task ranked;
            no duration known, so the rank is plan order.
    """
    return run_plan_of([SimpleNamespace(directory=name, plan=plan,
                                        on_entry=on_entry, on_exit=on_exit)
                        for name, (plan, on_entry, on_exit)
                        in directory_db.items()],
                       E_RunStrategy.BIG_CHUNK_FIRST,
                       lambda directory: {})


def drive(plan, dispatcher, on_entry=None, on_exit=None, worker_max_n=None):
    """
    RETURN: None. Runs the plan as the one directory 'd' of a run plan,
            prints the trace and then the report.
    """
    joined    = run_plan({"d": (plan, on_entry, on_exit)})
    scheduler = CWorkflowScheduler(lambda node: dispatcher,
                                   budget=worker_max_n)
    report    = asyncio.run(scheduler.run(joined))

    def frame_f(role):
        state = report.state_db.get(("d", role))
        return None if state is None else state is E_TaskState.ENDED_GOOD

    #  THE FRAME IS NO VERDICT (2026-10-17): 'good' is said of the
    #  directory's own tasks.
    good_f = not any(key[1] not in ("on_entry", "on_exit")
                     for key in report.failure_db())
    print("TRACE")
    for line in dispatcher.trace_list:
        print("    %s" % line)
    print("REPORT")
    print("    entry=%-5s exit=%-5s good=%s"
          % (frame_f("on_entry"), frame_f("on_exit"), good_f))
    print("    dispatched: %s"
          % (", ".join(key[1] for key in report.dispatched
                       if key[1] not in ("on_entry", "on_exit")) or "-"))
    for node in plan:
        print("    %-22s %s"
              % (node.name(), report.state_db[("d", node.name())].name))
    print("    most standing at once: %d" % dispatcher.standing_max_n)


def test_parallel():
    """RETURN: None. Three tests, nothing between them."""
    plan = CTestPlan([CTask.test("slow.py", None),
                      CTask.test("quick.py", None),
                      CTask.test("middle.py", None)])
    banner("three lengths, one admission")
    drive(plan, TickDispatcher({"slow.py": 6, "middle.py": 3,
                                "quick.py": 1}))


def test_ordering():
    """RETURN: None. A dependency, and a dependency that breaks."""
    def plan_of():
        return CTestPlan([CTask.test("a.py", None),
                          CTask.test("b.py", None),
                          CTask.test("free.py", None)],
                         [CPlanLink(E_LinkKind.ORDERING, "a.py", "b.py")])

    banner("'b.py' waits for 'a.py'")
    drive(plan_of(), TickDispatcher({"a.py": 4, "free.py": 2}))

    banner("'a.py' ends BAD -- 'b.py' runs all the same")
    drive(plan_of(), TickDispatcher({"a.py": 4, "free.py": 2},
                                    {"a.py": False}))


def test_exclusion():
    """RETURN: None. A collision group never overlaps."""
    plan = CTestPlan([CTask.test("net.py", None),
                      CTask.test("port.py", "two"),
                      CTask.test("free.py", None)],
                     (),
                     [CExclusionSet(("net.py", "port.py two"))])
    banner("'net.py' and 'port.py two' collide; 'free.py' does not")
    drive(plan, TickDispatcher({"net.py": 4, "port.py two": 2,
                                "free.py": 6}))


def test_build():
    """RETURN: None. A build serving two choices, both ways."""
    def plan_of():
        return CTestPlan([CTask.build("make a.py"),
                          CTask.test("a.py", "one"),
                          CTask.test("a.py", "two"),
                          CTask.test("free.py", None)],
                         [CPlanLink(E_LinkKind.SUPPORTS, "build[make a.py]",
                                    "a.py one"),
                          CPlanLink(E_LinkKind.SUPPORTS, "build[make a.py]",
                                    "a.py two")])

    banner("the build stands")
    drive(plan_of(), TickDispatcher({"build[make a.py]": 3, "free.py": 5}))

    banner("the build breaks: the choices FAIL undispatched")
    drive(plan_of(),
          TickDispatcher({"build[make a.py]": 3, "free.py": 5},
                         {"build[make a.py]": False}))


def test_session():
    """RETURN: None. A living application: its admissible choices as one
    sequential chunk on one job; opened and closed inside the chunk."""
    def plan_of():
        return CTestPlan([CTask.test("i.py", "x", living_f=True),
                          CTask.test("i.py", "y", living_f=True),
                          CTask.test("i.py", "z", living_f=True),
                          CTask.test("free.py", None)],
                         [CPlanLink(E_LinkKind.ORDERING, "free.py",
                                    "i.py z")])

    banner("two jobs: x and y as ONE sequential chunk beside free.py; "
           "z, which waited, in a chunk of its own")
    drive(plan_of(), TickDispatcher({"living[i.py]": 1, "i.py x": 4,
                                     "i.py y": 1, "i.py z": 1,
                                     "free.py": 2}),
          worker_max_n=2)

    banner("an ordering link INSIDE the chunk (what 'linear' injects): "
           "x -> y -> z is one chunk, opened once")
    drive(CTestPlan([CTask.test("i.py", "x", living_f=True),
                     CTask.test("i.py", "y", living_f=True),
                     CTask.test("i.py", "z", living_f=True)],
                    [CPlanLink(E_LinkKind.ORDERING, "i.py x", "i.py y"),
                     CPlanLink(E_LinkKind.ORDERING, "i.py y", "i.py z")]),
          TickDispatcher({"living[i.py]": 1, "i.py x": 1, "i.py y": 1,
                          "i.py z": 1}),
          worker_max_n=2)

    banner("the application does not stand: every choice of the chunk "
           "failed, nothing to close")
    drive(plan_of(), TickDispatcher({"living[i.py]": 2, "free.py": 1},
                                    {"living[i.py]": False}),
          worker_max_n=1)


def test_frame():
    """RETURN: None. The frame around the plan."""
    plan = CTestPlan([CTask.test("a.py", None)])

    banner("'on_entry' stands")
    drive(plan, TickDispatcher(),
          on_entry="prepare.sh", on_exit="cleanup.sh")

    banner("'on_entry' fails: nothing is dispatched, 'on_exit' runs")
    drive(plan, TickDispatcher(verdict_db={"on_entry": False}),
          on_entry="prepare.sh", on_exit="cleanup.sh")


def test_misdep():
    """RETURN: None. [MISDEP] nodes are never dispatched."""
    plan = CTestPlan([CTask.test("c.py", None, misdep_f=True),
                      CTask.test("d.py", None, misdep_f=True),
                      CTask.test("free.py", None)],
                     [CPlanLink(E_LinkKind.ORDERING, "c.py", "d.py")])
    banner("two unsatisfiable cases beside one that runs")
    drive(plan, TickDispatcher({"free.py": 2}))


def test_workers():
    """RETURN: None. The same plan under one worker and under none."""
    def plan_of():
        return CTestPlan([CTask.test("a.py", None),
                          CTask.test("b.py", None),
                          CTask.test("c.py", None)])

    banner("one worker")
    drive(plan_of(), TickDispatcher({"a.py": 3, "b.py": 2, "c.py": 1}),
          worker_max_n=1)

    banner("no bound")
    drive(plan_of(), TickDispatcher({"a.py": 3, "b.py": 2, "c.py": 1}))

    banner("a bound below one: refused")
    try:
        CWorkflowScheduler(lambda node: TickDispatcher(), budget=0)
    except AssertionError as error:
        print("REFUSED: %s" % error)


def test_rank():
    """RETURN: None. Lowest rank first, links permitting; settle
    between endings and the next start."""
    from dataclasses import replace
    from hwut.engine.orchestrator.plan.form import CTestPlan as Plan

    def one(name):
        return CTestPlan([CTask.test(name, None)])

    joined = run_plan({"a": (one("a.py"), None, None),
                       "b": (one("b.py"), None, None),
                       "c": (one("c.py"), "true", None)})
    #  THE HOOK (U-68): ranks rewritten between the join and the
    #  scheduler. 'c' first -- but its test waits for its 'on_entry',
    #  which is ranked last.
    rank_db = {("c", "c.py"): 0, ("b", "b.py"): 1, ("a", "a.py"): 2,
               ("c", "on_entry"): 3}
    ranked  = Plan([replace(node, rank=rank_db[node.key()])
                    for node in joined],
                   joined.link_tuple, joined.exclusion_tuple)
    dispatcher = TickDispatcher()

    async def settle():
        dispatcher._note("settle")

    banner("one job: b, a, on_entry of c, c -- the rank, the link permitting")
    asyncio.run(CWorkflowScheduler(lambda node: dispatcher, budget=1,
                                   settle=settle).run(ranked))
    for line in dispatcher.trace_list:
        print("    %s" % line)


def test_withdrawn():
    """RETURN: None. A task nobody can carry out, and a dispatcher
    that raises."""
    def plan_of():
        return CTestPlan([CTask.build("make"),
                          CTask.test("a.py", "one"),
                          CTask.test("after.py", None),
                          CTask.test("free.py", None)],
                         [CPlanLink(E_LinkKind.SUPPORTS, "build[make]",
                                    "a.py one"),
                          CPlanLink(E_LinkKind.ORDERING, "a.py one",
                                    "after.py")])

    def show(joined, dispatcher, report, told_list):
        print("TRACE")
        for line in dispatcher.trace_list:
            print("    %s" % line)
        print("TOLD")
        for line in told_list:
            print("    %s" % line)
        print("STATES")
        for node in joined:
            print("    %-22s %s" % (node.name(),
                                    report.state_db[node.key()].name))
        print("    most standing at once: %d" % dispatcher.standing_max_n)

    def notify_into(told_list):
        def notify(kind, node, **field_db):
            told_list.append("%-9s %s" % (kind, node.name()))
        return notify

    banner("nobody carries out the build: it and its test are withdrawn")
    joined, dispatcher, told_list = \
        run_plan({"d": (plan_of(), None, None)}), TickDispatcher(), []
    report = asyncio.run(CWorkflowScheduler(
                 lambda node: None if node.name() == "build[make]"
                              else dispatcher,
                 budget=1, notify=notify_into(told_list)).run(joined))
    show(joined, dispatcher, report, told_list)

    class RaisingDispatcher(TickDispatcher):
        async def run_build(self, node):
            self._note("build  %-22s RAISES" % node.name())
            raise RuntimeError("the compiler is gone")

    banner("the dispatcher raises on the build: 'broke' is told")
    joined, dispatcher, told_list = \
        run_plan({"d": (plan_of(), None, None)}), RaisingDispatcher(), []
    report = asyncio.run(CWorkflowScheduler(
                 lambda node: dispatcher, budget=1,
                 notify=notify_into(told_list),
                 broke=lambda node, error: told_list.append(
                     "broke     %s: %s" % (node.name(), error))
             ).run(joined))
    show(joined, dispatcher, report, told_list)

    banner("no 'broke' given: the exception goes up")
    joined, dispatcher = \
        run_plan({"d": (plan_of(), None, None)}), RaisingDispatcher()
    try:
        asyncio.run(CWorkflowScheduler(lambda node: dispatcher,
                                       budget=1).run(joined))
        print("NOT RAISED")
    except RuntimeError as error:
        print("RAISED: %s" % error)


def test_chunk():
    """RETURN: None. One dispatcher per chunk; a record per task."""
    from hwut.engine.orchestrator.scheduler.scheduler import (CRecord,
                                                              I_Dispatcher)

    made_list = []

    class ChunkDispatcher(I_Dispatcher):
        """Answers what 'answer_db' states for each task of its chunk;
        nothing for a task it does not know."""
        def __init__(self, answer_db):
            self.answer_db = answer_db
            made_list.append(self)

        async def run(self, chunk):
            for node in chunk:
                await asyncio.sleep(0)
                if node.name() not in self.answer_db: continue
                good_f, report, detail = self.answer_db[node.name()]
                yield CRecord(name=node.name(), good_f=good_f,
                              report=report, detail=detail)

    plan = CTestPlan([CTask.build("make"),
                      CTask.test("a.py", "one"),
                      CTask.test("b.py", None),
                      CTask.test("c.py", None),
                      CTask.test("silent.py", None)],
                     [CPlanLink(E_LinkKind.SUPPORTS, "build[make]",
                                "a.py one")])
    answer_db = {"build[make]": (False, "build-failed", "exit 2"),
                 "b.py":        (True,  None, None),
                 "c.py":        (False, "not-equivalent-with-nominal",
                                 "line 3")}
    told_list = []

    def notify(kind, node, state=None, cause=None, record=None):
        if kind != "ended":
            told_list.append("%-9s %s" % (kind, node.name()))
            return
        told_list.append(
            "%-9s %-12s %-11s cause=%s record=%s"
            % (kind, node.name(), state.name,
               None if cause is None else cause[1],
               None if record is None
               else "good_f=%s report=%s detail=%s"
                    % (record.good_f, record.report, record.detail)))

    joined = run_plan({"d": (plan, None, None)})
    report = asyncio.run(CWorkflowScheduler(
                 lambda node: ChunkDispatcher(answer_db), budget=1,
                 notify=notify,
                 broke=lambda node, error: told_list.append(
                     "broke     %s: %s" % (node.name(), error))
             ).run(joined))
    banner("what the scheduler was told")
    for line in told_list:
        print("    %s" % line)
    banner("states")
    for node in joined:
        print("    %-12s %s" % (node.name(),
                                report.state_db[node.key()].name))
    banner("dispatchers made")
    print("    %d for %d tasks started; all distinct: %s"
          % (len(made_list), len(report.dispatched),
             len(set(map(id, made_list))) == len(made_list)))


def test_budget():
    """RETURN: None. Two plans run at once over one shared budget."""
    def plan_of(prefix):
        return CTestPlan([CTask.test(prefix + "1.py", None),
                          CTask.test(prefix + "2.py", None)])

    def drive_two(limit):
        budget     = CBudget(limit)
        dispatcher = TickDispatcher({"a1.py": 3, "a2.py": 1,
                                     "b1.py": 2, "b2.py": 2,
                                     "on_entry": 1, "on_exit": 1})
        joined = run_plan({"a": (plan_of("a"), "true", "true"),
                           "b": (plan_of("b"), "true", "true")})
        asyncio.run(CWorkflowScheduler(lambda node: dispatcher,
                                       budget=budget).run(joined))
        print("TRACE")
        for line in dispatcher.trace_list:
            print("    %s" % line)
        print("    most standing at once: %d   budget peak: %d"
              % (dispatcher.standing_max_n, budget.peak))

    banner("one job, two directories in one plan")
    drive_two(1)
    banner("two jobs, two directories in one plan")
    drive_two(2)
    banner("a budget below one: refused")
    try:
        CBudget(0)
    except AssertionError as error:
        print("REFUSED: %s" % error)


def test_tool_jobs():
    """RETURN: None. See the head of this file."""
    class DeployDispatcher(TickDispatcher):
        """The same; it knows a deploy."""
        run_deploy = TickDispatcher.run_build

    def test(file, tool_tuple=(), choice=None):
        """RETURN: CTask, a test that needs 'tool_tuple'."""
        return CTask.test(file, choice, unit_tuple=tool_tuple)

    def served(app, *name_tuple):
        """RETURN: list of CPlanLink, the deploy of 'app' serves them."""
        return [CPlanLink(E_LinkKind.SUPPORTS, "deploy[%s]" % app, name)
                for name in name_tuple]

    def after(before, name):
        """RETURN: CPlanLink, 'name' waits for 'before'."""
        return CPlanLink(E_LinkKind.ORDERING, before, name)

    def drive_jobs(title, limit_db, node_list, link_list, tick_db):
        """RETURN: None. The plan run at four jobs of this host, its trace."""
        banner(title)
        dispatcher = DeployDispatcher(tick_db)
        joined = run_plan({"d": (CTestPlan(node_list, link_list), None, None)})
        for app, between, tool in conflict_list(limit_db, joined):
            print("ONE DEPLOY CANNOT SERVE %s: %s needs '%s' in between"
                  % (app, between, tool))
        if conflict_list(limit_db, joined): return
        asyncio.run(CWorkflowScheduler(
            lambda node: dispatcher, budget=4,
            tool_jobs=tool_jobs_of(limit_db, joined)).run(joined))
        for line in dispatcher.trace_list: print("    %s" % line)

    two = [test("a.py", ("b",)), test("b.py", ("b",)), test("free.py")]
    drive_jobs("one job", {"b": 1}, two, [], {"a.py": 2, "free.py": 6})
    drive_jobs("two jobs", {"b": 2}, two, [], {"a.py": 2, "free.py": 6})
    app = [CTask.deploy("a.py"), test("a.py", ("b",), "1"),
           test("a.py", ("b",), "2"), test("other.py", ("b",)),
           test("slow.py")]
    drive_jobs("a deploy: alone to the last test, two jobs or not", {"b": 2},
               app, served("a.py", "a.py 1", "a.py 2"),
               {"a.py 1": 3, "slow.py": 2})
    drive_jobs("it waits for what its tests wait for", {"b": 1}, app,
               served("a.py", "a.py 1", "a.py 2") + [after("slow.py", "a.py 2")],
               {"slow.py": 4})

    def crossed(tool):
        """RETURN: (list, list), the tasks and links of two applications of
        which each waits for a test of the other; 'tool' is that of d.py."""
        return ([CTask.deploy("c.py"), test("c.py", ("b",), "1"),
                 test("c.py", ("b",), "2"), CTask.deploy("d.py"),
                 test("d.py", (tool,), "1"), test("d.py", (tool,), "2")],
                served("c.py", "c.py 1", "c.py 2")
                + served("d.py", "d.py 1", "d.py 2")
                + [after("d.py 1", "c.py 2"), after("c.py 1", "d.py 2")])
    drive_jobs("two applications wait for each other, two tools",
               {"b": 1, "l": 1}, *crossed("l"), {})
    drive_jobs("the same, one tool", {"b": 1}, *crossed("b"), {})


if __name__ == "__main__":
    HwutRunner(sys.argv,
               "Scheduler: the plan executed, trace and report;", {
        "parallel":  test_parallel,
        "ordering":  test_ordering,
        "exclusion": test_exclusion,
        "build":     test_build,
        "session":   test_session,
        "frame":     test_frame,
        "misdep":    test_misdep,
        "workers":   test_workers,
        "budget":    test_budget,
        "rank":      test_rank,
        "withdrawn": test_withdrawn,
        "chunk":     test_chunk,
        "tool-jobs": test_tool_jobs,
    }).run()
