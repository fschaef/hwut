#! /usr/bin/env python3
#
# @hwut {
#     title:      "Hosts: the wires 'local' and ssh; what is asked there; the stages"
#     choices {
#         local     { requirements: ["engine.platforms.host_local"] }
#         ssh       { requirements: ["engine.platforms.host_ssh"] }
#         probe     { requirements: ["engine.platforms.tool_probe", "engine.platforms.host_probe"] }
#         imports   { requirements: ["engine.platforms.imports_no_face"] }
#         stages    { requirements: ["engine.platforms.steps_from_their_stage"] }
#         no-shell  { requirements: ["engine.platforms.host_local"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*"] }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE HOST (intend/63 section 5): how a command line reaches it, and
         how it is asked what is there. PATH is a directory of stand-ins
         alone: the 'ssh' and the programs called are fakes that note every
         call; the machine's own are never seen. THAT A REAL HOST ANSWERS,
         THIS PAGE DOES NOT PROVE: only what is asked of 'ssh'.

CHOICES: local, ssh, probe, no-shell, stages, imports;

local      'local' (H-16): a command line started here, in its root, its
           exit status and output; shell syntax refused, a program not
           found refused -- each (255, why); 'found' by hwut's resolver.
ssh        an ssh host (H-19): the wire of 'ssh.py' -- its options, the
           line run in 'root' there; 'where' the host; 'found' asked there.
probe      what the probe of a tool misses on a host: names of programs, a
           library, a '$( )'; a host that does not answer.
           MEASURED before (3e7a8442): a tool missing on an ssh host passed.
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
from hwut.engine.orchestrator.exploration.tools_conf import read_tools  # noqa E402
from hwut.engine.platforms import LaunchedTool                    # noqa E402
from hwut.engine.platforms.host_wire import (LocalHost, SshHost,  # noqa E402
                                             lacking_on)
from hwut.support.test_writing.python import stand_in            # noqa E402

#  A PROGRAM THAT NOTES ITS NAME AND WORDS, PRINTS THEM, AND EXITS 3 WHERE
#  ITS FIRST WORD IS 'fail'. As 'ssh' it stands for a POSIX host that has
#  'witness' and 'tool', and nothing else; 'unreachable' does not answer.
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
    if sys.argv[-1].startswith("command -v"):
        sys.exit(0 if sys.argv[-1].split()[-1] in ("witness", "tool") else 1)
    if sys.argv[-1].endswith("fail"): sys.exit(3)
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
    """A root and a bin directory that alone is PATH, the stand-ins
    'witness', 'tool' and 'ssh' in it; every call noted in 'calls.txt'."""

    def __init__(self):
        """RETURN: None. The fixture made and PATH set to it."""
        self.root = tempfile.mkdtemp(prefix="hwut_hosts_")
        self.bin  = os.path.join(self.root, "bin")
        for name in ("witness", "tool", "ssh"):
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
        print("  where:     '%s', name '%s'" % (host.where(), host.name))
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
            (host.where() == "" and host.name == "local",
             "'local' names no place"),
        ])
    finally:
        rig.close()
    verdict(ok, "'local' reaches this host by system calls.")


def test_ssh():
    """RETURN: None. An ssh host runs a line over today's wire."""
    rig = Rig()
    try:
        host = SshHost("pc-lab3", {"host": "frank@pc-lab3",
                                   "root": "/srv/work",
                                   "key": "~/.ssh/lab", "port": 2222})
        code, output = host.ran("make -s helpers")
        call = rig.calls()[0]
        print("  call:      %s" % " ".join(call))
        print("  ran:       %i" % code)
        print("  where:     %s" % host.where())
        print("  found:     witness %s, gcc %s"
              % (host.found("witness"), host.found("gcc")))
        ok = check([
            (code == 0, "the line ran"),
            (call == ["ssh", "-o", "BatchMode=yes", "-o",
                      "StrictHostKeyChecking=yes", "-T", "-i", "~/.ssh/lab",
                      "-p", "2222", "frank@pc-lab3",
                      "cd '/srv/work' && make -s helpers"],
             "ssh.py's options, the line run in 'root' there"),
            (host.where() == "host 'frank@pc-lab3'", "'where' the host"),
            (host.found("witness") is True and host.found("gcc") is False,
             "programs asked for there"),
            (host.root == "/srv/work" and host.name == "pc-lab3",
             "name and root kept"),
        ])
    finally:
        rig.close()
    verdict(ok, "an ssh host is today's wire.")


def test_probe():
    """RETURN: None. A tool's probe on 'local' and on an ssh host."""
    rig = Rig()
    try:
        here  = LocalHost(rig.root)
        there = SshHost("pc-lab5", {"host": "pc-lab5", "root": "/w"})
        gone  = SshHost("pc-lab6", {"host": "unreachable", "root": "/w"})
        case_list = (("found", here,  ("witness", "tool")),
                     ("lost",  here,  ("witness", "jtagconfig")),
                     ("far",   there, ("witness", "tool")),
                     ("far",   there, ("witness", "jtagconfig")),
                     ("far",   there, ("library:vterm",)),
                     ("gone",  gone,  ("witness",)))
        answer_list = [lacking_on(host, names, None)
                       for _, host, names in case_list]
        for (name, _, names), lacking in zip(case_list, answer_list):
            print("  %-6s %-22s lacking: %s"
                  % (name + ":", " ".join(names), " ".join(lacking) or "-"))
        asked = [call[-1] for call in rig.calls()]
        line  = lacking_on(there, (), "witness fail")
        print("  call:  'witness fail' exits 3 there; lacking: %s" % line)
        ok = check([
            (answer_list[:2] == [(), ("jtagconfig",)],
             "here: asked of hwut's resolver"),
            (answer_list[2:4] == [(), ("jtagconfig",)],
             "a tool missing on an ssh host is missing"),
            (answer_list[4] == ("library:vterm",),
             "a library is not found there: nothing asks for it"),
            (len(answer_list[5]) == 1 and "unreachable" in answer_list[5][0],
             "a host that does not answer: nothing is there, and why"),
            ("command -v witness" in asked, "asked there, by its shell"),
            (line == ("witness fail",), "a probe that is a call runs there"),
        ])
    finally:
        rig.close()
    verdict(ok, "a tool's probe asks its host.")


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
        return LaunchedTool(read_tools(text, "tools.conf")[0]["x"], rig.root)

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
            "probe":    test_probe,
            "no-shell": test_no_shell,
            "stages":   test_stages,
            "imports":  test_imports,
        },
        happy      = "SUCCESS.*",
    ).run()
