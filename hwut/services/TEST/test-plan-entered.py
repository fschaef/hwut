#! /usr/bin/env python3
#
# @hwut {
#     title:   "A run that is asked for in a directory, cut and run from the top of the project"
#     choices {
#         entered { requirements: ["services.plan.plan_file_directory"] }
#         stray   { requirements: ["services.plan.plan_file_directory"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'directory' of the plan file ('services/lib/plan_file.py'; spec/88
         1.4): the machines of a service stand at the top of their checkout,
         whatever directory the run was asked for in.

         MEASURED before (main c15bc62a): 'hwut.plan --runners=x:2 --json=...
         two/TEST/test-d.sh' wrote cases from 'two/TEST' on; the agent and the
         last run, at the top, refused: "names '.: test-d.sh'; this tree does
         not hold it".

THE PROJECT   'red_project' of 'spread.py'.

CHOICES: entered, stray;

entered  Words that enter a directory, '--directory', a call from below: 'plan',
         two agents, and the last run, these at the top. The book holds the
         cases and the verdicts that the same words make of a plain 'hwut.run'.
         Where nothing is entered the key does not stand.
stray    A plan that names a directory which is not there, one outside of the
         project, and what is no directory: agent and run refuse.
______________________________________________________________________________
"""
import json
import os
import shutil
import sys

import config                                                     # noqa F401

from hwut.auxiliary.remove_tree import remove_tree
from hwut.services.plan         import main as plan_main

from hwut.auxiliary.shown_path import root_masked
from spread import (agent, book_of, red_project, said, timeless, told,
                    written)


def planned(root, place, *word_tuple):
    """RETURN: dict, the plan file for two runners, asked for with 'word_tuple'
    in the directory 'place' of 'root'."""
    said(os.path.join(root, place), plan_main, "--runners=ci:2",
         "--json=%s" % ("plan.json" if place == "." else "../plan.json"),
         *word_tuple)
    with open(os.path.join(root, "plan.json")) as handle:
        return json.load(handle)


def verdicts_of(root):
    """RETURN: list of str, the books of 'root' without what says where a case
    ran."""
    found = []
    for line in book_of(root):
        word_list = line.split()
        found.append(" ".join(word_list[:5] + word_list[6:]))
    return found


def test_entered():
    """RETURN: None. See the head of this file."""
    for place, word_tuple in ((".", ()),
                              (".", ("two/TEST/test-c.sh", "p")),
                              (".", ("--directory=two",)),
                              ("two", ("test-e.sh",))):
        root  = red_project()
        plain = root + "_plain"
        shutil.copytree(root, plain)
        print("## in '%s'" % place)
        document = planned(root, place, *word_tuple)
        print("    directory: %s" % document.get("directory", "-"))
        for host in document["hosts"]:
            agent(root, host, "--plan=plan.json", "--reports=reports",
                  tool_tuple=("far", "deep"))
        for line in told(root, "--plan=plan.json", "--reports=reports"):
            if line.startswith(("RESULTS", "REFUSED")):
                print("    %s" % timeless(line))
        told(plain, *word_tuple, place=place)
        print("    the verdicts of 'hwut.run': %s"
              % (verdicts_of(root) == verdicts_of(plain)))
        for line in book_of(root): print("    %s" % line)
        remove_tree(root)
        remove_tree(plain)


def test_stray():
    """RETURN: None. See the head of this file."""
    root     = red_project()
    document = planned(root, ".", "--directory=two")
    for name in ("nosuch", "..", "two/../../", os.path.realpath(root),
                 "two/TEST/test-d.sh", 7):
        written(root, "plan.json", json.dumps(dict(document, directory=name)))
        shown = str(name).replace(os.path.realpath(root), "<root>")
        print("## %s" % shown)
        agent(root, "ci-1", "--plan=plan.json", "--reports=reports")
        for line in told(root, "--plan=plan.json", "--reports=reports"):
            if line.startswith("REFUSED"):
                print("    %s" % root_masked(line, os.path.realpath(root),
                                              "<root>"))
    remove_tree(root)


{"entered": test_entered, "stray": test_stray}[sys.argv[1]]()
print("<hwut-end>")
