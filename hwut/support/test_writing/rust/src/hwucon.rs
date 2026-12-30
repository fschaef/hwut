// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//______________________________________________________________________________
//
// PURPOSE: Parse HWUCON, the specification language, into the
//          ANNOTATED TREE -- the port of 'python/hwucon.py'
//          (README-hwucon.txt): every key, every value and every block
//          carries its file-relative position.
//
//     use hwut::hwucon::{parse, parse_stream, Node};
//     let (document, fault_list) = parse("a: 1\n", "f.hocon", None);
//     let (document, fault_list) = parse(&std::fs::read("rig.conf")?, "rig.conf", None);
//     let (document, fault_list) = parse_stream(&mut std::io::stdin(), "-", None)?;
//
// 'parse' READS A TEXT OR BYTES, 'parse_stream' A STREAM (README H-67): the
// bytes of a text file -- UTF-8, with or without its mark, or UTF-16 behind
// its mark; a line ends by LF, CR LF or CR. NOTHING IS REFUSED BUT BY A
// FAULT: bytes that are no text are one fault (H-84); a reading that cannot
// be is one of the kind READING, at no place. Then, and where the room for
// faults is full, the document is empty.
//
// VARIANTS AND SYMBOL TABLES (README of 'hwut/hwucon/', sections 5 and 16):
//
//     let mut reading = Reading::of(&["OS.WINDOWS"]);
//     reading.given.push(givens(&other).unwrap());
//     let (document, fault_list) = parse(text, "f.hocon", Some(&mut reading));
//
// THE LANGUAGE, HWUCON ('hwut/hwucon/'): nested objects, lists, numbers
// (every radix, '_' between digits), 'true'/'false', 'null', '#' and '//'
// comments, ':' before a value (or a brace directly after a key), ',' or the
// line's end between two entries. A bare key is HOCON's unquoted text and a
// dot in it a path; a key in quotes is one key. A string value is written in
// double quotes; a text of several lines in
// triple quotes, laid out as Python's 'inspect.cleandoc' lays it out.
// REFUSED BY NAME: 'include', '${...}', '+='.
//
// The parser accumulates faults and recovers at the next line; it never
// panics on any text. A COLUMN COUNTS CHARACTERS (code points), as Python's.
//
// WHERE RUST DIFFERS: a scalar's value is a 'Value' -- Python's type is its
// variant ('Value::type_name' says 'int', 'float', 'str', 'bool',
// 'NoneType'). EVERY INTEGER IS 64 BIT, SIGNED (README H-32): 'Value::Int'
// holds an i64; the reader computes in i128 only to see what lies beyond,
// which is a fault.
//______________________________________________________________________________
use std::cell::RefCell;
use std::collections::{BTreeSet, HashMap, HashSet};
use std::fmt;
use std::rc::Rc;
use std::sync::OnceLock;


/// What kind a fault is.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum EParseFault {
    /// The text does not parse.
    Syntax,
    /// A construct that does not exist here, by name.
    Refused,
    /// What the text was to be read for cannot be; such a fault stands at no
    /// place (line 0).
    Reading,
}

impl EParseFault {
    /// RETURN: &str, the kind's name as Python's enum prints it: 'SYNTAX',
    ///         'REFUSED', 'READING'.
    pub fn name(&self) -> &'static str {
        match self { EParseFault::Syntax => "SYNTAX", EParseFault::Refused => "REFUSED", EParseFault::Reading => "READING" }
    }
}

/// One place in one file; 1-based, as an editor counts.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Position {
    pub line:   i64,
    pub column: i64,
}

impl fmt::Display for Position {
    /// RETURN: fmt::Result; 'line:column' was written.
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result { write!(f, "{}:{}", self.line, self.column) }
}

/// One fault of the parse, where it stands and what it is.
#[derive(Clone, Debug, PartialEq)]
pub struct ParseFault {
    pub kind:     EParseFault,
    pub file:     String,
    pub position: Position,
    pub message:  String,
}

impl fmt::Display for ParseFault {
    /// RETURN: fmt::Result; 'file:line:column: KIND: message' was written
    ///         -- 'file: READING: message' for a reading that cannot be.
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        if self.kind == EParseFault::Reading { return write!(f, "{}: READING: {}", self.file, self.message); }
        write!(f, "{}:{}: {}: {}", self.file, self.position, self.kind.name(), self.message)
    }
}

/// One line as the parser reads it, tied to where it stands in the text;
/// 'column_offset' counts what was removed before 'text' begins. An inner
/// name: 'parse' makes the lines.
#[derive(Clone, Debug)]
struct SourceLine {
    text:          String,
    pub line:          i64,
    pub column_offset: i64,
}

/// One scalar's value, Python's type as the variant.
#[derive(Clone, Debug, PartialEq)]
pub enum Value {
    /// 'null', and an empty value: Python's None.
    Null,
    Bool(bool),
    /// Every integer is 64-bit signed (intend/61).
    Int(i64),
    Float(f64),
    Str(String),
}

impl Value {
    /// RETURN: &str, Python's type name of the value: 'NoneType', 'bool',
    ///         'int', 'float', 'str'.
    pub fn type_name(&self) -> &'static str {
        match self {
            Value::Null => "NoneType", Value::Bool(_) => "bool", Value::Int(_) => "int",
            Value::Float(_) => "float", Value::Str(_) => "str",
        }
    }
}

//  TEXT AS PYTHON PRINTS IT, what 'Value::py_repr' needs of it: the parser
//  stands alone and takes nothing of hwut's support.
/// RETURN: String, 'x' as Python's 'repr(float)' writes it -- the shortest
///         decimal that reads back to the same double, fixed notation where
///         the decimal point falls in (-4, 16], exponential else ('1e-05',
///         '1e+16'); 'nan', 'inf', '-inf', '-0.0' as Python names them.
fn float_repr(x: f64) -> String {
    if x.is_nan() { return "nan".to_string(); }
    if x.is_infinite() { return if x < 0.0 { "-inf" } else { "inf" }.to_string(); }
    if x == 0.0 { return if x.is_sign_negative() { "-0.0" } else { "0.0" }.to_string(); }
    //  THE SHORTEST CORRECTLY ROUNDED DIGITS THAT READ BACK -- Python's
    //  choice. '{:e}' alone is shortest too, but breaks an exact tie upward
    //  (160141142283143.125 -> '...13'), where Python rounds to even.
    let text = (0..17).map(|p| format!("{:.*e}", p, x))
                      .find(|t| t.parse::<f64>() == Ok(x)).unwrap_or_else(|| format!("{:e}", x));
    let (mantissa, exponent) = text.split_once('e').unwrap();
    let exponent: i32 = exponent.parse().unwrap();
    let (sign, mantissa) = match mantissa.strip_prefix('-') {
        Some(rest) => ("-", rest),
        None       => ("", mantissa),
    };
    let mut digits: String = mantissa.chars().filter(|c| *c != '.').collect();
    while digits.len() > 1 && digits.ends_with('0') { digits.pop(); }
    let n     = digits.len() as i32;
    let point = exponent + 1;                    // value = 0.<digits> * 10^point
    let body = if point > -4 && point <= 16 {
        if point <= 0 {
            format!("0.{}{}", "0".repeat((-point) as usize), digits)
        } else if point >= n {
            format!("{}{}.0", digits, "0".repeat((point - n) as usize))
        } else {
            format!("{}.{}", &digits[..point as usize], &digits[point as usize..])
        }
    } else {
        let e    = point - 1;
        let sign = if e < 0 { '-' } else { '+' };
        if n > 1 { format!("{}.{}e{}{:02}", &digits[..1], &digits[1..], sign, e.abs()) }
        else     { format!("{}e{}{:02}", digits, sign, e.abs()) }
    };
    format!("{}{}", sign, body)
}

/// RETURN: String, 'text' in the quotes Python's repr chooses -- single, or
///         double where it holds a single quote and no double one -- with the
///         backslash, that quote and what does not print escaped; UTF-8
///         from 0x80 on as it stands.
fn str_repr(text: &str) -> String {
    let data     = text.as_bytes();
    let single_f = data.contains(&b'\'');
    let double_f = data.contains(&b'"');
    let quote    = if single_f && !double_f { b'"' } else { b'\'' };
    let mut out: Vec<u8> = Vec::with_capacity(data.len() + 3);
    out.push(quote);
    for &c in data {
        match c {
            b'\\'                => out.extend_from_slice(b"\\\\"),
            _ if c == quote      => { out.push(b'\\'); out.push(quote); }
            b'\n'                => out.extend_from_slice(b"\\n"),
            b'\t'                => out.extend_from_slice(b"\\t"),
            b'\r'                => out.extend_from_slice(b"\\r"),
            _ if c < 0x20 || c == 0x7f
                                 => out.extend_from_slice(format!("\\x{:02x}", c).as_bytes()),
            _                    => out.push(c),
        }
    }
    out.push(quote);
    String::from_utf8_lossy(&out).into_owned()
}

impl Value {
    /// RETURN: String, the value as Python's 'repr()' writes it.
    pub fn py_repr(&self) -> String {
        match self {
            Value::Null      => "None".to_string(),
            Value::Bool(b)   => if *b { "True" } else { "False" }.to_string(),
            Value::Int(n)    => n.to_string(),
            Value::Float(x)  => float_repr(*x),
            Value::Str(s)    => str_repr(s),
        }
    }
}

/// One scalar value.
#[derive(Clone, Debug, PartialEq)]
pub struct ScalarNode { pub value: Value, pub position: Position }

impl ScalarNode {
    /// RETURN: Some(u64), the UNSIGNED reading of an integer -- its 64-bit
    ///         two's complement pattern, -1 reads 18446744073709551615
    ///         (intend/61 o-6); None where the value is no integer.
    pub fn as_unsigned64(&self) -> Option<u64> {
        match self.value { Value::Int(n) => Some(n as u64), _ => None }
    }
}

/// One list of nodes.
#[derive(Clone, Debug, PartialEq)]
pub struct ListNode { pub item_list: Vec<Node>, pub position: Position }

/// A TREE AS DEEP AS MEMORY ALLOWS (2026-12-20) is given back without the
/// call stack: the nodes below are taken off one by one, where the drop
/// Rust writes would recurse once per level.
fn dropped_flat(mut stack: Vec<Node>) {
    while let Some(node) = stack.pop() {
        match node {
            Node::List(mut list)     => stack.append(&mut list.item_list),
            Node::Object(mut object) => {
                stack.extend(object.entry_list.drain(..).map(|e| e.node));
                stack.extend(object.given.take().map(|own| Node::Object(*own)));
            }
            Node::Scalar(_)          => {}
        }
    }
}

impl Drop for ListNode {
    fn drop(&mut self) { dropped_flat(std::mem::take(&mut self.item_list)); }
}

/// One key with its value inside an object.
#[derive(Clone, Debug, PartialEq)]
pub struct Entry { pub key: String, pub key_position: Position, pub node: Node }

/// One object: ordered entries, duplicate keys refused at parse.
#[derive(Clone, Debug, PartialEq)]
pub struct ObjectNode {
    pub position:   Position,
    pub entry_list: Vec<Entry>,
    /// The object of its 'given { }' block, no entry of it; None, none.
    pub given:      Option<Box<ObjectNode>>,
    /// The variants declared -- "OS", "OS.WINDOWS" --, in the order declared:
    /// the document's and a symbol table's alone.
    pub variants:   Vec<String>,
}

impl Drop for ObjectNode {
    fn drop(&mut self) {
        let mut stack: Vec<Node> = self.entry_list.drain(..).map(|e| e.node).collect();
        stack.extend(self.given.take().map(|own| Node::Object(*own)));
        dropped_flat(stack);
    }
}

/// WHAT A TEXT IS READ FOR (README sections 5 and 16): 'variant_set' names the
/// variants, without '@', at most one per namespace; 'given' HANDS IN SYMBOL
/// TABLES -- of 'givens' or of 'symbol_table' --, the first looked at first.
/// 'parse_for' fills in 'triggered', the variants whose section applied, and
/// 'seen', every variant the text holds a section for.
#[derive(Clone, Debug, Default)]
pub struct Reading {
    pub variant_set: BTreeSet<String>,
    pub given:       Vec<ObjectNode>,
    pub triggered:   BTreeSet<String>,
    pub seen:        BTreeSet<String>,
    /// THE ROOM FOR FAULTS: 0, every fault is collected; N, the reading
    /// stops at the N-th fault, and the document is empty.
    pub fault_max:   usize,
}

impl Reading {
    /// RETURN: Reading, for the variants 'name_list', no table handed in.
    pub fn of(name_list: &[&str]) -> Reading {
        Reading { variant_set: name_list.iter().map(|s| s.to_string()).collect(), ..Reading::default() }
    }
}

impl ObjectNode {
    /// RETURN: Some(&Entry), the entry named 'key'; None, no such entry.
    pub fn get(&self, key: &str) -> Option<&Entry> { self.entry_list.iter().find(|e| e.key == key) }

    /// RETURN: Vec<&str>, the keys in written order.
    pub fn keys(&self) -> Vec<&str> { self.entry_list.iter().map(|e| e.key.as_str()).collect() }
}

/// A value of the tree: a scalar, a list or an object.
#[derive(Clone, Debug, PartialEq)]
pub enum Node {
    Scalar(ScalarNode),
    List(ListNode),
    Object(ObjectNode),
}

const SIGN_SET: [&str; 2] = ["+", "-"];
const NULL_SET: [&str; 1] = ["null"];
//  WORDS THAT ARE NO VALUE ANY MORE (intend/61 o-10, ruled 2026-12-19): 'yes'
//  and 'no' -- the Norway problem -- and the other spellings of nothing.
const RETIRED_DB: [(&str, &str); 5] = [("yes", "true"), ("no", "false"), ("nil", "null"),
                                       ("none", "null"), ("nihil", "null")];
//  A BARE KEY FOLLOWS HOCON'S UNQUOTED TEXT (intend/61 o-10): none of these
//  characters, no '//', no line end; a blank INSIDE it is part of the key.
const KEY_STOP: &str = "$\"{}[]:=,+#`^?!@*&\\";

/// A CHARACTER THAT LOOKS LIKE A BLANK, OR LIKE NOTHING, IS NONE OF THEM
/// (README H-83, ruled 2026-12-22): it ends a token and is a fault where it
/// stands. One fixed list, the same in every parser, never
/// 'char::is_whitespace'.
const FOREIGN_RANGE_LIST: [(u32, u32); 14] = [
    (0x0001, 0x0008), (0x000B, 0x000C), (0x000E, 0x001F), (0x007F, 0x00A0),
    (0x00AD, 0x00AD), (0x061C, 0x061C), (0x1680, 0x1680), (0x2000, 0x200B),
    (0x200E, 0x200F), (0x2028, 0x202F), (0x205F, 0x2060), (0x2066, 0x2069),
    (0x3000, 0x3000), (0xFEFF, 0xFEFF),
];

/// RETURN: bool, 'c' is foreign: no blank, though it looks like one or like
///         nothing.
fn foreign_f(c: char) -> bool { FOREIGN_RANGE_LIST.iter().any(|(a, b)| (*a..=*b).contains(&(c as u32))) }

/// RETURN: String, the fault's message for the foreign character 'c'.
fn foreign_text(c: char) -> String {
    format!("U+{:04X} cannot stand outside quotes and comments: a blank is a space or a tab", c as u32)
}

/// RETURN: usize, the index of the first character at or after 'i' that is
///         neither a blank nor foreign.
fn gap_end(text: &[char], mut i: usize) -> usize {
    while i < text.len() && (text[i] == ' ' || text[i] == '\t' || foreign_f(text[i])) { i += 1; }
    i
}

/// RETURN: Some(usize), the index of the first foreign character in [i, end)
///         that stands in no double quotes; None, none does.
fn foreign_index(text: &[char], mut i: usize, end: usize) -> Option<usize> {
    while i < end {
        if foreign_f(text[i]) { return Some(i); }
        if text[i] == '"' {
            i += 1;
            while i < end && text[i] != '"' { i += if text[i] == '\\' { 2 } else { 1 }; }
        }
        i += 1;
    }
    None
}

/// RETURN: nothing; the foreign character at index 'i' of the line is a fault at
///         its own place -- where the entry being read has named none on this
///         line yet (README H-83).
fn say_foreign(cursor: &Cursor, p: &mut Parse, i: usize) {
    if p.foreign_line == Some(cursor.i_line) { return; }
    if p.mute == 0 { p.foreign_line = Some(cursor.i_line); }
    let line = &cursor.line_list[cursor.i_line];
    syntax(p, Position { line: line.line, column: line.column_offset + i as i64 + 1 }, foreign_text(cursor.text()[i]));
}

/// RETURN: bool, a foreign character stood at the cursor, blanks before it
///         passed over: it is named, and the cursor stands behind it, further
///         ones and the blanks among them. Where none did, the cursor stays.
fn step_foreign(cursor: &mut Cursor, p: &mut Parse) -> bool {
    let k = blank_end(cursor.text(), cursor.i_col);
    if !cursor.text().get(k).map_or(false, |c| foreign_f(*c)) { return false; }
    say_foreign(cursor, p, k);
    cursor.i_col = gap_end(cursor.text(), k);
    true
}

/// RETURN: String, the bare key that begins at 'i' -- HOCON's unquoted text:
///         up to the first character of KEY_STOP, a foreign one, a '//' or the line's end,
///         blanks at its end dropped; empty where none begins there.
fn bare_key(text: &[char], i: usize) -> String {
    let i = i.min(text.len());
    let mut k = i;
    while k < text.len() && !KEY_STOP.contains(text[k]) && !foreign_f(text[k]) && !(text[k] == '/' && text.get(k + 1) == Some(&'/')) { k += 1; }
    while k > i && (text[k - 1] == ' ' || text[k - 1] == '\t') { k -= 1; }
    text[i..k].iter().collect()
}

/// RETURN: bool, true where 'c' is a blank as Python's regex '\s' says.
fn py_isspace(c: char) -> bool { c.is_whitespace() || ('\x1c'..='\x1f').contains(&c) }

/// RETURN: bool, true where 'c' ends a token: '[\s{}\[\]=,:"#]'.
// A BLANK IS ' ' OR TAB, as the grammar says (python hwucon, 2026-12-20).
fn ends_token(c: char) -> bool { c == ' ' || c == '\t' || "{}[]=,:\"#".contains(c) || foreign_f(c) }

/// Walks the lines character by character; every position it reports is
/// file-relative through the lines' offsets.
struct Cursor<'a> {
    line_list: &'a [SourceLine],
    char_list: Vec<Vec<char>>,
    i_line:    usize,
    i_col:     usize,
    /// Set where the room for faults is full: the text has ended.
    stop:      Rc<std::cell::Cell<bool>>,
}

const EMPTY: &[char] = &[];

impl<'a> Cursor<'a> {
    /// RETURN: Cursor at the first character of 'line_list'.
    fn new(line_list: &'a [SourceLine]) -> Cursor<'a> {
        Cursor { line_list, char_list: line_list.iter().map(|l| l.text.chars().collect()).collect(),
                 i_line: 0, i_col: 0, stop: Rc::new(std::cell::Cell::new(false)) }
    }

    /// RETURN: &[char], the current line's characters ('' beyond the last).
    fn text(&self) -> &[char] { self.char_list.get(self.i_line).map(|v| v.as_slice()).unwrap_or(EMPTY) }

    /// RETURN: bool, no character remains.
    fn at_end(&self) -> bool { self.i_line >= self.char_list.len() || self.stop.get() }

    /// RETURN: Option<char>, the character 'ahead' places from here on this
    ///         line; Some('\n') at this line's end; None beyond the last line
    ///         (Python's '').
    fn peek(&self, ahead: usize) -> Option<char> {
        if self.at_end() { return None; }
        Some(*self.text().get(self.i_col + ahead).unwrap_or(&'\n'))
    }

    /// RETURN: nothing; steps 'n' characters WITHIN the current line.
    fn skip(&mut self, n: usize) { self.i_col += n; }

    /// RETURN: nothing. Steps over what is left of a faulty entry or value:
    /// to the beginning of the next line -- or, where it stands on this line,
    /// to the closer of 'closer_set' that closes what was open before the
    /// fault, outside a string. A fault in 'a { c++: 1 }' so leaves the brace
    /// to its object (reported 2026-12-20). An entry stops at '}' alone,
    /// which a body always takes; a value at ']' too, which its list takes.
    /// RETURN: nothing. Steps over the rest of a bare value that is no value
    /// -- to the ',', the closer, the comment or the line's end that ends
    /// what HOCON would read as ONE unquoted string: 'a: xx 1' and the item
    /// '[1 zz]' say one fault, not two (2026-12-20).
    fn skip_unquoted(&mut self) {
        let text = self.text();
        let n = text.len();
        let (mut k, mut depth) = (self.i_col, 0i64);
        while k < n {
            let c = text[k];
            if c == '"' {
                k += 1;
                while k < n && text[k] != '"' { k += if text[k] == '\\' { 2 } else { 1 }; }
                k += 1;
                continue;
            }
            if c == '#' || (c == '/' && k + 1 < n && text[k + 1] == '/') { break; }
            if c == '{' || c == '[' { depth += 1; }
            else if c == '}' || c == ']' { if depth == 0 { break; } depth -= 1; }
            else if c == ',' && depth == 0 { break; }
            k += 1;
        }
        self.i_col = k.min(n);
    }

    fn skip_entry(&mut self, closer_set: &str) {
        let text = self.text();
        let n = text.len();
        let (mut k, mut depth) = (self.i_col, 0i64);
        while k < n {
            let c = text[k];
            if c == '"' {
                k += 1;
                while k < n && text[k] != '"' { k += if text[k] == '\\' { 2 } else { 1 }; }
                k += 1;
                continue;
            }
            if c == '#' || (c == '/' && k + 1 < n && text[k + 1] == '/') { break; }
            if c == '{' || c == '[' { depth += 1; }
            else if c == '}' || c == ']' {
                if depth == 0 && closer_set.contains(c) { self.i_col = k; return; }
                depth -= 1;
            }
            k += 1;
        }
        self.skip_line();
    }

    /// RETURN: nothing; steps to the beginning of the next line.
    fn skip_line(&mut self) { self.i_line += 1; self.i_col = 0; }

    /// RETURN: Position, file-relative, of the character at the cursor.
    fn position(&self) -> Position {
        if self.at_end() {
            match self.line_list.last() {
                None       => Position { line: 1, column: 1 },
                Some(last) => Position { line: last.line,
                                         column: last.column_offset + last.text.chars().count() as i64 + 1 },
            }
        } else {
            let line = &self.line_list[self.i_line];
            Position { line: line.line, column: line.column_offset + self.i_col as i64 + 1 }
        }
    }

    /// RETURN: String, the token at the cursor: the run of characters up to
    ///         the first that binds, opens, closes or separates ('' at the
    ///         line's end).
    fn token_at(&self, i: usize) -> String {
        let text = self.text();
        let mut end = i.min(text.len());
        while end < text.len() && !ends_token(text[end]) { end += 1; }
        text[i.min(text.len())..end].iter().collect()
    }
}

/// RETURN: String, 'c' as Python's 'str.strip()' leaves a character: ''
///         for a blank or nothing.
fn stripped(c: Option<char>) -> String {
    match c { Some(c) if !py_isspace(c) => c.to_string(), _ => String::new() }
}

/// THE TREE WHILE IT IS READ: objects stand in an arena, so a later line can
/// describe further members of an object that stands, a path can reach into
/// it, and a name looks up what stands above (intend/61 o-10); the public
/// tree is made from the arena at the end.
#[derive(Clone, Debug)]
enum INode { Scalar(ScalarNode), List(Rc<Vec<INode>>, Position), Object(usize) }

struct IObject { position: Position, entry_list: Vec<(String, Position, INode)>, private: Option<usize> }

/// THE ARENA IS GIVEN BACK FLAT (2026-12-20): lists inside lists would be
/// dropped one call per level.
impl Drop for Parse<'_> {
    fn drop(&mut self) {
        let mut stack: Vec<INode> = Vec::new();
        for object in self.arena.iter_mut() { stack.extend(object.entry_list.drain(..).map(|(_, _, node)| node)); }
        while let Some(node) = stack.pop() {
            if let INode::List(item_list, _) = node {
                if let Ok(mut item_list) = Rc::try_unwrap(item_list) { stack.append(&mut item_list); }
            }
        }
    }
}

/// THE OBJECTS AROUND A PLACE, innermost first: where a name of '$"..."',
/// '!{ ... }' or '~[ ... ]' is looked up.
struct Link { seen: Seen, outer: Scope }
type Scope = Option<Rc<Link>>;
enum Seen {
    /// An object of the text.
    Object(usize),
    /// A symbol table handed in: outermost, behind every object of the text.
    Handed(usize),
    /// The entry of a section read for the key -- '{key}' names its general
    /// value; None, none stands above.
    General(String, Option<INode>),
}

/// RETURN: Scope, 'seen' inside 'outer'.
fn inside(seen: Seen, outer: &Scope) -> Scope { Some(Rc::new(Link { seen, outer: outer.clone() })) }

/// A place of the text: line index, column index.
type Place = (usize, usize);

/// THE SECTIONS AROUND A PLACE, innermost first: the variant, whether it
/// applies -- it does where all around it apply --, how many stand here.
struct AroundLink { word: String, applies: bool, depth: usize, outer: Around }
type Around = Option<Rc<AroundLink>>;

/// Where the entry of a section that applies stands: its place, the path of the
/// section's body, how deep it is, the sections around it.
struct Pick { place: Place, body_path: usize, depth: f64, context: Around, cell: Option<Rc<Cell>> }

/// THE ENTRY READ IS A CELL OF A FOLDED TABLE: its key stands in the table's
/// head, 'key', written in quotes or not. All else about it is an entry's
/// affair, a variant that adapts it included (README H-86).
struct Cell { key: String, quoted_f: bool }

/// THE ENTRIES READ ARE THE ROWS OF A FOLDED TABLE: 'cell_list' holds a Cell
/// per column, None for a column whose name is a fault; 'fault_f', the head
/// holds one: no row is held to its count. 'list_f', the rows stand in a list,
/// without names. 'row_set', the path of each row read.
struct Rows { cell_list: Vec<Option<Rc<Cell>>>, fault_f: bool, list_f: bool, row_set: RefCell<HashSet<usize>> }

/// What an entry is written as: a cell of a folded table, which begins with
/// its value; a row of one; any other.
#[derive(Clone)]
enum Form { Plain, Cell(Rc<Cell>), Rows(Rc<Rows>) }

/// What a parse for the variants 'name_set' knows: for every member that a
/// section applying states a value of, the entry of the deepest -- found in the
/// first reading, standing in the second ('apply_f').
struct Variation { name_set: BTreeSet<String>, apply_f: bool, pick_db: HashMap<usize, Rc<Pick>>, applied: HashSet<usize> }

/// Whose sections stand at a place: the object (None: an object in a section)
/// and its path.
type Owner = (Option<usize>, usize);

/// A section being read -- or an object inside one, which adapts the members of
/// the general object of its name. 'record_f': it applies, and its entries are
/// picked.
struct Section { owner_path: usize, body: usize, body_path: usize, depth: f64, context: Around, record_f: bool }

/// THE SECTIONS OF ONE LEVEL (README H-71): the first of them and, by variant,
/// every one -- its place, its body's path, the section it relates to.
#[derive(Default)]
struct Level { first: Option<String>, section_db: HashMap<String, (Place, usize, Option<String>)> }
type LevelRef = Rc<RefCell<Level>>;

/// THE PARSE KEEPS ITS OWN STACK (python hwucon, ruled 2026-12-20: "a
/// 'stack' instead of recursion ... so that I would not rely on the call stack
/// size"): what is left to do lies on the heap, innermost last. A function that
/// needs something read first says 'after(p, read, rest)' and returns: 'read'
/// runs next, and 'rest' takes what it left in 'p.done'.
/// MEASURED before: 10 000 nested objects overflowed the stack.
type Task = Box<dyn FnOnce(&mut Cursor, &mut Parse)>;

/// One reading of a text: its faults, and the objects it is made of.
struct Parse<'a> {
    file:         &'a str,
    fault_list:   Vec<ParseFault>,
    /// THE ROOM FOR FAULTS (intend/67 o-17): 'fault_max' of them (0: all);
    /// 'quiet' > 0 while faults are said into a list nobody reads yet;
    /// 'stop' is the cursor's: set, the text has ended.
    fault_max:    usize,
    quiet:        usize,
    stop:         Rc<std::cell::Cell<bool>>,
    arena:        Vec<IObject>,
    scope:        Scope,                    // the objects around the place being read
    stack:        Vec<Task>,
    done:         Option<INode>,            // what was read last
    vary:         Option<Variation>,        // None, read for no variant
    seen:         BTreeSet<String>,
    triggered:    BTreeSet<String>,
    declared:     Vec<String>,              // by the tables handed in, then by the text
    own_declared: HashSet<String>,
    declared_f:   bool,                     // the text declared its own
    /// What the objects state GENERALLY -- what a variant may adapt (H-73):
    /// member path -> true for an object, false for a value.
    general_kind: HashMap<usize, bool>,
    /// Every key a section states: owner's path, key, whether it holds an
    /// object, its position; checked when the text is read.
    pending:      Vec<(usize, String, bool, Position)>,
    /// AN OBJECT'S PATH IS A NUMBER, kept for the second reading. A member's
    /// name begins with what it is: 'k' a key, 'i' a list's index, 'g' the
    /// 'given' block, '@' a section.
    path_db:      HashMap<(usize, String), usize>,
    discard:      usize,                    // > 0: a statement read into nothing
    mute:         usize,                    // > 0: a section's text read a second time
    foreign_line: Option<usize>,            // the line whose foreign character the entry read has named (H-83)
    self_value:   Option<(String, Option<INode>)>,   // the general value of the key an entry is read in the place of
    around:       Around,
}

impl Parse<'_> {
    /// RETURN: nothing; the fault is recorded.
    fn fault(&mut self, kind: EParseFault, position: Position, message: String) {
        if self.stop.get() { return; }
        self.fault_list.push(ParseFault { kind, file: self.file.to_string(), position, message });
        self.room_checked();
    }

    /// RETURN: nothing; where the list has no room for a further fault, the
    ///         reading stops.
    fn room_checked(&mut self) {
        if self.fault_max > 0 && self.quiet == 0 && self.fault_list.len() >= self.fault_max { self.stop.set(true); }
    }

    /// RETURN: usize, a new, empty object at 'position'.
    fn object(&mut self, position: Position) -> usize {
        self.arena.push(IObject { position, entry_list: Vec::new(), private: None });
        self.arena.len() - 1
    }

    /// RETURN: Option<INode>, the entry 'name' of object 'o'.
    fn get(&self, o: usize, name: &str) -> Option<INode> {
        self.arena[o].entry_list.iter().find(|(k, _, _)| k == name).map(|(_, _, n)| n.clone())
    }

    /// RETURN: Option<INode>, the member 'name' of object 'o': an entry of it
    ///         first, then a key of its 'given { }' block.
    fn member(&self, o: usize, name: &str) -> Option<INode> {
        self.get(o, name).or_else(|| self.arena[o].private.and_then(|own| self.get(own, name)))
    }

    /// RETURN: usize, the 'given { }' object of 'o', made where none stands.
    fn private_of(&mut self, o: usize, position: Position) -> usize {
        if let Some(own) = self.arena[o].private { return own; }
        let own = self.object(position);
        self.arena[o].private = Some(own);
        own
    }

    /// RETURN: usize, the path of the member 'name' of the object at 'path'.
    fn child(&mut self, path: usize, name: String) -> usize {
        let next = self.path_db.len() + 1;
        *self.path_db.entry((path, name)).or_insert(next)
    }

    /// RETURN: nothing; the variant 'path' is declared.
    fn declare(&mut self, path: &str) { if !self.declared.iter().any(|v| v == path) { self.declared.push(path.to_string()); } }

    /// RETURN: usize, a public object -- a symbol table -- put into the arena.
    /// ITS OWN STACK, as 'public_object'.
    fn taken_in(&mut self, table: &ObjectNode) -> usize {
        enum Task<'b> { Visit(&'b Node), List(usize, Position), Object(&'b ObjectNode) }
        fn visit<'b>(object: &'b ObjectNode, task_list: &mut Vec<Task<'b>>) {
            let mut next = Some(object);
            while let Some(object) = next {
                task_list.push(Task::Object(object));
                for entry in object.entry_list.iter().rev() { task_list.push(Task::Visit(&entry.node)); }
                next = object.given.as_deref();
            }
        }
        let mut task_list = Vec::new();
        visit(table, &mut task_list);
        let mut built: Vec<INode> = Vec::new();
        while let Some(task) = task_list.pop() {
            match task {
                Task::Visit(Node::Scalar(s)) => built.push(INode::Scalar(s.clone())),
                Task::Visit(Node::List(list)) => {
                    task_list.push(Task::List(list.item_list.len(), list.position));
                    for item in list.item_list.iter().rev() { task_list.push(Task::Visit(item)); }
                }
                Task::Visit(Node::Object(object)) => visit(object, &mut task_list),
                Task::List(n, position) => {
                    let item_list = built.split_off(built.len() - n);
                    built.push(INode::List(Rc::new(item_list), position));
                }
                Task::Object(object) => {
                    let node_list = built.split_off(built.len() - object.entry_list.len());
                    let own = if object.given.is_some() { built.pop() } else { None };
                    let o = self.object(object.position);
                    self.arena[o].private = match own { Some(INode::Object(own)) => Some(own), _ => None };
                    self.arena[o].entry_list = object.entry_list.iter().zip(node_list)
                                                     .map(|(e, node)| (e.key.clone(), e.key_position, node)).collect();
                    built.push(INode::Object(o));
                }
            }
        }
        match built.pop() { Some(INode::Object(o)) => o, _ => unreachable!() }
    }

    /// RETURN: Node, the public node of 'node'.
    /// ITS OWN STACK, as the parse's (2026-12-20): the nodes are built
    /// bottom up, a level costing no call.
    fn public_object(&self, o: usize) -> ObjectNode {
        enum Task<'b> { Visit(&'b INode), List(usize, &'b Position), Object(usize) }
        //  An object is built when its entries are, and behind them the object
        //  of its 'given' block: pushed in the reverse order.
        fn visit<'b>(arena: &'b [IObject], o: usize, task_list: &mut Vec<Task<'b>>) {
            let mut chain = vec![o];
            while let Some(own) = arena[chain[chain.len() - 1]].private { chain.push(own); }
            for o in chain {
                task_list.push(Task::Object(o));
                for (_, _, node) in arena[o].entry_list.iter().rev() { task_list.push(Task::Visit(node)); }
            }
        }
        let mut task_list = Vec::new();
        visit(&self.arena, o, &mut task_list);
        let mut built: Vec<Node> = Vec::new();
        while let Some(task) = task_list.pop() {
            match task {
                Task::Visit(INode::Scalar(s)) => built.push(Node::Scalar(s.clone())),
                Task::Visit(INode::List(item_list, position)) => {
                    task_list.push(Task::List(item_list.len(), position));
                    for item in item_list.iter().rev() { task_list.push(Task::Visit(item)); }
                }
                Task::Visit(INode::Object(o)) => visit(&self.arena, *o, &mut task_list),
                Task::List(n, position) => {
                    let item_list = built.split_off(built.len() - n);
                    built.push(Node::List(ListNode { item_list, position: position.clone() }));
                }
                Task::Object(o) => {
                    let object = &self.arena[o];
                    let node_list = built.split_off(built.len() - object.entry_list.len());
                    let given = if object.private.is_none() { None } else {
                        match built.pop() { Some(Node::Object(own)) => Some(Box::new(own)), _ => unreachable!() }
                    };
                    let entry_list = object.entry_list.iter().zip(node_list).map(|((key, key_position, _), node)|
                        Entry { key: key.clone(), key_position: key_position.clone(), node }).collect();
                    built.push(Node::Object(ObjectNode { position: object.position, entry_list, given, variants: Vec::new() }));
                }
            }
        }
        match built.pop() { Some(Node::Object(object)) => object, _ => unreachable!() }
    }
}

/// What 'parse' reads (README H-67): a text, '&str' or 'String', as it
/// stands; bytes, '&[u8]' or 'Vec<u8>', as those of a text file -- UTF-8,
/// with or without its mark, or UTF-16 behind its mark.
pub trait Source {
    /// RETURN: Ok(the text); Err((kind, line, column)), the bytes are no
    ///         text: no "UTF-8" or no "UTF-16" stands at that place.
    fn text(&self) -> Result<std::borrow::Cow<'_, str>, (&'static str, i64, i64)>;
}

impl Source for str {
    fn text(&self) -> Result<std::borrow::Cow<'_, str>, (&'static str, i64, i64)> { Ok(std::borrow::Cow::Borrowed(self)) }
}

impl Source for String {
    fn text(&self) -> Result<std::borrow::Cow<'_, str>, (&'static str, i64, i64)> { Ok(std::borrow::Cow::Borrowed(self)) }
}

impl Source for Vec<u8> {
    fn text(&self) -> Result<std::borrow::Cow<'_, str>, (&'static str, i64, i64)> { self[..].text() }
}

impl<const N: usize> Source for [u8; N] {
    fn text(&self) -> Result<std::borrow::Cow<'_, str>, (&'static str, i64, i64)> { self[..].text() }
}

impl Source for [u8] {
    /// RETURN: Ok(the text the bytes hold), read as their byte order mark
    ///         says: UTF-16 of either order behind its mark, else UTF-8, its
    ///         mark dropped; Err, at the first byte that does not fit.
    fn text(&self) -> Result<std::borrow::Cow<'_, str>, (&'static str, i64, i64)> {
        let wide_f = self.len() >= 2 && ((self[0] == 0xFF && self[1] == 0xFE) || (self[0] == 0xFE && self[1] == 0xFF));
        if !wide_f {
            let data = if self.starts_with(&[0xEF, 0xBB, 0xBF]) { &self[3..] } else { self };
            return match std::str::from_utf8(data) {
                Ok(text)   => Ok(std::borrow::Cow::Borrowed(text)),
                Err(error) => {
                    let before = std::str::from_utf8(&data[..error.valid_up_to()]).unwrap_or("");
                    let (line, column) = place_behind(before);
                    Err(("UTF-8", line, column))
                }
            };
        }
        let big_f = self[0] == 0xFE;
        let unit  = |k: usize| -> u32 { if big_f { (self[k] as u32) << 8 | self[k + 1] as u32 }
                                        else     { (self[k + 1] as u32) << 8 | self[k] as u32 } };
        let mut text = String::new();
        let mut i    = 2;
        while i < self.len() {
            let mut code = if i + 2 <= self.len() { Some(unit(i)) } else { None };
            let mut step = 2;
            if let Some(high) = code {
                if (0xD800..=0xDFFF).contains(&high) {
                    code = None;
                    if high <= 0xDBFF && i + 4 <= self.len() {
                        let low = unit(i + 2);
                        if (0xDC00..=0xDFFF).contains(&low) { code = Some(0x10000 + ((high - 0xD800) << 10) + (low - 0xDC00)); step = 4; }
                    }
                }
            }
            match code.and_then(char::from_u32) {
                Some(c) => text.push(c),
                None    => { let (line, column) = place_behind(&text); return Err(("UTF-16", line, column)); }
            }
            i += step;
        }
        Ok(std::borrow::Cow::Owned(text))
    }
}

/// RETURN: (line, column), the place behind the last character of 'text':
///         every line end is one -- CR LF, CR, LF.
fn place_behind(text: &str) -> (i64, i64) {
    let (mut line, mut column, mut cr_f) = (1, 1, false);
    for c in text.chars() {
        if c == '\n' && cr_f { }
        else if c == '\n' || c == '\r' { line += 1; column = 1; }
        else { column += 1; }
        cr_f = c == '\r';
    }
    (line, column)
}

/// RETURN: Vec<SourceLine>, the lines of 'text', numbered from 1: every line
///         end is one -- CR LF, CR, LF (ruled 2026-12-20).
fn source_lines(text: &str) -> Vec<SourceLine> {
    let mut result = Vec::new();
    let mut held   = String::new();
    let mut chars  = text.chars().peekable();
    while let Some(c) = chars.next() {
        if c != '\n' && c != '\r' { held.push(c); continue; }
        if c == '\r' && chars.peek() == Some(&'\n') { chars.next(); }
        result.push(SourceLine { text: std::mem::take(&mut held), line: result.len() as i64 + 1, column_offset: 0 });
    }
    result.push(SourceLine { text: held, line: result.len() as i64 + 1, column_offset: 0 });
    result
}

/// RETURN: (ObjectNode, Vec<ParseFault>), the empty document and the one
///         fault that says why nothing was read.
fn nothing_read(kind: EParseFault, file: &str, position: Position, message: String) -> (ObjectNode, Vec<ParseFault>) {
    (ObjectNode { position: Position { line: 1, column: 1 }, entry_list: Vec::new(), given: None, variants: Vec::new() },
     vec![ParseFault { kind, file: file.to_string(), position, message }])
}

/// RETURN: (ObjectNode, Vec<ParseFault>), the document: every entry of the
///         outermost level, possibly empty; and every fault found, empty on
///         a clean parse. 'file' names the file for the faults; nothing is
///         opened by it. 'reading' says what the text is read for, and takes
///         what came of it; None: for no variant, no symbol table handed in,
///         every fault collected.
///         THE DOCUMENT IS EMPTY where the reading did not reach the text's
///         end: the bytes are no text; 'reading' names no variant, two of
///         one namespace, or one that neither the text nor a symbol table
///         handed in declares (one fault of the kind READING, at no place);
///         or the room for faults is full. A text that declares nothing
///         reads as it stands, whatever is named.
///
/// 'source' IS WHAT IS READ (README H-67, H-84): '&str', the text; '&[u8]',
/// the bytes of a text file. A line ends by LF, CR LF or CR.
pub fn parse<S: Source + ?Sized>(source: &S, file: &str, reading: Option<&mut Reading>) -> (ObjectNode, Vec<ParseFault>) {
    let mut nothing = Reading::default();
    let reading     = reading.unwrap_or(&mut nothing);
    let nowhere     = Position { line: 0, column: 0 };
    reading.triggered.clear();
    reading.seen.clear();
    let text = match source.text() {
        Ok(text)                  => text,
        Err((name, line, column)) => return nothing_read(EParseFault::Syntax, file, Position { line, column },
                                                         format!("no {} stands here", name)),
    };
    //  A BYTE ORDER MARK before the text is no part of it (ruled 2026-12-20).
    let owned     = source_lines(text.strip_prefix('\u{feff}').unwrap_or(&text));
    let line_list = &owned[..];
    let mut namespace_db: HashMap<&str, &str> = HashMap::new();
    for name in &reading.variant_set {
        if section_path(&name.chars().collect::<Vec<char>>()) != *name || !name.contains('.') {
            return nothing_read(EParseFault::Reading, file, nowhere,
                                format!("'{}' names no variant: a variant is '<NAMESPACE>.<NAME>', without '@'", name));
        }
        if let Some(other) = namespace_db.insert(namespace_of(name), name) {
            return nothing_read(EParseFault::Reading, file, nowhere,
                                format!("'{}' and '{}' lie in one namespace, '{}': a reading selects one variant of a namespace",
                                        other, name, namespace_of(name)));
        }
    }
    if reading.variant_set.is_empty() {
        let (document, mut p) = read(line_list, file, reading, None, HashMap::new());
        return (document, std::mem::take(&mut p.fault_list));
    }
    //  TWO READINGS (README H-73): the first finds where the sections that
    //  apply stand; where none does, it is the answer. The second puts each
    //  section's entry where the general one stands, so that every relation
    //  below it reads the variant's value.
    let vary = Variation { name_set: reading.variant_set.clone(), apply_f: false, pick_db: HashMap::new(), applied: HashSet::new() };
    let (document, mut p) = read(line_list, file, reading, Some(vary), HashMap::new());
    if p.stop.get() { return (document, std::mem::take(&mut p.fault_list)); }
    if !p.declared.is_empty() {
        if let Some(lacking) = reading.variant_set.iter().find(|&name| !p.declared.contains(name)) {
            let declared = p.declared.iter().filter(|v| v.contains('.')).map(|v| format!("@{}", v)).collect::<Vec<_>>();
            return nothing_read(EParseFault::Reading, file, nowhere,
                                format!("'{}' is not declared by the text or a symbol table handed in; declared: {}",
                                        lacking, declared.join(", ")));
        }
    }
    let mut vary = p.vary.take().expect("read for variants");
    //  A VARIANT ADAPTS WHAT STANDS (H-73): an entry picked for a key that the
    //  object does not state as a value is a fault, and applies nowhere.
    vary.pick_db.retain(|path, _| p.general_kind.get(path) == Some(&false));
    if vary.pick_db.is_empty() { return (document, std::mem::take(&mut p.fault_list)); }
    vary.apply_f = true;
    let path_db = std::mem::take(&mut p.path_db);
    let (document, mut p) = read(line_list, file, reading, Some(vary), path_db);
    (document, std::mem::take(&mut p.fault_list))
}

/// RETURN: Ok(document, faults), as 'parse' of bytes: of what 'stream' holds
///         from where it stands to its end; it is not closed.
///         Err, the stream cannot be read.
pub fn parse_stream<R: std::io::Read + ?Sized>(stream: &mut R, file: &str, reading: Option<&mut Reading>)
                                               -> std::io::Result<(ObjectNode, Vec<ParseFault>)> {
    let mut data = Vec::new();
    stream.read_to_end(&mut data)?;
    Ok(parse(&data[..], file, reading))
}

/// RETURN: (ObjectNode, Parse), the document of one reading, and the parse:
///         its faults, and what it found out about the variants.
fn read<'a>(line_list: &[SourceLine], file: &'a str, reading: &mut Reading, vary: Option<Variation>,
            path_db: HashMap<(usize, String), usize>) -> (ObjectNode, Parse<'a>) {
    let mut cursor = Cursor::new(line_list);
    let mut p = Parse { file, fault_list: Vec::new(), fault_max: reading.fault_max, quiet: 0, stop: cursor.stop.clone(), arena: Vec::new(), scope: None, stack: Vec::new(), done: None, vary,
                        seen: BTreeSet::new(), triggered: BTreeSet::new(), declared: Vec::new(), own_declared: HashSet::new(),
                        declared_f: false, general_kind: HashMap::new(), pending: Vec::new(), path_db, discard: 0, mute: 0, foreign_line: None,
                        self_value: None, around: None };
    for table in &reading.given { for path in &table.variants { p.declare(path); } }
    let mut outer: Scope = None;
    for table in reading.given.iter().rev() {
        if table.entry_list.is_empty() && table.given.is_none() { continue; }    // a declaration of variants alone
        let o = p.taken_in(table);
        outer = inside(Seen::Handed(o), &outer);
    }
    let root       = p.object(cursor.position());
    parse_body(&mut cursor, &mut p, root, None, &outer, 0, (Some(root), 0), None);
    while let Some(task) = p.stack.pop() {
        if p.stop.get() { break; }
        task(&mut cursor, &mut p);
    }
    if p.stop.get() {
        //  THE ROOM FOR FAULTS IS FULL (o-17): what stands is of a text cut short.
        p.stack.clear();
        p.fault_list.truncate(p.fault_max);
        reading.seen.append(&mut p.seen);
        reading.triggered.append(&mut p.triggered);
        return (ObjectNode { position: Position { line: 1, column: 1 }, entry_list: Vec::new(), given: None, variants: Vec::new() }, p);
    }
    check_adapted(&mut p);
    let mut document = p.public_object(root);
    document.variants = p.declared.clone();
    reading.seen.append(&mut p.seen);
    reading.triggered.append(&mut p.triggered);
    (document, p)
}

/// RETURN: Some(ObjectNode), the SYMBOL TABLE of the text (README H-75): the
///         keys of its outermost 'given { }' block and the variants it
///         declares, for the 'given' of another reading; None, the text states
///         no 'given' block and declares no variant.
pub fn givens(document: &ObjectNode) -> Option<ObjectNode> {
    if document.given.is_none() && document.variants.is_empty() { return None; }
    let mut table = match &document.given {
        Some(own) => (**own).clone(),
        None      => ObjectNode { position: document.position, entry_list: Vec::new(), given: None, variants: Vec::new() },
    };
    table.variants = document.variants.clone();
    Some(table)
}

/// RETURN: ObjectNode, a symbol table of plain values, in the order given,
///         every node at 1:1.
pub fn symbol_table(value_list: &[(&str, Value)]) -> ObjectNode {
    let position = Position { line: 1, column: 1 };
    ObjectNode { position, given: None, variants: Vec::new(),
                 entry_list: value_list.iter().map(|(key, value)| Entry {
                     key: key.to_string(), key_position: position,
                     node: Node::Scalar(ScalarNode { value: value.clone(), position }) }).collect() }
}

/// RETURN: nothing; 'read' runs next, and 'rest' after it, with what it left in
///         'p.done'.
fn after(p: &mut Parse, read: impl FnOnce(&mut Cursor, &mut Parse) + 'static, rest: impl FnOnce(&mut Cursor, &mut Parse) + 'static) {
    p.stack.push(Box::new(rest));
    p.stack.push(Box::new(read));
}

/// RETURN: nothing; a syntax fault is recorded.
fn syntax(p: &mut Parse, position: Position, message: String) { p.fault(EParseFault::Syntax, position, message); }

/// RETURN: &str, the namespace of the variant 'name': what stands before its
///         last dot; all of it, where it has none.
fn namespace_of(name: &str) -> &str { name.rfind('.').map_or(name, |k| &name[..k]) }

/// RETURN: String, the name that begins 'text' -- letters, digits and '_'.
fn variant_name(text: &[char]) -> String { text.iter().take_while(|c| c.is_ascii_alphanumeric() || **c == '_').collect() }

/// RETURN: String, the names parted by dots that begin 'text'; '', none does.
fn section_path(text: &[char]) -> String {
    let mut result = variant_name(text);
    if result.is_empty() { return result; }
    while text.get(result.len()) == Some(&'.') {
        let further = variant_name(&text[result.len() + 1..]);
        if further.is_empty() { break; }
        result = format!("{}.{}", result, further);
    }
    result
}

/// RETURN: nothing; what follows an entry on its line is checked -- the
///         entry began on line 'line_before'.
fn after_entry(cursor: &mut Cursor, p: &mut Parse, line_before: usize) {
    if cursor.i_col == 0 && cursor.i_line > line_before { return; }   // it left its line already
    if cursor.at_end() { return; }
    // A '}' BEHIND A VALUE is no separator's business: it closes this
    // object, or the body says "unmatched '}'" itself.
    if step_foreign(cursor, p) {
        if rest_of_line_free(cursor, Some('}')).is_some() { cursor.skip_entry("}"); }
    } else if let Some(found) = rest_of_line_free(cursor, Some('}')) {
        separator_fault(cursor, p, "a value", found);
        cursor.skip_entry("}");
    }
    if p.mute == 0 { p.foreign_line = None; }
}

/// RETURN: nothing; the entries up to 'terminator' ('}', or None, the text's
///         end) are read into object 'o', which is what is 'done'. 'outer' are
///         the objects around it, 'path' names the body from the document,
///         'owner' is whose sections stand here, 'section' the section the
///         body is of.
fn parse_body(cursor: &mut Cursor, p: &mut Parse, o: usize, terminator: Option<char>, outer: &Scope, path: usize, owner: Owner,
              section: Option<Rc<Section>>) {
    parse_rows_body(cursor, p, o, terminator, outer, path, owner, section, None);
}

/// RETURN: nothing; as 'parse_body' -- 'rows': the entries are the rows of that
///         folded table; None, none.
#[allow(clippy::too_many_arguments)]
fn parse_rows_body(cursor: &mut Cursor, p: &mut Parse, o: usize, terminator: Option<char>, outer: &Scope, path: usize, owner: Owner,
                   section: Option<Rc<Section>>, rows: Option<Rc<Rows>>) {
    body_goes_on(cursor, p, o, terminator, inside(Seen::Object(o), outer), path, owner, section, LevelRef::default(), rows);
}

#[allow(clippy::too_many_arguments)]
fn body_goes_on(cursor: &mut Cursor, p: &mut Parse, o: usize, terminator: Option<char>, scope: Scope, path: usize, owner: Owner,
                section: Option<Rc<Section>>, level: LevelRef, rows: Option<Rc<Rows>>) {
    loop {
        skip_blank(cursor);
        if step_foreign(cursor, p) { continue; }
        if cursor.at_end() {
            if let Some(t) = terminator { syntax(p, cursor.position(), format!("unterminated object: '{}' missing", t)); }
            p.done = Some(INode::Object(o));
            return;
        }
        let c = cursor.peek(0);
        if c.is_some() && c == terminator { cursor.skip(1); p.done = Some(INode::Object(o)); return; }
        if c != Some('}') { break; }
        syntax(p, cursor.position(), "unmatched '}'".to_string());
        cursor.skip(1);
    }
    let line = cursor.i_line;
    let (scope_in, section_in, level_in) = (scope.clone(), section.clone(), level.clone());
    let form = match &rows { Some(rows) => Form::Rows(rows.clone()), None => Form::Plain };
    after(p,
          move |cursor, p| match section_in {
              None          => parse_entry(cursor, p, o, scope_in, path, None, owner, level_in, form),
              Some(section) => parse_section_entry(cursor, p, section, scope_in, path, owner, level_in, form),
          },
          move |cursor, p| {
              after_entry(cursor, p, line);
              body_goes_on(cursor, p, o, terminator, scope, path, owner, section, level, rows);
          });
}

/// RETURN: nothing; one entry of 'section' is read into its body, and its key
///         noted, to be checked against what the object states
///         ('check_adapted'). ITS FAULTS ARE SAID HERE, in every reading. In
///         the first, a value of a section that applies is PICKED for its key
///         where no deeper section picks one.
#[allow(clippy::too_many_arguments)]
fn parse_section_entry(cursor: &mut Cursor, p: &mut Parse, section: Rc<Section>, scope: Scope, path: usize, owner: Owner,
                       level: LevelRef, form: Form) {
    let begin  = (cursor.i_line, cursor.i_col);
    let cell   = if let Form::Cell(cell) = &form { Some(cell.clone()) } else { None };
    let bare_f = match &cell { Some(cell) => !cell.quoted_f, None => cursor.peek(0) != Some('"') };
    let peeked = match &cell {
        Some(cell) => Some((cell.key.clone(), cursor.peek(0) == Some('{'))),
        None       => peeked_key(cursor, p, matches!(form, Form::Rows(_)), false),
    };
    let plain_f = matches!(form, Form::Plain);
    //  ONE MISTAKE, ONE FAULT: a key stated twice in the section, a path
    //  ('a.b') or 'given' -- refused as written -- is not checked too.
    if let Some((key, mut object_f)) = peeked {
        if p.mute == 0 && p.get(section.body, &key).is_none() && !(bare_f && (key.contains('.') || key == "given")) {
            //  The columns of a table behind the key are passed over.
            if plain_f { if let Some((_, with_head_f)) = peeked_key(cursor, p, false, true) { object_f = with_head_f; } }
            p.pending.push((section.owner_path, key, object_f, cursor.position()));
        }
    }
    let n = p.arena[section.body].entry_list.len();
    let (body, section_in) = (section.body, section.clone());
    after(p,
          move |cursor, p| parse_entry(cursor, p, body, scope, path, Some(section_in), owner, level, form),
          move |_, p| {
              if !section.record_f || p.arena[body].entry_list.len() <= n { return; }
              let key = match p.arena[body].entry_list.last() {
                  Some((_, _, INode::Object(_))) | None => return,
                  Some((key, _, _)) => format!("k{}", key),
              };
              let member = p.child(section.owner_path, key);
              let vary   = p.vary.as_mut().expect("read for variants");
              if vary.pick_db.get(&member).map_or(true, |standing| standing.depth < section.depth) {
                  vary.pick_db.insert(member, Rc::new(Pick { place: begin, body_path: section.body_path, depth: section.depth,
                                                             context: section.context.clone(), cell }));
              }
          });
}

/// RETURN: Some(key, object_f), the key that begins at the cursor, and whether
///         its entry holds an object ('k { }', 'k: { }' -- with 'head_f', a
///         table 'k [ ... ] { }': its columns are passed over -- or a row of
///         one, 'row_f'); None, no key begins there. The cursor stays, no
///         fault is recorded.
fn peeked_key(cursor: &mut Cursor, p: &mut Parse, row_f: bool, head_f: bool) -> Option<(String, bool)> {
    if cursor.peek(0) == Some('@') { return None; }
    let (i_line, i_col) = (cursor.i_line, cursor.i_col);
    let loud = std::mem::take(&mut p.fault_list); p.quiet += 1;
    let mut key = parse_key(cursor, p);
    p.fault_list = loud; p.quiet -= 1;
    //  A key that a foreign character parts from no binder is none: the entry
    //  says that alone (H-83).
    let k = gap_end(cursor.text(), cursor.i_col);
    if k != blank_end(cursor.text(), cursor.i_col) && !matches!(cursor.text().get(k), Some(':') | Some('{')) { key = None; }
    cursor.i_col = k;
    if head_f && !row_f && cursor.peek(0) == Some('[') {
        let loud = std::mem::take(&mut p.fault_list); p.quiet += 1;
        parse_head(cursor, p, "");
        p.fault_list = loud; p.quiet -= 1;
    }
    if cursor.peek(0) == Some(':') { cursor.skip(1); cursor.i_col = gap_end(cursor.text(), cursor.i_col); }
    let object_f = row_f || cursor.peek(0) == Some('{');
    cursor.i_line = i_line; cursor.i_col = i_col;
    key.map(|key| (key, object_f))
}

/// RETURN: nothing. A VARIANT ADAPTS WHAT STANDS (ruled 2026-12-21, README
///         H-73): every key a section states must be stated by its object
///         generally, an object as an object and a value as a value; a fault
///         each, else -- the same in every reading.
fn check_adapted(p: &mut Parse) {
    let mut refused: HashSet<usize> = HashSet::new();       // paths below a key refused: no second fault there
    let mut pending = std::mem::take(&mut p.pending);
    pending.sort_by_key(|(_, _, _, position)| (position.line, position.column));
    for (path, key, object_f, position) in pending {
        let member = p.child(path, format!("k{}", key));
        let kind   = p.general_kind.get(&member).copied();
        if refused.contains(&path) { if object_f { refused.insert(member); } continue; }
        if object_f && kind != Some(true) { refused.insert(member); }
        match (kind, object_f) {
            (None, _)            => syntax(p, position, format!("'{}': the object states no '{}'; a variant adapts what stands", key, key)),
            (Some(true), false)  => syntax(p, position, format!("'{}' is an object; a variant adapts its members: '{} {{ ... }}'", key, key)),
            (Some(false), true)  => syntax(p, position, format!("'{}' is a value, not an object; a variant replaces it as a value", key)),
            _ => {}
        }
    }
}

/// RETURN: None, what follows a value on its line is a ',', the line's end,
///         a comment, or 'closer'; Some(c), else -- what stands there. A
///         BLANK NEVER SEPARATES (intend/61 o-10, ruled 2026-12-19).
fn rest_of_line_free(cursor: &Cursor, closer: Option<char>) -> Option<char> {
    let text = cursor.text();
    let k    = blank_end(text, cursor.i_col);
    if k >= text.len() || text[k] == '#' || text[k] == ',' || (text[k] == '/' && text.get(k + 1) == Some(&'/')) { return None; }
    if Some(text[k]) == closer { return None; }
    Some(text[k])
}

/// RETURN: nothing; "after <what> stands ',' or the line's end, not ..." is
///         recorded where the stray text begins.
fn separator_fault(cursor: &Cursor, p: &mut Parse, what: &str, found: char) {
    let at = cursor.position();
    let column = at.column + (blank_end(cursor.text(), cursor.i_col) - cursor.i_col) as i64;
    p.fault(EParseFault::Syntax, Position { line: at.line, column },
            format!("after {} stands ',' or the line's end, not {}", what, what_it_is(&found.to_string())));
}

/// RETURN: bool, nothing but blanks, a comment, or a ',', '}' or ']' follows
///         'i' on the line: a binder stands without its value.
fn value_missing(text: &[char], i: usize) -> bool {
    let k = blank_end(text, i);
    k >= text.len() || "#,}]".contains(text[k]) || (text[k] == '/' && text.get(k + 1) == Some(&'/'))
}

/// RETURN: Some(usize), the object the member 'name' of object 'o' holds --
///         made, and empty, where none stands yet; None, the member stands
///         and holds no object: the path 'key' cannot describe a member of
///         it (fault recorded).
fn member_object(p: &mut Parse, o: usize, name: &str, quoted_f: bool, key: &str, key_position: &Position) -> Option<usize> {
    if name == "given" && !quoted_f { return Some(p.private_of(o, key_position.clone())); }
    match p.get(o, name) {
        None => {
            let result = p.object(key_position.clone());
            p.arena[o].entry_list.push((name.to_string(), key_position.clone(), INode::Object(result)));
            Some(result)
        }
        Some(INode::Object(standing)) => Some(standing),
        Some(node) => {
            p.fault(EParseFault::Syntax, key_position.clone(),
                    format!("'{}' holds {}; '{}' cannot describe a member of it", name, kind_text(&node), key));
            None
        }
    }
}

/// RETURN: bool, the key is bound: the cursor stands before its value, or at
///         the brace that binds without a sign; false, it is not (fault
///         recorded, the parse recovered). 'key_col': where the key began.
fn bound_f(cursor: &mut Cursor, p: &mut Parse, key: &str, key_col: usize) -> bool {
    match cursor.peek(0) {
        Some(':') => {
            cursor.skip(1);
            let foreign_said_f = step_foreign(cursor, p);
            if value_missing(cursor.text(), cursor.i_col) {
                //  A BINDER WITH NO VALUE (intend/61 o-10): nothing is written 'null'.
                if !foreign_said_f {
                    p.fault(EParseFault::Syntax, cursor.position(),
                            "a value is missing after ':'; nothing is written 'null'".to_string());
                }
                let k = blank_end(cursor.text(), cursor.i_col);
                if k < cursor.text().len() && ",}]".contains(cursor.text()[k]) { cursor.i_col = k; } else { cursor.skip_entry("}"); }
                return false;
            }
            skip_space(cursor);
        }
        Some('{') => {}                                     // a brace binds without a sign
        Some('+') if cursor.peek(1) == Some('=') => {
            p.fault(EParseFault::Refused, cursor.position(), "'+=' does not exist here".to_string());
            cursor.skip_entry("}");
            return false;
        }
        Some('=') => {
            //  ONLY ':' BINDS (intend/61 o-10, ruled 2026-12-19).
            p.fault(EParseFault::Refused, cursor.position(), "'=' does not exist here: a key is bound with ':'".to_string());
            cursor.skip_entry("}");
            return false;
        }
        Some(c) if c != '\n' && KEY_STOP.contains(c) && !",}]#".contains(c) => {
            let rest: String = cursor.text()[key_col..].iter().collect();
            let written = rest.split(|x| x == ':' || x == '{' || x == '=').next().unwrap_or("").trim_matches(|c| c == ' ' || c == '\t').to_string();
            p.fault(EParseFault::Syntax, cursor.position(),
                    format!("'{}' cannot stand in a bare key: a key with it carries quotes: \"{}\"", c, written));
            cursor.skip_entry("}");
            return false;
        }
        _ => {
            p.fault(EParseFault::Syntax, cursor.position(), format!("expected ':' or '{{' after key '{}'", key));
            cursor.skip_entry("}");
            return false;
        }
    }
    true
}

/// RETURN: nothing; one 'key: value' pair -- or a variant section, or the
///         declaration 'variants [ ... ]' -- is read into object 'o', whose
///         path is 'path'; faults recover at the next line. 'section' is the
///         one the entry stands in directly, 'owner' whose sections stand
///         here, 'level' the sections of this level.
#[allow(clippy::too_many_arguments)]
fn parse_entry(cursor: &mut Cursor, p: &mut Parse, mut o: usize, mut scope: Scope, mut path: usize, section: Option<Rc<Section>>,
               owner: Owner, level: LevelRef, form: Form) {
    let cell = if let Form::Cell(cell) = &form { Some(cell.clone()) } else { None };
    let rows = if let Form::Rows(rows) = &form { Some(rows.clone()) } else { None };
    if cursor.peek(0) == Some('@') && cell.is_none() {
        match &rows {
            Some(rows) => refused_section(cursor, p, rows),
            None       => parse_section(cursor, p, owner, path, level, scope),
        }
        return;
    }
    let begin        = (cursor.i_line, cursor.i_col);
    let (entry_scope, entry_path) = (scope.clone(), path);
    let key_position = cursor.position();
    let quoted_f     = match &cell { Some(cell) => cell.quoted_f, None => cursor.peek(0) == Some('"') };
    let key = match &cell {
        Some(cell) => cell.key.clone(),
        None       => match parse_key(cursor, p) {
            Some(key) => key,
            None      => { cursor.skip_entry("}"); return; }
        },
    };
    if !quoted_f && key == "include" {
        //  'include' BARE IS REFUSED, IN QUOTES IT IS A KEY (2026-12-20).
        p.fault(EParseFault::Refused, key_position,
                "'include' is not supported: a specification refers to nothing outside its file; a key of that name carries quotes: \"include\"".to_string());
        cursor.skip_entry("}");
        return;
    }
    //  Blanks only: a comment between a key and its binder leaves the key
    //  without one.
    //  A cell stands where its value begins; no binder is looked for.
    if cell.is_none() { cursor.i_col = blank_end(cursor.text(), cursor.i_col); }
    //  A FOREIGN CHARACTER IS NAMED AND STEPPED OVER: where the binder stands
    //  behind it, the entry is read on (README H-83).
    if cell.is_none() && step_foreign(cursor, p) && !matches!(cursor.peek(0), Some(':') | Some('{'))
       && !(cursor.peek(0) == Some('[') && (quoted_f || key != "given")) {
        cursor.skip_entry("}");
        return;
    }
    if !quoted_f && key == "variants" {
        let top_f = path == 0 && section.is_none() && p.around.is_none() && p.discard == 0;
        declaration(cursor, p, key_position, top_f);
        return;
    }
    //  A FOLDED TABLE (README H-85): the columns stand behind the key.
    let mut head: Option<Rc<Rows>> = None;
    if rows.is_some() {
        if cursor.peek(0) != Some(':') {
            let written = if quoted_f { format!("\"{}\"", key) } else { key.clone() };
            syntax(p, cursor.position(), format!("a row of a table is written '{}: [ ... ]'", written));
            skip_block(cursor, "}");
            return;
        }
    } else if cell.is_none() && cursor.peek(0) == Some('[') && (quoted_f || key != "given") {
        head = parse_head(cursor, p, &key).map(Rc::new);
        if head.is_none() { cursor.skip_entry("}"); return; }
    }
    if cell.is_none() && !bound_f(cursor, p, &key, begin.1) { return; }
    if rows.is_some() && cursor.peek(0) != Some('[') {
        syntax(p, cursor.position(), "a row of a table is written '[ ... ]', a cell per column".to_string());
        skip_block(cursor, "}");
        return;
    }
    //  A DOT IN A BARE KEY IS A PATH, as in HOCON (intend/61 o-10): a key in
    //  quotes is one key, dots and all.
    let name_list: Vec<String> = if quoted_f || !key.contains('.') { vec![key.clone()] }
                                 else { key.split('.').map(|s| s.to_string()).collect() };
    if name_list.iter().any(|part| part.is_empty()) {
        syntax(p, key_position, format!("'{}' is no path: a name is missing beside a dot", key));
        cursor.skip_entry("}");
        return;
    }
    let last = name_list.len() - 1;
    if section.is_some() && (last > 0 || (!quoted_f && key == "given")) {
        //  A SECTION ADAPTS ITS OBJECT MEMBER BY MEMBER, an object in it the
        //  members of the object of that name: written as the object is.
        syntax(p, key_position, if last == 0 { "'given' stands in no variant section".to_string() } else {
            format!("a variant section states keys as its object does, not '{}': '{} {{ {}: ... }}'{}",
                    key, name_list[..last].join(" { "), name_list[last], " }".repeat(last - 1))
        });
        cursor.skip_entry("}");
        return;
    }
    let general_f = section.is_none() && p.mute == 0;
    let apply_f   = p.discard == 0 && section.is_none() && p.vary.as_ref().map_or(false, |vary| vary.apply_f);
    let mut k = 0;
    let member = loop {
        let given_f = !quoted_f && name_list[k] == "given";
        let member  = p.child(path, if given_f { "g".to_string() } else { format!("k{}", name_list[k]) });
        if !given_f {
            if general_f && k < last { p.general_kind.insert(member, true); }
            if apply_f && p.vary.as_ref().map_or(false, |vary| vary.pick_db.contains_key(&member)) {
                overridden(cursor, p, begin, entry_scope, entry_path, o, path, member, scope, name_list[..=k].to_vec(), form);
                return;
            }
        }
        if k == last { break member; }
        o = match member_object(p, o, &name_list[k], quoted_f, &key, &key_position) {
            Some(o) => o,
            None    => { cursor.skip_entry("}"); return; }
        };
        scope = inside(Seen::Object(o), &scope);
        path  = member;
        k    += 1;
    };
    let name    = name_list[last].clone();
    let brace_f = cursor.peek(0) == Some('{');
    if name == "given" && !quoted_f {
        //  THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates and
        //  expressions below, part of no result.
        if !brace_f {
            after(p, move |cursor, p| parse_value(cursor, p, false, scope, 0),
                  move |_, p| syntax(p, key_position,
                      "'given' holds the keys that templates and expressions name; it is written 'given { ... }'".to_string()));
            return;
        }
        let own = p.private_of(o, key_position);
        cursor.skip(1);
        parse_body(cursor, p, own, Some('}'), &scope, member, (Some(own), member), None);
        return;
    }
    if section.is_some() {
        let general = general_value(p, &name, owner, &scope);
        scope = inside(Seen::General(name.clone(), general), &scope);
        p.self_value = None;
    }
    //  AN OBJECT, HOWEVER IT IS WRITTEN: '{ }', a table of named rows, a row.
    let object_f = brace_f || rows.is_some();
    if let Some(rows) = &rows {
        if p.discard == 0 && !rows.row_set.borrow_mut().insert(member) {
            //  ONE MISTAKE, ONE FAULT: a row stated twice is refused whole.
            syntax(p, key_position, format!("duplicate key '{}'; the first stands, this one is refused", key));
            skip_block(cursor, "}");
            return;
        }
    }
    let standing   = p.get(o, &name);
    let standing_f = standing.is_some();
    let stands     = if let Some(INode::Object(standing_o)) = standing { Some(standing_o) } else { None };
    let enter = move |p: &mut Parse, node: INode| {
        if standing_f { syntax(p, key_position, format!("duplicate key '{}'; the first stands, this one is refused", key)); }
        else          { p.arena[o].entry_list.push((name, key_position, node)); }
    };
    if let (Some(section), true) = (&section, object_f) {
        //  AN OBJECT IN A SECTION ADAPTS THE MEMBERS of the general object of
        //  its name (ruled 2026-12-21): read as a section of that object.
        cursor.skip(1);
        let into       = match stands { Some(into) => into, None => p.object(key_position) };
        let owner_path = p.child(section.owner_path, format!("k{}", name_list[last]));
        let inner      = Rc::new(Section { owner_path, body: into, body_path: member, depth: section.depth,
                                           context: section.context.clone(), record_f: section.record_f });
        after(p, move |cursor, p| match rows {
                  Some(rows) => parse_row(cursor, p, rows, into, &scope, member, (None, owner_path), Some(inner)),
                  None       => parse_rows_body(cursor, p, into, Some('}'), &scope, member, (None, owner_path), Some(inner), head),
              },
              move |_, p| if stands.is_none() { enter(p, INode::Object(into)) });
        return;
    }
    if general_f { p.general_kind.insert(member, object_f || stands.is_some()); }
    if let (Some(into), true) = (stands, object_f) {
        //  FURTHER MEMBERS OF AN OBJECT THAT STANDS: described, not merged.
        cursor.skip(1);
        match rows {
            Some(rows) => parse_row(cursor, p, rows, into, &scope, member, (Some(into), member), None),
            None       => parse_rows_body(cursor, p, into, Some('}'), &scope, member, (Some(into), member), None, head),
        }
        return;
    }
    let cell_f = cell.is_some();
    after(p, move |cursor, p| {
              if head.is_some() && !object_f { parse_row_list(cursor, p, head.expect("a head"), scope, member); }
              else if head.is_some() || rows.is_some() {
                  cursor.skip(1);
                  let o = p.object(cursor.position());
                  match rows {
                      Some(rows) => parse_row(cursor, p, rows, o, &scope, member, (Some(o), member), None),
                      None       => parse_rows_body(cursor, p, o, Some('}'), &scope, member, (Some(o), member), None, head),
                  }
              }
              else { parse_value(cursor, p, cell_f, scope, member); }
          },
          move |_, p| if let Some(node) = p.done.take() {      // None: the value parser has recovered already
              if general_f { p.general_kind.insert(member, matches!(node, INode::Object(_))); }
              enter(p, node);
          });
}

// ------------------------------------------------------------ folded tables

/// RETURN: Some(Rows), the columns of the folded table 'key'; the cursor stands
///         on the '{' or ':' that opens its rows. None, no table stands here
///         (fault recorded). A column is a key, written as a key. A COLUMN
///         THAT IS NONE is a fault, and the rows are read all the same: one
///         mistake, one fault. Its faults are said only where rows follow:
///         '[ 1, 2 ]' behind a key is a list whose ':' was forgotten.
fn parse_head(cursor: &mut Cursor, p: &mut Parse, key: &str) -> Option<Rows> {
    let said = std::mem::take(&mut p.fault_list); p.quiet += 1;
    let mut cell_list: Vec<Option<Rc<Cell>>> = Vec::new();
    let mut column_list: Vec<(String, Vec<String>)> = Vec::new();
    cursor.skip(1);
    loop {
        skip_blank(cursor);
        if step_foreign(cursor, p) { continue; }
        if cursor.at_end() {
            p.fault_list = said; p.quiet -= 1;
            syntax(p, cursor.position(), format!("unterminated columns of '{}': ']' missing", key));
            return None;
        }
        if cursor.peek(0) == Some(']') { cursor.skip(1); break; }
        let position = cursor.position();
        let quoted_f = cursor.peek(0) == Some('"');
        let name = match parse_key(cursor, p) {
            Some(name) => name,
            None       => { cell_list.push(None); cursor.skip_entry("]"); continue; }
        };
        let stray = rest_of_line_free(cursor, Some(']'));
        if step_foreign(cursor, p) {
            if rest_of_line_free(cursor, Some(']')).is_some() { cursor.skip_unquoted(); }
        } else if let Some(found) = stray {
            separator_fault(cursor, p, "a column", found);
            cursor.i_col = blank_end(cursor.text(), cursor.i_col);
            cursor.skip_unquoted();
        }
        let name_path: Vec<String> = if quoted_f { vec![name.clone()] } else { name.split('.').map(|s| s.to_string()).collect() };
        match column_refused(&name, &name_path, quoted_f, &mut column_list) {
            Some(message) => { syntax(p, position, message); cell_list.push(None); }
            None          => cell_list.push(Some(Rc::new(Cell { key: name, quoted_f }))),
        }
    }
    cursor.i_col = blank_end(cursor.text(), cursor.i_col);
    let text  = cursor.text();
    let mut k = cursor.i_col;
    if text.get(k) == Some(&':')      { k = blank_end(text, k + 1); }
    else if text.get(k) == Some(&'[') { k = text.len(); }
    let opener = text.get(k).copied();
    if opener != Some('{') && opener != Some('[') {
        p.fault_list = said; p.quiet -= 1;
        syntax(p, cursor.position(),
               format!("behind the columns of '{}' stand its rows, '{{' or ': ['; a list is written '{}: [ ... ]'", key, key));
        return None;
    }
    if cell_list.is_empty() { syntax(p, cursor.position(), "a table has a column".to_string()); }
    let mut found = std::mem::replace(&mut p.fault_list, said);
    let fault_f   = !found.is_empty();
    p.fault_list.append(&mut found);
    p.quiet -= 1;
    p.room_checked();
    Some(Rows { cell_list, fault_f, list_f: opener == Some('['), row_set: RefCell::new(HashSet::new()) })
}

/// RETURN: Some(String), why the key 'name', the path 'name_path', is no column
///         beside those of 'column_list' -- name and path of each; None, it is
///         one, and 'column_list' has taken it.
fn column_refused(name: &str, name_path: &[String], quoted_f: bool, column_list: &mut Vec<(String, Vec<String>)>) -> Option<String> {
    if !quoted_f && ["given", "variants", "include"].contains(&name_path[0].as_str()) {
        return Some(format!("'{}' is no column; a key of that name carries quotes: \"{}\"", name, name));
    }
    if name_path.iter().any(|part| part.is_empty()) { return Some(format!("'{}' is no path: a name is missing beside a dot", name)); }
    if column_list.iter().any(|(_, path)| path.as_slice() == name_path) { return Some(format!("column '{}' stands twice", name)); }
    //  THE FIRST COLUMN THAT LEADS THROUGH ITS PATH -- or, where none does, the
    //  one whose path is the shortest beginning of it.
    let other = column_list.iter().find(|(_, path)| path.starts_with(name_path))
                .or_else(|| column_list.iter().filter(|(_, path)| name_path.starts_with(path)).min_by_key(|(_, path)| path.len()));
    if let Some((other, _)) = other { return Some(format!("column '{}' and column '{}' state the same member", name, other)); }
    column_list.push((name.to_string(), name_path.to_vec()));
    None
}

/// RETURN: nothing; the rows of a folded table up to ']', an object each, are
///         read: the list is 'p.done'. The cursor stands on the '['.
fn parse_row_list(cursor: &mut Cursor, p: &mut Parse, rows: Rc<Rows>, scope: Scope, path: usize) {
    let position = cursor.position();
    cursor.skip(1);
    row_list_goes_on(cursor, p, rows, position, Vec::new(), scope, path);
}

fn row_list_goes_on(cursor: &mut Cursor, p: &mut Parse, rows: Rc<Rows>, position: Position, mut row_list: Vec<INode>, scope: Scope,
                    path: usize) {
    loop {
        skip_blank(cursor);
        if step_foreign(cursor, p) { continue; }
        if cursor.at_end() || cursor.peek(0) == Some('}') {
            syntax(p, cursor.position(), format!("unterminated table: ']' missing{}", if cursor.at_end() { "" } else { " before '}'" }));
            break;
        }
        if cursor.peek(0) == Some(']') { cursor.skip(1); break; }
        if cursor.peek(0) == Some('@') { refused_section(cursor, p, &rows); continue; }
        if cursor.peek(0) != Some('[') {
            syntax(p, cursor.position(), "a row of a table is written '[ ... ]', a cell per column".to_string());
            skip_block(cursor, "]");
            continue;
        }
        cursor.skip(1);
        let line     = cursor.i_line;
        let o        = p.object(cursor.position());
        let row_path = p.child(path, format!("i{}", row_list.len()));
        let (rows_in, scope_in) = (rows.clone(), scope.clone());
        after(p, move |cursor, p| parse_row(cursor, p, rows_in, o, &scope_in, row_path, (Some(o), row_path), None),
              move |cursor, p| {
                  if let Some(row) = p.done.take() { row_list.push(row); }
                  if !cursor.at_end() && !(cursor.i_col == 0 && cursor.i_line > line) {
                      if let Some(found) = rest_of_line_free(cursor, Some(']')) {
                          if found != '}' && !foreign_f(found) {
                              separator_fault(cursor, p, "a row", found);
                              cursor.i_col = blank_end(cursor.text(), cursor.i_col);
                              cursor.skip_unquoted();
                          }
                      }
                  }
                  row_list_goes_on(cursor, p, rows, position, row_list, scope, path);
              });
        return;
    }
    p.done = Some(INode::List(Rc::new(row_list), position));
}

/// What a row knows while its cells are read: how many are, whether the count
/// is held against it no more, the line of the cell read last.
#[derive(Clone, Copy)]
struct RowState { n: usize, fault_f: bool, line: usize }

/// RETURN: nothing; the cells up to ']' are read as the members of object 'o'
///         that the columns name; 'o' is what is 'done'. The cursor stands
///         behind the '['. A CELL IS READ BY 'parse_entry', its column as the
///         key: only so does a variant reach it (README H-86). 'owner',
///         'section': as 'parse_body' takes them.
#[allow(clippy::too_many_arguments)]
fn parse_row(cursor: &mut Cursor, p: &mut Parse, rows: Rc<Rows>, o: usize, outer: &Scope, path: usize, owner: Owner,
             section: Option<Rc<Section>>) {
    let at    = cursor.position();
    let begin = Position { line: at.line, column: at.column - 1 };
    let state = RowState { n: 0, fault_f: rows.fault_f, line: cursor.i_line };
    row_goes_on(cursor, p, rows, o, begin, inside(Seen::Object(o), outer), path, owner, section, LevelRef::default(), state);
}

/// RETURN: nothing; a cell of a row is read: what follows it on its line is
///         checked -- it began at 'before', 'fault_n' faults stood then.
fn cell_read(cursor: &mut Cursor, p: &mut Parse, state: &mut RowState, before: Place, fault_n: usize) {
    state.n += 1;
    if (cursor.i_line, cursor.i_col) == before { cursor.skip(1); }
    else if p.fault_list.len() == fault_n && !cursor.at_end() {
        let found = rest_of_line_free(cursor, Some(']'));
        if step_foreign(cursor, p) {
            if !matches!(rest_of_line_free(cursor, Some(']')), None | Some('}')) { cursor.skip_unquoted(); }
        } else if let Some(found) = found {
            if found != '}' {
                separator_fault(cursor, p, "a cell", found);
                cursor.i_col = blank_end(cursor.text(), cursor.i_col);
                cursor.skip_unquoted();
            }
        }
    }
    if p.fault_list.len() > fault_n { state.fault_f = true; }
}

#[allow(clippy::too_many_arguments)]
fn row_goes_on(cursor: &mut Cursor, p: &mut Parse, rows: Rc<Rows>, o: usize, begin: Position, scope: Scope, path: usize, owner: Owner,
               section: Option<Rc<Section>>, level: LevelRef, mut state: RowState) {
    let cell_n = rows.cell_list.len();
    loop {
        skip_blank(cursor);
        if step_foreign(cursor, p) { continue; }
        if cursor.peek(0) == Some(']') { cursor.skip(1); break; }
        let lost_f = cursor.i_line > state.line && row_begins(cursor, p, state.fault_f || state.n >= cell_n);
        if cursor.at_end() || cursor.peek(0) == Some('}') || lost_f {
            //  THE NEXT ROW, or what holds the table, begins: the ']' is
            //  missing -- said once, and never where a fault ate it.
            if !(lost_f && state.fault_f && !rows.fault_f) { syntax(p, begin, "unterminated row: ']' missing".to_string()); }
            if lost_f { cursor.i_col = 0; }
            state.fault_f = true;
            break;
        }
        let fault_n = p.fault_list.len();
        let before  = (cursor.i_line, cursor.i_col);
        state.line  = cursor.i_line;
        let cell    = rows.cell_list.get(state.n).cloned().flatten();
        if cursor.peek(0) == Some('@') {
            refused_section(cursor, p, &rows);
            cell_read(cursor, p, &mut state, before, fault_n);
            continue;
        }
        let (scope_in, section_in, level_in) = (scope.clone(), section.clone(), level.clone());
        match cell {
            None => {
                if state.n >= cell_n && !state.fault_f {
                    syntax(p, cursor.position(), format!("the row has more cells than the table columns ({})", cell_n));
                }
                let loud = std::mem::take(&mut p.fault_list); p.quiet += 1;
                after(p, move |cursor, p| parse_value(cursor, p, true, scope_in, 0),
                      move |cursor, p| {
                          p.done       = None;
                          p.fault_list = loud; p.quiet -= 1;
                          cell_read(cursor, p, &mut state, before, fault_n);
                          row_goes_on(cursor, p, rows, o, begin, scope, path, owner, section, level, state);
                      });
            }
            Some(cell) => {
                after(p, move |cursor, p| match section_in {
                          None          => parse_entry(cursor, p, o, scope_in, path, None, owner, level_in, Form::Cell(cell)),
                          Some(section) => parse_section_entry(cursor, p, section, scope_in, path, owner, level_in, Form::Cell(cell)),
                      },
                      move |cursor, p| {
                          cell_read(cursor, p, &mut state, before, fault_n);
                          row_goes_on(cursor, p, rows, o, begin, scope, path, owner, section, level, state);
                      });
            }
        }
        return;
    }
    if state.n < cell_n && !state.fault_f {
        let lacking: Vec<String> = rows.cell_list[state.n..].iter().flatten().map(|cell| format!("'{}'", cell.key)).collect();
        syntax(p, begin, format!("the row lacks {}; a cell that holds nothing is written 'null'", lacking.join(", ")));
    }
    p.done = Some(INode::Object(o));
}

/// RETURN: bool, what begins at the cursor is the table's next row and no cell:
///         'key: [' -- or a bare '[' where 'bare_f' says that no cell is due:
///         behind a fault, behind the last column. The cursor stays.
fn row_begins(cursor: &mut Cursor, p: &mut Parse, bare_f: bool) -> bool {
    match cursor.peek(0) {
        Some('[')       => return bare_f,
        None | Some('\n') => return false,
        Some(c) if "]}@$!~{".contains(c) => return false,
        _ => {}
    }
    let place = (cursor.i_line, cursor.i_col);
    let loud  = std::mem::take(&mut p.fault_list); p.quiet += 1;
    let key   = parse_key(cursor, p);
    p.fault_list = loud; p.quiet -= 1;
    let text = cursor.text();
    let k    = blank_end(text, cursor.i_col);
    let result = key.is_some() && text.get(k) == Some(&':') && text.get(blank_end(text, k + 1)) == Some(&'[');
    (cursor.i_line, cursor.i_col) = place;
    result
}

/// RETURN: nothing. A variant section stands inside the folded table of 'rows':
///         a fault that names the form that adapts it, and the section is
///         stepped over (README H-86).
fn refused_section(cursor: &mut Cursor, p: &mut Parse, rows: &Rows) {
    let text  = cursor.text();
    let named: String = std::iter::once('@').chain(text[cursor.i_col + 1..].iter().copied()
                        .take_while(|c| c.is_ascii_uppercase() || c.is_ascii_digit() || *c == '_' || *c == '.')).collect();
    syntax(p, cursor.position(), if rows.list_f {
        format!("a table holds rows only; a variant adapts the list of rows from outside, as a whole: '{} {{ <table> [ ... ]: [ ... ] }}'", named)
    } else {
        format!("a table holds rows only; a variant adapts a cell from outside: '{} {{ <table> {{ <row> {{ <column>: ... }} }} }}'", named)
    });
    skip_block(cursor, "}]");
}

/// RETURN: nothing. Steps over what is left of a faulty entry as 'skip_entry'
///         does -- and over the '{ }' and '[ ]' it opens, over as many lines as
///         they take, texts and comments passed over.
fn skip_block(cursor: &mut Cursor, closer_set: &str) {
    let mut depth = 0i64;
    while !cursor.at_end() {
        let text = cursor.text();
        let n    = text.len();
        let mut k = cursor.i_col;
        let mut stop: Option<usize> = None;
        while k < n {
            let c = text[k];
            if c == '"' {
                k += 1;
                while k < n && text[k] != '"' { k += if text[k] == '\\' { 2 } else { 1 }; }
            }
            else if c == '#' || (c == '/' && k + 1 < n && text[k + 1] == '/') { break; }
            else if c == '{' || c == '[' { depth += 1; }
            else if c == '}' || c == ']' {
                if depth == 0 && closer_set.contains(c) { stop = Some(k); break; }
                depth -= 1;
            }
            else if c == ',' && depth <= 0 { stop = Some(k); break; }
            k += 1;
        }
        if let Some(k) = stop { cursor.i_col = k; return; }
        cursor.skip_line();
        if depth <= 0 { return; }
    }
}

/// RETURN: Option<INode>, the value that '{name}' names in the section's entry
///         for 'name' (ruled 2026-12-21): what the object states generally
///         ABOVE the section (H-23) -- or, where the entry is read in the
///         general key's place, the value standing there; None, none.
fn general_value(p: &Parse, name: &str, owner: Owner, scope: &Scope) -> Option<INode> {
    if let Some((key, held)) = &p.self_value { if key == name { return held.clone(); } }
    let mut stated = owner.0;
    if stated.is_none() {
        //  An object in a section: its general object is the value the
        //  enclosing entry names, the innermost in scope.
        let mut at = scope;
        while let Some(link) = at {
            if let Seen::General(_, general) = &link.seen {
                if let Some(INode::Object(o)) = general { stated = Some(*o); }
                break;
            }
            at = &link.outer;
        }
    }
    stated.and_then(|o| p.get(o, name))
}

/// RETURN: nothing. The entry beginning at 'begin' states the member 'member' of
///         object 'o', at 'path', that a section applying overrides: the
///         statement is read into nothing -- its faults remain faults -- and,
///         where the member is stated the first time, THE ENTRY OF THE DEEPEST
///         SECTION THAT APPLIES IS READ HERE, with the scope of this place:
///         every relation below sees the variant's value (README H-73). Its
///         faults were said where the section stands; here it is read without
///         a word, '{name}' standing for the general value.
#[allow(clippy::too_many_arguments)]
fn overridden(cursor: &mut Cursor, p: &mut Parse, begin: Place, entry_scope: Scope, entry_path: usize, o: usize, path: usize,
              member: usize, scope: Scope, name_list: Vec<String>, form: Form) {
    (cursor.i_line, cursor.i_col) = begin;
    p.discard += 1;
    let general = p.object(cursor.position());
    after(p, move |cursor, p| parse_entry(cursor, p, general, entry_scope, entry_path, None, (Some(general), entry_path), LevelRef::default(), form),
          move |cursor, p| {
        p.discard -= 1;
        let vary = p.vary.as_mut().expect("read for variants");
        if !vary.applied.insert(member) { return; }
        let pick = vary.pick_db[&member].clone();
        //  THE GENERAL VALUE: the statement just read into nothing holds it,
        //  perhaps down a path.
        let mut held = Some(INode::Object(general));
        for further in &name_list {
            held = match held { Some(INode::Object(at)) => p.get(at, further), _ => None };
        }
        let behind = (cursor.i_line, cursor.i_col);
        let around = std::mem::replace(&mut p.around, pick.context.clone());
        let loud   = std::mem::take(&mut p.fault_list); p.quiet += 1;
        (cursor.i_line, cursor.i_col) = pick.place;
        p.self_value = name_list.last().map(|name| (name.clone(), held));
        p.mute      += 1;
        let section = Rc::new(Section { owner_path: path, body: general, body_path: pick.body_path, depth: pick.depth,
                                        context: pick.context.clone(), record_f: false });
        let picked = match &pick.cell { Some(cell) => Form::Cell(cell.clone()), None => Form::Plain };
        after(p, move |cursor, p| parse_entry(cursor, p, o, scope, pick.body_path, Some(section), (Some(o), path), LevelRef::default(), picked),
              move |cursor, p| {
            p.mute      -= 1;
            p.self_value = None;
            p.fault_list = loud; p.quiet -= 1;
            p.around     = around;
            (cursor.i_line, cursor.i_col) = behind;
        });
    });
}

/// RETURN: String, the variant named behind the '@' at the cursor, '' where
///         none is; it is stepped over, and the blanks behind it -- foreign
///         characters too, behind the '@' only where it is no relation's
///         ('base_f'): 'foreign_said_f' is true then.
fn section_word(cursor: &mut Cursor, p: &mut Parse, base_f: bool, foreign_said_f: &mut bool) -> String {
    cursor.skip(1);
    if !base_f && step_foreign(cursor, p) { *foreign_said_f = true; }
    let word = section_path(cursor.text().get(cursor.i_col..).unwrap_or(EMPTY));
    cursor.i_col = blank_end(cursor.text(), cursor.i_col + word.len());
    if step_foreign(cursor, p) { *foreign_said_f = true; }
    word
}

/// RETURN: Some(String), what is wrong with a section for the variant 'word' at
///         this place; None, nothing.
fn section_fault(p: &Parse, word: &str, level: &Level) -> Option<String> {
    if word.is_empty() { return Some("'@' alone names no variant: a section is '@<NAMESPACE>.<VARIANT> { ... }'".to_string()); }
    let namespace = namespace_of(word);
    if namespace == word {
        let suffix = format!(".{}", word);
        let full: Vec<String> = p.declared.iter().filter(|v| v.ends_with(&suffix)).map(|v| format!("'@{}'", v)).collect();
        return Some(format!("'@{}' names no variant: a section names a variant with its namespace, {}", word,
                            if full.is_empty() { format!("'@<NAMESPACE>.{}'", word) } else { full.join(" or ") }));
    }
    if !p.declared.iter().any(|v| v == word) {
        let member: Vec<String> = p.declared.iter().filter(|v| v.contains('.') && namespace_of(v) == namespace)
                                                   .map(|v| format!("@{}", v)).collect();
        return Some(if member.is_empty() {
            format!("'@{}' is not declared: 'variants [ ... ]' above declares no namespace '{}'", word, namespace)
        } else {
            format!("'@{}' is not declared; '{}' has {}", word, namespace, member.join(", "))
        });
    }
    if let Some(first) = level.first.as_ref().filter(|first| namespace_of(first) != namespace) {
        return Some(format!("'@{}' stands beside '@{}': the sections of one level select within one namespace", word, first));
    }
    if level.section_db.contains_key(word) { return Some(format!("'@{}' stands twice at this level", word)); }
    let mut at = &p.around;
    while let Some(around) = at {
        if around.word.split('.').next() == word.split('.').next() {
            if word.starts_with(&format!("{}.", around.word)) { return None; }
            return Some(format!("'@{}' inside '@{}' can never apply", word, around.word));
        }
        at = &around.outer;
    }
    None
}

/// RETURN: nothing; the variant section '@NAMESPACE.NAME { ... }' at the cursor
///         is read, at the level 'level' of the body 'path'; its entries
///         belong to 'owner'. It applies where its variant is read for and
///         every section around it applies; every section is read for its
///         faults in every reading (README H-70 .. H-74).
fn parse_section(cursor: &mut Cursor, p: &mut Parse, owner: Owner, path: usize, level: LevelRef, scope: Scope) {
    let position = cursor.position();
    let mut foreign_said_f = false;
    let word     = section_word(cursor, p, false, &mut foreign_said_f);
    //  A VARIANT RELATION (ruled 2026-12-21): '@OS.MACOS : @OS.BSD { ... }' --
    //  here MACOS reads as BSD does, and as its own entries say.
    let (mut base, mut base_position) = (None, position);
    if cursor.peek(0) == Some(':') {
        cursor.skip(1);
        cursor.i_col  = blank_end(cursor.text(), cursor.i_col);
        if step_foreign(cursor, p) { foreign_said_f = true; }
        base_position = cursor.position();
        base          = Some(if cursor.peek(0) == Some('@') { section_word(cursor, p, true, &mut foreign_said_f) } else { String::new() });
    }
    if cursor.peek(0) != Some('{') {
        let shown = if word.is_empty() { "<NAMESPACE>.<VARIANT>" } else { &word };
        if !foreign_said_f { syntax(p, cursor.position(), format!("a variant section is written '@{} {{ ... }}'", shown)); }
        cursor.skip_entry("}");
        return;
    }
    cursor.skip(1);
    let place = (cursor.i_line, cursor.i_col);
    let fault = section_fault(p, &word, &level.borrow());
    let ok_f  = fault.is_none();
    if let Some(message) = fault { syntax(p, position, message); base = None; }
    if let Some(named) = &base {
        let wrong = if named.is_empty() {
            Some(format!("'@{} :' relates to a section: '@{} : @<NAMESPACE>.<VARIANT> {{ ... }}'", word, word))
        } else if namespace_of(named) != namespace_of(&word) {
            Some(format!("'@{}' lies in another namespace than '@{}': a variant relates to one of its own namespace", named, word))
        } else if !level.borrow().section_db.contains_key(named) {
            Some(format!("'@{} : @{}': no section '@{}' stands above at this level; a variant relates to one stated before it",
                         word, named, named))
        } else { None };
        if let Some(message) = wrong { syntax(p, base_position, message); base = None; }
    }
    let body_path = p.child(path, format!("@{}", word));
    if ok_f {
        let mut level = level.borrow_mut();
        if level.first.is_none() { level.first = Some(word.clone()); }
        level.section_db.insert(word.clone(), (place, body_path, base.clone()));
        p.seen.insert(word.clone());
    }
    let applies = ok_f && p.discard == 0 && p.vary.as_ref().map_or(false, |vary| vary.name_set.contains(&word))
                  && p.around.as_ref().map_or(true, |around| around.applies);
    let record_f = applies && !p.vary.as_ref().map_or(false, |vary| vary.apply_f);
    if applies { p.triggered.insert(word.clone()); }
    let outer = p.around.clone();
    let depth = outer.as_ref().map_or(0, |around| around.depth) + 1;
    p.around  = Some(Rc::new(AroundLink { word, applies, depth, outer: outer.clone() }));
    //  THE SECTIONS IT RELATES TO apply here as well, beneath it.
    let base  = if record_f { base } else { None };
    let scope_in = scope.clone();
    after(p, move |cursor, p| related(cursor, p, base, 1, level, scope_in, owner, position),
          move |cursor, p| {
        (cursor.i_line, cursor.i_col) = place;
        let body    = p.object(position);
        let section = Rc::new(Section { owner_path: owner.1, body, body_path, depth: depth as f64, context: p.around.clone(), record_f });
        after(p, move |cursor, p| parse_body(cursor, p, body, Some('}'), &scope, body_path, owner, Some(section)),
              move |_, p| p.around = outer);
    });
}

/// RETURN: nothing; the section 'base', and those it relates to in turn, are
///         read again in silence, picking, each a step shallower than the one
///         that names it ('k'-th).
#[allow(clippy::too_many_arguments)]
fn related(cursor: &mut Cursor, p: &mut Parse, base: Option<String>, k: usize, level: LevelRef, scope: Scope, owner: Owner,
           position: Position) {
    let base = match base { Some(base) => base, None => return };
    let (place, body_path, further) = level.borrow().section_db[&base].clone();
    let loud    = std::mem::take(&mut p.fault_list); p.quiet += 1;
    let (into, body) = (p.object(position), p.object(position));
    let depth   = p.around.as_ref().map_or(0, |around| around.depth) as f64 - k as f64 / 1000.0;
    let section = Rc::new(Section { owner_path: owner.1, body, body_path, depth, context: p.around.clone(), record_f: true });
    (cursor.i_line, cursor.i_col) = place;
    p.mute += 1;
    let scope_in = scope.clone();
    after(p, move |cursor, p| parse_body(cursor, p, into, Some('}'), &scope_in, body_path, owner, Some(section)),
          move |cursor, p| {
        p.mute      -= 1;
        p.fault_list = loud; p.quiet -= 1;
        related(cursor, p, further, k + 1, level, scope, owner, position);
    });
}

/// RETURN: nothing; 'variants [ ... ]' is read at the cursor (behind the key) --
///         a tree of names, '@' before each namespace -- into 'p.declared'
///         where it is the text's one declaration at its outermost level
///         ('top_f'); read for its faults alone, else (README H-70).
fn declaration(cursor: &mut Cursor, p: &mut Parse, key_position: Position, top_f: bool) {
    if cursor.peek(0) == Some(':') {
        cursor.skip(1);
        cursor.i_col = blank_end(cursor.text(), cursor.i_col);
        step_foreign(cursor, p);
    }
    if cursor.peek(0) != Some('[') {
        syntax(p, key_position, "'variants' declares the variants of a text: 'variants [ @OS [ WINDOWS, LINUX ] ]'".to_string());
        cursor.skip_entry("}");
        return;
    }
    if !top_f            { syntax(p, key_position, "'variants' is declared at the outermost level of a text".to_string()); }
    else if p.declared_f { syntax(p, key_position, "'variants' is declared once in a text".to_string()); }
    let keep_f = top_f && !p.declared_f;
    if keep_f { p.declared_f = true; }
    cursor.skip(1);
    /// A name just read: its path; refused, and so is what its '[' holds.
    #[derive(Clone)]
    enum Named { Path(String), Refused }
    //  THE LISTS OPEN, innermost last: what they declare members of.
    let mut open: Vec<Named> = vec![Named::Path(String::new())];
    let mut last: Option<Named> = None;
    let mut bare: Option<(String, Position)> = None;             // a namespace whose '[' has not come yet
    loop {
        skip_blank(cursor);
        if step_foreign(cursor, p) { continue; }
        if cursor.at_end() { syntax(p, cursor.position(), "unterminated declaration: ']' missing".to_string()); return; }
        let (c, position) = (cursor.peek(0), cursor.position());
        if c != Some('[') {
            if let Some((name, at)) = bare.take() { syntax(p, at, format!("'@{}' declares no variant: '@{} [ <NAME>, ... ]'", name, name)); }
        }
        if c == Some(']') {
            cursor.skip(1);
            open.pop();
            last = None;
            if open.is_empty() { return; }
            continue;
        }
        if c == Some('[') {
            cursor.skip(1);
            if last.is_none() { syntax(p, position, "'[' follows a name: '<NAME> [ ... ]'".to_string()); }
            open.push(last.take().unwrap_or(Named::Refused));
            bare = None;
            continue;
        }
        let at_f = c == Some('@');
        if at_f { cursor.skip(1); step_foreign(cursor, p); }
        let word = variant_name(cursor.text().get(cursor.i_col..).unwrap_or(EMPTY));
        if word.is_empty() {
            syntax(p, position, format!("{} cannot stand in 'variants [ ... ]'", what_it_is(&stripped(cursor.peek(0)))));
            cursor.skip(1);
            last = None;
            continue;
        }
        cursor.skip(word.len());
        last = Some(Named::Refused);
        match open.last().cloned() {
            Some(Named::Path(prefix)) => {
                if word.chars().any(|c| c.is_ascii_lowercase()) {
                    syntax(p, position, format!("'{}': a variant is written in capitals, digits and '_'", word));
                } else if prefix.is_empty() && !at_f {
                    syntax(p, position, format!("'{}': a namespace is written '@{}'", word, word));
                } else if !prefix.is_empty() && at_f {
                    syntax(p, position, format!("'@{}': a member is written without '@'", word));
                } else {
                    let path = if prefix.is_empty() { word.clone() } else { format!("{}.{}", prefix, word) };
                    //  A NAME A TABLE HANDED IN DECLARES TOO is the same name: the
                    //  declarations meet, they do not collide.
                    if keep_f && !p.own_declared.insert(path.clone()) { syntax(p, position, format!("'@{}' is declared twice", path)); }
                    else if keep_f { p.declare(&path); }
                    last = Some(Named::Path(path));
                    if prefix.is_empty() { bare = Some((word, position)); }
                }
            }
            _ => {}                                              // inside a list already refused
        }
        let k = blank_end(cursor.text(), cursor.i_col);
        let rest = cursor.text().get(k).copied();
        if let Some(c) = rest.filter(|c| !",[]#".contains(*c) && !foreign_f(*c) && !(*c == '/' && cursor.text().get(k + 1) == Some(&'/'))) {
            syntax(p, position, format!("after a name stands ',', '[', ']' or the line's end, not {}", what_it_is(&c.to_string())));
            cursor.i_col = k;
            cursor.skip_unquoted();
        }
    }
}

/// RETURN: Some(key); None where no key stands here (fault recorded).
fn parse_key(cursor: &mut Cursor, p: &mut Parse) -> Option<String> {
    if cursor.peek(0) == Some('"') {
        let begin = cursor.position();
        if cursor.peek(1) == Some('"') && cursor.peek(2) == Some('"') {
            p.fault(EParseFault::Syntax, begin,
                    "a text of several lines is no key: a key stands in one pair of double quotes".to_string());
            return None;
        }
        let key = parse_quoted(cursor, p, false);
        if key.as_deref() == Some("") {
            p.fault(EParseFault::Syntax, begin, "a key is not empty".to_string());
            return None;
        }
        return key;
    }
    let text = bare_key(cursor.text(), cursor.i_col);
    if text.is_empty() || all_in(&text, OPERATOR_SET) || text == "$" {
        let shown = if text.is_empty() { stripped(cursor.peek(0)) } else { text };
        p.fault(EParseFault::Syntax, cursor.position(), format!("expected a key, found {}", what_it_is(&shown)));
        return None;
    }
    cursor.skip(text.chars().count());
    Some(text)
}

/// What a value is here: read, or the beginning of an object, of a list, or of
/// a list relation.
enum ValueStep { Read(Option<INode>), Object, List(Position), Joined(Position) }

/// RETURN: ValueStep::Read(Some(node)), the value here -- a scalar; Read(None),
///         nothing usable stands here (fault recorded); Object, List or
///         Joined, a '{', '[' or '~[' opens one, stepped over.
fn value_begin(cursor: &mut Cursor, p: &mut Parse, in_list_f: bool) -> ValueStep {
    skip_space(cursor);
    let position = cursor.position();
    ValueStep::Read(match cursor.peek(0) {
        Some('{') => { cursor.skip(1); return ValueStep::Object; }
        Some('[') => { cursor.skip(1); return ValueStep::List(position); }
        Some('~') if cursor.peek(1) == Some('[') => { cursor.skip(2); return ValueStep::Joined(position); }
        Some('"') if cursor.peek(1) == Some('"') && cursor.peek(2) == Some('"') => {
            parse_triple_quoted(cursor, p).map(|s| INode::Scalar(ScalarNode { value: Value::Str(s), position }))
        }
        Some('"') => {
            parse_quoted(cursor, p, false).map(|s| INode::Scalar(ScalarNode { value: Value::Str(s), position }))
        }
        Some('$') if cursor.peek(1) == Some('"') => parse_template(cursor, position, p),
        Some('!') if cursor.peek(1) == Some('{') => parse_derived(cursor, position, p),
        Some('!') if cursor.peek(1) == Some('"') => {
            //  '!"..."', the expression's former spelling: refused, naming the
            //  one it has now (ruled 2026-12-21).
            let text: Vec<char> = cursor.text().to_vec();
            let mut k = cursor.i_col + 2;
            while k < text.len() && text[k] != '"' {
                if text[k] == '{' {
                    match reference_end(&text, k) { Some(close) => k = close, None => { k = text.len(); break; } }
                }
                k += 1;
            }
            p.fault(EParseFault::Syntax, position, "an expression is written '!{ ... }', not '!\"...\"'".to_string());
            cursor.i_col = if k < text.len() { k + 1 } else { text.len() };
            None
        }
        Some('$') if cursor.peek(1) == Some('{') => {
            p.fault(EParseFault::Refused, position,
                    "substitutions '${...}' do not exist here: a specification refers to nothing outside its file"
                    .to_string());
            cursor.skip_entry("}]");
            None
        }
        _ => parse_bare(cursor, position, p, in_list_f),
    })
}

/// RETURN: nothing; the value here is read, 'p.done' -- None where nothing
///         usable stands here (fault recorded). It is the member at 'path'.
fn parse_value(cursor: &mut Cursor, p: &mut Parse, in_list_f: bool, scope: Scope, path: usize) {
    p.scope = scope.clone();
    match value_begin(cursor, p, in_list_f) {
        ValueStep::Read(node)       => p.done = node,
        ValueStep::Object           => {
            let o = p.object(cursor.position());
            parse_body(cursor, p, o, Some('}'), &scope, path, (Some(o), path), None);
        }
        ValueStep::List(position)   => parse_list(cursor, p, position, Vec::new(), scope, path),
        ValueStep::Joined(position) => parse_joined(cursor, p, position, Vec::new(), scope, path, false),
    }
}

/// RETURN: None, an item stands here; Some(true), the list ends, its ']'
///         stepped over; Some(false), it ends without one (fault recorded).
///         'foreign_said_f' is true where a foreign character was stepped over.
fn list_end(cursor: &mut Cursor, p: &mut Parse, foreign_said_f: &mut bool) -> Option<bool> {
    loop {
        skip_blank(cursor);
        if step_foreign(cursor, p) { *foreign_said_f = true; continue; }
        match cursor.peek(0) {
            None      => { syntax(p, cursor.position(), "unterminated list: ']' missing".to_string()); return Some(false); }
            Some(']') => { cursor.skip(1); return Some(true); }
            Some(',') => cursor.skip(1),
            Some('}') => {
                //  A BRACE CLOSES THE OBJECT AROUND THE LIST: said once, the
                //  brace left to its owner.
                syntax(p, cursor.position(), "unterminated list: ']' missing before '}'".to_string());
                return Some(false);
            }
            _ => return None,
        }
    }
}

/// RETURN: bool, what follows an item on its line may; false, not: one fault,
///         the junk stepped over to the next ',', closer or line end (python
///         hwucon, 2026-12-20).
fn item_end_f(cursor: &mut Cursor, p: &mut Parse) -> bool {
    if cursor.at_end() { return true; }
    if step_foreign(cursor, p) {
        if !matches!(rest_of_line_free(cursor, Some(']')), None | Some('}')) { cursor.skip_unquoted(); }
        return false;
    }
    match rest_of_line_free(cursor, Some(']')) {
        None | Some('}') => true,
        Some(found) => {
            separator_fault(cursor, p, "an item", found);
            cursor.i_col = blank_end(cursor.text(), cursor.i_col);
            cursor.skip_unquoted();
            false
        }
    }
}

/// RETURN: nothing; the list's items from here on are read behind 'item_list';
///         the list is 'p.done'.
fn parse_list(cursor: &mut Cursor, p: &mut Parse, position: Position, mut item_list: Vec<INode>, scope: Scope, path: usize) {
    if list_end(cursor, p, &mut false).is_some() { p.done = Some(INode::List(Rc::new(item_list), position)); return; }
    let before = (cursor.i_line, cursor.i_col);
    let member = p.child(path, format!("i{}", item_list.len()));
    let scope_in = scope.clone();
    after(p, move |cursor, p| parse_value(cursor, p, true, scope_in, member), move |cursor, p| {
        match p.done.take() {
            Some(item) => { item_list.push(item); item_end_f(cursor, p); }
            //  NO VALUE READ AND NOTHING CONSUMED: step over the character.
            None if (cursor.i_line, cursor.i_col) == before => cursor.skip(1),
            None => {}
        }
        parse_list(cursor, p, position, item_list, scope, path);
    });
}

/// RETURN: nothing; the LIST RELATION '~[ ... ]' is read from here on (ruled
///         2026-12-21): its items in the order written, every '{name}' replaced
///         by the items of the LIST the key 'name' holds above. 'p.done' is
///         the list; None, it is faulty (faults recorded). It joins, and
///         nothing else.
fn parse_joined(cursor: &mut Cursor, p: &mut Parse, position: Position, mut item_list: Vec<INode>, scope: Scope, path: usize,
                mut faulty_f: bool) {
    loop {
        if let Some(closed_f) = list_end(cursor, p, &mut faulty_f) {
            p.done = if faulty_f || !closed_f { None } else { Some(INode::List(Rc::new(item_list), position)) };
            return;
        }
        if cursor.peek(0) != Some('{') { break; }
        let at   = cursor.position();
        let line = cursor.line_list[cursor.i_line].clone();
        let text = cursor.text().to_vec();
        let place_of = move |i: usize| Position { line: line.line, column: line.column_offset + i as i64 + 1 };
        let (name, next) = name_at(&text, cursor.i_col, &place_of, p);
        cursor.i_col = next;
        p.scope = scope.clone();
        match name {
            None => faulty_f = true,
            Some(name) => match lookup(&name, p) {
                Some(INode::List(further, _)) => item_list.extend(further.iter().cloned()),
                None => { let m = not_found(&name, p); syntax(p, at, m); faulty_f = true; }
                Some(node) => {
                    syntax(p, at, format!("'{{{}}}' holds {}; a list relation joins lists only", name.shown, kind_text(&node)));
                    faulty_f = true;
                }
            },
        }
        if !item_end_f(cursor, p) { faulty_f = true; }
    }
    let before = (cursor.i_line, cursor.i_col);
    let member = p.child(path, format!("i{}", item_list.len()));
    let scope_in = scope.clone();
    after(p, move |cursor, p| parse_value(cursor, p, true, scope_in, member), move |cursor, p| {
        match p.done.take() {
            Some(item) => { item_list.push(item); if !item_end_f(cursor, p) { faulty_f = true; } }
            None       => { faulty_f = true; if (cursor.i_line, cursor.i_col) == before { cursor.skip(1); } }
        }
        parse_joined(cursor, p, position, item_list, scope, path, faulty_f);
    });
}

/// RETURN: Some(text) between three double quotes and the next three, over
///         as many lines as it takes, AS WRITTEN (no escape resolved), laid
///         out by 'cleandoc'; None where no closing three quotes stand before
///         the text's end (fault recorded).
fn parse_triple_quoted(cursor: &mut Cursor, p: &mut Parse) -> Option<String> {
    let begin = cursor.position();
    cursor.skip(3);
    let mut piece_list: Vec<String> = Vec::new();
    while !cursor.at_end() {
        let text = cursor.text();
        let from = cursor.i_col.min(text.len());
        let found = (from..text.len().saturating_sub(2)).find(|&i| text[i] == '"' && text[i + 1] == '"' && text[i + 2] == '"');
        if let Some(end) = found {
            piece_list.push(text[from..end].iter().collect());
            cursor.i_col = end + 3;
            return Some(cleandoc(&piece_list.join("\n")));
        }
        piece_list.push(text[from..].iter().collect());
        cursor.skip_line();
    }
    p.fault(EParseFault::Syntax, begin,
            "unterminated triple-quoted string: closing '\"\"\"' missing".to_string());
    None
}

/// RETURN: Some(content) of the string at the cursor, escapes resolved
///         ('\n', '\t', '\"', '\\'; any other escaped character stands for
///         itself); None where it is unterminated at its line's end (fault
///         recorded).
fn parse_quoted(cursor: &mut Cursor, p: &mut Parse, reference_f: bool) -> Option<String> {
    //  With 'reference_f' (a template) what stands between '{' and its '}' is
    //  taken AS WRITTEN: there a double quote opens a key and ends no string.
    let begin = cursor.position();
    let text: Vec<char> = cursor.text().to_vec();
    let mut i = cursor.i_col + 1;                           // past the opening quote
    //  THE COMMON CASE, no backslash: the closing quote is found.
    let mut k = i.min(text.len());
    while k < text.len() && text[k] != '"' && text[k] != '\\' && text[k] != '\n' && !(reference_f && text[k] == '{') { k += 1; }
    if k < text.len() && text[k] == '"' {
        cursor.i_col = k + 1;
        return Some(text[i.min(text.len())..k].iter().collect());
    }
    let mut piece    = String::new();
    let mut faulty_f = false;
    loop {
        if i >= text.len() {
            p.fault(EParseFault::Syntax, begin, "unterminated string".to_string());
            cursor.i_col = i;
            return None;
        }
        match text[i] {
            '"' => { cursor.i_col = i + 1; return if faulty_f { None } else { Some(piece) }; }
            '\\' => {
                match text.get(i + 1) {
                    Some('n')  => piece.push('\n'),
                    Some('t')  => piece.push('\t'),
                    Some('"')  => piece.push('"'),
                    Some('\\') => piece.push('\\'),
                    Some(c)    => {
                        //  NO ESCAPE: '\q', '\u00e9', 'C:\data' (intend/61 #1).
                        let line = &cursor.line_list[cursor.i_line];
                        p.fault(EParseFault::Syntax, Position { line: line.line, column: line.column_offset + i as i64 + 1 },
                                format!("'\\{}' is no escape; a backslash is written '\\\\'", c));
                        faulty_f = true;
                    }
                    None       => {}                          // at the line's end: unterminated
                }
                i += 2;
            }
            '{' if reference_f && text.get(i + 1) != Some(&'{') => {
                match reference_end(&text, i) {
                    None => {
                        let line = &cursor.line_list[cursor.i_line];
                        p.fault(EParseFault::Syntax, Position { line: line.line, column: line.column_offset + i as i64 + 1 },
                                "'{' opens no name: '}' missing; a brace is written '{{'".to_string());
                        cursor.i_col = text.len();
                        return None;
                    }
                    Some(end) => { piece.extend(&text[i..=end]); i = end + 1; }
                }
            }
            '{' if reference_f => { piece.push_str("{{"); i += 2; }
            c => { piece.push(c); i += 1; }
        }
    }
}

/// RETURN: Some(ScalarNode) of the bare token here -- a boolean, a number,
///         a spelling of nothing, or null for an empty value; None where
///         the token is none of those (fault recorded): a string value is
///         written in double quotes.
fn parse_bare(cursor: &mut Cursor, position: Position, p: &mut Parse, _in_list_f: bool) -> Option<INode> {
    let mut raw = cursor.token_at(cursor.i_col);
    //  A SIGN STANDING APART from its digits: '- 0.12'.
    if SIGN_SET.contains(&raw.as_str()) {
        let start = blank_end(cursor.text(), cursor.i_col + 1);
        let after = cursor.token_at(start);
        //  The two must make ONE number: '- -1.5e3' does not (python hwucon).
        if !after.is_empty() && number(&after).is_some() {
            if let Some(value) = number(&format!("{}{}", raw, after)) {
                cursor.i_col = start + after.chars().count();
                return match value {
                    Ok(value)    => Some(INode::Scalar(ScalarNode { value, position })),
                    Err(message) => { p.fault(EParseFault::Syntax, position, message); None }
                };
            }
        }
    }
    if raw.starts_with("${") {
        p.fault(EParseFault::Refused, cursor.position(), "substitutions '${...}' do not exist here".to_string());
        cursor.skip_entry("}]");
        return None;
    }
    if let Some(i) = raw.find("//") { raw.truncate(i); }
    let begin = cursor.i_col;
    cursor.skip(raw.chars().count());
    if raw.is_empty() {
        // NO VALUE STANDS HERE, in a list or behind a key: an empty value is
        // no 'null' (python hwucon, 2026-12-20).
        let found: String = cursor.peek(0).map(|c| c.to_string()).unwrap_or_default();
        p.fault(EParseFault::Syntax, position, format!("expected a value, found {}", what_it_is(&found)));
        cursor.skip_unquoted();
        return None;
    }
    if let Some((_, remedy)) = RETIRED_DB.iter().find(|(word, _)| *word == raw) {
        p.fault(EParseFault::Syntax, position, format!("'{}' is no value here: write {}", raw, remedy));
        cursor.skip_unquoted();
        return None;
    }
    match interpret(&raw) {
        Some(Ok(value))    => Some(INode::Scalar(ScalarNode { value, position })),
        Some(Err(message)) => { p.fault(EParseFault::Syntax, position, message); cursor.skip_unquoted(); None }
        None => {
            // WHAT HOCON READS AS ONE UNQUOTED STRING is one fault, named whole.
            cursor.skip_unquoted();
            if let Some(k) = foreign_index(cursor.text(), begin, cursor.i_col) { say_foreign(cursor, p, k); return None; }
            let shown: String = cursor.text()[begin..cursor.i_col].iter().collect();
            let shown = shown.trim_end_matches(|c| c == ' ' || c == '\t');
            p.fault(EParseFault::Syntax, position, format!("a string is written in double quotes: \"{}\"", shown));
            None
        }
    }
}

/// RETURN: Some(Ok(Value)), what the bare text says -- Null for
///         'null', a Bool, an Int or a Float; Some(Err(fault
///         message)), a number no value holds; None where it is no bare
///         token at all (an unquoted string, which this language lacks).
fn interpret(raw: &str) -> Option<Result<Value, String>> {
    if NULL_SET.contains(&raw) { return Some(Ok(Value::Null)); }
    match raw {
        "true"  => Some(Ok(Value::Bool(true))),
        "false" => Some(Ok(Value::Bool(false))),
        _              => number(raw),
    }
}

/// RETURN: Some(Ok(Value::Int | Value::Float)), the number the text spells,
///         in whatever radix ('0x', '0b', '0o', '0r' roman, decimal); '_' is
///         a visual helper and enters no value. Some(Err(message)), a number
///         no value holds: an integer beyond 64-bit signed, a pattern of more
///         than 64 bits, a float beyond a double (intend/61). None where it
///         spells none.
fn number(raw: &str) -> Option<Result<Value, String>> {
    let (body, sign): (&str, i128) = match raw.chars().next() {
        Some('+') => (&raw[1..], 1),
        Some('-') => (&raw[1..], -1),
        _         => (raw, 1),
    };
    let prefix: String = body.chars().take(2).collect();
    match prefix.as_str() {
        "0r" | "0R" => return roman(&body[2..]).map(|v| signed(raw, sign * v)),
        "0x" | "0X" | "0b" | "0B" | "0o" | "0O" => {
            let (radix, digit_set) = match &prefix[1..] {
                "x" | "X" => (16, "0123456789abcdefABCDEF"),
                "b" | "B" => (2, "01"),
                _         => (8, "01234567"),
            };
            let digit_text = without_helper(&body[2..], digit_set)?;
            let mut pattern: u128 = 0;
            for c in digit_text.chars() {
                pattern = pattern * radix as u128 + c.to_digit(radix as u32).unwrap() as u128;
                if pattern >= 1u128 << 64 { return Some(Err(format!("'{}' has more than 64 bits", raw))); }
            }
            //  A 64-BIT PATTERN, two's complement: 0xFFFF_FFFF_FFFF_FFFF is -1.
            return Some(signed(raw, sign * (pattern as u64 as i64 as i128)));
        }
        _ => {}
    }
    if !decimal_f(raw) { return None; }
    let text: String = raw.chars().filter(|c| *c != '_').collect();
    if text.contains('.') || text.contains('e') || text.contains('E') {
        let value = text.parse::<f64>().unwrap_or(f64::NAN);
        if value.is_infinite() { return Some(Err(format!("'{}' lies beyond the range of a float", raw))); }
        return Some(Ok(Value::Float(value)));
    }
    let (digits, negative_f) = match text.strip_prefix('-') {
        Some(rest) => (rest, true),
        None       => (text.strip_prefix('+').unwrap_or(&text), false),
    };
    let mut value: i128 = 0;
    for c in digits.chars() {
        value = value * 10 + c.to_digit(10).unwrap() as i128;
        if value > 1i128 << 64 { break; }                     // beyond the range already
    }
    Some(signed(raw, if negative_f { -value } else { value }))
}

/// RETURN: Ok(Value::Int), 'value' where it lies in 64-bit signed; Err(the
///         fault's message) else.
fn signed(raw: &str, value: i128) -> Result<Value, String> {
    if value >= i64::MIN as i128 && value <= i64::MAX as i128 { return Ok(Value::Int(value as i64)); }
    Err(format!("'{}' lies beyond the 64-bit signed integers ({} .. {})", raw, i64::MIN, i64::MAX))
}

const OPERATOR_SET:  &str = "+-*/!%&|^~<>=";
const DELIMITER_SET: &str = ",:;[]{}()";

/// RETURN: bool, 'text' is not empty and every character is in 'set'.
fn all_in(text: &str, set: &str) -> bool { !text.is_empty() && text.chars().all(|c| set.contains(c)) }

/// RETURN: String, 'text' named as what it is where a key was expected.
fn what_it_is(text: &str) -> String {
    if text == "$"                    { return "the template sign '$'".to_string(); }
    if all_in(text, OPERATOR_SET)     { return format!("the operator '{}'", text); }
    if all_in(text, DELIMITER_SET)    { return format!("the delimiter '{}'", text); }
    format!("'{}'", text)
}

// ------------------------------------------- '$"..."' and '!{ ... }' (intend/61)

/// What stands between the braces of a reference: 'shown' as written, 'path'
/// the keys it names, outermost first.
struct Name { shown: String, path: Vec<String> }

impl Name {
    /// RETURN: String, the key the name stands for, as a fault says it.
    fn key(&self) -> String { self.path.join(".") }
}

/// RETURN: Some(INode), the value of the key the name stands for, stated
///         ABOVE this place, looked up from the innermost object outwards --
///         THE FIRST NAME decides where the path begins; None where none.
fn lookup(name: &Name, p: &Parse) -> Option<INode> {
    let mut at = &p.scope;
    while let Some(link) = at {
        at = &link.outer;
        let o = match &link.seen {
            Seen::Object(o) | Seen::Handed(o) => *o,
            //  In a section's entry '{key}' of its own key: the GENERAL value.
            Seen::General(key, general) => if name.path.len() == 1 && name.path[0] == *key { return general.clone(); } else { continue },
        };
        let mut node = match p.member(o, &name.path[0]) { Some(node) => node, None => continue };
        for further in &name.path[1..] {
            node = match node { INode::Object(inner) => p.member(inner, further)?, _ => return None };
        }
        return Some(node);
    }
    None
}

/// RETURN: String, the fault for the name 'name' that no key answers, naming the
///         symbol tables handed in where the parse has any.
fn not_found(name: &Name, p: &Parse) -> String {
    let mut handed_f = false;
    let mut at = &p.scope;
    while let Some(link) = at { handed_f = handed_f || matches!(link.seen, Seen::Handed(_)); at = &link.outer; }
    format!("'{{{}}}': no key '{}' stands above, in this file{}", name.shown, name.key(),
            if handed_f { ", nor in the symbol tables handed in" } else { "" })
}

/// RETURN: &str, what a node holds, as a fault names it.
fn kind_text(node: &INode) -> &'static str {
    match node {
        INode::Object(_)  => "an object",
        INode::List(_, _) => "a list",
        INode::Scalar(s)  => match s.value {
            Value::Null => "nothing", Value::Bool(_) => "a boolean", Value::Int(_) => "an integer",
            Value::Float(_) => "a float", Value::Str(_) => "a string",
        },
    }
}

/// RETURN: Some(usize), the index of the '}' that closes the '{' at 'i';
///         inside the braces a double quote opens a KEY in quotes, which
///         runs to its own closing quote. None, it never closes.
fn reference_end(text: &[char], i: usize) -> Option<usize> {
    let (mut k, n) = (i + 1, text.len());
    if k < n && text[k] == '"' {
        k += 1;
        while k < n && text[k] != '"' { k += if text[k] == '\\' { 2 } else { 1 }; }
        if k >= n { return None; }
        k += 1;
    }
    while k < n && text[k] != '}' {
        if text[k] == '"' { return None; }
        k += 1;
    }
    if k < n { Some(k) } else { None }
}

/// RETURN: Some(String), 'text' with a string's escapes resolved; None, it
///         holds a backslash that is no escape, or a double quote.
fn unescaped(text: &[char]) -> Option<String> {
    let mut out = String::new();
    let mut k = 0;
    while k < text.len() {
        match text[k] {
            '"'  => return None,
            '\\' => {
                out.push(match text.get(k + 1) { Some('n') => '\n', Some('t') => '\t', Some('"') => '"', Some('\\') => '\\', _ => return None });
                k += 2;
            }
            c => { out.push(c); k += 1; }
        }
    }
    Some(out)
}

/// RETURN: (Some(Name) | None, next) -- the key named between '{' at 'i' and
///         its '}' (None: none stands there, fault recorded) and the index
///         behind the '}', the text's end where it never closes. A NAME IS A
///         KEY, WRITTEN AS A KEY IS WRITTEN (intend/61, ruled 2026-12-19).
fn name_at(text: &[char], i: usize, place_of: &dyn Fn(usize) -> Position, p: &mut Parse) -> (Option<Name>, usize) {
    let end = match reference_end(text, i) {
        Some(end) => end,
        None => {
            p.fault(EParseFault::Syntax, place_of(i), "'{' opens no name: '}' missing; a brace is written '{{'".to_string());
            return (None, text.len());
        }
    };
    if let Some(k) = foreign_index(text, i + 1, end) {
        syntax(p, place_of(k), foreign_text(text[k]));
        return (None, end + 1);
    }
    let shown_chars = &text[i + 1..end];
    let shown: String = shown_chars.iter().collect();
    let mut path = None;
    if shown_chars.len() >= 2 && shown_chars[0] == '"' && shown_chars[shown_chars.len() - 1] == '"' {
        if let Some(key) = unescaped(&shown_chars[1..shown_chars.len() - 1]) {
            if !key.is_empty() { path = Some(vec![key]); }
        }
    } else if !shown.is_empty() && shown_chars[0] != ' ' && shown_chars[0] != '\t' && bare_key(shown_chars, 0) == shown
              && !all_in(&shown, OPERATOR_SET) && shown.split('.').all(|part| !part.is_empty()) {
        path = Some(shown.split('.').map(|s| s.to_string()).collect());
    }
    match path {
        Some(path) => (Some(Name { shown, path }), end + 1),
        None => {
            p.fault(EParseFault::Syntax, place_of(i),
                    format!("'{{{}}}' names no key: between the braces stands a key and nothing else", shown));
            (None, end + 1)
        }
    }
}

/// RETURN: Some(Node), the string '$"..."' or '$"""..."""' spells, every
///         '{name}' replaced by the STRING the key 'name' holds above; None
///         where faulty (fault recorded). '{{' and '}}' are one brace.
fn parse_template(cursor: &mut Cursor, position: Position, p: &mut Parse) -> Option<INode> {
    let (begin_line, begin_col) = (cursor.i_line, cursor.i_col);
    let line = cursor.line_list[begin_line].clone();
    cursor.skip(1);
    let mut raw_f = false;
    let text = if cursor.peek(1) == Some('"') && cursor.peek(2) == Some('"') {
        parse_triple_quoted(cursor, p)
    } else {
        let before = p.fault_list.len();
        let text = parse_quoted(cursor, p, true);
        raw_f = matches!(&text, Some(t) if p.fault_list.len() == before && cursor.i_line == begin_line
                                           && cursor.i_col - begin_col - 3 == t.chars().count());
        text
    }?;
    let place_of = move |i: usize| if raw_f {
        Position { line: line.line, column: line.column_offset + (begin_col + 3 + i) as i64 }
    } else { position.clone() };
    let chars: Vec<char> = text.chars().collect();
    let (mut out, mut faulty_f, mut i) = (String::new(), false, 0);
    while i < chars.len() {
        let c = chars[i];
        let twice = i + 1 < chars.len() && chars[i + 1] == c;
        if c == '{' && twice { out.push('{'); i += 2; continue; }
        if c == '}' && twice { out.push('}'); i += 2; continue; }
        if c == '}' {
            p.fault(EParseFault::Syntax, place_of(i), "a lone '}': a brace is written '}}'".to_string());
            faulty_f = true; i += 1; continue;
        }
        if c != '{' { out.push(c); i += 1; continue; }
        let (name, next) = name_at(&chars, i, &place_of, p);
        match name {
            None => faulty_f = true,
            Some(name) => match lookup(&name, p) {
                None => {
                    let m = not_found(&name, p);
                    p.fault(EParseFault::Syntax, place_of(i), m);
                    faulty_f = true;
                }
                Some(INode::Scalar(ScalarNode { value: Value::Str(s), .. })) => out.push_str(&s),
                Some(node) => {
                    p.fault(EParseFault::Syntax, place_of(i),
                            format!("'{{{}}}' holds {}; a template fills in strings only", name.shown, kind_text(&node)));
                    faulty_f = true;
                }
            },
        }
        i = next;
    }
    if faulty_f { None } else { Some(INode::Scalar(ScalarNode { value: Value::Str(out), position })) }
}

/// RETURN: Some(Node), the INTEGER '!{ ... }' computes -- '+', '-', '*' and
///         parentheses over integer literals of any radix and '{name}' of
///         integer keys above, 64-bit signed at every step; None where
///         faulty (fault recorded). There is no division.
fn parse_derived(cursor: &mut Cursor, position: Position, p: &mut Parse) -> Option<INode> {
    //  THE BRACES BOUND IT (ruled 2026-12-21): it closes at the first '}' that
    //  closes no name, on this line or a later one; a line end inside is a
    //  blank.
    let mut i_line = cursor.i_line;
    let mut k      = cursor.i_col + 2;
    let mut joined: Vec<char> = Vec::new();
    let mut piece_list: Vec<(usize, i64, i64)> = Vec::new();     // (at, line, column of its first char)
    loop {
        if i_line >= cursor.char_list.len() {
            p.fault(EParseFault::Syntax, position, "unterminated expression: '}' missing".to_string());
            cursor.i_line = i_line; cursor.i_col = 0;
            return None;
        }
        let line = cursor.line_list[i_line].clone();
        let text: Vec<char> = cursor.char_list[i_line].clone();
        let start = k;
        let mut end = None;
        while k < text.len() {
            if text[k] == '}' { end = Some(k); break; }
            if text[k] == '{' {
                match reference_end(&text, k) {
                    Some(close) => k = close,
                    None => {
                        p.fault(EParseFault::Syntax, Position { line: line.line, column: line.column_offset + k as i64 + 1 },
                                "'{' opens no name: '}' missing".to_string());
                        cursor.i_line = i_line + 1; cursor.i_col = 0;
                        return None;
                    }
                }
            }
            k += 1;
        }
        piece_list.push((joined.len(), line.line, line.column_offset + start as i64 + 1));
        let stop = end.unwrap_or(text.len());
        joined.extend_from_slice(&text[start..stop]);
        if let Some(end) = end {
            cursor.i_line = i_line; cursor.i_col = end + 1;
            break;
        }
        joined.push('\n');
        i_line += 1; k = 0;
    }
    let place_of = move |i: usize| {
        let mut piece = piece_list[0];
        for q in piece_list.iter() { if q.0 <= i { piece = *q; } }
        Position { line: piece.1, column: piece.2 + (i - piece.0) as i64 }
    };
    let mut d = Derived { text: joined, i: 0, faulty_f: false };
    d.blank();
    if d.i >= d.text.len() { d.fault(d.i, "an expression is empty", &place_of, p); return None; }
    let value = d.expression(&place_of, p)?;
    d.blank();
    if d.i < d.text.len() { d.unexpected(&place_of, p); return None; }
    Some(INode::Scalar(ScalarNode { value: Value::Int(value as i64), position }))
}

/// The expression of '!{ ... }', read by recursive descent:
///     expression = term   { ("+" | "-") term }
///     term       = factor { "*" factor }
///     factor     = ("+" | "-") factor | "(" expression ")" | "{" name "}" | integer
struct Derived { text: Vec<char>, i: usize, faulty_f: bool }

type PlaceOf<'a> = dyn Fn(usize) -> Position + 'a;

impl Derived {
    /// RETURN: None; the expression's first fault recorded; where a foreign
    ///         character stands at 'at', that is the fault (H-83).
    fn fault(&mut self, at: usize, message: &str, place_of: &PlaceOf, p: &mut Parse) -> Option<i128> {
        let message = match self.text.get(at) {
            Some(c) if foreign_f(*c) => foreign_text(*c),
            _                        => message.to_string(),
        };
        if !self.faulty_f { p.fault(EParseFault::Syntax, place_of(at), message); }
        self.faulty_f = true;
        None
    }

    /// RETURN: None; the character here has no place.
    fn unexpected(&mut self, place_of: &PlaceOf, p: &mut Parse) -> Option<i128> {
        match self.text.get(self.i) {
            None      => self.fault(self.i, "the expression ends too early", place_of, p),
            Some('/') => self.fault(self.i, "'/' does not exist here: there is no division", place_of, p),
            Some(c)   => { let m = format!("'{}' has no place in an expression", c); self.fault(self.i, &m, place_of, p) }
        }
    }

    fn blank(&mut self) { while self.i < self.text.len() && (self.text[self.i] == ' ' || self.text[self.i] == '\t' || self.text[self.i] == '\n') { self.i += 1; } }

    /// RETURN: Some(value) where it lies in 64-bit signed; None else.
    fn checked(&mut self, at: usize, value: i128, place_of: &PlaceOf, p: &mut Parse) -> Option<i128> {
        if value >= i64::MIN as i128 && value <= i64::MAX as i128 { return Some(value); }
        let m = format!("the expression leaves the 64-bit signed integers ({} .. {})", i64::MIN, i64::MAX);
        self.fault(at, &m, place_of, p)
    }

    /// THE EXPRESSION KEEPS ITS OWN STACK (python hwucon, ruled
    /// 2026-12-20): one frame per rule the descent would call -- a sum, a
    /// product, a sign, a bracket -- on the heap, so that brackets nest as
    /// deep as memory allows. The order of the steps, and so the fault said
    /// first, is the descent's.
    fn expression(&mut self, place_of: &PlaceOf, p: &mut Parse) -> Option<i128> {
        enum Rule { Sum, Product, Sign(char, usize), Bracket }
        struct Frame { rule: Rule, phase: u8, op: char, at: usize, value: i128 }
        let fresh = |rule| Frame { rule, phase: 0, op: ' ', at: 0, value: 0 };
        let mut stack = vec![fresh(Rule::Sum)];
        let mut v: i128 = 0;                    // what the frame that ended computed
        loop {
            let Some(f) = stack.last_mut() else { return Some(v) };
            let factor_f = match f.rule {
                Rule::Sum | Rule::Product => {
                    let product_f = matches!(f.rule, Rule::Product);
                    if f.phase == 0 {
                        f.phase = 1;
                        if !product_f { stack.push(fresh(Rule::Product)); continue; }
                        true
                    } else {
                        if f.phase == 1 { f.value = v; }
                        else {
                            let r = if product_f { f.value * v } else if f.op == '+' { f.value + v } else { f.value - v };
                            let at = f.at;
                            f.value = self.checked(at, r, place_of, p)?;
                        }
                        self.blank();
                        let next = self.text.get(self.i).copied();
                        let goes_on = if product_f { next == Some('*') } else { next == Some('+') || next == Some('-') };
                        if !goes_on { v = f.value; stack.pop(); continue; }
                        f.at = self.i; f.op = next.unwrap(); self.i += 1; f.phase = 2;
                        if !product_f { stack.push(fresh(Rule::Product)); continue; }
                        true
                    }
                }
                Rule::Sign(c, at) => {
                    stack.pop();
                    if c == '-' { v = self.checked(at, -v, place_of, p)?; }
                    false
                }
                Rule::Bracket => {
                    stack.pop();
                    self.blank();
                    if self.text.get(self.i) != Some(&')') { return self.fault(self.i, "'(' is not closed: ')' missing", place_of, p); }
                    self.i += 1;
                    false
                }
            };
            if !factor_f { continue; }
            //  A FACTOR: '+' or '-' and a factor, '(' a sum ')', or a leaf.
            loop {
                self.blank();
                let at = self.i;
                let c = match self.text.get(at) { Some(c) => *c, None => return self.unexpected(place_of, p) };
                if c == '+' || c == '-' { self.i += 1; stack.push(fresh(Rule::Sign(c, at))); continue; }
                if c == '(' { self.i += 1; stack.push(fresh(Rule::Bracket)); stack.push(fresh(Rule::Sum)); break; }
                v = self.leaf(c, at, place_of, p)?;
                break;
            }
        }
    }

    /// RETURN: Some(value), the factor at 'at' that is no sign and no '(' --
    ///         a '{name}' or an integer literal; None, faulty (recorded).
    fn leaf(&mut self, c: char, at: usize, place_of: &PlaceOf, p: &mut Parse) -> Option<i128> {
        if c == '{' {
            let (name, next) = name_at(&self.text, at, place_of, p);
            self.i = next;
            let name = match name { Some(name) => name, None => { self.faulty_f = true; return None; } };
            return match lookup(&name, p) {
                None => { let m = not_found(&name, p); self.fault(at, &m, place_of, p) }
                Some(INode::Scalar(ScalarNode { value: Value::Int(n), .. })) => Some(n as i128),
                Some(node) => {
                    let m = format!("'{{{}}}' holds {}; an expression computes with integers only", name.shown, kind_text(&node));
                    self.fault(at, &m, place_of, p)
                }
            };
        }
        let mut end = at;
        while end < self.text.len() && (self.text[end].is_ascii_alphanumeric() || self.text[end] == '_' || self.text[end] == '.') { end += 1; }
        if end == at { return self.unexpected(place_of, p); }
        let raw: String = self.text[at..end].iter().collect();
        self.i = end;
        match number(&raw) {
            None                       => { let m = format!("'{}' is no integer", raw); self.fault(at, &m, place_of, p) }
            Some(Err(m))               => self.fault(at, &m, place_of, p),
            Some(Ok(Value::Int(n)))    => Some(n as i128),
            Some(Ok(_))                => { let m = format!("'{}' is a float; an expression computes with integers only", raw); self.fault(at, &m, place_of, p) }
        }
        }
}

/// RETURN: usize, the end of the digits '[0-9](_?[0-9])*' that begin at
///         'i' of 'c'; 'i' where none begins there.
fn digits_end(c: &[char], i: usize) -> usize {
    if i >= c.len() || !c[i].is_ascii_digit() { return i; }
    let mut k = i + 1;
    loop {
        if k < c.len() && c[k].is_ascii_digit() { k += 1; }
        else if k + 1 < c.len() && c[k] == '_' && c[k + 1].is_ascii_digit() { k += 2; }
        else { return k; }
    }
}

/// RETURN: bool, 'raw' is a decimal number whole:
///         [-+]? (D (\.D?)? | \.D) ([eE][-+]?D)?  with D = [0-9](_?[0-9])*
fn decimal_f(raw: &str) -> bool {
    let c: Vec<char> = raw.chars().collect();
    let mut i = 0;
    if i < c.len() && (c[i] == '+' || c[i] == '-') { i += 1; }
    let k = digits_end(&c, i);
    if k > i {
        i = k;
        if i < c.len() && c[i] == '.' { i = digits_end(&c, i + 1); }
    } else if i < c.len() && c[i] == '.' {
        let k = digits_end(&c, i + 1);
        if k == i + 1 { return false; }
        i = k;
    } else {
        return false;
    }
    if i < c.len() && (c[i] == 'e' || c[i] == 'E') {
        let mut j = i + 1;
        if j < c.len() && (c[j] == '+' || c[j] == '-') { j += 1; }
        let k = digits_end(&c, j);
        if k > j { i = k; }
    }
    i == c.len()
}

/// RETURN: Some(digits), 'text' with every '_' removed; None where it
///         carries no digit, a character that is no digit of this radix
///         ('digit_set'), or an '_' that separates nothing.
fn without_helper(text: &str, digit_set: &str) -> Option<String> {
    if text.is_empty() || text.starts_with('_') || text.ends_with('_') || text.contains("__") { return None; }
    let stripped: String = text.chars().filter(|c| *c != '_').collect();
    if stripped.is_empty() || stripped.chars().any(|c| !digit_set.contains(c)) { return None; }
    Some(stripped)
}

/// RETURN: &HashSet<String>, every text the strict roman form
///         'M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})' matches
///         whole -- 4000 texts, the empty one among them.
fn roman_set() -> &'static HashSet<String> {
    static SET: OnceLock<HashSet<String>> = OnceLock::new();
    SET.get_or_init(|| {
        let group = |one: &str, five: &str, ten: &str| -> Vec<String> {
            let mut result = vec![format!("{}{}", one, ten), format!("{}{}", one, five)];
            for d in ["", five] { for n in 0..4 { result.push(format!("{}{}", d, one.repeat(n))); } }
            result
        };
        let mut set = HashSet::new();
        for m in 0..4 {
            for c in group("C", "D", "M") {
                for x in group("X", "L", "C") {
                    for i in group("I", "V", "X") { set.insert(format!("{}{}{}{}", "M".repeat(m), c, x, i)); }
                }
            }
        }
        set
    })
}

/// RETURN: Some(number) the roman numeral spells; None where the text is no
///         roman numeral of the strict form ('IIII' and 'VX' among them).
fn roman(text: &str) -> Option<i128> {
    if text.is_empty() || !roman_set().contains(text) { return None; }
    let (mut total, mut previous) = (0i128, 0i128);
    for c in text.chars().rev() {
        let value = match c { 'I' => 1, 'V' => 5, 'X' => 10, 'L' => 50, 'C' => 100, 'D' => 500, _ => 1000 };
        total = if value < previous { total - value } else { total + value };
        previous = previous.max(value);
    }
    Some(total)
}

/// RETURN: usize, the index of the first character at or after 'i' that is
///         no blank (' ' or tab).
fn blank_end(text: &[char], mut i: usize) -> usize {
    while i < text.len() && (text[i] == ' ' || text[i] == '\t') { i += 1; }
    i
}

/// RETURN: nothing; blanks and a comment on the current line are skipped.
fn skip_space(cursor: &mut Cursor) {
    let text = cursor.text();
    let i = blank_end(text, cursor.i_col);
    let comment_f = i < text.len() && (text[i] == '#' || (text[i] == '/' && text.get(i + 1) == Some(&'/')));
    cursor.i_col = i;
    if comment_f { cursor.skip_line(); }
}

/// RETURN: nothing; blanks, line ends, commas and comments are skipped.
fn skip_blank(cursor: &mut Cursor) {
    while !cursor.at_end() {
        let text = cursor.text();
        let mut i = cursor.i_col;
        while i < text.len() && (text[i] == ' ' || text[i] == '\t' || text[i] == ',') { i += 1; }
        if i >= text.len() { cursor.skip_line(); continue; }
        let comment_f = text[i] == '#' || (text[i] == '/' && text.get(i + 1) == Some(&'/'));
        cursor.i_col = i;
        if comment_f { cursor.skip_line(); continue; }
        return;
    }
}

/// RETURN: String, 'text' laid out as Python 3.13's 'inspect.cleandoc': tabs
///         expanded (to 8), the blank indentation common to the lines after
///         the first removed, the first line's leading blanks removed, empty
///         lines at both ends dropped.
fn cleandoc(text: &str) -> String {
    let mut expanded = String::new();
    let mut column = 0;
    for c in text.chars() {
        match c {
            '\t' => { let n = 8 - column % 8; expanded.push_str(&" ".repeat(n)); column += n; }
            '\n' | '\r' => { expanded.push(c); column = 0; }
            _ => { expanded.push(c); column += 1; }
        }
    }
    let mut lines: Vec<Vec<char>> = expanded.split('\n').map(|l| l.chars().collect()).collect();
    let mut margin = usize::MAX;
    for line in lines.iter().skip(1) {
        let content = line.iter().skip_while(|c| **c == ' ').count();
        if content > 0 { margin = margin.min(line.len() - content); }
    }
    if let Some(first) = lines.first_mut() {
        let n = first.iter().take_while(|c| **c == ' ').count();
        first.drain(..n);
    }
    if margin < usize::MAX {
        for line in lines.iter_mut().skip(1) { let n = margin.min(line.len()); line.drain(..n); }
    }
    while lines.last().is_some_and(|l| l.is_empty()) { lines.pop(); }
    while lines.first().is_some_and(|l| l.is_empty()) { lines.remove(0); }
    lines.iter().map(|l| l.iter().collect::<String>()).collect::<Vec<_>>().join("\n")
}
