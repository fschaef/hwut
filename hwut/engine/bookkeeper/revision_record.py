"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE VERDICTS OF A TEST DIRECTORY (intend/75, spec/75 S-1) -- ONE
         file, of this machine, held by no revision system:

    TEST/BOOK/hwut-verdicts.csv

    test;choice;variant;verdict;revision;hwut;env;report;time;check
    test-a.sh;x;;true;2406afd...;2.0.0a3-k3Pq9Z;linux,local;ok;2026-12-24T09:12:07Z;Zk3p9Q
    test-a.sh;x//result.json;;true;2406afd...;2.0.0a3-k3Pq9Z;linux,local;ok;...;b7Lm2x
    test-a.sh;x;OPT.O3;false;2406afd...+changes;2.0.0a3-k3Pq9Z;local,local;...;...;Q0aa1Z
    test-b.sh;;;true;2406afd...;2.0.0a3-k3Pq9Z;local,local;ok;...;Lw02pA

ONE LINE PER RUN AND VARIANT: the last verdict given, and what it was
given ON.

    test      the test's file name
    choice    the choice's name, empty for a test without choices; with
              '//<file>' for an extra file of run O-64 ('x//result.json',
              '//result.json')
    variant   the variants the run was made under ('--variant'), empty
              for none. A run under a variant never replaces the plain
              run's line (D-112)
    verdict   'true' | 'false'
    revision  the revision the tree stood on, in full; '+changes' at its
              end where files differed; 'unrevised' under no root
    hwut      the tool that judged: its version, '-', six signs of its
              source digest
    env       where the case ran: '<toolbox>,<host>'
    report    the report's token
    time      the instant of the measurement, UTC
    check     six signs over the directory and the line

A LINE COUNTS for whoever asks for revision R and variant V where it
names R and V and its check holds ('countable_db'). Every other run is
UNTESTED for that reader. After a commit every line names the revision
before: all is untested until run.

EVERY LINE NAMES ITS TOOL. Functional safety (ISO 26262-8 tool
confidence, DO-330) asks of a verdict which tool gave it, and only the
run knows. 'hwut.gate' says GO where every line that counts names the
same hwut.

THE CHECK tells a line changed or moved by accident -- the directory
relative to the root is summed with it, so a line copied into another
directory's file does not sum. It proves nothing against intent (K-1);
signing left hwut (intend/58).

A RUN IS NAMED BY TEST AND CHOICE, NOT BY THE REGISTER'S ID (intend/79,
ruled 2026-12-25). An id is issued by counting, and two branches count to
the same number: after a merge two tests bore one id, the green one wrote
over the red one's line, and the gate said GO (MEASURED, intend/79 section
1). A name needs nobody to issue it -- two files of a directory cannot
bear one --, and the line reads without the register: evidence that is
read years later says which test it speaks of.
A FILE OF THE FORM BEFORE ('run;variant;...', keyed by id) is not read:
its lines name numbers that this module cannot tell from one another. The
next run writes the file anew.

THE EVIDENCE OF A REVISION is not this file: 'hwut.gate' writes it
(spec/75, step 2).
______________________________________________________________________________
"""
import base64
import hashlib
import os
import time
from dataclasses import dataclass

from ...auxiliary.installation import source_digest

VERDICT_FILE_NAME   = "hwut-verdicts.csv"
#  WHAT A DIRECTORY UNDER NO ROOT NAMES AS ITS REVISION (library use, a
#  unit page in a bare temporary directory).
UNREVISED_NAME      = "unrevised"
RECORD_SEPARATOR    = ";"
RECORD_COLUMN_TUPLE = ("test", "choice", "variant", "verdict", "revision",
                       "hwut", "env", "report", "time", "check")
HEAD_LINE           = RECORD_SEPARATOR.join(RECORD_COLUMN_TUPLE)
#  THE HEAD OF THE FORM BEFORE intend/79: a run by its id. Not read.
FORMER_HEAD_LINE    = "run;variant;verdict;revision;hwut;env;report;time;check"
CHECK_SIGN_N        = 6
#  WHERE A CASE RAN, where nothing says otherwise: this machine, no
#  toolbox but its own.
ENV_DEFAULT         = "local,local"


def hwut_version():
    """RETURN: str, the version of the running hwut ('adm/version.py')."""
    from ...adm import version
    return version.string


def sources_text():
    """RETURN: str, 16 hex digits naming this installation's source
    (auxiliary/installation.py; 'hwut.about' prints the same)."""
    return source_digest()[1]


def _signs(digest_bytes):
    """RETURN: str, the first CHECK_SIGN_N signs of 'digest_bytes' in
    URL-safe base64."""
    return base64.urlsafe_b64encode(digest_bytes).decode("ascii")[:CHECK_SIGN_N]


def hwut_text():
    """
    RETURN: str, the running hwut as a line names it: '<version>-<six
            signs>', the signs being the URL-safe base64 of the eight
            bytes 'hwut.about' prints as 16 hex digits.
    """
    return "%s-%s" % (hwut_version(), _signs(bytes.fromhex(sources_text())))


def now_text():
    """RETURN: str, this instant in UTC, to the second: the 'time' of a
    measurement ('2026-12-14T09:12:07Z')."""
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def path_of(directory):
    """RETURN: str, the verdict file of the TEST directory 'directory':
    'BOOK/hwut-verdicts.csv', beside the register. Not under 'TMP/', which
    is deletable at any time (intend/76 FS-1, ruled 2026-12-25)."""
    from .bookkeeper import BOOK_DIRECTORY_NAME
    return os.path.join(directory, BOOK_DIRECTORY_NAME, VERDICT_FILE_NAME)


def dir_name_of(directory, root):
    """
    RETURN: str, 'directory' relative to 'root', with '/': what a line's
            check sums besides the line; '' where no root stands.
    """
    if root is None: return ""
    return os.path.relpath(os.path.realpath(directory),
                           os.path.realpath(root)).replace(os.sep, "/")


def check_of(dir_name, cell_list):
    """
    RETURN: str, the check of a line whose cells before 'check' are
            'cell_list', standing in the directory 'dir_name'.
    """
    text = dir_name + "\n" + RECORD_SEPARATOR.join(cell_list)
    return _signs(hashlib.sha256(text.encode("utf-8")).digest())


@dataclass(frozen=True, slots=True)
class CLine:
    """One verdict: the cells of its line, in the file's order."""
    test:     str
    choice:   str
    variant:  str
    verdict:  str
    revision: str
    hwut:     str
    env:      str
    report:   str
    time:     str
    check:    str = ""

    @property
    def run(self):
        """RETURN: tuple, (test, choice): the run the line speaks of, by
        its names."""
        return (self.test, self.choice)

    def key(self):
        """RETURN: tuple, (run, variant): what a file holds one line of."""
        return (self.run, self.variant)

    def cell_list(self):
        """RETURN: list of str, the cells the check sums."""
        return [self.test, self.choice, self.variant, self.verdict,
                self.revision, self.hwut, self.env, self.report, self.time]

    def text(self):
        """RETURN: str, the line as written, without its end."""
        return RECORD_SEPARATOR.join(self.cell_list() + [self.check])


def line_made(dir_name, run, variant, verdict, revision, env, report,
              time_text):
    """
    RETURN: CLine, a verdict given NOW by this hwut for the run 'run'
            ((test, choice), by name), its check summed for the directory
            'dir_name'.
    """
    line = CLine(run[0], run[1], variant, verdict, revision, hwut_text(),
                 env or ENV_DEFAULT, report, time_text or now_text())
    return CLine(*line.cell_list(), check_of(dir_name, line.cell_list()))


def line_renamed(line, dir_name, run):
    """
    RETURN: CLine, 'line' as it stands -- its verdict, its revision, the
            hwut that gave it, its time --, speaking of the run 'run'
            ((test, choice)) in the directory 'dir_name': what
            'hwut.rename' makes of a line whose test or choice got another
            name. Only the names and the check differ.
    """
    cell_list = [run[0], run[1]] + line.cell_list()[2:]
    return CLine(*cell_list, check_of(dir_name, cell_list))


def marked_changed(directory, dir_name, revision, since):
    """
    RETURN: int, the number of lines in the verdict file of the TEST
            directory 'directory' (standing as 'dir_name' below its root)
            that named 'revision', were given at or after 'since' (a
            'now_text'), and name '<revision>+changes' now, their checks
            summed anew; 0 where there is none or no file.

    The lines of a run during which the tree left its revision (intend/76
    FS-2): what they measured was not the revision.
    """
    from ...auxiliary.revision import CHANGES_SUFFIX
    path    = path_of(directory)
    line_db = line_db_of(read(path, dir_name).line_list)
    n       = 0
    for key, line in list(line_db.items()):
        if line.revision != revision or line.time < since: continue
        cell_list = line.cell_list()
        cell_list[RECORD_COLUMN_TUPLE.index("revision")] = \
            revision + CHANGES_SUFFIX
        line_db[key] = CLine(*cell_list, check_of(dir_name, cell_list))
        n += 1
    if n: write(path, line_db)
    return n


@dataclass(frozen=True, slots=True)
class CRecord:
    """What a verdict file holds: 'line_list' -- every line whose check
    holds, as written, in the file's order --, 'broken_n' -- the lines
    that are no verdict (cells missing, a check that does not hold) --,
    'head_f': its first line is hwut's, and 'former_f': its first line is
    the one of the form before intend/79 (a run by its id), which is not
    read."""
    line_list: tuple = ()
    broken_n:  int   = 0
    head_f:    bool  = True
    former_f:  bool  = False


def read(path, dir_name):
    """
    RETURN: CRecord, the verdict file at 'path', standing in 'dir_name';
            an empty one where no file can be read.
    """
    try:
        with open(path, encoding="utf-8", newline="") as handle:
            text_list = handle.read().splitlines()
    except (OSError, UnicodeDecodeError):
        return CRecord()
    if text_list and text_list[0] == FORMER_HEAD_LINE:
        return CRecord((), 0, False, True)
    if not text_list or text_list[0] != HEAD_LINE:
        return CRecord((), len(text_list), False)
    line_list, broken_n = [], 0
    for text in text_list[1:]:
        if not text.strip(): continue
        cell_list = text.split(RECORD_SEPARATOR)
        if len(cell_list) != len(RECORD_COLUMN_TUPLE) \
           or cell_list[-1] != check_of(dir_name, cell_list[:-1]):
            broken_n += 1
            continue
        line_list.append(CLine(*cell_list))
    return CRecord(tuple(line_list), broken_n, True)


def _verdict_rank(line):
    """RETURN: int, 0 for a line that fails, 1 else: of two lines of one
    run the failing one stands (spec/75 S-1.3)."""
    return 0 if line.verdict == "false" else 1


def line_db_of(line_list):
    """
    RETURN: dict, ((test, choice), variant) -> CLine. Of two lines of one run and
            variant -- a file someone held in a revision system and
            merged -- the one that fails, else the upper one.
    """
    result = {}
    for line in line_list:
        standing = result.get(line.key())
        if standing is None or _verdict_rank(line) < _verdict_rank(standing):
            result[line.key()] = line
    return result


def twice_n(line_list):
    """RETURN: int, the (run, variant) that stand more than once."""
    seen, twice = set(), set()
    for line in line_list:
        (twice if line.key() in seen else seen).add(line.key())
    return len(twice)


def countable_db(line_list, revision, variant):
    """
    RETURN: dict, (test, choice) -> CLine: the lines that COUNT for
            whoever asks for 'revision' and 'variant' (spec/75 S-2). Every
            other run is untested for that reader.
    """
    return {key[0]: line for key, line in line_db_of(line_list).items()
            if key[1] == variant and line.revision == revision}


def _run_order(key):
    """RETURN: tuple, the sort key of ((test, choice), variant): the test,
    the choice -- the file of an O-64 row behind its choice
    ('x//a.csv' after 'x', before 'y') --, then the variant."""
    choice, _, file_name = key[0][1].partition("//")
    return (key[0][0], choice, file_name, key[1])


def text_of(line_db):
    """RETURN: str, the whole file for 'line_db' (((test, choice),
    variant) -> CLine): the head, then the lines sorted by their names."""
    return "".join([HEAD_LINE + "\n"]
                   + [line_db[key].text() + "\n"
                      for key in sorted(line_db, key=_run_order)])


def write(path, line_db):
    """
    RETURN: None. 'line_db' (((test, choice), variant) -> CLine) written to 'path';
            the file removed where 'line_db' is empty and one stands.
            Written beside and replaced: a reader never meets half a
            file.
    """
    if not line_db:
        if os.path.exists(path): os.remove(path)
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8", newline="") as handle:
        handle.write(text_of(line_db))
    os.replace(temporary, path)


@dataclass(frozen=True, slots=True)
class CRecordPlace:
    """Where a directory's verdicts stand and what is asked of them:
    'path', the verdict file; 'name', the revision a line must name to
    count; 'dir_name', the directory relative to the root (what a
    line's check sums); 'asked_f', True where a face named the revision
    ('--revision') -- nothing is written then."""
    path:     str
    name:     str
    dir_name: str
    asked_f:  bool = False
