"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE VERDICTS OF A REVISION (intend/53 V-2, V-5, V-8, V-9, V-12;
         RATIONALE B-35) -- one file per TEST directory per revision:

    TEST/BOOK/<revision>.csv            a run on exactly <revision>  tracked
    TEST/TMP/BOOK/<revision>+changes.csv  a run on local changes   not tracked
    TEST/TMP/BOOK/unrevised.csv         a directory under no root   not tracked

    # hwut=2.0.0a2 sources=318015fddc570dc7 revision=2406afd dir=services/TEST sign=3f0c9a1e7b25d460
    run;verdict;report;time
    0.1;true;ok;2026-12-14T09:12:07Z
    0.1//result.json;true;ok;2026-12-14T09:12:07Z

'run' is the register's run id ('47', '47.66'), with '//<file>' for an
extra file of run O-64; 'time' the instant of the measurement, UTC. The
rows are sorted by 'run'. A skipped case writes no row: on that revision
it is UNTESTED.

THE HEADER NAMES THE TOOL AND THE CONTEXT. Functional safety (ISO 26262-8
tool confidence, DO-330) asks of a verdict which tool measured it: the
file names hwut's version and the installation's source digest once, the
revision, and the TEST directory relative to the root. A run by another
hwut starts the file afresh -- one file, one tool.

A CHECKSUM ENDS LINE 1 (intend/58 C-2): 'sign=', over the file's path
relative to the root and its text ('checksum.py'). It tells a record
changed or moved by accident; it proves nothing against intent (K-1).
Signing left hwut (intend/58): whoever needs a signature signs the
records outside it.
______________________________________________________________________________
"""
import os
import time
from dataclasses import dataclass

from ...auxiliary.installation import source_digest
from ...auxiliary.no_entry import TRANSIENT_DIRECTORY_NAME
from . import checksum

#  THE BOOK'S OWN DIRECTORY, the bookkeeper's name (B-34).
BOOK_DIRECTORY_NAME = "BOOK"
#  WHERE A DIRECTORY UNDER NO ROOT WRITES (library use, a unit page in a
#  bare temporary directory): never evidence, never tracked.
UNREVISED_NAME      = "unrevised"
RECORD_SEPARATOR    = ";"
RECORD_COLUMN_TUPLE = ("run", "verdict", "report", "time")
HWUT_HEADER_PREFIX  = "# hwut="


def hwut_version():
    """RETURN: str, the version of the running hwut ('adm/version.py')."""
    from ...adm import version
    return version.string


def sources_text():
    """RETURN: str, 16 hex digits naming this installation's source
    (auxiliary/installation.py; 'hwut.about' prints the same)."""
    return source_digest()[1]


@dataclass(frozen=True, slots=True)
class CRecordContext:
    """What a record's header binds besides the tool: the 'root' (the
    directory holding 'HWUT_ROOT/'), the 'revision' the file names, and
    the TEST directory 'dir_name' relative to the root."""
    root:      str
    revision:  str
    dir_name:  str


def context_of(directory, root, place):
    """
    RETURN: CRecordContext, the header's context for the record 'place'
            of 'directory' under 'root'; None, where no root stands.
    """
    if root is None: return None
    dir_name = os.path.relpath(os.path.realpath(directory),
                               os.path.realpath(root)).replace(os.sep, "/")
    return CRecordContext(root, place.name, dir_name)


def header_db_of(line):
    """
    RETURN: dict, word -> value of a record's first line ('hwut',
            'sources', 'revision', 'dir', 'sign'); empty where 'line' is
            no header of hwut ('# hwut=...').
    """
    if not line.startswith(HWUT_HEADER_PREFIX): return {}
    result = {}
    for word in line[2:].split():
        key, _, value = word.partition("=")
        result[key] = value
    return result


def split(path):
    """
    RETURN: [0] str, the first line of the record at 'path'
            [1] str, everything after it, as written
            None, where no file can be read.
    """
    try:
        with open(path, encoding="utf-8", newline="") as handle:
            text = handle.read()
    except (OSError, UnicodeDecodeError):
        return None
    first, _, rest = text.partition("\n")
    return first, rest


def current_f(path, context):
    """
    RETURN: bool, True where the header standing at 'path' is the one
            this hwut would write for 'context': the same version,
            sources, revision and directory, and a 'sign=' the file
            sums to -- a write of the same rows can then be spared.
    """
    part = split(path)
    if part is None: return False
    header_db = header_db_of(part[0])
    if header_db.get("hwut") != hwut_version() \
       or header_db.get("sources") != sources_text():
        return False
    if context is None: return True
    return header_db.get("revision") == context.revision \
           and header_db.get("dir") == context.dir_name \
           and checksum.state_of(context.root, path,
                                 part[0] + "\n" + part[1])[0] == checksum.OK


def now_text():
    """RETURN: str, this instant in UTC, to the second: the 'time' of a
    measurement ('2026-12-14T09:12:07Z')."""
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


@dataclass(frozen=True, slots=True)
class CRecordPlace:
    """Where the verdicts of one directory go: 'path', and whether they
    are EVIDENCE (a clean revision's, tracked) or not."""
    path:       str
    evidence_f: bool
    name:       str          # the revision the file names


def place_of(directory, revision):
    """
    RETURN: CRecordPlace, the file of 'directory' for 'revision' -- a
            'CRevision' (auxiliary/revision.py) or None (no root):
              clean revision R     BOOK/<R>.csv               evidence
              R with changes       TMP/BOOK/<R>+changes.csv   not
              None                 TMP/BOOK/unrevised.csv     not
    """
    if revision is None:
        return CRecordPlace(os.path.join(directory, TRANSIENT_DIRECTORY_NAME,
                                         BOOK_DIRECTORY_NAME,
                                         UNREVISED_NAME + ".csv"),
                            False, UNREVISED_NAME)
    name = revision.name()
    if revision.changes_f():
        return CRecordPlace(os.path.join(directory, TRANSIENT_DIRECTORY_NAME,
                                         BOOK_DIRECTORY_NAME, name + ".csv"),
                            False, name)
    return CRecordPlace(os.path.join(directory, BOOK_DIRECTORY_NAME,
                                     name + ".csv"), True, name)


def place_named(directory, name):
    """
    RETURN: CRecordPlace, the file of 'directory' for the revision NAMED
            'name' ('--revision'): '<name>+changes' and 'unrevised' under
            TMP/BOOK/, any other under BOOK/.
    """
    if name == UNREVISED_NAME or name.endswith("+changes"):
        return CRecordPlace(os.path.join(directory, TRANSIENT_DIRECTORY_NAME,
                                         BOOK_DIRECTORY_NAME, name + ".csv"),
                            False, name)
    return CRecordPlace(os.path.join(directory, BOOK_DIRECTORY_NAME,
                                     name + ".csv"), True, name)


def read(path):
    """
    RETURN: [0] str, the hwut version the header names; None where it
                names none or no file stands
            [1] dict, run key -> {'verdict': 'true'|'false', 'report',
                'time'} -- empty where no file stands.
    """
    try:
        with open(path, encoding="utf-8") as handle:
            line_list = handle.read().splitlines()
    except OSError:
        return None, {}
    version, row_db = None, {}
    for line in line_list:
        if line.startswith(HWUT_HEADER_PREFIX):
            version = header_db_of(line).get("hwut")
            continue
        if not line.strip() or line.startswith("#"): continue
        cell_list = line.split(RECORD_SEPARATOR)
        if cell_list[0] == "run": continue
        cell_list += [""] * (len(RECORD_COLUMN_TUPLE) - len(cell_list))
        row_db[cell_list[0]] = {"verdict": cell_list[1],
                                "report":  cell_list[2],
                                "time":    cell_list[3]}
    return version, row_db


def _run_order(key):
    """RETURN: tuple, the sort key of a run key: its id numbers, then the
    file of an O-64 row ('3//a.csv' after '3', before '4')."""
    run, _, file_name = key.partition("//")
    number_list = []
    for part in run.split("."):
        number_list.append((0, int(part)) if part.isdigit() else (1, part))
    return (tuple(number_list), file_name)


def write(path, row_db, context=None):
    """
    RETURN: None. 'row_db' (run key -> {'verdict', 'report', 'time'})
            written to 'path', sorted, under a header naming this hwut,
            its sources and the 'context' (CRecordContext; None: no
            root) -- its first line ending on 'sign=' where a root stands;
            removed where 'row_db' is empty and a file stands. Written
            beside and replaced: a reader never meets half a file.
    """
    if not row_db:
        if os.path.exists(path): os.remove(path)
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    #  FUNCTIONAL SAFETY (ISO 26262-8, DO-330): a verdict names the
    #  version of the tool that measured it, and which installation
    #  (intend/53 V-9, V-24).
    header = "%s%s sources=%s" % (HWUT_HEADER_PREFIX, hwut_version(),
                                  sources_text())
    if context is not None:
        header += " revision=%s dir=%s" % (context.revision, context.dir_name)
    body_list = [RECORD_SEPARATOR.join(RECORD_COLUMN_TUPLE) + "\n"]
    for key in sorted(row_db, key=_run_order):
        row = row_db[key]
        body_list.append(RECORD_SEPARATOR.join(
            (key, row.get("verdict", ""), row.get("report", ""),
             row.get("time", ""))) + "\n")
    text = header + "\n" + "".join(body_list)
    if context is not None:
        text = checksum.sealed(context.root, path, text)
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)
    os.replace(temporary, path)
