#! /usr/bin/env python3
#
# @hwut {
#     title:    "A tool with scripts: launched once per run; what it holds is asked where a case ends red"
#     choices {
#         held     { requirements: ["engine.orchestrator.run.tool_launched_once", "engine.orchestrator.run.asked_where_red"] }
#         here     { requirements: ["engine.orchestrator.run.tool_launched_once"] }
#         silent   { requirements: ["engine.orchestrator.run.tool_launched_once", "engine.orchestrator.run.asked_where_red"] }
#         red      { requirements: ["engine.orchestrator.run.asked_where_red"] }
#         wrong-probe { requirements: ["engine.orchestrator.run.asked_where_red"] }
#         failing  { requirements: ["engine.orchestrator.run.tool_launched_once"] }
#         noted    { requirements: ["engine.orchestrator.run.setup_note"] }
#         gone     { requirements: ["engine.orchestrator.run.tool_launched_once", "engine.orchestrator.run.asked_where_red"] }
#         build    { requirements: ["engine.orchestrator.run.tool_launched_once"] }
#         build-red { requirements: ["engine.orchestrator.run.way_asked_from_the_top"] }
#         play     { requirements: ["engine.orchestrator.run.tool_launched_once"] }
#         slow     { requirements: ["engine.orchestrator.run.setup_note"] }
#         by-hand  { requirements: ["engine.orchestrator.run.tool_launched_once"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: From 'HWUT_ROOT/toolbox.conf' to the end of the run: a tool that is
         launched, and what it holds (spec/63 sections 4 to 6; intend/63 H-15,
         H-30, H-41, H-42; D-61: NO PROBE AT THE LAUNCH, the probe is the
         error checker's -- ruled 2026-12-26, 12:45).

'rig' is a script, 'rig.sh', that plays a container: 'launch' makes a mark in
the name of the run, 'exec' runs a program of 'rig/' only while the mark
stands, 'shutdown' removes it. It writes every call it gets to 'rig.log',
with '%{run}' shown as '<run>'.

    rig { gcc, ghdl, make }      gcc/TEST   calls rig.gcc
                                 vhd/TEST   calls rig.ghdl
                                 none/TEST  needs nothing

CHOICES:

held      two directories take their tools from the rig, one needs none: one
          launch, one shutdown; every case is green, so NOTHING IS ASKED of
          what the rig holds; 'hwut.plan' draws the steps.
          MEASURED before (dd7ecfe6): 'gcc --version' and 'ghdl --version'
          asked at the launch, before the first case.
here      a tool of this host with scripts: launched and shut down around the
          cases that need it; nothing is held, so nothing is probed in it.
silent    the rig holds no ghdl: its case RUNS and ends red; then ITS WAY IS
          ASKED FROM THE TOP (intend/80 F-4) -- the rig's 'alive' (it
          stands), then ghdl (no answer): the root is the tool. The case is
          skipped, not booked, the NOTE, exit 4; gcc's case is ok. NO OTHER
          TOOL IS ASKED. MEASURED before F-4 (spec/63 E-42): the rig's own
          probe, ghdl, "and one tool more, gcc (it answers: the rig stands,
          the tool lacks)".
red       gcc's case fails by itself: the rig's 'alive' answers, gcc answers
          -- THE FAILURE IS THE TEST'S: FAIL, booked, exit 1. Nothing more is
          asked.
wrong-probe
          ghdl's PROBE is wrong in the rig, the tool is there, and this host
          has a 'ghdl' too: the run asks nothing, the case runs in the rig and
          is ok, exit 0 -- what no case misses is not said. The play asks
          before it plays: ERROR. (Was 'elsewhere', intend/63 H-42: "what
          does not answer is no source", the case went to this host's ghdl.
          D-61 takes that back: no case is sent on to another source.)
failing   'setup' ends with 3, then 'launch', then the rig's own probe: each
          time both cases are skipped, the reason in the NOTE, exit 4; the
          directory's handler that needs the rig does not run either.
noted     'setup' ends well and says 'NOTE: ...': the cases run, the note
          stands after RESULTS, exit 0; the play says it too.
gone      the rig is lost while its first case runs: the case ends red; its
          way is asked from the top, and THE RIG'S 'alive' DOES NOT ANSWER:
          the root is the holder, NOT FUNCTIONAL, named with what its 'alive'
          said; what waits is skipped unrun (run O-69). No tool is asked.
          MEASURED before F-4: gcc was asked, then ghdl -- "no tool that it
          holds answers any more (gcc, ghdl)".
build-red A BUILD THAT ENDS RED IS ASKED AS A CASE IS (intend/80 F-4, o-5;
          ruled 2026-12-27, 12:19). The rig's make fails. 'dec/TEST': two
          tests DECLARE rig.ghdl, and the rig holds none -- the way of the first
          build is asked: the rig's 'alive' (it stands), make (it answers),
          ghdl (no answer): the root is the tool. That build is closed
          '[UNTESTED]', its case skipped; THE SECOND BUILD IS NOT RUN, its case
          skipped; one NOTE counts both, nothing is booked. 'und/TEST': a
          test declares nothing, the same make fails: every tool on its
          way answers -- THE FAILURE IS THE TEST'S, build and case '[FAIL]'.
          Exit 4. MEASURED before, in the development container on main
          8cf5ac59: both read 'no-build [FAIL]', counted as failures of the
          test, exit 1; nobody was asked, and the second build ran and
          failed as the first.
build     a case that is built takes 'make' from the rig by its call; its
          handler and the case call the rig too. 'make' is the rig's,
          though one stands on this host. 'make' is called where the
          build runs: 'BUILD/<file>', for no Makefile stands beside the test.
play      'hwut.play': where each tool is taken from, the call as it runs; a
          tool that is silent, and a rig that does not start: ERROR, exit 2,
          nothing left standing.
slow      a 'setup' that takes 3 s: 'SETUP:' with the first line that it
          wrote, once, in a run and in a play (spec/63 D-22).
by-hand   'hwut.play' and 'hwut.tools.probe' end what they began: setup,
          launch, shutdown, teardown (D-23). MEASURED before (3e7a8442):
          neither called 'teardown'.
______________________________________________________________________________
"""
import os
import re
import subprocess
import sys
import tempfile

import config                                                     # noqa F401
from hwut.auxiliary.remove_tree import remove_tree                # noqa E402
from hwut.auxiliary.shown_path  import root_masked                # noqa E402
from hwut.services._launch      import face_argv, face_env        # noqa E402
from hwut.support.test_writing.python import fixture_root         # noqa: E402

_RIG = """#! /bin/sh
# rig.sh <word> [<run>] ...: a container, played.
cd "$(dirname "$0")"
echo "$*" >> rig.log
word=$1; run=$2
case $word in
    probe)    test ! -e no-rig || { echo "no rig" >&2; exit 1; } ;;
    setup)    test ! -e no-setup || { echo "disk full" >&2; exit 3; }
              test ! -e slow || { echo "fetching image 'rig'"; sleep 3
                                  echo "fetched"; }
              test ! -e stale || echo "NOTE: nothing new to be had" ;;
    launch)   test ! -e no-launch || { echo "no room" >&2; exit 5; }
              : > "up-$run" ;;
    shutdown) rm "up-$run" ;;
    alive)    test -e "up-$run" && test -d rig \
                  || { echo "the rig is gone" >&2; exit 1; } ;;
    exec)     test -e "up-$run" || { echo "no rig $run" >&2; exit 125; }
              where=$3; program=$4; shift 4
              test -e "rig/$program" || exit 127
              here=$(pwd); cd "$where" && exec sh "$here/rig/$program" "$@" ;;
esac
"""
_TOOLS = """toolbox {
make   { doc: "This host's.", probe: "make", call: "make" }
server { doc: "A server on this host.", probe: "sh"
         setup:    "$( sh %{root}/rig.sh setup )"
         launch:   "$( sh %{root}/rig.sh launch %{run} )"
         shutdown: "$( sh %{root}/rig.sh shutdown %{run} )"
         teardown: "$( sh %{root}/rig.sh teardown )" }
rig    { doc:      "Holds three."
         given     { in: "sh %{root}/rig.sh exec %{run} %{directory}" }
         probe:    "$( sh %{root}/rig.sh probe )"
         setup:    "$( sh %{root}/rig.sh setup )"
         launch:   "$( sh %{root}/rig.sh launch %{run} )"
         alive:    "$( sh %{root}/rig.sh alive %{run} )"
         shutdown: "$( sh %{root}/rig.sh shutdown %{run} )"
         toolbox { gcc  { probe: $"$( {in} gcc --version )",  call: $"{in} gcc" }
                 ghdl { probe: $"$( {in} ghdl --version )", call: $"{in} ghdl" }
                 make { probe: $"$( {in} make --version )", call: $"{in} make" }
         } }
}
"""
_SAY = """echo "%s called with [$*]"\necho "<hwut-end>"\n"""


def _written(root, name, text):
    """RETURN: None. 'text' in the file 'name' below 'root'."""
    path = os.path.join(root, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh: fh.write(text)


def _test(root, directory, name, head, said):
    """RETURN: None. A test with the head 'head', the GOOD 'said'."""
    _written(root, "%s/TEST/%s" % (directory, name),
             '# @hwut { title: "%s"%s }\necho here\necho "<hwut-end>"\n'
             % (name, ", " + head if head else ""))
    _written(root, "%s/TEST/GOOD/%s.txt" % (directory, name),
             said + "\n<hwut-end>\n")


def tree():
    """RETURN: str, the root of a new tree with the rig and its programs, and
    none/TEST."""
    root = tempfile.mkdtemp(prefix="hwut_launched_")
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    fixture_root.write(os.path.join(root, "HWUT_ROOT", "setup.conf"),
                       "hwut {\n    language-setup { sh { extensions: [\".sh\"]\n"
                       "        interpreter: \"$( sh )\" } }\n}\n")
    _written(root, "HWUT_ROOT/toolbox.conf", _TOOLS)
    _written(root, "rig.sh", _RIG)
    for name in ("gcc", "ghdl"):
        _written(root, "rig/" + name, _SAY % name)
    #  THE RIG'S make LEAVES WHAT IT BUILDS, and says that it was the rig's.
    _written(root, "rig/make", 'test "$1" = --version && exit 0\n'
                               'for word; do echo "made in the rig" > "$word"; done\n')
    _test(root, "none", "test-n.sh", "", "here")
    return root


def two(root):
    """RETURN: None. gcc/TEST and vhd/TEST, each calling its tool."""
    _test(root, "gcc", "test-g.sh",
          'execute: "%( rig.gcc x.c )"',
          "gcc called with [x.c]")
    _test(root, "vhd", "test-v.sh",
          'execute: "%( rig.ghdl -r x )"',
          "ghdl called with [-r x]")


def face(root, name, *word_tuple, where="", keep_re=None, slow_f=False):
    """RETURN: None. The face 'name' called in 'where' below 'root', the
    lines that say what happened; then the calls the rig got meanwhile.
    'SETUP: tool ...' is said by a host that is slow: shown where 'slow_f'
    asks for it."""
    log = os.path.join(root, "rig.log")
    if os.path.exists(log): os.remove(log)
    done = subprocess.run(
        face_argv("hwut." + name) + [*word_tuple],
        cwd=os.path.join(root, where), env=face_env(),
        capture_output=True, text=True,
        timeout=600)    # a wall clock stops what never ends: wide
    run_set = set(re.findall(r"\b\d+-[0-9a-f]{8}\b",
                             open(log).read() if os.path.exists(log) else ""))
    def shown(line):
        """RETURN: str, 'line' without what differs from run to run."""
        for run in run_set: line = line.replace(run, "<run>")
        line = root_masked(line, root, "<root>")
        #  A PATH BELOW '<root>' IN A COMMAND SHOWN: with '/', and without
        #  the quotes it gets where it holds a backslash (MEASURED on
        #  Windows: "sh '<root>/rig.sh' exec <run> '<root>\\gcc\\TEST'").
        line = re.sub(r"'(<root>[^' ]*)'", r"\1", line)
        line = re.sub(r"<root>[^ ']*",
                      lambda m: m.group(0).replace("\\", "/"), line)
        line = re.sub(r"\s+\|\|\d+$", "", line)
        return re.sub(r"\d+\.\d+ \[sec\].*$", "<t>", line).rstrip()
    print("$ %shwut.%s %s   [exit %i]"
          % ("(%s) " % where if where else "", name, " ".join(word_tuple),
             done.returncode))
    keep_re = keep_re or r"(END |RESULTS:|NOTE|REFUSED|ERROR|\s+tool |\s+--)"
    for line in (done.stdout + done.stderr).splitlines():
        if re.match(keep_re, line) and "verdicts for" not in line \
           and "REGISTERED" not in line \
           and (slow_f or not line.startswith("SETUP: tool")):
            print("    %s" % shown(line))
    line_list = open(log).read().splitlines() if os.path.exists(log) else []
    #  THE DIRECTORY THAT A CALL IS HANDED is the system's own path: the
    #  rig is a program of that system. Shown here with '/', as hwut shows
    #  every path (intend/59; MEASURED on Windows: '<root>\gcc\TEST').
    print("    the rig was told: %s"
          % ("; ".join(shown(line.replace("\\", "/")) for line in line_list)
             or "nothing"))
    print("    standing after it: %s"
          % (sum(1 for n in os.listdir(root) if n.startswith("up-"))
             or "nothing"))


#  What a play says of the tools.
_PLAY_RE = r"(=+ TOOLS|    [a-z.]+ +from|    \$ |ERROR|REFUSED|SETUP" \
           r"| +=> | +\d+ \| )"
_RUN = ("--plain", "--jobs=1", "--deterministic")


def held(root):
    """RETURN: None. See the head of this file."""
    two(root)
    face(root, "plan")
    face(root, "run", *_RUN)


def red(root):
    """RETURN: None. See the head of this file."""
    two(root)
    _written(root, "gcc/TEST/GOOD/test-g.sh.txt", "another\n<hwut-end>\n")
    face(root, "run", *_RUN)


def wrong_probe(_root):
    """RETURN: None. See the head of this file."""
    root = tree()
    _written(root, "HWUT_ROOT/toolbox.conf",
             _TOOLS.replace("{in} ghdl --version", "{in} ghdl-gone").replace(
                 "toolbox {\n",
                 'toolbox {\nghdl { doc: "This host\'s.", probe: "sh"\n'
                 '       call: "sh %{root}/rig/ghdl" }\n', 1))
    two(root)
    face(root, "run", *_RUN)
    face(root, "play", "--plain", "test-v.sh", where="vhd/TEST",
         keep_re=_PLAY_RE)
    remove_tree(root)


def here(_root):
    """RETURN: None. See the head of this file."""
    root = tree()
    _test(root, "s", "test-s.sh", 'tools: ["server"]', "here")
    face(root, "run", *_RUN)
    remove_tree(root)


def silent(root):
    """RETURN: None. See the head of this file."""
    two(root)
    os.remove(os.path.join(root, "rig", "ghdl"))
    face(root, "run", *_RUN)


def failing(root):
    """RETURN: None. See the head of this file."""
    two(root)
    _written(root, "gcc/TEST/hwut.conf",
             'hwut { on_entry: "%( rig.gcc --entry )" }\n')
    for name in ("no-setup", "no-launch", "no-rig"):
        print("## %s" % name)
        _written(root, name, "")
        face(root, "run", *_RUN)
        os.remove(os.path.join(root, name))


def noted(root):
    """RETURN: None. See the head of this file."""
    two(root)
    _written(root, "stale", "")
    face(root, "run", *_RUN)
    face(root, "play", "--plain", "test-g.sh", where="gcc/TEST",
         keep_re=_PLAY_RE)


def gone(root):
    """RETURN: None. See the head of this file."""
    two(root)
    _written(root, "rig/gcc",
             'test "$1" = --version && exit 0\n'
             'mv "$(dirname "$0")" "$(dirname "$0")-lost"\n'
             'echo lost\nexit 1\n')
    face(root, "run", *_RUN)


def build_red(root):
    """RETURN: None. See the head of this file."""
    os.remove(os.path.join(root, "rig", "ghdl"))
    _written(root, "rig/make", 'test "$1" = --version && exit 0\n'
                               'echo "make: cannot make $*" >&2\nexit 2\n')
    head = 'build { framework: "make", target: "%.exe" }, ' \
           'execute: "%( rig.make ./%.exe )"'
    for name in ("test-d.sh", "test-e.sh"):
        _test(root, "dec", name, 'tools: ["rig.ghdl"], ' + head, "here")
    _test(root, "und", "test-u.sh", head, "here")
    face(root, "run", *_RUN)


def build(_root):
    """RETURN: None. See the head of this file."""
    root = tree()
    _test(root, "gcc", "test-b.sh",
          'build { framework: "make", target: "%.exe" }, '
          'execute: "%( rig.gcc ./%.exe )"',
          "gcc called with [./test-b.exe]")
    _written(root, "gcc/TEST/hwut.conf",
             'hwut { on_entry: "%( rig.make helper.exe )" }\n')
    face(root, "run", *_RUN)
    for name in ("BUILD/test-b.sh/test-b.exe", "helper.exe"):
        print("    gcc/TEST/%s: %s" % (name, open(os.path.join(
            root, "gcc", "TEST", name)).read().strip()))
    remove_tree(root)


def play(root):
    """RETURN: None. See the head of this file."""
    two(root)
    face(root, "play", "--plain", "test-g.sh", where="gcc/TEST",
         keep_re=_PLAY_RE)
    os.remove(os.path.join(root, "rig", "ghdl"))
    face(root, "play", "--plain", "test-v.sh", where="vhd/TEST",
         keep_re=_PLAY_RE)
    _written(root, "no-launch", "")
    face(root, "play", "--plain", "test-g.sh", where="gcc/TEST",
         keep_re=_PLAY_RE)


def slow(root):
    """RETURN: None. See the head of this file."""
    two(root)
    _written(root, "slow", "")
    face(root, "run", *_RUN, keep_re=r"(SETUP|RESULTS)", slow_f=True)
    face(root, "play", "--plain", "test-g.sh", where="gcc/TEST",
         keep_re=_PLAY_RE, slow_f=True)


def by_hand(_root):
    """RETURN: None. See the head of this file."""
    root = tree()
    _test(root, "s", "test-s.sh", 'tools: ["server"]', "here")
    face(root, "play", "--plain", "test-s.sh", where="s/TEST",
         keep_re=_PLAY_RE)
    remove_tree(root)
    root = tree()
    _written(root, "HWUT_ROOT/toolbox.conf", _TOOLS.replace(
        "shutdown %{run} )\"\n         toolbox", "shutdown %{run} )\"\n"
        "         teardown: \"$( sh %{root}/rig.sh teardown )\"\n"
        "         toolbox"))
    face(root, "tools.probe", "rig.gcc", keep_re=r".*(rig|gcc)")
    remove_tree(root)


if __name__ == "__main__":
    ROOT = tree()
    try:
        {"held": held, "here": here, "silent": silent,
         "red": red, "wrong-probe": wrong_probe, "failing": failing, "noted": noted,
         "gone": gone, "build": build, "build-red": build_red,
         "play": play,
         "slow": slow, "by-hand": by_hand}[sys.argv[1]](ROOT)
    finally:
        remove_tree(ROOT, ignore_errors=True)
    print("<hwut-end>")
