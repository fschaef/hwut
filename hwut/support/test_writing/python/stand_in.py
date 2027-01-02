"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A STAND-IN PROGRAM, MADE BY A PAGE, THAT STARTS ON EVERY SYSTEM
         (intend/59 N-23).

A page that lays a program on PATH -- a coverage tool, a probe, a
'podman' that answers 0 -- wrote a '#! /bin/sh' script without an
extension. Windows starts no such file: it searches PATH for the
extensions of PATHEXT ('.exe', '.cmd', ...) and knows no '#!' line.

    from hwut.support.test_writing.python import stand_in
    stand_in.program(bin_dir, "witness")                  # exit 0
    stand_in.program(bin_dir, "tool", said="tool")        # echo, exit 0
    stand_in.program(bin_dir, "podman", exit_status=1)
    stand_in.python_program(bin_dir, "podman", source)    # a Python body

On Linux and macOS the file is the script it always was. On Windows it is
'<name>.cmd' (and '<name>.py' beside it for a Python body). Where a page
prints the file hwut found, 'stand_in.shown(path)' writes it without the
extension Windows needs and with '/'.

MEASURED (windows-latest, 2026-12-20): 'shutil.which' and hwut's own
resolver find 'witness.cmd' for 'witness'; started by its path it runs,
its exit status its own; a file 'witness' without extension is not found.
______________________________________________________________________________
"""
import os
import stat
import sys

WINDOWS_F = os.name == "nt"
#  What Windows needs for a stand-in to be found and started.
WINDOWS_EXTENSION = ".cmd"


def program(directory, name, said=None, exit_status=0):
    """
    RETURN: str, the file made in 'directory' that starts as the program
            'name': it prints the line 'said' (where given) and ends with
            'exit_status'.
    """
    os.makedirs(directory, exist_ok=True)
    if WINDOWS_F:
        path = os.path.join(directory, name + WINDOWS_EXTENSION)
        text = ("@echo off\r\n"
                + ("echo %s\r\n" % said if said is not None else "")
                + "exit /b %i\r\n" % exit_status)
    else:
        path = os.path.join(directory, name)
        text = ("#! /bin/sh\n"
                + ("echo %s\n" % said if said is not None else "")
                + "exit %i\n" % exit_status)
    _written(path, text)
    return path


def python_program(directory, name, source):
    """
    RETURN: str, the file made in 'directory' that starts as the program
            'name' and runs the Python text 'source' with this
            interpreter, its words and its exit status passed.
    """
    os.makedirs(directory, exist_ok=True)
    if not WINDOWS_F:
        path = os.path.join(directory, name)
        _written(path, "#! %s\n%s" % (sys.executable, source))
        return path
    script = os.path.join(directory, name + ".py")
    with open(script, "w", encoding="utf-8", newline="\n") as fh: fh.write(source)
    path = os.path.join(directory, name + WINDOWS_EXTENSION)
    #  '@' BEFORE BOTH LINES: cmd prints a line it runs unless told not to
    #  (MEASURED on Windows: '<dir>>exit /b 0' stood in the program's
    #  output, 'test-hosts.py local').
    _written(path, '@"%s" "%%~dp0%s.py" %%*\r\n@exit /b %%ERRORLEVEL%%\r\n'
                   % (sys.executable, name))
    return path


def shown(path):
    """
    RETURN: str, 'path' as a page prints it on every system: without the
            extension a stand-in has on Windows, with '/'; None, where
            'path' is None.
    """
    if path is None: return None
    text = os.fspath(path)
    if WINDOWS_F:
        root, extension = os.path.splitext(text)
        if extension.lower() == WINDOWS_EXTENSION: text = root
        text = text.replace("\\", "/")
    return text


def _written(path, text):
    """RETURN: None. 'text' is the file 'path', executable."""
    with open(path, "w", encoding="utf-8", newline="") as fh: fh.write(text)
    os.chmod(path, os.stat(path).st_mode
                   | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
