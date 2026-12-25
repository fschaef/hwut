#! /usr/bin/env python3
#
# @hwut {
#     title:      "The conf key 'toolboxes', read or refused by name; 'platform' is gone"
#     choices {
#         reads           { requirements: ["engine.orchestrator.exploration.platform_list_read"] }
#         bubble          { requirements: ["engine.orchestrator.exploration.platform_bubble_decides_alone"] }
#         root-only       { requirements: ["engine.orchestrator.exploration.platform_root_only"] }
#         requires        { requirements: ["engine.orchestrator.exploration.platform_list_read"] }
#         gone            { requirements: ["engine.orchestrator.exploration.platform_faults_named"] }
#         tools-faults    { requirements: ["engine.orchestrator.exploration.platform_faults_named"] }
#     }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'toolboxes { }' of a project's 'HWUT_ROOT/setup.conf' (spec/63
         section 5): what a tree walk reads, and every fault of it by name;
         and the words of before, each refused by what stands for it now.

CHOICES: reads, bubble, root-only, requires, gone, tools-faults;

reads           two toolboxes: the tuple of (name, tools) in its order; it
                reaches the test directory.
bubble          an inner 'HWUT_ROOT/setup.conf' is a project of its own: not
                walked from above (intend/45 R-3, 2026-11-15) -- only the
                root's test directory is reached.
root-only       'toolboxes' in a tree level's 'hwut.conf' and in a test
                directory's own: refused, the root's alone.
requires        'tools' in the root, added to by a tree level's 'hwut.conf'
                and a test directory's own (o-57); an inner root is another
                project, not walked (intend/45 R-3).
gone            the words of before (spec/63 sections 7, 13, 14): 'platform'
                with 'local', a container, a board, a container as a host, an
                ssh host, a list of nothing, a text; 'requires'; 'platform'
                in 'caps'.
tools-faults    'tools' and 'toolboxes' that do not read: refused by name.
______________________________________________________________________________
"""
import sys
import tempfile
import os
from config import HwutRunner                                # noqa: F401

from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.engine.orchestrator.exploration.tree_explorer import explore_tree
from hwut.support.test_writing.python.script_runner import tree_boundary  # noqa: E402

def walked(root_text, file_db=None):
    """
    RETURN: None. A tree whose 'HWUT_ROOT/setup.conf' says 'root_text' inside
            'hwut { }', one test directory 'TEST' (and 'file_db' beside
            it), walked: per test directory its 'toolbox_tuple', then
            whether its cases run (no conf fault at it or above), its own
            faults; then every fault of the walk.
    """
    root = tempfile.mkdtemp(prefix="hwut_platform_")
    try:
        tree_boundary(root, "hwut {\n    %s\n}\n" % root_text)
        file_db = dict({"TEST/test-a.py": '# @hwut { title: "A" }\n'},
                       **(file_db or {}))
        for relative, content in file_db.items():
            path = os.path.join(root, relative)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as fh: fh.write(content)
        print("HWUT_ROOT/setup.conf:  hwut { %s }" % root_text)
        for relative in sorted(file_db):
            if not relative.endswith(".py"):
                print("%-16s %s" % (relative + ":", file_db[relative].strip()))
        tree = explore_tree(root, boundary_f=False)
        for directory, result in tree:
            spec = result.app_set.directory_spec
            print("    %-12s toolbox_tuple=%r"
                  % (directory, spec.toolbox_tuple))
            if spec.requires_tuple is not None:
                print("    %-12s requires_tuple=%r" % ("", spec.requires_tuple))
            print("    %-12s %s" % ("", "runs" if not result.conf_fault_tuple
                                     else "runs not: %i conf fault(s)"
                                          % len(result.conf_fault_tuple)))
            for fault in result.fault_list:
                print("    %-12s FAULT %s" % ("", fault))
        for fault in tree.fault_tuple:
            print("    FAULT %s" % fault)
    finally:
        remove_tree(root, ignore_errors=True)


def test_reads():
    """RETURN: None. What reads, and where it reaches."""
    walked('toolboxes { local: ["iverilog", "make"], box: ["hwut-dev"] }')


def test_bubble():
    """RETURN: None. An inner root: a project of its own, not walked."""
    walked('toolboxes { box: ["hwut-dev"] }',
           {"inner/HWUT_ROOT/setup.conf":     "hwut {\n}\n",
            "inner/TEST/test-b.py":     '# @hwut { title: "B" }\n'})


def test_root_only():
    """RETURN: None. The key below the root: refused, both places."""
    walked("", {"sub/hwut.conf":
                    'hwut { toolboxes { box: ["gcc"] } }\n',
                "sub/TEST/test-b.py":
                    '# @hwut { title: "B" }\n',
                "TEST/hwut.conf":
                    'hwut { toolboxes { local: ["gcc"] } }\n'})


def test_requires():
    """RETURN: None. 'tools' added down; an inner root not walked."""
    walked('tools: ["iverilog"]',
           {"sub/hwut.conf":          'hwut { tools: ["ghdl"] }\n',
            "sub/TEST/test-b.py":     '# @hwut { title: "B" }\n',
            "sub/TEST/hwut.conf":     'hwut { tools: ["ghdl", "gcc"] }\n',
            "inner/HWUT_ROOT/setup.conf":   'hwut { tools: ["gcc"] }\n',
            "inner/TEST/test-c.py":   '# @hwut { title: "C" }\n',
            "bare/HWUT_ROOT/setup.conf":    'hwut {\n}\n',
            "bare/TEST/test-d.py":    '# @hwut { title: "D" }\n'})


def test_tools_faults():
    """RETURN: None. 'tools' and 'toolboxes' that do not read."""
    walked('tools: ["", "gcc"]')
    walked('toolboxes: [ "local" ]')
    walked('toolboxes { local: "gcc", linux: [""], box: ["gcc"] }')


def test_gone():
    """RETURN: None. The words of before, refused by their successors."""
    walked('platform: [ "local" ]')
    walked('platform: [ { name: "local", tools: ["iverilog", "gcc"] } ]')
    walked('platform: [ { name: "linux", kind: "container", '
           'image: "hwut-dev", tools: ["gcc"] } ]')
    walked('platform: [ { name: "de10", kind: "board", check: "jtagconfig" }, '
           '{ name: "box", kind: "container", role: "host", image: "x" }, '
           '{ name: "win", kind: "ssh", host: "ci@win-ci", root: "C:/w" } ]')
    walked('platform: []')
    walked('platform: "local"')
    walked('requires: ["gcc"]',
           {"TEST/test-b.py": '# @hwut { title: "B", requires: ["gcc"]\n'
                              '#         choices { x { requires: ["ghdl"] } }'
                              ' }\n',
            "TEST/test-c.py": '# @hwut { title: "C", caps { platform { local '
                              '{ cpu_sec: 1 } } } }\n'})


if __name__ == "__main__":
    choice_db = {"reads":     test_reads,
                 "bubble":    test_bubble,
                 "root-only": test_root_only,
                 "requires":  test_requires,
                 "gone":      test_gone,
                 "tools-faults": test_tools_faults}
    HwutRunner(sys.argv,
               "The conf key 'toolboxes', read or refused by name; 'platform' is gone;",
               choice_db).run()
