#! /usr/bin/env python3
#
# @hwut {
#     title      = "A run that raises still ends: its error said, its stream closed"
#     choices {
#         raises { features = ["engine.orchestrator.run.run_raises_ends"] }
#     }
#     tolerance { eq_pattern = ["SUCCESS.*"] }
# }
#
# PURPOSE: plan/50 P-6 (met in PF-3, run O-39); run RATIONALE O-52. The
# run task of 'hwut.run' runs beside the face, which reads its event queue
# until a None closes it. A run task that RAISED died with the queue open:
# the face waited for ever. Now the error is said as a fault, the traceback
# goes to stderr, and a 'tree-done' not good and the None follow.
#
# THE DEFECT IS INJECTED: the scheduler's '_run' replaced, in a process of
# its own, by one that raises; the run is given 60 seconds.
#
# MEASURED BEFORE (bundle 38): the injected run hung until a 30 s guard
# killed it (exit 124), 'Task exception was never retrieved' on stderr.
#
# CHOICES: raises;
#
# raises   the face ends by itself; ERROR "hwut's run broke off:
#          RuntimeError: injected ... -- a defect of hwut"; exit 1; the
#          traceback on stderr.
import os
import re
import shutil
import subprocess
import sys
import tempfile
import config                                                     # noqa F401

PARENT = os.path.dirname(config.HWUT_DIRECTORY)

INJECT = """import sys
from hwut.engine.orchestrator.run import orchestrate
async def broken(self, tree_plan, queue):
    raise RuntimeError("injected: the run task raised")
orchestrate.CTreeScheduler._run = broken
from hwut.services import run
sys.exit(run.main(["--plain"]))
"""


def tree():
    """RETURN: str, the root of a new tree: one passing test."""
    root = tempfile.mkdtemp(prefix="hwut_raises_")
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    with open(os.path.join(root, "HWUT_ROOT", "setup.conf"), "w") as fh:
        fh.write("hwut {\n}\n")
    os.makedirs(os.path.join(root, "t", "TEST", "GOOD"))
    path = os.path.join(root, "t", "TEST", "test-t.sh")
    with open(path, "w") as fh:
        fh.write('#! /bin/sh\n# @hwut { title = "t" }\necho x\n'
                 'echo "<hwut-end>"\n')
    os.chmod(path, 0o755)
    with open(os.path.join(root, "t", "TEST", "GOOD", "test-t.sh.txt"),
              "w") as fh:
        fh.write("x\n<hwut-end>\n")
    with open(os.path.join(root, "inject.py"), "w") as fh:
        fh.write(INJECT)
    return root


if "--hwut-info" in sys.argv:
    print("A run that raises still ends: its error said, its stream closed;")
    print("CHOICES: raises;")
    sys.exit(0)

root = tree()
try:
    try:
        done = subprocess.run([sys.executable, "inject.py"], cwd=root,
                              env=dict(os.environ, PYTHONPATH=PARENT),
                              capture_output=True, text=True, timeout=60)
        ended, code = True, done.returncode
        stdout, stderr = done.stdout, done.stderr
    except subprocess.TimeoutExpired as expired:
        ended, code = False, None
        stdout = (expired.stdout or b"").decode(errors="replace")
        stderr = (expired.stderr or b"").decode(errors="replace")
finally:
    shutil.rmtree(root, ignore_errors=True)
print("the face ended by itself: %s   [exit %s]" % (ended, code))
for line in stdout.splitlines():
    if re.match(r"(ERROR|RESULTS:)", line):
        print("    %s" % re.sub(r"\d+\.\d+ \[sec\].*$", "<t>", line))
print("stderr begins with a traceback: %s"
      % stderr.lstrip().startswith("Traceback"))
print("SUCCESS: a run that raises ends, and says so.")
print("<hwut-end>")
