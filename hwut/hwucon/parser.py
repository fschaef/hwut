"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: Parse the HOCON subset of the specification language into the
         ANNOTATED TREE: every key, every value and every block carries its
         file-relative position.

hwut READS ITS OWN CONFIGURATION WITH IT, and it is OFFERED to test
authors (ruled 2026-12-14): it stands in 'hwucon', which imports nothing of
hwut (intend/67), below every layer that reads a conf -- exploration, the
bookkeeper's revision -- and the
Python port of the test-writing support reaches it by its PACKAGE NAME
('support/test_writing/python/hwucon.py'), never by a path. Every
supported language is given a parser that behaves the same way. It
depends on nothing but the standard library, and names no engine type.

THE SUBSET: nested objects, lists, numbers, booleans ('true', 'false'),
nothing ('null'), '#' and '//' comments, ':' before a value, a brace
directly after a key. A dot in a bare key is a PATH -- 'a.b: 1' states the
member 'b' of 'a'; a key in quotes is one key, dots and all ('"test-gen.c"').
A FOLDED TABLE, 't [ a, b ] { r: [ 1, 2 ] }', reads as the objects written
out in full (README H-85): its cells go through '_parse_entry', or no
variant would reach them.
The grammar stands in 'hwut/hwucon/grammar.txt'; the rulings of 2026-12-19
(intend/61 o-10) retired '=', 'yes', 'no' and the other spellings of
nothing.

A STRING VALUE IS WRITTEN IN DOUBLE QUOTES. Real HOCON admits the unquoted
string and pays for it: an unquoted value runs to the end of the line, so a
comment marker ends a value, two entries cannot share a line without
ambiguity, and 'yes' is a boolean while 'yes please' is a string. The quotes
are no burden once one is used to them, and they say plainly where a value
begins and ends.

A TEXT OF SEVERAL LINES IS WRITTEN IN TRIPLE QUOTES (ruled, Frank-Rene,
2026-10-11): from three double quotes to the next three, as written -- no
escape is resolved -- and laid out as a docstring is: the common
indentation removed, blank lines at its beginning and end dropped.

REFUSED BY NAME, each with a fault: 'include' bare, substitutions '${...}'
and '+='. The first two would let a specification refer outside its file.
'"include"' in quotes is a key like any other.

The parser accumulates faults and recovers at the next line -- or at the
brace that closes, on the fault's line, the object it stands in; it never
raises. It KEEPS ITS OWN STACK (ruled 2026-12-20): nesting is bounded by
memory, not by Python's recursion limit ('_driven'). Every line end is
one, a byte order mark is no part of the text, a file is read as its mark
says, and 'parse' takes a text, bytes or a stream. A text declares its
VARIANTS ('variants [ @OS [ WINDOWS, LINUX ] ]'); the caller names the
variants it reads for, and an object's '@OS.WINDOWS { }' then applies to it
-- no section reaches the tree ('parse', README section 16). The annotated
tree lives between this parser and the validator and nowhere else.
______________________________________________________________________________
"""
import re

from inspect     import cleandoc
from dataclasses import dataclass, field
from enum        import Enum, auto


class E_ParseFault(Enum):
    SYNTAX  = auto()    # the text does not parse
    REFUSED = auto()    # a construct that does not exist here, by name
    READING = auto()    # what the caller asked the text to be read for
                        # cannot be: a fault of the call, at no place


@dataclass(frozen=True, slots=True)
class Position:
    """One place in one file; 1-based, as an editor counts."""
    line:   int
    column: int

    def __str__(self):
        """RETURN: str, 'line:column'."""
        return "%d:%d" % (self.line, self.column)


@dataclass(frozen=True, slots=True)
class FormedPosition(Position):
    """The place of a key whose value was MADE from other keys, with the
    form as written ('$"{root}/log"', '!"{base} + 0x10"'): what
    '--provenance' adds beside the final value (intend/61 o-4)."""
    form: str = ""


def path_written(entry):
    """
    RETURN: str,  the path a bare key with a dot was written as, where
                  'entry' and the first member of the object it holds were
                  made by one such key ('test-gen.c { }' reads the member
                  'c' of 'test-gen'): 'test-gen.c'. A receiver that
                  expected ONE key there says so with it.
            None, the entry was written as itself.
    """
    node = entry.node
    if not isinstance(node, ObjectNode) or not node.entry_list: return None
    first = node.entry_list[0]
    if first.key_position != entry.key_position: return None
    return "%s.%s" % (entry.key, path_written(first) or first.key)


def key_text(key):
    """
    RETURN: str, 'key' as a text writes it to read back as that one key:
            bare where HOCON's unquoted text holds it and no dot parts it
            into a path, else in double quotes with a string's escapes.
            'title' -> title, 'test-a.py' -> "test-a.py", 'c++' -> "c++".
    """
    if key and key == _bare_key(key, 0) and key[0] not in " \t" \
       and "." not in key \
       and not all(c in _OPERATOR_CHARACTER_SET for c in key) \
       and key not in ("include", "given"):
        return key
    return '"%s"' % (key.replace("\\", "\\\\").replace('"', '\\"')
                        .replace("\n", "\\n").replace("\t", "\\t"))


def key_place(entry):
    """
    RETURN: FormedPosition, the key's place with the form as written,
                            where the entry's value was made from other
                            keys.
            Position,       the key's place, else.
    """
    form = getattr(entry.node, "form", None)
    if form is None: return entry.key_position
    return FormedPosition(entry.key_position.line,
                          entry.key_position.column, form)


@dataclass(frozen=True, slots=True)
class ParseFault:
    """One fault of the parse, where it stands and what it is. The engine
    converts it into its own fault record; this module knows nothing of
    that record."""
    kind:     E_ParseFault
    file:     str
    position: Position            # None: a fault of the reading, at no place
    message:  str

    def __str__(self):
        """RETURN: str, 'file:line:column: KIND: message'; 'file: KIND:
        message' for a fault that has no place."""
        if self.position is None:
            return "%s: %s: %s" % (self.file, self.kind.name, self.message)
        return "%s:%s: %s: %s" % (self.file, self.position,
                                  self.kind.name, self.message)


class _FaultList(list):
    """The faults of one reading, with room for 'capacity' of them (None:
    for all). Where it is full, 'full_f' is set and nothing more is taken:
    the reading stops there."""
    def __init__(self, capacity=None):
        super().__init__()
        self.capacity = None if capacity is None else max(1, capacity)
        self.full_f   = False

    def append(self, fault):
        """RETURN: None. 'fault' is taken while there is room."""
        if self.full_f: return
        super().append(fault)
        if self.capacity is not None and len(self) >= self.capacity:
            self.full_f = True


@dataclass(frozen=True, slots=True)
class _SourceLine:
    """One line as the parser reads it, tied to where it stands on disk.
    'column_offset' counts what was removed before 'text' begins."""
    text:          str
    line:          int
    column_offset: int

_BOOL_DB  = {"true": True, "false": False}

#  WORDS THAT ARE NO VALUE ANY MORE (intend/61 o-10, ruled 2026-12-19):
#  'yes' and 'no' -- the Norway problem -- and the other spellings of
#  nothing. Each is refused with its remedy.
_RETIRED_DB = {"yes": "true", "no": "false",
               "nil": "null", "none": "null", "nihil": "null"}

#  The spellings of NOTHING. A key bound to one of these carries the NULL
#  value -- a ScalarNode whose value is 'None'. An empty value ('a =' and
#  the line's end) is the same thing. What null MEANS is each key's own
#  affair; the validator decides, not the parser.
_NULL_SET = ("null",)

#  THE NUMBER, in every radix, with '_' admitted anywhere between digits
#  as a visual helper and carried by none of them into the value.
#
#      decimal   +7e212   -0.12   1_000   .5   6.02e23
#      hex       0xDEAD_BEEF
#      binary    0b0111_11_01
#      octal     0o3124
#      roman     0rIV
#
#  A sign may stand apart from its digits ('- 0.12'); the two are joined
#  where nothing but blanks lies between them.
_SIGN_SET = ("+", "-")

_DECIMAL_RE = re.compile(r"""[-+]?
    (?: [0-9](?:_?[0-9])*             (?: \. (?:[0-9](?:_?[0-9])*)? )?
      | \.[0-9](?:_?[0-9])* )
    (?: [eE][-+]?[0-9](?:_?[0-9])* )? $""", re.X)

_RADIX_DB = {"0x": 16, "0X": 16, "0b": 2, "0B": 2, "0o": 8, "0O": 8}
_RADIX_DIGIT_DB = {16: "0123456789abcdefABCDEF",
                    2: "01",
                    8: "01234567"}

_ROMAN_RE    = re.compile(r"M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})"
                          r"(IX|IV|V?I{0,3})$")
_ROMAN_VALUE_DB = {"I": 1, "V": 5, "X": 10, "L": 50,
                   "C": 100, "D": 500, "M": 1000}


#  Returned where a bare token is none of the above: an unquoted string.
_NOT_A_TOKEN = object()

#  A TOKEN -- a key, or a bare value -- runs to the first character that
#  binds, opens, closes or separates. Blanks end it too: a bare value is a
#  boolean, a number or a spelling of nothing, and a string carries quotes
#  (R-49). Matching the whole run in one step is what makes the scan
#  cheap. A BLANK IS ' ' OR TAB, as the grammar says: Python's '\s' took
#  a no-break space or a form feed for one and named no value at all
#  ("found ''", "after a value" with none read; measured 2026-12-20).
#
#  A CHARACTER THAT LOOKS LIKE A BLANK, OR LIKE NOTHING, IS NONE OF THEM
#  (README H-83, ruled 2026-12-22): it ends a token, a key as well as a
#  value, and is a fault where it stands. ONE FIXED LIST, the same in every
#  parser, never the 'isspace' of a language: they differ. U+0000 is not in
#  it, for no text of C or bash can hold it; U+200C and U+200D are not, for
#  Persian and Indic words are spelt with them. MEASURED before: 'c<U+00A0>:
#  1' bound a key 'c<U+00A0>' and said nothing.
FOREIGN_RANGE_LIST = (
    (0x0001, 0x0008), (0x000B, 0x000C), (0x000E, 0x001F), (0x007F, 0x00A0),
    (0x00AD, 0x00AD), (0x061C, 0x061C), (0x1680, 0x1680), (0x2000, 0x200B),
    (0x200E, 0x200F), (0x2028, 0x202F), (0x205F, 0x2060), (0x2066, 0x2069),
    (0x3000, 0x3000), (0xFEFF, 0xFEFF))
_FOREIGN_SET = frozenset(chr(code) for first, last in FOREIGN_RANGE_LIST
                         for code in range(first, last + 1))
_TOKEN_RE = re.compile(r'[^ \t{}\[\]=,:"#%s]*'
                       % "".join("%s-%s" % (chr(first), chr(last))
                                 for first, last in FOREIGN_RANGE_LIST))

#  A BARE KEY FOLLOWS HOCON'S UNQUOTED TEXT (intend/61 o-10, ruled
#  2026-12-19): none of these characters, no '//', no line end; a blank
#  INSIDE it is part of the key ('a b c: 1' is the key "a b c"), a blank
#  at its ends is not.
_KEY_STOP_SET = frozenset('$"{}[]:=,+#`^?!@*&\\')
_KEY_END_SET  = _KEY_STOP_SET | _FOREIGN_SET

#  A string with no backslash in it -- the common case -- is taken whole.
_QUOTED_PLAIN_RE = re.compile(r'([^"\\\n]*)"')

_ESCAPE_DB = {"n": "\n", "t": "\t", '"': '"', "\\": "\\"}

#  EVERY INTEGER IS 64-BIT SIGNED, in every port (intend/61, 2026-12-18).
#  A decimal literal is a VALUE and must lie in the range; a hexadecimal,
#  binary or octal literal is a 64-BIT PATTERN read in two's complement:
#  0xFFFF_FFFF_FFFF_FFFF is -1. A float beyond the range of a double is a
#  fault, never 'inf'.
INT64_MIN   = -(1 << 63)
INT64_MAX   = (1 << 63) - 1
_UINT64_TOP = 1 << 64

#  WHAT IS NO KEY: a bare token made of operator signs alone, or a
#  delimiter where a key stands. Named as what it is, not as a key.
_OPERATOR_CHARACTER_SET = frozenset("+-*/!%&|^~<>=")
_DELIMITER_CHARACTER_SET = frozenset(",:;[]{}()")

#  VARIANTS (ruled 2026-12-20, README section 16): '@' and a path of
#  names opens a section -- '@OS.WINDOWS' -- which applies where the caller
#  reads for that variant. A name of a declaration is capitals, digits and
#  '_' ('10' is a name, not a number).
_SECTION_PATH_RE   = re.compile(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*")
_VARIANT_NAME_RE   = re.compile(r"[A-Za-z0-9_]+")
_VARIANT_WRITTEN_RE = re.compile(r"[A-Z0-9_]+")
_HANDED_NAME_RE    = re.compile(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+")
_GIVEN             = object()   # in a path: the object's 'given' block
_FAULTY            = object()   # a declared name refused: its '[' too
_TRIPLE_QUOTE = '"' * 3
_BYTE_ORDER_MARK = "\ufeff"
_LINE_END_RE     = re.compile(r"\r\n|\r|\n")




@dataclass(frozen=True, slots=True)
class ScalarNode:
    """One scalar value: str, int, float or bool -- the FINAL value.
    'form' is the text as written where the value was made from other
    keys ('$"..."', '$\"\"\"...\"\"\"', '!{ ... }'); None for a value
    written as it is."""
    value:    object
    position: Position
    form:     object = None


@dataclass(frozen=True, slots=True)
class ListNode:
    """One list of nodes. 'form' is the text as written where the list was
    made from other keys ('~[...]'); None for a list written as it is."""
    item_list: tuple
    position:  Position
    form:      object = None


@dataclass(frozen=True, slots=True)
class Entry:
    """One key with its value inside an object."""
    key:          str
    key_position: Position
    node:         object


@dataclass(slots=True)
class ObjectNode:
    """One object: ordered entries, duplicate keys refused at parse.
    'given' is the object of its 'given { }' block (intend/61 o-7):
    keys that templates and expressions below may name, and that are
    no entries -- no consumer meets them. None, the object states none."""
    position:   Position
    entry_list: list = field(default_factory=list)
    given:      object = None
    #  THE VARIANTS DECLARED, the document's alone and handed on by
    #  'givens': a tuple of paths without '@' -- 'OS', 'OS.WINDOWS' --
    #  in the order declared; None, none.
    variants:   object = None
    #  THE INDEX OF 'entry_list', key -> first position, brought up to date
    #  on every 'get': the parse asks for every key it reads, and a scan
    #  of the list made the parse quadratic -- 10 000 entries 1.5 s,
    #  100 000 beyond a minute (measured 2026-12-20).
    _index_db:  dict = field(default_factory=dict, repr=False, compare=False)
    _indexed_n: int  = field(default=0, repr=False, compare=False)

    def get(self, key):
        """
        RETURN: Entry, the entry named 'key'.
                None,  no such entry.
        """
        entry_list = self.entry_list
        n          = len(entry_list)
        if self._indexed_n > n:
            self._index_db.clear()
            self._indexed_n = 0
        for i in range(self._indexed_n, n):
            self._index_db.setdefault(entry_list[i].key, i)
        self._indexed_n = n
        i = self._index_db.get(key)
        if i is None: return None
        if entry_list[i].key == key: return entry_list[i]
        #  AN ENTRY REPLACED IN PLACE behind the index (the parser only
        #  appends; nothing else writes the list): built anew, asked again.
        self._index_db.clear()
        self._indexed_n = 0
        return self.get(key)

    def keys(self):
        """RETURN: list[str], the keys in written order."""
        return [entry.key for entry in self.entry_list]


class _Cursor:
    """Walks a list of SourceLines character by character; every position
    it reports is file-relative through the lines' offsets.

    The current line's text is held in a slot: every 'peek' would otherwise
    index the line list and the dataclass to reach the same string.
    """
    __slots__ = ("line_list", "line_n", "i_line", "i_col", "text",
                 "var", "seen", "triggered", "discard", "declared",
                 "declared_f", "own_declared", "section_stack", "path_db",
                 "general_kind", "pending", "mute", "self_value",
                 "foreign_line")

    def __init__(self, line_list, var=None, seen=None, triggered=None,
                 declared=None):
        """RETURN: _Cursor at the first character. 'var' is the
        '_Variation' of the parse, None where no variant is handed in;
        'seen' and 'triggered' sets that collect the variants the text
        holds sections for, and those of 'var' that applied, or None;
        'declared' the variants declared by the symbol tables handed in."""
        self.line_list     = line_list
        self.line_n        = len(line_list)
        self.i_line        = 0
        self.i_col         = 0
        self.text          = line_list[0].text if line_list else ""
        self.var           = var
        self.seen          = seen
        self.triggered     = triggered
        self.discard       = 0      # > 0: a statement read into nothing
        #  variant path -> None, in the order declared: by the tables
        #  handed in, then by the text's own 'variants [ ... ]'.
        self.declared      = dict.fromkeys(declared or ())
        self.declared_f    = False  # the text declared its own
        self.own_declared  = set()  # what the text's own declaration names
        #  (object path, key) -> True for an object, False for a value: what
        #  the objects state GENERALLY -- what a variant may adapt (H-73).
        self.general_kind  = {}
        #  Every key a section states, to be checked against 'general_kind'
        #  when the text is read: (object path, key, object_f, position).
        self.pending       = []
        self.mute          = 0      # > 0: a section's text read a second time
        #  (key, node): the general value of the key a section's entry is
        #  read for, where it is read in its place ('_overridden'); None.
        self.self_value    = None
        #  The line whose foreign character the entry read has named: it
        #  names the first of a line, no further one (H-83); -1, none.
        self.foreign_line  = -1
        #  THE SECTIONS AROUND THE PLACE READ, outermost first: (path,
        #  applies) -- a section applies where all around it apply.
        self.section_stack = []
        #  (parent path, name) -> path: AN OBJECT'S PATH IS A NUMBER, given
        #  on its first meeting and kept by the variation for the second
        #  reading. A tuple per path made depth quadratic.
        self.path_db       = {} if var is None else var.path_db

    def child(self, path, name):
        """RETURN: int, the path of member 'name' (a key, a list index or
        '_GIVEN') of the object at 'path'."""
        path_db = self.path_db
        return path_db.setdefault((path, name), len(path_db) + 1)

    def saved(self):
        """RETURN: tuple, the cursor's place, for 'restore'."""
        return (self.i_line, self.i_col, self.text)

    def restore(self, place):
        """RETURN: None. The cursor stands at 'place' (from 'saved', or a
        (line index, column index) pair)."""
        self.i_line, self.i_col = place[0], place[1]
        self.text = (self.line_list[self.i_line].text
                     if self.i_line < self.line_n else "")

    def at_end(self):
        """RETURN: bool, no character remains."""
        return self.i_line >= self.line_n

    def peek(self, ahead=0):
        """
        RETURN: str,  the character 'ahead' places from here, on this line.
                '\\n', at this line's end.
                '',   beyond the last line.
        """
        if self.i_line >= self.line_n: return ""
        i = self.i_col + ahead
        text = self.text
        return text[i] if i < len(text) else "\n"

    def advance(self):
        """RETURN: None. Steps one character; line ends step to the next
        line."""
        if self.i_line >= self.line_n:       return
        if self.i_col < len(self.text):      self.i_col += 1
        else:                                self.skip_line()

    def skip(self, n):
        """RETURN: None. Steps 'n' characters WITHIN the current line; the
        caller has already seen that they are there."""
        self.i_col += n

    def skip_unquoted(self):
        """RETURN: None. Steps over the rest of a bare value that is no
        value -- to the ',', the closer, the comment or the line's end
        that ends what HOCON would read as ONE unquoted string. 'a: xx 1'
        and the item '[1 zz]' so say one fault, not two (2026-12-20)."""
        text, k, depth = self.text, self.i_col, 0
        while k < len(text):
            c = text[k]
            if c == '"':
                k += 1
                while k < len(text) and text[k] != '"':
                    k += 2 if text[k] == "\\" else 1
                k += 1
                continue
            if c == "#" or text.startswith("//", k): break
            if c in "{[": depth += 1
            elif c in "}]":
                if depth == 0: break
                depth -= 1
            elif c == "," and depth == 0: break
            k += 1
        self.i_col = min(k, len(text))

    def skip_entry(self, closer_set="}"):
        """RETURN: None. Steps over what is left of a faulty entry or value:
        to the beginning of the next line -- or, where it stands on this
        line, to the closer of 'closer_set' that closes what was open
        before the fault, outside a string. A fault in 'a { c++: 1 }' so
        leaves the brace to the object it closes, and no 'unterminated
        object' follows a fault that is not one (reported 2026-12-20).
        An entry stops at '}' alone, which a body always takes; a value
        at ']' too, which its list takes."""
        text, k, depth = self.text, self.i_col, 0
        while k < len(text):
            c = text[k]
            if c == '"':
                k += 1
                while k < len(text) and text[k] != '"':
                    k += 2 if text[k] == "\\" else 1
                k += 1
                continue
            if c == "#" or text.startswith("//", k): break
            if c in "{[":
                depth += 1
            elif c in "}]":
                if depth == 0 and c in closer_set:
                    self.i_col = k
                    return
                depth -= 1
            k += 1
        self.skip_line()

    def skip_line(self):
        """RETURN: None. Steps to the beginning of the next line."""
        self.i_line += 1
        self.i_col   = 0
        self.text    = (self.line_list[self.i_line].text
                        if self.i_line < self.line_n else "")

    def position(self):
        """RETURN: Position, file-relative, of the character at the
        cursor."""
        if self.i_line >= self.line_n:
            if not self.line_list: return Position(1, 1)
            last = self.line_list[-1]
            return Position(last.line,
                            last.column_offset + len(last.text) + 1)
        line = self.line_list[self.i_line]
        return Position(line.line, line.column_offset + self.i_col + 1)


def parse(source, file, variant_set=None, seen=None, given=None,
          triggered=None, fault_max=None):
    """
    RETURN: [0] ObjectNode, the document -- every entry of the outermost
                            level; EMPTY where the reading did not reach
                            the text's end: bytes that are no text, a
                            reading that cannot be, 'fault_max' reached.
            [1] list[Fault], every fault found; empty on a clean parse.
    NOTHING IS RAISED for what a text or a reading holds (ruled
    2026-12-29): a fault is a value, and the caller looks at the list. A
    mistake of the PROGRAM raises -- TypeError, 'source' is no text, no
    bytes and no stream.

    A READING THAT CANNOT BE is one fault of the kind READING, at no place
    ('rig.conf: READING: ...'): 'variant_set' names no variant, two of one
    namespace, or one that neither the text nor a symbol table handed in
    declares.

    'fault_max' IS THE ROOM FOR FAULTS (ruled 2026-12-29: "optional to
    early abort"): None, every fault is collected; N, the reading stops at
    the N-th and the document is empty -- 1, and anything below it, stops
    at the first.

    'source' IS WHAT IS READ (ruled 2026-12-23, README H-67, H-84):

        str      the text
        bytes    read as their first bytes say: UTF-16 behind FF FE or
                 FE FF, else UTF-8, with or without its mark
        a stream an object with 'read()': read from where it stands to its
                 end and not closed; what it gives is a str or bytes

    The mark is no part of the text; every line end is one -- CR LF, CR,
    LF; lines and columns count from 1. BYTES THAT ARE NO TEXT are one
    fault, at the first byte that does not fit, and the document is empty.
    A stream that cannot be read raises what it raises: no fault.
    'file' names the file for faults; nothing is opened by it.

    The four that follow are THE READING: what the text is read for, and
    what came of it.

    'variant_set' names the VARIANTS the caller reads the text for (ruled
    2026-12-20, README section 16): paths without '@', at most one per
    namespace -- {"OS.WINDOWS", "TRANSPORT.TCP"}. A section applies where
    its variant is named and every section around it applies; the tree
    shows the result, never a section. None or empty: no section applies.
    A text that declares nothing reads as it stands, whatever is named.
    'seen', a set, collects every variant the text holds a section for;
    'triggered', a set, every variant of 'variant_set' whose section
    applied somewhere -- the caller warns about the rest, where that means
    something to him.

    'given' HANDS IN SYMBOL TABLES (ruled 2026-12-20, README H-75): an
    ObjectNode -- the givens of another text ('givens'), which carry its
    declaration of variants, or one made of plain values ('symbol_table')
    -- a dict of plain values, or a list of these, the first looked at
    first. Templates and expressions name their keys as keys stated
    before the text; a key of the text itself, at any level, stands
    before them. They are no part of the tree.
    """
    line_list, fault = _lines_of(source, file)
    if fault is not None:
        return ObjectNode(Position(1, 1)), [fault]
    document, fault_list = _parse_lines(line_list, file, variant_set, seen,
                                        given, triggered, fault_max)
    room = None if fault_max is None else max(1, fault_max)
    if room is not None and len(fault_list) >= room \
       or any(fault.kind is E_ParseFault.READING for fault in fault_list):
        return ObjectNode(Position(1, 1)), list(fault_list[:room])
    return document, list(fault_list)


def _lines_of(source, file):
    """RETURN: [0] list[_SourceLine], the lines of 'source'; None where its
                bytes are no text.
            [1] ParseFault, that fault; None where the lines stand.
    Raises TypeError where 'source' is no text, no bytes and no stream."""
    if hasattr(source, "read"): source = source.read()
    if isinstance(source, (bytes, bytearray, memoryview)):
        data = bytes(source)
        try:
            source = _decoded(data)
        except UnicodeDecodeError as error:
            return None, _no_text_fault(data, error, file)
    if not isinstance(source, str):
        raise TypeError("'parse' reads a text, bytes or a stream; it was "
                        "handed %s" % type(source).__name__)
    return _source_lines(source), None


def _no_text_fault(data, error, file):
    """RETURN: ParseFault, 'no UTF-8 stands here' (or UTF-16) at the first
    byte of 'data' that does not fit, as 'error' names it."""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        name, skip, unit = "UTF-16", 2, 2
        codec = "utf-16-le" if data[:2] == b"\xff\xfe" else "utf-16-be"
    else:
        name, unit, codec = "UTF-8", 1, "utf-8"
        skip = 3 if data.startswith(b"\xef\xbb\xbf") else 0
    stop   = error.start - error.start % unit
    before = data[skip:skip + stop].decode(codec, "replace")
    line_list = _LINE_END_RE.split(before)
    return ParseFault(E_ParseFault.SYNTAX, file,
                      Position(len(line_list), len(line_list[-1]) + 1),
                      "no %s stands here" % name)


def _parse_lines(line_list, file, variant_set=None, seen=None, given=None,
                 triggered=None, fault_max=None):
    """
    RETURN: as 'parse'; 'line_list' are _SourceLines, each tied to its line
            and to the columns removed before it. The inner reader: 'parse'
            makes the lines of its source and calls it.

    A BYTE ORDER MARK before the first line's text is no part of it (ruled
    2026-12-20): the first key is the key as written.
    """
    name_list = sorted(variant_set or ())
    namespace_db = {}
    for name in name_list:
        if not _HANDED_NAME_RE.fullmatch(name):
            return None, [_reading_fault(
                file, "'%s' names no variant: a variant is "
                      "'<NAMESPACE>.<NAME>', without '@'" % name)]
        namespace = name.rsplit(".", 1)[0]
        if namespace in namespace_db:
            return None, [_reading_fault(
                file, "'%s' and '%s' lie in one namespace, '%s': a "
                      "reading selects one variant of a namespace"
                      % (namespace_db[namespace], name, namespace))]
        namespace_db[namespace] = name
    if line_list and line_list[0].text.startswith(_BYTE_ORDER_MARK):
        first     = line_list[0]
        line_list = [_SourceLine(first.text[1:], first.line,
                                first.column_offset)] + list(line_list[1:])

    table_list = [] if given is None else \
                 [given] if isinstance(given, (ObjectNode, dict)) else list(given)
    outer, handed_declared = (), {}
    for table in reversed(table_list):
        if isinstance(table, dict): table = symbol_table(table)
        if not table.entry_list and table.given is None:
            continue                  # a declaration of variants alone
        outer = (_Handed(table.position, table.entry_list, table.given),
                 outer)
    for table in table_list:
        if isinstance(table, ObjectNode) and table.variants:
            handed_declared.update(dict.fromkeys(table.variants))

    def read(var):
        fault_list = _FaultList(fault_max)
        cursor     = _Cursor(line_list, var, seen, triggered, handed_declared)
        document   = _driven(_parse_body(cursor, None, file, fault_list,
                                         outer), fault_list)
        if document is None:              # no room for a further fault
            return ObjectNode(Position(1, 1)), fault_list, cursor
        document.variants = tuple(cursor.declared) or None
        _check_adapted(cursor, file, fault_list)
        return document, fault_list, cursor

    if not name_list:
        return read(None)[:2]
    #  TWO READINGS (README H-73): the first, for no variant, finds where
    #  the sections that apply stand; where none does, it is the answer.
    #  The second puts each section's entry where the general one stands,
    #  so that every relation below it reads the variant's value.
    var = _Variation(frozenset(name_list))
    document, fault_list, cursor = read(var)
    if cursor.declared:
        lacking = [name for name in name_list if name not in cursor.declared]
        if lacking:
            return None, [_reading_fault(file,
                "'%s' is not declared by the text or a symbol table handed "
                "in; declared: %s" % (lacking[0], ", ".join(
                    "@" + v for v in cursor.declared if "." in v)))]
    #  A VARIANT ADAPTS WHAT STANDS (H-73): an entry picked for a key that
    #  the object does not state as a value is a fault, and applies nowhere.
    for path, pick_db in list(var.section_db.items()):
        for key in [k for k in pick_db
                    if cursor.general_kind.get((path, k)) is not False]:
            del pick_db[key]
        if not pick_db: del var.section_db[path]
    if not var.section_db: return document, fault_list
    var.apply_f = True
    return read(var)[:2]


def givens(document):
    """
    RETURN: ObjectNode, the SYMBOL TABLE of the text: the keys of its
                        outermost 'given { }' block, and the variants it
                        declares ('ObjectNode.variants'), ready to be
                        handed to another parse ('parse(..., given=...)').
            None, the text states no 'given' block and declares no
                        variant.
    """
    block = document.given
    if block is None and document.variants is None: return None
    if block is None: block = ObjectNode(document.position)
    return ObjectNode(block.position, list(block.entry_list), block.given,
                      document.variants)


def symbol_table(value_db, position=None):
    """
    RETURN: ObjectNode, a symbol table of 'value_db' -- a dict of str,
            int, float, bool, None, list and dict -- for 'parse(...,
            given=...)'; every node at 'position' (1:1 where None).
    RAISES: TypeError, a value of another type.
    """
    position = Position(1, 1) if position is None else position

    def node_of(value):
        if isinstance(value, dict):  return symbol_table(value, position)
        if isinstance(value, (list, tuple)):
            return ListNode(tuple(node_of(v) for v in value), position)
        if value is None or isinstance(value, (str, int, float, bool)):
            return ScalarNode(value, position)
        raise TypeError("a symbol table holds no %s" % type(value).__name__)

    table = ObjectNode(position)
    for key, value in value_db.items():
        table.entry_list.append(Entry(key, position, node_of(value)))
    return table


@dataclass(slots=True)
class _Handed(ObjectNode):
    """A symbol table handed in by the caller of 'parse': the outermost
    scope, below every object of the text."""


def _not_found(name, scope):
    """RETURN: str, the fault for the name 'name' that no key answers,
    naming the handed-in symbol tables where the parse has any."""
    handed_f = False
    while scope:
        object_node, scope = scope
        if isinstance(object_node, _Self): continue
        handed_f = isinstance(object_node, _Handed)
    return "'{%s}': no key '%s' stands above, in this file%s" \
           % (name, name.key(),
              ", nor in the symbol tables handed in" if handed_f else "")


class _Variation:
    """What a parse for a set of variants knows: for every object the entry
    of each of its values that the deepest section applying states. Objects are named by their PATH from the
    document -- keys, list indices, '_GIVEN', ('@', variant) for a
    section's body -- held as a number ('_Cursor.child')."""
    __slots__ = ("name_set", "apply_f", "section_db", "applied_db",
                 "path_db")

    def __init__(self, name_set):
        """RETURN: _Variation for the variants 'name_set', recording."""
        self.name_set   = name_set
        self.apply_f    = False
        self.section_db = {}    # owner path -> {key: _Pick}
        self.applied_db = {}    # owner path -> keys whose section entry stands
        self.path_db    = {}    # (parent path, name) -> path, both readings


@dataclass(frozen=True, slots=True)
class _Pick:
    """Where the entry of a section that applies stands: its place in the
    text, the path of the section's body, how many sections stand around
    it, and those sections, outermost first."""
    place:     tuple
    body_path: int
    depth:     int
    context:   tuple
    form:      object = None        # '_Cell', where the entry is a cell


@dataclass(frozen=True, slots=True)
class _Cell:
    """THE ENTRY READ IS A CELL OF A FOLDED TABLE: its key stands in the
    table's head, 'key', written in quotes or not. All else about it is an
    entry's affair, a variant that adapts it included (README H-86)."""
    key:      str
    quoted_f: bool


@dataclass(slots=True)
class _Rows:
    """THE ENTRIES READ ARE THE ROWS OF A FOLDED TABLE: 'cell_list' holds a
    '_Cell' per column, None for a column whose name is a fault; 'fault_f',
    the head holds one: no row is held to its count. 'list_f', the rows stand
    in a list, without names. 'row_set', (path, name) of each row read."""
    cell_list: list
    fault_f:   bool
    list_f:    bool
    row_set:   set = field(default_factory=set)


@dataclass(slots=True)
class _Section:
    """A section being read -- or an object inside one, which adapts the
    members of the general object of its name: the path of the object
    adapted, the body the entries are read into, and whether -- and in
    which reading -- it applies."""
    owner:      object
    owner_path: int
    body:       object
    body_path:  int
    depth:      int
    context:    tuple
    record_f:   bool
    apply_f:    bool


def _source_lines(text, line_offset=0, column_offset=0):
    """RETURN: list[_SourceLine], 'text' parted into its lines, numbered from
    1 + 'line_offset'. EVERY LINE END IS ONE (ruled 2026-12-20): CR LF, CR
    alone and LF alone -- a text from Windows or an old Mac reads as from
    Linux. A byte order mark before the text is dropped."""
    if text.startswith(_BYTE_ORDER_MARK): text = text[1:]
    return [_SourceLine(line, i + line_offset, column_offset)
            for i, line in enumerate(_LINE_END_RE.split(text), start=1)]


def _decoded(data):
    """RETURN: str, the bytes of a text file read as their byte order mark
    says -- UTF-16 (little or big endian) where it begins with one, else
    UTF-8, a UTF-8 mark dropped (ruled 2026-12-20: "read utf8 and windows
    utf16"). Raises UnicodeDecodeError where the bytes are no such text."""
    if data.startswith(b"\xff\xfe"): return data[2:].decode("utf-16-le")
    if data.startswith(b"\xfe\xff"): return data[2:].decode("utf-16-be")
    if data.startswith(b"\xef\xbb\xbf"): return data[3:].decode("utf-8")
    return data.decode("utf-8")


def _read_text(path):
    """RETURN: str, the text of the file 'path', decoded as '_decoded' says.
    Raises OSError where it cannot be read, UnicodeDecodeError where it
    holds no text."""
    with open(path, "rb") as handle:
        return _decoded(handle.read())


def _reading_fault(file, message):
    """RETURN: ParseFault, the reading of 'file' that cannot be: of the kind
    READING and at no place, saying 'message'."""
    return ParseFault(E_ParseFault.READING, file, None, message)


def _driven(generator, fault_list=None):
    """
    RETURN: object, what 'generator' returns: it is run to its end, and
            every generator it yields is run first, its result sent back.
            None, 'fault_list' has no room for a further fault: the
            reading stopped there.

    THE PARSE KEEPS ITS OWN STACK (ruled 2026-12-20, "a 'stack' instead of
    recursion ... so that I would not rely on the python call stack
    size"). A function that would call one of its kind yields it instead:
    the nesting of a text is bounded by memory, not by Python's recursion
    limit. MEASURED before: some 330 nested objects, lists or brackets
    raised RecursionError.
    """
    stack = [generator]
    value = None
    while True:
        if fault_list is not None and fault_list.full_f:
            for running in reversed(stack): running.close()
            return None
        try:
            called = stack[-1].send(value)
        except StopIteration as end:
            stack.pop()
            if not stack: return end.value
            value = end.value
            continue
        stack.append(called)
        value = None


def _parse_body(cursor, terminator, file, fault_list, scope, into=None,
                path=0, owner=None, section=None, form=None):
    """
    RETURN: ObjectNode, the entries up to 'terminator' ('}' or None for
            the end of the text) -- 'into' itself where it is given: the
            body then DESCRIBES FURTHER MEMBERS of an object that stands
            (intend/61 o-10, ruled 2026-12-19).

    'path' names the body, from the document. 'owner', (object, path):
    the object whose sections stand here -- the body's own, where None.
    'section', a '_Section': the body is that section's. 'form', a '_Rows':
    the entries are the rows of a folded table; None, else.

    'scope' are the objects around this one, a chain '(innermost, outer)'
    ending in '()': where a name in '$"{...}"' or '!"{...}"' is looked up
    (intend/61 2.2). A chain, not a tuple: a level costs one pair, where a
    tuple copied per level made deep nesting quadratic in memory.
    """
    #  A GENERATOR: every nested parse is yielded to '_driven'.
    result = ObjectNode(cursor.position()) if into is None else into
    scope  = (result, scope)
    if owner is None: owner = (result, path)
    #  THE SECTIONS OF THIS LEVEL: their namespace, the first of them, and
    #  every one named (README H-71).
    level  = {"namespace": None, "first": None, "names": set(),
              "sections": {}}
    while True:
        _skip_blank(cursor)
        if _step_foreign(cursor, file, fault_list): continue
        if cursor.at_end():
            if terminator is not None:
                fault_list.append(ParseFault(
                    E_ParseFault.SYNTAX, file, cursor.position(),
                    "unterminated object: '%s' missing" % terminator))
            return result

        match cursor.peek():
            case c if c == terminator:
                cursor.skip(1)
                return result
            case "}":
                fault_list.append(ParseFault(
                    E_ParseFault.SYNTAX, file, cursor.position(),
                    "unmatched '}'"))
                cursor.skip(1)
            case _:
                line_before = cursor.i_line
                if section is None:
                    yield _parse_entry(cursor, result, file, fault_list,
                                       scope, path, None, owner, level,
                                       form)
                else:
                    yield _section_entry(cursor, section, file, fault_list,
                                         scope, path, owner, level, form)
                if cursor.i_col == 0 and cursor.i_line > line_before:
                    continue                   # it left its line already
                if cursor.i_line >= cursor.line_n: continue
                #  A '}' BEHIND A VALUE is no separator's business: it closes
                #  this object, or the body says "unmatched '}'" itself.
                found = _rest_of_line_free(cursor, "}")
                if _step_foreign(cursor, file, fault_list):
                    if _rest_of_line_free(cursor, "}") is not None:
                        cursor.skip_entry()
                elif found is not None:
                    fault_list.append(ParseFault(
                        E_ParseFault.SYNTAX, file, Position(
                            cursor.position().line,
                            cursor.position().column
                            + _blank_end(cursor.text, cursor.i_col)
                            - cursor.i_col),
                        "after a value stands ',' or the line's end, not "
                        "%s" % _what_it_is(found)))
                    cursor.skip_entry()
                if not cursor.mute: cursor.foreign_line = -1


def _section_entry(cursor, section, file, fault_list, scope, path, owner,
                   level, form=None):
    """RETURN: None. Reads one entry of the section 'section' into its body
    and notes its key, to be checked against what the object states
    ('_check_adapted'). ITS FAULTS ARE SAID HERE, in every reading: the
    second reading reads a picked entry again where the general one stands
    ('_overridden'), there without a word. In the first reading, a value
    of a section that applies is PICKED for its key where no deeper section
    picks one. An object adapts the members of the general object
    ('_parse_entry'). A generator, run by '_driven'."""
    var   = cursor.var
    begin = (cursor.i_line, cursor.i_col)
    body  = section.body
    cell_f = isinstance(form, _Cell)
    key    = form.key if cell_f else _peeked_key(cursor)
    #  ONE MISTAKE, ONE FAULT: a key stated twice in the section, a path
    #  ('a.b') or 'given' -- refused as written -- is not checked against
    #  the object too.
    bare_f = not form.quoted_f if cell_f else cursor.peek() != '"'
    if key is not None and not cursor.mute and body.get(key) is None \
       and not (bare_f and ("." in key or key == "given")):
        cursor.pending.append((section.owner_path, key,
                               _peeked_object_f(cursor, form),
                               cursor.position()))
    n = len(body.entry_list)
    yield _parse_entry(cursor, body, file, fault_list, scope, path, section,
                       owner, level, form)
    if section.record_f and len(body.entry_list) > n \
       and not isinstance(body.entry_list[-1].node, ObjectNode):
        key       = body.entry_list[-1].key
        pick_db   = var.section_db.setdefault(section.owner_path, {})
        standing  = pick_db.get(key)
        if standing is None or standing.depth < section.depth:
            pick_db[key] = _Pick(begin, section.body_path, section.depth,
                                 section.context, form if cell_f else None)


def _peeked_object_f(cursor, form=None):
    """RETURN: True, the entry at the cursor holds an object ('k { }',
    'k: { }', a table 'k [ ... ] { }', a row of one); False, else. The
    cursor stays. 'form': as '_parse_entry' takes it."""
    if isinstance(form, _Rows): return True
    if isinstance(form, _Cell): return cursor.peek() == "{"
    place = cursor.saved()
    _parse_key(cursor, "", [])
    cursor.i_col = _gap_end(cursor.text, cursor.i_col)
    if cursor.peek() == "[": _parse_head(cursor, "", [], "")
    if cursor.peek() == ":":
        cursor.skip(1)
        cursor.i_col = _gap_end(cursor.text, cursor.i_col)
    object_f = cursor.peek() == "{"
    cursor.restore(place)
    return object_f


def _check_adapted(cursor, file, fault_list):
    """RETURN: None. A VARIANT ADAPTS WHAT STANDS (ruled 2026-12-21, README
    H-73): every key a section states must be stated by its object
    generally, an object as an object and a value as a value; a fault
    each, else -- the same in every reading."""
    refused = set()      # paths below a key refused: no second fault there
    for path, key, object_f, position in sorted(
            cursor.pending, key=lambda p: (p[3].line, p[3].column)):
        if path in refused:
            if object_f: refused.add(cursor.path_db.get((path, key)))
            continue
        kind = cursor.general_kind.get((path, key))
        if object_f and kind is not True:
            refused.add(cursor.path_db.get((path, key)))
        if kind is None:
            message = "'%s': the object states no '%s'; a variant adapts " \
                      "what stands" % (key, key)
        elif kind and not object_f:
            message = "'%s' is an object; a variant adapts its members: " \
                      "'%s { ... }'" % (key, key)
        elif object_f and not kind:
            message = "'%s' is a value, not an object; a variant replaces " \
                      "it as a value" % key
        else:
            continue
        fault_list.append(ParseFault(E_ParseFault.SYNTAX, file, position,
                                     message))


def _parse_entry(cursor, object_node, file, fault_list, scope, path=0,
                 section=None, owner=None, level=None, form=None):
    """RETURN: None. Parses one 'key: value' pair -- or a variant section,
    or the declaration 'variants [ ... ]' -- into 'object_node', whose
    path is 'path'; faults recover at the next line, or at the '}' that
    closes the object on the fault's line ('_Cursor.skip_entry').
    'section': the '_Section' the entry stands in directly. 'owner',
    (object, path): whose sections stand here; 'level', the sections of
    this level ('_parse_body'). 'form': a '_Cell', the entry is a cell and
    begins with its value; a '_Rows', it is a row of a folded table; None,
    any other. A generator, run by '_driven'."""
    if owner is None: owner = (object_node, path)
    section_f = section is not None
    cell      = form if isinstance(form, _Cell) else None
    rows      = form if isinstance(form, _Rows) else None
    if level is None: level = {"namespace": None, "first": None,
                               "names": set(), "sections": {}}
    if cursor.peek() == "@" and cell is None:
        if rows is not None:
            _refused_section(cursor, rows, file, fault_list)
            return
        yield _parse_section(cursor, owner, path, level, file, fault_list,
                             scope)
        return
    begin        = cursor.saved()
    entry_scope  = scope
    entry_path   = path
    key_position = cursor.position()
    if cell is not None:
        key, quoted_f = cell.key, cell.quoted_f
    else:
        quoted_f = cursor.peek() == '"'
        key      = _parse_key(cursor, file, fault_list)
    if key is None:
        cursor.skip_entry()
        return

    if key == "include" and not quoted_f:
        #  'include' BARE IS REFUSED, IN QUOTES IT IS A KEY (ruled
        #  2026-12-20): HOCON reads the bare word as a statement, and a
        #  reader of both must never wonder which it is.
        fault_list.append(ParseFault(
            E_ParseFault.REFUSED, file, key_position,
            "'include' is not supported: a specification refers to nothing "
            "outside its file; a key of that name carries quotes: "
            "\"include\""))
        cursor.skip_entry()
        return

    #  Blanks only: a comment between a key and its binder leaves the
    #  key without one.
    #  A cell stands where its value begins; no binder is looked for.
    if cell is None:
        cursor.i_col = _blank_end(cursor.text, cursor.i_col)
    #  A FOREIGN CHARACTER IS NAMED AND STEPPED OVER: where the binder stands
    #  behind it, the entry is read on -- 'caps<U+00A0>{' leaves its object
    #  whole, and one mistake says one fault.
    if cell is None and _step_foreign(cursor, file, fault_list) \
       and cursor.peek() not in (":", "{") \
       and not (cursor.peek() == "[" and (quoted_f or key != "given")):
        cursor.skip_entry()
        return

    if key == "variants" and not quoted_f:
        _declaration(cursor, key_position, path == 0 and not section_f
                     and not cursor.section_stack and not cursor.discard,
                     file, fault_list)
        return

    #  A FOLDED TABLE (README H-85): the columns stand behind the key.
    head = None
    if rows is not None:
        if cursor.peek() != ":":
            fault_list.append(ParseFault(
                E_ParseFault.SYNTAX, file, cursor.position(),
                "a row of a table is written '%s: [ ... ]'"
                % (key if not quoted_f else '"%s"' % key)))
            _skip_block(cursor)
            return
    elif cell is None and cursor.peek() == "[" \
         and (quoted_f or key != "given"):
        head = _parse_head(cursor, file, fault_list, key)
        if head is None:
            cursor.skip_entry()
            return

    match cursor.peek():
        case _ if cell is not None:
            pass                          # the head bound it
        case ":":
            cursor.skip(1)
            foreign_f = _step_foreign(cursor, file, fault_list)
            if _value_missing(cursor.text, cursor.i_col):
                #  A BINDER WITH NO VALUE (intend/61 o-10, ruled
                #  2026-12-19): nothing is written 'null'.
                if not foreign_f: fault_list.append(ParseFault(
                    E_ParseFault.SYNTAX, file, cursor.position(),
                    "a value is missing after ':'; nothing is written "
                    "'null'"))
                k = _blank_end(cursor.text, cursor.i_col)
                if k < len(cursor.text) and cursor.text[k] in ",}]":
                    cursor.i_col = k             # its closer stays its owner's
                else:
                    cursor.skip_entry()
                return
            _skip_space(cursor)
        case "{":
            pass                          # a brace binds without a sign
        case "+" if cursor.peek(1) == "=":
            fault_list.append(ParseFault(
                E_ParseFault.REFUSED, file, cursor.position(),
                "'+=' does not exist here"))
            cursor.skip_entry()
            return
        case "=":
            #  ONLY ':' BINDS (intend/61 o-10, ruled 2026-12-19): a key is
            #  bound once to what holds; nothing is assigned.
            fault_list.append(ParseFault(
                E_ParseFault.REFUSED, file, cursor.position(),
                "'=' does not exist here: a key is bound with ':'"))
            cursor.skip_entry()
            return
        case c if c and c in _KEY_STOP_SET and c not in ",}]#":
            written = cursor.text[key_position.column - 1
                                  - cursor.line_list[cursor.i_line]
                                      .column_offset:]
            written = re.split(r"[:{=]", written, maxsplit=1)[0].strip(" \t")
            fault_list.append(ParseFault(
                E_ParseFault.SYNTAX, file, cursor.position(),
                "'%s' cannot stand in a bare key: a key with it carries "
                "quotes: \"%s\"" % (c, written)))
            cursor.skip_entry()
            return
        case _:
            fault_list.append(ParseFault(
                E_ParseFault.SYNTAX, file, cursor.position(),
                "expected ':' or '{' after key '%s'" % key))
            cursor.skip_entry()
            return

    if rows is not None and cursor.peek() != "[":
        fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file, cursor.position(),
            "a row of a table is written '[ ... ]', a cell per column"))
        _skip_block(cursor)
        return

    #  A DOT IN A BARE KEY IS A PATH, as in HOCON (intend/61 o-10, ruled
    #  2026-12-19): 'a.b.c: 1' states the member 'c' of 'b' of 'a'. A key in
    #  quotes is one key, dots and all.
    key_path = (key,) if quoted_f or "." not in key \
               else tuple(key.split("."))
    if not all(key_path):
        fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file, key_position,
            "'%s' is no path: a name is missing beside a dot" % key))
        cursor.skip_entry()
        return
    if section_f and (len(key_path) > 1
                      or (key == "given" and not quoted_f)):
        #  A SECTION ADAPTS ITS OBJECT MEMBER BY MEMBER, an object in it the
        #  members of the object of that name: written as the object is.
        fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file, key_position,
            "'given' stands in no variant section"
            if len(key_path) == 1 else
            "a variant section states keys as its object does, not '%s': "
            "'%s { %s: ... }'"
            % (key, " { ".join(key_path[:-1]), key_path[-1])
            + " }" * (len(key_path) - 2)))
        cursor.skip_entry()
        return

    var      = cursor.var
    general_f = not section_f and not cursor.mute
    apply_f  = var is not None and var.apply_f \
               and not cursor.discard and not section_f
    last     = len(key_path) - 1
    for k, name in enumerate(key_path):
        given_f = name == "given" and not quoted_f
        if not given_f:
            if general_f and k < last:
                cursor.general_kind[(path, name)] = True
            if apply_f and name in var.section_db.get(path, ()):
                yield _overridden(cursor, begin, entry_scope, entry_path,
                                  object_node, path, name, file, fault_list,
                                  scope, key_path[:k + 1], form)
                return
        if k == last: break
        object_node = _member_object(object_node, name, quoted_f, key,
                                     key_position, file, fault_list)
        if object_node is None:
            cursor.skip_entry()
            return
        scope = (object_node, scope)
        path  = cursor.child(path, _GIVEN if given_f else name)
    name = key_path[-1]

    if name == "given" and not quoted_f:
        #  THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates and
        #  expressions below, part of no result.
        if cursor.peek() != "{":
            yield _parse_value(cursor, file, fault_list, scope)
            fault_list.append(ParseFault(
                E_ParseFault.SYNTAX, file, key_position,
                "'given' holds the keys that templates and expressions "
                "name; it is written 'given { ... }'"))
            return
        if object_node.given is None:
            object_node.given = ObjectNode(key_position)
        cursor.skip(1)
        yield _parse_body(cursor, "}", file, fault_list, scope,
                          into=object_node.given, path=cursor.child(path, _GIVEN))
        return

    if section_f:
        #  THE KEY NAMES ITS GENERAL VALUE (ruled 2026-12-21): in a section,
        #  '{flags}' in the entry for 'flags' is the value the object
        #  states generally ABOVE the section (H-23) -- where the entry is
        #  read in the general key's place, the value standing there.
        held = cursor.self_value
        if held is not None and held[0] == name:
            general = held[1]
        else:
            stated = owner[0] if owner is not None else None
            if stated is None:
                #  An object in a section: its general object is the value
                #  the enclosing entry names ('_Self' innermost in scope).
                outer = scope
                while outer and not isinstance(outer[0], _Self):
                    outer = outer[1]
                if outer and isinstance(outer[0].node, ObjectNode):
                    stated = outer[0].node
            general = stated.get(name) if stated is not None else None
            general = general.node if general is not None else None
        scope = (_Self(name, general), scope)
        cursor.self_value = None
    standing = object_node.get(name)
    #  AN OBJECT, HOWEVER IT IS WRITTEN: '{ }', a table of named rows, a row.
    object_f = cursor.peek() == "{" or rows is not None

    def body(**option_db):
        """RETURN: generator, the reading of the object that begins at the
        cursor, by the form it is written in."""
        cursor.skip(1)
        if rows is not None:
            return _parse_row(cursor, rows, file, fault_list, scope,
                              **option_db)
        return _parse_body(cursor, "}", file, fault_list, scope, form=head,
                           **option_db)

    if rows is not None and not cursor.discard:
        if (path, name) in rows.row_set:
            #  ONE MISTAKE, ONE FAULT: a row stated twice is refused whole.
            fault_list.append(ParseFault(
                E_ParseFault.SYNTAX, file, key_position,
                "duplicate key '%s'; the first stands, this one is refused"
                % key))
            _skip_block(cursor)
            return
        rows.row_set.add((path, name))
    if section_f and object_f:
        #  AN OBJECT IN A SECTION ADAPTS THE MEMBERS of the general object
        #  of its name (ruled 2026-12-21): read as a section of that object.
        into  = standing.node if standing is not None \
                and isinstance(standing.node, ObjectNode) \
                else ObjectNode(key_position)
        inner = _Section(None, cursor.child(section.owner_path, name), into,
                         cursor.child(path, name), section.depth,
                         section.context, section.record_f, section.apply_f)
        yield body(into=into, path=inner.body_path,
                   owner=(None, inner.owner_path), section=inner)
        if standing is None:
            object_node.entry_list.append(Entry(name, key_position, into))
        elif standing.node is not into:
            fault_list.append(ParseFault(
                E_ParseFault.SYNTAX, file, key_position,
                "duplicate key '%s'; the first stands, this one is refused"
                % key))
        return

    if general_f:
        cursor.general_kind[(path, name)] = object_f \
            or (standing is not None and isinstance(standing.node, ObjectNode))
    if object_f and standing is not None \
       and isinstance(standing.node, ObjectNode):
        #  FURTHER MEMBERS OF AN OBJECT THAT STANDS: described, not merged;
        #  a member stated twice is refused inside, as any key is.
        yield body(into=standing.node, path=cursor.child(path, name))
        return

    if head is not None and not object_f:
        node = yield _parse_row_list(cursor, head, file, fault_list, scope,
                                     cursor.child(path, name))
    elif head is not None or rows is not None:
        node = yield body(path=cursor.child(path, name))
    else:
        node = yield _parse_value(cursor, file, fault_list, scope,
                                  in_list_f=cell is not None,
                                  path=cursor.child(path, name))
    if general_f and node is not None:
        cursor.general_kind[(path, name)] = isinstance(node, ObjectNode)
    if node is None:
        #  The value parser has recovered already (line skipped or cursor
        #  at the fault); a second skip here would eat the NEXT line.
        return

    if standing is not None:
        fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file, key_position,
            "duplicate key '%s'; the first stands, this one is refused"
            % key))
        return
    object_node.entry_list.append(Entry(name, key_position, node))


def _overridden(cursor, begin, entry_scope, entry_path, object_node, path,
                name, file, fault_list, scope, key_path=None, form=None):
    """RETURN: None. The entry beginning at 'begin' states 'name' of the
    object at 'path', and a section that applies overrides it: the
    statement is read into nothing -- its faults remain faults -- and,
    where 'name' is stated the first time, THE ENTRY OF THE DEEPEST SECTION
    THAT APPLIES IS READ HERE, with the scope of this place: every relation
    below sees the variant's value (README H-73). Its faults were said
    where the section stands; here it is read without a word, '{name}'
    standing for the general value. A generator, run by '_driven'."""
    var = cursor.var
    cursor.restore(begin)
    cursor.discard += 1
    general = ObjectNode(cursor.position())
    yield _parse_entry(cursor, general, file, fault_list, entry_scope,
                       entry_path, form=form)
    cursor.discard -= 1
    applied = var.applied_db.setdefault(path, set())
    if name in applied: return
    applied.add(name)
    #  THE GENERAL VALUE, for '{name}' in the section's entry: the
    #  statement just read into nothing holds it, perhaps down a path.
    held = general
    for further in key_path:
        held = held.get(further) if isinstance(held, ObjectNode) else None
        if held is None: break
        held = held.node
    pick  = var.section_db[path][name]
    after = cursor.saved()
    stack = cursor.section_stack
    cursor.restore(pick.place)
    cursor.section_stack = list(pick.context)
    cursor.self_value = (name, held)
    cursor.mute += 1
    yield _parse_entry(cursor, object_node, file, [], scope,
                       pick.body_path,
                       _Section(None, path, None, pick.body_path, pick.depth,
                                pick.context, False, False),
                       (object_node, path), form=pick.form)
    cursor.mute -= 1
    cursor.self_value = None
    cursor.section_stack = stack
    cursor.restore(after)


def _peeked_key(cursor):
    """RETURN: str, the key that begins at the cursor; the cursor stays.
    None, no key begins there."""
    place = cursor.saved()
    if cursor.peek() == "@": return None
    key = _parse_key(cursor, "", [])
    if key is not None:
        #  A key that a foreign character parts from no binder is none: the
        #  entry says that alone (H-83).
        text = cursor.text
        k    = _gap_end(text, cursor.i_col)
        if k != _blank_end(text, cursor.i_col) and text[k:k + 1] != ":" \
           and text[k:k + 1] != "{":
            key = None
    cursor.restore(place)
    return key


def _parse_section(cursor, owner, path, level, file, fault_list, scope):
    """RETURN: None. Reads the variant section '@NAMESPACE.NAME { ... }' at
    the cursor, at the level 'level' of the body 'path'; its entries belong
    to 'owner', (object, path). It applies where its variant is handed in
    and every section around it applies; every section is read for its
    faults in every reading (README H-70 .. H-74). A generator, run by
    '_driven'."""
    position = cursor.position()
    cursor.skip(1)
    foreign_f = _step_foreign(cursor, file, fault_list)
    match = _SECTION_PATH_RE.match(cursor.text, cursor.i_col)
    word  = match.group(0) if match else ""
    cursor.skip(len(word))
    cursor.i_col = _blank_end(cursor.text, cursor.i_col)
    if _step_foreign(cursor, file, fault_list): foreign_f = True
    #  A VARIANT RELATION (ruled 2026-12-21): '@OS.MACOS : @OS.BSD { ... }'
    #  -- here MACOS reads as BSD does, and as its own entries say.
    base, base_position = None, None
    if cursor.peek() == ":":
        cursor.skip(1)
        cursor.i_col = _blank_end(cursor.text, cursor.i_col)
        if _step_foreign(cursor, file, fault_list): foreign_f = True
        base_position = cursor.position()
        if cursor.peek() == "@":
            cursor.skip(1)
            found = _SECTION_PATH_RE.match(cursor.text, cursor.i_col)
            base  = found.group(0) if found else ""
            cursor.skip(len(base))
        else:
            base = ""
        cursor.i_col = _blank_end(cursor.text, cursor.i_col)
        if _step_foreign(cursor, file, fault_list): foreign_f = True
    if cursor.peek() != "{":
        if not foreign_f: fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file, cursor.position(),
            "a variant section is written '@%s { ... }'"
            % (word or "<NAMESPACE>.<VARIANT>")))
        cursor.skip_entry()
        return
    cursor.skip(1)
    body_place = cursor.saved()

    fault   = None
    part_list = word.split(".") if word else []
    namespace = word.rsplit(".", 1)[0] if len(part_list) > 1 else None
    if not word:
        fault = "'@' alone names no variant: a section is " \
                "'@<NAMESPACE>.<VARIANT> { ... }'"
    elif namespace is None:
        full_list = [v for v in cursor.declared
                     if v.endswith("." + word)]
        fault = "'@%s' names no variant: a section names a variant with " \
                "its namespace, %s" % (word, " or ".join(
                    "'@%s'" % v for v in full_list)
                    if full_list else "'@<NAMESPACE>.%s'" % word)
    elif word not in cursor.declared:
        member_list = [v for v in cursor.declared
                       if "." in v and v.rsplit(".", 1)[0] == namespace]
        fault = "'@%s' is not declared%s" % (word,
                "; '%s' has %s" % (namespace, ", ".join(
                    "@" + v for v in member_list))
                if member_list else
                ": 'variants [ ... ]' above declares no namespace '%s'"
                % namespace)
    elif level["namespace"] is not None and level["namespace"] != namespace:
        fault = "'@%s' stands beside '@%s': the sections of one level " \
                "select within one namespace" % (word, level["first"])
    elif word in level["names"]:
        fault = "'@%s' stands twice at this level" % word
    else:
        for outer, _ in reversed(cursor.section_stack):
            if outer.split(".")[0] != part_list[0]: continue
            if not word.startswith(outer + "."):
                fault = "'@%s' inside '@%s' can never apply" % (word, outer)
            break
    if fault is None and base is not None:
        if not base:
            fault = "'@%s :' relates to a section: '@%s : @<NAMESPACE>." \
                    "<VARIANT> { ... }'" % (word, word)
        elif base.rsplit(".", 1)[0] != namespace:
            fault = "'@%s' lies in another namespace than '@%s': a variant " \
                    "relates to one of its own namespace" % (base, word)
        elif base not in level["sections"]:
            fault = "'@%s : @%s': no section '@%s' stands above at this " \
                    "level; a variant relates to one stated before it" \
                    % (word, base, base)
        if fault is not None:
            fault_list.append(ParseFault(E_ParseFault.SYNTAX, file,
                                         base_position, fault))
            fault, base = None, None
    if fault is not None:
        fault_list.append(ParseFault(E_ParseFault.SYNTAX, file, position,
                                     fault))
    elif level["namespace"] is None:
        level["namespace"], level["first"] = namespace, word
    if fault is None: level["names"].add(word)
    if fault is None and cursor.seen is not None: cursor.seen.add(word)

    var      = cursor.var
    applies  = fault is None and var is not None and not cursor.discard \
               and word in var.name_set \
               and all(f for _, f in cursor.section_stack)
    if applies and cursor.triggered is not None: cursor.triggered.add(word)
    body_path = cursor.child(path, ("@", word))
    if fault is None:
        level["sections"][word] = (body_place, body_path, base)
    cursor.section_stack.append((word, applies))
    depth   = len(cursor.section_stack)
    context = tuple(cursor.section_stack)
    if applies and not var.apply_f:
        #  THE SECTIONS IT RELATES TO apply here as well, beneath it: read
        #  again in silence, picking, each a step shallower than the one
        #  that names it.
        after, k = cursor.saved(), 0
        while base is not None:
            k += 1
            place, base_path, further = level["sections"][base]
            cursor.restore(place)
            cursor.mute += 1
            yield _parse_body(cursor, "}", file, [], scope,
                              into=ObjectNode(position), path=base_path,
                              owner=owner, section=_Section(
                                  owner[0], owner[1], ObjectNode(position),
                                  base_path, depth - k / 1000.0, context,
                                  True, False))
            cursor.mute -= 1
            base = further
        cursor.restore(after)
    section = _Section(owner[0], owner[1], ObjectNode(position), body_path,
                       depth, context,
                       applies and not var.apply_f, applies and var.apply_f)
    yield _parse_body(cursor, "}", file, fault_list, scope,
                      into=section.body, path=body_path, owner=owner,
                      section=section)
    cursor.section_stack.pop()


def _declaration(cursor, key_position, top_f, file, fault_list):
    """RETURN: None. Reads 'variants [ ... ]' at the cursor (behind the
    key) -- a tree of names, '@' before each namespace -- into
    'cursor.declared' where it is the text's one declaration at its
    outermost level ('top_f'); read for its faults alone, else (README
    H-70)."""
    if cursor.peek() == ":":
        cursor.skip(1)
        cursor.i_col = _blank_end(cursor.text, cursor.i_col)
        _step_foreign(cursor, file, fault_list)
    if cursor.peek() != "[":
        fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file, key_position,
            "'variants' declares the variants of a text: "
            "'variants [ @OS [ WINDOWS, LINUX ] ]'"))
        cursor.skip_entry()
        return
    if not top_f:
        fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file, key_position,
            "'variants' is declared at the outermost level of a text"))
    elif cursor.declared_f:
        fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file, key_position,
            "'variants' is declared once in a text"))
    keep_f = top_f and not cursor.declared_f
    if keep_f: cursor.declared_f = True

    def fault(message, position=None):
        fault_list.append(ParseFault(E_ParseFault.SYNTAX, file,
                                     position or cursor.position(), message))

    cursor.skip(1)
    #  THE LISTS OPEN, innermost last: the path they declare members of
    #  ('' the outermost, None one that follows no name).
    stack, last, bare_namespace = [""], None, None
    while True:
        _skip_blank(cursor)
        if _step_foreign(cursor, file, fault_list): continue
        if cursor.at_end():
            fault("unterminated declaration: ']' missing")
            return
        c        = cursor.peek()
        position = cursor.position()
        if c != "[" and bare_namespace is not None:
            fault("'@%s' declares no variant: '@%s [ <NAME>, ... ]'"
                  % (bare_namespace[0], bare_namespace[0]), bare_namespace[1])
            bare_namespace = None
        if c == "]":
            cursor.skip(1)
            stack.pop()
            last = None
            if not stack: return
            continue
        if c == "[":
            cursor.skip(1)
            if last is None:
                fault("'[' follows a name: '<NAME> [ ... ]'", position)
            stack.append(None if last is _FAULTY else last)
            last, bare_namespace = None, None
            continue
        prefix = stack[-1]
        at_f   = c == "@"
        if at_f:
            cursor.skip(1)
            _step_foreign(cursor, file, fault_list)
        match = _VARIANT_NAME_RE.match(cursor.text, cursor.i_col)
        if match is None:
            fault("%s cannot stand in 'variants [ ... ]'"
                  % _what_it_is(cursor.peek().strip()), position)
            cursor.skip(1)
            last = None
            continue
        word = match.group(0)
        cursor.skip(len(word))
        last = None
        if prefix is None:
            last = _FAULTY                  # inside a list already refused
        elif not _VARIANT_WRITTEN_RE.fullmatch(word):
            fault("'%s': a variant is written in capitals, digits and '_'"
                  % word, position)
            last = _FAULTY
        elif prefix == "" and not at_f:
            fault("'%s': a namespace is written '@%s'" % (word, word),
                  position)
            last = _FAULTY
        elif prefix != "" and at_f:
            fault("'@%s': a member is written without '@'" % word, position)
            last = _FAULTY
        else:
            path = word if prefix == "" else prefix + "." + word
            if path in cursor.own_declared and keep_f:
                fault("'@%s' is declared twice" % path, position)
            elif keep_f:
                #  A NAME A TABLE HANDED IN DECLARES TOO is the same name:
                #  the declarations meet, they do not collide.
                cursor.own_declared.add(path)
                cursor.declared[path] = None
            last = path
            if prefix == "": bare_namespace = (word, position)
        k = _blank_end(cursor.text, cursor.i_col)
        rest = cursor.text[k:k + 1]
        if rest and rest not in ",[]#" and rest not in _FOREIGN_SET \
           and not cursor.text.startswith("//", k):
            fault("after a name stands ',', '[', ']' or the line's end, "
                  "not %s" % _what_it_is(rest),
                  Position(position.line, position.column))
            cursor.i_col = k
            cursor.skip_unquoted()


def _value_missing(text, i):
    """RETURN: bool, nothing but blanks, a comment, or a ',', '}' or ']'
    follows 'i' on the line: a binder stands without its value."""
    k = _blank_end(text, i)
    return k >= len(text) or text[k] in "#,}]" or text.startswith("//", k)


def _rest_of_line_free(cursor, closer):
    """
    RETURN: None, what follows a value on its line is a ',', the line's
                  end, a comment, or 'closer'.
            str,  else: what stands there, for the fault.
    A BLANK NEVER SEPARATES (intend/61 o-10, ruled 2026-12-19): two
    entries, two items, stand apart by ',' or the line's end.
    """
    text = cursor.text
    k    = _blank_end(text, cursor.i_col)
    if k >= len(text) or text[k] in "#," or text.startswith("//", k):
        return None
    if closer is not None and text[k] == closer: return None
    return text[k:k + 1]


def _member_object(object_node, name, quoted_f, key, key_position, file,
                   fault_list):
    """
    RETURN: ObjectNode, the object the member 'name' of 'object_node'
                        holds -- made, and empty, where no such member
                        stands yet.
            None, the member stands and holds no object: the path 'key'
                  cannot describe a member of it (fault recorded).
    """
    if name == "given" and not quoted_f:
        if object_node.given is None:
            object_node.given = ObjectNode(key_position)
        return object_node.given
    standing = object_node.get(name)
    if standing is None:
        result = ObjectNode(key_position)
        object_node.entry_list.append(Entry(name, key_position, result))
        return result
    if isinstance(standing.node, ObjectNode): return standing.node
    fault_list.append(ParseFault(
        E_ParseFault.SYNTAX, file, key_position,
        "'%s' holds %s; '%s' cannot describe a member of it"
        % (name, _kind_text(standing.node), key)))
    return None


def _parse_key(cursor, file, fault_list):
    """
    RETURN: str,  the key.
            None, no key stands here (fault recorded).

    A key runs to the first character that binds, opens, closes or
    separates -- matched in one step rather than one character at a time.
    """
    if cursor.peek() == '"':
        begin = cursor.position()
        if cursor.text.startswith(_TRIPLE_QUOTE, cursor.i_col):
            fault_list.append(ParseFault(
                E_ParseFault.SYNTAX, file, begin,
                "a text of several lines is no key: a key stands in one "
                "pair of double quotes"))
            return None
        key = _parse_quoted(cursor, file, fault_list)
        if key == "":
            fault_list.append(ParseFault(
                E_ParseFault.SYNTAX, file, begin, "a key is not empty"))
            return None
        return key

    text = _bare_key(cursor.text, cursor.i_col)
    if not text:
        fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file, cursor.position(),
            "expected a key, found %s" % _what_it_is(cursor.peek().strip())))
        return None
    if all(c in _OPERATOR_CHARACTER_SET for c in text) or text == "$":
        fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file, cursor.position(),
            "expected a key, found %s" % _what_it_is(text)))
        return None
    cursor.skip(len(text))
    return text


def _bare_key(text, i):
    """
    RETURN: str, the bare key that begins at 'i' -- HOCON's unquoted text:
                 up to the first character of '_KEY_STOP_SET' or of
                 '_FOREIGN_SET', a '//' or the line's end, blanks at its end dropped. Empty where none
                 begins there.
    """
    k, n = i, len(text)
    while k < n and text[k] not in _KEY_END_SET \
          and not text.startswith("//", k):
        k += 1
    return text[i:k].rstrip(" \t")


def _what_it_is(text):
    """
    RETURN: str, 'text' named as what it is where a key was expected:
            "the operator '-'", "the delimiter ':'", or "'x'" quoted alone.
    """
    if text == "$":
        return "the template sign '$'"
    if text and all(c in _OPERATOR_CHARACTER_SET for c in text):
        return "the operator '%s'" % text
    if text and all(c in _DELIMITER_CHARACTER_SET for c in text):
        return "the delimiter '%s'" % text
    return "'%s'" % text


def _parse_value(cursor, file, fault_list, scope, in_list_f=False,
                 path=0):
    """
    RETURN: ScalarNode | ListNode | ObjectNode, the value here.
            None, nothing usable stands here (fault recorded).

    A generator, run by '_driven'.
    """
    _skip_space(cursor)
    position = cursor.position()

    match cursor.peek():
        case "{":
            cursor.skip(1)
            return (yield _parse_body(cursor, "}", file, fault_list, scope,
                                      path=path))
        case "[":
            cursor.skip(1)
            return (yield _parse_list(cursor, position, file, fault_list,
                                      scope, path))
        case "$" if cursor.peek(1) == '"':
            return _parse_template(cursor, position, file, fault_list,
                                   scope)
        case "!" if cursor.peek(1) == "{":
            return _parse_derived(cursor, position, file, fault_list,
                                  scope)
        case "!" if cursor.peek(1) == '"':
            return _refused_quoted_expression(cursor, position, file,
                                              fault_list)
        case "~" if cursor.peek(1) == "[":
            return (yield _parse_joined(cursor, position, file, fault_list,
                                        scope, path))
        case '"' if cursor.peek(1) == '"' and cursor.peek(2) == '"':
            value = _parse_triple_quoted(cursor, file, fault_list)
            return None if value is None else ScalarNode(value, position)
        case '"':
            value = _parse_quoted(cursor, file, fault_list)
            return None if value is None else ScalarNode(value, position)
        case "$" if cursor.peek(1) == "{":
            fault_list.append(ParseFault(
                E_ParseFault.REFUSED, file, position,
                "substitutions '${...}' do not exist here: a "
                "specification refers to nothing outside its file"))
            cursor.skip_entry("}]")
            return None
        case _:
            return _parse_bare(cursor, position, file, fault_list,
                               in_list_f)


def _parse_head(cursor, file, fault_list, key):
    """
    RETURN: _Rows, the columns of the folded table 'key'; the cursor stands
                   on the '{' or ':' that opens its rows.
            None, no table stands here (fault recorded).

    A column is a key, written as a key. A COLUMN THAT IS NONE is a fault,
    and the rows are read all the same: one mistake, one fault.
    """
    def fault(position, message):
        found_list.append(ParseFault(E_ParseFault.SYNTAX, file, position,
                                     message))
    found_list = []           # said only where rows follow: '[ 1, 2 ]' behind
    cell_list  = []           # a key is a list whose ':' was forgotten
    path_db    = {}
    cursor.skip(1)
    while True:
        _skip_blank(cursor)
        if _step_foreign(cursor, file, found_list): continue
        if cursor.at_end():
            fault_list.append(ParseFault(
                E_ParseFault.SYNTAX, file, cursor.position(),
                "unterminated columns of '%s': ']' missing" % key))
            return None
        if cursor.peek() == "]":
            cursor.skip(1)
            break
        position = cursor.position()
        quoted_f = cursor.peek() == '"'
        name     = _parse_key(cursor, file, found_list)
        if name is None:
            cell_list.append(None)
            cursor.skip_entry("]")
            continue
        found = _rest_of_line_free(cursor, "]")
        if _step_foreign(cursor, file, found_list):
            found = _rest_of_line_free(cursor, "]")
            if found is not None: cursor.skip_unquoted()
        elif found is not None:
            cursor.i_col = _blank_end(cursor.text, cursor.i_col)
            fault(cursor.position(),
                  "after a column stands ',' or the line's end, not %s"
                  % _what_it_is(found))
            cursor.skip_unquoted()
        name_path = (name,) if quoted_f else tuple(name.split("."))
        message   = _column_refused(name, name_path, quoted_f, path_db)
        if message is not None: fault(position, message)
        cell_list.append(_Cell(name, quoted_f) if message is None else None)

    text = cursor.text
    k    = cursor.i_col = _blank_end(text, cursor.i_col)
    if text[k:k + 1] == ":": k = _blank_end(text, k + 1)
    elif text[k:k + 1] == "[": k = len(text)
    if text[k:k + 1] not in ("{", "["):
        fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file, cursor.position(),
            "behind the columns of '%s' stand its rows, '{' or ': ['; a "
            "list is written '%s: [ ... ]'" % (key, key)))
        return None
    if not cell_list: fault(cursor.position(), "a table has a column")
    fault_list.extend(found_list)
    return _Rows(cell_list, bool(found_list), text[k:k + 1] == "[")


def _column_refused(name, name_path, quoted_f, path_db):
    """RETURN: str, why the key 'name', the path 'name_path', is no column
    beside those of 'path_db'; None, it is one, and 'path_db' has taken it.

    'path_db': every path a column states or leads through -> (the column's
    name, True where the path is the whole of it). Asked, never walked: the
    work of a further column does not grow with their number."""
    if not quoted_f and name_path[0] in ("given", "variants", "include"):
        return "'%s' is no column; a key of that name carries quotes: " \
               "\"%s\"" % (name, name)
    if not all(name_path):
        return "'%s' is no path: a name is missing beside a dot" % name
    lead_list = [name_path[:k] for k in range(1, len(name_path))]
    other     = path_db.get(name_path)
    if other is not None and other[1]:
        return "column '%s' stands twice" % name
    if other is None:
        other = next((path_db[lead] for lead in lead_list
                      if lead in path_db and path_db[lead][1]), None)
    if other is not None:
        return "column '%s' and column '%s' state the same member" \
               % (name, other[0])
    for lead in lead_list: path_db.setdefault(lead, (name, False))
    path_db[name_path] = (name, True)
    return None


def _parse_row_list(cursor, rows, file, fault_list, scope, path):
    """RETURN: ListNode, the rows of a folded table up to ']', an object
    each. A generator, run by '_driven'."""
    position = cursor.position()
    row_list = []
    cursor.skip(1)
    while True:
        _skip_blank(cursor)
        if _step_foreign(cursor, file, fault_list): continue
        if cursor.at_end() or cursor.peek() == "}":
            fault_list.append(ParseFault(
                E_ParseFault.SYNTAX, file, cursor.position(),
                "unterminated table: ']' missing"
                + ("" if cursor.at_end() else " before '}'")))
            break
        if cursor.peek() == "]":
            cursor.skip(1)
            break
        if cursor.peek() == "@":
            _refused_section(cursor, rows, file, fault_list)
            continue
        if cursor.peek() != "[":
            fault_list.append(ParseFault(
                E_ParseFault.SYNTAX, file, cursor.position(),
                "a row of a table is written '[ ... ]', a cell per column"))
            _skip_block(cursor, "]")
            continue
        cursor.skip(1)
        line = cursor.i_line
        row_list.append((yield _parse_row(
            cursor, rows, file, fault_list, scope,
            path=cursor.child(path, len(row_list)))))
        if cursor.i_line >= cursor.line_n \
           or (cursor.i_col == 0 and cursor.i_line > line): continue
        found = _rest_of_line_free(cursor, "]")
        if found is not None and found not in _FOREIGN_SET and found != "}":
            cursor.i_col = _blank_end(cursor.text, cursor.i_col)
            fault_list.append(ParseFault(
                E_ParseFault.SYNTAX, file, cursor.position(),
                "after a row stands ',' or the line's end, not %s"
                % _what_it_is(found)))
            cursor.skip_unquoted()
    return ListNode(tuple(row_list), position)


def _parse_row(cursor, rows, file, fault_list, scope, into=None, path=0,
               owner=None, section=None):
    """
    RETURN: ObjectNode, the cells up to ']' as the members the columns
            name -- 'into' itself, where it is given.

    A CELL IS READ BY '_parse_entry', its column as the key: only so does a
    variant reach it (README H-86). 'owner', 'section': as '_parse_body'
    takes them. A generator, run by '_driven'.
    """
    result = ObjectNode(cursor.position()) if into is None else into
    begin  = Position(cursor.position().line, cursor.position().column - 1)
    scope  = (result, scope)
    if owner is None: owner = (result, path)
    level     = {"namespace": None, "first": None, "names": set(),
                 "sections": {}}
    cell_list = rows.cell_list
    n         = 0                 # cells read
    fault_f   = rows.fault_f      # the count is not held against the row
    line      = cursor.i_line
    while True:
        _skip_blank(cursor)
        if _step_foreign(cursor, file, fault_list): continue
        if cursor.peek() == "]":
            cursor.skip(1)
            break
        lost_f = cursor.i_line > line and _row_begins(cursor, fault_f
                                                        or n >= len(cell_list))
        if cursor.at_end() or cursor.peek() == "}" or lost_f:
            #  THE NEXT ROW, or what holds the table, begins: the ']' is
            #  missing -- said once, and never where a fault ate it.
            if not (lost_f and fault_f and not rows.fault_f):
                fault_list.append(ParseFault(
                    E_ParseFault.SYNTAX, file, begin,
                    "unterminated row: ']' missing"))
            if lost_f: cursor.restore((cursor.i_line, 0))
            fault_f = True
            break
        fault_n = len(fault_list)
        before  = (cursor.i_line, cursor.i_col)
        line    = cursor.i_line
        cell    = cell_list[n] if n < len(cell_list) else None
        if cursor.peek() == "@":
            _refused_section(cursor, rows, file, fault_list)
        elif cell is None:
            if n >= len(cell_list) and not fault_f:
                fault_list.append(ParseFault(
                    E_ParseFault.SYNTAX, file, cursor.position(),
                    "the row has more cells than the table columns (%d)"
                    % len(cell_list)))
            yield _parse_value(cursor, file, [], scope, in_list_f=True)
        elif section is None:
            yield _parse_entry(cursor, result, file, fault_list, scope, path,
                               None, owner, level, cell)
        else:
            yield _section_entry(cursor, section, file, fault_list, scope,
                                 path, owner, level, cell)
        n += 1
        if (cursor.i_line, cursor.i_col) == before:
            cursor.skip(1)
        elif len(fault_list) == fault_n and cursor.i_line < cursor.line_n:
            found = _rest_of_line_free(cursor, "]")
            if _step_foreign(cursor, file, fault_list):
                if _rest_of_line_free(cursor, "]") not in (None, "}"):
                    cursor.skip_unquoted()
            elif found is not None and found != "}":
                cursor.i_col = _blank_end(cursor.text, cursor.i_col)
                fault_list.append(ParseFault(
                    E_ParseFault.SYNTAX, file, cursor.position(),
                    "after a cell stands ',' or the line's end, not %s"
                    % _what_it_is(found)))
                cursor.skip_unquoted()
        if len(fault_list) > fault_n: fault_f = True
    if n < len(cell_list) and not fault_f:
        fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file, begin,
            "the row lacks %s; a cell that holds nothing is written 'null'"
            % ", ".join("'%s'" % cell.key for cell in cell_list[n:])))
    return result


def _row_begins(cursor, bare_f):
    """RETURN: True, what begins at the cursor is the table's next row and
    no cell: 'key: [' -- or a bare '[' where 'bare_f' says that no cell is
    due: behind a fault, behind the last column; False, else. The cursor
    stays."""
    if cursor.peek() == "[": return bare_f
    if cursor.peek() == "" or cursor.peek() in "]}@$!~{": return False
    place = cursor.saved()
    key   = _parse_key(cursor, "", [])
    text  = cursor.text
    k     = _blank_end(text, cursor.i_col)
    cursor.restore(place)
    return key is not None and text[k:k + 1] == ":" \
           and text[_blank_end(text, k + 1):][:1] == "["


def _refused_section(cursor, rows, file, fault_list):
    """RETURN: None. A variant section stands inside the folded table of
    'rows': a fault that names the form that adapts it, and the section is
    stepped over (README H-86)."""
    named = re.match(r"@[A-Z0-9_.]*", cursor.text[cursor.i_col:]).group()
    fault_list.append(ParseFault(
        E_ParseFault.SYNTAX, file, cursor.position(),
        "a table holds rows only; a variant adapts "
        + ("the list of rows from outside, as a whole: "
           "'%s { <table> [ ... ]: [ ... ] }'" if rows.list_f else
           "a cell from outside: "
           "'%s { <table> { <row> { <column>: ... } } }'") % named))
    _skip_block(cursor, "}]")


def _skip_block(cursor, closer_set="}"):
    """RETURN: None. Steps over what is left of a faulty entry as
    '_Cursor.skip_entry' does -- and over the '{ }' and '[ ]' it opens,
    over as many lines as they take, texts and comments passed over."""
    depth = 0
    while not cursor.at_end():
        text, k = cursor.text, cursor.i_col
        while k < len(text):
            c = text[k]
            if c == '"':
                k += 1
                while k < len(text) and text[k] != '"':
                    k += 2 if text[k] == "\\" else 1
            elif c == "#" or text.startswith("//", k): break
            elif c in "{[": depth += 1
            elif c in "}]":
                if depth == 0 and c in closer_set:
                    cursor.i_col = k
                    return
                depth -= 1
            elif c == "," and depth <= 0:
                cursor.i_col = k
                return
            k += 1
        cursor.skip_line()
        if depth <= 0: return


def _parse_list(cursor, position, file, fault_list, scope, path=0):
    """RETURN: ListNode, the items up to ']'. A generator, run by
    '_driven'."""
    item_list = []
    while True:
        _skip_blank(cursor)
        if _step_foreign(cursor, file, fault_list): continue
        if cursor.at_end():
            fault_list.append(ParseFault(
                E_ParseFault.SYNTAX, file, cursor.position(),
                "unterminated list: ']' missing"))
            break
        match cursor.peek():
            case "]":
                cursor.skip(1)
                break
            case ",":
                cursor.skip(1)
            case "}":
                #  A BRACE CLOSES THE OBJECT AROUND THE LIST: the ']' was
                #  forgotten. Said once, and the brace left to its owner --
                #  read as a value, it was refused without being consumed,
                #  and the loop asked it again for ever.
                fault_list.append(ParseFault(
                    E_ParseFault.SYNTAX, file, cursor.position(),
                    "unterminated list: ']' missing before '}'"))
                break
            case _:
                before = (cursor.i_line, cursor.i_col)
                item = yield _parse_value(cursor, file, fault_list, scope,
                                          in_list_f=True,
                                          path=cursor.child(path, len(item_list)))
                if item is not None: item_list.append(item)
                #  NO VALUE READ AND NOTHING CONSUMED: step over the
                #  character the value refused, or the loop never ends.
                if item is None and (cursor.i_line, cursor.i_col) == before:
                    cursor.skip(1)
                elif item is not None and cursor.i_line < cursor.line_n:
                    found = _rest_of_line_free(cursor, "]")
                    if _step_foreign(cursor, file, fault_list):
                        if _rest_of_line_free(cursor, "]") not in (None, "}"):
                            cursor.skip_unquoted()
                    elif found is not None and found != "}":
                        fault_list.append(ParseFault(
                            E_ParseFault.SYNTAX, file, Position(
                                cursor.position().line,
                                cursor.position().column
                                + _blank_end(cursor.text, cursor.i_col)
                                - cursor.i_col),
                            "after an item stands ',' or the line's end, "
                            "not %s" % _what_it_is(found)))
                        #  THE JUNK IS ONE FAULT: stepped over to the next
                        #  ',', closer or line end -- read as the next item,
                        #  '[1 zz]' and '[k: 1]' said two (2026-12-20).
                        cursor.i_col = _blank_end(cursor.text, cursor.i_col)
                        cursor.skip_unquoted()
    return ListNode(tuple(item_list), position)


def _parse_joined(cursor, position, file, fault_list, scope, path=0):
    """
    RETURN: ListNode, the LIST RELATION '~[ ... ]' (ruled 2026-12-21): the
                      items in the order written, every '{name}' replaced
                      by the items of the LIST the key 'name' holds above
                      this place (H-23); 'form' the text as written.
            None, it is faulty (faults recorded).

    It joins, and nothing else: no item is taken out, none reordered. An
    item that is no '{name}' is a value as in a list. A generator, run by
    '_driven'.
    """
    begin_line, begin_col = cursor.i_line, cursor.i_col
    cursor.skip(2)                                          # '~['
    item_list, faulty_f = [], False
    while True:
        _skip_blank(cursor)
        if _step_foreign(cursor, file, fault_list):
            faulty_f = True
            continue
        if cursor.at_end():
            fault_list.append(ParseFault(
                E_ParseFault.SYNTAX, file, cursor.position(),
                "unterminated list: ']' missing"))
            return None
        c = cursor.peek()
        if c == "]":
            cursor.skip(1)
            break
        if c == ",":
            cursor.skip(1)
            continue
        if c == "}":
            fault_list.append(ParseFault(
                E_ParseFault.SYNTAX, file, cursor.position(),
                "unterminated list: ']' missing before '}'"))
            return None
        before = (cursor.i_line, cursor.i_col)
        if c == "{":
            line  = cursor.line_list[cursor.i_line]
            where = lambda i, line=line: Position(line.line,
                                                  line.column_offset + i + 1)
            name, end = _name_at(cursor.text, cursor.i_col, file, where,
                                 fault_list)
            at = where(cursor.i_col)
            cursor.i_col = end
            if name is None:
                faulty_f = True
            else:
                node = _lookup(name, scope)
                if node is None:
                    fault_list.append(ParseFault(
                        E_ParseFault.SYNTAX, file, at,
                        _not_found(name, scope)))
                    faulty_f = True
                elif not isinstance(node, ListNode):
                    fault_list.append(ParseFault(
                        E_ParseFault.SYNTAX, file, at,
                        "'{%s}' holds %s; a list relation joins lists only"
                        % (name, _kind_text(node))))
                    faulty_f = True
                else:
                    item_list.extend(node.item_list)
        else:
            item = yield _parse_value(cursor, file, fault_list, scope,
                                      in_list_f=True,
                                      path=cursor.child(path, len(item_list)))
            if item is None:
                faulty_f = True
                if (cursor.i_line, cursor.i_col) == before: cursor.skip(1)
                continue
            item_list.append(item)
        if cursor.i_line < cursor.line_n:
            found = _rest_of_line_free(cursor, "]")
            if _step_foreign(cursor, file, fault_list):
                faulty_f = True
                if _rest_of_line_free(cursor, "]") not in (None, "}"):
                    cursor.skip_unquoted()
            elif found is not None and found != "}":
                fault_list.append(ParseFault(
                    E_ParseFault.SYNTAX, file, Position(
                        cursor.position().line,
                        cursor.position().column
                        + _blank_end(cursor.text, cursor.i_col)
                        - cursor.i_col),
                    "after an item stands ',' or the line's end, not %s"
                    % _what_it_is(found)))
                faulty_f = True
                cursor.i_col = _blank_end(cursor.text, cursor.i_col)
                cursor.skip_unquoted()
    if faulty_f: return None
    return ListNode(tuple(item_list), position,
                    _form_text(cursor, begin_line, begin_col))


def _parse_triple_quoted(cursor, file, fault_list):
    """
    RETURN: str,  the text between three double quotes and the next
                  three, over as many lines as it takes, taken AS
                  WRITTEN (no escape is resolved) and then laid out as a
                  docstring is: the indentation common to its lines
                  removed, blank lines at its beginning and end dropped
                  ('inspect.cleandoc').
            None, no closing three quotes stand before the text's end
                  (fault recorded).
    """
    begin = cursor.position()
    cursor.skip(3)
    piece_list = []
    while not cursor.at_end():
        text = cursor.text
        end  = text.find(_TRIPLE_QUOTE, cursor.i_col)
        if end >= 0:
            piece_list.append(text[cursor.i_col:end])
            cursor.i_col = end + 3
            return cleandoc("\n".join(piece_list))
        piece_list.append(text[cursor.i_col:])
        cursor.skip_line()
    fault_list.append(ParseFault(
        E_ParseFault.SYNTAX, file, begin,
        "unterminated triple-quoted string: closing '\"\"\"' missing"))
    return None


def _parse_quoted(cursor, file, fault_list, reference_f=False):
    """
    RETURN: str,  the string's content, escapes resolved -- with
                  'reference_f' (a template) what stands between '{' and
                  its '}' AS WRITTEN: there a double quote opens a key and
                  ends no string (intend/61, ruled 2026-12-19).
            None, the string is unterminated at its line's end, or holds a
                  backslash that is no escape (fault recorded; the
                  cursor stands behind the closing quote).

    The common case -- a string with no backslash in it -- is taken in one
    step: the closing quote is FOUND rather than walked to.
    """
    begin = cursor.position()
    text  = cursor.text
    i     = cursor.i_col + 1                       # past the opening quote

    match = _QUOTED_PLAIN_RE.match(text, i)
    if match is not None and not (reference_f and "{" in match.group(1)):
        cursor.i_col = match.end()
        return match.group(1)

    piece_list = []
    faulty_f   = False
    while True:
        if i >= len(text):
            fault_list.append(ParseFault(
                E_ParseFault.SYNTAX, file, begin, "unterminated string"))
            cursor.i_col = i
            return None
        c = text[i]
        match c:
            case '"':
                cursor.i_col = i + 1
                return None if faulty_f else "".join(piece_list)
            case "\\" if i + 1 < len(text) and text[i + 1] in _ESCAPE_DB:
                piece_list.append(_ESCAPE_DB[text[i + 1]])
                i += 2
            case "\\" if i + 1 < len(text):
                #  NO ESCAPE: '\q', '\u00e9', 'C:\data'. MEASURED before
                #  (2026-12-18): the backslash was dropped in silence, and
                #  "C:\data" read 'C:data'; "C:\temp" is a TAB (intend/61 #1).
                line = cursor.line_list[cursor.i_line]
                fault_list.append(ParseFault(
                    E_ParseFault.SYNTAX, file,
                    Position(line.line, line.column_offset + i + 1),
                    "'\\%s' is no escape; a backslash is written '\\\\'"
                    % text[i + 1]))
                faulty_f = True
                i += 2
            case "\\":
                i += 1                     # at the line's end: unterminated
            case "{" if reference_f and not text.startswith("{{", i):
                end = _reference_end(text, i)
                if end == -1:
                    #  NOTHING BEHIND IT CAN BE TOLD from the string any
                    #  more: said once, and the line is left.
                    line = cursor.line_list[cursor.i_line]
                    fault_list.append(ParseFault(
                        E_ParseFault.SYNTAX, file,
                        Position(line.line, line.column_offset + i + 1),
                        "'{' opens no name: '}' missing; a brace is "
                        "written '{{'"))
                    cursor.i_col = len(text)
                    return None
                else:
                    piece_list.append(text[i:end + 1])
                    i = end + 1
            case "{" if reference_f:
                piece_list.append("{{")
                i += 2
            case _:
                piece_list.append(c)
                i += 1


@dataclass(frozen=True, slots=True)
class _Self:
    """In a scope: the entry of a section being read for 'key' -- '{key}'
    names the general value 'node'; None, where none stands above."""
    key:  str
    node: object


def _lookup(name, scope):
    """
    RETURN: ScalarNode | ListNode | ObjectNode, the value of the key the
            '_Name' 'name' stands for, stated ABOVE this place, looked up
            from the innermost object outwards; in a section's entry,
            '{key}' of its own key is the GENERAL value ('_Self').
            None, no key of that name stands above, in this file -- for
            a section's own key: none stands above the section.
    """
    path = name.path
    while scope:
        object_node, scope = scope
        if isinstance(object_node, _Self):
            if path == (object_node.key,):
                return object_node.node
            continue
        entry = _member(object_node, path[0])
        if entry is None: continue
        #  THE FIRST NAME decides where the path begins; the rest is
        #  followed from there, member by member.
        for further in path[1:]:
            if not isinstance(entry.node, ObjectNode): return None
            entry = _member(entry.node, further)
            if entry is None: return None
        return entry.node
    return None


def _member(object_node, name):
    """RETURN: Entry | None, the member 'name' of 'object_node': an entry
    of it first, then a key of its 'given { }' block."""
    entry = object_node.get(name)
    if entry is None and object_node.given is not None:
        entry = object_node.given.get(name)
    return entry


@dataclass(frozen=True, slots=True)
class _Name:
    """What stands between the braces of a reference: 'shown' as written
    (quotes included), 'path' the keys it names, outermost first -- one
    for a key in quotes, one per dot-parted name of a bare one."""
    shown: str
    path:  tuple

    def key(self):
        """RETURN: str, the key the name stands for, as a fault says it."""
        return ".".join(self.path)

    def __str__(self):
        """RETURN: str, the name as written."""
        return self.shown


def _kind_text(node):
    """RETURN: str, what a node holds, as a fault names it: 'a string',
    'an integer', 'a float', 'a boolean', 'nothing', 'an object', 'a
    list'."""
    if isinstance(node, ObjectNode): return "an object"
    if isinstance(node, ListNode):   return "a list"
    value = node.value
    if value is None:                return "nothing"
    if isinstance(value, bool):      return "a boolean"
    if isinstance(value, int):       return "an integer"
    if isinstance(value, float):     return "a float"
    return "a string"


def _name_at(text, i, file, position_of, fault_list):
    """
    RETURN: [0] _Name | None, the key named between '{' at 'i' and its
                '}'; None where none stands there (fault recorded).
            [1] int, the index behind the closing '}' -- or behind the
                text where it never closes.

    A NAME IS A KEY, WRITTEN AS A KEY IS WRITTEN, AND NOTHING ELSE
    (intend/61, ruled 2026-12-18 and -19): bare, as a bare key is -- a
    blank inside it belongs to it, a dot parts a path -- or in double
    quotes, with a string's escapes. No blank beside it, no expression,
    no format. 'position_of(i)' gives the place of index 'i'
    for a fault.
    """
    end = _reference_end(text, i)
    if end == -1:
        fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file, position_of(i),
            "'{' opens no name: '}' missing; a brace is written '{{'"))
        return None, len(text)
    shown = text[i + 1:end]
    path  = None
    k     = _foreign_index(text, i + 1, end)
    if k != -1:
        fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file, position_of(k), _foreign_text(text[k])))
        return None, end + 1
    if len(shown) >= 2 and shown[0] == '"' and shown[-1] == '"':
        key = _unescaped(shown[1:-1])
        if key: path = (key,)
    elif shown and shown[0] not in " \t" and _bare_key(shown, 0) == shown \
         and not all(c in _OPERATOR_CHARACTER_SET for c in shown) \
         and all(shown.split(".")):
        path = tuple(shown.split("."))
    if path is None:
        fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file, position_of(i),
            "'{%s}' names no key: between the braces stands a key and "
            "nothing else" % shown))
        return None, end + 1
    return _Name(shown, path), end + 1


def _reference_end(text, i):
    """
    RETURN: int, the index of the '}' that closes the '{' at 'i'. Inside
                 the braces a double quote opens a KEY in quotes, which
                 runs to its own closing quote (an escaped one inside it
                 is no end).
            -1,  the brace, or the key in quotes, never closes.
    """
    k, n = i + 1, len(text)
    if k < n and text[k] == '"':
        k += 1
        while k < n and text[k] != '"':
            k += 2 if text[k] == "\\" else 1
        if k >= n: return -1
        k += 1
    while k < n and text[k] != "}":
        if text[k] == '"': return -1
        k += 1
    return k if k < n else -1


def _unescaped(text):
    """
    RETURN: str,  'text' with a string's escapes resolved.
            None, it holds a backslash that is no escape, or a double
                  quote that is not escaped.
    """
    piece_list = []
    k, n = 0, len(text)
    while k < n:
        c = text[k]
        if c == '"': return None
        if c != "\\":
            piece_list.append(c); k += 1; continue
        if k + 1 >= n or text[k + 1] not in _ESCAPE_DB: return None
        piece_list.append(_ESCAPE_DB[text[k + 1]]); k += 2
    return "".join(piece_list)


def _parse_template(cursor, position, file, fault_list, scope):
    """
    RETURN: ScalarNode, the string '$"..."' or '$\"\"\"...\"\"\"' spells,
                        every '{name}' replaced by the STRING the key
                        'name' holds above this place; 'form' the text as
                        written.
            None, the template is faulty (fault recorded).

    The text is read as its plain form reads it -- escapes in '"...",
    as written and laid out in '\"\"\"...\"\"\"' -- and the names are
    filled in AFTER: a value filled in is never re-indented or trimmed.
    '{{' and '}}' are one brace each.
    """
    begin_line, begin_col = cursor.i_line, cursor.i_col
    line   = cursor.line_list[cursor.i_line]
    cursor.skip(1)                                          # the '$'
    triple_f = cursor.peek(1) == '"' and cursor.peek(2) == '"'
    if triple_f:
        text = _parse_triple_quoted(cursor, file, fault_list)
        #  A text of several lines is laid out before it is read: a fault
        #  inside it is placed at its beginning.
        position_of = lambda i: position
    else:
        before = len(fault_list)
        text   = _parse_quoted(cursor, file, fault_list, reference_f=True)
        #  WHERE A CHARACTER OF THE TEXT STANDS: the text holds no escape
        #  where it is placed by index (a template with an escape places
        #  its faults at its beginning).
        raw_f  = text is not None and len(fault_list) == before \
                 and cursor.i_line == begin_line \
                 and cursor.i_col - begin_col - 3 == len(text)
        position_of = (lambda i: Position(line.line,
                                          line.column_offset + begin_col
                                          + 3 + i)) if raw_f \
                      else (lambda i: position)
    if text is None: return None
    form = _form_text(cursor, begin_line, begin_col)

    piece_list = []
    faulty_f   = False
    i, n       = 0, len(text)
    while i < n:
        c = text[i]
        if c == "{" and text.startswith("{{", i):
            piece_list.append("{"); i += 2; continue
        if c == "}" and text.startswith("}}", i):
            piece_list.append("}"); i += 2; continue
        if c == "}":
            fault_list.append(ParseFault(
                E_ParseFault.SYNTAX, file, position_of(i),
                "a lone '}': a brace is written '}}'"))
            faulty_f = True; i += 1; continue
        if c != "{":
            piece_list.append(c); i += 1; continue
        name, i_next = _name_at(text, i, file, position_of, fault_list)
        if name is None:
            faulty_f = True; i = i_next; continue
        node = _lookup(name, scope)
        if node is None:
            fault_list.append(ParseFault(
                E_ParseFault.SYNTAX, file, position_of(i),
                _not_found(name, scope)))
            faulty_f = True
        elif not isinstance(node, ScalarNode) \
             or not isinstance(node.value, str):
            fault_list.append(ParseFault(
                E_ParseFault.SYNTAX, file, position_of(i),
                "'{%s}' holds %s; a template fills in strings only"
                % (name, _kind_text(node))))
            faulty_f = True
        else:
            piece_list.append(node.value)
        i = i_next
    if faulty_f: return None
    return ScalarNode("".join(piece_list), position, form)


def _form_text(cursor, begin_line, begin_col):
    """RETURN: str, the text as written from ('begin_line', 'begin_col')
    to the cursor; lines joined by '\n'."""
    if cursor.i_line == begin_line:
        return cursor.text[begin_col:cursor.i_col]
    piece_list = [cursor.line_list[begin_line].text[begin_col:]]
    for k in range(begin_line + 1, cursor.i_line):
        piece_list.append(cursor.line_list[k].text)
    if cursor.i_line < cursor.line_n:
        piece_list.append(cursor.text[:cursor.i_col])
    return "\n".join(piece_list)


def _expression_end(text, i):
    """
    RETURN: [0] int, the index of the double quote that ends the
                     expression beginning at 'i'; -1, none ends it. THE
                     SCAN KNOWS THE BRACES (intend/61, ruled 2026-12-19):
                     a double quote inside '{ }' opens a key.
            [1] int | None, the index of a '{' whose '}' is missing --
                     nothing behind it can be told from the expression.
    """
    n = len(text)
    while i < n:
        if text[i] == '"': return i, None
        if text[i] == "{":
            end = _reference_end(text, i)
            if end == -1: return -1, i
            i = end
        i += 1
    return -1, None


def _parse_derived(cursor, position, file, fault_list, scope):
    """
    RETURN: ScalarNode, the INTEGER '!{ ... }' computes: '+', '-', '*' and
                        parentheses over integer literals of any radix and
                        '{name}', each name an INTEGER key stated above
                        this place; 'form' the text as written.
            None, the expression is faulty (fault recorded).

    THE BRACES BOUND IT (ruled 2026-12-21: '!{ ... }', no quotes, "klar
    ueber mehrere zeilen"): it closes at the first '}' that closes no
    name, on this line or a later one; a line end inside is a blank.
    Every step stays in 64-bit signed; leaving it is a fault, nothing
    wraps (intend/61 o-5, ruled 2026-12-18). There is no division.
    """
    begin_line, begin_col = cursor.i_line, cursor.i_col
    piece_list = []           # (index in the joined text, line, column)
    chunk_list = []
    i_line, i  = cursor.i_line, cursor.i_col + 2
    joined_n   = 0
    while True:
        if i_line >= cursor.line_n:
            fault_list.append(ParseFault(
                E_ParseFault.SYNTAX, file, position,
                "unterminated expression: '}' missing"))
            cursor.restore((i_line, 0))
            return None
        line = cursor.line_list[i_line]
        text = line.text
        start, k, end = i, i, None
        while k < len(text):
            c = text[k]
            if c == "}":
                end = k
                break
            if c == "{":
                close = _reference_end(text, k)
                if close == -1:
                    fault_list.append(ParseFault(
                        E_ParseFault.SYNTAX, file,
                        Position(line.line, line.column_offset + k + 1),
                        "'{' opens no name: '}' missing"))
                    cursor.restore((i_line + 1, 0))
                    return None
                k = close
            k += 1
        stop = end if end is not None else len(text)
        piece_list.append((joined_n, line, start))
        chunk_list.append(text[start:stop])
        joined_n += stop - start + 1          # the '\n' that joins
        if end is not None:
            break
        i_line, i = i_line + 1, 0
    cursor.restore((i_line, end + 1))
    form = _form_text(cursor, begin_line, begin_col)

    def position_of(i):
        """RETURN: Position of index 'i' of the expression's joined text."""
        for at, line, column in reversed(piece_list):
            if i >= at:
                return Position(line.line, line.column_offset + column
                                + (i - at) + 1)
        return position

    parser = _Derived("\n".join(chunk_list), scope, file, position_of,
                      fault_list)
    value  = parser.result()
    return None if value is None else ScalarNode(value, position, form)


def _refused_quoted_expression(cursor, position, file, fault_list):
    """RETURN: None. '!"..."', the expression's former spelling, is
    refused, naming the one it has now (ruled 2026-12-21); the cursor
    steps over it."""
    end, _ = _expression_end(cursor.text, cursor.i_col + 2)
    fault_list.append(ParseFault(
        E_ParseFault.SYNTAX, file, position,
        "an expression is written '!{ ... }', not '!\"...\"'"))
    cursor.i_col = len(cursor.text) if end == -1 else end + 1
    return None


class _Derived:
    """The expression of '!{ ... }', read by descent on its own stack: each
    rule is a generator, run by '_driven' -- brackets nest as deep as
    memory allows (ruled 2026-12-20):

        expression = term   { ("+" | "-") term }
        term       = factor { "*" factor }
        factor     = ("+" | "-") factor | "(" expression ")"
                   | "{" name "}" | integer
    """
    __slots__ = ("text", "i", "scope", "file", "position_of",
                 "fault_list", "faulty_f")

    def __init__(self, text, scope, file, position_of, fault_list):
        """RETURN: _Derived, at the expression's first character."""
        self.text, self.i, self.scope = text, 0, scope
        self.file, self.position_of   = file, position_of
        self.fault_list, self.faulty_f = fault_list, False

    def result(self):
        """
        RETURN: int,  the value of the whole expression.
                None, it is faulty (one fault recorded).
        """
        self._blank()
        if self.i >= len(self.text):
            return self._fault(self.i, "an expression is empty")
        value = _driven(self._expression())
        if value is None: return None
        self._blank()
        if self.i < len(self.text):
            return self._unexpected()
        return value

    def _fault(self, i, message):
        """RETURN: None. Records the expression's first fault; where a
        foreign character stands at 'i', that is the fault (H-83)."""
        if self.text[i:i + 1] in _FOREIGN_SET:
            message = _foreign_text(self.text[i])
        if not self.faulty_f:
            self.fault_list.append(ParseFault(
                E_ParseFault.SYNTAX, self.file, self.position_of(i),
                message))
        self.faulty_f = True
        return None

    def _unexpected(self):
        """RETURN: None. The character here has no place."""
        c = self.text[self.i] if self.i < len(self.text) else ""
        if not c:
            return self._fault(self.i, "the expression ends too early")
        if c == "/":
            return self._fault(self.i, "'/' does not exist here: there is "
                                       "no division")
        return self._fault(self.i, "'%s' has no place in an expression" % c)

    def _blank(self):
        """RETURN: None. Skips blanks."""
        while self.i < len(self.text) and self.text[self.i] in " \t\n":
            self.i += 1

    def _checked(self, i, value):
        """RETURN: int, 'value', where it lies in 64-bit signed; None
        (fault recorded) where it does not."""
        if INT64_MIN <= value <= INT64_MAX: return value
        return self._fault(i, "the expression leaves the 64-bit signed "
                              "integers (%d .. %d)" % (INT64_MIN, INT64_MAX))

    def _expression(self):
        """RETURN: int | None, a sum of terms."""
        value = yield self._term()
        while value is not None:
            self._blank()
            if self.i >= len(self.text) or self.text[self.i] not in "+-":
                return value
            i, sign = self.i, self.text[self.i]
            self.i += 1
            right = yield self._term()
            if right is None: return None
            value = self._checked(i, value + right if sign == "+"
                                     else value - right)
        return None

    def _term(self):
        """RETURN: int | None, a product of factors."""
        value = yield self._factor()
        while value is not None:
            self._blank()
            if self.i >= len(self.text) or self.text[self.i] != "*":
                return value
            i = self.i
            self.i += 1
            right = yield self._factor()
            if right is None: return None
            value = self._checked(i, value * right)
        return None

    def _factor(self):
        """RETURN: int | None, one factor."""
        if False: yield                 # a generator on every path
        self._blank()
        if self.i >= len(self.text): return self._unexpected()
        i, c = self.i, self.text[self.i]
        if c in "+-":
            self.i += 1
            value = yield self._factor()
            if value is None: return None
            return value if c == "+" else self._checked(i, -value)
        if c == "(":
            self.i += 1
            value = yield self._expression()
            if value is None: return None
            self._blank()
            if self.i >= len(self.text) or self.text[self.i] != ")":
                return self._fault(self.i, "'(' is not closed: ')' missing")
            self.i += 1
            return value
        if c == "{":
            name, i_next = _name_at(self.text, i, self.file,
                                    self.position_of, self.fault_list)
            self.i = i_next
            if name is None:
                self.faulty_f = True
                return None
            node = _lookup(name, self.scope)
            if node is None:
                return self._fault(i, _not_found(name, self.scope))
            if not isinstance(node, ScalarNode) \
               or isinstance(node.value, bool) \
               or not isinstance(node.value, int):
                return self._fault(i, "'{%s}' holds %s; an expression "
                                      "computes with integers only"
                                      % (name, _kind_text(node)))
            return node.value
        end = i
        while end < len(self.text) \
              and (self.text[end].isascii() and self.text[end].isalnum()
                   or self.text[end] in "_."):
            end += 1
        if end == i: return self._unexpected()
        raw   = self.text[i:end]
        value = _number(raw)
        self.i = end
        if value is _NOT_A_TOKEN:
            return self._fault(i, "'%s' is no integer" % raw)
        if isinstance(value, _OutOfRange):
            return self._fault(i, value.message)
        if isinstance(value, float):
            return self._fault(i, "'%s' is a float; an expression computes "
                                  "with integers only" % raw)
        return value


def _parse_bare(cursor, position, file, fault_list, in_list_f):
    """
    RETURN: ScalarNode, the bare token here: a boolean, a number, or one
            of the spellings of nothing.
            None, the token is none of those (fault recorded) -- a string
            value is written in double quotes.

    A bare token ends at a blank: a value with blanks in it is a string
    and carries quotes. The run is matched in one step.
    """
    raw = _TOKEN_RE.match(cursor.text, cursor.i_col).group()

    #  A SIGN STANDING APART from its digits: '- 0.12'. A bare token ends
    #  at a blank, so the sign arrives alone; where nothing but blanks
    #  lies between it and a number, the two are one number.
    #  The two must make ONE number: '- -0.12' does not ('--0.12' spells
    #  none) and is read as what it is, a sign that stands for nothing.
    #  MEASURED before: 'n = - -1.5e3' parsed clean, the parser's private
    #  '_NOT_A_TOKEN' bound as the value.
    if raw in _SIGN_SET:
        text  = cursor.text
        after = _TOKEN_RE.match(text, _blank_end(text,
                                                 cursor.i_col + 1)).group()
        if after and _number(after) is not _NOT_A_TOKEN:
            joined = _number(raw + after)
            if joined is not _NOT_A_TOKEN:
                cursor.i_col = _blank_end(text, cursor.i_col + 1) + len(after)
                if isinstance(joined, _OutOfRange):
                    fault_list.append(ParseFault(
                        E_ParseFault.SYNTAX, file, position, joined.message))
                    return None
                return ScalarNode(joined, position)

    if raw.startswith("${"):
        fault_list.append(ParseFault(
            E_ParseFault.REFUSED, file, cursor.position(),
            "substitutions '${...}' do not exist here"))
        cursor.skip_entry("}]")
        return None
    i_comment = raw.find("//")
    if i_comment != -1: raw = raw[:i_comment]
    begin = cursor.i_col
    cursor.skip(len(raw))

    if not raw:
        #  NO VALUE STANDS HERE, in a list or behind a key: an empty value
        #  is no 'null' (intend/61 o-10). MEASURED before: 'a: =1' bound
        #  null and said "after a value stands ..." of a value never read.
        fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file, position,
            "expected a value, found %s" % _what_it_is(cursor.peek())))
        cursor.skip_unquoted()
        return None

    if raw in _RETIRED_DB:
        fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file, position,
            "'%s' is no value here: write %s" % (raw, _RETIRED_DB[raw])))
        cursor.skip_unquoted()
        return None
    value = _interpret(raw)
    if value is _NOT_A_TOKEN:
        #  WHAT HOCON READS AS ONE UNQUOTED STRING is one fault, named
        #  whole: 'a: xx 1' -- "xx 1".
        cursor.skip_unquoted()
        k = _foreign_index(cursor.text, begin, cursor.i_col)
        if k != -1:
            _say_foreign(cursor, k, file, fault_list)
            return None
        fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file, position,
            'a string is written in double quotes: "%s"'
            % cursor.text[begin:cursor.i_col].rstrip(" \t")))
        return None
    if isinstance(value, _OutOfRange):
        fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file, position, value.message))
        cursor.skip_unquoted()
        return None
    return ScalarNode(value, position)


def _interpret(raw):
    """
    RETURN: None, bool, int or float -- what the bare text says; 'None'
            for the spellings of nothing.
            '_NOT_A_TOKEN', the text is no bare token at all: it is an
            unquoted string, and this language has none.
    """
    match raw:
        case _ if raw in _NULL_SET:     return None
        case _ if raw in _BOOL_DB:      return _BOOL_DB[raw]
        case _:                         return _number(raw)


class _OutOfRange:
    """A number the text spells that no value of the dialect holds."""
    __slots__ = ("message",)

    def __init__(self, message):
        """RETURN: _OutOfRange, carrying the fault's message."""
        self.message = message


def as_unsigned64(value):
    """
    RETURN: int,  the UNSIGNED reading of a 64-bit integer: its two's
                  complement pattern, 0 .. 2^64-1 (-1 reads
                  18446744073709551615). Defined for every value the
                  parser hands back.
            None, 'value' is no integer (a bool is none).
    """
    if isinstance(value, bool) or not isinstance(value, int): return None
    return value & (_UINT64_TOP - 1)


def _signed(raw, value):
    """
    RETURN: int,          'value', where it lies in 64-bit signed.
            _OutOfRange,  it does not.
    """
    if INT64_MIN <= value <= INT64_MAX: return value
    return _OutOfRange("'%s' lies beyond the 64-bit signed integers "
                       "(%d .. %d)" % (raw, INT64_MIN, INT64_MAX))


def _number(raw):
    """
    RETURN: int | float, the number the text spells, in whatever radix it
            spells it; '_' is a visual helper and enters no value.
            _OutOfRange, it spells a number no value holds: an integer
            beyond 64-bit signed, a pattern of more than 64 bits, a float
            beyond a double.
            '_NOT_A_TOKEN', the text spells no number.
    """
    body = raw[1:] if raw[:1] in _SIGN_SET else raw
    sign = -1 if raw[:1] == "-" else 1

    match body[:2]:
        case "0r" | "0R":
            value = _roman(body[2:])
            #  A refusal is a refusal: it must not be signed.
            return value if value is _NOT_A_TOKEN else sign * value
        case prefix if prefix in _RADIX_DB:
            radix = _RADIX_DB[prefix]
            digit_set = _RADIX_DIGIT_DB[radix]
            digit_text = _without_helper(body[2:], digit_set)
            if digit_text is None: return _NOT_A_TOKEN
            pattern = int(digit_text, radix)
            if pattern >= _UINT64_TOP:
                return _OutOfRange("'%s' has more than 64 bits" % raw)
            if pattern > INT64_MAX: pattern -= _UINT64_TOP  # two's complement
            return _signed(raw, sign * pattern)

    if not _DECIMAL_RE.match(raw): return _NOT_A_TOKEN
    text = raw.replace("_", "")
    if "." in text or "e" in text or "E" in text:
        value = float(text)
        if value in (float("inf"), float("-inf")):
            return _OutOfRange("'%s' lies beyond the range of a float"
                               % raw)
        return value
    return _signed(raw, int(text))


def _without_helper(text, digit_set):
    """
    RETURN: str, the text with every '_' removed.
            None, the text carries no digit, or a character that is no
            digit of this radix, or an '_' that separates nothing.
    """
    if not text or text[0] == "_" or text[-1] == "_": return None
    if "__" in text:                                  return None
    stripped = text.replace("_", "")
    if not stripped:                                  return None
    if any(c not in digit_set for c in stripped):     return None
    return stripped


def _roman(text):
    """
    RETURN: int, the number the roman numeral spells.
            '_NOT_A_TOKEN', the text is no roman numeral -- 'IIII' and
            'VX' among them: the form is the strict one.
    """
    if not text or not _ROMAN_RE.match(text): return _NOT_A_TOKEN
    total    = 0
    previous = 0
    for character in reversed(text):
        value = _ROMAN_VALUE_DB[character]
        total = total - value if value < previous else total + value
        previous = max(previous, value)
    return total


def _blank_end(text, i):
    """RETURN: int, the index of the first character at or after 'i' that
    is no blank."""
    n = len(text)
    while i < n and (text[i] == " " or text[i] == "\t"): i += 1
    return i


def _gap_end(text, i):
    """RETURN: int, the index of the first character at or after 'i' that
    is neither a blank nor foreign ('_FOREIGN_SET')."""
    n = len(text)
    while i < n and (text[i] == " " or text[i] == "\t"
                     or text[i] in _FOREIGN_SET): i += 1
    return i


def _foreign_index(text, i, end):
    """RETURN: int, the index of the first foreign character in
    'text[i:end]' that stands in no double quotes; -1, none."""
    while i < end:
        if text[i] in _FOREIGN_SET: return i
        if text[i] == '"':
            i += 1
            while i < end and text[i] != '"':
                i += 2 if text[i] == "\\" else 1
        i += 1
    return -1


def _foreign_text(c):
    """RETURN: str, the fault's message for the foreign character 'c'."""
    return "U+%04X cannot stand outside quotes and comments: a blank is a " \
           "space or a tab" % ord(c)


def _say_foreign(cursor, i, file, fault_list):
    """RETURN: None. Records the foreign character at index 'i' of the
    current line as a fault at its own place -- where the entry being read
    has named none on this line yet (README H-83)."""
    if cursor.foreign_line == cursor.i_line: return
    if not cursor.mute: cursor.foreign_line = cursor.i_line
    line = cursor.line_list[cursor.i_line]
    fault_list.append(ParseFault(
        E_ParseFault.SYNTAX, file,
        Position(line.line, line.column_offset + i + 1),
        _foreign_text(cursor.text[i])))


def _step_foreign(cursor, file, fault_list):
    """RETURN: True, a foreign character stood at the cursor, blanks before
    it passed over: it is named, and the cursor stands behind it, further
    ones and the blanks among them; False, none did, the cursor stays."""
    if cursor.i_line >= cursor.line_n: return False
    text = cursor.text
    k    = _blank_end(text, cursor.i_col)
    if k >= len(text) or text[k] not in _FOREIGN_SET: return False
    _say_foreign(cursor, k, file, fault_list)
    cursor.i_col = _gap_end(text, k)
    return True


def _skip_space(cursor):
    """RETURN: None. Skips blanks and comments on the current line.

    Written flat, against the line's own text: this is the most called
    function of the parser, and a call into 'peek' per character was the
    parse's largest single cost.
    """
    text = cursor.text
    n    = len(text)
    i    = cursor.i_col
    while i < n and (text[i] == " " or text[i] == "\t"): i += 1
    cursor.i_col = i
    if i < n and (text[i] == "#" or text.startswith("//", i)):
        cursor.skip_line()


def _skip_blank(cursor):
    """RETURN: None. Skips blanks, newlines, commas and comments.

    A line whose remainder is blank, or which turns out to be a comment,
    is left in one step rather than a character at a time.
    """
    while cursor.i_line < cursor.line_n:
        text = cursor.text
        n    = len(text)
        i    = cursor.i_col
        while i < n and (text[i] == " " or text[i] == "\t"
                         or text[i] == ","): i += 1
        if i >= n:
            cursor.skip_line()
            continue
        cursor.i_col = i
        c = text[i]
        if c == "#" or (c == "/" and text.startswith("//", i)):
            cursor.skip_line()
            continue
        return
