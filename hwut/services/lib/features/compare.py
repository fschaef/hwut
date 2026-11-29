"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwut.features.compare' -- a shorthand face: one call, '_shorthand.py'.
______________________________________________________________________________
"""
import sys

from ._shorthand import shorthand_main

NAME = "hwut.features.compare"


def main(argv=None, write=None):
    """RETURN: E_ExitCode, what the call it makes answers."""
    return shorthand_main(NAME, argv, write)


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded(NAME, main))
