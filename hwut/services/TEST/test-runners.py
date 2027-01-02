#! /usr/bin/env python3
#
# @hwut {
#     title:      "A run cut among runners that no hosts file names: every case goes to one of them"
#     choices {
#         cut  { requirements: ["engine.orchestrator.exploration.runners_no_file_names", "engine.orchestrator.plan.toolless_case"] }
#         run  { requirements: ["engine.orchestrator.plan.toolless_case"] }
#         told { requirements: ["engine.orchestrator.plan.toolless_case"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hosts_conf.runners_of' under a run (spec/88 3.1, 3.2): n runners, all
         alike, in the place of a hosts file. What the faces make of them:
         'test-reports.py runners'.

THE PROJECT   that of 'spread.py', its tools 'far' and 'deep' on this machine's
              PATH; 'lost' is a tool that no machine here has. And
              'four/TEST/test-n.sh', which has no nominal: it runs nowhere.

CHOICES: cut, run, told;

cut   the hosts file of 'spread.py' beside one, three and twelve runners: per
      host its cases; what 'local' runs itself; that every case is in one
      share and in no other. 'test-g.sh', which needs no tool, is this host's
      with a hosts file and a runner's without. 'test-a.sh' and 'test-b.sh',
      tied by 'dependency', stay together. A runner that gets no case is
      there, with none. 'test-n.sh' runs nowhere: it is in no share.
      MEASURED before (main bf010890, hwut's own tree, 19 runners): 1891 of
      3344 cases were no runner's.
run   the shares of three runners, written into a plan file, read, and run as
      the host that it is of ('daemon.plan_run'): the cases of which a record
      came home, with their 'env'. All of them beside those of a plain run of
      this host: the same cases, the same verdicts. 'test-h.sh' needs
      'lost': its runner hears that it lacks it and ends with 4; this host
      knows it before, and does not take it into its plan.
told  the share of a runner that has 'test-g.sh', handed as it is, and with
      the word 'toolless' set to false -- as a host of a hosts file is handed
      its part --: such a case is then not that host's. A share without the
      word is none.
______________________________________________________________________________
"""
import dataclasses
import json
import os
import sys

import config                                                    # noqa: F401
import spread

from hwut.auxiliary.remove_tree                         import remove_tree
from hwut.engine.orchestrator.exploration.hosts_conf    import runners_of
from hwut.engine.orchestrator.exploration.tools_conf    import tool_db_of
from hwut.engine.orchestrator.plan                      import plan_data
from hwut.engine.orchestrator.plan.form                 import E_TaskKind
from hwut.engine.orchestrator.plan.wish                 import parse_wish
from hwut.engine.orchestrator.run.orchestrate           import (orchestrate,
                                                                plan_made_of)
from hwut.engine.orchestrator.run.strategy              import E_RunStrategy
from hwut.services.lib                                  import (hosts_word,
                                                                plan_file)
from hwut.services.lib.run.daemon                       import plan_run

NO_NOMINAL = '#! /bin/sh\n# @hwut { title: "no nominal" }\necho "<hwut-end>"\n'


def project():
    """RETURN: None. The project stands, entered."""
    root = spread.framed_project(None, None)
    path = os.path.join(root, "four", "TEST", "test-n.sh")
    with open(path, "w") as handle: handle.write(NO_NOMINAL)
    os.chmod(path, 0o755)


def tree_plan_of(hosts=None):
    """RETURN: CTreePlan of the project for the CHosts 'hosts'; None: this
    host alone."""
    wish, _rest = parse_wish([])
    return orchestrate(".", dataclasses.replace(wish, hosts=hosts))


def runners(number):
    """RETURN: CHosts, 'number' runners for this project."""
    return runners_of("github", number, tool_db_of(".")[0])


def case_text(case):
    """RETURN: str, the case 'case', (test, choice), for a reader."""
    #  A CASE NAMES ITS FILE AS THE SYSTEM WRITES IT: shown with '/'
    #  (MEASURED on Windows: 'one\\TEST\\test-a', three cases).
    return " ".join(filter(None, (case[0].replace("\\", "/")
                                         .replace("/TEST/test-", "/")
                                         .removesuffix(".sh"), case[1])))


def own_list(tree_plan):
    """RETURN: list of str, the cases that 'tree_plan' has this host run
    itself."""
    return [case_text((os.path.normpath(os.path.join(entry.directory,
                                                     node.file)), node.choice))
            for entry in tree_plan for node in entry.plan
            if node.kind is E_TaskKind.TEST]


def test_cut():
    """RETURN: None. See the head of this file."""
    for title, hosts in (("the hosts file", hosts_word.read("ci.conf", ".")),
                         ("one runner",     runners(1)),
                         ("three runners",  runners(3)),
                         ("twelve runners", runners(12))):
        tree_plan = tree_plan_of(hosts)
        share_tuple = tree_plan.share_tuple
        print("## %s" % title)
        for share in share_tuple:
            print("    %-10s %-14s %s"
                  % (share.host, ",".join(share.toolbox_tuple) or "no toolbox",
                     ", ".join(map(case_text, share.case_tuple)) or "-"))
        print("    run here:  %s" % (", ".join(own_list(tree_plan)) or "-"))
        case_list = [case for share in share_tuple
                     for case in share.case_tuple]
        print("    %i case(s) in the shares, none twice: %s"
              % (len(case_list), len(set(case_list)) == len(case_list)))


def share_text(tree_plan, share):
    """RETURN: str, a plan file with the share 'share' of 'tree_plan', as
    'hwut.plan --json' writes one."""
    plan = plan_made_of(tree_plan.host_plan_of(share.host, share.case_tuple),
                        E_RunStrategy.LINEAR)
    return plan_file.text_of([plan_file.CShareText(
        share.host, share.toolbox_tuple, len(share.case_tuple),
        json.dumps(plan_data.data_of(plan)), share.handed_db)])


def record_db_of(order, host):
    """RETURN: (dict, int), the records that the host 'host' sends home for
    'order': case -> (its verdict, 'env'); and the exit of its run."""
    message_list = []
    code, refused = plan_run(dict(order, run={"jobs": 1}), host,
                             message_list.append)
    if refused is not None: print("    refused: %s" % refused)
    return {case_text((os.path.join(each["directory"], each["test"]),
                       each["choice"])):
            ("ok" if each["subjects"] and all(each["subjects"].values())
             else "red", each["env"])
            for each in message_list if each["kind"] == "platform.record"}, \
           code


def share_read(text, host):
    """RETURN: dict, the share of 'host' in the plan file 'text', read as
    that host reads it; str, why it is none."""
    with open("plan.json", "w") as handle: handle.write(text)
    return plan_file.share_of(plan_file.read("plan.json"), host, "plan.json")


def test_run():
    """RETURN: None. See the head of this file."""
    tree_plan, all_db = tree_plan_of(runners(3)), {}
    for share in tree_plan.share_tuple:
        found_db, code = record_db_of(
            share_read(share_text(tree_plan, share), share.host), share.host)
        print("## %s: %i case(s) in its share, %i record(s), exit %i"
              % (share.host, len(share.case_tuple), len(found_db), code))
        for case, (verdict, env) in sorted(found_db.items()):
            print("    %-9s %-4s %s" % (case, verdict, env))
        all_db.update(found_db)
    plain = tree_plan_of()
    here_db, code = record_db_of(
        {"plan": plan_data.data_of(plan_made_of(plain, E_RunStrategy.LINEAR)),
         "provides": tool_db_of(".")[0].path_tuple(), "caps": {},
         "toolless": True}, "local")
    print("## a plain run of this host: %i record(s), exit %i"
          % (len(here_db), code))
    print("    the same cases:    %s" % (sorted(all_db) == sorted(here_db)))
    print("    the same verdicts: %s"
          % ({case: found[0] for case, found in all_db.items()}
             == {case: found[0] for case, found in here_db.items()}))


def test_told():
    """RETURN: None. See the head of this file."""
    tree_plan = tree_plan_of(runners(3))
    share = next(share for share in tree_plan.share_tuple
                 if ("four/TEST/test-g.sh", None)  # a case's name: '/'
                    in share.case_tuple)
    text  = share_text(tree_plan, share)
    assert text.count('"toolless": true') == 1
    for title, said in (("as it is",           text),
                        ("'toolless': false",
                         text.replace('"toolless": true',
                                      '"toolless": false')),
                        ("without the word",
                         text.replace('"toolless": true,', ''))):
        print("## %s" % title)
        read = share_read(said, share.host)
        if isinstance(read, str):
            print("    REFUSED: %s" % read)
            continue
        found_db, code = record_db_of(read, share.host)
        print("    records: %s; exit %i"
              % (", ".join(sorted(found_db)) or "none", code))


if __name__ == "__main__":
    before = os.getcwd()
    try:
        project()
        {"cut": test_cut, "run": test_run, "told": test_told}[sys.argv[1]]()
    finally:
        root = os.getcwd()
        os.chdir(before)
        if root != before: remove_tree(root, ignore_errors=True)
    print("<hwut-end>")
