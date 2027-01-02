"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE PLATFORM (spec/50 section 1; U-1, U-5, U-33) -- where test
         applications run, as ONE object that is walked through its steps.

    stage           UNPREPARED --setup--> PREPARED --launch--> ACTIVE
                    ACTIVE --shutdown--> PREPARED --teardown--> UNPREPARED

    check()         can the platform be had (U-49)? Changes no stage (U-75).
    setup()         what it needs is made (an image built).
    launch(i)       instance 'i' is started.
    shutdown(i)     instance 'i' is ended.
    teardown()      what 'setup' made is removed.

Every step answers a 'CStepResult' and ASSERTS the stage it starts from
(U-5): a step taken from the wrong stage is a defect of the caller, named
here. A step that fails leaves the stage where it was.

A kind derives from 'Platform' and writes '_check', '_setup', '_launch',
'_shutdown', '_teardown'; the stages are kept here, once.

THE SCRIPTS OF AN ENTRY (ruled 2026-12-10; spec/50 D-2), one command per step,
its key the step's name:

    setup, launch          after the kind's own step, where it passed
    shutdown, teardown     before the kind's own step (undone in reverse)

A command that exits other than 0 fails its step as the step's name says --
its exit, its last line, its output in 'TMP/platform-<name>.log'. A launch
whose script fails is shut down again.
______________________________________________________________________________
"""
import functools
import os
import threading
from dataclasses import dataclass
from enum        import Enum
from typing      import Optional

from ..protocol.vocabulary import NOT_RENEWED

def program_path(name):
    """
    RETURN: str, the file a platform starts for the program 'name' it
                 calls by its own choice -- 'ssh', 'scp', 'podman' --
                 found on PATH as Windows finds a program, by the
                 extensions of PATHEXT;
            'name' itself, where PATH holds none: the start then fails
                 and says so.

    MEASURED (windows-latest, 2026-12-20, intend/59 N-25): a list whose
    first word is 'ssh' started 'System32\\OpenSSH\\ssh.exe' -- Windows
    searches its own directories before PATH -- and a 'podman.cmd' that
    PATH names was never started by its bare name.
    """
    import shutil
    return shutil.which(name) or name


#  HOW LONG A STEP'S COMMAND MAY TAKE: a setup brings what a run needs
#  (an image, a checkout) and may take long; the others are quick.
SCRIPT_SEC_DB  = {"setup": 1800}
SCRIPT_SEC     = 120
#  HOW A SETUP THAT DID ITS WORK SAYS WHAT A PERSON MUST KNOW OF IT.
SETUP_NOTE     = "NOTE: "


class E_PlatformStage(Enum):
    UNPREPARED = "unprepared"
    PREPARED   = "prepared"
    ACTIVE     = "active"


class E_PlatformFailure(Enum):
    """The names of a platform that fails, by the step it fails at (spec/50
    section 6); NOT_RENEWED is of a step that did its work with what stood
    before: the cases run."""
    NOT_AVAILABLE  = "NOT AVAILABLE"        # check
    NOT_PROVIDED   = "NOT PROVIDED"         # setup
    NOT_RENEWED    = NOT_RENEWED            # setup, said by its script
    NOT_LAUNCHABLE = "NOT LAUNCHABLE"       # launch
    NOT_FUNCTIONAL = "NOT FUNCTIONAL"       # while active
    NOT_TERMINABLE = "NOT TERMINABLE"       # shutdown
    NOT_REMOVABLE  = "NOT REMOVABLE"        # teardown


@dataclass(frozen=True)
class CStepResult:
    """What one step of a platform answered.

    good_f      the step did what it is for
    failure     E_PlatformFailure where it did not; None where it did;
                NOT_RENEWED where it did, with what stood before
    remedy      one line: what is missing or what went wrong, in words a
                user can act on; '' where the step passed
    log_path    the file holding the step's raw output; None where no
                such file was written
    """
    good_f:   bool
    failure:  Optional[E_PlatformFailure] = None
    remedy:   str                         = ""
    log_path: Optional[str]               = None

    @classmethod
    def passed(cls):
        """RETURN: CStepResult, a step that did what it is for."""
        return cls(True)

    @classmethod
    def not_renewed(cls, text, log_path=None):
        """RETURN: CStepResult, a setup that did its work, but with what
        stood before; 'text' the one line saying why."""
        return cls(True, E_PlatformFailure.NOT_RENEWED, text, log_path)

    @classmethod
    def failed(cls, failure, remedy, log_path=None):
        """RETURN: CStepResult, a step that failed as 'failure' names,
        'remedy' the one line saying what is missing or went wrong."""
        return cls(False, failure, remedy, log_path)


def _one_step_at_a_time(step):
    """RETURN: the method 'step' of a Platform, holding the platform's
    '_step_lock' while it works: who must know where the platform stands
    ('ended_by_force') waits for a step that another thread is in."""
    @functools.wraps(step)
    def held(self, *argument_tuple, **argument_db):
        with self._step_lock:
            return step(self, *argument_tuple, **argument_db)
    return held


class Platform:
    """One platform of a run: the entry of a 'HWUT_ROOT/setup.conf' ('spec',
    as read; {} for 'local'), its 'name', its 'kind', the 'stage' it
    stands at; 'root' the project's root its applications run below (None:
    unknown)."""
    KIND      = None                    # the word a conf names the kind by

    def __init__(self, name, spec, root=None):
        self.name       = name
        self.spec       = spec
        self.root       = root
        self.kind       = self.KIND
        self.stage      = E_PlatformStage.UNPREPARED
        self._checked_f = False         # a check passed (U-75)
        self._active    = set()         # the instances launched
        self._step_lock = threading.RLock()     # a step is being walked
        self.toolbox    = name          # what a wish takes it out by

    def job_n(self):
        """
        RETURN: int, the jobs of this platform that may be held at once --
                'jobs' of a tool, a board's one; None, where it bounds nothing of
                its own and 'local's budget alone counts.
        """
        return None

    def functional(self, instance=1, needed=()):
        """
        RETURN: CStepResult, passed where instance 'instance' still does
                its work; failed NOT_FUNCTIONAL, else -- 'remedy' what is
                gone. Asked where a task of the platform failed (spec/50
                section 6; ruled 2026-12-08 (b)); changes no stage.

        'needed': the names of what the task took from it, where it holds
        things of its own (a tool that holds tools, spec/63 D-61).
        """
        return CStepResult.passed()

    def check(self):
        """
        RETURN: CStepResult, passed where the platform can be had now --
                it stands, or 'setup' can make it.
                failed NOT_AVAILABLE, else; 'remedy' names what is missing.

        Changes no stage; may be asked at any stage, any number of times.
        """
        result = self._check()
        if result.good_f:
            result = self._scripted("check", E_PlatformFailure.NOT_AVAILABLE)
        self._checked_f = result.good_f
        return result

    @_one_step_at_a_time
    def setup(self, write=None, log=None):
        """
        RETURN: CStepResult, passed where what the platform needs stands
                now; the stage is PREPARED.
                failed NOT_PROVIDED, else; the stage stays UNPREPARED.

        Raises AssertionError where the stage is not UNPREPARED or no
        check passed before (U-5, U-75).

        'write' takes one console line, 'log' one line of the step's raw
        output (each dropped where None). Both leave with plan/50 PF-4.
        """
        self._from(E_PlatformStage.UNPREPARED, "setup")
        assert self._checked_f, \
               "platform '%s': setup without a passed check" % self.name
        result = self._setup(write or _dropped, log)
        if result.good_f:
            result = self._scripted("setup", E_PlatformFailure.NOT_PROVIDED)
        if result.good_f: self.stage = E_PlatformStage.PREPARED
        if result.failure is E_PlatformFailure.NOT_RENEWED:
            (write or _dropped)("SETUP: %s" % result.remedy)
        return result

    def provided(self, write=None, log=None):
        """
        RETURN: CStepResult, passed where the platform stands PREPARED
                now: its check passed and its setup after it.
                The failed step's result, else: NOT_AVAILABLE from the
                check, NOT_PROVIDED from the setup.

        The two steps one after another, for a caller that walks them
        itself and not as tasks of a plan.
        """
        result = self.check()
        if not result.good_f: return result
        return self.setup(write, log)

    @_one_step_at_a_time
    def launch(self, instance=1):
        """
        RETURN: CStepResult, passed where instance 'instance' runs now;
                the stage is ACTIVE.
                failed NOT_LAUNCHABLE, else; the stage stays as it was.

        Raises AssertionError where the platform is not set up, or the
        instance runs already.
        """
        assert self.stage in (E_PlatformStage.PREPARED,
                              E_PlatformStage.ACTIVE), self._refusal("launch")
        assert instance not in self._active, \
               "platform '%s': instance %s launched twice" \
               % (self.name, instance)
        result = self._launch(instance)
        if result.good_f:
            result = self._scripted("launch",
                                    E_PlatformFailure.NOT_LAUNCHABLE)
            if not result.good_f: self._shutdown(instance)
        if result.good_f:
            self._active.add(instance)
            self.stage = E_PlatformStage.ACTIVE
        return result

    @_one_step_at_a_time
    def shutdown(self, instance=1):
        """
        RETURN: CStepResult, passed where instance 'instance' has ended;
                the stage is PREPARED once none runs any more.
                failed NOT_TERMINABLE, else -- the instance counts as
                ended all the same: nothing more can be done to it.

        Raises AssertionError where the stage is not ACTIVE, or the
        instance was not launched.
        """
        self._from(E_PlatformStage.ACTIVE, "shutdown")
        assert instance in self._active, \
               "platform '%s': instance %s was not launched" \
               % (self.name, instance)
        scripted = self._scripted("shutdown",
                                  E_PlatformFailure.NOT_TERMINABLE)
        result   = self._shutdown(instance)
        if not scripted.good_f: result = scripted
        self._active.discard(instance)
        if not self._active: self.stage = E_PlatformStage.PREPARED
        return result

    @_one_step_at_a_time
    def teardown(self):
        """
        RETURN: CStepResult, passed where what 'setup' made is removed;
                the stage is UNPREPARED.
                failed NOT_REMOVABLE, else; the stage stays PREPARED.

        Raises AssertionError where the stage is not PREPARED.
        """
        self._from(E_PlatformStage.PREPARED, "teardown")
        result = self._scripted("teardown", E_PlatformFailure.NOT_REMOVABLE)
        if result.good_f: result = self._teardown()
        if result.good_f:
            self.stage      = E_PlatformStage.UNPREPARED
            self._checked_f = False
        return result

    def ended(self):
        """
        RETURN: CStepResult, passed where the one instance is shut down now
                and what 'setup' made is removed;
                the failed step's result, else: NOT_TERMINABLE, NOT_REMOVABLE.
                The teardown is tried after a failed shutdown all the same.

        The two steps one after another, for a caller that walks them itself
        and not as tasks of a plan.
        """
        down   = self.shutdown()
        result = self.teardown()
        return result if down.good_f else down

    def ended_by_force(self, wait_sec=SCRIPT_SEC):
        """
        RETURN: list of CStepResult, empty where nothing of the platform is
                left: every instance that runs is shut down, and what
                'setup' made is removed -- wherever the platform stood.
                The failed steps, else: NOT_TERMINABLE, NOT_REMOVABLE; and
                NOT_TERMINABLE with nothing tried, where a step that
                another thread walks has not ended after 'wait_sec' seconds.

        THE WAY OUT OF A RUN THAT IS BROKEN OFF (a signal, a fault; the
        list of errors D-142, D-144). A step that is being walked is
        WAITED FOR: a container that 'launch' is starting is not ACTIVE
        yet, and would stay if it were judged by its stage now. The
        teardown is tried after a failed shutdown all the same.
        """
        if not self._step_lock.acquire(timeout=wait_sec):
            return [CStepResult.failed(
                E_PlatformFailure.NOT_TERMINABLE,
                "a step of it still runs after %i s; it is left as it "
                "stands" % wait_sec)]
        try:
            result_list = []
            if self.stage is E_PlatformStage.ACTIVE:
                result_list += [self.shutdown(instance)
                                for instance in sorted(self._active)]
            if self.stage is E_PlatformStage.PREPARED:
                result_list.append(self.teardown())
            return [result for result in result_list if not result.good_f]
        finally:
            self._step_lock.release()

    def is_ready(self):
        """
        RETURN: (True, ""), the platform can be had now: its 'check' --
                the kind's and the entry's script -- passes.
                (False, why), else -- 'why' the check's remedy.

        What 'hwut.help' asks of every platform a directory needs; a kind
        with more to say (a container's image to build) says it itself.
        """
        result = self.check()
        return (True, "") if result.good_f else (False, result.remedy)

    #  THE ENTRY'S SCRIPTS -------------------------------------------------
    def _scripted(self, key, failure):
        """
        RETURN: CStepResult, passed where the entry states no command
                'key' or the command exits 0 where the platform's work is.
                not_renewed, where a 'setup' that exits 0 says 'NOTE: ...'
                at the start of a line: that line.
                failed 'failure', else -- 'remedy' "'<command>' exited
                <n>[ on <where>]: <last line>", 'log_path' its output.
        """
        command = self.spec.get(key)
        if not command: return CStepResult.passed()
        code, output = self._script_ran(command,
                                        SCRIPT_SEC_DB.get(key, SCRIPT_SEC))
        line_list = output.splitlines()
        if code == 0:
            note = next((line[len(SETUP_NOTE):].strip() for line in line_list
                         if line.startswith(SETUP_NOTE)), None)
            return CStepResult.passed() if key != "setup" or not note else \
                   CStepResult.not_renewed(note, self._logged(line_list))
        last      = next((line.strip() for line in reversed(line_list)
                          if line.strip()), "no output")
        where     = self._script_where()
        return CStepResult.failed(failure, "'%s' exited %i%s: %s"
                                  % (command, code,
                                     " on %s" % where if where else "", last),
                                  self._logged(line_list))

    def _script_ran(self, command, timeout):
        """RETURN: (int, str), the exit status of 'command' where the work of
        the kind is, and its output, stderr included; (255, why) where it did
        not start or took longer than 'timeout' seconds."""
        raise NotImplementedError

    def _script_where(self):
        """RETURN: str, where a script runs, as a remedy names it; ''
        for this machine."""
        return ""

    def _logged(self, line_list):
        """
        RETURN: str, 'TMP/platform-<name>.log' relative to the root, now
                holding 'line_list'; None where no root is known or it
                could not be written.
        """
        if not self.root: return None
        relative = os.path.join("TMP", "platform-%s.log" % self.name)
        try:
            path = os.path.join(self.root, relative)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write("".join(line + "\n" for line in line_list))
        except OSError:
            return None
        return relative

    #  WHAT A KIND WRITES. None touches the stage.
    def _check(self):
        """RETURN: CStepResult, what the kind's check answered."""
        return CStepResult.passed()

    def _setup(self, write, log):
        """RETURN: CStepResult, what the kind's setup answered."""
        return CStepResult.passed()

    def _launch(self, instance):
        """RETURN: CStepResult, what the kind's launch answered."""
        return CStepResult.passed()

    def _shutdown(self, instance):
        """RETURN: CStepResult, what the kind's shutdown answered."""
        return CStepResult.passed()

    def _teardown(self):
        """RETURN: CStepResult, what the kind's teardown answered."""
        return CStepResult.passed()

    def _from(self, stage, step):
        """RETURN: None. Raises AssertionError where the platform does
        not stand at 'stage', naming the step refused."""
        assert self.stage is stage, self._refusal(step)

    def _refusal(self, step):
        """RETURN: str, the line naming a step taken from the wrong
        stage."""
        return "platform '%s': %s from stage %s" \
               % (self.name, step, self.stage.name)


def _dropped(line):
    """RETURN: None. A console line nobody takes."""
    return None
