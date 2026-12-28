"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.report.list' COMMAND LINE -- print, one per line, every
         test application and choice the given wish selects.

prints

    ./<path>/<test-app> [<choice>]

THE ROUND TRIP CLOSES. What this face PRINTS is what '--wishlist'
READS, so an author asks once, prunes and comments the file, and keeps
it as text:

    hwut.report.list --fail > messaging.txt     ask
    $EDITOR messaging.txt                    prune, comment
    hwut.run --wishlist messaging.txt        spend

'messaging.txt' then names a suite BY INTENT, not by pattern -- 'the
tests that quick-check the messaging framework' -- which is a thing a
person maintains and a glob is not.

THE PATHS ARE WRITTEN FROM THE CALLER'S DIRECTORY (ruled 2026-10-09,
f-7, and again 2026-11-29), whatever '--directory' asks: standing in
'hwut/' and asking '--directory=services/TEST', a line reads
'./services/TEST/test-x.py'. So a line can be copied into the shell
where it was printed, and a list saved where it was asked reads back
the same runs: a wishlist read back resolves './' against the
DIRECTORY OF THE WISHLIST FILE.

WHAT IS PRINTED IS A TARGET, not a report: no verdict, no time, no
count. A comment an author adds is theirs; this face adds none, so
that its output may be redirected into a file without editing.

A CHOICE-LESS TEST prints its file alone -- which, read back, means
every choice of it, as a bare target always has (R-34).

WHAT THE RUN FAILS BEFORE ANYTHING RUNS is printed too, after its
directory's cases (services E-171): a test the book records and the
directory no longer declares ('in book, no such test'), a header that
does not parse. 'hwut.run' counts each as a failing case whatever the
wish, and 'hwut.report' reports it; this list names it, so the three
faces agree. 'hwut.remove <test>' forgets a test that is gone on
purpose.

EXIT STATUS (E-1, services/_exit.py):
    0  the wish selected at least one case, and they are printed
    2  the command line cannot be read
    3  the command line reads, and selects nothing
______________________________________________________________________________
"""
from ..face import write_refusal
import os
import sys
from   dataclasses import dataclass, field

from ....engine.orchestrator.exploration.task_list import SelectionError
from ....engine.orchestrator.exploration import selection
from ..labels import view_at
from ..labels._file import LabelFileError
from   hwut.engine.orchestrator.exploration.tree_explorer \
                                                     import RootConfMissing
from ....engine.orchestrator.plan.wish import (HELP as WISH_HELP, REVISION_USAGE_TOKEN,
                                                             WishError,
                                                             parse_wish,
                                                             with_targets,
                                                             Wish)
from ..._exit import E_ExitCode
from ..._target import entered
from ..cmdline import (face_parser, usage_of,
                                                             parse_or_refuse)
from ..face import Refused, Fault, answered
from hwut.auxiliary.shown_path import shown_path


#  THE STANDARD READER (E-84): the parser IS the vocabulary and the
#  usage line is generated from it.
PARSER = face_parser("hwut.report.list",
                     "Print every case the wish selects as a wishlist "
                     "line, fit to redirect into a file.",
                     word_help="a test, a test and a choice, a file glob "
                               "and a choice glob",
                     word_metavar="[<file-glob> [choice-glob]...]",
                     shared_token_tuple=(REVISION_USAGE_TOKEN,))
PARSER.add_argument("--directory", default=None,
                    help="ONE test directory (default: the tree below "
                         "the cwd)")
#  '--format text|json' (intend/55 o-2): read before the parser, named
#  in the usage.
PARSER.add_argument("--format", default="text", metavar="text|json")
ARG_DB = {"--directory": True, "--format": ("text", "json")}
USAGE  = usage_of(PARSER, ARG_DB)

#  The licence line and the rule are the FILE'S, not the face's.
HELP = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip() \
       + "\n\n" + WISH_HELP + "\n" + USAGE


def target_line(relative_directory, source_file, choice):
    """
    RETURN: str, the case written as a wishlist line --
            './<path>/<file>' or './<path>/<file> <choice>'.

    The leading './' is not decoration: it is what marks the path as
    the LIST'S OWN, so that reading the file back resolves it against
    the file's directory rather than the reader's.
    """
    where = relative_directory.replace(os.sep, "/").strip("/")
    if where in ("", "."): path = "./%s" % source_file
    else:                  path = "./%s/%s" % (where, source_file)
    return path if choice is None else "%s %s" % (path, choice)


def line_tuple_of(root, wish, warning_list=None, ground=None):
    """
    YIELD: [0] str  one wishlist line per selected case, in WALK ORDER
                    -- the order a run would take them, so a list read
                    top to bottom reads as the run reads -- its path
                    written from 'ground' (the walk's root where None).

    Raises SelectionError where the wish names what the tree does not
    hold -- refused at the door, as everywhere.
    """
    if warning_list is None: warning_list = []
    #  FROM THE CALLER'S DIRECTORY: the walk's directories are relative
    #  to 'root'; written from 'ground' where one is given.
    def line_of(where, source_file, choice):
        """RETURN: str, the wishlist line of a case of the walk's
        directory 'where', written from 'ground'."""
        if ground is not None:
            where = shown_path(os.path.relpath(os.path.join(root, where), ground))
        return target_line(where, source_file, choice)

    found = selection.of_tree(root, wish, view_at(root))
    warning_list.extend(found.warning_tuple)
    #  WHAT THE RUN FAILS BEFORE ANYTHING RUNS (services E-128, E-171): a
    #  test the book records and the directory no longer declares, a
    #  header that does not parse. The run counts each as a failing case
    #  whatever the wish, and 'hwut.report' reports it; so this list
    #  names it too, after its directory's selected cases. MEASURED
    #  before: 'hwut.run' and 'hwut.report --fail' counted
    #  'test-sanitize-relations.py', 'hwut.report.list --fail' did not.
    from ....engine.orchestrator.run.orchestrate import unstood_tuple
    def unstood_line_list(where):
        """RETURN: list[str], the wishlist lines of the cases the
                   directory 'where' fails before anything runs, each
                   once: a test whose header does not parse and which the
                   book knows is unstood twice over, broken and vanished
                   (intend/80 o-9), and still one line of a wishlist."""
        result = found.result_db.get(where)
        if result is None: return []
        line_db = {}
        for name, _ in unstood_tuple(os.path.join(root, where),
                                     result.app_set,
                                     tuple(result.fault_list),
                                     result.conf_fault_tuple):
            test, _, choice = name.partition(" ")
            line_db.setdefault(line_of(where, test, choice or None))
        return list(line_db)

    #  THE WALK'S 'directory' IS RELATIVE to the root -- the very form a
    #  wishlist line carries. A directory's pre-run failures follow its
    #  selected cases; a directory none of whose cases was selected
    #  follows the walk, in name order.
    previous = None
    said_set = set()
    for entry in found.case_list:
        if previous is not None and entry.directory != previous:
            yield from unstood_line_list(previous)
        previous = entry.directory
        said_set.add(entry.directory)
        yield line_of(entry.directory, entry.case.source_file,
                          entry.case.choice)
    if previous is not None:
        yield from unstood_line_list(previous)
    for where in sorted(set(found.result_db) - said_set):
        yield from unstood_line_list(where)


@dataclass(frozen=True)
class Request:
    """WHAT WAS ASKED of 'hwut.report.list' (E-101): the directory, the
    wish, and the GROUND the lines are written from -- the face's caller's
    directory; empty, a library call: the directory asked."""
    directory: str  = "."
    wish:      Wish = field(default_factory=Wish)
    ground:    str  = ""


@dataclass(frozen=True)
class Result:
    """WHAT HAPPENED: the wishlist lines in walk order, and whatever the
    selection warned about."""
    line_tuple:    tuple = ()
    warning_tuple: tuple = ()


def request_of(wish, directory, word_list, ground=""):
    """RETURN: Request, the record of a Wish, a directory and the ground
               its lines are written from ('' = the directory)."""
    return Request(
        directory = directory,
        wish      = with_targets(wish, list(word_list)),
        ground    = ground
    )


def wish_of(request):
    """RETURN: Wish, the engine's, as 'request' states it."""
    return request.wish


def do(request):
    """
    RETURN: Result, the wishlist lines the request selects, in walk
            order, and the selection's warnings.

            An EMPTY selection is a Result with no line and whatever
            the selection warned: the caller decides what that means.

    RAISES: Refused, where the directory does not stand, no root conf
            is above it, or the wish names what the tree does not hold;
            Fault, where a label file cannot be read.

    IT NEVER PRINTS (E-101).
    """
    directory = request.directory or "."
    if not os.path.isdir(directory):
        raise Refused("REFUSED: the directory '%s' does not exist" % shown_path(directory))
    warning_list = []
    try:
        line_list = list(line_tuple_of(os.path.abspath(directory),
                                       wish_of(request), warning_list,
                                       request.ground or None))
    except (RootConfMissing, SelectionError) as error:
        raise Refused("REFUSED: %s" % error) from error
    except LabelFileError as error:
        raise Fault("FAULT: %s" % error) from error
    #  AN EMPTY SELECTION STILL WARNED: the warning says WHY nothing
    #  stands ('the glob met only runs the standard label silences'),
    #  so it is the answer, not a casualty of it. MEASURED: raising
    #  Empty before it was written lost that line from the page.
    return Result(line_tuple=tuple(line_list),
                  warning_tuple=tuple(warning_list))


def printed(result, write):
    """RETURN: E_ExitCode, OK where a line stands, EMPTY else. The
               warnings, then the lines -- the page 'hwut.report.list' has
               always written."""
    for text in result.warning_tuple: write(text)
    for line in result.line_tuple:    write(line)
    return E_ExitCode.OK if result.line_tuple else E_ExitCode.EMPTY


def printed_json(result, write):
    """RETURN: E_ExitCode, as 'printed'. The same answer as one structure
    (intend/55 o-2): each wishlist line -- the name '--wishlist' reads
    back (R10) -- with its test path and choice; the warnings."""
    from ..machine import envelope, dumped
    case_list = []
    for line in result.line_tuple:
        path, _, choice = line.partition(" ")
        case_list.append({"line": line, "test": path,
                          "choice": choice or None})
    write(dumped(envelope("hwut.report.list",
                          {"case_list": case_list,
                           "warnings": list(result.warning_tuple)})))
    return E_ExitCode.OK if result.line_tuple else E_ExitCode.EMPTY


def main(argv=None, write=None):
    """
    RETURN: E_ExitCode, the exit status (E-1): OK where at least one
            case was selected and printed, REFUSED where the command
            line cannot be read, EMPTY where it reads and selects
            nothing.

    An EMPTY selection prints nothing at all -- not a note, not a
    blank line. The status carries the news, and the output stays fit
    to redirect into a file.
    """
    if write is None: write = print
    if argv is None:  argv  = sys.argv[1:]
    if "--help" in argv:
        from ..._core import man_page
        write(man_page("hwut.report.list", HELP))
        return E_ExitCode.OK
    from ..machine import format_word_of
    format_word, argv = format_word_of(list(argv))
    if format_word is None:
        write_refusal(write, "REFUSED: '--format' takes text or json",
                      USAGE)
        return E_ExitCode.REFUSED

    try:
        wish, rest_list = parse_wish(argv, revision_f=True)
    except WishError as error:
        write_refusal(write, "REFUSED: %s" % error, USAGE)
        return E_ExitCode.REFUSED

    arguments, completion_f = parse_or_refuse(
        PARSER, rest_list, lambda text: write(text), ARG_DB)
    if completion_f:      return E_ExitCode.OK
    if arguments is None:
        write(USAGE)
        return E_ExitCode.REFUSED
    directory = arguments.directory or "."
    word_list = arguments.word
    #  A TEST NAMED BY PATH IS ENTERED ('services/_target.py', E-47).
    found = entered(word_list, directory, write, USAGE)
    if found is None: return E_ExitCode.REFUSED
    directory, word_list = found
    if not os.path.isdir(directory):
        write("REFUSED: the directory '%s' does not exist" % shown_path(directory))
        write(USAGE)
        return E_ExitCode.REFUSED

    #  THE FACE WRITES FROM ITS CALLER'S DIRECTORY; a library call keeps
    #  the directory asked, so no caller's place enters its lines.
    return answered(do, request_of(wish, directory, word_list, os.getcwd()),
                    write, printed_json if format_word == "json"
                           else printed)


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded("hwut.report.list", main))

