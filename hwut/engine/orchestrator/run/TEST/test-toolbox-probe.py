#! /usr/bin/env python3
#
# @hwut {
#     title:      "A toolbox probes its tools in its image at launch"
#     choices {
#         lacking { requirements: ["engine.orchestrator.run.toolbox_probed"] }
#         noshell { requirements: ["engine.orchestrator.run.toolbox_probed"] }
#         play    { requirements: ["engine.orchestrator.plan.place_of_a_case"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*"] }
# }
#
# PURPOSE: plan/50 P-5; U-43 (LISTS 2.1: "THE TOOL PROBES RUN HERE, in the
# image"); the law of run O-43 (a program the platform cannot call is the
# platform's failure: skipped, never booked, the NOTE, exit 4); run
# RATIONALE O-53. At launch a toolbox asks its image, per program of each
# tool's 'probe:' line (its 'linux' names), 'command -v'; a case that
# requires a tool found missing is skipped before it runs.
#
# THE ENGINE IS A STAND-IN: its image is a directory of programs; 'exec
# <c> sh -c ...' runs this machine's sh with PATH that directory alone.
#
# MEASURED BEFORE (bundle 39): nothing was probed in the image; a case
# calling a missing program ran, failed by itself, and was booked red.
#
# CHOICES: lacking, noshell, play;
#
# lacking  tools.rst: ghdl 'probe: ghdl', iverilog 'probe: iverilog vvp';
#          the image holds ghdl and iverilog, not vvp. g/ (ghdl) runs, ok;
#          i/ (iverilog) is skipped -- "platform 'linux' lacks tool
#          iverilog (vvp) in its image" --, not booked; exit 4.
# noshell  the same image without a shell to ask: nothing is known
#          missing, the tools are taken as declared (o-50); both run.
# play     'hwut.play' on the image of 'lacking' (spec/63 S-0b): g/ plays;
#          i/ is REFUSED, the tool named in the words of the run, alone and
#          with '--all'; the container is removed each time.
#          MEASURED before (1669daa2): the play never asked; i/ was played
#          and recorded, exit 0, where the run skips it.
import os
import re
import subprocess
import sys
import tempfile
import config                                                     # noqa F401
from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.support.test_writing.python import fixture_root   # noqa: E402

PODMAN = """#! %s
import os, sys
here = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[1:]
if argv[:2] == ["image", "inspect"] or argv[:2] == ["container", "inspect"]:
    sys.exit(0)
def noted(word):
    with open(os.path.join(here, "noted"), "a") as fh: fh.write(word + " ")
if argv[0] == "run": noted("run"); print("c0ffee"); sys.exit(0)
if argv[:2] == ["rm", "-f"] or argv[0] == "stop": noted("rm"); sys.exit(0)
if argv[0] == "exec":
    i, cwd = 1, None
    while argv[i].startswith("-"):
        if argv[i] == "-w": cwd = argv[i + 1]; i += 2; continue
        i += 2 if argv[i] == "-e" else 1
    command = argv[i + 1:]
    image = os.path.join(here, "image")
    if cwd: os.chdir(cwd)
    if command[0] == "sh":
        if os.path.exists(os.path.join(here, "noshell")): sys.exit(127)
        os.execve("/bin/sh", ["sh"] + command[1:], {"PATH": image})
    os.execv(os.path.join(image, command[0]), command)
sys.exit(9)
"""


def _record_row_list(directory):
    """RETURN: list of str, the rows 'run;verdict;report' of the fixture
    revision's record in 'directory' (intend/53, B-35) -- the time cut,
    a machine fact; empty, where none stands."""
    path = os.path.join(directory, "BOOK", "fixture.csv")
    if not os.path.exists(path): return []
    return [";".join(line.split(";")[:3])
            for line in open(path).read().splitlines()[2:]]


def engine(noshell_f):
    """RETURN: str, a bin directory: the stand-in 'podman', its image
    holding 'ghdl' and 'iverilog' (no 'vvp'); no shell where
    'noshell_f'."""
    directory = tempfile.mkdtemp(prefix="hwut_probe_engine_")
    with open(os.path.join(directory, "podman"), "w") as fh:
        fh.write(PODMAN % sys.executable)
    os.chmod(os.path.join(directory, "podman"), 0o755)
    os.makedirs(os.path.join(directory, "image"))
    for program in ("ghdl", "iverilog"):
        path = os.path.join(directory, "image", program)
        with open(path, "w") as fh:
            fh.write('#! /bin/sh\necho "%s ran"\n' % program)
        os.chmod(path, 0o755)
    if noshell_f: open(os.path.join(directory, "noshell"), "w").close()
    return directory


def tree():
    """RETURN: str, the root of a new tree: the toolbox 'linux' announcing
    ghdl and iverilog; g/ requires ghdl, i/ iverilog."""
    root = tempfile.mkdtemp(prefix="hwut_probe_tree_")
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    with fixture_root.opened(os.path.join(root, "HWUT_ROOT", "setup.conf")) as fh:
        fh.write('hwut {\n    platform: [ { name: "local" }, { name: '
                 '"linux", kind: "container", image: "hwut-dev", tools: '
                 '["ghdl", "iverilog"] } ]\n}\n')
    with open(os.path.join(root, "HWUT_ROOT", "tools.rst"), "w") as fh:
        fh.write("[[ghdl]]\n    GHDL.\n    probe: ghdl\n"
                 "[[iverilog]]\n    Icarus.\n    probe: iverilog vvp\n")
    for where, tool in (("g", "ghdl"), ("i", "iverilog")):
        os.makedirs(os.path.join(root, where, "TEST", "GOOD"))
        with open(os.path.join(root, where, "hwut.conf"), "w") as fh:
            fh.write('hwut {\n    requires: ["%s"]\n}\n' % tool)
        path = os.path.join(root, where, "TEST", "test-%s.sh" % where)
        with open(path, "w") as fh:
            fh.write('#! /bin/sh\n# @hwut { title: "%s" }\n%s\n'
                     'echo "<hwut-end>"\n' % (where, tool))
        os.chmod(path, 0o755)
        with open(os.path.join(root, where, "TEST", "GOOD",
                               "test-%s.sh.txt" % where), "w") as fh:
            fh.write("%s ran\n<hwut-end>\n" % tool)
    return root


def run(noshell_f):
    """RETURN: None. 'hwut.run -p linux --exclude-local' over a new tree:
    its exit, its lines, the books of g/ and i/."""
    root, bin_dir = tree(), engine(noshell_f)
    environment = dict(os.environ,
                       PATH=bin_dir + os.pathsep + os.environ["PATH"],
                       PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY))
    try:
        done = subprocess.run([sys.executable, "-m", "hwut.services.run",
                               "--plain", "--jobs=1", "--deterministic",
                               "-p", "linux", "--exclude-local"],
                              cwd=root, env=environment,
                              capture_output=True, text=True, timeout=120)
        book_db = {}
        for where in ("g", "i"):
            book = os.path.join(root, where, "TEST", "BOOK", "book.csv")
            book_db[where] = [line for line in (
                                  open(book).read().splitlines()
                                  if os.path.exists(book) else ())
                              if line.startswith("test-")] or "no row"
            book_db[where + " record"] = _record_row_list(
                os.path.join(root, where, "TEST")) or "no row"
    finally:
        remove_tree(root, ignore_errors=True)
        remove_tree(bin_dir, ignore_errors=True)
    print("$ hwut.run -p linux --exclude-local   [exit %i]" % done.returncode)
    for line in (done.stdout + done.stderr).splitlines():
        line = re.sub(r"\s+\|\|\d+$", "", line.replace(root, "<root>"))
        line = re.sub(r"\d+\.\d+ \[sec\].*$", "<t>", line.rstrip())
        if re.match(r"(END |SKIP |RESULTS:|NOTE: |REFUSED|ERROR)", line):
            print("    %s" % line)
    for where in ("g", "i"):
        print("    %s's book: %s" % (where, book_db[where]))
        print("    %s's record: %s" % (where, book_db[where + " record"]))


def play():
    """RETURN: None. 'hwut.play' in g/ and i/, the image lacking 'vvp'."""
    root, bin_dir = tree(), engine(False)
    environment = dict(os.environ,
                       PATH=bin_dir + os.pathsep + os.environ["PATH"],
                       PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY))
    try:
        for where, word_list in (("g", ["test-g.sh"]), ("i", ["test-i.sh"]),
                                 ("i", ["--all"])):
            done = subprocess.run([sys.executable, "-m",
                                   "hwut.services.lib.run.play", "--plain"]
                                  + word_list,
                                  cwd=os.path.join(root, where, "TEST"),
                                  env=environment, capture_output=True,
                                  text=True, timeout=120)
            print("$ (%s/TEST) hwut.play --plain %s   [exit %i]"
                  % (where, " ".join(word_list), done.returncode))
            for line in (done.stdout + done.stderr).splitlines():
                if re.search(r"REFUSED|ERROR|Traceback|ghdl ran|vvp", line):
                    print("    %s" % line.replace(root, "<root>").strip())
            noted = os.path.join(bin_dir, "noted")
            print("    the container: %s"
                  % (open(noted).read().strip() if os.path.exists(noted)
                     else "never started"))
            if os.path.exists(noted): os.remove(noted)
    finally:
        remove_tree(root, ignore_errors=True)
        remove_tree(bin_dir, ignore_errors=True)


if sys.argv[1] == "play": play()
else:                     run(sys.argv[1] == "noshell")
print("SUCCESS: a tool the image lacks is the platform's, never the test's.")
print("<hwut-end>")
