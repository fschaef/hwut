#! /usr/bin/env python3
#
# @hwut {
#     title:      "HWUCON parser: access"
#     choices {
#         positions       { requirements: ["test_writing_support.python.hwucon_positions"] }
#         symbol-tables   { requirements: ["test_writing_support.python.hwucon_symbol_tables"] }
#         sources         { requirements: ["test_writing_support.python.hwucon_sources"] }
#     }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: ACCESS, the one subject of this page: how the parser PROVIDES what it
         read, apart from the language -- the place of every key and value,
         and the givens of one text as a symbol table for another.
         One page of seven (ruled 2026-12-25: tests are grouped by
         subject, in every language); every port of the parser answers
         for it, choice for choice, held against its GOOD files by '.link'.

CHOICES: positions, symbol-tables, sources;

DESCRIPTION:

positions  every key and value knows its place -- the line and column an
           editor shows.

sources    WHAT 'parse' READS (ruled 2026-12-23, README H-67, H-84): a text,
           bytes, or a stream. ONE text -- a key, an umlaut in quotes, a
           character beyond U+FFFF, a fault in its third line -- with each
           line end (LF, CR LF, CR), as a string, as bytes in UTF-8 with
           and without its mark and in UTF-16 of both orders, and from a
           stream: eighteen readings, each the same as the first. Then
           bytes that are no text: one fault, no document. A form a
           language has not is made by the page's own means.

symbol-tables  THE GIVENS OF ONE TEXT ARE A SYMBOL TABLE FOR ANOTHER
           (ruled 2026-12-20): 'givens' extracts the outermost 'given { }'
           of a text, 'symbol_table' makes one of plain values, and
           'parse(..., given=...)' hands them in -- named as keys stated
           before the text; the text's own keys stand before them; a
           name found nowhere says so. README H-75.
______________________________________________________________________________
"""
import sys
from config import HwutRunner                                # noqa: F401

from hwut.support.test_writing.python import hwucon as _module
from hwut.support.test_writing.python.hwucon import (parse, ListNode, ObjectNode)


def banner(label):
    """RETURN: None. Section heading."""
    print()
    print("--- %s ---" % label)


def show(node, indent=0):
    """RETURN: None. Prints the annotated tree, positions included."""
    pad = "    " * indent
    if isinstance(node, ObjectNode):
        print("%s{ at %s" % (pad, node.position))
        for entry in node.entry_list:
            print("%s  key '%s' at %s ->"
                  % (pad, entry.key, entry.key_position))
            show(entry.node, indent + 1)
        print("%s}" % pad)
    elif isinstance(node, ListNode):
        print("%s[ at %s" % (pad, node.position))
        for item in node.item_list:
            show(item, indent + 1)
        print("%s]" % pad)
    else:
        print("%s%r (%s) at %s"
              % (pad, node.value, type(node.value).__name__,
                 node.position))


def run(label, text, variant_set=None):
    """RETURN: None. Parses 'text' -- for 'variant_set', where one is
    given -- and prints tree and faults."""
    banner(label)
    document, fault_list = parse(
        text, "f.hocon", variant_set)
    show(document)
    for fault in fault_list:
        print("FAULT %s" % fault)


def test_positions():
    """RETURN: None. Every key and value at its line and column."""
    text = ('hwut {\n'
            '    title: "T"\n'
            '}')
    run("plain: as its own file", text)


SHARED_TEXT = (
    'variants [ @OS [ WINDOWS, LINUX ] ]\n'
    'given { root: "/opt/rig"\n'
    '        base: 0x4000_0000\n'
    '        @OS.WINDOWS { root: "C:/rig" } }\n'
    'title: "shared"\n')


USING_TEXT = (
    'log:   $"{root}/log"\n'
    'hsync: !{ {base} + 0x10 }\n'
    'run:   $"{test} {choice}"\n'
    'given { base: 7 }\n'
    'own:   !{ {base} }\n'
    'shell: "sh"\n'
    '@OS.WINDOWS { shell: "pwsh" }\n'
    'lost:  $"{nowhere}"\n')


def test_symbol_tables():
    """RETURN: None. A text's givens -- and its declared variants --
    extracted and handed to another parse, with a table of plain values;
    read for no variant and for OS.WINDOWS; then the same text with
    nothing handed in."""
    run("the shared text", SHARED_TEXT)
    for name_set in (set(), {"OS.WINDOWS"}):
        label     = ", ".join(sorted(name_set)) or "no variant"
        shared, _ = parse(SHARED_TEXT, "shared.conf", name_set)
        table     = _module.givens(shared)
        banner("its givens, read for %s" % label)
        show(table)
        print("variants declared: %s" % ", ".join(table.variants))
        banner("handed in, with {test, choice}, read for %s" % label)
        document, fault_list = parse(
            USING_TEXT, "f.hocon", name_set,
            given=[table, _module.symbol_table({"test": "test-a.py",
                                                "choice": "fast"})])
        show(document)
        for fault in fault_list: print("FAULT %s" % fault)
    run("nothing handed in", USING_TEXT)
    document, _ = parse("a: 1\n", "f.hocon")
    banner("a text without givens")
    print(_module.givens(document))


SOURCE_TEXT = ('name: "probe"\n'
               'city: "K\u00f6ln \U0001F600"\n'
               'port = 7\n'
               'last: [1, 2]\n')


def shown(source):
    """RETURN: str, what reading 'source' gives: the tree and the faults,
    as 'run' prints them."""
    import io
    from contextlib import redirect_stdout
    out = io.StringIO()
    with redirect_stdout(out):
        document, fault_list = parse(source, "f.hocon")
        show(document)
        for fault in fault_list:
            print("FAULT %s" % fault)
    return out.getvalue()


def test_sources():
    """RETURN: None. One text in eighteen forms reads alike; bytes that
    are no text are one fault."""
    import io
    banner("the text, lines ended by LF, a string")
    first = shown(SOURCE_TEXT)
    print(first, end="")
    banner("the same text in every form")
    for end_name, end in (("LF", "\n"), ("CR LF", "\r\n"), ("CR", "\r")):
        text = SOURCE_TEXT.replace("\n", end)
        for form_name, source in (
                ("a string",         text),
                ("UTF-8",            text.encode("utf-8")),
                ("UTF-8 with mark",  b"\xef\xbb\xbf" + text.encode("utf-8")),
                ("UTF-16 LE",        b"\xff\xfe" + text.encode("utf-16-le")),
                ("UTF-16 BE",        b"\xfe\xff" + text.encode("utf-16-be")),
                ("a stream",         io.BytesIO(text.encode("utf-8")))):
            answer = shown(source)
            print("%-6s %-16s %s" % (end_name, form_name,
                                     "as the first" if answer == first
                                     else "DIFFERS:\n" + answer))
    banner("bytes that are no text")
    for name, data in (("UTF-8",  b'a: 1\nb: "\xff"\n'),
                       ("UTF-16", b"\xff\xfe" + "a: 1\nb".encode("utf-16-le")
                                  + b"\x00\xd8" + "c".encode("utf-16-le"))):
        document, fault_list = parse(data, "f.hocon")
        for fault in fault_list:
            print("FAULT %s" % fault)
        print("entries: %d" % len(document.entry_list))


if __name__ == "__main__":
    HwutRunner(sys.argv, "HWUCON parser: access;", {
        "positions":       test_positions,
        "symbol-tables":   test_symbol_tables,
        "sources":         test_sources,
    }).run()
