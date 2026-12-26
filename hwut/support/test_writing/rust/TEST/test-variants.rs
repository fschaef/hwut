// @hwut {
//     title:      "HWUCON parser: variants"
//     build      { framework: "make", target: "%.exe" }
//     choices {
//         "variants"        { requirements: ["test_writing_support.rust.hwucon_variants"] }
//         variant-faults    { requirements: ["test_writing_support.rust.hwucon_variants"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//______________________________________________________________________________
//
// PURPOSE: The Rust port of 'python/TEST/test-variants.py', choice for
//          choice, held against its GOOD files by '.link'.
//______________________________________________________________________________

use hwut::hwucon::{parse, parse_for, Node, ObjectNode, Reading, SourceLine};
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

const VARIANT_TEXT: &str = concat!(
    "variants [\n",
    "    @OS        [ WINDOWS [ 10 [ SERVER, DESKTOP ], 11 [ SERVER, DESKTOP ] ],\n",
    "                 LINUX, MACOS, BSD, QNX ]\n",
    "    @TRANSPORT [ TCP, UDP, CAN, MOST ]\n",
    "]\n",
    "# general first, the sections of an object at its end\n",
    "env { PYTHON:  \"python3\"\n",
    "      path:    [\"adm/tools\"]\n",
    "      command: $\"{PYTHON} -m hwut\"\n",
    "      @OS.WINDOWS { PYTHON: \"python\"\n",
    "                    @OS.WINDOWS.10 { @OS.WINDOWS.10.SERVER  { PYTHON: \"py -3.9\" }\n",
    "                                     @OS.WINDOWS.10.DESKTOP { PYTHON: \"py\" } } }\n",
    "      @OS.LINUX   { path: [\"/usr/local/bin\"] } }\n",
    "# an object in a section adapts the members it names, no more\n",
    "greeting { x: \"Hi\", y: \"world\" }\n",
    "@OS.WINDOWS { greeting { x: \"Hallo\" } }\n",
    "line: $\"{greeting.x} {greeting.y}\"\n",
    "# a section above the key it overrides\n",
    "@OS.BSD { tmp: \"/var/tmp\" }\n",
    "tmp: \"/tmp\"\n",
    "log: $\"{tmp}/hwut.log\"\n",
    "link { port: 5000, retries: 0\n",
    "       @OS.BSD { @TRANSPORT.TCP { port: 7000 }\n",
    "                 @TRANSPORT.UDP { port: 7001, retries: 3 } } }\n",
    "# an object in a list; a given block\n",
    "step: [ { run: \"make\", @OS.WINDOWS { run: \"nmake\" } }, { run: \"test\" } ]\n",
    "given { root: \"/opt\"\n",
    "        @OS.WINDOWS { root: \"C:/hwut\" } }\n",
    "bin: $\"{root}/bin\"\n");

const VARIANT_FAULT_TEXT: &str = concat!(
    "variants [ @OS [ WINDOWS [ 10, 11 ], LINUX ], @TRANSPORT [ TCP, UDP ] ]\n",
    "a: 1\n",
    "@OS.WINDOWS.12 { a: 2 }\n",
    "@WINDOWS { a: 2 }\n",
    "@OS.WINDOWS a: 2\n",
    "b { x: 0, @TRANSPORT.TCP { x: 1 }\n",
    "          @OS.WINDOWS    { x: 2 } }\n",
    "c { x: 0, @OS.LINUX { x: 1 }\n",
    "          @OS.LINUX { x: 2 } }\n",
    "d { x: 0, @OS.LINUX { @OS.WINDOWS.10 { x: 1 } } }\n",
    "e { b { c: 0 }, @OS.WINDOWS { b.c: 1 }\n",
    "                @OS.LINUX { given { p: 1 } } }\n",
    "# a variant adapts what stands: no new key, an object as an object\n",
    "g { x: 1, h { y: 2 } }\n",
    "@OS.LINUX { g { z: 3, x { q: 1 }, h: 5, h2 { y: 4 } } }\n",
    "variants [ @X [ Y ] ]\n",
    "f { variants [ @X [ Y ] ] }\n",
    "variants: 5\n");

const DECLARATION_FAULT_TEXT: &str = concat!(
    "variants [ @os [ windows ], OS [ A ], @B, @C [ D, D, @E ] ]\n");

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

fn test_variants() {
    let set_list: [&[&str]; 4] = [&[], &["OS.WINDOWS"], &["OS.WINDOWS", "OS.WINDOWS.10", "OS.WINDOWS.10.SERVER"],
                                  &["OS.BSD", "TRANSPORT.UDP"]];
    for name_list in set_list {
        println!("triggered: {}", joined(&run_for("read for ", VARIANT_TEXT, name_list, vec![]).triggered, "none"));
    }
}

fn test_variant_faults() {
    for name_list in [&[] as &[&str], &["OS.LINUX"]] { run_for("faults, read for ", VARIANT_FAULT_TEXT, name_list, vec![]); }
    run("faults of a declaration", DECLARATION_FAULT_TEXT);
    for name_list in [&["OS.WINDOWS", "OS.LINUX"] as &[&str], &["OS.WINDOWS.12"], &["WINDOWS"]] {
        run_for("handed in: ", VARIANT_FAULT_TEXT, name_list, vec![]);
    }
    banner("a text that declares nothing, read for OS.WINDOWS");
    let mut reading = Reading::of(&["OS.WINDOWS"]);
    let (document, fault_list) = parse_for(&lines("a: 1\n", 0, 0), "f.hocon", &mut reading).unwrap();
    show(&Node::Object(document), 0);
    println!("faults: {}; triggered: {}", fault_list.len(), joined(&reading.triggered, "none"));
}

fn main() {
    HwutRunner::new(std::env::args().collect(), "HWUCON parser: variants;", vec![
        ("variants",        test_variants),
        ("variant-faults",  test_variant_faults),
    ]).exit();
}
