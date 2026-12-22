// @hwut {
//     title:      "HWUCON parser: annotated tree"
//     build      { framework: "make", target: "%.exe"
//                  caps { platform { linux { file_size_mb: 256 } } } }
//     choices {
//          comments  { requirements: ["test_writing_support.go.hwucon"] }
//          own-keys  { requirements: ["test_writing_support.go.hwucon"] }
//          named     { requirements: ["test_writing_support.go.hwucon"] }
//          binding   { requirements: ["test_writing_support.go.hwucon"] }
//          blanks    { requirements: ["test_writing_support.go.hwucon"] }
//          paths     { requirements: ["test_writing_support.go.hwucon"] }
//          derived   { requirements: ["test_writing_support.go.hwucon"] }
//          escapes   { requirements: ["test_writing_support.go.hwucon"] }
//          operators { requirements: ["test_writing_support.go.hwucon"] }
//          range     { requirements: ["test_writing_support.go.hwucon"] }
//          template  { requirements: ["test_writing_support.go.hwucon"] }
//          faults    { requirements: ["test_writing_support.go.hwucon"] }
//          fuzz      { requirements: ["test_writing_support.go.hwucon"] }
//          numbers   { requirements: ["test_writing_support.go.hwucon"] }
//          oneline   { requirements: ["test_writing_support.go.hwucon"] }
//          positions { requirements: ["test_writing_support.go.hwucon"] }
//          quoting   { requirements: ["test_writing_support.go.hwucon"] }
//          refused   { requirements: ["test_writing_support.go.hwucon"] }
//          scalars   { requirements: ["test_writing_support.go.hwucon"] }
//          structure { requirements: ["test_writing_support.go.hwucon"] }
//          triple    { requirements: ["test_writing_support.go.hwucon"] }
//          unclosed  { requirements: ["test_writing_support.go.hwucon"] }
//          relations         { requirements: ["test_writing_support.go.hwucon"] }
//          relation-faults   { requirements: ["test_writing_support.go.hwucon"] }
//          symbol-tables     { requirements: ["test_writing_support.go.hwucon"] }
//          "variants"        { requirements: ["test_writing_support.go.hwucon"] }
//          variant-faults    { requirements: ["test_writing_support.go.hwucon"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// PURPOSE: The Go port of 'python/TEST/test-hwucon.py', choice for choice,
//          held against its GOOD files by '.link'. The fuzz draws the
//          deterministic stream exactly as Python does: the same 3000 mutated
//          headers, the same counts.
// _____________________________________________________________________________

package main

import (
	"fmt"
	"os"
	"strings"
	"time"

	dr "hwut/support/test_writing/go/deterministicrandom"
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

func testStructure() {
	run("nesting and key-brace",
		"outer {\n"+
			"    inner: { deep: 1 }\n"+
			"    braced { x: 2 }\n"+
			"}\n")
	run("lists",
		"commas:   [one, two, three]\n"+
			"newlines: [\n"+
			"    1\n"+
			"    2\n"+
			"]\n"+
			"objects:  [ { a: 1 }, { a: 2 } ]\n"+
			"empty:    []\n")
	run("1000 nested objects and lists, 1000 brackets",
		"given {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"given {\n"+
			"l: [\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"[\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"]\n"+
			"}\n"+
			"given {\n"+
			"m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"{ m: [\n"+
			"1\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"] }\n"+
			"]\n"+
			"}\n"+
			"e: !{ ((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((1)))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))) }\n"+
			"f: !{ ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------1 }\n")
	run("a fault 1000 levels deep: one fault, the rest read",
		"given {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"o {\n"+
			"x: yes\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"}\n"+
			"after: 1\n")
	run("a byte order mark before the text",
		"\uFEFFbom: 1\n")
}

func testOneline() {
	run("two entries, one line, no comma",
		"caps { timeout_sec: 30, network: false }\n")
	run("a quoted value with blanks, beside a following key",
		"a { build: \"make %.exe\", timeout_sec: 5 }\n")
	run("three entries, one line",
		"x { a: 1, b: \"two\", c: { d: 3 } }\n")
}

func testComments() {
	run("comments",
		"# whole line\n"+
			"a: 1   # trailing\n"+
			"// slashes too\n"+
			"b: 2   // trailing slashes\n"+
			"c: bare value # comment cut\n")
}

func testRefused() {
	run("refused, each by name",
		"include \"other.conf\"\n"+
			"\"include\": \"a.conf\"\n"+
			"a: ${outside.value}\n"+
			"b += appended\n"+
			"d: survives\n")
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

func testFaults() {
	run("faults accumulate",
		"a: 1\n"+
			"a: 2\n"+
			"b: \"unterminated\n"+
			"}\n"+
			"c {\n"+
			"    d: 3\n")
	run("a fault inside an object on one line: one fault each",
		"a { c++: 1 }\n"+
			"b { c = 1 }\n"+
			"d { e: 1 f: 2 }\n"+
			"g { h: ${x} }\n"+
			"i { j { k: 1 x } }\n"+
			"l: [1, ${y}, 2]\n"+
			"m: 1 }\n"+
			"n: 2\n")
	run("one mistake, one fault: an unquoted string is one",
		"a: xx 1\n"+
			"b: [1 zz, 2]\n"+
			"c: [k: 1]\n"+
			"d: =1\n"+
			"e:1\n"+"f: [1, 2]\n"+"g: yes please\n"+
			"h: 99999999999999999999 x\n"+
			"i: [xx yy, 2]\n"+
			"j: 3\n")
}

func testUnclosed() {
	run("a list closed by the object's brace",
		"\"@hwut\" { title: \"B\", choices: [ }\n"+
			"after: 1\n")
	run("a stray character in a list",
		"a: [1, ; 2]\n")
}

var FUZZ_SEED_TUPLE = []string{
	"\"@hwut\" {\n" +
		"    title:    \"T\"\n" +
		"    choices:  [\"a\", \"b\"]\n" +
		"    tolerance { eq_pattern: [\"x.*\"] }\n" +
		"    n:        -1.5e3\n" +
		"    f:        true\n" +
		"}\n",
	"hwut {\n" +
		"    target     { clean: \"./c.sh\" }\n" +
		"    dependency { \"a.py\": [\"b.py one\"] }\n" +
		"    ignore:     [\"x\"]   // comment\n" +
		"    # comment\n" +
		"}\n",
}

// WHAT A TYPO IS MADE OF: the characters HWUCON gives meaning to, a few that
// it refuses by name, and some ordinary ones.
var FUZZ_ALPHABET = append(strings.Split("{}[]\",=:#/\\$ \n\t-+.eE0a", ""), `"""`, "${", "//", "+=")

const FUZZ_INPUT_N = 3000
const FUZZ_BOUND = 500 * time.Millisecond // one parse takes well under a millisecond

// mutated returns 'text' edited by one to four random insertions, deletions
// and duplications of a short stretch -- the stream drawn as Python draws it.
func mutated(stream *dr.DeterministicStream, text string) string {
	t := []rune(text)
	for n := stream.NextInt(1, 4); n > 0; n-- {
		i := stream.NextInt(0, len(t))
		switch stream.NextInt(0, 2) {
		case 0:
			t = append(append(append([]rune{}, t[:i]...), []rune(dr.Select(stream, FUZZ_ALPHABET))...), t[i:]...)
		case 1:
			t = append(append([]rune{}, t[:i]...), t[min(i+1, len(t)):]...)
		default:
			j := stream.NextInt(0, len(t))
			t = append(append(append([]rune{}, t[:i]...), t[j:min(j+5, len(t))]...), t[i:]...)
		}
	}
	return string(t)
}

// parseBounded parses 'text' on a goroutine of its own: "clean" or "with
// faults" where it ended within FUZZ_BOUND, "hang" where it did not (the
// goroutine is abandoned), "exception" with the panic's text where it
// panicked.
func parseBounded(text string) (string, string) {
	type verdict struct{ kind, what string }
	done := make(chan verdict, 1)
	go func() {
		defer func() {
			if failure := recover(); failure != nil {
				done <- verdict{"exception", fmt.Sprintf("panic: %v", failure)}
			}
		}()
		_, faultList := hwucon.Parse(lines(text, 0, 0), "f.hocon")
		if len(faultList) != 0 {
			done <- verdict{"with faults", ""}
		} else {
			done <- verdict{"clean", ""}
		}
	}()
	select {
	case v := <-done:
		return v.kind, v.what
	case <-time.After(FUZZ_BOUND):
		return "hang", ""
	}
}

func testFuzz() {
	stream := dr.New(4711)
	keyList := []string{"clean", "with faults", "hang", "exception"}
	tally := map[string]int{}
	var exampleKeyList []string
	example := map[string]string{}
	for k := 0; k < FUZZ_INPUT_N; k++ {
		text := mutated(stream, dr.Select(stream, FUZZ_SEED_TUPLE))
		kind, what := parseBounded(text)
		tally[kind]++
		if _, found := example[kind]; !found && (kind == "hang" || kind == "exception") {
			exampleKeyList = append(exampleKeyList, kind)
			if kind == "exception" {
				text = what + "\n" + text
			}
			example[kind] = text
		}
	}
	banner(fmt.Sprintf("%d mutated headers", FUZZ_INPUT_N))
	for _, key := range keyList {
		fmt.Printf("    %-12s %d\n", key, tally[key])
	}
	for _, key := range exampleKeyList {
		fmt.Printf("FIRST %s:\n%s\n", strings.ToUpper(key), example[key])
	}
}

func testPositions() {
	text := "hwut {\n    title: \"T\"\n}"
	run("plain: as its own file", text)
	run("offset: same text, region begins at line 40, 3 columns stripped", text, 39, 3)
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

func testTemplate() {
	run("names filled in, from the enclosing object outwards",
		"root: \"/opt/gateway\"\n"+
			"caps {\n"+
			"    log:  $\"{root}/log\"\n"+
			"    deep: $\"{log}/deep\"\n"+
			"}\n"+
			"plain: \"{root} stays as written\"\n"+
			"brace: $\"{{root}} and }}\"\n"+
			"esc:   $\"\\t{root}\\n\"\n"+
			"list:  [$\"{root}/a\", \"{root}\"]\n")
	run("several lines: laid out first, then filled in",
		"two: \"x\\ny\"\n"+
			"doc: $\"\"\"\n"+
			"    head {two}\n"+
			"      tail {{ok}}\n"+
			"    \"\"\"\n")
	run("faults: each at its place",
		"port: 8080\n"+
			"a: $\"{a}\"\n"+
			"b: $\"{nowhere}\"\n"+
			"c: $\"port {port}\"\n"+
			"d: $\"lone } brace\"\n"+
			"e: $\"{ root }\"\n"+
			"f: $\"{open\"\n"+
			"g: $\"{}\"\n"+
			"h: $\"{-}\"\n"+
			"$\"k\": 1\n"+
			"later: \"L\"\n"+
			"i: $\"{caps}\"\n"+
			"caps { x: 1 }\n"+
			"j: $\"{caps}\"\n")
}

func testDerived() {
	run("computed from keys above",
		"vga_base:  0x4000_1000\n"+
			"adr_hsync: !{ {vga_base} + 0x10 }\n"+
			"adr_vsync: !{ {vga_base} + 0x14 }\n"+
			"stride:    !{ {vga_base} + 4 * (2 + 1) }\n"+
			"seconds:   !{ 5 * 60 * 60 }\n"+
			"negative:  !{ -(1 + 2) * - 0rIII }\n"+
			"pattern:   !{ 0xFFFF_FFFF_FFFF_FFFF + 2 }\n"+
			"list:      [!{ 1 + 1 }, !{ {adr_vsync} - {adr_hsync} }]\n")
	run("over several lines: a line end is a blank",
		"base: 0x4000_0000\n"+
			"adr:  !{\n"+
			"          {base}\n"+
			"        + 4 * ( 2\n"+
			"              + 1 ) }\n"+
			"next: !{ {\"adr\"} + 1 }, last: 1\n")
	run("the ends of 64-bit signed: reached, and left",
		"max:  9223372036854775807\n"+
			"a: !{ {max} }\n"+
			"b: !{ {max} + 1 }\n"+
			"c: !{ - {max} - 1 }\n"+
			"d: !{ - {max} - 2 }\n"+
			"e: !{ {max} * 2 }\n"+
			"f: !{ - 0x8000_0000_0000_0000 }\n")
	run("faults: each at its place",
		"text: \"x\"\n"+
			"flag: true\n"+
			"a: !{ 10 / 2 }\n"+
			"b: !{ 1.5 + 1 }\n"+
			"c: !{ {text} + 1 }\n"+
			"d: !{ {flag} + 1 }\n"+
			"e: !{ {nowhere} }\n"+
			"f: !{}\n"+
			"g: !{ 1 + }\n"+
			"h: !{ (1 + 2 }\n"+
			"i: !{ 1 2 }\n"+
			"j: !{ 0x }\n"+
			"k: !\"1 + 1\"\n"+
			"l: !{ 1 + 1\n"+
			"l: 1\n")
}

func testOwnkeys() {
	run("named below; no entry of the object",
		"given {\n"+
			"    root: \"/opt/rig\"\n"+
			"    base: 0x4000_0000\n"+
			"    log:  $\"{root}/log\"\n"+
			"}\n"+
			"title: $\"{root} probe\"\n"+
			"hsync: !{ {base} + 0x10 }\n"+
			"caps { deep: $\"{log}/deep\" }\n")
	run("an entry of the object stands before its given key",
		"given { x: \"given\" }\n"+
			"x: \"entry\"\n"+
			"y: $\"{x}\"\n")
	run("seen from inside the object only; stated above only",
		"a: $\"{later}\"\n"+
			"given { later: \"now\" }\n"+
			"inner { given { own: \"mine\" } }\n"+
			"b: $\"{own}\"\n")
	run("no braces: a fault; a second block describes further keys",
		"given: 5\n"+
			"given { a: \"1\" }\n"+
			"given { b: \"2\" }\n"+
			"c: $\"{a}\"\n"+
			"d: $\"{b}\"\n")
}

func testNamed() {
	run("in quotes: template, text of several lines, expression",
		"\"shop.sh report\": \"red\"\n"+
			"\"base addr\": 0x20\n"+
			"base: 0x10\n"+
			"a: $\"{\"shop.sh report\"} failed\"\n"+
			"b: !{ {\"base addr\"} + {base} }\n"+
			"c: $\"\"\"\n"+
			"    {\"shop.sh report\"} twice\n"+
			"    \"\"\"\n")
	run("a key is its text however written; an escape in the name",
		"root: \"/opt\"\n"+
			"\"say \\\"hi\\\"\": \"hello\"\n"+
			"a: $\"{\"root\"}/x\"\n"+
			"b: $\"{\"say \\\"hi\\\"\"} there\"\n")
	run("by path",
		"caps.log: \"/var\"\n"+
			"caps.deep.n: 3\n"+
			"\"caps.log\": \"one key\"\n"+
			"a: $\"{caps.log}/x\"\n"+
			"b: !{ {caps.deep.n} * 2 }\n"+
			"c: $\"{\"caps.log\"}\"\n")
	run("faults",
		"k: \"v\"\n"+
			"n: 3\n"+
			"a: $\"{\"nope\"}\"\n"+
			"b: $\"{\"n\"}\"\n"+
			"c: $\"{\"k\" }\"\n"+
			"d: $\"{\"\"}\"\n"+
			"e: $\"{\"a\\qb\"}\"\n"+
			"f: $\"{k.x}\"\n"+
			"g: $\"{k..x}\"\n"+
			"h: !{ {\"k\"} + 1 }\n"+
			"i: $\"{\"k}\"\n"+
			"j: !{ {\"k} + 1 }\n")
}

func testBlanks() {
	run("a no-break space, in a key and in a value",
		"k\u00A0: 1\n"+
			"k\u00A02: 2\n"+
			"\u00A0k3: 3\n"+
			"caps\u00A0{\n"+
			"    log: 1\n"+
			"}\n"+
			"v1:\u00A01\n"+
			"v2: 2\u00A0\n"+
			"v3: tr\u00A0ue\n"+
			"v4: [1,\u00A02 ]\n"+
			"ok: 3\n")
	run("the first and the last character of every range of the list",
		"k1\u0001: 1\n"+
			"k2\u0008: 1\n"+
			"k3\u000B: 1\n"+
			"k4\u000C: 1\n"+
			"k5\u000E: 1\n"+
			"k6\u001C: 1\n"+
			"k7\u001F: 1\n"+
			"k8\u007F: 1\n"+
			"k9\u009F: 1\n"+
			"k10\u00AD: 1\n"+
			"k11\u061C: 1\n"+
			"k12\u1680: 1\n"+
			"k13\u2000: 1\n"+
			"k14\u200B: 1\n"+
			"k15\u200E: 1\n"+
			"k16\u200F: 1\n"+
			"k17\u2028: 1\n"+
			"k18\u202F: 1\n"+
			"k19\u205F: 1\n"+
			"k20\u2060: 1\n"+
			"k21\u2066: 1\n"+
			"k22\u2069: 1\n"+
			"k23\u3000: 1\n"+
			"k24\uFEFF: 1\n"+
			"ok: 3\n")
	run("their neighbours: a blank, and letters of a key",
		"k1\u0009: 1\n"+
			"k2\u00A1: 1\n"+
			"k3\u00AC: 1\n"+
			"k4\u00AE: 1\n"+
			"k5\u200C: 1\n"+
			"k6\u200D: 1\n"+
			"k7\u2010: 1\n"+
			"k8\u2027: 1\n"+
			"k9\u2030: 1\n"+
			"k10\u205E: 1\n"+
			"k11\u3001: 1\n")
	run("no line end but LF, CR LF and CR",
		"a: 1\u000B\n"+
			"b: 1\u000C\n"+
			"c: 1\u0085\n"+
			"d: 1\u2028\n"+
			"e: 1\u2029\n"+
			"f: 1\n"+
			"g: x\n")
	run("quotes and comments keep it",
		"# a\u00A0comment\n"+
			"\"k\u00A0\": 1    #\u00A0and one behind a value\n"+
			"given { \"n\u00A0\": \"v\", s: \"in\u00A0side\" }\n"+
			"t: $\"{\"n\u00A0\"}\"    //\u00A0and another\n")
	run("a name in braces is written as a key is",
		"given { n: 1, s: \"x\", l: [1] }\n"+
			"a: !{ {n\u00A0} + 1 }\n"+
			"b: !{ 1 +\u00A01 }\n"+
			"c: $\"y{\u00A0s}\"\n"+
			"d: ~[ {l\u00A0} ]\n"+
			"ok: 3\n")
	run("variants",
		"variants\u00A0[ @OS [ LINUX,\u00A0BSD ] ]\n"+
			"a: 1\n"+
			"@\u00A0OS.LINUX { a: 2 }\n"+
			"@OS.BSD\u00A0: @OS.LINUX { a: 3 }\n")
	run("a column counts characters, not bytes",
		"\"\u00FC \u20AC \U0001F600\": 1, z: 1\n"+
			"b { \"\u00FC \u20AC \U0001F600\": 1 } c\n"+
			"d: $\"\u00FC \u20AC \U0001F600 {nowhere}\"\n"+
			"e: !{ {\"\u00FC \u20AC \U0001F600\"} }\n"+
			"f: [{ \"\u00FC \u20AC \U0001F600\": 1 }, \"\u00FC \u20AC \U0001F600\", x]\n"+
			"k\u00FC \u20AC \U0001F600\u00A0: 1\n")
}

func testBinding() {
	run("':' binds, a brace binds; '=' and '+=' are refused",
		"a: 1\n"+
			"b = 2\n"+
			"c { x: 1 }\n"+
			"d: { y: 2 }\n"+
			"f += 1\n")
	run("',' and the line's end separate, a blank never does",
		"a: 1, b: 2\n"+
			"c: 3  d: 4\n"+
			"e { x: 1 } f: 2\n"+
			"l: [1, 2\n"+
			"    3]\n"+
			"m: [1 2]\n"+
			"n: true # comment\n"+
			"o: 1 // comment\n")
	run("the retired words, a binder without value",
		"a: yes\n"+
			"b: no\n"+
			"c: nil\n"+
			"d: none\n"+
			"e: nihil\n"+
			"f: null\n"+
			"g: [null, true, false]\n"+
			"h:\n"+
			"i: # comment\n"+
			"j { k: }\n")
	run("a bare key: blanks inside belong to it; '+' wants quotes",
		"a b c: \"abc\"\n"+
			"objective-c: 1\n"+
			"c++: 2\n"+
			"\"c++\": 3\n"+
			"k: $\"{a b c}!\"\n")
}

func testPaths() {
	run("a dot parts a path; a key in quotes is one key",
		"caps.timeout_sec: 30\n"+
			"caps.log: \"/var\"\n"+
			"\"delivery.json\": 1\n"+
			"a.b.c: true\n")
	run("further members: by a path, by a second brace, mixed",
		"caps { deep.x: 1 }\n"+
			"caps.deep.y: 2\n"+
			"caps { log: \"/var\" }\n"+
			"caps { deep { z: 3 } }\n")
	run("a member stands once",
		"a: 12\n"+
			"a: 13\n"+
			"b.x: 1\n"+
			"b.x: 2\n"+
			"b { x: 3 }\n"+
			"b: 4\n")
	run("what stands above is seen from a later brace of the object",
		"a { q: \"Q\" }\n"+
			"a { y: $\"{q}\" }\n"+
			"b.r: \"R\"\n"+
			"b.s: $\"{r}\"\n")
	run("given: a second block and a path describe further keys",
		"given { r: \"R\" }\n"+
			"given { s: \"S\" }\n"+
			"given.t: \"T\"\n"+
			"u: $\"{r}{s}{t}\"\n")
	run("faults: no object there, a name missing, three quotes, empty",
		"a: 12\n"+
			"a.z: 1\n"+
			"c..d: 1\n"+
			".e: 1\n"+
			"f.: 1\n"+
			"\"\"\"k\"\"\": 1\n"+
			"\"\": 2\n"+
			"ok: 3\n")
}

const variantText = "" +
	"variants [\n" +
	"    @OS        [ WINDOWS [ 10 [ SERVER, DESKTOP ], 11 [ SERVER, DESKTOP ] ],\n" +
	"                 LINUX, MACOS, BSD, QNX ]\n" +
	"    @TRANSPORT [ TCP, UDP, CAN, MOST ]\n" +
	"]\n" +
	"# general first, the sections of an object at its end\n" +
	"env { PYTHON:  \"python3\"\n" +
	"      path:    [\"adm/tools\"]\n" +
	"      command: $\"{PYTHON} -m hwut\"\n" +
	"      @OS.WINDOWS { PYTHON: \"python\"\n" +
	"                    @OS.WINDOWS.10 { @OS.WINDOWS.10.SERVER  { PYTHON: \"py -3.9\" }\n" +
	"                                     @OS.WINDOWS.10.DESKTOP { PYTHON: \"py\" } } }\n" +
	"      @OS.LINUX   { path: [\"/usr/local/bin\"] } }\n" +
	"# an object in a section adapts the members it names, no more\n" +
	"greeting { x: \"Hi\", y: \"world\" }\n" +
	"@OS.WINDOWS { greeting { x: \"Hallo\" } }\n" +
	"line: $\"{greeting.x} {greeting.y}\"\n" +
	"# a section above the key it overrides\n" +
	"@OS.BSD { tmp: \"/var/tmp\" }\n" +
	"tmp: \"/tmp\"\n" +
	"log: $\"{tmp}/hwut.log\"\n" +
	"link { port: 5000, retries: 0\n" +
	"       @OS.BSD { @TRANSPORT.TCP { port: 7000 }\n" +
	"                 @TRANSPORT.UDP { port: 7001, retries: 3 } } }\n" +
	"# an object in a list; a given block\n" +
	"step: [ { run: \"make\", @OS.WINDOWS { run: \"nmake\" } }, { run: \"test\" } ]\n" +
	"given { root: \"/opt\"\n" +
	"        @OS.WINDOWS { root: \"C:/hwut\" } }\n" +
	"bin: $\"{root}/bin\"\n"

const variantFaultText = "" +
	"variants [ @OS [ WINDOWS [ 10, 11 ], LINUX ], @TRANSPORT [ TCP, UDP ] ]\n" +
	"a: 1\n" +
	"@OS.WINDOWS.12 { a: 2 }\n" +
	"@WINDOWS { a: 2 }\n" +
	"@OS.WINDOWS a: 2\n" +
	"b { x: 0, @TRANSPORT.TCP { x: 1 }\n" +
	"          @OS.WINDOWS    { x: 2 } }\n" +
	"c { x: 0, @OS.LINUX { x: 1 }\n" +
	"          @OS.LINUX { x: 2 } }\n" +
	"d { x: 0, @OS.LINUX { @OS.WINDOWS.10 { x: 1 } } }\n" +
	"e { b { c: 0 }, @OS.WINDOWS { b.c: 1 }\n" +
	"                @OS.LINUX { given { p: 1 } } }\n" +
	"# a variant adapts what stands: no new key, an object as an object\n" +
	"g { x: 1, h { y: 2 } }\n" +
	"@OS.LINUX { g { z: 3, x { q: 1 }, h: 5, h2 { y: 4 } } }\n" +
	"variants [ @X [ Y ] ]\n" +
	"f { variants [ @X [ Y ] ] }\n" +
	"variants: 5\n"

const declarationFaultText = "" +
	"variants [ @os [ windows ], OS [ A ], @B, @C [ D, D, @E ] ]\n"

const relationText = "" +
	"variants [ @OS [ WINDOWS, LINUX, BSD, MACOS ] ]\n" +
	"base:  [\"-Wall\"]\n" +
	"extra: [\"-g\", \"-O0\"]\n" +
	"all:   ~[ {base}, \"-O2\", {extra} ]\n" +
	"none:  ~[]\n" +
	"tool {\n" +
	"    flags: ~[ {base}, \"-c\" ]\n" +
	"    exe:   \"hwut\"\n" +
	"    @OS.WINDOWS { flags: ~[ {flags}, \"/utf-8\" ], exe: $\"{exe}.exe\" }\n" +
	"    license: \"free\"\n" +
	"    shell:   \"sh\"\n" +
	"    retries: 1\n" +
	"    port:    !{ {retries} * 2 }\n" +
	"    @OS.BSD   { shell: \"csh\", retries: 3, port: !{ {port} + 1 } }\n" +
	"    @OS.LINUX : @OS.BSD { }\n" +
	"    @OS.MACOS : @OS.LINUX { license: \"commercial\" }\n" +
	"}\n" +
	"env { PATH: \"/bin\" }\n" +
	"@OS.WINDOWS { env { PATH: $\"{PATH};C:/rig\" } }\n"

const relationFaultText = "" +
	"variants [ @OS [ WINDOWS, LINUX, BSD, MACOS, SOLARIS ], @CPU [ ARM ] ]\n" +
	"n: 3\n" +
	"a: ~[ {n} ]\n" +
	"b: ~[ {nowhere} ]\n" +
	"c: ~[ \"x\" \"y\" ]\n" +
	"d: ~[ {d} ]\n" +
	"t { k: 1\n" +
	"    @OS.LINUX : @OS.BSD { k: 2 }\n" +
	"    @OS.BSD { k: 3 }\n" +
	"    @OS.WINDOWS : @CPU.ARM { k: 4 }\n" +
	"    @OS.MACOS : { k: 5 }\n" +
	"    @OS.SOLARIS { k: $\"{k}\", j: $\"{j}\" }\n" +
	"    j: \"late\" }\n"

const sharedText = "" +
	"variants [ @OS [ WINDOWS, LINUX ] ]\n" +
	"given { root: \"/opt/rig\"\n" +
	"        base: 0x4000_0000\n" +
	"        @OS.WINDOWS { root: \"C:/rig\" } }\n" +
	"title: \"shared\"\n"

const usingText = "" +
	"log:   $\"{root}/log\"\n" +
	"hsync: !{ {base} + 0x10 }\n" +
	"run:   $\"{test} {choice}\"\n" +
	"given { base: 7 }\n" +
	"own:   !{ {base} }\n" +
	"shell: \"sh\"\n" +
	"@OS.WINDOWS { shell: \"pwsh\" }\n" +
	"lost:  $\"{nowhere}\"\n"

// joined returns the names, ', ' between them; 'none' where there are none.
func joined(nameSet []string, none string) string {
	if len(nameSet) == 0 {
		return none
	}
	return strings.Join(nameSet, ", ")
}

// runFor parses 'text' for the variants 'nameSet' and with the tables 'given',
// and prints as 'run' does; it returns the reading, filled in.
func runFor(label, text string, nameSet []string, given ...*hwucon.ObjectNode) *hwucon.Reading {
	reading := &hwucon.Reading{VariantSet: nameSet, Given: given}
	banner(label + joined(nameSet, "no variant"))
	document, faultList, err := hwucon.ParseFor(lines(text, 0, 0), "f.hocon", reading)
	if err != nil {
		fmt.Printf("ValueError: %s\n", err)
		return reading
	}
	show(document, 0)
	for _, fault := range faultList {
		fmt.Printf("FAULT %s\n", fault)
	}
	return reading
}

func testVariants() {
	for _, nameSet := range [][]string{nil, {"OS.WINDOWS"}, {"OS.WINDOWS", "OS.WINDOWS.10", "OS.WINDOWS.10.SERVER"},
		{"OS.BSD", "TRANSPORT.UDP"}} {
		fmt.Printf("triggered: %s\n", joined(runFor("read for ", variantText, nameSet).Triggered, "none"))
	}
}

func testVariantFaults() {
	for _, nameSet := range [][]string{nil, {"OS.LINUX"}} {
		runFor("faults, read for ", variantFaultText, nameSet)
	}
	run("faults of a declaration", declarationFaultText)
	for _, nameSet := range [][]string{{"OS.LINUX", "OS.WINDOWS"}, {"OS.WINDOWS.12"}, {"WINDOWS"}} {
		runFor("handed in: ", variantFaultText, nameSet)
	}
	banner("a text that declares nothing, read for OS.WINDOWS")
	reading := &hwucon.Reading{VariantSet: []string{"OS.WINDOWS"}}
	document, faultList, _ := hwucon.ParseFor(lines("a: 1\n", 0, 0), "f.hocon", reading)
	show(document, 0)
	fmt.Printf("faults: %d; triggered: %s\n", len(faultList), joined(reading.Triggered, "none"))
}

func testSymbolTables() {
	run("the shared text", sharedText)
	for _, nameSet := range [][]string{nil, {"OS.WINDOWS"}} {
		shared, _, _ := hwucon.ParseFor(lines(sharedText, 0, 0), "shared.conf", &hwucon.Reading{VariantSet: nameSet})
		table := hwucon.Givens(shared)
		banner("its givens, read for " + joined(nameSet, "no variant"))
		show(table, 0)
		fmt.Printf("variants declared: %s\n", strings.Join(table.Variants, ", "))
		runFor("handed in, with {test, choice}, read for ", usingText, nameSet, table,
			hwucon.SymbolTable(map[string]any{"test": "test-a.py", "choice": "fast"}))
	}
	run("nothing handed in", usingText)
	document, _ := hwucon.Parse(lines("a: 1\n", 0, 0), "f.hocon")
	banner("a text without givens")
	if hwucon.Givens(document) == nil {
		fmt.Println("None")
	}
}

func testRelations() {
	for _, nameSet := range [][]string{nil, {"OS.WINDOWS"}, {"OS.BSD"}, {"OS.LINUX"}, {"OS.MACOS"}} {
		runFor("read for ", relationText, nameSet)
	}
}

func testRelationFaults() {
	for _, nameSet := range [][]string{nil, {"OS.LINUX"}, {"OS.WINDOWS"}, {"OS.SOLARIS"}} {
		runFor("faults, read for ", relationFaultText, nameSet)
	}
}

func main() {
	os.Exit(hwutrunner.New(os.Args, "HWUCON parser: annotated tree;", map[string]func(){
		"scalars":   testScalars,
		"numbers":   testNumbers,
		"quoting":   testQuoting,
		"structure": testStructure,
		"oneline":   testOneline,
		"comments":  testComments,
		"refused":   testRefused,
		"triple":    testTriple,
		"unclosed":  testUnclosed,
		"fuzz":      testFuzz,
		"faults":    testFaults,
		"positions": testPositions,
		"range":     testRange,
		"escapes":   testEscapes,
		"operators": testOperators,
		"template":  testTemplate,
		"derived":   testDerived,
		"own-keys":  testOwnkeys,
		"named":     testNamed,
		"binding":   testBinding,
		"blanks":    testBlanks,
		"paths":     testPaths,

		"variants":        testVariants,
		"variant-faults":  testVariantFaults,
		"symbol-tables":   testSymbolTables,
		"relations":       testRelations,
		"relation-faults": testRelationFaults,
	}).Run())
}
