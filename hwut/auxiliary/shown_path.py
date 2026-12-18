"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A PATH AS hwut WRITES IT IN ITS OWN TEXT (intend/59 N-11).

hwut names a path in what it says -- a diff's head, 'forgotten:', a
listing, a STAIN, a REFUSED -- with '/' on every system. A GOOD that shows
hwut's output then holds on Linux, macOS and Windows alike; '/' is
understood by Windows too.

    shown_path("GOOD\\demo.py--basic.txt")   ->  "GOOD/demo.py--basic.txt"
                                                 (on Windows; elsewhere as is)

What a TEST APPLICATION prints is not hwut's text: a path there is marked
'((://<path>))' by the application (compare C-28).

MEASURED before (d108252, windows-latest): 49 failing cases of hwut's own
tree differed in nothing but the separator of a path hwut had written.
______________________________________________________________________________
"""
import os

#  The separator hwut replaces: the system's own, where it is not '/'.
SEPARATOR = os.sep


def shown_path(path):
    """
    RETURN: str, 'path' (a str or a Path) with every separator of this
            system written '/'; unchanged where the system's separator is
            '/' already; None, where 'path' is None.
    """
    if path is None: return None
    text = os.fspath(path) if not isinstance(path, str) else path
    if SEPARATOR == "/": return text
    return text.replace(SEPARATOR, "/")
