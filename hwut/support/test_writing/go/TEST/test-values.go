// @hwut {
//     title:      "HWUCON parser: values"
//     build      { framework: "make", target: "%.exe"
//                  caps { toolbox { linux { file_size_mb: 256 } } } }
//     choices {
//          escapes   { requirements: ["test_writing_support.go.hwucon_values"] }
//          operators { requirements: ["test_writing_support.go.hwucon_values"] }
//          range     { requirements: ["test_writing_support.go.hwucon_values"] }
//          numbers   { requirements: ["test_writing_support.go.hwucon_values"] }
//          quoting   { requirements: ["test_writing_support.go.hwucon_values"] }
//          scalars   { requirements: ["test_writing_support.go.hwucon_values"] }
//          triple    { requirements: ["test_writing_support.go.hwucon_values"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// PURPOSE: The Go port of 'python/TEST/test-values.py', choice for choice,
//          held against its GOOD files by '.link'.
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

func testScalars() {
	run("scalars",
		"a: bare\n"+
			"b: \"quoted \\\"x\\\" and \\n\"\n"+
			"c: 42\n"+
			"d: -3.14\n"+
			"e: 1e-6\n"+
			"f: true\n"+
			"g: no\n"+
			"h: make %.exe\n"+
			"i: \"colon-bound\"\n"+
			"j: null\n"+
			"k: nihil\nm: True\nn: NULL\n"+
			"l: \n")
}

func testNumbers() {
	run("decimal, with sign and exponent",
		"a: 42\n"+
			"b: -0.12\n"+
			"c: +7e212\n"+
			"d: 6.02e23\n"+
			"e: .5\n")
	run("the visual helper enters no value",
		"a: 1_000\n"+
			"b: 7_000.5_5\n")
	run("hexadecimal, binary, octal",
		"a: 0xDEAD_BEEF\n"+
			"b: 0b0111_11_01\n"+
			"c: 0o3124\n"+
			"d: 0XFF\n"+
			"e: -0b1010\n")
	run("roman",
		"a: 0rIV\n"+
			"b: 0rMCMLXXXIV\n"+
			"c: -0rX\nd: 0rMMMCMXCIX\n")
	run("a sign standing apart from its digits",
		"a: - 0.12\n"+
			"b: + 7\n"+
			"c: - 0xFF\n"+
			"d: - -1.5e3\n")
	run("what spells no number is a string, and carries quotes",
		"a: 1.2.3\n"+
			"b: 0x\n"+
			"c: 0b012\n"+
			"d: 1__0\n"+
			"e: 0rIIII\n"+
			"f: 0rVX\ng: 0rMMMM\n")
	run("no arithmetic: this language computes nothing",
		"a: 5 - 1\n")
}

func testQuoting() {
	run("quoted: blanks, comment markers and binders are content",
		"a: \"make %.exe\"\n"+
			"b: \"not # a comment\"\n"+
			"c: \"x = y\"\n"+
			"d: \"yes\"\n")
	run("unquoted: refused, and shown in the quotes it wants",
		"a: make\n"+
			"b: strip.pype\n"+
			"c: [one, two]\n"+
			"d: 1\n")
}

func testTriple() {
	run("several lines: indentation and blank ends go",
		"doc: \"\"\"\n"+
			"    First line.\n"+
			"\n"+
			"      indented more\n"+
			"    last line\n"+
			"    \"\"\"\n"+
			"after: 1\n")
	run("on one line; beside another entry; in a list",
		"a: \"\"\"one line\"\"\", b: 2\n"+
			"c: [\"\"\"x\"\"\", \"y\"]\n")
	run("as written: a quote, a backslash-n, a comment marker",
		"a: \"\"\"says \"no\" \\n # not a comment\"\"\"\n")
	run("never closed: a fault, at its beginning",
		"a: 1\n"+
			"b: \"\"\"open\n"+
			"c: 2\n")
}

func testRange() {
	run("decimal: the ends of 64-bit signed, and one beyond each",
		"a: 9223372036854775807\n"+
			"b: -9223372036854775808\n"+
			"c: - 9223372036854775808\n"+
			"d: 9223372036854775808\n"+
			"e: -9223372036854775809\n")
	run("hexadecimal, binary, octal: a 64-bit pattern, two's complement",
		"a: 0xFFFF_FFFF_FFFF_FFFF\n"+
			"b: 0x8000_0000_0000_0000\n"+
			"c: 0x7FFF_FFFF_FFFF_FFFF\n"+
			"d: - 0xFFFF_FFFF_FFFF_FFFF\n"+
			"e: 0b1111111111111111111111111111111111111111111111111111111111111111\n"+
			"f: 0o1777777777777777777777\n"+
			"g: 0x1_0000_0000_0000_0000\n"+
			"h: 0o2000000000000000000000\n"+
			"i: -0x8000_0000_0000_0000\n")
	run("float: beyond a double is a fault, never inf",
		"a: 1.7976931348623157e308\n"+
			"b: 1e999\n"+
			"c: -1e999\n"+
			"d: 1e-999\n")
	banner("the unsigned reading")
	document, _ := hwucon.Parse(lines("a: -1\n"+
		"b: 0x8000_0000_0000_0000\n"+
		"c: 42\n"+
		"d: 0\n"+
		"e: 9223372036854775807\n"+
		"f: 1.5\n"+
		"g: true\n"+
		"h: \"7\"\n", 0, 0), "f.hocon")
	for _, entry := range document.EntryList {
		value := entry.Node.(*hwucon.ScalarNode).Value
		shown := "None"
		if u, ok := hwucon.AsUnsigned64(value); ok {
			shown = fmt.Sprint(u)
		}
		fmt.Printf("    %s  %s -> %s\n", entry.Key, pytext.Repr(value), shown)
	}
}

func testEscapes() {
	run("the four escapes",
		"a: \"tab\\there\"\n"+
			"b: \"line\\nbreak\"\n"+
			"c: \"say \\\"so\\\"\"\n"+
			"d: \"back\\\\slash\"\n"+
			"e: \"C:\\\\temp\"\n")
	run("no escape: a fault at the backslash, the string refused",
		"a: \"C:\\data\"\n"+
			"b: \"x\\qy\"\n"+
			"c: \"\\u00e9\"\n"+
			"d: \"two \\a and \\b\"\n"+
			"e: \"survives\"\n")
	run("in a key",
		"\"a\\qb\": 1\n"+
			"c: 2\n")
}

func testOperators() {
	run("operator signs are no key",
		"a: 5 - 1\n"+
			"b: 5 - = 1\n"+
			"c: 2 * 3\n"+
			"+: 1\n"+
			"--: 1\n"+
			"d: 4\n")
	run("a delimiter where a key stands",
		": 1\n"+
			"= 2\n"+
			"e: 5\n")
	run("a key may hold such signs among others",
		"a-b: 1\n"+
			"\"x+\": 2\n"+
			"\"-\": 3\n")
}

func main() {
	os.Exit(hwutrunner.New(os.Args, "HWUCON parser: values;", map[string]func(){
		"scalars":   testScalars,
		"numbers":   testNumbers,
		"quoting":   testQuoting,
		"triple":    testTriple,
		"range":     testRange,
		"escapes":   testEscapes,
		"operators": testOperators,

	}).Run())
}
