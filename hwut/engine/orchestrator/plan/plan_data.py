"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE PLAN AS DATA AND BACK (intend/82 H-1; Frank-Rene, 2026-12-27,
         22:40: "for remote, there are proxies that pass the plans from here
         to there"). A 'CTestPlan' ('form.py') written as what JSON holds,
         and read back to an equal plan:

    {"nodes":      [<node>, ...],        in the plan's own order
     "links":      [{"kind", "source", "target"}, ...],
     "exclusions": [{"member_tuple", "directory"}, ...]}

    <node>   every field of 'CTask' under its own name, but 'payload';
             'kind' and 'provenance' by the name of their value; a tuple
             as a list.
    a key    of a node, as a link names it: the node's name, or
             [directory, name] in the run plan.

WHAT DOES NOT TRAVEL: 'payload' -- the constructor's own object, which the
form never reads and nobody else does (measured: P-1 of intend/82) -- and
'cycle_link_tuple', which stands beside a plan and is dispatched by nobody.

'plan_of' LAYS THE DATA INTO A PLAN BY hwut's OWN CONSTRUCTORS ('CTask.test',
'build', 'deploy', 'frame', 'step', 'phony'), node by node, and holds each
node to what it was read from: a field that the node's kind does not carry
is a fault, it is not dropped. No name of a class is read from the data and
nothing of it is run (spec/63 R-1: "Nothing that is read may execute."). What
is no plan raises ValueError with what is wrong and where -- a key missing,
one too many, a value of another type, a kind that is none of this hwut's, a
plan that the laws of 'CTestPlan' refuse: data coming back is untrusted
(U-32).

THE ORDER OF THE NODES IS THE PLAN'S, and so is the rank that each carries:
neither is made anew by reading (intend/82 o-7, 2026-12-27: "(a) of course").
______________________________________________________________________________
"""
import os
from dataclasses import fields, replace

from ...protocol.data_form import fault_of_keys
from .form import (CExclusionSet, CPlanLink, CTask, CTestPlan, E_LinkKind,
                   E_Provenance, E_TaskKind, PLATFORM_STEP_KIND_SET)

_ABSENT = type(None)
#  THE KEYS OF A NODE, each with the types its value may have: the fields of
#  'CTask' but 'payload' ('test-plan_data.py form' holds the two together).
_NODE_DB = {"kind":       (str,),
            "file":       (str, _ABSENT),
            "choice":     (str, _ABSENT),
            "action":     (str, _ABSENT),
            "misdep_f":   (bool,),
            "provenance": (str,),
            "implied_by": (str, _ABSENT),
            "living_f":   (bool,),
            "directory":  (str, _ABSENT),
            "role":       (str, _ABSENT),
            "command":    (str, list, _ABSENT),
            "rank":       (int, _ABSENT),
            "platform":   (str, _ABSENT),
            "instance":   (int, _ABSENT),
            "unit_tuple": (list,)}
_LINK_DB      = {"kind": (str,), "source": (str, list), "target": (str, list)}
_EXCLUSION_DB = {"member_tuple": (list,), "directory": (str, _ABSENT)}
_PLAN_DB      = {"nodes": (list,), "links": (list,), "exclusions": (list,)}

_NOT_SENT_SET = frozenset(("payload",))


def data_of(plan):
    """
    RETURN: dict, the CTestPlan 'plan' as data: what 'json.dumps' takes,
            and what 'plan_of' reads back to a plan of equal nodes, links
            and exclusion sets, in their order.
    """
    return {"nodes":      [_node_data(node) for node in plan],
            "links":      [{"kind":   link.kind.name,
                            "source": _plain(link.source),
                            "target": _plain(link.target)}
                           for link in plan.link_tuple],
            "exclusions": [{"member_tuple": list(exclusion.member_tuple),
                            "directory":    exclusion.directory}
                           for exclusion in plan.exclusion_tuple]}


def plan_of(data):
    """
    RETURN: CTestPlan, the plan that 'data' says -- every node made by the
            constructor of its kind, in the order and with the rank that
            the data gives it.

    Raises ValueError, saying what is wrong and where, if 'data' is no plan
    of this form ('fault_of') or one that the laws of 'CTestPlan' refuse.
    """
    fault = fault_of(data)
    if fault is not None: raise ValueError(fault)
    try:
        return CTestPlan(
            [_node_of(each) for each in data["nodes"]],
            [CPlanLink(E_LinkKind[each["kind"]], _unlisted(each["source"]),
                       _unlisted(each["target"])) for each in data["links"]],
            [CExclusionSet(tuple(each["member_tuple"]), each["directory"])
             for each in data["exclusions"]])
    except AssertionError as error:
        raise ValueError("a law of the plan is broken: %s" % error) from error


def case_tuple_of(plan):
    """RETURN: tuple of (str, str), the cases of the CTestPlan 'plan', in its
    order: the test below the root of the run, and its choice -- as a run
    names the cases of a part of it."""
    #  A NAME, NOT A PLACE: '/' on every system ('normpath' answers in the
    #  system's spelling; measured on Windows: 'one\\TEST\\test-a.sh' in a
    #  plan's part, which no report written elsewhere names so).
    return tuple((os.path.normpath(os.path.join(node.directory, node.file))
                         .replace(os.sep, "/"),
                  node.choice)
                 for node in plan if node.kind is E_TaskKind.TEST)


def fault_of(data):
    """
    RETURN: None, if 'data' has the form of a plan: its keys, the types of
                  their values, kinds that this hwut knows, and every node
                  as the constructor of its kind makes it;
            str,  else: what is wrong, one line, with the place
                  ('nodes[3]', 'links[0]').

    The laws that hold a plan TOGETHER -- a link that names no node, a
    cycle, two nodes of one key -- are 'CTestPlan's own and asked by
    'plan_of'.
    """
    if not isinstance(data, dict): return "it is no object"
    fault = fault_of_keys(data, _PLAN_DB, "a plan")
    if fault is not None: return fault
    for key, fault_of_each in (("nodes",      _fault_of_node),
                               ("links",      _fault_of_link),
                               ("exclusions", _fault_of_exclusion)):
        for index, each in enumerate(data[key]):
            fault = "it is no object" if not isinstance(each, dict) \
                    else fault_of_each(each)
            if fault is not None: return "%s[%i]: %s" % (key, index, fault)
    return None


def _node_data(node):
    """RETURN: dict, the CTask 'node' as data: its fields but 'payload'."""
    return {field.name: _plain(getattr(node, field.name))
            for field in fields(node) if field.name not in _NOT_SENT_SET}


def _plain(value):
    """RETURN: 'value' as JSON holds it -- the name of an enum's value, a
    list for a tuple, anything else as it is."""
    if isinstance(value, (E_TaskKind, E_Provenance, E_LinkKind)):
        return value.name
    if isinstance(value, tuple): return list(value)
    return value


def _unlisted(value):
    """RETURN: tuple, for a list -- a node's key (directory, name) as a link
    holds it, the words of a command; 'value' as it is, else."""
    return tuple(value) if isinstance(value, list) else value


def _node_of(data):
    """
    RETURN: CTask, the node that 'data' says, made by the constructor of its
            kind, then given its directory and its rank as the run plan
            gives them.

    Raises AssertionError where the constructor refuses it. 'data' has the
    keys and types of '_NODE_DB' and a kind of this hwut.
    """
    kind = E_TaskKind[data["kind"]]
    if kind is E_TaskKind.TEST:
        node = CTask.test(data["file"], data["choice"], data["misdep_f"],
                          E_Provenance[data["provenance"]],
                          data["implied_by"], None, data["living_f"],
                          data["platform"], data["unit_tuple"])
    elif kind is E_TaskKind.BUILD:  node = CTask.build(data["action"])
    elif kind is E_TaskKind.DEPLOY: node = CTask.deploy(data["file"])
    elif kind is E_TaskKind.PHONY:  node = CTask.phony(data["action"])
    elif kind is E_TaskKind.FRAME:
        node = CTask.frame(data["directory"], data["role"],
                           _unlisted(data["command"]), data["unit_tuple"])
    else:
        node = CTask.step(kind, data["platform"], data["instance"])
    #  A STEP AND THE GATE SERVE THE TREE: no directory is theirs.
    if kind in PLATFORM_STEP_KIND_SET: return replace(node, rank=data["rank"])
    return replace(node, directory=data["directory"], rank=data["rank"])


def _fault_of_node(data):
    """RETURN: None, if the object 'data' is a node of this form; str, else:
    what is wrong."""
    fault = fault_of_keys(data, _NODE_DB, "a node")
    if fault is not None: return fault
    if data["kind"] not in E_TaskKind.__members__:
        return "'%s' is no kind of a node" % data["kind"]
    if data["provenance"] not in E_Provenance.__members__:
        return "'%s' is no provenance" % data["provenance"]
    if not _names_f(data["unit_tuple"]):
        return "'unit_tuple' holds what is no name"
    if isinstance(data["command"], list) and not _names_f(data["command"]):
        return "'command' holds what is no word"
    try:
        made = _node_data(_node_of(data))
    except AssertionError as error:
        return str(error)
    for key in _NODE_DB:
        if made[key] != data[key]:
            return "a %s node carries no '%s'" % (data["kind"], key)
    return None


def _fault_of_link(data):
    """RETURN: None, if the object 'data' is a link of this form; str, else:
    what is wrong."""
    fault = fault_of_keys(data, _LINK_DB, "a link")
    if fault is not None: return fault
    if data["kind"] not in E_LinkKind.__members__:
        return "'%s' is no kind of a link" % data["kind"]
    for end in ("source", "target"):
        key = data[end]
        if isinstance(key, list) and (len(key) != 2 or not _names_f(key)):
            return "'%s' is no key of a node: a name, or [directory, name]" \
                   % end
    return None


def _fault_of_exclusion(data):
    """RETURN: None, if the object 'data' is an exclusion set of this form;
    str, else: what is wrong."""
    fault = fault_of_keys(data, _EXCLUSION_DB, "an exclusion set")
    if fault is not None: return fault
    if not _names_f(data["member_tuple"]):
        return "'member_tuple' holds what is no name"
    return None


def _names_f(value_list):
    """RETURN: bool, True if every member of 'value_list' is a str."""
    return all(isinstance(value, str) for value in value_list)
