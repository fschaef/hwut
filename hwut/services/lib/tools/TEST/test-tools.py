#! /usr/bin/env python3
#
# @hwut {
#     title: "The faces 'hwut.tools.*': what there is, who needs it, what answers"
#     choices {
#         list      { requirements: ["services.lib.tools.list"] }
#         needs     { requirements: ["services.lib.tools.dependencies"] }
#         runs      { requirements: ["services.lib.tools.dependencies"] }
#         probe     { requirements: ["services.lib.tools.probe"] }
#         silent    { requirements: ["services.lib.tools.probe"] }
#         refused   { requirements: ["services.lib.tools.list"] }
#         tree      { requirements: ["services.lib.tools.list", "services.lib.tools.dependencies", "services.lib.tools.probe"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: the three faces of intend/63 H-39 on one small tree.

    toolboxes    local: [ awk ]      cave: [ cage ]
    tools.conf   awk, cage (it holds awk, saw and rasp), idle
    a/TEST       'hwut.conf' needs saw; two tests, one with two choices, one
                 of which needs rasp; 'on_entry' needs awk
    b/TEST       a test of the language 'talk', which needs awk, and one that
                 needs idle, which no toolbox promises

CHOICES:

list      the toolboxes, then every tool: what it is, who promises it, its
          call at each place; one tool alone. Nothing is started: 'up.txt',
          which the launch of 'cage' writes, does not stand after it.
needs     per tool the runs that need it and who states the need; whom nobody
          needs; the run without a place; the same below a/ for one tool.
runs      '--runs': per test run its tools, each with who states it.
probe     each promised tool asked, those in 'cage' while it stands: launched
          once, shut down after it; 'saw' alone: 'awk' is not asked.
silent    'rasp' does not answer in 'cage': NO ANSWER, exit 4; 'cage' does not
          start: nothing in it is asked.
refused   an unknown tool, an unknown option, a 'tools.conf' that does not
          read, no root above.
tree      THE SAME FACES OVER A 'toolbox.conf' (intend/85; spec/85 S-5d): 'saw'
          at this machine and in 'cave', in 'cave' the grouping 'old' and the
          place 'deep', which has a launch of its own. The list; one tool,
          one place, one grouping; a path that is none. Who needs what: a
          need that a tool call states, in a test, a choice and a handler.
          The probe of all, of 'cave.deep' alone -- 'cave' is launched around
          it --, and where 'cave' does not start. Last, 'tools:' with a path
          that is none.
______________________________________________________________________________
"""
import os
import subprocess
import sys
import tempfile

import config                                                     # noqa F401
from hwut.auxiliary.remove_tree import remove_tree                # noqa E402
from hwut.auxiliary.shown_path import root_masked                 # noqa E402
from hwut.support.test_writing.python import fixture_root         # noqa: E402

_SETUP = """hwut {
    toolboxes { local: ["awk"], cave: ["cage"] }
    language-setup { bash { extensions: [".sh"] }
                     talk { extensions: [".talk"], tools: ["awk"]
                            interpreter: "$( %{call.awk} )" } }
}
"""
_TOOLS = """
awk  { doc:   \"\"\"Cuts lines
              into words.\"\"\"
       probe: "sh"
       call:  "awk" }
cage { doc:      "It holds tools."
       probe:    "sh"
       launch:   "$( sh -c 'echo up >> up.txt; test ! -f broken' )"
       alive:    "$( test -f up.txt )"
       shutdown: "$( sh -c 'echo down >> up.txt' )"
       tools { awk  { probe: "$( test -f up.txt )", call: "cage awk" }
               saw  { probe: "$( test -f up.txt )", call: "cage saw"
                      doc:   "Cuts wood." }
               rasp { probe: "$( test ! -f dull )", call: "cage rasp" } } }
idle { doc: "In no toolbox.", probe: "sh", call: "sh", jobs: 2 }
"""
_PAGE_DB = {
    "a/hwut.conf":        'hwut { tools: ["saw"] }\n',
    "a/TEST/hwut.conf":   'hwut { on_entry { tools: ["awk"], execute: '
                          '"$( %{call.awk} )" } }\n',
    "a/TEST/test-one.sh": '# @hwut { title: "one", execute: '
                          '"$( %{call.saw} )" }\n',
    "a/TEST/test-two.sh": '# @hwut { title: "two", execute: '
                          '"$( %{call.saw} %{choice} )"\n'
                          '#         choices { x { }\n'
                          '#                   y { tools: ["rasp"] } } }\n',
    "b/TEST/test-b.talk": '# @hwut { title: "b" }\n',
    "b/TEST/test-i.sh":   '# @hwut { title: "i", tools: ["idle"] }\n'}


def tree():
    """RETURN: str, the root of a new tree as the PURPOSE draws it."""
    root = tempfile.mkdtemp(prefix="hwut_tools_")
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    fixture_root.write(os.path.join(root, "HWUT_ROOT", "setup.conf"), _SETUP)
    for name, text in {"HWUT_ROOT/tools.conf": _TOOLS, **_PAGE_DB}.items():
        os.makedirs(os.path.dirname(os.path.join(root, name)), exist_ok=True)
        with open(os.path.join(root, name), "w") as fh: fh.write(text)
    return root


def face(root, name, *word_tuple, where="."):
    """RETURN: None. 'hwut.tools.<name>' called in 'where': its exit and its
    lines; then what the launch and the shutdown of 'cage' left."""
    done = subprocess.run([os.path.join(config.HWUT_DIRECTORY, "bin",
                                        "hwut.tools.%s" % name), *word_tuple],
                          cwd=os.path.join(root, where),
                          env=dict(os.environ, PYTHONPATH=os.path.dirname(
                              config.HWUT_DIRECTORY)),
                          capture_output=True, text=True)
    print("$ hwut.tools.%s %s   [exit %i]" % (name, " ".join(word_tuple),
                                              done.returncode))
    for line in (done.stdout + done.stderr).splitlines():
        print("    %s" % root_masked(line, root, "<root>"))
    path = os.path.join(root, "up.txt")
    if os.path.exists(path):
        with open(path) as fh: print("  up.txt: %s" % " ".join(fh.read().split()))
        os.remove(path)
    else:
        print("  up.txt: none")


def page_list(root):
    """RETURN: None. See the head of this file."""
    face(root, "list")
    face(root, "list", "awk")


def page_needs(root):
    """RETURN: None. See the head of this file."""
    face(root, "dependencies")
    face(root, "dependencies", "saw", where="a")


def page_runs(root):
    """RETURN: None. See the head of this file."""
    face(root, "dependencies", "--runs")
    face(root, "dependencies", "--runs", "rasp")


def page_probe(root):
    """RETURN: None. See the head of this file."""
    face(root, "probe")
    face(root, "probe", "saw")


def page_silent(root):
    """RETURN: None. See the head of this file."""
    open(os.path.join(root, "dull"), "w").close()
    face(root, "probe")
    open(os.path.join(root, "broken"), "w").close()
    face(root, "probe", "cage")
    face(root, "probe", "idle")


_TOOLBOX = """
toolbox {
    saw  { doc: "Of this machine.", probe: "sh", call: "saw" }
    cave {
        doc:      "It holds tools."
        probe:    "sh"
        launch:   "$( sh -c 'echo cave up >> up.txt; test ! -f broken' )"
        alive:    "$( test -f up.txt )"
        shutdown: "$( sh -c 'echo cave down >> up.txt' )"
        toolbox {
            saw { probe: "$( test -f up.txt )", call: "cave saw"
                  doc:   "Cuts wood." }
            old { toolbox { saw { probe: "$( test -f no )", call: "old saw" } } }
            deep { probe: "sh"
                   launch:   "$( sh -c 'echo deep up >> up.txt' )"
                   alive:    "$( test -f up.txt )"
                   shutdown: "$( sh -c 'echo deep down >> up.txt' )"
                   toolbox { pick { probe: "$( test -f up.txt )"
                                    call:  "pick %{ore}" } } } } }
}
"""


def page_tree(root):
    """RETURN: None. See the head of this file."""
    def written(name, text):
        with open(os.path.join(root, name), "w") as fh: fh.write(text)

    os.remove(os.path.join(root, "HWUT_ROOT", "tools.conf"))
    fixture_root.write(os.path.join(root, "HWUT_ROOT", "setup.conf"),
                       "hwut { }\n")
    written("HWUT_ROOT/toolbox.conf", _TOOLBOX)
    written("a/hwut.conf", "hwut { }\n")
    written("a/TEST/hwut.conf",
            'hwut { on_entry: "%( cave.deep.pick x )" }\n')
    written("a/TEST/test-one.sh", '# @hwut { title: "1", tools: ["saw"] }\n')
    written("a/TEST/test-two.sh",
            '# @hwut { title: "2", execute: "%( cave.saw %{choice} )"\n'
            '#         choices { x { }\n'
            '#                   y { execute: "%( cave.old.saw y )" } } }\n')
    os.remove(os.path.join(root, "b/TEST/test-b.talk"))
    os.remove(os.path.join(root, "b/TEST/test-i.sh"))
    face(root, "list")
    face(root, "list", "cave.saw", "cave.deep", "cave.old")
    face(root, "list", "cave.axe")
    face(root, "dependencies")
    face(root, "dependencies", "--runs")
    face(root, "probe")
    face(root, "probe", "cave.deep")
    open(os.path.join(root, "broken"), "w").close()
    face(root, "probe", "cave.deep.pick")
    written("a/TEST/test-one.sh", '# @hwut { title: "1", tools: ["pick"] }\n')
    face(root, "dependencies")


def page_refused(root):
    """RETURN: None. See the head of this file."""
    face(root, "list", "sax")
    face(root, "dependencies", "--run")
    with open(os.path.join(root, "HWUT_ROOT", "tools.conf"), "a") as fh:
        fh.write("bare { }\n")
    face(root, "probe")
    os.remove(os.path.join(root, "HWUT_ROOT", "setup.conf"))
    face(root, "list")


if __name__ == "__main__":
    the_root = tree()
    try:
        {"list": page_list, "needs": page_needs, "runs": page_runs,
         "probe": page_probe, "silent": page_silent,
         "refused": page_refused, "tree": page_tree}[sys.argv[1]](the_root)
    finally:
        remove_tree(the_root)
    print("<hwut-end>")
