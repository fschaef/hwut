"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE HWUCON IN THE HEAD OF A SOURCE FILE: found, taken out, and the
         way back from a place in it to the place in the file (intend/63
         H-40). HWUCON knows nothing of it: a specification inside a
         comment is hwut's own affair.

    //  @hwut {                          hwut {
    //      title: "A page"    ------>       title: "A page"
    //  }                                }
    int main() ...             <------   2:5 is 2:9 of the file

BEHIND THE FACADE: 'hwucon_facade' hands on what is here; no other module
imports it (TEST: test-hwucon_facade.py bottleneck).

THE REGION opens at the FIRST occurrence of '@hwut' followed by a brace, in
the head of the file, and closes at the matching brace. No table of comment
syntaxes exists; the text is scanned as it stands.

THE '@' IS PART OF THE MARKER. A bare 'hwut {' occurs in prose, in a
README, in a shell line that calls the tool -- and every such occurrence
would open a region and make the file a test application by accident.
The '@' costs one character and ends the question. It FINDS the block in a
foreign file and is no part of the block's own grammar: it is dropped when
the text is taken out, and one validator and one vocabulary serve the head
and the '.conf'.

THE '.conf' FILES ARE NOT SOURCE FILES and keep their bare 'hwut {':
they are read whole ('reader.read_conf'), never scanned for a region,
so nothing there can be mistaken for anything else.

The brace matching skips double-quoted strings. A brace inside a comment
within the region can end the region early; the parse then fails loudly and
'hwut.parse' shows where.

THE LINES AFTER THE FIRST share a comment leader -- ' * ', '# ', '-- ' --
which is their longest common leading prefix. The prefix is DISCOVERED over
those lines, never known from a table; whitespace-only lines take no part in
the discovery and lose at most the prefix's length. The last line ends at
the matching brace; a trailing comment closer after it (' */') lies outside
the region and needs no tolerance of its own.
______________________________________________________________________________
"""
import re

from dataclasses import dataclass

_MARKER_RE = re.compile(r"@hwut\s*\{")

#  THE HEAD OF A FILE (X-HEAD): the marker is a source file's DECLARATION,
#  and a declaration stands at the top -- within the first HEAD_LINE_N
#  lines. A file that QUOTES a header deeper in -- a 'script' log of a
#  screen, a README, a mail -- was measured to become a test called by
#  the file's name.
HEAD_LINE_N = 8

#  THE DECORATION (X-DECORATION): what may stand before '@hwut {' on its
#  line -- a comment trigger of ANY language, or nothing. No language is
#  known here and none is needed: the decoration is whatever stands
#  there, within these bounds, and the same text is stripped from the
#  head of every following header line ('extract_hwucon_code').
#
#      at most TWO tokens, blank-separated     '%', 'REM', '-- |', '(*'
#      each at most 8 characters, no digit     a numbered screen log --
#                                              '   1 # @hwut {' -- is no
#                                              header (X-HEAD's case)
#      the last may touch the marker           '#@hwut {', '//@hwut {'
#      ... unless it is a quote                prose quoting '@hwut { }'
#                                              is no header
_TOKEN   = r"[^\s\d]{1,8}"
_GLUED   = r"[^\s\d'\"`]{1,8}"
DECORATION = r"(?:%s[ \t]+(?:%s[ \t]+|%s)?|%s)?" % (_TOKEN, _TOKEN, _GLUED, _GLUED)
_LEAD_RE = re.compile(r"^[ \t]*(" + DECORATION + r")[ \t]*@hwut\s*\{", re.M)


@dataclass(frozen=True, slots=True)
class Region:
    """The specification region inside a file's raw text."""
    i_marker: int     # index of '@' of '@hwut'
    i_open:   int     # index of the opening brace
    i_close:  int     # index of the matching closing brace
    line:     int     # 1-based line of the marker
    column:   int     # 1-based column of the marker
    decoration: str = ""  # what stood before the marker, blanks trimmed


def detect(text):
    """
    RETURN: Region, the specification region if the marker is present and
                    its brace has a match.
            None,   else -- the file is not a test application.
    """
    head  = "".join(text.splitlines(True)[:HEAD_LINE_N])
    match = _LEAD_RE.search(head)
    if match is None: return None
    decoration = match.group(1).strip()
    match = _MARKER_RE.search(text, match.start())

    i_marker = match.start()
    i_open   = match.end() - 1
    i_close  = _matching_brace(text, i_open, decoration)
    if i_close is None: return None

    line   = text.count("\n", 0, i_marker) + 1
    column = i_marker - (text.rfind("\n", 0, i_marker) + 1) + 1
    return Region(i_marker, i_open, i_close, line, column, decoration)


def unclosed(text):
    """
    RETURN: (int, int), line and column, 1-based, of the '@hwut' in the head
                        of 'text' whose brace has no match: a header that
                        is opened and never closed.
            None,       'text' holds no '@hwut {' in its head, or one that
                        closes.

    'detect' answers None for both; this tells them apart, so that a file
    WRITTEN as a test application is not taken for one that is none.
    """
    head  = "".join(text.splitlines(True)[:HEAD_LINE_N])
    match = _LEAD_RE.search(head)
    if match is None: return None
    decoration = match.group(1).strip()
    match      = _MARKER_RE.search(text, match.start())
    if _matching_brace(text, match.end() - 1, decoration) is not None:
        return None
    i_marker = match.start()
    return (text.count("\n", 0, i_marker) + 1,
            i_marker - (text.rfind("\n", 0, i_marker) + 1) + 1)


def _matching_brace(text, i_open, decoration=""):
    """
    RETURN: int,  index of the brace matching the one at 'i_open'.
            None, no match before the end of the text.

    Double-quoted strings are skipped; a backslash escapes inside them. A
    STRING ENDS WITH ITS LINE: the header's strings never span lines
    (triple quotes are refused), and a decoration that IS a quote --
    Vim's '"', troff's '.\\"' -- would otherwise swallow the rest.
    The DECORATION is skipped at the head of every line, for the same
    reason.
    """
    depth = 0
    i     = i_open
    n     = len(text)
    while i < n:
        c = text[i]
        if c == "\n" and decoration:
            j = i + 1
            while j < n and text[j] in " \t": j += 1
            if text.startswith(decoration, j):
                i = j + len(decoration)
                continue
        if   c == '"':
            i += 1
            while i < n and text[i] != '"' and text[i] != "\n":
                if text[i] == "\\": i += 1
                i += 1
            if i < n and text[i] == "\n": continue
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0: return i
        i += 1
    return None


@dataclass(frozen=True, slots=True)
class CExtract:
    """The HWUCON taken out of a source file's head: 'text' as a parser
    reads it, 'region' where it stood, and per line of 'text' its line in
    the file and the number of characters taken off before it."""
    region:     Region
    text:       str
    place_list: tuple          # of (line, column offset)

    def place(self, line, column):
        """RETURN: (int, int), line and column in the FILE of the place
        'line', 'column' of 'text'; all 1-based. A place behind the last
        line is one of the last line."""
        file_line, offset = \
            self.place_list[min(line, len(self.place_list)) - 1]
        return file_line, column + offset

    def line_list(self):
        """RETURN: list[(str, int, int)], each line of 'text', its line in
        the file, the number of characters taken off before it."""
        return [(text, line, offset) for text, (line, offset)
                in zip(self.text.split("\n"), self.place_list)]


def extract_hwucon_code(text):
    """
    RETURN: CExtract, the HWUCON of the '@hwut { }' in the head of 'text',
                      a source file's content, comment leaders taken off.
            None,     'text' holds no such head: no test application.
    """
    region = detect(text)
    if region is None: return None
    line_list = _line_list(text, region)
    return CExtract(region, "\n".join(line for line, _, _ in line_list),
                    tuple((line_n, offset) for _, line_n, offset in line_list))


def _line_list(text, region):
    """
    RETURN: list[(str, int, int)], the region's lines: what is left of
            each, its line in the file, the number of characters taken off.
    """
    #  THE '@' IS DROPPED HERE, and nowhere else: 'region.i_marker'
    #  keeps pointing at it, so a fault names the marker as a person
    #  sees it.
    raw = text[region.i_marker + 1 : region.i_close + 1]
    line_list = raw.split("\n")

    result = [(line_list[0], region.line, region.column)]
    #  THE MARKER LINE'S DECORATION IS EVERY LINE'S (X-DECORATION): where
    #  each following line with content opens with it, after blanks, it
    #  is stripped there -- whatever it is: 'REM', '%', '-- |', '"'. A
    #  header whose lines carry another lead -- '/*' over ' * ' -- or none
    #  -- a block comment's inside -- falls to the common prefix.
    #  Where the common prefix already covers it -- '#', '//', '--' --
    #  the common prefix is taken, as it always was, blanks after the
    #  decoration included.
    decoration = getattr(region, "decoration", "")
    content_list = [line for line in line_list[1:] if line.strip()]
    prefix = common_prefix(line_list[1:])
    if decoration and content_list \
       and not prefix.strip().startswith(decoration) \
       and all(line.lstrip().startswith(decoration) for line in content_list):
        #  THE BLANKS AFTER IT, as far as every line shares them, go too.
        blank_n = min(len(rest) - len(rest.lstrip(" \t"))
                      for rest in (line.lstrip()[len(decoration):]
                                   for line in content_list))
        for i, line in enumerate(line_list[1:], start=1):
            stripped = line.lstrip()
            n = len(line) - len(stripped)
            if stripped.startswith(decoration):
                n += len(decoration) + min(blank_n, len(stripped) - len(decoration))
            result.append((line[n:], region.line + i, n))
        return result

    for i, line in enumerate(line_list[1:], start=1):
        n = min(len(prefix), len(line)) if not line.strip() else len(prefix)
        result.append((line[n:], region.line + i, n))
    return result


#  Characters a comment leader cannot contain: where the common prefix
#  reaches one, it has reached CONTENT and is capped there. Keeps '#',
#  '*', '-', '/', ';' and blanks -- the leaders that occur -- while a
#  brace, bracket, quote, letter or digit ends the leader. So does '@': it
#  opens a variant section. MEASURED before (4b0c3411): where every line
#  after the first began with '@OPT.O3', the '@' went with the leader.
_CONTENT_CHARACTER_SET = set('{}[]="\'@')


def common_prefix(line_list):
    """
    RETURN: str, the longest common leading prefix of the lines that carry
            content, capped before the first content character; '' where
            nothing is shared.

    Whitespace-only lines take no part.
    """
    content_list = [line for line in line_list if line.strip()]
    if not content_list: return ""

    prefix = content_list[0]
    for line in content_list[1:]:
        while not line.startswith(prefix):
            prefix = prefix[:-1]
            if not prefix: return ""

    for i, c in enumerate(prefix):
        if c.isalnum() or c in _CONTENT_CHARACTER_SET:
            return prefix[:i]
    return prefix
