"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE PROJECT OF THE PAGES ON A RUN THAT IS SPREAD OVER HOSTS
         ('test-shares.py', 'test-reports.py'; spec/63 section 15), and how
         they call the faces in it.

    toolbox     'lab' (tool 'lab.far') on r1, r2; 'rig' (tool 'rig.deep') on r3,
                r4; the tool 'lost' of this machine
    one/TEST    test-a.sh x, y, z; test-b.sh after it ('dependency')   far
    two/TEST    test-c.sh p, q; test-d.sh                              far
    three/TEST  test-e.sh  far;   test-f.sh  deep
    four/TEST   test-g.sh  no tool: this host's;   test-h.sh  'lost', a tool
                that this host promises and lacks: a case without a place.
                (Until intend/80 F-3 no toolbox promised 'lost'; that is a
                fault of the configuration now, and refuses the tree.)

    project(hosts, test_tuple)   the root of a new one
                                 (its cut stands in 'plan.json')
    framed_project(hosts, tests) the same, entered, with a launched tool,
                                 frames, and the hosts' tools on the PATH
    tool_directory(root, tools)  the tools of a host, for a PATH
    said(root, face, *words)     a face called in it, what it wrote printed
    agent(root, *words)          'hwut.run.remote_agent' in it, as a process
    crafted_plan(root, host, toolboxes, names)
                                 a plan file that the cut would not write
    plan_shown(root, path)       a plan file, as far as a GOOD may hold it
    book_shown(root)             every verdict line of the tree
    red_project()                'one' and 'two' without a hosts file, two of
                                 their cases red
    run(root, *words)            'hwut.run' in it, as a process
    books_of(root)               the verdict lines of it, as tuples
    written(root, name, text)    a file of it
    Loop, loop_kind_stood()      hosts of the kind 'loop': a daemon on this
                                 machine, no ssh
    report_shown(root, path)     a report, as far as a GOOD may hold it
    told(root, ...)              'hwut.run' in this process: what it writes
    directories_of(lines)        its final tree: directory, badge, count
    timeless(text)               a line of it, without times
    book_of(root), out_shown(root)   the books in full; what stands in 'OUT/'
______________________________________________________________________________
"""
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

import config

from hwut.engine                      import platforms
from hwut.engine.bookkeeper           import revision_record
from hwut.engine.orchestrator.run     import host_record
from hwut.engine.platforms.link       import Link
from hwut.services._launch            import face_argv, face_env
from hwut.services.run                import main as run_main
from hwut.support.test_writing.python import stand_in
from hwut.auxiliary.shown_path         import root_masked
from hwut.support.test_writing.python import fixture_root

SETUP = 'hwut { }\n'
#  A PLACE WITHOUT A LIFE: it has the start word, and nothing is launched.
TOOLBOX = '''toolbox {
    lost { doc: "This host promises it and lacks it.", probe: "hwut-lost" }
    lab { doc: "The laboratory."
          toolbox { far     { probe: "$( hwut-far )", call: "hwut-far" }
                    execute { probe: "$( hwut-far )", call: "env" } } }
    own { doc: "This machine has it.", probe: "sh", call: "sh" }
    rig { doc: "The rig."
          toolbox { deep    { probe: "$( hwut-deep )", call: "hwut-deep" }
                    execute { probe: "$( hwut-deep )", call: "env" } } }
}
'''
HOSTS = '''hosts {
    r1 { provides: [ "lab" ] }
    r2 { provides: [ "lab" ] }
    r3 { provides: [ "rig" ] }
    r4 { provides: [ "rig" ] }
    local { provides: [ "lost" ] }
}
'''
#  (directory, test, choices, tool)
FRAME = 'hwut {\n    on_entry: "$( true )"\n    on_exit: "$( true )"\n}\n'
TEST_TUPLE = (("one",   "test-a.sh", ("x", "y", "z"), "lab.far"),
              ("one",   "test-b.sh", (),              "lab.far"),
              ("two",   "test-c.sh", ("p", "q"),      "lab.far"),
              ("two",   "test-d.sh", (),              "lab.far"),
              ("three", "test-e.sh", (),              "lab.far"),
              ("three", "test-f.sh", (),              "rig.deep"),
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
    for name, text in (("HWUT_ROOT/toolbox.conf", TOOLBOX), ("ci.conf", hosts)):
        with open(os.path.join(root, name), "w") as handle:
            handle.write(text)
    for directory, test, choice_tuple, tool in test_tuple:
        place = os.path.join(root, directory, "TEST")
        os.makedirs(place, exist_ok=True)
        head = 'title: "%s"' % test
        if tool == "lost": head += ', tools: ["lost"]'
        elif tool:         head += ', execute: "%%( %s ./%s%s )"' % (
                                   tool, test,
                                   " %{choice}" if choice_tuple else "")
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
            print("    %s" % root_masked(text, root, "<root>").rstrip())
    return code


def tool_directory(root, tool_tuple):
    """RETURN: str, a directory in 'root' that holds the tools 'tool_tuple'
    of a host as programs ('hwut-<tool>', which answer their probe, and start
    what follows them): on a PATH, that host has its tools."""
    tool_dir = os.path.join(root, "host-tools-" + "-".join(tool_tuple))
    if not os.path.isdir(tool_dir):
        os.makedirs(tool_dir)
        for tool in tool_tuple:
            if stand_in.WINDOWS_F:
                #  A PROGRAM THERE TOO: Windows starts no file by its first
                #  line (MEASURED 2027-01-01: "'hwut-deep' cannot be called
                #  here", "a tool did not answer"; 31 cases of six pages).
                #  WHAT IT IS HANDED IS A SCRIPT of these pages ('#! /bin/sh'):
                #  started by the program its first line names, as the
                #  'exec "$@"' of the other systems has the kernel do it
                #  (MEASURED the same day: 'subprocess' raised on the
                #  script itself; the cases ran red by that traceback).
                stand_in.python_program(tool_dir, "hwut-" + tool,
                    "import os, shutil, subprocess, sys\n"
                    "if len(sys.argv) == 1: print(%r); sys.exit(0)\n"
                    "argv = sys.argv[1:]\n"
                    "try:\n"
                    "    with open(argv[0], 'rb') as fh: first = fh.readline()\n"
                    "except OSError: first = b''\n"
                    "if first.startswith(b'#!'):\n"
                    "    word_list = first[2:].decode().split()\n"
                    "    if os.path.basename(word_list[0]) == 'env': del word_list[0]\n"
                    "    name = os.path.basename(word_list[0])\n"
                    "    argv = [shutil.which(name) or name] + word_list[1:] + argv\n"
                    "sys.exit(subprocess.call(argv))\n" % tool)
                continue
            with open(os.path.join(tool_dir, "hwut-" + tool), "w") as handle:
                handle.write("#! /bin/sh\n[ $# = 0 ] || exec \"$@\"\n"
                             "echo %s\n" % tool)
            os.chmod(os.path.join(tool_dir, "hwut-" + tool), 0o755)
    return tool_dir


def framed_project(hosts, test_tuple):
    """RETURN: str, the root of a project as 'project' makes it, ENTERED,
    and: the place 'lab' is LAUNCHED (it has a 'launch'), 'two/TEST' and
    'three/TEST' have a frame, and the tools 'far' and 'deep' stand on the
    PATH -- this machine is a host of 'lab' and of 'rig'."""
    global TOOLBOX
    before  = TOOLBOX
    TOOLBOX = before.replace(
        'doc: "The laboratory."',
        'doc: "The laboratory.", probe: "sh"\n'
        '          launch: "$( true )", alive: "$( true )"')
    assert TOOLBOX != before
    try:
        root = project(hosts, test_tuple)
    finally:
        TOOLBOX = before
    for directory in ("two", "three"):
        if not os.path.isdir(os.path.join(root, directory, "TEST")): continue
        with open(os.path.join(root, directory, "TEST", "hwut.conf"),
                  "w") as handle:
            handle.write(FRAME)
    os.environ["PATH"] = tool_directory(root, ("far", "deep")) + os.pathsep \
                         + os.environ["PATH"]
    os.chdir(root)
    return root


def slowed(root, name):
    """RETURN: None. The test 'name' of the project at 'root' sleeps 2 s and
    states a limit of 1 s in its header."""
    path = os.path.join(root, name)
    with open(path) as handle: text = handle.read()
    with open(path, "w") as handle:
        handle.write(text.replace("{ title:", "{ caps { timeout_sec: 1 }, title:")
                         .replace("\necho", "\nsleep 2\necho"))


def agent(root, *word_tuple, tool_tuple=("far",)):
    """RETURN: int, the exit status of 'hwut.run.remote_agent' with
    'word_tuple' in 'root', the tools 'tool_tuple' on its PATH; what it wrote
    is printed."""
    tool_dir = tool_directory(root, tool_tuple)
    done = subprocess.run(
        [sys.executable, "-m", "hwut.services.lib.run.remote_agent",
         *word_tuple], cwd=root, capture_output=True, text=True, timeout=600,
        env=dict(os.environ,
                 PATH=tool_dir + os.pathsep + os.environ["PATH"],
                 PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY)))
    print("$ hwut.run.remote_agent %s   [exit %i]"
          % (" ".join(word_tuple), done.returncode))
    for line in (done.stdout + done.stderr).splitlines():
        print("    %s" % root_masked(line, root, "<root>").rstrip())
    return done.returncode


def book_shown(root):
    """RETURN: None. Every verdict line of the tree at 'root'."""
    found_f = False
    for directory, _, name_list in sorted(os.walk(root)):
        if "hwut-verdicts.csv" not in name_list \
           or os.path.basename(directory) != "BOOK": continue
        with open(os.path.join(directory, "hwut-verdicts.csv")) as handle:
            for row in csv.DictReader(handle, delimiter=";"):
                found_f = True
                print("    booked  %-11s %-10s %-2s %-6s %-22s %s"
                      % (os.path.relpath(os.path.dirname(directory), root).replace(os.sep, "/"),
                         row["test"], row["choice"], row["verdict"],
                         row["env"], row["report"]))
    if not found_f: print("    booked  nothing")


class Loop(Link):
    """THE CONNECTION THAT IS A LOOP ON THIS MACHINE (intend/82 D-4): the
    host is this machine, its tree stands where its 'root' says, and the
    daemon there is hwut's daemon module, started here as a process -- its
    stdin and stdout are the wire. NO ssh. A kind of the pages, not of hwut:
    'loop_kind_stood' puts it among the kinds while a page runs."""
    KIND = "loop"

    def fault_of_reach(self): return None
    def fault_of_hwut(self):  return None

    def fault_of_root(self):
        """RETURN: None, where the tree of the host stands; str, else."""
        return None if os.path.isdir(self.root) \
               else "'root' %s does not stand" % self.root

    def sent(self, local, directory, target): return None
    def removed(self, directory):             return None

    def daemon_argv(self, *word_tuple):
        """RETURN: list of str, the call of hwut's daemon module on this
        machine with 'word_tuple'."""
        return [sys.executable, "-m", "hwut.services.lib.run.daemon",
                *word_tuple]


def loop_trees_stood(root, far, name_tuple):
    """RETURN: None. EACH HOST HAS ITS OWN TREE, as a host has: the project
    at 'root' as it stands now is copied to '<far>/<name>' for every host of
    'name_tuple' -- what its 'root' in the hosts file says."""
    for name in name_tuple:
        shutil.copytree(root, os.path.join(far, name), symlinks=True)


def loop_kind_stood():
    """RETURN: None. A hosts file may say 'kind: "loop"' in this process."""
    platforms.LINK_DB[Loop.KIND] = Loop


def report_shown(root, path):
    """RETURN: None. The report at 'path' of 'root': its head, its events
    counted by kind, each record, what a red case printed, its last line; and whether the run that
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
    event_db, record_list, output_list = {}, [], []
    for message in message_list[1:-1]:
        if message["kind"] == "run.event":
            kind = message["event"].get("kind")
            event_db[kind] = event_db.get(kind, 0) + 1
        elif message["kind"] == "case.output":
            output_list.append(message)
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
    for output in output_list:
        print("    %s: %s %s -- %s: %s"
              % (output["kind"], output["test"], output["choice"],
                 output["subject"], json.dumps(output["text"])))
    print("    last:  %s" % json.dumps(message_list[-1], sort_keys=True))
    print("    records that the run that books can read: %i of %i"
          % (sum(host_record.fault_of(record) is None
                 for record in record_list), len(record_list)))


def crafted_plan(root, host, toolboxes, name_list):
    """
    RETURN: str, the name of a plan file in 'root' that has for the host
            'host', providing 'toolboxes' ("lab,local"), a share that
            'hwut.plan --runners --json' would not write for it: the cases that
            'name_list' names, one after another -- the share of a host in
            'plan.json' ("share of r1"), or a case 'path/test [choice]'. Made
            as the host itself makes its entries of a handed plan
            ('orchestrate(.., here, case_set)').
    """
    from hwut.engine.orchestrator.exploration.hosts_conf import handed
    from hwut.engine.orchestrator.plan                   import plan_data
    from hwut.engine.orchestrator.exploration.tools_conf import tool_db_of
    from hwut.engine.orchestrator.plan.wish              import parse_wish
    from hwut.engine.orchestrator.run.orchestrate        import (orchestrate,
                                                                 plan_made_of)
    from hwut.engine.orchestrator.run.strategy           import E_RunStrategy
    from hwut.services.lib                               import plan_file
    import dataclasses
    case_list = []
    for name in name_list:
        if not name.startswith("share of "):
            test, _, choice = name.partition(" ")
            case_list.append((os.path.normpath(test), choice or None))
            continue
        document = plan_file.read(os.path.join(root, "plan.json"))
        case_list += plan_file.case_tuple_of(plan_file.share_of(
            document, name.removeprefix("share of "), "plan.json"))
    box_tuple = tuple(toolboxes.split(","))
    #  THE HOST HAS ITS TOOLS: they answer on the PATH while its plan is made.
    tool_dir = tool_directory(root, ("far", "deep"))
    before, path_before = os.getcwd(), os.environ["PATH"]
    os.environ["PATH"] = tool_dir + os.pathsep + path_before
    os.chdir(root)
    try:
        wish, _rest = parse_wish([])
        tree = tool_db_of(root)[0]
        provides  = [tool for box in box_tuple
                     for tool in (dict(tree.box_tuple())[box] if box == "local"
                                  else tree.below(box))]
        wish = dataclasses.replace(wish, hosts=handed(host, provides,
                                                       toolless_f=True))
        plan = plan_made_of(orchestrate(".", wish, here=host,
                                        case_set=frozenset(case_list)),
                            E_RunStrategy.LINEAR)
    finally:
        os.chdir(before)
        os.environ["PATH"] = path_before
    name = "crafted-%s.json" % host
    with open(os.path.join(root, name), "w") as handle:
        handle.write(plan_file.text_of([plan_file.CShareText(
            host, box_tuple, len(case_list),
            json.dumps(plan_data.data_of(plan)),
            {"provides": provides, "caps": {}, "toolless": True})]))
    return name


def plan_shown(root, path):
    """RETURN: None. The plan file 'path' of 'root' by what it says: per host
    what its share needs and the nodes of its plan in their order; the share
    of the host that cut the run; the cases that no host has."""
    if not os.path.exists(os.path.join(root, path)):
        print("--- %s: not made" % path)
        return
    with open(os.path.join(root, path)) as handle: document = json.load(handle)
    print("--- %s: kind %s; hosts: %s"
          % (path, document["kind"], ", ".join(document["hosts"]) or "none"))
    for host, share in [*document["hosts"].items(),
                        ("here", document["here"])]:
        if share is None:
            print("    %s: nothing" % host)
            continue
        plan = share["plan"]
        print("    %s: toolboxes %s; toolless %s; its plan: %i node(s), "
              "%i link(s), %i exclusion set(s)"
              % (host, ",".join(share["toolboxes"]) or "none",
                 share["toolless"], len(plan["nodes"]), len(plan["links"]),
                 len(plan["exclusions"])))
        for node in plan["nodes"]:
            print("        %3i %-5s %s"
                  % (node["rank"], node["kind"],
                     " ".join(str(word) for word in (
                         node["directory"], node["file"] or node["role"]
                         or node["action"] or node["platform"],
                         node["choice"]) if word is not None)))
    for key in ("no_place", "refused"):
        for (test, choice), reason in document[key]:
            print("    %s: %s%s -- %s"
                  % (key, test, "" if choice is None else " " + choice,
                     reason))


GOOD_B = "one/TEST/GOOD/test-b.sh.txt"


def red_project():
    """RETURN: str, the root of a project with 'one' and 'two' and without a
    hosts file. Two cases are red: 'one/TEST/test-b.sh' prints other than its
    GOOD file says; 'two/TEST/test-e.sh' speaks on stderr and breaks
    down."""
    root = project("hosts { }\n", tuple(test for test in TEST_TUPLE
                                        if test[0] in ("one", "two")))
    os.remove(os.path.join(root, "ci.conf"))
    written(root, GOOD_B, "another\n<hwut-end>\n")
    path = "two/TEST/test-e.sh"
    written(root, path, '#! /bin/sh\n# @hwut { title: "breaks down", execute: '
                        '"%( lab.far ./test-e.sh )" }\n'
                        'echo "no such device" >&2\nexit 3\n')
    os.chmod(os.path.join(root, path), 0o755)
    written(root, "two/TEST/GOOD/test-e.sh.txt", "<hwut-end>\n")
    return root


def written(root, name, text):
    """RETURN: None. The file 'name' of 'root' holds 'text'."""
    with open(os.path.join(root, name), "w") as handle: handle.write(text)


def run(root, *word_tuple):
    """RETURN: None. 'hwut.run' with 'word_tuple' in 'root', the tools of the
    project on its PATH; its exit and what it refused or noted is printed."""
    env = dict(face_env())
    env["PATH"] = tool_directory(root, ("far", "deep")) + os.pathsep \
                  + env.get("PATH", os.environ["PATH"])
    done = subprocess.run(
        face_argv("hwut.run") + [*word_tuple, "--plain", "--jobs=1",
                                 "--strategy=linear"],
        cwd=root, capture_output=True, text=True,
        timeout=600,    # a wall clock stops what never ends: wide
        env=env)
    print("$ hwut.run %s   [exit %i]" % (" ".join(word_tuple),
                                         done.returncode))
    for line in (done.stdout + done.stderr).splitlines():
        if line.startswith(("REFUSED", "NOTE: host")): print("    %s" % line)


def books_of(root):
    """RETURN: list of tuple, sorted: every line of the books of 'root': the
    directory, the test, the choice, whether it is good."""
    line_list = []
    for directory, _, name_list in os.walk(root):
        if "hwut-verdicts.csv" not in name_list: continue
        with open(os.path.join(directory, "hwut-verdicts.csv")) as handle:
            for row in csv.DictReader(handle, delimiter=";"):
                line_list.append((
                    os.path.relpath(os.path.dirname(directory), root).replace(os.sep, "/"),
                    row["test"], row["choice"] or "-",
                    row["verdict"] == "true"))
    return sorted(line_list)


def directories_of(line_iterable):
    """RETURN: list of str, of what a run wrote, 'line_iterable': the line of
    each directory in its final tree, name, badge and count; then RESULTS."""
    found = []
    for line in line_iterable:
        match = re.search(r"(\S+/TEST) [ .]+(\[\w+\])\s+(\d+/\d+)", str(line))
        if match: found.append("%-12s %-7s %s" % match.groups())
        elif str(line).startswith("RESULTS:"):
            found.append(re.sub(r", [\d.]+ \[sec\].*$", "", str(line)))
    return found


def timeless(text):
    """RETURN: str, 'text' without a time, a duration and a job."""
    return re.sub(r"\d+[.:][\d.:]+|\|\|\d+|^TIME.*", "#", text).rstrip()


def book_of(root):
    """RETURN: list of str, sorted: the lines of the books of 'root', each
    with its directory, without its time and its check."""
    found = []
    for directory, _, name_list in os.walk(root):
        if revision_record.VERDICT_FILE_NAME not in name_list: continue
        place = os.path.dirname(directory)
        for line in revision_record.read(
                        os.path.join(directory,
                                     revision_record.VERDICT_FILE_NAME),
                        revision_record.dir_name_of(place, root)).line_list:
            found.append("%-10s %s" % (os.path.relpath(place, root).replace(os.sep, "/"),
                                       " ".join(cell or "-" for cell in (
                                           line.test, line.choice,
                                           line.verdict, line.revision,
                                           line.env, line.report))))
    return sorted(found)


def out_shown(root):
    """RETURN: None. Every file of an 'OUT/' below 'root' is printed."""
    for directory, dir_list, name_list in os.walk(root):
        dir_list.sort()
        if "OUT" not in directory.split(os.sep): continue
        for name in sorted(name_list):
            path = os.path.join(directory, name)
            with open(path) as handle:
                print("    %s: %s" % (os.path.relpath(path, root).replace(os.sep, "/"),
                                      json.dumps(handle.read())))


def told(root, *word_tuple, place="."):
    """RETURN: list of str, what 'hwut.run' with 'word_tuple' writes in the
    directory 'place' of 'root', the tools of the project on its PATH."""
    line_list    = []
    before, path = os.getcwd(), os.environ["PATH"]
    os.environ["PATH"] = tool_directory(root, ("far", "deep")) + os.pathsep \
                         + path
    os.chdir(os.path.join(root, place))
    try:
        run_main([*word_tuple, "--plain", "--jobs=1", "--strategy=linear"],
                 write=line_list.append, write_error=line_list.append)
    finally:
        os.chdir(before)
        os.environ["PATH"] = path
    return line_list
