"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.features.retire' COMMAND LINE -- a feature withdrawn:
         moved into 'HWUT_ROOT/RETIRED_FEATURES/' at the same path.

    hwut.features.retire <id> [--because=<text>] [--dry-run]
                         [--directory=<path>]

    <id>          a feature: its file or directory moves
    <id>:<label>  a detail: its paragraph moves, with its label, into the
                  file of the same path below RETIRED_FEATURES/
    +G.m          a member of a generic feature: retired in the generic,
                  one call, every instance

LINKS STAY AS THEY ARE: a link to a retired feature is no error and
counts as no link. The rows of FEATURES/MATRIX.csv and the lines of
FEATURES/PUBLISHED.csv of the feature and of everything below it go with
it: both files name only what is claimed. The published ids are appended
to the retired text ('published as <id>'), so a name once given out can
still be found; '--because=<text>' appends 'retired: <text>'.
Un-retiring is the move back, by hand.

    --dry-run   print every file and line it would change, write nothing

EXIT STATUS (E-1, services/_exit.py):
    0  OK       retired (or, '--dry-run', printed)
    2  REFUSED  no root, no readable FEATURES/, an id that names nothing
                that may be retired, the command line
______________________________________________________________________________
"""
import sys

from ..._core  import usage_line
from ..._exit  import E_ExitCode
from .         import _common
from ._query   import tree_of

NAME  = "hwut.features.retire"
USAGE = usage_line("usage: %s" % NAME, ("<id>", "[--because=<text>]",
                                        "[--dry-run]",
                                        "[--directory=<path>]"))
HELP  = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip() \
        + "\n" + USAGE


def main(argv=None, write=None):
    """
    RETURN: E_ExitCode, the exit status (see the module purpose).
    """
    from hwut.engine.orchestrator.exploration.feature_edit \
        import retire_planned
    try:
        write, directory, rest = _common.opened(NAME, argv, write, HELP)
        because, word_list, unknown = "", [], []
        dry_run_f = False
        for each in rest:
            if each.startswith("--because="): because = each[10:].strip()
            elif each == "--dry-run":         dry_run_f = True
            elif each.startswith("--"):       unknown.append(each)
            else:                             word_list.append(each)
        if unknown or len(word_list) != 1:
            write("REFUSED: '%s' %s" % (NAME,
                  "does not take: %s" % ", ".join(unknown) if unknown
                  else "takes one id: %s" % (", ".join(word_list)
                                             or "none given")))
            write(USAGE)
            return E_ExitCode.REFUSED
        root = _common.root_of(directory, write)
        tree = tree_of(root, write)
    except _common.Refused as refusal:
        return refusal.exit_code
    return _common.edit_done(lambda: retire_planned(tree, word_list[0],
                                                    because),
                             write, dry_run_f)


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded(NAME, main))
