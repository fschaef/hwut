#! /usr/bin/env python3
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:   "HWUCON's folded tables: the reference reads them as written out"
#     choices {
#         reads      { requirements: ["test_writing_support.python.hwucon_folded_tables"] }
#         "variants" { requirements: ["test_writing_support.python.hwucon_tables_adapted_by_variants"] }
#         positions  { requirements: ["test_writing_support.python.hwucon_folded_tables"] }
#         faults     { requirements: ["test_writing_support.python.hwucon_table_faults"] }
#         random     { requirements: ["test_writing_support.python.hwucon_folded_tables",
#                                     "test_writing_support.python.hwucon_tables_adapted_by_variants"] }
#         mutated    { requirements: ["test_writing_support.python.hwucon_table_faults"] }
#         folded     { requirements: ["test_writing_support.python.hwucon_written_folded"] }
#         growth     { requirements: ["test_writing_support.python.hwucon_folded_tables"]
#                      # the bound is a safety net and no statement: any
#                      # number of seconds is the same line
#                      tolerance { eq_pattern: ["within [0-9]+ s"] } }
#     }
# }
#
"""
______________________________________________________________________________

PURPOSE: A FOLDED TABLE (README H-85 .. H-87) reads as the objects written
         out in full. The tree knows no table, so that is what is held:
         each text stands here twice, folded and written out, and both are
         read.

         EVERY PORT READS TABLES (2026-12-25, support/test_writing T-39) and
         answers 'support/test_writing/python/TEST/test-tables.py'. This
         page is the reference's alone and asks what no port is asked:
         that each form reads AS WRITTEN OUT ('reads', 'variants'), where
         every key and cell stands ('positions'), one fault per mistake
         case by case ('faults'), and 'random', 'mutated', 'folded',
         'growth'. The choices 'reads', 'variants' and 'faults' share
         their names with the ports' page, not their content.

CHOICES: reads       tables of named rows and of rows in a list, every way of
                     writing them, and the first user's text (intend/75)
         variants    a variant reaches a cell from outside, a relation
                     behind it reads the adapted value; a table inside a
                     section adapts too
         positions   a cell's position is its own, its key's too
         faults      one mistake, one fault, and the rows behind it are read
         random      2000 tables made by rule, folded and written out, read
                     for no variant and for two
         mutated     2000 tables with characters lost, doubled and swapped:
                     no exception, no hang, the same faults in every reading
         folded      4000 trees made by rule, written by 'plain.written' and
                     read back: the same tree; where elements are of one kind
                     a table stands, else none
         growth      the work per row is constant, up to 2000 rows: judged
                     by a region, as in 'test-parser-stress.py'; 20 000
                     rows are read within its bound
______________________________________________________________________________
"""
import importlib.util
import os
import random
import sys

_cur = os.path.abspath(os.path.dirname(__file__))
while os.path.basename(_cur) != "hwut":
    _cur = os.path.dirname(_cur)
sys.path.insert(0, os.path.dirname(_cur))

from hwut.support.test_writing.python.hwut_runner import HwutRunner  # noqa: E402
from hwut.hwucon.parser import (parse, source_lines, ObjectNode,   # noqa: E402
                                ListNode)
from hwut.hwucon import plain                                     # noqa: E402

#  THE MEASURE OF WORK is the stress page's: one law, one place.
_spec = importlib.util.spec_from_file_location(
    "stress", os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "test-parser-stress.py"))
stress = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(stress)


def read(text, name_set=None):
    """RETURN: (object, list[str], set[str]), the text's tree as dicts, lists
    and values; its faults; the variants that applied."""
    triggered = set()
    document, fault_list = parse(source_lines(text), "f.conf", name_set,
                                 triggered=triggered)
    return plain_of(document), [str(x) for x in fault_list], triggered


def plain_of(node):
    """RETURN: object, the node as dict, list or value."""
    if isinstance(node, ObjectNode):
        return {e.key: plain_of(e.node) for e in node.entry_list}
    if isinstance(node, ListNode):
        return [plain_of(x) for x in node.item_list]
    return node.value


def show(text, name_set=None):
    """RETURN: None. Prints the text, its tree -- a row per line -- and its
    faults."""
    tree, fault_list, _ = read(text, name_set)
    for line in text.splitlines(): print("    | " + line)
    show_tree(tree)
    for fault in fault_list: print("    %s" % fault)


def show_tree(tree):
    """RETURN: None. Prints a document, the rows of a table one by one."""
    for key, value in tree.items():
        if isinstance(value, dict) and value:
            print("    %s" % key)
            for name, row in value.items(): print("        %s: %r" % (name, row))
        elif isinstance(value, list) and value and isinstance(value[0], dict):
            print("    %s" % key)
            for row in value: print("        - %r" % row)
        else:
            print("    %s: %r" % (key, value))


ADDRESS = '''address [ street, house_number, zip, country ] {
    "Heinz": [ "Normalstreet", 5,    89123, "West Carolina" ]
    "Otto":  [ "Otherstreet",  4711, 64021, "East Cologne"  ]
}
'''
ADDRESS_OUT = '''address {
    "Heinz" { street: "Normalstreet", house_number: 5,    zip: 89123, country: "West Carolina" }
    "Otto"  { street: "Otherstreet",  house_number: 4711, zip: 64021, country: "East Cologne" }
}
'''
READ_LIST = [
    ("rows with names", ADDRESS, ADDRESS_OUT),
    ("rows in a list", '''person [ name, parents, profession ]: [
    [ "Gerald", "Erwin&Marry",  "Comedian"    ]
    [ "Claire", "Klaus&Martha", "Book Writer" ]
]
''', '''person: [
    { name: "Gerald", parents: "Erwin&Marry",  profession: "Comedian" }
    { name: "Claire", parents: "Klaus&Martha", profession: "Book Writer" }
]
'''),
    ("the first user: verdicts (intend/75)", '''revision: "8822bdc635d5"
hwut:     "2.0.0a3-k3Pq9Z"

"engine/compare/TEST" [ variant, verdict, env, report, time ] {
    "test-place.py before": [ "", "ok",   "linux,local", "", "2026-12-24T18:10Z" ]
    "test-place.py after":  [ "", "fail", "local,local", "", "2026-12-24T18:12Z" ]
}
"hwucon/TEST" [ variant, verdict, env, report, time ] {
    "test-tables.py reads": [ "OS.LINUX", "ok", "local,local", "", "2026-12-24T18:14Z" ]
}
''', '''revision: "8822bdc635d5"
hwut:     "2.0.0a3-k3Pq9Z"

"engine/compare/TEST" {
    "test-place.py before" { variant: "", verdict: "ok",   env: "linux,local", report: "", time: "2026-12-24T18:10Z" }
    "test-place.py after"  { variant: "", verdict: "fail", env: "local,local", report: "", time: "2026-12-24T18:12Z" }
}
"hwucon/TEST" {
    "test-tables.py reads" { variant: "OS.LINUX", verdict: "ok", env: "local,local", report: "", time: "2026-12-24T18:14Z" }
}
'''),
    ("on one line, ':' before the brace",
     't [ a, b ]: { r: [ 1, 2 ], s: [ 3, 4 ] }\n',
     't { r { a: 1, b: 2 }, s { a: 3, b: 4 } }\n'),
    ("columns, a row, over lines; comments", '''t [ a      # the first
    b ] {
    r: [ 1,    # one
         2 ]   # two
}
''', 't { r { a: 1, b: 2 } }\n'),
    ("every kind of cell, relations to cells before it", '''given { root: "/opt", one: 1, base: [ "-g" ] }
t [ dir, log, n, m, flags, sub, none ] {
    r: [ "rig", $"{root}/{dir}/log", 0x10, !{ {n} + {one} }, ~[ {base}, "-c" ], { x: 1, y: [ 2 ] }, null ]
}
''', '''given { root: "/opt", one: 1, base: [ "-g" ] }
t { r { dir: "rig", log: $"{root}/{dir}/log", n: 0x10, m: !{ {n} + {one} }, flags: ~[ {base}, "-c" ], sub { x: 1, y: [ 2 ] }, none: null } }
'''),
    ("names in quotes, a dot is a path",
     't [ "a.b", c.d, c.e, "given" ] {\n    x.y:   [ 1, 2, 3, 4 ]\n    "x.y": [ 5, 6, 7, 8 ]\n}\n',
     't {\n    x.y   { "a.b": 1, c.d: 2, c.e: 3, "given": 4 }\n    "x.y" { "a.b": 5, c.d: 6, c.e: 7, "given": 8 }\n}\n'),
    ("further members, by a second table and by '{ }'",
     't [ a ] { r: [ 1 ] }\nt [ b ] { r: [ 2 ] }\nt { r { c: 3 }, s: 4 }\n',
     't { r { a: 1 } }\nt { r { b: 2 } }\nt { r { c: 3 }, s: 4 }\n'),
    ("without rows", "t [ a ] { }\nu [ a ]: [ ]\n", "t { }\nu: [ ]\n"),
    ("deep in objects", 'x { y.z [ a ] { r: [ 1 ] } }\n',
     'x { y.z { r { a: 1 } } }\n'),
]


def test_reads():
    """RETURN: None. Each table's tree, and whether it is the one of the form
    written out."""
    for label, folded, written_out in READ_LIST:
        print("%s:" % label)
        show(folded)
        same = read(folded)[:2] == read(written_out)[:2]
        print("    AS WRITTEN OUT: %s\n" % ("yes" if same else "NO"))


VARIANT_HEAD = "variants [ @OS [ LINUX, WINDOWS ], @T [ TCP ] ]\n"
VARIANT_LIST = [
    ("a cell adapted from outside; the cell behind it reads it", '''tool [ exe, call ] {
    cc: [ "gcc", $"{exe} -c" ]
    ld: [ "ld",  $"{exe} -o" ]
}
@OS.WINDOWS { tool { cc { exe: $"{exe}.exe" } } }
'''),
    ("the section stands above the table", '''@OS.WINDOWS { tool { cc { exe: "cl" } } }
tool [ exe, call ] {
    cc: [ "gcc", $"{exe} -c" ]
}
'''),
    ("the section is itself a table", '''tool [ exe, n ] {
    cc: [ "gcc", 1 ]
    ld: [ "ld",  2 ]
}
@OS.WINDOWS { tool [ exe ] {
    cc: [ "cl" ]
    ld: [ $"{exe}.exe" ]
} }
'''),
    ("sections in sections: the deepest wins", '''tool [ exe, n ] { cc: [ "gcc", 1 ] }
@OS.WINDOWS { tool { cc { exe: "cl", n: 2 } }
              @T.TCP { tool { cc { n: 3 } } } }
'''),
    ("rows in a list are a value: adapted as a whole", '''p [ a, b ]: [ [ 1, 2 ], [ 3, 4 ] ]
@OS.WINDOWS { p [ a, b ]: [ [ 5, 6 ] ] }
'''),
    ("a section in a cell's own object", '''t [ a, sub ] {
    r: [ 1, { x: 1
              @OS.WINDOWS { x: 2 } } ]
}
'''),
    ("what the table does not state is adapted by none", '''t [ a ] { r: [ 1 ] }
@OS.WINDOWS { t { r { b: 1 }, s { a: 1 } } }
'''),
    ("a cell is a value, and stays one", '''t [ a ] { r: [ 1 ] }
@OS.WINDOWS { t { r { a { x: 1 } } } }
'''),
]


def test_variants():
    """RETURN: None. Each text read for none, for one, for two variants."""
    for label, text in VARIANT_LIST:
        print("%s:" % label)
        for line in text.splitlines(): print("    | " + line)
        said = None
        for name_set in (None, {"OS.WINDOWS"}, {"OS.WINDOWS", "T.TCP"}):
            tree, fault_list, triggered = read(VARIANT_HEAD + text, name_set)
            print("  read for %s; applied: %s"
                  % (", ".join(sorted(name_set or ())) or "none",
                     ", ".join(sorted(triggered)) or "none"))
            show_tree(tree)
            if said is None: said = fault_list
            elif said != fault_list: print("    OTHER FAULTS: %s" % fault_list)
        for fault in said: print("  %s" % fault)
        print()


def test_positions():
    """RETURN: None. Line and column of every key and value of a table."""
    text = ADDRESS + 'p [ a, b ]: [\n    [ 1,\n      "ü" ], [ 3, 4 ]\n]\n'
    for i, line in enumerate(text.splitlines(), 1): print("%3i | %s" % (i, line))
    document, _ = parse(source_lines(text), "f.conf")

    def walk(node, indent):
        if isinstance(node, ListNode):
            for i, item in enumerate(node.item_list):
                print("%s[%i] at %s" % (indent, i, item.position))
                walk(item, indent + "    ")
        elif isinstance(node, ObjectNode):
            for e in node.entry_list:
                print("%s%s at %s, its value at %s"
                      % (indent, e.key, e.key_position, e.node.position))
                walk(e.node, indent + "    ")
    walk(document, "")


FAULT_LIST = [
    ("a column twice",                 't [ a, a ] {\n  r: [ 1, 2 ]\n  s: [ 3, 4 ]\n}'),
    ("two columns, one member",        't [ a, a.b ] {\n  r: [ 1, 2 ]\n}'),
    ("the same, the longer first",     't [ a.b.c, a.b ] {\n  r: [ 1, 2 ]\n}'),
    ("a column that is no path",       't [ a..b, c ] {\n  r: [ 1, 2 ]\n}'),
    ("a word of the language",         't [ given, b ] {\n  r: [ 1, 2 ]\n}'),
    ("junk behind a column",           't [ a "b", c ] {\n  r: [ 1, 2 ]\n}'),
    ("no column",                      't [ ] {\n  r: [ ]\n}'),
    ("the columns do not end",         't [ a, b'),
    ("a cell missing",                 't [ a, b, c ] {\n  r: [ 1 ]\n  s: [ 2, 3, 4 ]\n}'),
    ("cells too many",                 't [ a ] {\n  r: [ 1, 2, 3 ]\n  s: [ 4 ]\n}'),
    ("a cell that is no value",        't [ a, b ] {\n  r: [ yes, 1 ]\n  s: [ 2, "x ]\n  u: [ 3, 4 ]\n}'),
    ("a blank separates no cells",     't [ a, b ] {\n  r: [ 1 2, 3 ]\n}'),
    ("a cell with a key",              't [ a, b ] {\n  r: [ 1, b: 2 ]\n}'),
    ("a cell names one behind it",     't [ a, b ] {\n  r: [ $"{b}", "x" ]\n}'),
    ("a row does not end",             't [ a, b ] {\n  r: [ 1, 2\n  s: [ 3, 4 ]\n}'),
    ("a row of a list does not end",   't [ a ]: [\n  [ 1\n  [ 2 ]\n]'),
    ("a row before the brace",         't [ a ] { r: [ 1 }'),
    ("a row twice",                    't [ a ] {\n  r: [ 1 ]\n  r: [ 2 ]\n}'),
    ("a row written as an object",     't [ a ] {\n  r { a: 1 }\n  s: { a: 1\n  }\n  u: [ 1 ]\n}'),
    ("a row that is a value",          't [ a ] {\n  r: 1\n  s: [ 2 ]\n}'),
    ("the same in a list",             't [ a ]: [\n  { a: 1 }\n  1\n  [ 2 ]\n]'),
    ("junk behind a row",              't [ a ]: [\n  [ 1 ] 5\n  [ 2 ]\n]'),
    ("a section between the rows",     't [ a ] {\n  r: [ 1 ]\n  @OS.WINDOWS { r {\n    a: 2 } }\n  s: [ 3 ]\n}'),
    ("a section in a row",             't [ a ] {\n  r: [ @OS.WINDOWS { a: 1 } ]\n}'),
    ("a section in a list of rows",    't [ a ]: [\n  @OS.WINDOWS { a: 1 }\n  [ 1 ]\n]'),
    ("a value stands under the name",  't: 1\nt [ a ] {\n  r: [ 1 ]\n}'),
    ("the ':' of a list forgotten",    'choices [ "a", "b" ]'),
    ("the ':' before rows forgotten",  't [ a ] [ [ 1 ] ]'),
    ("'given' is no table",            'given [ a ]'),
    ("a no-break space",               't\u00a0[ a,\u00a0b ] {\n  r: [ 1,\u00a02 ]\n}'),
]


def test_faults():
    """RETURN: None. Each mistake with its fault, the tree that is left, and
    whether the entry behind the table is read."""
    for label, text in FAULT_LIST:
        print("%s:" % label)
        show(text + "\nbehind: true\n")
        print()


COLUMN_TUPLE = ("a", "b", "c", "d e", '"x.y"', "zip")
RANDOM_HEAD  = ('variants [ @OS [ A, B ] ]\n'
                'given { g: "G", n: 7, l: [ 1, 2 ] }\n')


def random_cell(r, name_list, kind_list):
    """RETURN: (str, str), a cell as written and its kind; it may name a cell
    before it that holds a string."""
    before = [k for k, kind in enumerate(kind_list) if kind == "string"]
    if before and r.random() < .3:
        return '$"{%s}-{g}"' % name_list[r.choice(before)], "string"
    return r.choice([('!{ {n} * %i }' % r.randrange(9), "value"),
                     ('~[ {l}, %i ]' % r.randrange(9),  "value"),
                     ('null', "value"), ('[ 1, [ "a" ] ]', "value"),
                     ('{ q: %i, w { e: "x" } }' % r.randrange(9), "object"),
                     ('"s%i"' % r.randrange(9), "string"), ('""', "string")])


def random_section(r, name_list, row_list):
    """RETURN: (str, str), a section '@OS.A { }' that adapts some cells of
    the table, written as a table and written out; empty, none does."""
    k_list = [k for k in range(len(name_list))
              if all(kinds[k] != "object" for _, _, kinds in row_list)]
    if not k_list or not row_list or r.random() < .3: return "", ""
    k_list = r.sample(k_list, r.randint(1, len(k_list)))
    some   = [(row[0], [('$"{%s}+"' % name_list[k]) if row[2][k] == "string"
                        else str(r.randrange(9)) for k in k_list])
              for row in r.sample(row_list, r.randint(1, len(row_list)))]
    return tuple('@OS.A { "t/T"%s }\n' % x for x in
                 both(True, [name_list[k] for k in k_list], some))


def both(named_f, name_list, row_list):
    """RETURN: (str, str), the rows -- (name, cells) -- as a folded table and
    written out, what stands behind the key of either."""
    opener, closer = ("{", "}") if named_f else (": [", "]")
    folded = "".join("    %s[ %s ]\n" % (name + ": " if named_f else "",
                                         ", ".join(cells))
                     for name, cells in row_list)
    out    = "".join("    %s{ %s }\n"
                     % (name + " " if named_f else "",
                        ", ".join("%s: %s" % x for x in zip(name_list, cells)))
                     for name, cells in row_list)
    return ("[ %s ]%s\n%s%s" % (", ".join(name_list), opener, folded, closer),
            "%s\n%s%s" % (opener, out, closer))


def random_pair(r):
    """RETURN: (str, str), a text with a table made by rule, and the same
    written out."""
    named_f   = r.random() < .7
    name_list = r.sample(COLUMN_TUPLE, r.randint(1, 5))
    row_list  = []
    for i in range(r.randint(0, 4)):
        cells, kinds = [], []
        for _ in name_list:
            cell, kind = random_cell(r, name_list, kinds)
            cells.append(cell)
            kinds.append(kind)
        row_list.append(('"r/%i x"' % i, cells, kinds))
    section = random_section(r, name_list, row_list) if named_f else ("", "")
    table   = both(named_f, name_list, [row[:2] for row in row_list])
    above_f = r.random() < .3
    return tuple(RANDOM_HEAD
                 + (s + '"t/T"%s\n' % t if above_f else '"t/T"%s\n' % t + s)
                 + "end: 1\n" for s, t in zip(section, table))


def said(fault_list):
    """RETURN: list[str], the faults without their places, sorted."""
    return sorted(x.split(": ", 1)[1] for x in fault_list)


def test_random():
    """RETURN: None. Counts the tables that read otherwise than written
    out: there must be none."""
    r = random.Random(85)
    different = clean = applied = 0
    for _ in range(2000):
        folded, out = random_pair(r)
        for name_set in (None, {"OS.A"}, {"OS.B"}):
            x, y = read(folded, name_set), read(out, name_set)
            clean   += not x[1]
            applied += bool(x[2])
            if (x[0], said(x[1]), x[2]) != (y[0], said(y[1]), y[2]):
                different += 1
                if different == 1: print(folded, x, y, sep="\n")
    print("2000 tables, each read for none, OS.A, OS.B")
    print("some without a fault: %s; some adapted: %s"
          % (clean > 0, applied > 0))
    print("different: %i" % different)


def test_mutated():
    """RETURN: None. Tables damaged by chance: each reading ends, says the
    same faults whatever the variant, and raises nothing."""
    r = random.Random(86)
    hang = raised = other = faulty = 0
    for _ in range(2000):
        text = random_pair(r)[0]
        for _ in range(r.randint(1, 3)):
            i    = r.randrange(len(RANDOM_HEAD), len(text))
            text = text[:i] + r.choice(["", text[i] * 2, r.choice('[]{},:"@\n #=$~!')
                                        ]) + text[i + 1:]
        try:
            list_list = [[str(x) for x in stress.bounded_parse(text, 10, v)[1]]
                         for v in (None, {"OS.A"}, {"OS.B"})]
        except stress.Hang:
            hang += 1
            continue
        except Exception as error:                  # noqa: BLE001 -- counted
            raised += 1
            if raised == 1: print(text, repr(error), sep="\n")
            continue
        faulty += bool(list_list[0])
        if list_list[0] != list_list[1] or list_list[0] != list_list[2]:
            other += 1
            if other == 1: print(text, *list_list, sep="\n")
    print("2000 texts; some faulty: %s" % (faulty > 0))
    print("hang: %i, raised: %i, other faults for a variant: %i"
          % (hang, raised, other))


KEY_TUPLE  = ("a", "b", "c d", "e.f", "given", "variants", "1", "x/y z", "\u00fc")
CELL_TUPLE = (None, True, 0, -7, 1.5, "", "x", "{a}", 'say "y"', "two\nlines",
              [], [1, ["#"]], "a string of some length, to fill the line")


def random_rows(r):
    """RETURN: (object, bool), elements -- a dict of dicts or a list of dicts
    -- and whether a table can state them: they are of one kind."""
    key_list = r.sample(KEY_TUPLE, r.randint(1, 4))
    row_list = []
    for _ in range(r.randint(0, 4)):
        order = r.sample(key_list, len(key_list))
        row_list.append({key: r.choice(CELL_TUPLE) for key in order})
    kind_f = len(key_list) > 1 and len(row_list) > 1
    if row_list and r.random() < .3:                 # one element differs
        row = r.choice(row_list)
        if r.random() < .5: row["more"] = 1
        else:               row[key_list[0]] = {"of": "another kind"}
        kind_f = False
    if r.random() < .5: return row_list, kind_f
    return {"row %i" % i: row for i, row in enumerate(row_list)}, kind_f


def test_folded():
    """RETURN: None. Counts what is written otherwise than H-88 says, and what
    reads back otherwise than it was: there must be none."""
    r = random.Random(88)
    wrong = differ = tables = wide = 0
    for _ in range(4000):
        value, kind_f = random_rows(r)
        tree    = {"before": 1, "t": value, "behind": [2]}
        for option in ({"width": None}, {}, {"fold_f": False}):
            text  = plain.written(plain.Obj(tree), **option)
            back, fault_list, _ = read(text)
            if fault_list or not plain.same(back, tree):
                differ += 1
                if differ == 1: print(text, fault_list)
            table_f = " ]" in text.split("\n")[1] and "[ " in text.split("\n")[1]
            if option == {"width": None}:
                tables += table_f
                wrong  += table_f != kind_f
            elif option:
                wrong  += table_f
            else:
                line_list = text.split("\n")
                wide     += table_f and max(map(len, line_list[2:])) > plain.LINE_WIDTH
                wrong    += table_f and not kind_f
    print("4000 trees, some with a table: %s" % (tables > 0))
    print("a table where none belongs, or none where one does: %i" % wrong)
    print("a row beyond the line's width: %i" % wide)
    print("read back otherwise: %i" % differ)


def many_rows(n):
    """RETURN: str, one table of 'n' rows as the verdicts have them."""
    return "t [ variant, verdict, time ] {\n" + "".join(
        '    "test-%i.py x": [ "", "ok", "2026-12-24T18:10Z" ]\n' % i
        for i in range(n)) + "}\n"


def many_listed(n):
    """RETURN: str, one list table of 'n' rows."""
    return "t [ a, b ]: [\n" + "".join("    [ %i, %i ]\n" % (i, i)
                                       for i in range(n)) + "]\n"


def many_tables(n):
    """RETURN: str, 'n' tables of two rows."""
    return "".join("t%i [ a ] {\n    r: [ 1 ]\n    s: [ 2 ]\n}\n" % i
                   for i in range(n))


def many_columns(n):
    """RETURN: str, a table of 'n' columns."""
    return "t [ %s ] {\n    r: [ %s ]\n}\n" % (
        ", ".join("c%i" % i for i in range(n)),
        ", ".join("1" for _ in range(n)))


def many_adapted(n):
    """RETURN: str, 'n' rows, a cell of each adapted by a variant."""
    return ("variants [ @OS [ A ] ]\n"
            + "t [ a, b ] {\n" + "".join("    r%i: [ 1, 2 ]\n" % i
                                         for i in range(n))
            + "}\n@OS.A { t {\n" + "".join("    r%i { a: 3 }\n" % i
                                           for i in range(n)) + "} }\n")


def test_growth():
    """RETURN: None. The work of a further row, table, column: constant."""
    class_list = [("rows", many_rows, None, 500),
                  ("rows in a list", many_listed, None, 500),
                  ("tables", many_tables, None, 100),
                  ("columns", many_columns, None, 25),
                  ("rows adapted", many_adapted, lambda n: {"OS.A"}, 100)]
    for _, maker, names, _ in class_list:          # see 'stress.test_growth'
        stress._work(maker(10), names(10) if names else None)
    for label, maker, names, n in class_list:
        print("%s:" % label)
        print("##! point-cloud constraint={%s}" % stress.GROWTH_LAW)
        for point in stress._point_list(maker, names, n):
            print("%d %.1f %.1f" % point)
        print("####")
    fault_list = stress.bounded_parse(many_rows(20000),
                                      stress.SCALE_BOUND_S)[1]
    print("20 000 rows within %i s; faults: %i"
          % (stress.SCALE_BOUND_S, len(fault_list)))


if __name__ == "__main__":
    HwutRunner(sys.argv,
               "HWUCON's folded tables: the reference reads them as written "
               "out;", {
        "reads":     test_reads,
        "variants":  test_variants,
        "positions": test_positions,
        "faults":    test_faults,
        "random":    test_random,
        "mutated":   test_mutated,
        "folded":    test_folded,
        "growth":    test_growth,
    }).run()
