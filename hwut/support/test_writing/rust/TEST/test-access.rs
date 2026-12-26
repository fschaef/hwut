// @hwut {
//     title:      "HWUCON parser: access"
//     build      { framework: "make", target: "%.exe" }
//     choices {
//         positions { requirements: ["test_writing_support.rust.hwucon_access"] }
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

use hwut::hwucon::{givens, parse, parse_for, symbol_table, Node, ObjectNode, Reading, SourceLine, Value};
use hwut::hwut_pytext::PyRepr;
use hwut::hwut_runner::HwutRunner;

fn banner(label: &str) { println!("\n--- {} ---", label); }

/// RETURN: Vec<SourceLine>, 'text' split at '\n', offsets applied uniformly.
fn lines(text: &str, line_offset: i64, column_offset: i64) -> Vec<SourceLine> {
    text.split('\n').enumerate().map(|(i, l)| SourceLine::new(l, i as i64 + 1 + line_offset, column_offset)).collect()
}

/// Prints the annotated tree, positions included.
fn show(node: &Node, indent: usize) {
    let pad = "    ".repeat(indent);
    match node {
        Node::Object(object) => {
            println!("{}{{ at {}", pad, object.position);
            for entry in &object.entry_list {
                println!("{}  key '{}' at {} ->", pad, entry.key, entry.key_position);
                show(&entry.node, indent + 1);
            }
            println!("{}}}", pad);
        }
        Node::List(list) => {
            println!("{}[ at {}", pad, list.position);
            for item in &list.item_list { show(item, indent + 1); }
            println!("{}]", pad);
        }
        Node::Scalar(scalar) => {
            println!("{}{} ({}) at {}", pad, scalar.value.py_repr(), scalar.value.type_name(), scalar.position);
        }
    }
}

fn run_at(label: &str, text: &str, line_offset: i64, column_offset: i64) {
    banner(label);
    let (document, fault_list) = parse(&lines(text, line_offset, column_offset), "f.hocon");
    show(&Node::Object(document), 0);
    for fault in fault_list { println!("FAULT {}", fault); }
}

fn run(label: &str, text: &str) { run_at(label, text, 0, 0); }

fn test_positions() {
    let text = "hwut {\n    title: \"T\"\n}";
    run("plain: as its own file", text);
    run_at("offset: same text, region begins at line 40, 3 columns stripped", text, 39, 3);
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
    match parse_for(&lines(text, 0, 0), "f.hocon", &mut reading) {
        Err(message) => println!("ValueError: {}", message),
        Ok((document, fault_list)) => {
            show(&Node::Object(document), 0);
            for fault in fault_list { println!("FAULT {}", fault); }
        }
    }
    reading
}

fn test_symbol_tables() {
    run("the shared text", SHARED_TEXT);
    for name_list in [&[] as &[&str], &["OS.WINDOWS"]] {
        let mut reading = Reading::of(name_list);
        let (shared, _) = parse_for(&lines(SHARED_TEXT, 0, 0), "shared.conf", &mut reading).unwrap();
        let table       = givens(&shared).unwrap();
        banner(&format!("its givens, read for {}", joined(&reading.variant_set, "no variant")));
        show(&Node::Object(table.clone()), 0);
        println!("variants declared: {}", table.variants.join(", "));
        let plain = symbol_table(&[("test", Value::Str("test-a.py".to_string())), ("choice", Value::Str("fast".to_string()))]);
        run_for("handed in, with {test, choice}, read for ", USING_TEXT, name_list, vec![table, plain]);
    }
    run("nothing handed in", USING_TEXT);
    banner("a text without givens");
    println!("{}", if givens(&parse(&lines("a: 1\n", 0, 0), "f.hocon").0).is_none() { "None" } else { "a table" });
}

fn main() {
    HwutRunner::new(std::env::args().collect(), "HWUCON parser: access;", vec![
        ("positions", test_positions),
        ("symbol-tables",   test_symbol_tables),
    ]).exit();
}
