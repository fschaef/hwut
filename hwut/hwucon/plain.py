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
______________________________________________________________________________
"""
import re
from   dataclasses import dataclass, field

from   hwut.auxiliary import hwut_hocon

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
    LF -- and a byte order mark dropped ('hwut_hocon.source_lines')."""
    return hwut_hocon.source_lines(text)


def cooked(text, file, variant_set=None, seen=None, triggered=None):
    """
    RETURN: [0] Obj, the cooked tree of the HWUCON 'text'; None where the
                text has a fault.
            [1] list[str], every fault, 'file:line:column: KIND: message';
                empty on a clean text.

    'variant_set', 'seen' and 'triggered' as 'hwut_hocon.parse'.
    RAISES: ValueError, as 'hwut_hocon.parse'.
    """
    document, fault_list = hwut_hocon.parse(source_lines(text), file,
                                            variant_set, seen,
                                            triggered=triggered)
    if fault_list: return None, [str(fault) for fault in fault_list]
    return _plain(document), []


def _plain(node):
    """RETURN: object, the node as plain data; a 'given' block is no part
    of it."""
    if isinstance(node, hwut_hocon.ObjectNode):
        return Obj((entry.key, _plain(entry.node)) for entry in node.entry_list)
    if isinstance(node, hwut_hocon.ListNode):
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
    """RETURN: bool, the two plain trees hold the same: key for key in the
    same order, item for item, every scalar of the same type and value
    (True is not 1, 1 is not 1.0)."""
    if isinstance(a, dict) and isinstance(b, dict):
        return list(a) == list(b) and all(same(a[k], b[k]) for k in a)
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
        return [checked(item, option, path + (i,))
                for i, item in enumerate(tree)]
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


def written(tree):
    """RETURN: str, the HWUCON text stating 'tree' (an object): one entry a
    line, objects in braces, four blanks a level; the notes of every Obj
    where they stood. It ends with a line feed, or is empty."""
    line_list = []
    _write_body(tree, "", line_list)
    return "".join(line + "\n" for line in line_list)


def _write_body(tree, lead, line_list):
    """RETURN: None. The entries of the object 'tree' appended to
    'line_list', each line beginning with 'lead'."""
    note_db = getattr(tree, "note_db", {})
    for key, value in tree.items():
        note = note_db.get(key) or Note()
        if note.blank_f and line_list: line_list.append("")
        line_list.extend(lead + comment for comment in note.lead_list)
        begin = len(line_list)
        _write_value(lead + key_text(key), value, lead, line_list, entry_f=True)
        if note.trail: line_list[begin] += "    " + note.trail
    line_list.extend(lead + comment for comment in getattr(tree, "tail_list", ()))


def _write_value(head, value, lead, line_list, entry_f):
    """RETURN: None. 'value' appended to 'line_list' behind 'head' -- a key
    ('entry_f': it is bound by ':' or a brace) or the lead of a list item."""
    bind  = ": " if entry_f else ""
    brace = " " if entry_f else ""
    text  = _inline(value)
    if text is not None and len(head + bind + text) <= LINE_WIDTH \
       or not isinstance(value, (dict, list)):
        if isinstance(value, dict) and entry_f: line_list.append(head + " " + text)
        else:                                   line_list.append(head + bind + text)
    elif isinstance(value, dict):
        line_list.append(head + brace + "{")
        _write_body(value, lead + "    ", line_list)
        line_list.append(lead + "}")
    else:
        line_list.append(head + bind + "[")
        for item in value:
            _write_value(lead + "    ", item, lead + "    ", line_list,
                         entry_f=False)
        line_list.append(lead + "]")
