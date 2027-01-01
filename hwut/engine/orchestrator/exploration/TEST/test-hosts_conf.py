#! /usr/bin/env python3
#
# @hwut {
#     title:    "The hosts file: which hosts there are, what each provides"
#     choices {
#         reads   { requirements: ["engine.orchestrator.exploration.hosts_conf", "engine.orchestrator.exploration.host_kind"] }
#         faults  { requirements: ["engine.orchestrator.exploration.hosts_conf", "engine.orchestrator.exploration.host_kind"] }
#         gone    { requirements: ["engine.orchestrator.exploration.runner_in_no_hosts_file"] }
#         told    { requirements: ["engine.orchestrator.exploration.hosts_conf"] }
#         runners { requirements: ["engine.orchestrator.exploration.runners_no_file_names"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'exploration/hosts_conf.py' (spec/63 section 14, D-25 to D-31).

CHOICES: reads, faults, gone, told, runners;

reads     every key of a host, its 'kind' too; one that states none; a step of one call and of
          a list; a file to be sent; what a host 'provides': a path is a
          tool, or a namespace and every tool in it, any depth (intend/85, law
          24); the hosts of a tool, in the order of the file -- 'local' has its
          place in it --, nobody where no host does (law 26).
faults    everything that is refused, each with its place.
gone      THE KIND 'github.action' IS GONE (spec/88 S-4): a runner of a service
          stands in no hosts file. It is refused at its place, once per
          host, with the line that takes its place and no word on its other
          keys; every host that a file holds is started from here.
          MEASURED before (main e781500b): such a host took the key 'runner'
          and answered by a report.
told      which word of a command line is a hosts file: by what it holds, or
          by '.conf' where it does not read; a 'hwut.conf', a test, a
          directory are none.
runners   HOSTS THAT NO FILE NAMES ('runners_of', spec/88 3.1): three of them:
          their names, that each answers by a report, that all have the same
          tools and those are every tool of the toolbox, who takes a case
          that needs none. Beside them who takes it with a hosts file, and
          where a host is handed its part ('handed'), told so and not.
______________________________________________________________________________
"""
import os
import sys
import tempfile

import config                                                     # noqa F401
from hwut.auxiliary.remove_tree import remove_tree                # noqa E402
from hwut.engine.orchestrator.exploration.hosts_conf import (     # noqa E402
                                                     handed, read_hosts, runners_of,
                                                     told_f)
from hwut.engine.orchestrator.exploration.toolbox_conf import (   # noqa E402
                                                     read_toolbox)

_TEXT = '''
hosts {
    pc-lab3 {
        provides: [ "linux" ]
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
    local   { provides: "linux" }
    pc-lab1 { provides: [ "make", "lab.cc", "linux", "make" ] }
}
'''
#  THE TOOLBOX OF THE PROJECT: two tools of this machine, a grouping, a place
#  with a tool, and one with a place in it.
_TOOLBOX = '''toolbox {
    make  { doc: "d", probe: "make", call: "make" }
    vterm { doc: "d", probe: "library:vterm" }
    text  { doc: "d", toolbox { awk { probe: "awk", call: "awk" } } }
    linux { doc: "d", toolbox {
        execute { probe: "p", call: "in-linux" }
        gcc     { probe: "p", call: "in-linux gcc" }
        old     { toolbox { execute { probe: "p", call: "in-old" } } } } }
    lab   { doc: "d", toolbox {
        execute { probe: "p", call: "in-lab" }
        cc      { probe: "p", call: "in-lab cc" } } }
}
'''

_FAULT_TUPLE = (
    ("another key at the top",  'hosts { a { } }, tools { }'),
    ("no object",               'hosts: [ "a" ]'),
    ("'local' is this host: it says what it provides, no more",
     'hosts { local { provides: [ "lab" ], jobs: 2, kind: "ssh" } }'),
    ("the section of before",
     'hosts { a { }, b { } }, toolboxes { lab: [ "a", "b" ], linux: "a" }'),
    ("the section of before, nothing in it", 'toolboxes { }'),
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
    ("a path nobody defines",   'hosts { a { provides: [ "labb" ] } }'),
    ("a tool that its namespace has not",
     'hosts { a { provides: [ "lab.gcc" ] } }'),
    ("a tool without its namespace",
     'hosts { a { provides: [ "gcc" ] } }'),
    ("'local' is a host",       'hosts { local { provides: [ "local" ] } }'),
    ("no list of names",        'hosts { a { provides: [ 1 ] } }'),
    ("no name at all",          'hosts { a { provides { lab: "x" } } }'),
)


def _read(text):
    """RETURN: (CHosts, list of Fault), 'text' read as the file 'hosts.conf'
    of a directory that holds 'up.sh', for the toolbox '_TOOLBOX'."""
    directory = tempfile.mkdtemp(prefix="hwut_hosts_conf_")
    here      = os.getcwd()
    os.chdir(directory)
    try:
        open("up.sh", "w").close()
        tree, fault_list = read_toolbox(_TOOLBOX, "toolbox.conf")
        assert not fault_list, fault_list
        return read_hosts(text, "hosts.conf", tree)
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
    for name, tool_tuple in hosts.provide_tuple:
        print("%s provides %s" % (name, ", ".join(tool_tuple)))
    for tool in ("linux.gcc", "linux.old.execute", "lab.cc", "lab.execute",
                 "make", "vterm", "other"):
        print("%-17s provided by %s"
              % (tool, ", ".join(hosts.provider_tuple(tool)) or "nobody"))
    print("## faults: %s" % (", ".join(map(str, fault_list)) or "none"))


_GONE_TUPLE = (
    ("the kind that is gone",
     'hosts { r1 { kind: "github.action", provides: [ "linux" ] } }'),
    ("with its key of before, and keys it never had",
     'hosts { r1 { kind: "github.action", runner: "macos-14", jobs: 4 } }'),
    ("two of them beside a host with a wire",
     'hosts { r1 { kind: "github.action" }, '
     'pc { provides: [ "lab" ] }, r2 { kind: "github.action" } }'),
    ("its key on a host with a wire", 'hosts { pc { runner: "x" } }'),
)


def gone():
    """RETURN: None. See the head of this file."""
    for title, text in _GONE_TUPLE:
        print("## %s" % title)
        print("    | %s" % text)
        hosts, fault_list = _read(text)
        for fault in fault_list: print("    %s" % fault)
        print("    started from here: %s; answer by a report: %s"
              % (", ".join(host.name for host in hosts.host_tuple
                           if hosts.live_f(host.name)) or "none",
                 ", ".join(hosts.reported_tuple()) or "none"))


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


def runners():
    """RETURN: None. See the head of this file."""
    tree  = read_toolbox(_TOOLBOX, "toolbox.conf")[0]
    hosts = runners_of("github", 3, tree)
    for host in hosts.host_tuple:
        print("%s  a wire leads there: %s; it has every tool of the toolbox: "
              "%s" % (host.name, hosts.live_f(host.name),
                      hosts.tools_of(host.name) == tree.path_tuple()))
    print("they answer by a report: %s" % ", ".join(hosts.reported_tuple()))
    print("'linux.gcc' provided by: %s"
          % ", ".join(hosts.provider_tuple("linux.gcc")))
    print("'local' provides:        %s"
          % (", ".join(hosts.tools_of("local")) or "nothing"))
    print("## who takes a case that needs no tool")
    for title, each in (
            ("three runners",     hosts),
            ("one runner",        runners_of("jenkins", 1, tree)),
            ("a hosts file",      _read(_TEXT)[0]),
            ("handed, told so",   handed("github-2", (), toolless_f=True)),
            ("handed, not told",  handed("pc", ("linux.gcc",)))):
        print("%-17s %s" % (title, ", ".join(each.toolless_tuple)))


if __name__ == "__main__":
    {"reads": reads, "faults": faults, "gone": gone,
     "told": told, "runners": runners}[sys.argv[1]]()
    print("<hwut-end>")
