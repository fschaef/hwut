#! /usr/bin/env python3
#
# @hwut {
#     title:      "Hosts: this one as the place of a tool; the kinds of another, 'ssh'; the stages"
#     choices {
#         local     { requirements: ["engine.platforms.host_local"] }
#         ssh       { requirements: ["engine.platforms.host_ssh"] }
#         kinds     { requirements: ["engine.platforms.host_kinds_one_base"] }
#         reported  { requirements: ["services.run.report_not_taken"] }
#         probe     { requirements: ["engine.platforms.tool_probe"] }
#         imports   { requirements: ["engine.platforms.imports_no_face"] }
#         stages    { requirements: ["engine.platforms.steps_from_their_stage"] }
#         no-shell  { requirements: ["engine.platforms.host_local"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*"] }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE HOST (intend/63 section 5; spec/63 section 15): how a command
         line is started on this one, and how another is reached, kind by
         kind. PATH is a directory of mocks alone: 'ssh', 'scp' and the
         programs called note every call and answer as the page tells them;
         the machine's own are never seen. THAT A REAL HOST ANSWERS, THIS PAGE
         DOES NOT PROVE: only what is asked of 'ssh' and 'scp'.

CHOICES: local, ssh, kinds, reported, probe, no-shell, stages, imports;

local      'local' (H-16): a command line started here, in its root, its
           exit status and output; shell syntax refused, a program not
           found refused -- each (255, why); 'found' by hwut's resolver.
ssh        the kind 'ssh' (H-19; 'ssh.py'): what each function of 'Link' asks
           of 'ssh' and 'scp', word by word -- never a password, never a new
           host key, the key and the port; the daemon sent where the copy
           there answers another sha256; a host that does not answer.
kinds      ONE BASE CLASS (intend/78 K-3): every kind of 'LINK_DB' is a
           'Link', bears its own word, and answers all that the base asks; a
           planted kind that leaves functions out is named with them. A host
           that states no kind is reached by ssh. No key of a kind is a key
           of every host.
reported   A HOST THAT ANSWERS BY A REPORT (spec/63 D-55;
           'reported_host.py'): its steps, asked of '<directory>/r1.report'
           -- a report that is whole; none; an empty file; what is no JSON;
           the head of another host; another version, another 'compare',
           records of another form; another revision; local changes here; a
           report that was cut -- behind a case, and between the record of
           a case and the line that says it ended: A CASE IS REPORTED WHERE
           ITS END STANDS. Each time the step that failed and why, what was
           heard of it, and how many records are to be booked.
probe      what the probe of a tool misses here: names of programs, a
           library, a '$( )'.
no-shell   a line is started with no shell between (intend/65): a quoted
           word stays one word; a shell variable ('$HOME'), a redirection
           and two calls in one are refused as shell syntax, nothing
           started.
           MEASURED before (e441d02): a platform's step script ran with
           'shell=True' (platform.py, '_script_ran').
stages     THE STAGES (plan/50 PF-1; U-5, U-75), on a tool with four scripts:
           a step from the wrong stage is refused by name; the walk UNPREPARED
           -> PREPARED -> ACTIVE -> PREPARED -> UNPREPARED, ACTIVE until the
           last instance ended; check leaves the stage; a setup that fails
           leaves UNPREPARED, NOT PROVIDED.
imports    every module of engine/platforms imports the engine, the foundation
           and the standard library, no face (adm/LAYERING.txt); a planted
           one is named.
______________________________________________________________________________
"""
import ast
import json
import os
import sys
import tempfile

import config                                                     # noqa F401
from   config import HwutRunner                                   # noqa E402
from hwut.auxiliary.remove_tree import remove_tree                # noqa E402
from hwut.auxiliary.shown_path import root_masked   # noqa: E402
from hwut.engine.orchestrator.exploration.toolbox_conf import read_toolbox  # noqa E402
from hwut.engine.platforms import LaunchedTool                    # noqa E402
from hwut.engine.orchestrator.exploration import hosts_conf       # noqa E402
from hwut.engine.platforms import (CRevisionAsked, Host,          # noqa E402
                                   KIND_DEFAULT, LINK_DB, Link)
from hwut.engine.platforms import daemon_cache                    # noqa E402
from hwut.engine.platforms.local_host import LocalHost, lacking_on  # noqa E402
from hwut.engine.platforms.ssh import Ssh                         # noqa E402
from hwut.support.test_writing.python import stand_in            # noqa E402

#  A MOCK: IT NOTES ITS NAME AND WORDS, PRINTS THEM, AND EXITS 3 WHERE ITS
#  FIRST WORD IS 'fail'. As 'ssh' it plays a POSIX host; 'unreachable' does
#  not answer.
_WITNESS = """import json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
name = os.path.splitext(os.path.basename(sys.argv[0]))[0]
with open(os.path.join(here, "calls.txt"), "a") as fh:
    fh.write(json.dumps([name] + sys.argv[1:]) + "\\n")
if name == "ssh":
    if "unreachable" in sys.argv:
        print("ssh: unreachable: No route to host")
        sys.exit(255)
    if sys.argv[-1].startswith("uname"):
        print("Linux x86_64")
        sys.exit(0)
print(" ".join(sys.argv[1:]))
if sys.argv[1:2] == ["fail"]:
    print("it broke")
    sys.exit(3)
"""


def check(pair_list):
    """RETURN: True, every claim held; False, at least one did not --
    each printed as 'OK' or 'FAIL' with its claim."""
    ok = True
    for holds, claim in pair_list:
        print("  %s: %s" % ("OK  " if holds else "FAIL", claim))
        if not holds: ok = False
    return ok


def verdict(ok, sentence):
    """RETURN: None. The one closing line HWUT greps for."""
    print("%s: %s" % ("SUCCESS" if ok else "FAILURE", sentence))


PLATFORMS_DIR = os.path.join(config.HWUT_DIRECTORY, "engine", "platforms")


class Rig:
    """A root and a bin directory that alone is PATH, the mocks 'witness',
    'tool', 'ssh' and 'scp' in it; every call noted in 'calls.txt'."""

    def __init__(self):
        """RETURN: None. The fixture made and PATH set to it."""
        self.root = tempfile.mkdtemp(prefix="hwut_hosts_")
        self.bin  = os.path.join(self.root, "bin")
        for name in ("witness", "tool", "ssh", "scp"):
            stand_in.python_program(self.bin, name, _WITNESS)
        self.path = os.environ.get("PATH")
        os.environ["PATH"] = self.bin

    def calls(self):
        """RETURN: list of list of str, every call noted, in order: the
        program's name, then its words."""
        path = os.path.join(self.bin, "calls.txt")
        if not os.path.isfile(path): return []
        with open(path) as fh: return [json.loads(line) for line in fh]

    def close(self):
        """RETURN: None. PATH restored, the fixture removed."""
        os.environ["PATH"] = self.path or ""
        remove_tree(self.root)


def shown(result):
    """RETURN: str, a CStepResult in one line: 'passed', or the failure's
    name and its remedy."""
    if result.good_f: return "passed"
    return "%s: %s" % (result.failure.value, result.remedy)


def test_local():
    """RETURN: None. 'local' runs a line here, refuses what it cannot
    start, finds by hwut's resolver."""
    rig = Rig()
    try:
        host = LocalHost(rig.root)
        code, output = host.ran("witness one 'two words'")
        print("  ran:       %i %s" % (code, output.strip()))
        bad_code, bad = host.ran("witness a | tool")
        print("  pipe:      %i %s" % (bad_code, bad.splitlines()[-1].strip()))
        lost_code, lost = host.ran("nothing-here x")
        print("  lost:      %i %s" % (lost_code, lost.splitlines()[0].strip()))
        print("  found:     witness %s, nothing-here %s"
              % (host.found("witness"), host.found("nothing-here")))
        ok = check([
            ((code, output) == (0, "one two words\n"),
             "a line runs here, a quoted word one word"),
            (rig.calls() == [["witness", "one", "two words"]],
             "the program started once, the pipe's never"),
            (bad_code == 255 and "shell syntax" in bad,
             "shell syntax refused, nothing started"),
            (lost_code == 255 and "no program found" in lost,
             "a program not found refused"),
            (host.found("witness") is True
             and host.found("nothing-here") is False,
             "'found' by hwut's resolver"),
        ])
    finally:
        rig.close()
    verdict(ok, "'local' reaches this host by system calls.")


def test_ssh():
    """RETURN: None. The kind 'ssh': what is asked of 'ssh' and 'scp'."""
    import hwut.adm.version as version
    rig   = Rig()
    cache = os.path.join(rig.root, "cache")
    local = os.path.join(cache, version.string,
                         daemon_cache.system_of("Linux", "x86_64"),
                         "hwut-daemon")
    os.makedirs(os.path.dirname(local))
    with open(local, "w") as fh: fh.write("the packed daemon\n")
    before = os.environ.get("HWUT_DAEMON_CACHE")
    os.environ["HWUT_DAEMON_CACHE"] = cache
    key = os.path.expanduser("~/.ssh/lab")

    def said(call):
        """RETURN: str, a noted call without what differs between machines
        and versions."""
        return " ".join(call).replace(local, "<cache>/hwut-daemon") \
                             .replace(key, "~/.ssh/lab") \
                             .replace(version.string, "<v>")
    try:
        link = Ssh(hosts_conf.CHost("pc-lab3", user="frank", port=2222,
                                    key="~/.ssh/lab"), "/srv/work")
        fault_list = []
        for title, step in (("reach", link.fault_of_reach),
                            ("hwut", link.fault_of_hwut),
                            ("root", link.fault_of_root)):
            n = len(rig.calls())
            fault_list.append(step())
            print("  %s: %s" % (title, fault_list[-1] or "well"))
            for call in rig.calls()[n:]: print("      $ %s" % said(call))
        #  THE PROGRAM'S NAME, without what a stand-in is called on Windows
        #  ('ssh.CMD', measured 2027-01-01).
        program = os.path.basename(link.daemon_argv("--self", "pc-lab3")[0])
        if program.lower().endswith(stand_in.WINDOWS_EXTENSION):
            program = os.path.splitext(program)[0]
        argv = [program] + link.daemon_argv("--self", "pc-lab3")[1:]
        print("  the daemon is started by:")
        print("      $ %s" % said(argv))
        gone = Ssh(hosts_conf.CHost("unreachable"), "/w").fault_of_reach()
        print("  a host that does not answer: %s" % gone)
        call_list = rig.calls()
        option    = ["-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes"]
        ok = check([
            (fault_list == [None, None, None], "reached, hwut and 'root' "
                                               "there"),
            (call_list[0] == ["ssh"] + option + ["-T", "-i", key, "-p",
                                                 "2222", "frank@pc-lab3",
                                                 "exit"],
             "never a password, never a new host key; the key, the port, "
             "'user@host'"),
            (all(" ".join(option) in " ".join(call) for call in call_list),
             "the same options in every call, of 'scp' too"),
            ([call[0] for call in call_list].count("scp") == 1,
             "the daemon sent once: the copy there answered another sha256"),
            (argv[-3:] == [".hwut/daemon/%s/hwut-daemon" % version.string,
                           "--self", "pc-lab3"],
             "the daemon started by its path below the home there"),
            (gone is not None and "does not answer on ssh" in gone,
             "a host that does not answer is said, with ssh's last line"),
            ((Ssh.KIND, Ssh.KEY_TUPLE) == ("ssh", ("user", "port", "key")),
             "its word is 'ssh', its keys the login"),
        ])
    finally:
        if before is None: del os.environ["HWUT_DAEMON_CACHE"]
        else:              os.environ["HWUT_DAEMON_CACHE"] = before
        rig.close()
    verdict(ok, "the kind 'ssh' reaches a host by 'ssh' and 'scp'.")


def test_kinds():
    """RETURN: None. Every kind of host answers all that 'Link' asks."""
    asked = sorted(name for name, member in vars(Link).items()
                   if callable(member) and not name.startswith("__"))

    def left(link):
        """RETURN: list of str, the functions of 'Link' that the class
        'link' does not answer itself."""
        return [name for name in asked
                if getattr(link, name) is getattr(Link, name)]

    class Half(Link):
        """A planted kind that answers one question of six."""
        KIND = "half"

        def fault_of_reach(self):
            """RETURN: None."""
            return None
    print("  asked of every kind: %s" % ", ".join(asked))
    for kind, link in sorted(LINK_DB.items()):
        print("  %-5s keys: %-16s answers: %s"
              % (kind, ", ".join(link.KEY_TUPLE) or "-",
                 "all" if not left(link) else "NOT " + ", ".join(left(link))))
    print("  planted 'half' leaves out: %s" % ", ".join(left(Half)))
    link = Host(hosts_conf.CHost("pc-lab1"), ".", CRevisionAsked("r")).link
    print("  a host that states no kind: %s" % type(link).KIND)
    common = set(hosts_conf.COMMON_TUPLE) | {hosts_conf.KIND_KEY}
    ok = check([
        (len(asked) == 6, "the base class asks six things"),
        (all(issubclass(link, Link) and link.KIND == kind
             for kind, link in LINK_DB.items()),
         "every kind is a 'Link' and bears its own word"),
        (not any(left(link) for link in LINK_DB.values()),
         "every kind answers all of them"),
        (left(Half) == [name for name in asked if name != "fault_of_reach"],
         "a kind that leaves functions out is named with them"),
        (KIND_DEFAULT == "ssh" and isinstance(link, Ssh),
         "a host that states no kind is reached by ssh"),
        (not any(common & set(link.KEY_TUPLE) for link in LINK_DB.values()),
         "no key of a kind is a key of every host"),
    ])
    verdict(ok, "one base class, and the kinds answer it.")


def test_probe():
    """RETURN: None. A tool's probe on this host."""
    rig = Rig()
    try:
        here = LocalHost(rig.root)
        case_list = (("found",   ("witness", "tool")),
                     ("lost",    ("witness", "jtagconfig")),
                     ("library", ("library:hwut-no-such",)))
        answer_list = [lacking_on(here, names, None) for _, names in case_list]
        for (name, names), lacking in zip(case_list, answer_list):
            print("  %-8s %-22s lacking: %s"
                  % (name + ":", " ".join(names), " ".join(lacking) or "-"))
        started = len(rig.calls())
        good, bad = (lacking_on(here, (), line)
                     for line in ("witness well", "witness fail"))
        print("  call:    'witness well' exits 0; lacking: %s" % (good or "-"))
        print("  call:    'witness fail' exits 3; lacking: %s" % " ".join(bad))
        ok = check([
            (answer_list[:2] == [(), ("jtagconfig",)],
             "names: asked of hwut's resolver, what is not found is named"),
            (answer_list[2] == ("library:hwut-no-such",),
             "a library that the loader does not find is named"),
            (started == 0, "a probe of names starts nothing"),
            ((good, bad) == ((), ("its probe says: fail",)),
             "a probe that is a call answers by its exit status, and a "
             "failing one by the first line it printed"),
        ])
    finally:
        rig.close()
    verdict(ok, "a tool's probe asks this host.")


def test_no_shell():
    """RETURN: None. A line is a call: no shell between."""
    rig = Rig()
    try:
        host = LocalHost(rig.root)
        words, variable, redirected, doubled = (
            host.ran(line) for line in ("witness 'a b' c", "witness $HOME",
                                        "witness x > out.txt",
                                        "witness && tool"))
        print("  words:    %i" % words[0])
        print("  noted:    %s" % json.dumps(rig.calls()))
        print("  variable: %i" % variable[0])
        print("  redirect: %i" % redirected[0])
        print("  two:      %i" % doubled[0])
        ok = check([
            (rig.calls() == [["witness", "a b", "c"]],
             "a quoted word one word"),
            (variable[0] == 255 and "shell syntax" in variable[1],
             "a shell variable refused"),
            (redirected[0] == 255 and "shell syntax" in redirected[1]
             and not os.path.exists(os.path.join(rig.root, "out.txt")),
             "a redirection refused, nothing written"),
            (doubled[0] == 255 and "shell syntax" in doubled[1],
             "two calls in one line refused"),
            (len(rig.calls()) == 1, "nothing else started"),
        ])
    finally:
        rig.close()
    verdict(ok, "a line runs with no shell between.")


def test_stages():
    """RETURN: None. The steps of a tool, each from the right stage and from
    the wrong one."""
    text = 'x { doc: "x", probe: "witness", ' + ", ".join(
               '%s: "$( witness %s )"' % (step, step) for step in
               ("setup", "launch", "shutdown", "teardown")) + " }"
    rig  = Rig()

    def made(text):
        """RETURN: LaunchedTool, a new one of the tool 'text' defines."""
        return LaunchedTool(read_toolbox("toolbox { %s }" % text,
                                         "toolbox.conf")[0]["x"], rig.root)

    def refused(title, step):
        """RETURN: bool, 'step' raises AssertionError; its words shown."""
        try:
            step()
        except AssertionError as error:
            print("    %-32s refused: %s" % (title, error))
            return True
        print("    %-32s NOT refused" % title)
        return False
    try:
        tool  = made(text)
        wrong = [refused("setup without a passed check", tool.setup),
                 refused("launch before setup", tool.launch),
                 refused("shutdown before launch", tool.shutdown),
                 refused("teardown before setup", tool.teardown)]
        stage_list = []
        for title, step in (("check", tool.check), ("setup", tool.setup),
                            ("check", tool.check),
                            ("launch 1", lambda: tool.launch(1)),
                            ("launch 2", lambda: tool.launch(2)),
                            ("shutdown 1", lambda: tool.shutdown(1)),
                            ("shutdown 2", lambda: tool.shutdown(2)),
                            ("teardown", tool.teardown)):
            result = step()
            stage_list.append(tool.stage.name)
            print("    %-12s %-8s -> %s" % (title, "passed" if result.good_f
                                            else "failed", tool.stage.name))
            if title == "launch 1":
                wrong += [refused("setup while active", tool.setup),
                          refused("teardown while active", tool.teardown),
                          refused("instance 1 launched twice", tool.launch)]
        wrong.append(refused("setup again without a new check", tool.setup))
        broken = made(text.replace("witness setup", "witness fail"))
        broken.check()
        failed = broken.setup()
        print("    a setup that fails: %s: %s -> %s"
              % (failed.failure.value, failed.remedy, broken.stage.name))
        ok = check([
            (all(wrong), "every step from the wrong stage: refused"),
            (stage_list == ["UNPREPARED", "PREPARED", "PREPARED", "ACTIVE",
                            "ACTIVE", "ACTIVE", "PREPARED", "UNPREPARED"],
             "check changes no stage; ACTIVE until the last instance ended"),
            (not failed.good_f and broken.stage.name == "UNPREPARED",
             "a failed setup: the stage stays UNPREPARED"),
        ])
    finally:
        rig.close()
    verdict(ok, "the stages of what is made ready for a run.")


def foreign_import_list(path, package):
    """
    RETURN: list of str, every import in the module at 'path' that is
            neither the standard library nor below 'hwut.engine',
            'hwut.auxiliary' or 'hwut.adm' --
            relative imports resolved against 'package'. Empty, where
            the module keeps the law.
    """
    with open(path) as fh: tree = ast.parse(fh.read(), path)
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            name_list = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package.split(".")[:len(package.split("."))
                                            - node.level + 1]
                name_list = [".".join(base + ([node.module]
                                              if node.module else []))]
            else:
                name_list = [node.module]
        else:
            continue
        for name in name_list:
            top = name.split(".")[0]
            if name == "hwut.engine" or name.startswith("hwut.engine."):
                continue
            #  THE FOUNDATION IS NO FACE (adm/LAYERING.txt: 'engine/* ->
            #  adm', 'engine/* -> auxiliary'; spec/42 section 4, amended
            #  2026-12-22).
            if name.split(".")[:2] in (["hwut", "auxiliary"], ["hwut", "adm"]):
                continue
            if top != "hwut" and top in sys.stdlib_module_names:
                continue
            found.append("%s:%i: %s" % (os.path.basename(path),
                                         node.lineno, name))
    return found


def test_reported():
    """RETURN: None. See the head of this file."""
    from hwut.engine.platforms          import ReportedHost
    from hwut.engine.platforms.identity import RECORD_FORM, identity
    directory = tempfile.mkdtemp(prefix="hwut_reported_")
    spec      = hosts_conf.CHost("r1", runner_f=True)
    path      = os.path.join(directory, "r1.report")
    head = dict({"kind": "report.head", "host": "r1", "toolboxes": ["lab"],
                 "revision": "R", "record": RECORD_FORM}, **identity())
    def ended(test):
        """RETURN: dict, the line that says: the case 'test' ended."""
        return {"kind": "run.event",
                "event": {"kind": "run-ended", "directory": "one/TEST",
                          "task": test}}
    body = [{"kind": "run.event", "event": {"kind": "tree-begun"}},
            {"kind": "platform.record", "directory": "one/TEST",
             "test": "test-a.sh", "choice": None}, ended("test-a.sh"),
            {"kind": "platform.record", "directory": "one/TEST",
             "test": "test-b.sh", "choice": None}, ended("test-b.sh")]
    done = [{"kind": "plan.done", "exit": 0}]

    def masked(text):
        """RETURN: str, 'text' without what differs from day to day."""
        #  A FILE BELOW '<dir>' IS SHOWN WITH '/' ON EVERY SYSTEM (measured
        #  on Windows: '<dir>\\r1.report').
        #  hwut says it with '/' itself now; 'root_masked' takes the root
        #  in either spelling.
        text = root_masked(text, directory, "<dir>")
        for word, name in ((directory + os.sep, "<dir>/"),
                           (directory, "<dir>"),
                           (identity()["version"], "<this hwut>"),
                           (identity()["compare"][:12], "<this compare>")):
            text = text.replace(word, name)
        return text

    def walked(title, line_list, asked=CRevisionAsked("R")):
        """RETURN: None. The report of the lines 'line_list' (None: no
        file) asked for a run whose revision is 'asked'."""
        if os.path.exists(path): os.remove(path)
        if line_list is not None:
            with open(path, "w") as handle:
                for line in line_list:
                    handle.write(line if isinstance(line, str)
                                 else json.dumps(line) + "\n")
        host, heard = ReportedHost(spec, ".", asked, directory), []
        for step in ("check", "setup", "launch", "active"):
            result = host.run_part({}, ".", heard.append) \
                     if step == "active" else getattr(host, step)()
            if not result.good_f: break
        fresh = ReportedHost(spec, ".", asked, directory)
        print("  %s\n      %s; heard %i line(s); %i record(s) to book"
              % (title,
                 "every step passed" if result.good_f
                 else "%s: %s, %s" % (step, result.failure.value,
                                      masked(result.remedy)),
                 len(heard), len(fresh.record_tuple())))

    walked("whole", [head] + body + done)
    walked("no file", None)
    walked("an empty file", [])
    walked("no JSON in its second line", [head, "this is no line\n"] + done)
    walked("no head", body + done)
    walked("the head of another host", [dict(head, host="r9")] + body + done)
    walked("of another version",
           [dict(head, version="1.9.9")] + body + done)
    walked("of another 'compare'",
           [dict(head, compare="0" * 64)] + body + done)
    walked("records of another form", [dict(head, record=1)] + body + done)
    walked("of another revision", [dict(head, revision="Q")] + body + done)
    walked("of this revision, with changes there",
           [dict(head, revision="R+changes")] + body + done)
    walked("local changes here", [head] + body + done,
           CRevisionAsked("R", changed_f=True))
    walked("cut behind its first case", [head] + body[:3])
    walked("cut behind the record of its second case, before that ended",
           [head] + body[:4])
    remove_tree(directory)
    verdict(True, "the steps of a host, asked of its report.")


def test_imports():
    """RETURN: None. Every module of engine/platforms read for imports
    of a face -- beyond the engine, the foundation ('auxiliary', 'adm')
    and the standard library; a planted one named."""
    module_list = sorted(f for f in os.listdir(PLATFORMS_DIR)
                         if f.endswith(".py"))
    found = []
    for name in module_list:
        found += foreign_import_list(os.path.join(PLATFORMS_DIR, name),
                                     "hwut.engine.platforms")
        print("  read: engine/platforms/%s" % name)
    for line in found: print("  FOREIGN: %s" % line)
    planted_dir = tempfile.mkdtemp(prefix="hwut_platforms_planted_")
    planted = os.path.join(planted_dir, "planted.py")
    with open(planted, "w") as fh:
        fh.write("import os\nfrom ...services.lib import x\n"
                 "from hwut.services import run\nfrom . import local\n")
    seen = foreign_import_list(planted, "hwut.engine.platforms")
    remove_tree(planted_dir)
    for line in seen: print("  planted, named: %s" % line)
    ok = check([
        (len(module_list) >= 3, "the helper's modules were read"),
        (not found, "no module imports a face -- only the engine, the "
                    "foundation and the standard library"),
        (seen == ["planted.py:2: hwut.services.lib",
                  "planted.py:3: hwut.services"],
         "a planted face import is named, relative and absolute alike"),
    ])
    verdict(ok, "the engine imports nothing of the faces.")


if __name__ == "__main__":
    HwutRunner(
        argv       = sys.argv,
        title      = "Hosts",
        choice_map = {
            "local":    test_local,
            "ssh":      test_ssh,
            "kinds":    test_kinds,
            "reported": test_reported,
            "probe":    test_probe,
            "no-shell": test_no_shell,
            "stages":   test_stages,
            "imports":  test_imports,
        },
        happy      = "SUCCESS.*",
    ).run()
