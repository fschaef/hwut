"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHICH VARIABLE OF hwut HOLDS WHERE, and the refusal of every other
         (spec/63 section 2; D-4, D-5). An unknown '%{<name>}' is refused
         where the configuration is read, not when a test runs.

    written          is                              holds in
    %{choice}        the choice                      execute
    %{call.<tool>}   the words that start the tool   execute, interpreter,
    %{probe.<tool>}  the words that ask for it       a directory's handlers,
                                                     a target ('hwut.execute')
    %{root}          the project's root              tools.conf
    %{directory}     where the case runs             tools.conf: call, probe
    %{run}           a word of this run              tools.conf
    in the scripts of a host ('hosts_conf.py'): %{root}, %{run},
    %{revision}, %{script.<file>}

    unknown_text(key, text)   the refusal of a name that 'key' does not know
    case_fault_text(...)      '%{choice}' without choices; '%{call.<tool>}'
                              of a tool the case does not state, or that
                              nobody defines with a call
    prefix_fault_text(...)    a tool that cannot be an 'interpreter'
    called(name)              the tool whose call a variable stands for

A TOOL CALL, '%( dev.gcc -c a.c )', stands where a '%{call.<tool>}' may: once
read, its first word is '%{toolbox.dev.gcc}' ('hwucon_facade.call_line').
______________________________________________________________________________
"""
from ....auxiliary.command       import CommandRefused, word_list
from ....auxiliary.hwucon_facade import (HWUT_WORD_TUPLE, argument_fault_text,
                                         argument_tuple, call_text)
from .toolbox_tree               import CToolTree

_CASE_TUPLE = ("call.<tool>", "probe.<tool>")
NAME_DB = {
    "execute":        ("choice",) + _CASE_TUPLE,
    "interpreter":    _CASE_TUPLE,
    "on_entry":       _CASE_TUPLE,   "on_exit":       _CASE_TUPLE,
    "on_before_test": _CASE_TUPLE,   "on_after_test": _CASE_TUPLE,
    "target":         _CASE_TUPLE,   # every 'target.<name>', and '--default'
    #  of 'tools.conf'
    "call":           HWUT_WORD_TUPLE,
    "probe":          HWUT_WORD_TUPLE,
    "setup":          ("root", "run"),   "launch":   ("root", "run"),
    "shutdown":       ("root", "run"),   "teardown": ("root", "run"),
    "alive":          ("root", "run"),
}


#  WHAT THE SCRIPTS OF A HOST KNOW ('hosts_conf.py').
_HOST_TUPLE  = ("revision", "root", "run", "script.<file>")
HOST_NAME_DB = {"setup": _HOST_TUPLE, "launch": _HOST_TUPLE,
                "shutdown": _HOST_TUPLE, "teardown": _HOST_TUPLE}
_KIND_DB     = {"call": "call.<tool>", "probe": "probe.<tool>",
                "script": "script.<file>"}


def called(name):
    """
    RETURN: str,  the tool whose call the variable 'name' stands for:
                  'call.gcc' -> 'gcc'; the path of the tool that a tool call
                  names, 'toolbox.dev.gcc' -> 'dev.gcc';
            None, where it stands for no call.
    """
    kind, _dot, rest = name.partition(".")
    return rest or None if kind in ("call", "toolbox") else None


def path_of(name):
    """RETURN: str, the path of the tool that the variable 'name' of a tool
    call names; None, where it is another variable."""
    kind, _dot, rest = name.partition(".")
    return rest or None if kind == "toolbox" else None


def _spelling_of(name):
    """RETURN: str, 'name' as the tables above spell its kind:
    'call.gcc' -> 'call.<tool>'; 'name' itself, where it is of none."""
    kind, dot, rest = name.partition(".")
    return _KIND_DB.get(kind, name) if dot and rest else name


def unknown_text(key, text, name_db=None):
    """
    RETURN: str, the refusal of the first '%{<name>}' in the CText 'text'
                 that is no variable of 'key', naming those that are;
            None, where every one is. 'name_db', key -> the variables it
            knows; NAME_DB, where none is given.
    """
    name_tuple = (name_db or NAME_DB).get(key, ())
    for name, closed_f in text.name_tuple():
        if not closed_f:
            return "'%%{%s' of '%s' is not closed: write '%%{%s}'" \
                   % (name, key, name or "<name>")
        if _spelling_of(name) in name_tuple: continue
        if path_of(name) is not None and "call.<tool>" in name_tuple:
            return "'%%{%s}' is no variable: a tool is called => " \
                   "'%%( %s <argument>... )'" % (name, path_of(name))
        return "'%%{%s}' is no variable of '%s' => %s" \
               % (name, key,
                  ", ".join("%%{%s}" % each for each in name_tuple)
                  or "it knows none but '%'")
    return None


def case_fault_text(text, choice_f, stated_set, tool_db):
    """
    RETURN: str, why the CText 'text' of a case cannot be filled: it names
                 '%{choice}' and the test has none ('choice_f' False), or a
                 tool that is not in 'stated_set', the tools the case
                 states, or one 'tool_db' (name -> CTool) defines without a
                 call, or without a probe that is a call; or it is a tool call
                 that the toolbox does not know or that has not the arguments
                 of its tool;
            None, where it can.
    """
    for name, _closed_f in text.name_tuple():
        if name == "choice":
            if choice_f: continue
            return "'%{choice}' stands in a test without choices"
        path = path_of(name)
        if path is not None:
            said = _path_fault_text(path, text.raw, tool_db)
            if said is not None: return "'%s': %s" % (call_text(text.raw),
                                                      said)
            continue
        kind, _dot, tool = name.partition(".")
        said = _tool_fault_text(kind, tool, stated_set, tool_db)
        if said is not None: return "'%%{%s}': %s" % (name, said)
    return None


def _path_fault_text(path, line, tool_db):
    """RETURN: str, why the command line 'line' cannot call the tool 'path':
    nothing stands there, it has no call, it takes other arguments; None,
    where it can."""
    if not isinstance(tool_db, CToolTree):
        return "a tool call names a path in 'HWUT_ROOT/toolbox.conf', and " \
               "the file does not stand"
    said = tool_db.fault_text(path)
    if said is not None: return said
    call = tool_db.tool(path).call
    if call is None:
        return "'%s' has no call: it is asked for => 'tools: [ \"%s\" ]'" \
               % (path, path)
    try:                   given = word_list(line)[1:]
    except CommandRefused: return None       # said where the call is read
    return argument_fault_text(path, argument_tuple(call.raw), given)


def prefix_fault_text(text, tool_db):
    """
    RETURN: str, why the CText 'text' cannot be the 'interpreter' of a
                 language: it calls a tool that names its arguments, and hwut
                 puts the file and the choice behind it;
            None, where it can.
    """
    for name, _closed_f in text.name_tuple():
        tool = tool_db.tool(path_of(name)) \
               if path_of(name) and isinstance(tool_db, CToolTree) else None
        if tool is None or tool.call is None: continue
        name_tuple = argument_tuple(tool.call.raw)
        if name_tuple:
            return "'%s' names its arguments, %s, and hwut writes the file " \
                   "and the choice behind an interpreter => state the test's " \
                   "'execute: \"%%( %s <argument>... )\"'" \
                   % (tool.name, ", ".join(name_tuple), tool.name)
    return None


def _tool_fault_text(kind, tool, stated_set, tool_db):
    """RETURN: str, why '%{<kind>.<tool>}' stands for nothing; None, where
    it stands for something."""
    #  A TEST STATES PATHS WHERE 'toolbox.conf' STANDS; '%{call.<tool>}' is
    #  then the tool of that name in the place of the case (spec/85 3.9).
    if tool not in {each.rpartition(".")[2] for each in stated_set}:
        if isinstance(tool_db, CToolTree):
            found = [each.name for each in definition_list(tool_db, tool)]
            return "the tool '%s' is not stated => call it by its path, %s" \
                   % (tool, " or ".join("'%%( %s <argument>... )'" % path
                                        for path in found or ["<path>"]))
        return "the tool '%s' is not stated => tools: [ \"%s\" ]" \
               % (tool, tool)
    found = [each for each in definition_list(tool_db, tool)
             if (each.call if kind == "call" else each.probe_call)]
    if found: return None
    if kind == "call":
        return "nothing in %s defines a 'call' of '%s'" \
               % (_file_name(tool_db), tool)
    return "no probe of '%s' in %s is a \"$( )\"" % (tool,
                                                      _file_name(tool_db))


def _file_name(tool_db):
    """RETURN: str, the file that defines the tools 'tool_db'."""
    return "HWUT_ROOT/%s.conf" % ("toolbox" if isinstance(tool_db, CToolTree)
                                  else "tools")


def definition_list(tool_db, name):
    """RETURN: list of CTool, every definition of the tool 'name': the one
    at the top level of 'tool_db', then those that other tools hold."""
    return [tool for tool in list(tool_db.values())
                             + [held for each in tool_db.values()
                                for held in each.held_tuple]
            if tool.name.rpartition(".")[2] == name and not tool.namespace_f]
