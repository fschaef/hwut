#! /usr/bin/env python3
#
# @hwut {
#     title      = "A 'probe:' names its programs per system and may offer alternatives"
#     choices {
#         system       { features = ["engine.orchestrator.plan.probe_per_system"] }
#         alternatives { features = ["engine.orchestrator.plan.probe_per_system"] }
#         fault        { features = ["engine.orchestrator.plan.probe_per_system"] }
#     }
#     tolerance { eq_pattern = ["SUCCESS.*"] }
# }
#
# PURPOSE: spec/50 D-12, plan/50 PF-6b (approved 2026-12-09: "Both pf are
# good as proposed"); plan RATIONALE PL-n. What differs per system is a
# program's NAME ('pwsh' or 'powershell'); a 'probe:' line says it:
#
#     probe: <programs> [| <system>: <programs>] ...
#
# The part before the first '|' holds in general; '<system>: ...' replaces
# it on that system ('linux', 'windows', 'darwin': Python's
# platform.system(), lower case). A program is one name or ALTERNATIVES
# joined by commas, any one of which is enough. Resolved where the tool
# runs: here for 'local'; a remote host's daemon probes the host's tools
# there (run test-remote-host.py 'probe').
#
# MEASURED BEFORE (bundle 33): a 'probe:' was a list of names, every one
# needed; 'pwsh | windows: pwsh, powershell' probed the programs 'pwsh',
# '|', 'windows:', 'pwsh,' and 'powershell'.
#
# CHOICES: system, alternatives, fault;
#
# system        tools.rst: 'probe: hwut-p-general | <this system>:
#               hwut-p-mine | elsewhere: hwut-p-other'. Only hwut-p-mine
#               on PATH: the case runs. Then hwut-p-general alone on
#               PATH: it is skipped, never booked, the NOTE naming
#               hwut-p-mine (run O-55) -- the general part does not
#               stand in for this system's.
# alternatives  'probe: hwut-a1, hwut-a2  hwut-b': hwut-a2 and hwut-b on
#               PATH: runs; hwut-b alone: skipped, 'hwut-a1 or hwut-a2'.
# fault         'probe: hwut-x | windows hwut-y' (no ':'): the run is
#               refused before it begins, the tool and the part named.
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import config                                                     # noqa F401

SYSTEM = platform.system().lower()


def tree(probe):
    """RETURN: str, the root of a new tree: 'local' announces 'pwsh',
    whose 'probe:' line is 'probe'; t/TEST requires 'pwsh'."""
    root = tempfile.mkdtemp(prefix="hwut_probe_")
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    with open(os.path.join(root, "HWUT_ROOT", "setup.conf"), "w") as fh:
        fh.write('hwut {\n    platform = [ { name = "local", tools = '
                 '["pwsh"] } ]\n}\n')
    with open(os.path.join(root, "HWUT_ROOT", "tools.rst"), "w") as fh:
        fh.write("[[pwsh]]\n    PowerShell.\n    probe: %s\n" % probe)
    os.makedirs(os.path.join(root, "t", "TEST", "GOOD"))
    with open(os.path.join(root, "t", "hwut.conf"), "w") as fh:
        fh.write('hwut {\n    requires = ["pwsh"]\n}\n')
    path = os.path.join(root, "t", "TEST", "test-t.sh")
    with open(path, "w") as fh:
        fh.write('#! /bin/sh\n# @hwut { title = "t" }\necho t\n'
                 'echo "<hwut-end>"\n')
    os.chmod(path, 0o755)
    with open(os.path.join(root, "t", "TEST", "GOOD", "test-t.sh.txt"),
              "w") as fh:
        fh.write("t\n<hwut-end>\n")
    return root


def run(probe, program_list, title):
    """RETURN: None. 'hwut.run' over a new tree whose probe is 'probe',
    the programs 'program_list' alone laid on PATH."""
    root, bin_dir = tree(probe), tempfile.mkdtemp(prefix="hwut_probe_bin_")
    for name in program_list:
        with open(os.path.join(bin_dir, name), "w") as fh:
            fh.write("#! /bin/sh\nexit 0\n")
        os.chmod(os.path.join(bin_dir, name), 0o755)
    environment = dict(os.environ,
                       PATH=bin_dir + os.pathsep + os.environ["PATH"],
                       PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY))
    try:
        done = subprocess.run([sys.executable, "-m", "hwut.services.run",
                               "--plain", "--jobs=1", "--deterministic"],
                              cwd=root, env=environment,
                              capture_output=True, text=True, timeout=120)
    finally:
        shutil.rmtree(root, ignore_errors=True)
        shutil.rmtree(bin_dir, ignore_errors=True)
    print("--- %s" % title)
    print("$ probe: %s" % probe.replace(SYSTEM + ":", "<system>:"))
    print("  on PATH: %s   [exit %i]" % (", ".join(program_list),
                                         done.returncode))
    for line in (done.stdout + done.stderr).splitlines():
        line = re.sub(r"\s+\|\|\d+$", "", line.replace(root, "<root>"))
        line = re.sub(r"\d+\.\d+ \[sec\].*$", "<t>", line.rstrip())
        if re.match(r"(END |RESULTS:|NOTE: |REFUSED| {6}\S|\s+\S.*"
                    r"does not provide)", line):
            print("    %s" % line)


def test_system():
    """RETURN: None. This system's part replaces the general one."""
    probe = "hwut-p-general | %s: hwut-p-mine | elsewhere: hwut-p-other" \
            % SYSTEM
    run(probe, ["hwut-p-mine"], "this system's program on PATH")
    run(probe, ["hwut-p-general", "hwut-p-other"],
        "the general and another system's on PATH, not this system's")


def test_alternatives():
    """RETURN: None. Any one of 'a, b' is enough."""
    probe = "hwut-a1, hwut-a2  hwut-b"
    run(probe, ["hwut-a2", "hwut-b"], "one alternative and the other "
                                      "program on PATH")
    run(probe, ["hwut-b"], "no alternative on PATH")


def test_fault():
    """RETURN: None. A part that does not read refuses the run."""
    run("hwut-x | windows hwut-y", ["hwut-x", "hwut-y"],
        "a system part without ':'")


if "--hwut-info" in sys.argv:
    print("A 'probe:' names its programs per system and may offer "
          "alternatives;")
    print("CHOICES: system, alternatives, fault;")
    sys.exit(0)

{"system":       test_system,
 "alternatives": test_alternatives,
 "fault":        test_fault}[sys.argv[1]]()
print("SUCCESS: a probe resolves its programs for the system it runs on.")
print("<hwut-end>")
