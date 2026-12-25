"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwut.verify' -- are the verdicts what hwut wrote, in the place
         it wrote them? (intend/58 C-3; the file of intend/75)

    hwut.verify                         every verdict file below '.'
    hwut.verify <directory>...          every verdict file below each
    hwut.verify --wishlist <file>       the verdict files of the
                                        directories the list's targets
                                        stand in
    hwut.verify ... --revision=<R>      only the files that hold a line
                                        naming revision R

A VERDICT FILE is 'TEST/BOOK/hwut-verdicts.csv': one line per run and
variant, each naming the revision it was given on and the hwut that gave
it, and ending on a check (engine/bookkeeper/revision_record.py):

    test;choice;variant;verdict;revision;hwut;env;report;time;check

THE REGISTER 'TEST/BOOK/book.csv' holds ids, not verdicts, and is not
verified (intend/58 o-3).

THE CHECK is six signs over the directory relative to the root and the
line. It tells a line changed or moved BY ACCIDENT -- a line copied into
another directory's file does not sum. It proves nothing against intent:
the formula is public (intend/58 K-1). A signature, where one is needed,
is made outside hwut.

ONE LINE PER FILE, in path order:

    ok                  every line sums to its check
    changed             lines do not sum, or have not their ten cells:
                        changed after hwut wrote them, or copied from
                        another directory. Their count is said
    no header           the first line is not hwut's: not a verdict file
                        of this hwut -- or one of the form before, whose
                        lines name a run by its id; it is said so, and
                        the next run writes the file anew

A REVISION NAMED BY HAND ('get_data.revision' fixed, "LUCA") binds a
name, not a state: its files are checked, and their line says so.

EXIT STATUS:

    0  every file selected is 'ok'
    1  any file is not
    2  refused: no root
    3  no file selected
______________________________________________________________________________
"""
import glob
import os
import sys
from dataclasses import dataclass

from ._exit    import E_ExitCode
from .lib.face import Refused, Empty, answered, write_refusal
from hwut.auxiliary import revision
from hwut.auxiliary.shown_path import shown_path
from hwut.engine.bookkeeper.api import (BOOK_DIRECTORY_NAME, VERDICT_FILE_NAME,
                                        record_dir_name_of, record_read)
from hwut.engine.orchestrator.exploration.tree_explorer \
     import RootConfMissing, root_conf_directory

NAME  = "hwut.verify"
USAGE = ("usage: %s [<directory>...] [--wishlist <file>]... "
         "[--revision=<R>] | --help" % NAME)
HELP  = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip() \
        + "\n\n" + USAGE

#  WHAT HWUT NEVER ENTERS looking for records: its own scratch, the
#  recordings, the nominals.
_SKIPPED_NAME_SET = {"TMP", "OUT", "GOOD", "BOOK", "__pycache__"}

OK         = "ok"
CHANGED    = "changed"
NO_HEADER  = "no header"


@dataclass(frozen=True, slots=True)
class Request:
    """What was asked: the directories, the wishlists' files, and the
    revision whose records alone are checked (None: every record)."""
    directory_tuple: tuple
    wishlist_tuple:  tuple
    revision:        str = None


@dataclass(frozen=True, slots=True)
class CFinding:
    """One record's line: its 'path' as shown, its 'kind', and 'detail'
    (empty where none)."""
    path:   str
    kind:   str
    detail: str


def _wishlist_directory_list(file_name):
    """
    RETURN: list of str, the directories the targets of the wishlist
                 'file_name' stand in -- './' lines from the list's own
                 directory, others from the current one; '#' and '!'
                 lines left out
            raises Refused, where the file cannot be read.
    """
    try:
        with open(file_name, encoding="utf-8") as handle:
            line_list = handle.read().splitlines()
    except OSError as error:
        raise Refused("REFUSED: wishlist '%s' cannot be read -- %s"
                      % (file_name, error))
    ground = os.path.dirname(os.path.abspath(file_name))
    result = []
    for line in line_list:
        word_list = line.split()
        if not word_list or word_list[0].startswith(("#", "!")): continue
        target = word_list[0]
        path   = os.path.join(ground, target) if target.startswith("./") \
                 else target
        if not path.endswith("/") and not os.path.isdir(path):
            path = os.path.dirname(path) or "."
        result.extend(sorted(glob.glob(path.rstrip("/") or ".")))
    return result


def _record_path_list(directory):
    """
    RETURN: list of str, every verdict file 'BOOK/hwut-verdicts.csv' at or
            below 'directory', sorted.
    """
    result = []
    for here, name_list, _ in os.walk(directory):
        path = os.path.join(here, BOOK_DIRECTORY_NAME, VERDICT_FILE_NAME)
        if os.path.isfile(path): result.append(path)
        name_list[:] = sorted(n for n in name_list
                              if n not in _SKIPPED_NAME_SET
                              and not n.startswith("."))
    return result


def _finding(path, root, hand_named_f, revision_name=None):
    """
    RETURN: CFinding, what the verdict file at 'path' under 'root' is;
            None, where 'revision_name' is asked for and no line of the
            file names it.
    """
    shown    = shown_path(os.path.relpath(path))
    dir_name = record_dir_name_of(os.path.dirname(os.path.dirname(path)),
                                  root)
    record   = record_read(path, dir_name)
    if revision_name is not None \
       and all(line.revision != revision_name for line in record.line_list) \
       and record.head_f and not record.broken_n:
        return None
    if record.former_f:
        return CFinding(shown, NO_HEADER, "of the form before: its lines "
                        "name runs by their id, not by test and choice -- "
                        "not read; the next run writes it anew")
    if not record.head_f:
        return CFinding(shown, NO_HEADER, "not a verdict file of hwut")
    if record.broken_n:
        return CFinding(shown, CHANGED, "%i line(s) do not sum to their "
                        "check" % record.broken_n)
    return CFinding(shown, OK,
                    "hand-named revision: a name, not a state"
                    if hand_named_f else "")


def do(request):
    """
    RETURN: list of CFinding, one per record selected, in path order
            raises Refused, where a directory stands under no root;
                 Empty, where no record is selected.
    """
    directory_list = list(request.directory_tuple)
    for file_name in request.wishlist_tuple:
        directory_list.extend(_wishlist_directory_list(file_name))
    if not directory_list: directory_list = ["."]
    path_list = []
    for directory in directory_list:
        if not os.path.isdir(directory):
            raise Refused("REFUSED: no such directory '%s'" % directory)
        path_list.extend(_record_path_list(directory))
    path_list = sorted(set(os.path.realpath(p) for p in path_list))
    result, root_db = [], {}
    for path in path_list:
        try:
            #  THE TEST DIRECTORY, not its 'TMP': hwut's scratch is no
            #  ground a root is looked up from.
            root = root_conf_directory(os.path.dirname(os.path.dirname(path)))
        except RootConfMissing as error:
            raise Refused("REFUSED: %s" % error) from error
        if root not in root_db:
            root_db[root] = revision.hand_named_f(root)
        finding = _finding(path, root, root_db[root], request.revision)
        if finding is not None: result.append(finding)
    if not result:
        raise Empty("EMPTY: no verdict file '%s/%s'%s below %s"
                    % (BOOK_DIRECTORY_NAME, VERDICT_FILE_NAME,
                       (" with a line of revision %s" % request.revision)
                       if request.revision else "",
                       ", ".join("'%s'" % d for d in directory_list)))
    return result


def _printed(finding_list, write):
    """
    RETURN: E_ExitCode, OK where every finding is 'ok', FAULT else --
            one line per finding, then the counts.
    """
    width = max(len(f.path) for f in finding_list)
    for finding in finding_list:
        write("%-*s  %s%s" % (width, finding.path, finding.kind,
                              (" -- %s" % finding.detail)
                              if finding.detail else ""))
    count = lambda kind: sum(1 for f in finding_list if f.kind == kind)
    write("RESULTS: %i ok, %i changed%s"
          % (count(OK), count(CHANGED),
             (", %i no header" % count(NO_HEADER)) if count(NO_HEADER)
             else ""))
    return E_ExitCode.OK if count(OK) == len(finding_list) \
           else E_ExitCode.FAULT


def main(argv=None, write=None):
    """
    RETURN: E_ExitCode, the status of the verification (see EXIT STATUS);
            REFUSED where the command line does not read.
    """
    if write is None: write = print
    if argv is None:  argv = sys.argv[1:]
    if "--help" in argv or "-h" in argv:
        from ._core import man_page
        write(man_page(NAME, HELP))
        return E_ExitCode.OK
    directory_list, wishlist_list, revision = [], [], None
    argument_list = list(argv)
    while argument_list:
        word = argument_list.pop(0)
        if word == "--wishlist":
            if not argument_list:
                write_refusal(write, "REFUSED: '--wishlist' names no file",
                              USAGE)
                return E_ExitCode.REFUSED
            wishlist_list.append(argument_list.pop(0))
        elif word.startswith("--wishlist="):
            wishlist_list.append(word[len("--wishlist="):])
        elif word.startswith("--revision=") and word[len("--revision="):]:
            revision = word[len("--revision="):]
        elif word.startswith("-"):
            write_refusal(write, "REFUSED: '%s' does not take: %s"
                          % (NAME, word), USAGE)
            return E_ExitCode.REFUSED
        else:
            directory_list.append(word)
    return answered(do, Request(tuple(directory_list), tuple(wishlist_list),
                                revision),
                    write, _printed, USAGE)


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ._exit import guarded
    sys.exit(guarded(NAME, main, sys.argv[1:]))
