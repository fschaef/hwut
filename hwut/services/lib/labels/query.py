"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwut.labels.query' IS GONE (intend/46 S-ar, ruled 2026-11-28): it
         printed the runs 'hwut.report.list -l <expr>' prints. One way:

    hwut.report.list -l <expr>

The face stays only to say so; it does nothing else.

EXIT STATUS (E-1, services/_exit.py):
    2  REFUSED  always ('--help' 0)
______________________________________________________________________________
"""
import sys

from ..._exit import E_ExitCode

NAME = "hwut.labels.query"


def main(argv=None, write=None):
    """RETURN: E_ExitCode, REFUSED -- the one way named; OK for '--help'."""
    if write is None: write = print
    if argv  is None: argv  = sys.argv[1:]
    if "--help" in argv:
        from ..._core import man_page
        write(man_page(NAME, __doc__.split("PURPOSE:", 1)[1]
                       .rsplit("_" * 10, 1)[0].strip()))
        return E_ExitCode.OK
    expression = " ".join(each for each in argv if not each.startswith("-"))
    write("REFUSED: '%s' is gone => hwut.report.list -l %s"
          % (NAME, "'%s'" % expression if expression else "<expr>"))
    return E_ExitCode.REFUSED


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded(NAME, main))
