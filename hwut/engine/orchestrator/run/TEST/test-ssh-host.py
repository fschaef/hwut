#! /usr/bin/env python3
#
# @hwut {
#     title:      "A host of a hosts file: brought up, its part run there, booked here"
#     choices {
#         ssh       { requirements: ["engine.orchestrator.run.ssh_host", "engine.orchestrator.run.hosts_file"] }
#         resend    { requirements: ["engine.orchestrator.run.ssh_host"] }
#         absent    { requirements: ["engine.orchestrator.run.ssh_host"] }
#         nodaemon  { requirements: ["engine.orchestrator.run.ssh_host"] }
#         foreign   { requirements: ["engine.orchestrator.run.ssh_host"] }
#         silent    { requirements: ["engine.orchestrator.run.ssh_host"] }
#         hostile   { requirements: ["engine.orchestrator.run.ssh_host", "engine.orchestrator.run.host_record_data"] }
#         finding   { requirements: ["engine.orchestrator.run.host_record_data"] }
#         differs   { requirements: ["engine.orchestrator.run.ssh_host"] }
#         older     { requirements: ["engine.orchestrator.run.host_record_form"] }
#         probe     { requirements: ["engine.orchestrator.run.ssh_host", "engine.orchestrator.plan.probe_per_system"] }
#         steps     { requirements: ["engine.orchestrator.run.host_steps"] }
#         failing   { requirements: ["engine.orchestrator.run.host_steps"] }
#         revision  { requirements: ["engine.orchestrator.run.host_revision"] }
#         place     { requirements: ["engine.orchestrator.plan.one_host", "engine.orchestrator.plan.unprovided_is_nobodys"] }
#         excluded  { requirements: ["engine.orchestrator.plan.wish_place_words"] }
#         words     { requirements: ["engine.orchestrator.run.hosts_file"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*"] }
# }
#
# PURPOSE: 'hwut.run hosts.conf' (spec/63 section 14; intend/63 H-3, H-11 to
# H-13, H-19, H-20): the toolbox 'lab' is on the host 'pc-lab3'. The host is
# walked through its steps; its part runs THERE, by hwut's daemon, in 'root';
# every record is booked HERE, its verdict naming toolbox and host.
#
# THE HOST IS A STAND-IN (no ssh server here): 'ssh' runs the command on
# this machine, in a home of its own, PATH led by the host's tools
# ('hwut-far', a name no machine has: a real program of that name would
# be found on THIS host too); 'scp' copies into that home and logs it. The packed daemon in
# the cache is a stand-in too: it answers '--sha256' with its own hash and
# otherwise runs hwut's daemon module. ('hwut.daemon.build' makes the real
# one with PyInstaller -- proved by hand, plan/50 PF-6c.) SO THE CALLS ARE
# PROVED, AND WHAT THE DAEMON DOES; NOT THAT A SECOND MACHINE WORKS.
#
# CHOICES: ssh, resend, absent, nodaemon, foreign, differs, silent, hostile,
#          finding, older, probe, steps, failing, revision, place, excluded, words;
#
# ssh       a/ needs nothing and runs here, b/ needs 'lab.far' and runs on the
#           host -- its 'kind' stated, "ssh" --, in 'root' there: both END [OK], b booked here as
#           'lab,pc-lab3'; its OUT stands THERE; exit 0. THE HOST IS TOLD ITS
#           PLAN (intend/82 H-2; spec/63 D-77): the nodes of its part, and
#           what governs the run -- 'jobs' of the host among it; '--jobs',
#           the strategy and the selection are this host's alone, and no
#           command line travels. MEASURED before (main 82ed9996): it was
#           told "argv=['--plain', '--deterministic', '--jobs=2']" and
#           planned again.
# resend    two runs: the daemon sent in the first, not in the second --
#           the host's copy answers the same sha256.
# absent    the host key unknown: NOT AVAILABLE, the part skipped, not
#           booked, the NOTE, exit 4; a runs.
# nodaemon  a Windows host, the cache empty, no index: NOT PROVIDED, the
#           remedy names 'hwut.daemon.build'; exit 4.
# foreign   the daemon answers with another compare: NOT PROVIDED -- "never
#           talk to a host without a certified compare" (U-61).
# differs   WHAT DIFFERS IS NAMED, AND THE REMEDY (the list of errors, D-148): a
#           daemon of another version with this hwut's compare; one of this
#           version with another compare. MEASURED before (main 4f659e0b): "the
#           daemon's compare is not this hwut's", and the two compares shown
#           were equal; no remedy.
# silent    the daemon answers 'ready', then falls silent in its part: after
#           three heartbeats NOT FUNCTIONAL.
# hostile   the host's daemon answers with a record that holds a pickle
#           which would run a command here: it is no record -- A RECORD IS
#           DATA (spec/63 section 15, R-1), nothing of it is loaded --: not
#           booked, not run. Data coming back is untrusted (U-32).
# finding   A RED CASE WITH A FINDING OF A CONSTRAINT, on the host: booked
#           here, FAIL, as it would be booked had it run here. (MEASURED
#           2026-12-26, before the record was data: "its record of
#           'test-b.sh' may not be read (a record may not build
#           '...constraints.ConstraintFinding')", not booked, the host NOT
#           FUNCTIONAL.)
# older     a daemon that answers with this hwut's version and compare, and
#           whose records are of another form: NOT PROVIDED, the remedy
#           names 'hwut.daemon.build' (spec/63 D-59).
# probe     the toolbox 'local' is the host's: its tools are probed ON THE HOST,
#           by its daemon (D-12): one it lacks -- b is skipped there, never
#           booked, the NOTE, exit 4.
# steps     each script once, there, in 'root', in order: 'setup' (a list),
#           'launch', the part, 'shutdown', 'teardown'; a file beside the
#           hosts file is sent and called by '%{script.<file>}'; '%{revision}',
#           '%{run}', '%{root}' are put in; no shell between.
# failing   'setup' that exits 3: NOT PROVIDED, nothing else runs; 'launch':
#           NOT LAUNCHABLE, 'teardown' runs; 'teardown': NOT REMOVABLE, the
#           cases are ok. Each time exit 4.
# revision  'check_revision' (D-32), with git: the host's 'setup' clones the
#           revision of the run: ok. An older one; a copy without repository;
#           a file changed there: nothing runs there, the NOTE names both.
#           Local changes here: the host is not asked at all.
# place     TOOLS, THEN HOST (intend/85, laws 24, 26): 'lab' on one host and
#           'here' on this. A case that needs a tool of each is of two places:
#           REFUSED, a fault of the configuration, whatever the hosts
#           (intend/80 F-3, ruled 2026-12-26; before, it was skipped: "no
#           host has both"). Without that case: each side serves its own.
#           A case without tools stays here, whatever is sent.
#           WHAT NO HOST PROVIDES, NO HOST HAS (intend/85, law 26): the
#           hosts file says 'local { provides: [ ... ] }' for what stands
#           here. 'lab' on no host: its case is untested and the run says
#           why; before, an unnamed toolbox was on 'local' unseen.
#           ONE TOOLBOX, TWO HOSTS, each with a tool of it: every case is where
#           its tool is; without one of the hosts its cases are out, the other's
#           run; a tool on no host leaves its case untested.
# excluded  '--exclude-host pc-lab3', then 'local': the cases of the other
#           alone, exit 0; a name the file does not hold: a NOTE.
# words     two hosts files; a file with faults; one that does not read; the
#           file among other words; two hosts for one toolbox: the first, and
#           the NOTE (D-31); 'platform:' of before, refused -- REFUSED
#           BEFORE ANYTHING RUNS, exit 2, as every 'setup.conf' that does
#           not read (intend/80 o-9, ruled 2026-12-27; spec/63 D-68).
#           MEASURED before (main 1fe08ac7): an ERROR line, every case
#           'spec [FAIL]', '0 ok, 2 fail', exit 1.
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import config                                                     # noqa F401
from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.support.test_writing.python import fixture_root   # noqa: E402
from hwut.support.test_writing.python import stand_in as program_on_path  # noqa: E402

#  A WALL CLOCK STOPS WHAT NEVER ENDS; IT MEASURES NO SPEED (ruled 2026-12-25).
#  Every wait of this page ends by it, and none is narrower.
ENDLESS_SEC = 600
PARENT = os.path.dirname(config.HWUT_DIRECTORY)

SSH = """import os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
argv, i = sys.argv[1:], 0
while argv[i].startswith("-"):
    i += 2 if argv[i] in ("-o", "-i", "-p") else 1
host, command = argv[i], " ".join(argv[i + 1:])
with open(os.path.join(here, "ssh.log"), "a") as fh: fh.write(host + "\\n")
if os.path.exists(os.path.join(here, "windows")) and command.startswith("uname"):
    print("Windows_NT AMD64"); sys.exit(0)
if host == "ci@unknown":
    sys.stderr.write("Host key verification failed.\\n"); sys.exit(255)
env = dict(os.environ)
env["PATH"] = os.path.join(here, "hosttools") + os.pathsep + env["PATH"]
home = os.path.join(here, "home")
env["HOME"] = home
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
remote = "/".join("<run>" if "-" in w and w[0].isdigit() else w
                  for w in remote.split("/"))
with open(os.path.join(here, "scp.log"), "a") as fh:
    fh.write("sent %s\\n" % remote)
"""

#  THE PACKED DAEMON'S STAND-IN: its own hash on '--sha256', else hwut's
#  daemon module.
DAEMON = """#! /bin/sh
if [ "$1" = "--sha256" ]; then sha256sum "$0" | cut -d' ' -f1; exit 0; fi
tee -a "$HOME/orders.log" \\
    | PYTHONPATH=%s %s -m hwut.services.lib.run.daemon "$@"
"""

#  A HOSTILE DAEMON: hwut's identity, then a record that holds a pickle
#  which runs a command where it is loaded.
HOSTILE = """#! %s
import base64, json, os, pickle, sys
sys.path.insert(0, %r)
from hwut.engine.platforms.identity import RECORD_FORM, identity
class Evil:
    def __reduce__(self):
        return (os.system, ("echo PWNED > %%s" %% %r,))
if sys.argv[1:] == ["--sha256"]:
    import hashlib
    print(hashlib.sha256(open(__file__, "rb").read()).hexdigest()); sys.exit(0)
def send(m): print(json.dumps(m), flush=True)
for line in sys.stdin:
    kind = json.loads(line)["kind"]
    if kind == "platform.launch": send(dict({"kind": "platform.ready", "jobs": 1, "record": RECORD_FORM}, **identity()))
    elif kind == "plan.run":
        send({"kind": "platform.record", "directory": "b", "test": "test-b.sh",
              "choice": None,
              "outcome": base64.b64encode(pickle.dumps(Evil())).decode()})
        send({"kind": "plan.done", "exit": 0})
    elif kind == "platform.shutdown": send({"kind": "platform.bye"}); break
"""


#  A DAEMON THAT IS NOT hwut's: 'foreign' answers with another compare;
#  'silent' answers ready with hwut's own identity, then says nothing;
#  'older' answers with hwut's identity and no form of its records -- a
#  packed daemon of a build before the record was data.
FOREIGN = """#! %s
import json, sys
if sys.argv[1:] == ["--sha256"]:
    import hashlib
    print(hashlib.sha256(open(__file__, "rb").read()).hexdigest()); sys.exit(0)
for line in sys.stdin:
    if json.loads(line)["kind"] == "platform.launch":
        print(json.dumps({"kind": "platform.ready", "version": "0.9",
                          "compare": "0" * 64, "jobs": 1}), flush=True)
"""
DIFFERS = """#! %s
import json, sys
sys.path.insert(0, %r)
from hwut.engine.platforms.identity import RECORD_FORM, identity
if sys.argv[1:] == ["--sha256"]:
    import hashlib
    print(hashlib.sha256(open(__file__, "rb").read()).hexdigest()); sys.exit(0)
for line in sys.stdin:
    if json.loads(line)["kind"] == "platform.launch":
        print(json.dumps(dict({"kind": "platform.ready", "jobs": 1,
                               "record": RECORD_FORM}, **dict(identity(),
                                                               **%r))),
              flush=True)
"""
SILENT = """#! %s
import json, sys
sys.path.insert(0, %r)
from hwut.engine.platforms.identity import RECORD_FORM, identity
if sys.argv[1:] == ["--sha256"]:
    import hashlib
    print(hashlib.sha256(open(__file__, "rb").read()).hexdigest()); sys.exit(0)
for line in sys.stdin:
    if json.loads(line)["kind"] == "platform.launch":
        print(json.dumps(dict({"kind": "platform.ready", "jobs": 1,
                               "record": RECORD_FORM}, **identity())),
              flush=True)
"""
OLDER = """#! %s
import json, sys
sys.path.insert(0, %r)
from hwut.engine.platforms.identity import identity
if sys.argv[1:] == ["--sha256"]:
    import hashlib
    print(hashlib.sha256(open(__file__, "rb").read()).hexdigest()); sys.exit(0)
for line in sys.stdin:
    if json.loads(line)["kind"] == "platform.launch":
        print(json.dumps(dict({"kind": "platform.ready", "jobs": 1},
                              **identity())), flush=True)
"""
#  THE TOOLS: what each prints. 'lab.far' stands on the host alone, 'here' on
#  this one alone.
TOOLBOX = '''toolbox {
    here { doc: "Stands on this host.", probe: "hwut-here" }
    wide { doc: "Stands on the host alone.", probe: ["hwut-far", "hwut-lib"] }
    lab  { doc: "Stands on the host."
           toolbox { far     { probe: "$( hwut-far )",  call: "hwut-far" }
                     both    { probe: "$( hwut-both )", call: "hwut-both" }
                     execute { probe: "$( hwut-far )",  call: "env" } } }
}
'''


def _record_row_list(directory):
    """RETURN: list of str, 'test;choice;verdict;env;report' of each line
    of the verdict file in 'directory' (intend/75; a run by its names,
    intend/79) -- variant, revision, tool, time and check cut, facts of the
    machine; empty, where none stands."""
    path = os.path.join(directory, "BOOK", "hwut-verdicts.csv")
    if not os.path.exists(path): return []
    return [";".join(line.split(";")[i] for i in (0, 1, 3, 6, 7))
            for line in open(path).read().splitlines()[1:]]


def program(directory, name, text):
    """RETURN: None. The shell script 'name' of 'directory'."""
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, name)
    with open(path, "w") as fh: fh.write("#! /bin/sh\n" + text)
    os.chmod(path, 0o755)


class World:
    """This host with a project, and the stand-in 'pc-lab3'."""

    def __init__(self, daemon=None, git_f=False):
        """RETURN: None. A project; 'daemon' the text of the packed daemon,
        hwut's own where None; 'git_f': a git repository."""
        sys.path.insert(0, PARENT)
        import hwut.adm.version as version
        from hwut.engine.platforms import daemon_cache
        self.root  = tempfile.mkdtemp(prefix="hwut_ssh_")
        self.bin   = tempfile.mkdtemp(prefix="hwut_ssh_bin_")
        self.cache = tempfile.mkdtemp(prefix="hwut_ssh_cache_")
        self.home  = os.path.join(self.bin, "home")
        self.work  = os.path.join(self.home, "work")
        for name, text in (("ssh", SSH), ("scp", SCP)):
            program_on_path.python_program(self.bin, name, text)
        program(os.path.join(self.bin, "hosttools"), "hwut-far",
                'echo "far in $(basename "$(dirname "$PWD")")"\n')
        program(os.path.join(self.bin, "hosttools"), "hwut-both",
                'echo "both, there"\n')
        program(self.bin, "hwut-here", "echo here\n")
        path = os.path.join(self.cache, version.string,
                            daemon_cache.this_system(), "hwut-daemon")
        os.makedirs(os.path.dirname(path))
        with open(path, "w") as fh:
            fh.write(daemon or DAEMON % (PARENT, sys.executable))
        os.chmod(path, 0o755)
        self._project()
        self.environment = dict(
            os.environ, PATH=self.bin + os.pathsep + os.environ["PATH"],
            PYTHONPATH=PARENT, HWUT_DAEMON_CACHE=self.cache,
            HWUT_DAEMON_HEARTBEAT_SEC="1", HWUT_DAEMON_READY_SEC="20",
            #  A SCRATCH DIRECTORY MAY LIE IN A REPOSITORY: git climbs no
            #  higher than the stand-in.
            GIT_CEILING_DIRECTORIES=os.pathsep.join(
                os.path.realpath(path) for path in (self.bin, self.home,
                                                    tempfile.gettempdir())),
            GIT_CONFIG_GLOBAL=os.devnull, GIT_AUTHOR_NAME="t",
            GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
            GIT_COMMITTER_EMAIL="t@t")
        if git_f: self._repository()

    def _project(self):
        """RETURN: None. a/ needs nothing, b/ the tool 'lab.far'."""
        os.makedirs(os.path.join(self.root, "HWUT_ROOT"))
        self.setup = "hwut { }\n"
        with fixture_root.opened(os.path.join(self.root, "HWUT_ROOT",
                                              "setup.conf")) as fh:
            fh.write(self.setup)
        with open(os.path.join(self.root, "HWUT_ROOT", "toolbox.conf"),
                  "w") as fh:
            fh.write(TOOLBOX)
        self.test("a", "test-a.sh")
        self.test("b", "test-b.sh", '"lab.far"', "hwut-far", "far in b\n")

    def test(self, where, name, tools="", call="", said="", more=""):
        """RETURN: None. The test 'name' of the directory 'where' that needs
        'tools', calls 'call', which says 'said'; 'more' stands in its head
        beside them. One that needs a tool of 'lab' starts there."""
        if '"lab.' in tools:
            more += ', execute: "%( lab.execute ./%.sh )"'
        directory = os.path.join(self.root, where, "TEST")
        os.makedirs(os.path.join(directory, "GOOD"), exist_ok=True)
        with open(os.path.join(directory, name), "w") as fh:
            fh.write('#! /bin/sh\n# @hwut { title: "%s"%s%s }\necho %s\n%s'
                     'echo "<hwut-end>"\n'
                     % (name, ", tools: [%s]" % tools if tools else "", more,
                        name, call + "\n" if call else ""))
        os.chmod(os.path.join(directory, name), 0o755)
        with open(os.path.join(directory, "GOOD", name + ".txt"), "w") as fh:
            fh.write("%s\n%s<hwut-end>\n" % (name, said))

    def git(self, *word_tuple, cwd=None):
        """RETURN: str, what 'git' writes in 'cwd', the project else."""
        return subprocess.run(("git",) + word_tuple, cwd=cwd or self.root,
                              env=self.environment, capture_output=True,
                              text=True, check=True).stdout.strip()

    def _repository(self):
        """RETURN: None. The project committed; its revision is git's."""
        with open(os.path.join(self.root, "HWUT_ROOT", "setup.conf"),
                  "w") as fh:
            fh.write(fixture_root.text_of(self.setup)
                     .replace('"fixture"', '"$( git rev-parse HEAD )"')
                     .replace('local_changes_detect: ""',
                              'local_changes_detect: '
                              '"$( git status --porcelain )"'))
        with open(os.path.join(self.root, ".gitignore"), "w") as fh:
            fh.write("OUT/\nTMP/\nBOOK/\nhosts*.conf\n__pycache__/\n")
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "one")

    def there(self):
        """RETURN: None. The project copied to the host's 'root', as a
        checkout would bring it."""
        shutil.copytree(self.root, self.work, dirs_exist_ok=True)

    def hosts(self, host='', provides='"lab"', name="hosts.conf", local=None):
        """RETURN: str, a new hosts file: 'pc-lab3' with the keys 'host', which
        provides the toolboxes 'provides'; behind it 'local', which provides
        'local' -- None: the file has no entry for this host."""
        with open(os.path.join(self.root, name), "w") as fh:
            fh.write('hosts { pc-lab3 { root: "work", provides: [ %s ]\n%s\n}%s }\n'
                     % (provides, host,
                        "" if local is None
                        else "\nlocal { provides: [ %s ] }" % local))
        return name

    def shown(self, line):
        """RETURN: str, 'line' without what differs from run to run."""
        for path, word in ((self.work, "<work>"), (self.home, "<home>"),
                           (self.root, "<root>"), (self.bin, "<bin>"),
                           (self.cache, "<cache>")):
            line = line.replace(path, word)
        line = re.sub(r"\s+\|\|\d+$", "", line)
        line = re.sub(r"\d+\.\d+ \[sec\].*$", "<t>", line.rstrip())
        line = re.sub(r"compare [0-9a-f]{12}\.\.\.", "compare <h>...", line)
        line = re.sub(r"hwut \d[^,)]*", "hwut <v>", line)
        line = re.sub(r"here [0-9a-f]{12}\.\.\.", "here <h>...", line)
        line = re.sub(r"(version [\w.]+, here) \d[\w.]*\w", r"\1 <v>", line)
        line = re.sub(r"\d+\.\d+\.\d+\w*/(windows|linux)", "<v>/\\1", line)
        line = re.sub(r"\b[0-9a-f]{40}\b", lambda m: self.revision_db.setdefault(
                      m.group(0), "<rev %i>" % (len(self.revision_db) + 1)),
                      line)
        line = re.sub(r"\b\d+-[0-9a-f]{8}\b", "<run>", line)
        return re.sub(r"hwut-daemon==\S+", "hwut-daemon==<v>", line)

    revision_db = {}

    def run(self, *word_tuple, title=None, keep_re=None):
        """RETURN: None. 'hwut.run' with 'word_tuple': its exit, the lines that
        say what happened, b's verdict, where b ran, what was sent."""
        done = subprocess.run([sys.executable, "-m", "hwut.services.run",
                               "--plain", "--jobs=1", "--deterministic",
                               *word_tuple], cwd=self.root,
                              env=self.environment, capture_output=True,
                              text=True, timeout=ENDLESS_SEC)
        if title: print("--- %s" % title)
        print("$ hwut.run %s   [exit %i]" % (" ".join(word_tuple),
                                             done.returncode))
        keep_re = keep_re or r"(END |SKIP |RESULTS:|NOTE|REFUSED|ERROR|FAULT" \
                             r"| {9}\S)"
        line_list = [self.shown(line)
                     for line in (done.stdout + done.stderr).splitlines()
                     if re.match(keep_re, line) and "verdicts for" not in line
                     and "REGISTERED" not in line]
        #  TWO HOSTS WORK AT ONCE: whose line comes first is the machine's.
        end_list = sorted(line for line in line_list
                          if line.startswith(("END", "SKIP")))
        for line in end_list + [line for line in line_list
                                if line not in end_list]:
            print("    %s" % line)

    def told(self):
        """RETURN: None. What stands of b: here and there."""
        print("    b's record here: %s"
              % (_record_row_list(os.path.join(self.root, "b", "TEST"))
                 or "no row"))
        for name, place in (("here:", self.root), ("there:", self.work)):
            print("    b's OUT %-8s %s" % (name, os.path.isdir(
                      os.path.join(place, "b", "TEST", "OUT"))))
        log = os.path.join(self.bin, "scp.log")
        print("    sent: %s" % (re.sub(r"\d+\.\d+\.\d+\w*", "<v>",
                                       open(log).read().strip())
                                .replace("\n", "; ")
                                if os.path.exists(log) else "nothing"))
        if os.path.exists(log): os.unlink(log)

    def steps(self):
        """RETURN: None. What the host's scripts wrote into 'steps.log'."""
        path = os.path.join(self.home, "steps.log")
        print("    steps there: %s"
              % ("; ".join(self.shown(line) for line in
                           open(path).read().splitlines())
                 if os.path.exists(path) else "none"))
        if os.path.exists(path): os.unlink(path)

    def close(self):
        """RETURN: None. Everything removed."""
        for path in (self.root, self.bin, self.cache):
            remove_tree(path, ignore_errors=True)


def simple(world, host="", title=None):
    """RETURN: None. The project stands on the host; one run over a hosts file
    with the keys 'host'."""
    world.there()
    world.run(world.hosts(host), title=title)
    world.told()


def test_ssh():
    """RETURN: None. See the head of this file."""
    world = World()
    simple(world, 'kind: "ssh", user: "ci", jobs: 2')
    for line in open(os.path.join(world.home, "orders.log")):
        order = json.loads(line)
        #  THE PLAN OF THE HOST, by its nodes; of what governs the run,
        #  what is not the default.
        word_list = [order["kind"]]
        if "plan" in order:
            word_list.append("plan=[%s]" % ", ".join(
                "%s %s" % (node["kind"], node["file"] or node["role"])
                for node in order["plan"]["nodes"]))
            word_list.append("run={%s}" % ", ".join(
                "%s: %s" % (key, value)
                for key, value in sorted(order["run"].items()) if value))
        print("    told: %s" % "  ".join(
              word_list + ["%s=%s" % (key, order[key])
                           for key in ("argv", "directory",
                                       "provides")
                           if key in order]))
    print("    ssh was given:   %s" % ", ".join(sorted(set(
          open(os.path.join(world.bin, "ssh.log")).read().split()))))
    world.close()


def test_resend():
    """RETURN: None. See the head of this file."""
    world = World()
    simple(world, title="first run")
    simple(world, title="second run")
    world.close()


def test_absent():
    """RETURN: None. See the head of this file."""
    world = World()
    with open(os.path.join(world.root, "hosts.conf"), "w") as fh:
        fh.write('hosts { unknown { user: "ci", provides: "lab" } }\n')
    world.run("hosts.conf")
    world.told()
    world.close()


def test_nodaemon():
    """RETURN: None. See the head of this file."""
    world = World()
    empty = tempfile.mkdtemp(prefix="hwut_ssh_index_")
    open(os.path.join(world.bin, "windows"), "w").close()
    remove_tree(world.cache); os.makedirs(world.cache)
    world.environment.update(PIP_NO_INDEX="1", PIP_FIND_LINKS=empty)
    simple(world)
    remove_tree(empty)
    world.close()


def test_daemon(text):
    """RETURN: None. A run with the daemon 'text'."""
    world = World(daemon=text)
    simple(world)
    world.close()


def test_differs():
    """RETURN: None. See the head of this file."""
    for other_db in ({"version": "0.9"}, {"compare": "0" * 64}):
        print("=== another %s" % next(iter(other_db)))
        test_daemon(DIFFERS % (sys.executable, PARENT, other_db))


def test_hostile():
    """RETURN: None. See the head of this file."""
    mark  = os.path.join(tempfile.mkdtemp(prefix="hwut_ssh_mark_"), "pwned")
    world = World(daemon=HOSTILE % (sys.executable, PARENT, mark))
    simple(world)
    print("    the command ran here: %s" % os.path.exists(mark))
    remove_tree(os.path.dirname(mark))
    world.close()


def test_finding():
    """RETURN: None. See the head of this file."""
    world = World()
    world.test("b", "test-b.sh", '"lab.far"', 'echo "load ((load: 12))"',
               "load ((load: 5))\n",
               ', tolerance { constraints: ["load < 10"] }')
    simple(world)
    world.close()


def test_probe():
    """RETURN: None. See the head of this file."""
    world = World()
    world.test("b", "test-b.sh", '"wide"', "hwut-far", "far in b\n")
    world.there()
    world.run(world.hosts(provides='"wide"'))
    world.close()


#  A SCRIPT OF THE HOST: it writes its words into 'steps.log' of the home; one
#  that is told to fail exits 3.
SAY = """#! /bin/sh
echo "$@ (in $(basename "$PWD"))" >> "$HOME_THERE/steps.log"
test ! -e "$HOME_THERE/fail-$1" || { echo "cannot $1"; exit 3; }
"""


def said_world(**more):
    """RETURN: World, the script 'say.sh' beside its hosts file."""
    world = World(**more)
    world.environment["HOME_THERE"] = world.home
    with open(os.path.join(world.root, "say.sh"), "w") as fh: fh.write(SAY)
    return world


STEPS = """
    setup:    [ "$( sh %{script.say.sh} setup one )"
                "$( sh %{script.say.sh} setup 'two words' %{revision} )" ]
    launch:   "$( sh %{script.say.sh} launch %{run} )"
    shutdown: "$( sh %{script.say.sh} shutdown %{run} )"
    teardown: "$( sh %{script.say.sh} teardown %{root} )"
"""


def test_steps():
    """RETURN: None. See the head of this file."""
    world = said_world()
    simple(world, STEPS)
    world.steps()
    print("    files of the scripts left there: %s" % (", ".join(
          os.listdir(os.path.join(world.home, ".hwut", "script"))) or "none"))
    world.close()


def test_failing():
    """RETURN: None. See the head of this file."""
    world = said_world()
    world.there()
    for step in ("setup", "launch", "teardown"):
        mark = os.path.join(world.home, "fail-" + step)
        open(mark, "w").close()
        world.run(world.hosts(STEPS), title=step)
        world.steps()
        os.unlink(mark)
    world.close()


def test_revision():
    """RETURN: None. See the head of this file."""
    world = said_world(git_f=True)
    first = world.git("rev-parse", "HEAD")
    with open(os.path.join(world.root, "b", "note.txt"), "w") as fh:
        fh.write("two\n")
    #  THE HOSTS FILE AND ITS SCRIPT ARE NO PART OF THE PROJECT.
    world.git("add", "-A"); world.git("commit", "-q", "-m", "two")
    clone = 'setup: [ "$( git init -q )", "$( git fetch -q %s main )", ' \
            '"$( git checkout -q -f --detach %s )" ]'
    fetch = (world.root.replace(os.sep, "/"), "%{revision}")
    world.run(world.hosts(clone % fetch), title="brought by 'setup'")
    world.told()
    world.run(world.hosts(clone % (fetch[0], first)), title="an older one")
    world.git("checkout", "-q", "-f", "main", cwd=world.root)
    world.run(world.hosts(clone % fetch), title="and back")
    with open(os.path.join(world.work, "b", "note.txt"), "w") as fh:
        fh.write("changed\n")
    world.run(world.hosts(), title="a file changed there")
    remove_tree(os.path.join(world.work, ".git"))
    world.run(world.hosts(), title="a copy without repository")
    with open(os.path.join(world.root, "b", "note.txt"), "w") as fh:
        fh.write("changed here\n")
    log = os.path.join(world.bin, "ssh.log")
    before = len(open(log).read().split())
    world.run(world.hosts(), title="local changes here")
    print("    calls of ssh: %i, the check"
          % (len(open(log).read().split()) - before))
    world.close()


def test_place():
    """RETURN: None. See the head of this file."""
    world = World()
    world.test("c", "test-c.sh", '"lab.far", "here"', "hwut-far")
    world.there()
    world.run(world.hosts(local='"here"'),
              title="a case that needs a tool of 'lab' and one of this machine")
    world.close()
    world = World()
    world.test("d", "test-d.sh", '"lab.both"', "hwut-both", "both, there\n")
    world.there()
    world.run(world.hosts(local='"here"'),
              title="'lab' on pc-lab3, 'here' on this host")
    world.run(world.hosts(provides='"here"', local='"lab"'),
              title="'here' on pc-lab3, 'lab' on this host")
    world.run(world.hosts(provides='"here"'),
              title="'here' on pc-lab3, 'lab' on no host")
    world.run(world.hosts(provides='"lab.far", "lab.execute"',
                          local='"lab.both", "lab.execute"'),
              title="'lab.far' on pc-lab3, 'lab.both' on this host")
    world.run(world.hosts(provides='"lab.far", "lab.execute"',
                          local='"lab.both", "lab.execute"'),
              "--exclude-host", "pc-lab3",
              title="the same without pc-lab3: who needs 'lab.far' is out")
    world.run(world.hosts(provides='"lab.far", "lab.execute"'),
              title="'lab.far' on pc-lab3, 'lab.both' on no host")
    world.close()


def test_excluded():
    """RETURN: None. See the head of this file."""
    world = World()
    world.there()
    name = world.hosts()
    world.run(name, "--exclude-host", "pc-lab3")
    world.run(name, "--exclude-host=local")
    world.run(name, "--exclude-host=pc-lab9")
    world.close()


def test_words():
    """RETURN: None. See the head of this file."""
    world = World()
    world.there()
    name = world.hosts()
    world.run(name, world.hosts(name="hosts-2.conf"))
    world.run(world.hosts('password: "x"', '"rig"', "hosts-3.conf"))
    with open(os.path.join(world.root, "hosts-4.conf"), "w") as fh:
        fh.write("hosts { a { \n")
    world.run("hosts-4.conf")
    world.run("test-b*", name)
    world.run(world.hosts(local='"lab"'))
    with fixture_root.opened(os.path.join(world.root, "HWUT_ROOT",
                                          "setup.conf")) as fh:
        fh.write('hwut {\n    platform: [ { name: "lab", kind: "ssh", host: '
                 '"ci@pc-lab3", root: "work", tools: ["far"] } ]\n}\n')
    world.run()
    world.close()


{"ssh":      test_ssh,
 "resend":   test_resend,
 "absent":   test_absent,
 "nodaemon": test_nodaemon,
 "foreign":  lambda: test_daemon(FOREIGN % sys.executable),
 "silent":   lambda: test_daemon(SILENT % (sys.executable, PARENT)),
 "differs":  test_differs,
 "older":    lambda: test_daemon(OLDER % (sys.executable, PARENT)),
 "hostile":  test_hostile,
 "finding":  test_finding,
 "probe":    test_probe,
 "steps":    test_steps,
 "failing":  test_failing,
 "revision": test_revision,
 "place":    test_place,
 "excluded": test_excluded,
 "words":    test_words}[sys.argv[1]]()
print("SUCCESS: a host's part runs there and is booked here.")
print("<hwut-end>")
