"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.features.rename' COMMAND LINE -- REFUSED between the
         stages of the feature tree (spec/46 7.4).

    hwut.features.rename <old id> <new id>

A feature is renamed by moving its file below 'HWUT_ROOT/FEATURES/':

    git mv HWUT_ROOT/FEATURES/<old path>.txt HWUT_ROOT/FEATURES/<new path>.txt

then 'hwut.features.report' lists the links that are to follow, each
outside the relation with the nearest id named. Stage 2 brings the face
back, rewriting the links itself.

EXIT STATUS (E-1, services/_exit.py):
    2  REFUSED  always
______________________________________________________________________________
"""
import sys

from ._stage import refused_main

NAME = "hwut.features.rename"
HELP = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip()


def main(argv=None, write=None):
    """
    RETURN: E_ExitCode, REFUSED -- the way by hand written (see the module
            purpose); OK for '--help'.
    """
    return refused_main(NAME, HELP, argv, write, lambda old, new:
        "By hand: move the file -- 'git mv HWUT_ROOT/FEATURES/%s "
        "HWUT_ROOT/FEATURES/%s' -- then run 'hwut.features.report'; it "
        "lists the links that are to follow." % (old, new.replace(
            "<path>", "<new path>")))


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded(NAME, main))
