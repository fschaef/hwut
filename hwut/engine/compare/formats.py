# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
"""
THE BANK OF FORMATS -- how an extra file named in 'output' is compared
(intend/52, ruled 2026-12-13; run O-62, O-64).

The EXTENSION decides, case ignored; nothing in a file is sniffed.

    extension            comparator   compares
    -------------------  -----------  ---------------------------------------
    .txt                 text         as stdout: every tolerance (the caller)
    .json                json         the parsed tree: object keys unordered,
                                      arrays ordered
    .csv                 csv          the rows of cells; a first line '#: ...'
                                      configures the reading (below)
    .ini                 ini          sections and keys, both unordered
    .xml                 xml          elements by name, attributes unordered,
                                      children in order, text trimmed
    a program's          program      the text with its comments removed and
    (PROGRAM_DB)                      its whitespace shrunk, per extension
    anything else        bytes        byte for byte (O-62)

NUMBERS. Where both sides hold a NUMERIC OBJECT -- a JSON number; a CSV
cell, an INI value, an XML attribute or text whose whole trimmed text is
one number -- the test's 'numeric_ratio' decides, the GOOD's value the
pole, as on stdout. Anything else compares exactly as written.

A FILE THAT DOES NOT PARSE in its format is its own verdict: its first
fault is said, with line and column where the parser gives them.

THE CSV HEAD. The file's first line may be '#: ' followed by words
'name=value' (a value may be quoted):
    sep          the field separator               default ','
    record_sep   a regular expression              default '\\r\\n|\\n'
    trim         'true': blanks around a field go  default false
    header       'true': the first row names       default false
                 the columns
    key          a column, by index or by header   default none: rows
                 name; rows are paired by it,      are ordered
                 their order free
Without it: RFC 4180 -- ',' between fields, CRLF or LF between records,
a field in double quotes may hold separators and line ends, a doubled
quote inside stands for one. The '#:' line is the CSV's alone.

PROGRAM FILES. PROGRAM_DB names, per extension, the regular expressions
of its LITERALS (kept whole: a comment marker inside a string is no
comment), of its COMMENTS (removed), and its WHITESPACE SHRINKER:
'lines' keeps the line structure and the indentation (Python, YAML),
dropping blank lines, trailing blanks and inner runs of blanks; 'flat'
turns every run of whitespace into one blank. Where one rule cannot
respect a language's literals (a heredoc, a raw string) it errs there:
the book says so.
"""
import json
import re
import xml.etree.ElementTree as ElementTree

NUMBER_RE = re.compile(
    r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?")

# -- programs: literals, comments, shrinker ---------------------------------
_DQ  = r'"(?:\\.|[^"\\\n])*"'
_SQ  = r"'(?:\\.|[^'\\\n])*'"
_BT  = r"`(?:\\.|[^`\\])*`"
_PY3 = r'(?:[rRbBuUfF]{0,2})(?:"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\')'
_SQL = r"'(?:''|[^'])*'"

_C_FAMILY    = ((_DQ, _SQ),        (r"//[^\n]*", r"/\*[\s\S]*?\*/"), "flat")
_JS_FAMILY   = ((_DQ, _SQ, _BT),   (r"//[^\n]*", r"/\*[\s\S]*?\*/"), "flat")
_HASH_FAMILY = ((_DQ, _SQ),        (r"(?<![^\s;])#[^\n]*",),         "flat")
_INDENTED    = ((_DQ, _SQ),        (r"(?<![^\s])#[^\n]*",),          "lines")
_PYTHON      = ((_PY3, _DQ, _SQ),  (r"#[^\n]*",),                    "lines")
_DASH_FAMILY = ((_SQL, _DQ),       (r"--[^\n]*", r"/\*[\s\S]*?\*/"), "flat")
_LUA         = ((_DQ, _SQ),        (r"--\[\[[\s\S]*?\]\]", r"--[^\n]*"),
                "flat")
_HASKELL     = ((_DQ,),            (r"\{-[\s\S]*?-\}", r"--[^\n]*"), "flat")

PROGRAM_DB = {
    #  the C family: '//' and '/* */'
    ".c": _C_FAMILY,  ".h": _C_FAMILY,   ".cc": _C_FAMILY, ".cpp": _C_FAMILY,
    ".cxx": _C_FAMILY, ".hpp": _C_FAMILY, ".hh": _C_FAMILY,
    ".java": _C_FAMILY, ".cs": _C_FAMILY, ".go": _C_FAMILY,
    ".rs": _C_FAMILY, ".swift": _C_FAMILY, ".kt": _C_FAMILY,
    ".scala": _C_FAMILY, ".v": _C_FAMILY, ".sv": _C_FAMILY,
    ".js": _JS_FAMILY, ".ts": _JS_FAMILY, ".mjs": _JS_FAMILY,
    #  the '#' family
    ".sh": _HASH_FAMILY, ".bash": _HASH_FAMILY, ".pl": _HASH_FAMILY,
    ".pm": _HASH_FAMILY, ".rb": _HASH_FAMILY, ".r": _HASH_FAMILY,
    ".toml": _HASH_FAMILY, ".cmake": _HASH_FAMILY, ".mk": _HASH_FAMILY,
    ".py": _PYTHON,
    ".yaml": _INDENTED, ".yml": _INDENTED,
    #  the '--' family
    ".sql": _DASH_FAMILY, ".vhd": _DASH_FAMILY, ".vhdl": _DASH_FAMILY,
    ".ada": _DASH_FAMILY, ".adb": _DASH_FAMILY, ".ads": _DASH_FAMILY,
    ".lua": _LUA, ".hs": _HASKELL,
}

FORMAT_DB = {".txt": "text", ".json": "json", ".csv": "csv",
             ".ini": "ini", ".xml": "xml"}


class FormatFault(Exception):
    """A side that does not read in its format: the message says where."""


def comparator_of(name):
    """
    RETURN: str, the comparator of the file subject 'name', by its
            extension (case ignored): 'text', 'json', 'csv', 'ini',
            'xml', 'program', or 'bytes' for every other.
    """
    lower = name.lower()
    dot   = lower.rfind(".")
    ext   = lower[dot:] if dot >= 0 else ""
    if ext in FORMAT_DB:  return FORMAT_DB[ext]
    if ext in PROGRAM_DB: return "program"
    return "bytes"


def compare(name, subject, nominal, ratio=0.0):
    """
    RETURN: (True, None),  the file subject 'name' equals its nominal in
                           its format;
            (False, str),  it does not: the sentence naming the first
                           difference, or the side that does not parse.

    'subject' and 'nominal' are texts (bytes that are not UTF-8 as
    escaped surrogates); 'ratio' the test's 'numeric_ratio'. Called for
    every comparator but 'text' and 'bytes', which the caller holds.
    """
    kind = comparator_of(name)
    tree_list = []
    for side, text in (("output", subject), ("GOOD", nominal)):
        if any("\udc80" <= c <= "\udcff" for c in text):
            return False, "'%s' (comparator: %s): the %s is not UTF-8" \
                          % (name, kind, side)
        try:
            tree_list.append(_READER_DB[kind](text, name))
        except FormatFault as fault:
            return False, "'%s' (comparator: %s): the %s does not parse " \
                          "-- %s" % (name, kind, side, fault)
    said = _DIFFER_DB[kind](tree_list[0], tree_list[1], ratio)
    if said is None: return True, None
    return False, "'%s' (comparator: %s): %s" % (name, kind, said)


def parse_fault_of(name, text):
    """
    RETURN: str, why 'text' does not read as the format of the file
                 subject 'name' -- "'r.json' (comparator: json) does not
                 parse -- ...";
            None, where it reads, or the comparator parses nothing
                 ('text', 'bytes').
    """
    kind = comparator_of(name)
    if kind not in _READER_DB: return None
    if any("\udc80" <= c <= "\udcff" for c in text):
        return "'%s' (comparator: %s) is not UTF-8" % (name, kind)
    try:
        _READER_DB[kind](text, name)
    except FormatFault as fault:
        return "'%s' (comparator: %s) does not parse -- %s" \
               % (name, kind, fault)
    return None


# -- the cells: numbers by the tolerance, the rest exactly ------------------
def number_of(text):
    """
    RETURN: float, the number the WHOLE of 'text' (trimmed) is;
            None, where it is no number.
    """
    if not isinstance(text, str): return None
    trimmed = text.strip()
    if not NUMBER_RE.fullmatch(trimmed): return None
    return float(trimmed)


def _cell_said(subject, nominal, ratio):
    """
    RETURN: None, the two values are equal -- numbers within the GOOD's
            tolerance band, anything else as written;
            str, how they differ: "'1.5' where the GOOD has '1.0'".
    """
    s, n = _number_value(subject), _number_value(nominal)
    if s is not None and n is not None:
        if abs(s - n) <= abs(n) * (ratio or 0.0): return None
    elif subject == nominal and type(subject) is type(nominal):
        return None
    return "%s where the GOOD has %s" % (_shown(subject), _shown(nominal))


def _number_value(value):
    """RETURN: float, 'value' as a number where it is a numeric object; None
    else. A JSON number is one; a string is one where it reads whole as a
    number -- except a JSON string, which 'json' marks as text."""
    if isinstance(value, bool):          return None
    if isinstance(value, (int, float)):  return float(value)
    if isinstance(value, _Text):         return None
    return number_of(value)


class _Text(str):
    """A JSON string: text, never a number, whatever it holds."""


def _shown(value):
    """RETURN: str, 'value' as the detail shows it."""
    if isinstance(value, _Text): return json.dumps(str(value))
    if isinstance(value, str):   return "'%s'" % value
    return json.dumps(value)


# -- JSON --------------------------------------------------------------------
def _read_json(text, name):
    """RETURN: the parsed JSON, strings as '_Text'; FormatFault where it
    does not parse."""
    try:
        decoder = json.JSONDecoder()
        value   = json.loads(text, object_pairs_hook=_json_object)
    except json.JSONDecodeError as error:
        raise FormatFault("%s: line %i, column %i"
                          % (error.msg, error.lineno, error.colno)) from None
    del decoder
    return _json_texts(value)


def _json_object(pair_list):
    """RETURN: dict of the pairs; FormatFault on a key given twice."""
    result = {}
    for key, value in pair_list:
        if key in result:
            raise FormatFault("key %s given twice" % json.dumps(key))
        result[key] = value
    return result


def _json_texts(value):
    """RETURN: 'value' with every string marked '_Text'."""
    if isinstance(value, str):  return _Text(value)
    if isinstance(value, list): return [_json_texts(v) for v in value]
    if isinstance(value, dict):
        return {k: _json_texts(v) for k, v in value.items()}
    return value


def _differ_json(subject, nominal, ratio, path="$"):
    """RETURN: None where equal; str, the first difference at its path."""
    if isinstance(nominal, dict) and isinstance(subject, dict):
        for key in sorted(set(nominal) | set(subject)):
            where = "%s.%s" % (path, key)
            if key not in subject: return "at %s: missing" % where
            if key not in nominal: return "at %s: not in the GOOD" % where
            said = _differ_json(subject[key], nominal[key], ratio, where)
            if said is not None: return said
        return None
    if isinstance(nominal, list) and isinstance(subject, list):
        for i, (s, n) in enumerate(zip(subject, nominal)):
            said = _differ_json(s, n, ratio, "%s[%i]" % (path, i))
            if said is not None: return said
        if len(subject) != len(nominal):
            return "at %s: %i element(s) where the GOOD has %i" \
                   % (path, len(subject), len(nominal))
        return None
    if isinstance(nominal, (dict, list)) or isinstance(subject, (dict, list)):
        return "at %s: %s where the GOOD has %s" \
               % (path, _kind(subject), _kind(nominal))
    said = _cell_said(subject, nominal, ratio)
    return None if said is None else "at %s: %s" % (path, said)


def _kind(value):
    """RETURN: str, the JSON kind of 'value'."""
    if isinstance(value, dict): return "an object"
    if isinstance(value, list): return "an array"
    return _shown(value)


# -- CSV ---------------------------------------------------------------------
class CsvSetup:
    """The reading of one CSV file: defaults (RFC 4180), or its '#:' line."""
    def __init__(self):
        self.sep, self.record_sep  = ",", r"\r\n|\n"
        self.trim_f, self.header_f = False, False
        self.key                   = None


_HEAD_WORD_RE = re.compile(
    r"""\s*([a-z_]+)\s*=\s*("(?:\\.|[^"\\])*"|'[^']*'|\S+)""")


def _csv_setup(text):
    """RETURN: (CsvSetup, str), the reading the file's '#:' line states,
    and the text after it; FormatFault for a word the head does not
    know."""
    setup = CsvSetup()
    if not text.startswith("#:"): return setup, text
    end  = re.search(r"\r\n|\n", text)
    head = text[2:end.start()] if end else text[2:]
    rest = text[end.end():] if end else ""
    position = 0
    while head[position:].strip():
        match = _HEAD_WORD_RE.match(head, position)
        if match is None:
            raise FormatFault("the '#:' line does not read at column %i"
                              % (position + 3))
        word, value = match.group(1), match.group(2)
        if value[:1] in "\"'" and len(value) >= 2:
            value = value[1:-1]
            if match.group(2)[0] == '"':
                value = value.encode("utf-8").decode("unicode_escape")
        if   word == "sep":        setup.sep        = value
        elif word == "record_sep": setup.record_sep = value
        elif word == "trim":       setup.trim_f     = value == "true"
        elif word == "header":     setup.header_f   = value == "true"
        elif word == "key":        setup.key        = value
        else:
            raise FormatFault("the '#:' line names '%s'; it takes sep, "
                              "record_sep, trim, header, key" % word)
        position = match.end()
    try:
        re.compile(setup.record_sep)
    except re.error as error:
        raise FormatFault("record_sep %s is no regular expression: %s"
                          % (json.dumps(setup.record_sep), error)) from None
    if not setup.sep:
        raise FormatFault("sep is empty")
    return setup, rest


def _read_csv(text, name):
    """RETURN: (CsvSetup, list of (line number, row)), the records of the
    file; FormatFault where a quote stays open."""
    setup, body = _csv_setup(text)
    line_offset = 1 if text.startswith("#:") else 0
    record_re   = re.compile(setup.record_sep)
    row_list, row, field = [], [], []
    i, quoted_f, line_n, row_line = 0, False, 1 + line_offset, 1 + line_offset
    at_field_start_f = True
    while i < len(body):
        c = body[i]
        if quoted_f:
            if c == '"':
                if body[i + 1:i + 2] == '"':
                    field.append('"'); i += 2; continue
                quoted_f = False; i += 1; continue
            if c == "\n": line_n += 1
            field.append(c); i += 1; continue
        if at_field_start_f and c == '"':
            quoted_f, at_field_start_f = True, False; i += 1; continue
        if body.startswith(setup.sep, i):
            row.append("".join(field)); field = []
            at_field_start_f = True; i += len(setup.sep); continue
        match = record_re.match(body, i)
        if match and match.end() > i:
            row.append("".join(field)); field = []
            row_list.append((row_line, row)); row = []
            line_n += match.group().count("\n")
            row_line = line_n
            at_field_start_f = True; i = match.end(); continue
        field.append(c); at_field_start_f = False; i += 1
    if quoted_f:
        raise FormatFault("a quote opened in the record of line %i is never "
                          "closed" % row_line)
    if field or row: row.append("".join(field)); row_list.append((row_line, row))
    if setup.trim_f:
        row_list = [(n, [f.strip() for f in r]) for n, r in row_list]
    return setup, row_list


def _differ_csv(subject, nominal, ratio):
    """RETURN: None where equal; str, the first difference -- a row and a
    column, or a row the other side lacks."""
    s_setup, s_rows = subject
    n_setup, n_rows = nominal
    if vars(s_setup) != vars(n_setup):
        return "the '#:' lines differ"
    column_list = None
    if n_setup.header_f:
        if not n_rows or not s_rows:
            return "the header row is missing"
        said = _row_said(s_rows[0][1], n_rows[0][1], None, 0.0,
                         "the header")
        if said is not None: return said
        column_list = n_rows[0][1]
        s_rows, n_rows = s_rows[1:], n_rows[1:]
    if n_setup.key is None:
        for (s_line, s_row), (n_line, n_row) in zip(s_rows, n_rows):
            said = _row_said(s_row, n_row, column_list, ratio,
                             "the record of line %i (GOOD line %i)"
                             % (s_line, n_line))
            if said is not None: return said
        if len(s_rows) != len(n_rows):
            return "%i record(s) where the GOOD has %i" \
                   % (len(s_rows), len(n_rows))
        return None
    key_i = _key_index(n_setup.key, column_list)
    s_db, n_db = {}, {}
    for side_db, rows, side in ((s_db, s_rows, "output"),
                                (n_db, n_rows, "GOOD")):
        for line, row in rows:
            if key_i >= len(row):
                return "the %s's record of line %i has no column %i" \
                       % (side, line, key_i)
            if row[key_i] in side_db:
                return "the %s holds key '%s' twice (line %i)" \
                       % (side, row[key_i], line)
            side_db[row[key_i]] = (line, row)
    for key in n_db:
        if key not in s_db: return "the record of key '%s' is missing" % key
    for key in s_db:
        if key not in n_db:
            return "the record of key '%s' is not in the GOOD" % key
    for key, (n_line, n_row) in n_db.items():
        s_line, s_row = s_db[key]
        said = _row_said(s_row, n_row, column_list, ratio,
                         "the record of key '%s' (line %i)" % (key, s_line))
        if said is not None: return said
    return None


def _key_index(key, column_list):
    """RETURN: int, the column 'key' names -- an index, or a header name."""
    if key.isdigit(): return int(key)
    if column_list is not None and key in column_list:
        return column_list.index(key)
    raise FormatFault("key '%s' names no column" % key)


def _row_said(s_row, n_row, column_list, ratio, where):
    """RETURN: None where the rows are equal; str, the first cell that
    differs, or the count of fields."""
    for i, (s, n) in enumerate(zip(s_row, n_row)):
        said = _cell_said(s, n, ratio)
        if said is not None:
            column = "column %i" % i if column_list is None or \
                     i >= len(column_list) else "column '%s'" % column_list[i]
            return "%s, %s: %s" % (where, column, said)
    if len(s_row) != len(n_row):
        return "%s: %i field(s) where the GOOD has %i" \
               % (where, len(s_row), len(n_row))
    return None


def _read_csv_checked(text, name):
    """RETURN: as '_read_csv'; a 'key' that names no column is a fault of
    the reading."""
    setup, row_list = _read_csv(text, name)
    if setup.key is not None:
        column_list = row_list[0][1] if setup.header_f and row_list else None
        _key_index(setup.key, column_list)
    return setup, row_list


# -- INI ---------------------------------------------------------------------
_SECTION_RE = re.compile(r"\s*\[([^\]]*)\]\s*$")
_ENTRY_RE   = re.compile(r"\s*([^=:]+?)\s*[=:]\s*(.*?)\s*$")


def _read_ini(text, name):
    """RETURN: dict, section -> {key: value}; keys before a section stand in
    section ''; FormatFault for a line that is neither."""
    result  = {"": {}}
    section = ""
    for line_n, line in enumerate(re.split(r"\r\n|\n|\r", text), 1):
        stripped = line.strip()
        if not stripped or stripped[0] in ";#": continue
        match = _SECTION_RE.match(line)
        if match:
            section = match.group(1).strip()
            if section in result and section != "":
                raise FormatFault("section [%s] given twice (line %i)"
                                  % (section, line_n))
            result.setdefault(section, {})
            continue
        match = _ENTRY_RE.match(line)
        if match is None:
            raise FormatFault("line %i is no section and no 'key = value'"
                              % line_n)
        key = match.group(1)
        if key in result[section]:
            raise FormatFault("key '%s' given twice in [%s] (line %i)"
                              % (key, section, line_n))
        result[section][key] = match.group(2)
    if not result[""]: del result[""]
    return result


def _differ_ini(subject, nominal, ratio):
    """RETURN: None where equal; str, the first section or key that
    differs."""
    for section in sorted(set(subject) | set(nominal)):
        if section not in subject: return "section [%s] is missing" % section
        if section not in nominal:
            return "section [%s] is not in the GOOD" % section
        s, n = subject[section], nominal[section]
        for key in sorted(set(s) | set(n)):
            if key not in s: return "[%s] %s: missing" % (section, key)
            if key not in n: return "[%s] %s: not in the GOOD" % (section, key)
            said = _cell_said(s[key], n[key], ratio)
            if said is not None:
                return "[%s] %s: %s" % (section, key, said)
    return None


# -- XML ---------------------------------------------------------------------
def _read_xml(text, name):
    """RETURN: Element, the root; comments and processing instructions
    are not kept; FormatFault where it does not parse."""
    try:
        return ElementTree.fromstring(text)
    except ElementTree.ParseError as error:
        line_n, column = error.position
        raise FormatFault("%s: line %i, column %i"
                          % (str(error).split(":")[0], line_n,
                             column + 1)) from None


def _xml_text(text):
    """RETURN: str, a text node trimmed; '' for one of whitespace only."""
    return (text or "").strip()


def _differ_xml(subject, nominal, ratio, path=""):
    """RETURN: None where equal; str, the first difference at its path."""
    path = "%s/%s" % (path, nominal.tag)
    if subject.tag != nominal.tag:
        return "at %s: element <%s> where the GOOD has <%s>" \
               % (path, subject.tag, nominal.tag)
    for key in sorted(set(subject.attrib) | set(nominal.attrib)):
        if key not in subject.attrib:
            return "at %s: attribute '%s' missing" % (path, key)
        if key not in nominal.attrib:
            return "at %s: attribute '%s' not in the GOOD" % (path, key)
        said = _cell_said(subject.attrib[key], nominal.attrib[key], ratio)
        if said is not None:
            return "at %s@%s: %s" % (path, key, said)
    said = _cell_said(_xml_text(subject.text), _xml_text(nominal.text), ratio)
    if said is not None: return "at %s: text %s" % (path, said)
    s_children, n_children = list(subject), list(nominal)
    for i, (s, n) in enumerate(zip(s_children, n_children)):
        said = _differ_xml(s, n, ratio, path)
        if said is not None: return said
        said = _cell_said(_xml_text(s.tail), _xml_text(n.tail), ratio)
        if said is not None:
            return "at %s, after <%s> number %i: text %s" \
                   % (path, n.tag, i + 1, said)
    if len(s_children) != len(n_children):
        return "at %s: %i child element(s) where the GOOD has %i" \
               % (path, len(s_children), len(n_children))
    return None


# -- programs ----------------------------------------------------------------
def _read_program(text, name):
    """RETURN: list of (int, str), the program's lines with comments
    removed and whitespace shrunk, each with its line number; for a
    'flat' shrinker one entry holding the whole program. A literal is
    kept whole, its blanks included; the shrinker acts between literals.
    'flat': every run of whitespace is one blank, and a blank stays only
    between two word characters ('char* s' = 'char *s' = 'char*s').
    'lines': blank lines go, the indentation stays, an inner run of
    blanks is one blank, trailing blanks go."""
    ext = name.lower()[name.lower().rfind("."):]
    literal_list, comment_list, shrinker = PROGRAM_DB[ext]
    pattern = re.compile("|".join(["(%s)" % p for p in literal_list]
                                  + ["(?:%s)" % p for p in comment_list]))
    literal_n = len(literal_list)
    #  THE PIECES: code between literals (a comment becomes a blank, its
    #  line ends kept) and the literals themselves, marked.
    piece_list, position = [], 0
    for match in pattern.finditer(text):
        piece_list.append((False, text[position:match.start()]))
        if any(match.group(i + 1) is not None for i in range(literal_n)):
            piece_list.append((True, match.group()))
        else:
            piece_list.append((False, "\n" * match.group().count("\n")
                                      or " "))
        position = match.end()
    piece_list.append((False, text[position:]))
    #  NEIGHBOURING CODE PIECES ARE ONE: so a code piece's neighbours are
    #  literals, whose edges are quotes -- never a blank.
    merged_list = []
    for literal_f, piece in piece_list:
        if merged_list and not literal_f and not merged_list[-1][0]:
            merged_list[-1] = (False, merged_list[-1][1] + piece)
        else:
            merged_list.append((literal_f, piece))
    piece_list = merged_list
    shrink = _shrunk_flat if shrinker == "flat" else _shrunk_lines
    result = []
    for k, (literal_f, piece) in enumerate(piece_list):
        if literal_f:
            result.append(piece); continue
        before = piece_list[k - 1][1][-1:] if k > 0 else ""
        after  = piece_list[k + 1][1][:1] if k + 1 < len(piece_list) else ""
        result.append(shrink(before, piece, after))
    stripped = "".join(result)
    if shrinker == "flat": return [(1, stripped.strip())]
    return [(line_n, line.rstrip())
            for line_n, line in enumerate(re.split(r"\r\n|\n|\r",
                                                   stripped), 1)
            if line.strip()]


def _shrunk_flat(before, piece, after):
    """RETURN: str, 'piece' with each run of whitespace one blank, kept
    only between two word characters -- 'before' and 'after' are the
    characters beside it."""
    shrunk = re.sub(r"\s+", " ", before + piece + after)
    shrunk = re.sub(r"(?<![\w]) | (?![\w])", "", shrunk)
    return shrunk[len(before):len(shrunk) - len(after)] \
           if len(shrunk) >= len(before) + len(after) else ""


def _shrunk_lines(before, piece, after):
    """RETURN: str, 'piece' with each inner run of blanks one blank; the
    blanks that indent a line stay as they are."""
    return re.sub(r"(?<=[^\s])[ \t]+", " ", before + piece)[len(before):]


def _differ_program(subject, nominal, ratio):
    """RETURN: None where equal; str, the first line (or, for a flat
    program, the first position) that differs."""
    if len(nominal) == 1 and len(subject) == 1 and nominal[0][0] == 1 \
       and subject[0][0] == 1:
        s, n = subject[0][1], nominal[0][1]
        if s == n: return None
        i = next((i for i, (a, b) in enumerate(zip(s, n)) if a != b),
                 min(len(s), len(n)))
        return "after %s: %s where the GOOD has %s" \
               % (json.dumps(n[max(0, i - 20):i]), json.dumps(s[i:i + 20]),
                  json.dumps(n[i:i + 20]))
    for (s_line, s), (n_line, n) in zip(subject, nominal):
        if s != n:
            return "line %i (GOOD line %i): %s where the GOOD has %s" \
                   % (s_line, n_line, json.dumps(s), json.dumps(n))
    if len(subject) != len(nominal):
        return "%i line(s) where the GOOD has %i" % (len(subject),
                                                     len(nominal))
    return None


_READER_DB = {"json": _read_json, "csv": _read_csv_checked,
              "ini": _read_ini, "xml": _read_xml, "program": _read_program}
_DIFFER_DB = {"json": _differ_json, "csv": _differ_csv, "ini": _differ_ini,
              "xml": _differ_xml, "program": _differ_program}
