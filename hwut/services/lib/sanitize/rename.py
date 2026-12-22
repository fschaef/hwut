"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwut.sanitize.rename' -- a link to an old id made to name the new one.

    hwut.sanitize.rename <concerned entity> [--directory=<path>]

    <old id> <new id>    the new id a row of 'HWUT_ROOT/requirement_db.csv'

TOUCHES test headers and 'hwut.conf' files: every link and 'names' entry
naming the old id, as 'hwut.requirements.rename <old id> <new id>' does
(spec/47 2.4). The line is the one a '--list' file of that face holds.

ONE LINE OF A PROPOSAL (services E-125): what 'hwut.sanitize.propose'
writes as 'rename ...', this face does once and 'hwut.sanitize.apply'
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

NAME = "hwut.sanitize.rename"
HELP = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip()


def main(argv=None, write=None, ask=None):
    """RETURN: E_ExitCode, the status of the one 'rename' command done
    (services/sanitize.command_main)."""
    from ... import sanitize
    return sanitize.command_main("rename", argv, write, ask, HELP)


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded(NAME, main))
