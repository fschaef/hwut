#! /usr/bin/env python3
#
# @hwut {
#     title:      "A run cut over the hosts of a hosts file: the shares, and the report of a host"
#     choices {
#         cut           { requirements: ["services.plan.shares_written", "engine.orchestrator.plan.share_cut"] }
#         alike         { requirements: ["engine.orchestrator.plan.share_cut"] }
#         wish          { requirements: ["services.plan.shares_written"] }
#         refused       { requirements: ["services.plan.shares_written"] }
#         report        { requirements: ["services.run.remote_agent_reports"] }
#         absent        { requirements: ["services.run.remote_agent_reports"] }
#         agent-refused { requirements: ["services.run.remote_agent_refused"] }
#         not-its-own   { requirements: ["services.run.remote_agent_refused", "services.run.remote_agent_reports"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwut.plan <hosts file> --shares=<directory>' (spec/63 section 15,
         D-42, D-43): the cases that other hosts run, cut among ALL the hosts
         of their toolboxes, written per host as a wishlist. Nothing starts.

THE PROJECT   the toolbox 'lab' serves the tool 'far', 'rig' the tool 'deep';
              the hosts file puts 'lab' on r1 and r2, 'rig' on r3 and r4.

    one/TEST     test-a.sh x y z   far     } 'dependency' ties b to a:
                 test-b.sh         far     } ONE UNIT of four cases
    two/TEST     test-c.sh p q     far
                 test-d.sh         far
    three/TEST   test-e.sh         far
                 test-f.sh         deep
    four/TEST    test-g.sh         --      needs no tool: this host
                 test-h.sh         lost    a tool that no toolbox holds

         'hwut.run.remote_agent <host> <toolboxes> --wishlist <share>
         --reports=<directory>' (D-44, R-2): the host runs its share and
         REPORTS; it writes no verdict.

CHOICES: cut, alike, wish, refused, report, absent, agent-refused,
         not-its-own;

cut       what the face says, and every file it writes. The unit of four
          goes first, to r1; the next largest to the host with the fewest;
          'test-f.sh' to the first host of 'rig', r4 gets none and no file;
          the case without a place in 'none.txt' under its reason, exit 4.
alike     cut twice: the same files, byte for byte -- the run that collects
          what the hosts report cuts again. And A SHARE IS A WISHLIST: the
          cut of 'hwut.plan --wishlist <share>' holds its cases, no other.
wish      the wish narrows the cut: 'test-c*' alone; a wish that leaves no
          case to another host: exit 3.
refused   '--shares' without a hosts file; into a directory that holds
          something; two hosts files. Each before anything is read.
report    r1 runs its share -- 'test-b.sh' is made red on purpose --: what
          the face says, exit 0 WITH THE RED CASE IN IT; its report, line by
          line: the head, the events by kind, every record, 'plan.done' last;
          every record is one that the run that books can read; and NO
          'BOOK/' stands in the tree afterwards.
absent    r3 runs its share and lacks the tool: exit 4, the report whole,
          no record in it.
agent-refused
          no words; no wishlist; a toolbox that the project does not define;
          a wishlist that cannot be read, that is empty, that names no case
          of this tree (no report is left); a report that stands already.
not-its-own
          r1 is handed the share of r3: no case of it is r1's -- refused, no
          report is left. Its own share and r3's in one list: it runs its
          own, and NAMES the case it did not run.
______________________________________________________________________________
"""
import json
import os
import subprocess
import sys
import tempfile

import config                                                # noqa: F401

from hwut.auxiliary.remove_tree                  import remove_tree
from hwut.engine.orchestrator.run                import host_record
from hwut.services.plan                          import main as plan_main
from hwut.support.test_writing.python            import fixture_root

SETUP = 'hwut {\n    toolboxes { lab: [ "far" ], rig: [ "deep" ] }\n}\n'
TOOLS = '''far  { doc: "Stands on the hosts of 'lab'.", probe: "hwut-far" }
deep { doc: "Stands on the hosts of 'rig'.", probe: "hwut-deep" }
lost { doc: "No toolbox holds it.", probe: "hwut-lost" }
'''
HOSTS = '''hosts {
    r1 { }
    r2 { }
    r3 { }
    r4 { }
}
toolboxes { lab: [ "r1", "r2" ], rig: [ "r3", "r4" ] }
'''
#  (directory, test, choices, tool)
TEST_TUPLE = (("one",   "test-a.sh", ("x", "y", "z"), "far"),
              ("one",   "test-b.sh", (),              "far"),
              ("two",   "test-c.sh", ("p", "q"),      "far"),
              ("two",   "test-d.sh", (),              "far"),
              ("three", "test-e.sh", (),              "far"),
              ("three", "test-f.sh", (),              "deep"),
              ("four",  "test-g.sh", (),              None),
              ("four",  "test-h.sh", (),              "lost"))


def project():
    """RETURN: str, the root of a new project as the head of this file
    describes it, with its hosts file 'ci.conf'."""
    root = tempfile.mkdtemp(prefix="hwut_shares_")
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    fixture_root.write(os.path.join(root, "HWUT_ROOT", "setup.conf"), SETUP)
    for name, text in (("HWUT_ROOT/tools.conf", TOOLS), ("ci.conf", HOSTS)):
        with open(os.path.join(root, name), "w") as handle:
            handle.write(text)
    for directory, test, choice_tuple, tool in TEST_TUPLE:
        place = os.path.join(root, directory, "TEST")
        os.makedirs(place, exist_ok=True)
        head = 'title: "%s"' % test
        if tool:         head += ', tools: ["%s"]' % tool
        if choice_tuple: head += ", choices: [%s]" % ", ".join(
                                     '"%s"' % c for c in choice_tuple)
        with open(os.path.join(place, test), "w") as handle:
            handle.write('#! /bin/sh\n# @hwut { %s }\necho "<hwut-end>"\n'
                         % head)
        os.chmod(os.path.join(place, test), 0o755)
        os.makedirs(os.path.join(place, "GOOD"), exist_ok=True)
        for choice in choice_tuple or (None,):
            name = test if choice is None else "%s--%s" % (test, choice)
            with open(os.path.join(place, "GOOD", name + ".txt"),
                      "w") as handle:
                handle.write("<hwut-end>\n")
    with open(os.path.join(root, "one", "TEST", "hwut.conf"), "w") as handle:
        handle.write('hwut {\n    dependency { "test-b.sh": [ "test-a.sh" ] }'
                     '\n}\n')
    return root


def said(root, face, *word_tuple):
    """RETURN: int, the exit status of 'face' with 'word_tuple' in 'root';
    every line it wrote is printed, the root's own path cut."""
    before, line_list = os.getcwd(), []
    os.chdir(root)
    try:
        code = int(face(list(word_tuple), write=line_list.append))
    finally:
        os.chdir(before)
    print("$ %s   [exit %i]" % (" ".join(word_tuple), code))
    for line in line_list:
        for text in str(line).splitlines():
            print("    %s" % text.replace(root, "<root>").rstrip())
    return code


def agent(root, *word_tuple):
    """RETURN: int, the exit status of 'hwut.run.remote_agent' with
    'word_tuple' in 'root', the tool 'far' on its PATH; what it wrote is
    printed."""
    tool_dir = os.path.join(root, "host-tools")
    if not os.path.isdir(tool_dir):
        os.makedirs(tool_dir)
        with open(os.path.join(tool_dir, "hwut-far"), "w") as handle:
            handle.write("#! /bin/sh\necho far\n")
        os.chmod(os.path.join(tool_dir, "hwut-far"), 0o755)
    done = subprocess.run(
        [sys.executable, "-m", "hwut.services.lib.run.remote_agent",
         *word_tuple], cwd=root, capture_output=True, text=True, timeout=600,
        env=dict(os.environ,
                 PATH=tool_dir + os.pathsep + os.environ["PATH"],
                 PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY)))
    print("$ hwut.run.remote_agent %s   [exit %i]"
          % (" ".join(word_tuple), done.returncode))
    for line in (done.stdout + done.stderr).splitlines():
        print("    %s" % line.replace(root, "<root>").rstrip())
    return done.returncode


def report_shown(root, path):
    """RETURN: None. The report at 'path' of 'root': its head, its events
    counted by kind, each record, its last line; and whether the run that
    books can read every record."""
    if not os.path.exists(os.path.join(root, path)):
        print("--- %s: does not stand" % path)
        return
    with open(os.path.join(root, path)) as handle:
        message_list = [json.loads(line) for line in handle]
    print("--- %s: %i line(s)" % (path, len(message_list)))
    head = dict(message_list[0])
    for key in ("version", "compare"):
        head[key] = "<%s>" % key if head.get(key) else None
    print("    first: %s" % json.dumps(head, sort_keys=True))
    event_db, record_list = {}, []
    for message in message_list[1:-1]:
        if message["kind"] == "run.event":
            kind = message["event"].get("kind")
            event_db[kind] = event_db.get(kind, 0) + 1
        else:
            record_list.append(message)
    print("    run.event: %s" % ", ".join("%s x%i" % item
                                          for item in sorted(event_db.items())))
    for record in record_list:
        print("    %s: %s %s -- provision %s, comparison %s, subjects %s, "
              "env %s"
              % (record["kind"], record.get("test"), record.get("choice"),
                 record.get("provision"), record.get("comparison"),
                 json.dumps(record.get("subjects"), sort_keys=True),
                 record.get("env")))
    print("    last:  %s" % json.dumps(message_list[-1], sort_keys=True))
    print("    records that the run that books can read: %i of %i"
          % (sum(host_record.fault_of(record) is None
                 for record in record_list), len(record_list)))


def shown(root, directory):
    """RETURN: None. Every file of 'directory' in 'root', by name."""
    if not os.path.isdir(os.path.join(root, directory)):
        print("--- %s: not made" % directory)
        return
    for name in sorted(os.listdir(os.path.join(root, directory))):
        print("--- %s/%s" % (directory, name))
        with open(os.path.join(root, directory, name)) as handle:
            for line in handle.read().splitlines(): print("    %s" % line)


def test_cut():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "ci.conf", "--shares=shares")
    shown(root, "shares")
    remove_tree(root)


def test_alike():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "ci.conf", "--shares=first")
    said(root, plan_main, "ci.conf", "--shares=second")
    text_db = {directory: {name: open(os.path.join(root, directory,
                                                   name)).read()
                           for name in sorted(os.listdir(
                               os.path.join(root, directory)))}
               for directory in ("first", "second")}
    print("cut twice, the same files with the same bytes: %s"
          % (text_db["first"] == text_db["second"]))
    for host in ("r1", "r2"):
        again = "again-%s" % host
        said(root, plan_main, "ci.conf", "--wishlist", "first/%s.txt" % host,
             "--shares=%s" % again)
        cut_list = sorted(
            line for name in os.listdir(os.path.join(root, again))
            if name.endswith(".txt")
            for line in open(os.path.join(root, again,
                                          name)).read().splitlines())
        print("the share of %s, read as a wishlist and cut again: its cases, "
              "and no other: %s"
              % (host, cut_list == sorted(
                     text_db["first"]["%s.txt" % host].splitlines())))
    remove_tree(root)


def test_wish():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "ci.conf", "--shares=shares", "--glob", "test-c*")
    shown(root, "shares")
    said(root, plan_main, "ci.conf", "--shares=none-of-it", "--glob",
         "test-g*")
    remove_tree(root)


def test_refused():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "--shares=shares")
    os.makedirs(os.path.join(root, "full"))
    open(os.path.join(root, "full", "r1.txt"), "w").close()
    said(root, plan_main, "ci.conf", "--shares=full")
    with open(os.path.join(root, "ci-2.conf"), "w") as handle:
        handle.write(HOSTS)
    said(root, plan_main, "ci.conf", "ci-2.conf", "--shares=shares")
    print("written by a refused call: %s"
          % os.path.exists(os.path.join(root, "shares")))
    remove_tree(root)


def book_n(root):
    """RETURN: int, how many directories 'BOOK' stand below 'root'."""
    return sum("BOOK" in name_list for _, name_list, _ in os.walk(root))


def test_report():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "ci.conf", "--shares=shares")
    with open(os.path.join(root, "one", "TEST", "GOOD", "test-b.sh.txt"),
              "w") as handle:
        handle.write("another line\n<hwut-end>\n")
    agent(root, "r1", "lab", "--wishlist", "shares/r1.txt",
          "--reports=reports", "--jobs=1")
    report_shown(root, "reports/r1.report")
    print("directories 'BOOK' in the tree afterwards: %i" % book_n(root))
    remove_tree(root)


def test_absent():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "ci.conf", "--shares=shares")
    agent(root, "r3", "rig", "--wishlist", "shares/r3.txt",
          "--reports=reports", "--jobs=1")
    report_shown(root, "reports/r3.report")
    remove_tree(root)


def test_agent_refused():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "ci.conf", "--shares=shares")
    for name, text in (("empty.txt", "# nothing\n"),
                       ("foreign.txt", "nine/TEST/test-z.sh\n")):
        with open(os.path.join(root, name), "w") as handle:
            handle.write(text)
    share = ("--wishlist", "shares/r1.txt", "--reports=reports")
    agent(root)
    agent(root, "r1", "lab", "--reports=reports")
    agent(root, "r1", "labb", *share)
    agent(root, "r1", "lab", "--wishlist", "none.txt", "--reports=reports")
    agent(root, "r1", "lab", "--wishlist", "empty.txt", "--reports=reports")
    agent(root, "r1", "lab", "--wishlist", "foreign.txt", "--reports=reports")
    report_shown(root, "reports/r1.report")
    agent(root, "r1", "lab", *share, "--jobs=1")
    agent(root, "r1", "lab", *share, "--jobs=1")
    remove_tree(root)


def test_not_its_own():
    """RETURN: None. See the head of this file."""
    root = project()
    said(root, plan_main, "ci.conf", "--shares=shares")
    agent(root, "r1", "lab", "--wishlist", "shares/r3.txt",
          "--reports=reports", "--jobs=1")
    report_shown(root, "reports/r1.report")
    with open(os.path.join(root, "both.txt"), "w") as handle:
        for name in ("r1", "r3"):
            with open(os.path.join(root, "shares", name + ".txt")) as share:
                handle.write(share.read())
    agent(root, "r1", "lab", "--wishlist", "both.txt", "--reports=reports",
          "--jobs=1")
    report_shown(root, "reports/r1.report")
    remove_tree(root)


{"cut": test_cut, "alike": test_alike, "wish": test_wish,
 "refused": test_refused, "report": test_report, "absent": test_absent,
 "agent-refused": test_agent_refused,
 "not-its-own": test_not_its_own}[sys.argv[1]]()
print("<hwut-end>")
