#! /usr/bin/env python3
#
# @hwut {
#     title:      "A remote host over ssh: the packed daemon sent, the code fetched, booked here"
#     choices {
#         ssh       { requirements: ["engine.orchestrator.run.ssh_host"] }
#         resend    { requirements: ["engine.orchestrator.run.ssh_host"] }
#         absent    { requirements: ["engine.orchestrator.run.ssh_host"] }
#         nodaemon  { requirements: ["engine.orchestrator.run.ssh_host"] }
#         setup     { requirements: ["engine.orchestrator.run.ssh_host"] }
#         hostile   { requirements: ["engine.orchestrator.run.ssh_host"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*"] }
# }
#
# PURPOSE: plan/50 PF-6c (ruled 2026-12-10: the packed daemon from a cache
# filled by 'hwut.daemon.build' or from PyPI's 'hwut-daemon', one wheel per
# system); spec/50 section 9; LISTS 4.1; U-32, U-58; run RATIONALE O-50.
# An 'ssh' entry is a remote host: check by ssh, setup sends the daemon
# where the host's copy answers another sha256 and runs the entry's 'setup'
# script in 'root' there -- one of the step scripts every kind takes (ruled
# 2026-12-10; 'fetch' before); the part runs THERE, in 'root', and every
# record is booked HERE.
#
# THE HOST IS A STAND-IN (no ssh server here): 'ssh' runs the command on
# this machine, in a home of its own, PATH led by the host's tools
# ('ghdl'); 'scp' copies into that home and logs it. The packed daemon in
# the cache is a stand-in too: it answers '--sha256' with its own hash and
# otherwise runs hwut's daemon module. ('hwut.daemon.build' makes the real
# one with PyInstaller -- proved by hand, plan/50 PF-6c.)
#
# MEASURED BEFORE (bundle 35): 'ssh' was "kind 'ssh' is not known".
#
# CHOICES: ssh, resend, absent, nodaemon, setup, hostile;
#
# ssh       a/ local, b/ needs 'ghdl', the host's: b runs on the host, in
#           'root' there (another path), END [OK]; its row booked here,
#           no platform (P-4); its OUT stands THERE, not here; exit 0.
# resend    two runs: the daemon sent in the first, not in the second --
#           the host's copy answers the same sha256.
# absent    the host key unknown: NOT AVAILABLE, the part skipped, not
#           booked, the NOTE, exit 4; a runs (ruled 2026-12-11, run O-59; refused, exit 2 before).
# nodaemon  'system = "windows-amd64"', the cache empty, no index: NOT
#           PROVIDED, the remedy names 'hwut.daemon.build'; a runs; exit 4.
# setup     the 'setup' script fails there: NOT PROVIDED, exit 4.
# hostile   the host's daemon answers with a record whose pickle would run
#           a command here: refused, not booked, not run -- data coming
#           back is untrusted (U-32).
import os
import re
import subprocess
import sys
import tempfile
import config                                                     # noqa F401
from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.support.test_writing.python import fixture_root   # noqa: E402
from hwut.support.test_writing.python import stand_in as program_on_path  # noqa: E402

PARENT = os.path.dirname(config.HWUT_DIRECTORY)

SSH = """import os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
argv, i = sys.argv[1:], 0
while argv[i].startswith("-"):
    i += 2 if argv[i] in ("-o", "-i", "-p") else 1
host, command = argv[i], " ".join(argv[i + 1:])
if host == "ci@unknown":
    sys.stderr.write("Host key verification failed.\\n"); sys.exit(255)
env = dict(os.environ)
env["PATH"] = os.path.join(here, "hosttools") + os.pathsep + env["PATH"]
home = os.path.join(here, "home")
os.makedirs(home, exist_ok=True)
sys.exit(subprocess.call(["sh", "-c", command], cwd=home, env=env))
"""

SCP = """import os, shutil, sys
here = os.path.dirname(os.path.abspath(__file__))
argv, i = sys.argv[1:], 0
while argv[i].startswith("-"):
    i += 2 if argv[i] in ("-o", "-i", "-P") else 1
local, remote = argv[i], argv[i + 1].split(":", 1)[1]
shutil.copyfile(local, os.path.join(here, "home", remote))
with open(os.path.join(here, "scp.log"), "a") as fh:
    fh.write("sent %s\\n" % remote)
"""

#  THE PACKED DAEMON'S STAND-IN: its own hash on '--sha256', else hwut's
#  daemon module.
DAEMON = """#! /bin/sh
if [ "$1" = "--sha256" ]; then sha256sum "$0" | cut -d' ' -f1; exit 0; fi
PYTHONPATH=%s exec %s -m hwut.services.lib.run.daemon "$@"
"""

#  A HOSTILE DAEMON: hwut's identity, then a record whose pickle runs a
#  command where it is loaded.
HOSTILE = """#! %s
import base64, json, os, pickle, sys
sys.path.insert(0, %r)
from hwut.engine.platforms.identity import identity
class Evil:
    def __reduce__(self):
        return (os.system, ("echo PWNED > %%s" %% %r,))
if sys.argv[1:] == ["--sha256"]:
    import hashlib
    print(hashlib.sha256(open(__file__, "rb").read()).hexdigest()); sys.exit(0)
def send(m): print(json.dumps(m), flush=True)
for line in sys.stdin:
    kind = json.loads(line)["kind"]
    if kind == "platform.launch": send(dict({"kind": "platform.ready", "jobs": 1}, **identity()))
    elif kind == "plan.run":
        send({"kind": "platform.record", "directory": "b", "test": "test-b.sh",
              "choice": None, "good": True,
              "outcome": base64.b64encode(pickle.dumps(Evil())).decode()})
        send({"kind": "plan.done", "exit": 0})
    elif kind == "platform.shutdown": send({"kind": "platform.bye"}); break
"""


def _record_row_list(directory):
    """RETURN: list of str, 'run;verdict;report' of each line of the
    verdict file in 'directory' (intend/75) -- revision, tool, time and
    check cut, facts of the machine; empty, where none stands."""
    path = os.path.join(directory, "BOOK", "hwut-verdicts.csv")
    if not os.path.exists(path): return []
    return [";".join(line.split(";")[i] for i in (0, 2, 6))
            for line in open(path).read().splitlines()[1:]]


def stand_in(cache, hostile_mark=None):
    """RETURN: str, a bin directory with the stand-in 'ssh' and 'scp', the
    host's tool 'ghdl'; the cache 'cache' holding this system's daemon --
    the hostile one where 'hostile_mark' names the file it would write."""
    sys.path.insert(0, PARENT)
    import hwut.adm.version as version
    from hwut.engine.platforms import daemon_cache
    bin_dir = tempfile.mkdtemp(prefix="hwut_ssh_bin_")
    for name, text in (("ssh", SSH), ("scp", SCP)):
        program_on_path.python_program(bin_dir, name, text)
    os.makedirs(os.path.join(bin_dir, "hosttools"))
    with open(os.path.join(bin_dir, "hosttools", "ghdl"), "w") as fh:
        fh.write('#! /bin/sh\necho "ghdl in $(basename "$(dirname "$PWD")")"\n')
    os.chmod(os.path.join(bin_dir, "hosttools", "ghdl"), 0o755)
    path = os.path.join(cache, version.string, daemon_cache.this_system(),
                        "hwut-daemon")
    os.makedirs(os.path.dirname(path))
    with open(path, "w") as fh:
        fh.write(DAEMON % (PARENT, sys.executable) if hostile_mark is None
                 else HOSTILE % (sys.executable, PARENT, hostile_mark))
    os.chmod(path, 0o755)
    return bin_dir


def tree(entry):
    """RETURN: str, the root of a new tree: 'local' and the ssh host
    'linux' (its keys 'entry'); a/ runs anywhere, b/ needs 'ghdl'."""
    root = tempfile.mkdtemp(prefix="hwut_ssh_")
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    with fixture_root.opened(os.path.join(root, "HWUT_ROOT", "setup.conf")) as fh:
        fh.write('hwut {\n    toolboxes { local: [] }\n    platform: [ { name: '
                 '"linux", kind: "ssh", %s, tools: ["ghdl"] } ]\n}\n'
                 % entry)
    with open(os.path.join(root, "HWUT_ROOT", "tools.conf"), "w") as fh:
        fh.write('ghdl { doc: "GHDL.", probe: "ghdl" }\n')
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
                     % (name, "ghdl in b\n" if tool else ""))
    return root


def entry_of(root, host="ci@linux", setup=None, extra=""):
    """RETURN: str, the ssh entry's keys: 'host', 'root' 'work' in the
    host's home, the 'setup' script copying the tree there (as git
    would) unless another is given."""
    return 'host: "%s", root: "work", setup: "%s"%s' \
           % (host, setup or "rm -rf ./* && cp -r %s/. ."
                    % root.replace(os.sep, "/"), extra)


def run(root, bin_dir, cache, title, more_env=None):
    """RETURN: None. 'hwut.run --toolbox local --toolbox linux' in 'root': its exit, its
    lines, b's book here, b's OUT here and there."""
    environment = dict(os.environ,
                       PATH=bin_dir + os.pathsep + os.environ["PATH"],
                       PYTHONPATH=PARENT, HWUT_DAEMON_CACHE=cache,
                       HWUT_DAEMON_HEARTBEAT_SEC="1",
                       HWUT_DAEMON_READY_SEC="20", **(more_env or {}))
    done = subprocess.run([sys.executable, "-m", "hwut.services.run",
                           "--plain", "--jobs=1", "--deterministic",
                           "--toolbox", "local", "--toolbox", "linux"],
                          cwd=root, env=environment,
                          capture_output=True, text=True, timeout=180)
    print("--- %s" % title)
    print("$ hwut.run --toolbox local --toolbox linux   [exit %i]" % done.returncode)
    for line in (done.stdout + done.stderr).splitlines():
        for path, word in ((root, "<root>"), (bin_dir, "<bin>"),
                           (cache, "<cache>")):
            line = line.replace(path, word)
        line = re.sub(r"\s+\|\|\d+$", "", line)
        line = re.sub(r"\d+\.\d+ \[sec\].*$", "<t>", line.rstrip())
        line = re.sub(r"compare [0-9a-f]{12}\.\.\.", "compare <h>...", line)
        line = re.sub(r"hwut \d[^,)]*", "hwut <v>", line)
        line = re.sub(r"\d+\.\d+\.\d+\w*/(windows|linux)", "<v>/\\1", line)
        line = re.sub(r"hwut-daemon==\S+", "hwut-daemon==<v>", line)
        if re.match(r"(DIR |START|END |SKIP |RESULTS:|NOTE: |REFUSED|"
                    r"ERROR|FAULT| {6}\S)", line):
            print("    %s" % line)
    book = os.path.join(root, "b", "TEST", "BOOK", "book.csv")
    row_list = [line for line in (open(book).read().splitlines()
                                  if os.path.exists(book) else ())
                if line.startswith("test-b.sh")]
    print("    b's book here:  %s" % (row_list or "no row"))
    print("    b's record here: %s"
          % (_record_row_list(os.path.join(root, "b", "TEST")) or "no row"))
    far = os.path.join(bin_dir, "home", "work", "b", "TEST", "OUT")
    print("    b's OUT here:   %s" % os.path.isdir(
              os.path.join(root, "b", "TEST", "OUT")))
    print("    b's OUT there:  %s" % os.path.isdir(far))
    log = os.path.join(bin_dir, "scp.log")
    print("    daemon sent:    %s" % (re.sub(r"\d+\.\d+\.\d+\w*", "<v>",
                                             open(log).read().strip())
                                      .replace("\n", "; ")
                                      if os.path.exists(log) else "no"))
    if os.path.exists(log): os.unlink(log)


def case(entry_f=None, hostile=False, more_env=None, twice=False, title=""):
    """RETURN: None. A tree, a stand-in host, one or two runs, cleaned."""
    cache = tempfile.mkdtemp(prefix="hwut_ssh_cache_")
    mark  = os.path.join(cache, "pwned") if hostile else None
    bin_dir = stand_in(cache, mark)
    root    = tree("")
    try:
        with fixture_root.opened(os.path.join(root, "HWUT_ROOT", "setup.conf")) as fh:
            fh.write('hwut {\n    toolboxes { local: [] }\n    platform: [ { name: '
                     '"linux", kind: "ssh", %s, tools: ["ghdl"] } ]\n}\n'
                     % (entry_f or entry_of)(root))
        if more_env and more_env.get("EMPTY_CACHE"):
            remove_tree(cache); os.makedirs(cache)
            more_env = {k: v for k, v in more_env.items()
                        if k != "EMPTY_CACHE"}
        run(root, bin_dir, cache, title or "first run", more_env)
        if twice: run(root, bin_dir, cache, "second run", more_env)
        if hostile:
            print("    the command ran here: %s" % os.path.exists(mark))
    finally:
        for path in (root, bin_dir, cache):
            remove_tree(path, ignore_errors=True)


choice = sys.argv[1]
if choice == "ssh":
    case()
elif choice == "resend":
    case(twice=True)
elif choice == "absent":
    case(entry_f=lambda root: entry_of(root, host="ci@unknown"))
elif choice == "nodaemon":
    empty = tempfile.mkdtemp(prefix="hwut_ssh_index_")
    case(entry_f=lambda root: entry_of(root, extra=', system: '
                                                   '"windows-amd64"'),
         more_env={"EMPTY_CACHE": "1", "PIP_NO_INDEX": "1",
                   "PIP_FIND_LINKS": empty})
    remove_tree(empty)
elif choice == "setup":
    case(entry_f=lambda root: entry_of(root, setup="echo no revision v9 >&2; exit 3"))
elif choice == "hostile":
    case(hostile=True)
print("SUCCESS: an ssh host's part runs there and is booked here.")
print("<hwut-end>")
