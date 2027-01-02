"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.requirements.report' COMMAND LINE -- per requirement id, its
         state, its verdict and the test runs that link it; then the
         links that name no requirement (spec/47 2.3).

    hwut.requirements.report [<id> | <glob>]... [--test-to-requirement]
                         [--requirement-to-test] [--format=text|json]
                         [--out=<file>] [--directory=<path>]

WHAT IS READ, at the root that bounds the tree ('HWUT_ROOT/setup.conf'):

    HWUT_ROOT/requirement_db.csv    the requirement ids -- 'requirements { source =
                                "<file>" }' names another file
    a test's '@hwut { }' block  requirements = ["<id>", "$p.<id>"]

    hwut knows the ids and nothing of how they are structured: no tree,
    no folding, no attributes. Where no file of ids stands, the face says
    so and ends with exit 0.

THE PAGE: one line per row, in the file's order -- its ReqIF id, its
requirement id in brackets where it has one -- its state and verdict; under
it the runs that link it by either id, each with what the record of
the revision read says ('BOOK/<revision>.csv', intend/53):

    HWUT-0001 (play.ship.coast)   implemented ok
        [PASS] <path>/TEST/<test> [<choice>]
    SR-4711                       open untested

    IMPLEMENTED where a run links the row, else OPEN. The verdict is the
    worst of its runs': fail, then untested (a run without a verdict),
    then ok; an open id is untested. The counts close the page. The
    whole project below the root is read whichever directory the face is
    called in; every path is written from the caller's directory.

<id>, <glob>: THE ROWS ASKED, by ReqIF id or requirement id ('~' the feature
column alone); '*' and '?' as fnmatch -- '*' crosses '.' and ':', so
'play.ship.*' is everything below 'play.ship'; several are a union; no
OUTSIDE. An id or a glob that selects no row is refused, with
the nearest ids.

--test-to-requirement: THE LINKS AS A TABLE, one per TEST directory whose
runs link a feature, in place of the ids -- a row per test run, a column
per feature linked there, the run's verdict where it links:

    <path>/TEST                    #1    #2
    test-pair.sh [plain]           PASS  .
    test-pair.sh [gap]             FAIL  FAIL
    test-pair.sh [odd]             .     .     <- NONSENSE?
      #1 a.line_pairing   implemented fail
      #2 a.missing_side   implemented fail

    '--directory=<path>' prints the tables of the TEST directories at
    and below that path only.

--requirement-to-test: PER ID WITH A RUN, THE RUNS THAT LINK IT; '(no run)'
under an open one.

--revision=<R>: THE VERDICTS OF REVISION R ('BOOK/<R>.csv'), in place of
the revision of now (intend/53 V-11). A run without a row there is
'untested', and so is a feature it alone would prove (N-6).

--format json: ONE OBJECT for scripts and CI, and for hwurq, on stdout --
or into '--out=<file>' (intend/55 o-2; '--json=<file>' is gone):

    "format"    1 -- raised on every change a reader must know of
    "face"      "hwut.requirements.report"
    "hwut"      hwut's version
    "root"      the root, from the directory asked
    "requirements"  every row in the file's order: "reqif_id", "requirement"
                (null where none), "state", "verdict", "runs"
                [{"directory", "test", "choice", "verdict"}]
    "outside"   the links that name no requirement: "run", "link", "reason"

    The same project gives the same bytes.

OUTSIDE, named below the ids:

    a link that names no id -- the nearest ids named, and the new id
        where 'HWUT_ROOT/requirement-old-to-new.csv' knows the old spelling
    a link that names a definition ('+g.m'): links name implementations
    a link whose '$<name>' no 'hwut.conf' above names
    NONSENSE?  a test run that links to no requirement, in a TEST directory
        whose other runs link one. No failure -- its verdict stands.
    a project of its own below (an inner 'HWUT_ROOT/setup.conf'), whose
        links are its own

    The test runs never depend on their links; this face does.

The verdicts are those of the revision read: nothing is run.

EXIT STATUS (the face's own, intend/55 o-6)
    0    the page was printed -- links that name no requirement are in it,
         under OUTSIDE; or no file of requirement ids stands
    2    the command line cannot be read, no root bounds the tree, the
         file of ids is faulty, or an id or a glob selects no row
    3    no TEST directory stands below the root
______________________________________________________________________________
"""
from hwut.auxiliary.shown_path import shown_path
import os
import sys
from   dataclasses import dataclass

from ..._exit import E_ExitCode
from ..face   import Refused, Empty, answered, write_refusal
from   hwut.engine.orchestrator.exploration.tree_explorer \
                                 import RootConfMissing, root_conf_directory
from   hwut.auxiliary import revision
from   hwut.auxiliary.requirement_spelling import refusal_text, successor_of
from   hwut.engine.orchestrator.exploration.feature_db \
                                 import (feature_db_of, FeatureDbFault,
                                         source_of, shown_of, nearest_text,
                                         old_table_of)
from   hwut.engine.orchestrator.exploration.feature_link \
                                 import (link_view_of, LinkRefused,
                                         IMPLEMENTED, OPEN, OK, FAIL,
                                         UNTESTED)

FACE  = "hwut.requirements.report"
USAGE = ("usage: hwut.requirements.report [<id> | <glob>]... "
         "[--test-to-requirement] [--requirement-to-test] [--format=text|json] "
         "[--out=<file>] "
         "[--revision=<R>] [--directory=<path>] [--help]")

#  THE FORMAT OF THE JSON (spec/47 2.3): raised on every change a reader
#  -- hwurq above all -- must know of.
JSON_FORMAT = 2               # 2: "requirements", "requirement" (intend/64)

_INDENT = "    "
_ID_WIDTH_MAX = 56


@dataclass(frozen=True)
class Request:
    """WHAT WAS ASKED of 'hwut.requirements.report': the directory the project
    is read from; 'id_tuple' the ids and globs that cut the page, empty:
    every id; 'test_to_feature_f' the links as tables per TEST directory,
    'feature_to_test_f' the runs per id, either in place of the ids;
    'json_f' the JSON in place of the page; 'json_path' the file it is
    written to, None: stdout."""
    directory:         str        = "."
    id_tuple:          tuple      = ()
    test_to_feature_f: bool       = False
    feature_to_test_f: bool       = False
    json_path:         str | None = None
    json_f:            bool       = False


@dataclass(frozen=True)
class Result:
    """WHAT HAPPENED: the page's lines, how many ids stand in each state
    -- (state, n): IMPLEMENTED, OPEN, OK, FAIL, UNTESTED -- and how many
    links name no requirement."""
    line_tuple:  tuple = ()
    count_tuple: tuple = ()
    outside_n:   int   = 0


def run_text(path, test, choice):
    """RETURN: str, a test run as the page addresses it:
    '<path>/<test>' or '<path>/<test> [<choice>]'."""
    where = test if path == "." else "%s/%s" % (path, test)
    return where if choice is None else "%s [%s]" % (where, choice)


def name_text(feature):
    """RETURN: str, a row as the page names it: 'SR-4711' or
    'HWUT-0001 (play.ship.coast)'."""
    return "%s (%s)" % (feature.id, feature.name) if feature.name \
           else feature.id


def state_text(feature):
    """RETURN: str, 'implemented ok', 'open untested', ... of a
    feature_link.CFeature."""
    return "%s %s" % (feature.state, feature.verdict)


def count_text(count_db):
    """RETURN: str, '<n> implemented, <n> open; <n> ok, <n> fail, <n>
    untested'."""
    return "%i implemented, %i open; %i ok, %i fail, %i untested" % tuple(
        count_db[each] for each in (IMPLEMENTED, OPEN, OK, FAIL, UNTESTED))


def _id_line_list(view, feature_tuple):
    """RETURN: list[str], per feature its id and state, its runs under
    it."""
    width = min(max([len(name_text(each)) for each in feature_tuple]
                    + [1]), _ID_WIDTH_MAX)
    line_list = []
    for each in feature_tuple:
        line_list.append("%-*s   %s" % (width, name_text(each),
                                        state_text(each)))
        line_list += ["%s[%s] %s" % (_INDENT, run.verdict,
                                     run_text(view.run_path(run.path),
                                              run.test, run.choice))
                      for run in each.run_tuple]
    return line_list


def feature_to_test_line_list(view, feature_tuple):
    """RETURN: list[str], per id its state, then the runs that link it;
    '(no run)' where none does."""
    line_list = []
    for each in feature_tuple:
        line_list.append("%s   [%s]" % (name_text(each), state_text(each)))
        if not each.run_tuple:
            line_list.append("%s(no run)" % _INDENT)
        line_list += ["%s[%s] %s" % (_INDENT, run.verdict,
                                     run_text(view.run_path(run.path),
                                              run.test, run.choice))
                      for run in each.run_tuple]
    return line_list


def matrix_line_list(view, path):
    """RETURN: list[str], the links of one TEST directory as a table: a
    row per test run, a column per feature its runs link ('#<n>', n
    counting the features in the order the directory first links them),
    the run's verdict where it links and '.' where it does not;
    '<- NONSENSE?' behind a run that links to none; then the features by
    column, id and state -- 'names no requirement' where the file holds none.
    Empty where no run of the directory links one."""
    test_directory = view.relation.test_directory_db[path]
    if not test_directory.linking_f(): return []
    column_list = []
    for _, _, feature_id in test_directory.link_tuple:
        if feature_id not in column_list: column_list.append(feature_id)
    head_list = ["#%i" % (column + 1) for column in range(len(column_list))]
    cell_db   = {}               # (test, choice) -> {column: verdict}
    for test, choice, feature_id in test_directory.link_tuple:
        cell_db.setdefault((test, choice), {})[
            column_list.index(feature_id)] = \
            test_directory.verdict_db[(test, choice)]
    shown     = view.run_path(path)
    name_list = [run_text(".", test, choice)
                 for test, choice in test_directory.run_tuple]
    width_0   = max([len(name) for name in name_list] + [len(shown)])
    width     = max([len(head) for head in head_list]
                    + [len(verdict) for row in cell_db.values()
                       for verdict in row.values()] + [1])

    def row(first, cell_list, tail=""):
        """RETURN: str, one table row, cells left-aligned in columns."""
        return ("%-*s  %s%s" % (width_0, first,
                                "  ".join("%-*s" % (width, cell)
                                          for cell in cell_list),
                                tail)).rstrip()

    line_list = [row(shown, head_list)]
    for name, key in zip(name_list, test_directory.run_tuple):
        linked = cell_db.get(key, {})
        line_list.append(row(name, [linked.get(column, ".")
                                    for column in range(len(column_list))],
                             "" if linked else "  <- NONSENSE?"))
    feature_db = {each.id: each for each in view.feature_tuple}
    name_width = max(len(each) for each in column_list)
    head_width = max(len(head) for head in head_list)
    for head, feature_id in zip(head_list, column_list):
        feature = feature_db.get(view.db.row_of(feature_id))
        state   = state_text(feature) if feature is not None \
                  else "names no requirement"
        line_list.append("  %-*s %-*s  %s" % (head_width, head, name_width,
                                              feature_id, state))
    return line_list


def inner_note_list(view):
    """RETURN: list[str], one note per OUTERMOST inner 'HWUT_ROOT/setup.conf'
    below the root -- a project of its own, whose links this page does
    not read (E-200) -- the path from the caller's directory."""
    from hwut.engine.orchestrator.exploration.tree_explorer \
        import inner_root_tuple, inner_root_note
    found = []
    for path in inner_root_tuple(view.top):
        if any(path.startswith(outer + os.sep) for outer in found): continue
        found.append(path)
    return [inner_root_note(view.run_path(shown_path(
                                os.path.relpath(path, view.top))))
            [len("NOTE  "):] for path in found]


def outside_line_list(view):
    """RETURN: list[str], the OUTSIDE block: the links that name no
    feature, the runs that link nothing beside runs that do, the projects
    of their own below; empty where none stands."""
    outside = ["%s   '%s': %s" % (run_text(view.run_path(path), test,
                                           choice), link, why)
               for path, test, choice, link, why in view.outside_tuple]
    unlinked = [run_text(view.run_path(path), test, choice)
                for path, test, choice in view.unlinked_tuple]
    line_list = []
    for head, entry_list in (
            ("test run, link names no requirement", outside),
            ("NONSENSE? test run, links to no requirement => hwut.help",
             unlinked),
            ("project, notes", inner_note_list(view))):
        if not entry_list: continue
        line_list.append("%s%s" % (_INDENT, head))
        line_list += ["%s%s" % (_INDENT * 2, entry) for entry in entry_list]
    if line_list:
        line_list = ["", "OUTSIDE"] + line_list
    return line_list


def json_text(view, directory):
    """RETURN: str, the JSON of the view (spec/47 2.3): one object --
    the format, hwut's version, the root, every id in the file's order
    with its state, verdict and runs, the links outside. The same
    project gives the same bytes."""
    import json
    from ..system_report import version_text
    document = {
        "format":   JSON_FORMAT,
        "face":     FACE,
        "hwut":     version_text(),
        "root":     os.path.relpath(view.top, directory).replace(os.sep,
                                                                 "/"),
        "requirements": [{"reqif_id": each.id,
                      "requirement": each.name or None,
                      "state":   each.state,
                      "verdict": each.verdict,
                      "runs":    [{"directory": view.run_path(run.path),
                                   "test":      run.test,
                                   "choice":    run.choice,
                                   "verdict":   run.verdict}
                                  for run in each.run_tuple]}
                     for each in view.feature_tuple],
        "outside":  [{"run": run_text(view.run_path(path), test, choice),
                      "link": link, "reason": why}
                     for path, test, choice, link, why
                     in view.outside_tuple]}
    return json.dumps(document, indent=2, sort_keys=False,
                      ensure_ascii=False) + "\n"


def _selected(view, id_tuple):
    """
    RETURN: tuple of CFeature, the features of 'view' the ids and globs
            'id_tuple' select, the file's order -- if success;
            raises Refused, else: an id or a glob that selects no row,
            the nearest ids (or the new spelling) named.
    """
    old_db, wanted = old_table_of(view.top), set()
    for text in id_tuple:
        found = view.db.glob_tuple(text)
        if not found:
            if text in old_db:
                raise Refused("REFUSED: '%s' names no requirement -- renamed "
                              "'%s'" % (text, old_db[text]))
            if any(each in text for each in "*?"):
                raise Refused("REFUSED: '%s' selects no requirement" % text)
            raise Refused("REFUSED: '%s' names no requirement%s"
                          % (text, nearest_text(view.db, text)))
        wanted |= set(found)
    return tuple(each for each in view.feature_tuple if each.id in wanted)


def do(request):
    """
    RETURN: Result, the page of the project 'request.directory' stands
            in, the counts of its ids by state, the number of links that
            name no requirement.

    RAISES: Refused, where the directory does not stand, no root conf is
            above it, the file of ids is faulty, or an id or a glob of
            the request selects no row; Empty, where no TEST directory
            stands below the root.

    WITHOUT A FILE OF IDS the page is one line saying so (spec/47 2.7).
    IT NEVER PRINTS (E-101).
    """
    directory = request.directory or "."
    if not os.path.isdir(directory):
        raise Refused("REFUSED: the directory '%s' does not exist"
                      % shown_path(directory))
    root = os.path.abspath(directory)
    try:
        #  THE REVISION, ONCE (intend/53 V-4, V-19): a root that cannot
        #  say it is refused.
        revision.obtain(root_conf_directory(root))
        db = feature_db_of(root)
        if db is None:
            said = ("no requirement source: '%s' does not stand -- no "
                    "link is checked" % shown_of(source_of(root)))
            if request.json_f and not request.json_path:
                #  THE STRUCTURE STILL ANSWERS (intend/55 o-2): no ids;
                #  the NOTE is talk.
                from ..machine import envelope, dumped
                return Result(("NOTE: " + said,) + tuple(dumped(envelope(
                    FACE, {"format": JSON_FORMAT, "requirements": [],
                           "outside": [], "source": None})).split("\n")))
            return Result((said,))
        view = link_view_of(root, os.getcwd())
    except (RootConfMissing, FeatureDbFault, LinkRefused,
            revision.RevisionRefused) as error:
        text = str(error)
        raise Refused(text if text.startswith(("REFUSED", "FAULT"))
                      else "REFUSED: %s" % text) from error
    if not view.relation.test_directory_db:
        raise Empty("EMPTY: no TEST directory below '%s'" % directory)
    feature_tuple = _selected(view, request.id_tuple) if request.id_tuple \
                    else view.feature_tuple
    count_db = dict.fromkeys((IMPLEMENTED, OPEN, OK, FAIL, UNTESTED), 0)
    for each in feature_tuple:
        count_db[each.state]   += 1
        count_db[each.verdict] += 1
    count_tuple = tuple((state, count_db[state])
                        for state in (IMPLEMENTED, OPEN, OK, FAIL,
                                      UNTESTED))
    cut_f     = bool(request.id_tuple)
    outside_n = 0 if cut_f else len(view.outside_tuple)
    if request.json_f and not request.json_path:
        #  ON STDOUT, THE ANSWER ALONE (intend/55 o-1, o-2).
        return Result(tuple(json_text(view, root).rstrip("\n")
                            .split("\n")),
                      count_tuple, len(view.outside_tuple))
    if request.json_path:
        text = json_text(view, root)
        try:
            with open(request.json_path, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)
        except OSError as error:
            raise Refused("REFUSED: '%s' cannot be written (%s)"
                          % (request.json_path, error.strerror)) from error
        return Result(("'%s' written -- %i requirement(s)"
                       % (request.json_path, len(view.feature_tuple)),),
                      count_tuple, len(view.outside_tuple))
    if request.test_to_feature_f:
        line_list = []
        #  '--directory=<path>': THAT DIRECTORY'S TABLES ONLY.
        #  THE SYSTEM'S SPELLING: asked only whether it leads out ('..').
        for path in sorted(
                each for each in view.relation.test_directory_db
                if not os.path.relpath(os.path.join(view.top, each),
                                       root).startswith("..")):
            found = matrix_line_list(view, path)
            if found: line_list += found + [""]
        if line_list: line_list.pop()
        else:         line_list = ["no test run links a requirement"]
    elif request.feature_to_test_f:
        line_list = feature_to_test_line_list(view, feature_tuple)
    else:
        line_list = _id_line_list(view, feature_tuple) \
                    + ["", "COUNT  %s" % count_text(count_db)]
    line_list = list(view.db.note_tuple) + line_list \
                + ([] if cut_f else outside_line_list(view))
    return Result(tuple(line_list), count_tuple, outside_n)


def printed(result, write):
    """RETURN: E_ExitCode, OK: the page answered. Links that name no
    feature are in the answer, not in the exit (intend/55 o-6, which
    supersedes spec/46 4.3 s-3 (a)). The page's lines, as 'do' answered
    them."""
    for line in result.line_tuple: write(line)
    return E_ExitCode.OK


#  WHAT THE TREE REPORT TOOK, gone with the tree to hwurq (spec/47 3.2).
_HWUF_OPTION_TUPLE = ("--strict", "--count", "--columns", "--code",
                      "--cov-dir", "--html", "--ods", "--cov-html")


def main(argv=None, write=None):
    """
    RETURN: E_ExitCode -- OK where the page was printed, links that name
            no feature in it (intend/55 o-6), EMPTY where no TEST
            directory stands,
            REFUSED where the command line cannot be read, no root bounds
            the tree, the file of ids is faulty or an id selects nothing.
    """
    #  THE RECORD READ: the revision of now, unless '--revision' says
    #  otherwise below -- no earlier face's word lingers (intend/53 V-11).
    revision.ask(None)
    if write is None: write = print
    if argv  is None: argv  = sys.argv[1:]
    directory = "."
    test_to_feature_f, feature_to_test_f = False, False
    id_list, json_path, json_f = [], None, False
    from ..machine import format_word_of
    format_word, argv = format_word_of(list(argv))
    if format_word is None:
        write_refusal(write, "REFUSED: '--format' takes text or json",
                      USAGE)
        return E_ExitCode.REFUSED
    json_f = format_word == "json"
    for word in argv:
        if word == "--help":
            from ..._core import man_page
            write(man_page(FACE,
                           __doc__.split("PURPOSE:", 1)[1]
                           .rsplit("_" * 10, 1)[0].rstrip(),
                           usage=USAGE))
            return E_ExitCode.OK
        elif word.startswith("--directory="):
            directory = word[len("--directory="):]
        elif word == "--test-to-requirement":
            test_to_feature_f = True
        elif word == "--requirement-to-test":
            feature_to_test_f = True
        elif word.startswith("--") and successor_of(word) is not None:
            #  AN OLD SPELLING, REFUSED NAMING THE NEW ONE (intend/64 T-2).
            write_refusal(write, "REFUSED: " + refusal_text(word), USAGE)
            return E_ExitCode.REFUSED
        elif word.startswith("--out=") and word[len("--out="):]:
            json_path = word[len("--out="):]
        elif word.startswith("--json"):
            write_refusal(write, "REFUSED: '--json' is gone (intend/55 "
                          "o-2) => --format json [--out=<file>]", USAGE)
            return E_ExitCode.REFUSED
        elif word.startswith("--revision=") and word[len("--revision="):]:
            #  WHERE THE VERDICTS ARE READ (intend/53 V-11): a run without
            #  a row on R is 'untested' (N-6).
            try:
                revision.ask(word[len("--revision="):])
            except revision.RevisionRefused as error:
                write_refusal(write, str(error), USAGE)
                return E_ExitCode.REFUSED
        elif word.split("=", 1)[0] in _HWUF_OPTION_TUPLE \
             or word.startswith("+"):
            write_refusal(write, "REFUSED: '%s' asks the requirement tree: "
                          "hwut knows the ids alone => hwurq.report"
                          % word, USAGE)
            return E_ExitCode.REFUSED
        elif not word.startswith("-"):
            if word not in id_list: id_list.append(word)
        else:
            write("REFUSED: '%s' does not take '%s'" % (FACE, word))
            write(USAGE)
            return E_ExitCode.REFUSED
    if json_path is not None and not json_f:
        write_refusal(write, "REFUSED: '--out' writes the JSON => "
                      "--format json --out=<file>", USAGE)
        return E_ExitCode.REFUSED
    if test_to_feature_f and (feature_to_test_f or id_list):
        write("REFUSED: one view at a time -- ids, '--test-to-requirement' or "
              "'--requirement-to-test' (which ids may cut)")
        write(USAGE)
        return E_ExitCode.REFUSED
    return answered(do, Request(directory, tuple(id_list),
                                test_to_feature_f, feature_to_test_f,
                                json_path if json_f else None, json_f),
                    write, printed, USAGE)


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded(FACE, main, sys.argv[1:]))
