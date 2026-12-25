// @hwut {
//     title:      "HWUCON parser: folded tables"
//     build      { framework: "make", target: "%.exe"
//                  caps { toolbox { linux { file_size_mb: 256 } } } }
//     choices {
//         reads      { requirements: ["test_writing_support.go.hwucon_tables"] }
//         "variants" { requirements: ["test_writing_support.go.hwucon_tables"] }
//         faults     { requirements: ["test_writing_support.go.hwucon_tables"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// PURPOSE: FOLDED TABLES, the one subject of this page (ruled 2026-12-25:
//          tests are grouped by subject, in every language): the Go port of
//          'python/TEST/test-tables.py', choice for choice, held against its
//          GOOD files by '.link'.
// _____________________________________________________________________________

package main

import (
	"fmt"
	"os"
	"strings"

	"hwut/support/test_writing/go/hwucon"
	"hwut/support/test_writing/go/hwutrunner"
	"hwut/support/test_writing/go/pytext"
)

func banner(label string) { fmt.Printf("\n--- %s ---\n", label) }

// lines splits 'text' into SourceLines, offsets applied uniformly.
func lines(text string, lineOffset, columnOffset int) []hwucon.SourceLine {
	var result []hwucon.SourceLine
	for i, line := range strings.Split(text, "\n") {
		result = append(result, hwucon.SourceLine{Text: line, Line: i + 1 + lineOffset, ColumnOffset: columnOffset})
	}
	return result
}

// show prints the annotated tree, positions included.
func show(node hwucon.Node, indent int) {
	pad := strings.Repeat("    ", indent)
	switch n := node.(type) {
	case *hwucon.ObjectNode:
		fmt.Printf("%s{ at %s\n", pad, n.Position)
		for _, entry := range n.EntryList {
			fmt.Printf("%s  key '%s' at %s ->\n", pad, entry.Key, entry.KeyPosition)
			show(entry.Node, indent+1)
		}
		fmt.Printf("%s}\n", pad)
	case *hwucon.ListNode:
		fmt.Printf("%s[ at %s\n", pad, n.Position)
		for _, item := range n.ItemList {
			show(item, indent+1)
		}
		fmt.Printf("%s]\n", pad)
	case *hwucon.ScalarNode:
		fmt.Printf("%s%s (%s) at %s\n", pad, pytext.Repr(n.Value), pytext.TypeName(n.Value), n.Position)
	}
}

// run parses 'text' and prints tree and faults.
func run(label, text string, offset ...int) {
	lineOffset, columnOffset := 0, 0
	if len(offset) == 2 {
		lineOffset, columnOffset = offset[0], offset[1]
	}
	banner(label)
	document, faultList := hwucon.Parse(lines(text, lineOffset, columnOffset), "f.hocon")
	show(document, 0)
	for _, fault := range faultList {
		fmt.Printf("FAULT %s\n", fault)
	}
}

// joined gives the names with ', ' between them; 'none' for none.
func joined(nameSet []string, none string) string {
	if len(nameSet) == 0 {
		return none
	}
	return strings.Join(nameSet, ", ")
}

// runFor is 'run' with 'text' read for the variants 'nameSet'.
func runFor(label, text string, nameSet []string) {
	banner(label + joined(nameSet, "no variant"))
	document, faultList, err := hwucon.ParseFor(lines(text, 0, 0), "f.hocon", &hwucon.Reading{VariantSet: nameSet})
	if err != nil {
		fmt.Printf("ValueError: %s\n", err)
		return
	}
	show(document, 0)
	for _, fault := range faultList {
		fmt.Printf("FAULT %s\n", fault)
	}
}

const tableText = "" +
	"variants [ @OS [ LINUX, WINDOWS ], @T [ TCP ] ]\n" +
	"given { root: \"/opt\", one: 1, base: [ \"-g\" ] }\n" +
	"address [ street, house_number, zip, country ] {\n" +
	"    \"Heinz\": [ \"Normalstreet\", 5,    89123, \"West Carolina\" ]\n" +
	"    \"Otto\":  [ \"Otherstreet\",  4711, 64021, \"East Cologne\"  ]\n" +
	"}\n" +
	"person [ name, parents ]: [\n" +
	"    [ \"Gerald\", \"Erwin&Marry\"  ]\n" +
	"    [ \"Claire\", \"Klaus&Martha\" ]\n" +
	"]\n" +
	"line [ a, b ]: { r: [ 1, 2 ], s: [ 3, 4 ] }\n" +
	"wide [ a      # the first\n" +
	"       b ] {\n" +
	"    r: [ 1,    # one\n" +
	"         \"\u00FC\" ]   // two\n" +
	"}\n" +
	"kind [ dir, log, n, m, flags, sub, none ] {\n" +
	"    r: [ \"rig\", $\"{root}/{dir}/log\", 0x10, !{ {n} + {one} }, ~[ {base}, \"-c\" ], { x: 1, y: [ 2 ] }, null ]\n" +
	"}\n" +
	"name [ \"a.b\", c.d, c.e, \"given\" ] {\n" +
	"    x.y:   [ 1, 2, 3, 4 ]\n" +
	"    \"x.y\": [ 5, 6, 7, 8 ]\n" +
	"}\n" +
	"more [ a ] { r: [ 1 ] }\n" +
	"more [ b ] { r: [ 2 ] }\n" +
	"more { r { c: 3 }, s: 4 }\n" +
	"empty [ a ] { }\n" +
	"none [ a ]: [ ]\n" +
	"deep { y.z [ a ] { r: [ 1 ] } }\n" +
	"tool [ exe, call ] {\n" +
	"    cc: [ \"gcc\", $\"{exe} -c\" ]\n" +
	"    ld: [ \"ld\",  $\"{exe} -o\" ]\n" +
	"}\n" +
	"box {\n" +
	"    @OS.WINDOWS { early { cc { exe: \"cl\" } } }\n" +
	"    early [ exe, call ] {\n" +
	"        cc: [ \"gcc\", $\"{exe} -c\" ]\n" +
	"    }\n" +
	"}\n" +
	"both [ exe, n ] {\n" +
	"    cc: [ \"gcc\", 1 ]\n" +
	"    ld: [ \"ld\",  2 ]\n" +
	"}\n" +
	"nest [ exe, n ] { cc: [ \"gcc\", 1 ] }\n" +
	"rows [ a, b ]: [ [ 1, 2 ], [ 3, 4 ] ]\n" +
	"cell [ a, sub ] {\n" +
	"    r: [ 1, { x: 1\n" +
	"              @OS.WINDOWS { x: 2 } } ]\n" +
	"}\n" +
	"@OS.WINDOWS {\n" +
	"    tool { cc { exe: $\"{exe}.exe\" } }\n" +
	"    both [ exe ] {\n" +
	"        cc: [ \"cl\" ]\n" +
	"        ld: [ $\"{exe}.exe\" ]\n" +
	"    }\n" +
	"    nest { cc { exe: \"cl\", n: 2 } }\n" +
	"    @T.TCP { nest { cc { n: 3 } } }\n" +
	"    rows [ a, b ]: [ [ 5, 6 ] ]\n" +
	"}\n" +
	"end: true\n"

const tableFaultText = "" +
	"variants [ @OS [ LINUX, WINDOWS ] ]\n" +
	"# a column twice\n" +
	"t01 [ a, a ] {\n" +
	"  r: [ 1, 2 ]\n" +
	"  s: [ 3, 4 ]\n" +
	"}\n" +
	"ok01: true\n" +
	"# two columns, one member\n" +
	"t02 [ a, a.b ] {\n" +
	"  r: [ 1, 2 ]\n" +
	"}\n" +
	"ok02: true\n" +
	"# the same, the longer first\n" +
	"t03 [ a.b.c, a.b ] {\n" +
	"  r: [ 1, 2 ]\n" +
	"}\n" +
	"ok03: true\n" +
	"# a column that is no path\n" +
	"t04 [ a..b, c ] {\n" +
	"  r: [ 1, 2 ]\n" +
	"}\n" +
	"ok04: true\n" +
	"# a word of the language\n" +
	"t05 [ given, b ] {\n" +
	"  r: [ 1, 2 ]\n" +
	"}\n" +
	"ok05: true\n" +
	"# junk behind a column\n" +
	"t06 [ a \"b\", c ] {\n" +
	"  r: [ 1, 2 ]\n" +
	"}\n" +
	"ok06: true\n" +
	"# no column\n" +
	"t07 [ ] {\n" +
	"  r: [ ]\n" +
	"}\n" +
	"ok07: true\n" +
	"# a cell missing\n" +
	"t08 [ a, b, c ] {\n" +
	"  r: [ 1 ]\n" +
	"  s: [ 2, 3, 4 ]\n" +
	"}\n" +
	"ok08: true\n" +
	"# cells too many\n" +
	"t09 [ a ] {\n" +
	"  r: [ 1, 2, 3 ]\n" +
	"  s: [ 4 ]\n" +
	"}\n" +
	"ok09: true\n" +
	"# a cell that is no value\n" +
	"t10 [ a, b ] {\n" +
	"  r: [ yes, 1 ]\n" +
	"  s: [ 2, \"x ]\n" +
	"  u: [ 3, 4 ]\n" +
	"}\n" +
	"ok10: true\n" +
	"# a blank separates no cells\n" +
	"t11 [ a, b ] {\n" +
	"  r: [ 1 2, 3 ]\n" +
	"}\n" +
	"ok11: true\n" +
	"# a cell with a key\n" +
	"t12 [ a, b ] {\n" +
	"  r: [ 1, b: 2 ]\n" +
	"}\n" +
	"ok12: true\n" +
	"# a cell names one behind it\n" +
	"t13 [ a, b ] {\n" +
	"  r: [ $\"{b}\", \"x\" ]\n" +
	"}\n" +
	"ok13: true\n" +
	"# a row does not end\n" +
	"t14 [ a, b ] {\n" +
	"  r: [ 1, 2\n" +
	"  s: [ 3, 4 ]\n" +
	"}\n" +
	"ok14: true\n" +
	"# a row of a list does not end\n" +
	"t15 [ a ]: [\n" +
	"  [ 1\n" +
	"  [ 2 ]\n" +
	"]\n" +
	"ok15: true\n" +
	"# a row before the brace\n" +
	"t16 [ a ] { r: [ 1 }\n" +
	"ok16: true\n" +
	"# a row twice\n" +
	"t17 [ a ] {\n" +
	"  r: [ 1 ]\n" +
	"  r: [ 2 ]\n" +
	"}\n" +
	"ok17: true\n" +
	"# a row written as an object\n" +
	"t18 [ a ] {\n" +
	"  r { a: 1 }\n" +
	"  s: { a: 1\n" +
	"  }\n" +
	"  u: [ 1 ]\n" +
	"}\n" +
	"ok18: true\n" +
	"# a row that is a value\n" +
	"t19 [ a ] {\n" +
	"  r: 1\n" +
	"  s: [ 2 ]\n" +
	"}\n" +
	"ok19: true\n" +
	"# the same in a list\n" +
	"t20 [ a ]: [\n" +
	"  { a: 1 }\n" +
	"  1\n" +
	"  [ 2 ]\n" +
	"]\n" +
	"ok20: true\n" +
	"# junk behind a row\n" +
	"t21 [ a ]: [\n" +
	"  [ 1 ] 5\n" +
	"  [ 2 ]\n" +
	"]\n" +
	"ok21: true\n" +
	"# a section between the rows\n" +
	"t22 [ a ] {\n" +
	"  r: [ 1 ]\n" +
	"  @OS.WINDOWS { r {\n" +
	"    a: 2 } }\n" +
	"  s: [ 3 ]\n" +
	"}\n" +
	"ok22: true\n" +
	"# a section in a row\n" +
	"t23 [ a ] {\n" +
	"  r: [ @OS.WINDOWS { a: 1 } ]\n" +
	"}\n" +
	"ok23: true\n" +
	"# a section in a list of rows\n" +
	"t24 [ a ]: [\n" +
	"  @OS.WINDOWS { a: 1 }\n" +
	"  [ 1 ]\n" +
	"]\n" +
	"ok24: true\n" +
	"# a value stands under the name\n" +
	"t25: 1\n" +
	"t25 [ a ] {\n" +
	"  r: [ 1 ]\n" +
	"}\n" +
	"ok25: true\n" +
	"# the ':' of a list forgotten\n" +
	"t26 [ \"a\", \"b\" ]\n" +
	"ok26: true\n" +
	"# the ':' before rows forgotten\n" +
	"t27 [ a ] [ [ 1 ] ]\n" +
	"ok27: true\n" +
	"# a no-break space\n" +
	"t28\u00A0[ a,\u00A0b ] {\n" +
	"  r: [ 1,\u00A02 ]\n" +
	"}\n" +
	"ok28: true\n" +
	"# what the table does not state\n" +
	"o29 {\n" +
	"  t29 [ a ] { r: [ 1 ] }\n" +
	"  @OS.WINDOWS { t29 { r { b: 1 }, s { a: 1 } } }\n" +
	"}\n" +
	"ok29: true\n" +
	"# a cell is a value, and stays one\n" +
	"o30 {\n" +
	"  t30 [ a ] { r: [ 1 ] }\n" +
	"  @OS.WINDOWS { t30 { r { a { x: 1 } } } }\n" +
	"}\n" +
	"ok30: true\n" +
	"# 'given' is no table\n" +
	"given [ a ]\n" +
	"ok31: true\n"

func testReads() {
	runFor("read for ", tableText, nil)
}

func testVariants() {
	for _, nameSet := range [][]string{{"OS.WINDOWS"}, {"OS.WINDOWS", "T.TCP"}} {
		runFor("read for ", tableText, nameSet)
	}
}

func testFaults() {
	for _, nameSet := range [][]string{nil, {"OS.WINDOWS"}} {
		runFor("faults, read for ", tableFaultText, nameSet)
	}
	run("the columns do not end", "t [ a, b")
}

func main() {
	os.Exit(hwutrunner.New(os.Args, "HWUCON parser: folded tables;", map[string]func(){
		"reads":    testReads,
		"variants": testVariants,
		"faults":   testFaults,
	}).Run())
}
