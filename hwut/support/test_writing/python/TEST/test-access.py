#! /usr/bin/env python3
#
# @hwut {
#     title:      "HWUCON parser: access"
#     choices {
#         positions       { requirements: ["test_writing_support.python.hwucon_positions"] }
#         symbol-tables   { requirements: ["test_writing_support.python.hwucon_symbol_tables"] }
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

CHOICES: positions, symbol-tables;

DESCRIPTION:

positions  every key and value knows its file-relative place, offsets
           included -- the line and column an editor shows.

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
from hwut.support.test_writing.python.hwucon import (ListNode, ObjectNode)


def banner(label):
    """RETURN: None. Section heading."""
    print()
    print("--- %s ---" % label)


def parse(source, file, *argument_list, **reading):
    """RETURN: what 'parse' of the port returns. A text goes to it as it
    stands; lines that stand elsewhere in their file ('lines' with an
    offset) go to the inner reader, until no port knows such lines any
    more (spec/67 S-2)."""
    if isinstance(source, str):
        return _module.parse(source, file, *argument_list, **reading)
    return _module._parse_lines(source, file, *argument_list, **reading)


def lines(text, line_offset=0, column_offset=0):
    """RETURN: str, 'text' itself -- 'parse' parts it; with an offset
    list[_SourceLine], its lines numbered and shifted by it."""
    if not line_offset and not column_offset: return text
    return [_module._SourceLine(line, i + line_offset, column_offset)
            for i, line in enumerate(text.split("\n"), start=1)]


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


def run(label, text, line_offset=0, column_offset=0, variant_set=None):
    """RETURN: None. Parses 'text' -- for 'variant_set', where one is
    given -- and prints tree and faults."""
    banner(label)
    document, fault_list = parse(
        lines(text, line_offset, column_offset), "f.hocon", variant_set)
    show(document)
    for fault in fault_list:
        print("FAULT %s" % fault)


def test_positions():
    """RETURN: None. Offsets carried: the same text reported at its
    place in a larger file, as an unwrapped header would be."""
    text = ('hwut {\n'
            '    title: "T"\n'
            '}')
    run("plain: as its own file", text)
    run("offset: same text, region begins at line 40, 3 columns "
        "stripped", text, line_offset=39, column_offset=3)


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
        shared, _ = parse(lines(SHARED_TEXT), "shared.conf", name_set)
        table     = _module.givens(shared)
        banner("its givens, read for %s" % label)
        show(table)
        print("variants declared: %s" % ", ".join(table.variants))
        banner("handed in, with {test, choice}, read for %s" % label)
        document, fault_list = parse(
            lines(USING_TEXT), "f.hocon", name_set,
            given=[table, _module.symbol_table({"test": "test-a.py",
                                                "choice": "fast"})])
        show(document)
        for fault in fault_list: print("FAULT %s" % fault)
    run("nothing handed in", USING_TEXT)
    document, _ = parse(lines("a: 1\n"), "f.hocon")
    banner("a text without givens")
    print(_module.givens(document))


if __name__ == "__main__":
    HwutRunner(sys.argv, "HWUCON parser: access;", {
        "positions":       test_positions,
        "symbol-tables":   test_symbol_tables,
    }).run()
