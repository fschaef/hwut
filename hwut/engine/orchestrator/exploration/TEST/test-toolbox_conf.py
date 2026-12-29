#! /usr/bin/env python3
#
# @hwut {
#     title:    "'HWUT_ROOT/toolbox.conf': tools and namespaces"
#     requirements: ["engine.orchestrator.exploration.tools_conf"]
#     choices: ["reads", "faults", "paths", "beside"]
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'exploration/toolbox_conf.py' (intend/85 laws 17 to 22, 29; spec/85
         section 2, S-5a).

CHOICES:

reads     one tree: tools of this machine, one that names its arguments; a
          namespace with a life, in it a grouping and a second namespace with
          a life; one without scripts that has the start word; a grouping at
          this machine. Per entry its place; a variable of the outer
          namespace holds two levels down.
faults    everything that is refused, each with its place in the file.
paths     what a path that names no tool is told.
beside    'toolbox.conf' beside 'tools.conf', and beside 'toolboxes' of
          'setup.conf': refused, asked of 'governing_decision' as every face
          that plans asks it; a directory that needs what the tree has not.
______________________________________________________________________________
"""
import os
import sys
import tempfile

import config                                                    # noqa: F401

from hwut.auxiliary import command
from hwut.engine.orchestrator.exploration.task_list    import SelectionError
from hwut.engine.orchestrator.exploration.toolbox_conf import read_toolbox
from hwut.engine.orchestrator.plan.bubble  import governing_decision
from hwut.engine.orchestrator.plan.toolbox import defined_of
from hwut.engine.orchestrator.plan.wish    import Wish
from hwut.support.test_writing.python      import fixture_root

_TEXT = '''
toolbox {
    make     { doc: "GNU make.", probe: "make", call: "make" }
    libvterm { doc: "A library.", probe: "library:vterm" }
    board    { doc: "A board.", probe: "$( jtagconfig --enum )", jobs: 1 }
    sim      { doc: "A simulator.", probe: "qemu"
               call: "qemu -kernel %{kernel} -C %{directory} -D %{log} %{kernel}" }
    lab {
        doc:      "A machine in a container."
        given     { in: $"podman exec -i lab-%{{run}}" }
        probe:    "podman"
        launch:   "$( podman run -d --name lab-%{run} lab )"
        alive:    $"$( {in} true )"
        shutdown: "$( podman rm -f lab-%{run} )"
        toolbox {
            gcc { probe: $"$( {in} which gcc )", call: $"{in} gcc" }
            old { toolbox {
                gcc { probe: $"$( {in} which gcc-3 )", call: $"{in} gcc-3" } } }
            dev {
                given  { deep: $"{in} chroot /dev" }
                probe:  $"$( {in} test -d /dev )"
                launch: $"$( {in} mount /dev )"
                alive:  $"$( {deep} true )"
                toolbox { gcc { probe: "gcc", call: $"{deep} gcc" } }
            }
        }
    }
    far { doc: "Always up."
          toolbox { execute { probe: "ssh", call: "ssh far" }
                    gcc     { probe: "ssh", call: "ssh far gcc" } } }
    text { doc: "A name and no more."
           toolbox { awk { probe: "awk", call: "awk" } } }
}
'''

_FAULT_TUPLE = (
    ("no toolbox",               ''),
    ("a key beside it",          'make { doc: "x", probe: "a" }\ntoolbox { }'),
    ("toolbox as a list",        'toolbox: ["make"]'),
    ("inner toolbox as a list",  'toolbox { a { doc: "x", toolbox: ["b"] } }'),
    ("an entry that is a text",  'toolbox { a: "a" }'),
    ("a call beside a toolbox",
     'toolbox { a { doc: "x", call: "a", toolbox { b { probe: "b" } } } }'),
    ("the word of before",
     'toolbox { a { doc: "x", probe: "a", tools { b { probe: "b" } } } }'),
    ("no doc, outer",            'toolbox { a { probe: "a" } }'),
    ("no doc, a namespace",      'toolbox { a { toolbox { } } }'),
    ("no probe",                 'toolbox { a { doc: "x", call: "a" } }'),
    ("no probe, inner",
     'toolbox { a { doc: "x", toolbox { b { call: "b" } } } }'),
    ("a life without a probe",
     'toolbox { a { doc: "x", launch: "$( u )", alive: "$( v )", '
     'toolbox { } } }'),
    ("a launch without an alive",
     'toolbox { a { doc: "x", probe: "a", launch: "$( u )", toolbox { } } }'),
    ("a grouping with a probe",
     'toolbox { a { doc: "x", probe: "a", jobs: 1, '
     'toolbox { b { probe: "b" } } } }'),
    ("a script at a tool of a place",
     'toolbox { a { doc: "x", toolbox { execute { probe: "b", call: "b", '
     'setup: "$( c )" } } } }'),
    ("a name with a dot",        'toolbox { "a.b" { doc: "x", probe: "a" } }'),
    ("the name 'toolbox'",       'toolbox { toolbox { doc: "x" } }'),
    ("the name 'local'",         'toolbox { local { doc: "x", toolbox { } } }'),
    ("an argument in a probe",
     'toolbox { a { doc: "x", probe: "$( a %{kernel} )" } }'),
    ("a tool in a call",
     'toolbox { a { doc: "x", probe: "a", call: "a %{call.b}" } }'),
    ("hwut's word with one brace",
     'toolbox { a { doc: "x", probe: "a", call: $"a -C %{root}" } }'),
    ("a bad one in a good place: the place is left out",
     'toolbox { a { doc: "x", toolbox { execute { probe: "b", call: "b" }\n'
     '                                  c { call: "c" } } }\n'
     '          d { doc: "y", probe: "d" } }'),
)


def _read(text):
    """RETURN: (CToolTree, list of Fault), 'text' read as on Linux."""
    return read_toolbox(text, "toolbox.conf",
                        **command.system_reading("linux"))


def reads():
    """RETURN: None. See the head of this file."""
    tree, fault_list = _read(_TEXT)
    for path in tree.path_tuple():
        tool = tree.tool(path)
        print("%-16s in %-8s call: %s"
              % (path, tree.place(path),
                 "-" if tool.call is None else tool.call.raw))
    for name, place in tree.items():
        if not place.namespace_f: continue
        print("place %-8s around it: %-5s %s"
              % (name, ", ".join(place.outer_tuple) or "-",
                 "; ".join("%s: %s" % (key, line.raw)
                           for key, line in place.script_db) or "no script"))
    print("toolboxes: %s" % ", ".join("%s [%s]" % (name, " ".join(names))
                                      for name, names in tree.box_tuple()))
    print("## faults: %s" % (", ".join(map(str, fault_list)) or "none"))


def faults():
    """RETURN: None. See the head of this file."""
    for title, text in _FAULT_TUPLE:
        tree, fault_list = _read(text)
        print("## %s" % title)
        for line in text.split("\n"): print("    | %s" % line)
        for fault in fault_list: print("    %s" % fault)
        print("    tools read: %s" % (", ".join(tree.path_tuple()) or "none"))


def paths():
    """RETURN: None. See the head of this file."""
    tree = _read(_TEXT)[0]
    for path in ("make", "lab.dev.gcc", "lab", "lab.dev", "lab.gc", "gcc",
                 "lab.dev.make", "nowhere", "nowhere.gcc", "text.sed"):
        print("%-14s %s" % (path, tree.fault_text(path)
                                  or "is one, in %s" % tree.place(path)))


def beside():
    """RETURN: None. See the head of this file."""
    file_db = {"HWUT_ROOT/toolbox.conf": _TEXT,
               "HWUT_ROOT/setup.conf": "hwut { }\n",
               "a/TEST/hwut.conf": 'hwut { tools: ["lab.gcc"] }\n'}
    for title, more in (
            ("alone", {}),
            ("beside 'tools.conf'",
             {"HWUT_ROOT/tools.conf": 'a { doc: "x", probe: "a" }\n'}),
            ("beside 'toolboxes'",
             {"HWUT_ROOT/setup.conf": 'hwut { toolboxes { local: '
                                      '["make"] } }\n'}),
            ("a directory needs what is not there",
             {"a/TEST/hwut.conf": 'hwut { tools: ["gcc", "lab"] }\n'})):
        print("## %s" % title)
        with tempfile.TemporaryDirectory() as root:
            for name, text in dict(file_db, **more).items():
                path = os.path.join(root, name)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with fixture_root.opened(path) as fh: fh.write(text)
            try:
                decision = governing_decision(os.path.join(root, "a/TEST"),
                                              Wish())
            except SelectionError as refusal:
                print("REFUSED: %s" % refusal)
                continue
            print("runs in '%s'" % decision.platform)
            for name, spec in defined_of(root):
                print("    %-8s %s" % (name, ", ".join(spec["tools"])))


if __name__ == "__main__":
    {"reads": reads, "faults": faults, "paths": paths,
     "beside": beside}[sys.argv[1]]()
    print("<hwut-end>")
