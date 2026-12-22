#! /usr/bin/env python3
#
# @hwut {
#     title:      "HWUCON parser: annotated tree"
#     choices {
#         binding   { requirements: ["test_writing_support.python.hwucon_binding_and_separating"] }
#         blanks    { requirements: ["test_writing_support.python.hwucon_blanks"] }
#         comments  { requirements: ["test_writing_support.python.hwucon_comments"] }
#         derived   { requirements: ["test_writing_support.python.hwucon_derived_integers"] }
#         escapes   { requirements: ["test_writing_support.python.hwucon_strings_quoted"] }
#         faults    { requirements: ["test_writing_support.python.hwucon_faults_are_values", "test_writing_support.python.hwucon_duplicate_key"] }
#         fuzz      { requirements: ["test_writing_support.python.hwucon_faults_are_values"] }
#         numbers   { requirements: ["test_writing_support.python.hwucon_numbers"] }
#         oneline   { requirements: ["test_writing_support.python.hwucon_separators"] }
#         operators { requirements: ["test_writing_support.python.hwucon_keys"] }
#         paths     { requirements: ["test_writing_support.python.hwucon_paths_and_members"] }
#         positions { requirements: ["test_writing_support.python.hwucon_positions"] }
#         named     { requirements: ["test_writing_support.python.hwucon_names_in_quotes"] }
#         own-keys  { requirements: ["test_writing_support.python.hwucon_private_keys"] }
#         quoting   { requirements: ["test_writing_support.python.hwucon_strings_quoted"] }
#         range     { requirements: ["test_writing_support.python.hwucon_numbers"] }
#         refused   { requirements: ["test_writing_support.python.hwucon_refused_by_name"] }
#         scalars   { requirements: ["test_writing_support.python.hwucon_strings_quoted", "test_writing_support.python.hwucon_booleans_and_nothing", "test_writing_support.python.hwucon_objects_and_lists"] }
#         template  { requirements: ["test_writing_support.python.hwucon_templates"] }
#         structure { requirements: ["test_writing_support.python.hwucon_objects_and_lists", "test_writing_support.python.hwucon_separators"] }
#         triple    { requirements: ["test_writing_support.python.hwucon_text_of_several_lines"] }
#         unclosed  { requirements: ["test_writing_support.python.hwucon_faults_are_values"] }
#         relations { requirements: ["test_writing_support.python.hwucon_relations"] }
#         relation-faults { requirements: ["test_writing_support.python.hwucon_relations", "test_writing_support.python.hwucon_faults_are_values"] }
#         "variants" { requirements: ["test_writing_support.python.hwucon_variants"] }
#         variant-faults { requirements: ["test_writing_support.python.hwucon_variants", "test_writing_support.python.hwucon_faults_are_values"] }
#         symbol-tables { requirements: ["test_writing_support.python.hwucon_symbol_tables"] }
#     }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: The HWUCON parser against HWUCON alone -- no exploration vocabulary
         appears anywhere in this file.

CHOICES: scalars, numbers, range, quoting, escapes, structure, oneline,
         comments, operators, refused, triple, template, derived, own-keys,
          paths, named, binding, blanks,
         faults, positions, unclosed, fuzz, variants, variant-faults,
         relations, relation-faults,
         symbol-tables;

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

structure  nested objects, the brace directly after a key, lists with
           comma and with newline separation, objects inside lists.

oneline    several entries on one line without commas: a bare value
           runs into the next key's binder and gives the key back.

comments   '#' and '//', whole-line and trailing; a comment never
           becomes content.

operators  where a key is expected, a run of operator signs ('-', '+',
           '*') or a delimiter (':') is named as what it is, never as a
           key. MEASURED before: 'a = 5 - = 1' parsed CLEAN into a key
           '-' bound to 1.

refused    'include', '${...}' and '+=' -- each refused BY NAME, never
           silently misread.

triple     a text of several lines between three double quotes: taken as
           written (no escape resolved), its common indentation removed,
           blank lines at both ends dropped; on one line; inside a list;
           with a quote and a comment marker inside; and one that never
           closes, which is a fault.

given    'given { }' HOLDS THE AUTHOR'S OWN KEYS (intend/61 o-7, ruled
           2026-12-18): templates and expressions below name them as
           they name any key above; they are no entries of the object
           -- no consumer meets them. Seen from the object that states
           the block and from every object inside it, never from
           outside. 'given' without braces is a fault; a second block
           in one object describes further keys of it (see 'paths').

blanks     A CHARACTER THAT LOOKS LIKE A BLANK, OR LIKE NOTHING, IS NONE
           OF THEM (README H-83): a no-break space, a zero-width space, a
           control character is a fault where it stands, named by its code
           point, in a key as in a value; quotes and comments keep it. It
           ends no line. MEASURED before (2026-12-22): 'k<U+00A0>: 1' bound
           a key that no eye tells from 'k', and said nothing. A column
           counts characters: behind 'ue Euro smiley' it is the editor's
           (H-7); six ports counted bytes.

binding    COOKED, NOT ASSIGNED (intend/61 o-10, ruled 2026-12-19): only
           ':' binds -- '=' is refused, a brace after a key binds as
           ever; only ',' and the line's end separate -- a blank never
           does, between entries or items; nothing is spelt 'null' alone
           and a boolean 'true' or 'false' -- 'yes', 'no', 'nil', 'none',
           'nihil' are refused with their remedy; a binder with no value
           is a fault. A bare key is HOCON's unquoted text: a blank
           inside it belongs to it, '+' and its kin make it want quotes.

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

template   '$"..."' FILLS IN NAMES (intend/61, ruled 2026-12-18): '{name}'
           is the STRING the key 'name' holds, stated above in the same
           file, looked up from the enclosing object outwards; '{{' and
           '}}' are one brace. Between the braces stands a key and
           nothing else. A name not found, a name holding anything but a
           string, a lone brace: each a fault at its place. '"..."'
           stays as written. '$' before three double quotes: the text
           is laid out first, then filled in -- a value filled in is
           never re-indented.

derived    '!{ ... }' COMPUTES AN INTEGER: '+', '-', '*' and parentheses
           over integer literals of any radix and '{name}' of integer
           keys above. 64-bit signed at every step, leaving it a fault;
           no division, no float. The braces bound it, over as many lines
           as it needs; the former '!"..."' is refused, naming the new
           spelling (ruled 2026-12-21).

faults     duplicate keys, unterminated strings, unmatched and missing
           braces; the parse completes and reports them all at once.

positions  every key and value knows its file-relative place, offsets
           included -- the line and column an editor shows.

fuzz       TYPOS DO NOT HANG AND DO NOT RAISE: valid headers, each edited
           by one to four random insertions, deletions and duplications
           of the characters HWUCON reads ('deterministic_random', fixed
           seed); every parse must END within a bound and answer faults,
           never an exception. Only the counts are recorded. Measured
           before the fix of 'unclosed': 49 of 400 hung.

symbol-tables  THE GIVENS OF ONE TEXT ARE A SYMBOL TABLE FOR ANOTHER
           (ruled 2026-12-20): 'givens' extracts the outermost 'given { }'
           of a text, 'symbol_table' makes one of plain values, and
           'parse(..., given=...)' hands them in -- named as keys stated
           before the text; the text's own keys stand before them; a
           name found nowhere says so. README H-75.

variants   THE TEXT DECLARES ITS VARIANTS, THE CALLER NAMES THE ONES HE
           READS FOR (ruled 2026-12-20): 'variants [ @OS [ WINDOWS [ 10 [
           SERVER, DESKTOP ] ], ... ], @TRANSPORT [ ... ] ]'; an object's
           '@OS.WINDOWS { }' applies where 'OS.WINDOWS' is named, member by
           member, where the general key stands -- a relation below reads
           the variant's value; a section inside a section applies where
           both are named; the tree never shows a section. Read for none,
           for OS.WINDOWS, for OS.WINDOWS + .10 + .10.SERVER, for OS.BSD +
           TRANSPORT.UDP; which variants applied ('triggered'). README
           section 16.

variant-faults  every fault of a declaration and of a section, the same
           for every reading; a set of two variants of one namespace, or
           of one the text does not declare, refused at the call.

relations  RELATIONS (ruled 2026-12-21, README section 9): a list made of
           lists, '~[ {base}, "-O2", {extra} ]', in the order written; in
           a variant section the key names its general value, '{flags}'
           in 'flags: ~[ {flags}, "/utf-8" ]' -- wherever the general
           key stands; '@OS.MACOS : @OS.BSD { ... }' reads as BSD does,
           and as its own entries say; a chain of three. Read for no
           variant, each one, and one the text holds no section for.

relation-faults  every fault of a list relation and of a variant
           relation, the same for every reading.

unclosed   a list whose ']' was forgotten before the object's '}', and
           a stray character in a list: the parse ENDS and says so once.
           It looped for ever, and a test header with the typo hung
           every face that explored its directory.
______________________________________________________________________________
"""
import sys
from config import HwutRunner                                # noqa: F401

from hwut.support.test_writing.python import hwucon as _module
from hwut.support.test_writing.python.hwucon import (parse, SourceLine,
                                                  ScalarNode, ListNode,
                                                  ObjectNode,
                                                  as_unsigned64)


def banner(label):
    """RETURN: None. Section heading."""
    print()
    print("--- %s ---" % label)


def lines(text, line_offset=0, column_offset=0):
    """RETURN: list[SourceLine], 'text' split, offsets applied
    uniformly."""
    return [SourceLine(line, i + line_offset, column_offset)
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


def test_refused():
    """RETURN: None. The three constructs that do not exist here; the
    key "include" in quotes, which is a key like any other."""
    run("refused, each by name",
        'include "other.conf"\n'
        '"include": "a.conf"\n'
        'a: ${outside.value}\n'
        'b += appended\n'
            'd: survives\n')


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


def test_private():
    """RETURN: None. The given block feeds names and leaves the tree."""
    run("named below; no entry of the object",
        'given {\n'
        '    root: "/opt/rig"\n'
        '    base: 0x4000_0000\n'
        '    log:  $"{root}/log"\n'
        '}\n'
        'title: $"{root} probe"\n'
        'hsync: !{ {base} + 0x10 }\n'
        'caps { deep: $"{log}/deep" }\n')
    run("an entry of the object stands before its given key",
        'given { x: "given" }\n'
        'x: "entry"\n'
        'y: $"{x}"\n')
    run("seen from inside the object only; stated above only",
        'a: $"{later}"\n'
        'given { later: "now" }\n'
        'inner { given { own: "mine" } }\n'
        'b: $"{own}"\n')
    run("no braces: a fault; a second block describes further keys",
        'given: 5\n'
        'given { a: "1" }\n'
        'given { b: "2" }\n'
        'c: $"{a}"\n'
        'd: $"{b}"\n')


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


def test_template():
    """RETURN: None. Names filled in, and every way a template fails."""
    q = '"' * 3
    run("names filled in, from the enclosing object outwards",
        'root: "/opt/gateway"\n'
        'caps {\n'
        '    log:  $"{root}/log"\n'
        '    deep: $"{log}/deep"\n'
        '}\n'
        'plain: "{root} stays as written"\n'
        'brace: $"{{root}} and }}"\n'
        'esc:   $"\\t{root}\\n"\n'
        'list:  [$"{root}/a", "{root}"]\n')
    run("several lines: laid out first, then filled in",
        'two: "x\\ny"\n'
        'doc: $%s\n'
        '    head {two}\n'
        '      tail {{ok}}\n'
        '    %s\n' % (q, q))
    run("faults: each at its place",
        'port: 8080\n'
        'a: $"{a}"\n'
        'b: $"{nowhere}"\n'
        'c: $"port {port}"\n'
        'd: $"lone } brace"\n'
        'e: $"{ root }"\n'
        'f: $"{open"\n'
        'g: $"{}"\n'
        'h: $"{-}"\n'
        '$"k": 1\n'
        'later: "L"\n'
        'i: $"{caps}"\n'
        'caps { x: 1 }\n'
        'j: $"{caps}"\n')


def test_derived():
    """RETURN: None. The integer expression, and every way it fails."""
    run("computed from keys above",
        'vga_base:  0x4000_1000\n'
        'adr_hsync: !{ {vga_base} + 0x10 }\n'
        'adr_vsync: !{ {vga_base} + 0x14 }\n'
        'stride:    !{ {vga_base} + 4 * (2 + 1) }\n'
        'seconds:   !{ 5 * 60 * 60 }\n'
        'negative:  !{ -(1 + 2) * - 0rIII }\n'
        'pattern:   !{ 0xFFFF_FFFF_FFFF_FFFF + 2 }\n'
        'list:      [!{ 1 + 1 }, !{ {adr_vsync} - {adr_hsync} }]\n')
    run("over several lines: a line end is a blank",
        'base: 0x4000_0000\n'
        'adr:  !{\n'
        '          {base}\n'
        '        + 4 * ( 2\n'
        '              + 1 ) }\n'
        'next: !{ {"adr"} + 1 }, last: 1\n')
    run("the ends of 64-bit signed: reached, and left",
        'max:  9223372036854775807\n'
        'a: !{ {max} }\n'
        'b: !{ {max} + 1 }\n'
        'c: !{ - {max} - 1 }\n'
        'd: !{ - {max} - 2 }\n'
        'e: !{ {max} * 2 }\n'
        'f: !{ - 0x8000_0000_0000_0000 }\n')
    run("faults: each at its place",
        'text: "x"\n'
        'flag: true\n'
        'a: !{ 10 / 2 }\n'
        'b: !{ 1.5 + 1 }\n'
        'c: !{ {text} + 1 }\n'
        'd: !{ {flag} + 1 }\n'
        'e: !{ {nowhere} }\n'
        'f: !{}\n'
        'g: !{ 1 + }\n'
        'h: !{ (1 + 2 }\n'
        'i: !{ 1 2 }\n'
        'j: !{ 0x }\n'
        'k: !"1 + 1"\n'
        'l: !{ 1 + 1\n'
        'l: 1\n')


def test_faults():
    """RETURN: None. Faults accumulate; the parse completes; a fault
    inside an object on one line leaves its brace to the object."""
    run("faults accumulate",
        'a: 1\n'
        'a: 2\n'
        'b: "unterminated\n'
        '}\n'
        'c {\n'
        '    d: 3\n')
    #  A FAULT IN AN OBJECT ON ONE LINE LEAVES ITS BRACE to the object
    #  (reported 2026-12-20): MEASURED before, 'a { c++: 1 }' said the
    #  right fault and then "unterminated object: '}' missing" -- the
    #  recovery stepped to the next line, the brace with it.
    run("a fault inside an object on one line: one fault each",
        'a { c++: 1 }\n'
        'b { c = 1 }\n'
        'd { e: 1 f: 2 }\n'
        'g { h: ${x} }\n'
        'i { j { k: 1 x } }\n'
        'l: [1, ${y}, 2]\n'
        'm: 1 }\n'
        'n: 2\n')
    #  ONE MISTAKE, ONE FAULT, NAMED AS IT STANDS (measured 2026-12-20 by
    #  a mutation stress: each line one mistake). MEASURED before: 'a'
    #  and 'b' said two faults, the rest of the line read as a value;
    #  'c' the key as an item, then ':'; 'd' and 'e' bound null and said
    #  "after a value" of none; 'f' "found ''" of a form feed -- the
    #  token ended at Python's '\s', not at the grammar's blank (a
    #  no-break space alike: hwucon/TEST/test-parser-stress.py 'blanks').
    run("one mistake, one fault: an unquoted string is one",
        'a: xx 1\n'
        'b: [1 zz, 2]\n'
        'c: [k: 1]\n'
        'd: =1\n'
        'e:\f1\n'
        'f: [1,\f 2]\n'
        'g: yes please\n'
        'h: 99999999999999999999 x\n'
        'i: [xx yy, 2]\n'
        'j: 3\n')


def test_unclosed():
    """RETURN: None. A list whose ']' was forgotten ENDS: the brace
    closes the object, the fault is said once -- it once looped for
    ever, and a test header with the typo hung every face that read
    it."""
    run("a list closed by the object's brace",
        '"@hwut" { title: "B", choices: [ }\n'
        'after: 1\n')
    run("a stray character in a list",
        'a: [1, ; 2]\n')


#  Deeper than a call stack carried before (Python: some 330 levels; Java,
#  Node, Bash, PowerShell: under 1000) -- read in no time where nesting
#  costs no stack. Many a port's page holds the text written out, and a
#  compiler may refuse a far longer one (VHDL's makes it: T-38); the
#  reference meets 100 000 in 'hwut/hwucon/TEST/test-parser-stress.py'.
DEEP_N            = 1000
DEEP_EXPRESSION_N = 1000


FUZZ_SEED_TUPLE = (
    '"@hwut" {\n'
    '    title:    "T"\n'
    '    choices:  ["a", "b"]\n'
    '    tolerance { eq_pattern: ["x.*"] }\n'
    '    n:        -1.5e3\n'
    '    f:        true\n'
    '}\n',
    'hwut {\n'
    '    target     { clean: "./c.sh" }\n'
    '    dependency { "a.py": ["b.py one"] }\n'
    '    ignore:     ["x"]   // comment\n'
    '    # comment\n'
    '}\n')
#  WHAT A TYPO IS MADE OF: the characters HWUCON gives meaning to, a few
#  that it refuses by name, and some ordinary ones.
FUZZ_ALPHABET = tuple('{}[]",=:#/\\$ \n\t-+.eE0a') \
                + ('"""', '${', '//', '+=')
FUZZ_INPUT_N  = 3000
FUZZ_BOUND_S  = 0.5              # one parse takes well under a millisecond


def mutated(stream, text):
    """RETURN: str, 'text' edited by one to four random insertions,
               deletions and duplications of a short stretch."""
    for _ in range(stream.next_int(1, 4)):
        i = stream.next_int(0, len(text))
        match stream.next_int(0, 2):
            case 0: text = text[:i] + stream.select(FUZZ_ALPHABET) + text[i:]
            case 1: text = text[:i] + text[i + 1:]
            case _:
                j = stream.next_int(0, len(text))
                text = text[:i] + text[j:j + 5] + text[i:]
    return text


def test_fuzz():
    """RETURN: None. Every mutated header ends and answers faults."""
    import signal
    from hwut.support.test_writing.python.deterministic_random import \
        DeterministicStream

    class Hang(Exception):
        """A parse past FUZZ_BOUND_S."""

    def alarmed(*_):
        raise Hang()

    signal.signal(signal.SIGALRM, alarmed)
    stream  = DeterministicStream(4711)
    tally   = {"clean": 0, "with faults": 0, "hang": 0, "exception": 0}
    example = {}
    for _ in range(FUZZ_INPUT_N):
        text = mutated(stream, stream.select(FUZZ_SEED_TUPLE))
        try:
            signal.setitimer(signal.ITIMER_REAL, FUZZ_BOUND_S)
            _document, fault_list = parse(lines(text), "f.hocon")
            signal.setitimer(signal.ITIMER_REAL, 0)
            tally["with faults" if fault_list else "clean"] += 1
        except Hang:
            tally["hang"] += 1
            example.setdefault("hang", text)
        except Exception as error:                        # noqa: BLE001
            signal.setitimer(signal.ITIMER_REAL, 0)
            tally["exception"] += 1
            example.setdefault("exception",
                               "%s: %s\n%s" % (type(error).__name__,
                                               error, text))
    banner("%d mutated headers" % FUZZ_INPUT_N)
    for key, n in tally.items():
        print("    %-12s %d" % (key, n))
    for key, text in example.items():
        print("FIRST %s:\n%s" % (key.upper(), text))


def test_positions():
    """RETURN: None. Offsets carried: the same text reported at its
    place in a larger file, as an unwrapped header would be."""
    text = ('hwut {\n'
            '    title: "T"\n'
            '}')
    run("plain: as its own file", text)
    run("offset: same text, region begins at line 40, 3 columns "
        "stripped", text, line_offset=39, column_offset=3)


VARIANT_TEXT = (
    'variants [\n'
    '    @OS        [ WINDOWS [ 10 [ SERVER, DESKTOP ], 11 [ SERVER, DESKTOP ] ],\n'
    '                 LINUX, MACOS, BSD, QNX ]\n'
    '    @TRANSPORT [ TCP, UDP, CAN, MOST ]\n'
    ']\n'
    '# general first, the sections of an object at its end\n'
    'env { PYTHON:  "python3"\n'
    '      path:    ["adm/tools"]\n'
    '      command: $"{PYTHON} -m hwut"\n'
    '      @OS.WINDOWS { PYTHON: "python"\n'
    '                    @OS.WINDOWS.10 { @OS.WINDOWS.10.SERVER  { PYTHON: "py -3.9" }\n'
    '                                     @OS.WINDOWS.10.DESKTOP { PYTHON: "py" } } }\n'
    '      @OS.LINUX   { path: ["/usr/local/bin"] } }\n'
    '# an object in a section adapts the members it names, no more\n'
    'greeting { x: "Hi", y: "world" }\n'
    '@OS.WINDOWS { greeting { x: "Hallo" } }\n'
    'line: $"{greeting.x} {greeting.y}"\n'
    '# a section above the key it overrides\n'
    '@OS.BSD { tmp: "/var/tmp" }\n'
    'tmp: "/tmp"\n'
    'log: $"{tmp}/hwut.log"\n'
    'link { port: 5000, retries: 0\n'
    '       @OS.BSD { @TRANSPORT.TCP { port: 7000 }\n'
    '                 @TRANSPORT.UDP { port: 7001, retries: 3 } } }\n'
    '# an object in a list; a given block\n'
    'step: [ { run: "make", @OS.WINDOWS { run: "nmake" } }, { run: "test" } ]\n'
    'given { root: "/opt"\n'
    '        @OS.WINDOWS { root: "C:/hwut" } }\n'
    'bin: $"{root}/bin"\n')

VARIANT_FAULT_TEXT = (
    'variants [ @OS [ WINDOWS [ 10, 11 ], LINUX ], @TRANSPORT [ TCP, UDP ] ]\n'
    'a: 1\n'
    '@OS.WINDOWS.12 { a: 2 }\n'
    '@WINDOWS { a: 2 }\n'
    '@OS.WINDOWS a: 2\n'
    'b { x: 0, @TRANSPORT.TCP { x: 1 }\n'
    '          @OS.WINDOWS    { x: 2 } }\n'
    'c { x: 0, @OS.LINUX { x: 1 }\n'
    '          @OS.LINUX { x: 2 } }\n'
    'd { x: 0, @OS.LINUX { @OS.WINDOWS.10 { x: 1 } } }\n'
    'e { b { c: 0 }, @OS.WINDOWS { b.c: 1 }\n'
    '                @OS.LINUX { given { p: 1 } } }\n'
    '# a variant adapts what stands: no new key, an object as an object\n'
    'g { x: 1, h { y: 2 } }\n'
    '@OS.LINUX { g { z: 3, x { q: 1 }, h: 5, h2 { y: 4 } } }\n'
    'variants [ @X [ Y ] ]\n'
    'f { variants [ @X [ Y ] ] }\n'
    'variants: 5\n')

DECLARATION_FAULT_TEXT = (
    'variants [ @os [ windows ], OS [ A ], @B, @C [ D, D, @E ] ]\n')


def test_variants():
    """RETURN: None. One text read for no variant and three sets, with the
    variants each reading triggered."""
    for name_set in (set(), {"OS.WINDOWS"},
                     {"OS.WINDOWS", "OS.WINDOWS.10", "OS.WINDOWS.10.SERVER"},
                     {"OS.BSD", "TRANSPORT.UDP"}):
        triggered = set()
        document, fault_list = parse(lines(VARIANT_TEXT), "f.hocon",
                                     name_set, triggered=triggered)
        banner("read for %s" % (", ".join(sorted(name_set)) or "no variant"))
        show(document)
        for fault in fault_list: print("FAULT %s" % fault)
        print("triggered: %s" % (", ".join(sorted(triggered)) or "none"))


def test_variant_faults():
    """RETURN: None. The faults of sections and declarations, read for no
    variant and for one: the same; then the sets refused at the call."""
    for name_set in (set(), {"OS.LINUX"}):
        run("faults, read for %s" % (", ".join(sorted(name_set))
                                     or "no variant"),
            VARIANT_FAULT_TEXT, variant_set=name_set)
    run("faults of a declaration", DECLARATION_FAULT_TEXT)
    for name_set in ({"OS.WINDOWS", "OS.LINUX"}, {"OS.WINDOWS.12"},
                     {"WINDOWS"}):
        banner("handed in: %s" % ", ".join(sorted(name_set)))
        try:
            parse(lines(VARIANT_FAULT_TEXT), "f.hocon", name_set)
            print("read")
        except ValueError as error:
            print("ValueError: %s" % error)
    banner("a text that declares nothing, read for OS.WINDOWS")
    triggered = set()
    document, fault_list = parse(lines("a: 1\n"), "f.hocon", {"OS.WINDOWS"},
                                 triggered=triggered)
    show(document)
    print("faults: %d; triggered: %s" % (len(fault_list),
                                         ", ".join(sorted(triggered)) or "none"))


RELATION_TEXT = (
    'variants [ @OS [ WINDOWS, LINUX, BSD, MACOS ] ]\n'
    'base:  ["-Wall"]\n'
    'extra: ["-g", "-O0"]\n'
    'all:   ~[ {base}, "-O2", {extra} ]\n'
    'none:  ~[]\n'
    'tool {\n'
    '    flags: ~[ {base}, "-c" ]\n'
    '    exe:   "hwut"\n'
    '    @OS.WINDOWS { flags: ~[ {flags}, "/utf-8" ], exe: $"{exe}.exe" }\n'
    '    license: "free"\n'
    '    shell:   "sh"\n'
    '    retries: 1\n'
    '    port:    !{ {retries} * 2 }\n'
    '    @OS.BSD   { shell: "csh", retries: 3, port: !{ {port} + 1 } }\n'
    '    @OS.LINUX : @OS.BSD { }\n'
    '    @OS.MACOS : @OS.LINUX { license: "commercial" }\n'
    '}\n'
    'env { PATH: "/bin" }\n'
    '@OS.WINDOWS { env { PATH: $"{PATH};C:/rig" } }\n')

RELATION_FAULT_TEXT = (
    'variants [ @OS [ WINDOWS, LINUX, BSD, MACOS, SOLARIS ], @CPU [ ARM ] ]\n'
    'n: 3\n'
    'a: ~[ {n} ]\n'
    'b: ~[ {nowhere} ]\n'
    'c: ~[ "x" "y" ]\n'
    'd: ~[ {d} ]\n'
    't { k: 1\n'
    '    @OS.LINUX : @OS.BSD { k: 2 }\n'
    '    @OS.BSD { k: 3 }\n'
    '    @OS.WINDOWS : @CPU.ARM { k: 4 }\n'
    '    @OS.MACOS : { k: 5 }\n'
    '    @OS.SOLARIS { k: $"{k}", j: $"{j}" }\n'
    '    j: "late" }\n')


def test_relations():
    """RETURN: None. One text read for no variant and for each one: the
    lists joined, the general value named by its key, the related
    sections applied beneath their own."""
    for name_set in (set(), {"OS.WINDOWS"}, {"OS.BSD"}, {"OS.LINUX"},
                     {"OS.MACOS"}):
        run("read for %s" % (", ".join(sorted(name_set)) or "no variant"),
            RELATION_TEXT, variant_set=name_set)


def test_relation_faults():
    """RETURN: None. The faults of list and variant relations, read for no
    variant and for two: the same."""
    for name_set in (set(), {"OS.LINUX"}, {"OS.WINDOWS"}, {"OS.SOLARIS"}):
        run("faults, read for %s" % (", ".join(sorted(name_set))
                                     or "no variant"),
            RELATION_FAULT_TEXT, variant_set=name_set)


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
    HwutRunner(sys.argv, "HWUCON parser: annotated tree;", {
        "scalars":   test_scalars,
        "numbers":   test_numbers,
        "range":     test_range,
        "quoting":   test_quoting,
        "escapes":   test_escapes,
        "operators": test_operators,
        "structure": test_structure,
        "oneline":   test_oneline,
        "comments":  test_comments,
        "refused":   test_refused,
        "triple":    test_triple,
        "template":  test_template,
        "derived":   test_derived,
        "own-keys":  test_private,
        "paths":     test_paths,
        "binding":   test_binding,
        "blanks":    test_blanks,
        "named":     test_named,
        "unclosed":  test_unclosed,
        "fuzz":      test_fuzz,
        "faults":    test_faults,
        "positions": test_positions,
        "relations": test_relations,
        "relation-faults": test_relation_faults,
        "variants":  test_variants,
        "variant-faults": test_variant_faults,
        "symbol-tables": test_symbol_tables,
    }).run()
