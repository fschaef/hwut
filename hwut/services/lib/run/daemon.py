# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
"""
PURPOSE: THE REMOTE HOST'S DAEMON (spec/50 section 9; U-59, U-62, U-64) --
         a REAL hwut without the display, on the far side of the WIRE.

    python3 -m hwut.services.lib.run.daemon --self <platform name>

THE WIRE (D-10, as built): one JSON object per line; ORDERS on stdin,
EVENTS on stdout. Platform kinds never reach the near side's stream.

    order              answer
    platform.launch    platform.ready   {version, compare, jobs}
    host.script {line, host.script-done {code, output}   one '$( )' of the
      root, value_db,                    host's bring-up, no shell between
      timeout}
    check_revision     check_revision-done {found, why}  what 'root' holds:
      {root, revision,                   the calls travel, the 'setup.conf'
      get_revision,                      there is not asked (spec/63 D-32)
      has_local_changes}
    plan.run {argv,    run.event {event}   one per event of the far run
      directory,
      toolbox_host, local_absent}
                       platform.record {directory, test, choice, good,
                                        outcome}  one per test run, as it
                                        ends: the near side books it
                       plan.done {exit}
    platform.shutdown  platform.bye, and the daemon ends
                       platform.alive   every HEARTBEAT_SEC (D-11)

THE PART IT IS HANDED: the near run's own command line ('argv'), which
toolbox is on which host ('toolbox_host'), and what the near host lacks
('local_absent'). With these it chooses the host of every case as the near
side did, runs those of '--self', and leaves every other outside its wish
('bubble.PROBE_HERE'). It plans, schedules on the host's jobs, builds,
runs, canonicalises and compares itself (U-59), and WRITES NO BOOK: each
record goes home (orchestrate.RECORD_SINK; U-37).

'outcome' is the record's Outcome, pickled and base64-encoded: the near
side books it with the very code that would have booked it here. Both
sides are one hwut -- 'compare' names the hash of engine/compare and the
version, and the near side refuses a daemon whose identity is not its own
(U-61) -- so the pickle reads back.
"""
import base64
import json
import os
import pickle
import sys
import threading

from ....engine.platforms.identity import identity

#  THE HEARTBEAT (D-11): every 5 s; the near side counts three missed as
#  NOT FUNCTIONAL. A test may shorten it through the environment.
HEARTBEAT_SEC = float(os.environ.get("HWUT_DAEMON_HEARTBEAT_SEC", "5"))

_WRITE_LOCK = threading.Lock()


def send(message, out=None):
    """RETURN: None. One message on the wire, whole, flushed."""
    out = out or sys.stdout
    with _WRITE_LOCK:
        out.write(json.dumps(message, default=str) + "\n")
        out.flush()


def record_message(directory, record):
    """
    RETURN: dict, the wire's 'platform.record' for 'record' of the test
            directory 'directory' -- its Outcome pickled, base64.
    """
    outcome = getattr(record, "outcome", None)
    return {"kind":      "platform.record",
            "directory": directory,
            "test":      record.test,
            "choice":    record.choice,
            "good":      bool(record.good_f),
            "outcome":   None if outcome is None else
                         base64.b64encode(pickle.dumps(outcome)).decode()}


#  WHAT A RECORD FROM A HOST MAY BUILD HERE, besides hwut's engine's own
#  dataclasses and enums: data comes back UNTRUSTED (U-32) -- a pickle
#  that names anything else is refused, never run.
_STDLIB_SET = {("builtins", n) for n in ("set", "frozenset", "tuple",
                                         "list", "dict", "bytes",
                                         "bytearray", "complex", "range",
                                         "slice")} \
              | {("pathlib", n) for n in ("Path", "PosixPath", "WindowsPath",
                                          "PurePath", "PurePosixPath",
                                          "PureWindowsPath")} \
              | {("collections", "OrderedDict"), ("datetime", "datetime"),
                 ("datetime", "timedelta"), ("datetime", "date"),
                 ("datetime", "timezone"), ("copyreg", "_reconstructor"),
                 ("enum", "Enum")}


class _RecordUnpickler(pickle.Unpickler):
    """An unpickler that builds only what a record holds."""

    def find_class(self, module, name):
        """
        RETURN: type, the class 'module'.'name' where it is in
                '_STDLIB_SET', or a dataclass or an Enum of 'hwut.engine';
                raises pickle.UnpicklingError, else.
        """
        import dataclasses
        import enum
        if (module, name) in _STDLIB_SET:
            return super().find_class(module, name)
        if module.startswith("hwut.engine.") and "." not in name:
            found = super().find_class(module, name)
            if isinstance(found, type) and (dataclasses.is_dataclass(found)
                                            or issubclass(found, enum.Enum)):
                return found
        raise pickle.UnpicklingError("a record may not build '%s.%s'"
                                     % (module, name))


def outcome_of(message):
    """
    RETURN: Outcome, read back from a 'platform.record' message; None where
            it carries none. Raises pickle.UnpicklingError where the record
            names anything an Outcome does not hold ('_RecordUnpickler').
    """
    import io
    text = message.get("outcome")
    if text is None: return None
    return _RecordUnpickler(io.BytesIO(base64.b64decode(text))).load()


def _heartbeat(stop):
    """RETURN: None. 'platform.alive' every HEARTBEAT_SEC until 'stop'."""
    while not stop.wait(HEARTBEAT_SEC):
        send({"kind": "platform.alive"})


#  WHERE THE DAEMON WAS STARTED: the home of the login. A 'root' that is no
#  absolute path is below it.
_START_DIRECTORY = os.getcwd()


def _place(path):
    """RETURN: str, 'path' on this host, absolute."""
    return os.path.join(_START_DIRECTORY, path)


class _HostValues:
    """What the variables in a script of a host stand for ('value_db'); a
    '~/' at the start of a value is this host's home. The part of 'CValues'
    that 'command.filled_word_list' asks for."""
    stem = None

    def __init__(self, value_db):
        self._value_db = {name: os.path.expanduser(value)
                          if value.startswith("~/") else value
                          for name, value in value_db.items()}

    def of(self, name):
        """RETURN: str, what '%{<name>}' stands for; None: not known."""
        return self._value_db.get(name)

    def word_tuple(self, name):
        """RETURN: None: no variable here is more than one word."""
        return None


def _script_run(order):
    """RETURN: dict, the answer to 'host.script': the exit status of its line,
    run in 'root', and what it said; 255 and why, where it did not start or
    took too long."""
    import subprocess
    from ....auxiliary import command
    root = _place(order["root"])
    try:
        done = command.run(order["line"], root, timeout=order["timeout"],
                           values=_HostValues(dict(order["value_db"],
                                                   root=root)))
        code, output = done.returncode, done.stdout + done.stderr
    except subprocess.TimeoutExpired:
        code, output = 255, "took longer than %i s" % order["timeout"]
    except (command.CommandRefused, OSError) as error:
        code, output = 255, str(error)
    return {"kind": "host.script-done", "code": code, "output": output}


def _revision_there(order):
    """RETURN: dict, the answer to 'check_revision': 'found' the revision that
    'root' holds, '+changes' behind it where files differ; None and 'why',
    where a call does not answer."""
    from ....auxiliary import revision

    def said(key):
        """RETURN: str, what the call 'key' of the order writes."""
        answer = _script_run(dict(order, line=order[key], value_db={},
                                  timeout=revision.COMMAND_TIMEOUT_SEC))
        if answer["code"] != 0:
            line_list = answer["output"].strip().splitlines()
            raise ValueError("'%s' exited %s: %s"
                             % (order[key], answer["code"],
                                line_list[-1] if line_list else "no output"))
        return answer["output"]
    try:
        found = said("get_revision").strip()
        if order.get("has_local_changes") and any(
                line.strip() and not revision.own_record_f(line)
                for line in said("has_local_changes").splitlines()):
            found += revision.CHANGES_SUFFIX
    except ValueError as error:
        return {"kind": "check_revision-done", "found": None,
                "why": str(error)}
    return {"kind": "check_revision-done", "found": found, "why": None}


def _hosts_handed(order):
    """RETURN: CHosts, what 'plan.run' says of the hosts: which toolbox is on
    which."""
    from ....engine.orchestrator.exploration.hosts_conf import (CHost, CHosts,
                                                                LOCAL)
    host_db = order.get("toolbox_host") or {}
    return CHosts("(handed)",
                  tuple(CHost(name) for name in dict.fromkeys(host_db.values())
                        if name != LOCAL),
                  tuple((box, (host,)) for box, host in host_db.items()))


def _plan_run(order, self_name):
    """RETURN: int, the far run's exit status -- its events and records
    sent as they come; 'order' the 'plan.run', run in its 'directory'."""
    argv, directory = order.get("argv", []), order.get("directory")
    if directory: os.chdir(_place(directory))
    from ....engine.orchestrator.plan import bubble
    from ....engine.orchestrator.run  import orchestrate
    from ...                          import run as run_face
    bubble.PROBE_HERE       = self_name         # ITS TOOLS PROBED HERE (D-12)
    bubble.LOCAL_ABSENT     = frozenset(order.get("local_absent") or ())
    run_face.HOSTS_HANDED   = _hosts_handed(order)
    orchestrate.RECORD_SINK = lambda directory, record: \
                              send(record_message(directory, record))
    try:
        code = run_face.main(
                   list(argv) + ["--plain"],
                   write       = lambda line: None,
                   write_error = lambda line: None,
                   event_sink  = lambda event: send({"kind":  "run.event",
                                                     "event": event}))
    finally:
        orchestrate.RECORD_SINK = None
        run_face.HOSTS_HANDED   = None
        bubble.LOCAL_ABSENT     = frozenset()
        bubble.PROBE_HERE       = bubble.LOCAL_PLATFORM
    return int(code)


def main(argv=None):
    """
    RETURN: int, 0 where it ended on 'platform.shutdown' or its input
            closed; 2 where '--self' is missing.
    """
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["--sha256"]:
        #  SETUP ASKS A HOST'S COPY FOR ITS HASH (U-32): send only where
        #  it differs. A daemon that is no packed program has none.
        if not getattr(sys, "frozen", False):
            print("not-packed"); return 0
        import hashlib
        with open(sys.executable, "rb") as fh:
            print(hashlib.sha256(fh.read()).hexdigest())
        return 0
    if "--self" not in argv or argv.index("--self") + 1 >= len(argv):
        sys.stderr.write("hwut daemon: '--self <platform>' is required\n")
        return 2
    self_name = argv[argv.index("--self") + 1]
    stop = threading.Event()
    threading.Thread(target=_heartbeat, args=(stop,), daemon=True).start()
    try:
        for line in sys.stdin:
            line = line.strip()
            if not line: continue
            order = json.loads(line)
            kind  = order.get("kind")
            if kind == "platform.launch":
                send(dict({"kind": "platform.ready",
                           "jobs": os.cpu_count() or 1}, **identity()))
            elif kind == "plan.run":
                code = _plan_run(order, self_name)
                send({"kind": "plan.done", "exit": code})
            elif kind == "host.script":
                send(_script_run(order))
            elif kind == "check_revision":
                send(_revision_there(order))
            elif kind == "platform.shutdown":
                send({"kind": "platform.bye"})
                return 0
            else:
                #  AN UNKNOWN KIND IS REFUSED (F-21 (a)), said, not fatal.
                send({"kind": "platform.refused",
                      "text": "unknown order '%s'" % kind})
    finally:
        stop.set()
    return 0


if __name__ == "__main__":
    sys.exit(main())
