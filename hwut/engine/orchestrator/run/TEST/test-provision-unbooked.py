#! /usr/bin/env python3
#
# @hwut {
#     title:      "What this host cannot provide: skipped, never booked"
#     choices {
#         device      { requirements: ["engine.orchestrator.run.no_exit_status_reserved"] }
#         meant       { requirements: ["engine.orchestrator.run.no_exit_status_reserved"] }
#         interpreter { requirements: ["engine.orchestrator.run.provision_unbooked"] }
#         noxbit      { requirements: ["engine.orchestrator.run.failures_as_verdicts"] }
#         disk        { requirements: ["engine.orchestrator.run.provision_unbooked"] }
#         disk-low    { requirements: ["engine.orchestrator.run.provision_unbooked"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*"] }
# }
#
# PURPOSE: ruled 2026-12-08 (run RATIONALE O-43): an interpreter or
# program the platform does not hold and a disk without room are the
# PLATFORM's failures -- the case is skipped (its START closed by
# 'END ... [UNTESTED]', ruled 2026-12-09), it leaves NO row in 'book.csv' (a
# row standing from before stays as it was), it is counted 'untested', one
# NOTE per platform and cause after RESULTS, exit 4 (INCOMPLETE). A file
# without its x bit is the TEST's: red and booked
# 'test-app-launch-failed'.
#
# NO EXIT STATUS SAYS "THE PLATFORM FAILED" (intend/56, ruled 2026-12-16:
# "A test app should not judge the platform"; run O-69).
#
# MEASURED BEFORE (bundle 27): a '#!' naming an absent interpreter was
# 'test-app-launch-failed', red, booked false, exit 1.
# MEASURED BEFORE (5f28917): exit 77 was 'no-device [SKIP]', the row left
# 'true ok', NOTE "platform 'local' NOT FUNCTIONAL (provide): a device
# not reachable", exit 4; 'exit: 77' in a choice was refused "77 is
# reserved".
#
# CHOICES: device, meant, interpreter, noxbit, disk, disk-low;
#
# device       test-dev.sh, green and booked; then it writes to stderr
#              and exits 77 on 'local': behaviour -- red, booked false,
#              exit 1 (intend/56 K-2).
# meant        test-m77.sh states 'exit: 77' and exits 77: green, booked.
# interpreter  test-shb.nsi's language 'nosuch' names the interpreter
#              '/no/such/interpreter' in 'language-setup': the same, the
#              NOTE names the interpreter; no row is written. (Before
#              2026-12-20 its '#!' line named it; hwut reads none since,
#              exploration R-110.)
# noxbit       test-nox, marked 'executable: true' under 'apps', has no x
#              bit: red, booked 'false test-app-launch-failed', exit 1.
# disk         the disk floor above any disk ('free_disk_min_mb'): no
#              room -- the platform's (ruled 2026-12-09): no line, no row
#              written, the NOTE 'no room on the disk', exit 4. MEASURED
#              before (bundle 28): 'disk-short' red, unbooked, exit 1.
# disk-low     THE FLOOR FALLS UNDER A RUNNING CASE (intend/80 o-6, ruled
#              2026-12-27: "when a disk freespace is below limit, the
#              reason may be anything ... a failure of the host to fulfill
#              its responsibility to provide the toolbox"). test-fill.sh,
#              green and booked; then, while it runs, the free space falls
#              from 10000 MB to 100, the floor stands at 1000. Nothing of
#              it is the case's own. The supervisor ends the case: the
#              HOST's -- 'no-disk [UNTESTED]', the row of before stays as it
#              was, the NOTE, exit 4. MEASURED before (main 1fe08ac7):
#              'no-disk [FAIL]', booked 'false test-app-disk-low'.
#              THE DISK IS THE PAGE'S OWN WORD: the run asks a file for the
#              free space ('_RUN_ON_A_STATED_DISK'), and the case writes
#              into it; what else the machine writes or frees is not
#              seen. That the free space of a real disk is asked, 'disk'
#              shows. MEASURED before (c51be2b8): the floor was set from
#              the real disk, the case was to write 400 MB; hwut's limit
#              of 10 MB for a file stopped it, and the nominal held that
#              -- 'stderr [FAIL]'. On a runner of GitHub its neighbours
#              took the disk below the floor: red, twice of two.
import os
import re
import subprocess
import sys
import tempfile
import config                                                     # noqa F401
from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.support.test_writing.python import fixture_root   # noqa: E402
from hwut.auxiliary.shown_path import root_masked  # noqa E402


def tree(setup="hwut {\n}\n"):
    """RETURN: str, the root of a new tree, its 'setup.conf' 'setup': one
    TEST directory holding test-ok.sh, green and recorded."""
    root = tempfile.mkdtemp(prefix="hwut_provision_")
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    with fixture_root.opened(os.path.join(root, "HWUT_ROOT", "setup.conf")) as fh:
        fh.write(setup)
    os.makedirs(os.path.join(root, "TEST", "GOOD"))
    test(root, "test-ok.sh", "#! /bin/sh\n", 'echo x\necho "<hwut-end>"\n')
    return root


def test(root, name, shebang, body, mode=0o755):
    """RETURN: None. The test 'name' with its '@hwut' header and GOOD."""
    path = os.path.join(root, "TEST", name)
    with open(path, "w") as fh:
        fh.write('%s# @hwut { title: "%s" }\n%s' % (shebang, name, body))
    os.chmod(path, mode)
    with open(os.path.join(root, "TEST", "GOOD", name + ".txt"), "w") as fh:
        fh.write("x\n<hwut-end>\n")


#  'hwut.run' ON A DISK WHOSE FREE SPACE A FILE STATES: the first word is
#  that file, it holds the megabytes. hwut asks 'shutil.disk_usage' at both
#  places: before a case starts, and while it runs.
_RUN_ON_A_STATED_DISK = """import shutil, sys
from collections import namedtuple
stated = sys.argv.pop(1)
def disk_usage(path):
    with open(stated) as handle: free = int(handle.read()) * 1024 * 1024
    return namedtuple("usage", "total used free")(2 * free, free, free)
shutil.disk_usage = disk_usage
from hwut.services.run import main
sys.exit(main(sys.argv[1:]))
"""


def run(root, disk=None):
    """RETURN: None. 'hwut.run' in the TEST directory: its exit, the case
    lines, RESULTS and the NOTEs. 'disk': the file that states the free
    space; None: the disk of this machine."""
    start = ["-m", "hwut.services.run"] if disk is None \
            else ["-c", _RUN_ON_A_STATED_DISK, disk]
    done = subprocess.run([sys.executable, *start,
                           "--plain", "--jobs=1", "--deterministic"],
                          cwd=os.path.join(root, "TEST"),
                          env=dict(os.environ, PYTHONPATH=os.path.dirname(
                              config.HWUT_DIRECTORY)),
                          capture_output=True, text=True)
    print("$ hwut.run   [exit %i]" % done.returncode)
    for line in (done.stdout + done.stderr).splitlines():
        if re.match(r"(START|END |SKIP |      [a-z]|RESULTS:|      See )", line) \
           or line.startswith("NOTE: "):
            line = re.sub(r", [0-9.]+ \[sec\].*$", "", line)
            line = re.sub(r"free \d+ MB", "free <n> MB", line)
            line = re.sub(r"floor \d+ MB", "floor <n> MB", line)
            line = re.sub(r"\s+\|\|\d+$", "", root_masked(line, root, "<root>"))
            print("    %s" % line.rstrip())


def book(root):
    """RETURN: None. The booked verdicts: test, verdict, report -- as the
    bookkeeper answers them, from the revision's record (B-35)."""
    from hwut.engine.bookkeeper.api import Bookkeeper
    directory = os.path.join(root, "TEST")
    if not os.path.isfile(os.path.join(directory, "BOOK", "book.csv")):
        print("    book: none written")
        return
    bookkeeper = Bookkeeper(directory)
    for test in sorted(bookkeeper.book()):
        if not test.startswith("test-"): continue
        entry = bookkeeper.result(test, None)
        if entry is None or entry.get("verdict") is None: continue
        print("    book: %s %s %s" % (test, entry["verdict"].value,
                                      entry.get("report")))


def test_device(root):
    """RETURN: bool. Exit 77 is behaviour: red, booked."""
    test(root, "test-dev.sh", "#! /bin/sh\n", 'echo x\necho "<hwut-end>"\n')
    run(root)
    test(root, "test-dev.sh", "#! /bin/sh\n",
         'echo "serial: no board on /dev/ttyUSB0" >&2\nexit 77\n')
    run(root)
    book(root)
    return True


def test_meant(root):
    """RETURN: bool. 'exit: 77' stated and met: green, booked."""
    path = os.path.join(root, "TEST", "test-m77.sh")
    with open(path, "w") as fh:
        fh.write('#! /bin/sh\n# @hwut { title: "m77", exit: 77 }\n'
                 'echo x\necho "<hwut-end>"\nexit 77\n')
    os.chmod(path, 0o755)
    with open(os.path.join(root, "TEST", "GOOD", "test-m77.sh.txt"),
              "w") as fh:
        fh.write("x\n<hwut-end>\n")
    run(root)
    book(root)
    return True


def test_interpreter(root):
    """RETURN: bool. An interpreter the platform lacks: skipped, no row."""
    test(root, "test-shb.nsi", "", "echo x\n")
    run(root)
    book(root)
    return True


def test_noxbit(root):
    """RETURN: bool. No x bit on a file started as it stands: the test's
    own fault, booked red."""
    path = os.path.join(root, "TEST", "test-nox")
    with open(path, "w") as fh: fh.write("echo x\n")
    os.chmod(path, 0o644)
    with open(os.path.join(root, "TEST", "GOOD", "test-nox.txt"), "w") as fh:
        fh.write("x\n<hwut-end>\n")
    with open(os.path.join(root, "TEST", "hwut.conf"), "w") as fh:
        fh.write('hwut { apps { "test-nox" { title: "test-nox"\n'
                 '                            executable: true } } }\n')
    run(root)
    book(root)
    return True


def test_disk(root):
    """RETURN: bool. No room on the disk: skipped, no row."""
    run(root)
    book(root)
    return True


def test_disk_low(root):
    """RETURN: bool. The disk falls below its floor under a running case:
    the host's -- skipped, the row of before stays."""
    directory = os.path.join(root, "TEST")
    for name in ("test-ok.sh", os.path.join("GOOD", "test-ok.sh.txt")):
        os.remove(os.path.join(directory, name))
    path = os.path.join(directory, "test-fill.sh")
    with open(path, "w") as fh:
        fh.write('#! /bin/sh\n'
                 '# @hwut { title: "test-fill.sh" }\n'
                 'if [ -f ../fill.go ]; then\n'
                 '    echo 100 > ../free.new; mv ../free.new ../free.txt\n'
                 '    sleep 20\n'
                 'fi\n'
                 'echo x\necho "<hwut-end>"\n')
    os.chmod(path, 0o755)
    with open(os.path.join(directory, "GOOD", "test-fill.sh.txt"), "w") as fh:
        fh.write("x\n<hwut-end>\n")
    disk = os.path.join(root, "free.txt")
    with open(disk, "w") as fh: fh.write("10000")
    run(root, disk)
    book(root)
    with fixture_root.opened(os.path.join(root, "HWUT_ROOT",
                                          "setup.conf")) as fh:
        fh.write("hwut {\n    free_disk_min_mb: 1000\n}\n")
    with open(os.path.join(root, "fill.go"), "w"): pass
    run(root, disk)
    book(root)
    return True


ROOT = {"disk":        tree("hwut {\n    free_disk_min_mb: 999999999\n}\n"),
        #  A LANGUAGE WHOSE INTERPRETER THIS MACHINE LACKS (R-110: the
        #  configuration names it).
        "interpreter": tree("hwut {\n"
                            "    language-setup {\n"
                            "        bash   { extensions: [\".sh\"] }\n"
                            "        nosuch { extensions:  [\".nsi\"]\n"
                            "                 interpreter: \"$( /no/such/interpreter )\" }\n"
                            "    }\n"
                            "}\n")}.get(sys.argv[1]) or tree()
try:
    ok_f = {"device": test_device, "meant": test_meant,
            "interpreter": test_interpreter,
            "noxbit": test_noxbit, "disk": test_disk,
            "disk-low": test_disk_low}[sys.argv[1]](ROOT)
finally:
    remove_tree(ROOT, ignore_errors=True)
print("SUCCESS: the platform's failures leave the book alone; the test's "
      "are booked." if ok_f else "FAILURE")
print("<hwut-end>")
