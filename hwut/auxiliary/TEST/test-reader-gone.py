#! /usr/bin/env python3
#
# @hwut {
#     title:        "A reader that hung up is known on every system."
#     requirements: ["auxiliary.reader_gone_known_on_every_system"]
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

'hwut.diff ... | head' ends the face without a word (E-55, D-64).

MEASURED before (2027-01-01, windows-latest): there a write into a reader
that hung up raises 'OSError(22, 'Invalid argument')', not
'BrokenPipeError'. The faces took it for a fault: 'hwut.pype a.pype in.txt
| head -1' ended 1 with 99 bytes on stderr, 'hwut.diff | head -1' with a
traceback ('test-book-defects-5.sh pipe-quiet', 'test-book-defects-2.sh
diff-head').

Here: what 'reader_gone_f' answers, by error and system. The proof on
Windows itself are those two cases in the census there.
______________________________________________________________________________
"""
import errno
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), *[".."] * 3)))

from hwut.auxiliary.reader_gone import reader_gone_f   # noqa: E402

PIPE, OTHER = (lambda: True), (lambda: False)
CASE_LIST = [
    ("BrokenPipeError, POSIX",                    BrokenPipeError(),                "posix", OTHER,  True),
    ("BrokenPipeError, Windows",                  BrokenPipeError(),                "nt",    OTHER,  True),
    ("errno 22, Windows, stdout is a pipe",       OSError(errno.EINVAL, "Invalid"), "nt",    PIPE,   True),
    ("errno 22, Windows, stdout is no pipe",      OSError(errno.EINVAL, "Invalid"), "nt",    OTHER,  False),
    ("errno 22 of a named file, Windows",         OSError(errno.EINVAL, "Invalid", "x.txt"), "nt", PIPE, False),
    ("errno 22, POSIX",                           OSError(errno.EINVAL, "Invalid"), "posix", PIPE,   False),
    ("a file that is not there, Windows",         FileNotFoundError(2, "no"),       "nt",    PIPE,   False),
    ("an error that is no OSError, Windows",      ValueError("x"),                  "nt",    PIPE,   False),
]
ok_list = []
for title, error, system, stdout_pipe_f, expected in CASE_LIST:
    answer = reader_gone_f(error, system=system, stdout_pipe_f=stdout_pipe_f)
    ok_list.append(answer == expected)
    print("%-44s -> %s" % (title, "the reader hung up" if answer
                                  else "another error"))
print("%s: a reader that hung up is told from a fault on every system."
      % ("SUCCESS" if all(ok_list) else "FAILURE"))
print("<hwut-end>")
