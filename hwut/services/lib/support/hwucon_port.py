"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE HWUCON PARSERS OF THE LANGUAGES OF 'support/', TAKEN FROM THE
         PACKAGE 'hwucon' (intend/67; ruled 2026-12-31). hwut holds none:
         the package's own face, 'hwucon.libs <language> <dir>', writes them.

HWUCON IS NO PART OF THE TEST WRITING SUPPORT: a demonstration uses it, so it
stands beside the support, in a directory of its own, as the package gives
it -- 'hwucon/<language>', and 'hwucon/c' where the port stands on C's.
______________________________________________________________________________
"""
import os
import subprocess
import sys

#  PYTHON'S PARSER IS THE PACKAGE ITSELF: 'import hwucon'.
WITHOUT_FILES = ("python",)


def port_written(language, target):
    """
    RETURN: None, if the HWUCON parser of 'language' stands below 'target',
                  which did not exist before; or 'language' is Python, whose
                  parser is the installed package -- nothing is written then.
            str, else: what the face 'hwucon.libs' said, its first line.
    """
    if language in WITHOUT_FILES: return None
    done = subprocess.run([sys.executable, "-m", "hwucon.libs", language, target],
                          capture_output=True, text=True)
    if done.returncode == 0: return None
    said = done.stderr.strip().splitlines()
    return said[-1] if "No module named" in done.stderr else \
           said[0] if said else "'hwucon.libs %s' exited %i" % (language, done.returncode)


def file_list(place):
    """
    RETURN: list[str], every file below the directory 'place', each relative
            to it, sorted; empty, where there is no such directory.
    """
    return sorted(os.path.relpath(os.path.join(directory, name), place)
                         .replace(os.sep, "/")
                  for directory, _, name_list in os.walk(place)
                  for name in name_list)
