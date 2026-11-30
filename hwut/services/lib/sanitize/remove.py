"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwut.sanitize.remove' -- a transient thing that stands in the way, by its path.

    hwut.sanitize.remove <concerned entity> [--directory=<path>]

    <dir>/TMP/session   a session's wreckage
    <dir>/TMP/lock      a lock whose holder is gone
    <dir>/OUT           the application's product space
    <dir>/TMP           the transient root whole (E-24)

TOUCHES the one directory named, and nothing else: a path that is none
of the four is refused -- this face is not 'rm'. A lock whose holder
lives is refused.

ONE LINE OF A PROPOSAL (services E-125): what 'hwut.sanitize.propose'
writes as 'remove ...', this face does once and 'hwut.sanitize.apply'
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

NAME = "hwut.sanitize.remove"
HELP = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip()


def main(argv=None, write=None, ask=None):
    """RETURN: E_ExitCode, the status of the one 'remove' command done
    (services/sanitize.command_main)."""
    from ... import sanitize
    return sanitize.command_main("remove", argv, write, ask, HELP)


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded(NAME, main))
