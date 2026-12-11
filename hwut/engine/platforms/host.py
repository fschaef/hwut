# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
"""
PURPOSE: A CONTAINER IN THE ROLE OF A REMOTE HOST (spec/50 section 9; U-58
         .. U-65, U-60). Its own scheme -- the remote host's, not the
         toolbox's: a DAEMON inside, a real hwut without the display, does
         all the work of the part it is handed (U-59, U-62).

    check      as a container: the engine here, the image or its recipe
    setup      as a container: the image
    launch     the container started (idle, the tree mounted at its own
               path); the daemon started in it over '<engine> exec -i';
               'platform.launch' on the wire, 'platform.ready' back with
               the daemon's identity -- not this hwut's: NOT LAUNCHABLE
               (U-61). The heartbeat is watched from here on (D-11).
    run_part   'plan.run' with the near run's command line and directory;
               every message of the far run handed to 'on_message', in
               order, until 'plan.done'. Three heartbeats missed, or the
               wire closed: NOT FUNCTIONAL.
    shutdown   'platform.shutdown', then the container stopped.

THE DAEMON'S CALL: the engine's 'exec' -- or, where the entry's engine is
a test's stand-in, whatever that stand-in does with the same words.
"""
import os

from .container   import Container, engine, _unlaunched
from .daemon_talk import DaemonTalk, HEARTBEAT_SEC              # noqa: F401
from .platform    import CStepResult

#  THE DAEMON'S MODULE, as '-m' names it.
DAEMON_MODULE = "hwut.services.lib.run.daemon"


class Host(DaemonTalk, Container):
    """
    A container used as a remote host. 'daemon' is the running daemon
    process of the launched instance; None before 'launch'.
    """

    def __init__(self, name, spec, program_tuple=(), root=None):
        super().__init__(name, spec, program_tuple, root)

    def daemon_argv(self, tool, instance=1):
        """
        RETURN: list of str, the call that starts the daemon inside the
                launched container of 'instance': '<engine> exec -i -w
                <root> -e PYTHONPATH=<hwut's parent> <container> python3
                -m <daemon> --self <name>'.
        """
        root   = os.path.abspath(self.root or os.getcwd())
        parent = os.path.dirname(os.path.dirname(os.path.dirname(
                     os.path.dirname(os.path.abspath(__file__)))))
        return [tool, "exec", "-i", "-w", root,
                "-e", "PYTHONPATH=%s" % parent,
                self.container_name(instance),
                "python3", "-m", DAEMON_MODULE, "--self", self.name]

    def env_overlay(self, instance=1):
        """RETURN: None -- a host lends no tools here: its work is there."""
        return None

    def probe_f(self):
        """RETURN: bool, False: a host's tools are probed by its daemon,
        there (plan P-29)."""
        return False

    def _launch(self, instance):
        """
        RETURN: CStepResult, passed where the container runs, its daemon
                answered 'platform.ready' and its identity is this
                hwut's; failed NOT_LAUNCHABLE, else -- nothing left.
        """
        done = super()._launch(instance)
        if not done.good_f: return done
        tool  = self._tool or engine(self.spec.get("engine"))
        fault = self._started(self.daemon_argv(tool, instance))
        if fault is not None:
            super()._shutdown(instance)
            return _unlaunched(fault)
        return CStepResult.passed()

    def _shutdown(self, instance):
        """RETURN: CStepResult, as a container's: the daemon told to end
        first ('platform.shutdown'), then the container stopped."""
        self._said_goodbye()
        return super()._shutdown(instance)
