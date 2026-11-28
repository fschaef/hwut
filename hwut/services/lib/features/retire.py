"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.features.retire' COMMAND LINE -- REFUSED between the
         stages of the feature tree (spec/46 7.4).

    hwut.features.retire <id>

Retiring is a move into 'HWUT_ROOT/RETIRED_FEATURES/', the path kept:

    git mv HWUT_ROOT/FEATURES/<path>.txt HWUT_ROOT/RETIRED_FEATURES/<path>.txt

A retired detail moves with its label into the file of the same path
there. A link to a retired feature is no error: it counts as no link. The
reason of a retirement is plain text in the retired file. Revival is the
move back.

EXIT STATUS (E-1, services/_exit.py):
    2  REFUSED  always
______________________________________________________________________________
"""
import sys

from ._stage import refused_main

NAME = "hwut.features.retire"
HELP = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip()


def main(argv=None, write=None):
    """
    RETURN: E_ExitCode, REFUSED -- the way by hand written (see the module
            purpose); OK for '--help'.
    """
    return refused_main(NAME, HELP, argv, write, lambda place, _:
        "Retiring is a move: 'git mv HWUT_ROOT/FEATURES/%s "
        "HWUT_ROOT/RETIRED_FEATURES/%s'. A link to a retired feature is "
        "no error." % (place, place))


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded(NAME, main))
