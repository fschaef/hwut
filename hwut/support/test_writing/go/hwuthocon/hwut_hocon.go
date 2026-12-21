// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// Package hwuthocon parses THE HOCON SUBSET of the specification language
// into the ANNOTATED TREE -- the port of 'python/hwut_hocon.py'
// (README-hwut_hocon.txt): every key, every value and every block carries
// its file-relative position.
//
//	document, faultList := hwuthocon.Parse([]hwuthocon.SourceLine{
//	    {Text: "a: 1", Line: 1}, {Text: `b: "x"`, Line: 2}}, "f.hocon")
//	entry := document.Get("a")          // entry.Node.(*hwuthocon.ScalarNode).Value == int64(1)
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
//	Python's '\s'       is Unicode's white space: 'pytext.IsSpace'
//
// _____________________________________________________________________________
package hwuthocon

import (
	"fmt"
	"math"
	"math/big"
	"regexp"
	"strconv"
	"strings"
	"unicode"

	"hwut/support/test_writing/go/pytext"
)

// EParseFault is the kind of a fault.
type EParseFault int

const (
	SYNTAX  EParseFault = iota + 1 // the text does not parse
	REFUSED                        // a construct that does not exist here, by name
)

// String
//
// RETURN: string, the kind's name -- 'SYNTAX' or 'REFUSED'.
func (self EParseFault) String() string {
	if self == REFUSED {
		return "REFUSED"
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
// RETURN: string, 'file:line:column: KIND: message'.
func (self ParseFault) String() string {
	return fmt.Sprintf("%s:%s: %s: %s", self.File, self.Position, self.Kind, self.Message)
}

// SourceLine is one line as the parser reads it, tied to where it stands on
// disk; 'ColumnOffset' counts what was removed before 'Text' begins.
type SourceLine struct {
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

// cursor walks a list of SourceLines character by character; every
// position it reports is file-relative through the lines' offsets.
type cursor struct {
	lineList []SourceLine
	lineN    int
	iLine    int
	iCol     int
	text     []rune // the current line's characters
}

// newCursor
//
// RETURN: *cursor, at the first character of 'lineList'.
func newCursor(lineList []SourceLine) *cursor {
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
	return pytext.Strip(string(c))
}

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

// tokenAt
//
// RETURN: []rune, the TOKEN beginning at 'i' of 'text' -- a key, or a bare
// value: the run up to the first blank or character that binds, opens,
// closes or separates ('{}[]=,:"#'); empty where one stands at 'i'. A
// BLANK IS ' ' OR TAB, as the grammar says (python hwut_hocon, 2026-12-20).
func tokenAt(text []rune, i int) []rune {
	j := i
	for j < len(text) && text[j] != ' ' && text[j] != '\t' && !strings.ContainsRune(`{}[]=,:"#`, text[j]) {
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
// up to the first character of keyStop, a '//' or the line's end, blanks at
// its end dropped; empty where none begins there.
func bareKey(text []rune, i int) []rune {
	if i > len(text) {
		return nil
	}
	k := i
	for k < len(text) && !strings.ContainsRune(keyStop, text[k]) && !hasPrefixAt(text, k, "//") {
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

// parser holds one parse's file name and faults, and the objects around
// the place being read, outermost first -- where a name of '$"..."' or
// '!{ ... }' is looked up (intend/61).
type parser struct {
	file      string
	faultList []ParseFault
	scope     []*ObjectNode
}

// fault
//
// RETURN: nothing; the fault of 'kind' at 'position' saying 'message' was
// recorded.
func (self *parser) fault(kind EParseFault, position Position, message string) {
	self.faultList = append(self.faultList, ParseFault{kind, self.file, position, message})
}

// Parse
//
// RETURN: (*ObjectNode, []ParseFault), the document -- every entry of the
// outermost level, possibly none -- and every fault found, none on a clean
// parse. 'lineList' are the lines, 'file' names the file for faults.
func Parse(lineList []SourceLine, file string) (*ObjectNode, []ParseFault) {
	//  A BYTE ORDER MARK before the first line's text is no part of it
	//  (python hwut_hocon, ruled 2026-12-20).
	if len(lineList) > 0 && strings.HasPrefix(lineList[0].Text, "\uFEFF") {
		first := lineList[0]
		lineList = append([]SourceLine{{strings.TrimPrefix(first.Text, "\uFEFF"), first.Line, first.ColumnOffset}},
			lineList[1:]...)
	}
	p := &parser{file: file}
	c := newCursor(lineList)
	document := p.parseBody(c, 0)
	return document, p.faultList
}

// parseBody
//
// RETURN: *ObjectNode, the entries up to 'terminator' ('}', or 0 for the
// end of the text).
func (self *parser) parseBody(c *cursor, terminator rune) *ObjectNode {
	return self.parseBodyInto(c, terminator, &ObjectNode{Position: c.position()})
}

// parseBodyInto
//
// RETURN: *ObjectNode, 'into' holding the entries up to 'terminator' -- a new
// object, or one that stands: the body then DESCRIBES FURTHER MEMBERS of it
// (intend/61 o-10, ruled 2026-12-19).
func (self *parser) parseBodyInto(c *cursor, terminator rune, into *ObjectNode) *ObjectNode {
	result := into
	self.scope = append(self.scope, result)
	defer func() { self.scope = self.scope[:len(self.scope)-1] }()
	for {
		skipBlank(c)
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
			self.parseEntry(c, result)
			if c.iCol == 0 && c.iLine > lineBefore {
				continue // it left its line already
			}
			if c.atEnd() {
				continue
			}
			// A '}' BEHIND A VALUE is no separator's business: it closes this
			// object, or the body says "unmatched '}'" itself.
			if found, ok := restOfLineFree(c, '}'); ok {
				self.separatorFault(c, "a value", found)
				c.skipEntry("}")
			}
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
// RETURN: nothing; one 'key: value' pair was parsed into 'objectNode';
// faults recover at the next line.
func (self *parser) parseEntry(c *cursor, objectNode *ObjectNode) {
	depth := len(self.scope)
	defer func() { self.scope = self.scope[:depth] }() // the objects of a path stand no more
	keyPosition := c.position()
	quotedF := c.peek(0) == '"'
	keyCol := c.iCol
	key, found := self.parseKey(c)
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
	c.iCol = blankEnd(c.text, c.iCol)
	switch ch := c.peek(0); {
	case ch == ':':
		c.skip(1)
		if valueMissing(c.text, c.iCol) {
			//  A BINDER WITH NO VALUE (intend/61 o-10): nothing is written 'null'.
			self.fault(SYNTAX, c.position(), "a value is missing after ':'; nothing is written 'null'")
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
		written = pytext.Strip(written)
		self.fault(SYNTAX, c.position(), fmt.Sprintf("'%c' cannot stand in a bare key: a key with it carries quotes: \"%s\"", ch, written))
		c.skipEntry("}")
		return
	default:
		self.fault(SYNTAX, c.position(), fmt.Sprintf("expected ':' or '{' after key '%s'", key))
		c.skipEntry("}")
		return
	}
	//  A DOT IN A BARE KEY IS A PATH, as in HOCON (intend/61 o-10): a key in
	//  quotes is one key, dots and all.
	path := []string{key}
	if !quotedF && strings.Contains(key, ".") {
		path = strings.Split(key, ".")
	}
	for _, part := range path {
		if part == "" {
			self.fault(SYNTAX, keyPosition, fmt.Sprintf("'%s' is no path: a name is missing beside a dot", key))
			c.skipEntry("}")
			return
		}
	}
	for _, part := range path[:len(path)-1] {
		if objectNode = self.memberObject(objectNode, part, quotedF, key, keyPosition); objectNode == nil {
			c.skipEntry("}")
			return
		}
		self.scope = append(self.scope, objectNode)
	}
	name := path[len(path)-1]
	if name == "given" && !quotedF {
		//  THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates and
		//  expressions below, part of no result.
		if c.peek(0) != '{' {
			self.parseValue(c, false)
			self.fault(SYNTAX, keyPosition,
				"'given' holds the keys that templates and expressions name; it is written 'given { ... }'")
			return
		}
		if objectNode.private == nil {
			objectNode.private = &ObjectNode{Position: keyPosition}
		}
		c.skip(1)
		self.parseBodyInto(c, '}', objectNode.private)
		return
	}
	standing := objectNode.Get(name)
	if standing != nil && c.peek(0) == '{' {
		if o, isObject := standing.Node.(*ObjectNode); isObject {
			//  FURTHER MEMBERS OF AN OBJECT THAT STANDS: described, not merged.
			c.skip(1)
			self.parseBodyInto(c, '}', o)
			return
		}
	}
	node := self.parseValue(c, false)
	if node == nil {
		//  The value parser has recovered already (line skipped or cursor
		//  at the fault); a second skip here would eat the NEXT line.
		return
	}
	if standing != nil {
		self.fault(SYNTAX, keyPosition, fmt.Sprintf("duplicate key '%s'; the first stands, this one is refused", key))
		return
	}
	objectNode.EntryList = append(objectNode.EntryList, &Entry{name, keyPosition, node})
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
// empty value is a fault rather than null.
func (self *parser) parseValue(c *cursor, inListF bool) Node {
	skipSpace(c)
	position := c.position()
	switch ch := c.peek(0); {
	case ch == '{':
		c.skip(1)
		return self.parseBody(c, '}')
	case ch == '[':
		c.skip(1)
		return self.parseList(c, position)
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
func (self *parser) parseList(c *cursor, position Position) *ListNode {
	itemList := []Node{}
	for {
		skipBlank(c)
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
		item := self.parseValue(c, true)
		if item != nil {
			itemList = append(itemList, item)
			if !c.atEnd() {
				if found, ok := restOfLineFree(c, ']'); ok && found != '}' {
					self.separatorFault(c, "an item", found)
					//  THE JUNK IS ONE FAULT: stepped over to the next ',',
					//  closer or line end (python hwut_hocon, 2026-12-20).
					c.iCol = blankEnd(c.text, c.iCol)
					c.skipUnquoted()
				}
			}
		} else if c.iLine == beforeLine && c.iCol == beforeCol {
			//  NO VALUE READ AND NOTHING CONSUMED: step over the character
			//  the value refused, or the loop never ends.
			c.skip(1)
		}
	}
	return &ListNode{itemList, position}
}

// parseTripleQuoted
//
// RETURN: (string, true), the text between three double quotes and the next
// three, over as many lines as it takes, AS WRITTEN (no escape resolved),
// then laid out as a docstring is ('Cleandoc'); ("", false), no closing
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
			return Cleandoc(strings.Join(pieceList, "\n")), true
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
		//  The two must make ONE number: '- -1.5e3' does not (python hwut_hocon).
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
		//  no 'null' (python hwut_hocon, 2026-12-20).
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
	for k := len(self.scope) - 1; k >= 0; k-- {
		entry := member(self.scope[k], n.path[0])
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
			self.fault(SYNTAX, placeOf(i), fmt.Sprintf("'{%s}': no key '%s' stands above, in this file", n.shown, n.key()))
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
// RETURN: nil; the expression's first fault recorded.
func (self *derived) fault(at int, message string) *big.Int {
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
			return self.fault(at, fmt.Sprintf("'{%s}': no key '%s' stands above, in this file", n.shown, n.key()))
		}
		if s, isScalar := node.(*ScalarNode); isScalar {
			if n, isInt := s.Value.(int64); isInt {
				return big.NewInt(n)
			}
		}
		return self.fault(at, fmt.Sprintf("'{%s}' holds %s; an expression computes with integers only", n.shown, kindText(node)))
	}
	end := at
	for end < len(self.text) && (unicode.IsLetter(self.text[end]) || unicode.IsDigit(self.text[end]) || self.text[end] == '_' || self.text[end] == '.') {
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

// Cleandoc
//
// RETURN: string, 'doc' laid out as Python's 'inspect.cleandoc' lays out a
// docstring: tabs expanded (8), the indentation common to the lines after
// the first removed, the first line's leading blanks removed, blank lines
// at the beginning and the end dropped.
func Cleandoc(doc string) string {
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
