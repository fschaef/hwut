"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE COOKED TREE of a HWUCON text as plain data, and HWUCON written
         from plain data -- what 'hwucon.to.<name>' reads and what
         'hwucon.from.<name>' writes (README section 15).

    object   Obj (a dict, keys in written order)
    list     list
    scalar   None, bool, int (64-bit signed), float, str

    tree, fault_list = cooked(text, "f.conf")       HWUCON  -> plain data
    text             = written(tree)                 plain data -> HWUCON

COOKED means: every template filled, every expression computed, the
'given' blocks gone -- the values a receiver gets (README H-1).

An Obj may carry what a reader found AROUND its entries: 'note_db' maps a
key to a Note -- the comment lines before the entry, the comment behind it
on its line, a blank line before it -- and 'tail_list' holds the comment
lines behind the last entry. 'written' puts them back.

'written' FOLDS: elements of one kind come out as a folded table (README
section 18), whatever format they came from. The one place where that is
decided is '_table_of'.
______________________________________________________________________________
"""
import re
from   dataclasses import dataclass, field

from .           import parser as hwucon

INT64_MIN, INT64_MAX = -2**63, 2**63 - 1
RANGE_TEXT           = "(%i .. %i)" % (INT64_MIN, INT64_MAX)
#  A KEY THAT IS WRITTEN BARE: everything else is written in quotes --
#  fewer than the language admits bare (README H-20), and never wrong.
_BARE_KEY_RE         = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*\Z")
#  THE KEY NO HWUCON TEXT CAN STATE: the empty key (H-20).
UNWRITABLE_KEY_SET   = frozenset(("",))
LINE_WIDTH           = 79


@dataclass
class Note:
    """What stands around one entry: comment lines before it (each with its
    marker), the comment behind it on its line, a blank line before it."""
    lead_list: list = field(default_factory=list)
    trail:     str  = None
    blank_f:   bool = False


class Obj(dict):
    """An object: a dict in written order, with the notes of its entries."""
    def __init__(self, *args, **kwargs):
        """RETURN: Obj, as dict(...), without notes."""
        super().__init__(*args, **kwargs)
        self.note_db   = {}
        self.tail_list = []


class Table(list):
    """A list of objects that is written as a folded table whatever its size
    -- without a row, too: 'column_list', its keys in their order."""
    def __init__(self, row_list, column_list):
        """RETURN: Table of the rows 'row_list', each an Obj that states
        every key of 'column_list'."""
        super().__init__(row_list)
        self.column_list = list(column_list)


@dataclass(frozen=True)
class Relation:
    """A value written as a RELATION to keys above (README section 9, 8):
    'text' is the form as written -- '$"..."' or '!{ ... }' whole --, 'value'
    what it cooks to."""
    text:  str
    value: object


class Refused(Exception):
    """One thing the conversion does not cover: 'message' says what and
    where, 'hint' names the command line option that helps (None: none
    does)."""
    def __init__(self, message, hint=None):
        """RETURN: Refused, carrying 'message' and 'hint'."""
        super().__init__(message)
        self.message, self.hint = message, hint


def source_lines(text):
    """RETURN: list[SourceLine], 'text' line by line as the parser takes it:
    numbered from 1, no column removed; every line end one -- CR LF, CR,
    LF -- and a byte order mark dropped ('hwucon.source_lines')."""
    return hwucon.source_lines(text)


def cooked(text, file, variant_set=None, seen=None, triggered=None):
    """
    RETURN: [0] Obj, the cooked tree of the HWUCON 'text'; None where the
                text has a fault.
            [1] list[str], every fault, 'file:line:column: KIND: message';
                empty on a clean text.

    'variant_set', 'seen' and 'triggered' as 'hwucon.parse'.
    RAISES: ValueError, as 'hwucon.parse'.
    """
    document, fault_list = hwucon.parse(source_lines(text), file,
                                            variant_set, seen,
                                            triggered=triggered)
    if fault_list: return None, [str(fault) for fault in fault_list]
    return _plain(document), []


def _plain(node):
    """RETURN: object, the node as plain data; a 'given' block is no part
    of it."""
    if isinstance(node, hwucon.ObjectNode):
        return Obj((entry.key, _plain(entry.node)) for entry in node.entry_list)
    if isinstance(node, hwucon.ListNode):
        return [_plain(item) for item in node.item_list]
    return node.value


def value_of(tree):
    """RETURN: object, 'tree' with every Relation replaced by what it cooks
    to: plain data throughout."""
    if isinstance(tree, Relation): return value_of(tree.value)
    if isinstance(tree, dict):
        return Obj((key, value_of(value)) for key, value in tree.items())
    if isinstance(tree, list): return [value_of(item) for item in tree]
    return tree


def same(a, b):
    """RETURN: bool, the two plain trees hold the same: key for key, item for
    item, every scalar of the same type and value (True is not 1, 1 is not
    1.0). The order of an object's keys means nothing (README H-81): the
    rows of a folded table state theirs in the order of its columns."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if isinstance(a, (dict, list)) or isinstance(b, (dict, list)): return False
    return type(a) is type(b) and a == b


def path_text(path):
    """RETURN: str, a place in a tree for a message: 'a.b[2].c'; '(the
    whole text)' for the root."""
    if not path: return "(the whole text)"
    text = ""
    for element in path:
        if isinstance(element, int): text += "[%i]" % element
        else: text += ("." if text else "") + key_text(element)
    return text


def checked(tree, option, path=()):
    """
    RETURN: object, 'tree' as HWUCON can hold it -- under the options given:
            a key renamed ('option.key_db'), a control character dropped or
            kept ('option.control').
    RAISES: Refused, at the first key or string HWUCON cannot hold.
    """
    if isinstance(tree, Relation): return tree
    if isinstance(tree, dict):
        result = Obj()
        if isinstance(tree, Obj):
            result.tail_list = tree.tail_list
        for key, value in tree.items():
            new_key = option.key_db.get(key, key)
            if new_key in UNWRITABLE_KEY_SET or new_key in result:
                raise Refused(
                    "%s: %s" % (path_text(path + (key,)),
                                "the key %s is stated twice after renaming"
                                % key_text(new_key) if new_key in result else
                                "no HWUCON text states the empty key"),
                    "'--key %s=<name>' writes it under another name" % key)
            result[new_key] = checked(value, option, path + (key,))
            if isinstance(tree, Obj) and key in tree.note_db:
                result.note_db[new_key] = tree.note_db[key]
        return result
    if isinstance(tree, list):
        result = [checked(item, option, path + (i,))
                  for i, item in enumerate(tree)]
        if not isinstance(tree, Table): return result
        head = Obj((key, None) for key in tree.column_list)
        return Table(result, checked(head, option, path))
    if isinstance(tree, str):
        control = sorted(set(c for c in tree if _control_f(c)))
        if "\r" in control and option.control != "drop":
            raise Refused(
                "%s: the string holds a carriage return (U+000D), a line end "
                "in a HWUCON text (README H-67): no string keeps it"
                % path_text(path),
                "'--control=drop' leaves it out")
        if control and option.control is None:
            raise Refused(
                "%s: the string holds the control character U+%04X, which "
                "HWUCON spells by no escape" % (path_text(path),
                                                ord(control[0])),
                "'--control=drop' leaves such characters out, "
                "'--control=keep' writes them as they are")
        if control and option.control == "drop":
            return "".join(c for c in tree if not _control_f(c))
    return tree


def _control_f(c):
    """RETURN: bool, 'c' is a control character other than tab and line
    feed, the two HWUCON has escapes for."""
    return (ord(c) < 0x20 and c not in "\t\n") or 0x7F <= ord(c) <= 0x9F


# ---------------------------------------------------------------- the writing

def key_text(key):
    """RETURN: str, the key as a HWUCON text states it: bare where it is a
    plain name, else in double quotes ('given', 'include' and 'variants' in quotes
    are keys like any other)."""
    if _BARE_KEY_RE.match(key) and key not in ("given", "include", "variants"):
        return key
    return string_text(key)


def string_text(text):
    """RETURN: str, the string in double quotes, with HWUCON's four
    escapes."""
    return '"%s"' % text.replace("\\", "\\\\").replace('"', '\\"') \
                        .replace("\n", "\\n").replace("\t", "\\t")


def scalar_text(value):
    """RETURN: str, the scalar as HWUCON states it."""
    if isinstance(value, Relation): return value.text
    if value is None:  return "null"
    if value is True:  return "true"
    if value is False: return "false"
    if isinstance(value, str): return string_text(value)
    return repr(value)


def _inline(value):
    """RETURN: str, the value on one line; None where it holds a note or a
    relation that wants a line of its own, or is no fit for one line."""
    if isinstance(value, dict):
        if isinstance(value, Obj) and (value.tail_list or any(
                note.lead_list or note.trail for note in value.note_db.values())):
            return None
        if not value: return "{}"
        part_list = []
        for key, member in value.items():
            text = _inline(member)
            if text is None or isinstance(member, dict) and member:
                return None
            part_list.append("%s: %s" % (key_text(key), text))
        return "{ %s }" % ", ".join(part_list)
    if isinstance(value, list):
        part_list = [_inline(item) for item in value]
        if None in part_list: return None
        return "[%s]" % ", ".join(part_list)
    return scalar_text(value)


def written(tree, fold_f=True, width=LINE_WIDTH):
    """RETURN: str, the HWUCON text stating 'tree' (an object): one entry a
    line, objects in braces, four blanks a level; the notes of every Obj
    where they stood. It ends with a line feed, or is empty.

    'fold_f': elements of one kind are written as a folded table, where
    '_table_of' finds one whose rows take 'width' columns at most (None: any).
    """
    line_list = []
    _write_body(tree, "", line_list, width if fold_f else -1)
    return "".join(line + "\n" for line in line_list)


def _write_body(tree, lead, line_list, width):
    """RETURN: None. The entries of the object 'tree' appended to
    'line_list', each line beginning with 'lead'. 'width': what a row of a
    folded table may take; None, any; -1, nothing is folded."""
    def write(key, value):
        """RETURN: None. The entry, as a folded table or as it is."""
        table = _table_of(key_text(key), value, lead, width)
        if table is not None: line_list.extend(table)
        else: _write_value(lead + key_text(key), value, lead, line_list,
                           width, entry_f=True)
    _write_noted(tree, lead, line_list, write)


def _write_noted(tree, lead, line_list, write):
    """RETURN: None. Every entry of the object 'tree' appended to 'line_list'
    by 'write(key, value)', its notes around it."""
    note_db = getattr(tree, "note_db", {})
    for key, value in tree.items():
        note = note_db.get(key) or Note()
        if note.blank_f and line_list: line_list.append("")
        line_list.extend(lead + comment for comment in note.lead_list)
        begin = len(line_list)
        write(key, value)
        if note.trail: line_list[begin] += "    " + note.trail
    line_list.extend(lead + comment for comment in getattr(tree, "tail_list", ()))


def _write_value(head, value, lead, line_list, width, entry_f):
    """RETURN: None. 'value' appended to 'line_list' behind 'head' -- a key
    ('entry_f': it is bound by ':' or a brace) or the lead of a list item."""
    bind  = ": " if entry_f else ""
    brace = " " if entry_f else ""
    text  = None if width != -1 and _holds_table_f(value) else _inline(value)
    if text is not None and len(head + bind + text) <= LINE_WIDTH \
       or not isinstance(value, (dict, list)):
        if isinstance(value, dict) and entry_f: line_list.append(head + " " + text)
        else:                                   line_list.append(head + bind + text)
    elif isinstance(value, dict):
        line_list.append(head + brace + "{")
        _write_body(value, lead + "    ", line_list, width)
        line_list.append(lead + "}")
    else:
        line_list.append(head + bind + "[")
        for item in value:
            _write_value(lead + "    ", item, lead + "    ", line_list, width,
                         entry_f=False)
        line_list.append(lead + "]")


# ---------------------------------------------------------- the folded table

def _holds_table_f(value):
    """RETURN: True, an entry inside 'value' can be written as a folded table,
    so that 'value' is not written on one line; False, none can."""
    if isinstance(value, dict):
        return any(_column_list_of(member) is not None or _holds_table_f(member)
                   for member in value.values())
    return isinstance(value, list) and any(_holds_table_f(x) for x in value)


def _column_list_of(value):
    """
    RETURN: list[str], the keys that the elements of 'value' share, in the
                       order the first states them: they are of one kind, and
                       'value' can be written as a folded table.
            None, it cannot.

    OF ONE KIND: two elements or more, every one an object of two members or
    more, all with the SAME keys -- one that is missing is never filled with
    'null', for absent and null are different trees; no member an object; no
    comment inside an element, for it would lose its place. A 'Table' has
    said so itself.
    """
    if isinstance(value, Table): return value.column_list
    row_list = list(value.values()) if isinstance(value, dict) else \
               value if isinstance(value, list) else []
    if len(row_list) < 2 or not all(isinstance(row, dict) for row in row_list):
        return None
    result = list(row_list[0])
    if len(result) < 2: return None
    #  A RELATION READS WHAT STANDS BEFORE IT: where a row holds one, no cell
    #  changes its place.
    fixed_f = any(isinstance(cell, Relation) for row in row_list
                  for cell in row.values())
    for row in row_list:
        if row.keys() != row_list[0].keys():               return None
        if fixed_f and list(row) != result:                return None
        if any(isinstance(cell, dict) for cell in row.values()): return None
        if _noted_f(row):                                  return None
    return result


def _noted_f(row):
    """RETURN: bool, a comment or a blank line stands inside the object."""
    return isinstance(row, Obj) and bool(
        row.tail_list or any(note.lead_list or note.trail or note.blank_f
                             for note in row.note_db.values()))


def _table_of(key, value, lead, width):
    """
    RETURN: list[str], the lines of the entry 'key' as a folded table: its
                       columns behind the key, a row a line, the cells of a
                       column below each other where that fits.
            None, 'value' is not written so: its elements are not of one kind
                  ('_column_list_of'), or a row takes more than 'width'.
    """
    column_list = None if width == -1 else _column_list_of(value)
    if column_list is None: return None
    named_f  = isinstance(value, dict)
    row_db   = value if named_f else dict(enumerate(value))
    cell_db  = {name: [_inline(row[column]) for column in column_list]
                for name, row in row_db.items()}
    if any(None in cell_list for cell_list in cell_db.values()): return None
    head_db  = {name: (key_text(name) + ": " if named_f else "")
                for name in row_db}
    inner    = lead + "    "
    if isinstance(value, Table): width = None

    def row_text(name, head_width, width_list):
        """RETURN: str, the row 'name', its cells at least as wide as said."""
        part_list = [cell + ("," if i < len(column_list) - 1 else "")
                     for i, cell in enumerate(cell_db[name])]
        return "%s%s[ %s ]" % (inner, head_db[name].ljust(head_width), " ".join(
            part.ljust(n) for part, n in zip(part_list, width_list)))

    aligned = [max((len(cell_db[name][i]) + (i < len(column_list) - 1)
                    for name in row_db), default=0)
               for i in range(len(column_list))]
    text_db = {}
    for head_width, width_list in (
            (max(map(len, head_db.values()), default=0), aligned),
            (0, [0] * len(column_list))):
        text_db = {name: row_text(name, head_width, width_list)
                   for name in row_db}
        longest = max(map(len, text_db.values()), default=0)
        if longest <= (LINE_WIDTH if width is None else width): break
    else:
        if width is not None: return None
    result = ["%s%s [ %s ]%s" % (lead, key,
                                 ", ".join(map(key_text, column_list)),
                                 " {" if named_f else ": [")]
    _write_noted(value if named_f else row_db, inner, result,
                 lambda name, _: result.append(text_db[name]))
    return result + [lead + ("}" if named_f else "]")]
