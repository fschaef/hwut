"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE
       THE BOOKKEEPER -- one test directory: what a test IS, what it
       HAS DONE, and THE NAMING of every file that carries it.

DESCRIPTION
       ONE BASE: 'GOOD/result_db.json'. It records properly; there is
       nothing to bless about it. The file is write-protected as every
       other file in GOOD -- a guard against careless hands. This
       adapter is the ONLY way in or out: it unprotects, writes
       atomically, re-protects.

       THE NAMING. A record's key is (test, choice, subject); the
       Bookkeeper turns it into the file that carries it -- nominal
       under 'GOOD/', candidate under 'TMP/store/', the raw and cadence
       sidecars beside the candidate. Whoever reads or writes those
       files asks here for the path; the reading and writing themselves
       are the caller's.

       THE ENTRIES. One entry per (test, choice, operation),
       OVERWRITTEN -- state now, never a log; what was done before is
       the concern of the software configuration management system. The
       Bookkeeper DERIVES an entry from the result, the configuration
       and the goal: verdict and report from the result, both halves of
       freeing (canonicaliser, compare setup) from the choice's
       configuration, 'when' and 'host' added here, and THE ATTRIBUTION
       -- the record of every process that produced the result -- made
       durable beside them.

       THE REPRODUCTION. Each write refreshes the test's and the
       choice's reproducible configuration in the base, so a query can
       answer what a test is configured to do from the base alone.

       THE DIVERGENCE is detected ON CALL. The caller hands in what is
       DECLARED; the Bookkeeper answers what is recorded but declared
       no longer: a test reads DELETED, a choice NON-RESPONSIVE. What
       either verdict means is the caller's -- under 'run all tests' it
       is an error, under 'run this test with that choice' it is not.
       Healing is a service (rename, remove), never a guess.

       A missing or damaged base reads as EMPTY: the base is a record,
       and its loss must never fail a run.
______________________________________________________________________________
"""
import csv
import json
import os
import sys
import platform
import stat
from   dataclasses import fields, is_dataclass
from   enum        import Enum
from   pathlib     import Path
from   contextlib  import contextmanager
from .configuration import E_TestVerdict, NamingConfig
from .test_id_db import FILE_NAME as _REGISTER_FILE_NAME
from .test_id_db import TestIdDb
from hwut.auxiliary.shown_path import shown_path
from ...auxiliary.file_state import file_state
from ...auxiliary.no_entry import (OUT_DIRECTORY_NAME,
                                    TRANSIENT_DIRECTORY_NAME)

#  THE STORE'S GROUND, under the transient root 'TMP/' (services E-24).
#  Re-exported by 'stream_store'.
STORE_DIRECTORY_NAME = TRANSIENT_DIRECTORY_NAME + "/store"

#  THE BOOK IS A TABLE (B-6): one row per (test, choice, operation), and
#  one row per choice with 'operation' empty for the choice's own facts.
BOOK_FILE_NAME             = "book.csv"
#  THE BOOK'S OWN DIRECTORY (intend/53 V-15): the record of a TEST
#  directory -- the register, and the verdicts by revision -- beside
#  'GOOD/', which holds testimony (the nominals) alone.
BOOK_DIRECTORY_NAME        = "BOOK"
#  WHERE THE BOOK STOOD BEFORE V-15: read where 'BOOK/book.csv' does not
#  stand, and removed at the first write (B-10's rule).
LEGACY_GOOD_BOOK_NAME      = "book.csv"
#  Read once, then replaced: a book written before B-6.
#  THE NAMES THE BOOK HAS WORN, newest first: read where the current
#  one does not stand, and gone at the first write (B-10).
LEGACY_BOOK_FILE_TUPLE     = ("result_db.csv", "result_db.json")
#  THE TABLE (B-7, B-8): one row per (test, choice); ';' between cells,
#  never quoted -- a name carrying ';' is refused at the validator. AN
#  EMPTY 'test' CELL MEANS "the same as the row above": an empty name
#  means nothing else, so it needs no mark.
BOOK_SEPARATOR = ";"

#  WHAT A NAME MAY NOT CARRY, because the table would not survive it.
#  THE BOOK NAMES THESE, AND WHOEVER ENFORCES THEM ASKS -- the
#  specification's door refuses a name at the moment it is read
#  ('orchestrator/exploration/validator.py'), and does so from THIS
#  tuple, so a separator that changes here changes there without the
#  bookkeeper knowing who its clients are.
BOOK_FORBIDDEN_IN_NAME = (BOOK_SEPARATOR,)

#  WHAT THE BOOKKEEPER OWNS UNDER 'GOOD/', by name -- the book, the book
#  it replaced, the register. Everything else there is a NOMINAL, an
#  oracle. Whoever walks 'GOOD/' for oracles ('hwut.sanitize',
#  operations' hygiene suite) ASKS THIS, and never carries a list: a
#  file the bookkeeper adds is then skipped everywhere without the
#  bookkeeper knowing who walks.
GOOD_OWNED_FILE_TUPLE = (BOOK_FILE_NAME,) + LEGACY_BOOK_FILE_TUPLE \
                        + (_REGISTER_FILE_NAME,)
#  THE REGISTER'S TWO COLUMNS COME LAST, so that every column standing
#  before this entry keeps its place and an older book reads unchanged
#  (a row ends with its last fact, B-9).
#  NO INSTANT OF ACCEPTANCE (B-25): the book is versioned with its
#  nominals (B-24), so git dates every acceptance; a column of dates
#  was a second, poorer copy, empty wherever a nominal arrived by a
#  commit. A book that still carries such a column reads unchanged:
#  an unknown column is ignored.
#  NO COVERAGE TOKEN (B-27): a coverage run books nothing (coverage
#  D-38); its record is its whole product. An older book's 'coverage'
#  column is ignored like any unknown one.
#  NO STDERR COLUMN (B-29): what stderr leaves in the book is a STAIN,
#  and a stain needs no column of its own. An older book's 'stderr'
#  column is ignored like any unknown one, and gone at its next write.
#  NO PLATFORM COLUMN (ruled 2026-12-10, plan/50 P-4: "platforms do not
#  enter book.csv"): an older book's 'platform' column is ignored like any
#  unknown one, and gone at its next write.
#  NO VERDICT, NO REPORT (intend/53 V-12, ruled 2026-12-13): a verdict
#  is a measurement OF A REVISION and stands in that revision's record,
#  'BOOK/<revision>.csv' ('revision_record.py', B-35). An older book's
#  'verdict' and 'report' columns are ignored -- they name no revision --
#  and gone at its next write. The STAIN stays: it is a decision about
#  the test ("not run again until proven steady"), not a measurement.
_COLUMN_TUPLE  = ("test", "choice", "stain", "test_id", "choice_id")

NO_CHOICE_KEY       = "<none>"

#  Subject -> the suffix a NOMINAL carries. 'stdout' is spelt hwut
#  1.0's way, because the accepted files of an existing tree carry
#  that name and 1.0 still reads them. A subject absent here keeps
#  its own name.
NOMINAL_SUFFIX_DB   = {"stdout": "txt"}

#  THE SIDECARS a record may carry, by suffix -- the naming's own, so a
#  reader that strips them and a writer that adds them agree.
SIDECAR_SUFFIX_TUPLE = (".raw", ".times", ".when")


def key_parts_of(name):
    """
    RETURN: (test, choice, subject), read back out of a record's file
                name -- the inverse of 'Bookkeeper.key'. 'choice' is
                None for a test without choices. Sidecar suffixes are
                stripped first, so 'test-x.py--basic.txt.when' and
                'test-x.py--basic.txt' both answer
                ('test-x.py', 'basic', 'stdout'); a suffix in
                'SUBJECT_BY_SUFFIX_DB' is read back as its subject.
            None, where the name has no subject part at all.

    THE ONE PLACE THE KEY IS READ, as 'key' is the one place it is
    written. It says nothing about whether the TEST part is a source
    file -- that gate is the caller's, since only the caller knows
    which extensions the tree admits.
    """
    stem = name
    for suffix in SIDECAR_SUFFIX_TUPLE:
        if stem.endswith(suffix): stem = stem[:-len(suffix)]
    remainder, dot, suffix = stem.rpartition(".")
    if not dot: return None
    if "--" in remainder:
        test, _, choice = remainder.partition("--")
    else:
        test, choice = remainder, None
    return test, choice, SUBJECT_BY_SUFFIX_DB.get(suffix, suffix)


def error_witness_name(test, choice):
    """RETURN: str, '<test>--<choice>.err' ('<test>.err' without a
               choice) -- the file name of the error witness.

    The one spelling; 'Bookkeeper.error_witness_path' puts it under
    'OUT/'. Module-level so that a stage holding a configuration and
    no Bookkeeper spells it identically."""
    stem = test if choice is None else "%s--%s" % (test, choice)
    return "%s.err" % stem
#  THE WAY BACK: a reader that finds a file must name the SUBJECT it
#  belongs to, not the suffix it wears. One table, both directions.
#  A LINK STANDS IN PLACE OF THE STDOUT NOMINAL (B-32): 'x--c.link' is
#  read back as the key of 'x--c.txt', so every walker of GOOD/ sees the
#  case, not a subject called 'link'.
SUBJECT_BY_SUFFIX_DB = {suffix: subject
                        for subject, suffix in NOMINAL_SUFFIX_DB.items()}
SUBJECT_BY_SUFFIX_DB["link"] = "stdout"

_OPERATION_BY_GOAL  = {"VERDICT": "Run",
                       "DISPLAY": "Display",
                       "NOMINAL": "Accept"}

E_DIVERGENCE_DELETED        = "deleted"
E_DIVERGENCE_NON_RESPONSIVE = "non-responsive"


def this_host():
    """
    RETURN: str, a host tag for an entry, 'linux-x86_64/<node>'.

    Coarse on purpose: it exists to compare compute speed between hosts,
    not to identify a machine.
    """
    return "%s-%s/%s" % (platform.system().lower(), platform.machine(),
                         platform.node())



#  THE TABLE CODEC (B-6). The model the accessors answer from stays
#  what it was; only its life on disk is a table.

class RegisterFault(Exception):
    """A register that is no register: 'path', the number and the text of
    the first line that is no line of one, and why -- or, with 'line_n'
    None, 'why' alone: what the register as a whole says wrong. 'remedy'
    is what a person does about it."""

    REMEDY_LINE   = ("the register holds what is no line of one (a merge "
                     "not resolved?);\n            set it right, then call "
                     "again")
    REMEDY_DOUBLE = ("an id that stands twice is what two branches leave, "
                     "each having issued it;\n            keep one side's "
                     "register whole, or take the rows of one of the "
                     "tests out:\n            the next run registers what "
                     "is missing")

    def __init__(self, path, line_n, line, why, remedy=None):
        """RETURN: RegisterFault, saying file, line and reason."""
        super().__init__("%s:%i: %s: '%s'" % (path, line_n, why, line)
                         if line_n is not None else "%s: %s" % (path, why))
        self.path, self.line_n, self.line, self.why = path, line_n, line, why
        self.remedy = remedy or self.REMEDY_LINE


def doubled_id_fault_of(path, content):
    """
    RETURN: RegisterFault, naming the first id of the register at 'path'
                (its book model 'content') that more than one name bears,
                and its bearers;
            None, where every id names one.

    AN ID THAT STANDS TWICE IS A BROKEN REGISTER (ruled 2026-12-26, 12:18;
    the list of errors, D-130): registering goes by id, so a run on such a
    register wrote a choice of one test under the name of the other. It is
    refused by every face until a person has set it right; hwut repairs
    nothing.
    """
    doubled_list = doubled_id_list(content)
    if not doubled_list: return None
    id_text, name_tuple = doubled_list[0]
    return RegisterFault(path, None, None,
                         "id %s stands for %s"
                         % (id_text, " and ".join("'%s'" % name
                                                  for name in name_tuple)),
                         RegisterFault.REMEDY_DOUBLE)


def register_fault_of(path, line_list):
    """
    RETURN: RegisterFault, the first line of the register's text
                'line_list' that is no line of a register -- a second
                head line '# vut-register', a first line below the '#'
                block that is not the column head ('test' its first
                cell);
            None, where every line is one.

    WHAT THIS IS FOR (bookkeeper B-44, ruled 2026-12-26: "we should not
    work on trash. if a register is broken, we should refuse!"): a merge
    that was not resolved leaves lines of the revision system in the file.
    hwut knows no revision system's marks; it knows what a register's line
    is.

    WHAT IT CANNOT SEE: a foreign line among the ROWS. A row of one cell
    is a test without choice, stain or id (B-9: a row ends with its last
    fact), and a row of an older book may hold more cells than its head
    (the 'platform' column) -- no count of cells says "no row". Two sides
    that both wrote the register differ in the head line's 'generation', so their marks
    stand around the head, where they are seen.
    """
    head_n, column_head_f = 0, False
    for i, line in enumerate(line_list, 1):
        if line.startswith("# vut-register"):
            head_n += 1
            if head_n > 1:
                return RegisterFault(path, i, line, "a second head line")
        elif line.startswith("#") or column_head_f:
            continue
        else:
            #  THE FIRST LINE BELOW THE '#' BLOCK. B-6's one-day table was
            #  ','-separated: its head says 'test' first as well.
            separator = BOOK_SEPARATOR if BOOK_SEPARATOR in line else ","
            if line.split(separator)[0] != _COLUMN_TUPLE[0]:
                return RegisterFault(path, i, line,
                                     "not the column head of a register")
            column_head_f = True
    return None


def _rows_of_model(content):
    """
    YIELD: [0] dict  one row per (test, choice), in that order -- the
                     file is stable under re-writing and a diff honest.
                     The 'test' cell is EMPTY where it repeats the
                     row above (B-9).
    """
    last_test = None
    for test in sorted(content):
        choice_db = content[test].get("choices", {})
        for key in sorted(choice_db, key=lambda k: (k != NO_CHOICE_KEY, k)):
            #  THE ROW OF AN EXTRA FILE (run O-64, 'a//r.json') IS NO
            #  REGISTRATION: it is not written (B-43). It lives in the
            #  model, and comes back from the verdict file's lines.
            if file_row_split(key) is not None: continue
            book  = choice_db[key]
            yield {"test":   "" if test == last_test else test,
                   "choice": "" if key == NO_CHOICE_KEY else key,
                   "stain":          stain_text(book.get("stain")),
                   #  THE REGISTER'S COLUMNS (B-13): the id of the
                   #  application and the id of the choice. The MARKS
                   #  are not here -- they bound a SCOPE, and a row can
                   #  be removed (B-2).
                   "test_id":        book.get("test_id") or "",
                   "choice_id":      book.get("choice_id") or ""}
            last_test = test


def _model_of_rows(row_iterable):
    """
    RETURN: dict, the model rebuilt from the table's rows -- the exact
            inverse of '_rows_of_model'. An EMPTY 'test' cell is the
            row above's (B-8; B-7's one-day ':' is read the same way);
            an unknown column is ignored and a missing one reads as
            absent. A table with an 'operation' column (the
            one-day shape of B-6) is folded: its 'Run' row is the
            choice's decision, its operation-less row the facts.
    """
    content   = {}
    last_test = None
    for row in row_iterable:
        test = row.get("test") or ""
        if test in ("", ":"): test = last_test or ""
        if not test: continue              # a first row with no name
        last_test = test
        key  = row.get("choice") or NO_CHOICE_KEY
        book = content.setdefault(test, {}).setdefault("choices", {}) \
                      .setdefault(key, {})
        operation = row.get("operation")
        if operation == "Accept":          # B-6's Accept row: no fact left
            continue
        if operation is not None and operation not in ("", "Run"):
            continue                       # B-6's Display rows
        #  A 'verdict' COLUMN IS READ NO MORE (intend/53 V-12): it names
        #  no revision; the record of the revision overlays the model.
        for name in ("test_id", "choice_id"):
            if row.get(name): book[name] = row[name]
        stain = stain_of_text(row.get("stain") or "")
        if stain is not None: book["stain"] = stain
    return content


def _model_of_legacy(content):
    """
    RETURN: dict, a pre-B-6 book ('result_db.json') as the model: the
            'Run' operation's verdict and report become the choice's;
            the 'Accept' operation and every configuration key are
            dropped, since both left the book (B-6, B-25).
    """
    model = {}
    for test, test_book in content.items():
        if not isinstance(test_book, dict): continue
        choice_db = test_book.get("choices", {})
        if not isinstance(choice_db, dict): continue
        for key, choice_book in choice_db.items():
            if not isinstance(choice_book, dict): continue
            out = model.setdefault(test, {}).setdefault("choices", {}) \
                       .setdefault(key, {})
            stain = choice_book.get("stain")
            if isinstance(stain, dict) and "repeat_n" in stain:
                out["stain"] = {"repeat_n": int(stain["repeat_n"]),
                                "keyword_list": []}
            operation_db = choice_book.get("operations", {})
            if not isinstance(operation_db, dict): continue
            run = operation_db.get("Run")
            if isinstance(run, dict) and "verdict" in run:
                out["verdict"] = _verdict_of_legacy(run["verdict"])
                out["report"]  = run.get("report", "")
    return model


def _without_register_columns(entry):
    """
    RETURN: dict, a copy of 'entry' whose choices bear no 'test_id' and
            no 'choice_id'; every other field as it stood.

    AN ID IS THE DIRECTORY'S, NEVER THE TEST'S (E-46). An entry handed
    from one directory's book to another still carries the ids the
    source issued, and they mean nothing under the new roof.
    """
    fresh = dict(entry)
    if "choices" not in entry: return fresh
    choice_db = {}
    for key, book in entry["choices"].items():
        book = dict(book)
        book.pop("test_id", None)
        book.pop("choice_id", None)
        choice_db[key] = book
    fresh["choices"] = choice_db
    return fresh


def _verdict_text(verdict):
    """
    RETURN: str, the book's token for 'verdict' -- an E_TestVerdict.
            '' for None: a row that carries no verdict.

    THE ONE PLACE the enum becomes text. A bool never reaches here:
    '_model_of_rows' and the legacy reader hand every verdict over as
    the enum, and 'of_bool' is where a run's bool became one.
    """
    if verdict is None: return ""
    assert isinstance(verdict, E_TestVerdict), repr(verdict)
    return verdict.value


def _verdict_of_legacy(value):
    """
    RETURN: E_TestVerdict, of what a legacy JSON book held under
            'verdict' -- a bool, or already a token.
            None, where it held neither.
    """
    if isinstance(value, E_TestVerdict): return value
    if isinstance(value, bool):          return E_TestVerdict.of_bool(value)
    if isinstance(value, str):           return E_TestVerdict.of_text(value)
    return None


def _bool_text(value):
    """RETURN: str, 'true'/'false' for a bool; '' for None."""
    if value is None: return ""
    return "true" if value else "false"


def _bool_of_text(text):
    """RETURN: bool, of 'true'/'false'; None for anything else."""
    if text == "true":  return True
    if text == "false": return False
    return None



#  THE STAIN (B-18): one cell of keywords, '|'-separated. 'N repeat' is
#  the repetition instability that 'hwut.run.stability' convicted over N
#  repeats; every other keyword names a disqualification of its own --
#  'constraint': the GOOD contradicts its own constraints.
#  'stderr-untolerated': a run found the test SPEAKING ON STDERR while
#  its block does not tolerate it (services E-136). A stain is a BAD
#  MARK: that stderr is tolerated is no stain, and leaves no trace here.
#  Set by the run that fails 'unexpected-stderr', taken away by the
#  first run or acceptance that passes.
STAIN_REPEAT_WORD     = "repeat"
STAIN_CONSTRAINT_WORD = "constraint"
STAIN_STDERR_WORD     = "stderr-untolerated"


def stain_of_text(text):
    """
    RETURN: dict, the stain a book cell states -- 'repeat_n' (int) where
            it carries 'N repeat', and 'keyword_list', every other keyword
            in the order written.
            None, the cell is empty: the choice is clean.
    """
    repeat_n, keyword_list = None, []
    for word in (part.strip() for part in text.split("|")):
        if not word: continue
        count, _, tail = word.partition(" ")
        if tail.strip() == STAIN_REPEAT_WORD and count.isdigit():
            repeat_n = int(count)
        elif word not in keyword_list:
            keyword_list.append(word)
    if repeat_n is None and not keyword_list: return None
    stain = {"keyword_list": keyword_list}
    if repeat_n is not None: stain["repeat_n"] = repeat_n
    return stain


def stain_text(stain):
    """RETURN: str, the book cell of 'stain' -- 'N repeat' first, then the
               keywords, '|'-separated; '' where the choice is clean."""
    if not stain: return ""
    word_list = []
    if stain.get("repeat_n") is not None:
        word_list.append("%d %s" % (stain["repeat_n"], STAIN_REPEAT_WORD))
    word_list.extend(stain.get("keyword_list") or ())
    return "|".join(word_list)


def unstable_f(stain):
    """RETURN: bool, the stain convicts of REPETITION INSTABILITY -- the
               one kind that keeps a choice from being run or accepted."""
    return bool(stain) and stain.get("repeat_n") is not None


def _remarked(path, placed_list):
    """
    RETURN: bool, True where the file at 'path' was written; False where
            every remark already stood in it, or no file stands.

    WHAT A RUN FOUND, WHERE IT WAS FOUND (services E-123): each remark of
    'placed_list' -- (line_n, text) -- becomes '## <text>' inside a
    '##! constraint-violation' region DIRECTLY AFTER line 'line_n'
    (1-based, the file as it stands); a remark without a line (a variable
    never bound) goes into the region at the file's HEAD. The region is a
    BAD one (compare C-21): it keeps the case from passing and says why. A remark already standing anywhere
    in the file is not written again: a run meeting the same finding twice
    writes it once.

    A '.link' IN THE NOMINAL'S PLACE IS NOT WRITTEN THROUGH (B-32): 'path'
    is the case's own '.txt', which does not stand, so nothing is written
    -- the text the link names is another case's GOOD.
    """
    if not path.exists(): return False
    line_list = path.read_text(encoding="utf-8").split("\n")
    present   = set(line.strip() for line in line_list)
    at_db, head_list = {}, []
    for line_n, remark in placed_list:
        line = "## %s" % remark
        if line in present: continue
        present.add(line)
        if line_n is None or not 0 < line_n <= len(line_list):
            head_list.append(line)
        else:
            at_db.setdefault(line_n, []).append(line)
    if not at_db and not head_list: return False
    #  FROM THE BOTTOM UP, so no insertion moves a line still to come.
    for line_n in sorted(at_db, reverse=True):
        line_list[line_n:line_n] = [VIOLATION_BEGIN_LINE] + at_db[line_n] \
                                   + ["####"]
    if head_list:
        end_i = _head_region_end(line_list, "constraint-violation")
        if end_i is None:
            line_list = [VIOLATION_BEGIN_LINE] + head_list + ["####"] \
                        + line_list
        else:
            line_list = line_list[:end_i] + head_list + line_list[end_i:]
    path.write_text("\n".join(line_list), encoding="utf-8", newline="\n")
    return True


VIOLATION_BEGIN_LINE = "##! constraint-violation"


def _head_region_end(line_list, kind):
    """
    RETURN: int, the index of the '####' that closes a '##! <kind>' region
                 opening on the FIRST line (regions nested inside it
                 counted);
            None, the first line opens no such region, or it never closes.
    """
    if not line_list: return None
    word_list = line_list[0].strip()[3:].split() \
                if line_list[0].strip().startswith("##!") else []
    if word_list[:1] != [kind]: return None
    depth = 0
    for i, line in enumerate(line_list):
        stripped = line.strip()
        if stripped.startswith("##!"): depth += 1
        elif stripped == "####":
            depth -= 1
            if depth == 0: return i
    return None


def _plain(value):
    """
    RETURN: the value if JSON can carry it; an Enum's name; a
            dataclass's fields, each made plain; the repr otherwise.

    The base is read by anything, so nothing Python-shaped may reach it.
    """
    if isinstance(value, (str, int, float, bool, type(None))): return value
    if isinstance(value, Enum):           return value.name
    if isinstance(value, (list, tuple)):  return [_plain(v) for v in value]
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}
    if is_dataclass(value):
        return {f.name: _plain(getattr(value, f.name))
                for f in fields(value)}
    return repr(value)


def compare_setup_delta(options):
    """
    RETURN: dict, every compare setting that DIFFERS from the default.
            {},   the setup is compare's default throughout.

    ONLY THE DIFFERENCES. A default setup adds nothing to an entry,
    and recording the whole of compare's Configuration would make every
    entry grow whenever compare gained an option. What is worth
    keeping is what somebody CHOSE.

    Nothing here names a tolerance: the walk is over whatever compare
    DECLARES, so a tolerance compare has not invented yet is recorded the
    day it is used. The declaration is read through 'dataclasses.fields'
    -- the same source compare's own defaults stand in, so the delta and
    the defaults cannot disagree about what a member is.
    """
    if options is None: return {}
    from ..compare.api import Configuration
    default    = Configuration()
    difference = {}

    for field in fields(Configuration):
        name   = field.name
        chosen = getattr(options, name, None)
        plain  = getattr(default, name, None)
        if name == "pattern_finder":
            for inner in fields(plain):
                a = getattr(chosen, inner.name, None)
                b = getattr(plain,  inner.name, None)
                if a != b: difference[inner.name] = _plain(a)
            continue
        if chosen != plain:
            difference[name] = _plain(chosen)
    return difference


def _subsequence_f(small, large):
    """
    RETURN: bool, True where every line of 'small' stands in 'large' in
            the same order -- 'large' may hold lines between and around
            them, and holds no line of 'small' out of turn.
    """
    it = iter(large)
    return all(line in it for line in small)


def book_path_of(directory):
    """
    RETURN: Path, 'BOOK/book.csv' of the TEST directory 'directory' -- the
            ONE place of its book (intend/53 V-15), standing or not.
    """
    return Path(directory) / BOOK_DIRECTORY_NAME / BOOK_FILE_NAME


def standing_book_path(directory):
    """
    RETURN: Path, the book of 'directory' a READER opens: 'BOOK/book.csv'
                 where it stands, else one before V-15 ('GOOD/book.csv');
            None, where neither stands.
    """
    for path in (book_path_of(directory),
                 Path(directory) / "GOOD" / LEGACY_GOOD_BOOK_NAME):
        if path.exists(): return path
    return None


def nominal_stands_f(directory, test, choice=None):
    """
    RETURN: True,  an ACCEPTED record of that (test, choice) stands in
                   the directory's GOOD/ -- any subject: 'test--choice.
                   txt', 'test--choice.stderr', ...; and, for any
                   choice, the choice-less form 'test.txt', which is the
                   nominal every choice shares under 'same'. Something
                   was accepted for this case.
            False, nothing does: never accepted, or the nominals were
                   removed.

    THE GATE 'hwut.run' ADMITS BY (E-41): a case with no nominal is not
    run, since a verdict needs something to compare against; a test
    with one accepted choice and one new one runs the first and refuses
    the second, by name. The look is by NAME ONLY and never by the
    book: the book records runs, GOOD/ records acceptance, and only
    the latter is the evidence asked for here.
    """
    return bool(nominal_path_list(directory, test, choice))


def nominal_path_list(directory, test, choice=None):
    """
    RETURN: list[str], every nominal file standing for that (test,
            choice) in the directory's GOOD/, by the same naming
            'nominal_stands_f' asks by. Empty where nothing stands.

    The same look, answering WHICH files rather than WHETHER any:
    'test_run_info' must open them to see whether one carries an
    unaccepted region (B-15).
    """
    good = Path(directory) / "GOOD"
    if not good.is_dir(): return []
    prefix_tuple = (test + ".",) if choice is None \
                   else (test + ".", "%s--%s." % (test, choice))
    return [str(good / name) for name in sorted(os.listdir(str(good)))
            if name not in GOOD_OWNED_FILE_TUPLE
            and name.startswith(prefix_tuple)]



#  THE BOOK ROW OF AN EXTRA FILE (run O-64): '<choice>//<file>', a
#  choice-less test's '//<file>'.
FILE_ROW_MARK = "//"


def file_row_key(choice_name, file):
    """RETURN: str, the book's choice key of the extra file 'file' of the
    choice 'choice_name' (None: the choice-less test) -- 'a//r.json'."""
    return "%s%s%s" % (choice_name or "", FILE_ROW_MARK, file)


def file_row_split(choice_key):
    """
    RETURN: (str, str), a file row's choice (None for a choice-less test)
            and its file -- 'a//r.json' -> ('a', 'r.json');
            None, where 'choice_key' is no file row.
    """
    if FILE_ROW_MARK not in choice_key: return None
    choice, _, file = choice_key.partition(FILE_ROW_MARK)
    return (choice or None), file


def _base_choice_key(choice_key):
    """RETURN: str, the book's choice key that 'choice_key' belongs to --
    a file row's choice ('<none>' for a choice-less test's), else
    'choice_key' itself."""
    split = file_row_split(choice_key)
    if split is None: return choice_key
    return NO_CHOICE_KEY if split[0] is None else split[0]


def _file_rows_booked(choice_db, choice_name, result):
    """
    RETURN: None. One row per extra file the run compared, its verdict
            and its report ('ok', 'not-equivalent-with-nominal'); a file
            row of this choice the run no longer compared is dropped --
            the case's 'output' no longer names it (run O-64).
    """
    comparison = getattr(result, "comparison", None)
    verdict_db = dict(getattr(comparison, "subject_verdict_db", None) or {})
    file_db    = {name: good_f for name, good_f in verdict_db.items()
                  if name not in ("stdout", "stderr")}
    prefix = file_row_key(choice_name, "")
    for key in [k for k in choice_db if k.startswith(prefix)
                and file_row_split(k) is not None
                and file_row_split(k)[0] == choice_name
                and file_row_split(k)[1] not in file_db]:
        del choice_db[key]
    for file, good_f in file_db.items():
        choice_db[file_row_key(choice_name, file)] = {
            "verdict": E_TestVerdict.of_bool(good_f),
            "report":  "ok" if good_f else "not-equivalent-with-nominal"}



class _CBookKnown:
    """What 'Bookkeeper.book()' read last: 'state_tuple', of what; 'content',
    the model, which nobody else holds; 'header_line_list', its '#' block."""
    __slots__ = ("state_tuple", "content", "header_line_list")

    def __init__(self, state_tuple, content, header_line_list):
        self.state_tuple      = state_tuple
        self.content          = content
        self.header_line_list = header_line_list


class _CGathered:
    """The book of a directory while its records are gathered: 'lock', entered;
    'content', the model; 'header_line_list', its '#' block; 'changed_f', True
    once something was recorded."""
    __slots__ = ("lock", "content", "header_line_list", "changed_f")

    def __init__(self, lock, content, header_line_list):
        self.lock             = lock
        self.content          = content
        self.header_line_list = header_line_list
        self.changed_f        = False

    def taken(self, content, header_line_list):
        """RETURN: None. The book is 'content' now, and its '#' block
        'header_line_list'; None: as before."""
        self.content, self.changed_f = content, True
        if header_line_list is not None:
            self.header_line_list = header_line_list


def _model_copied(content):
    """RETURN: dict, the model 'content' once more: a change of one is none of
    the other. What a choice says is a text, a number or a stain."""
    return {test: {**test_book,
                   "choices": {key: {name: dict(value)
                                     if isinstance(value, dict) else value
                                     for name, value in book.items()}
                               for key, book
                               in test_book.get("choices", {}).items()}}
            for test, test_book in content.items()}


def _ran_here_f(env):
    """RETURN: bool, True where a case of 'env', '<toolbox>,<host>', or several
    joined by '+', ran on this machine; where nothing is said, it did."""
    return env is None \
           or any(each.rpartition(",")[2] == "local" for each in env.split("+"))


def revision_record_now():
    """RETURN: str, this instant as a record's 'time' (UTC)."""
    from .revision_record import now_text
    return now_text()


def _measured_now(book):
    """RETURN: None. 'book' -- a choice's model -- marked as measured in
    this process, at this instant (its record row's 'time')."""
    book["time"]   = revision_record_now()
    book["_fresh"] = True


def _run_key_of(choice_db, key):
    """
    RETURN: str, the record's key of the choice 'key' of a test whose
                choices are 'choice_db': its run id ('47', '47.66'), and
                for an extra file of run O-64 ('a//r.json') the run id of
                its choice, '//', the file;
            None, where the register gave no id.
    """
    split = file_row_split(key) if "//" in key else None
    if split is not None:
        owner, file_name = split
        base = _run_key_of(choice_db, NO_CHOICE_KEY if owner is None
                                      else owner)
        return None if base is None else "%s//%s" % (base, file_name)
    book = choice_db.get(key, {})
    test_id = book.get("test_id")
    if not test_id:
        #  a choice-less test's id stands on its one row; a file row's
        #  owner may be the row of another choice of the same test
        test_id = next((b.get("test_id") for b in choice_db.values()
                        if b.get("test_id")), None)
    if not test_id: return None
    if key == NO_CHOICE_KEY: return str(test_id)
    choice_id = book.get("choice_id")
    if not choice_id: return None
    return "%s.%s" % (test_id, choice_id)


def _line_run_of(test, choice_db, key):
    """
    RETURN: tuple, (test, choice): how a line of the verdict file names
                the choice 'key' of 'test' -- by NAME (intend/79), the
                choice empty for a test without choices, an extra file of
                run O-64 as the book's own key ('x//r.json');
            None, where the register does not know the run: no line is
                written for it and none is read.
    """
    if _run_key_of(choice_db, key) is None: return None
    return (test, _choice_cell_of(key))


def _choice_cell_of(key):
    """RETURN: str, the choice cell of a verdict line for the book's
    choice key 'key': empty for a test without choices."""
    return "" if key == NO_CHOICE_KEY else key


def _run_renamed(run, test, fresh_test, choice_pair):
    """
    RETURN: tuple, (test, choice): the run 'run' of a verdict line after
                'test' became 'fresh_test' -- and, where 'choice_pair' (the
                choice cell before, the one after) is given, after that
                choice got its new name; an extra file's row ('x//r.json')
                follows its choice;
            None, where the rename does not concern 'run'.
    """
    if run[0] != test: return None
    if choice_pair is None: return (fresh_test, run[1])
    before, after = choice_pair
    split = file_row_split(run[1])
    if split is None:
        return (fresh_test, after) if run[1] == before else None
    if (split[0] or "") != before: return None
    return (fresh_test, "%s%s%s" % (after, FILE_ROW_MARK, split[1]))


def _aspirant_on_disk_f(directory, test, choice):
    """RETURN: bool, True where no nominal stands for the case, or one
    carries an '##! unaccepted' region (B-14, B-16)."""
    from .test_run_info.of_disk import carries_unaccepted_f, _followed
    path_list = nominal_path_list(directory, test, choice)
    if not path_list: return True
    return any(carries_unaccepted_f(_followed(path)) for path in path_list)


def _root_below_ground(directory):
    """
    RETURN: str, the directory holding the nearest 'HWUT_ROOT/setup.conf'
                 at or above 'directory', the climb ending at a test
                 directory's transient ground 'TMP/' (exploration R-76);
            None, where none stands below it.
    """
    from ...auxiliary.no_entry import ROOT_CONF_NAME as _ROOT_CONF_NAME
    here = os.path.abspath(directory)
    while True:
        if os.path.isfile(os.path.join(here, _ROOT_CONF_NAME)): return here
        parent = os.path.dirname(here)
        if parent == here: return None
        if os.path.basename(here) == TRANSIENT_DIRECTORY_NAME \
           and os.path.isdir(os.path.join(parent, "GOOD")):
            return None
        here = parent


def _record_broken_said(path, broken_n, sound_n, _said=set()):
    """
    RETURN: None. Said once per process and file on stderr: the verdict
            file at 'path' holds 'broken_n' lines that are no verdict --
            cells missing, or a check that does not hold -- beside
            'sound_n' that are.

    WHERE NO LINE SUMS IT IS A NOTE, NOT AN ERROR (the list of errors,
    D-122): the check covers the directory, so a TEST directory moved or
    copied with its verdict file breaks every line at once. ERROR is the
    word for a line somebody changed among lines that hold.
    """
    if path in _said: return
    _said.add(path)
    shown = shown_path(os.path.relpath(path))
    if sound_n == 0:
        sys.stderr.write(
            "NOTE: %s: none of its %i line(s) sums to its check -- the "
            "directory was moved, or the file copied from another one?\n"
            "      => no verdict of theirs is taken: untested until run\n"
            % (shown, broken_n))
        return
    sys.stderr.write(
        "ERROR: %s: %i line(s) do not sum to their check\n"
        "       => no verdict of theirs is taken: untested until run\n"
        % (shown, broken_n))


def doubled_id_list(content):
    """
    RETURN: list of (str, tuple of str), every id of the register in the
            book model 'content' that more than one name bears, each with
            its bearers sorted -- a test id ('7') with the tests, a choice
            id ('7.2') with '<test> <choice>' of each; sorted by the id's
            text. Empty, where every id names one.

    WHERE IT COMES FROM (intend/79): an id is issued by counting, and two
    branches count to the same number; the merge of their registers is
    clean line by line and bears the number twice.
    """
    test_db, choice_db = {}, {}
    for test, test_book in content.items():
        for key, book in test_book.get("choices", {}).items():
            test_id = book.get("test_id")
            if not test_id or "//" in key: continue
            test_db.setdefault(str(test_id), set()).add(test)
            if key == NO_CHOICE_KEY or not book.get("choice_id"): continue
            choice_db.setdefault("%s.%s" % (test_id, book["choice_id"]),
                                 set()).add("%s %s" % (test, key))
    return sorted((id_text, tuple(sorted(name_set)))
                  for db in (test_db, choice_db)
                  for id_text, name_set in db.items() if len(name_set) > 1)


def _variant_text():
    """RETURN: str, the variants '--variant' selected for this process,
    ',' between them; '' for none: the 'variant' of a verdict's line."""
    from ...auxiliary.command import variant_selection_text
    return variant_selection_text()


def _fresh_f(choice_db, key):
    """RETURN: bool, True where the choice 'key' -- or, for an extra file
    row of run O-64, the choice it belongs to -- was measured in this
    process."""
    if choice_db.get(key, {}).get("_fresh"): return True
    split = file_row_split(key) if "//" in key else None
    if split is None: return False
    owner = NO_CHOICE_KEY if split[0] is None else split[0]
    return bool(choice_db.get(owner, {}).get("_fresh"))


def _env_of(choice_db, key):
    """RETURN: str, where the choice 'key' ran ('<toolbox>,<host>'), as
    its run said; None, where it said nothing. An extra file row of run
    O-64 ran where its choice ran."""
    env = choice_db.get(key, {}).get("_env")
    if env is not None: return env
    split = file_row_split(key) if "//" in key else None
    if split is None: return None
    owner = NO_CHOICE_KEY if split[0] is None else split[0]
    return choice_db.get(owner, {}).get("_env")


#  A FLIP SEEN BY TWO RUNS (intend/76 FS-3, confirmed 2026-12-25): the
#  stain says '2 repeat', and two steady repeats clear it.
FLIP_REPEAT_N = 2


def _flip_f(line, book, env):
    """
    RETURN: bool, True where the verdict 'book' carries now is the other
            one than that of 'line', the verdict standing for the same
            run, given by this hwut at the same place of running ('env');
            False where they agree, where either is no verdict of a run,
            or where another hwut or another place gave the line.
    """
    from . import revision_record
    verdict = book.get("verdict")
    if verdict not in (E_TestVerdict.PASS, E_TestVerdict.FAIL): return False
    text_pair = (_verdict_text(E_TestVerdict.PASS),
                 _verdict_text(E_TestVerdict.FAIL))
    return line.verdict in text_pair \
           and line.verdict != _verdict_text(verdict) \
           and line.hwut == revision_record.hwut_text() \
           and line.env == (env or revision_record.ENV_DEFAULT)


class Bookkeeper:
    """ONE test directory's book: the naming, the entries, the
    reproducible configurations, and the divergence verdicts.

    THE NAMING LAW lives in 'configuration.py' (NamingConfig): for a
    test in 'same_nominal_set' the choice part is dropped from a
    NOMINAL's key, so
    every choice is held against one blessed file; candidates keep
    their own names, so a diff still names which choice diverged.

    Made ABOVE -- the orchestrator makes one from the test's directory
    and hands it down; a service that needs one makes it inside the
    service. Nothing below makes its own.
    """

    def __init__(self, directory, naming=None):
        """
        RETURN: Bookkeeper over 'directory'.

        'naming' is the NamingConfig in force -- which tests of the
        directory share one nominal across their choices (B-30); None
        takes the default (a nominal per choice, for every test). It
        reaches the NOMINAL's name only -- candidates are always named
        per choice. WHOEVER NAMES A NOMINAL TELLS IT: a bookkeeper made
        without the application set's word answers per choice for a
        test that states 'same'.
        """
        self.directory = Path(directory)
        self.naming    = naming if naming is not None else NamingConfig()
        self._book_known   = None      # a _CBookKnown: what was read last
        self._record_known = None      # (where and which, CRecord), as well
        self._gathered     = None      # a _CGathered, between 'gather' and
                                       # 'written'

    # -- THE LOCK: the bookkeeper is the locking proxy (B-9) -----------
    @contextmanager
    def held(self):
        """
        RETURN: context manager yielding the DirectoryLock, HELD for the
                whole 'with' -- the way a run holds its directory for a
                session. Inside it every write of this bookkeeper runs
                without taking the lock again (the mutex is
                non-recursive: a second take by the holder raises
                'DirectoryDeadlock').

        Raises DirectoryBusy where ANOTHER LIVE PROCESS holds the
        directory. Where THIS process already holds it, the block runs
        inside that holding and 'None' is yielded: the mutex is the one
        authority on who holds what.
        """
        from .stream_store    import DirectoryLock
        from ...auxiliary.directory_mutex import DirectoryDeadlock
        try:
            lock = DirectoryLock(self.directory)
            lock.__enter__()
        except DirectoryDeadlock:
            #  A HOLDER ABOVE ALREADY HAS IT: this 'held()' is inside
            #  another, and the inner one holds nothing of its own.
            yield None
            return
        try:
            yield lock
        finally:
            lock.__exit__(None, None, None)

    @contextmanager
    def _act(self):
        """
        RETURN: context manager, the critical section of ONE act on the
                directory's records: the lock is taken for its
                duration, unless THIS PROCESS ALREADY HOLDS IT -- a
                holder above ('held()'), a run holding its directory
                for a session, any of them.

        THE MUTEX IS ASKED, NOT A TABLE. 'DirectoryDeadlock' means
        exactly 'you already hold this', which is the holder-above
        case; catching it is how the act learns, and no register of
        holders can drift out of step with the truth. A lock held by
        ANOTHER live process is 'DirectoryBusy' and still raises.
        """
        from .stream_store    import DirectoryLock
        from ...auxiliary.directory_mutex import DirectoryDeadlock
        try:
            lock = DirectoryLock(self.directory)
            lock.__enter__()
        except DirectoryDeadlock:
            yield                      # held above: the act runs inside it
            return
        try:
            yield
        finally:
            lock.__exit__(None, None, None)

    # -- MANY RECORDS AT ONCE (spec/88 3.15) -----------------------------
    def gather(self):
        """
        RETURN: None. From now on what is recorded here stands in memory
                alone, and every question is answered from there, until
                'written()'. The directory is locked for so long.

        FOR WHO HAS THE RECORDS ON THE DISK ALREADY, in the reports of
        other hosts: what is lost with this process is read again. A run
        that runs its cases writes each as it ends.

        Raises DirectoryBusy where another live process holds the
        directory, RegisterFault where its register is none: then nothing
        is gathered.
        """
        lock = self.held()
        lock.__enter__()
        try:
            self._gathered = _CGathered(lock, self.book(),
                                        self._standing_header_line_list())
        except BaseException:
            lock.__exit__(None, None, None)
            raise

    def gathering_f(self):
        """RETURN: bool, True between 'gather()' and 'written()'."""
        return self._gathered is not None

    def written(self):
        """RETURN: None. What was gathered stands in the files, each written
        once; nothing is gathered any more, and the directory is free."""
        gathered, self._gathered = self._gathered, None
        try:
            if gathered.changed_f:
                self._write_book(gathered.content, gathered.header_line_list)
        finally:
            gathered.lock.__exit__(None, None, None)

    # -- THE REGISTER, read and written through this door only (B-9) --
    def _register(self):
        """
        RETURN: TestIdDb, the register read FRESH -- from the BOOK where
                the book carries the '# vut-register' block, and from
                'GOOD/test_ids.dat' where it does not.

        B-10's MIGRATION, exactly: the old file is read where the
        current place carries nothing, and it goes at the first write. A
        tree from before B-13 needs no migration step; the first write
        makes it.
        """
        content = self.book()
        header  = getattr(self, "_book_header_line_list", [])
        register = TestIdDb.register_of_book(header,
                                             _register_row_iterable(content),
                                             str(self.directory))
        #  THE HEADER DECIDES, NOT THE COUNT. A book that carries the
        #  '#' block IS the register, however many rows bear an id --
        #  none, after the last test was removed, is a legitimate
        #  state (B-14). Falling back on the count resurrected the
        #  removed test from the stale sidecar as an aspirant.
        if header or len(register): return register
        return TestIdDb(str(self.directory))

    def _standing_header_line_list(self):
        """
        RETURN: list[str], the '#' block the book on disk carries.

                An empty list, where it carries none -- a book from
                before B-13, which grows one at its first register write.
        """
        if self._gathered is not None:
            return list(self._gathered.header_line_list)
        path = self._readable_book_path()
        if path is None or path.suffix != ".csv": return []
        known = self._book_known
        if known is not None and known.state_tuple[:2] == (str(path),
                                                           file_state(path)):
            return list(known.header_line_list)
        try:
            with open(path, "r", encoding="utf-8") as fh:
                return [each.rstrip("\n") for each in fh
                        if each.startswith("#")]
        except Exception:                                      # noqa: BLE001
            return []

    def _with_register_columns(self, content):
        """
        RETURN: dict, 'content' with every row's 'test_id' and
                'choice_id' restored from what stands on disk, where the
                row carries none of its own.

                'content' unchanged, where the book on disk carries no
                register at all.
        """
        try:
            standing = self.book()
        except Exception:                                      # noqa: BLE001
            return content
        for test, test_book in content.items():
            was = standing.get(test, {}).get("choices", {})
            for key, book in test_book.get("choices", {}).items():
                for column in ("test_id", "choice_id"):
                    if book.get(column): continue
                    if was.get(key, {}).get(column):
                        book[column] = was[key][column]
        return content

    def _register_bump(self):
        """
        RETURN: None. The register's generation raised by one, and the
                '#' block written.

        A RENAME OR A REMOVAL IS NOW THE ROW'S OWN. The id rides on the
        row, so renaming the book's row renames the register entry and
        removing it retires the id -- there is nothing left for the
        register to do but SAY that it moved. Coverage reads that
        generation to know whether a snapshot still stands (D-25), and
        no mutation may pass without it.
        """
        register = self._register()
        register.generation += 1
        self._register_write(register)

    def _register_write(self, register):
        """
        RETURN: None. The register laid into the book -- the '#' block
                and the two id columns -- and the book written.

        ONE FILE, ONE WRITE (B-9). What was two writes inside one act is
        now one, and the 'two lifetimes' question B-9 left open is
        answered by there being one file.
        """
        content = self.book()
        row_db  = register.book_row_db()
        #  CLEARED FIRST, THEN LAID IN. An id given back (B-4) or a
        #  choice removed is no longer the register's, and its columns
        #  must go with it -- otherwise the book would name an id the
        #  register does not hold, which is a book that cannot be
        #  trusted to bound the next one (B-2).
        for test_book in content.values():
            for book in test_book.get("choices", {}).values():
                for column in ("test_id", "choice_id"):
                    book.pop(column, None)
        for (test, choice), (app_id, choice_id) in row_db.items():
            #  CREATED AS AN ASPIRANT WHERE NO ROW STANDS (B-14). A
            #  row says the choice is KNOWN -- registered, an id
            #  issued -- and no more; whether a nominal stands is asked
            #  of GOOD/ by 'nominal_stands_f', per case. So an id with
            #  no row to sit on makes one, and the row's verdict says
            #  what is true of it: ASPIRANT, never accepted. B-13's
            #  "annotated, never created" is overturned by B-14; it
            #  rested on a row meaning a nominal stands, which it no
            #  longer does.
            choice_db = content.setdefault(test, {}).setdefault("choices", {})
            book = choice_db.get(choice or NO_CHOICE_KEY)
            if book is None:
                book = choice_db[choice or NO_CHOICE_KEY] = \
                       {"verdict": E_TestVerdict.ASPIRANT}
            book["test_id"] = str(app_id)
            book["choice_id"] = "" if choice_id is None else str(choice_id)
        self._write_book(content, register.book_header_line_list())

    def run_id_of(self, test, choice=None, allocate_f=False):
        """
        RETURN: TestRunId, the id of '(test, choice)' -- issued now
                where 'allocate_f' and none stands.
                None, where none stands and none is to be issued.

        The register's 'run_id_of', under the directory's lock where
        it may write.
        """
        if not allocate_f:
            return self._register().run_id_of(test, choice)
        with self._act():
            register = self._register()
            run_id   = register.run_id_of(test, choice, allocate_f=True)
            self._register_write(register)
            return run_id

    def name_of(self, run_id):
        """RETURN: (test, choice), what the id names; None where it
        names nothing (no longer registered, or never)."""
        return self._register().name_of(run_id)

    def roster(self):
        """RETURN: list[str], every registered application name."""
        return self._register().roster()

    def app_iterable(self):
        """RETURN: iterable of (app_id, name, choice tuple), the
        register's applications."""
        return self._register().app_iterable()

    def vanished(self):
        """RETURN: the register's 'vanished': applications registered
        whose source no longer stands."""
        return self._register().vanished()

    def register_generation(self):
        """RETURN: int, the register's generation, bumped per mutation
        (coverage D-25)."""
        return self._register().generation

    def register_text(self):
        """RETURN: str, the register in its own text format -- a
        snapshot for a gather to carry."""
        return self._register().format()

    def give_back(self, run_id):
        """RETURN: None. An id issued for an accept that aborted is handed
        back (B-4) -- the register's 'give_back', under the lock."""
        with self._act():
            register = self._register()
            register.give_back(run_id)
            self._register_write(register)

    # -- the naming ---------------------------------------------------
    def key(self, test, choice, subject):
        """
        RETURN: str, the file name of one record: 'test--choice.subject'
                for a test with choices, 'test.subject' without.
        """
        stem = test if choice is None else "%s--%s" % (test, choice)
        return "%s.%s" % (stem, subject)

    def nominal_path(self, test, choice, subject):
        """
        RETURN: Path, where the ACCEPTED record of that key lives.

        For a test the naming holds as SHARED ('same', B-30) the CHOICE
        PART IS DROPPED: every choice of it is held against one blessed
        file. Candidates keep
        their own names regardless, or the choices would overwrite one
        another (configuration.py, NamingConfig).

        THE STDOUT NOMINAL IS SPELT '.txt' -- hwut 1.0's name, and the
        name every accepted file of an existing tree already carries.
        A NOMINAL IS THE SHARED GROUND between the two frameworks: 1.0
        reads these files today and must keep reading them, so 2.0
        asks for them under the name they have.

        EVERY OTHER SUBJECT KEEPS ITS OWN ('.stderr', a declared
        output file's): 1.0 named ONE file per choice and has no word
        for the rest, so there is nothing to be compatible with, and
        two subjects under one name would collide.

        CANDIDATES ARE UNAFFECTED. The store is 2.0's own ground, no
        other framework reads it, and there the subject names itself.
        """
        nominal_choice = None if self.naming.shared_f(test) else choice
        return self.directory / "GOOD" \
               / self.key(test, nominal_choice, NOMINAL_SUFFIX_DB
                                                .get(subject, subject))

    def candidate_path(self, test, choice, subject):
        """RETURN: Path, where the CANDIDATE record of that key lives:
                   'OUT/<key>.txt' for stdout, 'OUT/<key>.<subject>'
                   for every other.

        'OUT/' WITNESSES THE LAST RUN. The candidate IS the run's
        product and belongs beside the rest of it, under the name the
        nominal carries -- 'OUT/x--c.txt' against 'GOOD/x--c.txt', one
        spelling, and a reader compares two files whose names agree.

        THE SIDECARS DO NOT FOLLOW IT. '.raw', '.times', '.when' and
        '.cover' stay on the store's ground: they were the CHANNEL,
        mattering while the stream was being taken, and they are not
        the product. They are machine-local observations (E-36) and
        nothing off this host reads them.

        SUPERSEDES O-8 IN PART. O-8 moved candidates off 'OUT/'
        because execution DISCOVERED every file there as a subject, so
        a run ingested the previous run's candidates. R-71 retired
        discovery -- subjects are DECLARED -- and the reason went with
        it. What O-8 keeps: the sidecars, and 'OUT/' being the test's
        space rather than the framework's scratch."""
        return self.directory / OUT_DIRECTORY_NAME \
                              / self.key(test, choice, NOMINAL_SUFFIX_DB
                                                       .get(subject, subject))

    def error_witness_path(self, test, choice):
        """RETURN: Path, 'OUT/<key>.err' -- where the LAST RUN's stderr
                   stands, if it stood at all.

        NOT A SUBJECT (E-5): never a nominal, never compared, never
        pype-d, never recorded through the store. The run clears it
        before it launches and writes it only where stderr spoke, so
        its PRESENCE is the statement. This is the ONE place its name
        is spelt; 'error_witness_name' is the same spelling for a
        caller that has no Bookkeeper in hand."""
        return self.directory / OUT_DIRECTORY_NAME / error_witness_name(test, choice)

    def _store_path(self, test, choice, subject):
        """RETURN: Path, the STORE'S ground for the sidecars of that
                   key -- 'TMP/store/<key>.<subject>', the stem the
                   '.raw', '.times' and '.when' suffixes hang from.

        Not a record and never read as one: it names no file of its
        own, only the stem its sidecars extend."""
        return self.directory / STORE_DIRECTORY_NAME \
                              / self.key(test, choice, subject)

    def coverage_path(self, test, choice):
        """RETURN: Path, where the COVERAGE RECORD of that run lives --
        'TMP/store/<key>.cover', the store's own ground: a measurement
        of the last run of that choice, never a nominal, never a
        subject. The suffix is coverage's own ('affected.py')."""
        return self.directory / STORE_DIRECTORY_NAME \
                              / self.key(test, choice, "cover")

    def raw_path(self, test, choice, subject):
        """RETURN: Path, where the PRE-canonicalisation stream lives --
                   on the STORE'S ground, not beside the candidate."""
        path = self._store_path(test, choice, subject)
        return path.with_suffix(path.suffix + ".raw")

    def timing_path(self, test, choice, subject):
        """RETURN: Path, where the cadence sidecar of that key lives --
                   on the STORE'S ground, not beside the candidate."""
        path = self._store_path(test, choice, subject)
        return path.with_suffix(path.suffix + ".times")

    def freshness_path(self, test, choice, subject):
        """RETURN: Path, where the freshness sidecar of that key lives
                   -- the instant and the source digest, on the
                   STORE'S ground."""
        path = self._store_path(test, choice, subject)
        return path.with_suffix(path.suffix + ".when")

    def outdated_f(self, test, choice, subject, source_path):
        """
        RETURN: True, where the recorded candidate is OLDER than the
                      test file that produced it -- the application
                      has been edited since the run that recorded it,
                      so what stands in the store describes a test
                      that no longer exists
                False, where the candidate is at least as new as its
                      source, and where EITHER file cannot be stat'ed
                      (an unreadable clock accuses nobody, and a
                      missing candidate is a different complaint with
                      its own words).

        MTIME, NOT CONTENT. A test whose text changed and whose output
        did not is still a test that must be RE-RUN before anything is
        blessed: the store's business is what THIS text produced, and
        only running it can say. Comparing content would answer a
        different question, and answer it too late.

        THE SOURCE IS ONE FILE, not a closure. What a test reads --
        its configuration, its pype script, the library under test --
        is not walked here: an mtime check that tried to be complete
        would be a build system, and being nearly complete is worse
        than being plainly one file, because a reader would trust it.
        """
        try:
            candidate = self.candidate_path(test, choice, subject)
            return os.stat(str(source_path)).st_mtime \
                   > os.stat(str(candidate)).st_mtime
        except OSError:
            return False

    def shape_of(self, test, choice, subject="stdout"):
        """
        RETURN: str, WHERE TO LOOK in a difference the RUN already
                found, read afterwards from the candidate and nominal
                WHOLE (B-5):
                'not-equivalent-grew'      every recorded line still
                                           stands, in order, and lines
                                           stand between or around them
                'not-equivalent-shrank'    every line that stands was
                                           recorded, in order, and lines
                                           the GOOD holds are gone
                'not-equivalent-diverged'  neither: a recorded line
                                           changed or moved
                'not-equivalent-with-nominal'
                                           the shape IS NOT CLAIMED: a
                                           file is missing or cannot be
                                           read, so the run's own word
                                           stands

        THIS IS THE REPORT'S TO SAY, NOT THE RUN'S (E-31). Comparison
        aborts at the first difference it can state and consumes no
        further input, so at verdict time neither text has been read
        whole. GREW and SHRANK are claims ABOUT THE WHOLE TEXT; only a
        reader that has both files entire may make them, and only
        where the stored candidate IS the whole output.

        ALL FOUR ARE FAIL. The shape says nothing about WHICH SIDE is
        wrong: a GOOD blessed under a framework that swallowed output
        grows, and so does a filter that stopped filtering. One is
        stale ground, the other is the defect a golden master exists
        to catch, and they wear the same shape. Only the reader
        decides.

        THIS METHOD, NOT A STANDALONE FUNCTION (B-5): its only two
        inputs, the candidate and the nominal, are paths this
        Bookkeeper already names; a caller elsewhere kept its own copy
        of the same two-file read, which is the one law this method
        removes a second place from.
        """
        candidate_path = self.candidate_path(test, choice, subject)
        nominal_path   = self.nominal_path(test, choice, subject)
        try:
            with open(candidate_path, encoding="utf-8",
                     errors="replace") as fh:
                new = fh.read().splitlines()
            with open(nominal_path, encoding="utf-8",
                     errors="replace") as fh:
                old = fh.read().splitlines()
        except OSError:
            return "not-equivalent-with-nominal"
        if len(new) > len(old) and _subsequence_f(old, new):
            return "not-equivalent-grew"
        if len(old) > len(new) and _subsequence_f(new, old):
            return "not-equivalent-shrank"
        return "not-equivalent-diverged"

    # -- the base -----------------------------------------------------
    @property
    def book_path(self):
        """RETURN: Path, the ONE book of this directory: 'BOOK/book.csv'
        (intend/53 V-15)."""
        return book_path_of(self.directory)

    def legacy_book_path(self):
        """RETURN: Path, a book under a place or name the tree has
                retired -- 'GOOD/book.csv' (before V-15) first, then the
                names before B-6; None where none stands.

        The book is read from it once and written to 'BOOK/book.csv';
        the old file is removed on that write (B-10)."""
        for name in (LEGACY_GOOD_BOOK_NAME,) + LEGACY_BOOK_FILE_TUPLE:
            path = self.directory / "GOOD" / name
            if path.exists(): return path
        return None

    def _readable_book_path(self):
        """RETURN: Path, the book to read: 'BOOK/book.csv' where it stands,
                else the newest retired one; None where none stands."""
        path = self.book_path
        return path if path.exists() else self.legacy_book_path()

    def book(self):
        """
        RETURN: dict, the whole base as the MODEL every accessor answers
                from: test -> {'choices': {key -> {'operations': {op ->
                {'verdict', 'report', ...}}, 'stain'?}}}.
                Empty when nothing was recorded.

        THE MODEL IS PRIVATE (B-6, E-37): its shape is answered
        through 'tests()', 'choices()', 'result()', 'stain()'; a reader
        that indexes it directly is reading past the door. There is
        no 'stderr' cell (B-29): tolerance stands in the test's block
        alone, and what an untolerated word leaves here is a stain.

        A missing base, or one that cannot be opened, reads as empty: the
        base is a record, and its loss must never fail a run. A base that
        IS there and holds what is no line of a register is another
        matter: 'RegisterFault' (B-44). A book written
        before B-6 ('result_db.json') is read where no '.csv' stands,
        its configuration dropped on the way in.

        READ ONCE, WHILE THE FILES ARE THE SAME (spec/88 3.15): what they
        said is remembered, and given out again as a copy, for whoever asks
        changes it. Another hwut that has written them makes them others.
        """
        if self._gathered is not None:
            self._book_header_line_list = \
                list(self._gathered.header_line_list)
            return _model_copied(self._gathered.content)
        path = self._readable_book_path()
        if path is None: return {}
        state_tuple = self._state_tuple(path)
        known       = self._book_known
        if known is not None and known.state_tuple == state_tuple:
            self._book_header_line_list = list(known.header_line_list)
            return _model_copied(known.content)
        if path.suffix == ".json":
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    content = json.load(fh)
            except Exception:
                return {}
            return _model_of_legacy(content) if isinstance(content, dict) \
                   else {}
        try:
            with open(path, "r", encoding="utf-8", newline="") as fh:
                line_list = fh.read().splitlines()
        except Exception:
            return {}
        #  A REGISTER THAT IS NONE IS REFUSED (B-44): it is tracked, so what
        #  stands in it and is no line of one is a fault of the tree, not a
        #  lost record. Nothing is read of it and nothing written over it.
        fault = register_fault_of(shown_path(os.path.relpath(str(path))),
                                  line_list)
        if fault is not None: raise fault
        try:
            #  THE '#' BLOCK IS NOT A COMMENT. A gnuplot '#' line may be
            #  skipped; this one carries the register's scope-wide facts
            #  and is held aside for 'register_of_book' to read. It is
            #  kept OUT of the csv reader, which would otherwise take it
            #  for a row.
            self._book_header_line_list = [each for each in line_list
                                           if each.startswith("#")]
            body = [each for each in line_list if not each.startswith("#")]
            if not body: return {}
            #  B-6's one-day table was ','-separated with an
            #  'operation' column; told apart by its header,
            #  read once, rewritten as B-7 on the next write.
            delimiter = BOOK_SEPARATOR if BOOK_SEPARATOR in body[0] \
                        else ","
            content = _model_of_rows(csv.DictReader(body, delimiter=delimiter))
        except Exception:
            return {}
        #  AN ID THAT STANDS TWICE IS REFUSED AS WELL (D-130).
        fault = doubled_id_fault_of(shown_path(os.path.relpath(str(path))),
                                    content)
        if fault is not None: raise fault
        self._overlay_record(content)
        self._book_known = _CBookKnown(state_tuple, _model_copied(content),
                                       tuple(self._book_header_line_list))
        return content

    def _state_tuple(self, path):
        """RETURN: tuple, all that the answer of 'book()' hangs on: the
        register 'path' and the verdict file, each by its state; the revision
        and the variants asked for."""
        place = self.record_place()
        return (str(path), file_state(path), place, file_state(place.path),
                _variant_text())

    # -- THE VERDICT FILE (intend/75, spec/75 S-1, S-2) ------------------
    def record_place(self):
        """
        RETURN: revision_record.CRecordPlace: the verdict file of this
                directory, and the revision a line must NAME to count --
                the one a face ASKED ('--revision',
                auxiliary/revision.asked_name), else the revision the
                tree is on, '+changes' at its end where files differ
                (auxiliary/revision.obtain), else -- under no root, or a
                root that cannot say one -- 'unrevised'.
        """
        from ...auxiliary import revision as service
        from .               import revision_record
        directory = str(self.directory)
        root      = _root_below_ground(directory)
        path      = revision_record.path_of(directory)
        dir_name  = revision_record.dir_name_of(directory, root)
        asked = service.asked_name()
        if asked is not None:
            return revision_record.CRecordPlace(path, asked, dir_name, True)
        name = revision_record.UNREVISED_NAME
        if root is not None:
            try:
                name = service.obtain(root).name()
            except service.RevisionRefused:
                pass
        return revision_record.CRecordPlace(path, name, dir_name, False)

    def _record_read(self, place):
        """
        RETURN: revision_record.CRecord, the verdict file at 'place'. A
                file that holds lines which are no verdict is named once
                per process on stderr; those lines count for nobody.
        """
        from . import revision_record
        which = (place.path, place.dir_name, file_state(place.path))
        if self._record_known is not None and self._record_known[0] == which:
            return self._record_known[1]
        record = revision_record.read(place.path, place.dir_name)
        self._record_known = (which, record)
        if record.broken_n:
            _record_broken_said(place.path, record.broken_n,
                                len(record.line_list))
        return record

    def _overlay_record(self, content):
        """
        RETURN: None. Every choice of 'content' that a line of the verdict
                file COUNTS for -- it names the revision asked and the
                variants selected, and its check holds -- gains 'verdict',
                'report' and 'time' from it; the extra file rows of run
                O-64 too, by their key '<choice>//<file>'. Every other
                choice stays without a verdict: untested (spec/75 S-2).
        """
        from . import revision_record
        place  = self.record_place()
        line_list = self._record_read(place).line_list
        #  THE ROWS OF EXTRA FILES COME FROM THE LINES (B-43): every line
        #  '<choice>//<file>' of a choice the register knows is a row of
        #  the model, whatever revision it names; only a line that counts
        #  lays a verdict on it, below.
        for line in line_list:
            split = file_row_split(line.choice)
            if split is None or line.test not in content: continue
            choice_db = content[line.test].setdefault("choices", {})
            if (split[0] or NO_CHOICE_KEY) not in choice_db: continue
            choice_db.setdefault(line.choice, {})
        row_db = revision_record.countable_db(line_list, place.name,
                                              _variant_text())
        if not row_db: return
        for test, test_book in content.items():
            choice_db = test_book.get("choices", {})
            for key, book in choice_db.items():
                run_key = _line_run_of(test, choice_db, key)
                if run_key is None or run_key not in row_db: continue
                line = row_db[run_key]
                verdict = E_TestVerdict.of_text(line.verdict)
                if verdict is None: continue
                book["verdict"] = verdict
                book["report"]  = line.report
                book["time"]    = line.time
                book["env"]     = line.env

    def _record_lines(self, content, standing_db, place):
        """
        RETURN: dict, ((test, choice), variant) -> CLine, what the verdict
                file must hold after 'content':
                  - a line of another revision or another variant is
                    carried as it stands, while the register knows its
                    run;
                  - a choice measured in this process gets a line given
                    NOW, for the revision of 'place' and the variants
                    selected;
                  - a line that counts and whose choice carries the same
                    verdict is carried as it stands; where the choice
                    carries none any more, the line goes.
        """
        from . import revision_record
        variant, result, run_key_set = _variant_text(), {}, set()
        for test, test_book in content.items():
            choice_db = test_book.get("choices", {})
            for key, book in choice_db.items():
                run_key = _line_run_of(test, choice_db, key)
                if run_key is None: continue
                run_key_set.add(run_key)
                standing = standing_db.get((run_key, variant))
                counts_f = standing is not None \
                           and standing.revision == place.name
                verdict  = book.get("verdict")
                if verdict not in (E_TestVerdict.PASS, E_TestVerdict.FAIL):
                    if counts_f: standing_db.pop((run_key, variant))
                    continue
                report = book.get("report") or ""
                if counts_f and not _fresh_f(choice_db, key) \
                   and standing.verdict == _verdict_text(verdict) \
                   and standing.report == report:
                    continue
                result[(run_key, variant)] = revision_record.line_made(
                    place.dir_name, run_key, variant, _verdict_text(verdict),
                    place.name, _env_of(choice_db, key), report,
                    book.get("time"))
        for key, line in standing_db.items():
            if key[0] in run_key_set: result.setdefault(key, line)
        return result

    def _record_renamed(self, test, fresh_test, choice_pair=None):
        """
        RETURN: None. Every line of the verdict file that speaks of 'test'
                speaks of 'fresh_test' -- where 'choice_pair' (the choice
                cell before, the one after) is given, only the lines of
                that choice and of its extra files, under the choice's new
                name. Each line stays what it is -- its verdict, its
                revision, the hwut that gave it, its time --; its names
                and its check alone are written anew. The lines of every
                revision and variant follow, as they followed the run's id
                before (intend/79): a rename is not a fresh start.
                Nothing where a face asked for a revision.
        """
        from . import revision_record
        place = self.record_place()
        if place.asked_f: return
        record   = self._record_read(place)
        standing = revision_record.line_db_of(record.line_list)
        wanted   = {}
        for (run, variant), line in standing.items():
            fresh = _run_renamed(run, test, fresh_test, choice_pair)
            if fresh is None:
                wanted.setdefault((run, variant), line)
            else:
                wanted[(fresh, variant)] = revision_record.line_renamed(
                                               line, place.dir_name, fresh)
        if wanted != standing: revision_record.write(place.path, wanted)

    def _write_record(self, content):
        """
        RETURN: None. The verdict file rewritten from 'content' where it
                would hold anything other than what stands. Nothing is
                written where a face ASKED for a revision: a verdict is
                given on the revision the tree is on, never on a named
                one.
        """
        from . import revision_record
        place = self.record_place()
        if place.asked_f: return
        record   = self._record_read(place)
        standing = revision_record.line_db_of(record.line_list)
        wanted   = self._record_lines(content, dict(standing), place)
        if wanted == standing and not record.broken_n \
           and len(standing) == len(record.line_list) \
           and (record.head_f or not wanted):
            return
        revision_record.write(place.path, wanted)

    def _flips_stained(self, content):
        """
        RETURN: None. Every choice of 'content' that was measured in this
                process and came out with the OTHER verdict than the line
                standing for it carries the stain '2 repeat' (or the higher
                count it had): red and green on the same clean revision is
                an influence nobody explained (intend/76 FS-3, ruled
                2026-12-25; the list of errors, D-124).

        ONLY LIKE IS COMPARED WITH LIKE: the same revision, variant, place
        of running and hwut. NO STAIN where the files differ from the
        revision ("ein R+changes ist aber immer != R+changes"), where a
        face asked for a revision, or where the revision is named by hand:
        a name is no state.
        """
        from ...auxiliary import revision as service
        from .               import revision_record
        place = self.record_place()
        root  = _root_below_ground(str(self.directory))
        if place.asked_f or root is None \
           or place.name == revision_record.UNREVISED_NAME \
           or place.name.endswith(service.CHANGES_SUFFIX) \
           or service.hand_named_f(root):
            return
        standing = revision_record.line_db_of(
                       self._record_read(place).line_list)
        variant  = _variant_text()
        for test, test_book in content.items():
            choice_db = test_book.get("choices", {})
            for key, book in choice_db.items():
                if "//" in key or not book.get("_fresh"): continue
                run_key = _line_run_of(test, choice_db, key)
                if run_key is None: continue
                line = standing.get((run_key, variant))
                if line is None or line.revision != place.name: continue
                if not _flip_f(line, book, _env_of(choice_db, key)): continue
                stain = dict(book.get("stain") or {"keyword_list": []})
                stain["repeat_n"] = max(stain.get("repeat_n") or 0,
                                        FLIP_REPEAT_N)
                book["stain"] = stain_of_text(stain_text(stain))

    def _write_book(self, content, header_line_list=None):
        """
        RETURN: None. The whole base, replaced atomically and left
                write-protected.

        Unprotect, write beside, replace, re-protect: a reader never
        meets a half-written base, and a careless hand never meets a
        writable one.
        """
        #  THE REGISTER'S COLUMNS ARE CARRIED OVER (B-13). One file
        #  means a caller may have read the book, caused an id to be
        #  issued, and then written back the copy it read -- which knows
        #  nothing of that id. A row that carries no id here, and did on
        #  disk, KEEPS the one on disk: this write is about the caller's
        #  facts, never about forgetting the register's.
        content = self._with_register_columns(content)
        if self._gathered is not None:
            self._gathered.taken(content, header_line_list)
            return
        #  RED AND GREEN ON ONE CLEAN REVISION IS A STAIN (intend/76 FS-3).
        self._flips_stained(content)
        #  THE '#' BLOCK IS CARRIED OVER TOO, for the same reason: a
        #  caller writing its own facts must not drop the register's.
        #  Only a register write states one of its own.
        if header_line_list is None:
            header_line_list = self._standing_header_line_list()
        path = self.book_path
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            os.chmod(path, stat.S_IRUSR | stat.S_IWUSR
                           | stat.S_IRGRP | stat.S_IROTH)
        temporary = path.with_suffix(".csv.tmp")
        with open(temporary, "w", encoding="utf-8", newline="") as fh:
            for line in header_line_list:
                fh.write(line + "\n")
            fh.write(BOOK_SEPARATOR.join(_COLUMN_TUPLE) + "\n")
            for row in _rows_of_model(content):
                #  A ROW ENDS WITH ITS LAST FACT (B-9): trailing empty
                #  cells are not written; a middle one keeps its place.
                cells = [str(row.get(name, "")) for name in _COLUMN_TUPLE]
                while cells and cells[-1] == "": cells.pop()
                fh.write(BOOK_SEPARATOR.join(cells) + "\n")
        os.replace(temporary, path)
        os.chmod(path, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
        #  THE VERDICTS GO TO THE REVISION'S RECORD (intend/53 V-12).
        self._write_record(content)
        #  THE ROSTER FOLLOWS THE BOOK (CR-2): the tree's one record above
        #  the directories learns of a directory's first record and of its
        #  last one gone -- and only then is it written.
        from .roster import registered
        registered(str(self.directory),
                   any(test_book.get("choices") for test_book in content.values()))
        #  ONE BOOK, NEVER TWO (B-6, B-10): a book under a retired place
        #  or name ('GOOD/book.csv', 'result_db.csv', 'result_db.json'),
        #  once read and written here, is removed.
        while True:
            legacy = self.legacy_book_path()
            if legacy is None: break
            try:
                os.chmod(legacy, stat.S_IRUSR | stat.S_IWUSR)
                legacy.unlink()
            except OSError:
                break
        #  ONE REGISTER, NEVER TWO (B-13, B-14): once the book carries
        #  the '#' block, the legacy sidecar has been read for the last
        #  time, and goes -- B-10's rule, applied to the register.
        if header_line_list:
            sidecar = self.directory / "GOOD" / _REGISTER_FILE_NAME
            if sidecar.exists():
                try:
                    os.chmod(sidecar, stat.S_IRUSR | stat.S_IWUSR)
                    sidecar.unlink()
                except OSError:
                    pass

    # -- recording ----------------------------------------------------
    def record(self, result, configuration, goal, choice_name=None,
               env=None):
        """RETURN: what '_record_unlocked' returns -- the same act, under
        the directory's lock (B-9). 'env' says where the case ran
        ('<toolbox>,<host>'): the verdict's line names it.
        """
        with self._act():
            return self._record_unlocked(
                       result=result, configuration=configuration,
                       goal=goal, choice_name=choice_name, env=env)

    def _record_unlocked(self, result, configuration, goal,
                         choice_name=None, env=None):
        """
        RETURN: dict, the entry as written -- DECISIONS ONLY (E-20).
                What the run merely observed -- its duration, its
                telemetry, the host and the instant -- is written to
                the LOCAL observation database instead (E-22), which
                this method also does, so no caller has to remember
                either.

        DERIVED, not handed in: the verdict and the report token from
        the result; both halves of freeing from the choice's
        configuration (the canonicaliser changed the RECORD, the
        compare setup changed the VERDICT -- without them a later
        reader cannot tell what this entry meant).

        THE ATTRIBUTION IS AN OBSERVATION and goes to the local
        database: the record of the process that produced a result is
        part of that result, and a run makes it again, identically.

        OVERWRITES exactly one (test, choice, operation) entry and
        leaves every other untouched. No configuration rides with it
        (B-6).

        AN ACCEPT WRITES NO INSTANT (B-25): when a nominal was blessed
        is history, and history is the configuration management
        system's -- git holds each acceptance, dated and attributed,
        with the book that is versioned beside it (B-24).
        """
        operation = _OPERATION_BY_GOAL[goal.name]
        #  THE BASE HOLDS DECISIONS (E-20). 'when', 'host' and the
        #  attribution 'records' were all things a run can MAKE AGAIN
        #  identically, and went to the local observation database
        #  (E-22); what stays is what a later reader cannot reproduce:
        #  the verdict and the report. The acceptance's instant left
        #  with B-25, the configuration with B-6.
        entry     = {"verdict": E_TestVerdict.of_bool(result.verdict),
                     "report":  str(result.report)}
        #  NO CONFIGURATION IN THE BOOK (B-6): what held is the same
        #  commit's header and 'hwut.conf', which git versions with
        #  this file. A copy here was read by nobody and churned with
        #  every moved default.
        records = tuple(getattr(result.provision, "records", ()) or ())
        #  WHAT THIS MACHINE MERELY OBSERVED goes to the local database
        #  (E-22), not here: a run can make it again. The book keeps the
        #  decisions.
        self._note_observation(result, operation, choice_name, records,
                               _ran_here_f(env))

        content    = self.book()
        test_book  = content.setdefault(result.name, {})
        choice_key = NO_CHOICE_KEY if choice_name is None else choice_name
        choice_db  = test_book.setdefault("choices", {})
        choice_book = choice_db.setdefault(choice_key, {})
        #  ONE ROW PER CHOICE (B-7): the verdict and report are THE
        #  choice's, of its last run; an operation is not a dimension
        #  of a decision.
        choice_book["verdict"] = entry["verdict"]
        choice_book["report"]  = entry["report"]
        _measured_now(choice_book)
        choice_book.pop("env", None)               # where it was made before
        if env is not None: choice_book["_env"] = env
        choice_book.pop("platform", None)          # P-4: never booked
        _file_rows_booked(choice_db, choice_name, result)
        self._write_book(content)
        return entry

    def note_unbuilt(self, test, choice, report):
        """
        RETURN: None. The case 'test'/'choice' booked FAILED with the
                report 'report' ('build-failed', 'deploy-failed'): it
                did not run because its build or deploy broke (ruled
                2026-12-08 (a); plan/50 PF-4d) -- so that '--fail'
                finds it. No observation: nothing ran.
        """
        with self._act():
            content     = self.book()
            choice_db   = content.setdefault(test, {}) \
                                 .setdefault("choices", {})
            choice_book = choice_db.setdefault(
                              NO_CHOICE_KEY if choice is None else choice, {})
            choice_book["verdict"] = E_TestVerdict.of_bool(False)
            choice_book["report"]  = report
            _measured_now(choice_book)
            choice_book.pop("platform", None)      # P-4: never booked
            self._write_book(content)

    def _note_observation(self, result, operation, choice_name, records,
                          here_f):
        """
        RETURN: None. The run's telemetry written to the LOCAL
                observation database, under '(test, choice, operation)'
                -- state now, overwritten (E-22, E-23).

        A fault writing it is SWALLOWED: an observation nobody can
        store costs a re-run and nothing else, and must never make a
        recorded verdict fail.
        """
        from .observation import ObservationDb, observation_of
        from .traces      import TraceDb
        observation = observation_of(records[-1] if records else None,
                                     host=this_host(),
                                     compare_complete_f=getattr(
                                         result, "compare_complete_f",
                                         None))
        try:
            ObservationDb(self.directory).note(
                result.name, choice_name, operation, observation)
        except Exception as fault:                          # noqa: BLE001
            #  Said once on stderr, never raised: the verdict stands.
            print("NOTE: local observation not written -- %s" % fault,
                  file=sys.stderr)
        #  THE TRAVELLING HALF (B-11): what a run COST, per machine
        #  class, beside the tests. Silent on failure by construction.
        #  OF THIS MACHINE'S CLASS ONLY WHAT RAN HERE ('here_f'). MEASURED
        #  2027-01-02: 'hwut.report.timings' gave the times of GitHub's
        #  machines for those of the desk.
        if not here_f: return
        TraceDb(self.directory).note(
            result.name, choice_name, operation,
            duration_ms    = observation.duration_ms,
            cpu_time_ms    = observation.cpu_time_ms,
            peak_memory_mb = observation.peak_memory_mb)



    def tests(self):
        """RETURN: list, every recorded test's name, sorted."""
        return sorted(self.book())

    def choices(self, test):
        """
        RETURN: list, every recorded choice of that test, sorted; None
                stands where the test ran without a choice.
        """
        recorded = self.book().get(test, {}).get("choices", {})
        return sorted((None if key == NO_CHOICE_KEY else key
                       for key in recorded),
                      key=lambda name: (name is not None, name))

    def note_accept(self, test, choice, aspirant_f=False, equivalent_f=True):
        """RETURN: what '_note_accept_unlocked' returns -- the same act, under
        the directory's lock (B-9).

        'aspirant_f' says the nominal just written carries at least one
        '##! unaccepted' region: the acceptance STANDS AND IS
        INCOMPLETE, and the row must say so rather than 'true' (B-16).

        'equivalent_f' False says the caller HELD THE OUTPUT AGAINST THE
        NOMINAL IT WROTE and the two differ -- a GOOD saved short of
        what ran: the row says FAIL, as the next run would (r-11c).
        """
        #  THE ACCEPTANCE WROTE A GOOD FILE: the tree is not the revision
        #  any more, and the verdict given here is of the tree as it stands
        #  now ('<revision>+changes'). MEASURED before (2026-12-30, with
        #  intend/76 FS-3 built): red on a clean revision, 'hwut.accept',
        #  and the green line named the SAME clean revision -- asked before
        #  the GOOD was written --; the case was stained '2 repeat' by the
        #  ordinary way of setting a nominal right.
        root = _root_below_ground(str(self.directory))
        if root is not None:
            from ...auxiliary import revision as service
            service.refreshed(root)
        with self._act():
            #  AN ID IS BORN AT THE FIRST ACCEPT (README 4): issued
            #  here, in the acceptance's own act (E-41) -- FIRST, since
            #  the verdict's record row is keyed by it (intend/53 V-8).
            register = self._register()
            register.run_id_of(test, choice, allocate_f=True)
            self._register_write(register)
            return self._note_accept_unlocked(
                       test=test, choice=choice, aspirant_f=aspirant_f,
                       equivalent_f=equivalent_f)

    def _note_accept_unlocked(self, test, choice, aspirant_f=False,
                              equivalent_f=True):
        """
        RETURN: dict, the choice's row as now written -- 'verdict' PASS
                and 'report' 'ok'; ASPIRANT and 'unaccepted'; or FAIL
                and 'not-equivalent-with-nominal' where the caller's
                check found the output differing from what it wrote.
                The row is created where none stood.

        ACCEPTANCE IS A DECISION AND THE BOOK HOLDS DECISIONS (E-20):
        whoever makes a nominal stand enters it here, or the
        book says "accepted outside the book" ('hwut.sanitize.propose --books',
        E-41). 'hwut.accept' calls this beside 'Store.accept()'; the
        engine's NOMINAL goal reaches the same row through 'record()'.
        A fresh acceptance means the candidate IS the nominal, so the
        row's verdict reads true and its report 'ok' -- UNLESS the
        nominal carries '##! unaccepted' ('aspirant_f'), and then the
        row says ASPIRANT and 'unaccepted' (B-16): an acceptance that
        stands and is incomplete is not a pass, and the two must not
        read as one.
        """
        content   = self.book()
        test_book = content.setdefault(test, {})
        choice_db = test_book.setdefault("choices", {})
        key       = NO_CHOICE_KEY if choice is None else choice
        row       = choice_db.setdefault(key, {})
        if   aspirant_f:       verdict, report = E_TestVerdict.ASPIRANT, "unaccepted"
        elif not equivalent_f: verdict, report = E_TestVerdict.FAIL, \
                                                 "not-equivalent-with-nominal"
        else:                  verdict, report = E_TestVerdict.PASS, "ok"
        row["verdict"] = verdict
        row["report"]  = report
        #  AN ASPIRANT IS NO VERDICT (intend/53 V-14): it is read from the
        #  GOOD file ('result'); the record of the revision holds none.
        if verdict is E_TestVerdict.ASPIRANT:
            row.pop("verdict", None)
            row.pop("report",  None)
        else:
            _measured_now(row)
        self._write_book(content)
        return {"verdict": verdict, "report": report}

    # -- THE STAIN: a test that switched results is disqualified ------
    def stain(self, test, choice):
        """
        RETURN: dict, the stain standing on that choice -- 'repeat_n' where
                a repetition instability convicted it, and 'keyword_list',
                every other disqualification (B-18).
                None, the choice is clean.

        A REPETITION STAIN ('repeat_n') IS A DISQUALIFICATION, not a
        failure. A test that came out 'ok' in one repeat and not in
        another has borne FALSE WITNESS about the unit beneath it, and
        bears it until it is proven steady over at least as many repeats
        as convicted it ('hwut.run.stability'). Until then the choice is
        not run at all: there is nothing to learn from asking a liar
        again. A 'constraint' stain says the GOOD contradicts its own
        constraints; the choice runs, and fails, until the GOOD is fixed.
        """
        key = NO_CHOICE_KEY if choice is None else choice
        return self.book().get(test, {}).get("choices", {}) \
                          .get(key, {}).get("stain")

    def note_stain(self, test, choice, repeat_n, verdict_list):
        """RETURN: what '_note_stain_unlocked' returns -- the same act, under
        the directory's lock (B-9).
        """
        with self._act():
            return self._note_stain_unlocked(
                       test=test, choice=choice, repeat_n=repeat_n, verdict_list=verdict_list)

    def _note_stain_unlocked(self, test, choice, repeat_n, verdict_list):
        """
        RETURN: dict, the stain now standing -- the repetition count
                replacing any earlier one, so a fresh conviction states the
                fresh count; the other keywords stand.

        'repeat_n' is what it takes to clear it: a later proof must
        repeat AT LEAST as often, or it has not answered the charge.
        """
        #  THE DECISION ALONE (B-7): the verdicts that convicted are
        #  what this machine saw, and are not the book's.
        return self._stain_changed(test, choice,
                                   lambda stain: stain.update(
                                                     repeat_n=int(repeat_n)))

    def clear_stain(self, test, choice):
        """RETURN: what '_clear_stain_unlocked' returns -- the same act, under
        the directory's lock (B-9).
        """
        with self._act():
            return self._clear_stain_unlocked(
                       test=test, choice=choice)

    def _clear_stain_unlocked(self, test, choice):
        """
        RETURN: dict, the stain standing after the repetition count is gone.
                None, the choice is clean now.

        THE ONLY WAY OUT OF A REPETITION STAIN BESIDE REMOVAL.
        'hwut.run.stability' clears it having repeated at least as often
        as the conviction and found every verdict alike; nothing else does
        -- not a run, not an acceptance, not the passage of time. The other
        keywords are not its to clear.
        """
        return self._stain_changed(test, choice,
                                   lambda stain: stain.pop("repeat_n", None))

    def note_stain_keyword(self, test, choice, keyword, standing_f):
        """
        RETURN: dict, the stain standing after 'keyword' was set
                ('standing_f') or taken away (not 'standing_f');
                None, the choice is clean. Under the directory's lock.

        A RUN SAYS IT EACH TIME: the 'constraint' keyword stands while the
        GOOD contradicts its constraints and goes the run it no longer
        does (B-18). The book is written only where the cell changes.
        """
        def change(stain):
            """RETURN: None. 'keyword' set or taken away in 'stain'."""
            word_list = stain.setdefault("keyword_list", [])
            if standing_f and keyword not in word_list:
                word_list.append(keyword)
            elif not standing_f and keyword in word_list:
                word_list.remove(keyword)
        with self._act():
            return self._stain_changed(test, choice, change)

    def _stain_changed(self, test, choice, change):
        """
        RETURN: dict, the choice's stain after 'change' (a function over
                the stain dict) was applied; None where nothing remains --
                the cell is then dropped. The book is written only where
                the cell's text changed.
        """
        content = self.book()
        key     = NO_CHOICE_KEY if choice is None else choice
        book    = content.setdefault(test, {}).setdefault("choices", {}) \
                         .setdefault(key, {})
        before  = stain_text(book.get("stain"))
        stain   = dict(book.get("stain") or {"keyword_list": []})
        stain["keyword_list"] = list(stain.get("keyword_list") or [])
        change(stain)
        after = stain_of_text(stain_text(stain))
        if after is None: book.pop("stain", None)
        else:             book["stain"] = after
        if stain_text(after) != before: self._write_book(content)
        return after

    # -- THE REMARK: a finding written where it was found -------------
    def note_nominal_remark(self, test, choice, subject, placed_list):
        """RETURN: bool, what '_remarked' returns, for the NOMINAL of that
                   key -- under the directory's lock."""
        with self._act():
            return _remarked(self.nominal_path(test, choice, subject),
                             placed_list)

    def note_candidate_remark(self, test, choice, subject, placed_list):
        """RETURN: bool, what '_remarked' returns, for the CANDIDATE of that
                   key -- the recorded OUTPUT -- under the directory's lock."""
        with self._act():
            return _remarked(self.candidate_path(test, choice, subject),
                             placed_list)

    # -- RENAME: the book re-keys; NO RECORD CONTENT IS TOUCHED -------
    def rename_test(self, test, fresh):
        """RETURN: what '_rename_test_unlocked' returns -- the same act, under
        the directory's lock (B-9).
        """
        with self._act():
            result = self._rename_test_unlocked(
                         test=test, fresh=fresh)
            #  THE NAME FOLLOWS IN THE REGISTER; the id stands (B-2).
            self._register_bump()
            return result

    def _rename_test_unlocked(self, test, fresh):
        """
        RETURN: dict, the entry now standing under 'fresh'.
                None, the test was not in the book.

        Raises KeyError where 'fresh' already stands: a rename that
        would swallow another test's history is refused, never merged.

        THE ENTRY MOVES WHOLE -- its configuration, its choices, their
        operations, their stderr notes and any STAIN. A rename is not
        a fresh start: what the test did under its old name it did.
        """
        content = self.book()
        if test not in content:                    return None
        if fresh in content:
            raise KeyError("'%s' already stands in the book" % fresh)
        content[fresh] = content.pop(test)
        #  THE VERDICT LINES FOLLOW THE NAME (intend/79): they are keyed
        #  by it.
        self._record_renamed(test, fresh)
        self._write_book(content)
        return content[fresh]

    def rename_choice(self, test, choice, fresh):
        """RETURN: what '_rename_choice_unlocked' returns -- the same act, under
        the directory's lock (B-9).
        """
        with self._act():
            result = self._rename_choice_unlocked(
                         test=test, choice=choice, fresh=fresh)
            self._register_bump()
            return result

    def _rename_choice_unlocked(self, test, choice, fresh):
        """
        RETURN: dict, the choice entry now standing under 'fresh'.
                None, the choice was not in the book.

        Raises KeyError where 'fresh' already stands among that test's
        choices.
        """
        content   = self.book()
        choice_db = content.get(test, {}).get("choices", {})
        key       = NO_CHOICE_KEY if choice is None else choice
        new_key   = NO_CHOICE_KEY if fresh is None else fresh
        if key not in choice_db:                   return None
        if new_key in choice_db:
            raise KeyError("'%s' already stands among the choices of "
                           "'%s'" % (fresh, test))
        choice_db[new_key] = choice_db.pop(key)
        #  THE ROWS OF ITS EXTRA FILES (run O-64, 'a//r.json') FOLLOW THE
        #  CHOICE: left under the old name they belonged to no choice.
        for row_key in sorted(choice_db):
            split = file_row_split(row_key)
            if split is None \
               or (split[0] or NO_CHOICE_KEY) != key: continue
            choice_db[file_row_key(None if new_key == NO_CHOICE_KEY
                                   else new_key, split[1])] \
                = choice_db.pop(row_key)
        self._record_renamed(test, test, (_choice_cell_of(key),
                                          _choice_cell_of(new_key)))
        self._write_book(content)
        return choice_db[new_key]

    def adopt(self, test, entry):
        """RETURN: what '_adopt_unlocked' returns -- the same act, under
        the directory's lock (B-9).
        """
        with self._act():
            result = self._adopt_unlocked(
                         test=test, entry=entry)
            #  THE TARGET ISSUES fresh ids for every choice adopted
            #  (E-46): ids are the directory's.
            #  THE ROW OF AN EXTRA FILE ('a//r.json') IS NO CHOICE: it
            #  gets no id. MEASURED before (2026-12-25): a test with
            #  'output: [..., "result.json"]' moved into another directory
            #  stood there with ';a//result.json;;0;1'.
            register = self._register()
            for choice in [c for c in self.choices(test)
                           if c is None or file_row_split(c) is None] \
                          or [None]:
                register.run_id_of(test, choice, allocate_f=True)
            self._register_write(register)
            return result

    def _adopt_unlocked(self, test, entry):
        """
        RETURN: dict, the entry now standing under 'test' -- the entry
                given, minus the ids the source issued, written into
                this book whole.

        Raises KeyError where 'test' already stands: a history adopted
        onto a live name would swallow the one that stood.

        THE OTHER HALF OF 'remove_test' (E-46, services): the entry a
        source directory's book gave up is taken in by the target's,
        with its configuration, its choices, their operations, their
        stderr notes and any STAIN. What the test did under its old
        roof it did.

        THE IDS DO NOT COME WITH IT. An id is the DIRECTORY's, never
        the test's (E-46), and 'adopt' issues fresh ones the moment
        this returns. Carried in, they would be written onto rows of a
        book that bears no '# vut-register' block -- the one shape
        'TestIdDb.register_of_book' refuses, since a book naming ids it
        cannot bound would issue one twice (B-2). The refusal would
        land INSIDE the act, after the write, with the artefacts
        already moved.
        """
        content = self.book()
        if test in content:
            raise KeyError("'%s' already stands in the book" % test)
        content[test] = _without_register_columns(entry)
        self._write_book(content)
        return content[test]

    # -- REMOVAL: the book forgets, that a fresh record may be made ---
    def remove_test(self, test):
        """RETURN: what '_remove_test_unlocked' returns -- the same act, under
        the directory's lock (B-9).
        """
        with self._act():
            result = self._remove_test_unlocked(
                         test=test)
            #  THE REGISTER IN THE SAME ACT (B-9): the id retired,
            #  never reissued (B-2).
            self._register_bump()
            return result

    def _remove_test_unlocked(self, test):
        """
        RETURN: dict, the test's whole book entry that is gone.
                None, the test was not in the book.

        THE BOOK ONLY. Nominals, candidates and the register are other
        people's ground; the face that removes a test walks them in
        its own order and this is one step of it.
        """
        content = self.book()
        gone    = content.pop(test, None)
        if gone is not None: self._write_book(content)
        return gone

    def remove_choice(self, test, choice):
        """RETURN: what '_remove_choice_unlocked' returns -- the same act, under
        the directory's lock (B-9).
        """
        with self._act():
            result = self._remove_choice_unlocked(
                         test=test, choice=choice)
            self._register_bump()
            return result

    def _remove_choice_unlocked(self, test, choice):
        """
        RETURN: dict, the choice's book entry that is gone.
                None, the choice was not in the book.

        The test's own entry stands, its other choices with it. A test
        whose LAST choice is removed keeps an empty 'choices' map: the
        configuration it recorded is still true, and 'remove_test' is
        the verb for wanting none of it.
        """
        content   = self.book()
        choice_db = content.get(test, {}).get("choices", {})
        key       = NO_CHOICE_KEY if choice is None else choice
        gone      = choice_db.pop(key, None)
        #  THE ROWS OF ITS EXTRA FILES (run O-64, 'a//r.json') GO WITH THE
        #  CHOICE. MEASURED before (2026-12-25): 'hwut.remove test-w.sh b'
        #  left ';b//result.json' in the book, a row of no choice.
        for row_key in sorted(choice_db):
            split = file_row_split(row_key)
            if split is not None and (split[0] or NO_CHOICE_KEY) == key:
                choice_db.pop(row_key)
        if gone is not None: self._write_book(content)
        return gone

    def result(self, test, choice):
        """
        RETURN: dict, the choice's decision as last recorded --
                'verdict' and 'report'.
                None, no such choice was ever recorded.
        """
        key   = NO_CHOICE_KEY if choice is None else choice
        book  = self.book().get(test, {}).get("choices", {}).get(key)
        if book is None: return None
        #  A MEASUREMENT ON THE REVISION ANSWERS FIRST: an accept that
        #  leaves the case unaccepted takes its row away
        #  ('_note_accept_unlocked'), so a row means it was measured.
        if "verdict" in book:
            return {name: book[name] for name in ("verdict", "report", "time")
                    if name in book}
        #  ELSE THE ASPIRANT IS READ FROM THE GOOD FILE (intend/53 V-14;
        #  B-14, B-16): in the book with no nominal, or one carrying
        #  '##! unaccepted'. Never stored.
        if _aspirant_on_disk_f(self.directory, test, choice):
            return {"verdict": E_TestVerdict.ASPIRANT, "report": "unaccepted"}
        return None

    def host_tuple(self, test, choice):
        """
        RETURN: tuple of str, the hosts that made the last verdict of the case
                'test'/'choice', as its 'env' says it,
                '<toolbox>,<host>+...'; empty, where the revision read holds
                none.
        """
        key  = NO_CHOICE_KEY if choice is None else choice
        book = self.book().get(test, {}).get("choices", {}).get(key, {})
        if "verdict" not in book: return ()
        from . import revision_record
        env  = book.get("_env") or book.get("env") \
               or revision_record.ENV_DEFAULT
        return tuple(dict.fromkeys(pair.rpartition(",")[2]
                                   for pair in env.split("+")))

    def registered_f(self, test, choice):
        """
        RETURN: bool, True where the book knows the case 'test'/'choice'
                -- on a revision without a row for it, it is UNTESTED,
                not unknown (intend/53 V-16).
        """
        key = NO_CHOICE_KEY if choice is None else choice
        return key in self.book().get(test, {}).get("choices", {})

    def file_name_tuple(self, test, choice):
        """
        RETURN: tuple of str, the extra files (run O-64) the book holds a
                row of for the choice 'choice' of 'test' (None: the test
                without choices) -- 'r.json' for the row 'a//r.json' --,
                whether a verdict stands on the row or not; sorted. Empty,
                where it holds none.
        """
        choice_db = self.book().get(test, {}).get("choices", {})
        return tuple(sorted(split[1] for split in map(file_row_split, choice_db)
                            if split is not None and split[0] == choice))

    def file_result_tuple(self, test, choice):
        """
        RETURN: tuple of (str, dict), each extra file of the choice the
                book holds a row for (run O-64) -- its book key
                ('a//r.json') and its decision ('verdict', 'report') --
                sorted; empty where it holds none.
        """
        choice_db = self.book().get(test, {}).get("choices", {})
        return tuple((key, {name: row[name] for name in ("verdict", "report")
                            if name in row})
                     for key, row in sorted(choice_db.items())
                     if file_row_split(key) is not None
                     and file_row_split(key)[0] == choice
                     and "verdict" in row)

    def divergence(self, declared_db):
        """
        RETURN: dict, the verdicts on what is recorded but declared no
                longer:
                    'deleted'        -> [test, ...]
                    'non-responsive' -> {test: [choice, ...]}
                Both empty when book and declaration agree.

        'declared_db' maps each declared test's name to its declared
        choice names (None where the test runs without a choice). A
        recorded test absent from it reads DELETED; a recorded choice
        of a declared test absent from its declaration reads
        NON-RESPONSIVE. A declared name never yet recorded raises no
        complaint -- it is simply new.

        Healing is a service (rename, remove); this answer never
        edits the book.
        """
        deleted        = []
        non_responsive = {}
        for test, test_book in sorted(self.book().items()):
            if test not in declared_db:
                deleted.append(test)
                continue
            declared = {NO_CHOICE_KEY if c is None else c
                        for c in declared_db[test]}
            #  A FILE ROW (run O-64) stands and falls with its choice.
            missing  = sorted(key for key in test_book.get("choices", {})
                              if _base_choice_key(key) not in declared)
            if missing:
                non_responsive[test] = \
                    [None if key == NO_CHOICE_KEY else key
                     for key in missing]
        return {E_DIVERGENCE_DELETED:        deleted,
                E_DIVERGENCE_NON_RESPONSIVE: non_responsive}


def _register_row_iterable(content):
    """
    RETURN: iterable of dict, one row per (test, choice) of the book's
            model, carrying the register's columns -- what
            'TestIdDb.register_of_book' reads.

    The model is nested; the register reads rows. This flattens it in
    the table's own order, which is what the marks-on-the-first-row rule
    depends on (B-8).
    """
    for test in sorted(content):
        for choice in sorted(content[test].get("choices", {})):
            book = content[test]["choices"][choice]
            yield {"test":        test,
                   "choice":      "" if choice == NO_CHOICE_KEY else choice,
                   "test_id":     book.get("test_id", ""),
                   "choice_id":   book.get("choice_id", ""),
                   }
