// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// Package hwuthocon parses THE HOCON SUBSET of the specification language
// into the ANNOTATED TREE -- the port of 'python/hwut_hocon.py'
// (README-hwut_hocon.txt): every key, every value and every block carries
// its file-relative position.
//
//	document, faultList := hwuthocon.Parse([]hwuthocon.SourceLine{
//	    {Text: "a = 1", Line: 1}, {Text: `b = "x"`, Line: 2}}, "f.hocon")
//	entry := document.Get("a")          // entry.Node.(*hwuthocon.ScalarNode).Value == int64(1)
//
// THE SUBSET: nested objects, lists, numbers (every radix, '_' between
// digits), booleans (true/false/yes/no), the spellings of nothing, '#' and
// '//' comments, '=' or ':' before a value, a brace directly after a key. A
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

var boolDb = map[string]bool{"true": true, "yes": true, "false": false, "no": false}

// THE SPELLINGS OF NOTHING: a key bound to one carries the NULL value.
var nullSet = map[string]bool{"null": true, "nil": true, "none": true, "nihil": true}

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
// closes or separates ('{}[]=,:"#'); empty where one stands at 'i'.
func tokenAt(text []rune, i int) []rune {
	j := i
	for j < len(text) && !pytext.IsSpace(text[j]) && !strings.ContainsRune(`{}[]=,:"#`, text[j]) {
		j++
	}
	if i > len(text) {
		return nil
	}
	return text[i:j]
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
// '!"..."' is looked up (intend/61).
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
	result := &ObjectNode{Position: c.position()}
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
			self.parseEntry(c, result)
		}
	}
}

// parseEntry
//
// RETURN: nothing; one 'key = value' pair was parsed into 'objectNode';
// faults recover at the next line.
func (self *parser) parseEntry(c *cursor, objectNode *ObjectNode) {
	keyPosition := c.position()
	key, found := self.parseKey(c)
	if !found {
		c.skipLine()
		return
	}
	if key == "include" {
		self.fault(REFUSED, keyPosition, "'include' does not exist here: a specification refers to nothing outside its file")
		c.skipLine()
		return
	}
	skipSpace(c)
	switch ch := c.peek(0); {
	case ch == '=' || ch == ':':
		c.skip(1)
		skipSpace(c)
	case ch == '{':
		// a brace binds without a sign
	case ch == '+' && c.peek(1) == '=':
		self.fault(REFUSED, c.position(), "'+=' does not exist here")
		c.skipLine()
		return
	default:
		self.fault(SYNTAX, c.position(), fmt.Sprintf("expected '=', ':' or '{' after key '%s'", key))
		c.skipLine()
		return
	}
	node := self.parseValue(c, false)
	if node == nil {
		//  The value parser has recovered already (line skipped or cursor
		//  at the fault); a second skip here would eat the NEXT line.
		return
	}
	if objectNode.Get(key) != nil {
		self.fault(SYNTAX, keyPosition, fmt.Sprintf("duplicate key '%s'; the first stands, this one is refused", key))
		return
	}
	objectNode.EntryList = append(objectNode.EntryList, &Entry{key, keyPosition, node})
}

// parseKey
//
// RETURN: (string, true), the key; ("", false), no key stands here (fault
// recorded).
func (self *parser) parseKey(c *cursor) (string, bool) {
	if c.peek(0) == '"' {
		return self.parseQuoted(c)
	}
	text := tokenAt(c.text, c.iCol)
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
		if value, found := self.parseQuoted(c); found {
			return &ScalarNode{value, position}
		}
		return nil
	case ch == '$' && c.peek(1) == '"':
		if node := self.parseTemplate(c, position); node != nil {
			return node
		}
		return nil
	case ch == '!' && c.peek(1) == '"':
		if node := self.parseDerived(c, position); node != nil {
			return node
		}
		return nil
	case ch == '$' && c.peek(1) == '{':
		self.fault(REFUSED, position, "substitutions '${...}' do not exist here: a specification refers to nothing outside its file")
		c.skipLine()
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
func (self *parser) parseQuoted(c *cursor) (string, bool) {
	begin := c.position()
	text := c.text
	i := c.iCol + 1 // past the opening quote
	//  THE COMMON CASE -- no backslash -- is taken in one step.
	j := i
	for j < len(text) && text[j] != '"' && text[j] != '\\' && text[j] != '\n' {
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
		c.skipLine()
		return nil
	}
	if i := strings.Index(raw, "//"); i != -1 {
		raw = raw[:i]
	}
	c.skip(len([]rune(raw)))
	if raw == "" {
		if inListF {
			self.fault(SYNTAX, position, fmt.Sprintf("expected a value, found '%s'", c.peekText()))
			return nil
		}
		return &ScalarNode{nil, position} // an empty value is null
	}
	value := interpret(raw)
	if value == notAToken {
		self.fault(SYNTAX, position, fmt.Sprintf("a string is written in double quotes: \"%s\"", raw))
		return nil
	}
	if r, ok := value.(outOfRange); ok {
		self.fault(SYNTAX, position, r.message)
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

// ------------------------------------------ '$"..."' and '!"..."' (intend/61)

// lookup
//
// RETURN: Node, the value of the key 'name' stated ABOVE this place, looked
// up from the innermost object outwards; nil where none stands above.
func (self *parser) lookup(name string) Node {
	for k := len(self.scope) - 1; k >= 0; k-- {
		if entry := self.scope[k].Get(name); entry != nil {
			return entry.Node
		}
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

// nameAt
//
// RETURN: (name, true, next), the key between '{' at 'i' and its '}', and
// the index behind the '}'; ("", false, next), none stands there (fault
// recorded) -- 'next' the text's end where it never closes.
func (self *parser) nameAt(text []rune, i int, placeOf func(int) Position) (string, bool, int) {
	end := -1
	for k := i + 1; k < len(text); k++ {
		if text[k] == '}' {
			end = k
			break
		}
	}
	if end < 0 {
		self.fault(SYNTAX, placeOf(i), "'{' opens no name: '}' missing; a brace is written '{{'")
		return "", false, len(text)
	}
	name := string(text[i+1 : end])
	if name == "" || len(tokenAt(text[i+1:end], 0)) != end-i-1 || allIn(name, operatorSet) {
		self.fault(SYNTAX, placeOf(i), "'{"+name+"}' names no key: between the braces stands a key and nothing else")
		return "", false, end + 1
	}
	return name, true, end + 1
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
		text, found = self.parseQuoted(c)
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
		name, ok, next := self.nameAt(chars, i, placeOf)
		if !ok {
			faultyF = true
			i = next
			continue
		}
		node := self.lookup(name)
		if node == nil {
			self.fault(SYNTAX, placeOf(i), fmt.Sprintf("'{%s}': no key '%s' stands above, in this file", name, name))
			faultyF = true
		} else if s, isScalar := node.(*ScalarNode); isScalar {
			if v, isStr := s.Value.(string); isStr {
				out.WriteString(v)
			} else {
				self.fault(SYNTAX, placeOf(i), fmt.Sprintf("'{%s}' holds %s; a template fills in strings only", name, kindText(node)))
				faultyF = true
			}
		} else {
			self.fault(SYNTAX, placeOf(i), fmt.Sprintf("'{%s}' holds %s; a template fills in strings only", name, kindText(node)))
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
// RETURN: *ScalarNode, the INTEGER '!"..."' computes -- '+', '-', '*' and
// parentheses over integer literals of any radix and '{name}' of integer
// keys above, 64-bit signed at every step; nil where faulty (fault
// recorded). There is no division.
func (self *parser) parseDerived(c *cursor, position Position) *ScalarNode {
	beginCol := c.iCol
	line := c.lineList[c.iLine]
	end := -1
	for k := beginCol + 2; k < len(c.text); k++ {
		if c.text[k] == '"' {
			end = k
			break
		}
	}
	if end < 0 {
		self.fault(SYNTAX, position, "unterminated expression")
		c.iCol = len(c.text)
		return nil
	}
	d := &derived{text: c.text[beginCol+2 : end], p: self,
		placeOf: func(i int) Position { return Position{line.Line, line.ColumnOffset + beginCol + 3 + i} }}
	c.iCol = end + 1
	value := d.result()
	if value == nil {
		return nil
	}
	return &ScalarNode{value.Int64(), position}
}

// derived reads the expression of '!"..."' by recursive descent:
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
	for self.i < len(self.text) && (self.text[self.i] == ' ' || self.text[self.i] == '\t') {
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
		name, ok, next := self.p.nameAt(self.text, at, self.placeOf)
		self.i = next
		if !ok {
			self.faultyF = true
			return nil
		}
		node := self.p.lookup(name)
		if node == nil {
			return self.fault(at, fmt.Sprintf("'{%s}': no key '%s' stands above, in this file", name, name))
		}
		if s, isScalar := node.(*ScalarNode); isScalar {
			if n, isInt := s.Value.(int64); isInt {
				return big.NewInt(n)
			}
		}
		return self.fault(at, fmt.Sprintf("'{%s}' holds %s; an expression computes with integers only", name, kindText(node)))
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
