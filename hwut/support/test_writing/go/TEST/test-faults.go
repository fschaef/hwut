// @hwut {
//     title:      "HWUCON parser: faults"
//     build      { framework: "make", target: "%.exe"
//                  caps { file_size_mb: 256 } }
//     choices {
//          faults    { requirements: ["test_writing_support.go.hwucon_faults"] }
//          fuzz      { requirements: ["test_writing_support.go.hwucon_faults"] }
//          room      { requirements: ["test_writing_support.go.hwucon_faults"] }
//          refused   { requirements: ["test_writing_support.go.hwucon_faults"] }
//          unclosed  { requirements: ["test_writing_support.go.hwucon_faults"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// PURPOSE: The Go port of 'python/TEST/test-faults.py', choice for choice,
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

func testRefused() {
	run("refused, each by name",
		"include \"other.conf\"\n"+
			"\"include\": \"a.conf\"\n"+
			"a: ${outside.value}\n"+
			"b += appended\n"+
			"d: survives\n")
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
const FUZZ_BOUND = 60 * time.Second // no parse comes near it: it only ends one that never would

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
		_, faultList := hwucon.Parse(text, "f.hocon", nil)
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

// testRoom: the room for faults is the caller's to give: with none given
// every fault is collected; with N the reading stops at the N-th, and there
// is no document.
func testRoom() {
	text := "a: 1\n" + "b = 2\n" + "c: yes\n" + "d: [1, ${x}]\n" + "e: 5\n"
	for _, room := range []int{0, 1, 2, 3, 9} {
		if room == 0 {
			banner("room for every fault")
		} else {
			banner(fmt.Sprintf("room for %d", room))
		}
		document, faultList := hwucon.Parse(text, "f.hocon", &hwucon.Reading{FaultMax: room})
		for _, fault := range faultList {
			fmt.Printf("FAULT %s\n", fault)
		}
		fmt.Printf("entries: %d\n", len(document.EntryList))
	}
}

func main() {
	os.Exit(hwutrunner.New(os.Args, "HWUCON parser: faults;", map[string]func(){
		"refused":   testRefused,
		"unclosed":  testUnclosed,
		"fuzz":      testFuzz,
		"faults":    testFaults,
		"room":      testRoom,

	}).Run())
}
