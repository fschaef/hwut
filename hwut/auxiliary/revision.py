"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE REVISION A FACE WORKS ON (intend/53 V-4, V-5, V-19) -- asked
         of the project's configuration management through the root's
         'get_data { }', once per root and process.

    hwut {
        get_data {
            revision:             "$(git rev-parse HEAD)"
            local_changes_detect: "$(git status --porcelain)"
            local_changes_hint:   "avoid untracked files and commit modifications"
        }
    }

A SERVICE BELOW EVERY LAYER (ruled 2026-12-14): the faces ask it, and the
bookkeeper asks it where it writes a verdict -- neither through the
other. It reads 'get_data' with the parser of 'hwucon'; what the
keys MEAN to a tree, their faults at their positions, stays the
exploration's validator's (R-108).

hwut knows no CM system: a value is either FIXED, as written, or a
'$( <command line> )' that hwut starts in the directory holding
'HWUT_ROOT/' -- the program itself, NO SHELL between ('command.py',
intend/59 N-2). Several CM systems are combined by a script of the
project's own: '$( <interpreter> <script> )'.

IT FAILS CLOSED: a root without 'get_data', a key missing, unknown or no
string, a command exiting non-zero, a revision that is not ONE line of
[A-Za-z0-9._+-] -- each is a refusal naming the key, the command, what
it said, and the remedy. hwut never claims a revision it could not read.

LOCAL CHANGES: 'local_changes_detect' printing anything, after the lines
naming hwut's OWN records are dropped, means the files are not the
revision: the run's revision is then '<revision>+changes' (V-5). hwut's
own writes must not make the tree look changed, or the second clean run
on a revision would not count.
______________________________________________________________________________
"""
import os
import re
import subprocess
from contextlib  import contextmanager
from dataclasses import dataclass

from .         import hwucon_facade as hwucon
from .         import command as command_line
from .file_state import file_state
from .no_entry import ROOT_CONF_NAME

#  'revision' stands in a cell of a verdict's line ('BOOK/hwut-verdicts.csv'):
#  one line of these.
REVISION_RE      = re.compile(r"^[A-Za-z0-9._+-]+$")
#  '$( <command line> )', the whole value; anything else is FIXED.
#  THE MARK OF A REVISION WITH LOCAL CHANGES (V-5).
CHANGES_SUFFIX   = "+changes"
#  WHAT HWUT ITSELF WRITES and therefore drops from the change list, EACH
#  BY ITS EXACT PLACE (intend/76 FS-1): the register, the verdict file, the
#  register's legacy place, the roster. Nothing else below a 'BOOK/' is
#  hwut's: 'lib/BOOK/m.py' is a source like any other (M-62).
_OWN_RECORD_RE   = re.compile(r"(^|/)(BOOK/book\.csv|BOOK/hwut-verdicts\.csv|"
                              r"GOOD/book\.csv|HWUT_ROOT/directories\.txt)$")
#  HOW MANY CHANGED FILES THE NOTE NAMES before it counts the rest.
CHANGED_SHOWN_N  = 3
#  A CM command is a query; one that takes longer is broken.
COMMAND_TIMEOUT_SEC = 120
#  THE KEYS OF 'get_data { }', in the order a refusal names them. Every
#  one is required: a root that cannot say its revision makes no evidence.
GET_DATA_KEY_TUPLE = ("revision", "local_changes_detect", "local_changes_hint")
#  ONCE PER ROOT AND PROCESS: a run's records all name one revision, and
#  hwut's own writes during the run must not change it.
_OBTAINED_DB = {}
_LAST        = [None]
#  True once 'moved_within' found the tree off its revision at a run's end.
_MOVED_WITHIN = [False]

_USAGE = ("'get_data { revision: \"$(git rev-parse HEAD)\"  "
          "local_changes_detect: \"$(git status --porcelain)\"  "
          "local_changes_hint: \"...\" }' => hwut.sanitize.propose")


@dataclass(frozen=True, slots=True)
class CRevision:
    """What 'get_data' answered, once per root and process. 'revision' is
    the CM's word; 'changed_tuple' the lines of 'local_changes_detect'
    that are not hwut's own records -- empty where the files are the
    revision."""
    revision:      str
    changed_tuple: tuple
    hint:          str

    def changes_f(self):
        """RETURN: bool, True where the files differ from 'revision'."""
        return bool(self.changed_tuple)

    def name(self):
        """RETURN: str, the revision a record names: 'revision', or
        'revision+changes' where the files differ from it (V-5)."""
        return self.revision + (CHANGES_SUFFIX if self.changes_f() else "")


class RevisionRefused(Exception):
    """The revision cannot be read: its text is the refusal's line and the
    remedy, ready to print."""


def own_record_f(line):
    """RETURN: bool, True where a line of 'local_changes_detect' names a
    record hwut writes itself: 'BOOK/book.csv', 'BOOK/hwut-verdicts.csv',
    a legacy 'GOOD/book.csv', or the roster 'HWUT_ROOT/directories.txt' --
    the file itself, by its exact place. A directory named whole
    ('?? x/TEST/BOOK/') is none: its register was never committed."""
    return any(_OWN_RECORD_RE.search(word.strip('"'))
               for word in line.split())


def _value(key, value, root):
    """
    RETURN: str, what 'value' of 'get_data.<key>' stands for -- the value
                 itself where it is fixed, the standard output of its
                 command where it is '$( ... )'
            raises RevisionRefused, where the command holds shell syntax,
                 names no program found, cannot run, exits
                 non-zero or outlasts COMMAND_TIMEOUT_SEC.
    """
    #  CmdScheme CAPTURE (intend/65): text, or ONE call as a whole.
    try:
        command = hwucon.call_line(value)
    except command_line.CommandRefused as refusal:
        raise RevisionRefused(
            "REFUSED: 'get_data.%s': %s\n"
            "         => HWUT_ROOT/setup.conf" % (key, refusal))
    if command is None: return value
    try:
        result = command_line.run(command, root,
                                  command_line.project_env(root),
                                  timeout=COMMAND_TIMEOUT_SEC)
    except command_line.CommandRefused as refusal:
        raise RevisionRefused(
            "REFUSED: 'get_data.%s': %s\n"
            "         => HWUT_ROOT/setup.conf" % (key, refusal))
    except subprocess.TimeoutExpired:
        raise RevisionRefused(
            "REFUSED: 'get_data.%s' ran past %i [sec]: $ %s\n"
            "         => HWUT_ROOT/setup.conf"
            % (key, COMMAND_TIMEOUT_SEC, command))
    except OSError as error:
        raise RevisionRefused(
            "REFUSED: 'get_data.%s' cannot run: $ %s -- %s\n"
            "         => HWUT_ROOT/setup.conf" % (key, command, error))
    if result.returncode != 0:
        said = (result.stderr or result.stdout).strip().splitlines()
        raise RevisionRefused(
            "REFUSED: 'get_data.%s' exited %i: $ %s%s\n"
            "         no revision is claimed that cannot be read "
            "=> HWUT_ROOT/setup.conf"
            % (key, result.returncode, command,
               ("\n         -- %s" % said[0]) if said else ""))
    return result.stdout


def root_block_entry(root, name, refusal, reading=None):
    """
    RETURN: hwucon entry, the block 'name' in the 'hwut { }' block of
                 '<root>/HWUT_ROOT/setup.conf', read as 'reading' says
                 ('command.project_reading()'; the root's where None)
                 -- its '.node', its '.key_position'; None, where the
                 file states none
            raises 'refusal' (an Exception class), where the file cannot
                 be read, or does not parse: every fault the parser met,
                 by place -- never a block read from the part that parsed.
    THE ONE READER of the root's own blocks below every layer: 'get_data'.

    MEASURED (b259a74): an '@OS.WINDOWZ' in 'env' was dropped by the
    parser, its fault dropped here; the block read as if it stood whole.
    """
    #  EACH REFUSAL IN ITS OWN WORDS: a 'RevisionRefused' says
    #  'REFUSED:' itself, a 'CommandRefused' is said so by its reader.
    said = "" if issubclass(refusal, command_line.CommandRefused) \
           else "REFUSED: "
    #  READ AS HWUCON READS A FILE (README H-67): a byte order mark is no
    #  part of it, UTF-16 is read by its mark, every line end is one.
    if reading is None:
        reading = command_line.project_reading(root, setup_f=True)
    try:
        document, fault_list = hwucon.read_file(
                                   os.path.join(root, ROOT_CONF_NAME),
                                   ROOT_CONF_NAME, **reading)
    except (OSError, UnicodeDecodeError) as error:
        raise refusal("%s%s cannot be read -- %s"
                      % (said, ROOT_CONF_NAME, error))
    if fault_list:
        raise refusal("%s%s does not parse -- %s"
                      % (said, ROOT_CONF_NAME,
                         "; ".join(str(fault) for fault in fault_list)))
    hwut_entry = document.get("hwut") if document is not None else None
    hwut_node  = hwut_entry.node if hwut_entry is not None else None
    if not isinstance(hwut_node, hwucon.ObjectNode): return None
    return hwut_node.get(name)


def command_of(value):
    """RETURN: str, the command line of a '$( <command line> )' value;
    None, where 'value' is FIXED -- or no call as a whole (CAPTURE,
    intend/65: the reader that runs it refuses that)."""
    try:
        return hwucon.call_line(value)
    except command_line.CommandRefused:
        return None


_HAND_NAMED_DB = {}            # path of a 'setup.conf' -> (its state, answer)


def hand_named_f(root):
    """RETURN: bool, True where the root's 'get_data.revision' is FIXED --
    a revision NAMED BY HAND (V-22): it binds a name, not a state; False
    where a command answers it, or it cannot be read."""
    #  ASKED FOR EVERY CASE THAT IS BOOKED, and the file is parsed for it
    #  (measured 2027-01-02: 5 ms): once, while it is the same file.
    path  = os.path.join(root, ROOT_CONF_NAME)
    state = file_state(path)
    known = _HAND_NAMED_DB.get(path)
    if known is not None and known[0] == state: return known[1]
    try:
        named_f = command_of(_get_data_db(root)["revision"]) is None
    except RevisionRefused:
        named_f = False
    _HAND_NAMED_DB[path] = (state, named_f)
    return named_f


def _get_data_db(root):
    """
    RETURN: dict, key -> str, what 'get_data { }' in the 'hwut { }' block
                 of '<root>/HWUT_ROOT/setup.conf' states, its three keys
                 all strings
            raises RevisionRefused, where the file cannot be read, states
                 no 'get_data', or a key is missing, unknown or no string.
    """
    entry = root_block_entry(root, "get_data", RevisionRefused)
    node  = entry.node if entry is not None else None
    if node is None:
        raise RevisionRefused(
            "REFUSED: %s states no 'get_data { }': no revision, no record "
            "of a verdict\n"
            "         => hwut.sanitize.propose" % ROOT_CONF_NAME)
    if not isinstance(node, hwucon.ObjectNode):
        raise RevisionRefused("REFUSED: %s:%s: TYPE: 'get_data' is no "
                              "block: %s" % (ROOT_CONF_NAME,
                                             entry.key_position, _USAGE))
    value_db = {}
    for entry in node.entry_list:
        where = "%s:%s" % (ROOT_CONF_NAME, entry.key_position)
        if entry.key not in GET_DATA_KEY_TUPLE:
            raise RevisionRefused("REFUSED: %s: VOCABULARY: 'get_data.%s': %s"
                                  % (where, entry.key, _USAGE))
        if not isinstance(entry.node, hwucon.ScalarNode) \
           or not isinstance(entry.node.value, str):
            raise RevisionRefused("REFUSED: %s: TYPE: 'get_data.%s' is a "
                                  "string: %s" % (where, entry.key, _USAGE))
        value_db[entry.key] = entry.node.value
    missing_list = [key for key in GET_DATA_KEY_TUPLE if key not in value_db]
    if missing_list:
        raise RevisionRefused("REFUSED: %s:%s: VOCABULARY: 'get_data' lacks "
                              "%s: %s"
                              % (ROOT_CONF_NAME, node.position,
                                 ", ".join("'%s'" % key
                                           for key in missing_list),
                                 _USAGE))
    return value_db


def obtain(root):
    """
    RETURN: CRevision, the revision the tree bounded by 'root' (the
                 directory holding 'HWUT_ROOT/') is on, and whether its
                 files differ from it -- asked ONCE per root and process
            raises RevisionRefused, where no 'get_data' stands in
                 '<root>/HWUT_ROOT/setup.conf' or it cannot be read (V-19:
                 a user error, not a default).
    """
    root = os.path.realpath(root)
    if root in _OBTAINED_DB:
        _LAST[0] = _OBTAINED_DB[root]
        return _LAST[0]
    answer = _asked_now(root)
    _OBTAINED_DB[root] = answer
    _LAST[0] = answer
    return answer


def _asked_now(root):
    """
    RETURN: CRevision, what the 'get_data' of the root 'root' (a real
                 path) answers at this instant; nothing is remembered
            raises RevisionRefused, as 'obtain'.
    """
    value_db = _get_data_db(root)
    #  'env { }' FAILS CLOSED AT THE DOOR too (intend/59 N-5): what every
    #  command of the run is resolved by is read before the first runs.
    try:
        command_line.project_env(root)
    except command_line.CommandRefused as refusal:
        raise RevisionRefused("REFUSED: %s" % refusal)
    revision = _value("revision", value_db["revision"], root).strip()
    if not REVISION_RE.match(revision):
        raise RevisionRefused(
            "REFUSED: 'get_data.revision' gave %r: not one line of "
            "[A-Za-z0-9._+-] -- every verdict's line names it\n"
            "         => HWUT_ROOT/setup.conf" % revision)
    detected = _value("local_changes_detect",
                      value_db["local_changes_detect"], root)
    changed_tuple = tuple(line for line in detected.splitlines()
                          if line.strip() and not own_record_f(line))
    return CRevision(revision      = revision,
                     changed_tuple = changed_tuple,
                     hint          = value_db["local_changes_hint"].strip())


def now_name(root):
    """
    RETURN: str, the revision that the tree bounded by 'root' stands on at
                 this instant, '+changes' at its end where files differ;
                 what 'obtain' answers stays
            raises RevisionRefused, as 'obtain'.
    """
    return _asked_now(os.path.realpath(root)).name()


@contextmanager
def given(root, name):
    """
    YIELD: None. Meanwhile 'obtain' answers the revision 'name' for 'root'
                 without asking: the verdicts that are booked are of a run
                 on 'name' that ran elsewhere (spec/88 4.5); afterwards, what
                 it answered before.
    """
    root = os.path.realpath(root)
    before, last = _OBTAINED_DB.get(root), _LAST[0]
    _OBTAINED_DB[root] = _LAST[0] = CRevision(name, (), "")
    try:
        yield
    finally:
        _LAST[0] = last
        if before is None: del _OBTAINED_DB[root]
        else:              _OBTAINED_DB[root] = before


def refreshed(root):
    """
    RETURN: CRevision, the revision 'obtain' answered for 'root', now WITH
                 changes: asked once more, the tree is no longer what it
                 was when 'obtain' was asked -- files differ now, the
                 revision is another, or it cannot be read any more. It is
                 what 'obtain' and 'read_name' answer from here on;
            None, the tree still stands as 'obtain' found it, or it
                 differed from its revision then already, or 'obtain' was
                 never asked for 'root'.

    A VERDICT NAMES A CLEAN REVISION ONLY WHERE THE TREE STANDS ON IT WHEN
    THE VERDICT IS GIVEN. Who writes into the tree and books a verdict
    after it asks here first: an acceptance writes a GOOD file, and its
    verdict is of a tree with that change.
    """
    root  = os.path.realpath(root)
    first = _OBTAINED_DB.get(root)
    if first is None or first.changes_f(): return None
    try:
        now = _asked_now(root)
    except RevisionRefused:
        changed_tuple = ("(the revision cannot be read any more)",)
    else:
        if now.revision != first.revision:
            changed_tuple = ("(the revision is %s now)" % now.revision,)
        else:
            changed_tuple = now.changed_tuple
    if not changed_tuple: return None
    answer = CRevision(first.revision, changed_tuple, first.hint)
    _OBTAINED_DB[root] = answer
    _LAST[0] = answer
    return answer


def moved_within(root):
    """
    RETURN: CRevision, as 'refreshed' -- asked at the END OF A RUN: the tree
                 left its revision while the run went on, and the closing
                 NOTE says so ('note_line_list');
            None, as 'refreshed'.

    A VERDICT NAMES A CLEAN REVISION ONLY WHERE THE TREE STOOD ON IT BEFORE
    THE RUN AND STILL DOES AFTER IT (intend/76 FS-2; the list of errors,
    D-123). What this cannot see: a change made and taken back within the
    run.
    """
    answer = refreshed(root)
    if answer is not None: _MOVED_WITHIN[0] = True
    return answer


#  THE REVISION A FACE ASKS ABOUT ('--revision R', intend/53 V-11): read
#  in place of the revision of now, for the rest of the process. Never
#  set by a face that writes verdicts.
_ASKED = [None]
_ASKED_RE = re.compile(r"^[A-Za-z0-9._-]+(\+changes)?$")


def ask(name):
    """
    RETURN: None. 'name' -- a revision, '<revision>+changes', or None for
            the revision of now -- is what every record is read from
            from here on, in this process
            raises RevisionRefused, where 'name' cannot name a record.
    """
    if name is not None and not _ASKED_RE.match(name):
        raise RevisionRefused(
            "REFUSED: '--revision=%s': not a revision name -- one line of "
            "[A-Za-z0-9._-], '+changes' at most at its end" % name)
    _ASKED[0] = name


def asked_name():
    """RETURN: str, the revision '--revision' named in this process;
    None, where none was named -- the revision of now is read."""
    return _ASKED[0]


def read_name():
    """RETURN: str, the revision whose record a face reads: the one
    '--revision' asked, else the one last obtained in this process
    ('<revision>+changes' where the files differ); None, where neither."""
    if _ASKED[0] is not None: return _ASKED[0]
    return _LAST[0].name() if _LAST[0] is not None else None


#  A REVISION NAMED BY HAND, the first one (ruled 2026-12-14; services
#  '_boundary' writes it into a root no repository stands beside). A run
#  under it names no revision in its closing NOTE (intend/59 N-15, ruled
#  2026-12-19: "LUCA can be left out"): a first run in a copied
#  demonstration ends without a NOTE.
HAND_NAMED_REVISION = "LUCA"


def note_line_list():
    """RETURN: list of str, the NOTE that closes a run or a report (intend/53
    V-6) -- which revision's verdicts were written or read:

            NOTE: verdicts for revision=2406afd
            NOTE: verdicts for revision=2406afd+changes
                  changed: src/a.c, TEST/test-x.py, lib/m.py and 4 more
                  for clean revision: <local_changes_hint>

    the 'changed' line where the files differ from the revision: the first
    CHANGED_SHOWN_N of them and the number of the rest (intend/76 F-1); the
    last only where the root states a hint as well; empty, where no revision was obtained or asked,
    or where it is the first revision named by hand, HAND_NAMED_REVISION
    ('LUCA': the root's own comment and 'hwut.run --help' say so)."""
    name = read_name()
    if name is None or name == HAND_NAMED_REVISION:
        return []
    line_list = ["NOTE: verdicts for revision=%s" % name]
    last = _LAST[0]
    if _ASKED[0] is None and last is not None and last.changes_f():
        if _MOVED_WITHIN[0]:
            line_list.append("      the files left the revision WHILE THE RUN "
                             "WENT ON: no verdict of this run names it")
        line_list.append("      changed: %s" % changed_text(last.changed_tuple))
        if last.hint:
            line_list.append("      for clean revision: %s" % last.hint)
    return line_list


def changed_text(changed_tuple):
    """RETURN: str, the files of 'changed_tuple' (lines of
    'local_changes_detect') for a reader: the first CHANGED_SHOWN_N by
    their paths, then 'and <n> more' ('src/a.c, lib/m.py and 4 more')."""
    name_list = [line.split()[-1].strip('"') for line in changed_tuple]
    text = ", ".join(name_list[:CHANGED_SHOWN_N])
    rest = len(name_list) - CHANGED_SHOWN_N
    return text if rest <= 0 else "%s and %i more" % (text, rest)
