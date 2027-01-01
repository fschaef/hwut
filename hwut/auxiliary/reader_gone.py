"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

THE READER HUNG UP ('hwut.diff ... | head'): how a face knows it, on every
system. An ordinary ending (E-55, D-64), said by nothing.

    POSIX      a write raises 'BrokenPipeError'.
    Windows    a write raises 'OSError(22, 'Invalid argument')', no
               'winerror' (MEASURED 2027-01-01, windows-latest, Python
               3.13: 'print' in a loop into 'head -1'). Errno 22 is
               raised for other reasons too; it means the reader where
               it names no file and stdout is a pipe. A flush of stdout
               after it is no witness: it was taken there without an
               error (measured the same day, 'hwut.pype ... | head').
______________________________________________________________________________
"""
import errno
import os
import stat
import sys


def reader_gone_f(error, system=None, stdout_pipe_f=None):
    """
    RETURN: True,  'error' is what a write raises where the reader of
                   this process's output hung up.
            False, it is another error.

    'system' ('os.name', where None) and 'stdout_pipe_f' (whether stdout
    is a pipe, where None) are for the page.
    """
    if isinstance(error, BrokenPipeError): return True
    if system is None: system = os.name
    if system != "nt": return False
    if not isinstance(error, OSError) or error.errno != errno.EINVAL:
        return False
    if error.filename is not None: return False     # a file's error
    return (stdout_pipe_f or _stdout_pipe_f)()


def _stdout_pipe_f():
    """RETURN: True, what this process was given as stdout is a pipe;
    False, it is a file or a terminal, or cannot be asked."""
    try:
        return stat.S_ISFIFO(os.fstat(sys.__stdout__.fileno()).st_mode)
    except (OSError, ValueError, AttributeError):
        return False
