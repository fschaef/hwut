#! /usr/bin/env python3
#
# @hwut {
#     title:   "Another hwut is at work on what is read: 'hwut.gate' refuses, 'hwut.report' says so"
#     choices {
#         gate    { requirements: ["services.gate.refused_while_a_run_works"] }
#         between { requirements: ["services.gate.refused_while_a_run_works"] }
#         report  { requirements: ["services.report.says_who_works"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'services/lib/at_work.py', by the two faces (spec/88 3.16).

THE PROJECT   two TEST directories, 'one' and 'two', all green on r1. THE OTHER
              hwut is a process that holds the lock of a directory as a run
              does.
              MEASURED before (2027-01-02): 'hwut.gate' said GO beside a run.

CHOICES: gate, between, report;

gate      Nobody works: GO. A run is at work in 'one': refused, exit 2, the
          directory and the process named; asked for 'two' alone: GO. In both.
          The run has ended: GO. It was killed and has left its lock: GO.
between   The run comes and goes WHILE the gate reads: it holds the lock when
          the gate has read; it has gone again, and the files are others. It
          worked elsewhere: GO.
report    A NOTE under the numbers, and the report; exit 0. None where another
          directory is shown, none within '--format=json'.
______________________________________________________________________________
"""
import os
import re
import subprocess
import sys
import tempfile

import config                                                     # noqa F401

from hwut.auxiliary             import revision
from hwut.auxiliary.remove_tree import remove_tree
from hwut.services              import gate, report
from hwut.services._launch      import face_argv, face_env

SETUP = r"""hwut {
    get_data { revision: "r1", local_changes_detect: "",
               local_changes_hint: "commit" }
    language-setup { python { extensions: [".py"]
                              interpreter: "$( python3 )" } }
}
"""
TEST = '# @hwut { title: "t" }\nprint("fine\\n<hwut-end>")\n'
#  HOLDS the directories of its command line until its stdin ends.
HOLDER = """import contextlib, sys
sys.path[:0] = %r
from hwut.engine.bookkeeper.bookkeeper import Bookkeeper
with contextlib.ExitStack() as stack:
    for path in sys.argv[1:]: stack.enter_context(Bookkeeper(path).held())
    print("held", flush=True)
    sys.stdin.read()
"""


def project():
    """RETURN: str, the root of the project; all its cases are green on r1."""
    root = tempfile.mkdtemp(prefix="hwut_at_work_")
    for name in ("one", "two"):
        os.makedirs(os.path.join(root, name, "TEST", "GOOD"))
        for path, text in (("test-a.py", TEST),
                           ("GOOD/test-a.py.txt", "fine\n<hwut-end>\n")):
            with open(os.path.join(root, name, "TEST", path), "w") as handle:
                handle.write(text)
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    with open(os.path.join(root, "HWUT_ROOT", "setup.conf"), "w") as handle:
        handle.write(SETUP)
    ran(root)
    return root


def ran(root, *word_tuple):
    """RETURN: None. 'hwut.run' has run in 'root'."""
    done = subprocess.run(face_argv("hwut.run") + ["--plain", *word_tuple],
                          cwd=root, env=face_env(), capture_output=True,
                          text=True)
    if done.returncode: print(done.stdout + done.stderr)


def holder(root, *name_tuple):
    """RETURN: Popen, another hwut, which holds the directories 'name_tuple'."""
    made = subprocess.Popen([sys.executable, "-c", HOLDER % sys.path]
                            + [os.path.join(root, name, "TEST")
                               for name in name_tuple],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            text=True)
    made.stdout.readline()
    return made


def ended(made, kill_f=False):
    """RETURN: None. The process 'made' has ended; 'kill_f': it was killed."""
    if kill_f: made.kill()
    made.stdin.close()
    made.wait()
    made.stdout.close()


def call(title, face, root, *word_tuple, wanted=""):
    """RETURN: None. What 'face' says in 'root' is printed, of it the lines in
    which 'wanted' is found."""
    line_list, before = [], os.getcwd()
    os.chdir(root)
    revision._OBTAINED_DB.clear()
    try:
        code = face.main(list(word_tuple), write=line_list.append)
    finally:
        os.chdir(before)
    print("%s:   [exit %i]" % (title, code))
    for line in "\n".join(line_list).splitlines():
        if re.search(wanted, line):
            print("    " + re.sub(r"pid \d+", "pid <n>", line))


def test_gate():
    """RETURN: None. See the head of this file."""
    root = project()
    call("nobody works", gate, root)
    made = holder(root, "one")
    call("a run in 'one'", gate, root)
    call("a run in 'one', asked for 'two'", gate, root, "two")
    ended(made)
    made = holder(root, "one", "two")
    call("a run in both", gate, root)
    ended(made)
    call("the run has ended", gate, root)
    ended(holder(root, "one"), kill_f=True)
    print("its lock stands: %s" % os.path.isdir(
          os.path.join(root, "one", "TEST", "TMP", "lock")))
    call("the run was killed", gate, root)
    remove_tree(root)


def test_between():
    """RETURN: None. See the head of this file."""
    root, read = project(), gate._report.do

    def reading(act):
        """RETURN: callable, that reads as 'hwut.report' does; then 'act()'
        happens."""
        def made(request, sink):
            """RETURN: as 'report.do'."""
            found = read(request, sink)
            act()
            return found
        return made
    held_list = []
    gate._report.do = reading(lambda: held_list.append(holder(root, "two")))
    call("a run has come", gate, root)
    ended(held_list[0])
    gate._report.do = reading(lambda: ran(root, "--directory=two"))
    call("a run has come and gone", gate, root)
    call("it was in 'two', asked for 'one'", gate, root, "one")
    gate._report.do = read
    call("again", gate, root)
    remove_tree(root)


def test_report():
    """RETURN: None. See the head of this file."""
    root = project()
    made = holder(root, "one")
    wanted = "OK|NOTE|RESULTS"
    call("a run in 'one'", report, root, "--plain", wanted=wanted)
    call("'two' is shown", report, root, "--plain", "--directory=two",
         wanted=wanted)
    call("as data", report, root, "--format=json", wanted="NOTE|at work")
    ended(made)
    call("the run has ended", report, root, "--plain", wanted=wanted)
    remove_tree(root)


{"gate": test_gate, "between": test_between,
 "report": test_report}[sys.argv[1]]()
print("<hwut-end>")
