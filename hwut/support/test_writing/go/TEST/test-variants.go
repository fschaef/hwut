// @hwut {
//     title:      "HWUCON parser: variants"
//     build      { framework: "make", target: "%.exe"
//                  caps { toolbox { linux { file_size_mb: 256 } } } }
//     choices {
//          "variants"        { requirements: ["test_writing_support.go.hwucon_variants"] }
//          variant-faults    { requirements: ["test_writing_support.go.hwucon_variants"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// PURPOSE: The Go port of 'python/TEST/test-variants.py', choice for choice,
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

func main() {
	os.Exit(hwutrunner.New(os.Args, "HWUCON parser: variants;", map[string]func(){

		"variants":        testVariants,
		"variant-faults":  testVariantFaults,
	}).Run())
}
