"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHAT THE FEATURE FACES SHARE -- '--help', '--directory=<path>'
         and the root whose requirement ids govern the tree. One place, so
         the faces cannot drift apart.
______________________________________________________________________________
"""
import sys

from hwut.engine.orchestrator.exploration.tree_explorer \
                                     import (RootConfMissing,
                                             root_conf_directory)
from ..._exit                        import E_ExitCode


class Refused(Exception):
    """The face must stop; what it wrote is written. 'exit_code' is the
    status to return."""

    def __init__(self, exit_code):
        Exception.__init__(self, str(exit_code))
        self.exit_code = exit_code


def opened(name, argv, write, help_text):
    """
    RETURN: [0] callable, the 'write' to use (the caller's, or 'print')
            [1] str, the '--directory=<path>' value, '.' where none
            [2] list of str, the arguments left
    Raises Refused (OK) where '--help' was asked: the page is written.
    """
    if write is None: write = print
    if argv is None:  argv  = sys.argv[1:]
    if "--help" in argv:
        from ..._core import man_page
        write(man_page(name, help_text))
        raise Refused(E_ExitCode.OK)
    directory, rest = ".", []
    for argument in argv:
        if argument.startswith("--directory="):
            directory = argument.split("=", 1)[1] or "."
        else:
            rest.append(argument)
    return write, directory, rest


def root_of(directory, write):
    """RETURN: str, the absolute directory of the nearest
    'HWUT_ROOT/setup.conf' above 'directory' -- the project whose feature
    ids govern it (intend/45 R-2). Raises Refused (REFUSED) where none
    stands; the reason is written."""
    try:
        return root_conf_directory(directory)
    except RootConfMissing as error:
        write("REFUSED: %s" % error)
        raise Refused(E_ExitCode.REFUSED) from None
