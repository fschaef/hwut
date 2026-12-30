// @hwut {
//     title:      "HWUCON parser: structure"
//     build      { framework: "make", target: "%.exe" }
//     choices {
//         comments  { requirements: ["test_writing_support.rust.hwucon_structure"] }
//         named     { requirements: ["test_writing_support.rust.hwucon_structure"] }
//         binding   { requirements: ["test_writing_support.rust.hwucon_structure"] }
//         blanks    { requirements: ["test_writing_support.rust.hwucon_structure"] }
//         paths     { requirements: ["test_writing_support.rust.hwucon_structure"] }
//         oneline   { requirements: ["test_writing_support.rust.hwucon_structure"] }
//         structure { requirements: ["test_writing_support.rust.hwucon_structure"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//______________________________________________________________________________
//
// PURPOSE: The Rust port of 'python/TEST/test-structure.py', choice for
//          choice, held against its GOOD files by '.link'.
//______________________________________________________________________________

use hwut::hwucon::{parse, Node};
use hwut::hwut_runner::HwutRunner;

fn banner(label: &str) { println!("\n--- {} ---", label); }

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

fn run(label: &str, text: &str) {
    banner(label);
    let (document, fault_list) = parse(text, "f.hocon", None);
    show(&Node::Object(document), 0);
    for fault in fault_list { println!("FAULT {}", fault); }
}

fn test_structure() {
    run("nesting and key-brace",
        concat!("outer {\n",
                "    inner: { deep: 1 }\n",
                "    braced { x: 2 }\n",
                "}\n"));
    run("lists",
        concat!("commas:   [one, two, three]\n",
                "newlines: [\n",
                "    1\n",
                "    2\n",
                "]\n",
                "objects:  [ { a: 1 }, { a: 2 } ]\n",
                "empty:    []\n"));
    // NESTING AS DEEP AS MEMORY ALLOWS: the two texts are made by a loop, as the reference makes them (spec/67 S-5). One level a line.
    let n = 1000;
    run("1000 nested objects and lists, 1000 brackets",
        &["given {\n", &"o {\n".repeat(n), &"}\n".repeat(n), "}\n",
          "given {\nl: ", &"[\n".repeat(n), &"]\n".repeat(n), "}\n",
          "given {\nm: [\n", &"{ m: [\n".repeat(n), "1\n", &"] }\n".repeat(n), "]\n}\n",
          "e: !{ ", &"(".repeat(n), "1", &")".repeat(n), " }\n",
          "f: !{ ", &"-".repeat(n), "1 }\n"].concat());
    run("a fault 1000 levels deep: one fault, the rest read",
        &["given {\n", &"o {\n".repeat(n), "x: yes\n", &"}\n".repeat(n), "}\n",
          "after: 1\n"].concat());
    run("a byte order mark before the text",
        "﻿bom: 1\n");
}

fn test_oneline() {
    run("two entries, one line, no comma",
        "caps { timeout_sec: 30, network: false }\n");
    run("a quoted value with blanks, beside a following key",
        "a { build: \"make %.exe\", timeout_sec: 5 }\n");
    run("three entries, one line",
        "x { a: 1, b: \"two\", c: { d: 3 } }\n");
}

fn test_comments() {
    run("comments",
        concat!("# whole line\n",
                "a: 1   # trailing\n",
                "// slashes too\n",
                "b: 2   // trailing slashes\n",
                "c: bare value # comment cut\n"));
}

fn test_named() {
    run("in quotes: template, text of several lines, expression",
        concat!("\"shop.sh report\": \"red\"\n",
                "\"base addr\": 0x20\n",
                "base: 0x10\n",
                "a: $\"{\"shop.sh report\"} failed\"\n",
                "b: !{ {\"base addr\"} + {base} }\n",
                "c: $\"\"\"\n",
                "    {\"shop.sh report\"} twice\n",
                "    \"\"\"\n"));
    run("a key is its text however written; an escape in the name",
        concat!("root: \"/opt\"\n",
                "\"say \\\"hi\\\"\": \"hello\"\n",
                "a: $\"{\"root\"}/x\"\n",
                "b: $\"{\"say \\\"hi\\\"\"} there\"\n"));
    run("by path",
        concat!("caps.log: \"/var\"\n",
                "caps.deep.n: 3\n",
                "\"caps.log\": \"one key\"\n",
                "a: $\"{caps.log}/x\"\n",
                "b: !{ {caps.deep.n} * 2 }\n",
                "c: $\"{\"caps.log\"}\"\n"));
    run("faults",
        concat!("k: \"v\"\n",
                "n: 3\n",
                "a: $\"{\"nope\"}\"\n",
                "b: $\"{\"n\"}\"\n",
                "c: $\"{\"k\" }\"\n",
                "d: $\"{\"\"}\"\n",
                "e: $\"{\"a\\qb\"}\"\n",
                "f: $\"{k.x}\"\n",
                "g: $\"{k..x}\"\n",
                "h: !{ {\"k\"} + 1 }\n",
                "i: $\"{\"k}\"\n",
                "j: !{ {\"k} + 1 }\n"));
}

fn test_blanks() {
    run("a no-break space, in a key and in a value",
        concat!("k\u{A0}: 1\n",
                "k\u{A0}2: 2\n",
                "\u{A0}k3: 3\n",
                "caps\u{A0}{\n",
                "    log: 1\n",
                "}\n",
                "v1:\u{A0}1\n",
                "v2: 2\u{A0}\n",
                "v3: tr\u{A0}ue\n",
                "v4: [1,\u{A0}2 ]\n",
                "ok: 3\n"));
    run("the first and the last character of every range of the list",
        concat!("k1\u{1}: 1\n",
                "k2\u{8}: 1\n",
                "k3\u{B}: 1\n",
                "k4\u{C}: 1\n",
                "k5\u{E}: 1\n",
                "k6\u{1C}: 1\n",
                "k7\u{1F}: 1\n",
                "k8\u{7F}: 1\n",
                "k9\u{9F}: 1\n",
                "k10\u{AD}: 1\n",
                "k11\u{61C}: 1\n",
                "k12\u{1680}: 1\n",
                "k13\u{2000}: 1\n",
                "k14\u{200B}: 1\n",
                "k15\u{200E}: 1\n",
                "k16\u{200F}: 1\n",
                "k17\u{2028}: 1\n",
                "k18\u{202F}: 1\n",
                "k19\u{205F}: 1\n",
                "k20\u{2060}: 1\n",
                "k21\u{2066}: 1\n",
                "k22\u{2069}: 1\n",
                "k23\u{3000}: 1\n",
                "k24\u{FEFF}: 1\n",
                "ok: 3\n"));
    run("their neighbours: a blank, and letters of a key",
        concat!("k1\u{9}: 1\n",
                "k2\u{A1}: 1\n",
                "k3\u{AC}: 1\n",
                "k4\u{AE}: 1\n",
                "k5\u{200C}: 1\n",
                "k6\u{200D}: 1\n",
                "k7\u{2010}: 1\n",
                "k8\u{2027}: 1\n",
                "k9\u{2030}: 1\n",
                "k10\u{205E}: 1\n",
                "k11\u{3001}: 1\n"));
    run("no line end but LF, CR LF and CR",
        concat!("a: 1\u{B}\n",
                "b: 1\u{C}\n",
                "c: 1\u{85}\n",
                "d: 1\u{2028}\n",
                "e: 1\u{2029}\n",
                "f: 1\n",
                "g: x\n"));
    run("quotes and comments keep it",
        concat!("# a\u{A0}comment\n",
                "\"k\u{A0}\": 1    #\u{A0}and one behind a value\n",
                "given { \"n\u{A0}\": \"v\", s: \"in\u{A0}side\" }\n",
                "t: $\"{\"n\u{A0}\"}\"    //\u{A0}and another\n"));
    run("a name in braces is written as a key is",
        concat!("given { n: 1, s: \"x\", l: [1] }\n",
                "a: !{ {n\u{A0}} + 1 }\n",
                "b: !{ 1 +\u{A0}1 }\n",
                "c: $\"y{\u{A0}s}\"\n",
                "d: ~[ {l\u{A0}} ]\n",
                "ok: 3\n"));
    run("variants",
        concat!("variants\u{A0}[ @OS [ LINUX,\u{A0}BSD ] ]\n",
                "a: 1\n",
                "@\u{A0}OS.LINUX { a: 2 }\n",
                "@OS.BSD\u{A0}: @OS.LINUX { a: 3 }\n"));
    run("a column counts characters, not bytes",
        concat!("\"\u{FC} \u{20AC} \u{1F600}\": 1, z: 1\n",
                "b { \"\u{FC} \u{20AC} \u{1F600}\": 1 } c\n",
                "d: $\"\u{FC} \u{20AC} \u{1F600} {nowhere}\"\n",
                "e: !{ {\"\u{FC} \u{20AC} \u{1F600}\"} }\n",
                "f: [{ \"\u{FC} \u{20AC} \u{1F600}\": 1 }, \"\u{FC} \u{20AC} \u{1F600}\", x]\n",
                "k\u{FC} \u{20AC} \u{1F600}\u{A0}: 1\n"));
}

fn test_binding() {
    run("':' binds, a brace binds; '=' and '+=' are refused",
        concat!("a: 1\n",
                "b = 2\n",
                "c { x: 1 }\n",
                "d: { y: 2 }\n",
                "f += 1\n"));
    run("',' and the line's end separate, a blank never does",
        concat!("a: 1, b: 2\n",
                "c: 3  d: 4\n",
                "e { x: 1 } f: 2\n",
                "l: [1, 2\n",
                "    3]\n",
                "m: [1 2]\n",
                "n: true # comment\n",
                "o: 1 // comment\n"));
    run("the retired words, a binder without value",
        concat!("a: yes\n",
                "b: no\n",
                "c: nil\n",
                "d: none\n",
                "e: nihil\n",
                "f: null\n",
                "g: [null, true, false]\n",
                "h:\n",
                "i: # comment\n",
                "j { k: }\n"));
    run("a bare key: blanks inside belong to it; '+' wants quotes",
        concat!("a b c: \"abc\"\n",
                "objective-c: 1\n",
                "c++: 2\n",
                "\"c++\": 3\n",
                "k: $\"{a b c}!\"\n"));
}

fn test_paths() {
    run("a dot parts a path; a key in quotes is one key",
        concat!("caps.timeout_sec: 30\n",
                "caps.log: \"/var\"\n",
                "\"delivery.json\": 1\n",
                "a.b.c: true\n"));
    run("further members: by a path, by a second brace, mixed",
        concat!("caps { deep.x: 1 }\n",
                "caps.deep.y: 2\n",
                "caps { log: \"/var\" }\n",
                "caps { deep { z: 3 } }\n"));
    run("a member stands once",
        concat!("a: 12\n",
                "a: 13\n",
                "b.x: 1\n",
                "b.x: 2\n",
                "b { x: 3 }\n",
                "b: 4\n"));
    run("what stands above is seen from a later brace of the object",
        concat!("a { q: \"Q\" }\n",
                "a { y: $\"{q}\" }\n",
                "b.r: \"R\"\n",
                "b.s: $\"{r}\"\n"));
    run("given: a second block and a path describe further keys",
        concat!("given { r: \"R\" }\n",
                "given { s: \"S\" }\n",
                "given.t: \"T\"\n",
                "u: $\"{r}{s}{t}\"\n"));
    run("faults: no object there, a name missing, three quotes, empty",
        concat!("a: 12\n",
                "a.z: 1\n",
                "c..d: 1\n",
                ".e: 1\n",
                "f.: 1\n",
                "\"\"\"k\"\"\": 1\n",
                "\"\": 2\n",
                "ok: 3\n"));
}

fn main() {
    HwutRunner::new(std::env::args().collect(), "HWUCON parser: structure;", vec![
        ("structure", test_structure),
        ("oneline",   test_oneline),
        ("comments",  test_comments),
        ("named",   test_named),
        ("binding", test_binding),
        ("blanks", test_blanks),
        ("paths",   test_paths),
    ]).exit();
}
