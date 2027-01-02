"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A TOOL THAT IS MADE READY FOR A RUN AND ENDED AFTER IT (spec/63
         section 4): one with a 'setup', a 'launch', a 'shutdown' or a
         'teardown' in 'HWUT_ROOT/toolbox.conf' -- a container that holds other
         tools, a server, a board. hwut runs its scripts and its probes as
         they are written; what they start it does not know.

    check       its own probe                       NOT AVAILABLE
    setup       its 'setup'                         NOT PROVIDED
    launch      its 'launch'; NOTHING IS ASKED OF   NOT LAUNCHABLE
                WHAT IT HOLDS (spec/63 D-61)
    functional  THE WAY OF A CASE THAT ENDED RED,    NOT FUNCTIONAL
                ASKED FROM THE TOP (intend/80 F-4):
                first the tool itself -- its 'alive',
                where it states one; else its own
                probe again, where that is a '$( )'
                (H-14). It does not answer: it is
                the root, NOT FUNCTIONAL. It
                answers: the probes of the held
                tools that the case took from it,
                and those alone; what does not
                answer is in 'lacking_db', and the
                root is that tool, not the holder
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
import shlex
import threading
import uuid
from dataclasses import replace

from ...auxiliary.hwucon_facade import CValues

from .local_host import (LIBRARY_MARK, LocalHost, PROBE_SAYS, lacking_on,
                         lacking_text)
from .platform  import CStepResult, E_PlatformFailure, Platform

#  A SETUP THAT TAKES LONGER THAN THIS SAYS WHAT IT DOES.
SAY_SEC = 2.0

#  HOW PROGRAMS ARE LOOKED FOR INSIDE A PLACE: the POSIX shell there writes each
#  that it does not find, and ends 0. 'which' stands in fewer images than 'sh'.
_LOOK_LINE = "sh -c 'for each in \"$@\"; do command -v \"$each\" > /dev/null " \
             "2>&1 || echo \"$each\"; done' sh"

#  HOW A SHARED LIBRARY IS: $1 its name, $2 the variable that may name it
#  ('local_host.py', LIBRARY_MARK). The loader's own list; where there is none
#  (macOS, Alpine) Python's search, and then the files. Found: 0.
_LIBRARY_GONE = 3
_LIBRARY_LINE = "sh -c 'PATH=$PATH:/sbin:/usr/sbin; " \
    "printenv \"$2\" > /dev/null && exit 0; " \
    "if ldconfig -p > /dev/null 2>&1; then " \
    "ldconfig -p | grep \"lib$1[.]so\" > /dev/null && exit 0; else " \
    "python3 -c \"import ctypes.util, sys; " \
    "sys.exit(not ctypes.util.find_library(sys.argv[1]))\" \"$1\" " \
    "2> /dev/null && exit 0; " \
    "find /lib/ /usr/lib/ /usr/local/lib/ -name \"lib$1.so*\" 2> /dev/null " \
    "| grep . > /dev/null && exit 0; fi; exit %i' sh" % _LIBRARY_GONE

#  WHAT '%{run}' STANDS FOR: one word per process that runs cases.
_RUN_WORD_DB = {}


def run_word():
    """RETURN: str, a word of this run and of no other: '4711-3fa9c2d1'."""
    pid = os.getpid()
    if pid not in _RUN_WORD_DB:
        _RUN_WORD_DB[pid] = "%i-%s" % (pid, uuid.uuid4().hex[:8])
    return _RUN_WORD_DB[pid]


class LaunchedTool(Platform):
    """The tool 'tool' (a CTool of 'toolbox.conf') on the LocalHost 'host' -- one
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
        self.lacking_db  = {}          # held tool -> what its probe misses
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
                                  lacking_text(lacking)
                                  if any(each.startswith(PROBE_SAYS)
                                         for each in lacking)
                                  else "not found: %s" % ", ".join(lacking))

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
            if name in self.lacking_db: continue
            lacking = self._lacking_of(name)
            if lacking: self.lacking_db[name] = lacking
        return tuple(name for name in name_tuple if name in self.lacking_db)

    def _lacking_of(self, name):
        """
        RETURN: tuple of str, what the probe of the held tool 'name' misses
                now: its call, where that does not exit 0; of a probe that
                names programs, those that are not found WHERE THE TOOL RUNS.
                Empty, where it answers, and where this tool holds none of
                that name.

        A tool runs inside a place that has the start word 'execute'
        ('CTool.start_call'): its programs are looked for there, by that
        word. THE START WORD ITSELF IS THE DOOR: this machine starts it, and
        its programs are looked for here; so are those of every tool in a
        place without one. A LIBRARY is looked for as a program is: what runs
        in a container takes its library from there (ruled 2027-01-02).
        MEASURED before (the list of errors D-147): a probe of names was
        taken to answer, and the case was booked red for a program that
        nobody has.
        """
        held = self.tool.held(name)
        if held is None: return ()
        if held.probe_call is not None:
            line = held.probe_call.raw
            return () if self._script_ran(line, 120)[0] == 0 else (line,)
        door = self.tool.start_call
        if door is None or held.call is not None and held.call.raw == door.raw:
            return tuple(program for program in held.program_tuple
                         if not self.host.found(program))
        library_tuple = tuple(each for each in held.program_tuple
                              if each.startswith(LIBRARY_MARK))
        program_tuple = tuple(each for each in held.program_tuple
                              if each not in library_tuple)
        return tuple(text for each in library_tuple
                     for text in self._library_lacking_inside(door, each)) \
               + self._lacking_inside(door, program_tuple)

    def _library_lacking_inside(self, door, library):
        """RETURN: tuple of str, empty where this place has the shared library
        'library' ('library:<x>'), asked by its start word 'door' (CText);
        else the library, or that it cannot be looked for."""
        name = library[len(LIBRARY_MARK):]
        code, _ = self._script_ran(
            " ".join([door.raw, _LIBRARY_LINE, shlex.quote(name),
                      shlex.quote("HWUT_LIB" + name.upper())]), 120)
        if code == 0:             return ()
        if code == _LIBRARY_GONE: return (library,)
        return (self._unasked_text(library),)

    def _unasked_text(self, what):
        """RETURN: str, that 'what' cannot be looked for inside this place,
        and what to write in its stead."""
        return "%s: cannot be looked for inside '%s', its 'execute' starts " \
               "no 'sh' => probe: \"$( ... )\"" % (what, self.name)

    def _lacking_inside(self, door, program_tuple):
        """RETURN: tuple of str, the programs of 'program_tuple' that are not
        found inside this place, asked by its start word 'door' (CText); that
        they cannot be looked for, where it starts no 'sh'."""
        if not program_tuple: return ()
        code, output = self._script_ran(
            " ".join([door.raw, _LOOK_LINE]
                     + [shlex.quote(each) for each in program_tuple]),
            120)
        if code != 0:
            return (self._unasked_text(", ".join(program_tuple)),)
        said = {line.strip() for line in output.splitlines()}
        return tuple(program for program in program_tuple if program in said)

    def functional(self, instance=1, needed=()):
        """
        RETURN: CStepResult, passed where it stands still: its 'alive'
                answers -- where it states none: its own probe, being a
                '$( )'; failed NOT_FUNCTIONAL, else: it is the root.

        'needed': the held tools that the task which failed took from it.
        Each is asked, where the tool itself stands. One that does not
        answer is noted in 'lacking_db' and this passes: THE ROOT IS THE
        HELD TOOL, NOT ITS HOLDER. NO OTHER TOOL IS ASKED (intend/80 F-4,
        ruled 2026-12-27; it was: the other held tools of the run, to tell
        a tool that lacks from a holder that is gone -- spec/63 E-42).

        ITS OWN probe of names is not asked again: a program does not leave
        PATH. What it holds was asked by nobody: names there are looked for.
        """
        key, call = ("alive", self.tool.alive) if self.tool.alive is not None \
                    else ("probe", self.tool.probe_call)
        if call is not None:
            code, output = self._script_ran(call.raw, 120)
            if code != 0:
                return CStepResult.failed(
                    E_PlatformFailure.NOT_FUNCTIONAL,
                    "its %s '%s' exited %i: %s"
                    % (key, call.raw, code, _last(output)))
        self.asked(needed)
        return CStepResult.passed()

    def call_ended(self, call):
        """
        RETURN: CStepResult, passed where the tool's 'end_call' exited 0:
                what the case of the word 'call' started inside the tool is
                ended there ('%{call}' in the line is that word);
                failed NOT_TERMINABLE, where it did not exit 0;
                None, where the tool states no 'end_call': nothing was
                done, and what the case started may still run in it.

        For a case whose caller hwut ended by force -- a time limit, a cap
        (the list of errors D-145). The tool's author knows how a call is
        ended inside; hwut knows when.
        """
        line = self.tool.end_call
        if line is None: return None
        values = replace(self._values(), call=call)
        code, output = self.host.ran(line.raw, 120, values)
        if code == 0: return CStepResult.passed()
        return CStepResult.failed(
            E_PlatformFailure.NOT_TERMINABLE,
            "its end_call '%s' exited %i: %s" % (line.raw, code,
                                                 _last(output)))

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
