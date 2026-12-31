#! /usr/bin/env python3
#
# @hwut {
#     title:    "A run that is broken off leaves nothing of a tool: Ctrl-C while it starts, twice, and the teardown"
#     choices {
#         starting { requirements: ["engine.orchestrator.run.broken_off_leaves_nothing"] }
#         twice    { requirements: ["engine.orchestrator.run.broken_off_leaves_nothing"] }
#         teardown { requirements: ["engine.orchestrator.run.broken_off_leaves_nothing"] }
#         sigterm  { requirements: ["engine.orchestrator.run.broken_off_leaves_nothing"] }
#     }
#     caps { timeout_sec: 120 }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: What a run leaves of a launched tool when it is broken off (the
         list of errors D-142, D-143, D-144; measured 2026-12-31 with podman
         4.9.3 by the agent of intend/88, on 'bf010890').

'rig' is a script, 'rig.sh', that plays a container as podman behaves:

    launch     takes a second and does not hear Ctrl-C ('podman run -d' goes
               on: the container was up 6 s after hwut had ended). It marks
               'up-<run>' when the container stands.
    shutdown   takes half a second ('podman kill' needs its time) and removes
               the mark. A Ctrl-C that reaches it ends it before that.
    teardown   removes what 'setup' made, 'image-<run>' (the tag of the run
               that 'dev' removes by 'podman rmi').

Ctrl-C IS TYPED ON A TERMINAL: the signal goes to hwut and to everything it
started. Here hwut runs in a process group of its own, and the signal is
sent to the group.

    starting   Ctrl-C while 'launch' runs. BEFORE: hwut ended, the container
               came up after it and stayed (3 of 3) -- the run shut down
               only what was ACTIVE, and a container being started is not
               yet. NOW: the launch is waited for, then shut down.
    twice      a second Ctrl-C 0.02 s after the first, while a case runs in
               the container. BEFORE: the second ended the shutdown; the
               container stayed. NOW: not heard while the tools are ended.
    teardown   one Ctrl-C while a case runs in the container. BEFORE:
               'teardown' never ran, the image tag of the run stayed.
    sigterm    SIGTERM to hwut alone: the same way out.

In each: hwut's exit status (130 for Ctrl-C, 143 for SIGTERM), what the rig
was told, in order, and what is left.
______________________________________________________________________________
"""
import os
import re
import signal
import subprocess
import sys
import tempfile
import time

import config                                                     # noqa F401
from hwut.auxiliary.remove_tree import remove_tree                # noqa E402
from hwut.services._launch      import face_argv, face_env        # noqa E402
from hwut.support.test_writing.python import fixture_root         # noqa: E402

_RIG = """#! /bin/sh
# rig.sh <word> <run> ...: a container, played as podman behaves.
cd "$(dirname "$0")"
word=$1; run=$2
case $word in
    setup)    echo "setup" >> rig.log; : > "image-$run" ;;
    launch)   trap '' INT
              echo "launch" >> rig.log
              sleep 1
              : > "up-$run" ;;
    shutdown) echo "shutdown" >> rig.log
              sleep 0.5
              rm -f "up-$run" ;;
    teardown) echo "teardown" >> rig.log; rm -f "image-$run" ;;
    alive)    test -e "up-$run" ;;
    exec)     test -e "up-$run" || { echo "no rig $run" >&2; exit 125; }
              : > napping
              exec sleep 60 ;;
esac
"""
_TOOLS = """toolbox {
rig    { doc:      "A container, played."
         given     { in: "sh %{root}/rig.sh exec %{run}" }
         probe:    "sh"
         setup:    "$( sh %{root}/rig.sh setup %{run} )"
         launch:   "$( sh %{root}/rig.sh launch %{run} )"
         alive:    "$( sh %{root}/rig.sh alive %{run} )"
         shutdown: "$( sh %{root}/rig.sh shutdown %{run} )"
         teardown: "$( sh %{root}/rig.sh teardown %{run} )"
         toolbox { nap { probe: "sh", call: $"{in}" } } }
}
"""
WAIT_SEC = 60


def tree():
    """RETURN: str, the root of a new tree: the rig, and one test whose case
    naps in it for a minute."""
    root = tempfile.mkdtemp(prefix="hwut_interrupt_")
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    fixture_root.write(os.path.join(root, "HWUT_ROOT", "setup.conf"),
                       "hwut {\n    language-setup { sh { extensions: [\".sh\"]\n"
                       "        interpreter: \"$( sh )\" } }\n}\n")
    for name, text in (("HWUT_ROOT/toolbox.conf", _TOOLS), ("rig.sh", _RIG),
                       ("a/TEST/test-nap.sh",
                        '# @hwut { title: "naps", execute: "%( rig.nap )" }\n'),
                       ("a/TEST/GOOD/test-nap.sh.txt", "<hwut-end>\n")):
        path = os.path.join(root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh: fh.write(text)
    return root


def waited(condition):
    """RETURN: bool, True as soon as 'condition()' holds; False, where it
    does not within WAIT_SEC seconds."""
    end = time.monotonic() + WAIT_SEC
    while time.monotonic() < end:
        if condition(): return True
        time.sleep(0.01)
    return False


def told(root):
    """RETURN: list of str, what the rig was told so far, in order."""
    path = os.path.join(root, "rig.log")
    if not os.path.exists(path): return []
    with open(path) as fh: return fh.read().split()


def broken_off(when, signal_list, group_f=True):
    """
    RETURN: None. 'hwut.run' started in a new tree, in a process group of
            its own; once 'when(root)' holds, the signals of 'signal_list'
            -- (seconds to wait before it, signal) -- are sent, to the group
            ('group_f') or to hwut alone. Printed: its exit status, what the
            rig was told, what is left a second after hwut has ended.
    """
    root = tree()
    try:
        process = subprocess.Popen(
            face_argv("hwut.run") + ["--plain", "--jobs=1"],
            cwd=root, env=face_env(), start_new_session=True,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True)
        if not waited(lambda: when(root) or process.poll() is not None) \
           or process.poll() is not None:
            print("the moment for the signal never came:")
            print(process.communicate()[0])
        for delay, number in signal_list:
            time.sleep(delay)
            if group_f: os.killpg(process.pid, number)
            else:       os.kill(process.pid, number)
        try:
            text = process.communicate(timeout=WAIT_SEC)[0]
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            text = process.communicate()[0] + "\nhwut did not end"
        #  WHAT COMES UP AFTER hwut HAS ENDED is left as well: the launch
        #  takes a second.
        time.sleep(1.5)
        print("hwut's exit status: %i" % process.returncode)
        for line in text.splitlines():
            if re.match(r"(tool '|.*ended forcefully|hwut did not end"
                        r"|Traceback)", line):
                print("    %s" % line.rstrip())
        print("the rig was told:   %s" % " ".join(told(root)))
        left = sorted(re.sub(r"-.*", "", name) for name in os.listdir(root)
                      if name.startswith(("up-", "image-")))
        print("left after it:      %s" % (", ".join(
            {"up": "the container", "image": "the image tag of the run"}[n]
            for n in left) or "nothing"))
    finally:
        try:               os.killpg(process.pid, signal.SIGKILL)
        except OSError:    pass
        remove_tree(root)


def napping(root):
    """RETURN: bool, True once the case naps in the container."""
    return os.path.exists(os.path.join(root, "napping"))


CHOICE_DB = {
    "starting": lambda: broken_off(lambda root: "launch" in told(root),
                                   [(0.2, signal.SIGINT)]),
    "twice":    lambda: broken_off(napping, [(0, signal.SIGINT),
                                             (0.02, signal.SIGINT)]),
    "teardown": lambda: broken_off(napping, [(0, signal.SIGINT)]),
    "sigterm":  lambda: broken_off(napping, [(0, signal.SIGTERM)],
                                   group_f=False),
}

if __name__ == "__main__":
    CHOICE_DB[sys.argv[1]]()
    print("<hwut-end>")
