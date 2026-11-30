"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwut.sanitize.root' -- 'HWUT_ROOT/setup.conf' written where none stands in or above.

    hwut.sanitize.root <concerned entity> [--directory=<path>]

    [<dir>]    the file, with its 'language-setup' table (E-25)

WITH NO <dir> IT ASKS: a menu of the repository roots at or above (git,
mercurial, svn, jujutsu, bazaar, darcs, pijul, fossil), the current
directory, and 'q' to quit; it refuses where nobody can answer. BELOW A
ROOT IT REFUSES: a root below a root is a project of its own (intend/45
R-3).

TOUCHES one file, 'HWUT_ROOT/setup.conf'.

ONE LINE OF A PROPOSAL (services E-125): what 'hwut.sanitize.propose'
writes as 'root ...', this face does once and 'hwut.sanitize.apply'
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

NAME = "hwut.sanitize.root"
HELP = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip()


def main(argv=None, write=None, ask=None):
    """RETURN: E_ExitCode, the status of the one 'root' command done
    (services/sanitize.command_main)."""
    from ... import sanitize
    return sanitize.command_main("root", argv, write, ask, HELP)


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded(NAME, main))
