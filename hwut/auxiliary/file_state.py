"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: IS IT STILL THE FILE THAT WAS READ? One question to the system, in the
         place of reading it again.

hwut writes a file beside the old one and puts it in its place: another file
each time, by its number in the file system. A file that somebody writes in
place has another time or another size.
______________________________________________________________________________
"""
import os


def file_state(path):
    """RETURN: tuple of int, equal for as long as the file 'path' is the same
    one, unchanged; None, where none stands there."""
    try:
        found = os.stat(path)
    except OSError:
        return None
    return (found.st_dev, found.st_ino, found.st_mtime_ns, found.st_size)
