// @hwut {
//     title:      "HWUCON parser: faults"
//     build      { framework: "make", target: "%.exe" }
//     choices {
//         faults    { requirements: ["test_writing_support.rust.hwucon_faults"] }
//         fuzz      { requirements: ["test_writing_support.rust.hwucon_faults"] }
//         room      { requirements: ["test_writing_support.rust.hwucon_faults"] }
//         refused   { requirements: ["test_writing_support.rust.hwucon_faults"] }
//         unclosed  { requirements: ["test_writing_support.rust.hwucon_faults"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//______________________________________________________________________________
//
// PURPOSE: The Rust port of 'python/TEST/test-faults.py', choice for
//          choice, held against its GOOD files by '.link'. The fuzz draws
//          the deterministic stream exactly as Python draws it; a parse is
//          bounded by running it in a thread of its own.
//______________________________________________________________________________
use std::sync::mpsc;
use std::time::Duration;

use hwut::deterministic_random::DeterministicStream;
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

fn test_refused() {
    run("refused, each by name",
        concat!("include \"other.conf\"\n",
                "\"include\": \"a.conf\"\n",
                "a: ${outside.value}\n",
                "b += appended\n",
                "d: survives\n"));
}

fn test_faults() {
    run("faults accumulate",
        concat!("a: 1\n",
                "a: 2\n",
                "b: \"unterminated\n",
                "}\n",
                "c {\n",
                "    d: 3\n"));
    run("a fault inside an object on one line: one fault each",
        concat!("a { c++: 1 }\n",
                "b { c = 1 }\n",
                "d { e: 1 f: 2 }\n",
                "g { h: ${x} }\n",
                "i { j { k: 1 x } }\n",
                "l: [1, ${y}, 2]\n",
                "m: 1 }\n",
                "n: 2\n"));
    run("one mistake, one fault: an unquoted string is one",
        concat!("a: xx 1\n",
                "b: [1 zz, 2]\n",
                "c: [k: 1]\n",
                "d: =1\n",
                "e:1\n",
                "f: [1, 2]\n",
                "g: yes please\n",
                "h: 99999999999999999999 x\n",
                "i: [xx yy, 2]\n",
                "j: 3\n"));
}

fn test_unclosed() {
    run("a list closed by the object's brace",
        concat!("\"@hwut\" { title: \"B\", choices: [ }\n",
                "after: 1\n"));
    run("a stray character in a list",
        "a: [1, ; 2]\n");
}

const FUZZ_SEED_TUPLE: [&str; 2] = [
    concat!("\"@hwut\" {\n",
            "    title:    \"T\"\n",
            "    choices:  [\"a\", \"b\"]\n",
            "    tolerance { eq_pattern: [\"x.*\"] }\n",
            "    n:        -1.5e3\n",
            "    f:        true\n",
            "}\n"),
    concat!("hwut {\n",
            "    target     { clean: \"./c.sh\" }\n",
            "    dependency { \"a.py\": [\"b.py one\"] }\n",
            "    ignore:     [\"x\"]   // comment\n",
            "    # comment\n",
            "}\n"),
];
//  WHAT A TYPO IS MADE OF: the characters HWUCON gives meaning to, a few that
//  it refuses by name, and some ordinary ones.
const FUZZ_ALPHABET: [&str; 26] = ["{", "}", "[", "]", "\"", ",", "=", ":", "#", "/", "\\", "$", " ", "\n", "\t",
                                   "-", "+", ".", "e", "E", "0", "a", "\"\"\"", "${", "//", "+="];
const FUZZ_INPUT_N: usize = 3000;
const FUZZ_BOUND_S: f64 = 60.0;               // no parse comes near it: it only ends one that never would

/// RETURN: String, 'text' edited by one to four random insertions, deletions
///         and duplications of a short stretch -- drawn as Python draws them.
fn mutated(stream: &mut DeterministicStream, text: &str) -> String {
    let mut text: Vec<char> = text.chars().collect();
    for _ in 0..stream.next_int(1, 4) {
        let i = stream.next_int(0, text.len() as i64) as usize;
        match stream.next_int(0, 2) {
            0 => {
                let insert: Vec<char> = stream.select(&FUZZ_ALPHABET).chars().collect();
                text.splice(i..i, insert);
            }
            1 => { if i < text.len() { text.remove(i); } }
            _ => {
                let j = stream.next_int(0, text.len() as i64) as usize;
                let piece: Vec<char> = text[j.min(text.len())..(j + 5).min(text.len())].to_vec();
                text.splice(i..i, piece);
            }
        }
    }
    text.into_iter().collect()
}

fn test_fuzz() {
    let mut stream = DeterministicStream::new(4711);
    let mut tally: [(&str, usize); 4] = [("clean", 0), ("with faults", 0), ("hang", 0), ("exception", 0)];
    let mut example: Vec<(&str, String)> = Vec::new();
    //  A PANIC IS PYTHON'S EXCEPTION: counted, its text kept, not printed.
    std::panic::set_hook(Box::new(|_| {}));
    for _ in 0..FUZZ_INPUT_N {
        let seed = *stream.select(&FUZZ_SEED_TUPLE);
        let text = mutated(&mut stream, seed);
        let (sender, receiver) = mpsc::channel();
        let given = text.clone();
        std::thread::spawn(move || {
            let result = std::panic::catch_unwind(|| parse(&given, "f.hocon", None).1.len());
            let _ = sender.send(result.map_err(|e| e.downcast_ref::<String>().cloned()
                                                    .or_else(|| e.downcast_ref::<&str>().map(|s| s.to_string()))
                                                    .unwrap_or_default()));
        });
        match receiver.recv_timeout(Duration::from_secs_f64(FUZZ_BOUND_S)) {
            Ok(Ok(fault_n)) => tally[if fault_n > 0 { 1 } else { 0 }].1 += 1,
            Ok(Err(message)) => {
                tally[3].1 += 1;
                if !example.iter().any(|(k, _)| *k == "exception") {
                    example.push(("exception", format!("panic: {}\n{}", message, text)));
                }
            }
            Err(_) => {                                  // the thread runs on, abandoned
                tally[2].1 += 1;
                if !example.iter().any(|(k, _)| *k == "hang") { example.push(("hang", text)); }
            }
        }
    }
    let _ = std::panic::take_hook();
    banner(&format!("{} mutated headers", FUZZ_INPUT_N));
    for (key, n) in tally { println!("    {:<12} {}", key, n); }
    for (key, text) in example { println!("FIRST {}:\n{}", key.to_uppercase(), text); }
}

/// RETURN: nothing; the room for faults is the caller's to give: with none
///         given every fault is collected; with N the reading stops at the
///         N-th, and there is no document.
fn test_room() {
    let text = concat!("a: 1\n", "b = 2\n", "c: yes\n", "d: [1, ${x}]\n", "e: 5\n");
    for room in [0, 1, 2, 3, 9] {
        banner(&if room == 0 { "room for every fault".to_string() } else { format!("room for {}", room) });
        let mut reading = hwut::hwucon::Reading { fault_max: room, ..Default::default() };
        let (document, fault_list) = parse(text, "f.hocon", Some(&mut reading));
        for fault in fault_list { println!("FAULT {}", fault); }
        println!("entries: {}", document.entry_list.len());
    }
}

fn main() {
    HwutRunner::new(std::env::args().collect(), "HWUCON parser: faults;", vec![
        ("refused",   test_refused),
        ("unclosed",  test_unclosed),
        ("fuzz",      test_fuzz),
        ("faults",    test_faults),
        ("room",      test_room),
    ]).exit();
}
