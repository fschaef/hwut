#! /usr/bin/env python3
#
# @hwut {
#     title:    "The book's own directory: BOOK/book.csv, the one before read once"
#     choices {
#         fresh   { requirements: ["engine.bookkeeper.book_directory"] }
#         legacy  { requirements: ["engine.bookkeeper.book_directory_legacy"] }
#         readers { requirements: ["engine.bookkeeper.book_directory_legacy"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHERE THE BOOK STANDS (intend/53 V-15; RATIONALE B-34).
         MEASURED before (2388850): the book stood in 'GOOD/book.csv',
         beside the nominals.

CHOICES:

fresh    a directory without a book: the first record lands in
         'BOOK/book.csv'; 'GOOD/' holds no book.
legacy   a directory whose book stands in 'GOOD/book.csv': read as it
         is, its rows and its register kept, and moved to 'BOOK/book.csv'
         at the first write -- the old file gone (B-10's rule).
readers  'standing_book_path', the door every reader outside the
         bookkeeper asks: the new place, else the old, else none.
______________________________________________________________________________
"""
import os
import sys
import stat
import tempfile

import config                                            # noqa: F401

from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.engine.bookkeeper.api import (Bookkeeper, book_path_of,
                                        standing_book_path)

LEGACY_BOOK = ("# vut-register 5 generation:2 apps:1 marks:0=2\n"
               "test;choice;verdict;report;stain;test_id;choice_id\n"
               "test-a.sh;x;true;ok;;0;0\n"
               ";y;false;not-equivalent-diverged;;0;1\n")



def _removed(directory):
    """
    RETURN: None. 'directory' and all below it removed -- a book hwut
            made read-only (B-24) first made writable: Windows removes
            no read-only file (MEASURED 2026-12-17, windows-latest:
            'WinError 5' on 'BOOK/book.csv').
    """
    for base, _, file_list in os.walk(directory):
        for name in file_list:
            os.chmod(os.path.join(base, name), stat.S_IRUSR | stat.S_IWUSR)
    remove_tree(directory)

def _directory():
    """RETURN: str, a fresh empty TEST directory with an empty GOOD/."""
    root = tempfile.mkdtemp(prefix="hwut-book-place-")
    directory = os.path.join(root, "TEST")
    os.makedirs(os.path.join(directory, "GOOD"))
    return directory


def _listing(directory):
    """RETURN: None. Which of the two places holds a book, and what the
    new one says."""
    for where in ("GOOD/book.csv", "BOOK/book.csv"):
        print("    %-14s %s" % (where, "stands"
                                if os.path.exists(os.path.join(directory, where))
                                else "-"))
    path = book_path_of(directory)
    if path.exists():
        for line in path.read_text().splitlines():
            print("        | %s" % line)


def fresh():
    directory = _directory()
    try:
        print("## before")
        _listing(directory)
        Bookkeeper(directory)._write_book({})
        print("## after the first write")
        _listing(directory)
    finally:
        _removed(os.path.dirname(directory))


def legacy():
    directory = _directory()
    try:
        with open(os.path.join(directory, "GOOD", "book.csv"), "w") as fh:
            fh.write(LEGACY_BOOK)
        print("## a book in GOOD/")
        _listing(directory)
        keeper = Bookkeeper(directory)
        content = keeper.book()
        print("## read: %s" % ", ".join("%s [%s]" % (test, choice)
                                         for test in sorted(content)
                                         for choice in sorted(
                                             content[test]["choices"])))
        keeper._write_book(content)
        print("## after the first write")
        _listing(directory)
    finally:
        _removed(os.path.dirname(directory))


def readers():
    directory = _directory()
    try:
        def said(label):
            path = standing_book_path(directory)
            print("    %-24s %s" % (label, "None" if path is None
                                    else os.path.relpath(str(path), directory)
                                        .replace(os.sep, "/")))
        said("no book")
        with open(os.path.join(directory, "GOOD", "book.csv"), "w") as fh:
            fh.write(LEGACY_BOOK)
        said("GOOD/book.csv")
        os.makedirs(os.path.join(directory, "BOOK"))
        with open(os.path.join(directory, "BOOK", "book.csv"), "w") as fh:
            fh.write(LEGACY_BOOK)
        said("both")
    finally:
        _removed(os.path.dirname(directory))


if __name__ == "__main__":
    {"fresh": fresh, "legacy": legacy, "readers": readers}[sys.argv[1]]()
    print("<hwut-end>")
