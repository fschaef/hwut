#! /usr/bin/env python3
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
# @hwut {
#     title: "hwut.run --abort-on-first-fail: the first [FAIL] ends the run"
#     choices {
#         waiting { requirements: ["engine.orchestrator.run.abort_on_first_fail"] }
#         running { requirements: ["engine.orchestrator.run.abort_on_first_fail"] }
#         without { requirements: ["engine.orchestrator.run.abort_on_first_fail"] }
#     }
# }
#
# PURPOSE: ruled 2026-12-16 (run RATIONALE O-70): "alles was mit FAIL
# endet soll den Lauf stoppen. laufende prozesse versuchen zu stoppen. den
# user informieren about attempt to terminate all processes. der sinn ist
# klar: ich mache aenderungen und sobald etwas schiefgeht brauch ich nicht
# weiter testen, wenn ich alles perfekt anstrebe."
#
# Three directories: a/TEST test-a.sh green; b/TEST test-b.sh RED (its
# output differs); c/TEST test-c.sh green.
#
# MEASURED BEFORE (287fc0c): 'hwut.run' had no such switch -- it was
# refused as an unknown argument; every run went to its last case.
#
# CHOICES: waiting, running, without;
#
# waiting   '--jobs=1 --deterministic --abort-on-first-fail': a green, b
#           '[FAIL]', the NOTE where it happens ("nothing else was
#           running"); c is never started -- no line, no row in the book;
#           '1 ok, 1 fail, 1 untested', the NOTE after RESULTS, exit 1.
# running   '--jobs=3 --abort-on-first-fail', test-c.sh sleeping 60 s
#           beside b, which fails after 1 s: the NOTE "trying to stop 1
#           running task(s) and their processes", test-c.sh closed
#           'END ... [UNTESTED]', not booked; the run ends well before the
#           sleep would; the process of test-c.sh is gone; exit 1.
# without   the 'waiting' tree with no switch: all three run, exit 1.
import os
import re
import subprocess
import sys
import tempfile
import time
import config                                                     # noqa F401
from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.support.test_writing.python import fixture_root   # noqa: E402


def tree(c_body):
    """RETURN: str, the root of a new tree: a/TEST, b/TEST, c/TEST with
    one test each -- test-a.sh green, test-b.sh red after one second,
    test-c.sh running 'c_body' and green."""
    root = tempfile.mkdtemp(prefix="hwut_abort_")
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    with fixture_root.opened(os.path.join(root, "HWUT_ROOT",
                                          "setup.conf")) as fh:
        fh.write("hwut {\n}\n")
    for name, body in (("a", "echo x"), ("b", "sleep 1\necho WRONG"),
                       ("c", c_body)):
        directory = os.path.join(root, name, "TEST")
        os.makedirs(os.path.join(directory, "GOOD"))
        path = os.path.join(directory, "test-%s.sh" % name)
        with open(path, "w") as fh:
            fh.write('#! /bin/sh\n# @hwut { title: "%s" }\n%s\n'
                     'echo "<hwut-end>"\n' % (name, body))
        os.chmod(path, 0o755)
        with open(os.path.join(directory, "GOOD",
                               "test-%s.sh.txt" % name), "w") as fh:
            fh.write("x\n<hwut-end>\n")
    return root


def run(root, argument_list):
    """RETURN: float, the seconds 'hwut.run <argument_list>' took at the
    root; its exit, the END lines, RESULTS and the NOTEs were printed --
    the END lines of green cases SORTED first (they arrive in any order
    where cases run side by side), then the rest as it came."""
    start = time.monotonic()
    done = subprocess.run([sys.executable, "-m", "hwut.services.run",
                           "--plain"] + argument_list, cwd=root,
                          env=dict(os.environ, PYTHONPATH=os.path.dirname(
                              config.HWUT_DIRECTORY)),
                          capture_output=True, text=True)
    taken = time.monotonic() - start
    print("$ hwut.run %s   [exit %i]" % (" ".join(argument_list),
                                         done.returncode))
    green_list, rest_list = [], []
    for line in (done.stdout + done.stderr).splitlines():
        if not (re.match(r"(END |      [a-z]|RESULTS:)", line)
                or line.startswith("NOTE: '--abort")
                or line.startswith("NOTE: the run ended")):
            continue
        line = re.sub(r", [0-9.]+ \[sec\].*$", "", line)
        line = re.sub(r"\s+\|\|\d+$", "", line).rstrip()
        line = re.sub(r"^      (?=[a-z])", "END   ", line)
        (green_list if line.endswith("[OK]") else rest_list).append(line)
    for line in sorted(green_list) + rest_list: print("    %s" % line)
    return taken


def book(root):
    """RETURN: None. Per directory: the booked verdict of its test, as the
    bookkeeper answers it."""
    from hwut.engine.bookkeeper.api import Bookkeeper
    for name in ("a", "b", "c"):
        directory = os.path.join(root, name, "TEST")
        entry = Bookkeeper(directory).result("test-%s.sh" % name, None) \
                if os.path.isfile(os.path.join(directory, "BOOK",
                                               "book.csv")) else None
        if entry is None or entry.get("verdict") is None:
            print("    book: test-%s.sh -- no verdict" % name)
        else:
            print("    book: test-%s.sh %s %s"
                  % (name, entry["verdict"].value, entry.get("report")))


def test_waiting():
    """RETURN: None. One job: what waited is never started."""
    root = tree("echo x")
    try:
        run(root, ["--jobs=1", "--deterministic", "--abort-on-first-fail"])
        book(root)
    finally:
        remove_tree(root, ignore_errors=True)


def test_running():
    """RETURN: None. Three jobs: what runs beside the failure is stopped."""
    #  THE PROCESS NAMES ITSELF, then becomes the sleep: one pid to ask.
    root = tree('echo $$ > pid.txt\nexec sleep 60')
    try:
        taken = run(root, ["--jobs=3", "--abort-on-first-fail"])
        book(root)
        print("    ended before test-c.sh's 60 s: %s" % (taken < 30))
        time.sleep(0.5)
        with open(os.path.join(root, "c", "TEST", "pid.txt")) as fh:
            pid = int(fh.read())
        print("    test-c.sh had started; its process is left: %s"
              % os.path.isdir("/proc/%i" % pid))
    finally:
        remove_tree(root, ignore_errors=True)


def test_without():
    """RETURN: None. No switch: the run goes to its last case."""
    root = tree("echo x")
    try:
        run(root, ["--jobs=1", "--deterministic"])
        book(root)
    finally:
        remove_tree(root, ignore_errors=True)


{"waiting": test_waiting, "running": test_running,
 "without": test_without}[sys.argv[1]]()
print("<hwut-end>")
