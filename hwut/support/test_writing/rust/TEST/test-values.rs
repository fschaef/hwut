// @hwut {
//     title:      "HWUCON parser: values"
//     build      { framework: "make", target: "%.exe" }
//     choices {
//         escapes   { requirements: ["test_writing_support.rust.hwucon_values"] }
//         operators { requirements: ["test_writing_support.rust.hwucon_values"] }
//         range     { requirements: ["test_writing_support.rust.hwucon_values"] }
//         numbers   { requirements: ["test_writing_support.rust.hwucon_values"] }
//         quoting   { requirements: ["test_writing_support.rust.hwucon_values"] }
//         scalars   { requirements: ["test_writing_support.rust.hwucon_values"] }
//         triple    { requirements: ["test_writing_support.rust.hwucon_values"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//______________________________________________________________________________
//
// PURPOSE: The Rust port of 'python/TEST/test-values.py', choice for choice,
//          held against its GOOD files by '.link'.
//______________________________________________________________________________

use hwut::hwucon::{parse, Node, SourceLine};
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

fn test_scalars() {
    run("scalars",
        concat!("a: bare\n",
                "b: \"quoted \\\"x\\\" and \\n\"\n",
                "c: 42\n",
                "d: -3.14\n",
                "e: 1e-6\n",
                "f: true\n",
                "g: no\n",
                "h: make %.exe\n",
                "i: \"colon-bound\"\n",
                "j: null\n",
                "k: nihil\nm: True\nn: NULL\n",
                "l: \n"));
}

fn test_numbers() {
    run("decimal, with sign and exponent",
        concat!("a: 42\n",
                "b: -0.12\n",
                "c: +7e212\n",
                "d: 6.02e23\n",
                "e: .5\n"));
    run("the visual helper enters no value",
        concat!("a: 1_000\n",
                "b: 7_000.5_5\n"));
    run("hexadecimal, binary, octal",
        concat!("a: 0xDEAD_BEEF\n",
                "b: 0b0111_11_01\n",
                "c: 0o3124\n",
                "d: 0XFF\n",
                "e: -0b1010\n"));
    run("roman",
        concat!("a: 0rIV\n",
                "b: 0rMCMLXXXIV\n",
                "c: -0rX\nd: 0rMMMCMXCIX\n"));
    run("a sign standing apart from its digits",
        concat!("a: - 0.12\n",
                "b: + 7\n",
                "c: - 0xFF\n",
                "d: - -1.5e3\n"));
    run("what spells no number is a string, and carries quotes",
        concat!("a: 1.2.3\n",
                "b: 0x\n",
                "c: 0b012\n",
                "d: 1__0\n",
                "e: 0rIIII\n",
                "f: 0rVX\ng: 0rMMMM\n"));
    run("no arithmetic: this language computes nothing",
        "a: 5 - 1\n");
}

fn test_quoting() {
    run("quoted: blanks, comment markers and binders are content",
        concat!("a: \"make %.exe\"\n",
                "b: \"not # a comment\"\n",
                "c: \"x = y\"\n",
                "d: \"yes\"\n"));
    run("unquoted: refused, and shown in the quotes it wants",
        concat!("a: make\n",
                "b: strip.pype\n",
                "c: [one, two]\n",
                "d: 1\n"));
}

fn test_triple() {
    run("several lines: indentation and blank ends go",
        concat!("doc: \"\"\"\n",
                "    First line.\n",
                "\n",
                "      indented more\n",
                "    last line\n",
                "    \"\"\"\n",
                "after: 1\n"));
    run("on one line; beside another entry; in a list",
        concat!("a: \"\"\"one line\"\"\", b: 2\n",
                "c: [\"\"\"x\"\"\", \"y\"]\n"));
    run("as written: a quote, a backslash-n, a comment marker",
        "a: \"\"\"says \"no\" \\n # not a comment\"\"\"\n");
    run("never closed: a fault, at its beginning",
        concat!("a: 1\n",
                "b: \"\"\"open\n",
                "c: 2\n"));
}

fn test_range() {
    run("decimal: the ends of 64-bit signed, and one beyond each",
        concat!("a: 9223372036854775807\n",
                "b: -9223372036854775808\n",
                "c: - 9223372036854775808\n",
                "d: 9223372036854775808\n",
                "e: -9223372036854775809\n"));
    run("hexadecimal, binary, octal: a 64-bit pattern, two's complement",
        concat!("a: 0xFFFF_FFFF_FFFF_FFFF\n",
                "b: 0x8000_0000_0000_0000\n",
                "c: 0x7FFF_FFFF_FFFF_FFFF\n",
                "d: - 0xFFFF_FFFF_FFFF_FFFF\n",
                "e: 0b1111111111111111111111111111111111111111111111111111111111111111\n",
                "f: 0o1777777777777777777777\n",
                "g: 0x1_0000_0000_0000_0000\n",
                "h: 0o2000000000000000000000\n",
                "i: -0x8000_0000_0000_0000\n"));
    run("float: beyond a double is a fault, never inf",
        concat!("a: 1.7976931348623157e308\n",
                "b: 1e999\n",
                "c: -1e999\n",
                "d: 1e-999\n"));
    banner("the unsigned reading");
    let (document, _) = parse(&lines(concat!("a: -1\n",
                                        "b: 0x8000_0000_0000_0000\n",
                                        "c: 42\n",
                                        "d: 0\n",
                                        "e: 9223372036854775807\n",
                                        "f: 1.5\n",
                                        "g: true\n",
                                        "h: \"7\"\n"), 0, 0), "f.hocon");
    for entry in &document.entry_list {
        if let Node::Scalar(s) = &entry.node {
            let u = s.as_unsigned64().map(|u| u.to_string()).unwrap_or_else(|| "None".to_string());
            println!("    {}  {} -> {}", entry.key, s.value.py_repr(), u);
        }
    }
}

fn test_escapes() {
    run("the four escapes",
        concat!("a: \"tab\\there\"\n",
                "b: \"line\\nbreak\"\n",
                "c: \"say \\\"so\\\"\"\n",
                "d: \"back\\\\slash\"\n",
                "e: \"C:\\\\temp\"\n"));
    run("no escape: a fault at the backslash, the string refused",
        concat!("a: \"C:\\data\"\n",
                "b: \"x\\qy\"\n",
                "c: \"\\u00e9\"\n",
                "d: \"two \\a and \\b\"\n",
                "e: \"survives\"\n"));
    run("in a key",
        concat!("\"a\\qb\": 1\n",
                "c: 2\n"));
}

fn test_operators() {
    run("operator signs are no key",
        concat!("a: 5 - 1\n",
                "b: 5 - = 1\n",
                "c: 2 * 3\n",
                "+: 1\n",
                "--: 1\n",
                "d: 4\n"));
    run("a delimiter where a key stands",
        concat!(": 1\n",
                "= 2\n",
                "e: 5\n"));
    run("a key may hold such signs among others",
        concat!("a-b: 1\n",
                "\"x+\": 2\n",
                "\"-\": 3\n"));
}

fn main() {
    HwutRunner::new(std::env::args().collect(), "HWUCON parser: values;", vec![
        ("scalars",   test_scalars),
        ("numbers",   test_numbers),
        ("quoting",   test_quoting),
        ("triple",    test_triple),
        ("range",    test_range),
        ("escapes",  test_escapes),
        ("operators",test_operators),
    ]).exit();
}
