"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE PROJECT OF THE PAGES ON A RUN THAT IS SPREAD OVER HOSTS
         ('test-shares.py', 'test-reports.py'; spec/63 section 15), and how
         they call the faces in it.

    toolboxes   lab (tool 'far') on r1, r2; rig (tool 'deep') on r3, r4;
                local (tool 'lost'), this host
    one/TEST    test-a.sh x, y, z; test-b.sh after it ('dependency')   far
    two/TEST    test-c.sh p, q; test-d.sh                              far
    three/TEST  test-e.sh  far;   test-f.sh  deep
    four/TEST   test-g.sh  no tool: this host's;   test-h.sh  'lost', a tool
                that this host promises and lacks: a case without a place.
                (Until intend/80 F-3 no toolbox promised 'lost'; that is a
                fault of the configuration now, and refuses the tree.)

    project(hosts, test_tuple)   the root of a new one
    said(root, face, *words)     a face called in it, what it wrote printed
    agent(root, *words)          'hwut.run.remote_agent' in it, as a process
    report_shown(root, path)     a report, as far as a GOOD may hold it
    shown(root, directory)       the files of a directory
______________________________________________________________________________
"""
import json
import os
import subprocess
import sys
import tempfile

import config

from hwut.engine.orchestrator.run     import host_record
from hwut.support.test_writing.python import fixture_root

SETUP = 'hwut {\n    toolboxes { lab: [ "far" ], rig: [ "deep" ], ' \
        'local: [ "lost" ] }\n}\n'
TOOLS = '''far  { doc: "Stands on the hosts of 'lab'.", probe: "hwut-far" }
deep { doc: "Stands on the hosts of 'rig'.", probe: "hwut-deep" }
lost { doc: "This host promises it and lacks it.", probe: "hwut-lost" }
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


def project(hosts=None, test_tuple=None):
    """RETURN: str, the root of a new project as the head of this file
    describes it, with its hosts file 'ci.conf' -- 'hosts' its text and
    'test_tuple' its tests, where they are not those above."""
    hosts      = HOSTS if hosts is None else hosts
    test_tuple = TEST_TUPLE if test_tuple is None else test_tuple
    root = tempfile.mkdtemp(prefix="hwut_shares_")
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    fixture_root.write(os.path.join(root, "HWUT_ROOT", "setup.conf"), SETUP)
    for name, text in (("HWUT_ROOT/tools.conf", TOOLS), ("ci.conf", hosts)):
        with open(os.path.join(root, name), "w") as handle:
            handle.write(text)
    for directory, test, choice_tuple, tool in test_tuple:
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


def agent(root, *word_tuple, tool_tuple=("far",)):
    """RETURN: int, the exit status of 'hwut.run.remote_agent' with
    'word_tuple' in 'root', the tools 'tool_tuple' on its PATH; what it wrote
    is printed."""
    tool_dir = os.path.join(root, "host-tools-" + "-".join(tool_tuple))
    if not os.path.isdir(tool_dir):
        os.makedirs(tool_dir)
        for tool in tool_tuple:
            with open(os.path.join(tool_dir, "hwut-" + tool), "w") as handle:
                handle.write("#! /bin/sh\necho %s\n" % tool)
            os.chmod(os.path.join(tool_dir, "hwut-" + tool), 0o755)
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
