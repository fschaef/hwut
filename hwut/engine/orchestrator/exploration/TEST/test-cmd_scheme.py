#! /usr/bin/env python3
#
# @hwut {
#     title:      "CmdScheme: '$( )' calls, nothing else does -- a list is a chain"
#     requirements:   ["engine.orchestrator.exploration.cmd_scheme"]
#     choices:    ["commands", "command", "prefix", "capture", "call_line"]
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: CmdScheme (intend/65, ruled 2026-12-21). Per key that calls, the
         form its value must have, checked where the tree is read.
         MEASURED before (cbf42dcf): a handler was a string cut at each
         '$( )' ("$(a) $(b)" a chain); 'execute', 'interpreter' and
         'deploy' were bare and split as a shell would; a target was a
         FILE, started by its '#!'.

CHOICES:

commands   on_entry, on_exit, on_before_test, on_after_test, a target:
           one call, a chain (a list); refused -- two calls in one
           string, a bare string, text around a call, an empty list, a
           list holding a bare string, shell syntax inside.
command    'execute', 'deploy' and 'deploy { flash }': one call; refused
           -- bare, a list, a '$word'.
prefix     'interpreter' of 'language-setup': one call; refused bare.
capture    'get_data.revision' and '.local_changes_detect': text, or one
           call; refused -- text around a call, two calls.
call_line  'hwucon_facade.call_line' itself: none, one, blanks around,
           several, text around, empty, never closed, a ')' inside quotes.
______________________________________________________________________________
"""
import sys

import config                                            # noqa: F401

from hwut.auxiliary import command as command_line
from hwut.auxiliary.hwucon_facade import call_line as call_line_of
from hwut.engine.orchestrator.exploration import reader


def read(label, body):
    """RETURN: None. 'hwut { <body> }' read as a 'hwut.conf'; what the
    reader kept of the calling keys, or its faults, printed."""
    print("## %s" % label)
    spec, app_db, fault_list = reader.read_conf("hwut {\n%s\n}\n" % body,
                                                "hwut.conf")
    for fault in fault_list:
        print("    %s" % fault)
    if fault_list: return
    for key in ("on_entry", "on_exit", "on_before_test", "on_after_test"):
        value = getattr(spec, key, None)
        if value is not None: print("    %-15s %r" % (key, value))
    for name, chain in sorted((spec.target_db or {}).items()):
        print("    target.%-8s %r" % (name, chain))
    for file, app in sorted(app_db.items()):
        parameters = app.root_parameters
        if getattr(parameters, "execute", None) is not None:
            print("    %s execute: %r" % (file, parameters.execute))
        deploy = getattr(parameters, "deploy", None)
        if deploy is not None:
            print("    %s deploy:  %r" % (file, deploy.flash))
    setup = getattr(spec, "language_setup", None) or {}
    for language, entry in sorted(setup.items()):
        print("    %s interpreter: %r" % (language, entry.interpreter))
    get_data = getattr(spec, "get_data", None)
    if get_data is not None:
        print("    get_data: %r" % (get_data,))


def commands():
    read("one call",
         '    on_entry: "$( make -s fixture.exe )"')
    read("a chain: a list, one call per element",
         '    on_entry: [ "$( make -s helpers )", "$( ./fixture.exe open )" ]\n'
         '    on_exit:  "$(./fixture.exe close)"')
    read("a target, one call and a chain",
         '    target { clean: "$( bash clean.sh )"\n'
         '             rebuild: [ "$( make clean )", "$( make all )" ] }')
    read("two calls in one string: refused, the list as remedy",
         '    on_entry: "$(make -s helpers) $(./fixture.exe open)"')
    read("a bare string: refused",
         '    on_before_test: "./prepare.sh"')
    read("a target written as a file: refused",
         '    target { clean: "./clean.sh" }')
    read("text around a call: refused",
         '    on_exit: "then $( true )"')
    read("an empty chain: refused",
         '    on_after_test: []')
    read("a chain holding a bare string: refused",
         '    on_entry: [ "$( true )", "./prepare.sh" ]')
    read("shell syntax inside a call: refused",
         '    on_entry: "$( make -s && ./run )"')


def command():
    read("'execute', '%' as written",
         '    apps { "test-a.awk": { title: "A", choices: ["x"],\n'
         '        execute: "$( awk -f %.awk -v c=x -v s=% )" } }')
    read("'execute' bare: refused",
         '    apps { "test-a.awk": { title: "A",\n'
         '        execute: "awk -f test-a.awk" } }')
    read("'execute' a list: refused",
         '    apps { "test-a.awk": { title: "A",\n'
         '        execute: [ "$( awk -f test-a.awk )" ] } }')
    read("'execute' a '$word': refused",
         '    apps { "test-a.awk": { title: "A",\n'
         '        execute: "$( awk -f test-a.awk $version )" } }')
    read("'deploy' and 'deploy { flash }'",
         '    apps { "a.c": { title: "A", build { framework: "make", target: "app" },\n'
         '                    deploy: "$( python3 flash.py uut.img )" }\n'
         '           "b.c": { title: "B", build { framework: "make", target: "app" },\n'
         '                    deploy { flash: "$( cp app /tmp/x )" } } }')
    read("'deploy' bare: refused",
         '    apps { "a.c": { title: "A", build { framework: "make", target: "app" },\n'
         '                    deploy: "./flash.sh uut.img" } }')


def prefix():
    read("'interpreter': one call, the file appended when a test runs",
         '    language-setup { python { extensions: [".py"],\n'
         '                              interpreter: "$( python3 -u )" } }')
    read("'interpreter' bare: refused",
         '    language-setup { python { extensions: [".py"],\n'
         '                              interpreter: "python3" } }')


def capture():
    for value in ('"r1"', '"$( git rev-parse HEAD )"',
                  '"r-$( git rev-parse HEAD )"',
                  '"$(git rev-parse HEAD) $(git describe)"'):
        read("revision %s" % value,
             '    get_data { revision: %s\n'
             '               local_changes_detect: "$( git status --porcelain )"\n'
             '               local_changes_hint: "commit first" }' % value)


def call_line():
    for text in ("./setup.sh", "$(make -s fixture.exe)",
                 "  $( make -s fixture.exe )  ",
                 "$(make -s fixture.exe) $(./fixture.exe open)",
                 "r$( git rev-parse HEAD )-x", "$( )", "",
                 "$(python -c \"print(len('a)b'))\")",
                 "$(never closed", "$(tool 'never closed)"):
        print("## %r" % text)
        try:
            print("    %r" % (call_line_of(text),))
        except command_line.CommandRefused as refusal:
            print("    REFUSED: %s" % refusal)


if __name__ == "__main__":
    {"commands": commands, "command": command, "prefix": prefix,
     "capture": capture, "call_line": call_line}[sys.argv[1]]()
    print("<hwut-end>")
