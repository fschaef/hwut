#! /usr/bin/env python3
#
# @hwut {
#     title:      "'execute': the call itself, stated verbatim"
#     requirements:   ["engine.orchestrator.exploration.execute_stated"]
#     choices:    ["refused", "stated"]
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'execute' (R-68) -- the call itself, stated verbatim.

CHOICES: stated, refused;

DESCRIPTION:

stated   'execute' at the root and inside a choice, the R-26 merging; '%'
         passes as written.

refused  a '$word' named at validation -- the three that were words of
         'execute' until intend/66 with what is written instead, inside
         quotes too, any other as shell syntax; 'execute' beside
         'interactive' refused at resolution -- the file yields no
         application.
______________________________________________________________________________
"""
import os
import sys
import tempfile
from config import HwutRunner                                # noqa: F401

from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.engine.orchestrator.exploration.explorer import explore


def banner(label):
    """RETURN: None. Section heading."""
    print()
    print("--- %s ---" % label)


def explored(file_db):
    """
    RETURN: ExplorationResult of a directory holding 'file_db', the
            directory removed before the answer stands.
    """
    directory = tempfile.mkdtemp(prefix="hwut_execute_")
    try:
        for name, content in file_db.items():
            with open(os.path.join(directory, name), "w") as fh:
                fh.write(content)
        return explore(directory)
    finally:
        remove_tree(directory, ignore_errors=True)


def test_stated():
    """RETURN: None. The parameter, root and per-choice."""
    result = explored({
        "test-awk.py": '# @hwut {\n'
                       '#     title:   "Awk"\n'
                       '#     execute: "$( awk -f %.py -v c=one )"\n'
                       '#     choices { one { }\n'
                       '#               two { execute: '
                       '"$( awk -f %.aux )" } }\n'
                       '# }\n'})
    banner("root word holds; the choice's own word wins")
    for app in result.app_set:
        for choice in sorted(app.choice_db):
            print("    %-12s %-6s execute=%r"
                  % (app.source_file, choice,
                     app.choice_db[choice].execute))
    print("    faults: %d" % len(result.fault_list))


def test_refused():
    """RETURN: None. The two refusals, by name."""
    for word in ("$file", "$filestem.aux", "-v c=$choice", "'$file'",
                 "$file $choice", "--tag=$version"):
        banner("a '$word': %s" % word)
        result = explored({
            "test-a.py": '# @hwut { title: "A"\n'
                         '#        execute: "$( run %s )" }\n' % word})
        for fault in result.fault_list:
            print("    %s" % fault)
        print("    applications: %d" % len(result.app_set.app_db))

    banner("'execute' beside 'interactive'")
    result = explored({
        "test-i.py": '# @hwut { title: "I", interactive: true\n'
                     '#        execute: "$( awk -f test-i.py )"\n'
                     '#        choices: ["x"] }\n'})
    for fault in result.fault_list:
        print("    %s" % fault)
    print("    applications: %d" % len(result.app_set.app_db))


if __name__ == "__main__":
    HwutRunner(sys.argv,
               "'execute': the call itself, stated verbatim;", {
        "stated":  test_stated,
        "refused": test_refused,
    }).run()
