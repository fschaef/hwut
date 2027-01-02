"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.report' COMMAND LINE -- what the RESULT DATABASES
         hold, rendered for somebody else.

IT READS THE BOOKS, NOT A RUN. A report may be asked of a run that
happened yesterday, and only the directory's verdict file remembers it
('BOOK/hwut-verdicts.csv', intend/75). So this face explores the tree for
its SHAPE -- which applications, which choices, what they are called --
and asks each directory's book for the VERDICT ON THE REVISION: the
revision of now ('get_data' in 'HWUT_ROOT/setup.conf'), or the one
'--revision=<R>' names. A case the book knows and that revision holds no
verdict for is '[UNTESTED]' -- not a failure (V-16). THE EXIT IS THE
REPORT'S OWN (intend/55 o-6): 0 where it answered, whatever it reports;
the release gate is 'hwut.gate'. A case whose
GOOD file does not stand fails, 'no GOOD file' (display D-32), as it
does in the run; a case with a GOOD file the book has never seen fails
'not in book' (display D-37) -- a NOMINAL failure, healed by a run or by
'hwut.sanitize'.

WHAT THE RUN FAILS WITHOUT BOOKING IT IS ASKED OF THE TREE (E-128):
every failure 'hwut.run' counts appears here too. A test or choice the
book records and the directory no longer declares
('orchestrate.unstood_tuple', the run's own function), a case whose
dependencies cannot be met ('misdep'), and one under a cap nothing can
enforce here ('uncapped', E-159) are FAILs in every format, in the run's
words -- whatever the wish, as in the run.

WHAT STANDS UNDER A FILE THAT DOES NOT READ IS UNTESTED (2026-12-28): the
cases that 'BOOK/book.csv' holds of a test whose '@hwut' header does not
parse, or of a directory whose 'hwut.conf' does not read, are
'[UNTESTED]', the why before the badge ('spec') and under HINTS. Nothing
failed; nothing is booked. JUnit and TAP know no third word: there such a
case is not ok, its why as the type.

FORMATS ('--format'):

    traditional  THE HWUT PAGE, and the default: a block per
                 directory, dot leaders to a right-aligned verdict,
                 then a summary whose directory column is
                 prefix-elided. A failure is said ONCE, where it
                 happened (E-70); what is more than a deviation
                 from GOOD closes the page under HINTS, by
                 category, as the run closes (E-152).
    junit        the XML every CI ingests.
    tap          Test Anything Protocol, version 13.
    json         for whoever builds their own.

THE WIDTH IS THE RUN'S (display D-33). '--width' states it; otherwise
'hwut.run's own width: the terminal's, 'COLUMNS' winning where it
stands, held between 40 and 120 -- and 78 where the page is piped or
written to '--out'. A report and the run it reports on are the same
width on the same screen.

'[OK]' AND '[FAIL]' ARE RIGHT-ALIGNED TO ONE COLUMN, so the dot leader
runs two shorter for a failure and the verdicts stand in a line. That
column stops VERDICT_MARGIN short of the rule: a label butted against
the border reads as if it had been cut off.

IT COLOURS, on a terminal: the title block on orange, '[OK]' on green,
'[FAIL]' on red -- the HWUT page as it always looked. ONLY the
traditional format, and only to a tty: '--plain' says no, '--color'
says yes outright, '--out' implies no, and a machine format never
carries an escape. The escapes
are laid on AFTER the layout is measured, so a coloured page and a
plain one break their lines in exactly the same columns.

THE STAIN HAS NO JUnit WORD. JUnit knows failure, error and skipped; a
stained choice is none of them -- it was not run, and it did not fail.
'skipped' is the closest and is a lie of exactly the kind the stain
exists to forbid (E-11). So a stain is emitted as a FAILURE whose
message names it: CI goes red, which is true, and the message says why.

EXIT STATUS (E-1, services/_exit.py):
    0  the report was written -- whatever it reports (intend/55 o-6)
    1  it could not be written ('--out' a file that cannot be written)
    2  the command line cannot be read
    3  the command line reads, and selects nothing
______________________________________________________________________________
"""
from hwut.auxiliary.shown_path import shown_path
from hwut.auxiliary.terminal import is_terminal
import os
import itertools
import shutil
import sys
import xml.sax.saxutils as saxutils

from .lib.face import write_refusal
from ..engine.bookkeeper.api import (E_TestVerdict,
                                                             nominal_stands_f)
from ..engine.orchestrator.exploration.task_list import (SelectionError,
                                                          CTestTaskListAll)
from ..engine.orchestrator.exploration import selection
from ..engine.orchestrator.run.orchestrate import (asked_unstood,
                                                    roster_gone_tuple,
                                                    GONE_NODE_NAME)
from ..engine.orchestrator.plan.confinement import uncapped_of
from ..engine.protocol.failure_class import untested_f
from   hwut.auxiliary import revision
from .lib.labels import view_at
from .lib.labels._file import LabelFileError
from   hwut.engine.orchestrator.exploration.tree_explorer \
                                                     import (RootConfMissing,
                                                             root_conf_directory)
from ..engine.orchestrator.plan.wish import (HELP as WISH_HELP, REVISION_USAGE_TOKEN,
                                                             WishError,
                                                             parse_wish,
                                                             with_targets)
from   ._exit                                        import E_ExitCode
from   ._target                                      import entered
from .lib.at_work import worker_note, worker_tuple
from .lib.cmdline import (face_parser, usage_of,
                                        parse_or_refuse, did_you_mean)
from .lib.face import Refused, Fault, FaceError
from .lib.wallflowers import wallflowers_writer
from ..engine.display.word import reason_word
from ..engine.display.failure import (HELP_HINT_STR)
from ..engine.display.console import console_width
from ..engine.display.plain import (wallflower_note_list,
                                       results_line_list, hint_line_list)
from ..engine.display.vocabulary import RUN_VOCABULARY
from ..engine.display.word import CInk, colour_decision
from ..engine.orchestrator.plan.wish import Wish
from   dataclasses import dataclass, field

#  'text' IS THE CONTRACT'S WORD for the page (intend/55 o-2): every face
#  says '--format text|json'; 'traditional' stays its older spelling.
FORMAT_TUPLE   = ("text", "traditional", "junit", "tap", "json")
WIDTH_DEFAULT  = 80
WIDTH_MINIMUM  = 40

#  THE STANDARD READER (E-84). The VALUES of '--format' and '--width' are
#  checked below, in this face's own words; the parser collects them.
PARSER = face_parser("hwut.report", "Print the page of the last results.",
                     word_help="a test, a test and a choice, a file glob "
                               "and a choice glob",
                     word_metavar="[<file-glob> [choice-glob]...]",
                     shared_token_tuple=(REVISION_USAGE_TOKEN,))
PARSER.add_argument("--format", default="traditional", metavar="name")
PARSER.add_argument("--out", default=None)
PARSER.add_argument("--width", default=None, metavar="n")
PARSER.add_argument("--plain", action="store_true")
PARSER.add_argument("--color", action="store_true")
PARSER.add_argument("--directory", default=None)
#  '--format' is an ENUMERATION: the completion table and the usage name
#  its words.
ARG_DB = {"--directory": True, "--out": True, "--format": FORMAT_TUPLE}
USAGE  = usage_of(PARSER, ARG_DB)

#  The licence line and the rule are the FILE's, not the face's.
HELP = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip() \
       + "\n\n" + WISH_HELP + "\n" + USAGE


#  WHAT THE RUN FAILS WITHOUT DISPATCHING ('orchestrate.unstood_tuple', and
#  a case whose dependencies cannot be met): said in the run's own phrase,
#  not as a report the run never wrote.
UNSTOOD_REPORT_SET = frozenset(("spec-broken", "test-vanished",
                                "test-choice-vanished", "misdep",
                                "no-good-file", "uncapped",
                                "tool-not-provided"))


class CRow:
    """ONE CASE, as the databases remember it.

    'verdict' is an E_TestVerdict, or None where the book never saw it.
    'report'  is the E_TestRunResult word, '' where none stands --
              refined to a SHAPE ('grew', 'shrank', 'diverged') where
              this face could read both whole files (E-31).
    'stain'   is the stain dict, None where the choice is clean.
    """
    #  PLAIN MIRRORS (E-101): 'verdict' is an enum and 'stain' a dict,
    #  neither of which may cross a face's boundary. What the PAGE asks
    #  of them is three plain things, and a row carries those beside
    #  the originals, so a record built for a caller holds no engine.
    __slots__ = ("directory", "source_file", "choice", "verdict",
                 "report", "when", "stain", "title",
                 "verdict_name", "passed_f", "stain_repeat_n")

    def __init__(self, directory, source_file, choice, verdict, report,
                 when, stain, title=""):
        self.title       = title or ""
        self.directory   = directory
        self.source_file = source_file
        self.choice      = choice
        self.verdict     = verdict
        self.verdict_name = None if verdict is None else str(verdict)
        self.passed_f     = None if verdict is None \
                            else getattr(verdict, "passed_f", None)
        self.stain_repeat_n = None if stain is None \
                              else stain.get("repeat_n")
        self.report      = report
        self.when        = when
        self.stain       = stain

    @property
    def name(self):
        """RETURN: str, the case as an author names it -- the target
        form: the file, or the file and the choice."""
        return self.source_file if self.choice is None \
               else "%s %s" % (self.source_file, self.choice)

    @property
    def file_row_f(self):
        """RETURN: bool, True where the row is an extra file's ('a//r.json',
        run O-64): listed under its case, counted with it, not as one."""
        return self.choice is not None and "//" in self.choice

    @property
    def good_f(self):
        """
        RETURN: bool, True where the book says it stood and no repetition
                      stain stands on it
                False, else

        A STAIN IS A FAILURE WHATEVER THE LAST REPEAT SAID (E-17, E-11):
        the book keeps the verdict of the repeat that happened to come
        last, and a liar's last word may be 'ok'.
        """
        if self.stain_repeat_n is not None: return False
        return self.verdict is not None and self.verdict.passed_f

    @property
    def word(self):
        """RETURN: str, the reason it did not stand: the stain first,
        then the recorded report, then the plain absence."""
        if self.stain_repeat_n is not None: return "unstable"
        if self.verdict is None:     return "not in book"
        if _untested_f(self.verdict): return "untested"
        if self.verdict is E_TestVerdict.ASPIRANT: return "aspirant"
        return self.report or "failed"


def _untested_f(verdict):
    """RETURN: bool, True where 'verdict' -- the enum, or its plain
    stand-in rebuilt from a Row -- is UNTESTED (intend/53 V-16)."""
    return verdict is not None and str(verdict) == E_TestVerdict.UNTESTED.value


def _json_verdict(verdict):
    """
    RETURN: bool, True for PASS and False for FAIL -- what the JSON
                  format has always carried.
            str, "aspirant" for a choice the book knows and nobody
                 has accepted (B-14).
            None, where the book never saw the case.
    """
    if verdict is None:                     return None
    if verdict in (E_TestVerdict.ASPIRANT,
                   E_TestVerdict.UNTESTED): return str(verdict)
    return verdict.passed_f


#  THE PAGE'S COLOURS, as the HWUT page wore them. Backgrounds, not
#  foregrounds: a verdict is a BADGE, and a badge is read at a glance
#  across a screenful of dots.
#  The colours themselves are the person's preferences (services E-78):
#  'report.title' black on orange, 'report.ok' black on green,
#  'report.fail' white on red, by default.
ANSI_TITLE   = "report.title"
ANSI_OK      = "report.ok"
ANSI_FAIL    = "report.fail"

#  How far short of the rule the verdict column stops.
VERDICT_MARGIN = 2

HEIGHT_DEFAULT = 24
HEIGHT_MINIMUM = 8


def width_of(stated, tty_f=None):
    """
    RETURN: int, the page width: what '--width' stated (never below 40,
            at which point the dot leader has nothing left to give);
            else THE RUN'S OWN WIDTH, 'console_width' -- the terminal's,
            'COLUMNS' winning where it stands, held between 40 and 120;
            78 where the page is not written to a terminal (display
            D-33).

    'tty_f' says whether the page goes to a terminal; None asks stdout.
    """
    if stated is not None: return max(stated, WIDTH_MINIMUM)
    if tty_f is None: tty_f = is_terminal(sys.stdout)
    return console_width(os.environ, tty_f)


def painted(text, role, color_f):
    """
    RETURN: str, 'text' in the colour the preferences give 'role',
            closed again, where 'color_f'; 'text' untouched otherwise.

            NEVER called before a line's width has been measured: the
            escapes are invisible to a terminal and four characters
            wide to 'len', so a layout computed over them would break
            in the wrong column.
    """
    if not color_f: return text
    from .lib import preferences
    return preferences.paint(text, preferences.load().color(role))


def color_wanted_f(plain_f, out_name, stream, color_said_f=False):
    """
    RETURN: bool, True where the page should carry ANSI colour: not
            '--plain', not going to a file ('--out'), the stream is a
            terminal, and the console will render the escapes.
            '--color' says it outright, for a pipe that will be looked
            at anyway -- and for the suite, which drives every face
            through a pipe and could otherwise never see this page.

            False otherwise -- a report read by a machine, redirected
            into a file, or piped, is plain.
    """
    if plain_f:        return False
    if color_said_f:   return True
    if out_name is not None: return False
    #  THE TREE'S ONE COLOUR DECISION (display D-2): a terminal, and no
    #  'NO_COLOR', no 'CI', a 'TERM' that is not dumb (the book's D-27:
    #  'NO_COLOR' was not asked here).
    return colour_decision(os.environ, is_terminal(stream))


def height_of(stated=None):
    """
    RETURN: int, the page height in LINES: what was stated, else LINES,
            else the terminal's own, else 24 -- and never below 8, at
            which point a paged list has no room left for its content.

            Asked exactly as 'width_of' asks, so a face never reads the
            terminal two different ways.
    """
    if stated is not None: return max(stated, HEIGHT_MINIMUM)
    text = os.environ.get("LINES", "")
    if text.isdigit() and int(text) > 0:
        return max(int(text), HEIGHT_MINIMUM)
    try:    got = shutil.get_terminal_size((WIDTH_DEFAULT, HEIGHT_DEFAULT)).lines
    except Exception: got = HEIGHT_DEFAULT
    return max(got or HEIGHT_DEFAULT, HEIGHT_MINIMUM)


def directory_title(directory, spec=None):
    """
    RETURN: str, the directory's own title -- 'title' in its
            'hwut.conf'.
            '', where the directory states none.

    'hwut-info.dat' IS NOT READ (X-INFO-DAT). Its first line was this
    title in hwut 1.0; the file is a relic, and 'hwut.renovate'
    (todo-1) carries what it says into 'hwut.conf'. Where a tree still
    holds one, the title is simply absent until it is renovated.
    """
    if spec is not None: return getattr(spec, "title", "") or ""
    from ..engine.orchestrator.exploration import reader, finder
    path = os.path.join(directory, finder.CONF_NAME)
    try:
        with open(path, "r", encoding="utf-8") as file_handle:
            text = file_handle.read()
    except OSError:
        return ""
    directory_spec, _, fault_list = reader.read_conf(text, path)
    if fault_list or directory_spec is None: return ""
    return getattr(directory_spec, "title", "") or ""


def _observed_instant(bookkeeper, case):
    """
    RETURN: str, WHEN THIS MACHINE LAST SAW that case run, as the page
            writes an instant ('2026-08-26T17:16:04Z'); '' where this
            machine has not observed it.

    THE INSTANT IS AN OBSERVATION (E-22): the book holds decisions, and
    a report read on another machine, or after 'TMP/' was cleared,
    dates nothing -- which is the truth about what THIS machine knows,
    not a gap.
    """
    from datetime import datetime, timezone
    from ..engine.bookkeeper.api import (ObservationDb,
                                                   ObservationFault)
    try:
        observed = ObservationDb(bookkeeper.directory).get(
                       case.source_file, case.choice, "Run")
    except (ObservationFault, OSError):
        return ""
    if observed is None or observed.when is None: return ""
    return datetime.fromtimestamp(int(observed.when), tz=timezone.utc) \
                   .strftime("%Y-%m-%dT%H:%M:%SZ")


def row_list_of(root, wish):
    """
    RETURN: list[(str, str, list[CRow])] -- per directory, in walk
            order: its relative path, its title, and one CRow per case
            the wish selected.

    THE SNAPSHOT FORM of 'entry_stream_of', for the machine formats,
    which count and total before they can write their first line.
    """
    return list(entry_stream_of(root, wish))


def _tallied(entry_stream, fail_box):
    """
    YIELD: [0..2] one entry of 'entry_stream', unchanged.

    'fail_box[0]' rises by the failing rows of every entry that passes,
    so the caller has the count once the stream is spent. A streamed
    page is read once; walking it again to count would mean holding it
    all, which is the thing streaming exists to avoid.
    """
    for entry in entry_stream:
        fail_box[0] += sum(1 for row in entry[2]
                           if not row.good_f and not row.file_row_f)
        yield entry


def _judged(case, whole, result, bookkeeper):
    """
    RETURN: (E_TestVerdict or None, str), the verdict and the report of the
            row of 'case' -- a case that the wish selected in the directory
            at 'whole', explored as 'result': what the book holds of it,
            unless the run would not have dispatched it ('misdep', no GOOD
            file, 'uncapped' -- a failure, in the run's word); '[UNTESTED]'
            where the book knows the case and holds no verdict of it on the
            revision asked (V-16); 'not-in-book' where it never saw it.
            None for the verdict where nothing of that holds and the book
            says none.
    """
    test   = case.source_file
    #  THROUGH THE DOOR, SHAPE-BLIND: 'result()' and 'stain()'
    #  answer the two questions a row asks; how the book files
    #  them is the bookkeeper's, and may change under this face
    #  without it noticing.
    run    = bookkeeper.result(test, case.choice) or {}
    report = run.get("report", "")
    #  THE SHAPE, HERE AND NOT IN THE RUN (E-31): this face
    #  reads whole files, with no producer to starve and no
    #  early-abort economy to keep. Asked only of a difference
    #  the run already found, and only of 'stdout' -- the one
    #  subject every test has.
    if report == "not-equivalent-with-nominal":
        report = bookkeeper.shape_of(test, case.choice, "stdout")
    verdict = run.get("verdict")
    #  A CASE WHOSE DEPENDENCIES CANNOT BE MET is never dispatched:
    #  the run FAILS it by name ('misdep', P-6) and books nothing,
    #  so the book still holds whatever an earlier run said. The
    #  report says what the run says (E-128).
    if getattr(case, "misdep_f", False):
        verdict, report = E_TestVerdict.FAIL, "misdep"
    #  NO GOOD FILE: never accepted, not run -- and a FAILURE, in
    #  the run as here (display D-32), whatever the book holds.
    elif not nominal_stands_f(whole, test, case.choice):
        verdict, report = E_TestVerdict.FAIL, "no-good-file"
    #  A CAP NOBODY CAN WATCH HERE: the run fails the case, not
    #  run, and books nothing (services E-159); the report asks
    #  the run's own gate, now, on this machine -- after the
    #  nominal, in the order the gate asks ('plan/tree.admit_of').
    elif uncapped_of(result.app_set, test, case.choice):
        verdict, report = E_TestVerdict.FAIL, "uncapped"
    #  A GOOD FILE STANDS AND THE BOOK NEVER SAW THE CASE: a
    #  NOMINAL failure by its name, 'not in book' (D-37) -- not
    #  a wordless '[FAIL]'.
    #  KNOWN, AND NOT MEASURED ON THE REVISION ASKED (intend/53
    #  V-16): '[UNTESTED]' -- never a failure.
    elif verdict is None \
         and bookkeeper.registered_f(test, case.choice):
        verdict, report = E_TestVerdict.UNTESTED, \
            "not measured on %s" % bookkeeper.record_place().name
    elif verdict is None \
         and bookkeeper.stain(test, case.choice) is None:
        verdict, report = E_TestVerdict.FAIL, "not-in-book"
    return verdict, report


def _unstood_rows_into(row_list, wish, whole, result, directory):
    """
    RETURN: None. Into 'row_list', the rows of the directory 'directory'
            (at 'whole', explored as 'result'), went one row for every case
            that is DECIDED BEFORE ANYTHING RUNS, as 'wish' asks for it
            ('orchestrate.asked_unstood'): a test or choice that the book
            records and the directory no longer declares -- a failure --,
            and what the book holds under a header or a configuration that
            does not read -- UNTESTED, its token the why (ruled 2026-12-28).
            The run never books either, so the report asks the run's own
            function (E-128).
    """
    app_db = {app.source_file: app for app in result.app_set}
    for name, verdict in asked_unstood(wish, whole, result.app_set,
                                       tuple(result.fault_list),
                                       result.conf_fault_tuple):
        test, _, choice = name.partition(" ")
        #  A CHOICE THAT VANISHED stands with its test's other rows,
        #  under the test's title; anything else closes the block.
        at = max((i + 1 for i, row in enumerate(row_list)
                  if row.source_file == test), default=len(row_list))
        row_list.insert(at, CRow(
            directory   = directory,
            source_file = test,
            choice      = choice or None,
            verdict     = E_TestVerdict.UNTESTED if untested_f(verdict)
                          else E_TestVerdict.FAIL,
            report      = verdict,
            when        = "",
            stain       = None,
            title       = getattr(app_db.get(test), "title", "") or ""))


def entry_stream_of(root, wish, silent_db=None, reach=None):
    """
    YIELD: [0] str            one directory, relative to 'root', walk
                              order.
           [1] str            its title.
           [2] list[CRow]     one row per case the wish selected there.

    'silent_db', where given, receives EVERY explored directory, as seen
    from the CALL directory, with the files no carrier speaks for there
    (X-SILENT) -- an empty list where none is.

    ONE DIRECTORY AT A TIME, the moment it is known. Exploring a
    directory interviews its applications -- subprocesses -- so on a
    large tree the eager form leaves the screen empty for minutes and
    then fills it at once; this one puts each block up as it is
    finished.

    A directory the wish empties is yielded with an EMPTY row list: a
    report on a tree half of which was never asked for should still
    say which halves those are. NOT SO where the wish names a host or a
    toolbox: a directory without a case of theirs is left out (D-139).
    """
    #  ONE ACTION, ONE PLACE ('exploration/selection.py'). The
    #  Bookkeeper this face reads the book from is the one THE
    #  SELECTION MADE -- two over one directory would be two answers
    #  to one question.
    #  A DIRECTORY IS NAMED FROM THE TREE'S ROOT, as the run names it,
    #  wherever the face is called (2026-10-19): a name means one place.
    try:
        #  THE SYSTEM'S SPELLING: joined below, turned there.
        base = os.path.relpath(os.path.abspath(root),
                               root_conf_directory(os.path.abspath(root)))
    except RootConfMissing:
        base = "."
    for named, result, bookkeeper, selected_list in \
            selection.of_tree_stream(root, wish, view_at(root),
                                     base_f=True, reach=reach):
        whole      = os.path.join(root, named)
        directory  = os.path.normpath(os.path.join(base, named)) \
                     .replace(os.sep, "/")
        app_db     = {app.source_file: app for app in result.app_set}
        if silent_db is not None:
            silent_db[shown_path(os.path.relpath(whole))] = \
                sorted(result.app_set.silent_tuple)
        row_list   = []
        for case in (entry.case for entry in selected_list):
            test   = case.source_file
            verdict, report = _judged(case, whole, result, bookkeeper)
            row_list.append(CRow(
                directory   = directory,
                source_file = case.source_file,
                choice      = case.choice,
                verdict     = verdict,
                report      = report,
                when        = _observed_instant(bookkeeper, case),
                stain       = bookkeeper.stain(test, case.choice),
                title       = getattr(app_db.get(case.source_file),
                                      "title", "") or ""))
            #  ONE ROW PER EXTRA FILE (run O-64), its verdict booked
            #  beside the case's.
            for key, file_run in bookkeeper.file_result_tuple(test,
                                                              case.choice):
                row_list.append(CRow(
                    directory   = directory,
                    source_file = case.source_file,
                    choice      = key,
                    verdict     = file_run.get("verdict"),
                    report      = file_run.get("report", ""),
                    when        = "",
                    stain       = None,
                    title       = getattr(app_db.get(case.source_file),
                                          "title", "") or ""))
        _unstood_rows_into(row_list, wish, whole, result, directory)
        #  ONE ORDER ON EVERY PAGE (2026-10-19): by test, then choice --
        #  the selection's own order, the book's discrepancies in it,
        #  whatever the wish left out.
        row_list = CRowList(sorted(row_list, key=lambda row: (
                       row.source_file, row.choice or "")))
        #  THE DIRECTORY'S DATE IS THE DIRECTORY'S (2026-10-19): the
        #  newest instant of any of its cases, selected or not.
        row_list.when_tuple = tuple(
            when for when in (_observed_instant(bookkeeper, case)
                              for case in CTestTaskListAll()
                                          .get_test_cases(result.app_set))
            if when)
        #  A DIRECTORY WHERE THE HOST OR THE TOOLBOX ASKED FOR HAS NO CASE
        #  IS NOT SAID (the list of errors, D-139; note of intend/85: "a
        #  test left out is not asked for: not run, not counted, not
        #  said"). MEASURED before: 'hwut.report --host r1' named every
        #  directory of the other hosts with '(no case selected here)' and
        #  a line '0 [OK]' in SUMMARY.
        if not row_list and (wish.asks_host_f() or wish.asks_toolbox_f()):
            continue
        yield (directory, directory_title(whole), row_list)
    #  A DIRECTORY THE ROSTER RECORDS AND THE DISK DOES NOT HOLD (CR-2):
    #  the run fails it as one case, so the report says so -- and
    #  'hwut.help', which reads this page, explains it.
    for gone in roster_gone_tuple(root, wish):
        directory = os.path.normpath(os.path.join(base, gone)) \
                    .replace(os.sep, "/")
        yield (directory, "", CRowList([CRow(
            directory   = directory,
            source_file = GONE_NODE_NAME,
            choice      = None,
            verdict     = E_TestVerdict.FAIL,
            report      = "directory-gone",
            when        = "",
            stain       = None,
            title       = "")]))


class CRowList(list):
    """The rows of one directory, and 'when_tuple': the instants of every
    case of the directory -- what its heading's date is taken from."""
    when_tuple = ()


#  ---------------------------------------------------------------------
#  THE TRADITIONAL PAGE
#  ---------------------------------------------------------------------
def elided(previous, current):
    """
    RETURN: str, 'current' with the leading path it SHARES with
            'previous' replaced by dots of that same length --
            'engine/bookkeeper/TEST' then '....../compare/TEST', the
            six dots being 'engine'.

    The shared part ends at a path separator: two directories sharing
    'engi' share nothing, and eliding four characters would say they
    did.
    """
    if not previous: return current
    a, b  = previous.split("/"), current.split("/")
    same  = 0
    while same < len(a) and same < len(b) and a[same] == b[same]:
        same += 1
    if same == 0: return current
    prefix = "/".join(a[:same])
    return "." * len(prefix) + current[len(prefix):]


def hint_token_of(row):
    """
    RETURN: str, the wire token of why a failing row did not stand:
                 'unstable' for a stain, 'unaccepted' for an aspirant
                 (O-25), else the recorded report.
            None, where the book never saw the case.
    """
    if row.stain_repeat_n is not None:        return "unstable"
    if row.verdict is E_TestVerdict.ASPIRANT: return "unaccepted"
    #  UNTESTED HAS A WHY where the files or the host are the reason
    #  (ruled 2026-12-28); "not measured on the revision" (V-16) has none.
    if _untested_f(row.verdict):
        return row.report if untested_f(row.report) else None
    if row.verdict is None:                   return None
    return row.report


def reason_word_of(row):
    """
    RETURN: str, the word before a failing row's '[FAIL]' (display D-31),
                 the word of 'hint_token_of(row)'.
            None, where the failure is about equivalence, or the book
                 names no reason.
    """
    token = hint_token_of(row)
    return None if token is None else reason_word(token)


def hint_item_list(entry_list):
    """
    RETURN: list, the HINTS items of the failing rows -- (category,
                 directory, file, choice, token, None, None) as
                 'plain.hint_line_list' reads them -- every failure that
                 is more than a plain deviation from GOOD, as the run
                 lists it (D-35).
            [], where no such failure stands.
    """
    vocabulary = RUN_VOCABULARY
    item_list  = []
    for directory, _, row_list in entry_list:
        for row in row_list:
            if row.good_f: continue
            token = hint_token_of(row)
            if not token: continue
            category = vocabulary.category_of(token)
            if category is vocabulary.quiet_category: continue
            item_list.append((category, directory, row.source_file,
                              row.choice, token, None, None))
    return item_list


def leader_line(left, verdict_text, width, indent=4, shown=None):
    """
    RETURN: str, 'left', dots, and 'verdict_text' ending VERDICT_MARGIN
            columns short of 'width'.

    The verdict is right-aligned to one column, so '[FAIL]' takes two
    dots more than '[OK]' and the verdicts stand in a line. That column
    stops short of the rule: a label butted against the border reads as
    if it had been cut off. Where the left side would leave no room,
    one blank separates them and the line simply runs long: truncating
    a test's name to keep a rule is the wrong trade.

    'shown' is what is PRINTED where the verdict stands -- the same
    text wearing its colour. The layout is measured on 'verdict_text',
    never on 'shown', because escapes have width to 'len' and none on
    a screen.
    """
    head = " " * indent + left
    room = width - len(head) - len(verdict_text) - VERDICT_MARGIN
    if shown is None: shown = verdict_text
    if room < 1: return "%s %s" % (head, shown)
    return "%s%s%s" % (head, "." * room, shown)


def traditional_line_tuple(entry_list, width, color_f=False):
    """
    YIELD: [0] str  one line of the HWUT page: a block per directory,
                    then the summary. A failure is said ONCE, in its
                    own block (E-70).

    IT STREAMS. 'entry_list' may be a GENERATOR, and a directory's
    block is yielded before the next directory has been explored, so a
    face writing as it reads puts each block on the screen the moment
    it is known. Only the SUMMARY needs the whole tree, and the
    summary is at the foot where it always was; each entry is kept, as
    it passes, for that one purpose.

    'color_f' lays the page's colours on -- the title block on orange,
    '[OK]' on green, '[FAIL]' on red. The three title lines are padded
    to the full width first, or the background would stop where the
    text does and the block would read as a ragged stripe.
    """
    def verdict_of(good_f, word=None, untested_f=False):
        """RETURN: (str, str), the verdict's PLAIN text (what the
                   layout measures) and what is printed for it -- with
                   'word', the reason before '[FAIL]' (display D-31),
                   set off from the dots by a blank, plain, the badge
                   alone painted. '[UNTESTED]' where 'untested_f'
                   (intend/53 V-16).
        """
        text  = "[OK]" if good_f else "[UNTESTED]" if untested_f \
                else "[FAIL]"
        badge = painted(text, ANSI_OK if good_f else ANSI_FAIL, color_f)
        if word is None: return text, badge
        return " %s %s" % (word, text), " %s %s" % (word, badge)

    rule_equals = "=" * width
    rule_dashes = "-" * width
    seen_list   = []
    for entry in entry_list:
        seen_list.append(entry)
        directory, title, row_list = entry
        yield rule_equals
        if title:
            #  EMPTY, TITLE, EMPTY -- three lines of one stripe.
            yield painted(" " * width, ANSI_TITLE, color_f)
            yield painted(title.center(width), ANSI_TITLE, color_f)
            yield painted(" " * width, ANSI_TITLE, color_f)
        else:
            yield ""
        stamp = _stamp_of(row_list)
        yield "%s%s%s" % (directory,
                          " " * max(1, width - len(directory)
                                       - len(stamp)),
                          stamp)
        yield rule_dashes
        yield ""
        previous_file = None
        for row in row_list:
            if row.source_file != previous_file:
                if previous_file is not None: yield ""
                yield " * %s:" % _title_of(row)
                yield ""
                previous_file = row.source_file
                shown         = row.source_file
            else:
                shown = " " * len(row.source_file)
            #  ONE BLANK before the leader: the dots never touch the
            #  name, whether a choice stands or not.
            left = (shown if row.choice is None
                    else "%s %s" % (shown, row.choice)) + " "
            text, shown = verdict_of(row.good_f,
                                     None if row.good_f
                                     else reason_word_of(row),
                                     _untested_f(row.verdict))
            yield leader_line(left, text, width, 8, shown=shown)
        if not row_list:
            yield "    (no case selected here)"
        yield ""

    yield rule_equals
    yield ""
    yield "SUMMARY:"
    yield ""
    yield "    Fails: Untested: N: Verdict:          Directory:"
    yield ""
    previous = ""
    for directory, _, row_list in seen_list:
        #  CASES ARE COUNTED (run O-64): an extra file's row is its
        #  case's, whose verdict is the AND.
        case_list = [row for row in row_list if not row.file_row_f]
        untested_n = sum(1 for row in case_list if _untested_f(row.verdict))
        fail_n = sum(1 for row in case_list if not row.good_f
                     and not _untested_f(row.verdict))
        text, shown = verdict_of(not fail_n and not untested_n, None,
                                 not fail_n and untested_n)
        #  PADDED BY HAND, not by '%-8s': the width belongs to the
        #  plain text, and 'shown' may carry escapes that '%-8s' would
        #  count as columns.
        #  UNTESTED, COUNTED APART (intend/53 V-16): neither ok nor fail.
        yield "    %6s %9s %-4d %s%s %s" \
              % (fail_n if fail_n else "", untested_n if untested_n else "",
                 len(case_list),
                 shown, " " * (8 - len(text)),
                 elided(previous, directory))
        previous = directory
    yield ""

    #  NO CLOSING 'FAILURES:' LIST (E-70). Every failure already stands
    #  in its own block, badged red, beside the test that produced it,
    #  and the summary counts them per directory. Saying them a third
    #  time at the foot made the page longer without making it say
    #  anything the reader had not already been shown -- and on a long
    #  run it pushed the summary off the screen, which is the one part
    #  a person scrolls back for.
    yield rule_dashes
    total_n = sum(1 for _, _, row_list in seen_list for row in row_list
                  if not row.file_row_f)
    tail    = "(%d test%s)" % (total_n, "" if total_n == 1 else "s")
    yield tail.rjust(width)
    yield ""
    yield rule_equals

    #  HINTS, AS THE RUN CLOSES (D-35): what failed beyond a plain
    #  deviation, by category -- not the third saying E-70 struck, but
    #  the whose-fault and the phrase the blocks do not carry.
    hint_list = hint_line_list(hint_item_list(seen_list), RUN_VOCABULARY,
                               lambda text: painted(text, ANSI_FAIL,
                                                    color_f))
    if not hint_list: return
    yield "HINTS"
    yield rule_dashes
    yield from hint_list
    yield ""
    yield rule_equals


def _title_of(row):
    """RETURN: str, the application's own title, as the author wrote
    it in the test header; the FILE NAME where none stands, so the
    block always has a heading."""
    return row.title or row.source_file


def _stamp_of(row_list):
    """
    RETURN: str, the most recent instant any row of the directory
            carries, as the page writes it ('2026y08m26d 17h16').
            '<no date>', where no row was ever run -- ABSENCE IS DATA,
            never a fabricated now.
    """
    when_list = list(getattr(row_list, "when_tuple", ())) \
                or [row.when for row in row_list if row.when]
    if not when_list: return "<no date>"
    newest = max(when_list)
    try:
        date, _, clock = newest.partition("T")
        year, month, day = date.split("-")
        hour, minute     = clock.split(":")[:2]
        return "%sy%sm%sd %sh%s" % (year, month, day, hour, minute)
    except ValueError:
        return newest


#  ---------------------------------------------------------------------
#  THE MACHINE FORMATS
#  ---------------------------------------------------------------------
def junit_line_tuple(entry_list):
    """
    YIELD: [0] str  one line of a JUnit XML document: '<testsuite>'
                    per directory, '<testcase>' per case.

    A STAIN IS A FAILURE, not a 'skipped': it was not run and it did
    not fail, and JUnit has no third word. Skipping it would tell CI
    the run was fine, which is the false testimony the stain exists to
    punish.
    """
    total_n = sum(len(row_list) for _, _, row_list in entry_list)
    fail_n  = sum(1 for _, _, row_list in entry_list
                  for row in row_list if not row.good_f)
    yield '<?xml version="1.0" encoding="UTF-8"?>'
    yield '<testsuites tests="%d" failures="%d">' % (total_n, fail_n)
    for directory, title, row_list in entry_list:
        here_fail = sum(1 for row in row_list if not row.good_f)
        yield '  <testsuite name=%s tests="%d" failures="%d">' \
              % (saxutils.quoteattr(directory), len(row_list), here_fail)
        for row in row_list:
            attribute = 'classname=%s name=%s' \
                        % (saxutils.quoteattr(directory),
                           saxutils.quoteattr(row.name))
            if row.good_f:
                yield '    <testcase %s/>' % attribute
                continue
            yield '    <testcase %s>' % attribute
            word, category, said = said_of(row)
            yield '      <failure type=%s message=%s/>' \
                  % (saxutils.quoteattr(word),
                     saxutils.quoteattr("%s: %s" % (category, said)))
            yield '    </testcase>'
        yield '  </testsuite>'
    yield '</testsuites>'


def said_of(row):
    """
    RETURN: tuple (str, str, str), what every format says of a failing
            row: [0] the word, [1] the category's prose, [2] the phrase
            -- the ONE table's, through 'lib/machine.failure_field_db'
            (D-34; "words must be the same, use references to constant
            strings").
    """
    from .lib.machine import failure_field_db
    field_db = failure_field_db(_token_of(row))
    return (field_db["reason"], field_db["text"], field_db["message"])


def _token_of(row):
    """RETURN: str, the failure token of a failing 'row' -- its hint's,
    its report's, or 'not-in-book'."""
    return hint_token_of(row) or row.report or "not-in-book"


def tap_line_tuple(entry_list):
    """
    YIELD: [0] str  one line of a TAP version 13 stream: the plan
                    first, one 'ok'/'not ok' per case, the reason as a
                    YAML block where there is one.
    """
    row_list = [row for _, _, rows in entry_list for row in rows]
    yield "TAP version 13"
    yield "1..%d" % len(row_list)
    for index, row in enumerate(row_list, start=1):
        name = "%s: %s" % (row.directory, row.name)
        if row.good_f:
            yield "ok %d - %s" % (index, name)
            continue
        yield "not ok %d - %s" % (index, name)
        yield "  ---"
        word, category, said = said_of(row)
        yield "  reason: %s" % word
        yield "  category: %s" % category
        yield "  message: %s" % said
        yield "  ..."


def json_text_of(entry_list):
    """
    RETURN: str, the whole report as one JSON document -- directories,
            their cases, and each case's verdict, reason and instant.

    'verdict' is 'true', 'false' or 'null'; NULL IS NEVER RUN, and
    never a stand-in for a failure.
    """
    from .lib import machine
    document = {"directory_list": []}
    for directory, title, row_list in entry_list:
        document["directory_list"].append({
            "directory": directory,
            "title":     title,
            "case_list": [{"name":    row.name,
                           "file":    row.source_file,
                           "choice":  row.choice,
                           #  JSON KEEPS ITS BOOLEANS for pass and
                           #  fail -- consumers exist -- and says
                           #  "aspirant" only where neither is true
                           #  (B-14).
                           #  A STAIN IS FALSE, as the run says it
                           #  (E-11), whatever the book's last word.
                           "verdict": False if row.stain_repeat_n is not None
                                      else _json_verdict(row.verdict),
                           "reason":  None if row.good_f
                                      else said_of(row)[0],
                           #  THE CATEGORY IS A WORD (intend/55 o-3), its
                           #  prose beside it.
                           "category": None if row.good_f
                                       else machine.category_word(
                                                 _token_of(row)),
                           "text":    None if row.good_f
                                      else said_of(row)[1],
                           "message": None if row.good_f
                                      else said_of(row)[2],
                           "stained": row.stain is not None,
                           #  A TIME IS VOLATILE (o-4).
                           "volatile": {"when": row.when or None}}
                          for row in row_list]})
    #  WHICH REVISION, WHICH TOOL (intend/53 V-10): the record read, and
    #  the hwut that reads it.
    from hwut.adm import version as _version
    document["revision"] = revision.read_name()
    document["hwut"]     = _version.string
    document["untested_n"] = sum(1 for _, _, r in entry_list
                                 for row in r if _untested_f(row.verdict))
    document["test_n"] = sum(len(r) for _, _, r in entry_list)
    document["fail_n"] = sum(1 for _, _, r in entry_list
                             for row in r if not row.good_f
                             and not _untested_f(row.verdict))
    document.update(machine.envelope("hwut.report", {}))
    return machine.dumped(document)


def line_tuple_of(entry_list, format_name, width, color_f=False):
    """
    YIELD: [0] str  one line of the report in the named format.

    'color_f' reaches the TRADITIONAL page only. A machine format never
    carries an escape: JUnit, TAP and JSON are parsed, not looked at.

    'entry_list' may be a GENERATOR. The traditional page streams it;
    every machine format counts or totals before its first line, so
    those take the list -- which is not a loss, because nobody WATCHES
    JUnit.
    """
    if   format_name == "traditional":
        yield from traditional_line_tuple(entry_list, width, color_f)
    elif not isinstance(entry_list, (list, tuple)):
        yield from line_tuple_of(list(entry_list), format_name, width,
                                 color_f)
    elif format_name == "junit": yield from junit_line_tuple(entry_list)
    elif format_name == "tap":   yield from tap_line_tuple(entry_list)
    else:                        yield from json_text_of(
                                             entry_list).splitlines()


@dataclass(frozen=True)
class Row:
    """ONE CASE as a caller reads it (E-101): plain fields only."""
    directory:     str
    source_file:   str
    choice:        str | None
    verdict_name:  str | None
    passed_f:      bool | None
    report:        str
    when:          int | None
    stain_repeat_n:int | None
    title:         str = ""


@dataclass(frozen=True)
class Block:
    """ONE DIRECTORY's block of the page: its title and its rows."""
    directory:  str
    title:      str
    row_tuple:  tuple = ()          # of Row
    when_tuple: tuple = ()          # every case's instant: the date


@dataclass(frozen=True)
class Request:
    """WHAT WAS ASKED of 'hwut.report' (E-101): where to look, and the
    wish that narrows it -- ONE nested record, not its keywords spelled
    out again. 'Wish' is frozen and holds nothing but plain fields, so a
    record made of it stays plain ('record_check' walks into it)."""
    directory: str  = "."
    wish:      Wish = field(default_factory=Wish)


@dataclass(frozen=True)
class Tally:
    """WHAT THE STREAM CAME TO (E-102)."""
    block_n:  int = 0
    row_n:    int = 0
    fail_n:   int = 0
    untested_n: int = 0          # intend/53 V-16: not measured on the revision
    subtle_n: int = 0            # D-34: failing rows 'hwut.help' explains
    empty_f:  bool = False
    silent_db:    dict  = None   # X-SILENT: explored directory, as seen
                                 # from the call directory -> [name, ...]
    warning_tuple: tuple = ()    # E-21: a glob the silence swallowed whole


def _row_of(crow):
    """RETURN: Row, a CRow as plain fields."""
    return Row(directory=crow.directory, source_file=crow.source_file,
               choice=crow.choice, verdict_name=crow.verdict_name,
               passed_f=crow.passed_f, report=crow.report or "",
               when=crow.when, stain_repeat_n=crow.stain_repeat_n,
               title=crow.title or "")


def wish_of(request):
    """RETURN: Wish, the one the request carries."""
    return request.wish


def request_of(wish, directory):
    """RETURN: Request, a Wish and a directory, as asked."""
    return Request(directory=directory, wish=wish)


def _crow_of(row):
    """RETURN: CRow, the row a formatter reads, from the plain Row --
               the two engine-shaped fields rebuilt from their plain
               mirrors, which is all a formatter asks of them."""
    verdict = None
    if row.verdict_name is not None:
        verdict = _Verdict(row.verdict_name, row.passed_f)
    stain = None if row.stain_repeat_n is None \
            else {"repeat_n": row.stain_repeat_n}
    return CRow(directory=row.directory, source_file=row.source_file,
                choice=row.choice, verdict=verdict, report=row.report,
                when=row.when, stain=stain, title=row.title)


class _Verdict:
    """What a formatter asks of an E_TestVerdict: its word and whether
    it passed. A Row carries those two; this stands in for the enum."""

    def __init__(self, name, passed_f):
        self.name, self.passed_f = name, passed_f

    def __str__(self):  return self.name

    def __eq__(self, other):
        return str(other) == self.name

    def __hash__(self): return hash(self.name)


def _block_writer(format_name, width, color_f, write):
    """
    RETURN: callable, a sink that WRITES each entry's lines as it comes
            and, called with None, the page's tail -- the traditional
            page, streamed, which is what this face has always done.
    """
    entry_list = _Feed()
    line_iter  = line_tuple_of(entry_list, format_name, width, color_f)
    def writer(entry):
        """RETURN: None. One entry pushed; whatever it made, written."""
        entry_list.push(entry)
        for line in line_iter:
            write(line)
            if entry_list.hungry_f: break
    return writer


class _Feed:
    """A one-entry-at-a-time iterable: the formatter pulls, the sink
    pushes, and 'hungry_f' says the formatter has asked for more."""

    def __init__(self):
        self.item, self.hungry_f, self.done_f = None, True, False

    def push(self, entry):
        """RETURN: None. The next entry, or None for the end."""
        if entry is None: self.done_f = True
        self.item, self.hungry_f = entry, False

    def __iter__(self): return self

    def __next__(self):
        if self.item is None:
            if self.done_f: raise StopIteration
            self.hungry_f = True
            raise StopIteration
        item, self.item = self.item, None
        self.hungry_f = True
        return item


def do(request, sink):
    """
    RETURN: Tally, what the stream came to: how many blocks and rows
            passed, how many cases did not stand, and whether the wish
            selected nothing at all.

    Each Block reaches 'sink' AS IT IS KNOWN (E-102) -- a directory's
    rows while the next directory is still being interviewed, which is
    what this face has always done with the screen.

    RAISES: Refused, where the directory does not stand, no root conf
            is above it, or the wish names what the tree does not hold;
            Fault, where a label file cannot be read.

    IT NEVER PRINTS.
    """
    directory = request.directory or "."
    if not os.path.isdir(directory):
        raise Refused("REFUSED: the directory '%s' does not exist" % shown_path(directory))
    try:
        #  THE REVISION, ONCE (intend/53 V-4, V-19): a root that cannot
        #  say it is refused.
        revision.obtain(root_conf_directory(os.path.abspath(directory)))
        silent_db = {}
        #  A GLOB THE SILENCE SWALLOWED WHOLE IS SAID (E-21): the reach
        #  is complete when the stream is exhausted, and read then.
        reach     = selection.CGlobReach()
        stream    = entry_stream_of(os.path.abspath(directory),
                                    wish_of(request), silent_db, reach)
        #  HELD ONLY UNTIL THE FIRST CASE: 'empty' is a fact about the
        #  WHOLE selection, and a stream cannot know it before the end
        #  -- but it CAN know the moment it stops being true.
        held_list = []
        for entry in stream:
            held_list.append(entry)
            if entry[2]: break
        else:
            return Tally(empty_f=True,
                         silent_db=silent_db,
                         warning_tuple=reach.warning_tuple())
        block_n = row_n = fail_n = subtle_n = untested_n = 0
        for where, title, row_list in itertools.chain(held_list, stream):
            block = Block(where, title,
                          tuple(_row_of(row) for row in row_list),
                          tuple(getattr(row_list, "when_tuple", ())))
            block_n += 1
            row_n   += len(block.row_tuple)
            untested_n += sum(1 for row in row_list
                              if _untested_f(row.verdict))
            fail_n  += sum(1 for row in row_list if not row.good_f
                           and not _untested_f(row.verdict))
            subtle_n += sum(1 for row in row_list
                            if not row.good_f
                            and reason_word_of(row) is not None)
            sink(block)
        return Tally(block_n=block_n, row_n=row_n, fail_n=fail_n,
                     untested_n=untested_n,
                     subtle_n=subtle_n, silent_db=silent_db,
                     warning_tuple=reach.warning_tuple())
    except RootConfMissing as error:
        raise Refused("REFUSED: %s" % error) from error
    except revision.RevisionRefused as error:
        raise Refused(str(error)) from error
    except SelectionError as error:
        raise Refused("REFUSED: %s" % error) from error
    except LabelFileError as error:
        raise Fault("FAULT: %s" % error) from error


def main(argv=None, write=None):
    """
    RETURN: E_ExitCode, the exit status (E-1): OK where the report was
            written, FAULT where '--out' could not be, REFUSED where the
            command line cannot be read, EMPTY where it selects
            nothing.

    '--out' writes the report to a file INSTEAD of stdout, so a CI
    step may ask for XML and still read the face's own faults on the
    stream it watches.
    """
    if write is None: write = print
    if argv is None:  argv  = sys.argv[1:]
    if "--help" in argv:
        from ._core import man_page
        write(man_page("hwut.report", HELP))
        return E_ExitCode.OK

    try:
        wish, rest_list = parse_wish(argv, revision_f=True)
    except WishError as error:
        write_refusal(write, "REFUSED: %s" % error, USAGE)
        return E_ExitCode.REFUSED

    arguments, completion_f = parse_or_refuse(PARSER, rest_list, write,
                                              ARG_DB)
    if completion_f:      return E_ExitCode.OK
    if arguments is None:
        write(USAGE)
        return E_ExitCode.REFUSED
    directory    = arguments.directory or "."
    format_name  = arguments.format
    if format_name == "text": format_name = "traditional"
    out_name     = arguments.out
    plain_f      = arguments.plain
    color_said_f = arguments.color
    word_list    = arguments.word
    width        = None
    if format_name not in FORMAT_TUPLE:
        write("REFUSED: '--format' takes one of %s, not '%s'%s"
              % (", ".join(FORMAT_TUPLE), format_name,
                 did_you_mean(format_name, FORMAT_TUPLE,
                              among_listed_f=True)))
        write(USAGE)
        return E_ExitCode.REFUSED
    if arguments.width is not None:
        text = arguments.width
        if not text.isdigit() or int(text) < 1:
            write("REFUSED: '--width' takes a positive integer, "
                  "not '%s'" % text)
            write(USAGE)
            return E_ExitCode.REFUSED
        width = int(text)
    #  A TEST NAMED BY PATH IS ENTERED ('services/_target.py', E-47).
    found = entered(word_list, directory, write, USAGE)
    if found is None: return E_ExitCode.REFUSED
    directory, word_list = found
    if not os.path.isdir(directory):
        write("REFUSED: the directory '%s' does not exist" % shown_path(directory))
        write(USAGE)
        return E_ExitCode.REFUSED

    wish = with_targets(wish, word_list)
    #  HELD ONLY UNTIL THE FIRST CASE. 'EMPTY' is a fact about the
    #  WHOLE selection, and a stream cannot know it before the end --
    #  but it CAN know the moment the answer stops being 'empty'. So
    #  the walk is held just long enough to see one selected case, and
    #  from there the page is written directory by directory as the
    #  tree is explored.
    #  THE FACE'S OWN SINK (E-102): the traditional page is written
    #  block by block as 'do' hands them over, so a directory reaches
    #  the screen while the next is still interviewed. A machine format
    #  counts before its first line, so its sink collects instead.
    color_f    = color_wanted_f(plain_f, out_name, sys.stdout, color_said_f)
    request    = request_of(wish, directory)
    entry_list = []
    place_list = []                 # the directories that were shown
    stream_f   = (out_name is None and format_name == "traditional")
    tty_f      = out_name is None and is_terminal(sys.stdout)
    writer     = _block_writer(format_name, width_of(width, tty_f), color_f,
                               write) \
                 if stream_f else None
    def sink(block):
        """RETURN: None. One directory's block: written now, or kept."""
        row_list = CRowList(_crow_of(row) for row in block.row_tuple)
        row_list.when_tuple = block.when_tuple
        entry = (block.directory, block.title, row_list)
        place_list.append(os.path.join(directory, block.directory))
        if writer is not None: writer(entry)
        else:                  entry_list.append(entry)
    try:
        tally = do(request, sink)
    except FaceError as error:
        write(error.said)
        return error.code
    #  THE WALLFLOWERS (X-SILENT): listed in the call directory, and
    #  REMINDED OF wherever a person reads this face -- never inside a
    #  machine format on stdout, whose reader parses every line.
    silent_db = tally.silent_db or {}
    path_list = sorted(os.path.normpath(os.path.join(directory, name))
                       for directory, name_list in silent_db.items()
                       for name in name_list)
    where     = wallflowers_writer(write)(silent_db)
    remind_f  = bool(path_list) \
                and (format_name == "traditional" or out_name is not None)
    def remind():
        """RETURN: None. The wallflower note, where one is owed; then
        the closing numbers and their bar, as 'hwut.run' closes --
        drawn from this page's own counts, and with no seconds: a
        report runs nothing."""
        if remind_f:
            write("")
            for line in wallflower_note_list(path_list, where):
                write(line)
        if format_name != "traditional" and out_name is None: return
        #  THE POINTER TO 'hwut.help' (D-34), as the run closes HINTS.
        if tally.subtle_n:
            write("")
            write(HELP_HINT_STR)
        line_list = results_line_list(tally.row_n - tally.fail_n
                                      - tally.untested_n,
                                      tally.fail_n, width_of(width, tty_f),
                                      CInk(color_f),
                                      untested_n=tally.untested_n)
        if not line_list: return
        write("")
        for line in line_list: write(line)
        #  WHICH REVISION'S VERDICTS WERE READ (intend/53 V-6).
        for line in revision.note_line_list(): write(line)
        #  WHO WORKS THERE NOW (spec/88 3.16).
        note = worker_note(worker_tuple(place_list))
        if note is not None: write(note)
    def warn():
        """RETURN: None. THE SWALLOWED GLOB (E-21), under the
        wallflowers' own rule: never inside a machine format on stdout."""
        if format_name == "traditional" or out_name is not None:
            for text in tally.warning_tuple: write(text)
    if tally.empty_f:
        #  BEFORE THE VERDICT ON THE SELECTION: it is the reason for it.
        warn()
        write("EMPTY: the wish selects no case in '%s'" % directory)
        remind()
        return E_ExitCode.EMPTY
    if writer is not None:
        writer(None)                     # the page's tail
        warn()                           # a stream knows it only now
        remind()
    else:
        line_tuple = line_tuple_of(entry_list, format_name,
                                   width_of(width, tty_f), color_f)
        if out_name is None:
            for line in line_tuple: write(line)
        else:
            line_list = list(line_tuple)
            try:
                with open(out_name, "w", encoding="utf-8", newline="\n") as file_handle:
                    file_handle.write("\n".join(line_list) + "\n")
            except OSError as error:
                write("FAULT: '%s' cannot be written -- %s" % (out_name, error))
                return E_ExitCode.FAULT
            write("written: %s (%s, %d line(s))"
                  % (out_name, format_name, len(line_list)))
            warn()
            remind()
    #  A QUERY'S EXIT IS ITS OWN (intend/55 o-6, ruled 2026-12-15; it
    #  supersedes intend/53 V-18 here): "the report succeeds as such, it
    #  only reports about failures". [FAIL] and [UNTESTED] are what it
    #  ANSWERS; the gate of a release is 'hwut.gate'.
    return E_ExitCode.OK


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ._exit import guarded
    sys.exit(guarded("hwut.report", main))
