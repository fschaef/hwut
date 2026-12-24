"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE TOOLBOXES, AND WHERE A TOOL COMES FROM (spec/63 section 5).

    # HWUT_ROOT/setup.conf
    toolboxes { local: [ "iverilog", "libvterm" ]
                linux: [ "hwut-dev" ] }

A TOOLBOX IS A PROMISE: its tools are there. A tool that holds others
('hwut-dev') promises what it holds. Without 'toolboxes' the one named
'local' promises every tool of 'HWUT_ROOT/tools.conf' (H-24).

A SOURCE serves tools to a case: the host itself with the tools that a toolbox
names, or one tool that holds others. The sources stand in the order of the
toolboxes; in each, first the host, then the holders as they are listed.

    defined_of(root)              the toolboxes, and what the old form
                                  'platform:' still defines (boards, remote
                                  hosts: D-14)
    source_list_of(defined, ...)  the sources of the toolboxes taken
    taken_from(tools, sources)    which source serves which tool (H-38)
    absent_tuple_of(defined, ..)  the tools promised on this host whose probe
                                  does not answer
______________________________________________________________________________
"""
import ctypes.util
import functools
import os
import subprocess
from dataclasses import dataclass

from ...                         import platforms
from ....auxiliary               import command
from ....auxiliary.hwucon_facade import CValues
from ..exploration.tools_conf    import HERE, tool_db_of
from ..exploration.tree_explorer import ascended_spec
from .wish                       import LOCAL_PLATFORM

#  HOW LONG A PROBE MAY TAKE, that is a call.
PROBE_SEC = 120
#  A SHARED LIBRARY IN A PROBE: 'library:vterm' -- found by the system's
#  loader, or named by the variable 'HWUT_LIB<NAME>' ('HWUT_LIBVTERM').
LIBRARY_MARK = "library:"


@dataclass(frozen=True, slots=True)
class CSource:
    """One that serves tools to a case."""
    toolbox:  str                 # the toolbox it stands in
    name:     str                 # HERE: the host itself; else the tool that
                                  # holds the others
    tool_set: frozenset           # what it promises and does not lack
    whole_f:  bool = False        # a remote host: a case goes there whole or
                                  # not at all


def defined_of(root):
    """
    RETURN: tuple of (str, dict), name -> entry in the order of the
            definitions: per toolbox {'tools': all it promises,
            'source_tuple': ((source, (tool, ...)), ...)}; after them the
            entries of 'platform:' as read.
    """
    spec    = ascended_spec(root)[0]
    tool_db = tool_db_of(root)[0]
    box_tuple = spec.toolbox_tuple
    if box_tuple is None:
        box_tuple = ((LOCAL_PLATFORM, tuple(tool_db)),) if tool_db else ()
    return tuple((name, _entry_of(name_tuple, tool_db))
                 for name, name_tuple in box_tuple) \
           + tuple(spec.platform_tuple or ())


def _entry_of(name_tuple, tool_db):
    """RETURN: dict, the entry of the toolbox that names the tools
    'name_tuple', as 'defined_of' says."""
    source_list = []
    here = tuple(name for name in name_tuple
                 if name not in tool_db or not tool_db[name].held_tuple)
    if here: source_list.append((HERE, here))
    source_list += [(name, tuple(held.name
                                 for held in tool_db[name].held_tuple))
                    for name in name_tuple
                    if name in tool_db and tool_db[name].held_tuple]
    return {"tools": tuple(dict.fromkeys(tool for _, tool_tuple in source_list
                                         for tool in tool_tuple)),
            "source_tuple": tuple(source_list)}


def source_list_of(defined, taken_set, absent_set=frozenset(), here=HERE,
                   silent_set=frozenset()):
    """
    RETURN: list of CSource, the sources of the entries of 'defined' whose
            name is in 'taken_set', in their order. 'absent_set' are the
            tools that this host lacks: no source of this host has them;
            'here' as in 'absent_tuple_of'. 'silent_set' is of (tool, source):
            what did not answer in a source that was launched (H-42).
    """
    source_list = []
    for name, spec in defined:
        if name not in taken_set: continue
        remote_f = platforms.host_f(spec)
        for source, tool_tuple in spec.get(
                "source_tuple", ((name, tuple(spec.get("tools", ()))),)):
            here_f = source in (HERE, here) \
                     or not (remote_f or "source_tuple" in spec)
            source_list.append(CSource(
                name, source,
                frozenset(tool for tool in tool_tuple
                          if (tool, source) not in silent_set
                          and not (here_f and tool in absent_set)),
                remote_f))
    return source_list


def taken_from(tool_iterable, source_list):
    """
    RETURN: list of (str, CSource), every tool of 'tool_iterable' once, in
            its order, and the source that serves it; None: none has it.

    AS MUCH AS POSSIBLE OUT OF ONE CAST (H-38): the first source that has all
    of them; else the one that has the most, the first among equals, and the
    rest from the others by the same rule.
    """
    tool_tuple = tuple(dict.fromkeys(tool_iterable))
    source_db, rest = {}, set(tool_tuple)
    found = next((s for s in source_list if rest <= s.tool_set), None)
    part_list = [found] if found is not None \
                else [s for s in source_list if not s.whole_f]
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
            'defined' promises ON THIS HOST and whose probe does not answer,
            with what the probe misses. 'here' is the entry that is this
            host where a remote host serves its part, HERE else.

    Each is probed as 'tools.conf' defines it, once per process and root.
    """
    tool_list = []
    for name, spec in defined:
        for source, tool_tuple in spec.get("source_tuple", ()):
            if source == HERE: tool_list += tool_tuple
        if name == here or spec.get("kind") == platforms.Board.KIND:
            if "source_tuple" not in spec: tool_list += spec.get("tools", ())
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
    if call is None:
        return tuple(name for name in program_tuple
                     if _place_of(name, root) is None)
    return () if answers_f(call, root, CValues(root=root, directory=root)) \
           else (call,)


def answers_f(line, root, values):
    """RETURN: bool, True where the probe 'line' (of a '$( )') ends with exit
    0 within its time, run in the project's 'root'."""
    try:
        return command.run(line, root, timeout=PROBE_SEC,
                           values=values).returncode == 0
    except (command.CommandRefused, subprocess.TimeoutExpired, OSError):
        return False


def _place_of(name, root):
    """RETURN: str, where the program or the 'library:<x>' 'name' stands, a
    program found as a call of it would be; None, where it is not found."""
    if not name.startswith(LIBRARY_MARK):
        return command.resolve(name, root)
    library = name[len(LIBRARY_MARK):]
    return os.environ.get("HWUT_LIB" + library.upper()) \
           or ctypes.util.find_library(library)
