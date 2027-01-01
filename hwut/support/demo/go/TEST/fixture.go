// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// THE SHOP'S FIXTURE -- no test, a helper the directory's 'hwut.conf' calls;
// 'fixture.py' of the Python demonstration, in Go ('make fixture.exe').
//
//     fixture.exe open           a fresh 'TMP/stock.txt', stocked as below,
//                                an empty 'TMP/journal.txt' and an empty
//                                'TMP/frame.log' ('on_entry', and
//                                'hwut.execute fixture open')
//     fixture.exe close          the three removed ('on_exit')
//     fixture.exe check <when> <app> [<choice>]
//                                 'when' is 'before' or 'after': whether the
//                                 stock adds up around the test run '<app>
//                                 <choice>', appended to 'TMP/frame.log'
//                                 ('on_before_test', 'on_after_test')
//
// 'hwut.conf' passes '<app>' and '<choice>' as '$HWUT_TEST $HWUT_CHOICE',
// which hwut sets for the run the check stands around; a test without
// choices has none. 'check' concerns the shop's tests alone. The stock ADDS
// UP where every item's quantity is its opening quantity plus every movement
// of the journal. 'check' needs no lock:
// hwut runs it inside the test run it stands around, and 'collision'
// keeps the shop's two writers apart.
// _____________________________________________________________________________

package main

import (
	"fmt"
	"os"
	"path/filepath"
	"strconv"
	"strings"
)

var openingList = []struct {
	item string
	qty  int
}{{"apple", 10}, {"pear", 5}, {"plum", 5}}

var shopTestSet = map[string]bool{"delivery.json": true, "shop.go": true}

// RETURN: string, the directory the executable stands in -- this test's.
func here() string {
	path, err := os.Executable()
	if err != nil {
		return "."
	}
	return filepath.Dir(path)
}

var (
	stockPath   = filepath.Join(here(), "TMP", "stock.txt")   // 'item quantity'
	journalPath = filepath.Join(here(), "TMP", "journal.txt") // 'item change source'
	logPath     = filepath.Join(here(), "TMP", "frame.log")
)

// RETURN: nothing. Writes the opening stock, an empty journal and an empty log;
// where one of them cannot be written, the program ends with status 1 and the
// reason on stderr.
func openShop() {
	var stock strings.Builder
	for _, entry := range openingList {
		fmt.Fprintf(&stock, "%s %d\n", entry.item, entry.qty)
	}
	os.MkdirAll(filepath.Dir(stockPath), 0o755)
	for _, file := range []struct{ path, text string }{{stockPath, stock.String()}, {journalPath, ""}, {logPath, ""}} {
		if err := os.WriteFile(file.path, []byte(file.text), 0o644); err != nil {
			fmt.Fprintf(os.Stderr, "fixture.go: %s\n", err)
			os.Exit(1)
		}
	}
}

// RETURN: nothing. Removes stock, journal and log.
func closeShop() {
	for _, path := range []string{stockPath, journalPath, logPath} {
		os.Remove(path)
	}
}

// RETURN: map, per item the sum of the second words of its lines in the file
// 'path'; empty where the file cannot be read.
func summed(path string) map[string]int {
	sum := map[string]int{}
	data, _ := os.ReadFile(path)
	for _, line := range strings.Split(string(data), "\n") {
		if word := strings.Fields(line); len(word) >= 2 {
			n, _ := strconv.Atoi(word[1])
			sum[word[0]] += n
		}
	}
	return sum
}

// RETURN: true, if every item's stock is its opening quantity plus its
//
//	      journal's movements;
//	false, else.
func addsUp() bool {
	stock, journal := summed(stockPath), summed(journalPath)
	for _, entry := range openingList {
		if stock[entry.item] != entry.qty+journal[entry.item] {
			return false
		}
	}
	return true
}

// RETURN: nothing. Appends one line to the log for a shop test run.
func check(when, test, choice string) {
	if !shopTestSet[test] {
		return
	}
	run := strings.TrimSpace(test + " " + choice)
	verdict := "STOCK BROKEN"
	if addsUp() {
		verdict = "stock adds up"
	}
	fh, err := os.OpenFile(logPath, os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o644)
	if err != nil {
		fmt.Fprintf(os.Stderr, "fixture.go: %s\n", err)
		os.Exit(1)
	}
	defer fh.Close()
	fmt.Fprintf(fh, "%-6s %-15s %s\n", when, run, verdict)
}

// RETURN: nothing; the command named is done -- else the usage is said on
// stderr and the exit status is 2.
func main() {
	argList := append(os.Args[1:], "", "", "", "")
	switch {
	case argList[0] == "open":
		openShop()
	case argList[0] == "close":
		closeShop()
	case argList[0] == "check" && len(os.Args) >= 4:
		check(argList[1], argList[2], argList[3])
	default:
		fmt.Fprintln(os.Stderr, "usage: fixture.exe open | close | check before|after <app> <choice>")
		os.Exit(2)
	}
}
