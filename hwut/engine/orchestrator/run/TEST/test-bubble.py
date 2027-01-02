#! /usr/bin/env python3
#
# @hwut {
#     title:      "Which bubble runs where: S, Q(B), F(B) decided before the first event"
#     choices {
#         local     { requirements: ["engine.orchestrator.run.bubble_decided", "engine.orchestrator.run.bubble_inner_decided_alone"] }
#         refused   { requirements: ["engine.orchestrator.run.bubble_refused"] }
#         first     { requirements: ["engine.orchestrator.run.bubble_decided"] }
#         below     { requirements: ["engine.orchestrator.run.bubble_decided"] }
#         header    { requirements: ["engine.orchestrator.run.bubble_decided"] }
#         excluded  { requirements: ["engine.orchestrator.run.bubble_decided", "engine.orchestrator.run.bubble_not_run_untouched"] }
#         toolbox   { requirements: ["engine.orchestrator.run.bubble_decided"] }
#         gone      { requirements: ["engine.orchestrator.run.bubble_decided"] }
#         untouched { requirements: ["engine.orchestrator.run.bubble_not_run_untouched"] }
#         stream    { requirements: ["engine.orchestrator.run.bubble_handed_run_there"] }
#         sigterm   { requirements: ["engine.orchestrator.run.bubble_handed_ended"] }
#         play      { requirements: ["engine.orchestrator.run.bubble_play_decided"] }
#         probe     { requirements: ["engine.orchestrator.run.bubble_local_probed"] }
#         label     { requirements: ["engine.orchestrator.run.bubble_decided"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*"] }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: a tree of five test directories; its 'HWUT_ROOT/toolbox.conf' has
iverilog at this machine and the place 'linux', a container that holds
iverilog and ghdl -- and what a wish comes to on it: which directory is
entered, where each tool comes from, what is launched. EVERY APPLICATION
RUNS HERE; a tool the container holds is reached by its call,
'%( linux.ghdl ... )' (spec/63 section 6; intend/85 law 27). In 'excluded',
'toolbox', 'gone', 'stream' and 'sigterm' both/ calls the container's iverilog,
in the others that of this machine.

Without a word everything runs; '--toolbox <path>' wants the tests that require
it, '--exclude-toolbox <path>' does not want them (intend/85 law 34;
MEASURED BEFORE S-14: they chose the toolboxes that a run took, and 'local'
was one of them). MEASURED BEFORE S-1c: the same page with
'platform: [...]', 'requires:' and '-p', the tools reached through stand-ins
first on the application's PATH.

local      '--exclude-toolbox linux': '.', none/, both/ run here; linux/ and
           linux/inner/ (it inherits ghdl; intend/45 R-4) require what is
           not wanted: outside the wish, no line, not counted
           (platforms P-6, ruled 2026-12-01; MEASURED before: 'not-run
           ... available', '2 directories not run').
refused    REFUSED, named: 'toolboxes', gone, in a hwut.conf below the root;
           at the call, nothing explored: a tool that 'HWUT_ROOT/toolbox.conf'
           does not define (o-52).
first      '--toolbox <path>' WANTS WHAT REQUIRES IT (intend/85 laws 34, 35):
           a tool; a namespace, anything in it; several are a union; beside
           its opposite. A path that names nothing is refused, and what
           stands there is said; 'local' is a host, the word named.
below      a 'hwut.conf' below none/ requires ghdl, which 'local' does
           not announce: that directory is decided on its own (intend/45
           R-4) -- for linux, not wanted: outside the wish, silent
           (P-6); its sibling runs.
header     THE PLATFORM OF A TEST APPLICATION (spec/50 section 3, D-4;
           U-72; plan/50 PF-2, rulings of 2026-12-08: (a), D-4 struck;
           plan P-25). One application's header requires ghdl
           (test-g.sh), another's iverilog (test-h.sh, two choices);
           their directory requires nothing and runs on 'local'.
           linux not wanted -- test-g.sh is outside the wish, silent
           (P-6); test-h.sh runs: 'local' announces iverilog.
           no word, linux/ left out -- test-g.sh runs HERE, on
           'linux': its tools from the toolbox; its directory's other
           applications on 'local' (plan/50 PF-C; MEASURED before:
           refused, 'one directory on two platforms is not run yet').
           'hwut.play' of test-g.sh, linux not wanted: outside the
           wish, nothing played, exit 3.
           MEASURED before (07afff0 + bundle 19): 'requires ghdl; local
           does not hold it' for an application and for a choice
           alike.
excluded   '--toolbox linux', a podman stand-in
           first on PATH answering 1 -- the image absent, no recipe:
           planned all the same, linux's CHECK decides in the run (run
           O-59: REFUSED before, 'PLATFORM missing: linux'). A recipe
           standing: the CHECK passes, the plan stands; the SETUP is a
           task of the run (spec/50 section 4; plan/50 PF-3) -- 'hwut.run':
           the image not made, linux's three cases
           SKIPPED, not booked, no line (ruled 2026-12-08 (a), as NOT
           FUNCTIONAL); local's cases run; RESULTS '2 ok, 0 fail, 3
           untested'; the NOTE after it counts them and names the log; exit
           4, INCOMPLETE (spec/50 D-9). MEASURED before (07afff0 +
           bundle 22): 'PLATFORM missing: linux -- image build failed',
           the run refused; (bundle 25): the two cases red, booked, exit
           1.
toolbox    the same, the stand-in answering 0 -- the image stands:
           linux/, linux/inner/ and both/ RUN HERE, their applications on
           'linux'; the platform set up (PREPARED), the programs of its
           tools named -- each a stand-in when it launches.
label      linux not reachable, a label asked: a
           directory of which the label selects no run does not need
           its platform. 'HWUT_ROOT/labels.txt' naming test-b.sh: '-l
           on_linux' plans test-b.sh on linux; '-l "NOT on_linux"'
           plans linux/inner's test-c.sh on it -- no book, no labelled
           run, a run without a label answers 'NOT'. Naming test-c.sh as
           well: '-l "NOT on_linux"' planned without linux. Nothing is
           refused for linux not reachable: its CHECK decides in the run
           (run O-59; REFUSED before). 'hwut.help': the TOOLBOX part -- why,
           the two directories, '--exclude-toolbox', the anti-label's
           command (ruled 2026-11-27, platforms PL-3).
untouched  'hwut.run' itself, with each word: the stream's 'not-run' lines, the
           RESULTS, and every file below a bubble not run -- the same
           before and after: no book, no 'TMP/', no 'OUT/' (ruling 21).
           No platform word, linux not reachable: linux's cases skipped,
           exit 4, nothing written below any bubble (run O-59; REFUSED
           before).

stream     the toolbox, real: a 'podman' that is this machine -- 'run
           -d' starts nothing and is noted, 'exec -w <dir> <c> <prog>'
           runs <prog> of its own tool directory in <dir>, 'rm -f' is
           noted. 'hwut.run --toolbox linux': every case ok,
           test-b.sh's 'ghdl' answered from the toolbox in its own
           directory; the container started ONCE, removed ONCE, its
           stand-ins gone after the run.
sigterm    the run ended by SIGTERM while a tool sleeps in the
           container: the run ends (128 + 15), the container removed on
           the way out, the tool's process gone (E-55).
play       'hwut.play' decides its directory as 'hwut.run' does
           (ruled 2026-11-03, "yes to play"): in linux/TEST with
           '--exclude-toolbox linux', not run -- the NOTE, EMPTY;
           without a platform word, and with '--toolbox linux',
           played HERE with the toolbox -- the container started and
           removed around the play; in both/TEST with '-p local -p
           linux', played here on 'local', whose tool it needs; in none/TEST, as ever.
gone       THE CONTAINER DIES DURING THE RUN (spec/50 section 6; plan/50
           PF-4b; ruled 2026-12-08: "(b), the others skipped without an
           entry in the book"). '--deterministic
           --toolbox linux': test-d.sh ok; test-b.sh's tool kills the
           container and fails; asked BEFORE that case is booked
           (intend/56 o-1, ruled 2026-12-16 (b2); run O-69), the
           container is gone: test-b.sh closed 'END ... [UNTESTED]', no
           book row; test-c.sh, still waiting, SKIPPED -- no line, no book
           row; RESULTS '1 ok, 0 fail, 2 untested', exit 4 (INCOMPLETE);
           after RESULTS the NOTE 'toolbox 'linux' NOT FUNCTIONAL
           (active): container ... is gone; 2 case(s) skipped, not
           booked'; the container removed at the end all the same.
           MEASURED before (07afff0 + bundle 24): test-c.sh ran on, its
           tool failing in turn -- each case red for itself.
           MEASURED before (5f28917): asked after the booking --
           test-b.sh '[FAIL]', its row in the book, '1 ok, 1 fail,
           1 untested'.
probe      the declaration is the contract (intend/45 R-5, amending
           E-226, 2026-11-15): 'HWUT_ROOT/toolbox.conf' gives iverilog 'probe:
           hwut-bubble-probe'. Not on PATH: both/ and a directory below
           none/ requiring iverilog run here as declared, their cases
           SKIPPED, never booked -- "'iverilog' is not here", the
           program named; the machine's, not the test's (ruled
           2026-12-10, run O-55; before: FAIL, counted). A stand-in first on PATH: they run. ghdl has
           no 'probe:' line: linux/ keeps its words. MEASURED before
           (4e03ee5, the author's machine): 'local' declaring iverilog
           without it installed -- 'build failed', 10 cases 'unexpected
           stderr'.

EXPLORED counts the walk's own 'explore' per test directory: every one is
read, for the wish is asked of each case, as '--glob' is (intend/85 law 35);
one is not PLANNED where none of its cases is inside the wish.
______________________________________________________________________________
"""
import os
import re
import subprocess
import sys
import tempfile
import config                                                     # noqa F401
from   config import HwutRunner                                   # noqa E402
from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.engine.orchestrator.exploration import tree_explorer   # noqa E402
from hwut.engine.orchestrator.plan.wish import parse_wish        # noqa E402
from hwut.engine.orchestrator.run.orchestrate import orchestrate  # noqa E402
from hwut.engine.orchestrator.exploration.task_list import \
                                              SelectionError      # noqa E402
from hwut.support.test_writing.python import fixture_root   # noqa: E402
from hwut.support.test_writing.python import stand_in       # noqa: E402
from hwut.auxiliary.shown_path import root_masked  # noqa E402

#  WHAT THE TOOLS ARE: 'linux' is a container through the 'podman' of the page;
#  'iverilog' stands on this host too.
TOOLS = """toolbox {
iverilog { doc: "On this host.", probe: "sh", call: "sh %{root}/say.sh" }
linux    { doc: "The container."
           given     { in: "podman exec -i -w %{directory} hwut-linux-%{run}" }
           probe:    "podman"
           setup:    "$( podman build -t cage . )"
           launch:   "$( podman run -d --name hwut-linux-%{run} cage )"
           alive:    "$( podman exec hwut-linux-%{run} true )"
           shutdown: "$( podman rm -f hwut-linux-%{run} )"
           toolbox { iverilog { probe: $"$( {in} iverilog --version )"
                              call:  $"{in} iverilog" }
                   ghdl     { probe: $"$( {in} ghdl --version )"
                              call:  $"{in} ghdl" } } }
}
"""
BIN   = os.path.join(config.HWUT_DIRECTORY, "bin")


def seconds_cut(line):
    """RETURN: str, 'line' without the seconds a RESULTS line ends in --
    the machine's, never the page's."""
    return re.sub(r", [0-9.]+ \[sec\].*$", "", line)


#  WHAT A TEST CALLS, by its name; the others are shell scripts.
CALL_DB = {"test-b.sh": "linux.ghdl", "test-c.sh": "linux.ghdl",
           "test-d.sh": "iverilog", "test-g.sh": "linux.ghdl"}


#  THE SAME PROGRAM, IN THE CONTAINER.
IN_LINUX = "linux.iverilog"


def called(name):
    """RETURN: (str, str), what the head of the test 'name' says beside its
    title, and what its GOOD holds beside its name."""
    tool = CALL_DB.get(name)
    if tool is None: return "", ""
    return ', execute: "%%( %s %s )"' % (tool, name), \
           "ghdl in TEST\n" if tool == "linux.ghdl" else ""


def tree(none_text="", both="iverilog"):
    """RETURN: str, the root of a new tree as the PURPOSE draws it --
    'none_text' what the 'hwut.conf' of none/ says, 'both' the tool that
    both/ needs and calls: 'iverilog' of this machine, or IN_LINUX."""
    root = tempfile.mkdtemp(prefix="hwut_bubble_")
    conf_db = {"": "",
               "none/": none_text,
               "linux/": 'tools: ["linux.ghdl"]',
               "linux/inner/": "",
               "both/": 'tools: ["%s"]' % both}
    test_db = {"TEST": "test-top.sh", "none/TEST": "test-a.sh",
               "linux/TEST": "test-b.sh", "linux/inner/TEST": "test-c.sh",
               "both/TEST": "test-d.sh"}
    for where, text in conf_db.items():
        #  ONE ROOT, hwut.conf BELOW IT (intend/45 R-1, R-4).
        os.makedirs(os.path.join(root, where), exist_ok=True)
        name = "HWUT_ROOT/setup.conf" if where == "" else "hwut.conf"
        os.makedirs(os.path.dirname(os.path.join(root, where, name)), exist_ok=True)
        body = "hwut {\n    %s\n}\n" % text
        with open(os.path.join(root, where, name), "w") as fh:
            fh.write(fixture_root.text_of(body) if where == "" else body)
    with open(os.path.join(root, "HWUT_ROOT", "toolbox.conf"), "w") as fh:
        fh.write(TOOLS)
    with open(os.path.join(root, "say.sh"), "w") as fh:
        fh.write('echo "$1"\necho "<hwut-end>"\n')
    for where, name in test_db.items():
        os.makedirs(os.path.join(root, where, "GOOD"))
        path = os.path.join(root, where, name)
        #  A TOOL IN THE CONTAINER IS REACHED BY ITS CALL (spec/63 section 6).
        head, said = called(name)
        if name == "test-d.sh": head = head.replace("iverilog", both)
        with open(path, "w") as fh:
            fh.write('#! /bin/sh\n# @hwut { title: "%s"%s }\necho %s\n'
                     'echo "<hwut-end>"\n' % (name, head, name))
        os.chmod(path, 0o755)
        with open(os.path.join(root, where, "GOOD", name + ".txt"), "w") as fh:
            fh.write("%s\n%s<hwut-end>\n" % (name, said))
    return root


class Counted:
    """The walk's 'explore', counted per directory, then done as ever."""

    def __init__(self, root):
        """RETURN: None. Counts kept per directory relative to 'root'."""
        self.root, self.count_db = root, {}
        self.original = tree_explorer.explore

    def __call__(self, directory, *argument_list, **argument_db):
        """RETURN: what 'explore' returns; the call counted."""
        name = os.path.relpath(directory, self.root).replace(os.sep, "/")
        self.count_db[name] = self.count_db.get(name, 0) + 1
        return self.original(directory, *argument_list, **argument_db)


def decided(root, argv, path=None, label_view=None):
    """
    RETURN: None. 'orchestrate' over 'root' for the wish 'argv' (PATH set
            to 'path' where given): each bubble not run, the directories
            planned, and per test directory how often it was explored --
            or the refusal.
    """
    print("$ %s" % (" ".join(argv) or "(no toolbox named)"))
    wish, _ = parse_wish(argv, platform_f=True)
    counted = Counted(root)
    tree_explorer.explore = counted
    old_path = os.environ["PATH"]
    if path is not None: os.environ["PATH"] = path
    try:
        tree_plan = orchestrate(root, wish, label_view=label_view)
    except SelectionError as error:
        print("    REFUSED: %s"
              % re.sub(r"\S*/hwut_bubble_\w+", "<root>",
                       root_masked(str(error), root, "<root>")))
        print("    EXPLORED: %s" % (sorted(counted.count_db) or "nothing"))
        return
    finally:
        tree_explorer.explore = counted.original
        os.environ["PATH"] = old_path
    for decision in tree_plan.not_run_tuple:
        print("    not-run  %-14s %-10s %-9s %s"
              % (decision.name, decision.platform or "''", decision.reason,
                 root_masked(decision.text, root, "<root>")))
    for platform in tree_plan.platform_tuple:
        print("    launch   %-10s %-9s of toolbox %s, asked for %s"
              % (platform.name, platform.stage.name, platform.toolbox,
                 ", ".join(platform.asked_tuple)))
    for entry in tree_plan:
        for node in entry.plan:
            if node.kind.name == "TEST" and node.platform not in (None,
                                                                  "local"):
                print("    on %-6s %s %s" % (node.platform, entry.directory,
                                             node.name()))
    print("    PLANNED: %s" % ", ".join(e.directory for e in tree_plan))
    for name in ("TEST", "none/TEST", "linux/TEST", "linux/inner/TEST",
                 "both/TEST"):
        print("    EXPLORED %-18s %i" % (name, counted.count_db.get(name, 0)))
    for line in tree_plan.warning_tuple: print("    %s" % line)
    #  A PLATFORM LACKING WHAT IT DECLARES (intend/45 R-5; run O-55): the
    #  cases skipped, never booked, with the reason.
    from hwut.engine.orchestrator.plan.place import CNoPlaceText
    for entry in tree_plan:
        for name, reason in entry.refused_tuple:
            if isinstance(reason, CNoPlaceText):
                print("    SKIP     %s %s -- %s" % (entry.directory, name,
                                                     reason))


def podman_bin(status):
    """
    RETURN: str, a new directory holding a 'podman' stand-in that answers
            'status' to every call: 0, the image stands; 1, it does not
            -- and the tree holds no recipe, so the platform cannot be
            reached. Put FIRST on PATH, it is found before any engine the
            machine has; PATH is never narrowed (E-197).
    """
    directory = tempfile.mkdtemp(prefix="hwut_bubble_bin_")
    stand_in.program(directory, "podman", exit_status=status)
    return directory


def first_on_path(directory):
    """RETURN: str, PATH with 'directory' put first."""
    return directory + os.pathsep + os.environ["PATH"]


def test_local():
    """RETURN: None. What requires the container is not wanted."""
    root = tree()
    try:
        decided(root, ["--exclude-toolbox", "linux"])
    finally:
        remove_tree(root)
    print("SUCCESS: decided, the inner bubble of a bubble not run run here.")


def test_refused():
    """RETURN: None. Confs refused at the start."""
    root = tree(none_text='toolboxes { local: ["iverilog"] }')
    try:
        decided(root, [])
    finally:
        remove_tree(root)
    root = tree()
    try:
        with open(os.path.join(root, "HWUT_ROOT/toolbox.conf"), "w") as fh:
            fh.write('toolbox { iverilog { doc: "Icarus Verilog.", '
                     'probe: "sh" } }\n')
        decided(root, [])
    finally:
        remove_tree(root)
    print("SUCCESS: refused at the call, every such conf named.")


def test_first():
    """RETURN: None. '--toolbox <path>': what requires it."""
    bin_dir = podman_bin(0)          # the image stands: linux/ on linux
    root = tree()
    try:
        for word_list in (["--toolbox", "iverilog", "--toolbox", "linux"],
                          ["--toolbox", "linux.ghdl"],
                          ["--exclude-toolbox", "linux.iverilog"],
                          ["--toolbox", "linux", "--exclude-toolbox",
                           "linux.ghdl"],
                          ["--toolbox", "ghdl"], ["--exclude-toolbox", "xyz"],
                          ["--toolbox", "local"]):
            decided(root, word_list, first_on_path(bin_dir))
    finally:
        remove_tree(root); remove_tree(bin_dir)
    print("SUCCESS: a word narrows, and orders nothing.")


def test_below():
    """RETURN: None. A directory requiring more than its platform holds."""
    root = tree()
    try:
        for where in ("none/deep", "none/shallow"):
            os.makedirs(os.path.join(root, where, "TEST", "GOOD"))
            path = os.path.join(root, where, "TEST", "test-e.sh")
            with open(path, "w") as fh:
                fh.write('#! /bin/sh\n# @hwut { title: "E" }\n'
                         'echo e\necho "<hwut-end>"\n')
            os.chmod(path, 0o755)
        with open(os.path.join(root, "none/deep/hwut.conf"), "w") as fh:
            fh.write('hwut { tools: ["linux.ghdl"] }\n')
        decided(root, ["--exclude-toolbox", "linux"])
    finally:
        remove_tree(root)
    print("SUCCESS: the directory not entered, its sibling run.")


def test_header():
    """RETURN: None. A test's header requiring a tool."""
    root, bin_dir = tree(), here_podman_bin()
    environment = dict(os.environ, PATH=first_on_path(bin_dir),
                       PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY))
    try:
        where = os.path.join(root, "none", "TEST")
        for name, header, good in (
                ("test-g.sh", 'title: "G"'
                              + called("test-g.sh")[0],
                 "test-g.sh\nghdl in TEST"),
                ("test-h.sh", 'title: "H", tools: ["iverilog"], '
                              'choices: ["one", "two"]',
                 None)):
            path = os.path.join(where, name)
            with open(path, "w") as fh:
                fh.write('#! /bin/sh\n# @hwut { %s }\necho "${1:-g}"\n'
                         'echo "<hwut-end>"\n' % header)
            os.chmod(path, 0o755)
            for stem in ([name] if good else
                         ["%s--one" % name, "%s--two" % name]):
                with open(os.path.join(where, "GOOD", stem + ".txt"),
                          "w") as fh:
                    fh.write("%s\n<hwut-end>\n"
                             % (good or stem.rsplit("--", 1)[1]))
        #  linux NOT WANTED: what requires it is outside the wish -- not
        #  refused, not counted (P-6, 2026-12-01).
        #  NO WORD, linux's directory left out: test-g.sh runs HERE,
        #  on 'linux' -- its tool from the toolbox (plan/50 PF-C).
        for word_list in (["--exclude-toolbox", "linux"],
                          ["--exclude-dir", "linux"]):
            done = subprocess.run([sys.executable, "-m", "hwut.services.run",
                                   "--plain", "--jobs=1"] + word_list,
                                  cwd=root, env=environment,
                                  stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True)
            print("$ hwut.run %s   [exit %i]"
                  % (" ".join(word_list), done.returncode))
            show_f = False
            for line in done.stdout.splitlines():
                if line.startswith("REFUSED") or "test-g.sh" in line:
                    show_f = True
                if (show_f or line.startswith("RESULTS")) and line.strip() \
                   and not line.startswith("="):
                    print("    %s"
                          % seconds_cut(root_masked(line, root, "<root>")))
                if line.startswith("RESULTS") or "test-g.sh" in line:
                    show_f = False
            print("    the container was asked: %s"
                  % ("; ".join(calls_of(bin_dir)) or "nothing"))
        done = subprocess.run([sys.executable, "-m",
                               "hwut.services.lib.run.play", "--plain",
                               "--exclude-toolbox", "linux",
                               "test-g.sh"], cwd=where,
                              env=environment, capture_output=True,
                              text=True)
        print("$ (none/TEST) hwut.play --exclude-toolbox linux test-g.sh   "
              "[exit %i]" % done.returncode)
        for line in (done.stdout + done.stderr).splitlines():
            print("    %s" % root_masked(line, root, "<root>"))
    finally:
        remove_tree(root); remove_tree(bin_dir)
    print("SUCCESS: outside the wish silent; an application on another "
          "platform than its directory's runs here with its toolbox.")


def test_excluded():
    """RETURN: None. What requires the container, the image absent: no recipe, then a
    recipe from which no image is made."""
    root, bin_dir = tree(both=IN_LINUX), podman_bin(1)
    try:
        decided(root, ["--toolbox", "linux"],
                first_on_path(bin_dir))
        with open(os.path.join(root, "Containerfile"), "w") as fh:
            fh.write("FROM nowhere\n")
        decided(root, ["--toolbox", "linux"],
                first_on_path(bin_dir))
        #  THE CHECK PASSED, THE SETUP FAILS -- in the run (spec/50
        #  section 4; ruled 2026-12-05 (a)): linux's cases red, local's run.
        environment = dict(os.environ, PATH=first_on_path(bin_dir),
                           PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY))
        done = subprocess.run([sys.executable, "-m", "hwut.services.run",
                               "--plain", "--jobs=1"], cwd=root, env=environment,
                              stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True)
        print("$ hwut.run   [exit %i]" % done.returncode)
        for line in done.stdout.splitlines():
            if line.startswith(("BUILDING", "ERROR", "SKIP", "END",
                                "RESULTS")) \
               or "toolbox 'linux'" in line or "<- " in line \
               or line.startswith("      See "):
                line = re.sub(r"\S*hwut_bubble_\w+", "<root>",
                              root_masked(line, root, "<root>"))
                print("    %s" % seconds_cut(re.sub(r"\s*\|\|\d+$", "",
                                                    line)))
    finally:
        remove_tree(root); remove_tree(bin_dir)
    print("SUCCESS: a platform not available refused before the run; one "
          "whose setup fails leaves its cases skipped, unbooked, the others "
          "run.")


def test_toolbox():
    """RETURN: None. What requires the container, the image stands."""
    root, bin_dir = tree(both=IN_LINUX), podman_bin(0)
    try:
        decided(root, ["--toolbox", "linux"],
                first_on_path(bin_dir))
    finally:
        remove_tree(root); remove_tree(bin_dir)
    print("SUCCESS: run here, the applications' tools from linux.")


def listing(root, below_tuple):
    """RETURN: list of str, every file below the directories 'below_tuple'
    of 'root', relative, sorted -- a bubble's inner bubble left out."""
    found = []
    for below in below_tuple:
        for here, name_list, file_list in os.walk(os.path.join(root, below)):
            name_list[:] = sorted(n for n in name_list if n != "inner")
            for name in file_list:
                found.append(os.path.relpath(os.path.join(here, name), root))
    return sorted(found)


def test_untouched():
    """RETURN: None. 'hwut.run' itself: nothing of a bubble not run."""
    root, bin_dir = tree(), podman_bin(1)
    environment = dict(os.environ, PATH=first_on_path(bin_dir),
                       PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY))
    try:
        for argv, below_tuple in ((["--exclude-toolbox", "linux"], ("linux",)),
                                  ([], ("TEST", "none", "linux", "both")),
                                  (["--toolbox", "linux"],
                                   ("TEST", "none", "linux", "both"))):
            before = listing(root, below_tuple)
            done = subprocess.run([sys.executable, "-m", "hwut.services.run",
                                   "--plain", "--jobs=1"] + argv, cwd=root,
                                  env=environment, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT,
                                  text=True)
            print("$ hwut.run %s   [exit %i]"
                  % (" ".join(argv) or "(no toolbox named)", done.returncode))
            for line in done.stdout.splitlines():
                if line.startswith(("NOTE  ", "RESULTS", "    (no directory",
                                    "REFUSED", "         =>")):
                    print("    %s" % seconds_cut(root_masked(line, root, "<root>")))
            after = listing(root, below_tuple)
            print("    below %s: %i file(s) before, %i after%s"
                  % (", ".join(below_tuple), len(before), len(after),
                     "" if before == after
                     else "  -- NEW: %s" % sorted(set(after) - set(before))))
    finally:
        remove_tree(root); remove_tree(bin_dir)
    print("SUCCESS: a bubble not run leaves no trace.")


_HERE_PODMAN = """# A CONTAINER THAT IS THIS MACHINE (plan/50 PF-C): 'build' makes nothing;
# 'run -d' and 'rm -f' are noted; 'exec ... -w <dir> <container> <prog>'
# runs <prog> of the tool directory beside this file, in <dir>.
import os, sys
here = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[1:]
if argv[0] == "build": sys.exit(0)
dead = os.path.join(here, "dead")
def note(text):
    with open(os.path.join(here, "calls.txt"), "a") as fh: fh.write(text + "\\n")
if argv[0] == "run":
    note("run -d --name " + argv[argv.index("--name") + 1])
    print("c0ffee"); sys.exit(0)
if argv[:2] == ["rm", "-f"]:
    note("rm -f " + argv[2]); sys.exit(0)
if argv[0] == "exec":
    i, cwd = 1, None
    while argv[i].startswith("-"):
        if argv[i] == "-w": cwd = argv[i + 1]; i += 2; continue
        i += 1
    command = argv[i + 1:]
    if command == ["true"]:                 # 'alive': does it stand?
        sys.exit(1 if os.path.exists(dead) else 0)
    if command[-1] == "--version":          # a probe
        sys.exit(1 if os.path.exists(dead)
                 or not os.path.exists(os.path.join(here, "tools", command[0]))
                 else 0)
    note("exec in %%s: %%s" %% (os.path.basename(cwd), " ".join(command)))
    os.chdir(cwd)
%s
    tool = os.path.join(here, "tools", command[0])
    if os.name == "nt":                     # no exec of a script there
        import subprocess
        sys.exit(subprocess.call(["sh", tool] + command[1:]))
    os.execv(tool, command)
sys.exit(9)
"""


def here_podman_bin(before=""):
    """
    RETURN: str, a new directory holding the 'podman' that is this machine
            and, in 'tools/', what its containers hold: 'iverilog' says its
            argument, 'ghdl' besides 'ghdl in <its working directory's
            name>'. 'before' is a line
            of Python (indented four) run before a tool is executed.
    """
    directory = tempfile.mkdtemp(prefix="hwut_bubble_here_")
    stand_in.python_program(directory, "podman", _HERE_PODMAN % before)
    os.makedirs(os.path.join(directory, "tools"))
    for name, more in (("ghdl", 'echo "ghdl in $(basename "$PWD")"\n'),
                       ("iverilog", "")):
        tool = os.path.join(directory, "tools", name)
        with open(tool, "w") as fh:
            fh.write('#! /bin/sh\necho "$1"\n%secho "<hwut-end>"\n' % more)
        os.chmod(tool, 0o755)
    return directory


def test_gone():
    """RETURN: None. The container dies under a case: that case and the
    others skipped, unbooked; one NOTE."""
    root = tree(both=IN_LINUX)
    bin_dir = here_podman_bin("    if command[0] == 'ghdl':\n"
                              "        open(os.path.join(here, 'dead'), "
                              "'w').close(); sys.exit(1)")
    environment = dict(os.environ, PATH=first_on_path(bin_dir),
                       PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY))
    try:
        done = subprocess.run([sys.executable, "-m", "hwut.services.run",
                               "--plain", "--jobs=1", "--deterministic",
                               "--toolbox", "linux"],
                              cwd=root, env=environment,
                              stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True)
        book_db = {}
        for where in ("both/TEST", "linux/TEST", "linux/inner/TEST"):
            path = os.path.join(root, where, "BOOK", "book.csv")
            book_db[where] = sorted(
                line.split(";")[0] for line in
                (open(path).read().splitlines()[1:]
                 if os.path.exists(path) else ())
                if line.strip() and line.split(";")[0] not in ("", "test"))
        call_list = calls_of(bin_dir)
    finally:
        remove_tree(root); remove_tree(bin_dir)
    print("$ hwut.run --deterministic --toolbox linux   [exit %i]"
          % done.returncode)
    for line in done.stdout.splitlines():
        if line.startswith(("END", "RESULTS", "NOTE:")) \
           or line.startswith("      See"):
            line = re.sub(r"hwut-linux-\d+-[0-9a-f]+", "hwut-linux-<run>", line)
            print("    %s" % seconds_cut(re.sub(r"\s*\|\|\d+$", "", line)))
    print("the books' rows:")
    for where, row_list in book_db.items():
        print("    %-18s %s" % (where, row_list or "none"))
    print("the container was last asked: %s" % call_list[-1])
    ok_f = done.returncode == 4 and book_db["linux/inner/TEST"] == [] \
           and book_db["linux/TEST"] == [] \
           and "2 untested" in done.stdout and "NOT FUNCTIONAL" in done.stdout \
           and call_list[-1].startswith("rm -f ")
    print("%s: the platform gone, its waiting cases skipped and unbooked, "
          "said once." % ("SUCCESS" if ok_f else "FAILURE"))


def calls_of(bin_dir):
    """RETURN: list of str, what the 'podman' of 'bin_dir' was asked, the
    process number in a container's name cut."""
    path = os.path.join(bin_dir, "calls.txt")
    if not os.path.exists(path): return []
    with open(path) as fh:
        return [re.sub(r"hwut-(\w+)-\d+-[0-9a-f]+", r"hwut-\1-<run>", line.rstrip())
                for line in fh]


def run_with_events(where, argv, environment):
    """
    RETURN: (int, list of dict, str), 'hwut.run' in 'where' with 'argv':
            its exit status, its events (read back from '--events'), its
            RESULTS line without the seconds.
    """
    from hwut.engine.protocol.line import event_of
    event_path = os.path.join(tempfile.mkdtemp(prefix="hwut_bubble_ev_"),
                              "events.txt")
    done = subprocess.run([sys.executable, "-m", "hwut.services.run",
                           "--plain", "--jobs=1", "--events", event_path]
                          + argv, cwd=where, env=environment,
                          stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True)
    with open(event_path) as fh:
        event_list = [event_of(line) for line in fh if line.strip()]
    remove_tree(os.path.dirname(event_path))
    results = [line for line in done.stdout.splitlines()
               if line.startswith("RESULTS")]
    return done.returncode, event_list, \
           (seconds_cut(results[0]) if results else "(no RESULTS)")


def verdict_list(event_list):
    """RETURN: list of str, '<directory> <node> <verdict>' per
    'run-ended' of 'event_list', sorted."""
    return sorted("%s %s %s" % (item["directory"], item["task"],
                                item["verdict"])
                  for item in event_list if item["kind"] == "run-ended")


def test_stream():
    """RETURN: None. The toolbox, real: the applications here, their tool
    in the container."""
    root, bin_dir = tree(both=IN_LINUX), here_podman_bin()
    environment = dict(os.environ, PATH=first_on_path(bin_dir),
                       PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY))
    try:
        code, event_list, results = run_with_events(
            root, ["--toolbox", "linux"], environment)
        call_list = calls_of(bin_dir)
        left = [c for c in call_list[1:] if c.startswith("run ")]
    finally:
        remove_tree(root); remove_tree(bin_dir)
    verdict = verdict_list(event_list)
    print("$ hwut.run --toolbox linux   [exit %i] %s"
          % (code, results))
    for line in verdict: print("    %s" % line)
    print("the container was asked:")
    for line in call_list: print("    %s" % line)
    print("launched again: %s" % (left or "never"))
    ok_f = code == 0 and all(line.endswith(" ok") for line in verdict) \
           and [call_list[0].split()[0], call_list[-1].split()[0]] \
               == ["run", "rm"] and not left
    print("%s: the applications run here; their tool runs in the "
          "container, which stands from the first case to the last."
          % ("SUCCESS" if ok_f else "FAILURE"))


def running_f(pid):
    """RETURN: bool, True where the process 'pid' still runs -- a zombie
    waiting for a parent that is gone (no init reaps in a sandbox) does
    not."""
    try:
        with open("/proc/%i/stat" % pid) as fh:
            return fh.read().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        pass
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def test_sigterm():
    """RETURN: None. A run ended while a tool sleeps in the container.

    ONE CASE AT A TIME: of two, the signal, sent when the first tool sleeps,
    met the second one started or not yet (MEASURED: 8 of 25 plays differed)."""
    import signal
    import time
    root = tree(both=IN_LINUX)
    pid_path = os.path.join(root, "tool.pid")
    bin_dir = here_podman_bin(
        "    open(%r, 'w').write(str(os.getpid())); import time; "
        "time.sleep(60)" % pid_path)
    environment = dict(os.environ, PATH=first_on_path(bin_dir),
                       PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY))
    try:
        near = subprocess.Popen([sys.executable, "-m", "hwut.services.run",
                                 "--plain", "--jobs=1", "--deterministic",
                                 "--toolbox", "linux"],
                                cwd=root, env=environment,
                                stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        for _ in range(400):
            if os.path.exists(pid_path) and open(pid_path).read(): break
            time.sleep(0.05)
        tool_pid = int(open(pid_path).read())
        started = time.monotonic()
        near.send_signal(signal.SIGTERM)
        code = near.wait(30)
        took = time.monotonic() - started
        time.sleep(0.2)
        alive_f = running_f(tool_pid)
        call_list = calls_of(bin_dir)
    finally:
        remove_tree(root); remove_tree(bin_dir)
    print("run ended by SIGTERM: exit %i" % code)
    print("the container was asked:")
    for line in call_list: print("    %s" % line)
    print("the tool's process gone: %s" % (not alive_f))
    ok_f = code == 128 + signal.SIGTERM and not alive_f and took < 30 \
           and call_list[-1].startswith("rm -f ")
    print("%s: a signal ends the run, the tool, and the container."
          % ("SUCCESS" if ok_f else "FAILURE"))


def test_play():
    """RETURN: None. 'hwut.play' in each kind of bubble."""
    root, bin_dir = tree(), here_podman_bin()
    environment = dict(os.environ, PATH=first_on_path(bin_dir),
                       PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY))
    try:
        for where, argv in (("linux/TEST", ["--exclude-toolbox", "linux",
                                            "test-b.sh"]),
                            ("linux/TEST", ["test-b.sh"]),
                            ("linux/TEST", ["--toolbox", "linux",
                                            "test-b.sh"]),
                            ("both/TEST", ["--toolbox", "iverilog",
                                           "test-d.sh"]),
                            ("none/TEST", ["test-a.sh"])):
            done = subprocess.run([sys.executable, "-m",
                                   "hwut.services.lib.run.play", "--plain"]
                                  + argv, cwd=os.path.join(root, where),
                                  env=environment, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT,
                                  text=True)
            print("$ (%s) hwut.play %s   [exit %i]"
                  % (where, " ".join(argv), done.returncode))
            for line in done.stdout.splitlines():
                if line.startswith(("NOTE", "REFUSED", "         =>",
                                    "ERROR", "nothing played",
                                    "RECORDED")) \
                   or "| test-" in line:
                    print("    %s" % re.sub(r"\(digest: [^)]*\)", "(digest)",
                                            line))
            recorded = os.path.join(root, where, "OUT")
            print("    OUT here: %s" % (sorted(os.listdir(recorded))
                                        if os.path.isdir(recorded) else "-"))
            print("    the container was asked: %s"
                  % ("; ".join(calls_of(bin_dir)) or "nothing"))
            if os.path.exists(os.path.join(bin_dir, "calls.txt")):
                os.remove(os.path.join(bin_dir, "calls.txt"))
    finally:
        remove_tree(root); remove_tree(bin_dir)
    print("SUCCESS: play decided as the run is.")


def test_probe():
    """RETURN: None. This host probed through 'HWUT_ROOT/toolbox.conf'."""
    root, bin_dir = tree(), tempfile.mkdtemp(prefix="hwut_bubble_probe_")
    try:
        with open(os.path.join(root, "HWUT_ROOT/toolbox.conf"), "w") as fh:
            fh.write(TOOLS.replace('probe: "sh"', 'probe: "hwut-bubble-probe"'))
        os.makedirs(os.path.join(root, "none", "deep", "TEST", "GOOD"))
        path = os.path.join(root, "none", "deep", "TEST", "test-e.sh")
        with open(path, "w") as fh:
            fh.write('#! /bin/sh\n# @hwut { title: "E" }\n'
                     'echo e\necho "<hwut-end>"\n')
        os.chmod(path, 0o755)
        with open(os.path.join(root, "none", "deep", "hwut.conf"), "w") as fh:
            fh.write('hwut { tools: ["iverilog"] }\n')
        print("--- the probe's program not on PATH")
        decided(root, ["--exclude-toolbox", "linux"])
        stand_in.program(bin_dir, "hwut-bubble-probe")
        print("--- a stand-in first on PATH")
        decided(root, ["--exclude-toolbox", "linux"], first_on_path(bin_dir))
    finally:
        remove_tree(root); remove_tree(bin_dir)
    print("SUCCESS: a declared tool its probe misses skips its cases, named.")


def test_label():
    """RETURN: None. A label the wish asks decides which platform is
    needed (ruled 2026-11-27, "(b)"); 'hwut.help' says the ways past."""
    from hwut.services.lib.labels import view_at
    root, bin_dir = tree(), podman_bin(1)
    try:
        labels = os.path.join(root, "HWUT_ROOT", "labels.txt")
        print("--- 'HWUT_ROOT/labels.txt' names linux/TEST/test-b.sh only")
        with open(labels, "w") as fh:
            fh.write("./linux/TEST/test-b.sh : on_linux\n")
        for argv in (["-l", "on_linux"], ["-l", "NOT on_linux"]):
            decided(root, argv, first_on_path(bin_dir), view_at(root))
        print("--- ... and linux/inner/TEST/test-c.sh")
        with open(labels, "a") as fh:
            fh.write("./linux/inner/TEST/test-c.sh : on_linux\n")
        for argv in (["-l", "NOT on_linux"], ["-l", "on_linux"]):
            decided(root, argv, first_on_path(bin_dir), view_at(root))
        os.remove(labels)
        #  THE CONTAINER'S OWN PROBE answers not: its toolbox is not ready.
        with open(os.path.join(root, "HWUT_ROOT/toolbox.conf"), "w") as fh:
            fh.write(TOOLS.replace('probe:    "podman"',
                                   'probe:    "hwut-bubble-podman"'))
        environment = dict(os.environ, PATH=first_on_path(bin_dir),
                           PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY))
        done = subprocess.run([sys.executable, "-m", "hwut.services.help"],
                              cwd=root, env=environment, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT,
                              text=True)
        print("$ hwut.help   [exit %i]" % done.returncode)
        #  UP TO WHAT IS OPTIONAL AND ABSENT on this machine, which the face
        #  says last (macOS brings no libvterm): no word of this page.
        line_list = done.stdout.splitlines()
        for i, line in enumerate(line_list):
            if line.startswith("OPTIONAL: "): del line_list[i:]; break
        while line_list and not line_list[-1].strip(): del line_list[-1]
        shown_f = False
        for line in line_list:
            shown_f = shown_f or line.startswith("TOOLBOX")
            if shown_f: print("    %s" % root_masked(line, root, "<root>"))
    finally:
        remove_tree(root); remove_tree(bin_dir)
    print("SUCCESS: what the label selects decides what is needed.")


if __name__ == "__main__":
    HwutRunner(sys.argv,
               "Which bubble runs where;", {
        "local":     test_local,
        "first":     test_first,
        "below":     test_below,
        "header":    test_header,
        "refused":   test_refused,
        "excluded":  test_excluded,
        "toolbox":   test_toolbox,
        "untouched": test_untouched,
        "stream":    test_stream,
        "sigterm":   test_sigterm,
        "play":      test_play,
        "probe":     test_probe,
        "label":     test_label,
        "gone":      test_gone,
    }).run()
