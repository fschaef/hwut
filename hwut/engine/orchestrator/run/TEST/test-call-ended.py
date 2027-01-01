#! /usr/bin/env python3
#
# @hwut {
#     title:    "A program past its time limit does not go on inside a launched tool: 'end_call' and '%{call}'"
#     choices {
#         limit    { requirements: ["engine.orchestrator.run.call_ended_inside"] }
#         beside   { requirements: ["engine.orchestrator.run.call_ended_inside"] }
#         no-key   { requirements: ["engine.orchestrator.run.call_ended_inside"] }
#         fails    { requirements: ["engine.orchestrator.run.call_ended_inside"] }
#         stated   { requirements: ["engine.orchestrator.run.call_ended_inside"] }
#     }
#     caps { timeout_sec: 120 }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: What hwut ends where a case runs past its time limit inside a
         launched tool (the list of errors D-145; ruled 2027-01-01, way (a):
         "a program past its time limit must not go on in the container").

MEASURED with podman 4.9.3, 2026-12-31 and 2027-01-01: hwut ends the caller,
'podman exec'; the program in the container runs on, beside the next case,
until the run ends. podman passes no signal on (TERM, INT, HUP, KILL).

'rig' is a program, 'rig.py', that plays a container as podman behaves:

    launch     starts the container: a process of its own that starts what
               it is asked for.
    exec       asks the container to start the program and waits for its
               end. The program is the container's, no child of the caller:
               what ends the caller and all it started does not reach it.
               It carries the caller's 'HWUT_CALL'; the rig notes its
               process under that word, as a container's processes carry
               it in their environment.
    end        'end_call: "$( ... rig.py end %{call} )"': ends every process
               noted under the word.
    shutdown   ends what is left.

A case 'test-long.sh' runs 60 s under a limit of 1 s.

    limit    the case is ended at its limit: the rig is told 'end' with the
             word the program carries, and the program is gone BEFORE the
             shutdown. BEFORE: it ran on until the shutdown.
    beside   a second case, 2 s long, runs at the same time in the same rig
             and ends by itself: it is not ended, its GOOD is met.
    no-key   the rig states no 'end_call': the program runs on until the
             shutdown, and ONE NOTE says so.
    fails    an 'end_call' that does not exit 0: said in a NOTE.
    stated   'end_call' without 'launch' is refused; a tool that states
             both reads.

In each: what the run said, what the rig was told, and whether the program
of the long case still ran when the rig was shut down.
______________________________________________________________________________
"""
import os
import re
import subprocess
import sys
import tempfile

import config                                                     # noqa F401
from hwut.auxiliary.remove_tree import remove_tree                # noqa E402
from hwut.services._launch      import face_argv, face_env        # noqa E402
from hwut.support.test_writing.python import fixture_root         # noqa: E402

_RIG = '''import json, os, signal, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
word = sys.argv[1]
def path(name): return os.path.join(HERE, name)
def told(text):
    with open(path("rig.log"), "a") as fh: fh.write(text + "\\n")
def noted(call):
    return open(path("in-" + call)).read().split() \\
           if os.path.exists(path("in-" + call)) else []
def runs(pid):
    # True where the process 'pid' runs (one that has ended and waits to be
    # collected does not).
    state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)],
                           capture_output=True, text=True).stdout.strip()
    return bool(state) and not state.startswith("Z")
def ended(pid):
    # True where the program 'pid' still ran: it is ended, with its group.
    if not runs(pid): return False
    try: os.killpg(int(pid), signal.SIGKILL)
    except OSError: return False
    return True
def inside():
    # THE CONTAINER: it starts what a request asks for, as a program of its
    # own -- no child of whoever asked.
    running = {}
    while os.path.exists(path("up")):
        for name in sorted(os.listdir(HERE)):
            if not name.startswith("ask-") or name.endswith(".part"): continue
            with open(path(name)) as fh: ask = json.load(fh)
            os.remove(path(name))
            out = open(path("out-" + ask["id"]), "w")
            child = subprocess.Popen(ask["argv"], cwd=ask["cwd"], stdout=out,
                                     stderr=subprocess.STDOUT,
                                     start_new_session=True,
                                     env=dict(os.environ,
                                              HWUT_CALL=ask["call"]))
            with open(path("in-" + ask["call"]), "a") as fh:
                fh.write("%i\\n" % child.pid)
            running[ask["id"]] = child
        for key, child in list(running.items()):
            if child.poll() is None: continue
            open(path("done-" + key), "w").close()
            del running[key]
        time.sleep(0.02)
if word == "launch":
    told("launch"); open(path("up"), "w").close()
    if os.fork() == 0:
        os.setsid()
        if os.fork() == 0: inside()
        os._exit(0)
elif word == "alive":
    sys.exit(0 if os.path.exists(path("up")) else 1)
elif word == "exec":
    key = "%i" % os.getpid()
    with open(path("ask-%s.part" % key), "w") as fh:
        json.dump({"id": key, "argv": sys.argv[2:], "cwd": os.getcwd(),
                   "call": os.environ.get("HWUT_CALL", "no-word")}, fh)
    os.rename(path("ask-%s.part" % key), path("ask-" + key))
    while not os.path.exists(path("done-" + key)): time.sleep(0.02)
    sys.stdout.write(open(path("out-" + key)).read())
elif word == "end":
    told("end %s" % ("the-word-of-the-long-case"
                     if any([ended(pid) for pid in noted(sys.argv[2])])
                     else "a-word-nothing-carries"))
    sys.exit(3 if os.path.exists(path("end-fails")) else 0)
elif word == "shutdown":
    left = [pid for name in os.listdir(HERE) if name.startswith("in-")
            for pid in noted(name[3:]) if ended(pid)]
    told("shutdown: %i program(s) still ran" % len(left))
    os.remove(path("up"))
'''
_TOOLS = """toolbox {
rig    { doc:      "A container, played."
         given     { in: "%(python)s %%{root}/rig.py exec" }
         probe:    "sh"
         launch:   "$( %(python)s %%{root}/rig.py launch )"
         alive:    "$( %(python)s %%{root}/rig.py alive )"
%(end)s         shutdown: "$( %(python)s %%{root}/rig.py shutdown )"
         toolbox { sh { probe: "sh", call: $"{in} sh" } } }
}
"""
_END   = '         end_call: "$( %(python)s %%{root}/rig.py end %%{call} )"\n'
_LONG  = ('# @hwut { title: "long", execute: "%( rig.sh ./%.sh )", '
          'caps { timeout_sec: 1 } }\nsleep 60\necho "<hwut-end>"\n')
_SHORT = ('# @hwut { title: "short", execute: "%( rig.sh ./%.sh )" }\n'
          'sleep 2\necho done\necho "<hwut-end>"\n')


def tree(end_f=True, short_f=False):
    """RETURN: str, the root of a new tree: the rig -- with its 'end_call'
    where 'end_f' -- and the case that runs past its limit; beside it, where
    'short_f', one that ends by itself."""
    root = tempfile.mkdtemp(prefix="hwut_call_")
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    fixture_root.write(os.path.join(root, "HWUT_ROOT", "setup.conf"),
                       "hwut {\n    language-setup { sh { extensions: [\".sh\"]\n"
                       "        interpreter: \"$( sh )\" } }\n}\n")
    python = sys.executable.replace("\\", "/")
    file_db = {"HWUT_ROOT/toolbox.conf": _TOOLS % {
                   "python": python,
                   "end": _END % {"python": python} if end_f else ""},
               "rig.py": _RIG,
               "a/TEST/test-long.sh": _LONG,
               "a/TEST/GOOD/test-long.sh.txt": "<hwut-end>\n"}
    if short_f:
        file_db.update({"a/TEST/test-short.sh": _SHORT,
                        "a/TEST/GOOD/test-short.sh.txt": "done\n<hwut-end>\n"})
    for name, text in file_db.items():
        path = os.path.join(root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh: fh.write(text)
    return root


def ran(root, job_n=1):
    """RETURN: None. 'hwut.run' in 'root': the lines that say what happened,
    and what the rig was told, in order."""
    done = subprocess.run(face_argv("hwut.run") + ["--plain",
                                                   "--jobs=%i" % job_n],
                          cwd=root, env=face_env(), capture_output=True,
                          text=True, stdin=subprocess.DEVNULL, timeout=110)
    print("$ hwut.run   [exit %i]" % done.returncode)
    text = (done.stdout + done.stderr).replace(
               sys.executable.replace("\\", "/"), "<python>")
    #  THE CASES BY NAME, not in the order two jobs end them.
    for name, verdict in sorted(set(re.findall(
            r"(test-(?:long|short)\.sh) \.{4,} (.*?\[(?:OK|FAIL)\])", text))):
        print("    %-14s %s" % (name, verdict))
    for line in text.splitlines():
        if re.match(r"(RESULTS:|NOTE: tool|REFUSED|FAULT|Traceback)", line):
            print("    %s" % re.sub(r", \d+\.\d+ \[sec\].*$", "",
                                    line).rstrip())
    log = os.path.join(root, "rig.log")
    print("the rig was told:")
    for line in (open(log).read().splitlines() if os.path.exists(log)
                 else ["nothing"]):
        print("    %s" % line)


def scene(end_f=True, short_f=False, job_n=1, before=None):
    """RETURN: None. One run in a new tree, shown; 'before(root)' is called
    before the run where given."""
    root = tree(end_f, short_f)
    try:
        if before is not None: before(root)
        ran(root, job_n)
    finally:
        remove_tree(root)


def stated():
    """RETURN: None. What hwut says of a toolbox that states 'end_call'."""
    for title, text in (
            ("without 'launch'",
             'toolbox { x { doc: "x", probe: "sh", '
             'end_call: "$( true %{call} )" } }'),
            ("with 'launch' and 'alive'",
             'toolbox { x { doc: "x", probe: "sh", launch: "$( true )", '
             'alive: "$( true )", end_call: "$( true %{call} )", '
             'toolbox { sh { probe: "sh", call: "sh" } } } }')):
        root = tree()
        try:
            with open(os.path.join(root, "HWUT_ROOT", "toolbox.conf"),
                      "w") as fh: fh.write(text + "\n")
            done = subprocess.run(face_argv("hwut.plan"), cwd=root,
                                  env=face_env(), capture_output=True,
                                  text=True, stdin=subprocess.DEVNULL)
            said = [line for line in (done.stdout + done.stderr).splitlines()
                    if line.startswith(("REFUSED", "FAULT"))]
            print("%s: exit %i%s" % (title, done.returncode,
                                     "".join("\n    " + l for l in said)))
        finally:
            remove_tree(root)


CHOICE_DB = {
    "limit":  scene,
    "beside": lambda: scene(short_f=True, job_n=2),
    "no-key": lambda: scene(end_f=False),
    "fails":  lambda: scene(before=lambda root: open(
                  os.path.join(root, "end-fails"), "w").close()),
    "stated": stated,
}

if __name__ == "__main__":
    CHOICE_DB[sys.argv[1]]()
    print("<hwut-end>")
