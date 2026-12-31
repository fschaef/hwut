#! /usr/bin/env python3
#
# @hwut {
#     title:      "A host operates the plan it is handed: the same events from this host and through a proxy"
#     choices {
#         alike   { requirements: ["engine.orchestrator.run.host_operates_handed_plan"] }
#         held    { requirements: ["engine.orchestrator.run.host_operates_handed_plan"] }
#         refused { requirements: ["engine.orchestrator.run.host_operates_handed_plan"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A HOST OPERATES THE PLAN THAT IT IS HANDED (intend/82 H-2, D-2, D-4;
         spec/63 D-77). Frank-Rene, 2026-12-27, 22:40: "the scheduler and all
         the machinery remain the same, local and remote. only for remote,
         there are proxies that pass the plans from here to there. there
         everything operates as if the plan has been handed over by an
         orchestrator".

THE PROJECT   that of 'spread.framed_project': 'lab' (tool 'far', launched)
              on r1, 'rig' on r3; frames in 'two/TEST' and 'three/TEST';
              'two/TEST test-d.sh' is RED. The tools of both hosts stand on
              this machine's PATH.

THE CONNECTION IS A LOOP ON THIS MACHINE: the hosts are of the kind 'loop',
a connection that the pages bring ('spread.Loop', a 'Link' as 'ssh' is one). Its
host is this machine, its daemon hwut's own daemon module, started here as a
process -- its stdin and stdout are the wire. NO ssh, NO CI. Everything else
is the run's own: the proxy ('CHostPart' over 'platforms.Host'), its steps,
the talk, the daemon. EACH HOST HAS ITS OWN TREE, as a host has: its 'root'
is a copy of the project.

CHOICES: alike, held, refused;

alike    THE PAGE OF D-4. Per host, ONE PLAN, made here
         ('CTreePlan.host_plan_of', 'plan_made_of'), is handed over twice:
           - THROUGH A PROXY, as the order 'plan.run' on the wire; what the
             proxy lets into this run's stream is printed;
           - TO THIS HOST'S OWN RUN, the very order that went over the wire
             ('run.do(.., plan)').
         The events of the kinds that pass a proxy today
         ('HOST_FORWARD_KIND_SET') are the same, one for one; what the local
         stream holds beside them is counted per kind (intend/82 o-5 is not
         ruled: nothing of what passes was changed).
         Then THE RUN THAT MAKES ITS PLAN AND HANDS IT ITSELF ('hwut.run
         ci.conf'): the events of its hosts in its stream are those, as a
         set -- two hosts run side by side.
         MEASURED before (main 82ed9996): the wire carried the command line
         ('argv') and the far side planned again from the wish.
         THE BOOKKEEPER'S SIDE OF THE RUN SAYS ITS NOTE FOR A FAR CASE TOO
         (intend/82 H-4, ruled 2026-12-28 "(b)"; spec/63 D-83): "REGISTERED
         ..." for every case of a host whose register had no entry.
         MEASURED before (main 0c6bb8b7): the entry was made, the NOTE
         dropped -- "it said itself: nothing".
         A RECORD OVER THE WIRE IS BOOKED AS IT IS HEARD (spec/63 D-85): each
         such NOTE stands right after the 'run-ended' of its case. MEASURED
         before (spec/63 D-83): all of them when the host's part had ended.
held     what the host makes of a plan ('orchestrate.handed_of'): the handed
         plan back, node for node, where its tree makes the same; THE HANDED
         ORDER where it would order otherwise; and what it REFUSES, each
         saying which node and how: a case that its tree does not hold, a
         node that the tree makes and the plan lacks, a node that the plan
         holds otherwise, a tie that the plan does not have. A host that
         lacks a tool it promises refuses nothing of the plan: it says its
         cases itself.
refused  A HOST THAT DOES NOT TAKE ITS PLAN. Its daemon, handed what is no
         plan and a plan that is not of its tree: the exit of a refusal and
         why; nothing runs, nothing is sent. And THE RUN OVER THE HOSTS FILE
         where the tree of r1 lacks a case of its plan: that is THE HOST'S
         FAILURE -- its NOTE names host and reason, its cases are skipped
         and not booked, exit 4; the other host and this one run on.
         MEASURED before (main 82ed9996): the exit that a host's run ended
         with ('plan.done') was read by nobody; where that run was refused,
         its cases were missing from the count and the exit was 0.
______________________________________________________________________________
"""
import asyncio
import dataclasses
import json
import os
import sys
import tempfile

import config
import spread

from hwut.auxiliary.remove_tree                      import remove_tree
from hwut.engine.orchestrator.exploration.hosts_conf import handed
from hwut.engine.orchestrator.plan                   import plan_data
from hwut.engine.orchestrator.plan.wish              import parse_wish
from hwut.engine.orchestrator.run.host_part          import (
                                                       CHostPart,
                                                       HOST_FORWARD_KIND_SET)
from hwut.engine.orchestrator.run.orchestrate        import (PlanNotHeld,
                                                             handed_of,
                                                             orchestrate,
                                                             plan_made_of)
from hwut.engine.orchestrator.run.run_book           import CRunBook
from hwut.engine.orchestrator.run.strategy           import E_RunStrategy
from hwut.services                                   import run as run_face
from hwut.services.lib                               import hosts_word
from hwut.services.lib.run                           import daemon

HOSTS = '''hosts {
    r1 { kind: "loop", jobs: 1, root: "%s/r1", provides: [ "lab" ] }
    r3 { kind: "loop", jobs: 1, root: "%s/r3", provides: [ "rig" ] }
}
'''
#  WHAT THE PAGE LEAVES BEHIND, to be removed at its end.
LEFT_LIST = []


spread.loop_kind_stood()
os.environ["PYTHONPATH"] = os.path.dirname(config.HWUT_DIRECTORY)


def world():
    """RETURN: (Wish, CTreePlan), the project of this page, entered, with
    its red case: the wish of a run over its hosts file, and what that run
    determines."""
    tests = tuple(test for test in spread.TEST_TUPLE if test[3] != "lost")
    far   = tempfile.mkdtemp(prefix="hwut_loop_")
    LEFT_LIST.append(far)
    #  THE DIRECTORY WITH '/': in a text of HWUCON a backslash begins an
    #  escape (MEASURED on Windows: "'\\s' is no escape", three cases).
    far_text = far.replace("\\", "/")
    root  = spread.framed_project(HOSTS % (far_text, far_text), tests)
    with open(os.path.join("two", "TEST", "GOOD", "test-d.sh.txt"),
              "w") as handle:
        handle.write("another\n<hwut-end>\n")
    spread.loop_trees_stood(root, far, ("r1", "r3"))
    wish, _rest = parse_wish([])
    near = dataclasses.replace(wish, hosts=hosts_word.read("ci.conf", "."))
    return near, orchestrate(".", near)


def plain(event):
    """RETURN: dict, the event 'event' without the moment it happened."""
    return {key: value for key, value in event.items() if key != "when"}


def passing(event_list):
    """RETURN: list of dict, of 'event_list' the events of the kinds that
    pass a proxy, each 'plain'."""
    return [plain(event) for event in event_list
            if event.get("kind") in HOST_FORWARD_KIND_SET]


def line_of(event):
    """RETURN: str, an event of a case or of a frame as one line."""
    return "%-10s %-11s %-12s %s" \
           % (event["kind"], event.get("directory", "-"),
              event.get("task") or event.get("role") or "-",
              event.get("verdict") or {True: "good", False: "NOT GOOD",
                                       None: ""}[event.get("good")])


async def through_proxy(part, tree_plan, told_db):
    """RETURN: (dict, list, list, tuple, list), the plan 'told_db' handed to
    the host of 'part' by its proxy: the order that went over the wire; the
    events that the proxy let into this run's stream; what the proxy and
    the bookkeeper's side said themselves; what the proxy answers -- good,
    failed, skipped; and both, in the order they came."""
    stream, own, came = [], [], []
    def say(kind, **field_db):
        own.append(dict(field_db, kind=kind)); came.append(own[-1])
    def put(event):
        stream.append(event); came.append(event)
    proxy  = CHostPart(part, tree_plan, say, put, CRunBook(tree_plan, say))
    result = await proxy.run(told_db)
    return proxy.order_of(told_db), stream, own, result, came


def booked_as_heard_f(came):
    """RETURN: bool, True where every NOTE "REGISTERED <case>" of 'came'
    stands right after the 'run-ended' of that case: the record was booked
    as it was heard, not when the part had ended."""
    for index, said in enumerate(came):
        text = said.get("text") or ""
        if said["kind"] != "report" or not text.startswith("REGISTERED "):
            continue
        before = came[index - 1] if index else {}
        if before.get("kind") != "run-ended" \
           or not text.startswith("REGISTERED %s:" % before.get("task")):
            return False
    return True


def test_alike():
    near, tree_plan = world()
    execution = run_face.Execution(worker_max_n=1,
                                   strategy=E_RunStrategy.LINEAR)
    request   = run_face.Request(wish=near, execution=execution)
    host_event_list = []
    for part in tree_plan.host_part_tuple:
        name = part[0]
        plan = plan_made_of(tree_plan.host_plan_of(name),
                            execution.strategy)
        told_db = dict(run_face.far_db_of(request),
                       plan=plan_data.data_of(plan))
        order, stream, own, result, came = asyncio.run(
            through_proxy(part, tree_plan, told_db))
        through = [plain(event) for event in stream]
        print("--- host %s: its plan, made here: %i node(s), %i link(s)"
              % (name, len(plan), len(plan.link_tuple)))
        print("    THROUGH ITS PROXY (the order 'plan.run' holds: %s):"
              % ", ".join(sorted(order)))
        for event in through: print("        %s" % line_of(event))
        print("        the proxy answers: good %s, %i failed, %i skipped"
              % result)
        #  WHAT STANDS IN THE STREAM BESIDE THE HOST'S EVENTS: the proxy's
        #  own word, and the bookkeeper's -- it books the host's records and
        #  says its NOTEs itself (intend/82 H-4).
        print("        said beside them: %s" % ("" if own else "nothing"))
        for said in own:
            print("            %s (%s): %s" % (said["kind"],
                                               said.get("directory"),
                                               said.get("text")))
        #  BOOKED AS IT IS HEARD (intend/82 H-4): the bookkeeper's NOTE of a
        #  case stands right after that case's 'run-ended' in the stream.
        print("        every such NOTE right after the 'run-ended' of its "
              "case: %s" % booked_as_heard_f(came))
        #  THE VERY ORDER, as the wire carries it, handed to this host's run.
        wire  = json.loads(json.dumps(order))
        local = []
        tally = run_face.do(run_face.handed_request_of(wire, name),
                            sink=local.append,
                            plan=plan_data.plan_of(wire["plan"]))
        beside_db = {}
        for event in local:
            if event.get("kind") in HOST_FORWARD_KIND_SET: continue
            beside_db[event["kind"]] = beside_db.get(event["kind"], 0) + 1
        print("    HANDED TO THIS HOST'S OWN RUN: exit %i; the events of "
              "the kinds that pass a proxy: %i, the same one for one: %s"
              % (run_face.exit_code_of(tally), len(passing(local)),
                 "yes" if passing(local) == through else "NO"))
        print("        beside them its stream holds: %s"
              % ", ".join("%s %i" % pair for pair in sorted(beside_db.items())))
        host_event_list += through
    #  THE RUN THAT MAKES THE PLANS AND HANDS THEM ITSELF.
    whole = []
    tally = run_face.do(request, sink=whole.append)
    mine  = [event for event in passing(whole)
             if event.get("directory") != "four/TEST"]
    key   = lambda event: json.dumps(event, sort_keys=True)     # noqa: E731
    print("--- 'hwut.run ci.conf', which makes the plans and hands them: "
          "exit %i; the events of its hosts in its stream: %i, those above "
          "as a set: %s"
          % (run_face.exit_code_of(tally), len(mine),
             "yes" if sorted(mine, key=key) == sorted(host_event_list, key=key)
             else "NO"))


def nodes_shown(plan):
    """RETURN: None. The nodes of 'plan' in its order: rank, kind, where,
    name, toolbox."""
    for node in plan:
        print("        %2i %-8s %-11s %-14s %s"
              % (node.rank, node.kind.name, node.directory or "-",
                 node.name(), node.platform or "-"))


def made_of(far, data, name, title):
    """RETURN: CTestPlan, what the host 'name' operates of the plan 'data'
    (as JSON holds it); None, where it refuses -- said under 'title'."""
    try:
        _tree, plan = handed_of(".", far, plan_data.plan_of(data), name)
    except PlanNotHeld as refusal:
        print("    %s: REFUSED: %s" % (title, refusal))
        return None
    print("    %s: operated, %i of its %i node(s)"
          % (title, len(plan), len(data["nodes"])))
    return plan


def node_index(data, directory, name):
    """RETURN: int, where the node 'name' of 'directory' stands in the
    plan 'data'."""
    return next(index for index, node in enumerate(data["nodes"])
                if node["directory"] == directory
                and name in (node.get("role"),
                             "%s%s" % (node.get("file"),
                                       " %s" % node["choice"]
                                       if node.get("choice") else "")))


def with_alien(data):
    """RETURN: dict, the plan 'data' and, at its end, a case of 'two/TEST'
    that no tree of this page holds: 'test-zz.sh'."""
    like = data["nodes"][node_index(data, "two/TEST", "test-d.sh")]
    return dict(data, nodes=data["nodes"]
                            + [dict(like, file="test-zz.sh",
                                    rank=len(data["nodes"]))])


def without_node(data, index):
    """RETURN: dict, the plan 'data' without its node at 'index' and
    without the links that touch it."""
    node = data["nodes"][index]
    gone = [node["directory"], plan_data.plan_of(data).node_tuple[index]
                                        .name()]
    return dict(data,
                nodes=[other for other in data["nodes"] if other is not node],
                links=[link for link in data["links"]
                       if gone not in (link["source"], link["target"])])


def test_held():
    _near, tree_plan = world()
    name, _host, _case_tuple, order = tree_plan.host_part_tuple[0]
    wish, _rest = parse_wish([])
    far  = dataclasses.replace(wish, hosts=handed(name, order["provides"]))
    plan = plan_made_of(tree_plan.host_plan_of(name), E_RunStrategy.LINEAR)
    data = json.loads(json.dumps(plan_data.data_of(plan)))
    print("--- the plan of %s, made here: %i node(s), %i link(s)"
          % (name, len(data["nodes"]), len(data["links"])))
    made = made_of(far, data, name, "as it was made")
    print("        the handed plan, node for node and link for link: %s"
          % ("yes" if plan_data.data_of(made) == data else "NO"))

    #  ANOTHER ORDER THAN THE TREE'S: the two choices of 'test-c.sh' change
    #  their ranks.
    other = json.loads(json.dumps(data))
    p, q  = (node_index(other, "two/TEST", "test-c.sh %s" % choice)
             for choice in "pq")
    other["nodes"][p]["rank"], other["nodes"][q]["rank"] = \
        other["nodes"][q]["rank"], other["nodes"][p]["rank"]
    other["nodes"][p], other["nodes"][q] = other["nodes"][q], other["nodes"][p]
    made = made_of(far, other, name, "'test-c.sh q' ranked before 'p'")
    nodes_shown([node for node in made if node.directory == "two/TEST"])

    #  WHAT IS REFUSED.
    made_of(far, with_alien(data), name, "a case that the tree does not hold")
    made_of(far, without_node(data, node_index(data, "two/TEST", "on_entry")),
            name, "without the frame's entry of 'two/TEST'")
    moved = json.loads(json.dumps(data))
    moved["nodes"][node_index(moved, "one/TEST", "test-b.sh")]["platform"] \
        = "rig"
    made_of(far, moved, name, "'test-b.sh' placed on 'rig'")
    untied = dict(data, links=[link for link in data["links"]
                               if not ("test-b.sh" in link["target"]
                                       and "test-a.sh x" in link["source"])])
    print("        (the plan without the tie 'test-a.sh x' -> 'test-b.sh': "
          "%i link(s))" % len(untied["links"]))
    made_of(far, untied, name, "without that tie")

    #  THE HOST LACKS A TOOL THAT IT PROMISES: nothing of the plan is
    #  refused; it says its cases itself.
    os.environ["PATH"] = os.pathsep.join(
        word for word in os.environ["PATH"].split(os.pathsep)
        if "host-tools" not in word)
    made_of(far, data, name, "on a host without its tool 'far'")
    event_list = []
    tally = run_face.do(
        run_face.handed_request_of(dict(order, run={"jobs": 1}), name),
        sink=event_list.append, plan=plan_data.plan_of(data))
    print("        its run: exit %i" % run_face.exit_code_of(tally))
    count_db = {}
    for event in passing(event_list):
        word = "%s %s" % (event["kind"],
                          event.get("report") or event.get("failure") or "")
        count_db[word] = count_db.get(word, 0) + 1
    for word, count in sorted(count_db.items()):
        print("        %2i x %s" % (count, word.strip()))


def test_refused():
    near, tree_plan = world()
    name, _host, _case_tuple, order = tree_plan.host_part_tuple[0]
    plan = plan_made_of(tree_plan.host_plan_of(name), E_RunStrategy.LINEAR)
    data = json.loads(json.dumps(plan_data.data_of(plan)))
    for title, handed_plan in (("no plan at all", None),
                               ("nodes that are no nodes",
                                {"nodes": [{"kind": "TEST"}], "links": [],
                                 "exclusions": []}),
                               ("a plan of another tree", with_alien(data))):
        message_list = []
        code, refused = daemon.plan_run(
            dict(order, plan=handed_plan, run={"jobs": 1}), name,
            send=message_list.append)
        print("--- the daemon of %s is handed %s: exit %i, sent %i message(s)"
              % (name, title, code, len(message_list)))
        print("    %s" % refused)
    #  THE RUN, where the tree of r1 is another: it lacks 'test-d.sh'.
    os.remove(os.path.join(LEFT_LIST[0], name, "two", "TEST", "test-d.sh"))
    event_list = []
    tally = run_face.do(
        run_face.Request(wish=near, execution=run_face.Execution(
                             worker_max_n=1, strategy=E_RunStrategy.LINEAR)),
        sink=event_list.append)
    print("--- 'hwut.run ci.conf', the tree of %s without 'two/TEST/"
          "test-d.sh': exit %i" % (name, run_face.exit_code_of(tally)))
    #  THREE HOSTS RUN SIDE BY SIDE: what they said, sorted.
    line_list = []
    for event in passing(event_list):
        if event["kind"] == "platform-failed":
            line_list.append("NOTE: host '%s' %s (%s): %s"
                             % (event["name"], event["failure"],
                                event["step"], event["text"]))
        elif event["kind"] == "run-ended":
            line_list.append(line_of(event))
    for line in sorted(line_list): print("    %s" % line)


if __name__ == "__main__":
    before = os.getcwd()
    try:
        {"alike": test_alike, "held": test_held,
         "refused": test_refused}[sys.argv[1]]()
    finally:
        root = os.getcwd()
        os.chdir(before)
        if root != before: LEFT_LIST.append(root)
        for path in LEFT_LIST: remove_tree(path, ignore_errors=True)
    print("<hwut-end>")
