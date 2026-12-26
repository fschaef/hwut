// @hwut {
//     title:      "HWUCON parser: access"
//     build      { framework: "make", target: "%.exe"
//                  caps { toolbox { linux { file_size_mb: 256 } } } }
//     choices {
//          positions { requirements: ["test_writing_support.go.hwucon_access"] }
//          symbol-tables     { requirements: ["test_writing_support.go.hwucon_access"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// PURPOSE: The Go port of 'python/TEST/test-access.py', choice for choice,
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

func testPositions() {
	text := "hwut {\n    title: \"T\"\n}"
	run("plain: as its own file", text)
	run("offset: same text, region begins at line 40, 3 columns stripped", text, 39, 3)
}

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

func main() {
	os.Exit(hwutrunner.New(os.Args, "HWUCON parser: access;", map[string]func(){
		"positions": testPositions,

		"symbol-tables":   testSymbolTables,
	}).Run())
}
