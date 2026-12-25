#! /usr/bin/env python3
#
# @hwut {
#     title:      "HWUCON parser: folded tables"
#     choices {
#         reads    { requirements: ["test_writing_support.python.hwucon_folded_tables"] }
#         "variants" { requirements: ["test_writing_support.python.hwucon_tables_adapted_by_variants"] }
#         faults   { requirements: ["test_writing_support.python.hwucon_table_faults"] }
#     }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: FOLDED TABLES, the one subject of this page (ruled 2026-12-25: tests
         are grouped by subject, in every language). It is the page every
         port of the parser answers for, choice for choice, held against its
         GOOD files by '.link'. What only the reference is asked -- tables
         made by rule, mutated ones, the work per row, the writer -- stands
         in 'hwut/hwucon/TEST/test-tables.py'.

CHOICES: reads, variants, faults;

DESCRIPTION:

reads      A FOLDED TABLE SAYS THE KEYS ONCE (ruled 2026-12-23, built
           2026-12-24): 'key [ columns ] { name: [ cells ] }' and
           'key [ columns ]: [ [ cells ] ]' read as the objects written
           out in full -- rows with names and in a list, on one line and
           over several, every kind of cell, a cell that names the cells
           before it, columns that are paths, further members by a second
           table, tables without rows. Every key and value with its
           place. README H-85.

variants   A VARIANT ADAPTS A CELL FROM OUTSIDE, by table, row and column,
           and the cell behind it reads the adapted value: the same text
           read for one variant and for two. A section above its table, a
           section that is itself a table, sections in sections, rows in
           a list adapted as a whole, a section inside a cell's own
           object. README H-86.

faults     One mistake in a table, one fault; the rows behind it and the
           key behind the table are read. Read for no variant and for
           one: the same. README H-87.
______________________________________________________________________________
"""
import sys
from config import HwutRunner                                # noqa: F401

from hwut.support.test_writing.python.hwucon import (parse, SourceLine,
                                                  ListNode, ObjectNode)


def banner(label):
    """RETURN: None. Section heading."""
    print()
    print("--- %s ---" % label)


def lines(text):
    """RETURN: list[SourceLine], 'text' split."""
    return [SourceLine(line, i, 0)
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


def run(label, text, variant_set=None):
    """RETURN: None. Parses 'text' -- for 'variant_set', where one is
    given -- and prints tree and faults."""
    banner(label)
    document, fault_list = parse(lines(text), "f.hocon", variant_set)
    show(document)
    for fault in fault_list:
        print("FAULT %s" % fault)


def run_for(label, text, name_set):
    """RETURN: None. As 'run', the label ending in the variants 'text' is
    read for."""
    run(label + (", ".join(sorted(name_set)) or "no variant"), text,
        variant_set=name_set)


TABLE_TEXT = (
    'variants [ @OS [ LINUX, WINDOWS ], @T [ TCP ] ]\n'
    'given { root: "/opt", one: 1, base: [ "-g" ] }\n'
    'address [ street, house_number, zip, country ] {\n'
    '    "Heinz": [ "Normalstreet", 5,    89123, "West Carolina" ]\n'
    '    "Otto":  [ "Otherstreet",  4711, 64021, "East Cologne"  ]\n'
    '}\n'
    'person [ name, parents ]: [\n'
    '    [ "Gerald", "Erwin&Marry"  ]\n'
    '    [ "Claire", "Klaus&Martha" ]\n'
    ']\n'
    'line [ a, b ]: { r: [ 1, 2 ], s: [ 3, 4 ] }\n'
    'wide [ a      # the first\n'
    '       b ] {\n'
    '    r: [ 1,    # one\n'
    '         "\u00fc" ]   // two\n'
    '}\n'
    'kind [ dir, log, n, m, flags, sub, none ] {\n'
    '    r: [ "rig", $"{root}/{dir}/log", 0x10, !{ {n} + {one} }, ~[ {base}, "-c" ], { x: 1, y: [ 2 ] }, null ]\n'
    '}\n'
    'name [ "a.b", c.d, c.e, "given" ] {\n'
    '    x.y:   [ 1, 2, 3, 4 ]\n'
    '    "x.y": [ 5, 6, 7, 8 ]\n'
    '}\n'
    'more [ a ] { r: [ 1 ] }\n'
    'more [ b ] { r: [ 2 ] }\n'
    'more { r { c: 3 }, s: 4 }\n'
    'empty [ a ] { }\n'
    'none [ a ]: [ ]\n'
    'deep { y.z [ a ] { r: [ 1 ] } }\n'
    'tool [ exe, call ] {\n'
    '    cc: [ "gcc", $"{exe} -c" ]\n'
    '    ld: [ "ld",  $"{exe} -o" ]\n'
    '}\n'
    'box {\n'
    '    @OS.WINDOWS { early { cc { exe: "cl" } } }\n'
    '    early [ exe, call ] {\n'
    '        cc: [ "gcc", $"{exe} -c" ]\n'
    '    }\n'
    '}\n'
    'both [ exe, n ] {\n'
    '    cc: [ "gcc", 1 ]\n'
    '    ld: [ "ld",  2 ]\n'
    '}\n'
    'nest [ exe, n ] { cc: [ "gcc", 1 ] }\n'
    'rows [ a, b ]: [ [ 1, 2 ], [ 3, 4 ] ]\n'
    'cell [ a, sub ] {\n'
    '    r: [ 1, { x: 1\n'
    '              @OS.WINDOWS { x: 2 } } ]\n'
    '}\n'
    '@OS.WINDOWS {\n'
    '    tool { cc { exe: $"{exe}.exe" } }\n'
    '    both [ exe ] {\n'
    '        cc: [ "cl" ]\n'
    '        ld: [ $"{exe}.exe" ]\n'
    '    }\n'
    '    nest { cc { exe: "cl", n: 2 } }\n'
    '    @T.TCP { nest { cc { n: 3 } } }\n'
    '    rows [ a, b ]: [ [ 5, 6 ] ]\n'
    '}\n'
    'end: true\n')

TABLE_FAULT_TEXT = (
    'variants [ @OS [ LINUX, WINDOWS ] ]\n'
    '# a column twice\n'
    't01 [ a, a ] {\n'
    '  r: [ 1, 2 ]\n'
    '  s: [ 3, 4 ]\n'
    '}\n'
    'ok01: true\n'
    '# two columns, one member\n'
    't02 [ a, a.b ] {\n'
    '  r: [ 1, 2 ]\n'
    '}\n'
    'ok02: true\n'
    '# the same, the longer first\n'
    't03 [ a.b.c, a.b ] {\n'
    '  r: [ 1, 2 ]\n'
    '}\n'
    'ok03: true\n'
    '# a column that is no path\n'
    't04 [ a..b, c ] {\n'
    '  r: [ 1, 2 ]\n'
    '}\n'
    'ok04: true\n'
    '# a word of the language\n'
    't05 [ given, b ] {\n'
    '  r: [ 1, 2 ]\n'
    '}\n'
    'ok05: true\n'
    '# junk behind a column\n'
    't06 [ a "b", c ] {\n'
    '  r: [ 1, 2 ]\n'
    '}\n'
    'ok06: true\n'
    '# no column\n'
    't07 [ ] {\n'
    '  r: [ ]\n'
    '}\n'
    'ok07: true\n'
    '# a cell missing\n'
    't08 [ a, b, c ] {\n'
    '  r: [ 1 ]\n'
    '  s: [ 2, 3, 4 ]\n'
    '}\n'
    'ok08: true\n'
    '# cells too many\n'
    't09 [ a ] {\n'
    '  r: [ 1, 2, 3 ]\n'
    '  s: [ 4 ]\n'
    '}\n'
    'ok09: true\n'
    '# a cell that is no value\n'
    't10 [ a, b ] {\n'
    '  r: [ yes, 1 ]\n'
    '  s: [ 2, "x ]\n'
    '  u: [ 3, 4 ]\n'
    '}\n'
    'ok10: true\n'
    '# a blank separates no cells\n'
    't11 [ a, b ] {\n'
    '  r: [ 1 2, 3 ]\n'
    '}\n'
    'ok11: true\n'
    '# a cell with a key\n'
    't12 [ a, b ] {\n'
    '  r: [ 1, b: 2 ]\n'
    '}\n'
    'ok12: true\n'
    '# a cell names one behind it\n'
    't13 [ a, b ] {\n'
    '  r: [ $"{b}", "x" ]\n'
    '}\n'
    'ok13: true\n'
    '# a row does not end\n'
    't14 [ a, b ] {\n'
    '  r: [ 1, 2\n'
    '  s: [ 3, 4 ]\n'
    '}\n'
    'ok14: true\n'
    '# a row of a list does not end\n'
    't15 [ a ]: [\n'
    '  [ 1\n'
    '  [ 2 ]\n'
    ']\n'
    'ok15: true\n'
    '# a row before the brace\n'
    't16 [ a ] { r: [ 1 }\n'
    'ok16: true\n'
    '# a row twice\n'
    't17 [ a ] {\n'
    '  r: [ 1 ]\n'
    '  r: [ 2 ]\n'
    '}\n'
    'ok17: true\n'
    '# a row written as an object\n'
    't18 [ a ] {\n'
    '  r { a: 1 }\n'
    '  s: { a: 1\n'
    '  }\n'
    '  u: [ 1 ]\n'
    '}\n'
    'ok18: true\n'
    '# a row that is a value\n'
    't19 [ a ] {\n'
    '  r: 1\n'
    '  s: [ 2 ]\n'
    '}\n'
    'ok19: true\n'
    '# the same in a list\n'
    't20 [ a ]: [\n'
    '  { a: 1 }\n'
    '  1\n'
    '  [ 2 ]\n'
    ']\n'
    'ok20: true\n'
    '# junk behind a row\n'
    't21 [ a ]: [\n'
    '  [ 1 ] 5\n'
    '  [ 2 ]\n'
    ']\n'
    'ok21: true\n'
    '# a section between the rows\n'
    't22 [ a ] {\n'
    '  r: [ 1 ]\n'
    '  @OS.WINDOWS { r {\n'
    '    a: 2 } }\n'
    '  s: [ 3 ]\n'
    '}\n'
    'ok22: true\n'
    '# a section in a row\n'
    't23 [ a ] {\n'
    '  r: [ @OS.WINDOWS { a: 1 } ]\n'
    '}\n'
    'ok23: true\n'
    '# a section in a list of rows\n'
    't24 [ a ]: [\n'
    '  @OS.WINDOWS { a: 1 }\n'
    '  [ 1 ]\n'
    ']\n'
    'ok24: true\n'
    '# a value stands under the name\n'
    't25: 1\n'
    't25 [ a ] {\n'
    '  r: [ 1 ]\n'
    '}\n'
    'ok25: true\n'
    '# the \':\' of a list forgotten\n'
    't26 [ "a", "b" ]\n'
    'ok26: true\n'
    '# the \':\' before rows forgotten\n'
    't27 [ a ] [ [ 1 ] ]\n'
    'ok27: true\n'
    '# a no-break space\n'
    't28\u00a0[ a,\u00a0b ] {\n'
    '  r: [ 1,\u00a02 ]\n'
    '}\n'
    'ok28: true\n'
    '# what the table does not state\n'
    'o29 {\n'
    '  t29 [ a ] { r: [ 1 ] }\n'
    '  @OS.WINDOWS { t29 { r { b: 1 }, s { a: 1 } } }\n'
    '}\n'
    'ok29: true\n'
    '# a cell is a value, and stays one\n'
    'o30 {\n'
    '  t30 [ a ] { r: [ 1 ] }\n'
    '  @OS.WINDOWS { t30 { r { a { x: 1 } } } }\n'
    '}\n'
    'ok30: true\n'
    '# \'given\' is no table\n'
    'given [ a ]\n'
    'ok31: true\n')


def test_reads():
    """RETURN: None. Every form of a folded table, read for no variant."""
    run_for("read for ", TABLE_TEXT, set())


def test_variants():
    """RETURN: None. The same text read for one variant and for two: the
    cells adapted, and what stands behind them."""
    for name_set in ({"OS.WINDOWS"}, {"OS.WINDOWS", "T.TCP"}):
        run_for("read for ", TABLE_TEXT, name_set)


def test_faults():
    """RETURN: None. The faults of folded tables, read for no variant and
    for one: the same. Behind each mistake stands a key 'ok<n>', and it is
    read."""
    for name_set in (set(), {"OS.WINDOWS"}):
        run_for("faults, read for ", TABLE_FAULT_TEXT, name_set)
    run("the columns do not end", 't [ a, b')


if __name__ == "__main__":
    HwutRunner(sys.argv, "HWUCON parser: folded tables;", {
        "reads":    test_reads,
        "variants": test_variants,
        "faults":   test_faults,
    }).run()
