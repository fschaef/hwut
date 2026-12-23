#! /usr/bin/env python3
#
# @hwut {
#     title:        "'build' states its target; a choice states neither 'build' nor 'deploy'"
#     requirements: ["engine.orchestrator.exploration.value_shape_refused"]
#     choices {
#         missing    { }
#         folded     { }
#         per-choice { requirements: ["engine.orchestrator.exploration.root_only_parameters"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'build' names what it makes (R-112). MEASURED before: a target not
         stated was 'app', a name nobody had written; a 'build' or 'deploy'
         in a choice was read, and every choice ran with the first one's.

CHOICES:

missing     the framework alone, as a string and as a scope: refused, in a
            header and under 'apps'.
folded      the target from 'app_defaults', the framework from the header:
            whole. 'app_defaults' with a framework alone: refused where the
            application adds no target.
per-choice  'build' and 'deploy' in a choice: refused, the root named as
            their place.
______________________________________________________________________________
"""
import os
import sys
import tempfile

import config                                            # noqa: F401

from hwut.auxiliary.remove_tree import remove_tree
from hwut.engine.orchestrator.exploration.explorer import explore


def shown(label, file_db):
    """RETURN: None. The directory of 'file_db' explored: its faults, and
    the build of each application that stands."""
    print("## %s" % label)
    directory = tempfile.mkdtemp(prefix="hwut_target_")
    try:
        for name, content in file_db.items():
            with open(os.path.join(directory, name), "w") as handle:
                handle.write(content)
        result = explore(directory)
    finally:
        remove_tree(directory, ignore_errors=True)
    for fault in result.fault_list: print("    %s" % fault)
    for app in result.app_set:
        for choice in sorted(app.choice_db, key=str):
            build = app.choice_db[choice].build
            print("    %s %s: %s"
                  % (app.source_file, choice,
                     None if build is None else
                     "framework %r, target %r"
                     % (build.framework, build.target)))


def missing():
    shown("a string",
          {"test-a.c": '/* @hwut { title: "A", build: "make" } */\n'})
    shown("a scope",
          {"test-a.c": '/* @hwut { title: "A"\n'
                       '           build { framework: "make" } } */\n'})
    shown("under 'apps'",
          {"a.txt":     "data\n",
           "hwut.conf": 'hwut { apps {\n'
                        '    "a.txt" { title: "A"\n'
                        '              build { framework: "make" } } } }\n'})


def folded():
    shown("the target from 'app_defaults'",
          {"hwut.conf": 'hwut { app_defaults { build { target: "%.exe" } } }\n',
           "test-a.c":  '/* @hwut { title: "A"\n'
                        '           build { framework: "make" } } */\n'})
    shown("a framework alone in 'app_defaults'",
          {"hwut.conf": 'hwut { app_defaults { build { framework: "make" } } }\n',
           "test-a.c":  '/* @hwut { title: "A" } */\n',
           "test-b.c":  '/* @hwut { title: "B"\n'
                        '           build { target: "b.exe" } } */\n'})


def per_choice():
    shown("'build' and 'deploy' in a choice",
          {"test-a.c": '/* @hwut { title: "A"\n'
                       '     choices {\n'
                       '         one { build { framework: "make", target: "1.exe" } }\n'
                       '         two { deploy: "$( cp two.img board )" } } } */\n'})


if __name__ == "__main__":
    {"missing": missing, "folded": folded, "per-choice": per_choice}[sys.argv[1]]()
    print("<hwut-end>")
