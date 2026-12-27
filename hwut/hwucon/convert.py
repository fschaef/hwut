#! /usr/bin/env python3
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: Rewrite HWUCON texts written before the rulings of 2026-12-19
         into the language as it stands (intend/61 o-10):

    python3 hwucon/convert.py [--check] <file or directory> ...

    '='  binding a key            ->  ':'    ('a = 1' reads 'a: 1'; values
                                             aligned under each other stay
                                             aligned)
    two entries, two list items
    parted by blanks alone        ->  parted by ','
    a binder with no value        ->  'null'
    yes / no                      ->  true / false
    '!"..."', an expression       ->  '!{ ... }'          (2026-12-21)
    nil / none / nihil            ->  null
    a bare key holding a dot, or
    a character HOCON's unquoted
    text does not admit ('c++')   ->  the key in double quotes

A '.conf' file is read whole. Any other file is passed over, unless the
caller of 'main' hands in 'embedded_lines', which finds the HWUCON lines
inside a file of another language: hwut's own helper did so for the '@hwut'
headers of tests, until hwut's tree held no old text any more. A file is written only where the rewrite reads back to the
SAME TREE as the original did -- every key, every value, every list item --
and to no fault the original did not have. Else it is left alone and named.
'--check' writes nothing and names what would change.

Comments, blank lines and the layout of the text stay as written.
______________________________________________________________________________
"""
import os
import re
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "..")))

from . import parser as hwucon

_OLD_TOKEN_RE = re.compile(r'[^\s{}\[\]=,:"#]*')
_KEY_STOP_SET = frozenset('$"{}[]:=,+#`^?!@*&\\')
_WORD_DB      = {"yes": "true", "no": "false",
                 "nil": "null", "none": "null", "nihil": "null"}
_SKIP_DIR_SET = {".git", "OUT", "GOOD", "TMP", "BOOK", "__pycache__",
                 "node_modules"}


class _Faulty(Exception):
    """The text does not follow the old grammar where the walk expects it."""


class _Walk:
    """
    One walk over the lines of a text in the OLD grammar, collecting
    edits '(i_line, column, deleted, inserted)': 'i_line' indexes the
    SourceLines, 'column' the line's own text (0-based).
    """

    def __init__(self, line_list):
        """RETURN: _Walk over 'line_list' (SourceLines), at its beginning."""
        self.line_list = line_list
        self.i_line    = 0
        self.i_col     = 0
        self.edit_list = []

    #  -- the cursor ---------------------------------------------------------
    def text(self):
        """RETURN: str, the current line's text; '' behind the last."""
        return self.line_list[self.i_line].text \
               if self.i_line < len(self.line_list) else ""

    def at_end(self):
        """RETURN: bool, no line is left."""
        return self.i_line >= len(self.line_list)

    def peek(self, ahead=0):
        """RETURN: str, the character 'ahead' of the cursor on its line;
        '' at the line's end."""
        text = self.text()
        k    = self.i_col + ahead
        return text[k] if k < len(text) else ""

    def next_line(self):
        """RETURN: None. The cursor stands at the next line's beginning."""
        self.i_line += 1
        self.i_col   = 0

    def blank_end(self):
        """RETURN: int, the column of the first non-blank at or after the
        cursor on its line."""
        text, k = self.text(), self.i_col
        while k < len(text) and text[k] in " \t": k += 1
        return k

    def comment_at(self, k):
        """RETURN: bool, a comment begins at column 'k' of the line."""
        text = self.text()
        return k < len(text) and (text[k] == "#" or text.startswith("//", k))

    def line_free_at(self, k):
        """RETURN: bool, nothing but a comment follows column 'k'."""
        return k >= len(self.text()) or self.comment_at(k)

    def skip_separators(self):
        """RETURN: None. Skips blanks, line ends, commas and comments."""
        while not self.at_end():
            k = self.blank_end()
            if self.line_free_at(k):
                self.next_line()
                continue
            if self.text()[k] == ",":
                self.i_col = k + 1
                continue
            self.i_col = k
            return

    def edit(self, column, deleted, inserted):
        """RETURN: None. Notes a replacement on the current line."""
        self.edit_list.append((self.i_line, column, deleted, inserted))

    #  -- the grammar --------------------------------------------------------
    def body(self, terminator):
        """RETURN: None. Walks entries up to 'terminator' ('}' or None)."""
        while True:
            self.skip_separators()
            if self.at_end():
                if terminator is not None: raise _Faulty("'}' missing")
                return
            if self.peek() == terminator:
                self.i_col += 1
                return
            if self.peek() == "}": raise _Faulty("unmatched '}'")
            self.entry()
            self.parted("}" if terminator else None)

    def parted(self, closer):
        """RETURN: None. Where another entry or item follows on the line
        with blanks alone between, a ',' parts them."""
        if self.at_end(): return
        k = self.blank_end()
        if self.line_free_at(k): return
        if self.text()[k] in ",]}" or self.text()[k] == closer: return
        if k - self.i_col >= 2:
            self.edit(self.i_col, 1, ",")      # the first blank becomes ','
        else:
            self.edit(self.i_col, 0, ",")

    def entry(self):
        """RETURN: None. Walks one 'key = value', 'key: value' or
        'key { ... }'."""
        begin = self.i_col
        if self.peek() == '"':
            self.string()
        else:
            key = _OLD_TOKEN_RE.match(self.text(), self.i_col).group()
            if not key: raise _Faulty("no key")
            self.i_col += len(key)
            if "." in key or any(c in _KEY_STOP_SET for c in key) \
               or "//" in key:
                self.edit(begin, len(key), '"%s"' % key.replace("\\", "\\\\"))
        key_end = self.i_col
        k       = self.blank_end()
        sign    = self.text()[k] if k < len(self.text()) else ""
        if sign == "{":
            self.i_col = k
            self.value(in_list_f=False)
            return
        if sign not in ("=", ":"): raise _Faulty("no binder")
        self.i_col = k + 1
        v = self.blank_end()
        if self.line_free_at(v) or self.text()[v] in ",}":
            #  A BINDER WITH NO VALUE: nothing, written out.
            self.edit(key_end, k + 1 - key_end, ": null")
            self.i_col = v
            return
        #  ':' TOUCHES THE KEY; the blanks before '=' and after it stay, but
        #  one: 'a = 1' reads 'a: 1', and values aligned under each other
        #  stay aligned.
        before_n, after_n = k - key_end, v - k - 1
        blank_n = before_n + after_n - 1 if before_n else after_n
        self.edit(key_end, v - key_end, ":" + " " * max(1, blank_n))
        self.i_col = v
        self.value(in_list_f=False)

    def value(self, in_list_f):
        """RETURN: None. Walks one value."""
        c = self.peek()
        if c == "{":
            self.i_col += 1
            self.body("}")
        elif c == "[":
            self.i_col += 1
            self.items()
        elif c == "$" and self.peek(1) == '"':
            self.i_col += 1
            self.string(brace_f=True)
        elif c == "!" and self.peek(1) == '"':
            #  '!"..."' -> '!{ ... }' (ruled 2026-12-21)
            begin = self.i_col
            self.i_col += 1
            self.string(brace_f=True, escape_f=False)
            self.edit(begin, 2, "!{ ")
            self.edit(self.i_col - 1, 1, " }")
        elif c == '"':
            self.string()
        else:
            self.bare()

    def items(self):
        """RETURN: None. Walks a list's items up to ']'."""
        while True:
            self.skip_separators()
            if self.at_end(): raise _Faulty("']' missing")
            if self.peek() == "]":
                self.i_col += 1
                return
            self.value(in_list_f=True)
            self.parted("]")

    def string(self, brace_f=False, escape_f=True):
        """RETURN: None. Walks '"..."' or '\"\"\"...\"\"\"' from its first quote;
        with 'brace_f' a '"' inside '{ }' opens a key."""
        if self.text().startswith('"""', self.i_col):
            self.i_col += 3
            while not self.at_end():
                end = self.text().find('"""', self.i_col)
                if end >= 0:
                    self.i_col = end + 3
                    return
                self.next_line()
            raise _Faulty("'\"\"\"' missing")
        text, k = self.text(), self.i_col + 1
        while k < len(text):
            if escape_f and text[k] == "\\":
                k += 2
                continue
            if brace_f and text[k] == "{":
                if text.startswith("{{", k):
                    k += 2
                    continue
                if k + 1 < len(text) and text[k + 1] == '"':
                    end = text.find('"', k + 2)
                    if end == -1: raise _Faulty("'\"' missing")
                    k = end + 1
                    continue
            if text[k] == '"':
                self.i_col = k + 1
                return
            k += 1
        raise _Faulty("'\"' missing")

    def bare(self):
        """RETURN: None. Walks a bare value; the retired words are
        rewritten."""
        text = self.text()
        raw  = _OLD_TOKEN_RE.match(text, self.i_col).group()
        if raw in ("+", "-"):
            #  A SIGN STANDING APART from its digits stays as written.
            k = self.i_col + 1
            while k < len(text) and text[k] in " \t": k += 1
            after = _OLD_TOKEN_RE.match(text, k).group()
            if after and after[0] in "0123456789.":
                self.i_col = k + len(after)
                return
        i_comment = raw.find("//")
        if i_comment != -1: raw = raw[:i_comment]
        if not raw: raise _Faulty("no value")
        if raw in _WORD_DB:
            self.edit(self.i_col, len(raw), _WORD_DB[raw])
        self.i_col += len(raw)


def converted(text, line_list):
    """
    RETURN: str,  'text' with every edit of the walk over 'line_list' (its
                  HWUCON lines, as the reader takes them) applied.
            None, the lines do not follow the old grammar.
    """
    walk = _Walk(line_list)
    try:
        walk.body(None)
    except (_Faulty, IndexError):
        return None
    file_line_list = text.split("\n")
    for i_line, column, deleted, inserted in sorted(walk.edit_list,
                                                    reverse=True):
        source = line_list[i_line]
        line   = file_line_list[source.line - 1]
        k      = source.column_offset + column
        file_line_list[source.line - 1] = line[:k] + inserted \
                                          + line[k + deleted:]
    return "\n".join(file_line_list)


def plain_lines(text):
    """RETURN: list[SourceLine], the whole text as lines, parted at LF alone:
    'converted' puts its edits back by the same parting."""
    return [hwucon.SourceLine(line, i, 0)
            for i, line in enumerate(text.split("\n"), start=1)]


def hwucon_lines(path, text, embedded_lines=None):
    """
    RETURN: list[SourceLine], the HWUCON lines of the file: a '.conf' whole,
            else what 'embedded_lines(text)' finds in it.
            None, the file holds none, or no 'embedded_lines' is given.
    """
    if path.endswith(".conf"): return plain_lines(text)
    if embedded_lines is None: return None
    return embedded_lines(text)


def tree(node):
    """RETURN: object, 'node' as plain data -- positions left out, a
    'given' block as an entry of its own -- for comparing two parses."""
    if hasattr(node, "entry_list"):
        pair_list = [(entry.key, tree(entry.node))
                     for entry in node.entry_list]
        if getattr(node, "given", None) is not None:
            pair_list.append(("<given>", tree(node.given)))
        return ("{", tuple(pair_list))
    if hasattr(node, "item_list"):
        return ("[", tuple(tree(item) for item in node.item_list))
    return (type(node.value).__name__, node.value)


def judged(path, text, old_parse, embedded_lines=None):
    """
    RETURN: [0] str | None, the converted text; None where nothing changes
                or the file cannot be converted.
            [1] str, what happened, one line.
    'old_parse(line_list, file)' is the parser the text was written for;
    'embedded_lines' as in 'hwucon_lines'.
    """
    line_list = hwucon_lines(path, text, embedded_lines)
    if line_list is None: return None, "no HWUCON"
    old_document, old_fault_list = old_parse(line_list, path)
    if old_fault_list:
        return None, "LEFT ALONE: faulty already (%i faults)" \
                     % len(old_fault_list)
    new_text = converted(text, line_list)
    if new_text is None:
        return None, "LEFT ALONE: the walk does not follow it"
    if new_text == text: return None, "unchanged"
    new_document, new_fault_list = hwucon.parse(
        hwucon_lines(path, new_text, embedded_lines), path)
    if new_fault_list:
        return None, "LEFT ALONE: the rewrite reads with %i faults, " \
                     "first: %s" % (len(new_fault_list), new_fault_list[0])
    if tree(new_document) != tree(old_document):
        return None, "LEFT ALONE: the rewrite reads to another tree"
    return new_text, "converted"


def file_list_of(argument_list):
    """RETURN: list[str], the files named and the files below the
    directories named, sorted; OUT, GOOD, TMP, BOOK and .git left out."""
    result = []
    for argument in argument_list:
        if os.path.isfile(argument):
            result.append(argument)
            continue
        for root, dir_list, name_list in os.walk(argument):
            dir_list[:] = sorted(d for d in dir_list if d not in _SKIP_DIR_SET)
            result.extend(os.path.join(root, name) for name in sorted(name_list))
    return result


def main(argv, old_parse=None, embedded_lines=None):
    """RETURN: int, 0 where every file holding HWUCON was converted or
    needed nothing; 1 where one was left alone. 'embedded_lines' as in
    'hwucon_lines'."""
    check_f  = "--check" in argv
    old_parse = old_parse or _parse_old
    left_n   = 0
    for path in file_list_of([a for a in argv if a != "--check"]):
        try:
            with open(path, encoding="utf-8", newline="") as fh: text = fh.read()
        except (UnicodeDecodeError, OSError):
            continue
        new_text, what = judged(path, text, old_parse, embedded_lines)
        if what in ("no HWUCON", "unchanged"): continue
        print("%-12s %s" % (what.split(":")[0], path)
              + ("" if what == "converted" else "  -- " + what))
        if new_text is None:
            left_n += 1
            continue
        if not check_f:
            with open(path, "w", encoding="utf-8", newline="") as fh:
                fh.write(new_text)
    return 1 if left_n else 0


def _parse_old(line_list, file):
    """RETURN: as 'hwucon.parse', for the OLD language: the walk itself
    is the judge where no old parser is at hand -- a text it follows is
    taken as faultless, and its tree is the new parse of the rewrite."""
    text = "\n".join(line.text for line in line_list)
    plain = plain_lines(text)
    new_text = converted(text, plain)
    if new_text is None: return None, ["the walk does not follow it"]
    return hwucon.parse(plain_lines(new_text), file)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
