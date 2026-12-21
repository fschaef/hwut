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

    ansi_enabled()               True:  the console draws ANSI escapes --
                                        on Windows once virtual-terminal
                                        processing is switched on, which
                                        a console does not do by itself
                                 False: it could not be switched on

A console window of Windows sets no 'TERM': cmd, PowerShell and Windows
Terminal alike. Whether it draws colour is what 'ansi_enabled' answers
(intend/59 N-36).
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


def ansi_enabled():
    """
    RETURN: True,  the standard output draws ANSI escapes -- always off
                   Windows; on Windows once virtual-terminal processing
                   is switched on for its console handle (asked once, the
                   answer kept);
            False, it could not be switched on: no console, or a console
                   too old to know the mode.
    """
    global _ANSI_ENABLED_F
    if os.name != "nt": return True
    if _ANSI_ENABLED_F is None:
        _ANSI_ENABLED_F = _virtual_terminal_switched_on()
    return _ANSI_ENABLED_F


_ANSI_ENABLED_F = None


def _virtual_terminal_switched_on():
    """
    RETURN: True,  ENABLE_VIRTUAL_TERMINAL_PROCESSING is on for the
                   standard output's console handle;
            False, else.
    """
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle   = kernel32.GetStdHandle(-11)          # STD_OUTPUT_HANDLE
        mode     = ctypes.c_uint32()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        if mode.value & 0x0004: return True
        return bool(kernel32.SetConsoleMode(handle, mode.value | 0x0004))
    except (AttributeError, OSError):
        return False
