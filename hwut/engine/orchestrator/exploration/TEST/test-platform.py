#! /usr/bin/env python3
#
# @hwut {
#     title:      "The conf keys 'toolboxes' and 'platform': read, or refused by name"
#     choices {
#         reads           { requirements: ["engine.orchestrator.exploration.platform_list_read"] }
#         bubble          { requirements: ["engine.orchestrator.exploration.platform_bubble_decides_alone"] }
#         root-only       { requirements: ["engine.orchestrator.exploration.platform_root_only"] }
#         not-list        { requirements: ["engine.orchestrator.exploration.platform_faults_named"] }
#         empty           { requirements: ["engine.orchestrator.exploration.platform_faults_named"] }
#         bare-name       { requirements: ["engine.orchestrator.exploration.platform_faults_named"] }
#         name-missing    { requirements: ["engine.orchestrator.exploration.platform_faults_named"] }
#         name-doubled    { requirements: ["engine.orchestrator.exploration.platform_faults_named"] }
#         kind-missing    { requirements: ["engine.orchestrator.exploration.platform_faults_named"] }
#         kind-unknown    { requirements: ["engine.orchestrator.exploration.platform_faults_named"] }
#         key-unknown     { requirements: ["engine.orchestrator.exploration.platform_faults_named"] }
#         image-missing   { requirements: ["engine.orchestrator.exploration.platform_faults_named"] }
#         engine-unknown  { requirements: ["engine.orchestrator.exploration.platform_faults_named"] }
#         value-no-string { requirements: ["engine.orchestrator.exploration.platform_faults_named"] }
#         tools           { requirements: ["engine.orchestrator.exploration.platform_list_read"] }
#         requires        { requirements: ["engine.orchestrator.exploration.platform_list_read"] }
#         gone            { requirements: ["engine.orchestrator.exploration.platform_faults_named"] }
#         tools-faults    { requirements: ["engine.orchestrator.exploration.platform_faults_named"] }
#     }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'toolboxes { }' and 'platform: [ ... ]' of a project's
         'HWUT_ROOT/setup.conf': the toolboxes (spec/63 section 5), and the
         boards and remote hosts, which keep the old form until they move
         (D-14; spec/42 section 1): what a tree walk reads, and every fault
         of it by name.

CHOICES: reads, bubble, root-only, tools, requires, gone, tools-faults, and
         one per fault;

reads           two toolboxes and a remote host: the tuple of (name, tools),
                the tuple of (name, spec), each in its order; they reach the
                test directory.
bubble          an inner 'HWUT_ROOT/setup.conf' is a project of its own: not
                walked from above (intend/45 R-3, 2026-11-15) -- only the
                root's test directory is reached.
root-only       'toolboxes' and 'platform' in a tree level's 'hwut.conf' and
                in a test directory's own: refused, the root's alone.
tools           'tools' on the entry of a host: kept with it, a tuple.
requires        'tools' in the root, added to by a tree level's 'hwut.conf'
                and a test directory's own (o-57); an inner root is another
                project, not walked (intend/45 R-3).
gone            the words of before, each refused by its successor (spec/63
                section 7): 'local' and a container as platforms, 'requires',
                'platform' in 'caps'.
tools-faults    'tools' and 'toolboxes' that do not read: refused by name.
not-list .. value-no-string
                one fault each: the shape, the bare name, the name, the
                kind, and the kind's own keys (checked by the kind,
                ruling 14). A refused list reaches nothing.
______________________________________________________________________________
"""
import sys
import tempfile
import os
from config import HwutRunner                                # noqa: F401

from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.engine.orchestrator.exploration.tree_explorer import explore_tree
from hwut.support.test_writing.python.script_runner import tree_boundary  # noqa: E402

LINUX = ('{ name: "linux", kind: "container", role: "host", image: "hwut-dev", '
         'recipe: "../adm/container/Containerfile" }')


def walked(root_text, file_db=None):
    """
    RETURN: None. A tree whose 'HWUT_ROOT/setup.conf' says 'root_text' inside
            'hwut { }', one test directory 'TEST' (and 'file_db' beside
            it), walked: per test directory its 'toolbox_tuple' and its
            'platform_tuple', then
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
            print("    %-12s platform_tuple=%r" % ("", spec.platform_tuple))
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
    walked('toolboxes { local: ["iverilog", "make"], box: ["hwut-dev"] }\n'
           '    platform: [ %s ]' % LINUX)


def test_bubble():
    """RETURN: None. An inner root: a project of its own, not walked."""
    walked("platform: [ %s ]" % LINUX,
           {"inner/HWUT_ROOT/setup.conf":     "hwut {\n}\n",
            "inner/TEST/test-b.py":     '# @hwut { title: "B" }\n'})


def test_root_only():
    """RETURN: None. Both keys below the root: refused, both places."""
    walked("", {"sub/hwut.conf":
                    'hwut { platform: [ %s ] }\n' % LINUX,
                "sub/TEST/test-b.py":
                    '# @hwut { title: "B" }\n',
                "TEST/hwut.conf":
                    'hwut { toolboxes { local: ["gcc"] } }\n'})


def test_tools():
    """RETURN: None. 'tools' read with the entry of a host."""
    walked('platform: [ { name: "linux", kind: "container", role: "host", '
           'image: "hwut-dev", tools: ["iverilog", "ghdl"] } ]')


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
    walked('platform: [ { name: "linux", kind: "container", role: "host", '
           'image: "x", tools: [7] }, '
           '{ name: "lab", kind: "container", role: "host", image: "y", '
           'tools: [""] } ]\n    tools: ["", "gcc"]')
    walked('toolboxes: [ "local" ]')
    walked('toolboxes { local: "gcc", linux: [""], box: ["gcc"] }')


def test_gone():
    """RETURN: None. The words of before, refused by their successors."""
    walked('platform: [ "local" ]')
    walked('platform: [ { name: "local", tools: ["iverilog", "gcc"] } ]')
    walked('platform: [ { name: "linux", kind: "container", '
           'image: "hwut-dev", tools: ["gcc"] } ]')
    walked('requires: ["gcc"]',
           {"TEST/test-b.py": '# @hwut { title: "B", requires: ["gcc"]\n'
                              '#         choices { x { requires: ["ghdl"] } }'
                              ' }\n',
            "TEST/test-c.py": '# @hwut { title: "C", caps { platform { local '
                              '{ cpu_sec: 1 } } } }\n'})


_FAULT_DB = {
    "not-list":        'platform: "local"',
    "empty":           'platform: []',
    "bare-name":       'platform: [ "linux" ]',
    "name-missing":    'platform: [ { kind: "container", role: "host", image: "x" } ]',
    "name-doubled":    'platform: [ %s, %s ]' % (LINUX, LINUX),
    "kind-missing":    'platform: [ { name: "linux", image: "x" } ]',
    "kind-unknown":    'platform: [ { name: "lab-3", kind: "host", '
                       'ssh: "lab-pc-3" } ]',
    "key-unknown":     'platform: [ { name: "linux", kind: "container", role: "host", '
                       'imgae: "hwut-dev" } ]',
    "image-missing":   'platform: [ { name: "linux", kind: "container", role: "host" } ]',
    "engine-unknown":  'platform: [ { name: "linux", kind: "container", role: "host", '
                       'image: "x", engine: "lxc" } ]',
    "value-no-string": 'platform: [ { name: "linux", kind: "container", role: "host", '
                       'image: 7 } ]',
}


def fault_choice(choice):
    """RETURN: function, the test of fault choice 'choice': its conf
    walked, the fault named, nothing reaching the test directory."""
    def test():
        """RETURN: None. One fault of 'platform', shown."""
        walked(_FAULT_DB[choice])
    return test


if __name__ == "__main__":
    choice_db = {"reads":     test_reads,
                 "bubble":    test_bubble,
                 "root-only": test_root_only,
                 "tools":     test_tools,
                 "requires":  test_requires,
                 "gone":      test_gone,
                 "tools-faults": test_tools_faults}
    choice_db.update((choice, fault_choice(choice)) for choice in _FAULT_DB)
    HwutRunner(sys.argv,
               "The conf keys 'toolboxes' and 'platform': read, or refused by name;",
               choice_db).run()
