"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

THE READER HUNG UP ('hwut.diff ... | head'): how a face knows it, on every
system. An ordinary ending (E-55, D-64), said by nothing.

    POSIX      a write raises 'BrokenPipeError'.
    Windows    a write raises 'OSError(22, 'Invalid argument')', no
               'winerror' (MEASURED 2027-01-01, windows-latest, Python
               3.13: 'print' in a loop into 'head -1'). Errno 22 is
               raised for other reasons too; it means the reader where
               stdout itself can no longer be written.
______________________________________________________________________________
"""
import errno
import os
import sys


def reader_gone_f(error, system=None, stdout_gone_f=None):
    """
    RETURN: True,  'error' is what a write raises where the reader of
                   this process's output hung up.
            False, it is another error.

    'system' ('os.name', where None) and 'stdout_gone_f' (whether stdout
    refuses a flush, where None) are for the page.
    """
    if isinstance(error, BrokenPipeError): return True
    if system is None: system = os.name
    if system != "nt": return False
    if not isinstance(error, OSError) or error.errno != errno.EINVAL:
        return False
    return (stdout_gone_f or _stdout_gone_f)()


def _stdout_gone_f():
    """RETURN: True, stdout refuses to be flushed; False, it takes it."""
    try:
        sys.stdout.flush()
    except (OSError, ValueError):
        return True
    return False
