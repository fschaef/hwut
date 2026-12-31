"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE TOOLBOXES, AND WHO PROVIDES WHAT (intend/85 laws 23 to 26).

A TOOLBOX is a place: 'local', this machine, or a place of
'HWUT_ROOT/toolbox.conf' under its path. A TOOL IS NAMED BY ITS PATH, and the
path says the toolbox: nothing is searched, nothing is chosen (laws 6, 20).

WHICH HOST: one that provides EVERY tool a case needs. Without a hosts file
'local' provides all; with one ('exploration/hosts_conf.py') a host provides
the tools that it says, and the first in the file is preferred. A CASE THAT
NEEDS NO TOOL runs on 'local'; among runners that no file names, on any of them
('CHosts.toolless_tuple').

    defined_of(root, hosts, out)  the toolboxes, each tool with its hosts
    box_of(tool, defined)         the toolbox that a tool is in
    box_tuple_of(tools, defined)  those that several are in
    host_tuple_of(tools, defined) the hosts that provide them all
    taken_out_f(tools, defined)   they would, and each is taken out
    absent_tuple_of(defined, ..)  the tools of this machine that it provides
                                  and whose probe does not answer
______________________________________________________________________________
"""
import functools
import os

from ...                         import platforms
from ....auxiliary.hwucon_facade import CValues
from ..exploration.tools_conf    import HERE, tool_db_of
from .wish                       import LOCAL_PLATFORM


def defined_of(root, hosts=None, out_host_set=frozenset()):
    """
    RETURN: tuple of (str, dict), name -> entry in the order of the
            definitions: per toolbox
              'tools'         tuple of str, the path of each tool in it
              'host_db'       path -> tuple of str, the hosts that provide the
                              tool, in the order of the CHosts 'hosts';
                              'local' alone, where none is given; empty, where
                              no host does: WHAT NO HOST PROVIDES, NO HOST HAS
                              (intend/85, law 26)
              'out_host_set'  'out_host_set', the hosts that take no part
              'toolless_tuple'  tuple of str, the hosts that may take a case
                              that needs no tool; 'local' alone, where no
                              'hosts' is given
    """
    tree = tool_db_of(root)[0]
    toolless_tuple = (LOCAL_PLATFORM,) if hosts is None \
                     else hosts.toolless_tuple
    def entry_of(tool_tuple):
        """RETURN: dict, the entry of the toolbox that holds 'tool_tuple'."""
        return {"tools":        tool_tuple,
                "host_db":      {tool: (LOCAL_PLATFORM,) if hosts is None
                                       else hosts.provider_tuple(tool)
                                 for tool in tool_tuple},
                "out_host_set": frozenset(out_host_set),
                "toolless_tuple": toolless_tuple}
    return tuple((name, entry_of(name_tuple if name == HERE else
                                 tuple(held.name for held
                                       in tree[name].held_tuple)))
                 for name, name_tuple in tree.box_tuple())


def box_of(tool, defined):
    """RETURN: str, the name of the toolbox that the tool 'tool' is in;
    None, where none has it."""
    return next((name for name, spec in defined if tool in spec["tools"]),
                None)


def box_tuple_of(tool_iterable, defined):
    """RETURN: tuple of str, the toolboxes that the tools 'tool_iterable' are
    in, in the order of the definitions; empty, where there is no tool."""
    tool_set = set(tool_iterable)
    return tuple(name for name, spec in defined
                 if tool_set & set(spec["tools"]))


def _provider_tuple(tool_iterable, defined):
    """RETURN: tuple of str, the hosts that provide every tool of
    'tool_iterable', in the order of the hosts file, those taken out among
    them; where there is no tool, those that take a case without one:
    'local', or every runner."""
    list_db = {tool: name_tuple for _, spec in defined
               for tool, name_tuple in spec["host_db"].items()}
    first, *rest = [list_db.get(tool, ()) for tool in tool_iterable] \
                   or [_toolless_tuple(defined)]
    return tuple(name for name in first
                 if all(name in name_tuple for name_tuple in rest))


def host_tuple_of(tool_iterable, defined):
    """RETURN: tuple of str, the hosts that may take a case which needs the
    tools 'tool_iterable': each provides them all and takes part; in the order
    of the hosts file. For a case that needs none: 'local', or every runner,
    those that take part."""
    out_set = _out_host_set(defined)
    return tuple(name for name in _provider_tuple(tool_iterable, defined)
                 if name not in out_set)


def taken_out_f(tool_iterable, defined):
    """RETURN: bool, True where hosts provide the tools 'tool_iterable', and
    every one of them is taken out ('--exclude-host'): who needs them is
    outside the wish. False, where nobody provides them: that is no wish."""
    name_tuple = _provider_tuple(tool_iterable, defined)
    return bool(name_tuple) and set(name_tuple) <= _out_host_set(defined)


def _toolless_tuple(defined):
    """RETURN: tuple of str, the hosts that may take a case that needs no
    tool."""
    return next((spec["toolless_tuple"] for _, spec in defined),
                (LOCAL_PLATFORM,))


def _out_host_set(defined):
    """RETURN: frozenset of str, the hosts that take no part."""
    return next((spec["out_host_set"] for _, spec in defined), frozenset())


def absent_tuple_of(defined, root, here):
    """
    RETURN: tuple of (str, tuple of str), every tool of the machine
            itself that 'here' -- the host this process stands on -- provides
            by 'defined', and whose probe does not answer, with what the
            probe misses.

    Each is probed as 'toolbox.conf' defines it, once per process and root.
    """
    found_list = [(tool, lacking_of(tool, root))
                  for tool, name_tuple in dict(defined)[HERE]["host_db"].items()
                  if here in name_tuple]
    return tuple((tool, lacking) for tool, lacking in found_list if lacking)


def lacking_of(name, root):
    """
    RETURN: tuple of str, what the probe of the tool 'name' of the top level
            of 'toolbox.conf' does not find on this host: programs, libraries,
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
