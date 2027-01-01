// @hwut {
//     title:     "Demo: a shop's stock -- what the directory's hwut.conf arranges"
//     build     { framework: "make", target: "%.exe"
//                 caps { file_size_mb: 256 } }
//     tolerance { stderr_ignored: true }
//     choices {
//         sell   { requirements: ["$p.region.unordered_table", "$p.compare.stderr_ignored", "$p.conf.collision"] }
//         report { requirements: ["$p.conf.output_file", "$p.region.keyed_table_separator", "$p.conf.dependency",
//                              "$p.conf.frame_scripts", "$p.conf.test_scripts", "$p.compare.stderr_ignored"]
//                  output:   ["<stdout>", "stock.csv"] }
//     }
// }
//
// _____________________________________________________________________________
// SUBJECT  the stock of a small shop, kept in two text files in 'TMP/': a
//          delivery comes in, three clerks sell at once, and the stock is
//          reported.
//              stock.txt     'item quantity', one line per item
//              journal.txt   'item change source', one line per movement
// REQUIREMENT  Every movement of the stock is journalled, so that the stock
//              always ADDS UP: opening quantity plus the journal's movements.
//
// 'shop.py' of the Python demonstration, in Go. THE DIRECTORY ARRANGES WHAT NO
// SINGLE TEST CAN -- in 'hwut.conf' beside this file, read it first:
//
//     on_entry        'make -s helpers' -- the programs that are no test --
//                     then 'fixture.exe open': a fresh stock and journal
//     on_before_test  'fixture.exe check before $HWUT_TEST $HWUT_CHOICE',
//     on_after_test   'fixture.exe check after ...': around every test run,
//                     whether the stock adds up, into 'TMP/frame.log'
//     on_exit         'fixture.exe close'
//     apps            'delivery.json' is a test, though it carries no
//                     header; 'execute' runs 'shop.exe deliver delivery.json'
//     collision       'delivery.json' and 'shop.go sell' both read the
//                     stock, change it and write it back. Run at the same
//                     time, one would overwrite what the other wrote. The
//                     clerks' mutex holds within one process and does not
//                     help here: NOTHING BUT 'collision' keeps the two
//                     apart. hwut never runs them at once.
//     dependency      'shop.go report' runs after both, whatever their
//                     verdict: it reports what they left.
//
// STDERR  Every movement of the stock is logged on stderr, as a server would;
// the header says 'stderr_ignored: true'.
//
// CHOICES
//
// sell     three clerks sell at once, each in a goroutine of its own; a mutex
//          lets one at a time at the stock: '##! table unordered sep={;}',
//          rows of 'item;qty'.
// report   the stock, as '##! table key=0 sep={;}', and the same rows written
//          to 'stock.csv' ('output'); then the frame log of the shop's tests.
// deliver  (no choice -- 'execute' of 'delivery.json' calls it) books a
//          delivery note: every line on the stock and into the journal.
// _____________________________________________________________________________

package main

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
	"sync"
)

// What each clerk sells, one item per sale.
var clerkList = []struct {
	name     string
	itemList []string
}{
	{"anna", []string{"apple", "apple", "pear"}},
	{"ben", []string{"apple", "plum"}},
	{"chloe", []string{"apple"}},
}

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

// RETURN: map, the quantity of every item in stock. Exits 1 where there is no
// stock: 'on_entry' writes it.
func stockRead() map[string]int {
	data, err := os.ReadFile(stockPath)
	if err != nil {
		fmt.Fprintf(os.Stderr, "shop.go: no %s -- 'on_entry' writes it; by hand: 'hwut.execute fixture open'\n", stockPath)
		os.Exit(1)
	}
	stock := map[string]int{}
	word := strings.Fields(string(data))
	for i := 0; i+1 < len(word); i += 2 {
		stock[word[i]], _ = strconv.Atoi(word[i+1])
	}
	return stock
}

// RETURN: []string, the items of 'stock', sorted by name.
func itemList(stock map[string]int) []string {
	var list []string
	for item := range stock {
		list = append(list, item)
	}
	sort.Strings(list)
	return list
}

// RETURN: nil, the stock of 'item' is changed by 'delta', the movement
//
//	     journalled as from 'source' and logged on stderr;
//	error, else -- the shop has no such item and nothing is changed, or
//	     a file cannot be written.
//
// READ, CHANGE, WRITE BACK: who calls it sees to it that nobody else does so
// meanwhile -- the clerks by their mutex, two test runs by 'collision'.
func move(item string, delta int, source string) error {
	stock := stockRead()
	if _, ok := stock[item]; !ok {
		return fmt.Errorf("the shop has no '%s'", item)
	}
	stock[item] += delta
	var text strings.Builder
	for _, name := range itemList(stock) {
		fmt.Fprintf(&text, "%s %d\n", name, stock[name])
	}
	if err := os.WriteFile(stockPath, []byte(text.String()), 0o644); err != nil {
		return err
	}
	journal, err := os.OpenFile(journalPath, os.O_APPEND|os.O_WRONLY, 0o644)
	if err != nil {
		return err
	}
	defer journal.Close()
	fmt.Fprintf(os.Stderr, "moved: %s %+d %s\n", item, delta, source)
	_, err = fmt.Fprintf(journal, "%s %+d %s\n", item, delta, source)
	return err
}

// RETURN: nothing. Books the delivery note in 'path' and prints it.
func deliver(path string) {
	var note struct {
		Note     string `json:"note"`
		Supplier string `json:"supplier"`
		Lines    []struct {
			Item string `json:"item"`
			Qty  int    `json:"qty"`
		} `json:"lines"`
	}
	data, err := os.ReadFile(path)
	if err == nil {
		err = json.Unmarshal(data, &note)
	}
	if err != nil {
		fmt.Fprintf(os.Stderr, "shop.go: %s\n", err)
		os.Exit(1)
	}
	for _, line := range note.Lines {
		if err := move(line.Item, line.Qty, note.Note); err != nil {
			fmt.Fprintf(os.Stderr, "shop.go: %s\n", err)
			os.Exit(1)
		}
	}
	fmt.Printf("delivery note %s from %s:\n", note.Note, note.Supplier)
	for _, line := range note.Lines {
		fmt.Printf("    %-6s +%d\n", line.Item, line.Qty)
	}
}

// RETURN: nothing. Three clerks sell at once; prints every sale.
func sell() {
	var lock sync.Mutex
	var group sync.WaitGroup
	var saleList, errorList []string
	stockRead() // exits here where there is no shop
	for _, clerk := range clerkList {
		group.Add(1)
		go func(name string, itemList []string) {
			defer group.Done()
			for _, item := range itemList {
				lock.Lock()
				if err := move(item, -1, name); err != nil {
					errorList = append(errorList, name+": "+err.Error())
				} else {
					saleList = append(saleList, item+";1")
				}
				lock.Unlock()
			}
		}(clerk.name, clerk.itemList)
	}
	group.Wait()
	if len(errorList) != 0 {
		fmt.Fprintf(os.Stderr, "shop.go: a sale failed -- %s\n", strings.Join(errorList, "; "))
		os.Exit(1)
	}
	fmt.Println("sales, item;qty -- in the order the clerks booked them:")
	fmt.Println("##! table unordered sep={;}")
	for _, row := range saleList {
		fmt.Println(row)
	}
	fmt.Println("####")
}

// RETURN: nothing. Prints the stock and the frame log; writes 'stock.csv'.
func report() {
	stock := stockRead()
	rowList := itemList(stock)
	var csv strings.Builder
	csv.WriteString("item;qty\n")
	for _, item := range rowList {
		fmt.Fprintf(&csv, "%s;%d\n", item, stock[item])
	}
	if err := os.WriteFile(filepath.Join(here(), "stock.csv"), []byte(csv.String()), 0o644); err != nil {
		fmt.Fprintf(os.Stderr, "shop.go: %s\n", err)
		os.Exit(1)
	}
	fmt.Println("stock, item;qty (also written to stock.csv):")
	fmt.Println("##! table key=0 sep={;}")
	sort.SliceStable(rowList, func(i, j int) bool { return stock[rowList[i]] < stock[rowList[j]] })
	for _, item := range rowList {
		fmt.Printf("%s;%d\n", item, stock[item])
	}
	fmt.Println("####")
	data, err := os.ReadFile(logPath)
	if err != nil {
		fmt.Fprintf(os.Stderr, "shop.go: %s\n", err)
		os.Exit(1)
	}
	var lineList []string
	for _, line := range strings.Split(strings.TrimRight(string(data), "\n"), "\n") {
		lineList = append(lineList, strings.TrimRight(line, " \t"))
	}
	fmt.Println("the frame, around the delivery and the sale:")
	fmt.Println("##! potpourri")
	for _, line := range lineList {
		if !strings.Contains(line, "shop.go report") {
			fmt.Println(line)
		}
	}
	fmt.Println("####")
	for _, line := range lineList {
		if strings.Contains(line, "shop.go report") {
			fmt.Println(line)
		}
	}
}

// RETURN: nothing; the command named is done and '<hwut-end>' printed --
// else the choices are named and the exit status is 1.
func main() {
	command := ""
	if len(os.Args) > 1 {
		command = os.Args[1]
	}
	switch {
	case command == "deliver" && len(os.Args) > 2:
		deliver(os.Args[2])
	case command == "sell":
		sell()
	case command == "report":
		report()
	default:
		fmt.Println("choices: sell, report")
		os.Exit(1)
	}
	fmt.Println("<hwut-end>")
}
