#! /usr/bin/env python3
#
# @hwut {
#     title:    "A tool call, '%( <tool> ... )': one name for a tool"
#     choices {
#         runs     { requirements: ["engine.orchestrator.exploration.variables"] }
#         unknown  { requirements: ["engine.orchestrator.exploration.variables"] }
#         unstated { requirements: ["engine.orchestrator.exploration.variables"] }
#         equal    { requirements: ["engine.orchestrator.exploration.variables"] }
#         stated   { requirements: ["engine.orchestrator.exploration.variables"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: The variables of hwut and 'tools:' of a language, a choice and a
         handler, from the file to the started call (spec/63 sections 2, 5,
         6; S-1b). 'toolbox.conf' says that 'speak' is started by
         'sh tool/speak.sh'; no page names the script.

    toolbox.conf               speak { call: "sh %{root}/tool/speak.sh" }
        |
        +-- language 'talk'    interpreter: "%( speak read )"
        +-- choice             execute: "%( speak %{choice} )"
        +-- handler            on_entry

CHOICES:

runs      a test by its language's interpreter, two choices that call the
          tool themselves -- one with a blank in its name, which stays one
          word --, one that calls another tool; on_entry has run before them.
unknown   an unknown name, in 'execute', 'interpreter' and a handler, and one
          that no '}' closes: refused where it stands [D-4]; '%%{' in a
          handler says '%{'.
unstated  '%{choice}' without choices; the call of a tool that nobody defines,
          that has no call, in a test, a handler and an interpreter; the
          words of before, '%{call.<tool>}' and '%{probe.<tool>}' [D-5;
          intend/85 law 27]. A call alone states the need: that reads.
equal     one 'execute' with '%{choice}' for two choices: two calls; without
          it: one call, refused (intend/66).
stated    what a case needs: of its language, its directory, itself, its
          choice; a choice whose tool is not there is not played, its
          sibling runs.
______________________________________________________________________________
"""
import os
import re
import subprocess
import sys
import tempfile

import config                                                     # noqa F401
from hwut.auxiliary.remove_tree import remove_tree                # noqa E402
from hwut.auxiliary.shown_path import root_masked                 # noqa E402
from hwut.engine.orchestrator.exploration.explorer import explore  # noqa E402
from hwut.engine.orchestrator.exploration.tree_explorer import (  # noqa E402
    ascended_spec)
from hwut.engine.orchestrator.plan.bubble import (                # noqa E402
    case_required_tuple)
from hwut.support.test_writing.python import fixture_root         # noqa: E402

_TOOLS = """toolbox {
sh    { probe: "sh", call: "sh", doc: "The shell of POSIX." }
speak { probe: "$( sh %{root}/tool/speak.sh ask )"
        call:  "sh %{root}/tool/speak.sh"
        doc:   "Says what it is called with." }
mute  { probe: "sh", doc: "It offers no call." }
de10  { probe: "hwut-no-such-program", doc: "It is not there." }
}
"""
_SETUP = """hwut {
    language-setup {
        talk { extensions: [".talk"], interpreter: "%( speak read )" }
    }
}
"""
_SPEAK = """echo "speak was called with $# words:"
for word; do echo "    [$word]"; done
if test -f made.txt; then cat made.txt; fi
echo "<hwut-end>"
"""


def tree(test, conf="hwut {\n}\n", setup=_SETUP):
    """RETURN: str, the root of a new tree with one TEST directory: its
    'hwut.conf' is 'conf', its test 'test-a.talk' has the head 'test'."""
    root = tempfile.mkdtemp(prefix="hwut_calls_")
    for name in ("HWUT_ROOT", "TEST", "tool"):
        os.makedirs(os.path.join(root, name))
    fixture_root.write(os.path.join(root, "HWUT_ROOT", "setup.conf"), setup)
    for name, text in (("HWUT_ROOT/toolbox.conf", _TOOLS),
                       ("tool/speak.sh",        _SPEAK),
                       ("TEST/hwut.conf",       conf),
                       ("TEST/test-a.talk",     "# @hwut { %s }\n" % test)):
        with open(os.path.join(root, name), "w") as fh: fh.write(text)
    return root


def face(root, name, *word_tuple):
    """RETURN: None. The face 'name' called in the TEST directory: the lines
    of the test's own output, and a refusal."""
    done = subprocess.run([os.path.join(config.HWUT_DIRECTORY, "bin",
                                        "hwut.%s" % name),
                           "--plain", *word_tuple],
                          cwd=os.path.join(root, "TEST"),
                          env=dict(os.environ, PYTHONPATH=os.path.dirname(
                              config.HWUT_DIRECTORY)),
                          capture_output=True, text=True)
    print("$ hwut.%s %s   [exit %i]" % (name, " ".join(word_tuple),
                                        done.returncode))
    for line in (done.stdout + done.stderr).splitlines():
        if not re.match(r" +\d+ \| |(FAULT|REFUSED|ERROR): | +=> ", line): continue
        print("    %s" % root_masked(line, root, "<root>").rstrip())


def said(title, test, conf="hwut {\n}\n", setup=_SETUP):
    """RETURN: None. The faults of a tree with that test, that 'hwut.conf'
    and that 'setup.conf'; 'reads' where there is none."""
    root = tree(test, conf, setup)
    directory = os.path.join(root, "TEST")
    inherited, fault_list = ascended_spec(directory)
    fault_list = list(fault_list) + list(explore(directory,
                                                 inherited).fault_list)
    print(title)
    for fault in fault_list:
        print("    %s:%s: %s" % (root_masked(fault.file, root, "<root>"),
                                 fault.position.line, fault.message))
    if not fault_list: print("    reads")
    remove_tree(root)


def runs():
    """RETURN: None. See the head of this file."""
    root = tree("""title: "A"
# choices {
#     plain   { }
#     "b c"   { execute: "%( speak %{choice} 100%% )" }
#     both    { execute: "%( sh ../tool/speak.sh by sh )" }
# }""", """hwut {
    on_entry: "%( sh -c 'echo by on_entry > made.txt' )"
}
""")
    for choice in ("plain", "b c", "both"):
        face(root, "play", "test-a.talk", choice)
    remove_tree(root)


def unknown():
    """RETURN: None. See the head of this file."""
    said("'execute'",
         'title: "A", choices { x { execute: "$( speak %{chioce} )" } }')
    said("'execute', a tool of a kind there is not",
         'title: "A", execute: "$( %{cal.speak} )"')
    said("'execute', a word of 'toolbox.conf'",
         'title: "A", execute: "$( speak %{root} )"')
    said("not closed", 'title: "A", execute: "$( speak %{choice )"')
    said("a handler", 'title: "A"',
         'hwut { on_exit: "$( speak %{choice} )" }\n')
    said("a handler, '%%{'", 'title: "A"',
         'hwut { on_exit: "$( speak %%{http_code} )" }\n')
    said("a handler, a key it does not know", 'title: "A"',
         'hwut { on_exit { tool: ["sh"], execute: "$( sh )" } }\n')
    said("a handler that calls nothing", 'title: "A"',
         'hwut { on_exit { tools: ["sh"] } }\n')
    said("'interpreter'", 'title: "A"',
         setup=_SETUP.replace("%( speak", "$( %{speak}"))


def unstated():
    """RETURN: None. See the head of this file."""
    said("no choices", 'title: "A", execute: "$( speak %{choice} )"')
    said("the call alone", 'title: "A", execute: "%( sh x )"')
    said("nobody defines it", 'title: "A", execute: "%( nobody x )"')
    said("nobody defines what is stated", 'title: "A", tools: ["nobody"]')
    said("it has no call", 'title: "A", execute: "%( mute x )"')
    said("the word of before", 'title: "A", execute: "$( %{call.sh} x )"')
    said("the probe of before", 'title: "A", execute: "$( %{probe.sh} )"')
    said("a handler", 'title: "A"', 'hwut { on_exit: "%( nobody )" }\n')
    said("a handler, the word of before", 'title: "A"',
         'hwut { tools: ["sh"], on_exit: "$( %{call.sh} )" }\n')
    said("'interpreter'", 'title: "A"',
         setup=_SETUP.replace("%( speak", "%( nobody"))


def equal():
    """RETURN: None. See the head of this file."""
    said("'%{choice}' at the root",
         'title: "A", execute: "$( speak %{choice} )", choices { x{}, y{} }')
    said("none", 'title: "A", execute: "$( speak )", choices { x{}, y{} }')


def stated():
    """RETURN: None. See the head of this file."""
    root = tree("""title: "A", tools: ["mute"]
# choices { near { }
#           far  { tools: ["de10"] } }""", 'hwut { tools: ["sh"] }\n')
    directory = os.path.join(root, "TEST")
    app_set   = explore(directory, ascended_spec(directory)[0]).app_set
    print("directory      %s" % (app_set.directory_spec.requires_tuple,))
    for choice in ("near", "far"):
        print("beyond, %-6s %s" % (choice, case_required_tuple(
                                        app_set, "test-a.talk", choice)))
    face(root, "play", "test-a.talk", "near")
    face(root, "play", "test-a.talk", "far")
    remove_tree(root)


CHOICE_DB = {"runs": runs, "unknown": unknown, "unstated": unstated,
             "equal": equal, "stated": stated}

if __name__ == "__main__":
    CHOICE_DB[sys.argv[1]]()
    print("<hwut-end>")
