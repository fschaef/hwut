// @hwut {
//     title:      "HWUCON parser: relations"
//     build      { framework: "make", target: "%.exe" }
//     choices {
//         own-keys  { requirements: ["test_writing_support.rust.hwucon_relations"] }
//         derived   { requirements: ["test_writing_support.rust.hwucon_relations"] }
//         template  { requirements: ["test_writing_support.rust.hwucon_relations"] }
//         relations         { requirements: ["test_writing_support.rust.hwucon_relations"] }
//         relation-faults   { requirements: ["test_writing_support.rust.hwucon_relations"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//______________________________________________________________________________
//
// PURPOSE: The Rust port of 'python/TEST/test-relations.py', choice for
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

fn test_template() {
    run("names filled in, from the enclosing object outwards",
        concat!("root: \"/opt/gateway\"\n",
                "caps {\n",
                "    log:  $\"{root}/log\"\n",
                "    deep: $\"{log}/deep\"\n",
                "}\n",
                "plain: \"{root} stays as written\"\n",
                "brace: $\"{{root}} and }}\"\n",
                "esc:   $\"\\t{root}\\n\"\n",
                "list:  [$\"{root}/a\", \"{root}\"]\n"));
    run("several lines: laid out first, then filled in",
        concat!("two: \"x\\ny\"\n",
                "doc: $\"\"\"\n",
                "    head {two}\n",
                "      tail {{ok}}\n",
                "    \"\"\"\n"));
    run("faults: each at its place",
        concat!("port: 8080\n",
                "a: $\"{a}\"\n",
                "b: $\"{nowhere}\"\n",
                "c: $\"port {port}\"\n",
                "d: $\"lone } brace\"\n",
                "e: $\"{ root }\"\n",
                "f: $\"{open\"\n",
                "g: $\"{}\"\n",
                "h: $\"{-}\"\n",
                "$\"k\": 1\n",
                "later: \"L\"\n",
                "i: $\"{caps}\"\n",
                "caps { x: 1 }\n",
                "j: $\"{caps}\"\n"));
}

fn test_derived() {
    run("computed from keys above",
        concat!("vga_base:  0x4000_1000\n",
                "adr_hsync: !{ {vga_base} + 0x10 }\n",
                "adr_vsync: !{ {vga_base} + 0x14 }\n",
                "stride:    !{ {vga_base} + 4 * (2 + 1) }\n",
                "seconds:   !{ 5 * 60 * 60 }\n",
                "negative:  !{ -(1 + 2) * - 0rIII }\n",
                "pattern:   !{ 0xFFFF_FFFF_FFFF_FFFF + 2 }\n",
                "list:      [!{ 1 + 1 }, !{ {adr_vsync} - {adr_hsync} }]\n"));
    run("over several lines: a line end is a blank",
        concat!("base: 0x4000_0000\n",
                "adr:  !{\n",
                "          {base}\n",
                "        + 4 * ( 2\n",
                "              + 1 ) }\n",
                "next: !{ {\"adr\"} + 1 }, last: 1\n"));
    run("the ends of 64-bit signed: reached, and left",
        concat!("max:  9223372036854775807\n",
                "a: !{ {max} }\n",
                "b: !{ {max} + 1 }\n",
                "c: !{ - {max} - 1 }\n",
                "d: !{ - {max} - 2 }\n",
                "e: !{ {max} * 2 }\n",
                "f: !{ - 0x8000_0000_0000_0000 }\n"));
    run("faults: each at its place",
        concat!("text: \"x\"\n",
                "flag: true\n",
                "a: !{ 10 / 2 }\n",
                "b: !{ 1.5 + 1 }\n",
                "c: !{ {text} + 1 }\n",
                "d: !{ {flag} + 1 }\n",
                "e: !{ {nowhere} }\n",
                "f: !{}\n",
                "g: !{ 1 + }\n",
                "h: !{ (1 + 2 }\n",
                "i: !{ 1 2 }\n",
                "j: !{ 0x }\n",
                "k: !\"1 + 1\"\n",
                "l: !{ 1 + 1\n",
                "l: 1\n"));
}


fn test_ownkeys() {
    run("named below; no entry of the object",
        concat!("given {\n",
                "    root: \"/opt/rig\"\n",
                "    base: 0x4000_0000\n",
                "    log:  $\"{root}/log\"\n",
                "}\n",
                "title: $\"{root} probe\"\n",
                "hsync: !{ {base} + 0x10 }\n",
                "caps { deep: $\"{log}/deep\" }\n"));
    run("an entry of the object stands before its given key",
        concat!("given { x: \"given\" }\n",
                "x: \"entry\"\n",
                "y: $\"{x}\"\n"));
    run("seen from inside the object only; stated above only",
        concat!("a: $\"{later}\"\n",
                "given { later: \"now\" }\n",
                "inner { given { own: \"mine\" } }\n",
                "b: $\"{own}\"\n"));
    run("no braces: a fault; a second block describes further keys",
        concat!("given: 5\n",
                "given { a: \"1\" }\n",
                "given { b: \"2\" }\n",
                "c: $\"{a}\"\n",
                "d: $\"{b}\"\n"));
}

const RELATION_TEXT: &str = concat!(
    "variants [ @OS [ WINDOWS, LINUX, BSD, MACOS ] ]\n",
    "base:  [\"-Wall\"]\n",
    "extra: [\"-g\", \"-O0\"]\n",
    "all:   ~[ {base}, \"-O2\", {extra} ]\n",
    "none:  ~[]\n",
    "tool {\n",
    "    flags: ~[ {base}, \"-c\" ]\n",
    "    exe:   \"hwut\"\n",
    "    @OS.WINDOWS { flags: ~[ {flags}, \"/utf-8\" ], exe: $\"{exe}.exe\" }\n",
    "    license: \"free\"\n",
    "    shell:   \"sh\"\n",
    "    retries: 1\n",
    "    port:    !{ {retries} * 2 }\n",
    "    @OS.BSD   { shell: \"csh\", retries: 3, port: !{ {port} + 1 } }\n",
    "    @OS.LINUX : @OS.BSD { }\n",
    "    @OS.MACOS : @OS.LINUX { license: \"commercial\" }\n",
    "}\n",
    "env { PATH: \"/bin\" }\n",
    "@OS.WINDOWS { env { PATH: $\"{PATH};C:/rig\" } }\n");

const RELATION_FAULT_TEXT: &str = concat!(
    "variants [ @OS [ WINDOWS, LINUX, BSD, MACOS, SOLARIS ], @CPU [ ARM ] ]\n",
    "n: 3\n",
    "a: ~[ {n} ]\n",
    "b: ~[ {nowhere} ]\n",
    "c: ~[ \"x\" \"y\" ]\n",
    "d: ~[ {d} ]\n",
    "t { k: 1\n",
    "    @OS.LINUX : @OS.BSD { k: 2 }\n",
    "    @OS.BSD { k: 3 }\n",
    "    @OS.WINDOWS : @CPU.ARM { k: 4 }\n",
    "    @OS.MACOS : { k: 5 }\n",
    "    @OS.SOLARIS { k: $\"{k}\", j: $\"{j}\" }\n",
    "    j: \"late\" }\n");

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

fn test_relations() {
    for name_list in [&[] as &[&str], &["OS.WINDOWS"], &["OS.BSD"], &["OS.LINUX"], &["OS.MACOS"]] {
        run_for("read for ", RELATION_TEXT, name_list, vec![]);
    }
}

fn test_relation_faults() {
    for name_list in [&[] as &[&str], &["OS.LINUX"], &["OS.WINDOWS"], &["OS.SOLARIS"]] {
        run_for("faults, read for ", RELATION_FAULT_TEXT, name_list, vec![]);
    }
}


fn main() {
    HwutRunner::new(std::env::args().collect(), "HWUCON parser: relations;", vec![
        ("template", test_template),
        ("derived",  test_derived),
        ("own-keys", test_ownkeys),
        ("relations",       test_relations),
        ("relation-faults", test_relation_faults),
    ]).exit();
}
