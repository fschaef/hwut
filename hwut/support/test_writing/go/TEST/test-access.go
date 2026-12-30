// @hwut {
//     title:      "HWUCON parser: access"
//     build      { framework: "make", target: "%.exe"
//                  caps { file_size_mb: 256 } }
//     choices {
//          positions { requirements: ["test_writing_support.go.hwucon_access"] }
//          sources   { requirements: ["test_writing_support.go.hwucon_access"] }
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
	"bytes"
	"fmt"
	"io"
	"os"
	"strings"

	"hwut/support/test_writing/go/hwucon"
	"hwut/support/test_writing/go/hwutrunner"
	"hwut/support/test_writing/go/pytext"
)

func banner(label string) { fmt.Printf("\n--- %s ---\n", label) }

// out is where 'show' prints.
var out io.Writer = os.Stdout

// show prints the annotated tree, positions included.
func show(node hwucon.Node, indent int) {
	pad := strings.Repeat("    ", indent)
	switch n := node.(type) {
	case *hwucon.ObjectNode:
		fmt.Fprintf(out, "%s{ at %s\n", pad, n.Position)
		for _, entry := range n.EntryList {
			fmt.Fprintf(out, "%s  key '%s' at %s ->\n", pad, entry.Key, entry.KeyPosition)
			show(entry.Node, indent+1)
		}
		fmt.Fprintf(out, "%s}\n", pad)
	case *hwucon.ListNode:
		fmt.Fprintf(out, "%s[ at %s\n", pad, n.Position)
		for _, item := range n.ItemList {
			show(item, indent+1)
		}
		fmt.Fprintf(out, "%s]\n", pad)
	case *hwucon.ScalarNode:
		fmt.Fprintf(out, "%s%s (%s) at %s\n", pad, pytext.Repr(n.Value), pytext.TypeName(n.Value), n.Position)
	}
}

// run parses 'text' and prints tree and faults.
func run(label, text string) {
	banner(label)
	document, faultList := hwucon.Parse(text, "f.hocon", nil)
	show(document, 0)
	for _, fault := range faultList {
		fmt.Printf("FAULT %s\n", fault)
	}
}

func testPositions() {
	text := "hwut {\n    title: \"T\"\n}"
	run("plain: as its own file", text)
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
	document, faultList := hwucon.Parse(text, "f.hocon", reading)
	show(document, 0)
	for _, fault := range faultList {
		fmt.Printf("FAULT %s\n", fault)
	}
	return reading
}

func testSymbolTables() {
	run("the shared text", sharedText)
	for _, nameSet := range [][]string{nil, {"OS.WINDOWS"}} {
		shared, _ := hwucon.Parse(sharedText, "shared.conf", &hwucon.Reading{VariantSet: nameSet})
		table := hwucon.Givens(shared)
		banner("its givens, read for " + joined(nameSet, "no variant"))
		show(table, 0)
		fmt.Printf("variants declared: %s\n", strings.Join(table.Variants, ", "))
		runFor("handed in, with {test, choice}, read for ", usingText, nameSet, table,
			hwucon.SymbolTable(map[string]any{"test": "test-a.py", "choice": "fast"}))
	}
	run("nothing handed in", usingText)
	document, _ := hwucon.Parse("a: 1\n", "f.hocon", nil)
	banner("a text without givens")
	if hwucon.Givens(document) == nil {
		fmt.Println("None")
	}
}

const sourceText = "name: \"probe\"\n" +
	"city: \"K\u00f6ln \U0001F600\"\n" +
	"port = 7\n" +
	"last: [1, 2]\n"

// shown gives what reading 'source' gives: the tree and the faults, as 'run'
// prints them.
func shown(source any) string {
	var held bytes.Buffer
	document, faultList := hwucon.Parse(source, "f.hocon", nil)
	out = &held
	show(document, 0)
	out = os.Stdout
	for _, fault := range faultList {
		fmt.Fprintf(&held, "FAULT %s\n", fault)
	}
	return held.String()
}

// utf16 gives 'text' as UTF-16 of the byte order 'bigF' says, behind its mark.
func utf16(text string, bigF bool) []byte {
	var result []byte
	put := func(unit rune) {
		if bigF {
			result = append(result, byte(unit>>8), byte(unit))
		} else {
			result = append(result, byte(unit), byte(unit>>8))
		}
	}
	put(0xFEFF)
	for _, code := range text {
		if code < 0x10000 {
			put(code)
		} else {
			put(0xD800 + (code-0x10000)>>10)
			put(0xDC00 + (code-0x10000)&0x3FF)
		}
	}
	return result
}

// testSources: one text in eighteen forms reads alike; bytes that are no text
// are one fault.
func testSources() {
	banner("the text, lines ended by LF, a string")
	first := shown(sourceText)
	fmt.Print(first)
	banner("the same text in every form")
	for _, end := range [][2]string{{"LF", "\n"}, {"CR LF", "\r\n"}, {"CR", "\r"}} {
		text := strings.ReplaceAll(sourceText, "\n", end[1])
		formList := []struct {
			name   string
			source any
		}{
			{"a string", text},
			{"UTF-8", []byte(text)},
			{"UTF-8 with mark", append([]byte{0xEF, 0xBB, 0xBF}, text...)},
			{"UTF-16 LE", utf16(text, false)},
			{"UTF-16 BE", utf16(text, true)},
			{"a stream", strings.NewReader(text)},
		}
		for _, form := range formList {
			answer := shown(form.source)
			if answer == first {
				answer = "as the first"
			} else {
				answer = "DIFFERS:\n" + answer
			}
			fmt.Printf("%-6s %-16s %s\n", end[0], form.name, answer)
		}
	}
	banner("bytes that are no text")
	for _, data := range [][]byte{[]byte("a: 1\nb: \"\xff\"\n"), append(utf16("a: 1\nb", false), 0x00, 0xD8, 'c', 0x00)} {
		document, faultList := hwucon.Parse(data, "f.hocon", nil)
		for _, fault := range faultList {
			fmt.Printf("FAULT %s\n", fault)
		}
		fmt.Printf("entries: %d\n", len(document.EntryList))
	}
}

func main() {
	os.Exit(hwutrunner.New(os.Args, "HWUCON parser: access;", map[string]func(){
		"positions": testPositions,

		"symbol-tables":   testSymbolTables,
		"sources":         testSources,
	}).Run())
}
