#! /usr/bin/env python3
#
# @hwut {
#     title:        "A face ends its lines with a line feed on every system."
#     requirements: ["services.lines_end_in_a_line_feed"]
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

WHAT A FACE WRITES IS ONE TEXT ON EVERY SYSTEM: '/' in a path, and a line
feed at a line's end. On Windows Python ends a line of text with '\\r\\n'
unless told otherwise.

MEASURED before (2027-01-01, windows-latest): what one face wrote was no
word another could take -- "REFUSED: 'a/TEST/bench.log\\r' is no file that
stands" ('test-ignore.sh reported': the names that 'hwut.report.wallflowers'
lists, handed to 'hwut.ignore'); the words a shell asked for completion
ended in '\\r' and completed nothing ('test-complete.py').

Here: two streams that end a line as Windows does stand in for stdout and
stderr; 'utf8_streams', which every face calls first, is asked to set them;
what a line then is in bytes is shown.
______________________________________________________________________________
"""
import io
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), *[".."] * 3)))

from hwut.services import _launch   # noqa: E402

real = sys.stdout, sys.stderr
out_bytes, err_bytes = io.BytesIO(), io.BytesIO()
#  Kept by name: a stream let go closes what it writes to.
out_stream = io.TextIOWrapper(out_bytes, encoding="cp1252", newline="\r\n")
err_stream = io.TextIOWrapper(err_bytes, encoding="cp1252", newline="\r\n")
sys.stdout, sys.stderr = out_stream, err_stream
try:
    _launch.utf8_streams()
    print("a line")
    print("a line", file=sys.stderr)
    sys.stdout.flush(); sys.stderr.flush()
finally:
    sys.stdout, sys.stderr = real
ok_f = True
for name, buffer in (("stdout", out_bytes), ("stderr", err_bytes)):
    print("%s: %r" % (name, buffer.getvalue()))
    ok_f = ok_f and buffer.getvalue() == b"a line\n"

#  A FACE STARTED AS A MODULE ('python -m hwut.services...') passes no
#  launcher: its guard sets the streams. MEASURED before (2027-01-02,
#  windows-latest): such a face wrote '\r\n' to stdout and '\n' into the
#  file of its '-o' ('test-sanitize.sh propose').
from hwut.services._exit import guarded   # noqa: E402


def face():
    """RETURN: int, 0. A face's 'main' that says one line."""
    print("a line")
    return 0


module_bytes = io.BytesIO()
module_stream = io.TextIOWrapper(module_bytes, encoding="cp1252",
                                 newline="\r\n")
sys.stdout = module_stream
try:
    guarded("hwut.some-face", face)
    sys.stdout.flush()
finally:
    sys.stdout = real[0]
print("stdout of a face started as a module: %r" % module_bytes.getvalue())
ok_f = ok_f and module_bytes.getvalue() == b"a line\n"
print("%s: a line of a face ends in a line feed, whatever the system's way."
      % ("SUCCESS" if ok_f else "FAILURE"))
print("<hwut-end>")
