#! /usr/bin/env python3
#
# @hwut {
#     title:    "A path as hwut writes it in its own text: '/' on every system"
#     choices {
#         windows   { requirements: ["auxiliary.path_shown_with_slash"] }
#         posix     { requirements: ["auxiliary.path_shown_with_slash"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'auxiliary/shown_path' (intend/59 N-11, ruled 2026-12-17;
         auxiliary RATIONALE-shown_path S-1).
         MEASURED before (d108252, windows-latest): 85 line forms in 49
         failing cases of hwut's own tree differed in nothing but the
         separator of a path hwut had written itself.

CHOICES:

windows   the system's separator is '\\' (set by the page, so that any
          system shows it): every '\\' becomes '/'; a Path is taken; None
          stays None; a '/' already there stays.
posix     the system's separator is '/': nothing changes, a '\\' in a
          name included -- on Linux it is a character, not a separator.
______________________________________________________________________________
"""
import os
import sys
from   pathlib import PurePosixPath

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "..", ".."))
from hwut.auxiliary import shown_path as module                # noqa: E402


def shown_list(separator, path_list):
    """RETURN: None. Prints each path and what 'shown_path' makes of it,
               with the system's separator set to 'separator'."""
    module.SEPARATOR = separator
    for path in path_list:
        print("    %-36r -> %r" % (path, module.shown_path(path)))


if __name__ == "__main__":
    if sys.argv[1] == "windows":
        shown_list("\\", ["GOOD\\test-a.sh--x.txt", "..\\..\\a\\TEST",
                          "TMP/store\\x.stdout", "plain", "", None,
                          PurePosixPath("GOOD/test-a.sh--x.link")])
    elif sys.argv[1] == "posix":
        shown_list("/", ["GOOD/test-a.sh--x.txt", "name\\with\\backslash",
                         "", None, PurePosixPath("GOOD/x.txt")])
    print("<hwut-end>")
