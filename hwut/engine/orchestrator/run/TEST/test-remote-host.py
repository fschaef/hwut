#! /usr/bin/env python3
#
# @hwut {
#     title:      "A container used as a remote host: its daemon does the part"
#     choices {
#         host        { requirements: ["engine.orchestrator.run.remote_host"] }
#         foreign     { requirements: ["engine.orchestrator.run.remote_host"] }
#         silent      { requirements: ["engine.orchestrator.run.remote_host"] }
#         unavailable { requirements: ["engine.orchestrator.run.remote_host"] }
#         probe       { requirements: ["engine.orchestrator.run.remote_host", "engine.orchestrator.plan.probe_per_system"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*"] }
# }
#
# PURPOSE: plan/50 PF-6, spec/50 section 9 (U-58 .. U-65, U-60), specified
# 2026-12-09 from LISTS section 4. A container whose entry says 'role =
# "host"' is a REMOTE HOST: the cases bound to it leave the near plan and
# go to its DAEMON -- a real hwut without display -- as one part, the near
# run's own command line; the daemon runs them, its case events come back
# into the near console, and every record is BOOKED HERE (U-37). Nothing
# of the toolbox's scheme (section 7) is involved.
#
# THE ENGINE IS A STAND-IN (P-2: no container engine here): 'podman' runs
# 'exec' on this machine, in '-w', with '-e', its PATH led by the tools
# the image holds ('ghdl'). 'foreign' and 'silent' make it start a daemon
# of its own instead of hwut's.
#
# MEASURED BEFORE (bundle 32): 'role' was "not a 'container' key"; the
# far 'hwut.run' had gone (bundle 24).
#
# CHOICES: host, foreign, silent, unavailable, probe;
#
# host        a/TEST on local, b/TEST needs 'ghdl', which only the host
#             'linux' offers: a runs here, b on the host; both END [OK];
#             b's row stands in b's book (no platform: P-4); exit 0.
# foreign     the daemon answers with another compare: NOT LAUNCHABLE --
#             "never talk to a host without a certified compare" (U-61);
#             a runs, the host's part does not; NOTE, exit 4.
# silent      the daemon answers 'ready', then falls silent: after three
#             heartbeats NOT FUNCTIONAL; NOTE, exit 4.
# unavailable the image stands nowhere and no recipe: NOT AVAILABLE,
#             the host's part skipped, not booked, the NOTE, exit 4; the
#             local case runs (ruled 2026-12-11, run O-59; refused,
#             exit 2 before).
# probe       D-12, PF-6b: the host's tools are probed ON THE HOST, by its
#             daemon. tools.conf 'probe: "ghdl"' -- found in the image: b
#             runs. 'probe: ghdl hwut-ghdl-lib' -- the image lacks the
#             second: b is skipped there, never booked, the NOTE 'platform
#             linux does not provide tool ghdl', exit 4 (run O-55).
#             Nothing is probed for the host on the near side.
import os
import re
import subprocess
import sys
import tempfile
import config                                                     # noqa F401
from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.support.test_writing.python import fixture_root   # noqa: E402
from hwut.support.test_writing.python import stand_in       # noqa: E402

PODMAN = """import os, sys
here = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[1:]
if argv[:2] == ["image", "inspect"]:
    sys.exit(1 if os.path.exists(os.path.join(here, "no-image")) else 0)
if argv[:2] == ["container", "inspect"]: sys.exit(0)
if argv[0] == "run": print("c0ffee"); sys.exit(0)
if argv[:2] == ["rm", "-f"] or argv[0] == "stop": sys.exit(0)
if argv[0] == "exec":
    i, cwd, env = 1, None, dict(os.environ)
    while argv[i].startswith("-"):
        if argv[i] == "-w": cwd = argv[i + 1]; i += 2; continue
        if argv[i] == "-e":
            k, v = argv[i + 1].split("=", 1); env[k] = v; i += 2; continue
        i += 1
    command = argv[i + 1:]
    env["PATH"] = os.path.join(here, "tools") + os.pathsep + env.get("PATH", "")
    os.chdir(cwd)
    for mode in ("foreign", "silent"):
        if os.path.exists(os.path.join(here, mode)):
            command = [sys.executable, os.path.join(here, mode + ".py")]
    if os.name == "nt":            # no exec there: the call, waited for
        import shutil, subprocess
        found = shutil.which(command[0], path=env["PATH"]) or command[0]
        sys.exit(subprocess.call([found] + command[1:], env=env))
    os.execvpe(command[0], command, env)
sys.exit(9)
"""

#  A DAEMON THAT IS NOT hwut's: 'foreign' answers with another compare;
#  'silent' answers ready with hwut's own identity, then says nothing.
FOREIGN = """import json, sys
for line in sys.stdin:
    if json.loads(line)["kind"] == "platform.launch":
        print(json.dumps({"kind": "platform.ready", "version": "0.9",
                          "compare": "0" * 64, "jobs": 1}), flush=True)
"""
SILENT = """import json, sys
sys.path.insert(0, %r)
from hwut.engine.platforms.identity import identity
for line in sys.stdin:
    if json.loads(line)["kind"] == "platform.launch":
        print(json.dumps(dict({"kind": "platform.ready", "jobs": 1},
                              **identity())), flush=True)
"""


def _record_row_list(directory):
    """RETURN: list of str, 'run;verdict;report' of each line of the
    verdict file in 'directory' (intend/75) -- revision, tool, time and
    check cut, facts of the machine; empty, where none stands."""
    path = os.path.join(directory, "BOOK", "hwut-verdicts.csv")
    if not os.path.exists(path): return []
    return [";".join(line.split(";")[i] for i in (0, 2, 6))
            for line in open(path).read().splitlines()[1:]]


def engine(mode=None):
    """RETURN: str, a directory holding the stand-in 'podman', the tool
    'ghdl' its image holds, and the mode's marker and daemon."""
    directory = tempfile.mkdtemp(prefix="hwut_host_bin_")
    stand_in.python_program(directory, "podman", PODMAN)
    os.makedirs(os.path.join(directory, "tools"))
    with open(os.path.join(directory, "tools", "ghdl"), "w") as fh:
        fh.write('#! /bin/sh\necho "ghdl in $(basename "$PWD")"\n')
    os.chmod(os.path.join(directory, "tools", "ghdl"), 0o755)
    if mode is not None:
        open(os.path.join(directory, mode), "w").close()
    with open(os.path.join(directory, "foreign.py"), "w") as fh:
        fh.write(FOREIGN)
    with open(os.path.join(directory, "silent.py"), "w") as fh:
        fh.write(SILENT % os.path.dirname(config.HWUT_DIRECTORY))
    return directory


def tree(probe=None):
    """RETURN: str, the root of a new tree: 'local' and the host 'linux'
    defined; a/TEST runs anywhere, b/TEST needs 'ghdl'; tools.conf
    defines 'ghdl' with the probe 'probe'; None: one that answers."""
    root = tempfile.mkdtemp(prefix="hwut_host_")
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    with open(os.path.join(root, "HWUT_ROOT", "tools.conf"), "w") as fh:
        fh.write('ghdl { doc: "GHDL.", probe: [ %s ] }\n' % ", ".join(
                     '"%s"' % name for name in (probe or "sh").split()))
    with fixture_root.opened(os.path.join(root, "HWUT_ROOT", "setup.conf")) as fh:
        fh.write('hwut {\n    toolboxes { local: [] }\n    platform: [ { name: '
                 '"linux", kind: "container", image: "hwut-dev", role: '
                 '"host", tools: ["ghdl"] } ]\n}\n')
    os.makedirs(os.path.join(root, "b"))
    with open(os.path.join(root, "b", "hwut.conf"), "w") as fh:
        fh.write('hwut {\n    tools: ["ghdl"]\n}\n')
    for where, name, tool in (("a", "test-a.sh", ""),
                              ("b", "test-b.sh", "ghdl\n")):
        os.makedirs(os.path.join(root, where, "TEST", "GOOD"))
        path = os.path.join(root, where, "TEST", name)
        with open(path, "w") as fh:
            fh.write('#! /bin/sh\n# @hwut { title: "%s" }\necho %s\n%s'
                     'echo "<hwut-end>"\n' % (name, name, tool))
        os.chmod(path, 0o755)
        with open(os.path.join(root, where, "TEST", "GOOD", name + ".txt"),
                  "w") as fh:
            fh.write("%s\n%s<hwut-end>\n"
                     % (name, "ghdl in TEST\n" if tool else ""))
    return root


def run(mode=None, probe=None):
    """RETURN: None. 'hwut.run --toolbox local --toolbox linux' over a new tree with the
    stand-in engine of 'mode' and the probe 'probe': its exit, its lines,
    b's book."""
    root, bin_dir = tree(probe), engine(mode)
    environment = dict(os.environ,
                       PATH=bin_dir + os.pathsep + os.environ["PATH"],
                       PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY),
                       HWUT_DAEMON_HEARTBEAT_SEC="1",
                       HWUT_DAEMON_READY_SEC="10")
    try:
        done = subprocess.run([sys.executable, "-m", "hwut.services.run",
                               "--plain", "--jobs=1", "--deterministic",
                               "--toolbox", "local", "--toolbox", "linux"],
                              cwd=root, env=environment,
                              capture_output=True, text=True, timeout=120)
        book = os.path.join(root, "b", "TEST", "BOOK", "book.csv")
        row_list = [line for line in (open(book).read().splitlines()
                                      if os.path.exists(book) else ())
                    if line.startswith("test-b.sh")]
        record_list = _record_row_list(os.path.join(root, "b", "TEST"))
    finally:
        remove_tree(root, ignore_errors=True)
        remove_tree(bin_dir, ignore_errors=True)
    if probe is not None: print("tools.conf: ghdl { probe: %s }" % probe.split())
    print("$ hwut.run --toolbox local --toolbox linux   [exit %i]" % done.returncode)
    for line in (done.stdout + done.stderr).splitlines():
        line = re.sub(r"\s+\|\|\d+$", "", line.replace(root, "<root>"))
        line = re.sub(r"\d+\.\d+ \[sec\].*$", "<t>", line)
        line = re.sub(r"\d\d:\d\d:\d\d$", "<t>", line.rstrip())
        line = re.sub(r"compare [0-9a-f]{12}\.\.\.", "compare <h>...", line)
        line = re.sub(r"hwut \d[^,)]*", "hwut <v>", line)
        if re.match(r"(DIR |START|END |SKIP |RESULTS:|NOTE: |REFUSED|"
                    r"PLATFORM|ERROR| {6}\S|\s+\S.*does not provide)", line):
            print("    %s" % line)
    print("    b's book: %s" % (row_list or "no row"))
    print("    b's record: %s" % (record_list or "no row"))


if sys.argv[1] == "probe":
    run(probe="ghdl")
    run(probe="ghdl hwut-ghdl-lib")
else:
    run({"host": None, "foreign": "foreign", "silent": "silent",
         "unavailable": "no-image"}[sys.argv[1]])
print("SUCCESS: a remote host's part is run by its daemon and booked here.")
print("<hwut-end>")
