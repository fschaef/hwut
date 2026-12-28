#! /usr/bin/env python3
#
# @hwut {
#     title:    "'HWUT_ROOT/tools.conf': what a tool is"
#     choices {
#         reads   { requirements: ["engine.orchestrator.exploration.tools_conf", "engine.orchestrator.exploration.tool_jobs"] }
#         windows { requirements: ["engine.orchestrator.exploration.tools_conf"] }
#         faults  { requirements: ["engine.orchestrator.exploration.tools_conf"] }
#         tree    { requirements: ["engine.orchestrator.exploration.tools_conf"] }
#         remembered { requirements: ["engine.orchestrator.exploration.tools_conf_read_once"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'exploration/tools_conf.py' (spec/63 section 4, S-1a; intend/63
         H-26, H-27, H-30, H-42).

CHOICES:

reads     every form of a tool: a probe of one name, of a list, a library, a
          call; a call; 'jobs'; scripts; a tool that holds tools, one of them under
          a name that stands at the top level too. What hwut fills later
          stands as written.
windows   the same text read for Windows: '@OS.WINDOWS { }' adapts a tool.
faults    everything that is refused, each with its place.
tree      the tools of this tree: no fault; each with what its probe asks
          and its call.
remembered  ONE 'tools.conf', READ ONCE (spec/63 D-70). A root of its own,
          and the parses counted. Asked three times: one parse. What a
          caller does to its answer reaches nobody. The file written anew
          WITH THE SAME LENGTH, at once (no clock can tell the two apart):
          parsed again, the new tool answered. A section '@OS.<SYSTEM> { }'
          that applied is noted as applied again where the answer comes
          from memory, also after the note was cleared. A root's
          'setup.conf' that moved: parsed again.
          MEASURED before (main dbec2757): every asking a parse -- 5079 in
          one planning of hwut's own tree, 'hwut.plan' 28 s there, 4 s with
          this; the plan it prints the same, byte for byte.
______________________________________________________________________________
"""
import os
import sys
import tempfile

import config

from hwut.auxiliary import command
from hwut.engine.orchestrator.exploration import tools_conf
from hwut.engine.orchestrator.exploration.tools_conf import (read_tools,
                                                             tool_db_of)
from hwut.support.test_writing.python      import fixture_root

_TEXT = '''
erlang { doc: """Erlang/OTP.""", probe: ["escript", "erlc"], call: "escript" }
python { doc: """Python 3.""", probe: "python3", call: "python3"
         @OS.WINDOWS { probe: "python", call: "python" } }
vterm  { doc: """A library.""", probe: "library:vterm" }
de10   { doc: """A board.""", probe: "$( jtagconfig --enum )", jobs: 1 }
rig    {
    doc:      """A container."""
    given { in: "podman exec -i -w %{directory} rig-%{run}" }
    probe:    "podman"
    setup:    "$( podman build -t rig . )"
    launch:   "$( podman run -d --name rig-%{run} -v %{root}:%{root} rig )"
    alive:    "$( podman exec rig-%{run} true )"
    shutdown: "$( podman rm -f rig-%{run} )"
    tools {
        erlang { probe: $"$( {in} which escript )", call: $"{in} escript" }
        make   { probe: $"$( {in} which make )", call: $"{in} make" }
    }
}
'''

_FAULT_TUPLE = (
    ("no probe",             'a { doc: "x" }'),
    ("no doc",               'a { probe: "a" }'),
    ("no object",            'a: "a"'),
    ("a key no tool has",    'a { doc: "x", probe: "a", image: "i" }'),
    ("'jobs' of none",       'a { doc: "x", probe: "a", jobs: 0 }'),
    ("'jobs' as a word",     'a { doc: "x", probe: "a", jobs: "one" }'),
    ("'jobs' as a truth",    'a { doc: "x", probe: "a", jobs: true }'),
    ("its former name",      'a { doc: "x", probe: "a", at_once: 1 }'),
    ("held: 'jobs'",
     'a { doc: "x", probe: "a", tools { b { probe: "b", jobs: 1 } } }'),
    ("a pipe in a call",     'a { doc: "x", probe: "$( a | b )" }'),
    ("a variable it does not know",
     'a { doc: "x", probe: "a", call: "a %{choice}" }'),
    ("a variable that holds elsewhere: a launch has no directory",
     'a { doc: "x", probe: "a", launch: "$( a %{directory} )" }'),
    ("a tool that holds others and is launched, and no 'alive'",
     'a { doc: "x", probe: "a", launch: "$( a up )", '
     'tools { b { probe: "$( a has b )" } } }'),
    ("'alive' of a tool that is not launched",
     'a { doc: "x", probe: "a", alive: "$( a stands )" }'),
    ("'alive' that is no call",
     'a { doc: "x", probe: "a", launch: "$( a up )", alive: "a stands" }'),
    ("a launched tool that holds nothing: no 'alive' is owed",
     'a { doc: "x", probe: "a", launch: "$( a up )" }'),
    ("a probe of two words", 'a { doc: "x", probe: "iverilog vvp" }'),
    ("a probe with a comma", 'a { doc: "x", probe: "pwsh,powershell" }'),
    ("an empty probe",       'a { doc: "x", probe: [] }'),
    ("a probe of numbers",   'a { doc: "x", probe: [1] }'),
    ("a call in '$( )'",     'a { doc: "x", probe: "a", call: "$( a )" }'),
    ("a script without it",  'a { doc: "x", probe: "a", launch: "a -d" }'),
    ("two calls in one",     'a { doc: "x", probe: "$( a ) $( b )" }'),
    ("an empty doc",         'a { doc: " ", probe: "a" }'),
    ("a name with a dot",    '"a.b" { doc: "x", probe: "a" }'),
    ("held: no probe",
     'a { doc: "x", probe: "a", tools { b { call: "b" } } }'),
    ("held: a script",
     'a { doc: "x", probe: "a", tools { b { probe: "b", setup: "$( b )" } } }'),
    ("held: holds itself",
     'a { doc: "x", probe: "a", tools { b { probe: "b", tools { } } } }'),
    ("'tools' as a list",    'a { doc: "x", probe: "a", tools: ["b"] }'),
    ("one bad, one good",    'a { doc: "x" }\nb { doc: "y", probe: "b" }'),
    ("no HWUCON",            'a { doc: "x", probe: \n}'),
)


def _shown(tool, depth=1):
    """RETURN: None. 'tool' printed, and what it holds."""
    pad = "    " * depth
    print("%s%s" % (pad, tool.name))
    if tool.doc: print("%s    doc:      %s" % (pad, tool.doc.split("\n")[0]))
    print("%s    probe:    %s"
          % (pad, "$( %s )" % tool.probe_call.raw if tool.probe_call
                  else ", ".join(tool.program_tuple)))
    print("%s    call:     %s" % (pad, tool.call.raw if tool.call else "-"))
    if tool.jobs is not None: print("%s    jobs:     %i" % (pad, tool.jobs))
    for key, line in tool.script_db:
        print("%s    %-9s $( %s )" % (pad, key + ":", line.raw))
    for held in tool.held_tuple: _shown(held, depth + 1)


def _read(text, system="linux"):
    """RETURN: (dict, list of Fault), 'text' read as on 'system'."""
    return read_tools(text, "tools.conf", **command.system_reading(system))


def reads(system="linux"):
    db, fault_list = _read(_TEXT, system)
    for tool in db.values(): _shown(tool)
    print("## faults: %s" % (", ".join(map(str, fault_list)) or "none"))


def windows():
    db, fault_list = _read(_TEXT, "win32")
    _shown(db["python"])
    print("## faults: %s" % (", ".join(map(str, fault_list)) or "none"))


def faults():
    for title, text in _FAULT_TUPLE:
        db, fault_list = _read(text)
        print("## %s" % title)
        for line in text.split("\n"): print("    | %s" % line)
        for fault in fault_list: print("    %s" % fault)
        print("    tools read: %s" % (", ".join(db) or "none"))


def tree():
    db, fault_list = tool_db_of(config.HWUT_DIRECTORY)
    for tool in db.values():
        print("    %-10s %-34s %s"
              % (tool.name,
                 "$( ... )" if tool.probe_call
                 else ", ".join(tool.program_tuple),
                 tool.call.raw if tool.call else "-"))
        for held in tool.held_tuple:
            print("        %-10s asked and called through '%s'"
                  % (held.name, tool.program_tuple[0]))
    for fault in fault_list: print("FAULT %s" % fault)
    print("## held and not at the top level: %s"
          % (", ".join(held.name for tool in db.values()
                       for held in tool.held_tuple if held.name not in db)
             or "none"))


#  One tool, its call adapted for the system of this machine: the name
#  ('saw', then 'axe': the same length) and the system are filled in.
_REMEMBERED_TEXT = ('%s { doc: """A tool.""", probe: "sh", call: "sh",\n'
                    '      @%s { call: "sh -e" } }\n')


def remembered():
    """RETURN: None. See the head of this file."""
    parsed = []
    read   = tools_conf.read_tools

    def counted(text, file, **reading):
        parsed.append(1)
        return read(text, file, **reading)

    def said(what, db):
        print("%-46s %i parse(s); tools: %s"
              % (what + ":", len(parsed), ", ".join(db) or "none"))

    system = command.system_variant()        # 'OS.LINUX', ...: not printed
    with tempfile.TemporaryDirectory() as root:
        os.mkdir(os.path.join(root, "HWUT_ROOT"))
        setup = os.path.join(root, "HWUT_ROOT", "setup.conf")
        with fixture_root.opened(setup) as fh: fh.write("hwut { }\n")
        path = os.path.join(root, "HWUT_ROOT", "tools.conf")
        with open(path, "w") as fh:
            fh.write(_REMEMBERED_TEXT % ("saw", system))
        tools_conf.read_tools = counted
        try:
            for i in range(3): db, _ = tool_db_of(root)
            said("asked three times", db)
            db.clear()
            said("the caller emptied its answer; asked again",
                 tool_db_of(root)[0])
            command._TRIGGERED.clear()
            tool_db_of(root)
            print("%-46s %s" % ("the note of what applied, cleared; asked:",
                                "its section is noted as applied again"
                                if system in command._TRIGGERED
                                else "NOT NOTED"))
            with open(path, "w") as fh:          # the same length, at once
                fh.write(_REMEMBERED_TEXT % ("axe", system))
            said("the file written anew, the same length", tool_db_of(root)[0])
            said("asked again", tool_db_of(root)[0])
            with fixture_root.opened(setup) as fh:
                fh.write("variants [ @OPT [ O0, O3 ] ]\nhwut { }\n")
            said("the root's 'setup.conf' moved", tool_db_of(root)[0])
            said("asked again", tool_db_of(root)[0])
        finally:
            tools_conf.read_tools = read


if __name__ == "__main__":
    {"reads": reads, "windows": windows, "faults": faults,
     "tree": tree, "remembered": remembered}[sys.argv[1]]()
    print("<hwut-end>")
