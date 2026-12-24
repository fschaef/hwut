"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE COMMAND LINE OF 'hwut.tools.*' (intend/63 H-39): names of tools,
         a few options, and the project whose tools they are.
______________________________________________________________________________
"""
import os

from   ..._exit   import E_ExitCode
from   ..cmdline  import did_you_mean, option_tuple
from   ..face     import write_refusal
from ....engine.orchestrator.exploration.tools_conf import (TOOLS_CONF_NAME,
                                                            tool_db_of)
from ....engine.orchestrator.exploration.tree_explorer import (
                                          RootConfMissing, root_conf_directory)


def read(argv, face, usage, help_text, write, option_set=frozenset()):
    """
    RETURN: [0] E_ExitCode, where the line ends the face: '--help' said, a
                word refused; None, where it is to go on.
            [1] str,  the project's root, absolute.
            [2] list of str, the names of tools given.
            [3] set of str,  the options given, each of 'option_set'.
    """
    if "--help" in argv:
        from ..._core import man_page
        write(man_page(face, help_text, usage=usage))
        return E_ExitCode.OK, None, [], set()
    given = {word for word in argv if word.startswith("-")}
    for word in sorted(given - option_set):
        write_refusal(write, "REFUSED: unknown option '%s'%s" % (
                          word, did_you_mean(word, option_tuple(usage))),
                      usage)
        return E_ExitCode.REFUSED, None, [], set()
    try:
        root = root_conf_directory(os.getcwd())
    except RootConfMissing as error:
        write("REFUSED: %s" % error)
        return E_ExitCode.REFUSED, None, [], set()
    name_list = [word for word in argv if not word.startswith("-")]
    tool_db, fault_list = tool_db_of(root)
    for fault in fault_list: write("ERROR %s" % fault)
    known = set(tool_db) | {held.name for tool in tool_db.values()
                            for held in tool.held_tuple}
    for name in name_list:
        if name in known: continue
        write("REFUSED: %s does not define the tool '%s'%s"
              % (TOOLS_CONF_NAME, name, did_you_mean(name, sorted(known))))
        return E_ExitCode.REFUSED, None, [], set()
    if fault_list: return E_ExitCode.FAULT, None, [], set()
    return None, root, name_list, given
