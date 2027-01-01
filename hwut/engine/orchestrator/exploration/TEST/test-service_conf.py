#! /usr/bin/env python3
#
# @hwut {
#     title:   "'service { }' of HWUT_ROOT/setup.conf: what a service that runs hwut elsewhere is told"
#     choices {
#         reads  { requirements: ["engine.orchestrator.exploration.service_conf"] }
#         faults { requirements: ["engine.orchestrator.exploration.service_conf"] }
#         root   { requirements: ["engine.orchestrator.exploration.service_conf"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'exploration/service_conf.py' (spec/88 section 6).

CHOICES: reads, faults, root;

reads   Every key; the least that each service wants; one call and a list of
        them; a job in a folder.
faults  Everything that is refused, each by its key: no block, an unknown key, a
        key missing, a value of another kind; what is no call; an address that
        holds a token; a directory that leads out; a 'start' that says what
        starts and not on how many, and the other way round.
root    The section stands in the root's file alone: in a 'hwut.conf' below it is
        refused with the reason.
______________________________________________________________________________
"""
import os
import sys
import tempfile
from dataclasses import fields

import config                                              # noqa: F401

from hwut.auxiliary.remove_tree                            import remove_tree
from hwut.auxiliary.shown_path                             import root_masked
from hwut.engine.orchestrator.exploration.reader           import read_conf
from hwut.engine.orchestrator.exploration.tree_explorer    import ascended_spec

FILE = "HWUT_ROOT/setup.conf"
FULL = '''
    install: "$( python3 -m pip install -r hwut/adm/requirements.lock )"
    faces:   "hwut/bin"
    prepare { linux: ["$( sudo apt-get update )", "$( sudo apt-get install zsh )"]
              macos: "$( brew install zsh )" }
    github  { repository: "me/shop"
              url:        "https://git.example.org/api/v3"
              start { push: ["main", "rel/*"], schedule: "0 3 * * *", runners: 8 } }
    jenkins { url: "https://ci.example.org", job: "team a/shop"
              label: "linux && big", branch: "trunk"
              start { schedule: "H 3 * * 1-5", runners: 4 } }
'''


def read(body):
    """RETURN: (CServiceConf or None, list of Fault), what 'service { }' with
    'body' inside comes to."""
    spec, _, fault_list = read_conf("hwut { service { %s } }" % body, FILE,
                                    os.getcwd())
    return None if spec is None else spec.service, fault_list


def shown(record, column=4):
    """RETURN: None. Every field of 'record' that says something is printed,
    one on a line."""
    for item in fields(record):
        value = getattr(record, item.name)
        if value in (None, (), {}): continue
        if hasattr(value, "__dataclass_fields__"):
            print("%s%s" % (" " * column, item.name))
            shown(value, column + 4)
        else:
            print("%s%-14s %r" % (" " * column, item.name, value))


def test_reads():
    """RETURN: None. See the head of this file."""
    for title, body in (
            ("every key", FULL),
            ("nothing", ""),
            ("the least", 'github { repository: "me/shop" }, '
                          'jenkins { url: "http://ci:8080/jenkins", '
                          'job: "shop" }')):
        service, fault_list = read(body)
        print("%s: %i fault(s)" % (title, len(fault_list)))
        shown(service)


def test_faults():
    """RETURN: None. See the head of this file."""
    for body in (
            '} , x { ',
            'cases: "all"',
            'install: "pip install hwut"',
            'install: []',
            'install: 3',
            'install: ["$( a )", "$( b"]',
            'install: "%( dev.make )"',
            'faces: "/usr/bin"',
            'faces: "../bin"',
            'faces: "a/../../bin"',
            'faces: "my bin"',
            'prepare: "$( a )"',
            'prepare { bsd: "$( a )" }',
            'github: "me/shop"',
            'github { }',
            'github { repository: "shop" }',
            'github { repository: "me/shop", token: "x" }',
            'github { repository: "me/shop", url: "git@github.com:me/shop" }',
            'github { repository: "me/shop", start { runners: 8 } }',
            'github { repository: "me/shop", start { push: ["main"] } }',
            'github { repository: "me/shop", start { push: [], runners: 1 } }',
            'github { repository: "me/shop", start { push: "a b", runners: 1 } }',
            'github { repository: "me/shop", '
            'start { push: "main", runners: 0 } }',
            'github { repository: "me/shop", '
            'start { push: "main", runners: 257 } }',
            'github { repository: "me/shop", '
            'start { schedule: "daily", runners: 1 } }',
            'jenkins { url: "https://ci.example.org" }',
            'jenkins { url: "https://me:secret@ci.example.org", job: "shop" }',
            'jenkins { url: "https://ci.example.org", job: "/shop" }',
            'jenkins { url: "https://ci.example.org", job: "shop", label: " " }',
            'jenkins { url: "https://ci.example.org", job: "shop", '
            'start { push: "main", runners: 2 } }'):
        service, fault_list = read(body)
        print("%s" % body)
        print("    read: %s" % (service is not None))
        for fault in fault_list: print("    %s" % fault)


def test_root():
    """RETURN: None. See the head of this file."""
    root = tempfile.mkdtemp(prefix="hwut_service_conf_")
    try:
        os.makedirs(os.path.join(root, "HWUT_ROOT"))
        os.makedirs(os.path.join(root, "a", "TEST"))
        text = 'hwut { service { github { repository: "me/%s" } } }\n'
        with open(os.path.join(root, *FILE.split("/")), "w") as handle:
            handle.write(text % "shop")
        for title in ("the root's alone", "one below, too"):
            spec, fault_list = ascended_spec(os.path.join(root, "a", "TEST"))
            print("%s: %s" % (title, spec.service.github.repository))
            for fault in fault_list:
                #  'root_masked': the root is written with either separator
                #  (Windows: 'D:/a/...' in a fault's place).
                print("    %s" % root_masked(str(fault), root, "<root>"))
            with open(os.path.join(root, "a", "hwut.conf"), "w") as handle:
                handle.write(text % "other")
    finally:
        remove_tree(root)


{"reads": test_reads, "faults": test_faults,
 "root": test_root}[sys.argv[1]]()
print("<hwut-end>")
