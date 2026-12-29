#! /usr/bin/env python3
#
# @hwut {
#     title:      "HWUCON parser: relations"
#     choices {
#         template          { requirements: ["test_writing_support.python.hwucon_templates"] }
#         derived           { requirements: ["test_writing_support.python.hwucon_derived_integers"] }
#         own-keys          { requirements: ["test_writing_support.python.hwucon_private_keys"] }
#         relations         { requirements: ["test_writing_support.python.hwucon_relations"] }
#         relation-faults   { requirements: ["test_writing_support.python.hwucon_relations", "test_writing_support.python.hwucon_faults_are_values"] }
#     }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: RELATIONS, the one subject of this page: a value made from other values
         -- templates, derived integers, the author's own keys in 'given',
         list relations and variant relations, and their faults.
         One page of seven (ruled 2026-12-25: tests are grouped by
         subject, in every language); every port of the parser answers
         for it, choice for choice, held against its GOOD files by '.link'.

CHOICES: template, derived, own-keys, relations, relation-faults;

DESCRIPTION:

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

given    'given { }' HOLDS THE AUTHOR'S OWN KEYS (intend/61 o-7, ruled
           2026-12-18): templates and expressions below name them as
           they name any key above; they are no entries of the object
           -- no consumer meets them. Seen from the object that states
           the block and from every object inside it, never from
           outside. 'given' without braces is a fault; a second block
           in one object describes further keys of it (see 'paths').

relations  RELATIONS (ruled 2026-12-21, README section 9): a list made of
           lists, '~[ {base}, "-O2", {extra} ]', in the order written; in
           a variant section the key names its general value, '{flags}'
           in 'flags: ~[ {flags}, "/utf-8" ]' -- wherever the general
           key stands; '@OS.MACOS : @OS.BSD { ... }' reads as BSD does,
           and as its own entries say; a chain of three. Read for no
           variant, each one, and one the text holds no section for.

relation-faults  every fault of a list relation and of a variant
           relation, the same for every reading.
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


if __name__ == "__main__":
    HwutRunner(sys.argv, "HWUCON parser: relations;", {
        "template":          test_template,
        "derived":           test_derived,
        "own-keys":          test_private,
        "relations":         test_relations,
        "relation-faults":   test_relation_faults,
    }).run()
