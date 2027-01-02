"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE
       THE SUPERVISED SYSTEM CALL -- platform-independent containment
       of unintentional misbehavior of trusted subprocesses, with
       attribution.

DESCRIPTION
       Every subprocess HWUT launches goes through the procsitter: test
       applications, build and helper tools ('make', 'scp', scripts),
       and pype filters. It replaces direct 'subprocess' usage. The
       procsitter is THE GROUND; everything else -- pipelines, the judged
       test -- is lightweight composition on top (see judged.py).

       The procsitter protects the RUN from the subprocess's BUGS: disk
       flooding, fork bombs, runaway memory growth, endless loops,
       hangs. A violation is reported as the failure of the call that
       caused it, with the exhausted resource named (ProcsitterResult).

       It does NOT defend against malice, does not isolate, and does
       not pin execution environments. Those concerns are resolved
       independently at the outer boundary (container, VM, dedicated
       runner) by the administrator. See SPEC-procsitter.txt.

       Dependencies: stdlib + psutil. Degradable: without psutil the
       memory and pid-count caps cannot be enforced and are REPORTED
       in ProcsitterResult.unenforced -- never silently ignored. On
       platforms without the 'resource' module (Windows) the WATCHDOG
       stands in for the kernel's CPU-time and file-size caps
       (intend/59 N-8): at its poll period, and once more when the
       call has ended. The wall-clock cap works everywhere.

MECHANISMS
       preexec hook     os.setsid (own process group) + rlimits for
                        CPU time and file size.
       watchdog task    polls beside the stream readers: enforces
                        wall-clock and RSS caps over the whole process
                        group, counts group members against max_pids
                        (THE process-count cap -- per-call, own group),
                        records peaks for attribution, and reaps
                        stragglers that outlive the test process.
       kill ladder      SIGTERM -> grace -> SIGKILL, applied to the
                        process GROUP; post-mortem sweep of any
                        observed descendant that escaped the group.
       anti-leak        cleanup is CANCELLATION-PROOF: an interrupted
                        run (Ctrl-C, logout) still kills and sweeps its
                        group; a module-level atexit backstop killpg's
                        any group a dying harness left behind.

       RLIMIT_AS is deliberately NOT used: it breaks interpreters that
       reserve large virtual address spaces. Memory containment is
       watchdog-based (RSS) -- adequate against accidents; adversaries
       are out of scope.

       RLIMIT_NPROC is deliberately NOT used: it caps processes per
       REAL USER ID -- system-wide, not per-call. Derived from a
       point-in-time snapshot it STARVES a legitimate build the moment
       unrelated processes of the same user push the global count past
       the snapshot (a busy desktop: build fork -> EAGAIN, "Resource
       temporarily unavailable"). The per-call process-count cap is the
       watchdog's group-member count, which is correctly scoped.
______________________________________________________________________________
"""
import asyncio
import atexit
import math
import os
import shutil
import signal
import time
from   collections import deque
from   contextlib  import suppress
from   dataclasses import dataclass
from   enum        import Enum, auto
from   pathlib     import Path
from   typing      import Awaitable, Callable, Optional, Sequence

#  THE COMPONENT'S CONFIGURATION lives in 'configuration.py'; it is
#  re-exported here, so 'from .procsitter import ProcsitterConfig'
#  keeps standing wherever it is already written.
from   ..configuration.procsitter import ProcsitterConfig        # noqa: F401
from   .capability    import capability_db
from   .              import own_files
from   ...auxiliary   import command as command_line
from   ...auxiliary.shown_path import shown_path

try:                import resource
except ImportError: resource = None      # e.g. Windows

try:                import psutil
except ImportError: psutil = None        # degradable, reported


_WATCHDOG_PERIOD_SEC  = 0.25   # poll period: RSS, pid count, wall clock
_DISK_POLL_EVERY      = 4      # disk checked every Nth tick (~1 s): a
                               # directory walk is heavier than a poll
_KILL_GRACE_SEC       = 2.0    # SIGTERM -> SIGKILL escalation delay
_STRAGGLER_GRACE_SEC  = 1.0    # children outliving the exited test process

_STDERR_TAIL_LINES    = 100    # stderr kept as its LAST N lines (the field
                               # name 'stderr_last_100_lines' states N)
_STDERR_LINE_MAX      = 4096   # one line trimmed to its tail: a line
                               # without newlines cannot flood memory

_SIGKILL              = getattr(signal, "SIGKILL", signal.SIGTERM)

# THE ANTI-LEAK BACKSTOP. Every live supervised call registers its
# process-group id (== the child pid: it setsid'd) here, and clears it
# on cleanup. A child that setsid'd into its own session would NOT die
# with the harness -- so if the harness exits with groups still live
# (an unhandled exception, sys.exit, an interpreter teardown), this
# atexit hook killpg's them. It cannot fire on SIGKILL of the harness
# (no process can); that residue is the outer boundary's concern.
_ACTIVE_GROUP_PIDS: set = set()


def _reap_active_groups():
    """
    RETURN: None. Best-effort SIGKILL of every still-registered process
            group -- the harness is exiting; nothing else would reap a
            setsid'd child.
    """
    if os.name != "posix":
        return
    for pid in list(_ACTIVE_GROUP_PIDS):
        with suppress(ProcessLookupError, PermissionError, OSError):
            os.killpg(pid, _SIGKILL)
    _ACTIVE_GROUP_PIDS.clear()


atexit.register(_reap_active_groups)


class E_Containment(Enum):
    """How the supervised call ended. THE PREFIX IS THE VERDICT: 'OK_'
    is the one success (ran to its own end, exit 0); every 'FAIL_' is a
    way it went wrong -- so success is readable from the containment
    alone, no separate flag.
    """
    OK_COMPLETED             = auto()   # exited by itself, exit code 0
    FAIL_COMPLETED           = auto()   # exited by itself, NONZERO code
                                        # (incl. death by signal, e.g.
                                        # SIGSEGV -> negative exit_code)
    FAIL_WALL_CLOCK_EXCEEDED = auto()   # watchdog: max_wall_clock_sec
    FAIL_CPU_TIME_EXCEEDED   = auto()   # RLIMIT_CPU (SIGXCPU)
    FAIL_MEMORY_EXCEEDED     = auto()   # watchdog: group RSS over cap
    FAIL_FILE_SIZE_EXCEEDED  = auto()   # RLIMIT_FSIZE (SIGXFSZ death).
                                        # NOTE: an app that ignores
                                        # SIGXFSZ -- CPython does -- gets
                                        # EFBIG from write() and fails by
                                        # its own exception: the cap
                                        # still holds, but the run
                                        # reports FAIL_COMPLETED with the
                                        # app's exit code.
    FAIL_PIDS_EXCEEDED       = auto()   # watchdog: group members over cap
    FAIL_DISK_USAGE_EXCEEDED = auto()   # watchdog: allocated bytes under
                                        # the work dir over max_disk_mb --
                                        # catches the many-files loop that
                                        # RLIMIT_FSIZE (per file) cannot
    FAIL_DISK_SPACE_LOW      = auto()   # watchdog: free space of the work
                                        # dir's filesystem fell below
                                        # min_free_disk_mb WHILE this call
                                        # ran -- terminated to keep the
                                        # OPERATING SYSTEM operable; the
                                        # shortage is not proof that THIS
                                        # call caused it
    FAIL_STALLED             = auto()   # watchdog: no output on EITHER
                                        # production port for
                                        # max_output_gap_sec. A call that
                                        # is alive, under every other cap,
                                        # and saying nothing -- a deadlock
                                        # or a wait that will not end.
    FAIL_STOPPED             = auto()   # external stop_event
    FAIL_LAUNCH              = auto()   # command not found / not executable


@dataclass
class ProcsitterResult:
    """THE ATTRIBUTION RECORD of one procsittered execution."""
    containment:    E_Containment        # THE VERDICT: OK_ vs FAIL_
    exit_code:      Optional[int]        # set for OK_/FAIL_COMPLETED;
                                         # None when the procsitter ended it
    wall_clock_sec: float
    cpu_time_sec:   Optional[float]      # None if not measurable
    peak_memory_mb: Optional[float]      # None without psutil
    unenforced:     tuple[str, ...]      # caps the platform cannot enforce
    stderr_last_100_lines: str = ""      # last 100 lines of stderr,
                                         # captured when NO stderr_handler
                                         # was given -- the WHY for the
                                         # report (a nonzero exit without
                                         # it is a riddle); bounded by
                                         # LINE COUNT, so it informs
                                         # without risking a flood; "" when
                                         # a handler consumed the channel
    peak_pids:      Optional[int] = None # peak process-group member count
                                         # observed (None without psutil);
                                         # the WHY beside FAIL_PIDS_EXCEEDED
    peak_disk_mb:   Optional[float] = None
                                         # peak allocation observed under
                                         # the work dir (watchdog walk);
                                         # the WHY beside
                                         # FAIL_DISK_USAGE_EXCEEDED
    created_tuple:  tuple = ()           # FILES THAT APPEARED AND STAYED:
                                         # under the work dir (relative
                                         # to it) and under the scratch
                                         # ground (absolute), standing at
                                         # exit and absent before the
                                         # spawn. What the call made and
                                         # did not remove -- the ground
                                         # 'hwut.sanitize' clears and the
                                         # author reads when a test
                                         # litters. A file made and
                                         # removed during the call is
                                         # not here: the listing is
                                         # before and after, not a watch.
                                         #
                                         # SUCCESS is 'containment is
                                         # E_Containment.OK_COMPLETED' --
                                         # no separate '.ok' flag (the
                                         # prefix already says it).


class _RunState:
    """Shared mutable state between run(), watchdog, and stop watcher."""
    __slots__ = ("cause", "peak_memory_mb", "peak_pids", "peak_disk_mb",
                 "cpu_time_sec", "descendants", "last_output_sec",
                 "standing_before")

    def __init__(self):
        self.cause           = None   # first containment cause wins
        self.last_output_sec = None   # monotonic mark of the last chunk
                                      # seen on EITHER production port;
                                      # None until launch sets it
        self.peak_memory_mb = None
        self.peak_pids      = None
        self.peak_disk_mb   = None
        self.cpu_time_sec   = None
        self.descendants    = {}      # pid -> create_time, ever observed
        self.standing_before = frozenset()  # what stood before the spawn

    def set_cause(self, cause):
        """
        RETURN: True,  cause was recorded (first one wins).
                False, a cause was already present.
        """
        if self.cause is None:
            self.cause = cause
            return True
        return False


class Procsitter:
    def __init__(self, config: ProcsitterConfig, work_dir: str):
        self.config   = config
        self.work_dir = Path(work_dir).resolve()


    # ------------------------------------------------------------------ API

    async def run(self,
                  command:        Sequence[str],
                  stdout_handler: None | Callable[[bytes], Awaitable[None]] = None,
                  stderr_handler: None | Callable[[bytes], Awaitable[None]] = None,
                  stdin_reader:   None | asyncio.StreamReader = None,
                  stop_event:     None | asyncio.Event = None) -> ProcsitterResult:
        """
        RETURN: ProcsitterResult, the attribution record of the completed (or
                contained) run: what ended it, exit code, wall clock, cpu
                time, peak memory, and any caps the platform could not
                enforce.

        'command' is the argv SEQUENCE -- [program, arg, ...] -- executed
        DIRECTLY, no shell: nothing to quote or escape, a path with
        spaces is simply one element.

        Handlers, if given, receive output
        chunks as they arrive; otherwise the channels are drained. Never
        raises on TEST misbehavior -- misbehavior is a RESULT, not an
        exception. Raises only on harness-level faults (a handler raising,
        bad configuration).
        """
        # A bare str is iterable -- it would spread into single CHARACTERS
        # and fail cryptically (program 'c', 'm', ...). Catch the mistake
        # loudly: 'command' is the argv list, e.g. ["make", "-j4", "all"].
        assert not isinstance(command, (str, bytes)), \
               "command must be an argv sequence, e.g. ['make', 'all'], " \
               "not a string"

        state              = _RunState()
        preexec, unenforced = self._make_preexec()
        rusage_before      = self._rusage_children()
        env_overlay        = self._env_overlay()
        standing_before    = self._standing_set()
        state.standing_before = standing_before
        t0                 = time.monotonic()

        #  BELOW THE FLOOR, NOTHING STARTS (D-24): a call that would be
        #  terminated on its first disk poll is not spawned at all.
        free_mb = self._disk_free_mb()
        if free_mb is not None and free_mb < self.config.min_free_disk_mb:
            return ProcsitterResult(E_Containment.FAIL_DISK_SPACE_LOW, None,
                                    0.0, None, None, unenforced)

        #  THE PROGRAM IS RESOLVED BY hwut (intend/59 N-4, R-6), the one
        #  resolver of 'auxiliary/command.py': a bare name by 'env.path',
        #  then the PATH the call runs under. A name holding a separator
        #  is the system's on POSIX, which takes it from 'work_dir' as
        #  the resolver does; Windows takes it from the PARENT's
        #  directory, so there it is resolved here. Nothing found: the
        #  launch fails as it did, attributed below.
        command = [str(word) for word in command]
        bare_f  = os.sep not in command[0] and not (os.altsep
                                                    and os.altsep in command[0])
        if bare_f or os.name == "nt":
            program = command_line.resolve(
                          command[0], str(self.work_dir),
                          path=(env_overlay or {}).get("PATH"))
            if program is not None:
                command = [program] + list(command[1:])

        try:
            process = await asyncio.create_subprocess_exec(
                *command,
                stdin  = asyncio.subprocess.PIPE,
                stdout = asyncio.subprocess.PIPE,
                stderr = asyncio.subprocess.PIPE,
                cwd    = self.work_dir,
                env    = (None if env_overlay is None
                          else {**os.environ, **env_overlay}),
                **self._spawn_kwargs(preexec))
        except (FileNotFoundError, PermissionError, NotADirectoryError):
            return ProcsitterResult(E_Containment.FAIL_LAUNCH, None,
                                 time.monotonic() - t0, None, None,
                                 unenforced)
        except OSError:
            # e.g. EAGAIN ("Resource temporarily unavailable"): the
            # per-user process table is full -- the SYSTEM is out of
            # processes, not a fault of THIS call. A clean, attributed
            # result, never a raw traceback out of the harness.
            return ProcsitterResult(E_Containment.FAIL_LAUNCH, None,
                                 time.monotonic() - t0, None, None,
                                 unenforced)

        # Register the group for the anti-leak backstop (POSIX: the child
        # setsid'd, so its group id equals its pid).
        if os.name == "posix":
            _ACTIVE_GROUP_PIDS.add(process.pid)
        #  KNOWN TO THE CALLS BESIDE IT in this directory, from here to its
        #  result: what appears there is not theirs alone (D-149).
        own_files.begun(self.work_dir, state, standing_before)
        #  NAMED IN THE DIRECTORY'S LOCK (B-15), where this process holds
        #  one: an orphan of a killed run is known to the next one.
        from ...auxiliary.directory_mutex import note_started
        note_started(self.work_dir, process.pid)

        # Without a caller handler, stderr is CAPTURED (last 100 lines)
        # instead of blindly drained: a nonzero exit without its stderr
        # is a riddle; it lands in ProcsitterResult.stderr_last_100_lines.
        # The cap is by LINE COUNT -- informative, and a runaway process
        # cannot flood it. A pathological single line without newlines is
        # itself trimmed to its tail so it cannot flood memory either.
        stderr_lines   = deque(maxlen=_STDERR_TAIL_LINES)
        stderr_pending = bytearray()
        if stderr_handler is None:
            async def stderr_handler(data):
                stderr_pending.extend(data)
                while True:
                    i = stderr_pending.find(b"\n")
                    if i < 0:
                        if len(stderr_pending) > _STDERR_LINE_MAX:
                            del stderr_pending[:-_STDERR_LINE_MAX]
                        break
                    line, del_to = bytes(stderr_pending[:i + 1]), i + 1
                    del stderr_pending[:del_to]
                    stderr_lines.append(line[-_STDERR_LINE_MAX:])

        out_task  = asyncio.create_task(
            self._pump(process.stdout, stdout_handler, state))
        err_task  = asyncio.create_task(
            self._pump(process.stderr, stderr_handler, state))
        in_task   = asyncio.create_task(
            self._pump_stdin(process.stdin, stdin_reader))
        dog_task  = asyncio.create_task(
            self._watchdog(process, state, t0))
        stop_task = asyncio.create_task(
            self._watch_stop(process, state, stop_event))
        exit_task = asyncio.create_task(process.wait())

        harness_error = None
        cancelled     = False
        try:
            # Completes when (a) process exited AND both output pipes hit
            # EOF, or (b) a pump raised (harness fault in a handler), or
            # (c) the process exited and what held its output was ended.
            await self._ended_with_output(process, state, exit_task,
                                          (out_task, err_task))
        except asyncio.CancelledError:
            cancelled = True          # interrupt: still clean up below
        finally:
            # THE ANTI-LEAK GUARANTEE. A run interrupted at ANY point still
            # kills its process group and sweeps -- a cancelled run must
            # NEVER orphan its children (they setsid into their own group,
            # so nobody else would reap them).
            all_tasks = (out_task, err_task, in_task, dog_task,
                         stop_task, exit_task)
            if cancelled:
                # Interrupted (Ctrl-C, logout): no graceful shutdown owed,
                # only a guarantee of no leak. Kill the group AND the
                # leader directly, SYNCHRONOUSLY -- no await can be stolen,
                # and the direct kill covers the pre-setsid window where
                # the group id does not yet exist.
                self._hard_kill(process)
            elif process.returncode is None:
                await self._kill_ladder(process)      # normal: be graceful
            for task in all_tasks:
                if not task.done(): task.cancel()
            results = []
            with suppress(asyncio.CancelledError, Exception):
                results = await asyncio.gather(*all_tasks,
                                               return_exceptions=True)
            harness_error = next(
                (r for r in results[:2]
                 if isinstance(r, Exception)
                 and not isinstance(r, asyncio.CancelledError)),
                None)
            with suppress(asyncio.CancelledError, Exception):
                await self._close_stdin_transport(process)
            self._sweep(state)                        # synchronous: always
            _ACTIVE_GROUP_PIDS.discard(process.pid)

        try:
            if cancelled:
                # Group is dead and swept; now honour the cancellation.
                raise asyncio.CancelledError
            if harness_error is not None:
                raise harness_error

            wall = time.monotonic() - t0
            cpu  = self._cpu_time(rusage_before, state)
            if stderr_pending:                 # the final unterminated line
                stderr_lines.append(
                    bytes(stderr_pending)[-_STDERR_LINE_MAX:])
            stderr_text = b"".join(stderr_lines).decode("utf-8",
                                                        errors="replace")
            return self._make_result(process.returncode, state, wall, cpu,
                                     unenforced, stderr_text,
                                     standing_before)
        finally:
            own_files.ended(self.work_dir, state)

    # ------------------------------------------------------- result shaping

    def _late_cause(self, state, cpu, standing_before):
        """
        RETURN: E_Containment, the cap a call that ENDED BY ITSELF is
                    found past, where the watchdog stands in for the
                    kernel (no 'resource', intend/59 N-8): cpu time,
                    then the size of a file it created;
                None, where the kernel holds the caps, or none is passed.
        THE POLL IS NOT THE KERNEL: a call may pass a cap and end
        between two samples. It is then said to have passed it -- a cap
        that caps late, never one that lets a call through unnamed.
        """
        if resource is not None: return None
        cpu_cap = self.config.max_cpu_time_sec
        used    = max(cpu or 0.0, state.cpu_time_sec or 0.0)
        if cpu_cap is not None and used >= math.ceil(cpu_cap):
            return E_Containment.FAIL_CPU_TIME_EXCEEDED
        size_cap = self.config.max_file_size_mb
        if size_cap is not None:
            largest = [0]
            self._disk_usage_mb(standing_before, largest, state)
            if largest[0] > size_cap * 1024 * 1024:
                return E_Containment.FAIL_FILE_SIZE_EXCEEDED
        return None

    def _make_result(self, returncode, state, wall, cpu, unenforced,
                     stderr_last_100_lines, standing_before=frozenset()):
        """
        RETURN: ProcsitterResult, the verdict derived from the recorded
                watchdog/stop cause first, else the death signal
                (SIGXCPU/SIGXFSZ -> rlimit containment), else the
                process's own exit: OK_COMPLETED (0) or FAIL_COMPLETED
                (nonzero, incl. death by signal).
        """
        late = self._late_cause(state, cpu, standing_before)
        if state.cause is not None:
            containment, exit_code = state.cause, None
        elif late is not None:
            containment, exit_code = late, None
        elif resource is not None and returncode == -signal.SIGXCPU:
            containment, exit_code = E_Containment.FAIL_CPU_TIME_EXCEEDED, None
        elif resource is not None and returncode == -signal.SIGXFSZ:
            containment, exit_code = E_Containment.FAIL_FILE_SIZE_EXCEEDED, None
        elif returncode == 0:
            containment, exit_code = E_Containment.OK_COMPLETED, 0
        else:
            containment, exit_code = E_Containment.FAIL_COMPLETED, returncode

        return ProcsitterResult(containment    = containment,
                             exit_code      = exit_code,
                             wall_clock_sec = wall,
                             cpu_time_sec   = cpu,
                             peak_memory_mb = state.peak_memory_mb,
                             unenforced     = unenforced,
                             stderr_last_100_lines = stderr_last_100_lines,
                             peak_pids      = state.peak_pids,
                             peak_disk_mb   = state.peak_disk_mb,
                             created_tuple  = self._created_tuple(
                                                  standing_before))

    def _env_overlay(self):
        """
        RETURN: dict | None, the configured overlay with the scratch
                ground exported as the temp directory, where one is
                configured; the scratch ground exists on return.
        """
        scratch = self.config.scratch_dir
        if scratch is None: return self.config.env
        with suppress(OSError):
            os.makedirs(scratch, exist_ok=True)
        return {**(self.config.env or {}),
                "TMPDIR": scratch, "TMP": scratch, "TEMP": scratch}

    def _standing_set(self):
        """
        RETURN: set[str], every file and directory standing under the
                work dir (relative to it) and under the scratch ground
                (absolute) -- the 'before' of 'created_tuple'.
        """
        found = set()
        roots = [str(self.work_dir)]
        if self.config.scratch_dir is not None:
            roots.append(os.path.abspath(self.config.scratch_dir))
        for root in roots:
            under_work_f = root == str(self.work_dir)
            stack = [root]
            while stack:
                path = stack.pop()
                try:
                    with os.scandir(path) as entry_iter:
                        entry_list = list(entry_iter)
                except OSError:
                    continue
                for entry in entry_list:
                    shown = (shown_path(os.path.relpath(entry.path, root))
                             if under_work_f else entry.path)
                    #  The work dir's own 'TMP/' is the FRAMEWORK'S
                    #  ground (E-24): sinks and records written beside
                    #  the call are not the call's doing. The scratch
                    #  ground, though under it, is walked as its own
                    #  root above.
                    if under_work_f and shown == "TMP": continue
                    found.add(shown)
                    with suppress(OSError):
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
        return found

    def _created_tuple(self, standing_before):
        """
        RETURN: tuple[str], sorted: what stands now and did not before.
        """
        return tuple(sorted(self._standing_set() - standing_before))

    def _cpu_time(self, rusage_before, state):
        """
        RETURN: float, cpu seconds attributed to the run: preferred source
                       is the getrusage(RUSAGE_CHILDREN) delta (exact for
                       the reaped child incl. its waited-for descendants);
                       fallback is the watchdog's last group sample.
                None,  if neither source is available.
        """
        if rusage_before is not None:
            after = self._rusage_children()
            delta = (after[0] - rusage_before[0]) \
                  + (after[1] - rusage_before[1])
            if delta >= 0.0:
                return delta
        return state.cpu_time_sec

    @staticmethod
    def _rusage_children():
        """
        RETURN: (float, float), user and system cpu time of reaped children.
                None,            if 'resource' is unavailable.
        """
        if resource is None: return None
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        return usage.ru_utime, usage.ru_stime

    # ------------------------------------------------------------- spawning

    def _spawn_kwargs(self, preexec):
        """
        RETURN: dict, platform-appropriate spawn keywords: on POSIX a new
                      session (own process group) plus the rlimit preexec
                      hook; empty elsewhere.
        """
        if os.name != "posix":
            return {}
        kwargs = {"start_new_session": True}
        if preexec is not None:
            kwargs["preexec_fn"] = preexec
        return kwargs

    def _make_preexec(self):
        """
        RETURN: [0] callable, pre-exec hook applying rlimits in the child.
                    None,     if the 'resource' module is unavailable.
                [1] tuple[str, ...], names of caps the platform cannot
                    enforce (honest-reporting; surfaces in ProcsitterResult).
        """
        #  THE BOARD IS THE ONE SOURCE (capability.py): what is said
        #  after a call is what was announced before it.
        board      = capability_db(psutil is not None, resource is not None)
        unenforced = tuple(name for name in ("max_memory_mb", "max_pids",
                                             "max_cpu_time_sec",
                                             "max_file_size_mb")
                           if not board[name])
        if resource is None:
            return None, unenforced

        #  RLIMIT_CPU AND RLIMIT_FSIZE ARE INTEGERS by the kernel's
        #  definition. A cap stated as '1.0' must not kill the child
        #  in preexec with a TypeError nobody can catch there (the
        #  suppress below covers only what setrlimit itself raises);
        #  it is rounded UP, so a stated cap is never silently
        #  tightened.
        import math
        #  NO LIMIT ('none', plan/50 PF-5b): the rlimit is left alone.
        cpu_sec    = None if self.config.max_cpu_time_sec is None \
                     else int(math.ceil(self.config.max_cpu_time_sec))
        fsize_byte = None if self.config.max_file_size_mb is None \
                     else int(math.ceil(self.config.max_file_size_mb
                                        * 1024 * 1024))

        def preexec():
            # Child context, post-fork pre-exec: keep it minimal; a cap
            # the kernel refuses is skipped (kernel ceilings vary).
            # NOTE: RLIMIT_NPROC is NOT set here -- it is a per-REAL-USER
            # cap, not per-call, and starves legitimate builds on a busy
            # machine (module header). max_pids is the watchdog's job.
            if cpu_sec is not None:
                with suppress(ValueError, OSError, TypeError):
                    resource.setrlimit(resource.RLIMIT_CPU,
                                       (cpu_sec, cpu_sec + 1))
            if fsize_byte is not None:
                with suppress(ValueError, OSError, TypeError):
                    resource.setrlimit(resource.RLIMIT_FSIZE,
                                       (fsize_byte, fsize_byte))

        return preexec, unenforced

    # ------------------------------------------------------------- watchdog

    async def _watchdog(self, process, state, t0):
        """
        RETURN: None.

        Enforces, at _WATCHDOG_PERIOD_SEC resolution:
          -- max_wall_clock_sec over the whole run,
          -- max_output_gap_sec as SILENCE since the last chunk on
             either production port (from launch, if none came yet),
          -- max_memory_mb as summed RSS over the process group,
          -- max_pids as the group member count,
        and, every _DISK_POLL_EVERY ticks (~1 s; stdlib, no psutil
        needed):
          -- max_disk_mb as allocated bytes under the work dir
             (st_blocks: sparse files count what they CLAIM),
          -- min_free_disk_mb as the free-space floor of the work
             dir's filesystem -- the call is terminated below it so
             the OPERATING SYSTEM stays operable, whoever caused the
             shortage.
        Records peaks and observed descendants for attribution and the
        post-mortem sweep, and reaps stragglers: descendants that outlive
        the exited test process beyond _STRAGGLER_GRACE_SEC.
        """
        main = None
        if psutil is not None:
            with suppress(Exception):
                main = psutil.Process(process.pid)
        exited_at = None
        tick      = 0

        while True:
            now = time.monotonic()

            if process.returncode is not None:
                # Test process is gone; only stragglers can remain.
                if exited_at is None: exited_at = now
                if not self._group_alive(process.pid):
                    return
                if now - exited_at >= _STRAGGLER_GRACE_SEC:
                    await self._kill_ladder(process)
                    return
            else:
                if self.config.max_wall_clock_sec is not None \
                   and now - t0 >= self.config.max_wall_clock_sec:
                    state.set_cause(E_Containment.FAIL_WALL_CLOCK_EXCEEDED)
                    await self._kill_ladder(process)
                    return
                gap_cap = self.config.max_output_gap_sec
                if gap_cap is not None:
                    since = state.last_output_sec
                    if since is None: since = t0
                    if now - since >= gap_cap:
                        state.set_cause(E_Containment.FAIL_STALLED)
                        await self._kill_ladder(process)
                        return
                if main is not None:
                    self._sample(main, state)
                    if state.peak_memory_mb is not None \
                       and self.config.max_memory_mb is not None \
                       and state.peak_memory_mb > self.config.max_memory_mb \
                       and self._current_memory_mb(main) \
                           > self.config.max_memory_mb:
                        state.set_cause(E_Containment.FAIL_MEMORY_EXCEEDED)
                        await self._kill_ladder(process)
                        return
                    if state.peak_pids is not None \
                       and self.config.max_pids is not None \
                       and state.peak_pids > self.config.max_pids:
                        state.set_cause(E_Containment.FAIL_PIDS_EXCEEDED)
                        await self._kill_ladder(process)
                        return
                    #  THE KERNEL'S CAP, STOOD IN FOR (intend/59 N-8):
                    #  where 'resource' is absent no RLIMIT_CPU was set,
                    #  and the group's sampled cpu time is the cap's
                    #  measure -- rounded up as the rlimit is.
                    if resource is None \
                       and self.config.max_cpu_time_sec is not None \
                       and state.cpu_time_sec is not None \
                       and state.cpu_time_sec \
                           >= math.ceil(self.config.max_cpu_time_sec):
                        state.set_cause(E_Containment.FAIL_CPU_TIME_EXCEEDED)
                        await self._kill_ladder(process)
                        return
                if tick % _DISK_POLL_EVERY == 0:
                    largest  = [0]
                    usage_mb = self._disk_usage_mb(state.standing_before,
                                                   largest, state)
                    #  RLIMIT_FSIZE, STOOD IN FOR (intend/59 N-8): the
                    #  largest file the call created, off the same walk.
                    if resource is None and usage_mb is not None \
                       and self.config.max_file_size_mb is not None \
                       and largest[0] > self.config.max_file_size_mb \
                                        * 1024 * 1024:
                        state.set_cause(
                            E_Containment.FAIL_FILE_SIZE_EXCEEDED)
                        await self._kill_ladder(process)
                        return
                    if usage_mb is not None:
                        state.peak_disk_mb = max(state.peak_disk_mb or 0.0,
                                                 usage_mb)
                        if self.config.max_disk_mb is not None \
                           and usage_mb > self.config.max_disk_mb:
                            state.set_cause(
                                E_Containment.FAIL_DISK_USAGE_EXCEEDED)
                            await self._kill_ladder(process)
                            return
                    free_mb = self._disk_free_mb()
                    if free_mb is not None \
                       and free_mb < self.config.min_free_disk_mb:
                        state.set_cause(E_Containment.FAIL_DISK_SPACE_LOW)
                        await self._kill_ladder(process)
                        return

            tick += 1
            await asyncio.sleep(_WATCHDOG_PERIOD_SEC)

    def _sample(self, main, state):
        """
        RETURN: None. One watchdog sample over the process group: updates
                peak RSS (MB), peak member count, summed cpu time, and the
                descendant registry (pid -> create_time) for the sweep.
        """
        try:
            procs = [main] + main.children(recursive=True)
        except psutil.NoSuchProcess:
            return
        rss_byte = 0
        cpu_sec  = 0.0
        count    = 0
        for proc in procs:
            with suppress(psutil.NoSuchProcess, psutil.AccessDenied):
                with proc.oneshot():
                    rss_byte += proc.memory_info().rss
                    times     = proc.cpu_times()
                    cpu_sec  += times.user + times.system
                    state.descendants[proc.pid] = proc.create_time()
                    count += 1
        if count == 0: return
        rss_mb = rss_byte / (1024.0 * 1024.0)
        state.peak_memory_mb = max(state.peak_memory_mb or 0.0, rss_mb)
        state.peak_pids      = max(state.peak_pids or 0, count)
        state.cpu_time_sec   = max(state.cpu_time_sec or 0.0, cpu_sec)

    @staticmethod
    def _current_memory_mb(main):
        """
        RETURN: float, current (re-sampled) group RSS in MB -- confirms a
                       peak before a MEMORY_EXCEEDED kill, so a spike that
                       already receded does not kill.
        """
        rss_byte = 0
        with suppress(psutil.NoSuchProcess, psutil.AccessDenied):
            rss_byte += main.memory_info().rss
            for proc in main.children(recursive=True):
                with suppress(psutil.NoSuchProcess, psutil.AccessDenied):
                    rss_byte += proc.memory_info().rss
        return rss_byte / (1024.0 * 1024.0)

    def _disk_usage_mb(self, standing_before=frozenset(), largest=None,
                       call=None):
        """
        RETURN: float, allocated megabytes THE CALL HOLDS -- its scratch
                       ground whole, and what it created under the work
                       dir (absent from 'standing_before', the work
                       dir's own 'TMP/' excepted as in '_standing_set').
                       Summed st_blocks (actual disk claim; a sparse
                       file counts what it allocates, not what it
                       addresses); platforms without st_blocks
                       (Windows) fall back to st_size.
                None,  if the work dir cannot be walked.

        'largest', where given, is a one-element list: on return it
        holds the size in bytes ('st_size': what was WRITTEN, as
        RLIMIT_FSIZE counts) of the largest FILE among what the call
        holds -- the watchdog's stand-in for the file-size cap.

        THE CALL'S OWN, NOT THE DIRECTORY'S (D-24). MEASURED 2026-10-19:
        the whole work dir was summed -- 'GOOD/', 'OUT/', every sibling's
        scratch -- so one case writing 150 MB put every case running
        beside it over a 100 MB cap, and all of them were killed.

        NOR A NEIGHBOUR'S (D-149). With 'call', the run's state: of what
        is new below the work dir only that counts which no other call
        running there can have made ('own_files'). Without it, all that
        is new counts.
        """
        def allocated(st):
            blocks = getattr(st, "st_blocks", None)
            return blocks * 512 if blocks is not None else st.st_size

        total_byte = 0
        scratch    = self.config.scratch_dir
        root_list  = [(str(self.work_dir), True)]
        if scratch is not None:
            root_list.append((os.path.abspath(scratch), False))
        try:
            for root, under_work_f in root_list:
                if not under_work_f and not os.path.isdir(root): continue
                stack = [root]
                while stack:
                    path = stack.pop()
                    with os.scandir(path) as entry_iter:
                        for entry in entry_iter:
                            with suppress(OSError):
                                shown = shown_path(os.path.relpath(entry.path, root))
                                if under_work_f and shown == "TMP": continue
                                st = entry.stat(follow_symlinks=False)
                                if not under_work_f \
                                   or (shown not in standing_before
                                       and own_files.own_f(self.work_dir,
                                                           call, shown)):
                                    total_byte += allocated(st)
                                    if largest is not None \
                                       and entry.is_file(
                                               follow_symlinks=False):
                                        #  MEASURED 2026-12-17 on
                                        #  windows-latest: the directory
                                        #  entry's size stands still
                                        #  while the file is written;
                                        #  the file itself is asked.
                                        if os.name == "nt":
                                            st = os.stat(entry.path)
                                        largest[0] = max(largest[0],
                                                         st.st_size)
                                if entry.is_dir(follow_symlinks=False):
                                    stack.append(entry.path)
        except OSError:
            return None
        own_files.looked(self.work_dir, call)
        return total_byte / (1024.0 * 1024.0)

    def _disk_free_mb(self):
        """
        RETURN: float, free megabytes on the filesystem holding the
                       work dir (shutil.disk_usage: platform-
                       independent).
                None,  if not determinable.
        """
        try:
            return shutil.disk_usage(str(self.work_dir)).free \
                   / (1024.0 * 1024.0)
        except OSError:
            return None

    async def _watch_stop(self, process, state, stop_event):
        """
        RETURN: None. Waits on 'stop_event'; on set, records STOPPED and
                runs the kill ladder. Completes immediately if no event.
        """
        if stop_event is None: return
        await stop_event.wait()
        if process.returncode is None:
            state.set_cause(E_Containment.FAIL_STOPPED)
            await self._kill_ladder(process)

    # ------------------------------------------------------ kill discipline

    async def _kill_ladder(self, process):
        """
        RETURN: None. killpg(SIGTERM) -> grace -> killpg(SIGKILL); applied
                to the process GROUP so children die with the test.
        """
        self._signal_group(process, signal.SIGTERM)
        with suppress(asyncio.TimeoutError):
            await asyncio.wait_for(asyncio.shield(process.wait()),
                                   timeout=_KILL_GRACE_SEC)
        if process.returncode is None or self._group_alive(process.pid):
            self._signal_group(process, getattr(signal, "SIGKILL",
                                                signal.SIGTERM))
        with suppress(Exception):
            await process.wait()

    def _hard_kill(self, process):
        """
        RETURN: None. SYNCHRONOUS, unconditional group teardown for the
                interrupted path: SIGKILL the process GROUP and the leader
                DIRECTLY. Runs even if the leader was already reaped -- its
                group id stays valid while any child lives, so the group
                kill still reaps a surviving grandchild. The direct leader
                kill covers the window before the child setsid'd (its group
                id does not exist yet, so a group kill alone would miss it).
                No await -- a cancellation cannot steal this step, so an
                interrupted run can never leak its child.
        """
        self._signal_group(process, _SIGKILL)
        if os.name == "posix":
            with suppress(ProcessLookupError, PermissionError, OSError):
                os.kill(process.pid, _SIGKILL)

    @staticmethod
    def _signal_group(process, sig):
        """
        RETURN: None. Sends 'sig' to the process group on POSIX (group id
                equals the pid: the child called setsid); falls back to
                single-process terminate/kill elsewhere.
        """
        if os.name == "posix":
            with suppress(ProcessLookupError, PermissionError, OSError):
                os.killpg(process.pid, sig)
        else:
            Procsitter._tree_ended(process, sig)

    @staticmethod
    def _tree_ended(process, sig):
        """
        RETURN: None. WHERE THERE IS NO PROCESS GROUP (Windows): the call
                and every process below it are ended -- what stands below
                is noted BEFORE the leader goes, for afterwards nothing
                names it.

        WHAT HOLDS THE CALL'S OUTPUT MUST GO WITH IT. The run is over when
        the process has ended AND its output has: a child that lives on
        holds the pipes open, and the run waits for it. MEASURED
        2027-01-01, windows-latest: a test past its cpu cap that had
        started its program as a child ('bash' that runs 'python3') was
        ended alone; the child looped on, and 'hwut.run' stood until it
        was stopped from outside, after 150 s ('test-reporting.sh caps').
        Without psutil the system's own 'taskkill /T' does it.
        """
        below_list = []
        if psutil is not None:
            with suppress(Exception):
                below_list = psutil.Process(process.pid).children(
                                                            recursive=True)
        elif os.name == "nt":
            import subprocess
            with suppress(Exception):
                subprocess.run(["taskkill", "/T", "/F", "/PID",
                                str(process.pid)], capture_output=True,
                               timeout=_KILL_GRACE_SEC)
        with suppress(Exception):
            if sig == signal.SIGTERM: process.terminate()
            else:                     process.kill()
        for below in below_list:
            with suppress(Exception): below.kill()

    @staticmethod
    def _group_alive(pid):
        """
        RETURN: True,  some member of the process group still exists.
                False, else (or not determinable on this platform).
        """
        if os.name != "posix": return False
        try:
            os.killpg(pid, 0)
            return True
        except (ProcessLookupError, PermissionError, OSError):
            return False

    async def _ended_with_output(self, process, state, exit_task,
                                 pump_tuple):
        """
        RETURN: None, when the call has ended and its output is read to
                the end -- or a pump raised, or the output was still held
                after everything that could hold it was ended (the pumps
                are then pending, and the caller cancels them).

        WHAT ESCAPED IS ENDED FIRST, THEN THE OUTPUT IS READ. A program
        that the call started in a session of its own ('setsid') is no
        member of the call's group, and it holds the call's output: no
        kill of the group reaches it, and the output never ends while it
        lives. MEASURED before (the list of errors D-151, 2027-01-02):
        limit 2 s, 'setsid sleep 43 & sleep 44' -- the run ended after
        43.5 s; 'setsid sleep 47 &' and the test ends -- 47.5 s, '[OK]'.
        The output was awaited to its end BEFORE the sweep.

        A call that a cap ended owes nobody a grace; one that ended by
        itself gets '_STRAGGLER_GRACE_SEC' for its output, as its group
        does from the watchdog.
        """
        pending = {exit_task, *pump_tuple}
        while exit_task in pending:
            done, pending = await asyncio.wait(
                pending, return_when=asyncio.FIRST_COMPLETED)
            if self._raised_f(done): return
        if not pending: return
        if state.cause is None:
            done, pending = await asyncio.wait(
                pending, timeout=_STRAGGLER_GRACE_SEC,
                return_when=asyncio.FIRST_EXCEPTION)
            if not pending or self._raised_f(done): return
        self._signal_group(process, _SIGKILL)
        self._sweep(state)
        self._marked_ended()
        await asyncio.wait(pending, timeout=_KILL_GRACE_SEC,
                           return_when=asyncio.FIRST_EXCEPTION)

    @staticmethod
    def _raised_f(task_set):
        """
        RETURN: True,  one of the finished tasks ended by an exception.
                False, else.
        """
        return any(not task.cancelled() and task.exception() is not None
                   for task in task_set)

    def _marked_ended(self):
        """
        RETURN: None. Ends every process that carries the word of THIS
                call in its environment ('HWUT_CALL', auxiliary/
                call_mark) -- what the call started and the watchdog
                never saw below it: a program that left the group before
                the first sample, while the call itself ended at once.
                Nothing is done without psutil or without the word.
        """
        from ...auxiliary.call_mark import ENV_NAME
        word = (self.config.env or {}).get(ENV_NAME)
        if psutil is None or not word: return
        own = os.getpid()
        for proc in psutil.process_iter():
            with suppress(Exception):
                if proc.pid != own and proc.environ().get(ENV_NAME) == word:
                    proc.kill()

    def _sweep(self, state):
        """
        RETURN: None. Post-mortem: kills every observed descendant that
                still exists AND matches its recorded create_time (pid
                reuse guard). Catches group escapees (double setsid).
        """
        if psutil is None: return
        for pid, created in state.descendants.items():
            with suppress(psutil.NoSuchProcess, psutil.AccessDenied,
                          Exception):
                proc = psutil.Process(pid)
                if abs(proc.create_time() - created) < 1e-4:
                    proc.kill()

    # -------------------------------------------------------- I/O machinery
    # (ported from the previous implementation; battle-tested patterns)

    async def _pump(self, stream, handler, state=None):
        """
        RETURN: None. Reads 'stream' to EOF. Chunks go to 'handler' when
                given; otherwise they are discarded -- the stream is
                ALWAYS consumed, a full OS pipe would block the child.
                A handler exception propagates (harness fault).

        With 'state', every chunk marks 'last_output_sec' -- the silence
        cap reads that mark. Marked BEFORE the handler runs: what is
        timed is the CALL's silence, never a slow consumer's.
        """
        while not stream.at_eof():
            data = await stream.read(4096)
            if data:
                if state is not None:
                    state.last_output_sec = time.monotonic()
                if handler is not None:
                    await handler(data)

    async def _pump_stdin(self, writer, reader):
        """
        RETURN: None. Pipes 'reader' into the child's stdin; closes on EOF.
                Completes immediately if no reader is given.
        """
        if reader is None: return
        try:
            while not reader.at_eof():
                data = await reader.read(4096)
                if not data: break
                writer.write(data)
                await writer.drain()
            if writer.can_write_eof():
                writer.write_eof()
            await writer.drain()
            writer.close()
        except (ConnectionResetError, BrokenPipeError):
            pass    # child ended before consuming stdin: normal

    async def _close_stdin_transport(self, process):
        """
        RETURN: None. Closes the writable stdin pipe and awaits the OS
                acknowledgment, preventing file-descriptor leaks.
        """
        if not process.stdin: return
        with suppress(Exception):
            process.stdin.close()
            await process.stdin.wait_closed()
