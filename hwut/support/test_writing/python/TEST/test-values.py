#! /usr/bin/env python3
#
# @hwut {
#     title:      "HWUCON parser: values"
#     choices {
#         scalars     { requirements: ["test_writing_support.python.hwucon_strings_quoted", "test_writing_support.python.hwucon_booleans_and_nothing", "test_writing_support.python.hwucon_objects_and_lists"] }
#         numbers     { requirements: ["test_writing_support.python.hwucon_numbers"] }
#         range       { requirements: ["test_writing_support.python.hwucon_numbers"] }
#         quoting     { requirements: ["test_writing_support.python.hwucon_strings_quoted"] }
#         escapes     { requirements: ["test_writing_support.python.hwucon_strings_quoted"] }
#         triple      { requirements: ["test_writing_support.python.hwucon_text_of_several_lines"] }
#         operators   { requirements: ["test_writing_support.python.hwucon_keys"] }
#     }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: VALUES, the one subject of this page: what a scalar is and how it is
         written -- strings and their quoting, numbers in every radix, their
         range, the spellings of nothing, and the operator signs a key may be.
         One page of seven (ruled 2026-12-25: tests are grouped by
         subject, in every language); every port of the parser answers
         for it, choice for choice, held against its GOOD files by '.link'.

CHOICES: scalars, numbers, range, quoting, escapes, triple, operators;

DESCRIPTION:

scalars    quoted strings with escapes, integers, floats, booleans,
           the spellings of nothing; a value left empty is null. 'True'
           and 'NULL' are no words of the language: faults (H-19).

numbers    every radix, and '_' anywhere between digits as a visual
           helper carried into no value: decimal with sign and
           exponent, hexadecimal, binary, octal, and roman. A sign may
           stand apart from its digits. What spells no number in any
           radix is a string, and a string carries quotes; a sign
           apart from a SIGNED number makes none ('- -1.5e3'). Roman
           ends at 3999: '0rMMMCMXCIX' is a number, '0rMMMM' none (H-30).

range      EVERY INTEGER IS 64-BIT SIGNED (intend/61, 2026-12-18): a
           decimal outside -2^63 .. 2^63-1 is a fault; hexadecimal,
           binary and octal are 64-bit PATTERNS read in two's complement
           (0xFFFF_FFFF_FFFF_FFFF is -1), more than 64 bits a fault; a
           float beyond a double is a fault, never 'inf'. Then the
           UNSIGNED READING of each integer ('as_unsigned64'). MEASURED
           before: '1e999' read inf, '0x1_0000_0000_0000_0000' read
           2^64 here and 0 in the C port, both in silence.

quoting    A STRING VALUE IS WRITTEN IN DOUBLE QUOTES. An unquoted
           word that is no bare token is refused, and the message
           shows the word in the quotes it wants. A bare token ends
           at a blank, so no value ever runs into a comment marker or
           into the next key.

escapes    '\n', '\t', '\"' and '\\' are the escapes; a backslash before
           anything else is a fault at the backslash, and the string is
           refused. MEASURED before (2026-12-18): the backslash was
           dropped in silence -- "C:\\data" read 'C:data'.

triple     a text of several lines between three double quotes: taken as
           written (no escape resolved), its common indentation removed,
           blank lines at both ends dropped; on one line; inside a list;
           with a quote and a comment marker inside; and one that never
           closes, which is a fault.

operators  where a key is expected, a run of operator signs ('-', '+',
           '*') or a delimiter (':') is named as what it is, never as a
           key. MEASURED before: 'a = 5 - = 1' parsed CLEAN into a key
           '-' bound to 1.
______________________________________________________________________________
"""
import sys
from config import HwutRunner                                # noqa: F401

from hwut.support.test_writing.python import hwucon as _module
from hwut.support.test_writing.python.hwucon import (ListNode, ObjectNode,
                                                     as_unsigned64)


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


def test_scalars():
    """RETURN: None. Every scalar shape."""
    run("scalars",
        'a: bare\n'
        'b: "quoted \\"x\\" and \\n"\n'
        'c: 42\n'
        'd: -3.14\n'
        'e: 1e-6\n'
        'f: true\n'
        'g: no\n'
        'h: make %.exe\n'
        'i: "colon-bound"\n'
        'j: null\n'
        'k: nihil\nm: True\nn: NULL\n'
        'l: \n')


def test_numbers():
    """RETURN: None. Every radix, the helper, and the split sign."""
    run("decimal, with sign and exponent",
        'a: 42\n'
        'b: -0.12\n'
        'c: +7e212\n'
        'd: 6.02e23\n'
        'e: .5\n')
    run("the visual helper enters no value",
        'a: 1_000\n'
        'b: 7_000.5_5\n')
    run("hexadecimal, binary, octal",
        'a: 0xDEAD_BEEF\n'
        'b: 0b0111_11_01\n'
        'c: 0o3124\n'
        'd: 0XFF\n'
        'e: -0b1010\n')
    run("roman",
        'a: 0rIV\n'
        'b: 0rMCMLXXXIV\n'
        'c: -0rX\nd: 0rMMMCMXCIX\n')
    run("a sign standing apart from its digits",
        'a: - 0.12\n'
        'b: + 7\n'
        'c: - 0xFF\n'
        'd: - -1.5e3\n')
    run("what spells no number is a string, and carries quotes",
        'a: 1.2.3\n'
        'b: 0x\n'
        'c: 0b012\n'
        'd: 1__0\n'
        'e: 0rIIII\n'
        'f: 0rVX\ng: 0rMMMM\n')
    run("no arithmetic: this language computes nothing",
        'a: 5 - 1\n')


def test_range():
    """RETURN: None. The 64-bit integers, patterns, and the float's end;
    then the unsigned reading of each integer read."""
    run("decimal: the ends of 64-bit signed, and one beyond each",
        'a: 9223372036854775807\n'
        'b: -9223372036854775808\n'
        'c: - 9223372036854775808\n'
        'd: 9223372036854775808\n'
        'e: -9223372036854775809\n')
    run("hexadecimal, binary, octal: a 64-bit pattern, two's complement",
        'a: 0xFFFF_FFFF_FFFF_FFFF\n'
        'b: 0x8000_0000_0000_0000\n'
        'c: 0x7FFF_FFFF_FFFF_FFFF\n'
        'd: - 0xFFFF_FFFF_FFFF_FFFF\n'
        'e: 0b%s\n'
        'f: 0o1777777777777777777777\n'
        'g: 0x1_0000_0000_0000_0000\n'
        'h: 0o2000000000000000000000\n'
        'i: -0x8000_0000_0000_0000\n' % ("1" * 64))
    run("float: beyond a double is a fault, never inf",
        'a: 1.7976931348623157e308\n'
        'b: 1e999\n'
        'c: -1e999\n'
        'd: 1e-999\n')
    banner("the unsigned reading")
    document, _ = parse(lines('a: -1\n'
                              'b: 0x8000_0000_0000_0000\n'
                              'c: 42\n'
                              'd: 0\n'
                              'e: 9223372036854775807\n'
                              'f: 1.5\n'
                              'g: true\n'
                              'h: "7"\n'), "f.hocon")
    for entry in document.entry_list:
        print("    %s  %r -> %r" % (entry.key, entry.node.value,
                                  as_unsigned64(entry.node.value)))


def test_escapes():
    """RETURN: None. The four escapes, and a backslash before anything
    else."""
    run("the four escapes",
        'a: "tab\\there"\n'
        'b: "line\\nbreak"\n'
        'c: "say \\"so\\""\n'
        'd: "back\\\\slash"\n'
        'e: "C:\\\\temp"\n')
    run("no escape: a fault at the backslash, the string refused",
        'a: "C:\\data"\n'
        'b: "x\\qy"\n'
        'c: "\\u00e9"\n'
        'd: "two \\a and \\b"\n'
        'e: "survives"\n')
    run("in a key",
        '"a\\qb": 1\n'
        'c: 2\n')


def test_operators():
    """RETURN: None. Operator signs and delimiters where a key stands."""
    run("operator signs are no key",
        'a: 5 - 1\n'
        'b: 5 - = 1\n'
        'c: 2 * 3\n'
        '+: 1\n'
        '--: 1\n'
        'd: 4\n')
    run("a delimiter where a key stands",
        ': 1\n'
        '= 2\n'
        'e: 5\n')
    run("a key may hold such signs among others",
        'a-b: 1\n'
        '"x+": 2\n'
        '"-": 3\n')


def test_quoting():
    """RETURN: None. The quoted string, and the unquoted word."""
    run("quoted: blanks, comment markers and binders are content",
        'a: "make %.exe"\n'
        'b: "not # a comment"\n'
        'c: "x = y"\n'
        'd: "yes"\n')
    run("unquoted: refused, and shown in the quotes it wants",
        'a: make\n'
        'b: strip.pype\n'
        'c: [one, two]\n'
        'd: 1\n')


def test_triple():
    """RETURN: None. The text of several lines."""
    q = '"' * 3
    run("several lines: indentation and blank ends go",
        'doc: %s\n'
        '    First line.\n'
        '\n'
        '      indented more\n'
        '    last line\n'
        '    %s\n'
        'after: 1\n' % (q, q))
    run("on one line; beside another entry; in a list",
        'a: %sone line%s, b: 2\n'
        'c: [%sx%s, "y"]\n' % (q, q, q, q))
    run("as written: a quote, a backslash-n, a comment marker",
        'a: %ssays "no" \\n # not a comment%s\n' % (q, q))
    run("never closed: a fault, at its beginning",
        'a: 1\n'
        'b: %sopen\n'
        'c: 2\n' % q)


if __name__ == "__main__":
    HwutRunner(sys.argv, "HWUCON parser: values;", {
        "scalars":     test_scalars,
        "numbers":     test_numbers,
        "range":       test_range,
        "quoting":     test_quoting,
        "escapes":     test_escapes,
        "triple":      test_triple,
        "operators":   test_operators,
    }).run()
