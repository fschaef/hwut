"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE TOOL INSTANCE -- a tool on a host (intend/63 H-1, H-14, H-15,
         H-17, section 5). What a test can use -- a program, a board, a
         container -- as it stands on ONE host of a run: asked whether it
         answers there, made ready ONCE for all the cases of the run that
         use it, ended once at the end.

    ToolInstance(name, host, spec)    a tool of 'tools { }' (H-17) on the
                                      HOST 'host' (host_wire.py)
    KindTool(name, platform)          a tool whose work a platform kind
                                      does today -- 'container.py',
                                      'board.py' -- wrapped, not rewritten

    step        stage from -> to          fails as
    probe()     any (unchanged)           NOT AVAILABLE
    setup()     UNPREPARED -> PREPARED    NOT PROVIDED
    launch()    PREPARED   -> ACTIVE      NOT LAUNCHABLE
    shutdown()  ACTIVE     -> PREPARED    NOT TERMINABLE
    teardown()  PREPARED   -> UNPREPARED  NOT REMOVABLE
    at_once()   how many cases may use it at the same time; None: no bound

The stages, the six failures and the step's answer are the platform's
('platform.py': E_PlatformStage, E_PlatformFailure, CStepResult): one
vocabulary for both while the kinds stand. ONE instance per run: 'launch'
and 'shutdown' take no instance number (H-15: never once per test).

A TOOL'S SPEC, as 'tools { }' will hand it (S-1 reads it):

    probe       tuple of tuples of str: the programs it needs on the host,
                each a tuple of ALTERNATIVES, any one enough -- a probe
                line as 'CProbe.program_tuple' answers it today
    at_once     int >= 1, or absent: no bound of its own
    setup, launch, shutdown, teardown
                ONE '$( )' CALL each (intend/65 CmdScheme, COMMAND):
                read by 'auxiliary/command.py', run by the host -- no
                shell on this host

Nobody calls these yet (intend/63 S-3a): the platform kinds stay the only
path. S-3b moves the callers.
______________________________________________________________________________
"""
from ...auxiliary import command
from ...auxiliary.hwucon_facade import call_line

from .platform import CStepResult, E_PlatformFailure, E_PlatformStage

#  THE SCRIPTS A TOOL MAY STATE, in the order they are taken.
SCRIPT_KEY_TUPLE = ("setup", "launch", "shutdown", "teardown")
#  THE KEYS OF A TOOL (H-17).
KEY_TUPLE        = ("probe", "at_once") + SCRIPT_KEY_TUPLE
#  HOW LONG A SCRIPT MAY TAKE: a setup builds (an image) and may take long.
SCRIPT_SEC_DB    = {"setup": 1800}
SCRIPT_SEC       = 120
#  THE FAILURE OF EACH SCRIPT'S STEP.
_FAILURE_DB = {
    "setup":    E_PlatformFailure.NOT_PROVIDED,
    "launch":   E_PlatformFailure.NOT_LAUNCHABLE,
    "shutdown": E_PlatformFailure.NOT_TERMINABLE,
    "teardown": E_PlatformFailure.NOT_REMOVABLE,
}


class ToolInstance:
    """The tool 'name' on the host 'host' (a HostWire), as 'spec' states
    it; 'stage' where it stands."""

    def __init__(self, name, host, spec):
        self.name   = name
        self.host   = host
        self.spec   = spec
        self.stage  = E_PlatformStage.UNPREPARED

    @classmethod
    def spec_faults(cls, name, spec):
        """
        RETURN: tuple of (str, str), one (key, text) per fault of 'spec':
                a key no tool has, an 'at_once' that is no number >= 1, a
                script that is not ONE '$( )' call -- 'text' one line
                naming the tool and the remedy;
                empty, where the spec reads.
        """
        fault_list = [(key, "tool '%s': key '%s' is not a tool's key -- %s"
                            % (name, key, ", ".join(KEY_TUPLE)))
                      for key in spec if key not in KEY_TUPLE]
        at_once = spec.get("at_once")
        if "at_once" in spec and (isinstance(at_once, bool)
                                  or not isinstance(at_once, int)
                                  or at_once < 1):
            fault_list.append(("at_once", "tool '%s': 'at_once' wants a "
                                          "number >= 1" % name))
        for key in SCRIPT_KEY_TUPLE:
            if key not in spec: continue
            text = spec[key]
            try:
                line = call_line(text, chain_f=False) \
                       if isinstance(text, str) else None
            except command.CommandRefused as refusal:
                fault_list.append((key, "tool '%s': %s" % (name, refusal)))
                continue
            if line is None:
                fault_list.append((key, "tool '%s': '%s' is a call -- write "
                                        "\"$( <command line> )\""
                                        % (name, key)))
        return tuple(fault_list)

    def at_once(self):
        """
        RETURN: int, how many cases may use the tool at the same time;
                None, where the spec states no 'at_once': no bound of its
                own, the host's 'jobs' alone count.
        """
        return self.spec.get("at_once")

    def probe(self):
        """
        RETURN: CStepResult, passed where every program of the probe can
                be started on the host -- one of each group of
                alternatives -- or the host's daemon probes there
                ('found' None);
                failed NOT_AVAILABLE, else -- 'remedy' the tool, the host
                and the programs not found.

        Changes no stage; may be asked at any stage, any number of times
        (H-14: asked before a host gets a case, again when one ends red).
        """
        missing = [" or ".join(group)
                   for group in self.spec.get("probe", ())
                   if not any(self.host.found(program) is not False
                              for program in group)]
        if not missing: return CStepResult.passed()
        where = self.host.where()
        return CStepResult.failed(
            E_PlatformFailure.NOT_AVAILABLE,
            "tool '%s'%s: not found: %s"
            % (self.name, " on %s" % where if where else "",
               ", ".join(missing)))

    def setup(self):
        """
        RETURN: CStepResult, passed where the 'setup' call exits 0 or none
                is stated; the stage is PREPARED.
                failed NOT_PROVIDED, else; the stage stays UNPREPARED.

        Raises AssertionError where the stage is not UNPREPARED.
        """
        self._from(E_PlatformStage.UNPREPARED, "setup")
        result = self._scripted("setup")
        if result.good_f: self.stage = E_PlatformStage.PREPARED
        return result

    def launch(self):
        """
        RETURN: CStepResult, passed where the 'launch' call exits 0 or
                none is stated; the stage is ACTIVE.
                failed NOT_LAUNCHABLE, else; the stage stays PREPARED.

        Raises AssertionError where the stage is not PREPARED: one launch
        per run (H-15).
        """
        self._from(E_PlatformStage.PREPARED, "launch")
        result = self._scripted("launch")
        if result.good_f: self.stage = E_PlatformStage.ACTIVE
        return result

    def shutdown(self):
        """
        RETURN: CStepResult, passed where the 'shutdown' call exits 0 or
                none is stated;
                failed NOT_TERMINABLE, else. The stage is PREPARED either
                way: nothing more can be done to it.

        Raises AssertionError where the stage is not ACTIVE.
        """
        self._from(E_PlatformStage.ACTIVE, "shutdown")
        result = self._scripted("shutdown")
        self.stage = E_PlatformStage.PREPARED
        return result

    def teardown(self):
        """
        RETURN: CStepResult, passed where the 'teardown' call exits 0 or
                none is stated; the stage is UNPREPARED.
                failed NOT_REMOVABLE, else; the stage stays PREPARED.

        Raises AssertionError where the stage is not PREPARED.
        """
        self._from(E_PlatformStage.PREPARED, "teardown")
        result = self._scripted("teardown")
        if result.good_f: self.stage = E_PlatformStage.UNPREPARED
        return result

    def _scripted(self, key):
        """
        RETURN: CStepResult, passed where the spec states no call 'key'
                or the call exits 0 on the host;
                failed as the step's name says, else -- 'remedy'
                "tool '<name>': '<line>' exited <n>[ on <where>]: <last
                line>".
        """
        text = self.spec.get(key)
        if not text: return CStepResult.passed()
        try:
            line = call_line(text, chain_f=False)
        except command.CommandRefused as refusal:
            return CStepResult.failed(_FAILURE_DB[key],
                                      "tool '%s': %s" % (self.name, refusal))
        code, output = self.host.ran(line, SCRIPT_SEC_DB.get(key, SCRIPT_SEC))
        if code == 0: return CStepResult.passed()
        last  = next((each.strip() for each in reversed(output.splitlines())
                      if each.strip()), "no output")
        where = self.host.where()
        return CStepResult.failed(
            _FAILURE_DB[key], "tool '%s': '%s' exited %i%s: %s"
            % (self.name, line, code, " on %s" % where if where else "",
               last))

    def _from(self, stage, step):
        """RETURN: None. Raises AssertionError where the tool does not
        stand at 'stage', naming the step refused."""
        assert self.stage is stage, \
               "tool '%s': %s from stage %s" % (self.name, step,
                                               self.stage.name)


class KindTool(ToolInstance):
    """
    A tool whose work a platform KIND does today -- a 'Container' (H-15),
    a 'Board' (H-14) -- on this host: the steps are the kind's, instance 1,
    unchanged. 'platform' is the kind's object; 'stage' is its stage.
    """

    def __init__(self, name, platform):
        self.name     = name
        self.host     = None
        self.spec     = {}
        self.platform = platform

    @property
    def stage(self):
        """RETURN: E_PlatformStage, the stage of the wrapped platform --
        its own steps set it."""
        return self.platform.stage

    def at_once(self):
        """
        RETURN: int, the platform's 'job_n' -- a board's 1;
                None, where it bounds nothing of its own.
        """
        return self.platform.job_n()

    def probe(self):
        """
        RETURN: CStepResult, the kind's 'check': passed where it can be
                had now; failed NOT_AVAILABLE, else. Changes no stage.
        """
        return self.platform.check()

    def setup(self):
        """
        RETURN: CStepResult, the kind's 'setup' (asserting a passed probe
                before it, as the kind does): passed, PREPARED; failed
                NOT_PROVIDED, else.
        """
        return self.platform.setup()

    def launch(self):
        """RETURN: CStepResult, the kind's 'launch' of its one instance:
        passed, ACTIVE; failed NOT_LAUNCHABLE, else."""
        return self.platform.launch(1)

    def shutdown(self):
        """RETURN: CStepResult, the kind's 'shutdown' of its one
        instance: passed, or failed NOT_TERMINABLE; PREPARED either way."""
        return self.platform.shutdown(1)

    def teardown(self):
        """RETURN: CStepResult, the kind's 'teardown': passed, UNPREPARED;
        failed NOT_REMOVABLE, else."""
        return self.platform.teardown()
