#! /usr/bin/env python3
#
# @hwut {
#     title:      "The console of a run with bubbles: marker lines, the platform named"
#     choices {
#         available { requirements: ["services.console.bubble_not_available"] }
#         reachable { requirements: ["services.console.bubble_not_reachable"] }
#         toolbox   { requirements: ["services.console.bubble_measured_there"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE CONSOLE OF adm/WORK/spec/42-platforms.txt section 6 (plan/42
         P-7; intend/42 ruling 21) -- what 'hwut.run' says, in its final
         tree, of a bubble not run and of a directory measured on a
         toolbox; RESULTS untouched. The tree (as P-4's):

    .                 toolboxes { local: [iverilog]
                                  linux: [cage] }  -- it holds both
                      no 'tools'                             C = {local}
    ./TEST            test-top.sh
    none/             hwut.conf, no 'tools'                  C = {local}
    linux/            tools = [ ghdl ]                       C = {linux}
    linux/inner/      hwut.conf, inherits ghdl (o-57)        C = {linux}
    both/             tools = [ iverilog ]                   C = {local, linux}

CHOICES: available, reachable, toolbox;

available  'hwut.run --exclude-toolbox linux': linux/ and linux/inner/
           (it inherits ghdl; intend/45 R-4) are taken by no specified
           platform -- outside the wish: no marker, no line, not counted
           (platforms P-6, ruled 2026-12-01; MEASURED before: '[PLATFORM
           not available]' with its reason, '2 directories not run').
reachable  'hwut.run --exclude-toolbox local --toolbox linux', a 'podman' that answers
           1 -- the launch fails: linux NOT AVAILABLE, its
           three cases skipped, not booked, exit 4; the tree drawn (ruled
           2026-12-11, run O-59; MEASURED before: REFUSED before the run,
           exit 2, no RESULTS -- ruled 2026-11-26; earlier still a
           '[PLATFORM not reachable]' marker per directory).
toolbox    the same, a 'podman' that is this machine: '.' and none/
           outside the wish, silent (P-6); every directory of linux/ and
           both/ RUN HERE, their tools from the container (U-60; plan/50
           PF-C) -- named as any directory, the verdicts beside, RESULTS
           as ever. MEASURED before (07afff0 + bundle 21): one far run,
           its directories named with '(linux)'.

Each choice prints the final tree, its header's clock cut, and the
RESULTS line without its seconds.
______________________________________________________________________________
"""
import os
import re
import subprocess
import sys
import tempfile
import config                                                     # noqa F401
from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.support.test_writing.python import fixture_root   # noqa: E402

LINUX = 'linux: ["cage"]'
LOCAL = 'local: ["iverilog"]'
TOOLS = """iverilog { doc: "On this host.", probe: "sh", call: "sh" }
cage { doc: "A container."
       given { in: "podman exec -i -w %{directory} hwut-cage-%{run}" }
       probe:    "podman"
       launch:   "$( podman run -d --name hwut-cage-%{run} cage )"
       alive:    "$( podman exec hwut-cage-%{run} true )"
       shutdown: "$( podman rm -f hwut-cage-%{run} )"
       tools { iverilog { probe: $"$( {in} true )", call: $"{in} iverilog" }
               ghdl     { probe: $"$( {in} true )", call: $"{in} ghdl" } } }
"""

_HERE_PODMAN = """#! %s
# A CONTAINER THAT IS THIS MACHINE (plan/50 PF-C): 'run -d' and
# 'rm -f' succeed; 'exec ... -w <dir> <c> <prog> <words>' runs
# the test here, in <dir>, whichever tool <prog> is.
import os, sys
argv = sys.argv[1:]
if argv[0] in ("run", "rm"): sys.exit(0)
i, cwd = 1, None
while argv[i].startswith("-"):
    if argv[i] == "-w": cwd = argv[i + 1]; i += 2; continue
    i += 1
os.chdir(cwd)
if argv[i + 1] == "true": sys.exit(0)           # a probe
os.execvp("sh", ["sh"] + argv[i + 2:])
"""


def tree():
    """RETURN: str, the root of a new tree as the PURPOSE draws it."""
    root = tempfile.mkdtemp(prefix="hwut_console_")
    conf_db = {"": "toolboxes { %s, %s }" % (LOCAL, LINUX),
               "none/": "",
               "linux/": 'tools: ["ghdl"]',
               "linux/inner/": "",
               "both/": 'tools: ["iverilog"]'}
    test_db = {"TEST": "test-top.sh", "none/TEST": "test-a.sh",
               "linux/TEST": "test-b.sh", "linux/inner/TEST": "test-c.sh",
               "both/TEST": "test-d.sh"}
    for where, text in conf_db.items():
        #  ONE ROOT, hwut.conf BELOW IT (intend/45 R-1, R-4).
        os.makedirs(os.path.join(root, where), exist_ok=True)
        name = "HWUT_ROOT/setup.conf" if where == "" else "hwut.conf"
        os.makedirs(os.path.dirname(os.path.join(root, where, name)), exist_ok=True)
        body = "hwut {\n    %s\n}\n" % text
        with open(os.path.join(root, where, name), "w") as fh:
            fh.write(fixture_root.text_of(body) if where == "" else body)
    with open(os.path.join(root, "HWUT_ROOT", "tools.conf"), "w") as fh:
        fh.write(TOOLS)
    for where, name in test_db.items():
        os.makedirs(os.path.join(root, where, "GOOD"))
        path = os.path.join(root, where, name)
        tool = {"both/TEST": "iverilog"}.get(where) \
               or (where.startswith("linux") and "ghdl")
        head = "" if not tool \
               else ', execute: "$( %%{call.%s} %s )"' % (tool, name)
        with open(path, "w") as fh:
            fh.write('#! /bin/sh\n# @hwut { title: "%s"%s }\necho %s\n'
                     'echo "<hwut-end>"\n' % (name, head, name))
        os.chmod(path, 0o755)
        with open(os.path.join(root, where, "GOOD", name + ".txt"), "w") as fh:
            fh.write("%s\n<hwut-end>\n" % name)
    return root


def podman_bin(text):
    """RETURN: str, a new directory holding a 'podman' whose text is
    'text' -- put first on PATH, it is found before any engine the
    machine has; PATH is never narrowed (E-197)."""
    directory = tempfile.mkdtemp(prefix="hwut_console_bin_")
    path = os.path.join(directory, "podman")
    with open(path, "w") as fh: fh.write(text)
    os.chmod(path, 0o755)
    return directory


def console(argv, podman_text=None):
    """
    RETURN: None. 'hwut.run --plain --jobs=1 <argv>' over a new tree, a
            'podman' of 'podman_text' first on PATH where given: its exit
            status, the final tree (the header's clock cut, the tree's
            root said '<root>'), and the RESULTS line without its
            seconds.
    """
    root    = tree()
    bin_dir = podman_bin(podman_text) if podman_text is not None else None
    environment = dict(os.environ,
                       PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY))
    if bin_dir is not None:
        environment["PATH"] = bin_dir + os.pathsep + os.environ["PATH"]
    for name in ("NO_COLOR", "CI", "COLUMNS"): environment.pop(name, None)
    try:
        done = subprocess.run([sys.executable, "-m", "hwut.services.run",
                               "--plain", "--jobs=1"] + argv, cwd=root,
                              env=environment, capture_output=True,
                              text=True)
    finally:
        remove_tree(root)
        if bin_dir is not None: remove_tree(bin_dir)
    print("$ hwut.run %s   [exit %i]" % (" ".join(argv) or "(no toolbox named)",
                                         done.returncode))
    line_list, inside_f = done.stdout.splitlines(), False
    for line in line_list:
        if line.startswith(("REFUSED", "         ")) and not inside_f:
            print("    %s" % line.rstrip().replace(root, "<root>"))
            continue
        if line.startswith("DIRECTORIES"):
            inside_f = True
            print("    DIRECTORIES  (counts: %s)"
                  % re.sub(r", [0-9:]+$", "", line[len("DIRECTORIES"):]
                                              .strip()))
            continue
        if not inside_f: continue
        if line.startswith("="): inside_f = False; continue
        if line.startswith("-"): continue
        print("    %s" % line.rstrip().replace(root, "<root>"))
    for line in line_list:
        if line.startswith("RESULTS"):
            print("    %s" % re.sub(r", [0-9.]+ \[sec\].*$", "", line))
    if not any(line.startswith("RESULTS") for line in line_list):
        print("    (no RESULTS)")


if __name__ == "__main__":
    choice = sys.argv[1]
    if choice == "available":
        console(["--exclude-toolbox", "linux"])
    elif choice == "reachable":
        console(["--exclude-toolbox", "local", "--toolbox", "linux"], "#! /bin/sh\nexit 1\n")
    elif choice == "toolbox":
        console(["--exclude-toolbox", "local", "--toolbox", "linux"],
                _HERE_PODMAN % sys.executable)
    print("<hwut-end>")
