# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
"""
PURPOSE: THE REMOTE HOST'S DAEMON (spec/50 section 9; U-59, U-62, U-64) --
         a REAL hwut without the display, on the far side of the WIRE.

    python3 -m hwut.services.lib.run.daemon --self <platform name>

THE WIRE (D-10, as built): one JSON object per line; ORDERS on stdin,
EVENTS on stdout. Platform kinds never reach the near side's stream.

    order              answer
    platform.launch    platform.ready   {version, compare, jobs}
    plan.run {argv,    run.event {event}   one per event of the far run
      directory}
                       platform.record {directory, test, choice, good,
                                        outcome}  one per test run, as it
                                        ends: the near side books it
                       plan.done {exit}
    platform.shutdown  platform.bye, and the daemon ends
                       platform.alive   every HEARTBEAT_SEC (D-11)

THE PART IT IS HANDED: the near run's own command line ('argv') and
'--self'. The far side runs exactly the cases bound to the platform
'--self' -- its tests, as on 'local' here -- and leaves every other case
outside its wish, as the near side leaves these outside its own
(orchestrate.HOST_SELF). It plans, schedules on the host's jobs, builds,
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


def _plan_run(argv, self_name, directory=None):
    """RETURN: int, the far run's exit status -- its events and records
    sent as they come; run in 'directory', the near run's own (the tree
    stands at the same path on both sides)."""
    if directory: os.chdir(directory)
    from ....engine.orchestrator.plan import bubble
    from ....engine.orchestrator.run  import orchestrate
    from ...                          import run as run_face
    orchestrate.HOST_SELF   = self_name
    bubble.PROBE_HERE       = self_name         # ITS TOOLS PROBED HERE (D-12)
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
        orchestrate.HOST_SELF   = None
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
                code = _plan_run(order.get("argv", []), self_name,
                                 order.get("directory"))
                send({"kind": "plan.done", "exit": code})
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
