"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A TOOL THAT IS MADE READY FOR A RUN AND ENDED AFTER IT (spec/63
         section 4): one with a 'setup', a 'launch', a 'shutdown' or a
         'teardown' in 'HWUT_ROOT/tools.conf' -- a container that holds other
         tools, a server, a board. hwut runs its scripts and its probes as
         they are written; what they start it does not know.

    check       its own probe                       NOT AVAILABLE
    setup       its 'setup'                         NOT PROVIDED
    launch      its 'launch'; NOTHING IS ASKED OF   NOT LAUNCHABLE
                WHAT IT HOLDS (spec/63 D-61)
    functional  asked where a case that uses it     NOT FUNCTIONAL
                ended red: its own probe again,
                where that is a '$( )' (H-14); then
                the probes of the held tools that
                the case took from it. What does
                not answer is in 'lacking_db'; where
                no held tool of the run answers,
                it is the holder that is gone
    asked       the probes of held tools, for who
                wants to know before a case runs
                ('hwut.play', 'hwut.tools.probe')
    shutdown, teardown                              NOT TERMINABLE,
                                                    NOT REMOVABLE

One instance per run: the stages of 'platform.py'; its scripts and probes run
by its HOST ('local_host.py'), without a shell, in the project's root.

'jobs' OF A TOOL (H-28) is its 'job_n': how many cases use it at a time.

WHAT A SETUP DOES IS SAID only where it takes longer than SAY_SEC, in the words
of its script: the first line that it writes (D-22); one that writes nothing
is 'not ready yet' after three times as long.
______________________________________________________________________________
"""
import os
import threading
import uuid

from ...auxiliary.hwucon_facade import CValues

from .local_host import LocalHost, lacking_on
from .platform  import CStepResult, E_PlatformFailure, Platform

#  A SETUP THAT TAKES LONGER THAN THIS SAYS WHAT IT DOES.
SAY_SEC = 2.0

#  WHAT '%{run}' STANDS FOR: one word per process that runs cases.
_RUN_WORD_DB = {}


def run_word():
    """RETURN: str, a word of this run and of no other: '4711-3fa9c2d1'."""
    pid = os.getpid()
    if pid not in _RUN_WORD_DB:
        _RUN_WORD_DB[pid] = "%i-%s" % (pid, uuid.uuid4().hex[:8])
    return _RUN_WORD_DB[pid]


class LaunchedTool(Platform):
    """The tool 'tool' (a CTool of 'tools.conf') on the LocalHost 'host' -- one
    of the project's 'root', where none is given --, for one run. 'asked_tuple' names the held
    tools that the run needs of it."""
    KIND = "tool"

    def __init__(self, tool, root, host=None, asked_tuple=(), toolbox=None):
        Platform.__init__(self, tool.name,
                          {key: text.raw for key, text in tool.script_db},
                          root=root)
        self.tool        = tool
        self.host        = host or LocalHost(root)
        self.asked_tuple = tuple(asked_tuple)
        self.toolbox     = toolbox or tool.name   # that it is taken from
        self.lacking_db  = {}          # held tool -> (its probe,): silent
        self._write      = None        # where a setup says what it does

    def job_n(self):
        """RETURN: int, how many cases may use the tool at a time; None: no
        bound."""
        return self.tool.jobs

    def _values(self):
        """RETURN: CValues, what the scripts and probes may name."""
        return CValues(root=self.root, directory=self.root, run=run_word())

    def _check(self):
        """RETURN: CStepResult, passed where its own probe answers."""
        call    = self.tool.probe_call
        lacking = lacking_on(self.host, self.tool.program_tuple,
                             None if call is None else call.raw,
                             self._values())
        if not lacking: return CStepResult.passed()
        return CStepResult.failed(E_PlatformFailure.NOT_AVAILABLE,
                                  "not found: %s" % ", ".join(lacking))

    def _setup(self, write, log):
        """RETURN: CStepResult, passed; 'write' takes what the script says,
        where it takes long."""
        self._write = write
        return CStepResult.passed()

    def asked(self, name_iterable=None):
        """
        RETURN: tuple of str, the held tools of 'name_iterable' -- of
                'asked_tuple', those that the run needs, where none is given
                -- that do not answer; each stands in 'lacking_db' with its
                probe. One that is known not to answer is not asked again.
        """
        name_tuple = self.asked_tuple if name_iterable is None \
                     else tuple(name_iterable)
        for name in name_tuple:
            if name not in self.lacking_db and not self.answers_f(name):
                self.lacking_db[name] = (self.tool.held(name).probe_call.raw,)
        return tuple(name for name in name_tuple if name in self.lacking_db)

    def answers_f(self, name):
        """RETURN: bool, True where the probe of the held tool 'name' answers
        now; also where it is no call -- there is nothing to ask."""
        held = self.tool.held(name)
        if held is None or held.probe_call is None: return True
        return self._script_ran(held.probe_call.raw, 120)[0] == 0

    def functional(self, instance=1, needed=()):
        """
        RETURN: CStepResult, passed where it stands still: its own probe,
                being a '$( )', answers, and so does a tool that it holds;
                failed NOT_FUNCTIONAL, else.

        'needed': the held tools that the task which failed took from it.
        Each is asked. ONE THAT DOES NOT ANSWER IS THE TOOL'S FAULT, NOT THE
        HOLDER'S, AS LONG AS ANOTHER HELD TOOL OF THE RUN ANSWERS: it is
        noted in 'lacking_db', and this passes. Where none answers, the
        holder is gone.

        A probe of names is not asked again: a program does not leave PATH.
        """
        if self.tool.probe_call is not None:
            line = self.tool.probe_call.raw
            code, output = self._script_ran(line, 120)
            if code != 0:
                return CStepResult.failed(
                    E_PlatformFailure.NOT_FUNCTIONAL,
                    "its probe '%s' exited %i: %s"
                    % (line, code, _last(output)))
        known_set  = set(self.lacking_db)
        needed_set = set(needed)
        if not set(self.asked(needed)) - known_set: return CStepResult.passed()
        #  IS IT THE TOOL, OR THE HOLDER? The other held tools of the run
        #  are asked until one answers.
        other_tuple = tuple(name for name in self.asked_tuple
                            if name not in needed_set
                            and name not in known_set)
        if not other_tuple or any(not self.asked((name,))
                                  for name in other_tuple):
            return CStepResult.passed()
        silent_tuple = tuple(name for name in self.lacking_db
                             if name not in known_set)
        for name in silent_tuple: del self.lacking_db[name]
        return CStepResult.failed(
            E_PlatformFailure.NOT_FUNCTIONAL,
            "no tool that it holds answers any more (%s)"
            % ", ".join(silent_tuple))

    def _script_ran(self, line, timeout):
        """RETURN: (int, str), the exit status of 'line' on the host and what
        it said; (255, why) where it could not be started or took too
        long."""
        write, self._write = self._write, None
        if write is None:
            return self.host.ran(line, timeout, self._values())
        saying = _Saying(self.name, write)
        try:
            return self.host.ran(line, timeout, self._values(), saying.heard)
        finally:
            saying.over()


class _Saying:
    """What a setup is doing, said once: its first line, where it still runs
    after SAY_SEC; that it is not ready, where it has written none for three
    times as long."""

    def __init__(self, name, write):
        self.name, self._write = name, write
        self._lock   = threading.Lock()
        self._line   = None            # the first line it wrote
        self._due_f  = False           # SAY_SEC are over
        self._timers = [threading.Timer(SAY_SEC, self._due),
                        threading.Timer(3 * SAY_SEC, self._say,
                                        ("not ready yet",))]
        for timer in self._timers:
            timer.daemon = True
            timer.start()

    def heard(self, line):
        """RETURN: None. 'line' is what the script wrote."""
        with self._lock:
            if self._line is not None: return
            self._line = line
            due_f      = self._due_f
        if due_f: self._say(line)

    def over(self):
        """RETURN: None. The script ended: nothing is said any more."""
        for timer in self._timers: timer.cancel()
        with self._lock: self._write = None

    def _due(self):
        """RETURN: None. SAY_SEC are over."""
        with self._lock:
            self._due_f = True
            line        = self._line
        if line is not None: self._say(line)

    def _say(self, text):
        """RETURN: None. 'text' said, unless something was said before."""
        with self._lock:
            write, self._write = self._write, None
        if write is not None: write("SETUP: tool '%s': %s" % (self.name, text))


def _last(output):
    """RETURN: str, the last line of 'output' with text; 'no output'."""
    return next((line.strip() for line in reversed(output.splitlines())
                 if line.strip()), "no output")
