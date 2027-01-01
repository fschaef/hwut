"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE ONE DOOR BETWEEN HWUCON AND HWUT (spec/63 section 2; intend/63
         H-36, H-40). Whatever hwut takes out of a configuration comes
         through here; no other module of hwut imports of 'hwucon', and
         this one takes from the package 'hwucon' (of PyPI) alone, the names
         of its contract, never from a module inside it
         ('adm/LAYERING.txt'; TEST: choice 'bottleneck').

    HWUCON  -->  hwucon_facade  -->  everything else in hwut
                      |
                 hwucon_head         the head of a source file

WHAT IS hwut's OWN ABOUT HWUCON STANDS HERE, and HWUCON knows none of it:
the head of a source file, the '$( )', the variables.

THREE QUESTIONS, and a caller knows no more of how HWUCON is given its text:

    read_text(text, file)          a text
    read_file(path, file)          what stands in a file
    read_head(extract, file)       what 'extract_hwucon_code' took out of
                                   the head of a source file; every place
                                   is one of that file

    each takes the READING by keyword -- 'variant_set', 'given',
    'triggered', 'seen', as 'command.project_reading' answers them -- and
    gives the document and its faults. Lines, line ends, byte order marks
    and encodings are the affair of this module and the parser alone:
    spec/67 S-1 changes the parser's interface, and here nothing but the
    bodies of 'read_text' and 'read_file'.

TWO BRACKETS CALL, NOTHING ELSE DOES (intend/65, intend/85 law 27): '$( )'
this machine, '%( )' a tool of 'HWUT_ROOT/toolbox.conf'. To HWUCON each is a
string like any other. 'call_line' takes the command line out of it,
'call_text' writes it back. What the line then means -- its words, the
program, the start -- is 'command.py'; where the arguments of a tool go,
'argument_placed'.

THE VARIABLES OF HWUT. HWUCON knows none: to it '%' is a character like any
other. A text that may name one is a 'CText'; 'filled' puts the variables
in, at the ACCESS, when what they stand for is known ('CValues'):

    %                the stem of the test's source file   (R-74, intend/66)
    %%               one '%'
                     in 'execute', 'build.framework', 'build.target' and
                     'language-setup.<language>.coverage_target'; elsewhere
                     '%' is a character like any other, and '%%{' says '%{'
    %{choice}        the choice
    %{root}          the project's root
    %{directory}     where the case runs
    %{run}           a word of this run and of no other

    Which of them holds where: 'exploration/variables.py'.
______________________________________________________________________________
"""
import os
import re
import shlex
from dataclasses import dataclass, replace

#  THE PACKAGE 'hwucon' OF PyPI, pinned in 'adm/requirement-list.txt'; its
#  repository is 'fschaef/hwucon'.
import hwucon as _hwucon

from .         import hwucon_head as _head

#  THE TREE a reading gives, and what is asked of it: handed on as it is.
ObjectNode   = _hwucon.ObjectNode
ScalarNode   = _hwucon.ScalarNode
ListNode     = _hwucon.ListNode
Position     = _hwucon.Position
givens       = _hwucon.givens
symbol_table = _hwucon.symbol_table
key_text     = _hwucon.key_text
key_place    = _hwucon.key_place
path_written = _hwucon.path_written

#  THE HEAD OF A SOURCE FILE.
extract_hwucon_code = _head.extract_hwucon_code
unclosed_head       = _head.unclosed
detect_head         = _head.detect
common_prefix       = _head.common_prefix


def read_text(text, file, **reading):
    """
    RETURN: [0] ObjectNode, the document that 'text' holds; possibly empty.
            [1] list[Fault], every fault of the text; empty on a clean one.

    'file' is the name the faults carry; nothing is opened by it. Raises
    ValueError where 'reading' names a variant that nobody declares, or two
    of one namespace.
    """
    document, fault_list = _hwucon.parse(text, file, **reading)
    #  A READING THAT CANNOT BE STAYS AN EXCEPTION HERE, as hwut's callers
    #  expect it; HWUCON itself says it as a fault of the kind READING
    #  (README H-90). hwut follows when it is its turn (intend/67 o-16).
    for fault in fault_list:
        if fault.kind.name == "READING": raise ValueError(fault.message)
    return document, fault_list


def read_file(path, file=None, **reading):
    """
    RETURN: [0] ObjectNode, the document that the file 'path' holds.
            [1] list[Fault], every fault of its text.

    'file' is the name the faults carry; None: 'path'. The encoding is read
    from the file's first bytes (HWUCON README H-67). Raises OSError where
    the file cannot be read, UnicodeDecodeError where it holds no text;
    ValueError as 'read_text'.
    """
    with open(path, "rb") as handle:
        data = handle.read()
    #  BYTES THAT ARE NO TEXT STAY AN EXCEPTION HERE, as hwut's callers
    #  expect it; handed to 'parse' as bytes they would be a fault of the
    #  text (HWUCON README H-84). Which of the two hwut wants is open
    #  (intend/67 o-13).
    mark_f = data[:2] in (b"\xff\xfe", b"\xfe\xff")
    return read_text(data.decode("utf-16" if mark_f else "utf-8-sig"),
                     path if file is None else file, **reading)


def read_head(extract, file, **reading):
    """
    RETURN: [0] ObjectNode, the document that 'extract' holds.
            [1] list[Fault], every fault.

    'extract' is what 'extract_hwucon_code' answers; every place, in the
    document and in the faults, is one of the source file. A node that came
    out of a symbol table of 'given' keeps the place it has there. Raises
    ValueError as 'read_text'.
    """
    table_list = reading.get("given")
    if table_list is not None:
        if isinstance(table_list, (ObjectNode, dict)):
            table_list = [table_list]
        table_list = [symbol_table(table) if isinstance(table, dict) else table
                      for table in table_list]
        reading = dict(reading, given=table_list)
    document, fault_list = read_text(extract.text, file, **reading)
    way_back = _WayBack(extract, table_list or [])
    return way_back.node(document), \
           [replace(fault, position=way_back.position(fault.position))
            for fault in fault_list]


class _WayBack:
    """Brings what was read out of an extract back to the places of the
    source file. The parser's nodes are left as they are; new ones are
    built, one for each: what the tree holds twice, it holds twice after."""
    __slots__ = ("extract", "foreign_db", "node_db")

    def __init__(self, extract, table_list):
        """RETURN: _WayBack for 'extract', read with the symbol tables
        'table_list', whose places are of other files."""
        self.extract    = extract
        self.foreign_db = {}         # id -> Position; held, so the id stays
        self.node_db    = {}         # id -> (node, the node in its place)
        stack = list(table_list)
        while stack:                 # every place below them is foreign
            node = stack.pop()
            self._mark(node.position)
            if isinstance(node, ObjectNode):
                for entry in node.entry_list: self._mark(entry.key_position)
            stack.extend(_below(node))

    def _mark(self, position):
        """RETURN: None. 'position' is noted as one of another file."""
        self.foreign_db[id(position)] = position

    def position(self, position):
        """RETURN: Position, 'position' in the source file; itself, where it
        is one of a symbol table."""
        if id(position) in self.foreign_db: return position
        line, column = self.extract.place(position.line, position.column)
        return replace(position, line=line, column=column)

    def node(self, root):
        """
        RETURN: 'root' with all that is below it, in the source file.

        No recursion: HWUCON reads a thousand levels, Python's stack does
        not hold them. A node is built once all below it are.
        """
        stack = [root]
        while stack:
            node = stack[-1]
            if id(node) in self.node_db:
                stack.pop()
                continue
            open_list = [inner for inner in _below(node)
                         if id(inner) not in self.node_db]
            if open_list:
                stack.extend(open_list)
                continue
            self.node_db[id(node)] = (node, self._built(node))
        return self._new(root)

    def _new(self, node):
        """RETURN: the node built for 'node'; None for None."""
        return None if node is None else self.node_db[id(node)][1]

    def _built(self, node):
        """RETURN: 'node' in the source file, out of what was built for the
        nodes directly below it."""
        position = self.position(node.position)
        if isinstance(node, ListNode):
            return replace(node, position=position,
                           item_list=tuple(self._new(item)
                                           for item in node.item_list))
        if isinstance(node, ObjectNode):
            return ObjectNode(
                position,
                [replace(entry, key_position=self.position(entry.key_position),
                         node=self._new(entry.node))
                 for entry in node.entry_list],
                self._new(node.given), node.variants)
        return replace(node, position=position)


def _below(node):
    """RETURN: list, the nodes directly below 'node'; empty for a scalar."""
    if isinstance(node, ListNode): return list(node.item_list)
    if not isinstance(node, ObjectNode): return []
    return [entry.node for entry in node.entry_list if entry.node is not None] \
           + ([] if node.given is None else [node.given])


#  TWO BRACKETS, EACH SAYS WHO RUNS WHAT STANDS IN IT (intend/85 law 27):
#      $( ... )   a system call: this machine, as written
#      %( ... )   a tool call: the first word is a path in the toolbox, the
#                 rest its arguments
#  '%%' is one '%' of a text, and opens nothing.
_CALL_OPEN_RE  = re.compile(r"(?<!%)%\(|\$\(")
_TOOL_PATH_RE  = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_+-]*"
                            r"(?:\.[A-Za-z0-9_][A-Za-z0-9_+-]*)*\Z")
#  A TOOL CALL ONCE IT IS READ is a line whose first word is this variable.
#  THE BRACKET FALLS WHERE THE CONFIGURATION IS READ: '%' alone is the stem of
#  the test's source, and '%( ' would be filled in as such. No author writes
#  the variable ('variables.unknown_text' refuses it).
_TOOL_WORD_RE  = re.compile(r"%\{toolbox\.([^{}\s]+)\}(?=\s|\Z)")


class CommandRefused(Exception):
    """A command line that cannot be started as stated: its text is what
    is wrong and the remedy, ready to stand behind 'REFUSED: '."""


def call_f(text):
    """RETURN: bool, True where a call opens in 'text': '$(' or '%('."""
    return _CALL_OPEN_RE.search(text) is not None


def tool_path_of(line):
    """RETURN: str, the path of the tool that the command line 'line' calls,
    as 'call_line' answers it: 'dev.gcc'; None, where it is a system call."""
    match = _TOOL_WORD_RE.match(line)
    return None if match is None else match.group(1)


def call_text(line):
    """RETURN: str, the command line 'line' as a configuration writes its
    call: 'make all' -> '$( make all )'; the line of a tool call ('call_line')
    -> '%( dev.make all )'."""
    match = _TOOL_WORD_RE.match(line)
    if match is None: return "$( %s )" % line
    return "%%( %s )" % (match.group(1) + line[match.end():])


def _piece_list(text):
    """
    RETURN: list[(str, str)], the string value 'text' cut at its calls:
                 ('$', <command line>) for each '$( )', ('%', <what stands
                 inside>) for each '%( )', in order, ('', <text>) for what
                 stands between
            raises CommandRefused, where a call is never closed.
    A ')' inside quotes belongs to the command line, not to the call.
    """
    answer, i = [], 0
    while True:
        match = _CALL_OPEN_RE.search(text, i)
        if match is None:
            if text[i:]: answer.append(("", text[i:]))
            return answer
        begin = match.start()
        #  THE ')' THAT CLOSES stands outside quotes: a quoted one is
        #  the command's own ("... -c 'f(x)'").
        end, quote = -1, None
        for k in range(match.end(), len(text)):
            c = text[k]
            if quote is not None:
                if c == quote: quote = None
            elif c in "\"'": quote = c
            elif c == ")":
                end = k
                break
        if end == -1:
            raise CommandRefused("'%s': a '%s' is never closed"
                                 % (text, match.group(0)))
        if text[i:begin]: answer.append(("", text[i:begin]))
        answer.append((text[begin], text[match.end():end].strip()))
        i = end + 1


def _tool_line(inside, text):
    """
    RETURN: str, the command line of the tool call '%( <inside> )', its first
                 word the variable of the tool: 'dev.gcc -c a.c' ->
                 '%{toolbox.dev.gcc} -c a.c'
            raises CommandRefused, where its first word is no path.
    """
    path = inside.split()[0]
    if path.startswith("toolbox."):
        raise CommandRefused("'%s': 'toolbox.' is not written in a tool call "
                             "=> '%%( %s ... )'" % (text, path[8:]))
    if not _TOOL_PATH_RE.match(path):
        raise CommandRefused("'%s': '%s' is no path of a tool => '%%( <tool> "
                             "<argument>... )', as in '%%( dev.gcc -c a.c )'"
                             % (text, path))
    return "%%{toolbox.%s}%s" % (path, inside[len(path):])


def call_line(text, chain_f=True):
    """
    RETURN: str,  the command line of 'text' where 'text' is ONE call as a
                  whole -- '$( <command line> )', blanks around allowed
                  (intend/65 CmdScheme, ELEMENT); that of a tool call,
                  '%( <tool> <argument>... )', names the tool by its first
                  word ('tool_path_of');
            None, where 'text' states no call -- a string, nothing runs;
            raises CommandRefused, where it holds a call but is not one
                  as a whole: several in one string, text around
                  one, one never closed, or one with nothing inside.
    '$( )' AND '%( )' CALL; NOTHING ELSE DOES (intend/65, intend/85). A chain
    is a list of such strings, one call each -- never several in one.
    'chain_f' says whether the key takes a chain: the remedy names the list,
    or not.
    """
    if not call_f(text): return None
    piece_list = _piece_list(text)
    call_list  = [(sign, piece) for sign, piece in piece_list if sign]
    text_list  = [piece for sign, piece in piece_list
                  if not sign and piece.strip()]
    if len(call_list) > 1 and not chain_f:
        raise CommandRefused(
            "'%s': %i calls in one string -- it takes one call, the "
            "whole string" % (text, len(call_list)))
    if len(call_list) > 1:
        raise CommandRefused(
            "'%s': %i calls in one string -- a chain is a list, one "
            "'%s( )' per element: [%s]"
            % (text, len(call_list), call_list[0][0],
               ", ".join('"%s( %s )"' % pair for pair in call_list)))
    sign, inside = call_list[0]
    if text_list:
        raise CommandRefused(
            "'%s': text around its '%s( )' -- a call is the whole string"
            % (text, sign))
    if not inside:
        raise CommandRefused("'%s': a '%s( )' with nothing inside"
                             % (text, sign))
    return inside if sign == "$" else _tool_line(inside, text)


#  A VARIABLE OF hwut AS IT IS WRITTEN: '%%', '%{<name>}', '%'. An opening
#  '%{' that nothing closes is matched too, so that it can be refused.
_VARIABLE_RE = re.compile(r"%%|%\{([^{}\s]*)(\}?)|%")


@dataclass(frozen=True, slots=True)
class CValues:
    """What the variables of hwut stand for in one test run. A value that is
    None is not known here: its variable stays as it is written."""
    stem:      str  | None = None     # the source file's name without
                                      # directory and extension; None: '%'
                                      # is a character like any other
    choice:    str  | None = None
    root:      str  | None = None     # the project's root
    directory: str  | None = None     # where the case runs
    run:       str  | None = None     # a word of this run and no other
    call:      str  | None = None     # the word of one case's call, which
                                      # everything it started carries in
                                      # 'HWUT_CALL' ('call_mark'); known to
                                      # a tool's 'end_call' alone
    call_db:   dict | None = None     # path of a tool -> tuple of str, the
                                      # words that start it

    @classmethod
    def of_source(cls, source_file, **more):
        """RETURN: CValues, those of the test in 'source_file', and 'more':
        'test-parse.c' has the stem 'test-parse'."""
        return cls(os.path.splitext(os.path.basename(source_file))[0],
                   **more)

    def of(self, name):
        """RETURN: str, what '%{<name>}' stands for: the words of a call with
        a blank between them; None, where it is not known."""
        word_tuple = self.word_tuple(name)
        if word_tuple is not None: return " ".join(word_tuple)
        return getattr(self, name) if name in _PLAIN_NAME_TUPLE else None

    def word_tuple(self, name):
        """RETURN: tuple of str, the words that the first word of a tool call,
        '%{toolbox.<path>}', stands for; None, where 'name' is none, or is not
        known."""
        kind, _dot, path = name.partition(".")
        return (self.call_db or {}).get(path) if kind == "toolbox" else None


_PLAIN_NAME_TUPLE = ("choice", "root", "directory", "run", "call")


@dataclass(frozen=True, slots=True, repr=False)
class CText:
    """A text of a configuration that may name variables of hwut. 'raw' is
    the text as its author wrote it, for showing it and for comparing it;
    what hwut USES is 'filled'. It is no 'str': a text used without its
    variables put in fails at once, where it is used."""
    raw: str

    def filled(self, values):
        """RETURN: str, the text with every variable put in that 'values'
        knows: '%' the stem, '%%' one '%', '%{<name>}' its value."""
        def value_of(match):
            text = match.group(0)
            if text.startswith("%{"):
                value = values.of(match.group(1)) if match.group(2) else None
                return text if value is None else value
            if values.stem is None:      # '%%{' is how a '%{' is written
                return "%" if text == "%%" \
                              and self.raw[match.end():].startswith("{") \
                       else text
            return "%" if text == "%%" else values.stem
        return _VARIABLE_RE.sub(value_of, self.raw)

    def variable_f(self):
        """RETURN: bool, True where a '%' stands in the text: 'filled'
        gives another text than 'raw'."""
        return "%" in self.raw

    def name_tuple(self):
        """RETURN: tuple of (str, bool), the '<name>' of each '%{<name>}' in
        the text, in order, and whether a '}' closes it."""
        return tuple((match.group(1), bool(match.group(2)))
                     for match in _VARIABLE_RE.finditer(self.raw)
                     if match.group(0).startswith("%{"))

    def __str__(self):
        """RETURN: never. Raises TypeError: a text is shown by 'raw', used
        by 'filled'; formatting it would hide which of the two is meant."""
        raise TypeError("a CText is shown by '.raw', used by '.filled()'")

    def __repr__(self):
        """RETURN: str, the text as written, in quotes -- for whoever looks
        at a record: "Build(framework='make', target='%.exe', ...)"."""
        return repr(self.raw)


#  THE WORDS OF hwut IN THE CALL OF A TOOL. Every other '%{<name>}' in a call
#  of 'HWUT_ROOT/toolbox.conf' is an ARGUMENT that the tool names (intend/85
#  law 29).
HWUT_WORD_TUPLE = ("root", "directory", "run")


def argument_tuple(text):
    """
    RETURN: tuple of str, the arguments that the call 'text' of a tool names,
                          in the order of their first appearance, each once:
                          '-kernel %{kernel} -D %{log}' -> ('kernel', 'log');
                          empty, where it names none.
    """
    return tuple(dict.fromkeys(
        name for name, closed_f in CText(text).name_tuple()
        if closed_f and name and "." not in name
        and name not in HWUT_WORD_TUPLE))


def argument_fault_text(path, name_tuple, given_tuple):
    """
    RETURN: str, why the tool 'path', whose call names the arguments
                 'name_tuple', cannot take the words 'given_tuple': which one
                 is missing, or is one too many;
            None, where it can -- also where it names none: it takes all that
                 is given behind its call (intend/85 law 30).
    """
    if not name_tuple or len(name_tuple) == len(given_tuple): return None
    if len(given_tuple) < len(name_tuple):
        missing = name_tuple[len(given_tuple):]
        said    = "'%s' %s missing" % ("', '".join(missing),
                                       "is" if len(missing) == 1 else "are")
    else:
        more = given_tuple[len(name_tuple):]
        said = "'%s' %s too many" % ("', '".join(more),
                                     "is one" if len(more) == 1
                                     else "are %i" % len(more))
    return "'%s' takes %s => %s" % (path, ", ".join(name_tuple), said)


def started_line(interpreter, source_file, choice_f):
    """RETURN: str, the command line that starts the test 'source_file' by the
    line 'interpreter' of its language: the file behind it, and where the test
    has choices ('choice_f') the choice."""
    return "%s %s%s" % (interpreter, shlex.quote(source_file),
                        " %{choice}" if choice_f else "")


def argument_placed(path, word_tuple, given_list):
    """
    RETURN: list[str], the words 'word_tuple' that start the tool 'path' with
                 the arguments 'given_list': each at the place where the call
                 names it, inside its word; behind them all, where it names
                 none
            raises CommandRefused, as 'argument_fault_text'.
    """
    name_tuple = argument_tuple(" ".join(word_tuple))
    said       = argument_fault_text(path, name_tuple, tuple(given_list))
    if said is not None: raise CommandRefused(said)
    if not name_tuple: return list(word_tuple) + list(given_list)
    value_db = dict(zip(name_tuple, given_list))
    return [_VARIABLE_RE.sub(lambda match: value_db.get(match.group(1),
                                                        match.group(0)), word)
            for word in word_tuple]
