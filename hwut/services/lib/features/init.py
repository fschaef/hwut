"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.features.init' COMMAND LINE -- begin the feature tree
         of a tree (spec/46 7.1).

    hwut.features.init [--directory=<path>]

writes, in the nearest root's 'HWUT_ROOT/':

    FEATURES/                     one file per feature
    FEATURES/GENERIC_FEATURES/    one directory per generic feature
    FEATURES/DOCUMENTS.conf       '@<name>' -> external document
    FEATURES/PUBLISHED.csv        internal id ; published id
    RETIRED_FEATURES/             the retired, same structure

the two files empty, with a comment saying what stands there. A feature
is begun by writing its file: 'HWUT_ROOT/FEATURES/<path>.txt'.

EXIT STATUS (E-1, services/_exit.py):
    0  OK       written
    2  REFUSED  no 'HWUT_ROOT/setup.conf', FEATURES/ stands already, or the
                command line cannot be read
______________________________________________________________________________
"""
import sys

from hwut.engine.orchestrator.exploration.feature_act import init
from ..._core                            import usage_line
from .                                   import _common

NAME  = "hwut.features.init"
USAGE = usage_line("usage: %s" % NAME, ("[--directory=<path>]",))
HELP  = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip() \
        + "\n" + USAGE


def main(argv=None, write=None):
    """
    RETURN: E_ExitCode, the exit status (see the module purpose).
    """
    return _common.act_main(NAME, HELP, USAGE, argv, write, 0,
                            lambda root, directory, write: init(root),
                            nearest_f=True)


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded(NAME, main))
