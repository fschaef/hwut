"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE OUTER FACE (O-1) --

    orchestrate(root, wish, ...)  -> CTreePlan          determination
    orchestrator(root, wish, ...) -> asyncio.Queue      the run

'orchestrator' explores the tree, determines the plans, and sets a
CTreeScheduler running as an asyncio task; the queue carries the
report stream of 'vocabulary.py' and one 'None' after 'tree-done'
closes it. The caller reads the queue; the summary is a fold over it
(summary.py); nothing else is returned -- one truth, one carrier
(O-4).

CTreeScheduler joins the directories' plans into ONE run plan
('plan/run_plan.py'; spec/49, U-46) and runs it through ONE workflow
scheduler under one host-global budget (O-11, O-12). The STRATEGY
(E_RunStrategy) is the run plan's: its ranks and, under 'linear', its
injected links; the scheduler asks nobody. A directory is a unit of
test design (U-44): each is a CDirectoryWork -- what is the
directory's: its report, its dispatcher, its lock, its 'dir-begun' and
'dir-done'. It BEGINS when the first of its tasks is about to start and
ENDS when its last task stands terminal; between them it translates
what the scheduler notifies into the directory's events. Everything
that leads to the executability of a test is the test: a [MISDEP] node
and an UNSUPPORTED node each get their 'run-ended', verdict and cause
named (O-3).
______________________________________________________________________________
"""
from hwut.auxiliary.shown_path import shown_path
import asyncio
import os
import re
from dataclasses import dataclass, replace
from datetime    import datetime, timezone

from ...bookkeeper.api       import Bookkeeper, DirectoryBusy, standing_book_path
from ....auxiliary.directory_mutex import busy_text
from ....auxiliary.command import system_variant
from .                       import directory_script
from ..exploration.task_list_query import dir_wanted_f
from ..exploration.tree_explorer   import (explore_tree, GATE_RUN,
                                           test_directory_name_tuple)
from ..plan.bubble                 import (NOT_RUN, RUN, platform_of,
                                           CONFIGURATION_OPENER,
                                           PlatformRefused, _specified,
                                           candidate_tuple,
                                           application_platform,
                                           case_refusal, case_required_tuple,
                                           configuration_refusal_f,
                                           configuration_text, decider,
                                           decision_tuple, missing_text,
                                           owner_of, PlatformMissing,
                                           requiring_conf_name,
                                           tool_absent_refusal_f,
                                           unexplained_case_tuple,
                                           unoffered_tuple)
from ..exploration.tree_explorer   import ascended_spec, root_conf_directory
from hwut.auxiliary.no_entry       import TOOLS_FILE_NAME
from ..plan.determine              import OUTSIDE_WISH
from ...                           import platforms
from ...platforms                  import E_PlatformStage
from ..plan.form                   import (CTask,
                                           PLATFORM_STEP_KIND_SET)
from .dispatcher                   import PlatformStepDispatcher
from ..plan.wish                   import unrequired_platform_note_tuple
from ..plan.label                  import parse_expression, selects_below_f
from ..plan.form                   import E_TaskKind
from ..plan.confinement            import (uncapped_refusal_f,
                                           start_note_tuple)
from ..plan.determine              import EMPTY_SELECTION_STR
from ..plan.tree                   import (determine_tree,
                                           NOT_ACCEPTED_REASON,
                                           UNACCEPTED_REASON)
from ..scheduler.budget            import CBudget
from ..plan.run_plan               import bound_db_of, run_plan_of
from ..scheduler.scheduler         import CRecord
from ..scheduler.state             import E_TaskState, FAILURE_SET
from ..scheduler.workflow          import CWorkflowScheduler
from .strategy                     import E_RunStrategy
from ...bookkeeper.traces import duration_db_of
from ...protocol.vocabulary        import event


#  E_TaskState x kind -> the verdict word (O-3). ENDED_BAD names the
#  kind's own breaking; the rest name themselves.
def _verdict(state, task_kind):
    """
    RETURN: str, the verdict word of the vocabulary for a node of that
            kind ending in that state.
    """
    match state:
        case E_TaskState.ENDED_GOOD:  return "ok"
        case E_TaskState.UNSUPPORTED: return "unsupported"
        case E_TaskState.MISDEP:      return "misdep"
        case _:
            return {E_TaskKind.TEST:    "test-failed",
                    E_TaskKind.BUILD:   "build-failed",
                    E_TaskKind.DEPLOY:  "deploy-failed"}[task_kind]


#  WHAT THE PLATFORM COULD NOT PROVIDE (ruled 2026-12-08; run O-43): the
#  report -> the platform failure's name and what it says. Never booked.
PROVISION_SET = {
    "interpreter-not-found": ("NOT PROVIDED",
                              "an interpreter or program not to be called"),
    #  ruled 2026-12-09: "disk-short, c'est clairement une erreur de
    #  plateforme".
    "disk-short":            ("NOT PROVIDED", "no room on the disk"),
    #  ruled 2026-12-10: a tool its platform declares and does not hold
    #  "is a platform setup error ... even in local ... not booked /
    #  skipped" -- on every platform alike (run O-55).
    "tool-not-provided":     ("NOT PROVIDED",
                              "a declared tool its probe finds missing"),
}


#  WHERE A RECORD GOES INSTEAD OF THE BOOK: None books here; a remote
#  host's daemon sets a callable '(directory, record)' that sends it home
#  (spec/50 s.9, U-37).
RECORD_SINK = None
#  THE PLATFORM THIS hwut IS THE DAEMON OF (spec/50 s.9): None on the near
#  side. On the far side the cases bound to it run as on 'local', and
#  every other case is the near side's -- outside this wish.
HOST_SELF = None


def _utc_now():
    """RETURN: str, the current UTC instant, millisecond resolution,
    ISO-8601 -- fine enough for the event line's two decimals
    (O-23); a consumer that wants seconds truncates."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


@dataclass(frozen=True, slots=True)
class CDirDone:
    """What one unit of directory work comes to."""
    good_f: bool        # frame good, no fault, no failed node
    fail_n: int         # how many of its nodes failed


class CDirectoryWork:
    """ONE test directory in the run (U-44): what is the directory's --
    its report, its dispatcher (bookkeeper, store, lock), its
    'dir-begun' and 'dir-done'.

        begin(emit)     the directory's report and 'dir-begun', the
                        cases terminal before anything runs, and the
                        dispatcher made -- when the first of its tasks
                        is about to start (spec/49 C-10, C-11).
        notify(...)     what the scheduler says of one of its tasks,
                        translated into the directory's events.
        end(emit)       the dispatcher closed, its notices, 'dir-done'
                        -- when its last task stands terminal.

    The scheduler knows no directory (U-47); CTreeScheduler routes by a
    task's 'directory' field."""

    def __init__(self, root, entry, dispatcher_factory, node_tuple=()):
        """
        RETURN: CDirectoryWork for 'entry' below the absolute 'root'.

        'node_tuple'  the directory's tasks in the run plan, FRAME tasks
                      included; empty where the run plan holds none.
        """
        self.root               = root
        self.entry              = entry
        self.dispatcher_factory = dispatcher_factory
        self.dispatcher         = None
        #  THE DIRECTORY'S BOOKKEEPER AND ITS LOCK ARE THE ORCHESTRATOR'S
        #  (spec/49 section 7; U-37, U-42): held from the directory's
        #  first task to its last; the dispatcher is handed the
        #  bookkeeper and writes no book.
        self.bookkeeper         = None
        self.lock               = None
        self.emit               = None
        self.begun_f            = False
        #  THE DOOR DID NOT OPEN, or the dispatcher broke: said as a
        #  fault; the directory's remaining tasks are withdrawn.
        self.broken_f           = False
        self.done               = None      # CDirDone, once ended
        #  WHAT STILL HAS TO END before the directory is done, and what
        #  failed: [MISDEP] tasks are terminal from the start. A FRAME
        #  task is no verdict (2026-10-17) and fails nothing.
        self.open_n   = sum(1 for node in node_tuple if not node.misdep_f)
        #  'skip_f(node)': True where a case is to be skipped unbooked --
        #  its platform no longer functional; the tree scheduler sets it.
        self.skip_f      = lambda node, cause=None: False
        #  A CASE LEFT UNSUPPORTED BY A BROKEN BUILD OR DEPLOY (ruled
        #  2026-12-08 (a); plan/50 PF-4d): booked FAILED -- or, where
        #  '--lenient' names that stage, not executed: no line, no
        #  booking, counted in 'unrun_n'. 'cause_kind_of(key)' answers
        #  the E_TaskKind of the task 'key'; the tree scheduler sets it.
        self.cause_kind_of = lambda cause: None
        self.lenient_set   = frozenset()
        #  set by the tree scheduler: the run ended at its first failure
        self.abort_f       = False
        self.begun_set     = set()        # tasks whose START was said
        self.unrun_n       = 0
        #  WHAT THE PLATFORM COULD NOT PROVIDE (ruled 2026-12-08; run
        #  O-43; no exit status says it, intend/56): an interpreter or
        #  program not to be called, no room on the disk. The case is
        #  skipped, unbooked; 'provision_note(node, report, detail)' --
        #  set by the tree scheduler -- counts it for the platform's NOTE.
        #  A deploy the platform could not provide for leaves its cases
        #  so too ('unreached_db': its name -> its report).
        self.provision_note = lambda node, report, detail, platform=None: \
                              None
        self.node_of        = lambda cause: None
        self.unreached_db   = {}
        self.state_db = {node.name(): E_TaskState.MISDEP
                         for node in node_tuple if node.misdep_f}
        self.before_tuple = ()

    @property
    def directory(self):
        """RETURN: str, the root-relative directory."""
        return self.entry.directory

    def runnable_f(self):
        """
        RETURN: bool, True where the run plan holds a task of this
                directory that can still start: the directory begins
                with it. False where nothing of it will ever run -- its
                events go out at the run's start (spec/49 C-12).
        """
        return self.open_n > 0

    def begin(self, emit):
        """
        RETURN: None. The directory's report went through
                'emit(kind, **field_db)': faults, reports, refusals,
                'dir-begun', and a 'run-ended' for every case that is
                terminal before anything runs; the dispatcher stands
                where a task of the directory can run.

        Raises what the dispatcher's construction raises (a held lock);
        the caller turns that into 'fault' + 'dir-done'.
        """
        self.emit    = emit
        self.begun_f = True
        entry     = self.entry
        directory = entry.directory
        #  A SPECIFICATION THAT DOES NOT PARSE IS A FAILING TEST, not
        #  merely a fault beside the run. The application named by
        #  the fault never became a node -- it could not be
        #  determined -- so it is reported here, terminal before
        #  anything runs, exactly as a [MISDEP] node is: the same law
        #  that makes a failed BUILD a test result rather than a
        #  suite-aborting precondition. Without this the directory
        #  says '0 of 1 ok' and the broken application is invisible
        #  in the count.
        for fault in entry.fault_tuple:
            emit("fault", directory=directory, text=str(fault))
        unstood, aside = selected_unstood(self.root, entry)
        #  ANOTHER TEST'S ORPHAN IN A RUN THAT DID NOT SELECT IT (B-28):
        #  said, not counted -- it fails where its test is selected.
        for name, _verdict in aside:
            emit("warning", text="NOTE  %s: %s in the book, no such %s "
                 "-- not selected here; it fails where its test runs"
                 % (directory, name,
                    "choice" if " " in name else "test"))
        #  NOT RUN ON THIS SYSTEM, AND SAID SO (intend/59 N-26): the
        #  author's word in the directory's '@OS.<SYSTEM> { skip }'.
        if entry.system_skipped_n:
            emit("warning", text="NOTE  %s: %i case(s) not run on this "
                 "system -- '@%s { skip }' in hwut.conf"
                 % (directory, entry.system_skipped_n,
                    system_variant() or "OS"))
        for report in entry.report_tuple:
            #  NOT EMPTY WHERE THE BOOK ANSWERS: a test or choice the book
            #  records and the tree no longer declares is a case of the
            #  selection -- it fails, and is shown (2026-10-19, "the
            #  selection is not empty, but fail is true").
            if str(report) == EMPTY_SELECTION_STR and unstood: continue
            emit("report", directory=directory, text=str(report))
        #  NOT RUN, AND SAID SO (E-41): exploration's refusals, one
        #  event each, collected by the display into the closing REFUSED
        #  block. None is a node of the plan and none is counted.
        #  A CASE WHOSE NOMINAL CANNOT SERVE IS NOT RUN EITHER, and it
        #  FAILS, counted, below: no GOOD file (display D-32), and a GOOD
        #  carrying '##! unaccepted' (O-25) -- 'unaccepted [FAIL]'.
        no_good_tuple    = no_good_file_tuple(entry.refused_tuple)
        unaccepted_tuple = unaccepted_tuple_of(entry.refused_tuple)
        #  A CAP NOBODY CAN WATCH HERE IS A FAILURE (ruled 2026-10-17,
        #  services E-159): the test states a promise this machine cannot
        #  keep, unacknowledged -- not run, counted, the remedy beside it.
        uncapped_db = {name: reason for name, reason in entry.refused_tuple
                       if uncapped_refusal_f(reason)}
        #  A PLATFORM LACKING WHAT IT DECLARES (run O-55): the case is
        #  skipped, never booked, the NOTE naming the reason.
        absent_db = {name: reason for name, reason in entry.refused_tuple
                     if tool_absent_refusal_f(reason)}
        for name, reason in entry.refused_tuple:
            if name in no_good_tuple or name in unaccepted_tuple \
               or name in uncapped_db or name in absent_db: continue
            emit("refused", directory=directory, task=name, text=reason)
        #  SILENT, NOT REFUSED (X-SILENT): a candidate carrying no
        #  'hwut { }' and named under no 'apps'. Ordinary -- a helper,
        #  a log -- so it is no fault and no refusal; the display says
        #  so ONCE at the end, lest a test that stopped being seen
        #  vanish without a word.
        for name in entry.app_set.silent_tuple:
            emit("silent", directory=directory, task=name)
        #  NO TEST IN A TEST DIRECTORY (2026-12-01, r-10j, D-81): the
        #  cause stood nowhere -- '[FAIL] 0/0' or '[OK] 0/0' and no word.
        untested = untested_text(directory, entry)
        if untested is not None:
            emit("untested", directory=directory, text=untested)
        emit("dir-begun", directory=directory,
             task_n=len(entry.plan) + len(unstood) + len(no_good_tuple)
                    + len(unaccepted_tuple) + len(uncapped_db)
                    + len(absent_db))
        #  THE BOOK DOCUMENTS WHAT TESTS EXIST, and a test it records
        #  that no longer stands is a FAILING TEST, not a silence: the
        #  documentation and the tree disagree, and only a person can
        #  say which of the two is wrong. Reported exactly as a broken
        #  specification is -- terminal before anything runs, counted,
        #  and named in HINTS.
        for name, verdict in unstood:
            emit("run-ended", directory=directory, task=name,
                 task_kind="TEST", good=False, verdict=verdict)
        for name in no_good_tuple:
            emit("run-ended", directory=directory, task=name,
                 task_kind="TEST", good=False, verdict="no-good-file")
        for name in unaccepted_tuple:
            emit("run-ended", directory=directory, task=name,
                 task_kind="TEST", good=False, verdict="unaccepted")
        for name, reason in uncapped_db.items():
            emit("run-ended", directory=directory, task=name,
                 task_kind="TEST", good=False, verdict="uncapped",
                 detail=reason)
        #  A TOOL ITS PLATFORM DECLARES AND DOES NOT HOLD (O-55): the
        #  platform's, not the test's -- skipped, never booked, counted
        #  under its platform's NOTE.
        for name, reason in absent_db.items():
            self.provision_note(None, "tool-not-provided", reason,
                                platform=_absent_platform(reason))
            emit("run-ended", directory=directory, task=name,
                 task_kind="TEST", good=False, verdict="skipped",
                 report="tool-not-provided", skipped=True)

        #  [MISDEP] nodes are terminal before anything runs (P-6):
        #  their 'run-ended' comes first, verdict named.
        for node in entry.plan:
            if not node.misdep_f: continue
            emit("run-ended", directory=directory, task=node.name(),
                 task_kind=node.kind.name, good=False,
                 verdict="misdep")

        self.before_tuple = (unstood, no_good_tuple, uncapped_db,
                             unaccepted_tuple, absent_db)
        path  = os.path.normpath(os.path.join(self.root, directory))
        maker = getattr(self.dispatcher_factory, "bookkeeper_of", None)
        if maker is None:
            #  A FACTORY THAT OFFERS NO BOOKKEEPER (a test's double, the
            #  coverage run) keeps whatever it keeps itself.
            dispatcher = self.dispatcher_factory(path, entry)
        else:
            self.bookkeeper = maker(path, entry)
            lock = self.bookkeeper.held()
            try:
                lock.__enter__()
            except DirectoryBusy as busy:
                raise DirectoryBusy(busy_text(path, busy))
            self.lock  = lock
            dispatcher = self.dispatcher_factory(
                             path, entry, bookkeeper=self.bookkeeper)
        #  THE HELPERS AROUND EACH TEST RUN (B-17) speak as the frame
        #  does: a FRAME line in the flow, a NOTE at the end.
        dispatcher.frame_emit = lambda role, exit, command: emit(
            "frame", directory=directory, role=role, good=False,
            command=command, exit=exit)
        self.dispatcher = dispatcher

    def dispatcher_of(self, node):
        """
        RETURN: I_Dispatcher, the dispatcher of the chunk that is the
                task 'node' (spec/49 W-3): what the directory's workshop
                makes for it ('for_chunk'); the workshop itself where it
                makes none -- a test's double.
        """
        for_chunk = getattr(self.dispatcher, "for_chunk", None)
        if for_chunk is None: return self.dispatcher
        return for_chunk((node,))

    def notify(self, kind, node, state=None, cause=None, record=None):
        """
        RETURN: bool | None, True where the task was said FAILED -- a
                'run-ended' or 'frame' that is not good, not skipped;
                None, else. What the scheduler said of one task of this
                directory went out as the directory's events:

            'started'    'run-begun'; a FRAME task says nothing
            'ended'      'run-ended', verdict and cause named, report,
                         detail and label read off the task's CRecord;
                         a FRAME task says 'frame', as it always did
                         (C-7)
            'withdrawn'  nothing: the fault that withdrew it is said by
                         whoever saw it

        and the directory's own count of what is still open.
        """
        emit       = self.emit
        directory  = self.entry.directory
        if kind == "started":
            if node.kind is E_TaskKind.FRAME: return
            self.begun_set.add(node.name())
            emit("run-begun", directory=directory,
                 task=node.name(), task_kind=node.kind.name)
            return
        self.open_n -= 1
        if kind == "withdrawn":
            #  A TASK STOPPED WHERE THE RUN ENDED AT ITS FIRST FAILURE
            #  (run O-70): its START is closed 'END ... [SKIP]' (O-44).
            if self.abort_f and node.kind is not E_TaskKind.FRAME \
               and node.name() in self.begun_set:
                emit("run-ended", directory=directory,
                     task=node.name(), task_kind=node.kind.name,
                     good=False, verdict="skipped", skipped=True)
            return
        #  A CASE OF A PLATFORM NO LONGER FUNCTIONAL (spec/50 section 6;
        #  ruled 2026-12-08: "skipped, no entry in the book"): no
        #  verdict, no booking, no line -- the platform's NOTE counts it.
        if node.kind is not E_TaskKind.FRAME and self.skip_f(node, cause):
            #  A CASE THAT RAN, its platform gone since: its START is
            #  closed 'END ... [SKIP]' (O-44).
            if node.kind is E_TaskKind.TEST \
               and state in (E_TaskState.ENDED_BAD, E_TaskState.ENDED_GOOD):
                self.emit("run-ended", directory=self.entry.directory,
                          task=node.name(), task_kind=node.kind.name,
                          good=False, verdict="skipped", report=None,
                          skipped=True)
            return
        #  A PROVISION ERROR IS THE PLATFORM'S (O-43): no verdict, no
        #  booking, no line.
        report_said = None if record is None else record.report
        if state is E_TaskState.ENDED_BAD and report_said in PROVISION_SET \
           and node.kind in (E_TaskKind.TEST, E_TaskKind.DEPLOY):
            if node.kind is E_TaskKind.DEPLOY:
                self.unreached_db[node.name()] = report_said
            self.provision_note(node, report_said, record.detail)
            #  ITS START IS CLOSED: 'END ... <its word> [SKIP]' (O-44).
            self.emit("run-ended", directory=self.entry.directory,
                      task=node.name(), task_kind=node.kind.name,
                      good=False, verdict="skipped", report=report_said,
                      skipped=True)
            return
        if cause is not None and state is E_TaskState.UNSUPPORTED \
           and node.kind is E_TaskKind.TEST:
            breaker = self.node_of(cause)
            if breaker is not None and breaker.name() in self.unreached_db:
                self.provision_note(node,
                                    self.unreached_db[breaker.name()], None)
                return
        if node.kind in (E_TaskKind.TEST, E_TaskKind.DEPLOY) \
           and cause is not None and state is E_TaskState.UNSUPPORTED:
            breaker = self.cause_kind_of(cause)
            if breaker in (E_TaskKind.BUILD, E_TaskKind.DEPLOY):
                stage = breaker.name.lower()
                #  NOT EXECUTED: the case, and a deploy the build never
                #  fed -- neither said; the case alone counted.
                if stage in self.lenient_set:
                    if node.kind is E_TaskKind.TEST: self.unrun_n += 1
                    return
                if node.kind is E_TaskKind.TEST \
                   and self.bookkeeper is not None:
                    self.bookkeeper.note_unbuilt(node.file, node.choice,
                                                 "%s-failed" % stage)
        if node.kind is E_TaskKind.FRAME:
            good_f = state is E_TaskState.ENDED_GOOD
            extra  = {}
            if not good_f:
                extra["command"] = directory_script.shown(node.command or "")
                extra["exit"] = (record.exit if record is not None
                                 else None) or "failed"
            emit("frame", directory=directory, role=node.role,
                 good=good_f, **extra)
            return not good_f or None
        if state in FAILURE_SET: self.state_db[node.name()] = state
        if node.kind is E_TaskKind.TEST and not self._booked_f(record):
            return
        #  THE CAUSE: a task of this directory (law x), or a platform's
        #  step, which serves the tree and is named alone (spec/50 s.4).
        extra = {} if cause is None \
                else {"cause": cause if isinstance(cause, str) else cause[1]}
        #  WHAT THE DISPATCHER SAID BESIDE THE VERDICT travels on the
        #  record (W-3). A TASK THAT NEVER RAN has no record, and the
        #  directory's workshop may still have a word for it: the
        #  coverage run labels a case whose build broke (MEASURED
        #  2026-12-07: 'test-cov_run.py stage' lost its '[ ]' when only
        #  the record was read).
        if record is None:
            record = _said_of(self.dispatcher, node)
        report = record.report
        if report is not None: extra["report"] = report
        detail = record.detail
        if detail is not None: extra["detail"] = detail
        #  THE COVERAGE RUN'S LABEL (coverage D-48); a test run has none.
        label  = record.label
        if label is not None:
            extra["book"]     = label[0] or ""
            extra["deviates"] = label[1]
        good_f  = state is E_TaskState.ENDED_GOOD
        verdict = _verdict(state, node.kind)
        if not good_f and report == "test-app-launch-failed":
            verdict = "launch-failed"
        #  BY ITS NAME (C-9, O-25): the nominal carries lines
        #  nobody decided; the verdict says 'unaccepted'.
        if not good_f and report == "unaccepted":
            verdict = "unaccepted"
        emit("run-ended", directory=directory,
             task=node.name(), task_kind=node.kind.name,
             good=good_f, verdict=verdict, **extra)
        #  ONE LINE PER EXTRA FILE (run O-64), under the case's.
        for file, comparator, file_good_f in file_verdict_tuple(record):
            emit("file-ended", directory=directory, task=node.name(),
                 file=file, comparator=comparator, good=file_good_f)
        return not good_f or None

    def _booked_f(self, record):
        """
        RETURN: bool, True where the test run of 'record' stands in the
                book as far as the book is owed anything: booked through
                the directory's bookkeeper, its NOTE (a case the
                register did not know, E-41) among the directory's
                notices.
                False where the booking RAISED: said as the directory's
                fault ('broke').

        A task that never ran (UNSUPPORTED: no record) and a dispatcher
        that keeps its own book owe nothing.
        """
        if record is None or record.booking is None: return True
        #  ON A REMOTE HOST the daemon books nothing: the record goes home
        #  to be booked there (spec/50 s.9; U-37).
        if RECORD_SINK is not None:
            RECORD_SINK(self.entry.directory, record)
            return True
        try:
            notice = record.booking(self.bookkeeper)
            if notice is not None:
                self.dispatcher.notice_list.append(notice)
        except Exception as error:                      # noqa: BLE001
            self.broke(error)
            return False
        return True

    def _released(self):
        """RETURN: None. The directory's lock let go of, where this
        unit holds one."""
        if self.lock is None: return
        self.lock.__exit__(None, None, None)
        self.lock = None

    def broke(self, error):
        """
        RETURN: None. The directory's dispatcher RAISED, or its door
                did not open: said as a 'fault'; the directory is bad
                and its remaining tasks are withdrawn.
        """
        self.broken_f = True
        self.emit("fault", directory=self.entry.directory,
                  text="%s: %s" % (type(error).__name__, error))

    async def end(self):
        """
        RETURN: CDirDone, the directory's outcome, kept in 'done': the
                dispatcher closed, its notices and 'dir-done' emitted.

        A BROKEN directory answers 'good_f=False, fail_n=0': the
        breakage was a 'fault', the tree runs on.
        """
        emit       = self.emit
        directory  = self.entry.directory
        dispatcher = self.dispatcher
        if self.broken_f:
            #  WHAT THE DISPATCHER HOLDS IS LET GO OF (its lock) even
            #  though it broke; a close that breaks too is one fault more.
            close = getattr(dispatcher, "close", None)
            if close is not None:
                try:
                    await close()
                except Exception as error:              # noqa: BLE001
                    emit("fault", directory=directory,
                         text="%s: %s" % (type(error).__name__, error))
            self._released()
            emit("dir-done", directory=directory, good=False, fail_db={})
            self.done = CDirDone(False, 0)
            return self.done
        close  = getattr(dispatcher, "close", None)
        if close is not None: await close()
        self._released()
        #  BROUGHT TO ATTENTION (E-41): a test that ran on a nominal's
        #  word and had no register entry got one; the run says so.
        for text in getattr(dispatcher, "notice_list", ()):
            emit("report", directory=directory, text=text)
        unstood, no_good_tuple, uncapped_db, unaccepted_tuple, absent_db \
            = self.before_tuple
        fail_db = {name: state.name for name, state
                   in sorted(self.state_db.items())}
        good_f  = not fail_db and not self.entry.fault_tuple \
                  and not unstood and not no_good_tuple and not uncapped_db \
                  and not unaccepted_tuple
        emit("dir-done", directory=directory, good=good_f,
             fail_db=fail_db)
        self.done = CDirDone(good_f, len(fail_db))
        return self.done


class CTreeScheduler:
    """Executes a CTreePlan -- its directories' plans joined into ONE
    run plan, run through one workflow scheduler under one budget --
    emitting the report stream into a queue."""

    def __init__(self, dispatcher_factory, worker_max_n=None,
                 clock=None, strategy=None, lenient_set=frozenset(),
                 argv=None, abort_on_fail_f=False):
        """
        RETURN: CTreeScheduler, ready to run a tree plan.

        'dispatcher_factory'  takes the ABSOLUTE directory path and
                              the directory's CTreePlanEntry, and
                              answers the I_Dispatcher for its work --
                              made above, handed down. A double may
                              ignore the entry.
        'worker_max_n'        the HOST-GLOBAL bound on work standing
                              at once, across every directory; 'None'
                              is no bound.
        'clock'               answers the 'when' string of an event;
                              the UTC instant where none is given. A
                              parameter so that a test may state the
                              clock.
        'strategy'            the E_RunStrategy of the run plan;
                              LINEAR where none is given: one flow, the
                              tree's own order, no trace read.
        'lenient_set'         the stages ('build', 'deploy') whose
                              failure leaves its cases NOT EXECUTED --
                              unbooked, counted as skipped, the run
                              INCOMPLETE -- instead of booked FAILED
                              (spec/50 D-9; plan/50 PF-4d).
        'abort_on_fail_f'     True: the FIRST task that ends FAILED ends
                              the run -- what runs is stopped, what
                              waits is not started, neither booked; a
                              'warning' says so where it happens,
                              'tree-done' counts them ('aborted_n';
                              run O-70).
        """
        self.abort_on_fail_f    = bool(abort_on_fail_f)
        self.lenient_set        = frozenset(lenient_set)
        #  THE NEAR RUN'S OWN COMMAND LINE, handed to a remote host's
        #  daemon with its part (spec/50 s.9).
        self.argv               = tuple(argv or ())
        self.dispatcher_factory = dispatcher_factory
        self.worker_max_n       = worker_max_n
        self.clock              = clock or _utc_now
        self.strategy           = strategy or E_RunStrategy.LINEAR

    async def run(self, tree_plan, queue):
        """
        RETURN: None. Runs the run plan of 'tree_plan' under the
                budget; the report stream goes into 'queue'; one 'None'
                after 'tree-done' closes it.

        THE PLATFORMS OF THE RUN are walked by their steps, tasks of the
        run plan (spec/50 section 4); one still ACTIVE on the way out --
        a signal, a fault -- is shut down here (E-55).

        A RUN THAT RAISES STILL ENDS ITS STREAM (plan/50 P-6): the error
        is said as a 'fault' -- its type, its text, where it was raised
        -- the traceback goes to stderr, and a 'tree-done' that is not
        good and the closing None follow, so the face reading the queue
        ends instead of waiting for ever.
        """
        try:
            await self._run(tree_plan, queue)
        except Exception as error:                      # noqa: BLE001
            import traceback
            traceback.print_exc()
            frame = traceback.extract_tb(error.__traceback__)[-1]
            queue.put_nowait(event(
                "fault", self.clock(), directory=".",
                text="hwut's run broke off: %s: %s (%s:%i) -- a defect of "
                     "hwut; the traceback stands on stderr"
                     % (type(error).__name__, error,
                        os.path.basename(frame.filename), frame.lineno)))
            queue.put_nowait(event("tree-done", self.clock(), good=False,
                                   fail_n=0))
            queue.put_nowait(None)
        finally:
            for platform in tree_plan.platform_tuple:
                if platform.stage is E_PlatformStage.ACTIVE:
                    platform.shutdown()

    async def _host_part(self, part, tree_plan, emit):
        """
        RETURN: (bool, int, int), the part of a remote host carried out:
                good, its failed cases, its skipped cases.

        THE HOST'S STEPS walked here, one after the other (spec/50 s.9):
        check, setup, launch -- the daemon answers with its identity --,
        then the part: 'plan.run' with this run's command line; every
        case event of the far run is sent on into this stream as it
        comes, every record booked here; then shutdown. A step that
        fails is the platform's: the NOTE after RESULTS, exit 4, its
        cases not run, not booked.
        """
        name, host, test_tuple = part
        loop = asyncio.get_running_loop()
        record_list = []
        count = {"fail": 0, "skip": 0, "good": True}
        entry_db = {entry.directory: entry for entry in tree_plan}

        def failed(step, result, extra_text=""):
            emit("platform-failed", name=name, step=step,
                 failure=result.failure.value if result.failure else "FAILED",
                 text="%s; %i application(s) not run, not booked%s"
                      % (result.remedy or "no reason given",
                         len(test_tuple), extra_text))
            return (True, 0, 0)

        def on_message(message):
            kind = message.get("kind")
            if kind == "run.event":
                event_db = dict(message.get("event") or {})
                if event_db.get("kind") == "tree-done":
                    count["fail"] += int(event_db.get("fail_n") or 0)
                    count["skip"] += int(event_db.get("skip_n") or 0)
                    count["good"] &= bool(event_db.get("good"))
                    return
                if event_db.get("kind") not in HOST_FORWARD_KIND_SET: return
                loop.call_soon_threadsafe(queue_put, event_db)
            elif kind == "platform.record":
                #  BOOKED WHEN THE PART HAS ENDED (O-48 amended): the far
                #  side holds the directory's lock while it runs there.
                record_list.append(message)

        def queue_put(event_db):
            self.queue.put_nowait(event_db)

        def book(message):
            from ....services.lib.run.daemon import outcome_of
            from .dispatcher import _booking, bookkeeper_of
            try:
                outcome = outcome_of(message)
            except Exception as error:                  # noqa: BLE001
                #  DATA COMING BACK IS UNTRUSTED (U-32): a record that may
                #  not be read is the host's failure -- never built here.
                emit("platform-failed", name=name, step="active",
                     failure="NOT FUNCTIONAL",
                     text="host '%s' sent a record of '%s' that may not be "
                          "read (%s); not booked"
                          % (name, message.get("test"), error))
                return
            entry   = entry_db.get(message.get("directory"))
            if outcome is None or entry is None: return
            path = os.path.normpath(os.path.join(tree_plan.root,
                                                 entry.directory))
            try:
                _booking(bookkeeper_of(path, entry), outcome,
                         message.get("test"), message.get("choice"))
            except Exception as error:                  # noqa: BLE001
                emit("fault", directory=entry.directory,
                     text="the record of '%s' from host '%s' was not "
                          "booked: %s" % (message.get("test"), name, error))

        #  ITS CHECK, FIRST (run O-59): not available, the part is the
        #  platform's -- not run, not booked, the NOTE, exit 4.
        result = await loop.run_in_executor(None, host.check)
        if not result.good_f: return failed("check", result)
        result = await loop.run_in_executor(None, host.setup)
        if not result.good_f: return failed("setup", result)
        result = await loop.run_in_executor(None, host.launch, 1)
        if not result.good_f: return failed("launch", result)
        try:
            result = await loop.run_in_executor(
                         None, host.run_part, self.argv,
                         os.path.abspath(tree_plan.root), on_message)
            if not result.good_f: failed("active", result)
        finally:
            await loop.run_in_executor(None, host.shutdown, 1)
            for message in record_list: book(message)
        await asyncio.sleep(0)                 # the last forwards land
        return (count["good"], count["fail"], count["skip"])

    async def _run(self, tree_plan, queue):
        """RETURN: None. 'run' without its last word on the platforms."""
        self.queue = queue
        def emit(kind, **field_db):
            queue.put_nowait(event(kind, self.clock(), **field_db))

        #  THE WHOLE PLAN'S SIZE, counted exactly as each 'dir-begun'
        #  counts its own: what a progress display divides by.
        emit("tree-begun",
             directory_list=[entry.directory for entry in tree_plan]
                            + list(tree_plan.gone_tuple),
             task_n=sum(len(entry.plan)
                        + len(no_good_file_tuple(entry.refused_tuple))
                        + len(selected_unstood(tree_plan.root, entry)[0])
                        for entry in tree_plan)
                    + len(tree_plan.gone_tuple))
        for fault in tree_plan.fault_tuple:
            emit("fault", directory=".", text=str(fault))
        #  A FINDING THAT DECIDES NOTHING still belongs before the
        #  thing it is about: on the same road as a fault, one event
        #  each, before the first run.
        for text in tree_plan.warning_tuple:
            emit("warning", text=text)
        #  A BUBBLE NOT RUN HERE stands in the stream once, before the
        #  first run (spec/42 section 3); the fold counts nothing of it.
        for decision in tree_plan.not_run_tuple:
            emit("not-run", directory=decision.name,
                 platform=decision.platform, reason=decision.reason,
                 text=decision.text)
        #  THE PARTS OF THE REMOTE HOSTS run beside the near plan, each
        #  by its daemon; their cases end in this stream, booked here
        #  (spec/50 s.9; U-62, U-37).
        host_task_list = [asyncio.ensure_future(
                              self._host_part(part, tree_plan, emit))
                          for part in tree_plan.host_part_tuple]

        root = tree_plan.root
        plan = run_plan_of(
                   tree_plan, self.strategy,
                   lambda directory: duration_db_of(os.path.normpath(
                                         os.path.join(root, directory))))
        node_db = {}
        for node in plan:
            node_db.setdefault(node.directory, []).append(node)
        unit_db = {entry.directory:
                       CDirectoryWork(root, entry, self.dispatcher_factory,
                                      tuple(node_db.get(entry.directory,
                                                        ())))
                   for entry in tree_plan}
        ended_list = []                 # units whose last task ended

        def begun(unit):
            """RETURN: bool, True where the unit's door opened."""
            #  ITS BEGINNING MAY ALREADY SKIP CASES (a tool missing, O-55):
            #  the platform's NOTE must hear of them.
            unit.provision_note = provision_note
            try:
                unit.begin(emit)
                return True
            except Exception as error:                  # noqa: BLE001
                #  A HELD LOCK, A RAISING FACTORY: the directory is
                #  bad, the tree runs on (the old '_guarded').
                unit.broke(error)
                unit._released()
                emit("dir-done", directory=unit.directory,
                     good=False, fail_db={})
                unit.done = CDirDone(False, 0)
                return False

        #  THE PLATFORMS' STEPS (spec/50 section 4) serve the tree: their
        #  dispatcher is ready-made; a step that fails is said -- its
        #  tasks end UNSUPPORTED, each naming it.
        platform_db = {platform.name: platform
                       for platform in tree_plan.platform_tuple}
        step_dispatcher = PlatformStepDispatcher(
            platform_db, lambda line: emit("warning", text=line))

        def step_notify(kind, node, state=None, cause=None, record=None):
            """RETURN: None. A step that ended BAD: a CHECK, SETUP or
            LAUNCH leaves its platform's cases skipped, unbooked (ruled
            2026-12-08 (a), like NOT FUNCTIONAL; CHECK ruled 2026-12-11,
            run O-59) -- said with their count at the run's end; any
            other step (SHUTDOWN) said at once.
            Each is the console's NOTE after RESULTS (spec/50 s.6)."""
            if kind != "ended" or state is not E_TaskState.ENDED_BAD:
                return
            failure = (record.report if record else None) or "FAILED"
            remedy  = (record.detail if record else None) \
                      or "no reason given"
            log     = record.log if record else None
            if node.kind in (E_TaskKind.CHECK, E_TaskKind.SETUP,
                             E_TaskKind.LAUNCH):
                broken_db.setdefault(node.platform,
                                     [remedy, 0, failure,
                                      node.kind.name.lower(), log])
                return
            extra = {} if log is None else {"log": log}
            emit("platform-failed", name=node.platform,
                 step=node.kind.name.lower(), failure=failure, text=remedy,
                 **extra)

        #  A PLATFORM NO LONGER FUNCTIONAL (spec/50 section 6; ruled
        #  2026-12-08 (b)): asked where one of its cases failed; gone, the
        #  cases still waiting on it are withdrawn, those still running
        #  end unbooked -- SKIPPED, no entry in the book -- and one NOTE
        #  after RESULTS counts them.
        #  platform -> [remedy, skip n, failure, step, log]
        broken_db = {}
        #  platform -> {report: [skip n, first detail]} (O-43)
        provision_db = {}

        def provision_note(node, report, detail, platform=None):
            """RETURN: None. A case (or a deploy) the platform could not
            provide for, counted under its platform and report; a TEST
            alone counts as a skipped case. 'node' None: a case refused
            before the plan, its platform named by 'platform'."""
            name  = platform or (node.platform if node is not None
                                 else None) or "local"
            entry = provision_db.setdefault(name, {}) \
                                .setdefault(report, [0, detail])
            if entry[1] is None: entry[1] = detail
            if node is None or node.kind is E_TaskKind.TEST: entry[0] += 1
        live      = []                       # the workflow scheduler
        #  THE RUN ENDED AT ITS FIRST FAILURE ('--abort-on-first-fail',
        #  ruled 2026-12-16; run O-70): the task that failed, and the
        #  cases stopped or never started since.
        abort_db  = {"by": None, "skip_n": 0}

        def aborted(node):
            """RETURN: None. 'node' ended FAILED and the run is to end at
            its first failure: said once, where it happens; what runs is
            told to stop, what waits is withdrawn -- but a platform's
            SHUTDOWN, which still tidies up."""
            if not self.abort_on_fail_f or abort_db["by"] is not None:
                return
            abort_db["by"] = node.name()
            running_n = live[0].abort(
                keep=lambda target: target.kind is E_TaskKind.SHUTDOWN)
            emit("warning",
                 text="NOTE: '--abort-on-first-fail': '%s' in '%s' failed "
                      "-- the run ends here; %s."
                      % (node.name(), node.directory,
                         "nothing else was running" if running_n == 0
                         else "trying to stop %i running task(s) and "
                              "their processes" % running_n))

        def skipped_f(node, cause=None):
            """RETURN: bool, True where the task 'node' is to end
            skipped, unbooked -- its platform broken, or the step that
            left it unsupported a broken platform's -- counted then
            (a TEST alone counts)."""
            name = node.platform
            if name not in broken_db and isinstance(cause, str):
                name = platform_db.get(plan.node(cause).platform) \
                       and plan.node(cause).platform
            gone = broken_db.get(name)
            if gone is None: return False
            if node.kind is E_TaskKind.TEST: gone[1] += 1
            return True

        def probed(node, state):
            name = node.platform
            if node.kind is not E_TaskKind.TEST or name not in platform_db \
               or name in broken_db or state is not E_TaskState.ENDED_BAD:
                return
            platform = platform_db[name]
            if platform.stage is not E_PlatformStage.ACTIVE: return
            alive = platform.functional()
            if alive.good_f: return
            broken_db[name] = [alive.remedy, 0, alive.failure.value,
                               "active", None]
            launch = CTask.step(E_TaskKind.LAUNCH, name, 1).key()
            live[0].withdraw_supported(
                launch, keep=lambda target: target.kind is E_TaskKind.SHUTDOWN)

        def dispatcher_of(node):
            if node.kind in PLATFORM_STEP_KIND_SET: return step_dispatcher
            unit = unit_db[node.directory]
            if unit.broken_f: return None
            if not unit.begun_f and not begun(unit): return None
            return unit.dispatcher_of(node)

        def notify(kind, node, **field_db):
            if node.kind in PLATFORM_STEP_KIND_SET:
                step_notify(kind, node, **field_db)
                return
            unit = unit_db[node.directory]
            #  A TASK ENDED BEFORE ITS DIRECTORY'S FIRST TASK STARTED: left
            #  unsupported by a platform's step, which serves the tree
            #  (spec/50 section 4). The directory begins now, to say it.
            #  MEASURED (2026-12-08): 'emit' was None, the run raised, the
            #  face waited for ever.
            if abort_db["by"] is not None and kind == "withdrawn" \
               and not unit.begun_f and unit.done is None:
                #  THE RUN ENDED BEFORE THIS DIRECTORY BEGAN: it does not
                #  begin now to say nothing -- its cases are counted.
                if node.kind is E_TaskKind.TEST: abort_db["skip_n"] += 1
                unit.open_n -= 1
                if unit.open_n == 0: unit.done = CDirDone(True, 0)
                return
            if not unit.begun_f and unit.done is None and not begun(unit):
                return
            if unit.done is not None: return     # the door never opened
            unit.skip_f = skipped_f
            unit.cause_kind_of = lambda cause: plan.node(cause).kind
            unit.node_of       = plan.node
            unit.provision_note = provision_note
            unit.lenient_set   = self.lenient_set
            if kind == "withdrawn" and node.kind is E_TaskKind.TEST:
                skipped_f(node)                  # counted where withdrawn
            #  THE PLATFORM IS ASKED BEFORE THE CASE IS SAID OR BOOKED
            #  (intend/56 o-1, ruled 2026-12-16 (b2); run O-69): the case
            #  that shows the loss is the platform's too. MEASURED before:
            #  asked after, that case stood red in the book.
            if kind == "ended": probed(node, field_db.get("state"))
            unit.abort_f = abort_db["by"] is not None
            if unit.abort_f and kind == "withdrawn" \
               and node.kind is E_TaskKind.TEST:
                abort_db["skip_n"] += 1
            if unit.notify(kind, node, **field_db): aborted(node)
            if unit.open_n == 0: ended_list.append(unit)

        def broke(node, error):
            if node.kind in PLATFORM_STEP_KIND_SET:
                emit("fault", directory=".",
                     text="platform '%s': %s raised: %s"
                          % (node.platform, node.name(), error))
                return
            unit_db[node.directory].broke(error)

        async def settle():
            while ended_list:
                unit = ended_list.pop(0)
                if unit.done is None: await unit.end()

        #  A DIRECTORY WITH NOTHING TO RUN (every case refused, [MISDEP],
        #  an empty selection) reports before the first task starts, in
        #  the tree's order (spec/49 C-12).
        for entry in tree_plan:
            unit = unit_db[entry.directory]
            if unit.runnable_f(): continue
            if begun(unit): await unit.end()

        #  A PLATFORM THAT BOUNDS ITS OWN JOBS (a board's one, LISTS 3.1):
        #  a task bound to it holds one of them and one of 'local'.
        job_db   = {name: CBudget(platform.job_n())
                    for name, platform in platform_db.items()
                    if platform.job_n() is not None}
        bound_db = bound_db_of(tuple(job_db), plan.node_tuple,
                               plan.link_tuple) if job_db else {}
        scheduler = CWorkflowScheduler(dispatcher_of,
                                       budget   = CBudget(self.worker_max_n),
                                       notify   = notify,
                                       settle   = settle,
                                       broke    = broke,
                                       job_db   = job_db,
                                       bound_of = bound_db.get)
        live.append(scheduler)
        await scheduler.run(plan)
        await settle()
        host_done_list = list(await asyncio.gather(*host_task_list))
        done_list = [unit_db[entry.directory].done for entry in tree_plan]
        assert all(done is not None for done in done_list), \
               "directories without an end: %s" \
               % [entry.directory for entry in tree_plan
                  if unit_db[entry.directory].done is None]

        #  A DIRECTORY THE ROSTER RECORDS AND THE DISK DOES NOT HOLD
        #  FAILS (CR-2, ruled 2026-11-20): one case, terminal, after the
        #  directories that ran -- a run must not stay green while tests
        #  disappear.
        for directory in tree_plan.gone_tuple:
            emit("dir-begun", directory=directory, task_n=1)
            emit("run-ended", directory=directory, task=GONE_NODE_NAME,
                 task_kind="TEST", good=False, verdict="directory-gone")
            emit("dir-done", directory=directory, good=False,
                 fail_db={GONE_NODE_NAME: "directory-gone"})
        good_f = not tree_plan.fault_tuple and not tree_plan.gone_tuple \
                 and all(done.good_f for done in done_list) \
                 and all(good for good, _, _ in host_done_list)
        fail_n = sum(done.fail_n for done in done_list) \
                 + len(tree_plan.gone_tuple) \
                 + sum(fail for _, fail, _ in host_done_list)
        #  'meta_n' AND 'skip_n' ARE OPTIONAL AND ABSENT WHEN ZERO: a receiver that
        #  does not know the field never meets it unless the run had
        #  something to say.
        for name, (remedy, skip_n, failure, step, log) in broken_db.items():
            extra = {} if log is None else {"log": log}
            emit("platform-failed", name=name, step=step, failure=failure,
                 text="%s; %i case(s) skipped, not booked" % (remedy, skip_n),
                 **extra)
        for name, report_db in provision_db.items():
            for report, (skip_n, detail) in report_db.items():
                failure, what = PROVISION_SET[report]
                emit("platform-failed", name=name, step="provide",
                     failure=failure,
                     text="%s%s; %i case(s) skipped, not booked"
                          % (what, "" if not detail else " (%s)" % detail,
                             skip_n))
        provision_n = sum(entry[0] for report_db in provision_db.values()
                          for entry in report_db.values())
        unrun_n = sum(unit.unrun_n for unit in unit_db.values())
        skip_n = tree_plan.wish_skipped_n + unrun_n + provision_n \
                 + sum(skip for _, _, skip in host_done_list) \
                 + sum(gone[1] for gone in broken_db.values()) \
                 + abort_db["skip_n"]
        extra = {}
        if abort_db["by"] is not None:
            extra["aborted_n"] = abort_db["skip_n"]
        if unrun_n:                  extra["unrun_n"] = unrun_n
        if tree_plan.meta_hidden_n:  extra["meta_n"] = tree_plan.meta_hidden_n
        if skip_n:                   extra["skip_n"] = skip_n
        if tree_plan.not_run_n:      extra["not_run_n"] = tree_plan.not_run_n
        emit("tree-done", good=good_f, fail_n=fail_n, **extra)
        queue.put_nowait(None)


#  WHAT A REMOTE HOST'S FAR RUN SENDS ON INTO THE NEAR STREAM: the cases
#  and their frame; its tree and directory frames are its own.
HOST_FORWARD_KIND_SET = frozenset(("run-begun", "run-ended", "file-ended",
                                   "frame",
                                   "fault", "refused", "platform-failed"))


def _said_of(workshop, node):
    """
    RETURN: CRecord, what the directory's workshop says of a task that
            NEVER RAN and so came back with no record: its report, its
            detail and -- for a TEST -- its label, each 'None' where the
            workshop states none or has no such reader. 'good_f' is
            False: a task that never ran did not stand.
    """
    name = node.name()

    def read(reader_name):
        reader = getattr(workshop, reader_name, None)
        return None if reader is None else reader(name)

    return CRecord(name   = name, good_f = False,
                   report = read("report_of"),
                   detail = read("detail_of"),
                   label  = read("label_of")
                            if node.kind is E_TaskKind.TEST else None)


#  THE ONE CASE A GONE DIRECTORY FAILS AS (CR-2): no test stands to name.
GONE_NODE_NAME = "(directory)"


def broken_app_tuple(app_set, fault_tuple):
    """
    RETURN: tuple[str], every source file a fault of the directory names
            that exploration could NOT read as an application -- sorted,
            each once.

    A file that parsed stands in the APP SET; a file the fault names and
    the app set does not hold is one exploration could not read. The
    directory's own file ('hwut.conf') names no application and is left
    to the fault line alone. THE APP SET, NEVER THE PLAN: the wish
    narrows what runs, and narrows nothing about what is broken -- so
    'hwut.run' and 'hwut.report' name the same files (services E-128).
    """
    readable = {app.source_file for app in app_set}
    named = set()
    for fault in fault_tuple:
        file = getattr(fault, "file", None)
        if not file or file.endswith(".conf"):     continue
        if file in readable:                       continue
        named.add(file)
    return tuple(sorted(named))


def vanished_tuple(directory, app_set):
    """
    RETURN: tuple[(str, str)], one (node name, verdict) for every test
            the BOOK records that the directory no longer declares:
                'test-vanished'         the application is gone
                'test-choice-vanished'  the application stands, that
                                        choice of it does not
            Empty where book and tree agree, and where no book stands.

    THE DECLARATION IS THE APP SET, NEVER THE PLAN. 'app_set' is
    what EXISTS in the directory; a plan is what the WISH
    selected of it. Asking against the plan would read every
    unselected choice as vanished, so 'hwut.run test-x.py one' would
    accuse 'two' of not existing -- the wish narrows what runs, and
    narrows nothing about what is there.

    A BOOK THAT CANNOT BE READ SAYS NOTHING. The absence of a base, or
    a base that will not open, is not evidence that a test vanished.
    """
    if app_set is None: return ()
    declared_db = {app.source_file: list(app.choice_db)
                   for app in app_set}
    try:
        book = Bookkeeper(directory)
        divergence = book.divergence(declared_db)
    except (OSError, ValueError):
        return ()
    result = [(test, "test-vanished")
              for test in divergence.get("deleted", [])]
    for test, choice_list in sorted(divergence.get("non-responsive",
                                                   {}).items()):
        for choice in choice_list:
            name = test if choice is None else "%s %s" % (test, choice)
            result.append((name, "test-choice-vanished"))
    return tuple(result)


#  THE TWO WORDS OF AN 'untested' EVENT (2026-12-05): the display gathers
#  the directories holding no configured test under one HINT; a conf that
#  does not read stands per directory, its fault beside it.
NO_TEST_STR      = "no test"
CONF_UNREAD_STR  = "hwut.conf does not read (E-190)"


def untested_text(directory, entry):
    """
    RETURN: str, why the TEST directory holds NOT ONE test application
            (2026-12-01, r-10j, D-81; worded 2026-12-05):

            - 'hwut.conf does not read (E-190) => <its first fault>' --
              no file without a header can be told a wallflower from a
              test the conf configures;
            - 'no test' -- it reads, and no file is configured as a test,
              neither by an '@hwut' header nor by hwut.conf.

            None, the directory holds a test, or a file's own fault
            already names what kept it from being one.
    """
    if entry.app_set.app_db: return None
    conf_fault_tuple = tuple(entry.conf_fault_tuple) \
                       + tuple(f for f in entry.fault_tuple
                               if getattr(f, "file", None) == "hwut.conf")
    if conf_fault_tuple:
        return "%s => %s" % (CONF_UNREAD_STR, conf_fault_tuple[0])
    if entry.fault_tuple: return None
    return NO_TEST_STR


def no_good_file_tuple(refused_tuple):
    """
    RETURN: tuple[str], the case names the nominal gate refused because
            NO GOOD FILE stands (E-41's 'NOT_ACCEPTED_REASON') -- each is
            not run and FAILS, 'no GOOD file [FAIL]' (display D-32). The
            other refusals -- an aspirant, a backup-shaped name -- stay
            refusals.
    """
    return tuple(name for name, reason in refused_tuple
                 if reason == NOT_ACCEPTED_REASON)


def unaccepted_tuple_of(refused_tuple):
    """
    RETURN: tuple[str], the case names the nominal gate refused because
            their GOOD carries '##! unaccepted' (E-41's
            'UNACCEPTED_REASON', an ASPIRANT) -- each is not run and
            FAILS, 'unaccepted [FAIL]' (O-25).
    """
    return tuple(name for name, reason in refused_tuple
                 if reason == UNACCEPTED_REASON)


def unstood_tuple(directory, app_set, fault_tuple, conf_fault_tuple=()):
    """
    RETURN: tuple[(str, str)], one (case name, verdict) for every case a
            directory FAILS BEFORE ANYTHING RUNS -- where a configuration
            that governs it cannot be read ('conf_fault_tuple', ND7),
            every case it declares ('conf-broken'); the files exploration
            could not read ('spec-broken'); then, where the configuration
            reads, the book's tests and choices the directory no longer
            declares ('test-vanished', 'test-choice-vanished').

    ONE LAW, TWO READERS (services E-128): 'hwut.run' counts these as
    failing cases, and 'hwut.report' reports what the run counts. Neither
    is in the book as a verdict of its own -- the run never dispatches
    them -- so both ask this function, and the tree, directly.
    """
    #  ONE FAULT, ONE FAILURE (D-63, services E-181): a test whose
    #  header does not parse is no member of the app set, and the book,
    #  asked against the app set, would read it as deleted -- 'in book,
    #  no such test' beside 'spec [FAIL]' for one file that stands. Its
    #  declaration cannot be read, so the book cannot be judged against
    #  it: the header fault alone is said, and the book row stays.
    broken_tuple = broken_app_tuple(app_set, fault_tuple)
    broken_set   = set(broken_tuple)
    if conf_fault_tuple:
        #  A CONFIGURATION THAT CANNOT BE READ (ND7, services E-190): what
        #  it governs cannot be run as written -- every declared case
        #  fails by name. The book is not judged against a declaration
        #  read under a configuration that does not read.
        later = tuple((name if choice is None else "%s %s" % (name, choice),
                       "conf-broken")
                      for name, app in sorted(app_set.app_db.items())
                      for choice in app.choice_db)
    else:
        later = tuple(pair for pair in vanished_tuple(directory, app_set)
                      if pair[0].partition(" ")[0] not in broken_set)
    #  ONE ORDER ON EVERY PAGE (2026-10-19, "order must be the same"):
    #  by test, then choice -- the order the report and HINTS stand in.
    return tuple(sorted(
        tuple((name, "spec-broken") for name in broken_tuple) + later,
        key=lambda pair: tuple(pair[0].partition(" ")[::2])))


def file_verdict_tuple(record):
    """
    RETURN: tuple of (str, str, bool), each extra file the test run of
            'record' compared -- its name, its comparator, its verdict --
            sorted by name; empty where the run compared none, or holds
            no outcome (run O-64).
    """
    from ...compare.formats import comparator_of
    outcome    = getattr(record, "outcome", None)
    result     = getattr(outcome, "result", None)
    comparison = getattr(result, "comparison", None)
    verdict_db = getattr(comparison, "subject_verdict_db", None) or {}
    return tuple((name, comparator_of(name), bool(good_f))
                 for name, good_f in sorted(verdict_db.items())
                 if name not in ("stdout", "stderr"))


def selected_unstood(root, entry):
    """
    RETURN: (tuple, tuple), the directory's unstood cases ('unstood_tuple')
            split in two -- [0] those of a test the run selected, every
            broken header or configuration, or all where the run selected
            every test the directory declares, or none: they fail,
            counted; [1] the book's orphans of a test it did not select:
            said as a NOTE, not counted (B-28).
    """
    unstood = unstood_tuple(os.path.normpath(os.path.join(root,
                                                          entry.directory)),
                            entry.app_set, entry.fault_tuple,
                            entry.conf_fault_tuple)
    declared = {app.source_file for app in entry.app_set} \
               if entry.app_set is not None else set()
    selected = {node.file for node in entry.plan
                if getattr(node, "kind", None) is E_TaskKind.TEST}
    selected |= {name.partition(" ")[0]
                 for name, _ in entry.refused_tuple}
    if not selected or declared <= selected:
        return unstood, ()
    #  ONLY THE BOOK'S ORPHANS are set aside: a header or a configuration
    #  that does not read fails whatever the selection.
    def aside_f(pair):
        """RETURN: bool, 'pair' is an orphan of a test not selected."""
        return pair[1] in ("test-vanished", "test-choice-vanished") \
               and pair[0].partition(" ")[0] not in selected
    return tuple(p for p in unstood if not aside_f(p)), \
           tuple(p for p in unstood if aside_f(p))


def _walked(root, wish):
    """
    RETURN: tuple, what the walk below 'root' decided for 'wish' --
              [0] the explored tree
              [1] dict, path -> the decision RUN (here, its platform
                  'local' or a toolbox)
              [2] list, the decisions NOT RUN, each at its outermost
              [3] list, every directory's required tuple, for '-p' NOTEs
    """
    decide       = decider(root, wish)
    decision_db  = {}                  # path -> the decision RUN
    not_run_list = []
    candidate_list = []                # every directory's C, for '-p' notes

    def gate(path):
        """RETURN: str, GATE_RUN: every level is decided by 'entry_gate'."""
        return GATE_RUN

    def _below_f(decision, decision_list):
        """RETURN: bool, 'decision' lies at or below one of 'decision_list'
        decided ALIKE -- the same state, platform and reason: said once,
        at the outermost."""
        return any((decision.path == d.path
                    or decision.path.startswith(d.path + os.sep))
                   and (d.state, d.platform, d.reason)
                       == (decision.state, decision.platform, decision.reason)
                   for d in decision_list)

    def entry_gate(directory, required):
        """RETURN: None where 'directory' runs; '' where no platform takes
        it -- its decision kept for the 'not-run' event."""
        decision = decide(directory, required)
        candidate_list.append(decision.required_tuple)
        if decision.state == RUN:
            decision_db[directory] = decision
            return None
        if decision.state == NOT_RUN:
            if not _below_f(decision, not_run_list):
                not_run_list.append(decision)
        return ""

    #  WHAT THE WISH NEVER ASKED ABOUT IS NOT WALKED (2026-11-04): the
    #  directory rules ('--dir', '--exclude-dir') reach the WALK, as they
    #  do in 'hwut.execute' -- a directory they rule out is not explored,
    #  no application of it interviewed, and it reports nothing. MEASURED
    #  before: 'hwut.run --dir <one>' explored all 129 directories and
    #  said 'the selection is empty' of the other 128.
    tree = explore_tree(root, boundary_f=wish.no_bubbles_f,
                        bubble_gate=gate,
                        wanted_f=dir_wanted_f(wish, root),
                        entry_gate=entry_gate)
    return tree, decision_db, not_run_list, candidate_list


def _owned_function(root, wish, label_view, walked):
    """
    RETURN: callable, 'owned(decision, label_f=True)' -> tuple of str, the
            test directories, relative to 'root', that 'decision' holds
            (none below a deeper decision) and the wish's directory rules
            want -- and, with 'label_f' and a label the wish asks, of
            which the label may select a run ('label.selects_below_f').
    """
    _, decision_db, not_run_list, _ = walked
    owner_list = sorted([d.path for d in not_run_list]
                        + list(decision_db), key=len, reverse=True)
    wanted_f   = dir_wanted_f(wish, root)
    label_tree = None
    if wish.asks_label_f() and label_view is not None:
        label_tree = parse_expression(wish.label_spec)

    def owned(decision, label_f=True):
        """RETURN: tuple of str, as '_owned_function' says."""
        found_list = []
        for name in test_directory_name_tuple(decision.path):
            path = os.path.normpath(os.path.join(decision.path, name))
            owner = next((o for o in owner_list
                          if path == o or path.startswith(o + os.sep)),
                         None)
            relative = os.path.relpath(path, root).replace(os.sep, "/")
            if owner != decision.path: continue
            if wanted_f is not None and not wanted_f(relative): continue
            if label_f and label_tree is not None \
               and not selects_below_f(label_view, label_tree, path,
                                       _recorded_run_tuple(path)):
                continue
            found_list.append(relative)
        return tuple(found_list)

    return owned


def _recorded_run_tuple(directory):
    """
    RETURN: tuple of (str, str), '(absolute file, choice)' for every run
            the book of the test directory 'directory' records -- the
            runs known to stand there without asking an application.
            None, where no book stands: the runs are not known.
    """
    path = standing_book_path(directory)
    if path is None: return None
    try:
        with open(path, encoding="utf-8") as fh:
            row_list = [line.rstrip("\n").split(";") for line in fh
                        if line.strip() and not line.startswith("#")]
    except OSError:
        return None
    if not row_list or row_list[0][:2] != ["test", "choice"]: return None
    #  AN EMPTY TEST CELL is the row above's test (the register's own
    #  shorthand).
    run_list, test = [], ""
    for row in row_list[1:]:
        if len(row) < 2: continue
        test = row[0] or test
        run_list.append((os.path.join(directory, test), row[1] or None))
    return tuple(run_list)


def missing_platform_tuple(root, wish, label_view=None):
    """
    RETURN: tuple of (str, str, tuple of str), one per platform the next
            'hwut.run' below 'root' needs and that is not ready now
            (the platform's 'is_ready'): its name, why -- missing, or its
            image still to be built --, and the test directories
            (relative to 'root') that need it, in the order the walk met
            them. Empty where every platform needed is ready. Builds
            nothing.

    Raises PlatformRefused as 'decision_tuple' does.
    """
    decision_tuple(root, wish)
    walked = _walked(root, wish)
    owned  = _owned_function(root, wish, label_view, walked)
    found_db = {}
    pair_list = [(d, d.why) for d in walked[2] if d.reason == "reachable"]
    for decision in walked[1].values():
        if decision.platform in ("", platforms.LOCAL): continue
        ready_f, why = platforms.of(decision.platform,
                                    decision.spec).is_ready()
        if not ready_f: pair_list.append((decision, why))
    for decision, why in pair_list:
        directory_tuple = owned(decision)
        if not directory_tuple: continue
        _, directory_list = found_db.setdefault(decision.platform,
                                                (why, []))
        directory_list.extend(directory_tuple)
    return tuple((name, why, tuple(directory_list))
                 for name, (why, directory_list) in found_db.items())


def orchestrate(root, wish, build_interview=None, label_view=None):
    """
    RETURN: CTreePlan, what 'wish' comes to on the tree below 'root':
            explored under the configuration tree, determined per
            directory (P-17).

    The Bookkeeper of each directory is made HERE and handed down,
    and only where the wish asks the base. THE LABEL VIEW IS NOT: the
    engine never opens 'HWUT_ROOT/labels.txt' -- a face builds it
    ('services/lib/labels.view_at') and hands it in, and 'None' means no
    label knowledge reaches the selection (disc-8).

    WHICH BUBBLE RUNS WHERE is decided first, from the confs alone
    ('plan/bubble.py', spec/42 section 3): confs refused raise
    PlatformRefused HERE; a bubble not run here is not walked for tests --
    nothing of it interviewed, nothing written -- and stands in the
    plan's 'not_run_tuple'. A directory below requiring a tool its
    bubble's platform does not announce is not entered (o-57), its NOTE
    among the plan's warnings.
    """
    #  THE REFUSALS FIRST (o-52, o-53): raised before anything is walked.
    decision_tuple(root, wish)
    #  EACH DIRECTORY DECIDED ON ITS OWN (intend/45 R-4): the walk asks the
    #  gate at every level; what runs is entered, what no platform takes
    #  is not run, and said once, at its outermost directory.
    walked = _walked(root, wish)
    tree, decision_db, not_run_list, candidate_list = walked
    owned = _owned_function(root, wish, label_view, walked)
    #  A PLATFORM MISSING STOPS THE RUN BEFORE IT BEGINS (ruled
    #  2026-11-26): every platform is taken to stand; one a wanted
    #  directory needs -- under the label the wish asks, where it asks
    #  one (ruled 2026-11-27, "(b)") -- and that is not there is said,
    #  with the words that take it out: nothing is interviewed, nothing
    #  run, and nothing said of the tests it holds.
    #  A CONFIGURATION ERROR STOPS THE RUN BEFORE IT BEGINS (platforms
    #  P-2, P-5, ruled 2026-12-01): a wanted directory requiring a tool NO
    #  defined platform offers -- refused, named, the way past the
    #  wishlist; nothing is attributed to a test run (P-4).
    outermost = root_conf_directory(root)
    climbed, root_fault_list = ascended_spec(outermost)
    defined   = climbed.platform_tuple or ()
    configuration_list = []
    for d in not_run_list:
        if d.reason != "available" or not d.platform_tuple: continue
        if d.required_tuple or not owned(d): continue   # a candidate: P-6
        #  No platform offers a tool -- or none offers them all at once.
        lacking = unoffered_tuple(d.platform_tuple, defined) \
                  or tuple(d.platform_tuple)
        where = "; ".join(sorted({requiring_conf_name(d.path, t, root)
                                  for t in lacking}))
        configuration_list.append(configuration_text(
            where, lacking, "'--exclude-dir %s', a label" % d.name,
            root_fault_list))
    #  '--requires=<tool>' ASKS FOR A TOOL NO PLATFORM THE RUN TAKES
    #  OFFERS (P-7): the same configuration error.
    specified, _shown = _specified(wish, defined)
    offered = {t for name, spec in defined if name in specified
               for t in spec.get("tools", ())}
    asked = tuple(t for t in wish.required_tool_tuple if t not in offered)
    if asked:
        configuration_list.append(
            "%s '--requires=%s': no platform the run takes offers %s => a "
            "platform announcing it, '-p <platform>'"
            % (CONFIGURATION_OPENER, ",".join(wish.required_tool_tuple),
               ", ".join("'%s'" % t for t in asked)))
    if configuration_list:
        raise PlatformRefused(("\n" + " " * 9).join(configuration_list))
    missing_list = [(d.platform, d.why)
                    for d in not_run_list
                    if d.reason == "reachable" and owned(d)]
    if missing_list: raise PlatformMissing(missing_text(missing_list))
    factory = None
    if wish.asks_base_f():
        def factory(directory):
            return Bookkeeper(os.path.normpath(os.path.join(root, directory)))
    def case_gate(directory, app_set):
        """RETURN: callable, 'admit(test, choice)' refusing a case whose
        header requires a tool no defined platform offers, or one
        'HWUT_ROOT/tools.rst' does not explain -- configuration errors
        (P-2, P-8) -- or whose application's platform is not its
        directory's ('case_refusal')."""
        owner = owner_of(decision_db, directory)

        def admit(test, choice):
            #  THE CASES OF A REMOTE HOST ARE ITS PART (spec/50 s.9,
            #  U-62): outside the near side's plan, handed over as one;
            #  on the far side every other case is the near side's.
            bound = raw_platform_of(directory, app_set, test)
            if HOST_SELF is None and bound in host_set:
                host_part_db.setdefault(bound, set()).add(
                    os.path.relpath(os.path.join(directory, test),
                                    os.path.abspath(root)))
                return OUTSIDE_WISH
            if HOST_SELF is not None and bound != HOST_SELF:
                return OUTSIDE_WISH
            own = case_required_tuple(app_set, test, choice)
            name = os.path.relpath(os.path.join(directory, test),
                                   os.path.abspath(root))
            #  THE APPLICATION, not the case: 'requires' is its header's
            #  (ruled 2026-12-08), so its choices say one thing, once.
            case = shown_path(name)
            unexplained = unexplained_case_tuple(outermost, own)
            if unexplained:
                return "%s %s requires %s; %s does not explain %s -- add " \
                       "%s" % (CONFIGURATION_OPENER, case,
                               ", ".join("'%s'" % t for t in unexplained),
                               TOOLS_FILE_NAME,
                               "it" if len(unexplained) == 1 else "them",
                               ", ".join("'[[%s]]'" % t
                                         for t in unexplained))
            lacking = unoffered_tuple(own, defined)
            if lacking:
                return configuration_text(
                    "%s (its header)" % case, lacking,
                    "'--exclude %s', a label" % test,
                    ascended_spec(outermost)[1])
            #  NO SPECIFIED PLATFORM TAKES IT: outside the wish (P-6).
            if owner is not None and own:
                whole = tuple(owner.platform_tuple or ()) + own
                if not any(c in specified
                           for c in candidate_tuple(whole, defined)):
                    return OUTSIDE_WISH
            #  ITS CAPS NAME ITS OWN PLATFORM ONLY (plan/50 PF-5c, ruled
            #  2026-12-09): a block for another is refused, by its line.
            app = app_set.app_db.get(test)
            named_db = getattr(app, "carrier_caps_platform_db", None) or {}
            if named_db:
                here_platform = bound
                for named, (file, position) in sorted(named_db.items()):
                    if named == here_platform: continue
                    return "%s %s:%s: 'caps' names platform '%s'; the " \
                           "test runs on '%s' => write 'caps { platform " \
                           "{ %s { ... } } }', or take the block out" \
                           % (CONFIGURATION_OPENER, name, position, named,
                              here_platform, here_platform)
            #  A NAME NO PLATFORM DEFINES, wherever it stands (PF-5c).
            known_set = {platforms.LOCAL} | {n for n, _ in defined}
            root_caps = getattr(getattr(app, "root", None), "caps", None)
            for named, (file, position) in sorted(
                    ((root_caps.platform_position_db or {})
                     if root_caps is not None else {}).items()):
                if named in known_set: continue
                return "%s %s:%s: 'caps' names platform '%s', which no " \
                       "platform definition names (known: %s)" \
                       % (CONFIGURATION_OPENER, file, position, named,
                          ", ".join(sorted(known_set)))
            return case_refusal(owner, app_set, test, choice)
        return admit

    def case_platform(directory, app_set):
        """RETURN: callable, 'platform_of(test)': str, the platform of
        the test application 'test' of the directory (spec/50 section
        3) -- its bubble's where the application requires nothing more;
        'local' where no bubble owns the directory."""
        def platform_of(test):
            bound = raw_platform_of(directory, app_set, test)
            #  THE DAEMON'S OWN PLATFORM IS ITS 'local' (spec/50 s.9).
            return platforms.LOCAL if bound == HOST_SELF else bound
        return platform_of

    def raw_platform_of(directory, app_set, test):
        """RETURN: str, the platform the test application 'test' of the
        directory is bound to -- its bubble's where it requires nothing
        more; 'local' where no bubble owns the directory."""
        owner = owner_of(decision_db, directory)
        if owner is None: return platforms.LOCAL
        return application_platform(owner, app_set, test) \
               or owner.platform or platforms.LOCAL

    #  THE REMOTE HOSTS DEFINED, and the cases each is handed (s.9).
    host_set     = {name for name, spec in defined if platforms.host_f(spec)}
    host_part_db = {}

    tree_plan = determine_tree(tree, wish,
                               bookkeeper_factory = factory,
                               build_interview    = build_interview,
                               label_view         = label_view,
                               case_gate          = case_gate,
                               case_platform      = case_platform)
    #  A CASE'S CONFIGURATION ERROR, as a directory's: refused before the
    #  run (P-2, P-5, P-8), attributed to no test run (P-4).
    configuration_list = caps_grouped(list(dict.fromkeys(
        reason for entry in tree_plan for _name, reason in entry.refused_tuple
        if configuration_refusal_f(reason))))
    if configuration_list:
        raise PlatformRefused(("\n" + " " * 9).join(configuration_list))
    #  THE PLATFORMS THE RUN'S APPLICATIONS RUN ON (plan/50 PF-C, PF-3):
    #  each checked by its CHECK task in the run -- one not available is
    #  skipped, exit 4 (run O-59; it stopped the run before, U-50, D-6);
    #  its setup, launch and shutdown are tasks of the run plan too
    #  ('run_plan.platform_step_of').
    #  Each application of one lays its toolbox over its calls
    #  ('env_db').
    tree_plan, made_list = _provided(tree_plan, defined, outermost)
    #  A '-p' NO DIRECTORY REQUIRES (spec/42 section 2): one NOTE each,
    #  asked of every directory decided.
    note_tuple = unrequired_platform_note_tuple(wish, candidate_list) \
                 + pending_move_note_tuple(tree_plan) + tuple(made_list) \
                 + start_note_tuple((reason for entry in tree_plan
                                     for _name, reason in entry.refused_tuple),
                                    wish.ignored_cap_tuple)
    not_run_n, said_list = 0, []
    #  WHAT NO SPECIFIED PLATFORM TAKES IS OUTSIDE THE WISH (platforms
    #  P-6, ruled 2026-12-01): no NOTE, no marker, not counted -- a
    #  dentist need say nothing about my digestive tract. What no DEFINED
    #  platform takes was refused above (P-2).
    for decision in (d for d in not_run_list if d.reason != "available"):
        #  WHAT THE LABEL SELECTS NOTHING OF is not asked about: neither
        #  said nor counted (ruled 2026-11-27).
        mine_n = len(owned(decision))
        if mine_n:
            not_run_n += mine_n
            said_list.append(decision)
    #  A REMOTE HOST IS CHECKED IN ITS PART (ruled 2026-12-11, run O-59):
    #  one not available is skipped, the NOTE, exit 4 -- as any platform.
    host_part_list = []
    for name, test_set in sorted(host_part_db.items()):
        host_part_list.append((name, platform_of(defined, name, outermost),
                               tuple(sorted(test_set))))
    return replace(tree_plan,
                   warning_tuple = tree_plan.warning_tuple + note_tuple,
                   not_run_tuple = tuple(said_list),
                   not_run_n     = not_run_n,
                   gone_tuple    = roster_gone_tuple(root, wish),
                   host_part_tuple = tuple(host_part_list))




#  A CASE'S CAPS FOR ANOTHER PLATFORM, as the case gate words it.
_CAPS_ELSEWHERE_RE = re.compile(
    r"^%s (\S+): 'caps' names platform '([^']+)'; the test runs on "
    r"'([^']+)'" % re.escape(CONFIGURATION_OPENER))


def caps_grouped(reason_list):
    """
    RETURN: list of str, 'reason_list' with every refusal of caps naming
            another platform said ONCE (ruled 2026-12-11, run O-58): the
            first case, how many more, the repair and where it is
            explained --

                CONFIGURATION: 'caps' names a platform the test does not
                run on: support/demo/go/TEST/build.go:4:36 names 'local',
                runs on 'linux'; and 38 more => 'hwut.sanitize.propose
                --caps'; every file in 'hwut.help'

            in the place of the first; every other reason as it stands.
    """
    match_list = [(i, m) for i, m in
                  ((i, _CAPS_ELSEWHERE_RE.match(r))
                   for i, r in enumerate(reason_list)) if m]
    if not match_list: return reason_list
    first_i, first = match_list[0]
    more_n = len(match_list) - 1
    text = ("%s 'caps' names a platform the test does not run on: %s "
            "names '%s', runs on '%s'%s => 'hwut.sanitize.propose --caps'"
            "; every file in 'hwut.help'"
            % (CONFIGURATION_OPENER, first.group(1), first.group(2),
               first.group(3),
               "; and %i more" % more_n if more_n else ""))
    drop_set = {i for i, _ in match_list}
    return [text if i == first_i else r
            for i, r in enumerate(reason_list)
            if i == first_i or i not in drop_set]

def _local_scripted_f(defined):
    """
    RETURN: bool, True where 'local' of 'defined' states a step script
            and this process stands on 'local' -- a remote host's daemon
            calls its own platform 'local', and the near machine's
            scripts are not its (spec/50 s.9; run O-57).
    """
    from hwut.engine.orchestrator.plan import bubble
    return bubble.PROBE_HERE == platforms.LOCAL \
           and platforms.scripted_f(dict(defined).get(platforms.LOCAL))

def _provided(tree_plan, defined, outermost):
    """
    RETURN: (CTreePlan, list of str), 'tree_plan' with its
            'platform_tuple' -- one Platform per platform a TEST node
            runs on, in the order they are met, UNPREPARED; 'local'
            only where its entry states a step script (run O-57) -- and each entry's 'env_db' --
            source file -> what its platform lays over its calls --; and
            the lines the checks said (none, today).

    A PLATFORM WHOSE CHECK FAILS IS NOT REFUSED HERE (ruled 2026-12-11,
    run O-59; U-50, D-6 before): its CHECK task fails in the run, its
    cases are skipped, unbooked, the NOTE, exit 4 -- the machine's state,
    not the author's fault.
    """
    platform_db, line_list = {}, []
    for entry in tree_plan:
        for node in entry.plan:
            name = getattr(node, "platform", None) or platforms.LOCAL
            if node.kind is not E_TaskKind.TEST or name in platform_db \
               or (name == platforms.LOCAL and not _local_scripted_f(defined)):
                continue
            platform_db[name] = platform_of(defined, name, outermost)
    entry_list = []
    for entry in tree_plan:
        env_db = {node.file: platform_db[node.platform].env_overlay()
                  for node in entry.plan
                  if node.kind is E_TaskKind.TEST
                  and node.platform in platform_db}
        #  WHAT A TOOLBOX MUST HOLD FOR AN APPLICATION (U-43, plan/50 P-5):
        #  the tools of the platform its directory and its header require.
        toolbox_db = {}
        for node in entry.plan:
            platform = platform_db.get(node.platform) \
                       if node.kind is E_TaskKind.TEST else None
            if not getattr(platform, "probe_item_db", None) \
               or not platform.probe_f() or node.file in toolbox_db:
                continue
            toolbox_db[node.file] = (platform, _required_of(
                os.path.join(tree_plan.root, entry.directory),
                entry.app_set, node.file))
        entry_list.append(replace(entry, env_db=env_db or None,
                                  toolbox_db=toolbox_db or None))
    return (replace(tree_plan, entry_tuple=tuple(entry_list),
                    platform_tuple=tuple(platform_db.values())),
            line_list)


def _absent_platform(reason):
    """RETURN: str, the platform a tool-absent refusal names ('platform
    local does not provide tool ...'); 'local' where it names none."""
    import re
    found = re.match(r"platform (\S+) does not provide", reason or "")
    return found.group(1) if found else "local"


def _required_of(directory, app_set, test):
    """
    RETURN: tuple of str, the tools the application 'test' of the test
            directory 'directory' requires: every hwut.conf's 'requires'
            above and at the directory, then its header's.
    """
    from ..exploration.tree_explorer import own_requires
    from ..plan.bubble import application_required_tuple
    above = ascended_spec(directory)[0].requires_tuple or ()
    return tuple(dict.fromkeys(tuple(above) + tuple(own_requires(directory))
                               + application_required_tuple(app_set, test)))


def pending_move_note_tuple(tree_plan):
    """
    RETURN: tuple of str, one note per test that stands in one directory
            with NO GOOD file while ANOTHER directory's book records it and
            it does not stand there (CR-7): 'hwut.rename' carried its
            records, and the 'git mv' of the source is still owed. Without
            the note the run says 'accept it' -- which would make fresh
            GOOD files at the old place.
    """
    root = tree_plan.root
    vanished_db = {}                         # test -> [directory]
    fresh_list  = []                         # (directory, test)
    for entry in tree_plan:
        whole = os.path.normpath(os.path.join(root, entry.directory))
        for name, verdict in vanished_tuple(whole, entry.app_set):
            if verdict == "test-vanished":
                vanished_db.setdefault(name, []).append(entry.directory)
        for name in no_good_file_tuple(entry.refused_tuple):
            test = name.partition(" ")[0]
            if (entry.directory, test) not in fresh_list:
                fresh_list.append((entry.directory, test))
    result = []
    for directory, test in fresh_list:
        if test in Bookkeeper(os.path.join(root, directory)).tests(): continue
        there = [d for d in vanished_db.get(test, ()) if d != directory]
        if len(there) != 1: continue
        source = "%s/%s" % (shown_path(directory), test)
        target = "%s/%s" % (shown_path(there[0]), test)
        result.append("NOTE: pending move? '%s' stands, and its records "
                      "stand in '%s' => git mv %s %s"
                      % (source, shown_path(there[0]), source, target))
    return tuple(result)


def roster_gone_tuple(root, wish):
    """
    RETURN: tuple of str, the TEST directories 'HWUT_ROOT/directories.txt'
            records that do not stand, below 'root' and wanted by the
            wish's directory rules -- relative to 'root', '/'-separated,
            sorted (CR-2). Empty where no roster stands, and where the wish
            asks a question of cases (a glob, a label, '--fail', ...): a
            directory that does not stand offers no case to ask it of.
    """
    from hwut.engine.bookkeeper import roster
    if not wish.states_no_case_rule_f(): return ()
    tree_root = roster.root_of(root)
    if tree_root is None: return ()
    root = os.path.abspath(root)
    def relative_of(directory):
        return os.path.relpath(directory, root).replace(os.sep, "/")
    wanted = dir_wanted_f(wish, root)
    wanted_f = None if wanted is None \
               else (lambda tree_relative:
                         wanted(relative_of(os.path.join(tree_root,
                                                         tree_relative))))
    return tuple(relative_of(roster.directory_of(tree_root, entry))
                 for entry in roster.gone_tuple(tree_root, root, wanted_f))


def orchestrator(root, wish, dispatcher_factory, worker_max_n=None,
                 clock=None, strategy=None, label_view=None,
                 lenient_set=frozenset(), argv=None,
                 abort_on_fail_f=False):
    """
    RETURN: asyncio.Queue, the report stream of the run -- the events
            of 'vocabulary.py', then one 'None'. The run stands as an
            asyncio task; the caller reads the queue.

    Requires a running event loop; determination happens before the
    first event is emitted, so a refused wish raises HERE, at the
    call, not inside the task.

    A finding of determination that decides nothing -- a glob that
    met only silenced runs -- is a 'warning' EVENT of the stream, on
    the same road as a fault, before the first run. There is no side
    road for it: a callback that a caller forgot to hand in once lost
    every warning 'hwut.run' had (O-26).
    """
    tree_plan = orchestrate(root, wish, label_view=label_view)
    queue     = asyncio.Queue()
    asyncio.ensure_future(
        CTreeScheduler(dispatcher_factory, worker_max_n,
                       clock, strategy, lenient_set,
                       argv, abort_on_fail_f).run(tree_plan, queue))
    return queue
