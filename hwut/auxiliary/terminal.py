"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHETHER A STREAM IS A TERMINAL A PERSON SITS AT (intend/59 N-20).

'isatty()' answers whether a stream is a CHARACTER DEVICE. On Linux and
macOS that is a terminal. On Windows the null device 'NUL' is a character
device too: a face started with '< /dev/null' (or '< NUL') took it for a
person, waited for a key, read the end of input, and said "the input
ended" where it should have refused at once (intend/55 o-7).

    is_terminal(sys.stdin)       True:  a console window, a terminal
                                 False: a pipe, a file, the null device

MEASURED (windows-latest, 2026-12-20): with stdin '< /dev/null',
'os.isatty(0)' is True; 'GetConsoleMode' of the same handle fails, and
its file type is FILE_TYPE_CHAR.
______________________________________________________________________________
"""
import os


def is_terminal(stream):
    """
    RETURN: True,  'stream' is a terminal: a person can read it or
                   answer at it;
            False, else -- a pipe, a file, the null device, no stream.
    """
    try:
        if stream is None or not stream.isatty(): return False
        if os.name != "nt": return True
        return _console_f(stream.fileno())
    except (AttributeError, ValueError, OSError):
        return False


def _console_f(file_descriptor):
    """
    RETURN: True,  'file_descriptor' is a Windows console;
            False, else -- 'NUL' and any other character device.
    """
    import ctypes
    import msvcrt
    from ctypes import wintypes
    handle = msvcrt.get_osfhandle(file_descriptor)
    mode   = wintypes.DWORD()
    return bool(ctypes.windll.kernel32.GetConsoleMode(handle,
                                                      ctypes.byref(mode)))
