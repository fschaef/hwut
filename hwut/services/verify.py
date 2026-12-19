"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwut.verify' -- are the records of verdicts what hwut wrote, in
         the place it wrote them? (intend/58 C-3)

    hwut.verify                         every record below '.'
    hwut.verify <directory>...          every record below each
    hwut.verify --wishlist <file>       every record of the directories
                                        the list's targets stand in
    hwut.verify ... --revision=<R>      the records of revision R alone,
                                        'BOOK/<R>.csv': a release's
                                        evidence, beside a desk's records

A RECORD is 'TEST/BOOK/<revision>.csv': the verdicts of one revision,
under a first line that names the tool, the installation, the revision
and the directory, and ends on a checksum:

    # hwut=2.0.0a2 sources=318015fddc570dc7 revision=2406afd dir=services/TEST sign=3f0c9a1e7b25d460

THE REGISTER 'TEST/BOOK/book.csv' is no record: it holds ids, not
verdicts, carries no checksum and is not verified (intend/58 o-3).

THE CHECKSUM ('sign=') is the sha256 of the record's path relative to the
root and its text, CR LF read as LF (engine/bookkeeper/checksum.py). It
tells a file changed or moved BY ACCIDENT. It proves nothing against
intent: the formula is public (intend/58 K-1). A signature, where one is
needed, is made outside hwut.

ONE LINE PER RECORD, in path order:

    ok                  the record sums to its 'sign=' and stands where
                        its first line says
    changed             the record does not sum to its 'sign=', or
                        carries none: a row or the first line was changed
                        after hwut wrote it, it was moved, or it was
                        written before intend/58
    context differs     the first line names another revision than the
                        file, or another directory than where it stands:
                        copied or moved
    no header           not a record of hwut 2

A REVISION NAMED BY HAND ('get_data.revision' fixed, "LUCA") binds a
name, not a state: its records are checked, and their line says so.

NO CHECKOUT: the revision pins the GOOD files -- they are versioned in it
-- so a record is checked by its sum and its context alone, every old
revision's included. 'sources=' names the installation that measured;
it is shown by the record, not judged: an old revision was measured by
an old hwut.

EXIT STATUS:

    0  every record selected is 'ok'
    1  any record is not
    2  refused: no root
    3  no record selected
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
from hwut.engine.bookkeeper.api import (BOOK_DIRECTORY_NAME, checksum,
                                        record_header_db_of, record_split)
from hwut.engine.orchestrator.exploration.tree_explorer \
     import RootConfMissing, root_conf_directory

NAME  = "hwut.verify"
USAGE = ("usage: %s [<directory>...] [--wishlist <file>]... "
         "[--revision=<R>] | --help" % NAME)
HELP  = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip() \
        + "\n\n" + USAGE

#  WHAT HWUT NEVER ENTERS looking for records: its own scratch, the
#  recordings, the nominals.
_SKIPPED_NAME_SET = {"TMP", "OUT", "GOOD", "__pycache__"}
#  THE REGISTER beside the records is no record (intend/58 o-3).
REGISTER_NAME     = "book.csv"

OK         = "ok"
CHANGED    = "changed"
DIFFERS    = "context differs"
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


def _record_path_list(directory, revision=None):
    """
    RETURN: list of str, every record 'BOOK/<revision>.csv' at or below
            'directory' -- of 'revision' alone, where it is not None --,
            the register left out, sorted.
    """
    result = []
    for here, name_list, file_list in os.walk(directory):
        name_list[:] = sorted(n for n in name_list
                              if n not in _SKIPPED_NAME_SET
                              and not n.startswith("."))
        if os.path.basename(here) != BOOK_DIRECTORY_NAME:
            continue
        result.extend(os.path.join(here, name) for name in sorted(file_list)
                      if name.endswith(".csv") and name != REGISTER_NAME
                      and (revision is None or name == revision + ".csv"))
    return result


def _finding(path, root, hand_named_f):
    """
    RETURN: CFinding, what the record at 'path' under 'root' is.
    """
    shown = shown_path(os.path.relpath(path))
    part  = record_split(path)
    if part is None:
        return CFinding(shown, NO_HEADER, "cannot be read")
    header_line, body = part
    header_db = record_header_db_of(header_line)
    if not header_db.get("hwut") or "revision" not in header_db:
        return CFinding(shown, NO_HEADER, "not a record of hwut 2")
    file_revision = os.path.basename(path)[:-len(".csv")]
    if header_db["revision"] != file_revision:
        return CFinding(shown, DIFFERS, "revision=%s, the file names %s"
                        % (header_db["revision"], file_revision))
    standing = shown_path(os.path.relpath(os.path.realpath(os.path.dirname(
                   os.path.dirname(path))),
                   os.path.realpath(root))).replace(os.sep, "/")
    if header_db.get("dir") != standing:
        return CFinding(shown, DIFFERS, "dir=%s, the record stands in %s"
                        % (header_db.get("dir"), standing))
    kind, why = checksum.state_of(root, path, header_line + "\n" + body)
    if kind != checksum.OK: return CFinding(shown, CHANGED, why)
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
        path_list.extend(_record_path_list(directory, request.revision))
    path_list = sorted(set(os.path.realpath(p) for p in path_list))
    if not path_list:
        raise Empty("EMPTY: no record 'BOOK/%s.csv' below %s"
                    % (request.revision or "<revision>",
                       ", ".join("'%s'" % d for d in directory_list)))
    result, root_db = [], {}
    for path in path_list:
        try:
            root = root_conf_directory(os.path.dirname(path))
        except RootConfMissing as error:
            raise Refused("REFUSED: %s" % error) from error
        if root not in root_db:
            root_db[root] = revision.hand_named_f(root)
        result.append(_finding(path, root, root_db[root]))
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
                              if finding.detail and finding.kind != DIFFERS
                              else (": %s" % finding.detail
                                    if finding.detail else "")))
    count = lambda kind: sum(1 for f in finding_list if f.kind == kind)
    write("RESULTS: %i ok, %i changed, %i differs%s"
          % (count(OK), count(CHANGED), count(DIFFERS),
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
