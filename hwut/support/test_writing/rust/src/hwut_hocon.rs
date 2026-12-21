// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//______________________________________________________________________________
//
// PURPOSE: Parse the HOCON subset of the specification language into the
//          ANNOTATED TREE -- the port of 'python/hwut_hocon.py'
//          (README-hwut_hocon.txt): every key, every value and every block
//          carries its file-relative position.
//
//     use hwut::hwut_hocon::{parse, SourceLine, Node};
//     let line_list: Vec<SourceLine> = text.split('\n').enumerate()
//         .map(|(i, l)| SourceLine::new(l, i as i64 + 1, 0)).collect();
//     let (document, fault_list) = parse(&line_list, "f.hocon");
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
// 'NoneType'). An integer is i128; Python's are unbounded, so a literal
// beyond i128 wraps (none of the specification's numbers comes near).
//______________________________________________________________________________
use std::collections::HashSet;
use std::fmt;
use std::sync::OnceLock;

use crate::hwut_pytext::{float_repr, str_repr, PyRepr};

/// What kind a fault is.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum EParseFault {
    /// The text does not parse.
    Syntax,
    /// A construct that does not exist here, by name.
    Refused,
}

impl EParseFault {
    /// RETURN: &str, the kind's name as Python's enum prints it: 'SYNTAX',
    ///         'REFUSED'.
    pub fn name(&self) -> &'static str {
        match self { EParseFault::Syntax => "SYNTAX", EParseFault::Refused => "REFUSED" }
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
    /// RETURN: fmt::Result; 'file:line:column: KIND: message' was written.
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        write!(f, "{}:{}: {}: {}", self.file, self.position, self.kind.name(), self.message)
    }
}

/// One line as the parser reads it, tied to where it stands on disk;
/// 'column_offset' counts what was removed before 'text' begins.
#[derive(Clone, Debug)]
pub struct SourceLine {
    pub text:          String,
    pub line:          i64,
    pub column_offset: i64,
}

impl SourceLine {
    /// RETURN: SourceLine of 'text' at line 'line', 'column_offset'
    ///         characters removed before it.
    pub fn new(text: &str, line: i64, column_offset: i64) -> SourceLine {
        SourceLine { text: text.to_string(), line, column_offset }
    }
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

impl PyRepr for Value {
    /// RETURN: String, the value as Python's 'repr()' writes it.
    fn py_repr(&self) -> String {
        match self {
            Value::Null      => "None".to_string(),
            Value::Bool(b)   => b.py_repr(),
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
            Node::Object(mut object) => stack.extend(object.entry_list.drain(..).map(|e| e.node)),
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
pub struct ObjectNode { pub position: Position, pub entry_list: Vec<Entry> }

impl Drop for ObjectNode {
    fn drop(&mut self) { dropped_flat(self.entry_list.drain(..).map(|e| e.node).collect()); }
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

/// RETURN: String, the bare key that begins at 'i' -- HOCON's unquoted text:
///         up to the first character of KEY_STOP, a '//' or the line's end,
///         blanks at its end dropped; empty where none begins there.
fn bare_key(text: &[char], i: usize) -> String {
    let i = i.min(text.len());
    let mut k = i;
    while k < text.len() && !KEY_STOP.contains(text[k]) && !(text[k] == '/' && text.get(k + 1) == Some(&'/')) { k += 1; }
    while k > i && (text[k - 1] == ' ' || text[k - 1] == '\t') { k -= 1; }
    text[i..k].iter().collect()
}

/// RETURN: bool, true where 'c' is a blank as Python's regex '\s' says.
fn py_isspace(c: char) -> bool { c.is_whitespace() || ('\x1c'..='\x1f').contains(&c) }

/// RETURN: bool, true where 'c' ends a token: '[\s{}\[\]=,:"#]'.
// A BLANK IS ' ' OR TAB, as the grammar says (python hwut_hocon, 2026-12-20).
fn ends_token(c: char) -> bool { c == ' ' || c == '\t' || "{}[]=,:\"#".contains(c) }

/// Walks the lines character by character; every position it reports is
/// file-relative through the lines' offsets.
struct Cursor<'a> {
    line_list: &'a [SourceLine],
    char_list: Vec<Vec<char>>,
    i_line:    usize,
    i_col:     usize,
}

const EMPTY: &[char] = &[];

impl<'a> Cursor<'a> {
    /// RETURN: Cursor at the first character of 'line_list'.
    fn new(line_list: &'a [SourceLine]) -> Cursor<'a> {
        Cursor { line_list, char_list: line_list.iter().map(|l| l.text.chars().collect()).collect(),
                 i_line: 0, i_col: 0 }
    }

    /// RETURN: &[char], the current line's characters ('' beyond the last).
    fn text(&self) -> &[char] { self.char_list.get(self.i_line).map(|v| v.as_slice()).unwrap_or(EMPTY) }

    /// RETURN: bool, no character remains.
    fn at_end(&self) -> bool { self.i_line >= self.char_list.len() }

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
enum INode { Scalar(ScalarNode), List(Vec<INode>, Position), Object(usize) }

struct IObject { position: Position, entry_list: Vec<(String, Position, INode)>, private: Option<usize> }

/// THE ARENA IS GIVEN BACK FLAT (2026-12-20): lists inside lists would be
/// dropped one call per level.
impl Drop for Parse<'_> {
    fn drop(&mut self) {
        let mut stack: Vec<INode> = Vec::new();
        for object in self.arena.iter_mut() { stack.extend(object.entry_list.drain(..).map(|(_, _, node)| node)); }
        while let Some(node) = stack.pop() {
            if let INode::List(mut item_list, _) = node { stack.append(&mut item_list); }
        }
    }
}

/// Collects the faults of one parse.
struct Parse<'a> {
    file:       &'a str,
    fault_list: Vec<ParseFault>,
    arena:      Vec<IObject>,
    /// THE OBJECTS AROUND THE PLACE BEING READ, outermost first (arena
    /// indices): where a name of '$"..."' or '!{ ... }' is looked up.
    scope:      Vec<usize>,
}

impl Parse<'_> {
    /// RETURN: nothing; the fault is recorded.
    fn fault(&mut self, kind: EParseFault, position: Position, message: String) {
        self.fault_list.push(ParseFault { kind, file: self.file.to_string(), position, message });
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

    /// RETURN: Node, the public node of 'node'.
    /// ITS OWN STACK, as the parse's (2026-12-20): the nodes are built
    /// bottom up, a level costing no call.
    fn public_object(&self, o: usize) -> ObjectNode {
        enum Task<'b> { Visit(&'b INode), List(usize, &'b Position), Object(usize) }
        let mut task_list = vec![Task::Object(o)];
        for (_, _, node) in self.arena[o].entry_list.iter().rev() { task_list.push(Task::Visit(node)); }
        let mut built: Vec<Node> = Vec::new();
        while let Some(task) = task_list.pop() {
            match task {
                Task::Visit(INode::Scalar(s)) => built.push(Node::Scalar(s.clone())),
                Task::Visit(INode::List(item_list, position)) => {
                    task_list.push(Task::List(item_list.len(), position));
                    for item in item_list.iter().rev() { task_list.push(Task::Visit(item)); }
                }
                Task::Visit(INode::Object(o)) => {
                    task_list.push(Task::Object(*o));
                    for (_, _, node) in self.arena[*o].entry_list.iter().rev() { task_list.push(Task::Visit(node)); }
                }
                Task::List(n, position) => {
                    let item_list = built.split_off(built.len() - n);
                    built.push(Node::List(ListNode { item_list, position: position.clone() }));
                }
                Task::Object(o) => {
                    let object = &self.arena[o];
                    let node_list = built.split_off(built.len() - object.entry_list.len());
                    let entry_list = object.entry_list.iter().zip(node_list).map(|((key, key_position, _), node)|
                        Entry { key: key.clone(), key_position: key_position.clone(), node }).collect();
                    built.push(Node::Object(ObjectNode { position: object.position.clone(), entry_list }));
                }
            }
        }
        match built.pop() { Some(Node::Object(object)) => object, _ => unreachable!() }
    }
}

/// RETURN: (ObjectNode, Vec<ParseFault>) -- the document, every entry of the
///         outermost level, possibly empty; and every fault found, empty on
///         a clean parse. 'file' names the file for the faults.
pub fn parse(line_list: &[SourceLine], file: &str) -> (ObjectNode, Vec<ParseFault>) {
    // A BYTE ORDER MARK before the first line's text is no part of it
    // (python hwut_hocon, ruled 2026-12-20).
    let owned: Vec<SourceLine>;
    let line_list = match line_list.first() {
        Some(first) if first.text.starts_with('\u{feff}') => {
            owned = std::iter::once(SourceLine { text: first.text['\u{feff}'.len_utf8()..].to_string(),
                                                 line: first.line, column_offset: first.column_offset })
                    .chain(line_list[1..].iter().cloned()).collect();
            &owned[..]
        }
        _ => line_list,
    };
    let mut p      = Parse { file, fault_list: Vec::new(), arena: Vec::new(), scope: Vec::new() };
    let mut cursor = Cursor::new(line_list);
    let root       = p.object(cursor.position());
    parse_document(&mut cursor, &mut p, root);
    let document   = p.public_object(root);
    (document, std::mem::take(&mut p.fault_list))
}

/// RETURN: nothing; what follows an entry on its line is checked -- the
///         entry began on line 'line_before'.
fn after_entry(cursor: &mut Cursor, p: &mut Parse, line_before: usize) {
    if cursor.i_col == 0 && cursor.i_line > line_before { return; }   // it left its line already
    if cursor.at_end() { return; }
    // A '}' BEHIND A VALUE is no separator's business: it closes this
    // object, or the body says "unmatched '}'" itself.
    if let Some(found) = rest_of_line_free(cursor, Some('}')) {
        separator_fault(cursor, p, "a value", found);
        cursor.skip_entry("}");
    }
}

/// THE PARSE KEEPS ITS OWN STACK (python hwut_hocon, ruled 2026-12-20: "a
/// 'stack' instead of recursion ... so that I would not rely on the call
/// stack size"): one frame per object or list being read, on the heap. A
/// value that opens one pushes its frame; the frame below waits -- a body
/// with its entry, a list with its item -- and takes what it reads.
/// MEASURED before: 10 000 nested objects overflowed the stack.
enum Frame {
    Body { o: usize, terminator: Option<char>, wait: Option<EntryWait>, line: usize },
    List { item_list: Vec<INode>, position: Position, before: (usize, usize) },
}

/// What a frame's step asks of the driver: a frame on top, or its end with
/// what it read.
enum Step { Push(Frame), End(Option<INode>) }

/// RETURN: Frame, the frame of what a value opens -- an object or a list.
fn opened(cursor: &Cursor, p: &mut Parse, value: ValueStep) -> Frame {
    match value {
        ValueStep::List(position) => Frame::List { item_list: Vec::new(), position, before: (0, 0) },
        _ => Frame::Body { o: p.object(cursor.position()), terminator: Some('}'), wait: None, line: 0 },
    }
}

/// RETURN: Step, what the body frame 'f' asks for next: a frame for what an
///         entry opens, or its end. 'ended' is what the frame above it read,
///         for the entry that waits.
fn body_step(cursor: &mut Cursor, p: &mut Parse, f: &mut Frame, ended: Option<Option<INode>>) -> Step {
    let Frame::Body { o, terminator, wait, line } = f else { unreachable!() };
    if let Some(node) = ended {
        entry_end(p, wait.take().expect("an entry waits"), node);
        after_entry(cursor, p, *line);
    }
    loop {
        skip_blank(cursor);
        if cursor.at_end() {
            if let Some(t) = terminator {
                p.fault(EParseFault::Syntax, cursor.position(), format!("unterminated object: '{}' missing", t));
            }
            return Step::End(Some(INode::Object(*o)));
        }
        let c = cursor.peek(0);
        if c.is_some() && c == *terminator { cursor.skip(1); return Step::End(Some(INode::Object(*o))); }
        if c == Some('}') {
            p.fault(EParseFault::Syntax, cursor.position(), "unmatched '}'".to_string());
            cursor.skip(1);
            continue;
        }
        *line = cursor.i_line;
        let entry = match entry_begin(cursor, *o, p) {
            None        => { after_entry(cursor, p, *line); continue; }
            Some(entry) => entry,
        };
        if let EntryStep::Into(into) = entry.step {
            *wait = Some(entry);
            return Step::Push(Frame::Body { o: into, terminator: Some('}'), wait: None, line: 0 });
        }
        match value_begin(cursor, p, false) {
            ValueStep::Read(node) => { entry_end(p, entry, node); after_entry(cursor, p, *line); }
            opens => { *wait = Some(entry); return Step::Push(opened(cursor, p, opens)); }
        }
    }
}

/// RETURN: Step, what the list frame 'f' asks for next: a frame for what an
///         item opens, or its end. 'ended' is the item the frame above read.
fn list_step(cursor: &mut Cursor, p: &mut Parse, f: &mut Frame, ended: Option<Option<INode>>) -> Step {
    let Frame::List { item_list, position, before } = f else { unreachable!() };
    if let Some(item) = ended { after_item(cursor, p, item_list, item, *before); }
    loop {
        skip_blank(cursor);
        if cursor.at_end() {
            p.fault(EParseFault::Syntax, cursor.position(), "unterminated list: ']' missing".to_string());
            break;
        }
        match cursor.peek(0) {
            Some(']') => { cursor.skip(1); break; }
            Some(',') => cursor.skip(1),
            Some('}') => {
                //  A BRACE CLOSES THE OBJECT AROUND THE LIST: said once, the
                //  brace left to its owner.
                p.fault(EParseFault::Syntax, cursor.position(), "unterminated list: ']' missing before '}'".to_string());
                break;
            }
            _ => {
                *before = (cursor.i_line, cursor.i_col);
                match value_begin(cursor, p, true) {
                    ValueStep::Read(item) => after_item(cursor, p, item_list, item, *before),
                    opens => return Step::Push(opened(cursor, p, opens)),
                }
            }
        }
    }
    Step::End(Some(INode::List(std::mem::take(item_list), position.clone())))
}

/// RETURN: nothing; the document's entries read into object 'root'.
fn parse_document(cursor: &mut Cursor, p: &mut Parse, root: usize) {
    let mut stack = vec![Frame::Body { o: root, terminator: None, wait: None, line: 0 }];
    p.scope.push(root);
    let mut ended: Option<Option<INode>> = None;
    loop {
        let f = stack.last_mut().expect("a frame");
        let step = match f {
            Frame::Body { .. } => body_step(cursor, p, f, ended.take()),
            Frame::List { .. } => list_step(cursor, p, f, ended.take()),
        };
        match step {
            Step::Push(frame) => {
                if let Frame::Body { o, .. } = &frame { p.scope.push(*o); }
                stack.push(frame);
            }
            Step::End(node) => {
                if let Some(Frame::Body { .. }) = stack.pop() { p.scope.pop(); }
                if stack.is_empty() { return; }
                ended = Some(node);
            }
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

/// What an entry waits for: its value, a body read into an object that
/// stands, or the value 'given' must not have.
enum EntryStep { Value, Into(usize), PrivateValue }

/// AN ENTRY WAITING FOR WHAT ITS VALUE OR BODY READS.
struct EntryWait { step: EntryStep, key: String, key_position: Position, o: usize, name: String,
                   standing_f: bool, depth: usize }

/// RETURN: nothing; what the entry waited for is entered -- 'node' its value
///         (None: the value parser recorded a fault and recovered) -- and
///         the objects of its path leave the scope.
fn entry_end(p: &mut Parse, e: EntryWait, node: Option<INode>) {
    match e.step {
        EntryStep::PrivateValue => p.fault(EParseFault::Syntax, e.key_position,
            "'given' holds the keys that templates and expressions name; it is written 'given { ... }'".to_string()),
        EntryStep::Value => if let Some(node) = node {
            if e.standing_f {
                p.fault(EParseFault::Syntax, e.key_position,
                        format!("duplicate key '{}'; the first stands, this one is refused", e.key));
            } else {
                p.arena[e.o].entry_list.push((e.name, e.key_position, node));
            }
        },
        EntryStep::Into(_) => {}
    }
    p.scope.truncate(e.depth);                  // the objects of a path stand no more
}

/// RETURN: None, the entry is done -- a fault recorded and the parse
///         recovers at the next line; Some(EntryWait), what it waits for:
///         its value (the cursor before it) or a body (behind its '{').
fn entry_begin(cursor: &mut Cursor, o: usize, p: &mut Parse) -> Option<EntryWait> {
    let depth = p.scope.len();
    let wait = entry_begin_at(cursor, o, p, depth);
    if wait.is_none() { p.scope.truncate(depth); }
    wait
}

fn entry_begin_at(cursor: &mut Cursor, mut o: usize, p: &mut Parse, depth: usize) -> Option<EntryWait> {
    let key_position = cursor.position();
    let quoted_f     = cursor.peek(0) == Some('"');
    let key_col      = cursor.i_col;
    let key = match parse_key(cursor, p) {
        Some(key) => key,
        None      => { cursor.skip_entry("}"); return None; }
    };
    if !quoted_f && key == "include" {
        //  'include' BARE IS REFUSED, IN QUOTES IT IS A KEY (2026-12-20).
        p.fault(EParseFault::Refused, key_position,
                "'include' is not supported: a specification refers to nothing outside its file; a key of that name carries quotes: \"include\"".to_string());
        cursor.skip_entry("}");
        return None;
    }
    //  Blanks only: a comment between a key and its binder leaves the key
    //  without one.
    cursor.i_col = blank_end(cursor.text(), cursor.i_col);
    match cursor.peek(0) {
        Some(':') => {
            cursor.skip(1);
            if value_missing(cursor.text(), cursor.i_col) {
                //  A BINDER WITH NO VALUE (intend/61 o-10): nothing is written 'null'.
                p.fault(EParseFault::Syntax, cursor.position(),
                        "a value is missing after ':'; nothing is written 'null'".to_string());
                let k = blank_end(cursor.text(), cursor.i_col);
                if k < cursor.text().len() && ",}]".contains(cursor.text()[k]) { cursor.i_col = k; } else { cursor.skip_entry("}"); }
                return None;
            }
            skip_space(cursor);
        }
        Some('{') => {}                                     // a brace binds without a sign
        Some('+') if cursor.peek(1) == Some('=') => {
            p.fault(EParseFault::Refused, cursor.position(), "'+=' does not exist here".to_string());
            cursor.skip_entry("}");
            return None;
        }
        Some('=') => {
            //  ONLY ':' BINDS (intend/61 o-10, ruled 2026-12-19).
            p.fault(EParseFault::Refused, cursor.position(), "'=' does not exist here: a key is bound with ':'".to_string());
            cursor.skip_entry("}");
            return None;
        }
        Some(c) if c != '\n' && KEY_STOP.contains(c) && !",}]#".contains(c) => {
            let rest: String = cursor.text()[key_col..].iter().collect();
            let written = rest.split(|x| x == ':' || x == '{' || x == '=').next().unwrap_or("").trim().to_string();
            p.fault(EParseFault::Syntax, cursor.position(),
                    format!("'{}' cannot stand in a bare key: a key with it carries quotes: \"{}\"", c, written));
            cursor.skip_entry("}");
            return None;
        }
        _ => {
            p.fault(EParseFault::Syntax, cursor.position(), format!("expected ':' or '{{' after key '{}'", key));
            cursor.skip_entry("}");
            return None;
        }
    }
    //  A DOT IN A BARE KEY IS A PATH, as in HOCON (intend/61 o-10): a key in
    //  quotes is one key, dots and all.
    let path: Vec<String> = if quoted_f || !key.contains('.') { vec![key.clone()] }
                            else { key.split('.').map(|s| s.to_string()).collect() };
    if path.iter().any(|part| part.is_empty()) {
        p.fault(EParseFault::Syntax, key_position, format!("'{}' is no path: a name is missing beside a dot", key));
        cursor.skip_entry("}");
        return None;
    }
    for part in &path[..path.len() - 1] {
        o = match member_object(p, o, part, quoted_f, &key, &key_position) {
            Some(o) => o,
            None    => { cursor.skip_entry("}"); return None; }
        };
        p.scope.push(o);
    }
    let name = path[path.len() - 1].clone();
    if name == "given" && !quoted_f {
        //  THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates and
        //  expressions below, part of no result.
        if cursor.peek(0) != Some('{') {
            return Some(EntryWait { step: EntryStep::PrivateValue, key, key_position, o, name, standing_f: false, depth });
        }
        let own = p.private_of(o, key_position.clone());
        cursor.skip(1);
        return Some(EntryWait { step: EntryStep::Into(own), key, key_position, o, name, standing_f: false, depth });
    }
    let standing = p.get(o, &name);
    if let (Some('{'), Some(INode::Object(standing_o))) = (cursor.peek(0), &standing) {
        //  FURTHER MEMBERS OF AN OBJECT THAT STANDS: described, not merged.
        let into = *standing_o;
        cursor.skip(1);
        return Some(EntryWait { step: EntryStep::Into(into), key, key_position, o, name, standing_f: false, depth });
    }
    let standing_f = standing.is_some();
    Some(EntryWait { step: EntryStep::Value, key, key_position, o, name, standing_f, depth })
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

/// What a value asks of the stack: nothing (it is read), or a frame for the
/// object or the list it opens.
enum ValueStep { Read(Option<INode>), Object, List(Position) }

/// RETURN: ValueStep::Read(Some(node)), the value here -- a scalar; Read(None),
///         nothing usable stands here (fault recorded); Object or List, a
///         '{' or '[' opens one, stepped over: the caller pushes its frame.
fn value_begin(cursor: &mut Cursor, p: &mut Parse, in_list_f: bool) -> ValueStep {
    skip_space(cursor);
    let position = cursor.position();
    ValueStep::Read(match cursor.peek(0) {
        Some('{') => { cursor.skip(1); return ValueStep::Object; }
        Some('[') => { cursor.skip(1); return ValueStep::List(position); }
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

/// RETURN: nothing; the item read (None: none) entered 'item_list', and what
///         follows it on its line checked -- the item began at 'before'.
fn after_item(cursor: &mut Cursor, p: &mut Parse, item_list: &mut Vec<INode>, item: Option<INode>, before: (usize, usize)) {
    let none_f = item.is_none();
    if let Some(item) = item { item_list.push(item); }
    //  NO VALUE READ AND NOTHING CONSUMED: step over the character.
    if none_f && (cursor.i_line, cursor.i_col) == before { cursor.skip(1); }
    else if !none_f && !cursor.at_end() {
        if let Some(found) = rest_of_line_free(cursor, Some(']')) {
            if found != '}' {
                separator_fault(cursor, p, "an item", found);
                // THE JUNK IS ONE FAULT: stepped over to the next ',',
                // closer or line end (python hwut_hocon, 2026-12-20).
                cursor.i_col = blank_end(cursor.text(), cursor.i_col);
                cursor.skip_unquoted();
            }
        }
    }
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
        //  The two must make ONE number: '- -1.5e3' does not (python hwut_hocon).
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
        // no 'null' (python hwut_hocon, 2026-12-20).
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
    for &o in p.scope.iter().rev() {
        let mut node = match p.member(o, &name.path[0]) { Some(node) => node, None => continue };
        for further in &name.path[1..] {
            node = match node { INode::Object(inner) => p.member(inner, further)?, _ => return None };
        }
        return Some(node);
    }
    None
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
                    p.fault(EParseFault::Syntax, place_of(i), format!("'{{{}}}': no key '{}' stands above, in this file", name.shown, name.key()));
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
    /// RETURN: None; the expression's first fault recorded.
    fn fault(&mut self, at: usize, message: &str, place_of: &PlaceOf, p: &mut Parse) -> Option<i128> {
        if !self.faulty_f { p.fault(EParseFault::Syntax, place_of(at), message.to_string()); }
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

    /// THE EXPRESSION KEEPS ITS OWN STACK (python hwut_hocon, ruled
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
                None => { let m = format!("'{{{}}}': no key '{}' stands above, in this file", name.shown, name.key()); self.fault(at, &m, place_of, p) }
                Some(INode::Scalar(ScalarNode { value: Value::Int(n), .. })) => Some(n as i128),
                Some(node) => {
                    let m = format!("'{{{}}}' holds {}; an expression computes with integers only", name.shown, kind_text(&node));
                    self.fault(at, &m, place_of, p)
                }
            };
        }
        let mut end = at;
        while end < self.text.len() && (self.text[end].is_alphanumeric() || self.text[end] == '_' || self.text[end] == '.') { end += 1; }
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
pub fn cleandoc(text: &str) -> String {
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
