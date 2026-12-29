#! /usr/bin/env python3
#
# @hwut {
#     title:      "HWUCON parser: structure"
#     choices {
#         structure   { requirements: ["test_writing_support.python.hwucon_objects_and_lists", "test_writing_support.python.hwucon_separators"] }
#         oneline     { requirements: ["test_writing_support.python.hwucon_separators"] }
#         comments    { requirements: ["test_writing_support.python.hwucon_comments"] }
#         binding     { requirements: ["test_writing_support.python.hwucon_binding_and_separating"] }
#         blanks      { requirements: ["test_writing_support.python.hwucon_blanks"] }
#         paths       { requirements: ["test_writing_support.python.hwucon_paths_and_members"] }
#         named       { requirements: ["test_writing_support.python.hwucon_names_in_quotes"] }
#     }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: STRUCTURE, the one subject of this page: how entries stand together --
         objects and lists, entries on one line, comments, binding and
         separating, characters that look like blanks, paths, names in quotes.
         One page of seven (ruled 2026-12-25: tests are grouped by
         subject, in every language); every port of the parser answers
         for it, choice for choice, held against its GOOD files by '.link'.

CHOICES: structure, oneline, comments, binding, blanks, paths, named;

DESCRIPTION:

structure  nested objects, the brace directly after a key, lists with
           comma and with newline separation, objects inside lists.

oneline    several entries on one line without commas: a bare value
           runs into the next key's binder and gives the key back.

comments   '#' and '//', whole-line and trailing; a comment never
           becomes content.

binding    COOKED, NOT ASSIGNED (intend/61 o-10, ruled 2026-12-19): only
           ':' binds -- '=' is refused, a brace after a key binds as
           ever; only ',' and the line's end separate -- a blank never
           does, between entries or items; nothing is spelt 'null' alone
           and a boolean 'true' or 'false' -- 'yes', 'no', 'nil', 'none',
           'nihil' are refused with their remedy; a binder with no value
           is a fault. A bare key is HOCON's unquoted text: a blank
           inside it belongs to it, '+' and its kin make it want quotes.

blanks     A CHARACTER THAT LOOKS LIKE A BLANK, OR LIKE NOTHING, IS NONE
           OF THEM (README H-83): a no-break space, a zero-width space, a
           control character is a fault where it stands, named by its code
           point, in a key as in a value; quotes and comments keep it. It
           ends no line. MEASURED before (2026-12-22): 'k<U+00A0>: 1' bound
           a key that no eye tells from 'k', and said nothing. A column
           counts characters: behind 'ue Euro smiley' it is the editor's
           (H-7); six ports counted bytes.

paths      A DOT IN A BARE KEY IS A PATH, as in HOCON (intend/61 o-10,
           ruled 2026-12-19): 'a.b: 1' states the member 'b' of 'a'. A
           later line may DESCRIBE FURTHER MEMBERS of an object that
           stands -- by a path or by a second '{ }' -- and A MEMBER
           STANDS ONCE: stated twice it is refused, nothing is
           overwritten. A key in quotes is one key, dots and all. A path
           into what holds no object, a name missing beside a dot, a key
           in three quotes and an empty key: each a fault.

named      A NAME IS WRITTEN AS THE KEY IS WRITTEN (ruled 2026-12-19):
           '{name}', '{a.b}' by path, '{"a key"}' in quotes -- THE SCAN
           KNOWS THE BRACES, a double quote inside them opens the key and
           ends neither the template nor the expression. A key is its
           text however written. Anything else between the braces is a
           fault.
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


def test_structure():
    """RETURN: None. Objects, lists, nesting."""
    run("nesting and key-brace",
        'outer {\n'
        '    inner: { deep: 1 }\n'
        '    braced { x: 2 }\n'
        '}\n')
    run("lists",
        'commas:   [one, two, three]\n'
        'newlines: [\n'
        '    1\n'
        '    2\n'
        ']\n'
        'objects:  [ { a: 1 }, { a: 2 } ]\n'
        'empty:    []\n')
    #  NESTING AS DEEP AS MEMORY ALLOWS (ruled 2026-12-20: "a 'stack'
    #  instead of recursion ... so that I would not rely on the python call
    #  stack size"). MEASURED before: some 330 levels raised RecursionError.
    #  The levels stand in 'given', which the tree does not show: the
    #  result is one line, the depth any. One level a line: a port reads a
    #  line of 90 000 characters as slowly as it may, and what is measured
    #  here is the nesting.
    run("%d nested objects and lists, %d brackets" % (DEEP_N, DEEP_EXPRESSION_N),
        "given {\n" + "o {\n" * DEEP_N + "}\n" * DEEP_N + "}\n"
        "given {\nl: " + "[\n" * DEEP_N + "]\n" * DEEP_N + "}\n"
        "given {\nm: [\n" + "{ m: [\n" * DEEP_N + "1\n" + "] }\n" * DEEP_N + "]\n}\n"
        'e: !{ ' + "(" * DEEP_EXPRESSION_N + "1" + ")" * DEEP_EXPRESSION_N + ' }\n'
        'f: !{ ' + "-" * DEEP_EXPRESSION_N + "1" + ' }\n')
    run("a fault %d levels deep: one fault, the rest read" % DEEP_N,
        "given {\n" + "o {\n" * DEEP_N + "x: yes\n" + "}\n" * DEEP_N + "}\n"
        "after: 1\n")
    #  A BYTE ORDER MARK before the text is no part of the first key
    #  (ruled 2026-12-20). MEASURED before: the key read '\ufeffbom'.
    run("a byte order mark before the text",
        "\ufeffbom: 1\n")


def test_oneline():
    """RETURN: None. Entries sharing a line, without commas."""
    run("two entries, one line, no comma",
        'caps { timeout_sec: 30, network: false }\n')
    run("a quoted value with blanks, beside a following key",
        'a { build: "make %.exe", timeout_sec: 5 }\n')
    run("three entries, one line",
        'x { a: 1, b: "two", c: { d: 3 } }\n')


def test_comments():
    """RETURN: None. Both comment forms, whole-line and trailing."""
    run("comments",
        '# whole line\n'
        'a: 1   # trailing\n'
        '// slashes too\n'
        'b: 2   // trailing slashes\n'
        'c: bare value # comment cut\n')


def test_blanks():
    """RETURN: None. A character that looks like a blank, or like nothing, is
    named where it stands; a column counts characters."""
    run("a no-break space, in a key and in a value",
        'k\xa0: 1\n'
        'k\xa02: 2\n'
        '\xa0k3: 3\n'
        'caps\xa0{\n'
        '    log: 1\n'
        '}\n'
        'v1:\xa01\n'
        'v2: 2\xa0\n'
        'v3: tr\xa0ue\n'
        'v4: [1,\xa02 ]\n'
        'ok: 3\n')
    run("the first and the last character of every range of the list",
        'k1\x01: 1\n'
        'k2\x08: 1\n'
        'k3\x0b: 1\n'
        'k4\x0c: 1\n'
        'k5\x0e: 1\n'
        'k6\x1c: 1\n'
        'k7\x1f: 1\n'
        'k8\x7f: 1\n'
        'k9\x9f: 1\n'
        'k10\xad: 1\n'
        'k11\u061c: 1\n'
        'k12\u1680: 1\n'
        'k13\u2000: 1\n'
        'k14\u200b: 1\n'
        'k15\u200e: 1\n'
        'k16\u200f: 1\n'
        'k17\u2028: 1\n'
        'k18\u202f: 1\n'
        'k19\u205f: 1\n'
        'k20\u2060: 1\n'
        'k21\u2066: 1\n'
        'k22\u2069: 1\n'
        'k23\u3000: 1\n'
        'k24\ufeff: 1\n'
        'ok: 3\n')
    run("their neighbours: a blank, and letters of a key",
        'k1\t: 1\n'
        'k2\xa1: 1\n'
        'k3\xac: 1\n'
        'k4\xae: 1\n'
        'k5\u200c: 1\n'
        'k6\u200d: 1\n'
        'k7\u2010: 1\n'
        'k8\u2027: 1\n'
        'k9\u2030: 1\n'
        'k10\u205e: 1\n'
        'k11\u3001: 1\n')
    run("no line end but LF, CR LF and CR",
        'a: 1\x0b\n'
        'b: 1\x0c\n'
        'c: 1\x85\n'
        'd: 1\u2028\n'
        'e: 1\u2029\n'
        'f: 1\n'
        'g: x\n')
    run("quotes and comments keep it",
        '# a\xa0comment\n'
        '"k\xa0": 1    #\xa0and one behind a value\n'
        'given { "n\xa0": "v", s: "in\xa0side" }\n'
        't: $"{"n\xa0"}"    //\xa0and another\n')
    run("a name in braces is written as a key is",
        'given { n: 1, s: "x", l: [1] }\n'
        'a: !{ {n\xa0} + 1 }\n'
        'b: !{ 1 +\xa01 }\n'
        'c: $"y{\xa0s}"\n'
        'd: ~[ {l\xa0} ]\n'
        'ok: 3\n')
    run("variants",
        'variants\xa0[ @OS [ LINUX,\xa0BSD ] ]\n'
        'a: 1\n'
        '@\xa0OS.LINUX { a: 2 }\n'
        '@OS.BSD\xa0: @OS.LINUX { a: 3 }\n')
    run("a column counts characters, not bytes",
        '"\xfc \u20ac \U0001f600": 1, z: 1\n'
        'b { "\xfc \u20ac \U0001f600": 1 } c\n'
        'd: $"\xfc \u20ac \U0001f600 {nowhere}"\n'
        'e: !{ {"\xfc \u20ac \U0001f600"} }\n'
        'f: [{ "\xfc \u20ac \U0001f600": 1 }, "\xfc \u20ac \U0001f600", x]\n'
        'k\xfc \u20ac \U0001f600\xa0: 1\n')


def test_binding():
    """RETURN: None. ':' binds; ',' and the line's end separate."""
    run("':' binds, a brace binds; '=' and '+=' are refused",
        'a: 1\n'
        'b = 2\n'
        'c { x: 1 }\n'
        'd: { y: 2 }\n'
        'f += 1\n')
    run("',' and the line's end separate, a blank never does",
        'a: 1, b: 2\n'
        'c: 3  d: 4\n'
        'e { x: 1 } f: 2\n'
        'l: [1, 2\n'
        '    3]\n'
        'm: [1 2]\n'
        'n: true # comment\n'
        'o: 1 // comment\n')
    run("the retired words, a binder without value",
        'a: yes\n'
        'b: no\n'
        'c: nil\n'
        'd: none\n'
        'e: nihil\n'
        'f: null\n'
        'g: [null, true, false]\n'
        'h:\n'
        'i: # comment\n'
        'j { k: }\n')
    run("a bare key: blanks inside belong to it; '+' wants quotes",
        'a b c: "abc"\n'
        'objective-c: 1\n'
        'c++: 2\n'
        '"c++": 3\n'
        'k: $"{a b c}!"\n')


def test_paths():
    """RETURN: None. Paths, members described later, a member once."""
    run("a dot parts a path; a key in quotes is one key",
        'caps.timeout_sec: 30\n'
        'caps.log: "/var"\n'
        '"delivery.json": 1\n'
        'a.b.c: true\n')
    run("further members: by a path, by a second brace, mixed",
        'caps { deep.x: 1 }\n'
        'caps.deep.y: 2\n'
        'caps { log: "/var" }\n'
        'caps { deep { z: 3 } }\n')
    run("a member stands once",
        'a: 12\n'
        'a: 13\n'
        'b.x: 1\n'
        'b.x: 2\n'
        'b { x: 3 }\n'
        'b: 4\n')
    run("what stands above is seen from a later brace of the object",
        'a { q: "Q" }\n'
        'a { y: $"{q}" }\n'
        'b.r: "R"\n'
        'b.s: $"{r}"\n')
    run("given: a second block and a path describe further keys",
        'given { r: "R" }\n'
        'given { s: "S" }\n'
        'given.t: "T"\n'
        'u: $"{r}{s}{t}"\n')
    run("faults: no object there, a name missing, three quotes, empty",
        'a: 12\n'
        'a.z: 1\n'
        'c..d: 1\n'
        '.e: 1\n'
        'f.: 1\n'
        '"""k""": 1\n'
        '"": 2\n'
        'ok: 3\n')


def test_named():
    """RETURN: None. A name is written as the key is written."""
    run("in quotes: template, text of several lines, expression",
        '"shop.sh report": "red"\n'
        '"base addr": 0x20\n'
        'base: 0x10\n'
        'a: $"{"shop.sh report"} failed"\n'
        'b: !{ {"base addr"} + {base} }\n'
        'c: $"""\n'
        '    {"shop.sh report"} twice\n'
        '    """\n')
    run("a key is its text however written; an escape in the name",
        'root: "/opt"\n'
        '"say \\"hi\\"": "hello"\n'
        'a: $"{"root"}/x"\n'
        'b: $"{"say \\"hi\\""} there"\n')
    run("by path",
        'caps.log: "/var"\n'
        'caps.deep.n: 3\n'
        '"caps.log": "one key"\n'
        'a: $"{caps.log}/x"\n'
        'b: !{ {caps.deep.n} * 2 }\n'
        'c: $"{"caps.log"}"\n')
    run("faults",
        'k: "v"\n'
        'n: 3\n'
        'a: $"{"nope"}"\n'
        'b: $"{"n"}"\n'
        'c: $"{"k" }"\n'
        'd: $"{""}"\n'
        'e: $"{"a\\qb"}"\n'
        'f: $"{k.x}"\n'
        'g: $"{k..x}"\n'
        'h: !{ {"k"} + 1 }\n'
        'i: $"{"k}"\n'
        'j: !{ {"k} + 1 }\n')


#  Deeper than a call stack carried before (Python: some 330 levels; Java,
#  Node, Bash, PowerShell: under 1000) -- read in no time where nesting
#  costs no stack. Many a port's page holds the text written out, and a
#  compiler may refuse a far longer one (VHDL's makes it: T-38); the
#  reference meets 100 000 in 'hwut/hwucon/TEST/test-parser-stress.py'.
DEEP_N            = 1000


DEEP_EXPRESSION_N = 1000


if __name__ == "__main__":
    HwutRunner(sys.argv, "HWUCON parser: structure;", {
        "structure":   test_structure,
        "oneline":     test_oneline,
        "comments":    test_comments,
        "binding":     test_binding,
        "blanks":      test_blanks,
        "paths":       test_paths,
        "named":       test_named,
    }).run()
