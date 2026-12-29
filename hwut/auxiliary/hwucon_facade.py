"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE ONE DOOR BETWEEN HWUCON AND HWUT (spec/63 section 2; intend/63
         H-36, H-40). Whatever hwut takes out of a configuration comes
         through here; no other module of hwut imports of 'hwucon', and
         this one takes from the package alone, the names of its contract
         ('hwucon/__init__.py'), never from a module inside it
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

THE '$( )' CALLS; NOTHING ELSE DOES (intend/65). To HWUCON it is a string
like any other. 'call_line' takes the command line out of it, 'call_text'
writes it back. What the line then means -- its words, the program, the
start -- is 'command.py'.

THE VARIABLES OF HWUT. HWUCON knows none: to it '%' is a character like any
other. A text that may name one is a 'CText'; 'filled' puts the variables
in, at the ACCESS, when what they stand for is known ('CValues'):

    %                the stem of the test's source file   (R-74, intend/66)
    %%               one '%'
                     in 'execute', 'build.framework', 'build.target' and
                     'language-setup.<language>.coverage_target'; elsewhere
                     '%' is a character like any other, and '%%{' says '%{'
    %{choice}        the choice
    %{call.<tool>}   the words that start the tool, wherever it is defined
    %{toolbox.<box>.<tool>}  the same words: the tool of that toolbox
    %{probe.<tool>}  the words that ask whether it is there
    %{root}          the project's root
    %{directory}     where the case runs
    %{run}           a word of this run and of no other

    Which of them holds where: 'exploration/variables.py'.
______________________________________________________________________________
"""
import os
import re
from dataclasses import dataclass, replace

from .         import hwucon_head as _head
from ..        import hwucon as _hwucon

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
    return _hwucon.parse(_hwucon.source_lines(text), file, **reading)


def read_file(path, file=None, **reading):
    """
    RETURN: [0] ObjectNode, the document that the file 'path' holds.
            [1] list[Fault], every fault of its text.

    'file' is the name the faults carry; None: 'path'. The encoding is read
    from the file's first bytes (HWUCON README H-67). Raises OSError where
    the file cannot be read, UnicodeDecodeError where it holds no text;
    ValueError as 'read_text'.
    """
    return read_text(_hwucon.read_text(path), path if file is None else file,
                     **reading)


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


_COMMAND_OPEN = "$("


class CommandRefused(Exception):
    """A command line that cannot be started as stated: its text is what
    is wrong and the remedy, ready to stand behind 'REFUSED: '."""


def call_text(line):
    """RETURN: str, the command line 'line' as a configuration writes its
    call: 'make all' -> '$( make all )'."""
    return "$( %s )" % line


def _piece_list(text):
    """
    RETURN: list[(bool, str)], the string value 'text' cut at its
                 '$( <command line> )': (True, <command line>) for each,
                 in order, (False, <text>) for what stands between
            raises CommandRefused, where a '$(' is never closed.
    A ')' inside quotes belongs to the command line, not to the '$( )'.
    """
    answer, i = [], 0
    while True:
        begin = text.find(_COMMAND_OPEN, i)
        if begin == -1:
            if text[i:]: answer.append((False, text[i:]))
            return answer
        #  THE ')' THAT CLOSES stands outside quotes: a quoted one is
        #  the command's own ("... -c 'f(x)'").
        end, quote = -1, None
        for k in range(begin + len(_COMMAND_OPEN), len(text)):
            c = text[k]
            if quote is not None:
                if c == quote: quote = None
            elif c in "\"'": quote = c
            elif c == ")":
                end = k
                break
        if end == -1:
            raise CommandRefused("'%s': a '$(' is never closed" % text)
        if text[i:begin]: answer.append((False, text[i:begin]))
        answer.append((True, text[begin + len(_COMMAND_OPEN):end].strip()))
        i = end + 1


def call_line(text, chain_f=True):
    """
    RETURN: str,  the command line of 'text' where 'text' is ONE call as a
                  whole -- '$( <command line> )', blanks around allowed
                  (intend/65 CmdScheme, ELEMENT);
            None, where 'text' states no '$(' -- a string, nothing runs;
            raises CommandRefused, where it holds a '$(' but is not one
                  call as a whole: several in one string, text around
                  one, one never closed, or one with nothing inside.
    '$( )' CALLS; NOTHING ELSE DOES (intend/65). A chain is a list of
    such strings, one call each -- never several in one. 'chain_f' says
    whether the key takes a chain: the remedy names the list, or not.
    """
    if _COMMAND_OPEN not in text: return None
    piece_list = _piece_list(text)
    call_list  = [piece for call_f, piece in piece_list if call_f]
    text_list  = [piece for call_f, piece in piece_list
                  if not call_f and piece.strip()]
    if len(call_list) > 1 and not chain_f:
        raise CommandRefused(
            "'%s': %i calls in one string -- it takes one call, the "
            "whole string" % (text, len(call_list)))
    if len(call_list) > 1:
        raise CommandRefused(
            "'%s': %i calls in one string -- a chain is a list, one "
            "'$( )' per element: [%s]"
            % (text, len(call_list),
               ", ".join('"%s"' % call_text(line)
                         for line in call_list)))
    if text_list:
        raise CommandRefused(
            "'%s': text around its '$( )' -- a call is the whole string"
            % text)
    if not call_list[0]:
        raise CommandRefused("'%s': a '$( )' with nothing inside" % text)
    return call_list[0]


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
    call_db:   dict | None = None     # tool -> tuple of str, the words that
                                      # start it
    probe_db:  dict | None = None     # tool -> tuple of str, the words that
                                      # ask for it

    @classmethod
    def of_source(cls, source_file, **more):
        """RETURN: CValues, those of the test in 'source_file', and 'more':
        'test-parse.c' has the stem 'test-parse'."""
        return cls(os.path.splitext(os.path.basename(source_file))[0],
                   **more)

    def of(self, name):
        """RETURN: str, what '%{<name>}' stands for: the words of a call or
        a probe with a blank between them; None, where it is not known."""
        word_tuple = self.word_tuple(name)
        if word_tuple is not None: return " ".join(word_tuple)
        return getattr(self, name) if name in _PLAIN_NAME_TUPLE else None

    def word_tuple(self, name):
        """RETURN: tuple of str, the words that '%{call.<tool>}',
        '%{toolbox.<box>.<tool>}' or '%{probe.<tool>}' stands for; None, where
        'name' is none of them, or is not known. THE BOX IS NOT ASKED: the
        calls known here are of the one toolbox that serves the case, and that
        it is the box named, its place has seen to ('plan/place.py')."""
        kind, dot, tool = name.partition(".")
        if not dot: return None
        if kind == "toolbox": kind, tool = "call", tool.partition(".")[2]
        if kind not in ("call", "probe"): return None
        return (getattr(self, kind + "_db") or {}).get(tool)


_PLAIN_NAME_TUPLE = ("choice", "root", "directory", "run")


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
