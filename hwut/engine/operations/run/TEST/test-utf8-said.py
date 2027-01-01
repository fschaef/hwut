#! /usr/bin/env python3
#
# @hwut {
#     title:        "A Python that hwut starts on Windows is told to write UTF-8."
#     requirements: ["engine.operations.run.python_writes_utf8_on_windows"]
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

hwut reads what a test writes as UTF-8. A Python whose output is no
terminal writes it on Windows in the system's code page.

MEASURED before (2026-12-31 and 2027-01-01, windows-latest): a page that
printed a character outside cp1252 ended in 'UnicodeEncodeError: 'charmap'
codec can't encode character' -- 'test-not-utf8.py' 4, 'test-pattern_finder.py'
3, 'test-detector_unwrapper.py decoration' and more.

Here: what 'utf8_said' puts into the environment of what hwut starts, by
system, and that what a person set stands. The proof on Windows itself is
the census there.
______________________________________________________________________________
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), *[".."] * 5)))

from hwut.engine.operations.run.core import utf8_said   # noqa: E402


OK_LIST = []


def said(title, db, system, inherited, expected):
    """RETURN: None. What 'utf8_said' answers for one case is printed, and
    whether its 'PYTHONIOENCODING' is the one 'expected' (None: none) is
    noted for the verdict."""
    answer = utf8_said(dict(db), system=system, inherited=inherited)
    OK_LIST.append(answer.get("PYTHONIOENCODING") == expected)
    print("%-50s -> %s" % (title, ", ".join(
        "%s=%s" % pair for pair in sorted(answer.items())) or "(nothing)"))


said("Windows, nothing said",                 {}, "nt", {}, "utf-8")
said("Windows, the test's variables say it",  {"PYTHONIOENCODING": "cp1252"},
     "nt", {}, "cp1252")
said("Windows, the person's environment says it", {}, "nt",
     {"PYTHONIOENCODING": "latin-1"}, None)
said("Windows, UTF-8 mode is the person's to set", {}, "nt",
     {"PYTHONUTF8": "0"}, None)
said("Windows, other variables stand",        {"A": "1"}, "nt", {}, "utf-8")
said("Linux, macOS",                          {}, "posix", {}, None)
print("%s: a Python started on Windows writes what hwut reads; what a "
      "person set stands." % ("SUCCESS" if all(OK_LIST) else "FAILURE"))
print("<hwut-end>")
