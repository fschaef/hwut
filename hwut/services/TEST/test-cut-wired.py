#! /usr/bin/env python3
#
# @hwut {
#     title:      "The cut among hosts with a wire: every host of a list has its share (S-5d)"
#     choices {
#         cut   { requirements: ["engine.orchestrator.run.wired_hosts_share"] }
#         tools { requirements: ["engine.orchestrator.plan.host_of_a_case", "engine.orchestrator.run.wired_hosts_share"] }
#         caps  { requirements: ["engine.orchestrator.run.caps_of_a_host"] }
#         local { requirements: ["engine.orchestrator.run.wired_hosts_share", "services.run.cut_read"] }
#         fallback { requirements: ["engine.orchestrator.run.fallback"] }
#         host     { requirements: ["engine.orchestrator.run.host_wanted"] }
#         directories { requirements: ["engine.orchestrator.run.cases_left_by_hosts_counted"] }
#         equal    { requirements: ["engine.orchestrator.run.hosts_equal_books"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE CUT OF A RUN AMONG HOSTS THAT ARE REACHED BY A WIRE (spec/63
         S-5d, D-79; intend/82: "which host has a case is the plan's").
         ONE CUTTER FOR EVERY HOST: the hosts of the list of a toolbox share
         its cases by the rule that cuts the shares of 'hwut.plan --json'
         ('plan/share.py'), and each is handed the plan of its share.

THE PROJECT   that of 'spread.framed_project'. THE HOSTS are of the kind
              'loop' ('spread.Loop'): hwut's daemon on this machine, each
              host its own tree. No ssh.

CHOICES: cut, tools, caps, local, fallback, host, directories, equal;

cut      'lab' on r1 AND r2, 'rig' on r3. What the run determines: the part
         of each host and the nodes of its plan. Then 'hwut.run ci.conf':
         every case is booked HERE, under the host of its share -- 'env'
         says toolbox and host.
         MEASURED before (main a85738b9): r1 had the eight cases of 'lab',
         and the run said "NOTE  toolbox 'lab' on 'r1'; 'r2' not used yet".
tools    A HOST PROVIDES TOOLS, NOT TOOLBOXES (intend/85 law 24): r1 provides
         'lab', r2 two tools of it, 'lab.far' and 'lab.execute'; no case
         asks for more: the same cut as in 'cut'. 'four/TEST' needs no tool, its
         'on_before_test' one of 'rig': its case goes to r3, which has it.
caps     THE LIMITS THAT A HOST STATES TRAVEL WITH ITS PLAN (intend/85 law
         31): 'test-b.sh', which goes to r1, and 'test-d.sh', which goes to
         r2, sleep 2 s under a limit of 1 s of their own. r1 states 10 s: ok.
         r2 states none: killed.
local    'lab' on r1 and, behind it, on 'local': THIS HOST TAKES ITS SHARE
         (spec/63 E-132, D-88). The cut deals the eight cases of 'lab'
         among r1 and this host; this host is determined a second time,
         with its share, and runs it: booked under 'lab,local'.
         MEASURED before (main c17d7476): "NOTE  toolbox 'lab': 'local'
         takes no share of its cases yet; 'r1' has them", and r1 ran all
         eight.
         Then THE CUT WRITTEN AND READ BACK (spec/63 D-87): 'hwut.plan
         ci.conf --json=plan.json' writes the share of this host under
         'here' and names what is this host's without a cut; below 'hosts'
         stand r1 and r3, the hosts to be started; 'hwut.run ci.conf
         --plan=plan.json' reads the cut -- for the hosts with a wire and
         for this one -- and books as before.
fallback THE FALLBACK (spec/63 S-6, D-93): WHAT IS NOT THE TEST'S FAULT GOES
         TO ANOTHER HOST -- THE NEXT ONE IN THE FILE THAT PROVIDES WHAT THE
         CASE NEEDS. Per scene: the exit of 'hwut.run ci.conf', what
         the hosts and the fallback said, the book.
           r1 fails at its bring-up ('setup' ends 1), r2 provides 'lab'
             too: the four cases of r1 run again on r2, said in a NOTE;
             eight lines 'lab,r2'; exit 0 -- every case has a result.
           r1 LACKS THE TOOL that its toolbox promises: its four cases are
             left untested there by what the host did not provide, and run
             on r2.
           r2 of r1, r2, r3 fails: its three cases run on r3, the next
             in the file -- not on r1, not cut among the two.
           r1 and r2 fail: nobody is left; eight cases skipped, not
             booked, exit 4.
           r1 fails and provides 'lab' alone: as before -- "8 case(s)
             skipped, not booked", exit 4.
           '--exclude-host r1': the cut is made WITHOUT r1; r2 has the
             eight (E-181 mended for a host with a wire).
         MEASURED before (main e8e0f1a3): with r1 broken and r2 in the
         list, "4 case(s) skipped, not booked", exit 4; with
         '--exclude-host r1' the toolbox 'lab' went whole, eight cases out.
host     '--host <name>' IN A RUN (intend/85 S-15): the cut is made as ever, and
         only what it gives to the hosts named runs; the cases of the others
         are not asked for. 'r1'; 'local', which has the one case that needs
         no tool; 'r1' and 'r3'; 'r1' where it fails at its bring-up --
         r2 provides the same and does not take over, for its cases are not
         wanted --; the cut read; 'r2' beside '--toolbox rig', nothing; a
         host that the file has not: REFUSED. Then, after a run of the
         whole, the same words in 'hwut.report.list': THE LAST VERDICT'S
         HOST, and no cut.
directories  A DIRECTORY WHOSE CASES NO HOST BROUGHT IS NOT GREEN (the list of
         errors, D-146): the final tree of 'hwut.run ci.conf' -- r1 fails at
         its bring-up and provides 'lab' alone; r1 lacks the tool; r1 and r2
         fail, nobody is left; r1 fails and r2 takes its cases over: all ok.
         MEASURED before (main 4f659e0b): '8 untested', exit 4, and 'one'
         and 'two' '[OK] 0/0'.
equal    S-7, THE PROOF (spec/63 D-94): WITH AND WITHOUT A HOSTS FILE, EQUAL
         BOOKS. The whole project -- nine cases that are ok, one that is
         red, one whose tool nobody has -- is run twice: by this host
         alone, which has every tool; and over the hosts file, where r1 and
         r2 provide 'lab', r3 'rig' and this host the tool
         'lost'. Shown: each run's
         exit, what it says of the tool that is not to be had, its book.
         Then the two books: the same cases, for each the same verdict,
         the same report, the same toolbox; WHAT DIFFERS IS THE HOST, and
         nothing else.
______________________________________________________________________________
"""
import csv
import dataclasses
import json
import os
import sys
import tempfile

import config
import spread

from hwut.auxiliary.remove_tree               import remove_tree
from hwut.engine.orchestrator.plan.wish       import parse_wish
from hwut.engine.orchestrator.run.orchestrate import orchestrate, plan_made_of
from hwut.engine.orchestrator.run.strategy    import E_RunStrategy
from hwut.services                            import run as run_face
from hwut.services.lib                        import hosts_word
from hwut.services.plan                       import main as plan_main
from hwut.services.lib.face                   import FaceError
from hwut.services.lib.report.list            import main as list_main

#  'r3' provides 'rig'; who provides 'lab', each scene says.
HOST  = '    %s { kind: "loop", jobs: 1, root: "%s/%s"%s }\n'
LOCAL = '    local { provides: [ %s ] }\n'


def hosts_text(far, lab, own=()):
    """RETURN: str, the hosts file of this page: r1, r2, r3 below 'far', then
    this host; 'lab' is of the names of those that provide the toolbox
    'lab', in the order of the file; 'own' the tools that this host
    provides beside."""
    provided_db = {name: ["lab"] for name in lab}
    provided_db.setdefault("r3", []).append("rig")
    if own: provided_db.setdefault("local", []).extend(own)
    return "hosts {\n%s%s}\n" % (
        #  THE DIRECTORY WITH '/': in a text of HWUCON a backslash begins an
        #  escape (MEASURED on Windows: "'\\s' is no escape", seven cases).
        "".join(HOST % (name, far.replace("\\", "/"), name,
                        ', provides: [ %s ]'
                        % ", ".join('"%s"' % box for box in provided_db[name])
                        if name in provided_db else "")
                for name in ("r1", "r2", "r3")),
        LOCAL % ", ".join('"%s"' % box for box in provided_db["local"])
        if "local" in provided_db else "")


#  WHAT THE PAGE LEAVES BEHIND, to be removed at its end.
LEFT_LIST = []

spread.loop_kind_stood()
os.environ["PYTHONPATH"] = os.path.dirname(config.HWUT_DIRECTORY)


def world(lab, broken=(), toolless=(), whole_f=False, single_f=False,
          caps_f=False):
    """RETURN: (Wish, CTreePlan), the project of this page, entered,
    the toolbox 'lab' provided by the hosts 'lab': the wish of a run over its hosts
    file, and what that run determines. 'whole_f': THE WHOLE PROJECT -- the
    case of the tool 'lost' too, which this host provides and lacks,
    and one case that is red ('one/TEST test-b.sh')."""
    tests = tuple(test for test in spread.TEST_TUPLE
                  if whole_f or test[3] != "lost")
    far   = tempfile.mkdtemp(prefix="hwut_loop_")
    LEFT_LIST.append(far)
    hosts = hosts_text(far, lab, ("lost",) if whole_f else ())
    #  A HOST OF 'broken' FAILS AT ITS BRING-UP: its 'setup' ends 1.
    for name in broken:
        hosts = hosts.replace('    %s { kind: "loop", ' % name,
                              '    %s { setup: "$( false )", kind: "loop", '
                              % name)
    #  'single_f': r2 provides the tools of 'lab' one by one, and a handler
    #  of 'four/TEST' takes one of 'rig'.
    if single_f:
        head, line, rest = hosts.partition("    r2 ")
        hosts = head + line + rest.replace('"lab"',
                                           '"lab.far", "lab.execute"', 1)
    if caps_f:
        hosts = hosts.replace("    r1 { ", "    r1 { caps { timeout_sec: 10 }, ")
    root  = spread.framed_project(hosts, tests)
    if caps_f:
        for name in ("one/TEST/test-b.sh", "two/TEST/test-d.sh"):
            spread.slowed(root, name)
    if single_f:
        with open(os.path.join(root, "four", "TEST", "hwut.conf"),
                  "w") as handle:
            handle.write('hwut {\n    on_before_test: '
                         '"%( rig.execute true )"\n}\n')
    if whole_f:
        with open(os.path.join(root, "one", "TEST", "GOOD",
                               "test-b.sh.txt"), "w") as handle:
            handle.write("another line\n<hwut-end>\n")
    spread.loop_trees_stood(root, far, ("r1", "r2", "r3"))
    #  A HOST OF 'toolless' LACKS THE TOOL 'far' THAT ITS TOOLBOX PROMISES:
    #  in its own tree the probe names a program that is nowhere.
    for name in toolless:
        path = os.path.join(far, name, "HWUT_ROOT", "toolbox.conf")
        with open(path) as handle: text = handle.read()
        with open(path, "w") as handle:
            handle.write(text.replace("hwut-far", "hwut-no-such-far"))
    wish, _rest = parse_wish([])
    near = dataclasses.replace(wish, hosts=hosts_word.read("ci.conf", "."))
    return near, orchestrate(".", near)


def parts_shown(tree_plan):
    """RETURN: None. The part of every host of 'tree_plan': its cases, the
    nodes of its plan; and the NOTEs of the determination."""
    for line in tree_plan.warning_tuple: print("    %s" % line)
    for name, _host, case_tuple, order in tree_plan.host_part_tuple:
        plan = plan_made_of(tree_plan.host_plan_of(name),
                            E_RunStrategy.LINEAR)
        print("--- the part of %s: %i case(s), a plan of %i node(s); it is "
              "told that it provides: %s"
              % (name, len(case_tuple), len(plan),
                 ", ".join(order["provides"])))
        for test, choice in case_tuple:
            print("        %s%s" % (test, " %s" % choice if choice else ""))


def ran(near):
    """RETURN: None. 'hwut.run ci.conf' of the wish 'near': its exit, and
    every verdict line of the tree."""
    event_list = []
    tally = run_face.do(
        run_face.Request(wish=near, execution=run_face.Execution(
                             worker_max_n=1, strategy=E_RunStrategy.LINEAR)),
        sink=event_list.append)
    note_list = sorted(event["text"] for event in event_list
                       if event.get("kind") in ("fault", "platform-failed")
                       or str(event.get("text", "")).startswith(
                              "NOTE: FALLBACK"))
    print("--- 'hwut.run ci.conf': exit %i; faults and NOTEs of hosts: %s"
          % (run_face.exit_code_of(tally), note_list or "none"))
    spread.book_shown(".")


def test_cut():
    near, tree_plan = world(("r1", "r2"))
    parts_shown(tree_plan)
    ran(near)


def test_tools():
    near, tree_plan = world(("r1", "r2"), single_f=True)
    parts_shown(tree_plan)
    ran(near)


def test_caps():
    near, _tree_plan = world(("r1", "r2"), caps_f=True)
    ran(near)


def test_local():
    near, tree_plan = world(("r1", "local"))
    parts_shown(tree_plan)
    ran(near)
    print("--- 'hwut.plan ci.conf --json=plan.json'")
    plan_main(["ci.conf", "--json=plan.json"],
              write=lambda line: print("    %s" % line))
    with open("plan.json") as handle: document = json.load(handle)
    print("    'hosts': %s; 'here': %s"
          % (", ".join(document["hosts"]),
             "nothing" if document["here"] is None else "a share"))
    print("--- 'hwut.run ci.conf --plan=plan.json': the cut is read")
    ran(dataclasses.replace(near, hosts=hosts_word.with_plan(
                                      near.hosts, "plan.json")))


def test_fallback():
    for title, lab, broken, word_tuple in (
            ("r1 fails at its bring-up; r2 provides 'lab' too",
             ("r1", "r2"), ("r1",), ()),
            ("r1 lacks the tool of its toolbox; r2 has it",
             ("r1", "r2"), "TOOL", ()),
            ("r2 of r1, r2, r3 fails: r3 is the next in the file",
             ("r1", "r2", "r3"), ("r2",), ()),
            ("r1 and r2 fail: nobody is left",
             ("r1", "r2"), ("r1", "r2"), ()),
            ("r1 fails and provides 'lab' alone",
             ("r1",), ("r1",), ()),
            ("r1 is taken out by '--exclude-host r1': the cut is made "
             "without it", ("r1", "r2"), (), ("--exclude-host", "r1"))):
        print("=== %s" % title)
        near, _plan = world(lab, toolless=("r1",)) if broken == "TOOL" \
                      else world(lab, broken)
        if word_tuple:
            near = dataclasses.replace(near,
                                       excluded_host_tuple=word_tuple[1:])
        ran(near)
        os.chdir(HERE)


def test_directories():
    for title, lab, broken, toolless in (
            ("r1 fails at its bring-up and provides 'lab' alone",
             ("r1",), ("r1",), ()),
            ("r1 lacks the tool of its toolbox and provides it alone",
             ("r1",), (), ("r1",)),
            ("r1 and r2 fail: nobody is left",
             ("r1", "r2"), ("r1", "r2"), ()),
            ("r1 fails; r2 takes its cases over",
             ("r1", "r2"), ("r1",), ())):
        world(lab, broken, toolless)
        line_list = []
        code = run_face.main(["ci.conf", "--plain", "--jobs=1",
                              "--strategy=linear"], write=line_list.append)
        print("--- %s   [exit %i]" % (title, code))
        for line in spread.directories_of(
                        each for text in line_list
                        for each in str(text).splitlines()):
            print("    %s" % line)
        os.chdir(HERE)


def test_host():
    for title, broken, word_tuple in (
            ("r1", (), ("--host=r1",)),
            ("this host", (), ("--host=local",)),
            ("two of them", (), ("--host=r1", "--host=r3")),
            ("r1 fails; r2 provides 'lab' too", ("r1",), ("--host=r1",)),
            ("r2, and what requires 'rig'", (),
             ("--host=r2", "--toolbox=rig")),
            ("a host that the file has not", (), ("--host=r9",))):
        print("=== %s: %s" % (title, " ".join(word_tuple)))
        near, _plan = world(("r1", "r2"), broken)
        asked = dataclasses.replace(parse_wish(word_tuple, cut_f=True)[0],
                                    hosts=near.hosts)
        try:
            ran(asked)
        except FaceError as error:
            print("    %s" % error)
        os.chdir(HERE)
    print("=== the cut is read: --host=r2")
    near, _plan = world(("r1", "local", "r2"))
    plan_main(["ci.conf", "--json=plan.json"], write=lambda line: None)
    asked = dataclasses.replace(
        parse_wish(["--host=r2"], cut_f=True)[0],
        hosts=hosts_word.with_plan(near.hosts, "plan.json"))
    ran(asked)
    print("=== the whole, and then 'hwut.report.list'")
    ran(near)
    for word_list in (["--host=r1"], ["--host=local"], ["--exclude-host=r1"],
                      ["--host=r2", "--toolbox=lab.far"], ["--host=r9"]):
        print("$ hwut.report.list %s" % " ".join(word_list))
        code = list_main(word_list, write=lambda line: print("    %s" % line))
        print("    [exit %i]" % code)


def book_of(root):
    """RETURN: dict, the book of the tree at 'root': (directory, test,
    choice) -> (verdict, report, toolbox, host)."""
    book_db = {}
    for directory, _, name_list in sorted(os.walk(root)):
        if "hwut-verdicts.csv" not in name_list \
           or os.path.basename(directory) != "BOOK": continue
        with open(os.path.join(directory, "hwut-verdicts.csv")) as handle:
            for row in csv.DictReader(handle, delimiter=";"):
                toolbox, _, host = row["env"].partition(",")
                book_db[(os.path.relpath(os.path.dirname(directory), root).replace(os.sep, "/"),
                         row["test"], row["choice"])] \
                    = (row["verdict"], row["report"], toolbox, host)
    return book_db


def test_equal():
    book_list = []
    for title, hosts_f in (("without a hosts file: this host has every tool",
                            False),
                           ("with the hosts file: r1, r2 provide 'lab', r3 "
                            "'rig', this host 'lost'", True)):
        print("=== %s" % title)
        near, _plan = world(("r1", "r2"), whole_f=True)
        if not hosts_f: near = dataclasses.replace(near, hosts=None)
        ran(near)
        book_list.append(book_of("."))
        os.chdir(HERE)
    without, with_ = book_list
    print("=== the two books")
    print("    cases: %i and %i; the same cases: %s"
          % (len(without), len(with_), sorted(without) == sorted(with_)))
    same = sorted(set(without) & set(with_))
    print("    the same verdict, report and toolbox for each: %s"
          % all(without[case][:3] == with_[case][:3] for case in same))
    moved_db = {}
    for case in same:
        pair = (without[case][3], with_[case][3])
        moved_db[pair] = moved_db.get(pair, 0) + 1
    print("    what differs is the host: %s"
          % ", ".join("%i case(s) %s -> %s" % (n, a, b)
                      for (a, b), n in sorted(moved_db.items()) if a != b))


HERE = os.getcwd()
if __name__ == "__main__":
    before = os.getcwd()
    try:
        {"cut": test_cut, "tools": test_tools, "caps": test_caps,
         "local": test_local, "fallback": test_fallback,
         "host": test_host, "directories": test_directories,
         "equal": test_equal}[sys.argv[1]]()
    finally:
        root = os.getcwd()
        os.chdir(before)
        if root != before: LEFT_LIST.append(root)
        for path in LEFT_LIST: remove_tree(path, ignore_errors=True)
    print("<hwut-end>")
