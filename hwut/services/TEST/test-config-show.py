#! /usr/bin/env python3
#
# @hwut {
#     title:      "hwut.config.show: the configuration the framework read"
#     requirements:   ["services.config.show_resolved"]
#     choices {
#         above     { requirements: ["services.config.show_provenance"] }
#         directory { }
#         faults    { requirements: ["services.config.show_faults"] }
#         file      { requirements: ["services.config.show_resolved", "services.config.show_no_default"] }
#         help      { requirements: ["services.face.help_page"] }
#         labels    { requirements: ["services.config.show_labels"] }
#         made      { requirements: ["services.config.show_provenance"] }
#         refused   { requirements: ["services.face.refusal_by_name"] }
#     }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.config.show' FACE -- the configuration the framework read.

The face is driven through 'main(argv, write)', so what is shown is the
face itself and no process stands between. The directory is stated with
'--directory='; its path is machine-chosen and never printed.

CHOICES: file, directory, above, faults, refused, help, labels, made;

DESCRIPTION:

file       one file's specification, resolved; and the same with
           '--no-default', leaving what somebody chose.

directory  the whole directory: 'hwut.conf' first, then every test
           application.

above      three confs speak for one test: the test directory's own
           'hwut.conf', one in the directory above, and the root's.
           Each value names the conf that stated it -- the one above by
           its path from the test directory ('../hwut.conf'), so two
           files of one name are two places (book work 2026-10-11,
           A-4); the same once the directory's own conf is gone.

faults     a broken header: its faults print, its tree does not; the
           status is 1.

made       a value MADE from other keys -- '$"{title}.pype"', '!{ 2 *
           0rXII }' -- prints as the FINAL value, which reads back
           as it is; '--provenance' adds the form as written beside the
           place (intend/61 o-4, ruled 2026-12-18).

refused    an unknown option; two source files: refused at the door,
           with the usage line.

help       '--help' answers the full documentation and status 0.

labels     'hwut.config.show' must say why a test did not run (disc-8
           section 6): the '==[ LABELS ]' section names the entries
           that concern what is shown, THE SILENT ONES MARKED; a bare
           directory without a boundary shows no section; a broken
           'HWUT_ROOT/labels.txt' is a fault, said aloud.
______________________________________________________________________________
"""
import os
import sys
import tempfile
from config import HwutRunner                                # noqa: F401

from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.services.lib.config.show import main
from hwut.auxiliary.shown_path import root_masked  # noqa E402
from hwut.support.test_writing.python import fixture_root  # noqa E402


FILE_DB = {
    "hwut.conf": 'hwut {\n'
                 '    dependency { "test-b.py": ["test-a.py one"] }\n'
                 '}\n',
    "test-a.py": '# @hwut { title: "A", tolerance { numeric_ratio: 0.01 }\n'
                 '#        choices: ["one", "two"] }\n',
    "test-b.py": '# @hwut { title: "B" }\n',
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
    directory = tempfile.mkdtemp(prefix="hwut_show_")
    for name, content in dict(FILE_DB, **(extra_db or {})).items():
        os.makedirs(os.path.dirname(os.path.join(directory, name)),
                    exist_ok=True)
        if name.endswith("HWUT_ROOT/setup.conf"):
            content = fixture_root.text_of(content)   # V-20, R-110
        with open(os.path.join(directory, name), "w") as fh:
            fh.write(content)
    return directory


def call(directory, argument_list):
    """
    RETURN: None. Shows the command line as an author writes it, the
            lines the face writes, and the exit status.
    """
    print("$ hwut.config.show %s" % " ".join(argument_list))
    line_list = []
    status    = main(argument_list + ["--directory=%s" % directory],
                     line_list.append)
    for line in line_list:
        for piece in str(line).split("\n"):
            print("    %s" % piece if piece else "")
    print("    [status %d]" % status)


def test_made():
    """RETURN: None. A value made from other keys: the final value, and
    with '--provenance' the form as written."""
    directory = build_directory({
        "test-m.py": '# @hwut { title: "M"\n'
                     '#   caps { platform { local { memory_mb: 0x100 } } }\n'
                     '#   choices { one {\n'
                     '#     pype: $"{title}.pype"\n'
                     '#     caps { platform { local {\n'
                     '#       cpu_sec: !{ 2 * 0rXII } } } } } } }\n'})
    try:
        banner("the final value")
        call(directory, ["test-m.py", "--no-default"])
        banner("--provenance: the form as written beside the place")
        call(directory, ["test-m.py", "--no-default", "--provenance"])
    finally:
        remove_tree(directory)


def test_file():
    """RETURN: None. One file, resolved; then stated values alone."""
    directory = build_directory()
    try:
        banner("resolved")
        call(directory, ["test-a.py"])
        banner("--no-default: what somebody chose")
        call(directory, ["test-a.py", "--no-default"])
        banner("a line break and a tab in a string: printed as read")
        with open(os.path.join(directory, "test-c.py"), "w") as fh:
            fh.write('# @hwut { title: "two\\nlines\\tand a \\"tab\\"" }\n')
        call(directory, ["test-c.py", "--no-default"])
    finally:
        remove_tree(directory, ignore_errors=True)


def test_directory():
    """RETURN: None. The whole directory, stated values alone."""
    directory = build_directory()
    try:
        banner("the directory, --no-default")
        call(directory, ["--no-default"])
    finally:
        remove_tree(directory, ignore_errors=True)


def test_above():
    """RETURN: None. A value stated by a conf ABOVE the test directory
    names that conf by its path from there."""
    ground = tempfile.mkdtemp(prefix="hwut_show_")
    conf   = 'hwut {\n    app_defaults {\n        caps { %s }\n    }\n}\n'
    #  BELOW THE ROOT A CAP IS SAID FOR A PLATFORM (plan/50 PF-5c).
    local  = 'hwut {\n    app_defaults {\n        caps { platform { local { %s } } }\n    }\n}\n'
    try:
        directory = os.path.join(ground, "physics", "TEST")
        os.makedirs(directory)
        for path, text in (
                ("HWUT_ROOT/setup.conf",         conf % "memory_mb: 77"),
                ("physics/hwut.conf",      local % "timeout_sec: 10"),
                ("physics/TEST/hwut.conf", local % "cpu_sec: 5"),
                ("physics/TEST/test-push.py", '# @hwut { title: "Push" }\n')):
            os.makedirs(os.path.dirname(os.path.join(ground, path)),
                        exist_ok=True)
            with open(os.path.join(ground, path), "w") as fh: fh.write(text)
        banner("own conf, the conf above, the root's")
        call(directory, ["test-push.py", "--no-default"])
        banner("the same, the test directory's own conf stating the value")
        with open(os.path.join(directory, "hwut.conf"), "w") as fh:
            fh.write(local % "timeout_sec: 5")
        call(directory, ["test-push.py", "--no-default"])
        banner("--provenance")
        os.remove(os.path.join(directory, "hwut.conf"))
        call(directory, ["test-push.py", "--no-default", "--provenance"])
    finally:
        remove_tree(ground, ignore_errors=True)


def test_faults():
    """RETURN: None. A broken header yields faults, no tree."""
    directory = build_directory(
        {"test-broken.py": '# @hwut { title: "Broken", tolerance { numeric_ratio: true } }\n'})
    try:
        banner("the broken file alone")
        call(directory, ["test-broken.py"])
    finally:
        remove_tree(directory, ignore_errors=True)


def test_refused():
    """RETURN: None. What the command line cannot mean."""
    directory = build_directory()
    try:
        banner("an unknown option")
        #  '--verbose' was this example until it became a real flag
        #  (-v|--verbose, "write the NULL parameters too"); a genuinely
        #  unknown one stands in its place.
        call(directory, ["--frobnicate"])
        banner("two source files")
        call(directory, ["test-a.py", "test-b.py"])
    finally:
        remove_tree(directory, ignore_errors=True)


def test_labels():
    """RETURN: None. The section, the mark, the fault, the absence."""
    labels = ("#  HWUT_ROOT/labels.txt\n"
              "./test-a.py one : meta\n"
              "./test-b.py     : concern\n")
    directory = build_directory({"HWUT_ROOT/setup.conf":   "hwut {\n}\n",
                                 "HWUT_ROOT/labels.txt": labels})
    try:
        banner("the directory: entries shown, the silent one marked")
        call(directory, ["--no-default"])
        banner("one file: its entries alone")
        call(directory, ["test-b.py", "--no-default"])
    finally:
        remove_tree(directory, ignore_errors=True)

    directory = build_directory()
    try:
        banner("no boundary above: no section")
        call(directory, ["test-b.py", "--no-default"])
    finally:
        remove_tree(directory, ignore_errors=True)

    directory = build_directory({"HWUT_ROOT/setup.conf":   "hwut {\n}\n",
                                 "HWUT_ROOT/labels.txt": "x : y\n"})
    try:
        banner("a broken labels file: the fault said aloud")
        #  The fault names the file by its REAL path -- right for a
        #  person, machine-chosen for a GOOD, so it is masked here,
        #  as this suite's own purpose demands.
        print("$ hwut.config.show test-b.py --no-default")
        line_list = []
        status = main(["test-b.py", "--no-default",
                       "--directory=%s" % directory],
                      line_list.append)
        for line in line_list:
            for piece in root_masked(str(line), directory,
                                     "WORK").split("\n"):
                print("    %s" % piece if piece else "")
        print("    [status %d]" % status)
    finally:
        remove_tree(directory, ignore_errors=True)


def test_help():
    """RETURN: None. The documentation, on demand."""
    directory = build_directory()
    try:
        banner("--help")
        call(directory, ["--help"])
    finally:
        remove_tree(directory, ignore_errors=True)


if __name__ == "__main__":
    HwutRunner(sys.argv,
               "hwut.config.show: the configuration the framework read;", {
        "file":      test_file,
        "directory": test_directory,
        "above":     test_above,
        "faults":    test_faults,
        "refused":   test_refused,
        "help":      test_help,
        "labels":    test_labels,
        "made":      test_made,
    }).run()
