#! /usr/bin/env python3
#
# @hwut {
#     title:      "Hosts and tool instances: the wires 'local' and ssh, a tool on a host"
#     choices {
#         local     { requirements: ["engine.platforms.host_local"] }
#         ssh       { requirements: ["engine.platforms.host_ssh"] }
#         probe     { requirements: ["engine.platforms.tool_probe"] }
#         steps     { requirements: ["engine.platforms.tool_steps"] }
#         no-shell  { requirements: ["engine.platforms.tool_steps"] }
#         spec      { requirements: ["engine.platforms.tool_spec"] }
#         kinds     { requirements: ["engine.platforms.tool_kind"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*"] }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE HOST AND THE TOOL INSTANCE (intend/63 section 5, cut S-3a),
         beside the platform kinds, called by nobody but this page. PATH
         is a directory of stand-ins alone: the 'ssh' and the programs
         the scripts call are fakes that note every call; the machine's
         own are never seen.

CHOICES: local, ssh, probe, steps, no-shell, spec, kinds;

local      'local' (H-16): a command line started here, in its root, its
           exit status and output; shell syntax refused, a program not
           found refused -- each (255, why); 'found' by hwut's resolver.
ssh        an ssh host (H-19): the wire of 'ssh.py' -- its options, the
           line run in 'root' there; 'where' the host; 'found' None: the
           daemon probes there (plan P-29).
probe      a tool's probe on a host: every program found; one of each
           group of alternatives enough; a missing one NOT AVAILABLE,
           naming tool, host and program; on an ssh host passed here.
steps      the walk UNPREPARED -> PREPARED -> ACTIVE -> PREPARED ->
           UNPREPARED, each script ONCE (H-15); a launch that fails stays
           PREPARED, NOT LAUNCHABLE, the call's last line; a step from
           the wrong stage refused by name.
no-shell   a script is ONE '$( )' call, started with no shell between
           (intend/65): a quoted word stays one word; a shell variable
           ('$HOME') and a redirection are refused as shell syntax,
           nothing started; two calls in one script refused.
           MEASURED before (e441d02): a platform's step script runs with
           'shell=True' (platform.py, '_script_ran').
spec       the faults of a tool's spec: a key no tool has, 'at_once' no
           number >= 1, a script that is no call, two calls in one.
kinds      the work of a kind wrapped, not rewritten (H-14, H-15): a
           board's 'check' its probe, its 'job_n' 1 its 'at_once', its
           steps the board's; a container's probe its check ('no engine
           on PATH'), no bound of its own.
______________________________________________________________________________
"""
import json
import os
import sys
import tempfile

import config                                                     # noqa F401
from   config import HwutRunner                                   # noqa E402
from hwut.auxiliary.remove_tree import remove_tree                # noqa E402
from hwut.engine.platforms.board import Board                     # noqa E402
from hwut.engine.platforms.container import Container             # noqa E402
from hwut.engine.platforms.host_wire import LocalHost, SshHost    # noqa E402
from hwut.engine.platforms.tool_instance import (KindTool,        # noqa E402
                                                 ToolInstance)
from hwut.support.test_writing.python import stand_in            # noqa E402

#  A PROGRAM THAT NOTES ITS NAME AND WORDS, PRINTS THEM, AND EXITS 3 WHERE
#  ITS FIRST WORD IS 'fail'.
_WITNESS = """import json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
name = os.path.splitext(os.path.basename(sys.argv[0]))[0]
with open(os.path.join(here, "calls.txt"), "a") as fh:
    fh.write(json.dumps([name] + sys.argv[1:]) + "\\n")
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
        print("  found:     %s" % host.found("gcc"))
        ok = check([
            (code == 0, "the line ran"),
            (call == ["ssh", "-o", "BatchMode=yes", "-o",
                      "StrictHostKeyChecking=yes", "-T", "-i", "~/.ssh/lab",
                      "-p", "2222", "frank@pc-lab3",
                      "cd '/srv/work' && make -s helpers"],
             "ssh.py's options, the line run in 'root' there"),
            (host.where() == "host 'frank@pc-lab3'", "'where' the host"),
            (host.found("gcc") is None, "programs probed there, not here"),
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
        found = ToolInstance("gcc", here, {"probe": (("witness",),
                                                     ("cc", "tool"))})
        lost  = ToolInstance("de10", here, {"probe": (("witness",),
                                                      ("jtagconfig",),
                                                      ("quartus", "q2"))})
        far   = ToolInstance("de10", there, {"probe": (("jtagconfig",),)})
        none  = ToolInstance("plain", here, {})
        for name, tool in (("found", found), ("lost", lost), ("far", far),
                           ("none", none)):
            print("  %-6s %s" % (name + ":", shown(tool.probe())))
        ok = check([
            (found.probe().good_f, "every program found, one alternative "
                                   "of a group enough"),
            (shown(lost.probe()) == "NOT AVAILABLE: tool 'de10': not found: "
                                    "jtagconfig, quartus or q2",
             "the missing named, alternatives joined by 'or'"),
            (far.probe().good_f, "an ssh host's probe is its daemon's"),
            (none.probe().good_f, "no probe, nothing to miss"),
            (found.stage.name == "UNPREPARED", "a probe changes no stage"),
            (rig.calls() == [], "a probe starts nothing"),
        ])
    finally:
        rig.close()
    verdict(ok, "a tool's probe asks its host.")


def test_steps():
    """RETURN: None. The walk of a tool on 'local', each script once."""
    rig = Rig()
    try:
        host = LocalHost(rig.root)
        tool = ToolInstance("linux", host, {
                   "setup":    "$( tool build )",
                   "launch":   "$( tool run )",
                   "shutdown": "$( tool rm )",
                   "teardown": "$( tool rmi )"})
        walk = []
        for step in ("setup", "launch", "shutdown", "teardown"):
            result = getattr(tool, step)()
            walk.append((step, shown(result), tool.stage.name))
            print("  %-9s %-7s -> %s" % (step, shown(result),
                                         tool.stage.name))
        steps_called = [call[1] for call in rig.calls()]
        wrong = []
        for step in ("launch", "shutdown", "teardown"):
            try:
                getattr(tool, step)()
            except AssertionError as refusal:
                wrong.append(str(refusal))
        for line in wrong: print("  refused:  %s" % line)
        broken = ToolInstance("de10", host, {"launch": "$( witness fail )"})
        broken.setup()
        result = broken.launch()
        print("  broken:   %s -> %s" % (shown(result), broken.stage.name))
        ok = check([
            ([stage for _, _, stage in walk]
             == ["PREPARED", "ACTIVE", "PREPARED", "UNPREPARED"],
             "the walk, stage by stage"),
            (all(text == "passed" for _, text, _ in walk), "every step passed"),
            (steps_called == ["build", "run", "rm", "rmi"],
             "each script once, in order"),
            (wrong == ["tool 'linux': launch from stage UNPREPARED",
                       "tool 'linux': shutdown from stage UNPREPARED",
                       "tool 'linux': teardown from stage UNPREPARED"],
             "a step from the wrong stage refused by name"),
            (shown(result) == "NOT LAUNCHABLE: tool 'de10': 'witness fail' "
                              "exited 3: it broke"
             and broken.stage.name == "PREPARED",
             "a failed launch stays PREPARED, its last line the remedy"),
        ])
    finally:
        rig.close()
    verdict(ok, "a tool is made ready once and ended once.")


def test_no_shell():
    """RETURN: None. A tool's script is a call: no shell between."""
    rig = Rig()
    try:
        host  = LocalHost(rig.root)
        words = ToolInstance("t", host, {"setup": "$( witness 'a b' c )"})
        dolar = ToolInstance("t", host, {"setup": "$( witness $HOME )"})
        redir = ToolInstance("t", host, {"setup": "$( witness x > out.txt )"})
        two   = ToolInstance("t", host, {"setup": "$( witness ) $( tool )"})
        print("  words:    %s" % shown(words.setup()))
        print("  noted:    %s" % json.dumps(rig.calls()))
        variable = dolar.setup()
        print("  variable: %s" % variable.failure.value)
        redirected = redir.setup()
        print("  redirect: %s" % redirected.failure.value)
        doubled = two.setup()
        print("  two:      %s" % doubled.remedy)
        ok = check([
            (rig.calls() == [["witness", "a b", "c"]],
             "a quoted word one word"),
            (not variable.good_f and "shell syntax" in variable.remedy,
             "a shell variable refused"),
            (not redirected.good_f and "shell syntax" in redirected.remedy
             and not os.path.exists(os.path.join(rig.root, "out.txt")),
             "a redirection refused, nothing written"),
            (not doubled.good_f and "2 calls in one string" in doubled.remedy,
             "two calls in one script refused"),
            (len(rig.calls()) == 1, "nothing else started"),
        ])
    finally:
        rig.close()
    verdict(ok, "a tool's script runs with no shell between.")


def test_spec():
    """RETURN: None. The faults of a tool's spec, each named."""
    fault_list = ToolInstance.spec_faults("de10", {
                     "probe":    (("jtagconfig",),),
                     "at_once":  0,
                     "flash":    "$( x )",
                     "setup":    "make",
                     "launch":   "$( a ) $( b )",
                     "teardown": "$( )"})
    for key, text in fault_list: print("  %-9s %s" % (key + ":", text))
    clean = ToolInstance.spec_faults("de10", {"probe": (("jtagconfig",),),
                                              "at_once": 1,
                                              "setup": "$( make -s )"})
    print("  clean:    %s" % (clean,))
    ok = check([
        ([key for key, _ in fault_list]
         == ["flash", "at_once", "setup", "launch", "teardown"],
         "one fault per key, in order"),
        (clean == (), "a spec that reads has none"),
        (ToolInstance.spec_faults("x", {"at_once": True})
         == (("at_once", "tool 'x': 'at_once' wants a number >= 1"),),
         "'true' is no number"),
    ])
    verdict(ok, "a tool's spec is checked key by key.")


def test_kinds():
    """RETURN: None. A board and a container wrapped as tools."""
    rig = Rig()
    try:
        here    = Board("de10", {"name": "de10", "kind": "board",
                                 "check": "exit 0"}, root=rig.root)
        gone    = Board("de10", {"name": "de10", "kind": "board",
                                 "check": "exit 4"}, root=rig.root)
        board   = KindTool("de10", here)
        absent  = KindTool("de10", gone)
        box     = KindTool("linux", Container("linux", {"name": "linux",
                                                         "kind": "container",
                                                         "image": "x"},
                                              root=rig.root))
        walk = [shown(board.probe())]
        for step in ("setup", "launch", "shutdown", "teardown"):
            walk.append("%s %s" % (shown(getattr(board, step)()),
                                   board.stage.name))
        for line in walk: print("  board:     %s" % line)
        print("  absent:    %s" % shown(absent.probe()))
        print("  container: %s" % shown(box.probe()))
        ok = check([
            (board.at_once() == 1, "a board's 'job_n' 1 is its 'at_once'"),
            (walk == ["passed", "passed PREPARED", "passed ACTIVE",
                      "passed PREPARED", "passed UNPREPARED"],
             "the board's own steps, its stage the tool's"),
            (shown(absent.probe()).startswith("NOT AVAILABLE: 'exit 4' "
                                              "exited 4"),
             "a board's 'check' that fails: NOT AVAILABLE"),
            (box.at_once() is None, "a container bounds nothing of its own"),
            (not box.probe().good_f
             and "podman or docker" in box.probe().remedy,
             "a container's check its probe"),
        ])
    finally:
        rig.close()
    verdict(ok, "a kind's work is wrapped, not rewritten.")


if __name__ == "__main__":
    HwutRunner(
        argv       = sys.argv,
        title      = "Hosts and tool instances",
        choice_map = {
            "local":    test_local,
            "ssh":      test_ssh,
            "probe":    test_probe,
            "steps":    test_steps,
            "no-shell": test_no_shell,
            "spec":     test_spec,
            "kinds":    test_kinds,
        },
        happy      = "SUCCESS.*",
    ).run()
