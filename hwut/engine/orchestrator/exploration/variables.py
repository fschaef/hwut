"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHICH VARIABLE OF hwut HOLDS WHERE, and the refusal of every other
         (spec/63 section 2; D-4, D-5). An unknown '%{<name>}' is refused
         where the configuration is read, not when a test runs.

    written          is                              holds in
    %{choice}        the choice                      execute
    %{root}          the project's root              toolbox.conf
    %{directory}     where the case runs             toolbox.conf: call, probe
    %{run}           a word of this run              toolbox.conf
    in the scripts of a host ('hosts_conf.py'): %{root}, %{run},
    %{revision}, %{script.<file>}

    unknown_text(key, text)   the refusal of a name that 'key' does not know
    case_fault_text(...)      '%{choice}' without choices; a tool call that
                              the toolbox does not know, or without a call, or
                              with other arguments
    called(name)              the tool whose call a variable stands for

A TOOL CALL, '%( dev.gcc -c a.c )', stands in 'execute', 'interpreter', a
directory's handlers and a target ('hwut.execute'). Once read, its first word
is '%{toolbox.dev.gcc}' ('hwucon_facade.call_line'), which no author writes.
______________________________________________________________________________
"""
from ....auxiliary.command       import CommandRefused, word_list
from ....auxiliary.hwucon_facade import (HWUT_WORD_TUPLE, argument_fault_text,
                                         argument_tuple, call_text)

#  WHERE A TOOL CALL MAY STAND, '%( <tool> <argument>... )'.
TOOL_CALL   = "a tool call"
_CASE_TUPLE = (TOOL_CALL,)
NAME_DB = {
    "execute":        ("choice",) + _CASE_TUPLE,
    "interpreter":    _CASE_TUPLE,
    "on_entry":       _CASE_TUPLE,   "on_exit":       _CASE_TUPLE,
    "on_before_test": _CASE_TUPLE,   "on_after_test": _CASE_TUPLE,
    "target":         _CASE_TUPLE,   # every 'target.<name>', and '--default'
    #  of 'toolbox.conf'
    "call":           HWUT_WORD_TUPLE,
    "probe":          HWUT_WORD_TUPLE,
    "setup":          ("root", "run"),   "launch":   ("root", "run"),
    "shutdown":       ("root", "run"),   "teardown": ("root", "run"),
    "alive":          ("root", "run"),
    "end_call":       ("call", "root", "run"),
}


#  WHAT THE SCRIPTS OF A HOST KNOW ('hosts_conf.py').
_HOST_TUPLE  = ("revision", "root", "run", "script.<file>")
HOST_NAME_DB = {"setup": _HOST_TUPLE, "launch": _HOST_TUPLE,
                "shutdown": _HOST_TUPLE, "teardown": _HOST_TUPLE}
_KIND_DB     = {"script": "script.<file>"}
#  THE WORDS OF BEFORE (intend/85 laws 27, 28; spec/85 Q-4 (a)).
_GONE_DB     = {
    "call":  "is gone: a tool is called by its path in "
             "'HWUT_ROOT/toolbox.conf' => '%%( %s <argument>... )', or "
             "'%%( <namespace>.%s <argument>... )'",
    "probe": "is gone: hwut asks the probe of '%s' itself => 'tools: "
             "[ \"%s\" ]' for a test that needs it",
}


def called(name):
    """RETURN: str, the path of the tool that the variable 'name' of a tool
    call names, 'toolbox.dev.gcc' -> 'dev.gcc'; None, where it is another
    variable."""
    kind, _dot, rest = name.partition(".")
    return rest or None if kind == "toolbox" else None


def _spelling_of(name):
    """RETURN: str, 'name' as the tables above spell its kind:
    'script.a.sh' -> 'script.<file>'; 'name' itself, where it is of none."""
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
        kind, _dot, tool = name.partition(".")
        if tool and kind in _GONE_DB and TOOL_CALL in name_tuple:
            return "'%%{%s}' %s" % (name, _GONE_DB[kind] % (tool, tool))
        if _spelling_of(name) in name_tuple: continue
        if called(name) is not None and TOOL_CALL in name_tuple:
            return "'%%{%s}' is no variable: a tool is called => " \
                   "'%%( %s <argument>... )'" % (name, called(name))
        return "'%%{%s}' is no variable of '%s' => %s" \
               % (name, key,
                  ", ".join("%( <tool> ... )" if each == TOOL_CALL
                            else "%%{%s}" % each for each in name_tuple)
                  or "it knows none but '%'")
    return None


def case_fault_text(text, choice_f, tree):
    """
    RETURN: str, why the CText 'text' of a case cannot be filled: it names
                 '%{choice}' and the test has none ('choice_f' False), or it is
                 a tool call that the CToolTree 'tree' does not know or that
                 has not the arguments of its tool;
            None, where it can.
    """
    for name, _closed_f in text.name_tuple():
        if name == "choice" and not choice_f:
            return "'%{choice}' stands in a test without choices"
        path = called(name)
        said = None if path is None else _path_fault_text(path, text.raw, tree)
        if said is not None:
            return "'%s': %s" % (call_text(text.raw), said)
    return None


def _path_fault_text(path, line, tree):
    """RETURN: str, why the command line 'line' cannot call the tool 'path':
    nothing stands there, it has no call, it takes other arguments; None,
    where it can."""
    if not any(tree.namespace_db.values()):
        return "a tool call names a path in 'HWUT_ROOT/toolbox.conf', and " \
               "nothing stands there"
    said = tree.fault_text(path)
    if said is not None: return said
    call = tree.tool(path).call
    if call is None:
        return "'%s' has no call: it is asked for => 'tools: [ \"%s\" ]'" \
               % (path, path)
    try:                   given = word_list(line)[1:]
    except CommandRefused: return None       # said where the call is read
    return argument_fault_text(path, argument_tuple(call.raw), given)
