"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE TOOLBOXES, AND WHERE A TOOL COMES FROM (spec/63 section 5).

    # HWUT_ROOT/setup.conf
    toolboxes { local: [ "iverilog", "libvterm" ]
                linux: [ "hwut-dev" ] }

A TOOLBOX IS A PROMISE: its tools are there. A tool that holds others
('hwut-dev') promises what it holds. Without 'toolboxes' the one named
'local' promises every tool of 'HWUT_ROOT/tools.conf' (H-24). Where
'HWUT_ROOT/toolbox.conf' stands, the toolboxes are read out of it: 'local', the
tools of this machine, and one per place, under its path (intend/85).

A SOURCE serves tools to a case: the host itself with the tools that a toolbox
names, or one tool that holds others. The sources stand in the order of the
toolboxes; in each, first the host, then the holders as they are listed.

EVERY TOOLBOX IS ON ONE HOST: 'local', unless a hosts file sends it
('exploration/hosts_conf.py').

ONE TOOLBOX SERVES A CASE (ruled 2026-12-26, 21:00: "a test case must be,
obviously be servable by a single toolbox"; intend/80 F-3). All its tools are
taken from the sources of one toolbox -- so from one host. A case whose tools
no single toolbox promises is a fault of the configuration ('lack_tuple_of').

    defined_of(root, hosts)       the toolboxes, each with its host
    host_of(defined, name)        the host that a toolbox is on
    source_list_of(defined, ...)  the sources of the toolboxes taken
    box_of(tools, defined, ...)   the one toolbox that serves a case
    lack_tuple_of(tools, defined) where none does: what each toolbox lacks
    taken_from(tools, sources)    which source serves which tool (H-38)
    absent_tuple_of(defined, ..)  the tools promised on this host whose probe
                                  does not answer
______________________________________________________________________________
"""
import functools
import os
from dataclasses import dataclass

from ...                         import platforms
from ....auxiliary.hwucon_facade import CValues
from ..exploration.toolbox_conf  import CToolTree
from ..exploration.tools_conf    import HERE, tool_db_of
from ..exploration.tree_explorer import ascended_spec
from .wish                       import LOCAL_PLATFORM


@dataclass(frozen=True, slots=True)
class CSource:
    """One that serves tools to a case."""
    toolbox:  str                 # the toolbox it stands in
    name:     str                 # HERE: the host itself; else the tool that
                                  # holds the others
    tool_set: frozenset           # what it promises and does not lack
    host:     str = LOCAL_PLATFORM    # the host that the toolbox is on


def defined_of(root, hosts=None):
    """
    RETURN: tuple of (str, dict), name -> entry in the order of the
            definitions: per toolbox {'tools': all it promises,
            'source_tuple': ((source, (tool, ...)), ...),
            'host': the host it is on -- as the CHosts 'hosts' says; 'local',
            where none is given --, 'provided': False, where 'hosts' is
            given and no host of it provides the toolbox: WHAT NO HOST
            PROVIDES, NO HOST HAS (intend/85, law 26) -- it is promised, and
            no source of it has a tool}. The toolbox 'local' that 'hosts' sends
            stands there also where the project defines none: with it go the
            cases that need no tool.
    """
    spec    = ascended_spec(root)[0]
    tool_db = tool_db_of(root)[0]
    box_tuple = spec.toolbox_tuple
    if isinstance(tool_db, CToolTree):
        #  'toolbox.conf' SAYS IT ITSELF (intend/85 law 17): this machine, and
        #  each place of its own.
        box_tuple = tool_db.box_tuple()
    elif box_tuple is None:
        box_tuple = ((LOCAL_PLATFORM, tuple(tool_db)),) if tool_db else ()
    if hosts is not None \
       and hosts.host_of(LOCAL_PLATFORM) not in (None, LOCAL_PLATFORM) \
       and LOCAL_PLATFORM not in dict(box_tuple):
        box_tuple = tuple(box_tuple) + ((LOCAL_PLATFORM, ()),)
    return tuple((name, dict(_entry_of(name_tuple, tool_db,
                                       LOCAL_PLATFORM if hosts is None
                                       else hosts.host_of(name)
                                            or LOCAL_PLATFORM),
                             provided=hosts is None
                                      or hosts.host_of(name) is not None))
                 for name, name_tuple in box_tuple)


def host_of(defined, name):
    """RETURN: str, the host that the toolbox 'name' of 'defined' is on;
    'local', where it is not defined."""
    return dict(defined).get(name, {}).get("host", LOCAL_PLATFORM)


def _entry_of(name_tuple, tool_db, host):
    """RETURN: dict, the entry of the toolbox on 'host' that names the tools
    'name_tuple', as 'defined_of' says."""
    source_list = []
    holder_f    = lambda name: name in tool_db \
                               and (tool_db[name].namespace_f
                                    or bool(tool_db[name].held_tuple))
    here = tuple(name for name in name_tuple if not holder_f(name))
    if here: source_list.append((HERE, here))
    source_list += [(name, tuple(held.name
                                 for held in tool_db[name].held_tuple))
                    for name in name_tuple if holder_f(name)]
    return {"tools": tuple(dict.fromkeys(tool for _, tool_tuple in source_list
                                         for tool in tool_tuple)),
            "source_tuple": tuple(source_list),
            "host": host}


def source_list_of(defined, taken_set, absent_db=None,
                   silent_set=frozenset()):
    """
    RETURN: list of CSource, the sources of the entries of 'defined' whose
            name is in 'taken_set', in their order. 'absent_db' is host ->
            the tools that it lacks: no source of the host itself has them.
            'silent_set' is of (tool, source): what did not answer in a source
            that was launched (H-42). A toolbox that no host provides has
            its sources, and none of them a tool.
    """
    absent_db = absent_db or {}
    return [CSource(name, source,
                    frozenset(tool for tool in tool_tuple
                              if spec.get("provided", True)
                              and (tool, source) not in silent_set
                              and not (source == HERE and tool in
                                       absent_db.get(spec["host"], ()))),
                    spec["host"])
            for name, spec in defined if name in taken_set
            for source, tool_tuple in spec["source_tuple"]]


def box_of(tool_iterable, defined, source_list):
    """
    RETURN: str, the name of the ONE toolbox that serves a case which needs
            the tools 'tool_iterable': of the entries of 'defined' that
            promise them all, in their order, the first whose sources of
            'source_list' -- those of the toolboxes taken -- have them all;
            where none has, the first of them that is taken; where none is
            taken, the first;
            None, where no toolbox promises them all.
    """
    tool_set  = set(tool_iterable)
    name_list = [name for name, spec in defined
                 if tool_set <= set(spec.get("tools", ()))]
    taken_db  = {}
    for source in source_list:
        taken_db.setdefault(source.toolbox, set()).update(source.tool_set)
    for good_f in (lambda name: tool_set <= taken_db.get(name, set()),
                   lambda name: name in taken_db,
                   lambda name: True):
        name = next((name for name in name_list if good_f(name)), None)
        if name is not None: return name
    return None


def lack_tuple_of(tool_iterable, defined):
    """
    RETURN: tuple of (str, tuple of str), per toolbox of 'defined' that
            promises one of the tools 'tool_iterable' at least, in the order
            of the definitions: its name, and the tools of them that it does
            not promise. What a refusal says where no toolbox serves a case.
    """
    tool_tuple = tuple(dict.fromkeys(tool_iterable))
    return tuple((name, tuple(tool for tool in tool_tuple
                              if tool not in spec.get("tools", ())))
                 for name, spec in defined
                 if set(tool_tuple) & set(spec.get("tools", ())))


def taken_from(tool_iterable, source_list):
    """
    RETURN: list of (str, CSource), every tool of 'tool_iterable' once, in
            its order, and the source that serves it; None: none has it. All
            on ONE HOST, where one has them all; on several, where none has.
            For a case, 'source_list' is of ONE toolbox: the one that serves
            it ('box_of').

    AS MUCH AS POSSIBLE OUT OF ONE CAST (H-38): the first source that has all
    of them; else, of the first host that has them all, the source that has
    the most, the first among equals, and the rest from the others by the same
    rule.
    """
    tool_tuple = tuple(dict.fromkeys(tool_iterable))
    whole      = next((s for s in source_list
                       if set(tool_tuple) <= s.tool_set), None)
    if whole is not None: return [(tool, whole) for tool in tool_tuple]
    for host in dict.fromkeys(s.host for s in source_list):
        found = _by_most(tool_tuple, [s for s in source_list if s.host == host])
        if all(source is not None for _, source in found): return found
    return _by_most(tool_tuple, source_list)


def _by_most(tool_tuple, part_list):
    """RETURN: list of (str, CSource), as 'taken_from': out of the sources
    'part_list' the one that has the most of 'tool_tuple', then the next."""
    source_db, rest = {}, set(tool_tuple)
    while rest and part_list:
        #  'max' answers the first of equals.
        best = max(part_list, key=lambda s: len(rest & s.tool_set))
        if not rest & best.tool_set: break
        source_db.update((tool, best) for tool in rest & best.tool_set)
        rest -= best.tool_set
    return [(tool, source_db.get(tool)) for tool in tool_tuple]


def absent_tuple_of(defined, root, here):
    """
    RETURN: tuple of (str, tuple of str), every tool that an entry of
            'defined' promises on the host 'here', the one this process stands
            on, and whose probe does not answer, with what the probe misses.

    Each is probed as 'tools.conf' defines it, once per process and root.
    """
    tool_list = [tool for _, spec in defined
                 if spec["host"] == here and spec.get("provided", True)
                 for source, tool_tuple in spec["source_tuple"]
                 if source == HERE for tool in tool_tuple]
    found_list = [(tool, lacking_of(tool, root))
                  for tool in dict.fromkeys(tool_list)]
    return tuple((tool, lacking) for tool, lacking in found_list if lacking)


def lacking_of(name, root):
    """
    RETURN: tuple of str, what the probe of the tool 'name' of the top level
            of 'tools.conf' does not find on this host: programs, libraries,
            or the call that does not end with 0; empty where it answers, and
            where nobody defines the tool.
    """
    tool = tool_db_of(root)[0].get(name)
    if tool is None: return ()
    call = None if tool.probe_call is None else tool.probe_call.raw
    return _lacking(root, tool.program_tuple, call,
                    os.environ.get("PATH", ""))


@functools.lru_cache(maxsize=None)
def _lacking(root, program_tuple, call, _path):
    """RETURN: tuple of str, as 'lacking_of'; '_path' is the PATH it is
    remembered for."""
    return platforms.lacking_on(platforms.LocalHost(root), program_tuple, call,
                                CValues(root=root, directory=root))
