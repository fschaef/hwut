"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: Parse the HOCON subset of the specification language into the
         ANNOTATED TREE: every key, every value and every block carries its
         file-relative position.

hwut READS ITS OWN CONFIGURATION WITH IT, and it is OFFERED to test
authors (ruled 2026-12-14): it stands in 'auxiliary', below every layer
that reads a conf -- exploration, the bookkeeper's revision -- and the
Python port of the test-writing support reaches it by its PACKAGE NAME
('support/test_writing/python/hwut_hocon.py'), never by a path. Every
supported language is given a parser that behaves the same way. It
depends on nothing but the standard library, and names no engine type.

THE SUBSET: nested objects, lists, numbers, booleans (true/false/yes/no),
the spellings of nothing, '#' and '//' comments, '=' or ':' before a value,
a brace directly after a key. A dot inside a key is a literal character,
never a path -- 'test-gen.c' is one key.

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
raises. The annotated tree lives between this parser and the validator and
nowhere else.
______________________________________________________________________________
"""
import re

from inspect     import cleandoc
from dataclasses import dataclass, field
from enum        import Enum, auto


class E_ParseFault(Enum):
    SYNTAX  = auto()    # the text does not parse
    REFUSED = auto()    # a construct that does not exist here, by name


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
       and key not in ("include", "private"):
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
    position: Position
    message:  str

    def __str__(self):
        """RETURN: str, 'file:line:column: KIND: message'."""
        return "%s:%s: %s: %s" % (self.file, self.position,
                                  self.kind.name, self.message)


@dataclass(frozen=True, slots=True)
class SourceLine:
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
#  cheap.
_TOKEN_RE = re.compile(r'[^\s{}\[\]=,:"#]*')

#  A BARE KEY FOLLOWS HOCON'S UNQUOTED TEXT (intend/61 o-10, ruled
#  2026-12-19): none of these characters, no '//', no line end; a blank
#  INSIDE it is part of the key ('a b c: 1' is the key "a b c"), a blank
#  at its ends is not.
_KEY_STOP_SET = frozenset('$"{}[]:=,+#`^?!@*&\\')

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
_TRIPLE_QUOTE = '"' * 3




@dataclass(frozen=True, slots=True)
class ScalarNode:
    """One scalar value: str, int, float or bool -- the FINAL value.
    'form' is the text as written where the value was made from other
    keys ('$"..."', '$\"\"\"...\"\"\"', '!"..."'); None for a value
    written as it is."""
    value:    object
    position: Position
    form:     object = None


@dataclass(frozen=True, slots=True)
class ListNode:
    """One list of nodes."""
    item_list: tuple
    position:  Position


@dataclass(frozen=True, slots=True)
class Entry:
    """One key with its value inside an object."""
    key:          str
    key_position: Position
    node:         object


@dataclass(slots=True)
class ObjectNode:
    """One object: ordered entries, duplicate keys refused at parse.
    'private' is the object of its 'private { }' block (intend/61 o-7):
    keys that templates and expressions below may name, and that are
    no entries -- no consumer meets them. None, the object states none."""
    position:   Position
    entry_list: list = field(default_factory=list)
    private:    object = None

    def get(self, key):
        """
        RETURN: Entry, the entry named 'key'.
                None,  no such entry.
        """
        for entry in self.entry_list:
            if entry.key == key: return entry
        return None

    def keys(self):
        """RETURN: list[str], the keys in written order."""
        return [entry.key for entry in self.entry_list]


class _Cursor:
    """Walks a list of SourceLines character by character; every position
    it reports is file-relative through the lines' offsets.

    The current line's text is held in a slot: every 'peek' would otherwise
    index the line list and the dataclass to reach the same string.
    """
    __slots__ = ("line_list", "line_n", "i_line", "i_col", "text")

    def __init__(self, line_list):
        """RETURN: _Cursor at the first character."""
        self.line_list = line_list
        self.line_n    = len(line_list)
        self.i_line    = 0
        self.i_col     = 0
        self.text      = line_list[0].text if line_list else ""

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


def parse(line_list, file):
    """
    RETURN: [0] ObjectNode, the document -- every entry of the outermost
                            level; possibly empty.
            [1] list[Fault], every fault found; empty on a clean parse.

    'line_list' are SourceLines; 'file' names the file for faults.
    """
    fault_list = []
    cursor     = _Cursor(line_list)
    document   = _parse_body(cursor, None, file, fault_list, ())
    return document, fault_list


def _parse_body(cursor, terminator, file, fault_list, scope, into=None):
    """
    RETURN: ObjectNode, the entries up to 'terminator' ('}' or None for
            the end of the text) -- 'into' itself where it is given: the
            body then DESCRIBES FURTHER MEMBERS of an object that stands
            (intend/61 o-10, ruled 2026-12-19).

    'scope' are the objects around this one, outermost first: where a
    name in '$"{...}"' or '!"{...}"' is looked up (intend/61 2.2).
    """
    result = ObjectNode(cursor.position()) if into is None else into
    scope  = scope + (result,)
    while True:
        _skip_blank(cursor)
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
                _parse_entry(cursor, result, file, fault_list, scope)
                if cursor.i_col == 0 and cursor.i_line > line_before:
                    continue                   # it left its line already
                if cursor.i_line >= cursor.line_n: continue
                #  A '}' BEHIND A VALUE is no separator's business: it closes
                #  this object, or the body says "unmatched '}'" itself.
                found = _rest_of_line_free(cursor, "}")
                if found is not None:
                    fault_list.append(ParseFault(
                        E_ParseFault.SYNTAX, file, Position(
                            cursor.position().line,
                            cursor.position().column
                            + _blank_end(cursor.text, cursor.i_col)
                            - cursor.i_col),
                        "after a value stands ',' or the line's end, not "
                        "%s" % _what_it_is(found)))
                    cursor.skip_entry()


def _parse_entry(cursor, object_node, file, fault_list, scope):
    """RETURN: None. Parses one 'key: value' pair into 'object_node';
    faults recover at the next line, or at the '}' that closes the object
    on the fault's line ('_Cursor.skip_entry')."""
    key_position = cursor.position()
    quoted_f     = cursor.peek() == '"'
    key          = _parse_key(cursor, file, fault_list)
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
    cursor.i_col = _blank_end(cursor.text, cursor.i_col)

    match cursor.peek():
        case ":":
            cursor.skip(1)
            if _value_missing(cursor.text, cursor.i_col):
                #  A BINDER WITH NO VALUE (intend/61 o-10, ruled
                #  2026-12-19): nothing is written 'null'.
                fault_list.append(ParseFault(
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
            written = re.split(r"[:{=]", written, maxsplit=1)[0].strip()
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

    #  A DOT IN A BARE KEY IS A PATH, as in HOCON (intend/61 o-10, ruled
    #  2026-12-19): 'a.b.c: 1' states the member 'c' of 'b' of 'a'. A key in
    #  quotes is one key, dots and all.
    path = (key,) if quoted_f or "." not in key else tuple(key.split("."))
    if not all(path):
        fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file, key_position,
            "'%s' is no path: a name is missing beside a dot" % key))
        cursor.skip_entry()
        return
    for k, name in enumerate(path[:-1]):
        object_node = _member_object(object_node, name, quoted_f, key,
                                     key_position, file, fault_list)
        if object_node is None:
            cursor.skip_entry()
            return
        scope = scope + (object_node,)
    name = path[-1]

    if name == "private" and not quoted_f:
        #  THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates and
        #  expressions below, part of no result.
        if cursor.peek() != "{":
            _parse_value(cursor, file, fault_list, scope)
            fault_list.append(ParseFault(
                E_ParseFault.SYNTAX, file, key_position,
                "'private' holds the keys that templates and expressions "
                "name; it is written 'private { ... }'"))
            return
        if object_node.private is None:
            object_node.private = ObjectNode(key_position)
        cursor.skip(1)
        _parse_body(cursor, "}", file, fault_list, scope,
                    into=object_node.private)
        return

    standing = object_node.get(name)
    if cursor.peek() == "{" and standing is not None \
       and isinstance(standing.node, ObjectNode):
        #  FURTHER MEMBERS OF AN OBJECT THAT STANDS: described, not merged;
        #  a member stated twice is refused inside, as any key is.
        cursor.skip(1)
        _parse_body(cursor, "}", file, fault_list, scope, into=standing.node)
        return

    node = _parse_value(cursor, file, fault_list, scope)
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
    if name == "private" and not quoted_f:
        if object_node.private is None:
            object_node.private = ObjectNode(key_position)
        return object_node.private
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
                 up to the first character of '_KEY_STOP_SET', a '//' or
                 the line's end, blanks at its end dropped. Empty where none
                 begins there.
    """
    k, n = i, len(text)
    while k < n and text[k] not in _KEY_STOP_SET \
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


def _parse_value(cursor, file, fault_list, scope, in_list_f=False):
    """
    RETURN: ScalarNode | ListNode | ObjectNode, the value here.
            None, nothing usable stands here (fault recorded).

    'in_list_f' says an empty value is a fault rather than null: inside a
    list there is no key it could belong to.
    """
    _skip_space(cursor)
    position = cursor.position()

    match cursor.peek():
        case "{":
            cursor.skip(1)
            return _parse_body(cursor, "}", file, fault_list, scope)
        case "[":
            cursor.skip(1)
            return _parse_list(cursor, position, file, fault_list, scope)
        case "$" if cursor.peek(1) == '"':
            return _parse_template(cursor, position, file, fault_list,
                                   scope)
        case "!" if cursor.peek(1) == '"':
            return _parse_derived(cursor, position, file, fault_list,
                                  scope)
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


def _parse_list(cursor, position, file, fault_list, scope):
    """RETURN: ListNode, the items up to ']'."""
    item_list = []
    while True:
        _skip_blank(cursor)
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
                item = _parse_value(cursor, file, fault_list, scope,
                                    in_list_f=True)
                if item is not None: item_list.append(item)
                #  NO VALUE READ AND NOTHING CONSUMED: step over the
                #  character the value refused, or the loop never ends.
                if item is None and (cursor.i_line, cursor.i_col) == before:
                    cursor.skip(1)
                elif item is not None and cursor.i_line < cursor.line_n:
                    found = _rest_of_line_free(cursor, "]")
                    if found is not None and found != "}":
                        fault_list.append(ParseFault(
                            E_ParseFault.SYNTAX, file, Position(
                                cursor.position().line,
                                cursor.position().column
                                + _blank_end(cursor.text, cursor.i_col)
                                - cursor.i_col),
                            "after an item stands ',' or the line's end, "
                            "not %s" % _what_it_is(found)))
                        _skip_space(cursor)
                        if cursor.i_line < cursor.line_n \
                           and cursor.peek() not in ("]", "}"):
                            cursor.i_col = _blank_end(cursor.text,
                                                      cursor.i_col)
    return ListNode(tuple(item_list), position)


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


def _lookup(name, scope):
    """
    RETURN: ScalarNode | ListNode | ObjectNode, the value of the key the
            '_Name' 'name' stands for, stated ABOVE this place, looked up
            from the innermost object outwards.
            None, no key of that name stands above, in this file.
    """
    path = name.path
    for object_node in reversed(scope):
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
    of it first, then a key of its 'private { }' block."""
    entry = object_node.get(name)
    if entry is None and object_node.private is not None:
        entry = object_node.private.get(name)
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
                "'{%s}': no key '%s' stands above, in this file"
                % (name, name.key())))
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
    RETURN: ScalarNode, the INTEGER '!"..."' computes: '+', '-', '*' and
                        parentheses over integer literals of any radix and
                        '{name}', each name an INTEGER key stated above
                        this place; 'form' the text as written.
            None, the expression is faulty (fault recorded).

    Every step stays in 64-bit signed; leaving it is a fault, nothing
    wraps (intend/61 o-5, ruled 2026-12-18). There is no division.
    """
    begin_col = cursor.i_col
    line      = cursor.line_list[cursor.i_line]
    text      = cursor.text
    end, open_i = _expression_end(text, begin_col + 2)
    if open_i is not None:
        fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file,
            Position(line.line, line.column_offset + open_i + 1),
            "'{' opens no name: '}' missing; a brace is written '{{'"))
        cursor.i_col = len(text)
        return None
    if end == -1:
        fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file, position, "unterminated expression"))
        cursor.i_col = len(text)
        return None
    cursor.i_col = end + 1
    form = text[begin_col:end + 1]

    def position_of(i):
        """RETURN: Position of index 'i' of the expression's text."""
        return Position(line.line, line.column_offset + begin_col + 3 + i)

    parser = _Derived(text[begin_col + 2:end], scope, file, position_of,
                      fault_list)
    value  = parser.result()
    return None if value is None else ScalarNode(value, position, form)


class _Derived:
    """The expression of '!"..."', read by recursive descent:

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
        value = self._expression()
        if value is None: return None
        self._blank()
        if self.i < len(self.text):
            return self._unexpected()
        return value

    def _fault(self, i, message):
        """RETURN: None. Records the expression's first fault."""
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
        while self.i < len(self.text) and self.text[self.i] in " \t":
            self.i += 1

    def _checked(self, i, value):
        """RETURN: int, 'value', where it lies in 64-bit signed; None
        (fault recorded) where it does not."""
        if INT64_MIN <= value <= INT64_MAX: return value
        return self._fault(i, "the expression leaves the 64-bit signed "
                              "integers (%d .. %d)" % (INT64_MIN, INT64_MAX))

    def _expression(self):
        """RETURN: int | None, a sum of terms."""
        value = self._term()
        while value is not None:
            self._blank()
            if self.i >= len(self.text) or self.text[self.i] not in "+-":
                return value
            i, sign = self.i, self.text[self.i]
            self.i += 1
            right = self._term()
            if right is None: return None
            value = self._checked(i, value + right if sign == "+"
                                     else value - right)
        return None

    def _term(self):
        """RETURN: int | None, a product of factors."""
        value = self._factor()
        while value is not None:
            self._blank()
            if self.i >= len(self.text) or self.text[self.i] != "*":
                return value
            i = self.i
            self.i += 1
            right = self._factor()
            if right is None: return None
            value = self._checked(i, value * right)
        return None

    def _factor(self):
        """RETURN: int | None, one factor."""
        self._blank()
        if self.i >= len(self.text): return self._unexpected()
        i, c = self.i, self.text[self.i]
        if c in "+-":
            self.i += 1
            value = self._factor()
            if value is None: return None
            return value if c == "+" else self._checked(i, -value)
        if c == "(":
            self.i += 1
            value = self._expression()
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
                return self._fault(i, "'{%s}': no key '%s' stands above, "
                                      "in this file" % (name, name.key()))
            if not isinstance(node, ScalarNode) \
               or isinstance(node.value, bool) \
               or not isinstance(node.value, int):
                return self._fault(i, "'{%s}' holds %s; an expression "
                                      "computes with integers only"
                                      % (name, _kind_text(node)))
            return node.value
        end = i
        while end < len(self.text) \
              and (self.text[end].isalnum() or self.text[end] in "_."):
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
    cursor.skip(len(raw))

    if not raw:
        if in_list_f:
            fault_list.append(ParseFault(
                E_ParseFault.SYNTAX, file, position,
                "expected a value, found '%s'" % cursor.peek().strip()))
            return None
        return ScalarNode(None, position)          # an empty value is null

    if raw in _RETIRED_DB:
        fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file, position,
            "'%s' is no value here: write %s" % (raw, _RETIRED_DB[raw])))
        return None
    value = _interpret(raw)
    if value is _NOT_A_TOKEN:
        fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file, position,
            'a string is written in double quotes: "%s"' % raw))
        return None
    if isinstance(value, _OutOfRange):
        fault_list.append(ParseFault(
            E_ParseFault.SYNTAX, file, position, value.message))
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
