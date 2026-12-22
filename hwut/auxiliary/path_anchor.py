"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHETHER A PATH IS ANCHORED, ON EVERY SYSTEM (intend/59 N-22).

A path that hwut takes RELATIVE to something -- a requirement source to
'HWUT_ROOT/', a link to its 'GOOD/' -- is refused where it is anchored
elsewhere. 'os.path.isabs' does not say so on Windows: since Python 3.13
'/etc/ids.csv' is not absolute there (it has no drive), yet it is no
path relative to anything either.

    anchored_f("/etc/ids.csv")     True   on every system
    anchored_f("C:ids.csv")        True   on Windows (a drive)
    anchored_f("ids/req.csv")      False

MEASURED (windows-latest, Python 3.13): 'requirements.source' '/etc/ids.csv'
was taken for a relative path; the refusal the GOOD shows was missing.
______________________________________________________________________________
"""
import os


def anchored_f(path):
    """
    RETURN: True,  'path' is anchored: absolute, rooted ('/x', '\\x' on
                   Windows) or carrying a drive ('C:x');
            False, it is relative -- to whatever the caller joins it to.
    """
    text = os.fspath(path)
    if os.path.isabs(text) or text.startswith("/"): return True
    if os.name != "nt": return False
    drive, rest = os.path.splitdrive(text)
    return bool(drive) or rest.startswith("\\")
