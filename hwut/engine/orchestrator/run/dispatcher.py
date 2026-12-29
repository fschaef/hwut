"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE REAL DISPATCHER (O-7) -- the one file that knows both the
         scheduler's nouns and operations' machinery, and nothing
         else does.

    run_script    -> a procsitter-supervised shell command in the
                     directory (the frame)
    run_build     -> operations/build_action, one action
    open_session  -> operations/run MultiExecute stands up
    run_test      -> the per-choice ceremony, 'run_test_held':
                     provision -> compare; for a session's choice, the
                     provision is the session's own ChoiceExecute
    close_session -> spend and shut down

THE BOOK AND THE LOCK ARE NOT THE DISPATCHER'S (spec/49 W-2; U-37). The
orchestrator holds the directory from its first task to its last and
keeps the book: the dispatcher is HANDED the directory's Bookkeeper,
reads nominals and writes candidates through its Store, and answers a
CRecord per test run ('record_of'); the orchestrator books from it. The
per-choice ceremony enters through the HELD door ('run_test_held',
'book_f=False'), never the standalone one.

A DISPATCHER MADE WITHOUT A BOOKKEEPER -- a caller outside the
orchestrator -- makes its own, takes the lock at construction, holds it
to 'close()' and books each run itself, as before.

THE FINER WORD: beside the boolean the scheduler consumes, the
dispatcher keeps each failed node's E_TestRunResult word in
'report_db'; the tree scheduler reads it through 'report_of' and puts
it on the wire as 'run-ended.report' (O-6).
______________________________________________________________________________
"""
import asyncio
from ...operations.build_action     import build
from ...operations.deploy_action    import deploy
from ...operations.run.multi_execute import MultiExecute
from ...operations.run.stage_canonicalise import StageCanonicalise
from ...operations.run.core         import Provision
from ...operations.session          import Request, booked, run_test_held
from ...operations.result           import E_TestRunResult
from ...bookkeeper.api   import Bookkeeper

from ...bookkeeper.api import Store, DirectoryBusy, unstable_f
from ....auxiliary.directory_mutex import busy_text
from .                              import directory_script
from .tool_word                     import CToolWords
from ..scheduler.scheduler          import (CDoorDispatcher, CRecord,
                                            I_Dispatcher)
from ..plan.form                    import E_TaskKind
from .case_place                    import lacking_text
from ..scheduler.disk_guard         import HOST_DISK_GUARD
from ...operations.configuration    import caps_of
from ...bookkeeper.api import ObservationDb, ObservationFault
from .adapter                       import (naming_of,
                                            test_configuration_of,
                                            SCRIPT_CAPS)


#  THE FRAME'S CAPS WHERE THE DIRECTORY STATES NO 'script_caps' (B-17).
FRAME_CAPS = SCRIPT_CAPS


class RunScriptDispatcher(I_Dispatcher):
    """THE READY-MADE DISPATCHER OF A FRAME TASK (spec/49 section 6;
    U-45): 'on_entry' and 'on_exit' run where hwut runs -- a supervised
    'bash -c <command>' in the directory ('directory_script', E-207)."""

    def __init__(self, directory_spec, directory, tool_words=None):
        """
        RETURN: RunScriptDispatcher for the frame scripts of 'directory'
                under the caps 'directory_spec' states for scripts;
                'tool_words' (CToolWords) knows what they may call.
        """
        self.directory_spec = directory_spec
        self.directory      = directory
        self.tool_words     = tool_words or CToolWords(directory)

    async def run(self, chunk):
        """
        YIELD: [0] CRecord, of each FRAME task of 'chunk': 'good_f'
                   where the command ran to a good end; 'exit' how it
                   ended else -- the exit status, or the containment
                   where the supervisor ended it.
        """
        for node in chunk:
            assert node.kind is E_TaskKind.FRAME, \
                   "RunScriptDispatcher was handed the %s task '%s'" \
                   % (node.kind.name, node.name())
            how = await directory_script.run(
                      self.directory_spec, self.directory, node.command,
                      place=self.tool_words.of_handler(node.role))
            yield CRecord(name=node.name(), good_f=how is None, exit=how)


class PlatformStepDispatcher(I_Dispatcher):
    """THE READY-MADE DISPATCHER OF A PLATFORM'S STEPS (spec/50 section 4;
    U-52): each step calls the platform's own method, off the loop (a
    setup builds an image); the PHONY gate does nothing and stands."""

    def __init__(self, platform_db, say):
        """
        RETURN: PlatformStepDispatcher over 'platform_db' (name ->
                Platform). 'say' takes one line a step has to tell (a
                setup's 'BUILDING: ...').
        """
        self.platform_db = platform_db
        self.say         = say

    async def run(self, chunk):
        """
        YIELD: [0] CRecord   one per step of 'chunk': 'good_f' what the
                             step answered; 'report' the failure's name
                             ('NOT PROVIDED'); 'detail' its remedy.
        """
        for node in chunk:
            if node.kind is E_TaskKind.PHONY:
                yield CRecord(name=node.name(), good_f=True)
                continue
            platform = self.platform_db[node.platform]
            step = {E_TaskKind.CHECK:    platform.check,
                    E_TaskKind.SETUP:    lambda p=platform:
                                             p.setup(self.say),
                    E_TaskKind.LAUNCH:   lambda p=platform, n=node:
                                             p.launch(n.instance),
                    E_TaskKind.SHUTDOWN: lambda p=platform, n=node:
                                             p.shutdown(n.instance),
                    E_TaskKind.TEARDOWN: platform.teardown}[node.kind]
            result = await asyncio.to_thread(step)
            yield CRecord(name=node.name(), good_f=result.good_f,
                          report=None if result.failure is None
                                 else result.failure.value,
                          detail=result.remedy or None,
                          log=result.log_path)


class CChunkDispatcher(I_Dispatcher):
    """THE DISPATCHER OF ONE CHUNK of a directory's work (spec/49 W-3):
    made when the chunk is about to start, gone after it. What outlives
    a chunk -- the configurations, the store, a standing session, the
    room held on the disk -- is the directory's workshop's
    (TestRunDispatcher), which this hands the chunk to."""

    def __init__(self, workshop):
        """RETURN: CChunkDispatcher over the directory's workshop."""
        self.workshop = workshop

    def run(self, chunk):
        """
        RETURN: async iterator of CRecord, one per task of 'chunk', as
                the workshop's doors answer them. For the choices of a
                LIVING application the application is opened for this
                chunk, serves its choices one after another and is let
                go of when the chunk ends (U-54).
        """
        return self.workshop.run(chunk)


class TestRunDispatcher(CDoorDispatcher):
    """THE WORKSHOP OF ONE DIRECTORY: its work carried out against the
    real machinery, one door per kind of work. The scheduler never
    holds it: 'for_chunk' answers the dispatcher of a chunk."""

    def __init__(self, directory, entry, record=None, timing_f=False,
                 despite_stain_f=False, force_run_f=False, platform=None,
                 bookkeeper=None):
        """
        RETURN: TestRunDispatcher for 'directory', its Store over the
                'bookkeeper' handed in -- whose holder keeps the lock
                and the book. Where none is handed in: its own
                Bookkeeper made here, the directory LOCK taken here and
                held to 'close()', every run booked here.

        'entry'    the directory's CTreePlanEntry: its app_set names
                   what exists; the plan's nodes are resolved against
                   it.
        'record'   THE STORE KNOB (n-1): None or True stores every
                   subject; False stores nothing; '--no-store' is a
                   later word over it.
        'despite_stain_f' runs a STAINED choice anyway. THE PROVER'S
                   SEAM ALONE: 'hwut.run.stability' must be able to run
                   what it disqualified, or a stain could never be
                   answered. No command line reaches it.
        'timing_f' asks every configuration for the run's CADENCE
                   ('--timing'): per-line delta times kept beside the
                   candidate, for an analyst and for 'hwut.run.stability'.

        'platform' the platform this run measures on, None for 'local'
                   (spec/42 section 6): the book says it beside each
                   verdict.

        Raises DirectoryBusy where no bookkeeper was handed in and
        another live process holds the directory -- refused at the
        door, never queued.
        """
        self.directory  = directory
        self.record     = True if record is None else record
        #  WHO KEEPS THE BOOK: the one who handed the bookkeeper in.
        self.book_f     = bookkeeper is None
        #  ONE BOOKKEEPER FOR THE DIRECTORY (B-30): 'same' -- all
        #  choices share one nominal -- is an application's word, and
        #  the naming law names the applications that state it. There
        #  was a second bookkeeper per such application, made here and
        #  nowhere else; every other face named a nominal per choice.
        self.bookkeeper = bookkeeper if bookkeeper is not None \
                          else bookkeeper_of(directory, entry)
        self.store      = Store(self.bookkeeper)
        #  THE DIRECTORY IS HELD THROUGH THE BOOKKEEPER (B-9): it is
        #  the locking proxy; every write it makes inside the session
        #  sees the lock held and does not take it again. Held HERE only
        #  where nobody above holds it.
        self.lock       = held_lock(self.bookkeeper, directory) \
                          if self.book_f else None
        self.despite_stain_f = despite_stain_f
        self.force_run_f    = force_run_f
        #  THE REGISTER, for the E-41 attention: a test that runs here
        #  passed the nominal gate, so something was accepted for it;
        #  where the register has no entry, one is made and the run
        #  says so ('notice_list', emitted as NOTE by the orchestrator).
        #  'hwut.sanitize.propose --books' reads the same disagreement.
        self.register    = self.store.bookkeeper
        self.notice_list = []
        directory_spec  = getattr(getattr(entry, "app_set", None),
                                  "directory_spec", None)
        self.directory_spec = directory_spec
        language_setup  = getattr(directory_spec, "language_setup", None)
        free_disk_min_mb = getattr(directory_spec, "free_disk_min_mb", None)
        #  WHERE EACH CASE TAKES ITS TOOLS FROM (spec/63 section 5): the
        #  words of its calls, and the toolbox its caps are read for.
        self.entry = entry
        self.tool_words = CToolWords(directory,
                                     getattr(entry, "place_of", None),
                                     getattr(entry, "handler_place_of", None))
        self.config_db  = {app.source_file:
                               test_configuration_of(
                                   app, directory, timing_f, language_setup,
                                   free_disk_min_mb,
                                   *self.tool_words.of_application(
                                       app.source_file))
                           for app in entry.app_set}
        #  BUILD action name -> the configuration whose build it is.
        self.build_db   = {}
        self.build_file_db = {}       # build action -> the application's file
        for app in entry.app_set:
            build = None
            for parameters in app.choice_db.values():
                if parameters.build is not None \
                   and parameters.build.framework is not None:
                    build = parameters.build
                    break
            if build is None: continue
            action = "%s %s" % (build.framework.raw, app.source_file)
            self.build_db[action] = self.config_db[app.source_file]
            self.build_file_db[action] = app.source_file
        self.session_db = {}
        self.report_db  = {}
        self.detail_db = {}
        self.record_db = {}           # test node name -> its CRecord
        self.frame_exit_db = {}       # role -> 'exited <n>' | 'ended: <how>'
        self.disk_db    = {}          # session file -> its disk reservation

    async def close(self):
        """RETURN: None. Any standing session shut down; the lock
        released."""
        for multi in self.session_db.values():
            await multi.close()
        self.session_db = {}
        for answer in self.disk_db.values():
            HOST_DISK_GUARD.release(answer)
        self.disk_db = {}
        if self.lock is not None: self.lock.__exit__(None, None, None)

    def for_chunk(self, chunk):
        """
        RETURN: I_Dispatcher, the dispatcher of 'chunk', made now and
                gone after it: the ready-made RunScriptDispatcher where
                the chunk is a FRAME task, a CChunkDispatcher over this
                workshop else.
        """
        if all(node.kind is E_TaskKind.FRAME for node in chunk):
            return RunScriptDispatcher(self.directory_spec, self.directory,
                                       self.tool_words)
        return CChunkDispatcher(self)

    def record_of(self, node_name):
        """
        RETURN: CRecord, what the test run of that node came to, for
                whoever keeps the book / None, where the node ran no
                test or the dispatcher booked it itself.
        """
        return self.record_db.get(node_name)

    def report_of(self, node_name):
        """
        RETURN: str, the operation's own word for the node's failure
                (E_TestRunResult, verbatim); 'None' where none stands.
        """
        return self.report_db.get(node_name)

    def detail_of(self, node_name):
        """
        RETURN: str, the report's numbers (O-19) -- which cap, the cap,
                the peak; 'None' where the report carries none.
        """
        return self.detail_db.get(node_name)

    async def _room(self, node, configuration, choice):
        """
        RETURN: CDiskAnswer -- room held on the directory's disk for the
                case, or the refusal; on refusal the node's report and
                detail are said here.

        THE NEED (D-24): twice the case's 'disk_mb', or what this
        machine last saw it hold, where that is more; above the disk's
        floor. Where the disk has no room yet, it waits for a case
        running there to end.
        """
        caps = caps_of(configuration, choice)
        #  NO LIMIT ('none'): nothing reserved beyond the floor.
        need = 0.0 if caps.max_disk_mb is None else 2.0 * caps.max_disk_mb
        try:
            observed = ObservationDb(self.directory).get(
                           configuration.key_name, choice, "Run")
        except (ObservationFault, OSError):
            observed = None
        if observed is not None and observed.peak_disk_mb is not None:
            need = max(need, observed.peak_disk_mb)
        answer = await HOST_DISK_GUARD.reserve(self.directory, need,
                                               caps.min_free_disk_mb)
        if not answer.granted_f:
            self.report_db[node.name()] = E_TestRunResult.DISK_SHORT.value
            self.detail_db[node.name()] = answer.text()
        return answer

    # -- the five doors ------------------------------------------------
    async def run_script(self, role, command):
        """
        RETURN: bool, whether the frame command ran to a good end:
                supervised, in the directory, 'bash -c <command>'
                ('directory_script', E-207).
        """
        how = await directory_script.run(self.directory_spec,
                                         self.directory, command,
                                         place=self.tool_words
                                                   .of_handler(role))
        #  HOW IT ENDED, for the closing note: the exit status, or the
        #  containment where the supervisor ended it.
        if how is not None: self.frame_exit_db[role] = how
        return how is None

    async def _helper(self, role, node):
        """
        RETURN: None. The directory's 'on_before_test' or 'on_after_test'
                run for the test run 'node' -- the author's helper, NO
                VERDICT (B-17, as the frame, E-158): an end other than
                exit 0 is said, '<role> of <run> exited <n>: <command>',
                as the frame's is: a FRAME line, a NOTE at the end, by
                'frame_emit' where the orchestrator set it, among the
                run's NOTEs else. The run is told by environment:
                'HWUT_TEST', 'HWUT_CHOICE' ('' for none) --
                'directory_script', E-207.
        """
        command = getattr(self.directory_spec, role, None)
        if not command: return
        how = await directory_script.run(
                  self.directory_spec, self.directory, command,
                  directory_script.helper_env(node.file, node.choice),
                  self.tool_words.of_handler(role))
        if how is None: return
        said = "%s of %s" % (role, node.name())
        emit = getattr(self, "frame_emit", None)
        command = directory_script.shown(command)
        if emit is not None: emit(said, how, command)
        else:                self.notice_list.append("%s %s: %s"
                                                     % (said, how, command))

    async def run_build(self, node):
        """
        RETURN: bool, the one build action's own good end AND every
                declared target standing; the finer word kept for the
                wire.
        """
        configuration = self.build_db.get(node.action)
        if configuration is None:
            self.report_db[node.name()] = "build-tool-not-found"
            return False
        #  A TOOL OF THE APPLICATION THAT ITS HOLDER IS KNOWN TO LACK
        #  (intend/80 F-4): the build is a victim of that, and is not run.
        lacking = self.toolbox_lacking(self.build_file_db[node.action], None)
        if lacking:
            self.report_db[node.name()] = "tool-not-provided"
            self.detail_db[node.name()] = lacking
            return False
        outcome = await build(configuration)
        if not outcome.succeeded:
            self.report_db[node.name()] = outcome.report.value
            #  THE LINE A READER ACTS ON, and the log (B-49).
            if outcome.detail:
                self.detail_db[node.name()] = outcome.detail
        return outcome.succeeded

    async def run_deploy(self, node):
        """
        RETURN: bool, the application's deploy command ended 0 (intend/26
                o-47); the finer word kept for the wire: 'deploy-failed',
                'deploy-tool-not-found' or 'deploy-contained'. No exit
                status is reserved (intend/56). The last line of its
                stderr is the detail.
        """
        configuration = self.config_db.get(node.file)
        if configuration is None or not configuration.deploy:
            self.report_db[node.name()] = "deploy-failed"
            return False
        outcome = await deploy(configuration)
        if not outcome.succeeded:
            self.report_db[node.name()] = outcome.report.value
            if outcome.detail:
                self.detail_db[node.name()] = outcome.detail
        return outcome.succeeded

    async def open_session(self, node):
        """
        RETURN: bool, the living application of the TEST node 'node'
                stands for the chunk that begins with it; False where
                the disk has no room for it -- said as that node's
                report ('_room'). The application call is LAZY (R-46):
                a dead command surfaces as the first choice's launch
                failure, which the wire lifts back to 'launch-failed'
                (O-6). The process itself starts with the first choice
                (services E-196).
        """
        configuration = self.config_db[node.file]
        #  ONE PROCESS SERVES THE SESSION: its room is held as long.
        answer = await self._room(node, configuration, None)
        if not answer.granted_f: return False
        self.disk_db[node.file] = answer
        #  OPENED, NOT LAUNCHED (E-196): the process starts with the
        #  first choice, so its wall clock measures the run, not the
        #  queue the choices wait in.
        multi = MultiExecute(configuration)
        multi.held_f = True
        self.session_db[node.file] = multi
        return True

    def session_refused(self, first, node):
        """
        RETURN: None. The living application could not be opened for
                the chunk that began with 'first': the choice 'node'
                failed for the same reason, and says it -- the report
                and the detail 'first' was given.
        """
        for said_db in (self.report_db, self.detail_db):
            if first.name() in said_db:
                said_db[node.name()] = said_db[first.name()]

    async def close_session(self, node):
        """RETURN: None. The chunk is over: the living application is
        shut down and forgotten, its room on the disk given back."""
        multi = self.session_db.pop(node.file, None)
        if multi is not None:
            await multi.close()
        answer = self.disk_db.pop(node.file, None)
        if answer is not None: HOST_DISK_GUARD.release(answer)

    def _env_of(self, node):
        """
        RETURN: str, where the case 'node' runs, as its verdict's line
                names it: '<toolbox>,<host>' -- the toolbox of its place and
                the host that it is on;
                None, where no place is known.
        """
        place_of = getattr(self.entry, "place_of", None)
        if place_of is None: return None
        place = place_of(node.file, node.choice)
        return "%s,%s" % (place.name, place.host)

    def toolbox_lacking(self, file, choice):
        """RETURN: str, what 'case_place.lacking_text' says of the case 'file'
        'choice' of this directory: a tool that a launched tool lacks; None,
        else."""
        return lacking_text(self.entry, file, choice)

    async def run_test(self, node):
        """
        RETURN: bool, the choice's VERDICT from the full ceremony:
                provision (the session's own ChoiceExecute where one
                stands), canonicalise, compare against the nominal,
                record to the Bookkeeper.

        A STAINED CHOICE IS NOT RUN. It came out 'ok' in one repeat and
        not in another, so its testimony is worthless and asking it
        again would only produce more of it. The verdict is False and
        the report 'unstable' -- which fails the choice, fails its
        directory, and fails the run: what the run says about the
        component under test is that the component cannot be relied
        upon to have been tested.
        """
        configuration = self.config_db[node.file]
        stain = None if self.despite_stain_f \
                else self.bookkeeper.stain(configuration.key_name,
                                           node.choice)
        if unstable_f(stain):
            self.report_db[node.name()] = E_TestRunResult.UNSTABLE.value
            return False
        #  A TOOL THE TOOLBOX'S IMAGE LACKS (U-43, plan/50 P-5): a program
        #  the platform cannot call -- the platform's failure, never the
        #  test's: skipped, not booked, the NOTE (run O-43).
        lacking = self.toolbox_lacking(node.file, node.choice)
        if lacking:
            self.report_db[node.name()] = "tool-not-provided"
            self.detail_db[node.name()] = lacking
            return False
        if self.book_f:
            notice = registered(self.register, configuration.key_name,
                                node.choice)
            if notice is not None: self.notice_list.append(notice)
        provision     = None
        answer        = None
        multi         = self.session_db.get(node.file)
        if multi is not None:
            provision = Provision(
                stage_execute      = multi.provider(node.choice),
                stage_canonicalise = StageCanonicalise(configuration,
                                                       node.choice))
        else:
            answer = await self._room(node, configuration, node.choice)
            if not answer.granted_f: return False
        try:
            await self._helper("on_before_test", node)
            try:
                outcome = await run_test_held(
                    configuration,
                    Request(choice=node.choice, record=self.record,
                            force_run=self.force_run_f,
                            env=self._env_of(node)),
                    store=self.store,
                    provision=provision,
                    book_f=self.book_f)
            finally:
                await self._helper("on_after_test", node)
        finally:
            if answer is not None: HOST_DISK_GUARD.release(answer)
        if not outcome.verdict:
            self.report_db[node.name()] = outcome.result.report.value
            detail = getattr(outcome.result.provision, "detail", None)
            #  WHAT THE CONSTRAINTS FOUND is said in full (E-123).
            comparison = outcome.result.comparison
            if not detail and comparison is not None:
                detail = comparison.detail
            if detail: self.detail_db[node.name()] = detail
        if not self.book_f:
            self.record_db[node.name()] = CRecord(
                name    = node.name(),
                good_f  = bool(outcome.verdict),
                report  = self.report_db.get(node.name()),
                detail  = self.detail_db.get(node.name()),
                out_db  = outcome.recorded_db,
                test    = configuration.key_name,
                choice  = node.choice,
                outcome = outcome,
                booking = lambda bookkeeper, outcome=outcome,
                                 test=configuration.key_name,
                                 choice=node.choice:
                              _booking(bookkeeper, outcome, test, choice))
        return bool(outcome.verdict)


def verdict_named(verdict, good_f, report):
    """RETURN: str, the verdict word of a case as 'run-ended' says it:
    'verdict', or -- a red case whose report says so -- the word that names
    BY ITS NAME why it is red (C-9, O-25): 'launch-failed' where its
    application did not launch, 'unaccepted' where its nominal carries
    lines nobody decided."""
    if good_f: return verdict
    return {"test-app-launch-failed": "launch-failed",
            "unaccepted":             "unaccepted"}.get(report, verdict)


def _booking(bookkeeper, outcome, test, choice):
    """
    RETURN: str,  the NOTE where the register had no entry for the case
                  ('registered');
            None, else.
            Either way the Outcome stands in the book now: verdict,
            report, notes -- written through 'bookkeeper', the one of
            whoever keeps the book.
    """
    notice = registered(bookkeeper, test, choice)
    booked(Store(bookkeeper), outcome)
    return notice


def bookkeeper_of(directory, entry):
    """
    RETURN: Bookkeeper, THE ONE of the directory for this run (B-30):
            its naming law from the directory's applications. No platform:
            platforms never enter the book (plan/50 P-4).
    """
    return Bookkeeper(directory, naming_of(entry.app_set))


def held_lock(bookkeeper, directory):
    """
    RETURN: the bookkeeper's lock on its directory, ENTERED: held until
            its '__exit__(None, None, None)'.

    Raises DirectoryBusy where another live process holds the directory
    -- refused at the door, never queued.
    """
    lock = bookkeeper.held()
    try:
        lock.__enter__()
    except DirectoryBusy as busy:
        raise DirectoryBusy(busy_text(directory, busy))
    return lock


def registered(register, test, choice):
    """
    RETURN: str,  the NOTE where the register had no entry for the case
                  and one was made now: a test that runs passed the
                  nominal gate, so something was accepted for it (E-41).
            None, where the register knew the case.
    """
    if register.run_id_of(test, choice) is not None: return None
    register.run_id_of(test, choice, allocate_f=True)
    return "REGISTERED %s%s: a nominal stands and the register " \
           "had no entry -- accepted outside the book (E-41)" \
           % (test, "" if choice is None else " " + choice)


def test_run_dispatcher_factory(record=None, timing_f=False,
                                despite_stain_f=False,
                                force_run_f=False, platform=None):
    """
    RETURN: callable(directory, entry) -> TestRunDispatcher -- the
            factory 'orchestrator()' consumes, the store knob and the
            cadence demand bound.
    """
    def made(directory, entry, bookkeeper=None):
        return TestRunDispatcher(directory, entry, record=record,
                                 timing_f=timing_f,
                                 despite_stain_f=despite_stain_f,
                                 force_run_f=force_run_f,
                                 platform=platform, bookkeeper=bookkeeper)
    #  THE ORCHESTRATOR KEEPS THE BOOK AND THE LOCK (U-37): it makes the
    #  directory's bookkeeper through this and hands it back in.
    made.bookkeeper_of = lambda directory, entry: bookkeeper_of(
                                                      directory, entry)
    return made
