#! /usr/bin/env python3
#
# @hwut {
#     title:      "A board: a tool with a probe and one job, flashed by a deploy"
#     choices {
#         flash   { requirements: ["engine.orchestrator.run.board"] }
#         absent  { requirements: ["engine.orchestrator.run.board"] }
#         entry   { requirements: ["engine.orchestrator.run.board"] }
#         one-job { requirements: ["engine.orchestrator.run.board", "engine.orchestrator.exploration.tool_jobs"] }
#         alone   { requirements: ["engine.orchestrator.exploration.tool_jobs"] }
#         conflict { requirements: ["engine.orchestrator.exploration.tool_jobs"] }
#         one-dir { requirements: ["engine.orchestrator.exploration.tool_jobs"] }
#         tool    { requirements: ["engine.orchestrator.run.board", "engine.orchestrator.plan.probe_per_system"] }
#         scripts { requirements: ["engine.orchestrator.run.board", "engine.platforms.step_scripts"] }
#         ready   { requirements: ["engine.orchestrator.run.board"] }
#         lost    { requirements: ["engine.orchestrator.run.platform_lost_unbooked"] }
#         red     { requirements: ["engine.orchestrator.run.platform_lost_unbooked"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*"] }
# }
#
# PURPOSE: A BOARD IS A TOOL (intend/63 H-14, spec/63 section 13): in
# 'toolbox.conf' a probe that is a '$( )', and 'jobs: 1'. hwut is not on the line
# between a test and its board: the flash is the application's deploy, here;
# the test talks to the board itself.
#
# THE BOARD IS AN EMULATOR ON A PSEUDO-TERMINAL (board_emulator.py): it is
# reached by a path, as a serial board is; it logs every session and
# marks one OPENED while another stands.
#
# CHOICES: flash, absent, entry, one-job, alone, conflict, tool, scripts,
#          ready, lost, red;
#
# flash    the board there: its probe answers; d1's deploy flashes 'd1.img'
#          over the tty, its test asks the board and finds the image;
#          END [OK], exit 0.
# absent   no tty: the probe exits 1 -- the board's case skipped, not booked,
#          the NOTE naming the probe, exit 4; the local case runs.
# entry    the old form, 'platform: [ { kind: "board" } ]', refused, naming
#          what to write; so are 'at_once' and a 'jobs' that is no number.
#          REFUSED BEFORE ANYTHING RUNS, exit 2, as every 'setup.conf'
#          that does not read (intend/80 o-9, ruled 2026-12-27; spec/63
#          D-68). MEASURED before (main 1fe08ac7): an ERROR line, every
#          case 'spec [FAIL]', '0 ok, 2 fail', exit 1.
# one-job  d1, d2, d3 on the board, a/ local, '--jobs=4': every case ok;
#          the board's sessions -- three flashes, three tests -- never
#          overlap. The instrument checked first: two sessions started
#          at once by hand DO overlap.
# one-dir  TWO APPLICATIONS OF ONE DIRECTORY ON THE BOARD (the list of errors,
#          D-126): 'test-d1.sh' and 'test-e1.sh' stand in d1/TEST, each with
#          its deploy. '--jobs=1 --deterministic', then '--deterministic':
#          every case ok, each on its own image, no session overlaps. One
#          directory per board is the usual layout, '--deterministic' the
#          usual way to look into it.
#          MEASURED before (main 62441451): "ERROR hwut's run broke off:
#          RuntimeError: the tools hold each other: 'emu' (jobs.py:96)",
#          '0 ok, 0 fail', exit 1 -- the one flow put both deploys before
#          the first test, and the board is its application's alone from
#          the deploy to its last test (D-18).
# alone    d1's test waits for a slow test of this host, d2 does not, '--jobs=4':
#          each finds its own image (D-18). MEASURED before (a519c43c): the
#          board was flashed for d2 in between, d1's test ran on 'd2.img',
#          [FAIL].
# conflict 'x two' depends on 'y', 'y' on 'x one', all on the board: one flash
#          of x cannot serve -- refused, exit 2, nothing runs.
# tool     the flash tool's probe finds no program here: the board's
#          cases skipped, never booked, exit 4: a tool missing is not the
#          test's fault (run O-55).
# scripts  a board with every script of a tool: each appends its name to
#          'steps.log' in the root -- setup, launch, shutdown, teardown, in that
#          order; then a 'teardown' that exits 3: NOT REMOVABLE said, the cases
#          ok, exit 4.
# ready    'is_ready', which 'hwut.help' asks of every tool to be launched: a
#          board whose probe answers, and one whose does not.
# lost     the board drops out DURING the run (intend/56 o-1, ruled
#          2026-12-16 (b2); run O-69): d1 green; d2's test takes the tty
#          away and ends red -- the probe is asked BEFORE the case is booked
#          and fails: d2 closed 'END ... [UNTESTED]', d3 never run, neither in
#          the book, NOTE 'NOT FUNCTIONAL (active)', exit 4. The test application
#          said nothing about the board: it exited 1.
# red      the same d2 ends red with the board STILL THERE: the probe
#          answers -- red, booked false, d3 runs, exit 1.
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
import config                                                     # noqa F401
from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.support.test_writing.python import fixture_root   # noqa: E402
from hwut.support.test_writing.python import stand_in   # noqa: E402

#  A WALL CLOCK STOPS WHAT NEVER ENDS; IT MEASURES NO SPEED (ruled 2026-12-25).
#  Every wait of this page ends by it, and none is narrower.
ENDLESS_SEC = 600
HERE     = os.path.dirname(os.path.abspath(__file__))
EMULATOR = os.path.join(HERE, "board_emulator.py")


def board():
    """RETURN: (str, Popen), the emulator's directory and process; its
    tty stands as '<directory>/tty'."""
    directory = tempfile.mkdtemp(prefix="hwut_board_emu_")
    process   = subprocess.Popen([sys.executable, EMULATOR, "serve",
                                  directory])
    #  WAIT AS LONG AS THE EMULATOR LIVES: under a full meta pass a 5 s
    #  bound ran out, the pty stood not yet, and the page died before its
    #  first line (MEASURED 2026-12-12, bundle 48's gate: 'one-job ... stderr
    #  [FAIL]', steady 8 of 8 alone).
    deadline = time.monotonic() + ENDLESS_SEC
    while not os.path.exists(os.path.join(directory, "tty")):
        if process.poll() is not None or time.monotonic() > deadline:
            print("FAILURE: the board emulator gave no tty (exit %s)"
                  % process.poll())
            sys.exit(1)
        time.sleep(0.05)
    return directory, process


def session_list(directory):
    """RETURN: list of str, the emulator's session log."""
    path = os.path.join(directory, "sessions.log")
    return open(path).read().split("\n")[:-1] if os.path.exists(path) else []


def tree(emulator_dir, script_text="", directory_tuple=("d1",)):
    """RETURN: (str, str), a new tree's root and a bin directory holding
    'hwut-emuflash': a toolbox with the flash tool and the board
    'emu', whose probe asks for the tty ('script_text' more keys of it); each
    directory of 'directory_tuple' needs both and holds a test deployed by
    the one onto the other; a/ needs nothing."""
    root, bin_dir = tempfile.mkdtemp(prefix="hwut_board_"), \
                    tempfile.mkdtemp(prefix="hwut_board_bin_")
    #  WITH '/' ON EVERY SYSTEM: the path stands in a string of
    #  'toolbox.conf', where a backslash begins an escape (MEASURED on
    #  Windows: "SYNTAX: '\\a' is no escape", the choices 'absent', 'entry').
    tty_path = os.path.join(emulator_dir, "tty").replace(os.sep, "/")
    talk     = "%s %s talk %s" % (sys.executable, EMULATOR, tty_path)
    if stand_in.WINDOWS_F:
        #  Found as a program there; the choices that run on Windows
        #  ('absent', 'entry') never start it.
        stand_in.program(bin_dir, "hwut-emuflash")
    else:
        with open(os.path.join(bin_dir, "hwut-emuflash"), "w") as fh:
            fh.write('#! /bin/sh\nexec %s "FLASH $1"\n' % talk)
        os.chmod(os.path.join(bin_dir, "hwut-emuflash"), 0o755)
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    with fixture_root.opened(os.path.join(root, "HWUT_ROOT", "setup.conf")) as fh:
        fh.write('hwut {\n}\n')
    with open(os.path.join(root, "HWUT_ROOT", "toolbox.conf"), "w") as fh:
        fh.write('toolbox {\nemuflash { doc: "The emulator\'s flash.", '
                 'probe: "hwut-emuflash" }\n'
                 'emu { doc: "The board.", probe: "$( test -e %s )", jobs: 1 '
                 '%s }\n}\n' % (tty_path, script_text))
    for name in directory_tuple + ("a",):
        test_dir = os.path.join(root, name, "TEST")
        os.makedirs(os.path.join(test_dir, "GOOD"))
        if name != "a":
            with open(os.path.join(root, name, "hwut.conf"), "w") as fh:
                fh.write('hwut {\n    tools: ["emuflash", "emu"]\n}\n')
            header = 'title: "%s", deploy: "$( hwut-emuflash %s.img )"' \
                     % (name, name)
            body   = '%s PING "RUN %s"\n' % (talk, name)
            good   = "PONG %s.img\nOUT %s.img:%s\n" % (name, name, name)
        else:
            header, body, good = 'title: "a"', "echo here\n", "here\n"
        path = os.path.join(test_dir, "test-%s.sh" % name)
        with open(path, "w") as fh:
            fh.write('#! /bin/sh\n# @hwut { %s }\n%secho "<hwut-end>"\n'
                     % (header, body))
        os.chmod(path, 0o755)
        with open(os.path.join(test_dir, "GOOD", "test-%s.sh.txt" % name),
                  "w") as fh:
            fh.write("%s<hwut-end>\n" % good)
    return root, bin_dir


def run(root, bin_dir, argv, sort_f=False):
    """RETURN: int, the exit of 'hwut.run --plain' with 'argv' in 'root',
    'bin_dir' first on PATH; its lines shown, sorted where 'sort_f'."""
    environment = dict(os.environ,
                       PATH=bin_dir + os.pathsep + os.environ["PATH"],
                       PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY))
    done = subprocess.run([sys.executable, "-m", "hwut.services.run",
                           "--plain"] + argv, cwd=root, env=environment,
                          capture_output=True, text=True,
                          timeout=ENDLESS_SEC)
    shown = []
    for line in (done.stdout + done.stderr).splitlines():
        line = line.replace(root, "<root>").replace(
                   tempfile.gettempdir(), "<tmp>").replace(
                   tempfile.gettempdir().replace(os.sep, "/"), "<tmp>")
        line = re.sub(r"hwut_board_emu_\w+", "<emu>", line)
        #  THE COLUMN depends on how long the path of the tty is.
        line = re.sub(r"(toolbox\.conf:\d+:)\d+", r"\1<n>", line)
        line = re.sub(r"\s+\|\|\d+$", "", line)
        line = re.sub(r"\d+\.\d+ \[sec\].*$", "<t>", line.rstrip())
        if re.match(r"(END |SKIP |RESULTS:|NOTE: |REFUSED|ERROR |"
                    r"\s+\S.*(is|are) not here )", line):
            shown.append(line)
    print("$ hwut.run %s   [exit %i]" % (" ".join(argv), done.returncode))
    for line in (sorted(shown, key=lambda l: l.startswith("RESULTS"))
                 if not sort_f else
                 sorted(l for l in shown if not l.startswith("RESULTS"))
                 + [l for l in shown if l.startswith("RESULTS")]):
        print("    %s" % line)
    return done.returncode


def stopped(directory, process):
    """RETURN: list of str, the emulator's session log, once it is
    stopped and its directory removed."""
    process.send_signal(signal.SIGTERM)
    process.wait(timeout=ENDLESS_SEC)
    log = session_list(directory)
    remove_tree(directory, ignore_errors=True)
    return log


def overlap_n(log):
    """RETURN: int, how many sessions began while another stood."""
    return sum(1 for line in log if line.startswith("OVERLAP"))


def test_flash():
    """RETURN: None. Checked, flashed, asked: ok."""
    emulator_dir, process = board()
    root, bin_dir = tree(emulator_dir)
    try:
        run(root, bin_dir, ["--jobs=1", "--deterministic"])
    finally:
        log = stopped(emulator_dir, process)
        remove_tree(root); remove_tree(bin_dir)
    print("    board sessions: %i, overlapping: %i"
          % (sum(1 for line in log if line.endswith("begin")),
             overlap_n(log)))


def test_absent():
    """RETURN: None. No tty: NOT AVAILABLE, refused."""
    emulator_dir = tempfile.mkdtemp(prefix="hwut_board_emu_")
    root, bin_dir = tree(emulator_dir)
    try:
        run(root, bin_dir, ["--jobs=1"])
    finally:
        for path in (root, bin_dir, emulator_dir): remove_tree(path)


def test_entry():
    """RETURN: None. What a board was, and what 'jobs' is not: refused."""
    emulator_dir = tempfile.mkdtemp(prefix="hwut_board_emu_")
    for name, before, after in (
            ("setup.conf", "}\n", '    platform: [ { name: "emu", kind: "board", '
             'check: "jtagconfig", tools: ["emuflash"] } ]\n}\n'),
            ("toolbox.conf", "jobs: 1", "at_once: 1"),
            ("toolbox.conf", "jobs: 1", "jobs: 0")):
        root, bin_dir = tree(emulator_dir)
        path = os.path.join(root, "HWUT_ROOT", name)
        head, _, tail = open(path).read().rpartition(before)
        with open(path, "w") as fh: fh.write(head + after + tail)
        try:
            run(root, bin_dir, ["--jobs=1"])
        finally:
            for path in (root, bin_dir): remove_tree(path)
    remove_tree(emulator_dir)


def test_one_job():
    """RETURN: None. Three directories on the board, four jobs: no
    session of the board overlaps another -- after the instrument showed
    it sees an overlap."""
    emulator_dir, process = board()
    #  TWO SESSIONS AT ONCE, BY ONE CLIENT ('OPEN' inside a session). Two
    #  clients on one pty take each other's answers, and the one that comes
    #  short never ends (MEASURED 2026-12-26: 2 of 243 pairs under load;
    #  'one-job ... killed'). One client: nothing can be taken.
    subprocess.run([sys.executable, EMULATOR, "talk",
                    os.path.join(emulator_dir, "tty"), "OPEN", "CLOSE"],
                   stdout=subprocess.DEVNULL, timeout=ENDLESS_SEC)
    #  THE RUN BELOW GETS A FRESH BOARD: its log holds the run alone.
    print("the instrument: two sessions at once by hand, overlapping: %i"
          % overlap_n(stopped(emulator_dir, process)))
    emulator_dir, process = board()
    root, bin_dir = tree(emulator_dir, directory_tuple=("d1", "d2", "d3"))
    try:
        run(root, bin_dir, ["--jobs=4"], sort_f=True)
    finally:
        log = stopped(emulator_dir, process)
        remove_tree(root); remove_tree(bin_dir)
    print("    board sessions: %i, overlapping: %i"
          % (sum(1 for line in log if line.endswith("begin")),
             overlap_n(log)))


def _written(root, directory, name, header, body, good):
    """RETURN: None. The test 'name' of 'directory' in 'root': its header, what
    it runs, and its GOOD file."""
    test_dir = os.path.join(root, directory, "TEST")
    path     = os.path.join(test_dir, name)
    with open(path, "w") as fh:
        fh.write('#! /bin/sh\n# @hwut { %s }\n%secho "<hwut-end>"\n'
                 % (header, body))
    os.chmod(path, 0o755)
    if good is None: return
    with open(os.path.join(test_dir, "GOOD", name + ".txt"), "w") as fh:
        fh.write(good + "<hwut-end>\n")


def test_one_dir():
    """RETURN: None. Two deployed applications in one directory, under the
    one flow of '--deterministic': each runs on its own image."""
    for argv in (["--jobs=1", "--deterministic"], ["--deterministic"]):
        emulator_dir, process = board()
        root, bin_dir = tree(emulator_dir)
        talk = "%s %s talk %s" % (sys.executable, EMULATOR,
                                  os.path.join(emulator_dir, "tty"))
        _written(root, "d1", "test-e1.sh",
                 'title: "e1", deploy: "$( hwut-emuflash e1.img )"',
                 '%s PING "RUN e1"\n' % talk,
                 "PONG e1.img\nOUT e1.img:e1\n")
        try:
            run(root, bin_dir, argv)
        finally:
            log = stopped(emulator_dir, process)
            remove_tree(root); remove_tree(bin_dir)
        print("    board sessions: %i, overlapping: %i"
              % (sum(1 for line in log if line.endswith("begin")),
                 overlap_n(log)))


def test_alone():
    """RETURN: None. A test that waits for another keeps the board as its
    deploy left it."""
    emulator_dir, process = board()
    root, bin_dir = tree(emulator_dir, directory_tuple=("d1", "d2"))
    _written(root, "d1", "test-slow.sh", 'title: "slow"', "sleep 2\necho x\n",
             "x\n")
    #  THE BOARD IS d1's OWN AFFAIR, not its directory's: 'slow' runs without.
    path = os.path.join(root, "d1", "TEST", "test-d1.sh")
    text = open(path).read().replace(
               'title: "d1"', 'title: "d1", tools: ["emuflash", "emu"]')
    with open(path, "w") as fh: fh.write(text)
    os.unlink(os.path.join(root, "d1", "hwut.conf"))
    with open(os.path.join(root, "d1", "TEST", "hwut.conf"), "w") as fh:
        fh.write('hwut {\n    dependency { "test-d1.sh": [ "test-slow.sh" ] '
                 '}\n}\n')
    try:
        run(root, bin_dir, ["--jobs=4"], sort_f=True)
    finally:
        stopped(emulator_dir, process)
        remove_tree(root); remove_tree(bin_dir)


def test_conflict():
    """RETURN: None. A dependency that needs the board between two tests of
    the application that has it alone: refused."""
    emulator_dir, process = board()
    root, bin_dir = tree(emulator_dir, directory_tuple=("d1",))
    _written(root, "d1", "x.sh", 'title: "x", choices: ["one", "two"], '
             'deploy: "$( hwut-emuflash x.img )"', "echo $1\n", None)
    _written(root, "d1", "y.sh", 'title: "y"', "echo y\n", None)
    for name in ("x.sh--one", "x.sh--two", "y.sh"):
        with open(os.path.join(root, "d1", "TEST", "GOOD", name + ".txt"),
                  "w") as fh:
            fh.write("%s\n<hwut-end>\n" % name.rpartition("-")[2][:3])
    with open(os.path.join(root, "d1", "TEST", "hwut.conf"), "w") as fh:
        fh.write('hwut {\n    dependency { "x.sh two": [ "y.sh" ], '
                 '"y.sh": [ "x.sh one" ] }\n}\n')
    try:
        run(root, bin_dir, ["--jobs=4"])
    finally:
        stopped(emulator_dir, process)
        remove_tree(root); remove_tree(bin_dir)


def test_tool():
    """RETURN: None. The flash tool's probe misses: the board's cases are
    skipped, the NOTE naming the program."""
    emulator_dir, process = board()
    root, bin_dir = tree(emulator_dir)
    os.unlink(os.path.join(bin_dir, "hwut-emuflash"))
    try:
        run(root, bin_dir, ["--jobs=1", "--deterministic"])
    finally:
        stopped(emulator_dir, process)
        remove_tree(root); remove_tree(bin_dir)


def test_scripts():
    """RETURN: None. A script per step, each logging its name in the
    root: the order shown; then a teardown that fails, said."""
    emulator_dir, process = board()
    entry = "".join(', %s: "$( sh steps.sh %s )"' % (step, step)
                    for step in ("setup", "launch", "shutdown", "teardown"))
    for failing_f in (False, True):
        root, bin_dir = tree(emulator_dir, entry)
        with open(os.path.join(root, "steps.sh"), "w") as fh:
            fh.write('echo $1 >> steps.log\n%s'
                     % ('test $1 != teardown || { echo stuck; exit 3; }\n'
                        if failing_f else ""))
        try:
            run(root, bin_dir, ["--jobs=1", "--deterministic"])
            path = os.path.join(root, "steps.log")
            step_list = open(path).read().split() \
                        if os.path.exists(path) else []
            print("    steps.log: %s" % (" ".join(step_list) or "(none)"))
        finally:
            remove_tree(root); remove_tree(bin_dir)
    stopped(emulator_dir, process)


def _red_d2(root, command):
    """RETURN: None. d2's test in 'root' rewritten: it runs 'command',
    then ends red -- exit 1, nothing on stderr."""
    path = os.path.join(root, "d2", "TEST", "test-d2.sh")
    with open(path, "w") as fh:
        fh.write('#! /bin/sh\n# @hwut { title: "d2", '
                 'deploy: "$( hwut-emuflash d2.img )" }\n%s\n'
                 'echo "<hwut-end>"\nexit 1\n' % command)


def _booked(root):
    """RETURN: None. Per directory of the board: its booked verdict, as
    the bookkeeper answers it."""
    sys.path.insert(0, os.path.dirname(config.HWUT_DIRECTORY))
    from hwut.engine.bookkeeper.api import Bookkeeper
    for name in ("d1", "d2", "d3"):
        directory = os.path.join(root, name, "TEST")
        entry = Bookkeeper(directory).result("test-%s.sh" % name, None) \
                if os.path.isfile(os.path.join(directory, "BOOK",
                                               "book.csv")) else None
        if entry is None or entry.get("verdict") is None:
            print("    book: test-%s.sh -- no verdict" % name)
        else:
            print("    book: test-%s.sh %s %s"
                  % (name, entry["verdict"].value, entry.get("report")))


def _three(command_of):
    """RETURN: None. d1, d2, d3 on the board, d2 ending red after
    'command_of(<tty path>)'; the run and the book shown."""
    emulator_dir, process = board()
    root, bin_dir = tree(emulator_dir, directory_tuple=("d1", "d2", "d3"))
    _red_d2(root, command_of(os.path.join(emulator_dir, "tty")))
    try:
        run(root, bin_dir, ["--jobs=1", "--deterministic"])
        _booked(root)
    finally:
        stopped(emulator_dir, process)
        remove_tree(root); remove_tree(bin_dir)


def test_lost():
    """RETURN: None. The board gone during the run: asked before the red
    case is booked; that case and the rest skipped, unbooked."""
    _three(lambda tty_path: "rm -f %s" % tty_path)


def test_red():
    """RETURN: None. A red case, the board still there: red, booked."""
    _three(lambda tty_path: "true")


def test_ready():
    """RETURN: None. A board's readiness, as 'hwut.help' asks it."""
    sys.path.insert(0, os.path.dirname(config.HWUT_DIRECTORY))
    from hwut.engine.orchestrator.exploration.toolbox_conf import read_toolbox
    from hwut.engine.platforms import LaunchedTool
    #  A PROBE THAT FAILS WITHOUT A WORD is named by its call. One that
    #  prints is quoted ('its probe says: ...', intend/59 N-38): what 'ls'
    #  says of a missing file differs by system, so it is not asked here.
    for probe in ("$( true )", "$( false )"):
        tool = read_toolbox('toolbox { emu { doc: "x", probe: "%s", jobs: 1 '
                            '} }' % probe, "toolbox.conf")[0]["emu"]
        print("probe %-30s %s" % (probe, LaunchedTool(tool, ".").is_ready()))


{"flash":   test_flash,
 "absent":  test_absent,
 "entry":   test_entry,
 "one-job": test_one_job,
 "alone":   test_alone,
 "conflict": test_conflict,
 "one-dir": test_one_dir,
 "tool":    test_tool,
 "scripts": test_scripts,
 "ready":   test_ready,
 "lost":    test_lost,
 "red":     test_red}[sys.argv[1]]()
print("SUCCESS: a board runs its tests here, one at a time.")
print("<hwut-end>")
