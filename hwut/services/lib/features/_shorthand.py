"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE SHORTHAND FACES (spec/46 stage 2, 3.5): each is EXACTLY ONE
         CALL of 'hwut.features.report' or 'hwut.features.find', its words
         filled in; its '--help' prints that call. No logic of its own.

    hwut.features.matrix          hwut.features.report --ods=feature-matrix.ods
    hwut.features.open [X]        hwut.features.find 'X.**[open]'  ('**[open]')
    hwut.features.proof X         hwut.features.report --feature-to-test X
    hwut.features.links           hwut.features.report --test-to-feature --directory=.
    hwut.features.compare G       hwut.features.report +G

A generic feature is named without '+'. Every further word is handed on
behind the call ('--directory=<path>' among them).
______________________________________________________________________________
"""
import sys

from ..._exit import E_ExitCode

#  name -> (the face called, the call's words with '{X}' for the one
#  word taken, whether that word is required, the wish in one line).
SHORTHAND_DB = {
    "hwut.features.matrix":  ("report", ["--ods=feature-matrix.ods"], None,
                              "the feature matrix for the manager"),
    "hwut.features.open":    ("find", ["{X}.**[open]"], False,
                              "what is open"),
    "hwut.features.proof":   ("report", ["--feature-to-test", "{X}"], True,
                              "which tests prove X"),
    "hwut.features.links":   ("report", ["--test-to-feature",
                                         "--directory=."], None,
                              "what this directory's runs prove"),
    "hwut.features.compare": ("report", ["+{X}"], True,
                              "do all ports show the same"),
}


def call_text(name):
    """RETURN: str, the call the shorthand 'name' makes, as a person
    types it."""
    face, word_list, taken, _ = SHORTHAND_DB[name]
    shown = []
    for each in word_list:
        if "{X}" not in each:
            shown.append(each)
        elif taken is False:
            shown.append("'%s'" % each.replace("{X}.", "[X.]"))
        else:
            shown.append(each.replace("{X}", "X"))
    return "hwut.features.%s %s" % (face, " ".join(shown))


def argv_of(name, argv):
    """RETURN: list of str, the words of the call 'name' makes for the
    words 'argv'; None where the one word it takes is missing."""
    face, word_list, taken, _ = SHORTHAND_DB[name]
    word = [each for each in argv if not each.startswith("-")]
    rest = [each for each in argv if each.startswith("-")]
    if taken is None:
        return word_list + argv
    if not word and taken:
        return None
    x = word[0] if word else ""
    result = []
    for each in word_list:
        if "{X}" not in each:          result.append(each)
        elif x:                        result.append(each.replace("{X}", x))
        else:                          result.append(each.replace("{X}.", ""))
    return result + word[1:] + rest


def shorthand_main(name, argv=None, write=None):
    """
    RETURN: E_ExitCode, what the call answers; for '--help' OK, the page
            naming the call.
    """
    import importlib
    if write is None: write = print
    if argv  is None: argv  = sys.argv[1:]
    face, _, taken, wish = SHORTHAND_DB[name]
    if "--help" in argv:
        from ..._core import man_page
        write(man_page(name, "%s -- %s.\n\n    %s\n\nexactly this call; "
                       "every further word is handed on behind it."
                       % (name, wish, call_text(name)),
                       usage="usage: %s%s [...]" % (
                           name, "" if taken is None else
                           " X" if taken else " [X]")))
        return E_ExitCode.OK
    call = argv_of(name, argv)
    if call is None:
        write("REFUSED: '%s' takes one word: X => %s" % (name,
                                                         call_text(name)))
        return E_ExitCode.REFUSED
    module = importlib.import_module("hwut.services.lib.features." + face)
    return module.main(call, write)
