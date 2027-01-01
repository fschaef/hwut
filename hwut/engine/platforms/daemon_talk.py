"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE TALK WITH A REMOTE HOST'S DAEMON, whatever carries it (spec/50
         section 9; spec/63 section 14): ssh, today.
         JSON lines both ways; 'platform.launch' -> 'platform.ready' with
         the daemon's identity, compared with this hwut's (U-61), and the
         form of its records ('identity.RECORD_FORM');
         'host.script' -> 'host.script-done'; 'check_revision' ->
         'check_revision-done';
         'plan.run' -> 'run.event', 'platform.record', 'plan.done' -- which
         says where the host did not take its plan;
         'platform.alive' every HEARTBEAT_SEC, three missed NOT FUNCTIONAL
         (D-11); 'platform.shutdown' -> 'platform.bye'.
______________________________________________________________________________
"""
import json
import os
import queue
import subprocess
import sys
import threading

from .identity import RECORD_FORM, identity
from .platform import CStepResult, E_PlatformFailure

#  HOW LONG THE DAEMON MAY TAKE TO ANSWER 'platform.launch'.
_READY_SEC    = float(os.environ.get("HWUT_DAEMON_READY_SEC", "60"))
#  THE HEARTBEAT (D-11): three missed of every HEARTBEAT_SEC.
HEARTBEAT_SEC = float(os.environ.get("HWUT_DAEMON_HEARTBEAT_SEC", "5"))


def _differing_text(ready, mine):
    """RETURN: str, that the daemon which answered 'ready' is not of this
    hwut, whose identity is 'mine': WHAT DIFFERS, its version, its compare or
    both, each as it is there and here; and the remedy. What is the same is
    not named (the list of errors D-148)."""
    differing = [(word, ready.get(word), mine[word])
                 for word in ("version", "compare")
                 if ready.get(word) != mine[word]]
    return ("the daemon's %s %s not this hwut's (%s): one that is not the "
            "same is never talked to (U-61) => hwut.daemon.build"
            % (" and ".join(word for word, _, _ in differing),
               "is" if len(differing) == 1 else "are",
               "; ".join("%s %s, here %s" % (word, _shown(there), _shown(here))
                         for word, there, here in differing)))


def _shown(value):
    """RETURN: str, a version as it is; of a digest its first 12 letters."""
    text = str(value)
    return text if len(text) <= 24 else text[:12] + "..."


class DaemonTalk:
    """
    The near half of the wire. 'daemon' is the running daemon process,
    None before '_started'; 'ready' its 'platform.ready'.
    """
    daemon = None
    ready  = None
    _inbox = None

    def _started(self, argv):
        """
        RETURN: str, None where the daemon called by 'argv' answered
                'platform.ready' with this hwut's identity -- 'ready' holds
                the answer;
                str, else: why not (the daemon stopped again).
        """
        try:
            self.daemon = subprocess.Popen(
                argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, text=True, bufsize=1)
        except OSError as error:
            self.daemon = None
            return "the daemon did not start: %s" % error.strerror
        self._inbox = queue.Queue()
        threading.Thread(target=_reader, args=(self.daemon.stdout,
                                               self._inbox),
                         daemon=True).start()
        self._send({"kind": "platform.launch"})
        ready = self._next(_READY_SEC, wanted="platform.ready")
        if ready is None:
            self._stop_daemon()
            return "the daemon did not answer 'platform.ready'"
        mine = identity()
        if (ready.get("version"), ready.get("compare")) \
           != (mine["version"], mine["compare"]):
            self._stop_daemon()
            return _differing_text(ready, mine)
        if ready.get("record") != RECORD_FORM:
            self._stop_daemon()
            return ("the daemon is of another build: its records are of form "
                    "%s, here form %i => hwut.daemon.build"
                    % (ready.get("record", 1), RECORD_FORM))
        self.ready = ready
        return None

    def far_directory(self, directory):
        """RETURN: str, where the near 'directory' stands on the far side:
        the same path -- a host that keeps the tree elsewhere says so."""
        return os.path.abspath(directory)

    def asked_there(self, order, wanted):
        """RETURN: dict, the answer of the kind 'wanted' to 'order'; None,
        where the wire closed or three heartbeats went missing. How long the
        work may take is the order's own 'timeout', kept there."""
        try:
            self._send(order)
        except (OSError, ValueError, AttributeError):
            return None
        return self._next(3 * HEARTBEAT_SEC, wanted=wanted)

    def run_part(self, order, directory, on_message):
        """
        RETURN: CStepResult, passed where the far run said 'plan.done' --
                every message before it handed to 'on_message' (dict) in
                order, 'platform.alive' excepted; failed NOT_FUNCTIONAL
                where the wire closed or three heartbeats went missing, and
                where the host DID NOT TAKE ITS PLAN ('plan.done' says why:
                nothing ran there).
                'order' is what the daemon is told of its part: its plan
                and what else the far side must know.
        """
        self._send(dict(order, kind="plan.run",
                        directory=self.far_directory(directory)))
        while True:
            message = self._next(3 * HEARTBEAT_SEC)
            if message is None:
                return CStepResult.failed(
                    E_PlatformFailure.NOT_FUNCTIONAL,
                    "it fell silent: no heartbeat for %.0f s, or the wire "
                    "closed" % (3 * HEARTBEAT_SEC))
            if message.get("kind") == "plan.done":
                if message.get("refused") is None: return CStepResult.passed()
                return CStepResult.failed(
                    E_PlatformFailure.NOT_FUNCTIONAL,
                    "it did not take its plan: %s" % message["refused"])
            on_message(message)

    def _said_goodbye(self):
        """RETURN: None. 'platform.shutdown' on the wire, 'platform.bye'
        awaited a while, then the daemon process ended."""
        if self.daemon is None: return
        try:
            self._send({"kind": "platform.shutdown"})
            self._next(10.0, wanted="platform.bye")
        except (OSError, ValueError):
            pass
        self._stop_daemon()

    # -- the wire ------------------------------------------------------
    def _send(self, message):
        """RETURN: None. One order on the daemon's stdin."""
        self.daemon.stdin.write(json.dumps(message) + "\n")
        self.daemon.stdin.flush()

    def _next(self, timeout, wanted=None):
        """
        RETURN: dict, the next message other than 'platform.alive' --
                the next of the kind 'wanted' where one is named;
                None where 'timeout' seconds pass without any message
                (a heartbeat resets the wait) or the wire closed.
        """
        while True:
            try:
                message = self._inbox.get(timeout=timeout)
            except queue.Empty:
                return None
            if message is None: return None          # the wire closed
            kind = message.get("kind")
            if kind == "platform.alive": continue
            if wanted is not None and kind != wanted: continue
            return message

    def _stop_daemon(self):
        """RETURN: None. The daemon process ended, whatever it says."""
        if self.daemon is None: return
        try:
            self.daemon.stdin.close()
        except OSError:
            pass
        try:
            self.daemon.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.daemon.kill()
        self.daemon = None



def _reader(stream, inbox):
    """RETURN: None. Every line of the daemon's stdout as a dict into
    'inbox'; None once it closes. A line that is no JSON is dropped."""
    for line in stream:
        line = line.strip()
        if not line: continue
        try:
            inbox.put(json.loads(line))
        except ValueError:
            sys.stderr.write("hwut host: unreadable line from the daemon: "
                             "%r\n" % line[:80])
    inbox.put(None)
