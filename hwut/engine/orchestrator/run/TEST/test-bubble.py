#! /usr/bin/env python3
#
# @hwut {
#     title:      "Which bubble runs where: S, Q(B), F(B) decided before the first event"
#     choices {
#         local     { features: ["engine.orchestrator.run.bubble_decided", "engine.orchestrator.run.bubble_inner_decided_alone"] }
#         refused   { features: ["engine.orchestrator.run.bubble_refused"] }
#         first     { features: ["engine.orchestrator.run.bubble_decided"] }
#         below     { features: ["engine.orchestrator.run.bubble_decided"] }
#         header    { features: ["engine.orchestrator.run.bubble_decided"] }
#         excluded  { features: ["engine.orchestrator.run.bubble_decided", "engine.orchestrator.run.bubble_not_run_untouched"] }
#         toolbox   { features: ["engine.orchestrator.run.bubble_decided"] }
#         gone      { features: ["engine.orchestrator.run.bubble_decided"] }
#         untouched { features: ["engine.orchestrator.run.bubble_not_run_untouched"] }
#         stream    { features: ["engine.orchestrator.run.bubble_handed_run_there"] }
#         sigterm   { features: ["engine.orchestrator.run.bubble_handed_ended"] }
#         play      { features: ["engine.orchestrator.run.bubble_play_decided"] }
#         probe     { features: ["engine.orchestrator.run.bubble_local_probed"] }
#         label     { features: ["engine.orchestrator.run.bubble_decided"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*"] }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE DECISION OF adm/WORK/spec/42-platforms.txt section 3 (plan/42
         P-4; intend/42 rulings 12, 19, 21; intend/26 o-50 .. o-58) on one
         tree:

    .                 platform = [ { local  tools = [iverilog] },
                                   { linux  tools = [iverilog, ghdl] } ]
                      no 'requires'                          C = {local}
    ./TEST            test-top.sh
    none/             hwut.conf, no 'requires'               C = {local}
    linux/            requires = [ ghdl ]                    C = {linux}
    linux/inner/      hwut.conf, inherits ghdl (o-57)        C = {linux}
    both/             requires = [ iverilog ]                C = {local, linux}

CHOICES: local, refused, first, below, header, excluded, toolbox,
         untouched, stream, sigterm, play, probe, label, gone;

A CONTAINER IS A TOOLBOX (U-60; plan/50 PF-C, ruled 2026-12-08: "a
container only provides the toolbox in the background; the work is
local"): a directory or an application whose platform is 'linux' RUNS
HERE; the tools it calls run in the container, through one stand-in per
program first on its PATH. MEASURED before (07afff0 + bundle 21): every
directory decided for linux HANDED to ONE far 'hwut.run' in the image,
its events translated back.

MEASURED BEFORE (ruled 2026-11-26, platforms RATIONALE): S was {local}
without a platform word, '-p' ADDED; now every defined platform is
specified, '-p' NARROWS, '--exclude-platform' takes one out, and a
platform a wanted directory needs that cannot be made ready REFUSES the
run before it begins. The choices below say S as they did before by
'--exclude-platform linux' and '-p local -p linux'.

local      S = {local}: '.', none/, both/ run here; linux/ and
           linux/inner/ (it inherits ghdl; intend/45 R-4) are taken by
           no specified platform: outside the wish, no line, not counted
           (platforms P-6, ruled 2026-12-01; MEASURED before: 'not-run
           ... available', '2 directories not run').
refused    REFUSED at the call, named, nothing explored: a 'platform' in
           a hwut.conf below the root (o-53); a tool 'HWUT_ROOT/tools.rst'
           beside the root does not explain (o-52).
first      the FIRST DEFINED wins, '-p' narrows and never orders (o-58):
           '-p local -p linux' -- both/ runs here, 'local' defined
           first; the definitions swapped -- both/ goes to linux.
below      a 'hwut.conf' below none/ requires ghdl, which 'local' does
           not announce: that directory is decided on its own (intend/45
           R-4) -- for linux, not specified: outside the wish, silent
           (P-6); its sibling runs.
header     THE PLATFORM OF A TEST APPLICATION (spec/50 section 3, D-4;
           U-72; plan/50 PF-2, rulings of 2026-12-08: (a), D-4 struck;
           plan P-25). One application's header requires ghdl
           (test-g.sh), another's iverilog (test-h.sh, two choices);
           their directory requires nothing and runs on 'local'.
           linux not specified -- test-g.sh is outside the wish, silent
           (P-6); test-h.sh runs: 'local' announces iverilog.
           linux specified, linux/ left out -- test-g.sh runs HERE, on
           'linux': its tools from the toolbox; its directory's other
           applications on 'local' (plan/50 PF-C; MEASURED before:
           refused, 'one directory on two platforms is not run yet').
           'hwut.play' of test-g.sh, linux not specified: no specified
           platform holds ghdl, REFUSED.
           MEASURED before (07afff0 + bundle 19): 'requires ghdl; local
           does not hold it' for an application and for a choice
           alike.
excluded   '--exclude-local -p linux', S = {linux}, a podman stand-in
           first on PATH answering 1 -- the image absent, no recipe:
           planned all the same, linux's CHECK decides in the run (run
           O-59: REFUSED before, 'PLATFORM missing: linux'). A recipe
           standing: the CHECK passes, the plan stands; the SETUP is a
           task of the run (spec/50 section 4; plan/50 PF-3) -- 'hwut.run
           -p local -p linux': the image not made, linux's two cases
           SKIPPED, not booked, no line (ruled 2026-12-08 (a), as NOT
           FUNCTIONAL); local's cases run; RESULTS '3 ok, 0 fail, 2
           skip'; the NOTE after it counts them and names the log; exit
           4, INCOMPLETE (spec/50 D-9). MEASURED before (07afff0 +
           bundle 22): 'PLATFORM missing: linux -- image build failed',
           the run refused; (bundle 25): the two cases red, booked, exit
           1.
toolbox    the same, the stand-in answering 0 -- the image stands:
           linux/, linux/inner/ and both/ RUN HERE, their applications on
           'linux'; the platform set up (PREPARED), the programs of its
           tools named -- each a stand-in when it launches.
label      S = {local, linux}, linux not reachable, a label asked: a
           directory of which the label selects no run does not need
           its platform. 'HWUT_ROOT/labels.txt' naming test-b.sh: '-l
           on_linux' plans test-b.sh on linux; '-l "NOT on_linux"'
           plans linux/inner's test-c.sh on it -- no book, no labelled
           run, a run without a label answers 'NOT'. Naming test-c.sh as
           well: '-l "NOT on_linux"' planned without linux. Nothing is
           refused for linux not reachable: its CHECK decides in the run
           (run O-59; REFUSED before). 'hwut.help': the PLATFORM part -- why,
           the two directories, '--exclude-platform', the anti-label's
           command (ruled 2026-11-27, platforms PL-3).
untouched  'hwut.run' itself, each S: the stream's 'not-run' lines, the
           RESULTS, and every file below a bubble not run -- the same
           before and after: no book, no 'TMP/', no 'OUT/' (ruling 21).
           No platform word, linux not reachable: linux's cases skipped,
           exit 4, nothing written below any bubble (run O-59; REFUSED
           before).

stream     the toolbox, real: a 'podman' that is this machine -- 'run
           -d' starts nothing and is noted, 'exec -w <dir> <c> <prog>'
           runs <prog> of its own tool directory in <dir>, 'rm -f' is
           noted. 'hwut.run --exclude-local -p linux': every case ok,
           test-b.sh's 'ghdl' answered from the toolbox in its own
           directory; the container started ONCE, removed ONCE, its
           stand-ins gone after the run.
sigterm    the run ended by SIGTERM while a tool sleeps in the
           container: the run ends (128 + 15), the container removed on
           the way out, the tool's process gone (E-55).
play       'hwut.play' decides its directory as 'hwut.run' does
           (ruled 2026-11-03, "yes to play"): in linux/TEST with
           '--exclude-platform linux', not run -- the NOTE, EMPTY;
           without a platform word, and with '--exclude-local -p linux',
           played HERE with the toolbox -- the container started and
           removed around the play; in both/TEST with '-p local -p
           linux', played here on 'local' ('local' is defined first,
           o-58); in none/TEST, as ever.
gone       THE CONTAINER DIES DURING THE RUN (spec/50 section 6; plan/50
           PF-4b; ruled 2026-12-08: "(b), the others skipped without an
           entry in the book"). '--deterministic -p linux
           --exclude-local': test-d.sh ok; test-b.sh's tool kills the
           container and fails; asked BEFORE that case is booked
           (intend/56 o-1, ruled 2026-12-16 (b2); run O-69), the
           container is gone: test-b.sh closed 'END ... [SKIP]', no book
           row; test-c.sh, still waiting, SKIPPED -- no line, no book
           row; RESULTS '1 ok, 0 fail, 2 skip', exit 4 (INCOMPLETE);
           after RESULTS the NOTE 'platform 'linux' NOT FUNCTIONAL
           (active): container ... is gone; 2 case(s) skipped, not
           booked'; the container removed at the end all the same.
           MEASURED before (07afff0 + bundle 24): test-c.sh ran on, its
           tool failing in turn -- each case red for itself.
           MEASURED before (5f28917): asked after the booking --
           test-b.sh '[FAIL]', its row in the book, '1 ok, 1 fail,
           1 skip'.
probe      the declaration is the contract (intend/45 R-5, amending
           E-226, 2026-11-15): 'HWUT_ROOT/tools.rst' gives iverilog 'probe:
           hwut-bubble-probe'. Not on PATH: both/ and a directory below
           none/ requiring iverilog run here as declared, their cases
           SKIPPED, never booked -- 'platform local does not provide tool
           iverilog', the program named; the platform's (ruled
           2026-12-10, run O-55; before: FAIL, counted). A stand-in first on PATH: they run. ghdl has
           no 'probe:' line: linux/ keeps its words. MEASURED before
           (4e03ee5, the author's machine): 'local' declaring iverilog
           without it installed -- 'build failed', 10 cases 'unexpected
           stderr'.

EXPLORED counts the walk's own 'explore' per test directory: zero for a
directory of a bubble not run -- nothing of it interviewed or read.
______________________________________________________________________________
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import config                                                     # noqa F401
from   config import HwutRunner                                   # noqa E402
from hwut.engine.orchestrator.exploration import tree_explorer   # noqa E402
from hwut.engine.orchestrator.plan.wish import parse_wish        # noqa E402
from hwut.engine.orchestrator.run.orchestrate import orchestrate  # noqa E402
from hwut.engine.orchestrator.exploration.task_list import \
                                              SelectionError      # noqa E402
from hwut.support.test_writing.python import fixture_root   # noqa: E402
from hwut.auxiliary.shown_path import root_masked  # noqa E402

LINUX = ('{ name: "linux", kind: "container", image: "hwut-dev", '
         'recipe: "Containerfile", tools: ["iverilog", "ghdl"] }')
BIN   = os.path.join(config.HWUT_DIRECTORY, "bin")


def seconds_cut(line):
    """RETURN: str, 'line' without the seconds a RESULTS line ends in --
    the machine's, never the page's."""
    return re.sub(r", [0-9.]+ \[sec\].*$", "", line)


LOCAL = '{ name: "local", tools: ["iverilog"] }'


def tree(definitions=None, none_text=""):
    """RETURN: str, the root of a new tree as the PURPOSE draws it --
    'definitions' the root's 'platform' list where given, 'none_text'
    what none/'s root conf says."""
    root = tempfile.mkdtemp(prefix="hwut_bubble_")
    conf_db = {"": "platform: [ %s ]"
                   % (definitions or "%s, %s" % (LOCAL, LINUX)),
               "none/": none_text,
               "linux/": 'requires: ["ghdl"]',
               "linux/inner/": "",
               "both/": 'requires: ["iverilog"]'}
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
    for where, name in test_db.items():
        os.makedirs(os.path.join(root, where, "GOOD"))
        path = os.path.join(root, where, name)
        #  test-b.sh CALLS A TOOL ONLY ITS PLATFORM HOLDS (plan/50 PF-C).
        tool = "ghdl\n" if name == "test-b.sh" else ""
        with open(path, "w") as fh:
            fh.write('#! /bin/sh\n# @hwut { title: "%s" }\necho %s\n%s'
                     'echo "<hwut-end>"\n' % (name, name, tool))
        os.chmod(path, 0o755)
        said = "ghdl in TEST\n" if tool else ""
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
    print("$ %s" % (" ".join(argv) or "(no -p)"))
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
        print("    toolbox  %-10s %-9s programs: %s"
              % (platform.name, platform.stage.name,
                 ", ".join(platform.program_tuple)))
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
    from hwut.engine.orchestrator.plan.bubble import tool_absent_refusal_f
    for entry in tree_plan:
        for name, reason in entry.refused_tuple:
            if tool_absent_refusal_f(reason):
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
    with open(os.path.join(directory, "podman"), "w") as fh:
        fh.write("#! /bin/sh\nexit %i\n" % status)
    os.chmod(os.path.join(directory, "podman"), 0o755)
    return directory


def first_on_path(directory):
    """RETURN: str, PATH with 'directory' put first."""
    return directory + os.pathsep + os.environ["PATH"]


def test_local():
    """RETURN: None. S = {local}."""
    root = tree()
    try:
        decided(root, ["--exclude-platform", "linux"])
    finally:
        shutil.rmtree(root)
    print("SUCCESS: decided, the inner bubble of a bubble not run run here.")


def test_refused():
    """RETURN: None. Confs refused at the start."""
    root = tree(none_text="platform: [ %s ]" % LOCAL)
    try:
        decided(root, [])
    finally:
        shutil.rmtree(root)
    root = tree()
    try:
        os.makedirs(os.path.join(root, "HWUT"), exist_ok=True)
        os.makedirs(os.path.join(root, "HWUT_ROOT"), exist_ok=True)
        with open(os.path.join(root, "HWUT_ROOT/tools.rst"), "w") as fh:
            fh.write("[[iverilog]]\n    Icarus Verilog.\n")
        decided(root, [])
    finally:
        shutil.rmtree(root)
    print("SUCCESS: refused at the call, every such conf named.")


def test_first():
    """RETURN: None. The first defined, '-p' narrowing."""
    bin_dir = podman_bin(0)          # the image stands: linux/ on linux
    root = tree()
    try:
        decided(root, ["-p", "local", "-p", "linux"], first_on_path(bin_dir))
    finally:
        shutil.rmtree(root)
    root = tree(definitions="%s, %s" % (LINUX, LOCAL))
    try:
        decided(root, ["-p", "local", "-p", "linux"], first_on_path(bin_dir))
        decided(root, ["-p", "local"])
    finally:
        shutil.rmtree(root); shutil.rmtree(bin_dir)
    print("SUCCESS: the first defined of those specified.")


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
            fh.write('hwut { requires: ["ghdl"] }\n')
        decided(root, ["--exclude-platform", "linux"])
    finally:
        shutil.rmtree(root)
    print("SUCCESS: the directory not entered, its sibling run.")


def test_header():
    """RETURN: None. A test's header requiring a tool."""
    root, bin_dir = tree(), here_podman_bin()
    environment = dict(os.environ, PATH=first_on_path(bin_dir),
                       PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY))
    try:
        where = os.path.join(root, "none", "TEST")
        for name, header, good in (
                ("test-g.sh", 'title: "G", requires: ["ghdl"]',
                 "g\nghdl in TEST"),
                ("test-h.sh", 'title: "H", requires: ["iverilog"], '
                              'choices: ["one", "two"]',
                 None)):
            path = os.path.join(where, name)
            #  test-g.sh CALLS its tool: on 'linux', from the toolbox.
            with open(path, "w") as fh:
                fh.write('#! /bin/sh\n# @hwut { %s }\necho "${1:-g}"\n%s'
                         'echo "<hwut-end>"\n'
                         % (header, "ghdl\n" if good else ""))
            os.chmod(path, 0o755)
            for stem in ([name] if good else
                         ["%s--one" % name, "%s--two" % name]):
                with open(os.path.join(where, "GOOD", stem + ".txt"),
                          "w") as fh:
                    fh.write("%s\n<hwut-end>\n"
                             % (good or stem.rsplit("--", 1)[1]))
        #  linux NOT SPECIFIED: what no specified platform takes is
        #  outside the wish -- not refused, not counted (P-6, 2026-12-01).
        #  linux SPECIFIED, its directory left out: test-g.sh runs HERE,
        #  on 'linux' -- its tool from the toolbox (plan/50 PF-C).
        for word_list in (["--exclude-platform", "linux"],
                          ["-p", "local", "-p", "linux",
                           "--exclude-dir", "linux"]):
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
                               "--exclude-platform", "linux",
                               "test-g.sh"], cwd=where,
                              env=environment, capture_output=True,
                              text=True)
        print("$ (none/TEST) hwut.play --exclude-platform linux test-g.sh   "
              "[exit %i]" % done.returncode)
        for line in (done.stdout + done.stderr).splitlines():
            print("    %s" % root_masked(line, root, "<root>"))
    finally:
        shutil.rmtree(root); shutil.rmtree(bin_dir)
    print("SUCCESS: outside the wish silent; an application on another "
          "platform than its directory's runs here with its toolbox.")


def test_excluded():
    """RETURN: None. S = {linux}, the image absent: no recipe, then a
    recipe from which no image is made."""
    root, bin_dir = tree(), podman_bin(1)
    try:
        decided(root, ["--exclude-local", "-p", "linux"],
                first_on_path(bin_dir))
        with open(os.path.join(root, "Containerfile"), "w") as fh:
            fh.write("FROM nowhere\n")
        decided(root, ["--exclude-local", "-p", "linux"],
                first_on_path(bin_dir))
        #  THE CHECK PASSED, THE SETUP FAILS -- in the run (spec/50
        #  section 4; ruled 2026-12-05 (a)): linux's cases red, local's run.
        environment = dict(os.environ, PATH=first_on_path(bin_dir),
                           PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY))
        done = subprocess.run([sys.executable, "-m", "hwut.services.run",
                               "--plain", "--jobs=1", "-p", "local", "-p",
                               "linux"], cwd=root, env=environment,
                              stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True)
        print("$ hwut.run -p local -p linux   [exit %i]" % done.returncode)
        for line in done.stdout.splitlines():
            if line.startswith(("BUILDING", "ERROR", "SKIP", "END",
                                "RESULTS")) \
               or "platform 'linux'" in line or "<- " in line \
               or line.startswith("      See "):
                line = re.sub(r"\S*hwut_bubble_\w+", "<root>",
                              root_masked(line, root, "<root>"))
                print("    %s" % seconds_cut(re.sub(r"\s*\|\|\d+$", "",
                                                    line)))
    finally:
        shutil.rmtree(root); shutil.rmtree(bin_dir)
    print("SUCCESS: a platform not available refused before the run; one "
          "whose setup fails leaves its cases skipped, unbooked, the others "
          "run.")


def test_toolbox():
    """RETURN: None. S = {linux}, the image stands."""
    root, bin_dir = tree(), podman_bin(0)
    try:
        decided(root, ["--exclude-local", "-p", "linux"],
                first_on_path(bin_dir))
    finally:
        shutil.rmtree(root); shutil.rmtree(bin_dir)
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
        for argv, below_tuple in ((["--exclude-platform", "linux"], ("linux",)),
                                  ([], ("TEST", "none", "linux", "both")),
                                  (["--exclude-local", "-p", "linux"],
                                   ("TEST", "none", "linux", "both"))):
            before = listing(root, below_tuple)
            done = subprocess.run([sys.executable, "-m", "hwut.services.run",
                                   "--plain", "--jobs=1"] + argv, cwd=root,
                                  env=environment, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT,
                                  text=True)
            print("$ hwut.run %s   [exit %i]"
                  % (" ".join(argv) or "(no -p)", done.returncode))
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
        shutil.rmtree(root); shutil.rmtree(bin_dir)
    print("SUCCESS: a bubble not run leaves no trace.")


_HERE_PODMAN = """#! %s
# A CONTAINER THAT IS THIS MACHINE (plan/50 PF-C): 'image inspect' stands;
# 'run -d' and 'rm -f' are noted; 'exec ... -w <dir> <container> <prog>'
# runs <prog> of the tool directory beside this file, in <dir>.
import os, sys
here = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[1:]
if argv[:2] == ["image", "inspect"]: sys.exit(0)
dead = os.path.join(here, "dead")
if argv[:2] == ["container", "inspect"]:
    sys.exit(1 if os.path.exists(dead) else 0)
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
    note("exec in %%s: %%s" %% (os.path.basename(cwd), " ".join(command)))
    os.chdir(cwd)
%s
    os.execv(os.path.join(here, "tools", command[0]), command)
sys.exit(9)
"""


def here_podman_bin(before=""):
    """
    RETURN: str, a new directory holding the 'podman' that is this machine
            and, in 'tools/', the 'ghdl' its containers hold -- it says
            'ghdl in <its working directory's name>'. 'before' is a line
            of Python (indented four) run before a tool is executed.
    """
    directory = tempfile.mkdtemp(prefix="hwut_bubble_here_")
    path = os.path.join(directory, "podman")
    with open(path, "w") as fh: fh.write(_HERE_PODMAN % (sys.executable, before))
    os.chmod(path, 0o755)
    os.makedirs(os.path.join(directory, "tools"))
    tool = os.path.join(directory, "tools", "ghdl")
    with open(tool, "w") as fh:
        fh.write('#! /bin/sh\necho "ghdl in $(basename "$PWD")"\n')
    os.chmod(tool, 0o755)
    return directory


def test_gone():
    """RETURN: None. The container dies under a case: that case and the
    others skipped, unbooked; one NOTE."""
    root = tree()
    bin_dir = here_podman_bin("    open(os.path.join(here, 'dead'), 'w').close(); "
                              "sys.exit(1)")
    environment = dict(os.environ, PATH=first_on_path(bin_dir),
                       PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY))
    try:
        done = subprocess.run([sys.executable, "-m", "hwut.services.run",
                               "--plain", "--jobs=1", "--deterministic",
                               "-p", "linux", "--exclude-local"],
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
        shutil.rmtree(root); shutil.rmtree(bin_dir)
    print("$ hwut.run --deterministic -p linux --exclude-local   [exit %i]"
          % done.returncode)
    for line in done.stdout.splitlines():
        if line.startswith(("END", "RESULTS", "NOTE:")) \
           or line.startswith("      See"):
            line = re.sub(r"hwut-linux-\d+-", "hwut-linux-<pid>-", line)
            print("    %s" % seconds_cut(re.sub(r"\s*\|\|\d+$", "", line)))
    print("the books' rows:")
    for where, row_list in book_db.items():
        print("    %-18s %s" % (where, row_list or "none"))
    print("the container was last asked: %s" % call_list[-1])
    ok_f = done.returncode == 4 and book_db["linux/inner/TEST"] == [] \
           and book_db["linux/TEST"] == [] \
           and "2 skip" in done.stdout and "NOT FUNCTIONAL" in done.stdout \
           and call_list[-1].startswith("rm -f ")
    print("%s: the platform gone, its waiting cases skipped and unbooked, "
          "said once." % ("SUCCESS" if ok_f else "FAILURE"))


def calls_of(bin_dir):
    """RETURN: list of str, what the 'podman' of 'bin_dir' was asked, the
    process number in a container's name cut."""
    path = os.path.join(bin_dir, "calls.txt")
    if not os.path.exists(path): return []
    with open(path) as fh:
        return [re.sub(r"hwut-(\w+)-\d+-", r"hwut-\1-<pid>-", line.rstrip())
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
    shutil.rmtree(os.path.dirname(event_path))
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
    root, bin_dir = tree(), here_podman_bin()
    environment = dict(os.environ, PATH=first_on_path(bin_dir),
                       PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY))
    try:
        code, event_list, results = run_with_events(
            root, ["--exclude-local", "-p", "linux"], environment)
        call_list = calls_of(bin_dir)
        left = [name for name in os.listdir(tempfile.gettempdir())
                if name.startswith("hwut-linux-")]
    finally:
        shutil.rmtree(root); shutil.rmtree(bin_dir)
    verdict = verdict_list(event_list)
    print("$ hwut.run --exclude-local -p linux   [exit %i] %s"
          % (code, results))
    for line in verdict: print("    %s" % line)
    print("the container was asked:")
    for line in call_list: print("    %s" % line)
    print("stand-in directories left: %s" % (left or "none"))
    ok_f = code == 0 and all(line.endswith(" ok") for line in verdict) \
           and [c.split()[0] for c in call_list] == ["run", "exec", "rm"] \
           and not left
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
    """RETURN: None. A run ended while a tool sleeps in the container."""
    import signal
    import time
    root = tree()
    pid_path = os.path.join(root, "tool.pid")
    bin_dir = here_podman_bin(
        "    open(%r, 'w').write(str(os.getpid())); import time; "
        "time.sleep(60)" % pid_path)
    environment = dict(os.environ, PATH=first_on_path(bin_dir),
                       PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY))
    try:
        near = subprocess.Popen([sys.executable, "-m", "hwut.services.run",
                                 "--plain", "--exclude-local", "-p", "linux"],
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
        shutil.rmtree(root); shutil.rmtree(bin_dir)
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
        for where, argv in (("linux/TEST", ["--exclude-platform", "linux",
                                            "test-b.sh"]),
                            ("linux/TEST", ["test-b.sh"]),
                            ("linux/TEST", ["--exclude-local", "-p", "linux",
                                            "test-b.sh"]),
                            ("both/TEST", ["-p", "local", "-p", "linux",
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
                                    "nothing played", "RECORDED")) \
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
        shutil.rmtree(root); shutil.rmtree(bin_dir)
    print("SUCCESS: play decided as the run is.")


def test_probe():
    """RETURN: None. 'local' probed through 'HWUT_ROOT/tools.rst'."""
    root, bin_dir = tree(), tempfile.mkdtemp(prefix="hwut_bubble_probe_")
    try:
        os.makedirs(os.path.join(root, "HWUT"), exist_ok=True)
        os.makedirs(os.path.join(root, "HWUT_ROOT"), exist_ok=True)
        with open(os.path.join(root, "HWUT_ROOT/tools.rst"), "w") as fh:
            fh.write("[[iverilog]]\n    Icarus Verilog.\n"
                     "    probe: hwut-bubble-probe\n"
                     "[[ghdl]]\n    GHDL, no probe line.\n")
        os.makedirs(os.path.join(root, "none", "deep", "TEST", "GOOD"))
        path = os.path.join(root, "none", "deep", "TEST", "test-e.sh")
        with open(path, "w") as fh:
            fh.write('#! /bin/sh\n# @hwut { title: "E" }\n'
                     'echo e\necho "<hwut-end>"\n')
        os.chmod(path, 0o755)
        with open(os.path.join(root, "none", "deep", "hwut.conf"), "w") as fh:
            fh.write('hwut { requires: ["iverilog"] }\n')
        print("--- the probe's program not on PATH")
        decided(root, ["--exclude-platform", "linux"])
        with open(os.path.join(bin_dir, "hwut-bubble-probe"), "w") as fh:
            fh.write("#! /bin/sh\nexit 0\n")
        os.chmod(os.path.join(bin_dir, "hwut-bubble-probe"), 0o755)
        print("--- a stand-in first on PATH")
        decided(root, ["--exclude-platform", "linux"], first_on_path(bin_dir))
    finally:
        shutil.rmtree(root); shutil.rmtree(bin_dir)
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
        environment = dict(os.environ, PATH=first_on_path(bin_dir),
                           PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY))
        done = subprocess.run([sys.executable, "-m", "hwut.services.help"],
                              cwd=root, env=environment, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT,
                              text=True)
        print("$ hwut.help   [exit %i]" % done.returncode)
        shown_f = False
        for line in done.stdout.splitlines():
            shown_f = shown_f or line.startswith("PLATFORM")
            if shown_f: print("    %s" % root_masked(line, root, "<root>"))
    finally:
        shutil.rmtree(root); shutil.rmtree(bin_dir)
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
