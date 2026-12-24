"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A TOOL THAT IS MADE READY FOR A RUN AND ENDED AFTER IT (spec/63
         section 4): one with a 'setup', a 'launch', a 'shutdown' or a
         'teardown' in 'HWUT_ROOT/tools.conf' -- a container that holds other
         tools, a server, a board. hwut runs its scripts and its probes as
         they are written; what they start it does not know.

    check       its own probe, on this host         NOT AVAILABLE
    setup       its 'setup'                         NOT PROVIDED
    launch      its 'launch', then the probe of     NOT LAUNCHABLE
                every held tool that the run needs;
                what does not answer is in
                'lacking_db' (intend/63 H-42)
    functional  the probe of a held tool again      NOT FUNCTIONAL
    shutdown, teardown                              NOT TERMINABLE,
                                                    NOT REMOVABLE

One instance per run: the platform's stages ('platform.py'), its scripts
without a shell ('auxiliary/command.py'), in the project's root.
______________________________________________________________________________
"""
import os
import subprocess
import uuid

from ...auxiliary               import command
from ...auxiliary.hwucon_facade import CValues

from .platform import CStepResult, E_PlatformFailure, Platform

#  WHAT '%{run}' STANDS FOR: one word per process that runs cases.
_RUN_WORD_DB = {}


def run_word():
    """RETURN: str, a word of this run and of no other: '4711-3fa9c2d1'."""
    pid = os.getpid()
    if pid not in _RUN_WORD_DB:
        _RUN_WORD_DB[pid] = "%i-%s" % (pid, uuid.uuid4().hex[:8])
    return _RUN_WORD_DB[pid]


class LaunchedTool(Platform):
    """The tool 'tool' (a CTool of 'tools.conf') on this host, for one run.
    'lacking_of()' answers what its own probe misses; 'asked_tuple' names the
    held tools that the run needs of it."""
    KIND = "tool"

    def __init__(self, tool, root, lacking_of=None, asked_tuple=(),
                 toolbox=None):
        Platform.__init__(self, tool.name,
                          {key: text.raw for key, text in tool.script_db},
                          root=root)
        self.tool        = tool
        self.lacking_of  = lacking_of
        self.asked_tuple = tuple(asked_tuple)
        self.toolbox     = toolbox or tool.name   # that it is taken from
        self.lacking_db  = {}          # held tool -> (its probe,): silent

    def _values(self):
        """RETURN: CValues, what the scripts and probes may name."""
        return CValues(root=self.root, directory=self.root, run=run_word())

    def _check(self):
        """RETURN: CStepResult, passed where its own probe answers."""
        lacking = () if self.lacking_of is None else self.lacking_of()
        if not lacking: return CStepResult.passed()
        return CStepResult.failed(E_PlatformFailure.NOT_AVAILABLE,
                                  "not found: %s" % ", ".join(lacking))

    def _setup(self, write, log):
        """RETURN: CStepResult, passed; says what the script is about to do,
        for it may take minutes."""
        if self.spec.get("setup"):
            write("SETUP: tool '%s': %s" % (self.name, self.spec["setup"]))
        return CStepResult.passed()

    def launch(self, instance=1):
        """RETURN: CStepResult, as 'Platform.launch'; where it runs, every
        tool of 'asked_tuple' has been probed in it."""
        result = Platform.launch(self, instance)
        if result.good_f:
            self.lacking_db = {name: (self.tool.held(name).probe_call.raw,)
                               for name in self.asked_tuple
                               if not self.answers_f(name)}
        return result

    def answers_f(self, name):
        """RETURN: bool, True where the probe of the held tool 'name' answers
        now; also where it is no call -- there is nothing to ask."""
        held = self.tool.held(name)
        if held is None or held.probe_call is None: return True
        return self._script_ran(held.probe_call.raw, 120)[0] == 0

    def functional(self, instance=1):
        """RETURN: CStepResult, passed where one held tool that answered at
        the launch answers still; failed NOT_FUNCTIONAL, else."""
        name = next((n for n in self.asked_tuple if n not in self.lacking_db),
                    None)
        if name is None or self.answers_f(name): return CStepResult.passed()
        return CStepResult.failed(
            E_PlatformFailure.NOT_FUNCTIONAL,
            "its tool '%s' does not answer any more" % name)

    def _script_ran(self, line, timeout):
        """RETURN: (int, str), the exit status of 'line' and what it said;
        (255, why) where it could not be started or took too long."""
        try:
            done = command.run(line, self.root, timeout=timeout,
                               values=self._values())
        except command.CommandRefused as refusal:
            return 255, str(refusal)
        except subprocess.TimeoutExpired:
            return 255, "took longer than %i s" % timeout
        except OSError as error:
            return 255, str(error)
        return done.returncode, done.stdout + done.stderr
