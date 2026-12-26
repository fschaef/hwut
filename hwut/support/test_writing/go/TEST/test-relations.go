// @hwut {
//     title:      "HWUCON parser: relations"
//     build      { framework: "make", target: "%.exe"
//                  caps { toolbox { linux { file_size_mb: 256 } } } }
//     choices {
//          own-keys  { requirements: ["test_writing_support.go.hwucon_relations"] }
//          derived   { requirements: ["test_writing_support.go.hwucon_relations"] }
//          template  { requirements: ["test_writing_support.go.hwucon_relations"] }
//          relations         { requirements: ["test_writing_support.go.hwucon_relations"] }
//          relation-faults   { requirements: ["test_writing_support.go.hwucon_relations"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// PURPOSE: The Go port of 'python/TEST/test-relations.py', choice for choice,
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
	os.Exit(hwutrunner.New(os.Args, "HWUCON parser: relations;", map[string]func(){
		"template":  testTemplate,
		"derived":   testDerived,
		"own-keys":  testOwnkeys,

		"relations":       testRelations,
		"relation-faults": testRelationFaults,
	}).Run())
}
