#! /usr/bin/env python3
#
# @hwut {
#     title      = "What the platform cannot provide: skipped, never booked"
#     choices {
#         device      { features = ["engine.orchestrator.run.provision_unbooked"] }
#         interpreter { features = ["engine.orchestrator.run.provision_unbooked"] }
#         noxbit      { features = ["engine.orchestrator.run.failures_as_verdicts"] }
#         disk        { features = ["engine.orchestrator.run.provision_unbooked"] }
#     }
#     tolerance { eq_pattern = ["SUCCESS.*"] }
# }
#
# PURPOSE: ruled 2026-12-08 (run RATIONALE O-43): a device not reachable
# (the application exits 77) and an interpreter or program the platform
# does not hold are the PLATFORM's failures -- the case is skipped (its
# START closed by 'END ... no-device [SKIP]', ruled 2026-12-09), it
# leaves NO row in 'book.csv' (a row standing from before stays as it
# was), it is counted 'skip', one NOTE per platform and cause after
# RESULTS, exit 4 (INCOMPLETE). A file without its x bit is the TEST's:
# red and booked 'test-app-launch-failed'.
#
# MEASURED BEFORE (bundle 27): 77 was 'device-unreachable', red, booked
# false; a '#!' naming an absent interpreter was 'test-app-launch-failed',
# red, booked false; both exit 1.
#
# CHOICES: device, interpreter, noxbit, disk;
#
# device       test-dev.sh, green and booked; then it exits 77: no line,
#              its row still 'true ok', '1 ok, 0 fail, 1 skip', the NOTE
#              names the device's stderr, exit 4.
# interpreter  test-shb.sh's '#!' names '/no/such/interpreter': the same,
#              the NOTE names the interpreter; no row is written.
# noxbit       test-nox.sh has no x bit and no language calls it: red,
#              booked 'false test-app-launch-failed', exit 1.
# disk         the disk floor above any disk ('free_disk_min_mb'): no
#              room -- the platform's (ruled 2026-12-09): no line, no row
#              written, the NOTE 'no room on the disk', exit 4. MEASURED
#              before (bundle 28): 'disk-short' red, unbooked, exit 1.
import os
import re
import shutil
import subprocess
import sys
import tempfile
import config                                                     # noqa F401


def tree(setup="hwut {\n}\n"):
    """RETURN: str, the root of a new tree, its 'setup.conf' 'setup': one
    TEST directory holding test-ok.sh, green and recorded."""
    root = tempfile.mkdtemp(prefix="hwut_provision_")
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    with open(os.path.join(root, "HWUT_ROOT", "setup.conf"), "w") as fh:
        fh.write(setup)
    os.makedirs(os.path.join(root, "TEST", "GOOD"))
    test(root, "test-ok.sh", "#! /bin/sh\n", 'echo x\necho "<hwut-end>"\n')
    return root


def test(root, name, shebang, body, mode=0o755):
    """RETURN: None. The test 'name' with its '@hwut' header and GOOD."""
    path = os.path.join(root, "TEST", name)
    with open(path, "w") as fh:
        fh.write('%s# @hwut { title = "%s" }\n%s' % (shebang, name, body))
    os.chmod(path, mode)
    with open(os.path.join(root, "TEST", "GOOD", name + ".txt"), "w") as fh:
        fh.write("x\n<hwut-end>\n")


def run(root):
    """RETURN: None. 'hwut.run' in the TEST directory: its exit, the case
    lines, RESULTS and the NOTEs."""
    done = subprocess.run([sys.executable, "-m", "hwut.services.run",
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
            line = re.sub(r"\s+\|\|\d+$", "", line.replace(root, "<root>"))
            print("    %s" % line.rstrip())


def book(root):
    """RETURN: None. The book's rows: test, verdict, report."""
    path = os.path.join(root, "TEST", "GOOD", "book.csv")
    if not os.path.isfile(path):
        print("    book: none written")
        return
    with open(path) as fh:
        for line in fh:
            cell_list = line.strip().split(";")
            if len(cell_list) > 3 and cell_list[0].startswith("test-"):
                print("    book: %s %s %s" % tuple(cell_list[0:1]
                                                    + cell_list[2:4]))


def test_device(root):
    """RETURN: bool. A device not reachable: skipped, the row stays."""
    test(root, "test-dev.sh", "#! /bin/sh\n", 'echo x\necho "<hwut-end>"\n')
    run(root)
    test(root, "test-dev.sh", "#! /bin/sh\n",
         'echo "serial: no board on /dev/ttyUSB0" >&2\nexit 77\n')
    run(root)
    book(root)
    return True


def test_interpreter(root):
    """RETURN: bool. An interpreter the platform lacks: skipped, no row."""
    test(root, "test-shb.sh", "#! /no/such/interpreter\n", "echo x\n")
    run(root)
    book(root)
    return True


def test_noxbit(root):
    """RETURN: bool. No x bit: the test's own fault, booked red."""
    test(root, "test-nox.sh", "", "echo x\n", mode=0o644)
    run(root)
    book(root)
    return True


def test_disk(root):
    """RETURN: bool. No room on the disk: skipped, no row."""
    run(root)
    book(root)
    return True


if "--hwut-info" in sys.argv:
    print("What the platform cannot provide: skipped, never booked;")
    print("CHOICES: device, interpreter, noxbit, disk;")
    sys.exit(0)

ROOT = tree() if sys.argv[1] != "disk" \
       else tree("hwut {\n    free_disk_min_mb = 999999999\n}\n")
try:
    ok_f = {"device": test_device, "interpreter": test_interpreter,
            "noxbit": test_noxbit, "disk": test_disk}[sys.argv[1]](ROOT)
finally:
    shutil.rmtree(ROOT, ignore_errors=True)
print("SUCCESS: the platform's failures leave the book alone; the test's "
      "are booked." if ok_f else "FAILURE")
print("<hwut-end>")
