// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// Package hwucon parses HWUCON of the specification language
// into the ANNOTATED TREE -- the port of 'python/hwucon.py'
// (README-hwucon.txt): every key, every value and every block carries
// its file-relative position.
//
//	document, faultList := hwucon.Parse("a: 1\nb: \"x\"\n", "f.hocon", nil)
//	entry := document.Get("a")          // entry.Node.(*hwucon.ScalarNode).Value == int64(1)
//
// VARIANTS AND SYMBOL TABLES (README of 'hwut/hwucon/', sections 5 and 16):
//
//	reading := &hwucon.Reading{VariantSet: []string{"OS.WINDOWS"},
//	    Given: []*hwucon.ObjectNode{hwucon.Givens(other)}}
//	document, faultList := hwucon.Parse(text, "f.hocon", reading)
//
// 'Parse' READS A TEXT, BYTES OR A STREAM (README H-67), as Go's own
// 'go/parser' takes its source: a string as it stands; a '[]byte' or an
// 'io.Reader' as the bytes of a text file -- UTF-8, with or without its
// mark, or UTF-16 behind its mark; a line ends by LF, CR LF or CR. NOTHING IS
// REFUSED BUT BY A FAULT: bytes that are no text are one fault (H-84); a
// reading that cannot be is one of the kind READING, at no place. Then, and
// where the room for faults is full, the document is empty.
//
// THE LANGUAGE, HWUCON ('hwut/hwucon/'): nested objects, lists, numbers
// (every radix, '_' between digits), 'true'/'false', 'null', '#' and '//'
// comments, ':' before a value (or a brace directly after a key), ',' or the
// line's end between two entries. A bare key is HOCON's unquoted text and a
// dot in it a path; a key in quotes is one key. A
// STRING VALUE IS WRITTEN IN DOUBLE QUOTES; a text of several lines in
// triple quotes. Refused by name: 'include', '${...}', '+='.
//
// The parser accumulates faults and recovers at the next line; it never
// fails otherwise. The tree, the faults and their words are Python's.
//
// WHERE GO DIFFERS FROM PYTHON:
//
//	a value             'ScalarNode.Value' is nil (None), bool, int64 --
//	                    every integer is 64-bit signed (intend/61) --
//	                    float64 or string
//	a column            counts CHARACTERS (runes), as Python's str does
//	Python's '\s'       is Unicode's white space: 'isSpace'
//
// _____________________________________________________________________________
package hwucon

import (
	"fmt"
	"io"
	"math"
	"math/big"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"unicode"
	"unicode/utf8"
)

// EParseFault is the kind of a fault.
type EParseFault int

const (
	SYNTAX  EParseFault = iota + 1 // the text does not parse
	REFUSED                        // a construct that does not exist here, by name
	READING                        // what the text was to be read for cannot be; at no place
)

// String
//
// RETURN: string, the kind's name -- 'SYNTAX', 'REFUSED' or 'READING'.
func (self EParseFault) String() string {
	switch self {
	case REFUSED:
		return "REFUSED"
	case READING:
		return "READING"
	}
	return "SYNTAX"
}

// Position is one place in one file; 1-based, as an editor counts.
type Position struct {
	Line   int
	Column int
}

// String
//
// RETURN: string, 'line:column'.
func (self Position) String() string { return fmt.Sprintf("%d:%d", self.Line, self.Column) }

// ParseFault is one fault of the parse, where it stands and what it is.
type ParseFault struct {
	Kind     EParseFault
	File     string
	Position Position
	Message  string
}

// String
//
// RETURN: string, 'file:line:column: KIND: message'; 'file: READING:
// message' for a reading that cannot be -- it stands at no place.
func (self ParseFault) String() string {
	if self.Kind == READING {
		return fmt.Sprintf("%s: %s: %s", self.File, self.Kind, self.Message)
	}
	return fmt.Sprintf("%s:%s: %s: %s", self.File, self.Position, self.Kind, self.Message)
}

// sourceLine is one line as the parser reads it, tied to where it stands in
// the text; 'ColumnOffset' counts what was removed before 'Text' begins.
type sourceLine struct {
	Text         string
	Line         int
	ColumnOffset int
}

// Node is a ScalarNode, a ListNode or an ObjectNode.
type Node interface {
	NodePosition() Position
}

// ScalarNode is one scalar value: nil, bool, int64, float64 or string.
type ScalarNode struct {
	Value    any
	Position Position
}

// ListNode is one list of nodes.
type ListNode struct {
	ItemList []Node
	Position Position
}

// Entry is one key with its value inside an object.
type Entry struct {
	Key         string
	KeyPosition Position
	Node        Node
}

// ObjectNode is one object: ordered entries, duplicate keys refused at parse.
type ObjectNode struct {
	Position  Position
	EntryList []*Entry
	// private is the object of its 'given { }' block (intend/61 o-7):
	// keys that templates and expressions name, no entries; nil, none.
	private *ObjectNode
	// Variants are the variants declared -- "OS", "OS.WINDOWS" -- in the order
	// declared: the document's and a symbol table's alone; nil, none.
	Variants []string
}

// Reading is WHAT A TEXT IS READ FOR (README sections 5 and 16): 'VariantSet'
// names the variants, without '@', at most one per namespace; 'Given' HANDS IN
// SYMBOL TABLES -- of 'Givens' or of 'SymbolTable' --, the first looked at
// first. 'ParseFor' fills in 'Triggered', the variants whose section applied,
// and 'Seen', every variant the text holds a section for, both sorted.
//
// 'FaultMax' IS THE ROOM FOR FAULTS: 0, every fault is collected; N, the
// reading stops at the N-th fault, and the document is empty.
type Reading struct {
	VariantSet []string
	Given      []*ObjectNode
	Triggered  []string
	Seen       []string
	FaultMax   int
}

// NodePosition
//
// RETURN: Position, where the scalar begins.
func (self *ScalarNode) NodePosition() Position { return self.Position }

// NodePosition
//
// RETURN: Position, where the list's '[' stands.
func (self *ListNode) NodePosition() Position { return self.Position }

// NodePosition
//
// RETURN: Position, where the object begins.
func (self *ObjectNode) NodePosition() Position { return self.Position }

// Get
//
// RETURN: *Entry, the entry named 'key'; nil, where there is no such entry.
func (self *ObjectNode) Get(key string) *Entry {
	for _, entry := range self.EntryList {
		if entry.Key == key {
			return entry
		}
	}
	return nil
}

// Keys
//
// RETURN: []string, the keys in written order.
func (self *ObjectNode) Keys() []string {
	result := make([]string, len(self.EntryList))
	for i, entry := range self.EntryList {
		result[i] = entry.Key
	}
	return result
}

// notAToken is returned where a bare token is none of a boolean, a number
// or a spelling of nothing: an unquoted string. It is a value of its own.
type notATokenType struct{}

var notAToken = notATokenType{}

// String
//
// RETURN: string, how the marker prints where a value carries it.
func (notATokenType) String() string { return "<object object>" }

var boolDb = map[string]bool{"true": true, "false": false}

// retiredDb holds the WORDS THAT ARE NO VALUE ANY MORE (intend/61 o-10, ruled
// 2026-12-19): 'yes' and 'no' -- the Norway problem -- and the other
// spellings of nothing, each with its remedy.
var retiredDb = map[string]string{"yes": "true", "no": "false", "nil": "null", "none": "null", "nihil": "null"}

// keyStop: A BARE KEY FOLLOWS HOCON'S UNQUOTED TEXT (intend/61 o-10): none of
// these characters, no '//', no line end; a blank INSIDE it is part of the key.
const keyStop = "$\"{}[]:=,+#`^?!@*&\\"

// THE SPELLING OF NOTHING: a key bound to 'null' carries the NULL value.
var nullSet = map[string]bool{"null": true}

var decimalRe = regexp.MustCompile(`^[-+]?(?:[0-9](?:_?[0-9])*(?:\.(?:[0-9](?:_?[0-9])*)?)?|\.[0-9](?:_?[0-9])*)(?:[eE][-+]?[0-9](?:_?[0-9])*)?$`)

var radixDb = map[string]int{"0x": 16, "0X": 16, "0b": 2, "0B": 2, "0o": 8, "0O": 8}
var radixDigitDb = map[int]string{16: "0123456789abcdefABCDEF", 2: "01", 8: "01234567"}

var romanRe = regexp.MustCompile(`^M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$`)
var romanValueDb = map[rune]int{'I': 1, 'V': 5, 'X': 10, 'L': 50, 'C': 100, 'D': 500, 'M': 1000}

var escapeDb = map[rune]rune{'n': '\n', 't': '\t', '"': '"', '\\': '\\'}

// ------------------------------------------------------------------ cursor

// endRune is what 'peek' answers beyond the last line -- Python's ”.
const endRune rune = -1

// cursor walks a list of source lines character by character; every
// position it reports is file-relative through the lines' offsets.
type cursor struct {
	lineList []sourceLine
	lineN    int
	iLine    int
	iCol     int
	text     []rune // the current line's characters
	stoppedF bool   // the room for faults is full: the text has ended
}

// stop
//
// RETURN: nothing; the cursor stands behind the last line, for good.
func (self *cursor) stop() {
	self.stoppedF, self.iLine, self.iCol, self.text = true, self.lineN, 0, nil
}

// newCursor
//
// RETURN: *cursor, at the first character of 'lineList'.
func newCursor(lineList []sourceLine) *cursor {
	self := &cursor{lineList: lineList, lineN: len(lineList)}
	if len(lineList) != 0 {
		self.text = []rune(lineList[0].Text)
	}
	return self
}

// atEnd
//
// RETURN: bool, true where no character remains.
func (self *cursor) atEnd() bool { return self.iLine >= self.lineN }

// peek
//
// RETURN: rune, the character 'ahead' places from here on this line; '\n'
// at this line's end; endRune beyond the last line.
func (self *cursor) peek(ahead int) rune {
	if self.iLine >= self.lineN {
		return endRune
	}
	if i := self.iCol + ahead; i < len(self.text) {
		return self.text[i]
	}
	return '\n'
}

// peekText
//
// RETURN: string, 'peek(0)' stripped as Python's 'str.strip' strips -- ”
// at a line's end and beyond the last line.
func (self *cursor) peekText() string {
	c := self.peek(0)
	if c == endRune {
		return ""
	}
	return strings.TrimFunc(string(c), isSpace)
}

// isSpace
//
// RETURN: bool, true where 'r' is white space as Python's 'str.isspace' and
// the regular expression '\s' see it -- Go's 'unicode.IsSpace' and the
// separators 0x1c..0x1f. (The parser takes nothing of hwut's support.)
func isSpace(r rune) bool { return unicode.IsSpace(r) || (r >= 0x1c && r <= 0x1f) }

// skip
//
// RETURN: nothing; 'n' characters WITHIN the current line are stepped over.
func (self *cursor) skip(n int) { self.iCol += n }

// skipUnquoted
//
// RETURN: nothing. Steps over the rest of a bare value that is no value --
// to the ',', the closer, the comment or the line's end that ends what
// HOCON would read as ONE unquoted string: 'a: xx 1' and the item '[1 zz]'
// say one fault, not two (2026-12-20).
func (self *cursor) skipUnquoted() {
	text, n := self.text, len(self.text)
	k, depth := self.iCol, 0
loop:
	for k < n {
		ch := text[k]
		switch {
		case ch == '"':
			for k++; k < n && text[k] != '"'; {
				if text[k] == '\\' {
					k += 2
				} else {
					k++
				}
			}
			k++
			continue
		case ch == '#' || (ch == '/' && k+1 < n && text[k+1] == '/'):
			break loop
		case ch == '{' || ch == '[':
			depth++
		case ch == '}' || ch == ']':
			if depth == 0 {
				break loop
			}
			depth--
		case ch == ',' && depth == 0:
			break loop
		}
		k++
	}
	if k > n {
		k = n
	}
	self.iCol = k
}

// skipEntry
//
// RETURN: nothing. Steps over what is left of a faulty entry or value: to
// the beginning of the next line -- or, where it stands on this line, to the
// closer of 'closerSet' that closes what was open before the fault, outside
// a string. A fault in 'a { c++: 1 }' so leaves the brace to its object
// (reported 2026-12-20). An entry stops at '}' alone, which a body always
// takes; a value at ']' too, which its list takes.
func (self *cursor) skipEntry(closerSet string) {
	text, n := self.text, len(self.text)
	k, depth := self.iCol, 0
	for k < n {
		ch := text[k]
		if ch == '"' {
			for k++; k < n && text[k] != '"'; {
				if text[k] == '\\' {
					k += 2
				} else {
					k++
				}
			}
			k++
			continue
		}
		if ch == '#' || (ch == '/' && k+1 < n && text[k+1] == '/') {
			break
		}
		if ch == '{' || ch == '[' {
			depth++
		} else if ch == '}' || ch == ']' {
			if depth == 0 && strings.ContainsRune(closerSet, ch) {
				self.iCol = k
				return
			}
			depth--
		}
		k++
	}
	self.skipLine()
}

// skipLine
//
// RETURN: nothing; the cursor stands at the beginning of the next line.
func (self *cursor) skipLine() {
	if self.stoppedF {
		return
	}
	self.iLine++
	self.iCol = 0
	self.text = nil
	if self.iLine < self.lineN {
		self.text = []rune(self.lineList[self.iLine].Text)
	}
}

// position
//
// RETURN: Position, file-relative, of the character at the cursor -- beyond
// the last line, one past that line's end; (1, 1) for no line at all.
func (self *cursor) position() Position {
	if self.iLine >= self.lineN {
		if self.lineN == 0 {
			return Position{1, 1}
		}
		last := self.lineList[self.lineN-1]
		return Position{last.Line, last.ColumnOffset + len([]rune(last.Text)) + 1}
	}
	line := self.lineList[self.iLine]
	return Position{line.Line, line.ColumnOffset + self.iCol + 1}
}

// foreignRangeList: A CHARACTER THAT LOOKS LIKE A BLANK, OR LIKE NOTHING, IS
// NONE OF THEM (README H-83, ruled 2026-12-22): it ends a token and is a fault
// where it stands. One fixed list, the same in every parser, never
// 'unicode.IsSpace'.
var foreignRangeList = [][2]rune{
	{0x0001, 0x0008}, {0x000B, 0x000C}, {0x000E, 0x001F}, {0x007F, 0x00A0},
	{0x00AD, 0x00AD}, {0x061C, 0x061C}, {0x1680, 0x1680}, {0x2000, 0x200B},
	{0x200E, 0x200F}, {0x2028, 0x202F}, {0x205F, 0x2060}, {0x2066, 0x2069},
	{0x3000, 0x3000}, {0xFEFF, 0xFEFF},
}

// foreignF
//
// RETURN: bool, the character at 'i' of 'text' is foreign: no blank, though it
// looks like one or like nothing.
func foreignF(text []rune, i int) bool {
	if i >= len(text) {
		return false
	}
	for _, r := range foreignRangeList {
		if text[i] >= r[0] && text[i] <= r[1] {
			return true
		}
	}
	return false
}

// foreignText
//
// RETURN: string, the fault's message for the foreign character 'c'.
func foreignText(c rune) string {
	return fmt.Sprintf("U+%04X cannot stand outside quotes and comments: a blank is a space or a tab", c)
}

// gapEnd
//
// RETURN: int, the index of the first character at or after 'i' that is neither
// a blank nor foreign.
func gapEnd(text []rune, i int) int {
	for i < len(text) && (text[i] == ' ' || text[i] == '\t' || foreignF(text, i)) {
		i++
	}
	return i
}

// foreignIndex
//
// RETURN: int, the index of the first foreign character in [i, end) that stands
// in no double quotes; -1, none.
func foreignIndex(text []rune, i, end int) int {
	for ; i < end; i++ {
		if foreignF(text, i) {
			return i
		}
		if text[i] != '"' {
			continue
		}
		for i++; i < end && text[i] != '"'; i++ {
			if text[i] == '\\' {
				i++
			}
		}
	}
	return -1
}

// sayForeign
//
// RETURN: nothing; the foreign character at index 'i' of the line is a fault at
// its own place -- where the entry being read has named none on this line yet
// (README H-83).
func (self *parser) sayForeign(c *cursor, i int) {
	if self.foreignLine == c.iLine+1 {
		return
	}
	if self.mute == 0 {
		self.foreignLine = c.iLine + 1
	}
	line := c.lineList[c.iLine]
	self.fault(SYNTAX, Position{line.Line, line.ColumnOffset + i + 1}, foreignText(c.text[i]))
}

// stepForeign
//
// RETURN: bool, a foreign character stood at the cursor, blanks before it passed
// over: it is named, and the cursor stands behind it, further ones and the
// blanks among them. Where none did, the cursor stays.
func (self *parser) stepForeign(c *cursor) bool {
	if c.atEnd() {
		return false
	}
	k := blankEnd(c.text, c.iCol)
	if !foreignF(c.text, k) {
		return false
	}
	self.sayForeign(c, k)
	c.iCol = gapEnd(c.text, k)
	return true
}

// tokenAt
//
// RETURN: []rune, the TOKEN beginning at 'i' of 'text' -- a key, or a bare
// value: the run up to the first blank or character that binds, opens,
// closes or separates ('{}[]=,:"#'); empty where one stands at 'i'. A
// BLANK IS ' ' OR TAB, as the grammar says (python hwucon, 2026-12-20).
func tokenAt(text []rune, i int) []rune {
	j := i
	for j < len(text) && text[j] != ' ' && text[j] != '\t' && !strings.ContainsRune(`{}[]=,:"#`, text[j]) && !foreignF(text, j) {
		j++
	}
	if i > len(text) {
		return nil
	}
	return text[i:j]
}

// bareKey
//
// RETURN: []rune, the bare key that begins at 'i' -- HOCON's unquoted text:
// up to the first character of keyStop, a foreign one, a '//' or the line's end, blanks at
// its end dropped; empty where none begins there.
func bareKey(text []rune, i int) []rune {
	if i > len(text) {
		return nil
	}
	k := i
	for k < len(text) && !strings.ContainsRune(keyStop, text[k]) && !foreignF(text, k) && !hasPrefixAt(text, k, "//") {
		k++
	}
	for k > i && (text[k-1] == ' ' || text[k-1] == '\t') {
		k--
	}
	return text[i:k]
}

// blankEnd
//
// RETURN: int, the index of the first character at or after 'i' of 'text'
// that is no blank (' ', '\t').
func blankEnd(text []rune, i int) int {
	for i < len(text) && (text[i] == ' ' || text[i] == '\t') {
		i++
	}
	return i
}

// hasPrefixAt
//
// RETURN: bool, true where 'text' holds 'prefix' from index 'i' on.
func hasPrefixAt(text []rune, i int, prefix string) bool {
	for k, c := range []rune(prefix) {
		if i+k >= len(text) || text[i+k] != c {
			return false
		}
	}
	return true
}

// ------------------------------------------------------------------- parse

// scopeLink is one of THE OBJECTS AROUND A PLACE, innermost first: where a name
// of '$"..."', '!{ ... }' or '~[ ... ]' is looked up (intend/61), then the
// symbol tables handed in ('handedF'). With 'selfF' it is no object: the entry
// of a section read for 'key' -- '{key}' names its general value 'general';
// nil, none stands above.
type scopeLink struct {
	object  *ObjectNode
	outer   *scopeLink
	handedF bool
	selfF   bool
	key     string
	general Node
}

// place is a place of the text to come back to.
type place struct{ iLine, iCol int }

// around is one of THE SECTIONS AROUND A PLACE: its variant, whether it applies
// -- it does where all around it apply -- and how many stand around and with it.
type around struct {
	outer   *around
	word    string
	applies bool
	depth   int
}

// pick is where the entry of a section that applies stands: its place, the path
// of the section's body, how deep it is, the sections around it.
type pick struct {
	begin    place
	bodyPath int
	depth    float64
	context  *around
	cell     *tableCell // the cell it is, where it is one
}

// tableCell says THE ENTRY READ IS A CELL OF A FOLDED TABLE: its key stands in
// the table's head, 'key', written in quotes or not. All else about it is an
// entry's affair, a variant that adapts it included (README H-86).
type tableCell struct {
	key     string
	quotedF bool
}

// tableRows says THE ENTRIES READ ARE THE ROWS OF A FOLDED TABLE: 'cellList'
// holds a cell per column, nil for a column whose name is a fault; 'faultF',
// the head holds one: no row is held to its count. 'listF', the rows stand in
// a list, without names. 'rowSet', the path of each row read.
type tableRows struct {
	cellList []*tableCell
	faultF   bool
	listF    bool
	rowSet   map[int]bool
}

// pathName is a member's name below an object's path; it begins with what it
// is: 'k' a key, 'i' a list's index, 'g' the 'given' block, '@' a section.
type pathName struct {
	path int
	name string
}

// variation is what a parse for the variants 'nameSet' knows: for every member
// that a section applying states a value of, the entry of the deepest -- found
// in the first reading, standing in the second ('applyF').
type variation struct {
	nameSet map[string]bool
	applyF  bool
	pickDb  map[int]*pick
	applied map[int]bool
}

// owner is the object whose sections stand at a place, and its path; the object
// is nil for an object in a section.
type owner struct {
	object *ObjectNode
	path   int
}

// section is a section being read -- or an object inside one, which adapts the
// members of the general object of its name. 'recordF': it applies, and its
// entries are picked.
type section struct {
	ownerPath int
	body      *ObjectNode
	bodyPath  int
	depth     float64
	context   *around
	recordF   bool
}

// level holds THE SECTIONS OF ONE LEVEL: the first of them, and every one
// (README H-71).
type level struct {
	first     string
	sectionDb map[string]levelSection
}
type levelSection struct {
	begin place
	path  int
	base  string
}

func newLevel() *level { return &level{sectionDb: map[string]levelSection{}} }

// pending is a key a section states, checked when the text is read (H-73).
type pending struct {
	path     int
	key      string
	objectF  bool
	position Position
}

// parser holds one reading's file name and faults, and the objects around the
// place being read -- where a name of '$"..."' or '!{ ... }' is looked up
// (intend/61).
type parser struct {
	file      string
	faultList []ParseFault
	scope     *scopeLink

	vary        *variation // nil, read for no variant
	seen        map[string]bool
	triggered   map[string]bool
	declared    []string // in the order declared: by the tables, then by the text
	declaredSet map[string]bool
	ownDeclared map[string]bool
	declaredF   bool // the text declared its own
	// generalKind is what the objects state GENERALLY -- what a variant may
	// adapt (H-73): member path -> true for an object, false for a value.
	generalKind map[int]bool
	pendingList []pending
	pathDb      map[pathName]int // AN OBJECT'S PATH IS A NUMBER, both readings'
	discard     int              // > 0: a statement read into nothing
	mute        int              // > 0: a section's text read a second time
	foreignLine int              // 1 + the line whose foreign character the entry read has named (H-83); 0, none
	selfValue   *scopeLink       // the general value of the key an entry is read in the place of
	around      *around
	// THE ROOM FOR FAULTS (intend/67 o-17): 'faultMax' of them (0: all);
	// 'quiet' > 0 while faults are said into a list nobody reads yet.
	faultMax int
	quiet    int
	c        *cursor
	stoppedF bool
}

// roomChecked
//
// RETURN: nothing; where the list has no room for a further fault, the
// cursor stands at the text's end: the reading stops there.
func (self *parser) roomChecked() {
	if self.faultMax > 0 && self.quiet == 0 && len(self.faultList) >= self.faultMax && self.c != nil {
		self.c.stop()
	}
}

// fault
//
// RETURN: nothing; the fault of 'kind' at 'position' saying 'message' was
// recorded.
func (self *parser) fault(kind EParseFault, position Position, message string) {
	if self.c != nil && self.c.stoppedF {
		return
	}
	self.faultList = append(self.faultList, ParseFault{kind, self.file, position, message})
	self.roomChecked()
}

var handedNameRe = regexp.MustCompile(`^[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+$`)
var sectionPathRe = regexp.MustCompile(`^[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*`)
var variantNameRe = regexp.MustCompile(`^[A-Za-z0-9_]+`)
var variantWrittenRe = regexp.MustCompile(`^[A-Z0-9_]+$`)

// firstNoUtf8
//
// RETURN: int, the index of the first byte of 'data' from 'i' on that is no
// UTF-8 -- a byte that begins no code point, a sequence cut short, one longer
// than its value needs, half a surrogate pair, a value beyond U+10FFFF; -1,
// every byte fits.
func firstNoUtf8(data []byte, i int) int {
	for i < len(data) {
		if data[i] < 0x80 {
			i++
			continue
		}
		r, size := utf8.DecodeRune(data[i:])
		if r == utf8.RuneError && size <= 1 {
			return i
		}
		i += size
	}
	return -1
}

// decodedUtf16
//
// RETURN: (string, -1), the text of the UTF-16 in 'data' from 'i' on, of the
// byte order 'bigF' says; (the text before it, index), the first byte that
// is no UTF-16 -- half a unit, half a surrogate pair.
func decodedUtf16(data []byte, i int, bigF bool) (string, int) {
	unit := func(k int) rune {
		if bigF {
			return rune(data[k])<<8 | rune(data[k+1])
		}
		return rune(data[k+1])<<8 | rune(data[k])
	}
	var text strings.Builder
	for i < len(data) {
		if i+2 > len(data) {
			return text.String(), i
		}
		code, step := unit(i), 2
		if code >= 0xD800 && code <= 0xDFFF {
			if code > 0xDBFF || i+4 > len(data) {
				return text.String(), i
			}
			low := unit(i + 2)
			if low < 0xDC00 || low > 0xDFFF {
				return text.String(), i
			}
			code, step = 0x10000+(code-0xD800)<<10+(low-0xDC00), 4
		}
		text.WriteRune(code)
		i += step
	}
	return text.String(), -1
}

var lineEndRe = regexp.MustCompile(`\r\n|\r|\n`)

// decoded
//
// RETURN: (string, nil), the text the bytes 'data' hold, read as their byte
// order mark says: UTF-16 of either order behind its mark, else UTF-8, its
// mark dropped; ("", *ParseFault), they are no such text: 'no UTF-8 stands
// here' (or UTF-16), at the first byte that does not fit.
func decoded(data []byte, file string) (string, *ParseFault) {
	name, text, before, bad := "UTF-8", "", "", -1
	switch {
	case len(data) >= 2 && (data[0] == 0xFF && data[1] == 0xFE || data[0] == 0xFE && data[1] == 0xFF):
		name = "UTF-16"
		text, bad = decodedUtf16(data, 2, data[0] == 0xFE)
		before = text
	default:
		begin := 0
		if len(data) >= 3 && data[0] == 0xEF && data[1] == 0xBB && data[2] == 0xBF {
			begin = 3
		}
		if bad = firstNoUtf8(data, begin); bad >= 0 {
			before = string(data[begin:bad])
		} else {
			text = string(data[begin:])
		}
	}
	if bad < 0 {
		return text, nil
	}
	lineList := lineEndRe.Split(before, -1)
	return "", &ParseFault{SYNTAX, file, Position{len(lineList), utf8.RuneCountInString(lineList[len(lineList)-1]) + 1},
		"no " + name + " stands here"}
}

// Parse
//
// RETURN: (*ObjectNode, []ParseFault), the document -- every entry of the
// outermost level, possibly none -- and every fault found, none on a clean
// parse. 'file' names the file for faults; nothing is opened by it.
// 'reading' says what the text is read for, and takes what came of it; nil:
// for no variant, no symbol table handed in, every fault collected.
// THE DOCUMENT IS EMPTY where the reading did not reach the text's end: the
// bytes are no text; 'reading' names no variant, two of one namespace, or
// one that neither the text nor a symbol table handed in declares (one fault
// of the kind READING, at no place); or the room for faults is full. A text
// that declares nothing reads as it stands, whatever is named.
//
// 'source' IS WHAT IS READ (README H-67, H-84): a string, the text; a
// '[]byte', the bytes of a text file; an 'io.Reader', read from where it
// stands to its end and not closed. Anything else, and a stream that cannot
// be read, is a fault of the kind READING.
func Parse(source any, file string, reading *Reading) (*ObjectNode, []ParseFault) {
	nothing := func(fault ParseFault) (*ObjectNode, []ParseFault) {
		return &ObjectNode{Position: Position{1, 1}}, []ParseFault{fault}
	}
	refused := func(format string, argument ...any) (*ObjectNode, []ParseFault) {
		return nothing(ParseFault{Kind: READING, File: file, Message: fmt.Sprintf(format, argument...)})
	}
	if reading == nil {
		reading = &Reading{}
	}
	if stream, streamF := source.(io.Reader); streamF {
		data, err := io.ReadAll(stream)
		if err != nil {
			return refused("the stream cannot be read: %s", err)
		}
		source = data
	}
	var text string
	switch given := source.(type) {
	case string:
		text = given
	case []byte:
		var fault *ParseFault
		if text, fault = decoded(given, file); fault != nil {
			return nothing(*fault)
		}
	default:
		return refused("'Parse' reads a string, bytes or an io.Reader; it was handed %T", source)
	}
	//  A BYTE ORDER MARK before the text is no part of it (ruled 2026-12-20).
	text = strings.TrimPrefix(text, "\uFEFF")
	var lineList []sourceLine
	for i, line := range lineEndRe.Split(text, -1) {
		lineList = append(lineList, sourceLine{line, i + 1, 0})
	}
	nameSet := map[string]bool{}
	for _, name := range reading.VariantSet {
		nameSet[name] = true
	}
	nameList := sortedNames(nameSet)
	namespaceDb := map[string]string{}
	for _, name := range nameList {
		if !handedNameRe.MatchString(name) {
			return refused("'%s' names no variant: a variant is '<NAMESPACE>.<NAME>', without '@'", name)
		}
		namespace := namespaceOf(name)
		if other, found := namespaceDb[namespace]; found {
			return refused("'%s' and '%s' lie in one namespace, '%s': a reading selects one variant of a namespace",
				other, name, namespace)
		}
		namespaceDb[namespace] = name
	}
	var outer *scopeLink
	for i := len(reading.Given) - 1; i >= 0; i-- {
		if table := reading.Given[i]; len(table.EntryList) != 0 || table.private != nil { // else a declaration of variants alone
			outer = &scopeLink{object: table, outer: outer, handedF: true}
		}
	}
	seen, triggered, pathDb := map[string]bool{}, map[string]bool{}, map[pathName]int{}
	read := func(vary *variation) (*ObjectNode, *parser) {
		p := &parser{file: file, scope: outer, vary: vary, seen: seen, triggered: triggered, pathDb: pathDb,
			declaredSet: map[string]bool{}, ownDeclared: map[string]bool{}, generalKind: map[int]bool{},
			faultMax: reading.FaultMax}
		for _, table := range reading.Given {
			for _, path := range table.Variants {
				p.declare(path)
			}
		}
		c := newCursor(lineList)
		p.c = c
		document := &ObjectNode{Position: c.position()}
		p.parseBodyInto(c, 0, document, 0, owner{document, 0}, nil)
		document.Variants = p.declared
		p.checkAdapted()
		if c.stoppedF {
			//  THE ROOM FOR FAULTS IS FULL: what stands is of a text cut short.
			p.stoppedF = true
			if len(p.faultList) > p.faultMax {
				p.faultList = p.faultList[:p.faultMax]
			}
			return &ObjectNode{Position: Position{1, 1}}, p
		}
		return document, p
	}
	defer func() { reading.Triggered, reading.Seen = sortedNames(triggered), sortedNames(seen) }()
	if len(nameList) == 0 {
		document, p := read(nil)
		return document, p.faultList
	}
	//  TWO READINGS (README H-73): the first finds where the sections that
	//  apply stand; where none does, it is the answer. The second puts each
	//  section's entry where the general one stands, so that every relation
	//  below it reads the variant's value.
	vary := &variation{nameSet: nameSet, pickDb: map[int]*pick{}, applied: map[int]bool{}}
	document, p := read(vary)
	if p.stoppedF {
		return document, p.faultList
	}
	for _, name := range nameList {
		if len(p.declared) != 0 && !p.declaredSet[name] {
			return refused("'%s' is not declared by the text or a symbol table handed in; declared: %s",
				name, strings.Join(p.declaredWhere("@", "", func(v string) bool { return strings.Contains(v, ".") }), ", "))
		}
	}
	//  A VARIANT ADAPTS WHAT STANDS (H-73): an entry picked for a key that the
	//  object does not state as a value is a fault, and applies nowhere.
	for path := range vary.pickDb {
		if objectF, stated := p.generalKind[path]; objectF || !stated {
			delete(vary.pickDb, path)
		}
	}
	if len(vary.pickDb) == 0 {
		return document, p.faultList
	}
	vary.applyF = true
	document, p = read(vary)
	return document, p.faultList
}

// Givens
//
// RETURN: *ObjectNode, the SYMBOL TABLE of the text (README H-75): the keys of
// its outermost 'given { }' block and the variants it declares, for
// 'Reading.Given' of another parse; nil, the text states no 'given' block and
// declares no variant.
func Givens(document *ObjectNode) *ObjectNode {
	block := document.private
	if block == nil {
		if document.Variants == nil {
			return nil
		}
		block = &ObjectNode{Position: document.Position}
	}
	return &ObjectNode{Position: block.Position, EntryList: append([]*Entry{}, block.EntryList...),
		private: block.private, Variants: document.Variants}
}

// SymbolTable
//
// RETURN: *ObjectNode, a symbol table of 'valueDb' -- of string, int, int64,
// float64, bool, nil, []any and map[string]any --, its keys sorted, every node
// at 1:1; it panics for a value of another type.
func SymbolTable(valueDb map[string]any) *ObjectNode {
	position := Position{1, 1}
	table := &ObjectNode{Position: position}
	keySet := map[string]bool{}
	for key := range valueDb {
		keySet[key] = true
	}
	for _, key := range sortedNames(keySet) {
		table.EntryList = append(table.EntryList, &Entry{key, position, symbolNode(valueDb[key], position)})
	}
	return table
}

func symbolNode(value any, position Position) Node {
	switch v := value.(type) {
	case nil, bool, string, int64, float64:
		return &ScalarNode{v, position}
	case int:
		return &ScalarNode{int64(v), position}
	case map[string]any:
		return SymbolTable(v)
	case []any:
		list := &ListNode{Position: position}
		for _, item := range v {
			list.ItemList = append(list.ItemList, symbolNode(item, position))
		}
		return list
	}
	panic(fmt.Sprintf("a symbol table holds no %T", value))
}

// sortedNames
//
// RETURN: []string, the names of the set, sorted; nil, there are none.
func sortedNames(nameSet map[string]bool) []string {
	var result []string
	for name := range nameSet {
		result = append(result, name)
	}
	sort.Strings(result)
	return result
}

// namespaceOf
//
// RETURN: string, the namespace of the variant 'name': what stands before its
// last dot; all of it, where it has none.
func namespaceOf(name string) string {
	if k := strings.LastIndex(name, "."); k >= 0 {
		return name[:k]
	}
	return name
}

// declare
//
// RETURN: nothing; the variant 'path' is declared.
func (self *parser) declare(path string) {
	if !self.declaredSet[path] {
		self.declaredSet[path] = true
		self.declared = append(self.declared, path)
	}
}

// declaredWhere
//
// RETURN: []string, the declared variants for which 'condition' holds, each
// between 'before' and 'behind'.
func (self *parser) declaredWhere(before, behind string, condition func(string) bool) []string {
	var result []string
	for _, v := range self.declared {
		if condition(v) {
			result = append(result, before+v+behind)
		}
	}
	return result
}

// child
//
// RETURN: int, the path of the member 'name' ('pathName') of the object at
// 'path'.
func (self *parser) child(path int, name string) int {
	id := pathName{path, name}
	result, found := self.pathDb[id]
	if !found {
		result = len(self.pathDb) + 1
		self.pathDb[id] = result
	}
	return result
}

// saved
//
// RETURN: place, where the cursor stands, for 'restore'.
func (self *cursor) saved() place { return place{self.iLine, self.iCol} }

// restore
//
// RETURN: nothing; the cursor stands at 'at'.
func (self *cursor) restore(at place) {
	if self.stoppedF {
		return
	}
	if self.iLine != at.iLine {
		self.iLine = at.iLine
		self.text = nil
		if self.iLine < self.lineN {
			self.text = []rune(self.lineList[self.iLine].Text)
		}
	}
	self.iCol = at.iCol
}

// parseBody
//
// RETURN: *ObjectNode, the entries up to 'terminator' ('}', or 0 for the
// end of the text); 'path' names it from the document.
func (self *parser) parseBody(c *cursor, terminator rune, path int) *ObjectNode {
	node := &ObjectNode{Position: c.position()}
	return self.parseBodyInto(c, terminator, node, path, owner{node, path}, nil)
}

// parseBodyInto
//
// RETURN: *ObjectNode, 'into' holding the entries up to 'terminator' -- a new
// object, or one that stands: the body then DESCRIBES FURTHER MEMBERS of it
// (intend/61 o-10, ruled 2026-12-19). 'own' is whose sections stand here; 'in'
// the section the body is of, nil for none: its entries go to 'in.body'.
func (self *parser) parseBodyInto(c *cursor, terminator rune, into *ObjectNode, path int, own owner, in *section) *ObjectNode {
	return self.parseRowsInto(c, terminator, into, path, own, in, nil)
}

// parseRowsInto
//
// RETURN: *ObjectNode, as 'parseBodyInto' -- 'rows': the entries are the rows
// of that folded table; nil, none.
func (self *parser) parseRowsInto(c *cursor, terminator rune, into *ObjectNode, path int, own owner, in *section, rows *tableRows) *ObjectNode {
	result, here := into, newLevel()
	outer := self.scope
	self.scope = &scopeLink{object: result, outer: outer}
	defer func() { self.scope = outer }()
	for {
		skipBlank(c)
		if self.stepForeign(c) {
			continue
		}
		if c.atEnd() {
			if terminator != 0 {
				self.fault(SYNTAX, c.position(), fmt.Sprintf("unterminated object: '%c' missing", terminator))
			}
			return result
		}
		switch ch := c.peek(0); {
		case terminator != 0 && ch == terminator:
			c.skip(1)
			return result
		case ch == '}':
			self.fault(SYNTAX, c.position(), "unmatched '}'")
			c.skip(1)
		default:
			lineBefore := c.iLine
			if in == nil {
				self.parseEntryOf(c, result, path, nil, own, here, nil, rows)
			} else {
				self.parseSectionEntry(c, in, path, own, here, nil, rows)
			}
			if c.iCol == 0 && c.iLine > lineBefore {
				continue // it left its line already
			}
			if c.atEnd() {
				continue
			}
			// A '}' BEHIND A VALUE is no separator's business: it closes this
			// object, or the body says "unmatched '}'" itself.
			if self.stepForeign(c) {
				if _, ok := restOfLineFree(c, '}'); ok {
					c.skipEntry("}")
				}
			} else if found, ok := restOfLineFree(c, '}'); ok {
				self.separatorFault(c, "a value", found)
				c.skipEntry("}")
			}
			if self.mute == 0 {
				self.foreignLine = 0
			}
		}
	}
}

// parseSectionEntry
//
// RETURN: nothing; one entry of the section 'in' is read into its body, and its
// key noted, to be checked against what the object states ('checkAdapted').
// ITS FAULTS ARE SAID HERE, in every reading. In the first, a value of a
// section that applies is PICKED for its key where no deeper section picks one.
func (self *parser) parseSectionEntry(c *cursor, in *section, path int, own owner, here *level, cell *tableCell, rows *tableRows) {
	begin := c.saved()
	bareF := c.peek(0) != '"'
	key, objectF, found := "", false, false
	if cell != nil {
		key, objectF, found, bareF = cell.key, c.peek(0) == '{', true, !cell.quotedF
	} else {
		key, objectF, found = self.peekedKey(c, rows != nil, false)
	}
	//  ONE MISTAKE, ONE FAULT: a key stated twice in the section, a path
	//  ('a.b') or 'given' -- refused as written -- is not checked too.
	if found && self.mute == 0 && in.body.Get(key) == nil && !(bareF && (strings.Contains(key, ".") || key == "given")) {
		if cell == nil && rows == nil {
			//  The columns of a table behind the key are passed over.
			_, objectF, _ = self.peekedKey(c, false, true)
		}
		self.pendingList = append(self.pendingList, pending{in.ownerPath, key, objectF, c.position()})
	}
	n := len(in.body.EntryList)
	self.parseEntryOf(c, in.body, path, in, own, here, cell, rows)
	if !in.recordF || len(in.body.EntryList) <= n {
		return
	}
	entry := in.body.EntryList[len(in.body.EntryList)-1]
	if _, isObject := entry.Node.(*ObjectNode); isObject {
		return
	}
	member := self.child(in.ownerPath, "k"+entry.Key)
	if standing := self.vary.pickDb[member]; standing == nil || standing.depth < in.depth {
		self.vary.pickDb[member] = &pick{begin, in.bodyPath, in.depth, in.context, cell}
	}
}

// peekedKey
//
// RETURN: (string, bool, true), the key that begins at the cursor and whether
// its entry holds an object ('k { }', 'k: { }' -- with 'headF', a table
// 'k [ ... ] { }': its columns are passed over -- or a row of one, 'rowF');
// ("", false, false), no key begins there. The cursor stays, no fault is said.
func (self *parser) peekedKey(c *cursor, rowF bool, headF bool) (string, bool, bool) {
	if c.peek(0) == '@' {
		return "", false, false
	}
	begin, loud := c.saved(), self.faultList
	self.faultList = nil
	self.quiet++
	key, found := self.parseKey(c)
	self.faultList = loud
	self.quiet--
	if k := gapEnd(c.text, c.iCol); found && k != blankEnd(c.text, c.iCol) && (k >= len(c.text) || (c.text[k] != ':' && c.text[k] != '{')) {
		//  A key that a foreign character parts from no binder is none: the
		//  entry says that alone (H-83).
		found = false
	}
	c.iCol = gapEnd(c.text, c.iCol)
	if headF && !rowF && c.peek(0) == '[' {
		self.faultList = nil
		self.quiet++
		self.parseHead(c, "")
		self.faultList = loud
		self.quiet--
	}
	if c.peek(0) == ':' {
		c.skip(1)
		c.iCol = gapEnd(c.text, c.iCol)
	}
	objectF := rowF || c.peek(0) == '{'
	c.restore(begin)
	return key, objectF, found
}

// checkAdapted
//
// RETURN: nothing. A VARIANT ADAPTS WHAT STANDS (ruled 2026-12-21, README
// H-73): every key a section states must be stated by its object generally, an
// object as an object and a value as a value; a fault each, else -- the same in
// every reading.
func (self *parser) checkAdapted() {
	refused := map[int]bool{} // paths below a key refused: no second fault there
	list := self.pendingList
	sort.SliceStable(list, func(i, k int) bool {
		a, b := list[i].position, list[k].position
		return a.Line < b.Line || (a.Line == b.Line && a.Column < b.Column)
	})
	for _, p := range list {
		member := self.child(p.path, "k"+p.key)
		if refused[p.path] {
			refused[member] = refused[member] || p.objectF
			continue
		}
		generalObjectF, stated := self.generalKind[member]
		if p.objectF && !generalObjectF {
			refused[member] = true
		}
		switch {
		case !stated:
			self.fault(SYNTAX, p.position, fmt.Sprintf("'%s': the object states no '%s'; a variant adapts what stands", p.key, p.key))
		case generalObjectF && !p.objectF:
			self.fault(SYNTAX, p.position, fmt.Sprintf("'%s' is an object; a variant adapts its members: '%s { ... }'", p.key, p.key))
		case !generalObjectF && p.objectF:
			self.fault(SYNTAX, p.position, fmt.Sprintf("'%s' is a value, not an object; a variant replaces it as a value", p.key))
		}
	}
}

// restOfLineFree
//
// RETURN: (rune, true), what follows a value on its line where it is no ',',
// line end, comment or 'closer'; (0, false), else. A BLANK NEVER SEPARATES
// (intend/61 o-10, ruled 2026-12-19).
func restOfLineFree(c *cursor, closer rune) (rune, bool) {
	text := c.text
	k := blankEnd(text, c.iCol)
	if k >= len(text) || text[k] == '#' || text[k] == ',' || hasPrefixAt(text, k, "//") {
		return 0, false
	}
	if closer != 0 && text[k] == closer {
		return 0, false
	}
	return text[k], true
}

// separatorFault
//
// RETURN: nothing; "after <what> stands ',' or the line's end, not ..." is
// recorded where the stray text begins.
func (self *parser) separatorFault(c *cursor, what string, found rune) {
	at := c.position()
	self.fault(SYNTAX, Position{at.Line, at.Column + blankEnd(c.text, c.iCol) - c.iCol},
		fmt.Sprintf("after %s stands ',' or the line's end, not %s", what, whatItIs(string(found))))
}

// valueMissing
//
// RETURN: bool, nothing but blanks, a comment, or a ',', '}' or ']' follows
// 'i' on the line: a binder stands without its value.
func valueMissing(text []rune, i int) bool {
	k := blankEnd(text, i)
	return k >= len(text) || strings.ContainsRune("#,}]", text[k]) || hasPrefixAt(text, k, "//")
}

// memberObject
//
// RETURN: *ObjectNode, the object the member 'name' of 'objectNode' holds --
// made, and empty, where none stands yet; nil, the member stands and holds
// no object: the path 'key' cannot describe a member of it (fault recorded).
func (self *parser) memberObject(objectNode *ObjectNode, name string, quotedF bool, key string, keyPosition Position) *ObjectNode {
	if name == "given" && !quotedF {
		if objectNode.private == nil {
			objectNode.private = &ObjectNode{Position: keyPosition}
		}
		return objectNode.private
	}
	standing := objectNode.Get(name)
	if standing == nil {
		result := &ObjectNode{Position: keyPosition}
		objectNode.EntryList = append(objectNode.EntryList, &Entry{name, keyPosition, result})
		return result
	}
	if o, isObject := standing.Node.(*ObjectNode); isObject {
		return o
	}
	self.fault(SYNTAX, keyPosition, fmt.Sprintf("'%s' holds %s; '%s' cannot describe a member of it", name, kindText(standing.Node), key))
	return nil
}

// parseEntry
//
// RETURN: nothing; one 'key: value' pair -- or a variant section, or the
// declaration 'variants [ ... ]' -- was parsed into 'objectNode', whose path is
// 'path'; faults recover at the next line. 'in' is the section the entry stands
// in directly (nil: none), 'own' whose sections stand here, 'here' the sections
// of this level.
func (self *parser) parseEntry(c *cursor, objectNode *ObjectNode, path int, in *section, own owner, here *level) {
	self.parseEntryOf(c, objectNode, path, in, own, here, nil, nil)
}

// parseEntryOf
//
// RETURN: nothing; as 'parseEntry' -- 'cell': the entry is that cell of a
// folded table and begins with its value; 'rows': it is a row of that table.
func (self *parser) parseEntryOf(c *cursor, objectNode *ObjectNode, path int, in *section, own owner, here *level, cell *tableCell, rows *tableRows) {
	if c.peek(0) == '@' && cell == nil {
		if rows != nil {
			self.refusedSection(c, rows)
			return
		}
		self.parseSection(c, own, path, here)
		return
	}
	begin, entryPath, entryScope := c.saved(), path, self.scope
	defer func() { self.scope = entryScope }() // the objects of a path stand no more
	keyPosition := c.position()
	quotedF := c.peek(0) == '"'
	keyCol := c.iCol
	key, found := "", true
	if cell != nil {
		key, quotedF = cell.key, cell.quotedF
	} else {
		key, found = self.parseKey(c)
	}
	if !found {
		c.skipEntry("}")
		return
	}
	if !quotedF && key == "include" {
		//  'include' BARE IS REFUSED, IN QUOTES IT IS A KEY (2026-12-20).
		self.fault(REFUSED, keyPosition, "'include' is not supported: a specification refers to nothing outside its file; a key of that name carries quotes: \"include\"")
		c.skipEntry("}")
		return
	}
	//  Blanks only: a comment between a key and its binder leaves the key
	//  without one.
	//  A cell stands where its value begins; no binder is looked for.
	if cell == nil {
		c.iCol = blankEnd(c.text, c.iCol)
	}
	//  A FOREIGN CHARACTER IS NAMED AND STEPPED OVER: where the binder stands
	//  behind it, the entry is read on (README H-83).
	if cell == nil && self.stepForeign(c) && c.peek(0) != ':' && c.peek(0) != '{' && !(c.peek(0) == '[' && (quotedF || key != "given")) {
		c.skipEntry("}")
		return
	}
	if !quotedF && key == "variants" {
		self.declaration(c, keyPosition, path == 0 && in == nil && self.around == nil && self.discard == 0)
		return
	}
	//  A FOLDED TABLE (README H-85): the columns stand behind the key.
	var head *tableRows
	if rows != nil {
		if c.peek(0) != ':' {
			written := key
			if quotedF {
				written = "\"" + key + "\""
			}
			self.fault(SYNTAX, c.position(), fmt.Sprintf("a row of a table is written '%s: [ ... ]'", written))
			skipBlock(c, "}")
			return
		}
	} else if cell == nil && c.peek(0) == '[' && (quotedF || key != "given") {
		if head = self.parseHead(c, key); head == nil {
			c.skipEntry("}")
			return
		}
	}
	switch ch := c.peek(0); {
	case cell != nil:
		// the head bound it
	case ch == ':':
		c.skip(1)
		foreignSaidF := self.stepForeign(c)
		if valueMissing(c.text, c.iCol) {
			//  A BINDER WITH NO VALUE (intend/61 o-10): nothing is written 'null'.
			if !foreignSaidF {
				self.fault(SYNTAX, c.position(), "a value is missing after ':'; nothing is written 'null'")
			}
			if k := blankEnd(c.text, c.iCol); k < len(c.text) && strings.ContainsRune(",}]", c.text[k]) {
				c.iCol = k
			} else {
				c.skipEntry("}")
			}
			return
		}
		skipSpace(c)
	case ch == '{':
		// a brace binds without a sign
	case ch == '+' && c.peek(1) == '=':
		self.fault(REFUSED, c.position(), "'+=' does not exist here")
		c.skipEntry("}")
		return
	case ch == '=':
		//  ONLY ':' BINDS (intend/61 o-10, ruled 2026-12-19).
		self.fault(REFUSED, c.position(), "'=' does not exist here: a key is bound with ':'")
		c.skipEntry("}")
		return
	case ch != endRune && ch != '\n' && strings.ContainsRune(keyStop, ch) && !strings.ContainsRune(",}]#", ch):
		written := string(c.text[keyCol:])
		if k := strings.IndexAny(written, ":{="); k >= 0 {
			written = written[:k]
		}
		written = strings.Trim(written, " \t")
		self.fault(SYNTAX, c.position(), fmt.Sprintf("'%c' cannot stand in a bare key: a key with it carries quotes: \"%s\"", ch, written))
		c.skipEntry("}")
		return
	default:
		self.fault(SYNTAX, c.position(), fmt.Sprintf("expected ':' or '{' after key '%s'", key))
		c.skipEntry("}")
		return
	}
	if rows != nil && c.peek(0) != '[' {
		self.fault(SYNTAX, c.position(), "a row of a table is written '[ ... ]', a cell per column")
		skipBlock(c, "}")
		return
	}
	//  A DOT IN A BARE KEY IS A PATH, as in HOCON (intend/61 o-10): a key in
	//  quotes is one key, dots and all.
	nameList := []string{key}
	if !quotedF && strings.Contains(key, ".") {
		nameList = strings.Split(key, ".")
	}
	for _, part := range nameList {
		if part == "" {
			self.fault(SYNTAX, keyPosition, fmt.Sprintf("'%s' is no path: a name is missing beside a dot", key))
			c.skipEntry("}")
			return
		}
	}
	last := len(nameList) - 1
	if in != nil && (last > 0 || (!quotedF && key == "given")) {
		//  A SECTION ADAPTS ITS OBJECT MEMBER BY MEMBER, an object in it the
		//  members of the object of that name: written as the object is.
		message := "'given' stands in no variant section"
		if last > 0 {
			message = fmt.Sprintf("a variant section states keys as its object does, not '%s': '%s { %s: ... }'%s",
				key, strings.Join(nameList[:last], " { "), nameList[last], strings.Repeat(" }", last-1))
		}
		self.fault(SYNTAX, keyPosition, message)
		c.skipEntry("}")
		return
	}
	generalF := in == nil && self.mute == 0
	applyF := self.vary != nil && self.vary.applyF && self.discard == 0 && in == nil
	var member int
	for k := 0; ; k++ {
		givenF := !quotedF && nameList[k] == "given"
		if givenF {
			member = self.child(path, "g")
		} else {
			member = self.child(path, "k"+nameList[k])
			if generalF && k < last {
				self.generalKind[member] = true
			}
			if applyF && self.vary.pickDb[member] != nil {
				self.overridden(c, begin, entryScope, entryPath, objectNode, path, member, nameList[:k+1], cell, rows)
				return
			}
		}
		if k == last {
			break
		}
		if objectNode = self.memberObject(objectNode, nameList[k], quotedF, key, keyPosition); objectNode == nil {
			c.skipEntry("}")
			return
		}
		self.scope = &scopeLink{object: objectNode, outer: self.scope}
		path = member
	}
	name := nameList[last]
	if name == "given" && !quotedF {
		//  THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates and
		//  expressions below, part of no result.
		if c.peek(0) != '{' {
			self.parseValue(c, false, 0)
			self.fault(SYNTAX, keyPosition,
				"'given' holds the keys that templates and expressions name; it is written 'given { ... }'")
			return
		}
		if objectNode.private == nil {
			objectNode.private = &ObjectNode{Position: keyPosition}
		}
		c.skip(1)
		self.parseBodyInto(c, '}', objectNode.private, member, owner{objectNode.private, member}, nil)
		return
	}
	if in != nil {
		self.scope = &scopeLink{selfF: true, key: name, general: self.generalValue(name, own), outer: self.scope}
		self.selfValue = nil
	}
	standing := objectNode.Get(name)
	var stands *ObjectNode
	if standing != nil {
		stands, _ = standing.Node.(*ObjectNode)
	}
	enter := func(node Node) {
		if standing != nil {
			self.fault(SYNTAX, keyPosition, fmt.Sprintf("duplicate key '%s'; the first stands, this one is refused", key))
			return
		}
		objectNode.EntryList = append(objectNode.EntryList, &Entry{name, keyPosition, node})
	}
	//  AN OBJECT, HOWEVER IT IS WRITTEN: '{ }', a table of named rows, a row.
	objectF := c.peek(0) == '{' || rows != nil
	// body
	//
	// RETURN: *ObjectNode, the object that begins at the cursor, read by the
	// form it is written in; 'into' nil: a new one.
	body := func(into *ObjectNode, own owner, in *section) *ObjectNode {
		c.skip(1)
		if into == nil {
			into = &ObjectNode{Position: c.position()}
			own = owner{into, member}
		}
		if rows != nil {
			return self.parseRow(c, rows, into, member, own, in)
		}
		return self.parseRowsInto(c, '}', into, member, own, in, head)
	}
	if rows != nil && self.discard == 0 {
		if rows.rowSet[member] {
			//  ONE MISTAKE, ONE FAULT: a row stated twice is refused whole.
			self.fault(SYNTAX, keyPosition, fmt.Sprintf("duplicate key '%s'; the first stands, this one is refused", key))
			skipBlock(c, "}")
			return
		}
		rows.rowSet[member] = true
	}
	if in != nil && objectF {
		//  AN OBJECT IN A SECTION ADAPTS THE MEMBERS of the general object of
		//  its name (ruled 2026-12-21): read as a section of that object.
		into := stands
		if into == nil {
			into = &ObjectNode{Position: keyPosition}
		}
		inner := &section{self.child(in.ownerPath, "k"+name), into, member, in.depth, in.context, in.recordF}
		body(into, owner{nil, inner.ownerPath}, inner)
		if into != stands {
			enter(into)
		}
		return
	}
	if generalF {
		self.generalKind[member] = objectF || stands != nil
	}
	if stands != nil && objectF {
		//  FURTHER MEMBERS OF AN OBJECT THAT STANDS: described, not merged.
		body(stands, owner{stands, member}, nil)
		return
	}
	var node Node
	if head != nil && !objectF {
		node = self.parseRowList(c, head, member)
	} else if head != nil || rows != nil {
		node = body(nil, owner{}, nil)
	} else {
		node = self.parseValue(c, cell != nil, member)
	}
	if node == nil {
		//  The value parser has recovered already (line skipped or cursor
		//  at the fault); a second skip here would eat the NEXT line.
		return
	}
	if generalF {
		_, self.generalKind[member] = node.(*ObjectNode)
	}
	enter(node)
}

// ------------------------------------------------------------ folded tables

// parseHead
//
// RETURN: *tableRows, the columns of the folded table 'key'; the cursor stands
// on the '{' or ':' that opens its rows. nil, no table stands here (fault
// recorded). A column is a key, written as a key. A COLUMN THAT IS NONE is a
// fault, and the rows are read all the same: one mistake, one fault. Its faults
// are said only where rows follow: '[ 1, 2 ]' behind a key is a list whose ':'
// was forgotten.
func (self *parser) parseHead(c *cursor, key string) *tableRows {
	said := self.faultList
	self.faultList = nil
	self.quiet++
	// refused
	//
	// RETURN: nil; no table stands here, which 'message' says.
	refused := func(message string) *tableRows {
		self.faultList = said
		self.quiet--
		self.fault(SYNTAX, c.position(), message)
		return nil
	}
	cellList := []*tableCell{}
	columnList := [][]string{} // name, then path, of every column that is one
	c.skip(1)
	for {
		skipBlank(c)
		if self.stepForeign(c) {
			continue
		}
		if c.atEnd() {
			return refused(fmt.Sprintf("unterminated columns of '%s': ']' missing", key))
		}
		if c.peek(0) == ']' {
			c.skip(1)
			break
		}
		position := c.position()
		quotedF := c.peek(0) == '"'
		name, found := self.parseKey(c)
		if !found {
			cellList = append(cellList, nil)
			c.skipEntry("]")
			continue
		}
		stray, strayF := restOfLineFree(c, ']')
		if self.stepForeign(c) {
			if _, again := restOfLineFree(c, ']'); again {
				c.skipUnquoted()
			}
		} else if strayF {
			self.separatorFault(c, "a column", stray)
			c.iCol = blankEnd(c.text, c.iCol)
			c.skipUnquoted()
		}
		namePath := []string{name}
		if !quotedF {
			namePath = strings.Split(name, ".")
		}
		if message := columnRefused(name, namePath, quotedF, &columnList); message != "" {
			self.fault(SYNTAX, position, message)
			cellList = append(cellList, nil)
		} else {
			cellList = append(cellList, &tableCell{name, quotedF})
		}
	}
	text := c.text
	c.iCol = blankEnd(text, c.iCol)
	k := c.iCol
	if k < len(text) && text[k] == ':' {
		k = blankEnd(text, k+1)
	} else if k < len(text) && text[k] == '[' {
		k = len(text)
	}
	if k >= len(text) || (text[k] != '{' && text[k] != '[') {
		return refused(fmt.Sprintf("behind the columns of '%s' stand its rows, '{' or ': ['; a list is written '%s: [ ... ]'", key, key))
	}
	if len(cellList) == 0 {
		self.fault(SYNTAX, c.position(), "a table has a column")
	}
	found := self.faultList
	self.faultList = append(said, found...)
	self.quiet--
	self.roomChecked()
	return &tableRows{cellList, len(found) > 0, text[k] == '[', map[int]bool{}}
}

// pathBegins
//
// RETURN: bool, the path 'shorter' is the beginning of the path 'longer', or
// the whole of it.
func pathBegins(longer, shorter []string) bool {
	if len(shorter) > len(longer) {
		return false
	}
	for i, part := range shorter {
		if longer[i] != part {
			return false
		}
	}
	return true
}

// columnRefused
//
// RETURN: string, why the key 'name', the path 'namePath', is no column beside
// those of 'columnList' -- the name, then the path, of each; "", it is one, and
// 'columnList' has taken it.
func columnRefused(name string, namePath []string, quotedF bool, columnList *[][]string) string {
	if !quotedF && (namePath[0] == "given" || namePath[0] == "variants" || namePath[0] == "include") {
		return fmt.Sprintf("'%s' is no column; a key of that name carries quotes: \"%s\"", name, name)
	}
	for _, part := range namePath {
		if part == "" {
			return fmt.Sprintf("'%s' is no path: a name is missing beside a dot", name)
		}
	}
	var other []string
	for _, column := range *columnList {
		if len(column)-1 == len(namePath) && pathBegins(column[1:], namePath) {
			return fmt.Sprintf("column '%s' stands twice", name)
		}
		//  THE FIRST COLUMN THAT LEADS THROUGH ITS PATH ...
		if other == nil && pathBegins(column[1:], namePath) {
			other = column
		}
	}
	if other == nil {
		//  ... or, where none does, the one whose path is the shortest
		//  beginning of it.
		for _, column := range *columnList {
			if pathBegins(namePath, column[1:]) && (other == nil || len(column) < len(other)) {
				other = column
			}
		}
	}
	if other != nil {
		return fmt.Sprintf("column '%s' and column '%s' state the same member", name, other[0])
	}
	*columnList = append(*columnList, append([]string{name}, namePath...))
	return ""
}

// parseRowList
//
// RETURN: *ListNode, the rows of a folded table up to ']', an object each.
func (self *parser) parseRowList(c *cursor, rows *tableRows, path int) *ListNode {
	position := c.position()
	rowList := []Node{}
	c.skip(1)
	for {
		skipBlank(c)
		if self.stepForeign(c) {
			continue
		}
		if c.atEnd() || c.peek(0) == '}' {
			message := "unterminated table: ']' missing"
			if !c.atEnd() {
				message += " before '}'"
			}
			self.fault(SYNTAX, c.position(), message)
			break
		}
		if c.peek(0) == ']' {
			c.skip(1)
			break
		}
		if c.peek(0) == '@' {
			self.refusedSection(c, rows)
			continue
		}
		if c.peek(0) != '[' {
			self.fault(SYNTAX, c.position(), "a row of a table is written '[ ... ]', a cell per column")
			skipBlock(c, "]")
			continue
		}
		c.skip(1)
		line := c.iLine
		node := &ObjectNode{Position: c.position()}
		rowPath := self.child(path, fmt.Sprintf("i%d", len(rowList)))
		rowList = append(rowList, self.parseRow(c, rows, node, rowPath, owner{node, rowPath}, nil))
		if c.atEnd() || (c.iCol == 0 && c.iLine > line) {
			continue
		}
		if found, ok := restOfLineFree(c, ']'); ok && found != '}' && !foreignF(c.text, blankEnd(c.text, c.iCol)) {
			self.separatorFault(c, "a row", found)
			c.iCol = blankEnd(c.text, c.iCol)
			c.skipUnquoted()
		}
	}
	return &ListNode{rowList, position}
}

// parseRow
//
// RETURN: *ObjectNode, 'result' holding the cells up to ']' as the members the
// columns name; the cursor stands behind the '['. A CELL IS READ BY
// 'parseEntryOf', its column as the key: only so does a variant reach it
// (README H-86). 'own', 'in': as 'parseBodyInto' takes them.
func (self *parser) parseRow(c *cursor, rows *tableRows, result *ObjectNode, path int, own owner, in *section) *ObjectNode {
	begin := c.position()
	begin.Column--
	outer := self.scope
	self.scope = &scopeLink{object: result, outer: outer}
	defer func() { self.scope = outer }()
	here := newLevel()
	cellList := rows.cellList
	n := 0                // cells read
	faultF := rows.faultF // the count is not held against the row
	line := c.iLine
	for {
		skipBlank(c)
		if self.stepForeign(c) {
			continue
		}
		if c.peek(0) == ']' {
			c.skip(1)
			break
		}
		lostF := c.iLine > line && self.rowBegins(c, faultF || n >= len(cellList))
		if c.atEnd() || c.peek(0) == '}' || lostF {
			//  THE NEXT ROW, or what holds the table, begins: the ']' is
			//  missing -- said once, and never where a fault ate it.
			if !(lostF && faultF && !rows.faultF) {
				self.fault(SYNTAX, begin, "unterminated row: ']' missing")
			}
			if lostF {
				c.restore(place{c.iLine, 0})
			}
			faultF = true
			break
		}
		faultN := len(self.faultList)
		before := c.saved()
		line = c.iLine
		var cell *tableCell
		if n < len(cellList) {
			cell = cellList[n]
		}
		if c.peek(0) == '@' {
			self.refusedSection(c, rows)
		} else if cell == nil {
			if n >= len(cellList) && !faultF {
				self.fault(SYNTAX, c.position(), fmt.Sprintf("the row has more cells than the table columns (%d)", len(cellList)))
			}
			loud := self.faultList
			self.faultList = nil
			self.quiet++
			self.parseValue(c, true, 0)
			self.faultList = loud
			self.quiet--
		} else if in == nil {
			self.parseEntryOf(c, result, path, nil, own, here, cell, nil)
		} else {
			self.parseSectionEntry(c, in, path, own, here, cell, nil)
		}
		n++
		if c.saved() == before {
			c.skip(1)
		} else if len(self.faultList) == faultN && !c.atEnd() {
			found, ok := restOfLineFree(c, ']')
			if self.stepForeign(c) {
				if again, still := restOfLineFree(c, ']'); still && again != '}' {
					c.skipUnquoted()
				}
			} else if ok && found != '}' {
				self.separatorFault(c, "a cell", found)
				c.iCol = blankEnd(c.text, c.iCol)
				c.skipUnquoted()
			}
		}
		if len(self.faultList) > faultN {
			faultF = true
		}
	}
	if n < len(cellList) && !faultF {
		lacking := []string{}
		for _, cell := range cellList[n:] {
			lacking = append(lacking, "'"+cell.key+"'")
		}
		self.fault(SYNTAX, begin, fmt.Sprintf("the row lacks %s; a cell that holds nothing is written 'null'", strings.Join(lacking, ", ")))
	}
	return result
}

// rowBegins
//
// RETURN: bool, what begins at the cursor is the table's next row and no cell:
// 'key: [' -- or a bare '[' where 'bareF' says that no cell is due: behind a
// fault, behind the last column. The cursor stays.
func (self *parser) rowBegins(c *cursor, bareF bool) bool {
	ch := c.peek(0)
	if ch == '[' {
		return bareF
	}
	if ch == endRune || ch == '\n' || strings.ContainsRune("]}@$!~{", ch) {
		return false
	}
	begin, loud := c.saved(), self.faultList
	self.faultList = nil
	self.quiet++
	_, found := self.parseKey(c)
	self.faultList = loud
	self.quiet--
	text := c.text
	k := blankEnd(text, c.iCol)
	c.restore(begin)
	if !found || k >= len(text) || text[k] != ':' {
		return false
	}
	k = blankEnd(text, k+1)
	return k < len(text) && text[k] == '['
}

// refusedSection
//
// RETURN: nothing. A variant section stands inside the folded table of 'rows':
// a fault that names the form that adapts it, and the section is stepped over
// (README H-86).
func (self *parser) refusedSection(c *cursor, rows *tableRows) {
	k := c.iCol + 1
	for k < len(c.text) && (c.text[k] >= 'A' && c.text[k] <= 'Z' || c.text[k] >= '0' && c.text[k] <= '9' || c.text[k] == '_' || c.text[k] == '.') {
		k++
	}
	named := string(c.text[c.iCol:k])
	if rows.listF {
		self.fault(SYNTAX, c.position(), fmt.Sprintf("a table holds rows only; a variant adapts the list of rows from outside, as a whole: '%s { <table> [ ... ]: [ ... ] }'", named))
	} else {
		self.fault(SYNTAX, c.position(), fmt.Sprintf("a table holds rows only; a variant adapts a cell from outside: '%s { <table> { <row> { <column>: ... } } }'", named))
	}
	skipBlock(c, "}]")
}

// skipBlock
//
// RETURN: nothing. Steps over what is left of a faulty entry as 'skipEntry'
// does -- and over the '{ }' and '[ ]' it opens, over as many lines as they
// take, texts and comments passed over.
func skipBlock(c *cursor, closerSet string) {
	depth := 0
	for !c.atEnd() {
		text, k := c.text, c.iCol
	scan:
		for k < len(text) {
			switch ch := text[k]; {
			case ch == '"':
				for k++; k < len(text) && text[k] != '"'; k++ {
					if text[k] == '\\' {
						k++
					}
				}
			case ch == '#' || hasPrefixAt(text, k, "//"):
				break scan
			case ch == '{' || ch == '[':
				depth++
			case ch == '}' || ch == ']':
				if depth == 0 && strings.ContainsRune(closerSet, ch) {
					c.iCol = k
					return
				}
				depth--
			case ch == ',' && depth <= 0:
				c.iCol = k
				return
			}
			k++
		}
		c.skipLine()
		if depth <= 0 {
			return
		}
	}
}

// generalValue
//
// RETURN: Node, the value that '{name}' names in the section's entry for 'name'
// (ruled 2026-12-21): what the object states generally ABOVE the section (H-23)
// -- or, where the entry is read in the general key's place, the value standing
// there; nil, none.
func (self *parser) generalValue(name string, own owner) Node {
	if self.selfValue != nil && self.selfValue.key == name {
		return self.selfValue.general
	}
	stated := own.object
	if stated == nil {
		//  An object in a section: its general object is the value the
		//  enclosing entry names, the innermost in scope.
		at := self.scope
		for at != nil && !at.selfF {
			at = at.outer
		}
		if at != nil {
			stated, _ = at.general.(*ObjectNode)
		}
	}
	if stated != nil {
		if entry := stated.Get(name); entry != nil {
			return entry.Node
		}
	}
	return nil
}

// overridden
//
// RETURN: nothing. The entry beginning at 'begin' states the member 'member' of
// 'object', at 'path', that a section applying overrides: the statement is read
// into nothing -- its faults remain faults -- and, where the member is stated
// the first time, THE ENTRY OF THE DEEPEST SECTION THAT APPLIES IS READ HERE,
// with the scope of this place: every relation below sees the variant's value
// (README H-73). Its faults were said where the section stands; here it is read
// without a word, '{name}' standing for the general value.
func (self *parser) overridden(c *cursor, begin place, entryScope *scopeLink, entryPath int, object *ObjectNode, path, member int,
	nameList []string, cell *tableCell, rows *tableRows) {
	scope := self.scope
	c.restore(begin)
	self.discard++
	general := &ObjectNode{Position: c.position()}
	self.scope = entryScope
	self.parseEntryOf(c, general, entryPath, nil, owner{general, entryPath}, newLevel(), cell, rows)
	self.discard--
	if self.vary.applied[member] {
		return
	}
	self.vary.applied[member] = true
	//  THE GENERAL VALUE: the statement just read into nothing holds it,
	//  perhaps down a path.
	var held Node = general
	for _, further := range nameList {
		object, isObject := held.(*ObjectNode)
		held = nil
		if !isObject {
			break
		}
		if entry := object.Get(further); entry != nil {
			held = entry.Node
		}
	}
	picked := self.vary.pickDb[member]
	after, loud, outer := c.saved(), self.faultList, self.around
	c.restore(picked.begin)
	self.scope, self.around, self.faultList = scope, picked.context, nil
	self.selfValue = &scopeLink{selfF: true, key: nameList[len(nameList)-1], general: held}
	self.mute++
	self.parseEntryOf(c, object, picked.bodyPath,
		&section{path, nil, picked.bodyPath, picked.depth, picked.context, false}, owner{object, path}, newLevel(), picked.cell, nil)
	self.mute--
	self.selfValue, self.around, self.faultList = nil, outer, loud
	c.restore(after)
}

// sectionWord
//
// RETURN: string, the variant named behind the '@' at the cursor, "" where none
// is; it is stepped over, and the blanks behind it. 'step' steps over a foreign
// character behind the '@'.
func sectionWord(c *cursor, step func()) string {
	c.skip(1)
	step()
	word := ""
	if c.iCol < len(c.text) {
		word = sectionPathRe.FindString(string(c.text[c.iCol:]))
	}
	c.iCol = blankEnd(c.text, c.iCol+len(word))
	return word
}

// sectionFault
//
// RETURN: string, what is wrong with a section for the variant 'word' at this
// place; "", nothing.
func (self *parser) sectionFault(word string, here *level) string {
	if word == "" {
		return "'@' alone names no variant: a section is '@<NAMESPACE>.<VARIANT> { ... }'"
	}
	namespace := namespaceOf(word)
	if namespace == word {
		full := self.declaredWhere("'@", "'", func(v string) bool { return strings.HasSuffix(v, "."+word) })
		if full == nil {
			full = []string{"'@<NAMESPACE>." + word + "'"}
		}
		return fmt.Sprintf("'@%s' names no variant: a section names a variant with its namespace, %s", word, strings.Join(full, " or "))
	}
	if !self.declaredSet[word] {
		member := self.declaredWhere("@", "", func(v string) bool { return strings.Contains(v, ".") && namespaceOf(v) == namespace })
		if member == nil {
			return fmt.Sprintf("'@%s' is not declared: 'variants [ ... ]' above declares no namespace '%s'", word, namespace)
		}
		return fmt.Sprintf("'@%s' is not declared; '%s' has %s", word, namespace, strings.Join(member, ", "))
	}
	if here.first != "" && namespaceOf(here.first) != namespace {
		return fmt.Sprintf("'@%s' stands beside '@%s': the sections of one level select within one namespace", word, here.first)
	}
	if _, stands := here.sectionDb[word]; stands {
		return fmt.Sprintf("'@%s' stands twice at this level", word)
	}
	root, _, _ := strings.Cut(word, ".")
	for at := self.around; at != nil; at = at.outer {
		if outerRoot, _, _ := strings.Cut(at.word, "."); outerRoot != root {
			continue
		}
		if !strings.HasPrefix(word, at.word+".") {
			return fmt.Sprintf("'@%s' inside '@%s' can never apply", word, at.word)
		}
		break
	}
	return ""
}

// parseSection
//
// RETURN: nothing; the variant section '@NAMESPACE.NAME { ... }' at the cursor
// was read, at the level 'here' of the body 'path'; its entries belong to
// 'own'. It applies where its variant is read for and every section around it
// applies; every section is read for its faults in every reading (README H-70
// .. H-74).
func (self *parser) parseSection(c *cursor, own owner, path int, here *level) {
	position := c.position()
	foreignSaidF := false
	step := func() { foreignSaidF = self.stepForeign(c) || foreignSaidF }
	word := sectionWord(c, step)
	step()
	//  A VARIANT RELATION (ruled 2026-12-21): '@OS.MACOS : @OS.BSD { ... }' --
	//  here MACOS reads as BSD does, and as its own entries say.
	base, relatesF, basePosition := "", false, position
	if c.peek(0) == ':' {
		relatesF = true
		c.skip(1)
		c.iCol = blankEnd(c.text, c.iCol)
		step()
		basePosition = c.position()
		if c.peek(0) == '@' {
			base = sectionWord(c, func() {})
			step()
		}
	}
	if c.peek(0) != '{' {
		if word == "" {
			word = "<NAMESPACE>.<VARIANT>"
		}
		if !foreignSaidF {
			self.fault(SYNTAX, c.position(), fmt.Sprintf("a variant section is written '@%s { ... }'", word))
		}
		c.skipEntry("}")
		return
	}
	c.skip(1)
	begin := c.saved()
	wrong := self.sectionFault(word, here)
	if wrong != "" {
		self.fault(SYNTAX, position, wrong)
		base = ""
	} else if relatesF {
		_, standsF := here.sectionDb[base]
		faulty := ""
		switch {
		case base == "":
			faulty = fmt.Sprintf("'@%s :' relates to a section: '@%s : @<NAMESPACE>.<VARIANT> { ... }'", word, word)
		case namespaceOf(base) != namespaceOf(word):
			faulty = fmt.Sprintf("'@%s' lies in another namespace than '@%s': a variant relates to one of its own namespace", base, word)
		case !standsF:
			faulty = fmt.Sprintf("'@%s : @%s': no section '@%s' stands above at this level; a variant relates to one stated before it",
				word, base, base)
		}
		if faulty != "" {
			self.fault(SYNTAX, basePosition, faulty)
			base = ""
		}
	}
	bodyPath := self.child(path, "@"+word)
	if wrong == "" {
		if here.first == "" {
			here.first = word
		}
		here.sectionDb[word] = levelSection{begin, bodyPath, base}
		self.seen[word] = true
	}
	applies := wrong == "" && self.vary != nil && self.discard == 0 && self.vary.nameSet[word] &&
		(self.around == nil || self.around.applies)
	if applies {
		self.triggered[word] = true
	}
	outer, depth := self.around, 1
	if outer != nil {
		depth = outer.depth + 1
	}
	self.around = &around{outer, word, applies, depth}
	context := self.around
	if applies && !self.vary.applyF {
		//  THE SECTIONS IT RELATES TO apply here as well, beneath it: read again
		//  in silence, picking, each a step shallower than the one that names it.
		after, loud := c.saved(), self.faultList
		self.mute++
		for k := 1; base != ""; k++ {
			further := here.sectionDb[base]
			c.restore(further.begin)
			self.parseBodyInto(c, '}', &ObjectNode{Position: position}, further.path, own,
				&section{own.path, &ObjectNode{Position: position}, further.path, float64(depth) - float64(k)/1000, context, true})
			base = further.base
		}
		self.mute--
		self.faultList = loud
		self.quiet--
		c.restore(after)
	}
	body := &ObjectNode{Position: position}
	self.parseBodyInto(c, '}', body, bodyPath, own,
		&section{own.path, body, bodyPath, float64(depth), context, applies && !self.vary.applyF})
	self.around = outer
}

// refusedPrefix marks a list of a declaration whose name was refused, or is
// missing: its names declare nothing.
const refusedPrefix = "?"

// declaration
//
// RETURN: nothing; 'variants [ ... ]' was read at the cursor (behind the key)
// -- a tree of names, '@' before each namespace -- into 'declared' where it is
// the text's one declaration at its outermost level ('topF'); read for its
// faults alone, else (README H-70).
func (self *parser) declaration(c *cursor, keyPosition Position, topF bool) {
	if c.peek(0) == ':' {
		c.skip(1)
		c.iCol = blankEnd(c.text, c.iCol)
		self.stepForeign(c)
	}
	if c.peek(0) != '[' {
		self.fault(SYNTAX, keyPosition, "'variants' declares the variants of a text: 'variants [ @OS [ WINDOWS, LINUX ] ]'")
		c.skipEntry("}")
		return
	}
	if !topF {
		self.fault(SYNTAX, keyPosition, "'variants' is declared at the outermost level of a text")
	} else if self.declaredF {
		self.fault(SYNTAX, keyPosition, "'variants' is declared once in a text")
	}
	keepF := topF && !self.declaredF
	self.declaredF = self.declaredF || keepF
	c.skip(1)
	//  THE LISTS OPEN, innermost last: the path they declare members of, "" the
	//  outermost. 'last' is the name just read, "" where none was.
	open, last, bare, barePosition := []string{""}, "", "", keyPosition
	for {
		skipBlank(c)
		if self.stepForeign(c) {
			continue
		}
		if c.atEnd() {
			self.fault(SYNTAX, c.position(), "unterminated declaration: ']' missing")
			return
		}
		ch, position := c.peek(0), c.position()
		if ch != '[' && bare != "" {
			self.fault(SYNTAX, barePosition, fmt.Sprintf("'@%s' declares no variant: '@%s [ <NAME>, ... ]'", bare, bare))
			bare = ""
		}
		if ch == ']' {
			c.skip(1)
			last = ""
			if open = open[:len(open)-1]; len(open) == 0 {
				return
			}
			continue
		}
		if ch == '[' {
			c.skip(1)
			if last == "" {
				self.fault(SYNTAX, position, "'[' follows a name: '<NAME> [ ... ]'")
				last = refusedPrefix
			}
			open = append(open, last)
			last, bare = "", ""
			continue
		}
		prefix := open[len(open)-1]
		if ch == '@' {
			c.skip(1)
			self.stepForeign(c)
		}
		word := ""
		if c.iCol < len(c.text) {
			word = variantNameRe.FindString(string(c.text[c.iCol:]))
		}
		if word == "" {
			self.fault(SYNTAX, position, whatItIs(c.peekText())+" cannot stand in 'variants [ ... ]'")
			c.skip(1)
			last = ""
			continue
		}
		c.skip(len(word))
		last = refusedPrefix
		switch {
		case prefix == refusedPrefix: // inside a list already refused
		case !variantWrittenRe.MatchString(word):
			self.fault(SYNTAX, position, fmt.Sprintf("'%s': a variant is written in capitals, digits and '_'", word))
		case prefix == "" && ch != '@':
			self.fault(SYNTAX, position, fmt.Sprintf("'%s': a namespace is written '@%s'", word, word))
		case prefix != "" && ch == '@':
			self.fault(SYNTAX, position, fmt.Sprintf("'@%s': a member is written without '@'", word))
		default:
			last = word
			if prefix == "" {
				bare, barePosition = word, position
			} else {
				last = prefix + "." + word
			}
			if keepF && self.ownDeclared[last] {
				self.fault(SYNTAX, position, fmt.Sprintf("'@%s' is declared twice", last))
			} else if keepF {
				//  A NAME A TABLE HANDED IN DECLARES TOO is the same name: the
				//  declarations meet, they do not collide.
				self.ownDeclared[last] = true
				self.declare(last)
			}
		}
		k := blankEnd(c.text, c.iCol)
		if k < len(c.text) && !strings.ContainsRune(",[]#", c.text[k]) && !foreignF(c.text, k) && !hasPrefixAt(c.text, k, "//") {
			self.fault(SYNTAX, position, "after a name stands ',', '[', ']' or the line's end, not "+whatItIs(string(c.text[k])))
			c.iCol = k
			c.skipUnquoted()
		}
	}
}

// parseKey
//
// RETURN: (string, true), the key; ("", false), no key stands here (fault
// recorded).
func (self *parser) parseKey(c *cursor) (string, bool) {
	if c.peek(0) == '"' {
		begin := c.position()
		if c.peek(1) == '"' && c.peek(2) == '"' {
			self.fault(SYNTAX, begin, "a text of several lines is no key: a key stands in one pair of double quotes")
			return "", false
		}
		key, found := self.parseQuoted(c, false)
		if found && key == "" {
			self.fault(SYNTAX, begin, "a key is not empty")
			return "", false
		}
		return key, found
	}
	text := bareKey(c.text, c.iCol)
	if len(text) == 0 || allIn(string(text), operatorSet) || string(text) == "$" {
		shown := string(text)
		if shown == "" {
			shown = c.peekText()
		}
		self.fault(SYNTAX, c.position(), "expected a key, found "+whatItIs(shown))
		return "", false
	}
	c.skip(len(text))
	return string(text), true
}

// parseValue
//
// RETURN: Node, the value here -- *ScalarNode, *ListNode or *ObjectNode;
// nil, nothing usable stands here (fault recorded). 'inListF' says an
// empty value is a fault rather than null; 'path' names it from the document.
func (self *parser) parseValue(c *cursor, inListF bool, path int) Node {
	skipSpace(c)
	position := c.position()
	switch ch := c.peek(0); {
	case ch == '{':
		c.skip(1)
		return self.parseBody(c, '}', path)
	case ch == '[':
		c.skip(1)
		return self.parseList(c, position, path)
	case ch == '~' && c.peek(1) == '[':
		if node := self.parseJoined(c, position, path); node != nil {
			return node
		}
		return nil
	case ch == '"' && c.peek(1) == '"' && c.peek(2) == '"':
		if value, found := self.parseTripleQuoted(c); found {
			return &ScalarNode{value, position}
		}
		return nil
	case ch == '"':
		if value, found := self.parseQuoted(c, false); found {
			return &ScalarNode{value, position}
		}
		return nil
	case ch == '$' && c.peek(1) == '"':
		if node := self.parseTemplate(c, position); node != nil {
			return node
		}
		return nil
	case ch == '!' && c.peek(1) == '{':
		if node := self.parseDerived(c, position); node != nil {
			return node
		}
		return nil
	case ch == '!' && c.peek(1) == '"':
		//  '!"..."', the expression's former spelling: refused, naming the
		//  one it has now (ruled 2026-12-21).
		k := c.iCol + 2
		for k < len(c.text) && c.text[k] != '"' {
			if c.text[k] == '{' {
				close := referenceEnd(c.text, k)
				if close < 0 {
					k = len(c.text)
					break
				}
				k = close
			}
			k++
		}
		self.fault(SYNTAX, position, "an expression is written '!{ ... }', not '!\"...\"'")
		if k < len(c.text) {
			c.iCol = k + 1
		} else {
			c.iCol = len(c.text)
		}
		return nil
	case ch == '$' && c.peek(1) == '{':
		self.fault(REFUSED, position, "substitutions '${...}' do not exist here: a specification refers to nothing outside its file")
		c.skipEntry("}]")
		return nil
	}
	if node := self.parseBare(c, position, inListF); node != nil {
		return node
	}
	return nil
}

// parseList
//
// RETURN: *ListNode, the items up to ']'.
func (self *parser) parseList(c *cursor, position Position, path int) *ListNode {
	itemList := []Node{}
	for {
		skipBlank(c)
		if self.stepForeign(c) {
			continue
		}
		if c.atEnd() {
			self.fault(SYNTAX, c.position(), "unterminated list: ']' missing")
			break
		}
		ch := c.peek(0)
		if ch == ']' {
			c.skip(1)
			break
		} else if ch == ',' {
			c.skip(1)
			continue
		} else if ch == '}' {
			//  A BRACE CLOSES THE OBJECT AROUND THE LIST: the ']' was
			//  forgotten. Said once, and the brace left to its owner.
			self.fault(SYNTAX, c.position(), "unterminated list: ']' missing before '}'")
			break
		}
		beforeLine, beforeCol := c.iLine, c.iCol
		item := self.parseValue(c, true, self.child(path, fmt.Sprintf("i%d", len(itemList))))
		if item != nil {
			itemList = append(itemList, item)
			self.itemEndF(c)
		} else if c.iLine == beforeLine && c.iCol == beforeCol {
			//  NO VALUE READ AND NOTHING CONSUMED: step over the character
			//  the value refused, or the loop never ends.
			c.skip(1)
		}
	}
	return &ListNode{itemList, position}
}

// itemEndF
//
// RETURN: bool, what follows an item on its line may; false, not: one fault, the
// junk stepped over to the next ',', closer or line end (python hwucon,
// 2026-12-20).
func (self *parser) itemEndF(c *cursor) bool {
	if c.atEnd() {
		return true
	}
	if self.stepForeign(c) {
		if found, ok := restOfLineFree(c, ']'); ok && found != '}' {
			c.skipUnquoted()
		}
		return false
	}
	found, ok := restOfLineFree(c, ']')
	if !ok || found == '}' {
		return true
	}
	self.separatorFault(c, "an item", found)
	c.iCol = blankEnd(c.text, c.iCol)
	c.skipUnquoted()
	return false
}

// parseJoined
//
// RETURN: *ListNode, the LIST RELATION '~[ ... ]' (ruled 2026-12-21): the items
// in the order written, every '{name}' replaced by the items of the LIST the
// key 'name' holds above this place; nil, it is faulty (faults recorded). It
// joins, and nothing else.
func (self *parser) parseJoined(c *cursor, position Position, path int) *ListNode {
	c.skip(2)
	itemList, faultyF := []Node{}, false
	for {
		skipBlank(c)
		if self.stepForeign(c) {
			faultyF = true
			continue
		}
		if c.atEnd() {
			self.fault(SYNTAX, c.position(), "unterminated list: ']' missing")
			return nil
		}
		switch ch := c.peek(0); ch {
		case ']':
			c.skip(1)
			if faultyF {
				return nil
			}
			return &ListNode{itemList, position}
		case ',':
			c.skip(1)
			continue
		case '}':
			self.fault(SYNTAX, c.position(), "unterminated list: ']' missing before '}'")
			return nil
		case '{':
			at, line := c.position(), c.lineList[c.iLine]
			n, found, next := self.nameAt(c.text, c.iCol, func(i int) Position { return Position{line.Line, line.ColumnOffset + i + 1} })
			c.iCol = next
			if !found {
				faultyF = true
			} else if node := self.lookup(n); node == nil {
				self.fault(SYNTAX, at, self.notFound(n))
				faultyF = true
			} else if list, isList := node.(*ListNode); isList {
				itemList = append(itemList, list.ItemList...)
			} else {
				self.fault(SYNTAX, at, fmt.Sprintf("'{%s}' holds %s; a list relation joins lists only", n.shown, kindText(node)))
				faultyF = true
			}
		default:
			before := c.saved()
			item := self.parseValue(c, true, self.child(path, fmt.Sprintf("i%d", len(itemList))))
			if item == nil {
				faultyF = true
				if c.saved() == before {
					c.skip(1)
				}
				continue
			}
			itemList = append(itemList, item)
		}
		if !self.itemEndF(c) {
			faultyF = true
		}
	}
}

// parseTripleQuoted
//
// RETURN: (string, true), the text between three double quotes and the next
// three, over as many lines as it takes, AS WRITTEN (no escape resolved),
// then laid out as a docstring is ('cleandoc'); ("", false), no closing
// three quotes stand before the text's end (fault recorded).
func (self *parser) parseTripleQuoted(c *cursor) (string, bool) {
	begin := c.position()
	c.skip(3)
	var pieceList []string
	for !c.atEnd() {
		text := c.text
		end := -1
		for i := c.iCol; i+2 < len(text); i++ {
			if text[i] == '"' && text[i+1] == '"' && text[i+2] == '"' {
				end = i
				break
			}
		}
		if end >= 0 {
			pieceList = append(pieceList, string(text[c.iCol:end]))
			c.iCol = end + 3
			return cleandoc(strings.Join(pieceList, "\n")), true
		}
		if c.iCol < len(text) {
			pieceList = append(pieceList, string(text[c.iCol:]))
		} else {
			pieceList = append(pieceList, "")
		}
		c.skipLine()
	}
	self.fault(SYNTAX, begin, "unterminated triple-quoted string: closing '\"\"\"' missing")
	return "", false
}

// parseQuoted
//
// RETURN: (string, true), the string's content, escapes resolved;
// ("", false), the string is unterminated at its line's end (fault
// recorded).
func (self *parser) parseQuoted(c *cursor, referenceF bool) (string, bool) {
	//  With 'referenceF' (a template) what stands between '{' and its '}' is
	//  taken AS WRITTEN: there a double quote opens a key and ends no string.
	begin := c.position()
	text := c.text
	i := c.iCol + 1 // past the opening quote
	//  THE COMMON CASE -- no backslash -- is taken in one step.
	j := i
	for j < len(text) && text[j] != '"' && text[j] != '\\' && text[j] != '\n' && !(referenceF && text[j] == '{') {
		j++
	}
	if j < len(text) && text[j] == '"' {
		c.iCol = j + 1
		return string(text[i:j]), true
	}
	var piece strings.Builder
	faultyF := false
	for {
		if i >= len(text) {
			self.fault(SYNTAX, begin, "unterminated string")
			c.iCol = i
			return "", false
		}
		switch ch := text[i]; ch {
		case '"':
			c.iCol = i + 1
			if faultyF {
				return "", false
			}
			return piece.String(), true
		case '\\':
			if i+1 < len(text) {
				escaped := text[i+1]
				if resolved, found := escapeDb[escaped]; found {
					piece.WriteRune(resolved)
				} else {
					//  NO ESCAPE: '\q', '\u00e9', 'C:\data' (intend/61 #1).
					line := c.lineList[c.iLine]
					self.fault(SYNTAX, Position{line.Line, line.ColumnOffset + i + 1},
						fmt.Sprintf("'\\%c' is no escape; a backslash is written '\\\\'", escaped))
					faultyF = true
				}
			}
			i += 2
		case '{':
			if !referenceF {
				piece.WriteRune(ch)
				i++
			} else if i+1 < len(text) && text[i+1] == '{' {
				piece.WriteString("{{")
				i += 2
			} else if end := referenceEnd(text, i); end < 0 {
				line := c.lineList[c.iLine]
				self.fault(SYNTAX, Position{line.Line, line.ColumnOffset + i + 1}, "'{' opens no name: '}' missing; a brace is written '{{'")
				c.iCol = len(text)
				return "", false
			} else {
				piece.WriteString(string(text[i : end+1]))
				i = end + 1
			}
		default:
			piece.WriteRune(ch)
			i++
		}
	}
}

// parseBare
//
// RETURN: *ScalarNode, the bare token here: a boolean, a number, or a
// spelling of nothing -- nothing at all, outside a list, is null; nil, the
// token is none of those (fault recorded): a string value is written in
// double quotes.
func (self *parser) parseBare(c *cursor, position Position, inListF bool) *ScalarNode {
	raw := string(tokenAt(c.text, c.iCol))
	//  A SIGN STANDING APART from its digits: '- 0.12'.
	if raw == "+" || raw == "-" {
		text := c.text
		after := string(tokenAt(text, blankEnd(text, c.iCol+1)))
		//  The two must make ONE number: '- -1.5e3' does not (python hwucon).
		if after != "" && number(after) != notAToken && number(raw+after) != notAToken {
			c.iCol = blankEnd(text, c.iCol+1) + len([]rune(after))
			joined := number(raw + after)
			if r, ok := joined.(outOfRange); ok {
				self.fault(SYNTAX, position, r.message)
				return nil
			}
			return &ScalarNode{joined, position}
		}
	}
	if strings.HasPrefix(raw, "${") {
		self.fault(REFUSED, c.position(), "substitutions '${...}' do not exist here")
		c.skipEntry("}]")
		return nil
	}
	if i := strings.Index(raw, "//"); i != -1 {
		raw = raw[:i]
	}
	begin := c.iCol
	c.skip(len([]rune(raw)))
	if raw == "" {
		//  NO VALUE STANDS HERE, in a list or behind a key: an empty value is
		//  no 'null' (python hwucon, 2026-12-20).
		self.fault(SYNTAX, position, "expected a value, found "+whatItIs(string(c.peek(0))))
		c.skipUnquoted()
		return nil
	}
	if remedy, found := retiredDb[raw]; found {
		self.fault(SYNTAX, position, fmt.Sprintf("'%s' is no value here: write %s", raw, remedy))
		c.skipUnquoted()
		return nil
	}
	value := interpret(raw)
	if value == notAToken {
		//  WHAT HOCON READS AS ONE UNQUOTED STRING is one fault, named whole.
		c.skipUnquoted()
		if k := foreignIndex(c.text, begin, c.iCol); k >= 0 {
			self.sayForeign(c, k)
			return nil
		}
		shown := strings.TrimRight(string(c.text[begin:c.iCol]), " \t")
		self.fault(SYNTAX, position, fmt.Sprintf("a string is written in double quotes: \"%s\"", shown))
		return nil
	}
	if r, ok := value.(outOfRange); ok {
		self.fault(SYNTAX, position, r.message)
		c.skipUnquoted()
		return nil
	}
	return &ScalarNode{value, position}
}

// interpret
//
// RETURN: any, what the bare text says -- nil for the spellings of
// nothing, a bool, a number; notAToken where it is no bare token at all
// (an unquoted string, and this language has none).
func interpret(raw string) any {
	if nullSet[raw] {
		return nil
	}
	if value, found := boolDb[raw]; found {
		return value
	}
	return number(raw)
}

// EVERY INTEGER IS 64-BIT SIGNED (intend/61): a decimal is a VALUE in the
// range; hexadecimal, binary and octal are 64-BIT PATTERNS in two's
// complement (0xFFFF_FFFF_FFFF_FFFF is -1); a float beyond a double is a
// fault, never Inf.
const operatorSet = "+-*/!%&|^~<>="
const delimiterSet = ",:;[]{}()"

var rangeText = fmt.Sprintf("(%d .. %d)", int64(math.MinInt64), int64(math.MaxInt64))

// outOfRange is a number no value holds, with the fault's message.
type outOfRange struct{ message string }

// AsUnsigned64
//
// RETURN: (uint64, true), the UNSIGNED reading of an integer -- its 64-bit
// two's complement pattern, -1 reads 18446744073709551615 (intend/61 o-6);
// (0, false) where 'value' is no integer.
func AsUnsigned64(value any) (uint64, bool) {
	if n, ok := value.(int64); ok {
		return uint64(n), true
	}
	return 0, false
}

// allIn
//
// RETURN: bool, 'text' is not empty and every character is in 'set'.
func allIn(text, set string) bool {
	if text == "" {
		return false
	}
	for _, c := range text {
		if !strings.ContainsRune(set, c) {
			return false
		}
	}
	return true
}

// whatItIs
//
// RETURN: string, 'text' named as what it is where a key was expected.
func whatItIs(text string) string {
	switch {
	case text == "$":
		return "the template sign '$'"
	case allIn(text, operatorSet):
		return "the operator '" + text + "'"
	case allIn(text, delimiterSet):
		return "the delimiter '" + text + "'"
	}
	return "'" + text + "'"
}

// integer
//
// RETURN: any, 'value' as an int64 where it lies in 64-bit signed; an
// outOfRange else.
func integer(raw string, value *big.Int) any {
	if value.IsInt64() {
		return value.Int64()
	}
	return outOfRange{fmt.Sprintf("'%s' lies beyond the 64-bit signed integers %s", raw, rangeText)}
}

// number
//
// RETURN: any, the number the text spells -- int64 or float64 -- in
// whatever radix it spells it; '_' is a visual helper and enters no value.
// outOfRange, a number no value holds; notAToken, the text spells no number.
func number(raw string) any {
	body, sign := raw, int64(1)
	if strings.HasPrefix(raw, "+") || strings.HasPrefix(raw, "-") {
		body = raw[1:]
	}
	if strings.HasPrefix(raw, "-") {
		sign = -1
	}
	prefix := body
	if len(prefix) > 2 {
		prefix = body[:2]
	}
	if prefix == "0r" || prefix == "0R" {
		value, found := roman(body[2:])
		if !found {
			return notAToken // a refusal is a refusal: it must not be signed
		}
		return sign * int64(value)
	}
	if radix, found := radixDb[prefix]; found {
		digitText, ok := withoutHelper(body[2:], radixDigitDb[radix])
		if !ok {
			return notAToken
		}
		pattern, _ := new(big.Int).SetString(digitText, radix)
		if pattern.BitLen() > 64 {
			return outOfRange{fmt.Sprintf("'%s' has more than 64 bits", raw)}
		}
		if pattern.BitLen() == 64 { // two's complement: the top bit set
			pattern.Sub(pattern, new(big.Int).Lsh(big.NewInt(1), 64))
		}
		return integer(raw, pattern.Mul(pattern, big.NewInt(sign)))
	}
	if !decimalRe.MatchString(raw) {
		return notAToken
	}
	text := strings.ReplaceAll(raw, "_", "")
	if strings.ContainsAny(text, ".eE") {
		value, _ := strconv.ParseFloat(text, 64)
		if math.IsInf(value, 0) {
			return outOfRange{fmt.Sprintf("'%s' lies beyond the range of a float", raw)}
		}
		return value
	}
	value, _ := new(big.Int).SetString(text, 10)
	return integer(raw, value)
}

// ------------------------------------------ '$"..."' and '!{ ... }' (intend/61)

// name is what stands between the braces of a reference: 'shown' as
// written, 'path' the keys it names, outermost first.
type name struct {
	shown string
	path  []string
}

// key
//
// RETURN: string, the key the name stands for, as a fault says it.
func (self name) key() string { return strings.Join(self.path, ".") }

// member
//
// RETURN: *Entry, the member 'key' of 'objectNode': an entry of it first,
// then a key of its 'given { }' block; nil, neither.
func member(objectNode *ObjectNode, key string) *Entry {
	entry := objectNode.Get(key)
	if entry == nil && objectNode.private != nil {
		entry = objectNode.private.Get(key)
	}
	return entry
}

// lookup
//
// RETURN: Node, the value of the key the name stands for, stated ABOVE this
// place, looked up from the innermost object outwards -- THE FIRST NAME
// decides where the path begins; nil where none stands above.
func (self *parser) lookup(n name) Node {
	for at := self.scope; at != nil; at = at.outer {
		if at.selfF {
			//  In a section's entry '{key}' of its own key: the GENERAL value.
			if len(n.path) == 1 && n.path[0] == at.key {
				return at.general
			}
			continue
		}
		entry := member(at.object, n.path[0])
		if entry == nil {
			continue
		}
		for _, further := range n.path[1:] {
			o, isObject := entry.Node.(*ObjectNode)
			if !isObject {
				return nil
			}
			if entry = member(o, further); entry == nil {
				return nil
			}
		}
		return entry.Node
	}
	return nil
}

// notFound
//
// RETURN: string, the fault for the name 'n' that no key answers, naming the
// symbol tables handed in where the parse has any.
func (self *parser) notFound(n name) string {
	message := fmt.Sprintf("'{%s}': no key '%s' stands above, in this file", n.shown, n.key())
	for at := self.scope; at != nil; at = at.outer {
		if at.handedF {
			return message + ", nor in the symbol tables handed in"
		}
	}
	return message
}

// kindText
//
// RETURN: string, what a node holds, as a fault names it.
func kindText(node Node) string {
	switch n := node.(type) {
	case *ObjectNode:
		return "an object"
	case *ListNode:
		return "a list"
	case *ScalarNode:
		switch n.Value.(type) {
		case nil:
			return "nothing"
		case bool:
			return "a boolean"
		case int64:
			return "an integer"
		case float64:
			return "a float"
		}
	}
	return "a string"
}

// referenceEnd
//
// RETURN: int, the index of the '}' that closes the '{' at 'i'; inside the
// braces a double quote opens a KEY in quotes, which runs to its own
// closing quote. -1, it never closes.
func referenceEnd(text []rune, i int) int {
	k, n := i+1, len(text)
	if k < n && text[k] == '"' {
		k++
		for k < n && text[k] != '"' {
			if text[k] == '\\' {
				k += 2
			} else {
				k++
			}
		}
		if k >= n {
			return -1
		}
		k++
	}
	for k < n && text[k] != '}' {
		if text[k] == '"' {
			return -1
		}
		k++
	}
	if k < n {
		return k
	}
	return -1
}

// unescaped
//
// RETURN: (string, true), 'text' with a string's escapes resolved; ("",
// false), it holds a backslash that is no escape, or a double quote.
func unescaped(text []rune) (string, bool) {
	var out strings.Builder
	for k := 0; k < len(text); {
		switch text[k] {
		case '"':
			return "", false
		case '\\':
			if k+1 >= len(text) {
				return "", false
			}
			resolved, found := escapeDb[text[k+1]]
			if !found {
				return "", false
			}
			out.WriteRune(resolved)
			k += 2
		default:
			out.WriteRune(text[k])
			k++
		}
	}
	return out.String(), true
}

// nameAt
//
// RETURN: (name, true, next), the key named between '{' at 'i' and its '}',
// and the index behind the '}'; (name{}, false, next), none stands there
// (fault recorded) -- 'next' the text's end where it never closes. A NAME IS
// A KEY, WRITTEN AS A KEY IS WRITTEN (intend/61, ruled 2026-12-19).
func (self *parser) nameAt(text []rune, i int, placeOf func(int) Position) (name, bool, int) {
	end := referenceEnd(text, i)
	if end < 0 {
		self.fault(SYNTAX, placeOf(i), "'{' opens no name: '}' missing; a brace is written '{{'")
		return name{}, false, len(text)
	}
	if k := foreignIndex(text, i+1, end); k >= 0 {
		self.fault(SYNTAX, placeOf(k), foreignText(text[k]))
		return name{}, false, end + 1
	}
	shownRunes := text[i+1 : end]
	shown := string(shownRunes)
	var path []string
	if len(shownRunes) >= 2 && shownRunes[0] == '"' && shownRunes[len(shownRunes)-1] == '"' {
		if key, ok := unescaped(shownRunes[1 : len(shownRunes)-1]); ok && key != "" {
			path = []string{key}
		}
	} else if shown != "" && shownRunes[0] != ' ' && shownRunes[0] != '\t' && string(bareKey(shownRunes, 0)) == shown && !allIn(shown, operatorSet) {
		parts := strings.Split(shown, ".")
		ok := true
		for _, part := range parts {
			ok = ok && part != ""
		}
		if ok {
			path = parts
		}
	}
	if path == nil {
		self.fault(SYNTAX, placeOf(i), "'{"+shown+"}' names no key: between the braces stands a key and nothing else")
		return name{}, false, end + 1
	}
	return name{shown, path}, true, end + 1
}

// parseTemplate
//
// RETURN: *ScalarNode, the string '$"..."' or '$"""..."""' spells, every
// '{name}' replaced by the STRING the key 'name' holds above; nil where
// faulty (fault recorded). '{{' and '}}' are one brace.
func (self *parser) parseTemplate(c *cursor, position Position) *ScalarNode {
	beginLine, beginCol := c.iLine, c.iCol
	line := c.lineList[beginLine]
	c.skip(1)
	var text string
	var found bool
	placeOf := func(int) Position { return position }
	if c.peek(1) == '"' && c.peek(2) == '"' {
		text, found = self.parseTripleQuoted(c)
	} else {
		before := len(self.faultList)
		text, found = self.parseQuoted(c, true)
		if found && len(self.faultList) == before && c.iLine == beginLine && c.iCol-beginCol-3 == len([]rune(text)) {
			placeOf = func(i int) Position { return Position{line.Line, line.ColumnOffset + beginCol + 3 + i} }
		}
	}
	if !found {
		return nil
	}
	chars := []rune(text)
	var out strings.Builder
	faultyF := false
	for i := 0; i < len(chars); {
		ch := chars[i]
		twice := i+1 < len(chars) && chars[i+1] == ch
		switch {
		case ch == '{' && twice:
			out.WriteRune('{')
			i += 2
			continue
		case ch == '}' && twice:
			out.WriteRune('}')
			i += 2
			continue
		case ch == '}':
			self.fault(SYNTAX, placeOf(i), "a lone '}': a brace is written '}}'")
			faultyF = true
			i++
			continue
		case ch != '{':
			out.WriteRune(ch)
			i++
			continue
		}
		n, ok, next := self.nameAt(chars, i, placeOf)
		if !ok {
			faultyF = true
			i = next
			continue
		}
		node := self.lookup(n)
		if node == nil {
			self.fault(SYNTAX, placeOf(i), self.notFound(n))
			faultyF = true
		} else if s, isScalar := node.(*ScalarNode); isScalar {
			if v, isStr := s.Value.(string); isStr {
				out.WriteString(v)
			} else {
				self.fault(SYNTAX, placeOf(i), fmt.Sprintf("'{%s}' holds %s; a template fills in strings only", n.shown, kindText(node)))
				faultyF = true
			}
		} else {
			self.fault(SYNTAX, placeOf(i), fmt.Sprintf("'{%s}' holds %s; a template fills in strings only", n.shown, kindText(node)))
			faultyF = true
		}
		i = next
	}
	if faultyF {
		return nil
	}
	return &ScalarNode{out.String(), position}
}

// parseDerived
//
// RETURN: *ScalarNode, the INTEGER '!{ ... }' computes -- '+', '-', '*'
// and parentheses over integer literals of any radix and '{name}' of integer
// keys above, 64-bit signed at every step; nil where faulty (fault
// recorded). There is no division. THE BRACES BOUND IT (ruled 2026-12-21):
// it closes at the first '}' that closes no name, on this line or a later
// one; a line end inside is a blank.
func (self *parser) parseDerived(c *cursor, position Position) *ScalarNode {
	type piece struct{ at, line, column int }
	iLine, k := c.iLine, c.iCol+2
	joined := []rune{}
	pieceList := []piece{}
	for {
		if iLine >= c.lineN {
			self.fault(SYNTAX, position, "unterminated expression: '}' missing")
			c.iLine, c.iCol, c.text = iLine, 0, nil
			return nil
		}
		line := c.lineList[iLine]
		text := []rune(line.Text)
		start, end := k, -1
		for ; k < len(text); k++ {
			if text[k] == '}' {
				end = k
				break
			}
			if text[k] == '{' {
				close := referenceEnd(text, k)
				if close < 0 {
					self.fault(SYNTAX, Position{line.Line, line.ColumnOffset + k + 1}, "'{' opens no name: '}' missing")
					c.iLine, c.iCol = iLine, len(text)
					c.skipLine()
					return nil
				}
				k = close
			}
		}
		pieceList = append(pieceList, piece{len(joined), line.Line, line.ColumnOffset + start + 1})
		stop := len(text)
		if end >= 0 {
			stop = end
		}
		joined = append(joined, text[start:stop]...)
		if end >= 0 {
			c.iLine, c.iCol, c.text = iLine, end+1, text
			break
		}
		joined = append(joined, '\n')
		iLine, k = iLine+1, 0
	}
	d := &derived{text: joined, p: self,
		placeOf: func(i int) Position {
			q := pieceList[0]
			for _, r := range pieceList {
				if r.at <= i {
					q = r
				}
			}
			return Position{q.line, q.column + (i - q.at)}
		}}
	value := d.result()
	if value == nil {
		return nil
	}
	return &ScalarNode{value.Int64(), position}
}

// derived reads the expression of '!{ ... }' by recursive descent:
//
//	expression = term   { ("+" | "-") term }
//	term       = factor { "*" factor }
//	factor     = ("+" | "-") factor | "(" expression ")" | "{" name "}" | integer
type derived struct {
	text    []rune
	i       int
	p       *parser
	placeOf func(int) Position
	faultyF bool
}

var int64Min, int64Max = big.NewInt(math.MinInt64), big.NewInt(math.MaxInt64)

// result
//
// RETURN: *big.Int, the whole expression's value; nil where faulty.
func (self *derived) result() *big.Int {
	self.blank()
	if self.i >= len(self.text) {
		return self.fault(self.i, "an expression is empty")
	}
	value := self.expression()
	if value == nil {
		return nil
	}
	self.blank()
	if self.i < len(self.text) {
		return self.unexpected()
	}
	return value
}

// fault
//
// RETURN: nil; the expression's first fault recorded; where a foreign character
// stands at 'at', that is the fault (README H-83).
func (self *derived) fault(at int, message string) *big.Int {
	if foreignF(self.text, at) {
		message = foreignText(self.text[at])
	}
	if !self.faultyF {
		self.p.fault(SYNTAX, self.placeOf(at), message)
	}
	self.faultyF = true
	return nil
}

// unexpected
//
// RETURN: nil; the character here has no place.
func (self *derived) unexpected() *big.Int {
	if self.i >= len(self.text) {
		return self.fault(self.i, "the expression ends too early")
	}
	if self.text[self.i] == '/' {
		return self.fault(self.i, "'/' does not exist here: there is no division")
	}
	return self.fault(self.i, fmt.Sprintf("'%c' has no place in an expression", self.text[self.i]))
}

// blank
//
// RETURN: nothing; blanks were skipped.
func (self *derived) blank() {
	for self.i < len(self.text) && (self.text[self.i] == ' ' || self.text[self.i] == '\t' || self.text[self.i] == '\n') {
		self.i++
	}
}

// checked
//
// RETURN: *big.Int, 'value' where it lies in 64-bit signed; nil else.
func (self *derived) checked(at int, value *big.Int) *big.Int {
	if value.Cmp(int64Min) >= 0 && value.Cmp(int64Max) <= 0 {
		return value
	}
	return self.fault(at, "the expression leaves the 64-bit signed integers "+rangeText)
}

// expression
//
// RETURN: *big.Int, a sum of terms; nil where faulty.
func (self *derived) expression() *big.Int {
	value := self.term()
	for value != nil {
		self.blank()
		if self.i >= len(self.text) || (self.text[self.i] != '+' && self.text[self.i] != '-') {
			return value
		}
		at, sign := self.i, self.text[self.i]
		self.i++
		right := self.term()
		if right == nil {
			return nil
		}
		if sign == '+' {
			value = self.checked(at, new(big.Int).Add(value, right))
		} else {
			value = self.checked(at, new(big.Int).Sub(value, right))
		}
	}
	return nil
}

// term
//
// RETURN: *big.Int, a product of factors; nil where faulty.
func (self *derived) term() *big.Int {
	value := self.factor()
	for value != nil {
		self.blank()
		if self.i >= len(self.text) || self.text[self.i] != '*' {
			return value
		}
		at := self.i
		self.i++
		right := self.factor()
		if right == nil {
			return nil
		}
		value = self.checked(at, new(big.Int).Mul(value, right))
	}
	return nil
}

// factor
//
// RETURN: *big.Int, one factor; nil where faulty.
func (self *derived) factor() *big.Int {
	self.blank()
	if self.i >= len(self.text) {
		return self.unexpected()
	}
	at, ch := self.i, self.text[self.i]
	switch {
	case ch == '+' || ch == '-':
		self.i++
		value := self.factor()
		if value == nil || ch == '+' {
			return value
		}
		return self.checked(at, new(big.Int).Neg(value))
	case ch == '(':
		self.i++
		value := self.expression()
		if value == nil {
			return nil
		}
		self.blank()
		if self.i >= len(self.text) || self.text[self.i] != ')' {
			return self.fault(self.i, "'(' is not closed: ')' missing")
		}
		self.i++
		return value
	case ch == '{':
		n, ok, next := self.p.nameAt(self.text, at, self.placeOf)
		self.i = next
		if !ok {
			self.faultyF = true
			return nil
		}
		node := self.p.lookup(n)
		if node == nil {
			return self.fault(at, self.p.notFound(n))
		}
		if s, isScalar := node.(*ScalarNode); isScalar {
			if n, isInt := s.Value.(int64); isInt {
				return big.NewInt(n)
			}
		}
		return self.fault(at, fmt.Sprintf("'{%s}' holds %s; an expression computes with integers only", n.shown, kindText(node)))
	}
	end := at
	for end < len(self.text) && self.text[end] < 0x80 && (unicode.IsLetter(self.text[end]) || unicode.IsDigit(self.text[end]) || self.text[end] == '_' || self.text[end] == '.') {
		end++
	}
	if end == at {
		return self.unexpected()
	}
	raw := string(self.text[at:end])
	self.i = end
	switch value := number(raw).(type) {
	case notATokenType:
		return self.fault(at, fmt.Sprintf("'%s' is no integer", raw))
	case outOfRange:
		return self.fault(at, value.message)
	case float64:
		return self.fault(at, fmt.Sprintf("'%s' is a float; an expression computes with integers only", raw))
	case int64:
		return big.NewInt(value)
	}
	return self.fault(at, fmt.Sprintf("'%s' is no integer", raw))
}

// withoutHelper
//
// RETURN: (string, true), 'text' with every '_' removed; ("", false), the
// text carries no digit, a character that is no digit of 'digitSet', or an
// '_' that separates nothing.
func withoutHelper(text, digitSet string) (string, bool) {
	if text == "" || text[0] == '_' || text[len(text)-1] == '_' || strings.Contains(text, "__") {
		return "", false
	}
	stripped := strings.ReplaceAll(text, "_", "")
	if stripped == "" {
		return "", false
	}
	for _, c := range stripped {
		if !strings.ContainsRune(digitSet, c) {
			return "", false
		}
	}
	return stripped, true
}

// roman
//
// RETURN: (int, true), the number the roman numeral 'text' spells; (0,
// false), the text is no roman numeral -- 'IIII' and 'VX' among them: the
// form is the strict one.
func roman(text string) (int, bool) {
	if text == "" || !romanRe.MatchString(text) {
		return 0, false
	}
	total, previous := 0, 0
	character := []rune(text)
	for i := len(character) - 1; i >= 0; i-- {
		value := romanValueDb[character[i]]
		if value < previous {
			total -= value
		} else {
			total += value
		}
		previous = max(previous, value)
	}
	return total, true
}

// skipSpace
//
// RETURN: nothing; blanks and a comment on the current line were skipped.
func skipSpace(c *cursor) {
	text := c.text
	i := blankEnd(text, c.iCol)
	c.iCol = i
	if i < len(text) && (text[i] == '#' || hasPrefixAt(text, i, "//")) {
		c.skipLine()
	}
}

// skipBlank
//
// RETURN: nothing; blanks, line ends, commas and comments were skipped.
func skipBlank(c *cursor) {
	for c.iLine < c.lineN {
		text := c.text
		i := c.iCol
		for i < len(text) && (text[i] == ' ' || text[i] == '\t' || text[i] == ',') {
			i++
		}
		if i >= len(text) {
			c.skipLine()
			continue
		}
		c.iCol = i
		if text[i] == '#' || hasPrefixAt(text, i, "//") {
			c.skipLine()
			continue
		}
		return
	}
}

// cleandoc
//
// RETURN: string, 'doc' laid out as Python's 'inspect.cleandoc' lays out a
// docstring: tabs expanded (8), the indentation common to the lines after
// the first removed, the first line's leading blanks removed, blank lines
// at the beginning and the end dropped.
func cleandoc(doc string) string {
	lineList := strings.Split(expandTabs(doc), "\n")
	margin := math.MaxInt
	for _, line := range lineList[1:] {
		if content := len([]rune(strings.TrimLeft(line, " "))); content != 0 {
			margin = min(margin, len([]rune(line))-content)
		}
	}
	lineList[0] = strings.TrimLeft(lineList[0], " ")
	if margin < math.MaxInt {
		for i := 1; i < len(lineList); i++ {
			line := []rune(lineList[i])
			lineList[i] = string(line[min(margin, len(line)):])
		}
	}
	for len(lineList) != 0 && lineList[len(lineList)-1] == "" {
		lineList = lineList[:len(lineList)-1]
	}
	for len(lineList) != 0 && lineList[0] == "" {
		lineList = lineList[1:]
	}
	return strings.Join(lineList, "\n")
}

// expandTabs
//
// RETURN: string, 'text' with every tab replaced by the blanks up to the
// next column that is a multiple of 8 -- the column counted from the last
// '\n' or '\r', as Python's 'str.expandtabs()'.
func expandTabs(text string) string {
	var out strings.Builder
	column := 0
	for _, c := range text {
		switch c {
		case '\t':
			n := 8 - column%8
			out.WriteString(strings.Repeat(" ", n))
			column += n
		case '\n', '\r':
			out.WriteRune(c)
			column = 0
		default:
			out.WriteRune(c)
			column++
		}
	}
	return out.String()
}
