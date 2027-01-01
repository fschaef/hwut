# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
"""
PURPOSE: THE REMOTE HOST'S DAEMON (spec/50 section 9; U-59, U-62, U-64) --
         a REAL hwut without the display, on the far side of the WIRE.

    python3 -m hwut.services.lib.run.daemon --self <platform name>

THE WIRE (D-10, as built): one JSON object per line; ORDERS on stdin,
EVENTS on stdout. Platform kinds never reach the near side's stream.

    order              answer
    platform.launch    platform.ready   {version, compare, record, jobs}
    host.script {line, host.script-done {code, output}   one '$( )' of the
      root, value_db,                    host's bring-up, no shell between
      timeout}
    check_revision     check_revision-done {found, why}  what 'root' holds:
      {root, revision,                   the calls travel, the 'setup.conf'
      get_revision,                      there is not asked (spec/63 D-32)
      has_local_changes}
    plan.run {plan,    run.event {event}   one per event of the far run
      run, directory,
      provides, caps,
      toolless}
                       case.output {directory, test, choice, subject,
                         text}          what a red case printed, a line per
                                        file; before the record of the case
                       platform.record {directory, test, choice, ...}
                                        one per test run, as it ends: the
                                        near side books it
                       plan.done {exit, refused}
                                        'refused': why this host did not
                                        take the plan -- nothing ran; the
                                        near side skips its cases
    platform.shutdown  platform.bye, and the daemon ends
                       platform.alive   every HEARTBEAT_SEC (D-11)

THE PART IT IS HANDED IS A PLAN (intend/82 H-2; Frank-Rene, 2026-12-27:
"there everything operates as if the plan has been handed over by an
orchestrator"): the nodes of this host as data ('plan'), what governs the
run ('run'), and the tools that the hosts file says this host has
('provides'), the limits it states for it ('caps'), and whether a case that
needs no tool is its own ('toolless'). The host selects nothing and orders
nothing: it builds its tree entries for the plan's cases, places them on its
own tools, schedules on its own jobs, builds, runs, canonicalises and
compares itself (U-59), and WRITES NO BOOK: each record goes home (the
'record_sink' that it hands to its run; U-37).

A RECORD IS DATA (spec/63 section 15, R-1): what the book is owed, key by
key, as 'engine/orchestrator/run/host_record.py' writes and reads it. No
object travels, and the near side runs nothing of what it reads. Both sides
are one hwut -- 'compare' names the hash of engine/compare and the version,
'record' the form of a record, and the near side refuses a daemon whose
identity is not its own (U-61, D-59).
"""
import json
import os
import sys
import threading

from ....engine.orchestrator.run.host_record import (output_tuple_of,
                                                         record_of)
from ....engine.platforms.identity           import RECORD_FORM, identity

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


def plan_run(order, self_name, send=send):
    """
    RETURN: (int, None), the exit status of this host's run of THE PLAN
            THAT IT IS HANDED (intend/82 H-2) -- its events and records
            handed to 'send' as they come, a message each; 'order' the
            'plan.run': the plan as data, what governs the run, where the
            toolboxes are, and the 'directory' it runs in;
            (int, str), where the host does not take the plan: the exit of
            the refusal and why. Nothing ran, nothing was sent.

    THE HOST SELECTS NOTHING: no command line is read, no wish. The plan
    names its cases; the run builds its tree entries for exactly those,
    places them on the tools of this host, and operates in the plan's order
    ('orchestrate.handed_of').

    NOTHING IS BOOKED: the run that hears the messages books (U-37; spec/63
    section 15).

    WHAT IS NO PLAN, OR NONE OF THIS TREE, IS THE HOST'S REFUSAL: who
    handed the plan over says it, and counts the cases as not run ('plan.done'
    on a wire; the face's own refusal, where the plan came in a file).
    """
    directory = order.get("directory")
    if directory: os.chdir(_place(directory))
    from ....auxiliary.command        import variants_selected, VariantRefused
    from ....engine.orchestrator.plan import plan_data
    from ...                          import run as run_face
    from ...lib.face                  import FaceError

    def said(event):
        """RETURN: None. One event of this run, on its way home."""
        send({"kind": "run.event", "event": event})

    def homeward(directory, record):
        """RETURN: None. The record of one case, as data, on its way home,
        before it what the case printed, where it is red: this run books
        nothing."""
        for message in output_tuple_of(directory, record, directory):
            send(message)
        send(record_of(directory, record))

    try:
        plan    = plan_data.plan_of(order.get("plan"))
        request = run_face.handed_request_of(order, self_name)
        variants_selected(request.variant, ".")
        return int(run_face.exit_code_of(
                       run_face.do(request, sink=said, plan=plan,
                                   record_sink=homeward))), None
    except ValueError as error:
        text, code = "what was handed over is no plan: %s" % error, 2
    except VariantRefused as error:
        text, code = str(error), 2
    except FaceError as error:
        text, code = error.said, int(error.code)
    return code, text.removeprefix("REFUSED: ")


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
                send(dict({"kind": "platform.ready", "record": RECORD_FORM,
                           "jobs": os.cpu_count() or 1}, **identity()))
            elif kind == "plan.run":
                code, refused = plan_run(order, self_name)
                send({"kind": "plan.done", "exit": code, "refused": refused})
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
