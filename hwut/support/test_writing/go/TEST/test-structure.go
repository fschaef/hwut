// @hwut {
//     title:      "HWUCON parser: structure"
//     build      { framework: "make", target: "%.exe"
//                  caps { file_size_mb: 256 } }
//     choices {
//          comments  { requirements: ["test_writing_support.go.hwucon_structure"] }
//          named     { requirements: ["test_writing_support.go.hwucon_structure"] }
//          binding   { requirements: ["test_writing_support.go.hwucon_structure"] }
//          blanks    { requirements: ["test_writing_support.go.hwucon_structure"] }
//          paths     { requirements: ["test_writing_support.go.hwucon_structure"] }
//          oneline   { requirements: ["test_writing_support.go.hwucon_structure"] }
//          structure { requirements: ["test_writing_support.go.hwucon_structure"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// PURPOSE: The Go port of 'python/TEST/test-structure.py', choice for choice,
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
func run(label, text string) {
	banner(label)
	document, faultList := hwucon.Parse(text, "f.hocon", nil)
	show(document, 0)
	for _, fault := range faultList {
		fmt.Printf("FAULT %s\n", fault)
	}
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
	// NESTING AS DEEP AS MEMORY ALLOWS: the two texts are made by a loop, as the reference makes them (spec/67 S-5). One level a line.
	times := func(part string, n int) string {
		all := ""
		for i := 0; i < n; i++ {
			all += part
		}
		return all
	}
	const deepN = 1000
	run("1000 nested objects and lists, 1000 brackets",
		"given {\n"+times("o {\n", deepN)+times("}\n", deepN)+"}\n"+
			"given {\nl: "+times("[\n", deepN)+times("]\n", deepN)+"}\n"+
			"given {\nm: [\n"+times("{ m: [\n", deepN)+"1\n"+times("] }\n", deepN)+"]\n}\n"+
			"e: !{ "+times("(", deepN)+"1"+times(")", deepN)+" }\n"+
			"f: !{ "+times("-", deepN)+"1 }\n")
	run("a fault 1000 levels deep: one fault, the rest read",
		"given {\n"+times("o {\n", deepN)+"x: yes\n"+times("}\n", deepN)+"}\n"+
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

func main() {
	os.Exit(hwutrunner.New(os.Args, "HWUCON parser: structure;", map[string]func(){
		"structure": testStructure,
		"oneline":   testOneline,
		"comments":  testComments,
		"named":     testNamed,
		"binding":   testBinding,
		"blanks":    testBlanks,
		"paths":     testPaths,

	}).Run())
}
