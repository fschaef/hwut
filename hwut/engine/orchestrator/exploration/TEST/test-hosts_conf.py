#! /usr/bin/env python3
#
# @hwut {
#     title:    "The hosts file: which hosts there are, which toolbox is on which"
#     choices {
#         reads   { requirements: ["engine.orchestrator.exploration.hosts_conf", "engine.orchestrator.exploration.host_kind"] }
#         faults  { requirements: ["engine.orchestrator.exploration.hosts_conf", "engine.orchestrator.exploration.host_kind"] }
#         report  { requirements: ["engine.orchestrator.exploration.host_answers_by_report"] }
#         told    { requirements: ["engine.orchestrator.exploration.hosts_conf"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'exploration/hosts_conf.py' (spec/63 section 14, D-25 to D-31).

CHOICES: reads, faults, report, told;

reads     every key of a host, its 'kind' too; one that states none; a step of one call and of
          a list; a file to be sent; the host of a toolbox: the first of its
          list, 'local' where the file does not name it, 'local' sent.
faults    everything that is refused, each with its place.
report    THE KIND 'github.action', A HOST THAT ANSWERS BY A REPORT (spec/63
          section 15, D-41, D-55): its key 'runner'; which hosts of a file
          answer so; a list of them is used whole, no host of it "not used
          yet". Refused: a key of a host that is started from here ('root',
          'jobs', a step); 'runner' on a host with a wire; a list that names
          both sorts, 'local' among them.
told      which word of a command line is a hosts file: by what it holds, or
          by '.conf' where it does not read; a 'hwut.conf', a test, a
          directory are none.
______________________________________________________________________________
"""
import os
import sys
import tempfile

import config                                                     # noqa F401
from hwut.auxiliary.remove_tree import remove_tree                # noqa E402
from hwut.engine.orchestrator.exploration.hosts_conf import (     # noqa E402
                                                     read_hosts, told_f)

_TEXT = '''
hosts {
    pc-lab1 { }
    pc-lab3 {
        kind: "ssh"
        user: "frank"
        port: 2222
        key:  "~/.ssh/lab"
        root: "/srv/work"
        jobs: 4
        setup:    [ "$( systemctl start hub )"
                    "$( sh %{script.up.sh} %{revision} )" ]
        launch:   "$( podman run --name x-%{run} -v %{root}:/w x )"
        teardown: "$( sh %{script.up.sh} down )"
    }
}
toolboxes {
    linux: [ "pc-lab3", "local", "pc-lab1" ]
    lab:   "pc-lab1"
    local: [ "pc-lab1" ]
}
'''

_FAULT_TUPLE = (
    ("another key at the top",  'hosts { a { } }, tools { }'),
    ("no object",               'hosts: [ "a" ]'),
    ("'local' is this host",    'hosts { local { } }'),
    ("a name that ssh reads as an option", 'hosts { "-oX" { } }'),
    ("a host that is a text",   'hosts { a: "b" }'),
    ("a key no host has",       'hosts { a { password: "x" } }'),
    ("a kind nobody knows",     'hosts { a { kind: "telnet", user: "u" } }'),
    ("a kind that is no text",  'hosts { a { kind: 1 } }'),
    ("'jobs' of none",          'hosts { a { jobs: 0 } }'),
    ("a port that is none",     'hosts { a { port: "ssh" } }'),
    ("an empty user",           'hosts { a { user: "" } }'),
    ("a script without '$( )'", 'hosts { a { setup: "git pull" } }'),
    ("a list with one such",    'hosts { a { setup: [ "$( a )", "b" ] } }'),
    ("an empty list",           'hosts { a { setup: [] } }'),
    ("a shell between",         'hosts { a { setup: "$( a && b )" } }'),
    ("a variable misspelt",     'hosts { a { setup: "$( a %{revison} )" } }'),
    ("a variable of a tool",    'hosts { a { setup: "$( a %{directory} )" } }'),
    ("a file that is not there", 'hosts { a { setup: "$( sh %{script.x.sh} )" } }'),
    ("a file elsewhere",
     'hosts { a { setup: "$( sh %{script.../up.sh} )" } }'),
    ("a host nobody defines",
     'hosts { a { } }, toolboxes { lab: [ "a", "b" ] }'),
    ("a toolbox nobody defines", 'hosts { a { } }, toolboxes { labb: [ "a" ] }'),
    ("no host for a toolbox",   'toolboxes { lab: [] }'),
    ("no list of names",        'toolboxes { lab: [ 1 ] }'),
    ("a host with a fault is defined all the same",
     'hosts { a { jobs: 0 } }, toolboxes { lab: [ "a" ] }'),
)


def _read(text):
    """RETURN: (CHosts, list of Fault), 'text' read as the file 'hosts.conf'
    of a directory that holds 'up.sh', for the toolboxes 'linux', 'lab'."""
    directory = tempfile.mkdtemp(prefix="hwut_hosts_conf_")
    here      = os.getcwd()
    os.chdir(directory)
    try:
        open("up.sh", "w").close()
        return read_hosts(text, "hosts.conf", ("linux", "lab"))
    finally:
        os.chdir(here)
        remove_tree(directory)


def reads():
    """RETURN: None. See the head of this file."""
    hosts, fault_list = _read(_TEXT)
    for host in hosts.host_tuple:
        print("%s  kind=%s user=%s port=%s key=%s root=%s jobs=%s"
              % (host.name, host.kind, host.user, host.port, host.key,
                 host.root, host.jobs))
        for step, line_tuple in host.script_db:
            for line in line_tuple: print("    %-9s %s" % (step, line.raw))
        print("    sent:     %s" % (", ".join(host.sent_file_tuple()) or "-"))
    for name in ("linux", "lab", "local", "other"):
        print("toolbox %-7s on %s" % (name, hosts.host_of(name)))
    for line in hosts.note_tuple(): print(line)
    print("## faults: %s" % (", ".join(map(str, fault_list)) or "none"))


_REPORT_TEXT = """hosts {
    r1 { kind: "github.action" }
    r2 { kind: "github.action", runner: "macos-14" }
    pc { }
}
toolboxes { linux: [ "r1", "r2" ], lab: [ "pc" ] }
"""
_REPORT_FAULT_TUPLE = (
    ("where the project stands there",
     'hosts { r1 { kind: "github.action", root: "/srv/work" } }'),
    ("how many jobs",   'hosts { r1 { kind: "github.action", jobs: 4 } }'),
    ("a step",
     'hosts { r1 { kind: "github.action", setup: "$( git pull )" } }'),
    ("'runner' on a host with a wire", 'hosts { pc { runner: "x" } }'),
    ("a runner that is no text",
     'hosts { r1 { kind: "github.action", runner: 24 } }'),
    ("a list of both sorts",
     'hosts { r1 { kind: "github.action" }, pc { } }, '
     'toolboxes { lab: [ "r1", "pc" ] }'),
    ("this host in a list of hosts that answer by a report",
     'hosts { r1 { kind: "github.action" } }, '
     'toolboxes { lab: [ "local", "r1" ] }'),
)


def report():
    """RETURN: None. See the head of this file."""
    hosts, fault_list = _read(_REPORT_TEXT)
    for host in hosts.host_tuple:
        print("%-3s kind=%s runner=%s; a wire leads there: %s"
              % (host.name, host.kind, host.runner, hosts.live_f(host.name)))
    print("a wire leads to 'local': %s" % hosts.live_f("local"))
    print("they answer by a report: %s" % ", ".join(hosts.reported_tuple()))
    print("NOTEs of 'local' behind another host of a list: %s"
          % ("; ".join(hosts.note_tuple()) or "none"))
    print("## faults: %s" % (", ".join(map(str, fault_list)) or "none"))
    for title, text in _REPORT_FAULT_TUPLE:
        print("## %s" % title)
        print("    | %s" % text)
        for fault in _read(text)[1]: print("    %s" % fault)


def faults():
    """RETURN: None. See the head of this file."""
    for title, text in _FAULT_TUPLE:
        print("## %s" % title)
        print("    | %s" % text)
        for fault in _read(text)[1]: print("    %s" % fault)


def told():
    """RETURN: None. See the head of this file."""
    directory = tempfile.mkdtemp(prefix="hwut_hosts_conf_")
    for name, text in (("hosts.conf", "hosts { a { } }\n"),
                       ("lab",        "toolboxes { lab: [ \"a\" ] }\n"),
                       ("broken.conf", "hosts { a {\n"),
                       ("broken.txt", "hosts { a {\n"),
                       ("hwut.conf",  "hwut { title: \"x\" }\n"),
                       ("test-a.py",  "# @hwut { title: \"x\" }\nhosts = 1\n"),
                       ("empty.conf", "")):
        path = os.path.join(directory, name)
        with open(path, "w") as fh: fh.write(text)
        print("%-12s %s" % (name, told_f(path)))
    print("%-12s %s" % ("a directory", told_f(directory)))
    print("%-12s %s" % ("nothing", told_f(os.path.join(directory, "x.conf"))))
    remove_tree(directory)


if __name__ == "__main__":
    {"reads": reads, "faults": faults, "report": report,
     "told": told}[sys.argv[1]]()
    print("<hwut-end>")
