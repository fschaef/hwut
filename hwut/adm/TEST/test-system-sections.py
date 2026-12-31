#! /usr/bin/env python3
#
# @hwut {
#     title:   "'@OS.<SYSTEM> { skip }': every name stands, asked on this system for every other"
#     requirements: ["adm.system_sections_name_what_stands"]
#     choices: ["windows", "macos", "bsd", "qnx"]
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A 'skip' THAT NAMES NOTHING IS REFUSED -- ON THE SYSTEM OF ITS
         SECTION ALONE. hwut refuses a run where '@OS.<SYSTEM> { skip }'
         names a file that the directory does not hold, or a choice that
         its file does not declare (intend/59 N-26: a skip that names
         nothing hides that the page changed). That judgement is made for
         the section of the system hwut runs on; the census runs on Linux.
         MEASURED 2026-12-31: five names of two 'hwut.conf' named pages
         that were gone for six days, and 'hwut.run' of this tree was
         REFUSED whole on Windows, where nobody saw it.

HOW:     every 'hwut.conf' of the tree that holds an '@OS.' section is
         planned by hwut's own planner, in a process that takes its
         system to be the choice's -- 'auxiliary.command.system_name' is
         the one place that says it. The judgement is hwut's, not this
         page's: the lines 'REFUSED: 'skip' in ...' are shown, with their
         directory.
______________________________________________________________________________
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HWUT = os.path.abspath(os.path.join(HERE, "..", ".."))

PRUNED_SET = {"TMP", "OUT", "GOOD", "BOOK", ".git", "node_modules",
              "__pycache__", "WORK"}

PLANNED = ("import sys\n"
           "from hwut.auxiliary import command\n"
           "command.system_name = lambda platform=None: %r\n"
           "from hwut.services import plan\n"
           "sys.exit(plan.main([]))\n")


def sectioned_directory_list():
    """RETURN: list of str, every directory of the tree whose 'hwut.conf'
    holds an '@OS.' section, relative to the tree, sorted."""
    result = []
    for home, name_list, file_list in os.walk(HWUT):
        name_list[:] = sorted(set(name_list) - PRUNED_SET)
        if "hwut.conf" not in file_list: continue
        with open(os.path.join(home, "hwut.conf"), encoding="utf-8",
                  errors="replace") as fh:
            if "@OS." in fh.read():
                result.append(os.path.relpath(home, HWUT).replace("\\", "/"))
    return sorted(result)


def refusal_list(directory, system):
    """RETURN: list of str, the lines by which hwut refuses a 'skip' of
    'directory' where it takes its system to be 'system'; empty where it
    refuses none."""
    done = subprocess.run(
        [sys.executable, "-c", PLANNED % system],
        cwd=os.path.join(HWUT, directory),
        env=dict(os.environ, PYTHONPATH=os.path.dirname(HWUT)),
        capture_output=True, text=True,
        timeout=600)    # a wall clock stops what never ends: wide
    return [line.strip() for line in (done.stdout + done.stderr).split("\n")
            if line.startswith("REFUSED: 'skip' in")]


def walk(system):
    """RETURN: None. What hwut refuses of the tree's skip lists as
    'system' is printed; one line where it refuses nothing."""
    bad_n = 0
    for directory in sectioned_directory_list():
        for line in refusal_list(directory, system):
            print("%s:\n    %s" % (directory, line))
            bad_n += 1
    if not bad_n:
        print("as %s: every 'skip' of an '@OS.' section names what stands"
              % system)


if __name__ == "__main__":
    walk(sys.argv[1])
    print("<hwut-end>")
