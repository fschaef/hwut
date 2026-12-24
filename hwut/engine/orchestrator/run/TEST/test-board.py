#! /usr/bin/env python3
#
# @hwut {
#     title:      "A board: checked by its command, flashed by a deploy, one job"
#     choices {
#         flash   { requirements: ["engine.orchestrator.run.board"] }
#         absent  { requirements: ["engine.orchestrator.run.board"] }
#         entry   { requirements: ["engine.orchestrator.run.board"] }
#         one-job { requirements: ["engine.orchestrator.run.board"] }
#         tool    { requirements: ["engine.orchestrator.run.board", "engine.orchestrator.plan.probe_per_system"] }
#         scripts { requirements: ["engine.orchestrator.run.board", "engine.platforms.step_scripts"] }
#         ready   { requirements: ["engine.orchestrator.run.board"] }
#         lost    { requirements: ["engine.orchestrator.run.platform_lost_unbooked"] }
#         red     { requirements: ["engine.orchestrator.run.platform_lost_unbooked"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*"] }
# }
#
# PURPOSE: plan/50 PF-7, spec/50 section 8, LISTS 3.1 (approved
# 2026-12-09: "Both pf are good as proposed"); run RATIONALE O-49. A
# 'board' entry states a 'check' command; hwut is not on the line between
# a test and its board: the flash is the application's deploy, here; the
# test talks to the board itself. One board, one job.
#
# THE BOARD IS AN EMULATOR ON A PSEUDO-TERMINAL (board_emulator.py): it is
# reached by a path, as a serial board is; it logs every session and
# marks one OPENED while another stands.
#
# MEASURED BEFORE (bundle 34): 'board' was "kind 'board' is not known --
# known: container".
#
# CHOICES: flash, absent, entry, one-job, tool, scripts, ready;
#
# flash    the board there: 'check' passes; d1's deploy flashes 'd1.img'
#          over the tty, its test asks the board and finds the image;
#          END [OK], exit 0.
# absent   no tty: 'check' exits 1 -- NOT AVAILABLE, the board's case
#          skipped, not booked, the NOTE naming the command and its last
#          line, exit 4; the local case runs (ruled 2026-12-11, run O-59; refused, exit 2 before).
# entry    a board without 'check': a fault at its entry, by its line;
#          with d1/ requiring the board's tool, the run is refused 'no
#          platform offers it' -- and the refusal names the entry's fault
#          (plan/50 P-7, 2026-12-10; before: the fault was not named).
# one-job  d1, d2, d3 on the board, a/ local, '--jobs=4': every case ok;
#          the board's sessions -- three flashes, three tests -- never
#          overlap. The instrument checked first: two sessions started
#          at once by hand DO overlap.
# tool     the flash tool's probe finds no program here: the board's
#          cases skipped, never booked, the NOTE 'platform emu does not
#          provide tool emuflash', exit 4 -- a board's tools are this
#          machine's; a tool missing is the platform's (run O-55).
# scripts  every step a script of the entry (ruled 2026-12-10, run O-56):
#          each appends its name to 'steps.log' in the root -- check,
#          setup, launch, shutdown, teardown, in that order of first
#          appearance (a check may be asked any number of times, U-75:
#          not counted); then a 'teardown' that exits 3: NOT REMOVABLE
#          said, the cases ok, exit 4 (the platform's, O-43). MEASURED before (07afff0 + bundle 41): 'setup' was
#          "not a 'board' key", and a 'teardown' never ran -- no TEARDOWN
#          task was planned.
# ready    'is_ready', which 'hwut.help' asks of every platform a
#          directory needs: a board whose check passes, and one whose
#          check fails -- (False, the remedy). MEASURED before (07afff0
#          + bundle 44): AttributeError, 'Board' had no 'is_ready';
#          'hwut.help' crashed on a tree with a board (run O-58).
# lost     the board drops out DURING the run (intend/56 o-1, ruled
#          2026-12-16 (b2); run O-69): d1 green; d2's test takes the tty
#          away and ends red -- the board's 'check' is asked BEFORE the
#          case is booked and fails: d2 closed 'END ... [SKIP]', d3 never
#          run, neither in the book, NOTE 'NOT FUNCTIONAL (active)',
#          exit 4. The test application said nothing about the board:
#          it exited 1. MEASURED before (5f28917): 'Board' had no
#          'functional'; d2 'exit-status [FAIL]', BOOKED false; d3's
#          deploy 'no-device [SKIP]' by the emulator's exit 77, two
#          NOTEs "a device not reachable", exit 4.
# red      the same d2 ends red with the board STILL THERE: the check
#          passes -- red, booked false, d3 runs, exit 1.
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

HERE     = os.path.dirname(os.path.abspath(__file__))
EMULATOR = os.path.join(HERE, "board_emulator.py")


def board():
    """RETURN: (str, Popen), the emulator's directory and process; its
    tty stands as '<directory>/tty'."""
    directory = tempfile.mkdtemp(prefix="hwut_board_emu_")
    process   = subprocess.Popen([sys.executable, EMULATOR, "serve",
                                  directory])
    #  WAIT AS LONG AS THE EMULATOR LIVES, up to 60 s: under a full meta
    #  pass a 5 s bound ran out, the pty stood not yet, and the page died
    #  before its first line (MEASURED 2026-12-12, bundle 48's gate:
    #  'one-job ... stderr [FAIL]', steady 8 of 8 alone).
    deadline = time.monotonic() + 60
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


def tree(emulator_dir, board_entry=None, directory_tuple=("d1",)):
    """RETURN: (str, str), a new tree's root and a bin directory holding
    'hwut-emuflash': 'local' and the board 'emu' (entry 'board_entry',
    its check the tty's being there, by default); each directory of
    'directory_tuple' needs 'emuflash' and holds a test deployed by
    it; a/ runs here."""
    root, bin_dir = tempfile.mkdtemp(prefix="hwut_board_"), \
                    tempfile.mkdtemp(prefix="hwut_board_bin_")
    tty_path = os.path.join(emulator_dir, "tty")
    talk     = "%s %s talk %s" % (sys.executable, EMULATOR, tty_path)
    with open(os.path.join(bin_dir, "hwut-emuflash"), "w") as fh:
        fh.write('#! /bin/sh\nexec %s "FLASH $1"\n' % talk)
    os.chmod(os.path.join(bin_dir, "hwut-emuflash"), 0o755)
    entry = board_entry or 'check: "test -e %s"' % tty_path
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    with fixture_root.opened(os.path.join(root, "HWUT_ROOT", "setup.conf")) as fh:
        fh.write('hwut {\n    toolboxes { local: [] }\n    platform: [ { name: '
                 '"emu", kind: "board", %s, tools: ["emuflash"] } ]\n}\n'
                 % entry)
    with open(os.path.join(root, "HWUT_ROOT", "tools.conf"), "w") as fh:
        fh.write('emuflash { doc: "The emulator\'s flash.", '
                 'probe: "hwut-emuflash" }\n')
    for name in directory_tuple + ("a",):
        test_dir = os.path.join(root, name, "TEST")
        os.makedirs(os.path.join(test_dir, "GOOD"))
        if name != "a":
            with open(os.path.join(root, name, "hwut.conf"), "w") as fh:
                fh.write('hwut {\n    tools: ["emuflash"]\n}\n')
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
                          capture_output=True, text=True, timeout=180)
    shown = []
    for line in (done.stdout + done.stderr).splitlines():
        line = line.replace(root, "<root>").replace(
                   tempfile.gettempdir(), "<tmp>")
        line = re.sub(r"hwut_board_emu_\w+", "<emu>", line)
        line = re.sub(r"\s+\|\|\d+$", "", line)
        line = re.sub(r"\d+\.\d+ \[sec\].*$", "<t>", line.rstrip())
        if re.match(r"(END |SKIP |RESULTS:|NOTE: |REFUSED|ERROR |"
                    r"\s+\S.*does not provide)", line):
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
    process.wait(timeout=10)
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
    """RETURN: None. A board without 'check' is refused at its entry."""
    emulator_dir = tempfile.mkdtemp(prefix="hwut_board_emu_")
    for directory_tuple in ((), ("d1",)):
        root, bin_dir = tree(emulator_dir, board_entry='launch: "true"',
                             directory_tuple=directory_tuple)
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
    talk = [sys.executable, EMULATOR, "talk",
            os.path.join(emulator_dir, "tty"), "PING"]
    pair = [subprocess.Popen(talk, stdout=subprocess.DEVNULL)
            for _ in range(2)]
    for one in pair: one.wait(timeout=30)
    #  TWO CLIENTS ON ONE pty MAY READ EACH OTHER'S ANSWERS: a session's
    #  CLOSE can be lost, and the emulator would count every later one as
    #  overlapping. The run below gets a fresh board.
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
    tty_path = os.path.join(emulator_dir, "tty")
    entry = ", ".join('%s: "echo %s >> steps.log%s"'
                      % (step, step, " && test -e %s" % tty_path
                                     if step == "check" else "")
                      for step in ("check", "setup", "launch", "shutdown",
                                   "teardown"))
    for failing_f in (False, True):
        root, bin_dir = tree(emulator_dir, board_entry=entry if not failing_f
                             else entry.replace('teardown: "echo teardown '
                                                '>> steps.log"',
                                                'teardown: "echo stuck; '
                                                'exit 3"'))
        try:
            run(root, bin_dir, ["--jobs=1", "--deterministic"])
            path = os.path.join(root, "steps.log")
            step_list = open(path).read().split() \
                        if os.path.exists(path) else []
            print("    steps.log, first seen: %s"
                  % (" ".join(dict.fromkeys(step_list)) or "(none)"))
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
    from hwut.engine import platforms
    for check in ("true", "echo no probe attached >&2; exit 2"):
        print("check %-40s %s" % (repr(check), platforms.of(
            "emu", {"kind": "board", "check": check}).is_ready()))


{"flash":   test_flash,
 "absent":  test_absent,
 "entry":   test_entry,
 "one-job": test_one_job,
 "tool":    test_tool,
 "scripts": test_scripts,
 "ready":   test_ready,
 "lost":    test_lost,
 "red":     test_red}[sys.argv[1]]()
print("SUCCESS: a board runs its tests here, one at a time.")
print("<hwut-end>")
