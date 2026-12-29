#! /usr/bin/env python3
#
# @hwut {
#     title:      "HWUCON parser: variants"
#     choices {
#         "variants"       { requirements: ["test_writing_support.python.hwucon_variants"] }
#         variant-faults   { requirements: ["test_writing_support.python.hwucon_variants", "test_writing_support.python.hwucon_faults_are_values"] }
#     }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: VARIANTS, the one subject of this page: the text declares its variants,
         the caller names the ones he reads for; and every fault of a
         declaration and of a section.
         One page of seven (ruled 2026-12-25: tests are grouped by
         subject, in every language); every port of the parser answers
         for it, choice for choice, held against its GOOD files by '.link'.

CHOICES: variants, variant-faults;

DESCRIPTION:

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


if __name__ == "__main__":
    HwutRunner(sys.argv, "HWUCON parser: variants;", {
        "variants":         test_variants,
        "variant-faults":   test_variant_faults,
    }).run()
