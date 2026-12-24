"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwut.sanitize.move_caps' -- every caps block of a carrier that names a toolbox nobody defines, made one of the toolbox that serves its tests (run O-58).

    hwut.sanitize.move_caps <concerned entity> [--directory=<path>]

    <dir>/<file> <toolbox>   (run O-58)

TOUCHES the carrier -- a test's header or its directory's hwut.conf --
and nothing else.

ONE LINE OF A PROPOSAL (services E-125): what 'hwut.sanitize.propose'
writes as 'move_caps ...', this face does once and 'hwut.sanitize.apply'
does for every such line. IT JUDGES AGAIN BEFORE IT ACTS: an entity
sanitize would not propose now is REFUSED, by name and reason; one that
no longer stands is NOTHING TO DO. A directory acted on is touched: its
recordings are older than its applications, so they run next time.

EXIT STATUS (E-1, services/_exit.py):
    0  done, or nothing to do
    1  the command was refused by the tree, or failed while acting
    2  the command line cannot be read
______________________________________________________________________________
"""
import sys

NAME = "hwut.sanitize.move_caps"
HELP = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip()


def main(argv=None, write=None, ask=None):
    """RETURN: E_ExitCode, the status of the one 'move_caps' command done
    (services/sanitize.command_main)."""
    from ... import sanitize
    return sanitize.command_main("move_caps", argv, write, ask, HELP)


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded(NAME, main))
