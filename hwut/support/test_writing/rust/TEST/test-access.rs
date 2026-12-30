// @hwut {
//     title:      "HWUCON parser: access"
//     build      { framework: "make", target: "%.exe" }
//     choices {
//         positions { requirements: ["test_writing_support.rust.hwucon_access"] }
//         sources   { requirements: ["test_writing_support.rust.hwucon_access"] }
//         symbol-tables     { requirements: ["test_writing_support.rust.hwucon_access"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//______________________________________________________________________________
//
// PURPOSE: The Rust port of 'python/TEST/test-access.py', choice for choice,
//          held against its GOOD files by '.link'.
//______________________________________________________________________________

use hwut::hwucon::{givens, parse, symbol_table, Node, ObjectNode, Reading, Value};
use hwut::hwucon::{parse_stream, ParseFault};
use hwut::hwut_runner::HwutRunner;
use std::fmt::Write;

fn banner(label: &str) { println!("\n--- {} ---", label); }

/// Prints the annotated tree, positions included.
fn show_to(out: &mut String, node: &Node, indent: usize) {
    let pad = "    ".repeat(indent);
    match node {
        Node::Object(object) => {
            writeln!(out, "{}{{ at {}", pad, object.position).unwrap();
            for entry in &object.entry_list {
                writeln!(out, "{}  key '{}' at {} ->", pad, entry.key, entry.key_position).unwrap();
                show_to(out, &entry.node, indent + 1);
            }
            writeln!(out, "{}}}", pad).unwrap();
        }
        Node::List(list) => {
            writeln!(out, "{}[ at {}", pad, list.position).unwrap();
            for item in &list.item_list { show_to(out, item, indent + 1); }
            writeln!(out, "{}]", pad).unwrap();
        }
        Node::Scalar(scalar) => {
            writeln!(out, "{}{} ({}) at {}", pad, scalar.value.py_repr(), scalar.value.type_name(), scalar.position).unwrap();
        }
    }
}

/// RETURN: nothing; the annotated tree is printed, positions included.
fn show(node: &Node, indent: usize) {
    let mut text = String::new();
    show_to(&mut text, node, indent);
    print!("{}", text);
}

fn run(label: &str, text: &str) {
    banner(label);
    let (document, fault_list) = parse(text, "f.hocon", None);
    show(&Node::Object(document), 0);
    for fault in fault_list { println!("FAULT {}", fault); }
}

fn test_positions() {
    let text = "hwut {\n    title: \"T\"\n}";
    run("plain: as its own file", text);
}

const SHARED_TEXT: &str = concat!(
    "variants [ @OS [ WINDOWS, LINUX ] ]\n",
    "given { root: \"/opt/rig\"\n",
    "        base: 0x4000_0000\n",
    "        @OS.WINDOWS { root: \"C:/rig\" } }\n",
    "title: \"shared\"\n");

const USING_TEXT: &str = concat!(
    "log:   $\"{root}/log\"\n",
    "hsync: !{ {base} + 0x10 }\n",
    "run:   $\"{test} {choice}\"\n",
    "given { base: 7 }\n",
    "own:   !{ {base} }\n",
    "shell: \"sh\"\n",
    "@OS.WINDOWS { shell: \"pwsh\" }\n",
    "lost:  $\"{nowhere}\"\n");

/// RETURN: String, the names, ', ' between them; 'none' where there are none.
fn joined<'a>(name_set: impl IntoIterator<Item = &'a String>, none: &str) -> String {
    let name_list: Vec<&str> = name_set.into_iter().map(|s| s.as_str()).collect();
    if name_list.is_empty() { none.to_string() } else { name_list.join(", ") }
}

/// RETURN: Reading, filled in: 'text' was read for the variants 'name_list' and
///         with the tables 'given', and printed as 'run' prints it.
fn run_for(label: &str, text: &str, name_list: &[&str], given: Vec<ObjectNode>) -> Reading {
    let mut reading = Reading { given, ..Reading::of(name_list) };
    banner(&format!("{}{}", label, joined(&reading.variant_set, "no variant")));
    let (document, fault_list) = parse(text, "f.hocon", Some(&mut reading));
    show(&Node::Object(document), 0);
    for fault in fault_list { println!("FAULT {}", fault); }
    reading
}

fn test_symbol_tables() {
    run("the shared text", SHARED_TEXT);
    for name_list in [&[] as &[&str], &["OS.WINDOWS"]] {
        let mut reading = Reading::of(name_list);
        let (shared, _) = parse(SHARED_TEXT, "shared.conf", Some(&mut reading));
        let table       = givens(&shared).unwrap();
        banner(&format!("its givens, read for {}", joined(&reading.variant_set, "no variant")));
        show(&Node::Object(table.clone()), 0);
        println!("variants declared: {}", table.variants.join(", "));
        let plain = symbol_table(&[("test", Value::Str("test-a.py".to_string())), ("choice", Value::Str("fast".to_string()))]);
        run_for("handed in, with {test, choice}, read for ", USING_TEXT, name_list, vec![table, plain]);
    }
    run("nothing handed in", USING_TEXT);
    banner("a text without givens");
    println!("{}", if givens(&parse("a: 1\n", "f.hocon", None).0).is_none() { "None" } else { "a table" });
}

const SOURCE_TEXT: &str = concat!("name: \"probe\"\n",
                                 "city: \"K\u{f6}ln \u{1F600}\"\n",
                                 "port = 7\n",
                                 "last: [1, 2]\n");

/// RETURN: String, what a reading gave: the tree and the faults, as 'run'
///         prints them.
fn shown((document, fault_list): (ObjectNode, Vec<ParseFault>)) -> String {
    let mut text = String::new();
    show_to(&mut text, &Node::Object(document), 0);
    for fault in fault_list { writeln!(text, "FAULT {}", fault).unwrap(); }
    text
}

/// RETURN: Vec<u8>, 'text' as UTF-16 of the byte order 'big_f' says, behind
///         its mark.
fn utf16(text: &str, big_f: bool) -> Vec<u8> {
    let mut result = Vec::new();
    for unit in std::iter::once(0xFEFFu16).chain(text.encode_utf16()) {
        result.extend_from_slice(&if big_f { unit.to_be_bytes() } else { unit.to_le_bytes() });
    }
    result
}

/// RETURN: nothing; one text in eighteen forms reads alike, and bytes that
///         are no text are one fault.
fn test_sources() {
    banner("the text, lines ended by LF, a string");
    let first = shown(parse(SOURCE_TEXT, "f.hocon", None));
    print!("{}", first);
    banner("the same text in every form");
    for (end_name, end) in [("LF", "\n"), ("CR LF", "\r\n"), ("CR", "\r")] {
        let text = SOURCE_TEXT.replace('\n', end);
        let marked: Vec<u8> = [0xEF, 0xBB, 0xBF].iter().copied().chain(text.bytes()).collect();
        let answer_list = [("a string",        shown(parse(&text, "f.hocon", None))),
                           ("UTF-8",           shown(parse(text.as_bytes(), "f.hocon", None))),
                           ("UTF-8 with mark", shown(parse(&marked, "f.hocon", None))),
                           ("UTF-16 LE",       shown(parse(&utf16(&text, false), "f.hocon", None))),
                           ("UTF-16 BE",       shown(parse(&utf16(&text, true), "f.hocon", None))),
                           ("a stream",        shown(parse_stream(&mut text.as_bytes(), "f.hocon", None).unwrap()))];
        for (form_name, answer) in answer_list {
            println!("{:<6} {:<16} {}", end_name, form_name,
                     if answer == first { "as the first".to_string() } else { format!("DIFFERS:\n{}", answer) });
        }
    }
    banner("bytes that are no text");
    let mut no_utf16 = utf16("a: 1\nb", false);
    no_utf16.extend_from_slice(&[0x00, 0xD8, b'c', 0x00]);
    for data in [b"a: 1\nb: \"\xff\"\n".to_vec(), no_utf16] {
        let (document, fault_list) = parse(&data, "f.hocon", None);
        for fault in fault_list { println!("FAULT {}", fault); }
        println!("entries: {}", document.entry_list.len());
    }
}

fn main() {
    HwutRunner::new(std::env::args().collect(), "HWUCON parser: access;", vec![
        ("positions", test_positions),
        ("symbol-tables",   test_symbol_tables),
        ("sources",         test_sources),
    ]).exit();
}
