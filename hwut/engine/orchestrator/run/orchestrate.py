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
from dataclasses import dataclass, replace
from datetime    import datetime, timezone

from ...bookkeeper.api       import (Bookkeeper, DirectoryBusy,
                                     file_row_split, standing_book_path)
from ....auxiliary.directory_mutex import busy_text
from ....auxiliary.command import system_variant
from ....auxiliary.call_mark import call_word
from .                       import directory_script
from ..exploration.task_list_query import dir_wanted_f
from ..exploration.tree_explorer   import (explore_tree, GATE_RUN,
                                           test_directory_name_tuple)
from ..plan.bubble                 import (NOT_RUN, RUN,
                                           CONFIGURATION_OPENER,
                                           PlatformRefused,
                                           configuration_refusal_f, decider,
                                           decision_tuple)
from ..plan.toolbox                import defined_of
from ..exploration.tree_explorer   import root_conf_directory
from ..exploration.hosts_conf      import handed
from ..exploration.explorer        import conf_fault_f
from ..plan.place                  import CNoPlaceText
from ..plan.need                   import built_f
from .case_place                   import (CCasePlaces, lacking_text,
                                           place_faults_grouped,
                                           needed_db_of)
from .host_part                    import (CHostPart, handed_db_of,
                                           host_part_tuple)
from .run_book                     import CRunBook
from .report_fold                  import report_fold_of
from ..plan.host_caps              import tree_with_caps
from ..plan.share                  import (CShare, share_tuple_of,
                                           share_tuple_read)
from ...platforms                  import E_PlatformStage
from ...platforms.report           import task_of
from ...platforms.way_out          import ended_by_force
from ..plan.form                   import (CTask,
                                           PLATFORM_STEP_KIND_SET)
from .dispatcher                   import (PlatformStepDispatcher,
                                           verdict_named)
from ..plan.wish                   import (LOCAL_PLATFORM,
                                           host_note_tuple)
from ..plan.label                  import parse_expression, selects_below_f
from ..plan.form                   import E_TaskKind
from ..plan.confinement            import (uncapped_refusal_f,
                                           start_note_tuple)
from ..plan.determine              import EMPTY_SELECTION_STR
from ..plan.tree                   import (determine_tree,
                                           NOT_ACCEPTED_REASON,
                                           UNACCEPTED_REASON)
from ..scheduler.budget            import CBudget
from ..scheduler.jobs              import conflict_list, tool_jobs_of
from ..plan                        import plan_data
from ..plan.form                   import CTestPlan
from ..plan.run_plan               import run_plan_of
from ..scheduler.scheduler         import CRecord
from ..scheduler.state             import E_TaskState, FAILURE_SET
from ..scheduler.workflow          import CWorkflowScheduler
from .strategy                     import E_RunStrategy
from ...bookkeeper.traces import duration_db_of
from ...protocol.vocabulary        import event
from ...protocol.failure_class     import (E_FailureClass, token_set_of,
                                           untested_f)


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
#  THE WORDS ONLY: which reports these are, the table of the classes says
#  ('protocol/failure_class.py'; 'PROVISION_SET' below).
_PROVISION_WORDS_DB = {
    "interpreter-not-found": ("NOT PROVIDED",
                              "an interpreter or program not to be called"),
    #  ruled 2026-12-09: "disk-short, c'est clairement une erreur de
    #  plateforme".
    "disk-short":            ("NOT PROVIDED", "no room on the disk"),
    #  ruled 2026-12-10: a tool its platform declares and does not hold
    #  "is a platform setup error ... even in local ... not booked /
    #  skipped" -- on every platform alike (run O-55).
    "tool-not-provided":     ("NOT PROVIDED",
                              "a tool that is not to be had"),
    #  ruled 2026-12-27, 07:30 (intend/80 o-6): the free space fell below
    #  the floor WHILE the case ran -- "the reason may be anything ... a
    #  failure of the host to fulfill its responsibility to provide the
    #  toolbox". A case that exceeds its OWN cap stays the test's
    #  ('test-app-disk-exceeded').
    "test-app-disk-low":     ("NOT PROVIDED",
                              "the disk fell below its floor under a case"),
}

#  THE RUN READS THE TABLE (intend/80 D-2; spec/63 D-69): what is the
#  host's is what the table calls 'provision', no list of this module. A
#  token that the table names and that has no words above is skipped, not
#  booked and noted all the same, in general words: THE CLASS DECIDES WHAT
#  IS DONE, the words only how it reads.
#  THE REPORTS OF A CASE WHOSE CALLER hwut ENDED BY FORCE: a cap fired. What
#  the caller started behind a tool is ended there ('call_ended', D-145).
FORCED_REPORT_SET = frozenset(
    "test-app-%s" % word for word in (
        "contained", "wall-clock-exceeded", "cpu-time-exceeded",
        "memory-exceeded", "file-size-exceeded", "pids-exceeded",
        "disk-exceeded", "disk-low"))

PROVISION_SET = {
    token: _PROVISION_WORDS_DB.get(
        token, ("NOT PROVIDED", "what its host did not provide ('%s')" % token))
    for token in sorted(token_set_of(E_FailureClass.PROVISION))
}


#  WHAT IS AN ERROR OF THE CONFIGURATION, never a failure of a test and
#  never booked (intend/80 o-9, ruled 2026-12-27): the run ends 2.
#      conf-broken   a 'hwut.conf' or 'HWUT_ROOT/setup.conf' does not read:
#                    REFUSED before anything runs ('conf_unread_tuple')
#      spec-broken   a test's own header does not parse: the file is no
#                    test application, the run goes on
#  WHAT THE BOOK HOLDS UNDER SUCH A FILE IS UNTESTED (ruled 2026-12-28,
#  10:08: "So UNTESTED, if a book entry already exists. if not, play and
#  accept cannot operate."): 'unstood_tuple'.
#  WHICH TOKENS THESE ARE, the table of the classes says
#  ('protocol/failure_class.py', spec/63 D-69); the two names are for what
#  this module does with each.
CONF_BROKEN       = "conf-broken"
SPEC_BROKEN       = "spec-broken"
CONFIGURATION_SET = token_set_of(E_FailureClass.CONFIGURATION)


def _utc_now():
    """RETURN: str, the current UTC instant, millisecond resolution,
    ISO-8601 -- fine enough for the event line's two decimals
    (O-23); a consumer that wants seconds truncates."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


@dataclass(frozen=True, slots=True)
class CDirDone:
    """What one unit of directory work comes to."""
    good_f: bool        # frame good, no fault, no failed node
    fail_n: int         # how many of its cases failed; of its nodes, where no case did (D-141)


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

    def __init__(self, root, entry, dispatcher_factory, node_tuple=(),
                 record_sink=None):
        """
        RETURN: CDirectoryWork for 'entry' below the absolute 'root'.

        'node_tuple'   the directory's tasks in the run plan, FRAME tasks
                       included; empty where the run plan holds none.
        'record_sink'  as in 'CTreeScheduler': where the record of a case
                       goes instead of the book; None books here.
        """
        self.root               = root
        self.entry              = entry
        self.dispatcher_factory = dispatcher_factory
        self.record_sink        = record_sink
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
        self.step_fail_set      = set()     # names of failed nodes that are no case
        #  THE CASES THAT ENDED WITHOUT A LINE: their toolbox was not to be
        #  had, or the run ended before them. The directory's end counts
        #  them ('skipped_n'), so that its line is not green (D-106).
        self.silent_set         = set()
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
        self.configuration_tuple = ()   # tests whose header does not parse
        self.unread_tuple        = ()   # (case, token): the book's, under
                                        # a file that does not read
        #  set by the tree scheduler: the bookkeeper's side of the run (a
        #  CRunBook), to which the record of a case is handed
        self.book          = None
        self.begun_set     = set()        # tasks whose START was said
        self.unrun_n       = 0
        #  WHAT THE PLATFORM COULD NOT PROVIDE (ruled 2026-12-08; run
        #  O-43; no exit status says it, intend/56): an interpreter or
        #  program not to be called, no room on the disk. The case is
        #  skipped, unbooked; 'provision_note(node, report, detail)' --
        #  set by the tree scheduler -- counts it for the platform's NOTE.
        #  A build or a deploy the platform could not provide for leaves
        #  its cases so too ('unreached_db': its name -> its report and
        #  the detail of it).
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
        self.configuration_tuple = broken_app_tuple(self.entry.app_set,
                                                    self.entry.fault_tuple)
        unstood = self._entry_said(emit)
        self.before_tuple = self._before_of(unstood)
        self._refused_said(emit)
        self._terminal_said(emit)
        self._dispatcher_made(emit)

    def _entry_said(self, emit):
        """RETURN: tuple, the directory's unstood cases that the run counts
        ('selected_unstood'). The directory's faults, the book's orphans
        that the run did not select, what is not run on this system and
        the reports of its determination went out by 'emit'."""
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
        for name, verdict in aside:
            #  A CASE UNDER A FILE THAT DOES NOT READ, NOT ASKED FOR: no
            #  result and no word -- the file's fault stands above.
            if untested_f(verdict): continue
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
            #  selection is not empty, but fail is true"). NOR SAID EMPTY
            #  WHERE A FILE DOES NOT READ: its fault stands above. NOR IN A
            #  DIRECTORY WITHOUT A TEST: no wish left anything out there,
            #  and the HINT 'TEST directories without a test' says what
            #  is the matter (the list of errors, D-108).
            if str(report) == EMPTY_SELECTION_STR \
               and (unstood or self.configuration_tuple
                    or untested_text(directory, entry) is not None): continue
            emit("report", directory=directory, text=str(report))
        return unstood

    def _before_of(self, unstood):
        """RETURN: tuple, what of the directory is terminal before anything
        runs: [0] 'unstood', [1] the cases without a GOOD file, [2] name ->
        reason of those under a cap nobody can watch here, [3] those whose
        GOOD is unaccepted, [4] name -> reason of those whose toolbox lacks
        a tool.

        WHAT THE BOOK HOLDS UNDER A FILE THAT DOES NOT READ IS UNTESTED
        (ruled 2026-12-28): it is taken out of 'unstood' into
        'self.unread_tuple' -- no failure, nothing booked. The files
        themselves stand in 'self.configuration_tuple' ('begin'): an error
        of the configuration each, whatever the book holds of them."""
        entry = self.entry
        self.unread_tuple = tuple(pair for pair in unstood
                                  if untested_f(pair[1]))
        unstood = tuple(pair for pair in unstood if not untested_f(pair[1]))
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
                     if isinstance(reason, CNoPlaceText)}
        return (unstood, no_good_tuple, uncapped_db, unaccepted_tuple,
                absent_db)

    def _refused_said(self, emit):
        """RETURN: None. What is not run and not counted went out by 'emit':
        exploration's refusals, the silent candidates, a directory without
        a test; then 'dir-begun' with the count of its tasks."""
        entry     = self.entry
        directory = entry.directory
        unstood, no_good_tuple, uncapped_db, unaccepted_tuple, absent_db \
            = self.before_tuple
        for name, reason in entry.refused_tuple:
            if name in no_good_tuple or name in unaccepted_tuple \
               or name in uncapped_db or name in absent_db: continue
            emit("refused", directory=directory, task=name, text=reason)
        #  A TEST WHOSE HEADER DOES NOT READ IS NOT SAID HERE: the ERROR
        #  above says file and line, what the book holds of it is untested
        #  ('_terminal_said'), the run goes on and ends 2 ('tree-done',
        #  'unread_n').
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
            emit("no-test", directory=directory, text=untested)
        emit("dir-begun", directory=directory,
             task_n=len(entry.plan) + len(unstood) + len(no_good_tuple)
                    + len(unaccepted_tuple) + len(uncapped_db)
                    + len(absent_db))

    def _terminal_said(self, emit):
        """RETURN: None. A 'run-ended' went out by 'emit' for every case of
        the directory that is terminal before anything runs."""
        entry     = self.entry
        directory = entry.directory
        unstood, no_good_tuple, uncapped_db, unaccepted_tuple, absent_db \
            = self.before_tuple
        #  THE BOOK DOCUMENTS WHAT TESTS EXIST, and a test it records
        #  that no longer stands is a FAILING TEST, not a silence: the
        #  documentation and the tree disagree, and only a person can
        #  say which of the two is wrong. Reported exactly as a broken
        #  specification is -- terminal before anything runs, counted,
        #  and named in HINTS.
        for name, verdict in unstood:
            emit("run-ended", directory=directory, task=name,
                 task_kind="TEST", good=False, verdict=verdict)
        #  UNDER A FILE THAT DOES NOT READ: NO RESULT (ruled 2026-12-28).
        #  Never begun, so no line of the flow; the count is the run's.
        for name, verdict in self.unread_tuple:
            emit("run-ended", directory=directory, task=name,
                 task_kind="TEST", good=False, verdict="skipped",
                 report=verdict, skipped=True)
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
                                platform=reason.toolbox)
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

    def _dispatcher_made(self, emit):
        """RETURN: None. The dispatcher of the directory stands, its
        bookkeeper's lock held.

        Raises what the dispatcher's construction raises (a held lock)."""
        entry     = self.entry
        directory = entry.directory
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
        if kind == "started": return self._started(node)
        self.open_n -= 1
        if kind == "withdrawn": return self._withdrawn(node)
        if self._platforms_f(node, state, cause, record): return
        if self._not_executed_f(node, state, cause):      return
        if node.kind is E_TaskKind.FRAME:
            return _frame_told(node, state, record, self.entry.directory,
                               self.emit)
        if state in FAILURE_SET:
            self.state_db[node.name()] = state
            if node.kind is not E_TaskKind.TEST:
                self.step_fail_set.add(node.name())
        #  SAID, THEN BOOKED (intend/82 H-4, ruled 2026-12-28 "(b)"): the
        #  bookkeeper books when the event has arrived, and says what the
        #  booking has to say itself.
        failed = self._ended_said(node, state, cause, record)
        if node.kind is E_TaskKind.TEST: self._handed(record)
        return failed

    def _started(self, node):
        """RETURN: None. That the task 'node' started is said: 'run-begun';
        a FRAME task says nothing."""
        emit, directory = self.emit, self.entry.directory
        if node.kind is E_TaskKind.FRAME: return
        self.begun_set.add(node.name())
        emit("run-begun", directory=directory,
             task=node.name(), task_kind=node.kind.name)
        return

    def _withdrawn(self, node):
        """RETURN: None. The task 'node' was withdrawn: nothing is said of
        it -- but where the run ended at its first failure and the task had
        begun, its START is closed."""
        emit, directory = self.emit, self.entry.directory
        #  A TASK STOPPED WHERE THE RUN ENDED AT ITS FIRST FAILURE
        #  (run O-70): its START is closed 'END ... [UNTESTED]' (O-44).
        if self.abort_f and node.kind is not E_TaskKind.FRAME \
           and node.name() in self.begun_set:
            emit("run-ended", directory=directory,
                 task=node.name(), task_kind=node.kind.name,
                 good=False, verdict="skipped", skipped=True)
        elif node.kind is E_TaskKind.TEST:
            self.silent_set.add(node.name())
        return

    def _platforms_f(self, node, state, cause, record):
        """RETURN: bool, True where what ended the task 'node' is a
        platform's and not the task's: its platform is no longer functional,
        it ended with a provision error, or what it waited for was not
        reached. It is said as that -- no verdict, no booking --, and
        nothing more is to be said of it. False, else."""
        #  A CASE OF A PLATFORM NO LONGER FUNCTIONAL (spec/50 section 6;
        #  ruled 2026-12-08: "skipped, no entry in the book"): no
        #  verdict, no booking, no line -- the platform's NOTE counts it.
        if node.kind is not E_TaskKind.FRAME and self.skip_f(node, cause):
            #  A CASE THAT RAN, its platform gone since: its START is
            #  closed 'END ... [UNTESTED]' (O-44). So is that of a build.
            if node.kind in (E_TaskKind.TEST, E_TaskKind.BUILD) \
               and state in (E_TaskState.ENDED_BAD, E_TaskState.ENDED_GOOD):
                self.emit("run-ended", directory=self.entry.directory,
                          task=node.name(), task_kind=node.kind.name,
                          good=False, verdict="skipped", report=None,
                          skipped=True)
            elif node.kind is E_TaskKind.TEST:
                self.silent_set.add(node.name())
            return True
        #  A PROVISION ERROR IS THE PLATFORM'S (O-43): no verdict, no
        #  booking, no line.
        report_said = None if record is None else record.report
        if state is E_TaskState.ENDED_BAD and report_said in PROVISION_SET \
           and node.kind in PROVIDED_KIND_TUPLE:
            #  WHAT WAITS FOR A BUILD OR A DEPLOY THAT WAS NOT PROVIDED FOR
            #  is not provided for either, and counts under the same cause.
            if node.kind is not E_TaskKind.TEST:
                self.unreached_db[node.name()] = (report_said, record.detail)
            #  A BUILD is of no toolbox by itself: its cases are counted,
            #  each under its own.
            if node.kind is not E_TaskKind.BUILD:
                self.provision_note(node, report_said, record.detail)
            #  ITS START IS CLOSED: 'END ... <its word> [UNTESTED]' (O-44).
            self.emit("run-ended", directory=self.entry.directory,
                      task=node.name(), task_kind=node.kind.name,
                      good=False, verdict="skipped", report=report_said,
                      skipped=True)
            return True
        if cause is not None and state is E_TaskState.UNSUPPORTED \
           and node.kind in (E_TaskKind.TEST, E_TaskKind.DEPLOY):
            breaker = self.node_of(cause)
            if breaker is not None and breaker.name() in self.unreached_db:
                reached = self.unreached_db[breaker.name()]
                if node.kind is E_TaskKind.DEPLOY:
                    self.unreached_db[node.name()] = reached
                else:
                    self.silent_set.add(node.name())
                self.provision_note(node, *reached)
                return True
        return False

    def _not_executed_f(self, node, state, cause):
        """RETURN: bool, True where the task 'node' was not executed for a
        build or a deploy that failed, and the wish is lenient with that
        stage: neither is said, the case alone counted. False, else -- a
        test that was not built is noted in the book as that."""
        if node.kind in (E_TaskKind.TEST, E_TaskKind.DEPLOY) \
           and cause is not None and state is E_TaskState.UNSUPPORTED:
            breaker = self.cause_kind_of(cause)
            if breaker in (E_TaskKind.BUILD, E_TaskKind.DEPLOY):
                stage = breaker.name.lower()
                #  NOT EXECUTED: the case, and a deploy the build never
                #  fed -- neither said; the case alone counted.
                if stage in self.lenient_set:
                    if node.kind is E_TaskKind.TEST: self.unrun_n += 1
                    return True
                if node.kind is E_TaskKind.TEST \
                   and self.bookkeeper is not None:
                    self.bookkeeper.note_unbuilt(node.file, node.choice,
                                                 "%s-failed" % stage)
        return False

    def _ended_said(self, node, state, cause, record):
        """RETURN: bool | None, True where the task 'node' is said FAILED;
        None, else. Its 'run-ended' went out: verdict and cause named,
        report, detail and label read off its CRecord; one 'file-ended' per
        further file of it."""
        emit, directory = self.emit, self.entry.directory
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
        verdict = verdict_named(_verdict(state, node.kind), good_f, report)
        emit("run-ended", directory=directory,
             task=node.name(), task_kind=node.kind.name,
             good=good_f, verdict=verdict, **extra)
        #  ONE LINE PER EXTRA FILE (run O-64), under the case's.
        for file, comparator, file_good_f in file_verdict_tuple(record):
            emit("file-ended", directory=directory, task=node.name(),
                 file=file, comparator=comparator, good=file_good_f)
        return not good_f or None

    def _handed(self, record):
        """
        RETURN: None. The test run of 'record' went where the book is owed
                it: to the bookkeeper's side of the run ('CRunBook'), which
                books it and says what the booking has to say.

        A task that never ran (UNSUPPORTED: no record) and a dispatcher
        that keeps its own book owe nothing.
        """
        if record is None or record.booking is None: return
        #  A RUN THAT WAS HANDED A SINK FOR ITS RECORDS BOOKS NOTHING: the
        #  daemon of a remote host sends each home, to be booked there
        #  (spec/50 s.9; U-37).
        if self.record_sink is not None:
            self.record_sink(self.entry.directory, record)
            return
        self.book.heard(LOCAL_PLATFORM, self.entry.directory, record,
                        self.bookkeeper)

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
        #  A FILE THAT DOES NOT READ FAILS NOTHING (ruled 2026-12-28:
        #  "nothing failed"): its fault is the configuration's, and the
        #  run ends 2 by it. Any other fault stands in the directory.
        fault_f = any(getattr(fault, "file", None)
                      not in self.configuration_tuple
                      for fault in self.entry.fault_tuple)
        good_f  = not fail_db and not fault_f \
                  and not unstood and not no_good_tuple and not uncapped_db \
                  and not unaccepted_tuple
        #  THE COUNT IS OF CASES (the list of errors, D-141): a build or
        #  deploy that failed is counted by the cases that are red FOR IT,
        #  and by itself where there is none.
        by_case  = self._by_case_list(fail_db)
        optional = {}
        if by_case:         optional["by_case"]   = by_case
        if self.silent_set: optional["skipped_n"] = len(self.silent_set)
        emit("dir-done", directory=directory, good=good_f,
             fail_db=fail_db, **optional)
        self.done = CDirDone(good_f, len(fail_db) - len(by_case))
        return self.done

    def _by_case_list(self, fail_db):
        """
        RETURN: list of str, the names of the failed BUILD and DEPLOY nodes
                of this directory that A CASE IS RED FOR: a TEST that the
                node supports, itself or by way of a deploy, stands in
                'fail_db'; sorted. Such a node is counted by that case.

        FOR THIS NODE, not for any (ruled 2026-12-30, 23:02): under
        '--lenient' the cases of a failed build are untested, not red; an
        unrelated red case beside it does not take the build out of the
        count. MEASURED before (main 5fe2b6ce): it did -- '1 ok, 1 fail, 1
        untested' for a red case and a failed build.
        """
        plan    = self.entry.plan
        node_db = {node.name(): node for node in plan}
        result  = []
        for name in sorted(self.step_fail_set & set(fail_db)):
            pending, seen = [node_db[name].key()], set()
            while pending:
                key = pending.pop()
                if key in seen: continue
                seen.add(key)
                target = plan.node(key)
                if target is not None and target.kind is E_TaskKind.TEST \
                   and target.name() in fail_db:
                    result.append(name)
                    break
                pending.extend(plan.supports_db.get(key, ()))
        return result


class CTreeScheduler:
    """Executes a CTreePlan -- its directories' plans joined into ONE
    run plan, run through one workflow scheduler under one budget --
    emitting the report stream into a queue."""

    def __init__(self, dispatcher_factory, worker_max_n=None,
                 clock=None, strategy=None, lenient_set=frozenset(),
                 far_db=None, abort_on_fail_f=False, record_sink=None,
                 booked_sink=None):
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
                              unbooked, counted as untested, the run
                              INCOMPLETE -- instead of booked FAILED
                              (spec/50 D-9; plan/50 PF-4d).
        'abort_on_fail_f'     True: the FIRST task that ends FAILED ends
                              the run -- what runs is stopped, what
                              waits is not started, neither booked; a
                              'warning' says so where it happens,
                              'tree-done' counts them ('aborted_n';
                              run O-70).
        'record_sink'         a callable '(directory, record)': WHERE THE
                              RECORD OF A CASE GOES INSTEAD OF THE BOOK.
                              The daemon of a remote host hands one in
                              that sends the record home; nothing is
                              booked by this run then (spec/50 s.9, U-37).
                              None: the run books. AN ARGUMENT, no state
                              of the module (it was 'RECORD_SINK';
                              intend/82 o-1: "a plan handed in as an
                              argument leaves nothing to steer").
        'booked_sink'         a callable (dict): IT IS TOLD WHAT WAS BOOKED,
                              beside the book -- a 'platform.record' per
                              case, before a red one what the case printed
                              ('run_book.py'; spec/88 4.1). None: nobody
                              asks.
        """
        self.abort_on_fail_f    = bool(abort_on_fail_f)
        self.record_sink        = record_sink
        self.booked_sink        = booked_sink
        self.lenient_set        = frozenset(lenient_set)
        #  WHAT GOVERNS THE RUN, AS DATA: told to another host beside its
        #  plan (spec/50 s.9; intend/82 H-2) -- what the face made of its
        #  command line, without what holds here alone.
        self.far_db             = dict(far_db or {})
        self.dispatcher_factory = dispatcher_factory
        self.worker_max_n       = worker_max_n
        self.clock              = clock or _utc_now
        self.strategy           = strategy or E_RunStrategy.LINEAR

    async def run(self, tree_plan, queue, plan=None):
        """
        RETURN: None. Runs the run plan of 'tree_plan' under the
                budget; the report stream goes into 'queue'; one 'None'
                after 'tree-done' closes it. 'plan' is the run plan that
                was handed in ('orchestrator'); None: it is made here, of
                'tree_plan' ('plan_of').

        THE PLATFORMS OF THE RUN are walked by their steps, tasks of the
        run plan (spec/50 section 4); what is left of one on the way out
        -- a signal, a fault -- is ended here: a step in flight waited
        for, shut down, torn down ('platforms/way_out', E-55; the list of
        errors D-142 to D-144).

        A RUN THAT RAISES STILL ENDS ITS STREAM (plan/50 P-6): the error
        is said as a 'fault' -- its type, its text, where it was raised
        -- the traceback goes to stderr, and a 'tree-done' that is not
        good and the closing None follow, so the face reading the queue
        ends instead of waiting for ever.
        """
        walked_f = False
        try:
            await self._run(tree_plan, queue, plan)
            walked_f = True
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
            #  A PLAN WALKED TO ITS END has tried every step once, and has
            #  said what failed: a teardown that did not pass is not tried
            #  again. One that was broken off has not come to them.
            if not walked_f:
                ended_by_force(tree_plan.platform_tuple)
            for platform in tree_plan.platform_tuple:
                if platform.stage is E_PlatformStage.ACTIVE:
                    platform.shutdown()

    async def _run(self, tree_plan, queue, plan=None):
        """RETURN: None. 'run' without its last word on the platforms."""
        self.queue = queue
        await CTreeRun(self, tree_plan, queue,
                       self.plan_of(tree_plan) if plan is None
                       else plan).run()

    def plan_of(self, tree_plan):
        """RETURN: CTestPlan, the run plan of 'tree_plan' under the strategy
        of this run ('plan_made_of')."""
        return plan_made_of(tree_plan, self.strategy)


class CLocalPart:
    """THE PART OF THIS HOST: WHAT OPERATES A PLAN (intend/82 H-3, D-1, D-2).
    The run hands every host its plan; this is the host that the process
    itself is -- 'local' in the orchestrator's run, the host by its name
    where a daemon or an agent operates the plan that it was handed. It
    stands behind the interface that the proxy of another host has
    ('CHostPart'): made for a tree plan with the run's 'emit', 'run' is
    handed the plan and answers (good, failed, skipped).

    WHAT IT KNOWS WHILE IT GOES: the work of its directories, its platforms
    and those that broke, what could not be provided for, the task that
    ended the run. The CTreeScheduler 'owner' says how it runs: its
    dispatchers, its budget, what is lenient, whether the first failure
    ends it.

    WHO CALLS WHAT: the workflow scheduler ('live') calls 'dispatcher_of',
    'notify', 'broke' and 'settle' while it runs the plan; a directory's work
    (CDirectoryWork) calls back 'skipped_f' and 'provision_note'.
    """

    def __init__(self, owner, tree_plan, emit, book):
        self.owner     = owner
        self.tree_plan = tree_plan
        self.emit      = emit        # an event of the run, into its stream
        self.book      = book        # the bookkeeper's side of the run
        self.plan            = None  # the run plan, as it is handed ('run')
        self.unit_db         = {}    # directory -> CDirectoryWork
        self.ended_list      = []    # units whose last task ended
        self.platform_db     = {}    # name -> Platform
        self.step_dispatcher = None  # the platforms' steps'
        #  A PLATFORM NO LONGER FUNCTIONAL (spec/50 section 6; ruled
        #  2026-12-08 (b)): asked where one of its cases failed; gone, the
        #  cases still waiting on it are withdrawn, those still running
        #  end unbooked -- SKIPPED, no entry in the book -- and one NOTE
        #  after RESULTS counts them.
        #  platform -> [remedy, skip n, failure, step, log]
        self.broken_db    = {}
        #  launched tool -> the cases ended by force in it that it could not
        #  end inside (it states no 'end_call'), or the remedy of an
        #  'end_call' that failed (D-145)
        self.unended_db   = {}
        #  toolbox -> {(report, tool's detail): [skip n, first detail]} (O-43)
        self.provision_db = {}
        self.live         = None     # the workflow scheduler
        #  THE RUN ENDED AT ITS FIRST FAILURE ('--abort-on-first-fail',
        #  ruled 2026-12-16; run O-70): the task that failed, and the
        #  cases stopped or never started since.
        self.abort_db     = {"by": None, "skip_n": 0}
        #  a broken header met before the scheduler stood ('_aborted_by')
        self.abort_pending = None

    async def run(self, plan):
        """
        RETURN: (bool, int, int), good, the failed cases, and THE CASES
                WITHOUT A RESULT (untested): the run plan 'plan' that this
                host was handed was run under the owner's budget, and every
                directory of it has said its end.
        """
        tree_plan, owner = self.tree_plan, self.owner
        self.plan = plan
        self._stood()
        #  A DIRECTORY WITH NOTHING TO RUN (every case refused, [MISDEP],
        #  an empty selection) reports before the first task starts, in
        #  the tree's order (spec/49 C-12).
        #  UNDER '--abort-on-first-fail' A DIRECTORY THAT HOLDS A TEST WHOSE
        #  HEADER DOES NOT PARSE BEGINS HERE TOO: the error is known before
        #  anything runs, and the run ends on it before anything does
        #  (intend/80 o-9, ruled 2026-12-27, 08:04; '_aborted_by').
        for entry in tree_plan:
            unit = self.unit_db[entry.directory]
            runnable_f = unit.runnable_f()
            if runnable_f and not (owner.abort_on_fail_f
                                   and broken_app_tuple(entry.app_set,
                                                        entry.fault_tuple)):
                continue
            if self.begun(unit) and not runnable_f: await unit.end()

        self.live = CWorkflowScheduler(self.dispatcher_of,
                                       budget   = CBudget(owner.worker_max_n),
                                       notify   = self.notify,
                                       settle   = self.settle,
                                       broke    = self.broke,
                                       tool_jobs = tool_jobs_of(
                                           _limit_db(tree_plan), self.plan))
        if self.abort_pending is not None:
            self._aborted_by(*self.abort_pending)
        await self.live.run(self.plan)
        await self.settle()
        return self._result()

    def _result(self):
        """RETURN: (bool, int, int), what 'run' answers. UNTESTED is a case
        of the plan that came to no result: left unrun by a lenient stage,
        not provided for, its platform broken, or the run ended before it.
        What the wish did not want is no case of the plan and is not counted
        here."""
        done_list = [self.unit_db[entry.directory].done
                     for entry in self.tree_plan]
        assert all(done is not None for done in done_list), \
               "directories without an end: %s" \
               % [entry.directory for entry in self.tree_plan
                  if self.unit_db[entry.directory].done is None]
        provision_n = sum(entry[0] for report_db in self.provision_db.values()
                          for entry in report_db.values())
        return (all(done.good_f for done in done_list),
                sum(done.fail_n for done in done_list),
                self.unrun_n() + provision_n
                + sum(gone[1] for gone in self.broken_db.values())
                + self.abort_db["skip_n"]
                + sum(len(unit.unread_tuple)
                      for unit in self.unit_db.values()))

    def unrun_n(self):
        """RETURN: int, the cases that a lenient stage left not executed."""
        return sum(unit.unrun_n for unit in self.unit_db.values())

    def extra_db(self):
        """RETURN: dict, what this host adds to the counts of 'tree-done'
        beside failed and untested: 'aborted_n', 'unrun_n', 'unread_n' --
        each absent where there is nothing to say."""
        extra = {}
        if self.abort_db["by"] is not None:
            extra["aborted_n"] = self.abort_db["skip_n"]
        if self.unrun_n(): extra["unrun_n"] = self.unrun_n()
        unread_n = sum(len(unit.configuration_tuple)
                       for unit in self.unit_db.values())
        if unread_n: extra["unread_n"] = unread_n
        return extra

    def _stood(self):
        """RETURN: None. For the run plan that was handed in stand the work
        of every directory with its tasks, and the platforms with the
        dispatcher of their steps."""
        tree_plan, root = self.tree_plan, self.tree_plan.root
        node_db = {}
        for node in self.plan:
            node_db.setdefault(node.directory, []).append(node)
        self.unit_db = {entry.directory:
                            CDirectoryWork(root, entry,
                                           self.owner.dispatcher_factory,
                                           tuple(node_db.get(entry.directory,
                                                             ())),
                                           self.owner.record_sink)
                        for entry in tree_plan}
        #  THE PLATFORMS' STEPS (spec/50 section 4) serve the tree: their
        #  dispatcher is ready-made; a step that fails is said -- its
        #  tasks end UNSUPPORTED, each naming it.
        self.platform_db = {platform.name: platform
                            for platform in tree_plan.platform_tuple}
        self.step_dispatcher = PlatformStepDispatcher(
            self.platform_db, lambda line: self.emit("warning", text=line))

    def begun(self, unit):
        """RETURN: bool, True where the unit's door opened."""
        #  ITS BEGINNING MAY ALREADY SKIP CASES (a tool missing, O-55):
        #  the platform's NOTE must hear of them.
        unit.provision_note = self.provision_note
        try:
            unit.begin(self.emit)
            #  UNDER '--abort-on-first-fail' A BROKEN HEADER ENDS THE RUN
            #  WHERE IT IS MET (intend/80 o-9, ruled 2026-12-27, 08:04).
            for name in unit.configuration_tuple[:1]:
                self._aborted_by(name, unit.directory, "does not read")
            return True
        except Exception as error:                  # noqa: BLE001
            #  A HELD LOCK, A RAISING FACTORY: the directory is
            #  bad, the tree runs on (the old '_guarded').
            unit.broke(error)
            unit._released()
            self.emit("dir-done", directory=unit.directory,
                      good=False, fail_db={})
            unit.done = CDirDone(False, 0)
            return False

    def step_notify(self, kind, node, state=None, cause=None, record=None):
        """RETURN: None. A step that ended BAD: a CHECK, SETUP or
        LAUNCH leaves its platform's cases skipped, unbooked (ruled
        2026-12-08 (a), like NOT FUNCTIONAL; CHECK ruled 2026-12-11,
        run O-59) -- said with their count at the run's end; any
        other step (SHUTDOWN) said at once; so is a SETUP that did
        its work with what stood before (NOT RENEWED).
        Each is the console's NOTE after RESULTS (spec/50 s.6)."""
        noted_f = record is not None and record.good_f \
                  and record.report is not None
        if kind != "ended" or not (state is E_TaskState.ENDED_BAD
                                   or noted_f): return
        failure, remedy, log = _step_said(record)
        if not noted_f and node.kind in (E_TaskKind.CHECK, E_TaskKind.SETUP,
                                         E_TaskKind.LAUNCH):
            self.broken_db.setdefault(node.platform,
                                      [remedy, 0, failure,
                                       node.kind.name.lower(), log])
            return
        extra = {} if log is None else {"log": log}
        self.emit("platform-failed",
                  step=node.kind.name.lower(), failure=failure,
                  **_told(self.platform_db, node.platform, remedy), **extra)

    def provision_note(self, node, report, detail, platform=None):
        """RETURN: None. A case (or a deploy) the platform could not
        provide for, counted under its platform and report; a TEST
        alone counts as a skipped case. 'node' None: a case refused
        before the plan, its platform named by 'platform'."""
        name  = platform if platform is not None \
                else getattr(node, "platform", None) or "local"
        entry = self.provision_db.setdefault(name, {}) \
                                 .setdefault(_provision_key(report, detail),
                                             [0, detail])
        if entry[1] is None: entry[1] = detail
        if node is None or node.kind is E_TaskKind.TEST: entry[0] += 1

    def aborted(self, node):
        """RETURN: None. 'node' ended FAILED and the run is to end at
        its first failure: said once, where it happens; what runs is
        told to stop, what waits is withdrawn -- but a platform's
        SHUTDOWN, which still tidies up."""
        self._aborted_by(node.name(), node.directory, "failed")

    def _aborted_by(self, name, directory, what):
        """RETURN: None. As 'aborted', for what is called 'name' in
        'directory' and of which 'what' is said. Before the scheduler
        stands it is kept in 'self.abort_pending' and said when it does
        ('run')."""
        if not self.owner.abort_on_fail_f or self.abort_db["by"] is not None:
            return
        if self.live is None:
            if self.abort_pending is None:
                self.abort_pending = (name, directory, what)
            return
        self.abort_db["by"] = name
        running_n = self.live.abort(
            keep=lambda target: target.kind is E_TaskKind.SHUTDOWN)
        self.emit("warning",
                  text="NOTE: '--abort-on-first-fail': '%s' in '%s' %s "
                       "-- the run ends here; %s."
                       % (name, directory, what,
                          "nothing else was running" if running_n == 0
                          else "trying to stop %i running task(s) and "
                               "their processes" % running_n))

    def skipped_f(self, node, cause=None):
        """RETURN: bool, True where the task 'node' is to end
        skipped, unbooked -- its platform broken, or the step that
        left it unsupported a broken platform's -- counted then
        (a TEST alone counts). A BUILD is bound to what its cases are
        bound to."""
        bound = node if node.kind is not E_TaskKind.BUILD \
                else self._case_of(node) or node
        name = next((n for n in bound.unit_tuple if n in self.broken_db),
                    node.platform)
        if name not in self.broken_db and isinstance(cause, str):
            name = self.platform_db.get(self.plan.node(cause).platform) \
                   and self.plan.node(cause).platform
        gone = self.broken_db.get(name)
        if gone is None: return False
        if node.kind is E_TaskKind.TEST: gone[1] += 1
        return True

    def probed(self, node, field_db):
        """
        RETURN: dict, what the directory is to hear of the task 'node' that
                ended: 'field_db' as it came -- or, where a TEST or a BUILD
                ended bad and a tool that it took from a launched tool does
                not answer there, its record saying so: 'tool-not-provided',
                the platform's failure and not the test's.

        THE ERROR CHECKER (spec/63 D-61): nothing is asked of a launched
        tool before a case of it ends red. THEN ITS WAY IS ASKED FROM THE
        TOP (intend/80 F-4): the tool that was launched, then the tools
        that this case took from it -- and no other. The first that does
        not answer is the root. A BUILD THAT ENDS RED IS ASKED AS A TEST IS
        (ruled 2026-12-27, 12:19; measured before: a build that failed for
        a declared tool which its holder lacked was the test's failure). A
        case that did not run -- its record says that the platform did not
        provide for it -- asks nothing.
        """
        record = field_db.get("record")
        if field_db.get("state") is not E_TaskState.ENDED_BAD \
           or getattr(record, "report", None) in PROVISION_SET:
            return field_db
        case = self._case_of(node)
        if case is None: return field_db
        if node.kind is E_TaskKind.TEST \
           and getattr(record, "report", None) in FORCED_REPORT_SET:
            self.call_ended(case)
        entry     = self.unit_db[node.directory].entry
        needed_db = needed_db_of(entry, case.file, case.choice)
        for name in case.unit_tuple:
            self.probed_unit(name, needed_db.get(name, ()))
        text = lacking_text(entry, case.file, case.choice)
        if text is None: return field_db
        if record is None: record = CRecord(name=node.name(), good_f=False)
        return dict(field_db, record=replace(record,
                                             report="tool-not-provided",
                                             detail=text))

    def _case_of(self, node):
        """RETURN: CTask, the TEST by whose way the task 'node' is asked
        where it ended red: 'node' itself; for a BUILD the first case that
        it supports -- its tools are the application's, and what its build
        needs is among them; None for every other task, and for a build
        that supports no case."""
        if node.kind is E_TaskKind.TEST: return node
        if node.kind is not E_TaskKind.BUILD: return None
        key_list = list(self.plan.supports_db.get(node.key(), ()))
        while key_list:
            target = self.plan.node(key_list.pop(0))
            if target is None: continue
            if target.kind is E_TaskKind.TEST: return target
            key_list += self.plan.supports_db.get(target.key(), ())
        return None

    def call_ended(self, case):
        """
        RETURN: None. What the case 'case' started inside the launched
                tools it took is ended there: each that stands is told the
                word of the call ('LaunchedTool.call_ended'). One that
                states no 'end_call' is counted for the NOTE of the run's
                end; one whose 'end_call' fails is noted with its remedy.

        FOR A CASE WHOSE CALLER hwut ENDED BY FORCE (the list of errors
        D-145, ruled 2027-01-01): the caller of a tool is what hwut ends;
        the program behind it -- in a container -- runs on. A session that
        serves every choice of an application carries the application's
        word: both words are told.
        """
        whole = os.path.normpath(os.path.join(self.tree_plan.root,
                                              case.directory))
        word_list = [call_word(whole, case.file, case.choice)]
        if case.choice is not None:
            word_list.append(call_word(whole, case.file))
        for name in case.unit_tuple:
            platform = self.platform_db.get(name)
            if platform is None or name in self.broken_db \
               or platform.stage is not E_PlatformStage.ACTIVE \
               or not hasattr(platform, "call_ended"): continue
            for word in word_list:
                result = platform.call_ended(word)
                if result is None:
                    self.unended_db[name] = self.unended_db.get(name, 0) + 1
                    break
                if not result.good_f:
                    self.unended_db[name] = result.remedy
                    break

    def probed_unit(self, name, needed=()):
        """RETURN: None. The launched tool 'name' is asked whether it
        stands still, and for the tools 'needed' that a failed case took
        from it; where it does not stand, what waits for it is withdrawn."""
        platform = self.platform_db.get(name)
        if platform is None or name in self.broken_db \
           or platform.stage is not E_PlatformStage.ACTIVE: return
        alive = platform.functional(needed=needed)
        if alive.good_f: return
        self.broken_db[name] = [alive.remedy, 0, alive.failure.value,
                                "active", None]
        launch = CTask.step(E_TaskKind.LAUNCH, name, 1).key()
        self.live.withdraw_supported(
            launch, keep=lambda target: target.kind is E_TaskKind.SHUTDOWN)

    def dispatcher_of(self, node):
        """RETURN: the dispatcher that runs the task 'node'; None, where
        its directory is broken or its door did not open."""
        if node.kind in PLATFORM_STEP_KIND_SET: return self.step_dispatcher
        unit = self.unit_db[node.directory]
        if unit.broken_f: return None
        if not unit.begun_f and not self.begun(unit): return None
        return unit.dispatcher_of(node)

    def notify(self, kind, node, **field_db):
        """RETURN: None. What the workflow scheduler says of the task
        'node' ('started', 'ended', 'withdrawn', ...) has reached who
        reports it: the platforms' steps, or the work of its directory."""
        if node.kind in PLATFORM_STEP_KIND_SET:
            self.step_notify(kind, node, **field_db)
            return
        unit = self.unit_db[node.directory]
        #  A TASK ENDED BEFORE ITS DIRECTORY'S FIRST TASK STARTED: left
        #  unsupported by a platform's step, which serves the tree
        #  (spec/50 section 4). The directory begins now, to say it.
        #  MEASURED (2026-12-08): 'emit' was None, the run raised, the
        #  face waited for ever.
        if self._unbegun_withdrawn_f(kind, unit):
            #  THE RUN ENDED BEFORE THIS DIRECTORY BEGAN: it does not
            #  begin now to say nothing -- its cases are counted.
            if node.kind is E_TaskKind.TEST: self.abort_db["skip_n"] += 1
            unit.open_n -= 1
            if unit.open_n == 0: unit.done = CDirDone(True, 0)
            return
        #  '.done': the door never opened.
        if unit.done is not None \
           or not unit.begun_f and not self.begun(unit): return
        self._lent(unit)
        if kind == "withdrawn" and node.kind is E_TaskKind.TEST:
            self.skipped_f(node)                 # counted where withdrawn
            self.abort_db["skip_n"] += unit.abort_f
        #  THE PLATFORM IS ASKED BEFORE THE CASE IS SAID OR BOOKED
        #  (intend/56 o-1, ruled 2026-12-16 (b2); run O-69): the case
        #  that shows the loss is the platform's too. MEASURED before:
        #  asked after, that case stood red in the book.
        if kind == "ended": field_db = self.probed(node, field_db)
        if unit.notify(kind, node, **field_db): self.aborted(node)
        if unit.open_n == 0: self.ended_list.append(unit)

    def _unbegun_withdrawn_f(self, kind, unit):
        """RETURN: bool, True where the run was ended at its first failure
        and a task is withdrawn from the directory 'unit' that never
        began."""
        return self.abort_db["by"] is not None and kind == "withdrawn" \
               and not unit.begun_f and unit.done is None

    def _lent(self, unit):
        """RETURN: None. The work of a directory, 'unit', holds what it
        asks of the run while it reports a task."""
        unit.skip_f         = self.skipped_f
        unit.cause_kind_of  = lambda cause: self.plan.node(cause).kind
        unit.node_of        = self.plan.node
        unit.provision_note = self.provision_note
        unit.lenient_set    = self.owner.lenient_set
        unit.abort_f        = self.abort_db["by"] is not None
        unit.book           = self.book

    def broke(self, node, error):
        """RETURN: None. That the task 'node' raised 'error' is said: of
        a platform's step as a fault, else by its directory."""
        if node.kind in PLATFORM_STEP_KIND_SET:
            self.emit("fault", directory=".",
                      text="platform '%s': %s raised: %s"
                           % (node.platform, node.name(), error))
            return
        self.unit_db[node.directory].broke(error)

    async def settle(self):
        """RETURN: None. Every directory whose last task ended has said
        its end."""
        while self.ended_list:
            unit = self.ended_list.pop(0)
            if unit.done is None: await unit.end()

    def notes_said(self):
        """RETURN: None. One 'platform-failed' per platform that broke, with
        the count of its cases, and per kind of what a toolbox could not
        provide."""
        for name, (remedy, skip_n, failure, step, log) \
                in self.broken_db.items():
            extra = {} if log is None else {"log": log}
            self.emit("platform-failed", step=step, failure=failure,
                      **_told(self.platform_db, name,
                              "%s; %i case(s) skipped, not booked"
                              % (remedy, skip_n)), **extra)
        for name, left in sorted(self.unended_db.items()):
            self.emit("warning", text=(
                "NOTE: tool '%s' states no 'end_call': what %i case(s) "
                "that hwut ended by force started in it may still run "
                "there, until its shutdown." % (name, left)
                if isinstance(left, int) else
                "NOTE: tool '%s': %s -- what the case started in it may "
                "still run there, until its shutdown." % (name, left)))
        for name, report_db in self.provision_db.items():
            for (report, _), (skip_n, detail) in report_db.items():
                failure, what = PROVISION_SET[report]
                self.emit("platform-failed", step="provide", failure=failure,
                          **_told(self.platform_db, name,
                                  _provision_text(name, what, detail,
                                                  skip_n)))


class CTreeRun:
    """ONE RUN OF A TREE PLAN, by the CTreeScheduler 'owner': THE
    ORCHESTRATOR'S SIDE OF IT (intend/82 H-3). It announces the run, HANDS A
    PLAN TO EACH HOST -- this host its run plan 'plan', handed in and not
    made here (H-2), every other host its own through its proxy -- and
    gathers what each came to: the reports of the hosts that answer by
    one are booked, the directories that are gone are said, and
    'tree-done' holds the counts of all. Its report stream goes into
    'queue'.

    WHAT OPERATES A PLAN is 'CLocalPart', for this host; 'CHostPart' is the
    proxy of another.
    """

    def __init__(self, owner, tree_plan, queue, plan):
        self.owner     = owner
        self.tree_plan = tree_plan
        self.queue     = queue
        self.plan      = plan        # the run plan of this host, as handed
        #  THE BOOKKEEPER'S SIDE OF THE RUN: every host's records are handed
        #  to it (intend/82 H-4).
        self.book       = CRunBook(tree_plan, self.emit, owner.booked_sink)
        #  (directory, task) of every case whose end stands in the stream, of
        #  whatever host ('_left_said').
        self._ended_set = set()

    def emit(self, kind, **field_db):
        """RETURN: None. The event 'kind' with its fields, at the owner's
        clock, is in the stream."""
        self._put(event(kind, self.owner.clock(), **field_db))

    def _put(self, item):
        """RETURN: None. The event 'item', of this host or of another, is in
        the stream."""
        if item.get("kind") == "run-ended":
            self._ended_set.add((item.get("directory"), item.get("task")))
        self.queue.put_nowait(item)

    async def run(self):
        """RETURN: None. Every host of the run was handed its plan and has
        ended; 'tree-done' and the closing None are in the stream."""
        tree_plan = self.tree_plan
        _announced(tree_plan, self.emit)
        #  THE PARTS OF THE REMOTE HOSTS run beside the plan of this host,
        #  each by its daemon; their cases end in this stream, booked here
        #  (spec/50 s.9; U-62, U-37).
        far_task = asyncio.ensure_future(self._far_parts_run())
        local = CLocalPart(self.owner, tree_plan, self.emit, self.book)
        try:
            done_list = [await local.run(self.plan)]
            done_list += await far_task
            #  WHAT THE BOOK IS STILL OWED: a case that only a report has, of
            #  those that this run was to run (intend/82 H-4c).
            self.book.closed()
        finally:
            #  Also where somebody struck Ctrl-C: what is in hand is booked.
            self.book.written()
        self._left_said()
        self._ended(local, done_list)
        self.queue.put_nowait(None)

    async def _far_parts_run(self):
        """
        RETURN: list of (bool, int, int), per part of another host what it
                came to ('CHostPart.run'), and one entry for the cases that
                were left to nobody.

        THE FALLBACK (spec/63 S-6): WHAT IS NOT THE TEST'S FAULT GOES TO
        ANOTHER HOST. A host with a wire that fails leaves cases without a
        record; they are cut again among the hosts with a wire that stand
        in the file, provide what they need and have not failed in this run,
        and those hosts are handed a plan of them. A case with a record --
        OK or FAIL -- is a result and goes nowhere. Said, never silent: one
        NOTE per host that takes cases over, one for those left to nobody.
        """
        tree_plan = self.tree_plan
        done_list, lost_set = [], set()
        part_tuple = tree_plan.host_part_tuple
        while part_tuple:
            unit_list = [CHostPart(part, tree_plan, self.emit,
                                   self._put, self.book,
                                   self._others_f(part, lost_set))
                         for part in part_tuple]
            done_list += await asyncio.gather(
                *(unit.run(self._order_of(part))
                  for unit, part in zip(unit_list, part_tuple)))
            left_db = {unit.name: unit.left_case_tuple()
                       for unit in unit_list if unit.left_case_tuple()}
            lost_set |= set(left_db) | {unit.name for unit in unit_list
                                        if unit.lost_f}
            part_tuple, nobody_n = self._taken_over(left_db, lost_set)
            if nobody_n: done_list.append((False, 0, nobody_n))
        return done_list

    def _left_said(self):
        """
        RETURN: None. Per directory with cases that were OTHER HOSTS' and
                whose end nobody said, their number is in the stream.

        WHATEVER THE WAY BY WHICH THEY WERE LOST -- a report that is not
        there, is of another hwut, is cut; a host that does not answer, or
        did not provide; nobody left to take them over --: asked is what
        stands in the stream, not why. A 'dir-done' is this host's word and
        knows its own cases alone. MEASURED before (the list of errors
        D-146): '4 untested', exit 4, and each directory '[OK] 0/0'.
        """
        left_db = {}
        for part in self.tree_plan.host_part_tuple:
            for test, choice in part[2]:
                directory = os.path.dirname(test) or "."
                if (directory, task_of(os.path.basename(test), choice)) \
                   not in self._ended_set:
                    left_db[directory] = left_db.get(directory, 0) + 1
        for directory, left_n in sorted(left_db.items()):
            self.emit("dir-left", directory=directory, skipped_n=left_n)

    def _taker_tuple(self, case, lost_set):
        """RETURN: tuple of str, the hosts that may take the case 'case' over,
        in the order of the hosts file: each provides what it needs, is
        reached by a wire, is not this host, not lost in this run and not out
        of it: '--host' names whose cases are wanted, so no other host gets
        one."""
        need_db, _tie_db, hosts, out_f = self.tree_plan.cut_tuple
        if hosts is None or case not in need_db: return ()
        return tuple(name for name in need_db[case].host_tuple
                     if name not in lost_set and name != LOCAL_PLATFORM
                     and hosts.live_f(name) and not out_f(name))

    def _others_f(self, part, lost_set):
        """RETURN: bool, True where another host could take a case of
        'part' over, should its host fail: the part then says only that its
        cases have no result THERE."""
        if hasattr(part[1], "record_tuple"): return False
        return any(self._taker_tuple(case, lost_set | {part[0]})
                   for case in part[2])

    def _next_host(self, lost, case, lost_set):
        """RETURN: str, the host that takes the case 'case' over from the
        host 'lost': THE NEXT ONE IN THE HOSTS FILE THAT PROVIDES WHAT THE
        CASE NEEDS (ruled 2026-12-29) -- after the last the first --, of
        those that may still take one ('_taker_tuple');
        None, where there is none."""
        good = self._taker_tuple(case, lost_set)
        if not good: return None
        every = self.tree_plan.cut_tuple[0][case].host_tuple
        at    = every.index(lost) + 1 if lost in every else 0
        return next(name for name in every[at:] + every[:at] if name in good)

    def _taken_over(self, left_db, lost_set):
        """
        RETURN: (tuple, int), the parts of the hosts that take over the
                cases 'left_db' -- lost host -> its cases without a record
                --, and the number of cases left to nobody. Each is said.
        """
        if not left_db: return (), 0
        taker_db, nobody_n = {}, 0
        for lost, case_tuple in left_db.items():
            for case in case_tuple:
                taker = self._next_host(lost, case, lost_set)
                if taker is None: nobody_n += 1
                else:             taker_db.setdefault(taker, []).append(case)
        share_tuple = tuple(CShare(name, (), tuple(case_list))
                            for name, case_list in taker_db.items())
        lost_said = ", ".join("'%s'" % name for name in sorted(left_db))
        for share in share_tuple:
            self.emit("warning",
                      text="NOTE: FALLBACK: %i case(s) without a result on "
                           "%s run again on host '%s'."
                           % (len(share.case_tuple), lost_said, share.host))
        if nobody_n:
            self.emit("platform-failed", name="", step="fallback",
                      failure="NOT AVAILABLE",
                      text="FALLBACK: %i case(s) without a result on %s: "
                           "no other host is left for them; skipped, not "
                           "booked"
                           % (nobody_n, lost_said))
        return tuple(filter(None, (self.tree_plan.part_of(
                                       share.host, share.case_tuple)
                                   for share in share_tuple))), nobody_n

    def _order_of(self, part):
        """
        RETURN: dict, what the host of 'part' is told with 'plan.run' beside
                where it runs: ITS PLAN, made here, as data ('plan_data'),
                and what governs the run ('CTreeScheduler.far_db').

        A host that answers by a report was handed the plan of its share
        when the cut was written ('hwut.plan --json'): none is made for
        it here.
        """
        name, host = part[0], part[1]
        if hasattr(host, "record_tuple"): return dict(self.owner.far_db)
        plan = self.owner.plan_of(self.tree_plan.host_plan_of(name, part[2]))
        return dict(self.owner.far_db, plan=plan_data.data_of(plan))

    def _ended(self, local, done_list):
        """RETURN: None. What the run says at its end: the directories that
        are gone, the NOTEs of this host's platforms, and 'tree-done' with
        its counts. 'done_list': per host (good, fail n, untested n), this
        host ('local', a CLocalPart) first."""
        tree_plan = self.tree_plan
        self._gone_said()
        good_f = not tree_plan.fault_tuple and not tree_plan.gone_tuple \
                 and all(good for good, _, _ in done_list)
        fail_n = sum(fail for _, fail, _ in done_list) \
                 + len(tree_plan.gone_tuple) + self.book.red_n
        local.notes_said()
        self.emit("tree-done", good=good_f, fail_n=fail_n,
                  **self._count_db(local, done_list))

    def _gone_said(self):
        """RETURN: None. Every directory that the roster records and the
        disk does not hold is said: begun, one case failed, done."""
        #  A DIRECTORY THE ROSTER RECORDS AND THE DISK DOES NOT HOLD
        #  FAILS (CR-2, ruled 2026-11-20): one case, terminal, after the
        #  directories that ran -- a run must not stay green while tests
        #  disappear.
        for directory in self.tree_plan.gone_tuple:
            self.emit("dir-begun", directory=directory, task_n=1)
            self.emit("run-ended", directory=directory, task=GONE_NODE_NAME,
                      task_kind="TEST", good=False, verdict="directory-gone")
            self.emit("dir-done", directory=directory, good=False,
                      fail_db={GONE_NODE_NAME: "directory-gone"})

    def _count_db(self, local, done_list):
        """RETURN: dict, the counts of 'tree-done' beside 'fail_n';
        'local' and 'done_list' as in '_ended'."""
        tree_plan = self.tree_plan
        #  WHAT THE WISH DID NOT WANT is counted where the whole tree is
        #  known: the daemon of another host has a part of it. IT IS NO
        #  RESULT (ruled 2026-12-28): 'skip_n' says it, no closing number
        #  does.
        skip_n = tree_plan.wish_skipped_n \
                 if tree_plan.here == LOCAL_PLATFORM else 0
        #  A CASE OF THE RUN WITHOUT A RESULT IS UNTESTED, on whatever host
        #  (the same ruling): one number of the three results.
        untested_n = sum(untested for _, _, untested in done_list)
        #  THE OPTIONAL COUNTS ARE ABSENT WHEN ZERO: a receiver that
        #  does not know the field never meets it unless the run had
        #  something to say.
        extra = local.extra_db()
        if skip_n:                   extra["skip_n"] = skip_n
        if untested_n:               extra["untested_n"] = untested_n
        if tree_plan.not_run_n:      extra["not_run_n"] = tree_plan.not_run_n
        return extra


def _step_said(record):
    """RETURN: (str, str, str or None), what the record of a platform's step
    says of it: its failure, the remedy, its log -- 'FAILED' and 'no reason
    given', where there is no record or it does not say."""
    failure = (record.report if record else None) or "FAILED"
    remedy  = (record.detail if record else None) or "no reason given"
    return failure, remedy, record.log if record else None


def _announced(tree_plan, emit):
    """RETURN: None. What stands before the first run, sent by 'emit': the
    size of 'tree_plan', its faults, its warnings, what of it is not run."""
    #  THE WHOLE PLAN'S SIZE, counted exactly as each 'dir-begun'
    #  counts its own: what a progress display divides by.
    emit("tree-begun",
         directory_list=[entry.directory for entry in tree_plan]
                        + list(tree_plan.gone_tuple),
         task_n=sum(len(entry.plan)
                    + len(no_good_file_tuple(entry.refused_tuple))
                    + sum(1 for _, token
                          in selected_unstood(tree_plan.root, entry)[0]
                          if not untested_f(token))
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


def _told(platform_db, name, text):
    """RETURN: dict, 'name' and 'text' of a failure of the launched tool
    'name': the toolbox it is taken from -- what a word of the command line
    takes out --, and the tool before the text."""
    box = getattr(platform_db.get(name), "toolbox", name)
    return {"name": box, "text": text if box == name
                                 else "'%s' -- %s" % (name, text)}


def _frame_told(node, state, record, directory, emit):
    """RETURN: True, where the handler 'node' of 'directory' ended badly;
    None, else, and where the tool it needs did not start: that tool's NOTE
    says it. Its end is sent by 'emit' otherwise."""
    if state is E_TaskState.UNSUPPORTED: return None
    good_f = state is E_TaskState.ENDED_GOOD
    extra  = {}
    if not good_f:
        extra["command"] = directory_script.shown(node.command or "")
        extra["exit"] = getattr(record, "exit", None) or "failed"
    emit("frame", directory=directory, role=node.role, good=good_f, **extra)
    return not good_f or None


def _provision_text(name, what, detail, skip_n):
    """RETURN: str, what the toolbox 'name' does not provide: 'what', and
    'detail' in brackets where there is one; 'detail' alone, its remedy last,
    where no toolbox is concerned ('name' is ''). 'skip_n' cases are skipped
    for it."""
    skipped = "%i case(s) skipped, not booked" % skip_n
    if not name:
        head, mark, remedy = detail.partition(" => ")
        return "%s; %s%s%s" % (head, skipped, mark, remedy)
    return "%s%s; %s" % (what, " (%s)" % detail if detail else "", skipped)


def _provision_key(report, detail):
    """RETURN: (str, a str or None), what the cases skipped for one cause
    are counted under: a tool that is not to be had counts apart from
    another, each its own NOTE; every other report counts as one."""
    return report, detail if report == "tool-not-provided" else None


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


def book_case_tuple(directory):
    """
    RETURN: tuple[str], the name of every case THE BOOK HOLDS of the
            directory -- 'test-a.sh x', 'test-b.sh' --, by test, then
            choice. The rows of a case's extra files (run O-64) are no
            cases. Empty where no book stands or it cannot be read: A BOOK
            THAT CANNOT BE READ SAYS NOTHING.
    """
    try:
        book = Bookkeeper(directory)
        return tuple(test if choice is None else "%s %s" % (test, choice)
                     for test in book.tests()
                     for choice in book.choices(test)
                     if choice is None or file_row_split(choice) is None)
    except (OSError, ValueError):
        return ()


def unstood_tuple(directory, app_set, fault_tuple, conf_fault_tuple=()):
    """
    RETURN: tuple[(str, str)], one (case name, token) for every case of a
            directory THAT IS DECIDED BEFORE ANYTHING RUNS, by test, then
            choice:

            UNDER A FILE OF THE USER'S THAT DOES NOT READ, what THE BOOK
            HOLDS -- UNTESTED, with the token as its why:
              'conf-broken'   a configuration that governs the directory
                              ('conf_fault_tuple', ND7): every case that
                              the book holds of the directory
              'spec-broken'   a test whose header does not parse: every
                              case that the book holds of that file;
                              where it holds none, THE FILE AS ONE TEST
                              RUN WITHOUT A CHOICE
            WHERE THE CONFIGURATION READS, what the book holds and the
            directory no longer declares -- A FAILURE:
              'test-vanished', 'test-choice-vanished'

    WHICH OF THE TWO A TOKEN IS, the table of the classes says
    ('protocol/failure_class.py untested_f'): this function judges, the
    table names the result.

    A RESULT IS OK, FAIL OR UNTESTED (ruled 2026-12-28, Frank-Rene, 10:01:
    "UNTESTED documents the absence of a result"; 10:08, of a header that
    does not read: "So UNTESTED, if a book entry already exists. if not,
    play and accept cannot operate."). NOTHING IS BOOKED BY IT: untested is
    the absence of a verdict, judged from the tree as it stands. It takes
    back intend/80 o-9 as built ("if test existed before => all test runs
    missing error": 'no-app [FAIL]' beside a refusal, spec/63 E-85).

    A FILE WHOSE HEADER DOES NOT READ AND OF WHICH THE BOOK HOLDS NOTHING
    IS ONE TEST RUN WITHOUT A CHOICE (ruled 2026-12-28, 19:26, Frank-Rene:
    "the hindering is that we cannot claim a choice, so we note the test
    run as without choice."): untested, counted, nothing booked. When the
    header reads again its choices appear and the row without a choice is
    gone -- nothing was booked under it.

    ONE LAW, EVERY READER (services E-128; spec/63 D-71): the run, the
    reports and through them the gate ask this function, and the tree,
    directly. The run never reaches the first branch -- it refuses a
    configuration that does not read before anything runs
    ('conf_unread_tuple') --; the reports do, and say what the book holds.
    """
    if conf_fault_tuple:
        #  THE BOOK, NOT THE DECLARATION: what a directory declares under a
        #  configuration that does not read is not known.
        return tuple((name, CONF_BROKEN)
                     for name in book_case_tuple(directory))
    broken_set = set(broken_app_tuple(app_set, fault_tuple))
    unread = tuple((name, SPEC_BROKEN) for name in book_case_tuple(directory)
                   if name.partition(" ")[0] in broken_set) \
             if broken_set else ()
    held_set = {name.partition(" ")[0] for name, _ in unread}
    unread  += tuple((file, SPEC_BROKEN)
                     for file in sorted(broken_set - held_set))
    #  A FILE THAT DOES NOT READ IS NOT GONE: it is no application of the
    #  app set, and the book's rows of it are not said vanished.
    later = tuple(pair for pair in vanished_tuple(directory, app_set)
                  if pair[0].partition(" ")[0] not in broken_set)
    #  ONE ORDER ON EVERY PAGE (2026-10-19, "order must be the same"):
    #  by test, then choice -- the order the report and HINTS stand in.
    return tuple(sorted(unread + later,
                        key=lambda pair: tuple(pair[0].partition(" ")[::2])))


def asked_unstood(wish, directory, app_set, fault_tuple, conf_fault_tuple=()):
    """
    RETURN: tuple[(str, str)], what 'unstood_tuple' says of the directory,
            AS A REPORT IS ASKED FOR IT by 'wish': a case without a result
            is left out where the wish asks for verdicts and not for the
            untested ('--fail', '--pass', '--unaccepted' without
            '--untested') -- A CASE THAT WAS NOT ASKED FOR IS NO RESULT
            (ruled 2026-12-28). A failure stands whatever the wish
            (services E-128).
    """
    unstood = unstood_tuple(directory, app_set, fault_tuple, conf_fault_tuple)
    if wish.untested_f or not (wish.fail_f or wish.pass_f
                               or wish.unaccepted_f):
        return unstood
    return tuple(pair for pair in unstood if not untested_f(pair[1]))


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
            split in two -- [0] those of a test the run selected, or all
            where the run selected every test the directory declares, or
            none: counted, failed or untested as their token says; [1]
            those of a test it did not select: not counted -- the book's
            orphans said as a NOTE (B-28), a case under a file that does
            not read not at all: A CASE THAT WAS NOT ASKED FOR IS NO RESULT
            (ruled 2026-12-28).
    """
    unstood = unstood_tuple(os.path.normpath(os.path.join(root,
                                                          entry.directory)),
                            entry.app_set, entry.fault_tuple,
                            entry.conf_fault_tuple)
    #  A FILE THE WISH LEAVES OUT ('--exclude <file>') IS NO RESULT, though
    #  its header does not read (D-136).
    excluded = getattr(entry, "excluded_file_tuple", ())
    unstood  = tuple(pair for pair in unstood
                     if pair[0].partition(" ")[0] not in excluded)
    declared = {app.source_file for app in entry.app_set} \
               if entry.app_set is not None else set()
    selected = {node.file for node in entry.plan
                if getattr(node, "kind", None) is E_TaskKind.TEST}
    selected |= {name.partition(" ")[0]
                 for name, _ in entry.refused_tuple}
    if not selected or declared <= selected:
        return unstood, ()
    def aside_f(pair):
        """RETURN: bool, 'pair' is of a test not selected."""
        return pair[0].partition(" ")[0] not in selected
    return tuple(p for p in unstood if not aside_f(p)), \
           tuple(p for p in unstood if aside_f(p))


def _determined(tree, root, wish, decision_db, here, label_view,
                build_interview, toolbox_tuple, in_part_f=None):
    """
    RETURN: (CTreePlan, CCasePlaces), the explored 'tree' below 'root'
            determined for 'wish' on the host 'here', its directories decided
            as 'decision_db' says: every case with its place, the tools to be
            launched for them named; and the places of its cases.

    'toolbox_tuple' is (the project's root, the toolboxes defined).
    'in_part_f', where given, says of a case -- (test below 'root', choice) --
    whether it is of the PART of the host 'here': no other case is in.

    ONE FUNCTION FOR EVERY HOST (intend/82 H-2): the tree plan of 'local' and
    the one made here for the part of another host are determined by it.

    Raises PlatformRefused where a configuration does not read or a case
    cannot be placed by the configuration's fault.
    """
    factory = None
    if wish.asks_base_f():
        def factory(directory):
            return Bookkeeper(os.path.normpath(os.path.join(root, directory)))
    outermost, defined = toolbox_tuple
    places = CCasePlaces(root, outermost, defined, decision_db, here,
                         wish.host_out_f)
    gate   = places.gate if in_part_f is None \
             else places.part_gate(in_part_f)
    #  WHAT THE HOST STATES STANDS OVER THE LIMITS OF ITS CASES, once, before
    #  anything reads them (intend/85 laws 31, 33).
    if wish.hosts is not None:
        tree = tree_with_caps(tree, wish.hosts.caps_of(here))
    tree_plan = determine_tree(tree, wish,
                               bookkeeper_factory = factory,
                               build_interview    = build_interview,
                               label_view         = label_view,
                               case_gate          = gate,
                               case_place         = places.of_directory)
    #  A CONFIGURATION THAT DOES NOT READ IS REFUSED BEFORE ANYTHING RUNS
    #  (intend/80 o-9, ruled 2026-12-27, "a"): 'hwut.conf' and
    #  'HWUT_ROOT/setup.conf' govern MANY cases; none of them is counted
    #  as failing (services E-190 did), none is run, nothing beside them
    #  either -- "we should not work on trash".
    unread_tuple = conf_unread_tuple(tree_plan)
    if unread_tuple:
        raise PlatformRefused(("\n" + " " * 9).join(unread_tuple))
    #  A CASE'S CONFIGURATION ERROR, as a directory's: refused before the
    #  run (P-2, P-5, P-8), attributed to no test run (P-4).
    configuration_list = place_faults_grouped(list(dict.fromkeys(
        reason for entry in tree_plan for _name, reason in entry.refused_tuple
        if configuration_refusal_f(reason))))
    if configuration_list:
        raise PlatformRefused(("\n" + " " * 9).join(configuration_list))
    #  THE PLATFORMS THE RUN'S APPLICATIONS RUN ON (plan/50 PF-C, PF-3):
    #  each checked by its CHECK task in the run -- one not available is
    #  skipped, exit 4 (run O-59; it stopped the run before, U-50, D-6);
    #  its setup, launch and shutdown are tasks of the run plan too
    #  ('run_plan.platform_step_of').
    tree_plan = _provided(tree_plan, places)
    _refused_one_deploy(tree_plan)
    return tree_plan, places


def host_tree_plan_of(root, wish, name, case_tuple, tree, decision_db,
                      label_view=None, build_interview=None):
    """
    RETURN: CTreePlan, the tree plan of the PART of the host 'name' -- its
            cases 'case_tuple', of (test below 'root', choice) -- MADE HERE,
            as that host decides it (intend/82 H-2; spec/63 E-104: one plan
            per host).

    'tree' is the explored tree of the run and 'decision_db' its directories
    as 'local' decided them ('_walked'): nothing is walked again. What differs
    from the determination of 'local':

        the hosts       'name' provides what the hosts file says; every other
                        tool is somewhere else ('hosts_conf.handed')
        who decides     'name': a tool of it is launched for its cases
        nothing probed  what 'name' lacks is its own to say, where it runs
        the gate        no case but those of its part

    Raises PlatformRefused as '_determined' does.
    """
    #  WHOSE THE CASES ARE is settled by the cut: they are this part.
    far_wish  = replace(wish, hosts=handed(name, wish.hosts.tools_of(name),
                                           wish.hosts.caps_of(name),
                                           name in wish.hosts.toolless_tuple),
                        host_tuple=(), excluded_host_tuple=())
    decide    = decider(root, far_wish, name, absent=())
    far_db    = {path: decide(path, tuple(decision.platform_tuple or ()))
                 for path, decision in decision_db.items()}
    outermost = root_conf_directory(root)
    defined   = defined_of(outermost, far_wish.hosts,
                           far_wish.out_host_set())
    tree_plan, _places = _determined(
        tree, root, far_wish, far_db, name, label_view, build_interview,
        (outermost, defined), frozenset(case_tuple).__contains__)
    return replace(tree_plan, here=name)


def _local_determined(tree, root, wish, decision_db, label_view,
                      build_interview, in_part_f):
    """
    RETURN: CTreePlan, the cases of which 'in_part_f' says True: THE SECOND
            DETERMINATION OF 'local' (spec/63 E-132): the cut gave this host a share of cases that another host before
            it in the hosts file could take too. What 'local' provides is
            taken from this host now; the plan holds every case that is not
            another host's. None is in it, where '--host' names others.

    The first determination stands for the others: what they are handed is
    cut from it.
    """
    own_wish  = replace(wish, hosts=wish.hosts.with_local_first())
    outermost = root_conf_directory(root)
    defined   = defined_of(outermost, own_wish.hosts,
                           own_wish.out_host_set())
    decide    = decider(root, own_wish, LOCAL_PLATFORM)
    own_db    = {path: decide(path, tuple(decision.platform_tuple or ()))
                 for path, decision in decision_db.items()}
    return _determined(tree, root, own_wish, own_db, LOCAL_PLATFORM,
                       label_view, build_interview,
                       (outermost, defined),
                       in_part_f)[0]


def _walked(root, wish, here=LOCAL_PLATFORM):
    """
    RETURN: tuple, what the walk below 'root' decided for 'wish' --
              [0] the explored tree
              [1] dict, path -> the decision RUN (here, its platform
                  'local' or a toolbox)
              [2] list, the decisions NOT RUN, each at its outermost
    """
    decide       = decider(root, wish, here)
    decision_db  = {}                  # path -> the decision RUN
    not_run_list = []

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
    return tree, decision_db, not_run_list


def _owned_function(root, wish, label_view, walked):
    """
    RETURN: callable, 'owned(decision, label_f=True)' -> tuple of str, the
            test directories, relative to 'root', that 'decision' holds
            (none below a deeper decision) and the wish's directory rules
            want -- and, with 'label_f' and a label the wish asks, of
            which the label may select a run ('label.selects_below_f').
    """
    _, decision_db, not_run_list = walked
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


def missing_toolbox_tuple(root, wish, label_view=None):
    """
    RETURN: tuple of (str, str, tuple of str), one per tool that the next
            'hwut.run' below 'root' must launch and that is not ready now
            (its 'is_ready'): the toolbox it is taken from, why -- the tool
            and what its probe misses --, and the test directories (relative
            to 'root') that need it, in the order of the walk. Empty where
            every one is ready. Launches nothing.

    Raises PlatformRefused as 'decision_tuple' does.
    """
    tree_plan  = orchestrate(root, wish, label_view=label_view)
    found_list = []
    for unit in tree_plan.platform_tuple:
        ready_f, why = unit.is_ready()
        if ready_f: continue
        found_list.append((
            unit.toolbox, "'%s': %s" % (unit.name, why),
            tuple(entry.directory for entry in tree_plan
                  if any(unit.name in node.unit_tuple
                         for node in entry.plan))))
    return tuple(found_list)


def orchestrate(root, wish, build_interview=None, label_view=None,
                here=LOCAL_PLATFORM, case_set=None):
    """
    RETURN: CTreePlan, what 'wish' comes to on the tree below 'root':
            explored under the configuration tree, determined per
            directory (P-17). 'here' is the host that it is decided on:
            'local'; in the daemon of another host that host's name -- its
            tools are probed there (D-12). 'case_set', where given, is of
            (test below 'root', choice): the cases of the plan that this
            host was handed -- no other case is in, whatever 'wish' says.
            Not given, it is what a plan file says the cases of the run are
            ('CHosts.case_set'), where the hosts come from one.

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
    #  '--host' ASKS THE CUT HERE, whatever face hands the wish in.
    wish = replace(wish, cut_f=True)
    if case_set is None: case_set = getattr(wish.hosts, "case_set", None)
    #  THE REFUSALS FIRST (o-52, o-53): raised before anything is walked.
    decision_tuple(root, wish, here)
    #  EACH DIRECTORY DECIDED ON ITS OWN (intend/45 R-4): the walk asks the
    #  gate at every level; what runs is entered, what no platform takes
    #  is not run, and said once, at its outermost directory.
    walked = _walked(root, wish, here)
    tree, decision_db, not_run_list = walked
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
    defined   = defined_of(outermost, wish.hosts, wish.out_host_set())
    tree_plan, places = _determined(tree, root, wish, decision_db, here,
                                    label_view, build_interview,
                                    (outermost, defined),
                                    None if case_set is None
                                    else case_set.__contains__)
    #  THE CUT, AND 'local' IN IT (spec/63 E-132): where this host stands
    #  behind another in the list of a toolbox, the cut gives it a share,
    #  and it is determined a second time, with that share.
    cut_tuple   = _share_tuple(places, wish)
    far_set     = frozenset(case for share in cut_tuple
                            if share.host != LOCAL_PLATFORM
                            for case in share.case_tuple)
    #  WHOSE CASES ARE WANTED (intend/85 S-15) is asked of the cut as it was
    #  made: what another host has is out, and falls to nobody.
    share_tuple = tuple(replace(share, case_tuple=())
                        if wish.host_out_f(share.host) else share
                        for share in cut_tuple)
    local_out_f = here == LOCAL_PLATFORM and wish.host_out_f(LOCAL_PLATFORM)
    if wish.hosts is not None and (local_out_f or here == LOCAL_PLATFORM
           and any(share.host == LOCAL_PLATFORM and share.case_tuple
                   for share in share_tuple)):
        tree_plan = _local_determined(
                        tree, root, wish, decision_db, label_view,
                        build_interview,
                        lambda case: not local_out_f and case not in far_set)
    tree_plan  = _inside_wish(tree_plan, wish, share_tuple)
    note_tuple = host_note_tuple(wish) \
                 + pending_move_note_tuple(tree_plan) \
                 + start_note_tuple((reason for entry in tree_plan
                                     for _name, reason in entry.refused_tuple),
                                    wish.ignored_cap_tuple)
    not_run_n, said_list = 0, []
    #  WHAT ONLY HOSTS THAT ARE TAKEN OUT COULD RUN IS OUTSIDE THE WISH
    #  (platforms P-6, ruled 2026-12-01): no NOTE, no marker, not counted -- a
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
    part_tuple  = host_part_tuple(places, wish, share_tuple)

    def host_plan_of(name, case_tuple=None):
        """RETURN: CTreePlan of the part of the host 'name', made here: of
        the cases 'case_tuple', of (test below 'root', choice) -- a share of
        the cut --; of its part of this run, where none are given."""
        if case_tuple is None:
            case_tuple = next(part[2] for part in part_tuple
                              if part[0] == name)
        return host_tree_plan_of(root, wish, name, case_tuple, tree,
                                 decision_db, label_view, build_interview)

    return replace(tree_plan,
                   here          = here,
                   host_plan_of  = None if wish.hosts is None
                                   or here != LOCAL_PLATFORM else host_plan_of,
                   warning_tuple = tree_plan.warning_tuple + note_tuple,
                   not_run_tuple = tuple(said_list),
                   not_run_n     = not_run_n,
                   gone_tuple    = roster_gone_tuple(root, wish),
                   host_part_tuple = part_tuple,
                   share_tuple     = share_tuple,
                   cut_tuple       = (dict(places.host_need_db),
                                      dict(places.host_tie_db), wish.hosts,
                                      wish.host_out_f),
                   part_of         = lambda name, case_tuple: next(iter(
                       host_part_tuple(places, wish,
                                       (CShare(name, (), case_tuple),))),
                       None),
                   report_fold     = report_fold_of(
                       part_tuple, wish.hosts,
                       ((entry.directory, node.name())
                        for entry in tree_plan for node in entry.plan
                        if node.kind is E_TaskKind.TEST)))



def _share_tuple(places, wish):
    """
    RETURN: tuple of CShare, who of the hosts of 'wish' has which of the
            cases of the run that are another host's ('places', a
            CCasePlaces): THE CUT. Made here ('plan/share.py') -- or READ, where the run
            was told where the plan stands that 'hwut.plan --json' wrote
            (spec/63 o-24 (a)): the plan that a host was handed is the one
            statement of what it has, and no second cut is made beside it.
            Each says what its host must know to place its cases as they
            were placed here: its section of the plan file holds what a
            wire brings. Empty without hosts.

    THE CUT IS MADE WITHOUT A HOST THAT '--exclude-host' TAKES OUT: no case is
    placed on it, the others that provide the same have its cases (spec/63
    D-93). Where it is read, the share of such a host is in it, and out of
    the run ('orchestrate').

    Raises PlatformRefused where the cut that was read leaves a case of
    this run to nobody.
    """
    hosts = wish.hosts
    if hosts is None: return ()
    return tuple(_share_handed(hosts, share) for share in _cut(places, hosts))


def _share_handed(hosts, share):
    """RETURN: CShare, 'share' with what its host must know to place its
    cases as they were placed here ('host_part.handed_db_of')."""
    return replace(share, handed_db=handed_db_of(hosts, share.host))


def _cut(places, hosts):
    """RETURN: tuple of CShare, the cut as '_share_tuple' says it. Raises
    PlatformRefused as said there."""
    if hosts.cut is None:
        return share_tuple_of(
                   places.host_need_db, places.host_tie_db,
                   [name for name, _ in hosts.provide_tuple],
                   None if hosts.durations is None
                   else hosts.durations.weights(places.host_need_db))
    share_tuple, left_tuple = share_tuple_read(hosts.cut, places.host_need_db)
    if left_tuple:
        test, choice = left_tuple[0]
        raise PlatformRefused(
            "%s %i case(s) of this run %s in no share of the plan that "
            "'--plan' names: %s%s => 'hwut.plan %s --json=<file>' cuts "
            "them, with the selection of this run"
            % (CONFIGURATION_OPENER, len(left_tuple),
               "is" if len(left_tuple) == 1 else "are",
               "'%s'" % " ".join(filter(None, (shown_path(test), choice))),
               "" if len(left_tuple) == 1 else ", ...",
               shown_path(hosts.file)))
    return share_tuple


#  WHAT STANDS UNDER THE FAULTS OF A CONFIGURATION THAT DOES NOT READ.
CONF_UNREAD_REMEDY = "=> a configuration that does not read governs " \
                     "nothing: set it right ('hwut.config.show' reads it " \
                     "back), then call again"


def conf_unread_tuple(tree_plan):
    """
    RETURN: tuple of str, the refusal of a run whose configuration does not
            read: one line per fault of a 'hwut.conf' or
            'HWUT_ROOT/setup.conf' that the walk of 'tree_plan' read --
            one that governs a directory of it, and one that the descent
            passed on its way (a directory the wish left out) -- the file
            as from where the run is called, line, column, what is wrong;
            each fault once, in the order of the walk -- and the remedy
            as the last line.
            Empty, where every configuration reads.
    """
    line_db = {}
    for fault in tree_plan.fault_tuple:
        if conf_fault_f(fault):
            line_db.setdefault("%s %s" % (CONFIGURATION_OPENER, fault))
    for entry in tree_plan:
        own_set = {id(fault) for fault in entry.fault_tuple}
        for fault in entry.conf_fault_tuple:
            #  ITS OWN 'hwut.conf' IS NAMED FROM ITS DIRECTORY, one above
            #  it from the root: both are said from the root.
            if id(fault) in own_set:
                fault = replace(fault, file=os.path.normpath(
                    os.path.join(entry.directory, fault.file))
                    .replace(os.sep, "/"))
            line_db.setdefault("%s %s" % (CONFIGURATION_OPENER, fault))
    if not line_db: return ()
    return tuple(line_db) + (CONF_UNREAD_REMEDY,)


def _inside_wish(tree_plan, wish, share_tuple):
    """
    RETURN: CTreePlan, 'tree_plan' without the directories of which the wish
            leaves no case in by what they require or whose they are
            ('--toolbox', '--host' and their opposites): nothing of them is
            run, said or shown, as of one that is not entered; with all of
            them, where no such word stands.

    One with a fault stays -- what cannot be read cannot say where it runs --,
    and one of which another host runs a part ('share_tuple').
    """
    host_set = {os.path.dirname(name) or "."
                for share in share_tuple if share.host != LOCAL_PLATFORM
                for name, _ in share.case_tuple}
    if host_set:
        #  A DIRECTORY WHOSE CASES RUN ON ANOTHER HOST is not empty.
        tree_plan = replace(tree_plan, entry_tuple=tuple(
            replace(entry, report_tuple=_not_empty_tuple(entry))
            if _name_of(entry.directory) in host_set else entry
            for entry in tree_plan))
    if not wish.asks_toolbox_f() and not wish.asks_host_f(): return tree_plan
    return replace(tree_plan, entry_tuple=tuple(
        entry for entry in tree_plan
        if len(entry.plan) or _not_empty_tuple(entry) or entry.refused_tuple
           or entry.fault_tuple or entry.conf_fault_tuple
           or _name_of(entry.directory) in host_set))


def _name_of(directory):
    """RETURN: str, the directory 'directory' of a tree as the cases of a
    share name it: normal, with '/' on every system."""
    return os.path.normpath(directory).replace(os.sep, "/")


def _not_empty_tuple(entry):
    """RETURN: tuple, the reports of the directory 'entry' of a tree plan,
    without the one that nothing of it answers the wish."""
    return tuple(report for report in entry.report_tuple
                 if str(report) != EMPTY_SELECTION_STR)


def _provided(tree_plan, places):
    """
    RETURN: CTreePlan, 'tree_plan' with its 'platform_tuple' -- the tools to
            be launched for its cases and handlers, UNPREPARED -- and each
            entry told where its cases and handlers run ('places', a
            CCasePlaces).

    ONE WHOSE CHECK FAILS IS NOT REFUSED HERE (ruled 2026-12-11, run O-59;
    U-50, D-6 before): its CHECK task fails in the run, its cases are
    skipped, unbooked, the NOTE, exit 4 -- the machine's state, not the
    author's fault.
    """
    entry_list, place_list = [], []
    for entry in tree_plan:
        directory = os.path.abspath(os.path.join(tree_plan.root,
                                                 entry.directory))
        case_list = [(node.file, node.choice) for node in entry.plan
                     if node.kind is E_TaskKind.TEST]
        of_case    = places.of_directory(directory, entry.app_set)
        of_handler = places.of_handlers(directory, entry.app_set)
        place_list += [of_case(*case) for case in case_list]
        place_list += [places.place(directory, entry.app_set, file, None)
                       for file in dict.fromkeys(f for f, _ in case_list)
                       if built_f(entry.app_set.app_db.get(file))]
        if case_list:
            place_list += [of_handler(role) for role in HANDLER_ROLE_TUPLE
                           if getattr(entry.app_set.directory_spec, role,
                                      None)]
        entry_list.append((entry, lambda file, choice, here=directory,
                                         app_set=entry.app_set:
                                      places.place(here, app_set, file,
                                                   choice), of_handler))
    unit_tuple = places.unit_tuple_of(
                     place for place in place_list if place.reason is None)
    unit_db    = {unit.name: unit for unit in unit_tuple}
    return replace(tree_plan, platform_tuple=unit_tuple, entry_tuple=tuple(
               replace(entry, place_of=of_case, handler_place_of=of_handler,
                       unit_db=unit_db)
               for entry, of_case, of_handler in entry_list))


#  THE KINDS OF TASK THAT A PLATFORM PROVIDES FOR: one that ends with a
#  provision error is the platform's, skipped and not booked.
PROVIDED_KIND_TUPLE = (E_TaskKind.TEST, E_TaskKind.DEPLOY, E_TaskKind.BUILD)

HANDLER_ROLE_TUPLE = directory_script.FRAME_ROLE_TUPLE \
                     + directory_script.HELPER_ROLE_TUPLE


def _limit_db(tree_plan):
    """RETURN: dict, tool -> int, its 'jobs', of every tool to be launched for
    'tree_plan' that bounds its use."""
    return {unit.name: unit.job_n() for unit in tree_plan.platform_tuple
            if unit.job_n() is not None}


def _refused_one_deploy(tree_plan):
    """RETURN: None. Raises PlatformRefused, a configuration error, where one
    deploy cannot serve the tests of its application: between two of them
    another needs the same tool (spec/63 D-18)."""
    limit_db  = _limit_db(tree_plan)
    line_list = ["%s %s/%s has '%s' from its deploy to its last test; '%s' "
                 "needs it in between => take one of the dependencies out"
                 % (CONFIGURATION_OPENER, shown_path(entry.directory), app,
                    tool, between)
                 for entry in tree_plan
                 for app, between, tool in conflict_list(limit_db, entry.plan)]
    if line_list:
        raise PlatformRefused(("\n" + " " * 9).join(line_list))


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
                 lenient_set=frozenset(), far_db=None,
                 abort_on_fail_f=False, here=LOCAL_PLATFORM, plan=None,
                 record_sink=None, booked_sink=None):
    """
    RETURN: asyncio.Queue, the report stream of the run -- the events
            of 'vocabulary.py', then one 'None'. The run stands as an
            asyncio task; the caller reads the queue. 'here' as in
            'orchestrate'; 'far_db', 'record_sink' and 'booked_sink' as
            in 'CTreeScheduler'.

    'plan' IS THE PLAN THAT THIS HOST WAS HANDED (a CTestPlan; intend/82
    H-2): the tree entries are built for exactly its cases -- nothing is
    selected, 'wish' says only how to walk and where the toolboxes are --
    and it is operated in its order ('handed_of'). None: this is the
    orchestrator's own run, which determines by 'wish' and makes its plan.

    Requires a running event loop; determination happens before the
    first event is emitted, so a refused wish raises HERE, at the
    call, not inside the task.

    A finding of determination that decides nothing -- a glob that
    met only silenced runs -- is a 'warning' EVENT of the stream, on
    the same road as a fault, before the first run. There is no side
    road for it: a callback that a caller forgot to hand in once lost
    every warning 'hwut.run' had (O-26).
    """
    if plan is None:
        tree_plan = orchestrate(root, wish, label_view=label_view, here=here)
    else:
        tree_plan, plan = handed_of(root, wish, plan, here, label_view)
    queue     = asyncio.Queue()
    asyncio.ensure_future(
        CTreeScheduler(dispatcher_factory, worker_max_n,
                       clock, strategy, lenient_set,
                       far_db, abort_on_fail_f,
                       record_sink, booked_sink).run(tree_plan, queue,
                                                     plan))
    return queue


def plan_made_of(tree_plan, strategy, durations=None):
    """
    RETURN: CTestPlan, the run plan of 'tree_plan' under the E_RunStrategy
            'strategy', ranked by the CDurations 'durations'; None: by those
            that this machine measured.

    THE ONE PLACE WHERE A RUN'S PLAN IS MADE (intend/82 H-2): of the tree
    plan of 'local' and of the tree plan of the part of another host
    ('CTreePlan.host_plan_of') -- for a run, and for the share that
    'hwut.plan --json' writes. Who operates a plan is handed it.
    """
    root = tree_plan.root
    if durations is not None:
        return run_plan_of(tree_plan, strategy, durations.name_db)
    return run_plan_of(
               tree_plan, strategy,
               lambda directory: duration_db_of(os.path.normpath(
                                     os.path.join(root, directory))))


class PlanNotHeld(PlatformRefused):
    """The plan that this host was handed is not one of its tree: a node of
    it that the tree does not hold, or holds otherwise."""


def handed_of(root, wish, handed, here, label_view=None):
    """
    RETURN: (CTreePlan, CTestPlan), what the host 'here' operates of the
            plan 'handed' that it was given (intend/82 H-2): its tree
            entries, built for exactly the cases of the plan -- explored,
            and placed on its own tools --, and the plan to run.

    THE HOST SELECTS NOTHING AND ORDERS NOTHING. Its entries are joined by
    the one function that joins a run plan; what comes out is held to
    'handed' ('operated_plan_of') and run in the handed order.

    A DIRECTORY WHERE THE PLAN HAS NOTHING FOR THIS HOST IS NOT ENTERED: no
    entry stands for it. (Measured before: the host began and ended every
    directory of its tree, and held the lock of each meanwhile.)

    Raises PlanNotHeld where the tree does not hold what the plan names;
    PlatformRefused as 'orchestrate' does.
    """
    case_set  = frozenset(plan_data.case_tuple_of(handed))
    tree_plan = orchestrate(root, wish, label_view=label_view, here=here,
                            case_set=case_set)
    #  WHAT THIS TREE MAKES OF THOSE CASES: no strategy injects a link, no
    #  duration ranks -- the order is the handed plan's.
    made = run_plan_of(tree_plan, E_RunStrategy.BIG_CHUNK_FIRST,
                       lambda directory: {})
    refused_set = {(entry.directory, name) for entry in tree_plan
                   for name, _reason in entry.refused_tuple}
    plan     = operated_plan_of(handed, made, refused_set)
    held_set = {node.directory for node in plan} \
               | {directory for directory, _name in refused_set}
    return replace(tree_plan,
                   entry_tuple=tuple(entry for entry in tree_plan
                                     if entry.directory in held_set)), plan


def operated_plan_of(handed, made, refused_set=frozenset()):
    """
    RETURN: CTestPlan, the nodes of the plan 'handed' that the tree of this
            host makes too ('made', joined from its entries), AS THEY WERE
            HANDED: their order, their ranks, the links among them. Where
            the host refuses no case it is 'handed', node for node.

    'refused_set' is of (directory, name): the cases that this host refuses
    and says itself -- a tool that it promises and lacks. They are not run,
    and with them goes what only they needed (a build, a frame, a step):
    'made' does not hold it.

    Raises PlanNotHeld, saying which and how, where
        - a case of the plan is neither made here nor refused here: the
          tree does not hold its application;
        - the tree makes a node that the plan does not hold, or holds
          otherwise (its toolbox, what is launched for it);
        - the tree ties two nodes that the plan does not tie.
    """
    made_db = {node.key(): node for node in made}
    for key, node in made_db.items():
        mine = handed.node(key)
        if mine is None:
            raise PlanNotHeld("the plan that was handed over does not hold "
                              "'%s', which this tree makes of its cases"
                              % _key_said(key))
        if replace(node, rank=None, payload=None) \
           != replace(mine, rank=None, payload=None):
            raise PlanNotHeld("the plan that was handed over holds '%s' "
                              "otherwise than this tree makes it: %s"
                              % (_key_said(key), _difference_said(mine, node)))
    for node in handed:
        if node.kind is E_TaskKind.TEST and node.key() not in made_db \
           and node.key() not in refused_set:
            raise PlanNotHeld("the plan that was handed over names '%s'; "
                              "this tree does not hold it"
                              % _key_said(node.key()))
    handed_link_set = set(handed.link_tuple)
    for link in made.link_tuple:
        if link not in handed_link_set:
            raise PlanNotHeld("this tree ties '%s' to '%s' (%s); the plan "
                              "that was handed over does not"
                              % (_key_said(link.source),
                                 _key_said(link.target),
                                 link.kind.name.lower()))
    return CTestPlan([node for node in handed if node.key() in made_db],
                     [link for link in handed.link_tuple
                      if link.source in made_db and link.target in made_db],
                     made.exclusion_tuple)


def _key_said(key):
    """RETURN: str, the key of a node as a refusal names it."""
    return "%s: %s" % key if isinstance(key, tuple) else key


def _difference_said(handed_node, made_node):
    """RETURN: str, the fields in which the two CTask differ, each as 'the
    plan says ..., the tree ...'; rank and payload are not asked."""
    return "; ".join(
        "'%s': the plan %r, the tree %r"
        % (name, getattr(handed_node, name), getattr(made_node, name))
        for name in ("kind", "file", "choice", "action", "misdep_f",
                     "provenance", "implied_by", "living_f", "directory",
                     "role", "command", "platform", "instance", "unit_tuple")
        if getattr(handed_node, name) != getattr(made_node, name))
