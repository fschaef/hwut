#! /usr/bin/env python3
#
# @hwut {
#     title:    "A tree removed with its write-protected files, on every system"
#     choices {
#         protected { requirements: ["auxiliary.tree_removed_write_protected"] }
#         ignored   { requirements: ["auxiliary.tree_removed_write_protected"] }
#         missing   { requirements: ["auxiliary.tree_removed_write_protected"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'auxiliary/remove_tree' (intend/59 N-19, ruled 2026-12-20).
         MEASURED before (0eb27e78, windows-latest, label windows): about
         20 cases failed in a page's 'shutil.rmtree' of a fixture holding
         a write-protected 'TEST/BOOK/book.csv' -- 'PermissionError:
         [WinError 5] Access is denied'.

CHOICES:

protected  a tree holding a write-protected book and register: removed
           whole.
ignored    a path that does not exist, 'ignore_errors': nothing raised.
missing    a path that does not exist: 'FileNotFoundError', as from
           'shutil.rmtree'.
______________________________________________________________________________
"""
import os
import stat
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "..", ".."))
from hwut.auxiliary.remove_tree import remove_tree            # noqa: E402

READ_ONLY = stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH


def protected():
    """RETURN: None. Prints whether a tree with read-only files is gone."""
    root = tempfile.mkdtemp()
    book = os.path.join(root, "TEST", "BOOK")
    os.makedirs(book)
    for name in ("book.csv", "0eb27e78.csv"):
        path = os.path.join(book, name)
        with open(path, "w") as fh: fh.write("x\n")
        os.chmod(path, READ_ONLY)
    print("write-protected: %s" % all(
          not os.stat(os.path.join(book, n)).st_mode & stat.S_IWUSR
          for n in os.listdir(book)))
    remove_tree(root)
    print("removed:         %s" % (not os.path.exists(root)))


def absent(ignore_errors):
    """RETURN: None. Prints what removing a path that is not there does."""
    path = os.path.join(tempfile.gettempdir(), "hwut-no-such-tree-4711")
    try:
        remove_tree(path, ignore_errors=ignore_errors)
        print("raised:          nothing")
    except OSError as error:
        print("raised:          %s" % type(error).__name__)


if __name__ == "__main__":
    if   sys.argv[1] == "protected": protected()
    elif sys.argv[1] == "ignored":   absent(True)
    elif sys.argv[1] == "missing":   absent(False)
    print("<hwut-end>")
