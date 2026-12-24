#! /usr/bin/env python3
#
# @hwut {
#     title:      "A 'probe' names its programs, per system, or a call"
#     choices {
#         system       { requirements: ["engine.orchestrator.plan.probe_per_system"] }
#         each         { requirements: ["engine.orchestrator.plan.probe_per_system"] }
#         call         { requirements: ["engine.orchestrator.plan.probe_per_system"] }
#         fault        { requirements: ["engine.orchestrator.plan.probe_per_system"] }
#         library      { requirements: ["engine.orchestrator.plan.probe_library"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*"] }
# }
#
# PURPOSE: the probe of a tool of this host, from 'HWUT_ROOT/tools.conf' to the
# run (spec/63 section 4; spec/50 D-12 before it; plan RATIONALE). What
# differs per system is a program's NAME ('pwsh' or 'powershell'): the entry
# says it in '@OS.<SYSTEM> { }'. A remote host's daemon probes the host's
# tools there (run test-remote-host.py 'probe').
#
# CHOICES: system, each, call, fault, library;
#
# system        'probe: "hwut-p-general"', and in '@OS.<this system> { }'
#               'probe: "hwut-p-mine"'. Only hwut-p-mine on PATH: the case
#               runs. Then hwut-p-general alone on PATH: it is skipped, never
#               booked, the NOTE naming hwut-p-mine (run O-55).
# each          'probe: ["hwut-a", "hwut-b"]': every one is needed.
# call          'probe: "$( hwut-ask yes )"': exit 0 is an answer, exit 1 none;
#               the NOTE names the call.
# fault         a probe that does not read: the run is refused before it
#               begins, the tool named.
# library       'probe: "library:hwutnolib"' (ruled 2026-12-18, intend/59
#               N-12: a page using 'hwut_vterm' needs 'libvterm'): no such
#               library: skipped, the NOTE saying 'not found', not 'not on
#               PATH'; then 'HWUT_LIBHWUTNOLIB' naming a file, as
#               'HWUT_LIBVTERM' names libvterm's: the case runs.
import os
import re
import subprocess
import sys
import tempfile
import config                                                     # noqa F401
from hwut.auxiliary import command                          # noqa E402
from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.support.test_writing.python import fixture_root   # noqa: E402
from hwut.support.test_writing.python import stand_in     # noqa: E402

SYSTEM = "OS." + command.system_name().upper()


def tree(probe):
    """RETURN: str, the root of a new tree: the toolbox 'local' promises
    'pwsh', whose definition holds 'probe'; t/TEST needs 'pwsh'."""
    root = tempfile.mkdtemp(prefix="hwut_probe_")
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    with fixture_root.opened(os.path.join(root, "HWUT_ROOT", "setup.conf")) as fh:
        fh.write('hwut {\n    toolboxes { local: ["pwsh"] }\n}\n')
    with open(os.path.join(root, "HWUT_ROOT", "tools.conf"), "w") as fh:
        fh.write('pwsh { doc: "PowerShell."\n       %s }\n' % probe)
    os.makedirs(os.path.join(root, "t", "TEST", "GOOD"))
    with open(os.path.join(root, "t", "hwut.conf"), "w") as fh:
        fh.write('hwut {\n    tools: ["pwsh"]\n}\n')
    path = os.path.join(root, "t", "TEST", "test-t.sh")
    with open(path, "w") as fh:
        fh.write('#! /bin/sh\n# @hwut { title: "t" }\necho t\n'
                 'echo "<hwut-end>"\n')
    os.chmod(path, 0o755)
    with open(os.path.join(root, "t", "TEST", "GOOD", "test-t.sh.txt"),
              "w") as fh:
        fh.write("t\n<hwut-end>\n")
    return root


def run(probe, program_list, title, variable_db=None):
    """RETURN: None. 'hwut.run' over a new tree whose probe is 'probe',
    the programs 'program_list' alone laid on PATH, the variables
    'variable_db' set."""
    root, bin_dir = tree(probe), tempfile.mkdtemp(prefix="hwut_probe_bin_")
    for name in program_list: stand_in.program(bin_dir, name)
    environment = dict(os.environ,
                       PATH=bin_dir + os.pathsep + os.environ["PATH"],
                       PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY),
                       **(variable_db or {}))
    try:
        done = subprocess.run([sys.executable, "-m", "hwut.services.run",
                               "--plain", "--jobs=1", "--deterministic"],
                              cwd=root, env=environment,
                              capture_output=True, text=True, timeout=120)
    finally:
        remove_tree(root, ignore_errors=True)
        remove_tree(bin_dir, ignore_errors=True)
    print("--- %s" % title)
    print("$ %s" % probe.replace(SYSTEM, "OS.<system>"))
    print("  on PATH: %s   [exit %i]" % (", ".join(program_list) or "none",
                                         done.returncode))
    for line in (done.stdout + done.stderr).splitlines():
        line = re.sub(r"\s+\|\|\d+$", "", line.replace(root, "<root>"))
        line = re.sub(r"\d+\.\d+ \[sec\].*$", "<t>", line.rstrip())
        if re.match(r"(END |RESULTS:|NOTE: |REFUSED| {6}\S|\s+\S.*"
                    r"does not provide)", line):
            print("    %s" % line)


def test_system():
    """RETURN: None. This system's word replaces the general one."""
    probe = 'probe: "hwut-p-general"\n       @%s { probe: "hwut-p-mine" }' \
            % SYSTEM
    run(probe, ["hwut-p-mine"], "this system's program on PATH")
    run(probe, ["hwut-p-general"], "the general one on PATH, not this "
                                   "system's")


def test_each():
    """RETURN: None. Every program of a list is needed."""
    probe = 'probe: ["hwut-a", "hwut-b"]'
    run(probe, ["hwut-a", "hwut-b"], "both on PATH")
    run(probe, ["hwut-b"], "one missing")


def test_call():
    """RETURN: None. A call answers by its exit status."""
    run('probe: "$( test 1 -eq 1 )"', [], "exit 0")
    run('probe: "$( test 1 -eq 2 )"', [], "exit 1")
    run('probe: "$( hwut-no-such )"', [], "no such program")


def test_fault():
    """RETURN: None. A probe that does not read refuses the run."""
    run('probe: "$( hwut-x | hwut-y )"', ["hwut-x", "hwut-y"], "a pipe")
    run('call: "hwut-x"', ["hwut-x"], "no probe")


def test_library():
    """RETURN: None. A 'library:' item is looked for by the loader, or
    named by 'HWUT_LIB<NAME>'."""
    run('probe: "library:hwutnolib"', [], "no such library")
    run('probe: "library:hwutnolib"', [], "the library named by HWUT_LIBHWUTNOLIB",
        {"HWUT_LIBHWUTNOLIB": os.path.abspath(__file__)})


{"system":       test_system,
 "each":         test_each,
 "call":         test_call,
 "fault":        test_fault,
 "library":      test_library}[sys.argv[1]]()
print("SUCCESS: a probe resolves its programs for the system it runs on.")
print("<hwut-end>")
