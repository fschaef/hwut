#! /usr/bin/env python3
#
# @hwut {
#     title:      "hwut.plan: the test plan the framework intends"
#     requirements:   ["services.plan.page"]
#     choices {
#         faults       { requirements: ["services.face.fault_keeps_output"] }
#         help         { requirements: ["services.face.help_page"] }
#         plan         { }
#         refused      { requirements: ["services.face.refusal_by_name", "services.wish.fail_beside_pass_refused"] }
#         "short-form" { requirements: ["services.wish.short_form"] }
#         wish         { requirements: ["services.plan.wish_narrows", "services.wish.glob", "services.face.empty_said"] }
#         tree         { requirements: ["services.plan.drawn_tree"] }
#     }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.plan' FACE -- the test plan the framework intends.

The face is driven through 'main(argv, write)', so what is shown is the
face itself and no process stands between. The directory is stated with
'--directory='; its path is machine-chosen and never printed. The base
questions ('--fail', '--since=', ...) read the directory's own result
base; a base is not laid here, so the wish choices below use globs --
the base questions have their suite in plan/TEST/test-wish.py.

CHOICES: plan, wish, faults, refused, short-form, help, tree;

tree   (plan/50 P-3, ruled 2026-12-10) the plan the ORCHESTRATOR makes of a
       tree, drawn: a launched tool's steps on one line, two
       directories in the order they would start, a frame, a build with
       the choices it supports, a living application as one process, a
       test whose tool comes from 'cage'. The engine is a stand-in;
       nothing is set up, nothing runs.

DESCRIPTION:

plan       the plan of everything: nodes, links, the exclusion set,
           the implication marking.

wish       globs reaching the plan; a glob matching nothing -- an
           empty plan and a report, status 0.

faults     a broken header: the fault prints, the plan of what stands
           follows, the status is 1.

refused    an unreadable point, '--fail' beside '--pass', an unknown
           argument: refused at the door, by name. A glob matching
           nothing is NOT among them -- it reports (see 'wish').

help       '--help' answers the full documentation and status 0.
______________________________________________________________________________
"""
import os
import sys
import tempfile
from config import HwutRunner                                # noqa: F401

from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.services.plan import main
from hwut.support.test_writing.python.script_runner import tree_boundary  # noqa: E402
from hwut.support.test_writing.python import fixture_root   # noqa: E402


FILE_DB = {
    "hwut.conf":   'hwut {\n'
                   '    collision:  ["test-net.py", "test-a.py two"]\n'
                   '    dependency { "test-b.py": ["test-a.py one"] }\n'
                   '}\n',
    "test-a.py":   '# @hwut { title: "A", build { framework: "make", target: "app" }\n'
                   '#        choices: ["one", "two"] }\n',
    "test-b.py":   '# @hwut { title: "B" }\n',
    "test-net.py": '# @hwut { title: "Net" }\n',
}





def banner(label):
    """RETURN: None. Section heading."""
    print()
    print("--- %s ---" % label)


def build_directory(extra_db=None):
    """
    RETURN: str, a directory holding FILE_DB and whatever 'extra_db'
            adds, for the caller to remove.
    """
    root = tempfile.mkdtemp(prefix="hwut_plan_")
    #  THE TREE'S BOUNDARY: every face ascends collecting
    #  'hwut.conf' until it meets this file; a tree without one
    #  is refused, so a fixture states its own -- ONE LEVEL ABOVE the
    #  test directory: a 'hwut.conf' at the root is a tree level, where
    #  'collision' and 'dependency' are refused (hwut.plan draws what
    #  the run would run, plan/50 P-3).
    tree_boundary(root)
    directory = os.path.join(root, "TEST")
    os.makedirs(os.path.join(directory, "GOOD"))
    for name, content in dict(FILE_DB, **(extra_db or {})).items():
        with open(os.path.join(directory, name), "w") as fh:
            fh.write(content)
        #  ACCEPTED (E-41): a nominal per test, or the gate refuses it;
        #  a choice-less nominal is the one every choice shares.
        if name.startswith("test-"):
            with open(os.path.join(directory, "GOOD", name + ".txt"),
                      "w"): pass
    return directory


def call(directory, argument_list):
    """
    RETURN: None. Shows the command line as an author writes it -- an
            argument carrying a blank in the quotes it needs -- the
            lines the face writes, and the exit status.
    """
    quoted = " ".join('"%s"' % text if " " in text else text
                      for text in argument_list)
    print("$ hwut.plan%s" % (" " + quoted if quoted else ""))
    line_list = []
    status    = main(argument_list + ["--directory=%s" % directory],
                     line_list.append)
    for line in line_list:
        for piece in str(line).split("\n"):
            print("    %s" % piece if piece else "")
    print("    [status %d]" % status)


def test_plan():
    """RETURN: None. The plan of everything."""
    directory = build_directory()
    try:
        banner("the plan of everything")
        call(directory, [])

        banner("implication: 'test-b.py' pulls in what it requires")
        call(directory, ["--glob", "test-b.py"])
    finally:
        remove_tree(os.path.dirname(directory), ignore_errors=True)


def test_wish():
    """RETURN: None. Globs reaching the plan."""
    directory = build_directory()
    try:
        banner("two globs: OR'ed")
        call(directory, ["--glob", "test-net.py", "--glob", "test-b.py"])

        banner("a glob matching nothing: an empty plan, reported")
        call(directory, ["--glob", "test-*.pt"])
    finally:
        remove_tree(os.path.dirname(directory), ignore_errors=True)


def test_faults():
    """RETURN: None. A broken header beside sound ones."""
    directory = build_directory(
        {"test-broken.py": '# @hwut { title: "Broken", numeric: true }\n'})
    try:
        banner("the fault prints; the plan of what stands follows")
        call(directory, [])
    finally:
        remove_tree(os.path.dirname(directory), ignore_errors=True)


def test_refused():
    """RETURN: None. What the command line cannot mean."""
    directory = build_directory()
    try:
        banner("an unreadable point")
        call(directory, ["--since=noon"])

        banner("'--fail' beside '--pass'")
        call(directory, ["--fail", "--pass"])

        banner("an OPTION the face does not take")
        call(directory, ["--sideways"])
    finally:
        remove_tree(os.path.dirname(directory), ignore_errors=True)


def test_short_form():
    """RETURN: None. The short form of HWUT 1.0: bare words are
    targets, the first naming files, each further one a choice --
    sugar for '--glob', which the WISH line shows."""
    directory = build_directory()
    try:
        banner("one app, every choice of it")
        call(directory, ["test-a.py"])
        banner("app and choice")
        call(directory, ["test-a.py", "one"])
        banner("the same, spelled as the wish")
        call(directory, ["--glob", "test-a.py one"])
        banner("a globbed app")
        call(directory, ["test-*.py"])
    finally:
        remove_tree(os.path.dirname(directory), ignore_errors=True)


def test_help():
    """RETURN: None. The documentation, on demand."""
    directory = build_directory()
    try:
        banner("--help")
        call(directory, ["--help"])
    finally:
        remove_tree(os.path.dirname(directory), ignore_errors=True)


PODMAN = """#! %s
import sys
sys.exit(9)
"""
#  A container that holds 'ghdl'.
TOOLS = """cage { doc: "A container."
       given { in: "podman exec -i -w %{directory} hwut-cage-%{run}" }
       probe:    "podman"
       launch:   "$( podman run -d --name hwut-cage-%{run} cage )"
       alive:    "$( podman exec hwut-cage-%{run} true )"
       shutdown: "$( podman rm -f hwut-cage-%{run} )"
       tools { ghdl { probe: $"$( {in} ghdl --version )", call: $"{in} ghdl" } } }
"""


def test_tree():
    """RETURN: None. A tree of two directories and a toolbox, drawn."""
    root = tempfile.mkdtemp(prefix="hwut_plan_tree_")
    bin_dir = os.path.join(root, "bin")
    try:
        os.makedirs(bin_dir)
        with open(os.path.join(bin_dir, "podman"), "w") as fh:
            fh.write(PODMAN % sys.executable)
        os.chmod(os.path.join(bin_dir, "podman"), 0o755)
        os.makedirs(os.path.join(root, "HWUT_ROOT"))
        with fixture_root.opened(os.path.join(root, "HWUT_ROOT", "setup.conf")) as fh:
            fh.write('hwut {\n    toolboxes { local: [], linux: ["cage"] }'
                     '\n}\n')
        with open(os.path.join(root, "HWUT_ROOT", "tools.conf"), "w") as fh:
            fh.write(TOOLS)
        page_db = {
            "a/TEST/hwut.conf": 'hwut {\n    on_entry: "$(true)"\n}\n',
            "a/TEST/test-a.sh": '#! /bin/sh\n# @hwut { title: "a", build '
                                '{ framework: "make", target: "app" }, '
                                'choices { one {}, two {} } }\n',
            "a/TEST/Makefile":  "test-a:\n\ttrue\n",
            "a/TEST/test-s.sh": '#! /bin/sh\n# @hwut { title: "s", '
                                'interactive: true, choices { x {}, y {} } '
                                '}\n',
            "b/hwut.conf":      'hwut {\n    tools: ["ghdl"]\n}\n',
            "b/TEST/test-b.sh": '#! /bin/sh\n# @hwut { title: "b", execute: '
                                '"$( %{call.ghdl} test-b.sh )" }\n'}
        for name, text in page_db.items():
            path = os.path.join(root, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as fh: fh.write(text)
        for name in ("a/TEST/test-a.sh--one", "a/TEST/test-a.sh--two",
                     "a/TEST/test-s.sh--x", "a/TEST/test-s.sh--y",
                     "b/TEST/test-b.sh"):
            directory, base = os.path.split(name)
            os.makedirs(os.path.join(root, directory, "GOOD"), exist_ok=True)
            open(os.path.join(root, directory, "GOOD", base + ".txt"),
                 "w").close()
        saved = os.environ["PATH"]
        os.environ["PATH"] = bin_dir + os.pathsep + saved
        try:
            banner("a toolbox, two directories, drawn in the run's order")
            call(root, ["--deterministic"])
        finally:
            os.environ["PATH"] = saved
    finally:
        remove_tree(root, ignore_errors=True)


if __name__ == "__main__":
    HwutRunner(sys.argv,
               "hwut.plan: the test plan the framework intends;", {
        "plan":    test_plan,
        "wish":    test_wish,
        "faults":  test_faults,
        "refused":    test_refused,
        "short-form": test_short_form,
        "help":       test_help,
        "tree":       test_tree,
    }).run()
