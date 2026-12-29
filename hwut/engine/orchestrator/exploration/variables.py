"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHICH VARIABLE OF hwut HOLDS WHERE, and the refusal of every other
         (spec/63 section 2; D-4, D-5). An unknown '%{<name>}' is refused
         where the configuration is read, not when a test runs.

    written          is                              holds in
    %{choice}        the choice                      execute
    %{call.<tool>}   the words that start the tool   execute, interpreter,
    %{toolbox.<box>.<tool>}  the same words, of      the same
                     the tool of that toolbox:
                     the path in the contract
                     (intend/85 law 11)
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
    called(name)              the toolbox and the tool whose call a variable
                              stands for
______________________________________________________________________________
"""
from ....auxiliary.hwucon_facade import CText

#  THE WORDS OF hwut IN THE CALL OF A TOOL. Every other '%{<name>}' in a call
#  of 'toolbox.conf' is an argument that the tool names (intend/85 law 29).
HWUT_WORD_TUPLE = ("root", "directory", "run")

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


def argument_name_tuple(line):
    """
    RETURN: tuple of str, the arguments that the call 'line' of a tool names,
                          in the order of their first appearance, each once:
                          '-kernel %{kernel} -D %{log}' -> ('kernel', 'log');
                          empty, where it names none, or 'line' is no text.
    """
    if not isinstance(line, str): return ()
    return tuple(dict.fromkeys(name for name, closed_f
                               in CText(line).name_tuple()
                               if closed_f and name and "." not in name
                               and name not in HWUT_WORD_TUPLE))


def called(name):
    """
    RETURN: (str, str), the toolbox and the tool whose call the variable
                        'name' stands for: 'toolbox.linux.gcc' -> ('linux',
                        'gcc'); the toolbox None, where it names none:
                        'call.gcc' -> (None, 'gcc');
            None,       where it stands for no call.
    """
    kind, _dot, rest = name.partition(".")
    if kind == "call": return (None, rest) if rest else None
    if kind != "toolbox": return None
    box, _dot, tool = rest.partition(".")
    return (box, tool) if box and tool and "." not in tool else None


def _spelling_of(name):
    """RETURN: str, 'name' as the tables above spell its kind:
    'call.gcc' -> 'call.<tool>'; 'name' itself, where it is of none.

    'toolbox.linux.gcc' -> 'call.<tool>': it holds where that one holds. A
    refusal does not list it before it takes that one's place (spec/85
    S-5)."""
    kind, dot, rest = name.partition(".")
    if kind == "toolbox":
        return name if called(name) is None else _KIND_DB["call"]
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
                 call, or without a probe that is a call;
            None, where it can.
    """
    for name, _closed_f in text.name_tuple():
        if name == "choice":
            if choice_f: continue
            return "'%{choice}' stands in a test without choices"
        kind, tool = ("call", called(name)[1]) if called(name) is not None \
                     else name.partition(".")[::2]
        said = _tool_fault_text(kind, tool, stated_set, tool_db)
        if said is not None: return "'%%{%s}': %s" % (name, said)
    return None


def _tool_fault_text(kind, tool, stated_set, tool_db):
    """RETURN: str, why '%{<kind>.<tool>}' stands for nothing; None, where
    it stands for something."""
    if tool not in stated_set:
        return "the tool '%s' is not stated => tools: [ \"%s\" ]" \
               % (tool, tool)
    found = [each for each in definition_list(tool_db, tool)
             if (each.call if kind == "call" else each.probe_call)]
    if found: return None
    if kind == "call":
        return "nothing in HWUT_ROOT/tools.conf defines a 'call' of '%s'" \
               % tool
    return "no probe of '%s' in HWUT_ROOT/tools.conf is a \"$( )\"" % tool


def definition_list(tool_db, name):
    """RETURN: list of CTool, every definition of the tool 'name': the one
    at the top level of 'tool_db', then those that other tools hold."""
    found = [tool_db[name]] if name in tool_db else []
    return found + [held for tool in tool_db.values()
                    for held in tool.held_tuple if held.name == name]
