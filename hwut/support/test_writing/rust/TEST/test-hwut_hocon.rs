// @hwut {
//     title:      "HOCON parser: subset (A), annotated tree"
//     build      { framework: "make", target: "%.exe" }
//     choices {
//         comments  { features: ["test_writing_support.rust.hocon"] }
//         own-keys  { features: ["test_writing_support.rust.hocon"] }
//         named     { features: ["test_writing_support.rust.hocon"] }
//         binding   { features: ["test_writing_support.rust.hocon"] }
//         paths     { features: ["test_writing_support.rust.hocon"] }
//         derived   { features: ["test_writing_support.rust.hocon"] }
//         escapes   { features: ["test_writing_support.rust.hocon"] }
//         operators { features: ["test_writing_support.rust.hocon"] }
//         range     { features: ["test_writing_support.rust.hocon"] }
//         template  { features: ["test_writing_support.rust.hocon"] }
//         faults    { features: ["test_writing_support.rust.hocon"] }
//         fuzz      { features: ["test_writing_support.rust.hocon"] }
//         numbers   { features: ["test_writing_support.rust.hocon"] }
//         oneline   { features: ["test_writing_support.rust.hocon"] }
//         positions { features: ["test_writing_support.rust.hocon"] }
//         quoting   { features: ["test_writing_support.rust.hocon"] }
//         refused   { features: ["test_writing_support.rust.hocon"] }
//         scalars   { features: ["test_writing_support.rust.hocon"] }
//         structure { features: ["test_writing_support.rust.hocon"] }
//         triple    { features: ["test_writing_support.rust.hocon"] }
//         unclosed  { features: ["test_writing_support.rust.hocon"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//______________________________________________________________________________
//
// PURPOSE: The Rust port of 'python/TEST/test-hwut_hocon.py', choice for
//          choice, held against its GOOD files by '.link'. The fuzz draws
//          the deterministic stream exactly as Python draws it; a parse is
//          bounded by running it in a thread of its own.
//______________________________________________________________________________
use std::sync::mpsc;
use std::time::Duration;

use hwut::deterministic_random::DeterministicStream;
use hwut::hwut_hocon::{parse, Node, SourceLine};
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
                "k: nihil\n",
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
                "c: -0rX\n"));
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
                "f: 0rVX\n"));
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

fn test_refused() {
    run("refused, each by name",
        concat!("include \"other.conf\"\n",
                "\"include\": \"a.conf\"\n",
                "a: ${outside.value}\n",
                "b += appended\n",
                "d: survives\n"));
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
//  WHAT A TYPO IS MADE OF: the characters HOCON gives meaning to, a few that
//  it refuses by name, and some ordinary ones.
const FUZZ_ALPHABET: [&str; 26] = ["{", "}", "[", "]", "\"", ",", "=", ":", "#", "/", "\\", "$", " ", "\n", "\t",
                                   "-", "+", ".", "e", "E", "0", "a", "\"\"\"", "${", "//", "+="];
const FUZZ_INPUT_N: usize = 3000;
const FUZZ_BOUND_S: f64 = 0.5;                // one parse takes well under a millisecond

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
            let result = std::panic::catch_unwind(|| parse(&lines(&given, 0, 0), "f.hocon").1.len());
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

fn test_positions() {
    let text = "hwut {\n    title: \"T\"\n}";
    run("plain: as its own file", text);
    run_at("offset: same text, region begins at line 40, 3 columns stripped", text, 39, 3);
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
                "adr_hsync: !\"{vga_base} + 0x10\"\n",
                "adr_vsync: !\"{vga_base} + 0x14\"\n",
                "stride:    !\"{vga_base} + 4 * (2 + 1)\"\n",
                "seconds:   !\"5 * 60 * 60\"\n",
                "negative:  !\"-(1 + 2) * - 0rIII\"\n",
                "pattern:   !\"0xFFFF_FFFF_FFFF_FFFF + 2\"\n",
                "list:      [!\"1 + 1\", !\"{adr_vsync} - {adr_hsync}\"]\n"));
    run("the ends of 64-bit signed: reached, and left",
        concat!("max:  9223372036854775807\n",
                "a: !\"{max}\"\n",
                "b: !\"{max} + 1\"\n",
                "c: !\"- {max} - 1\"\n",
                "d: !\"- {max} - 2\"\n",
                "e: !\"{max} * 2\"\n",
                "f: !\"- 0x8000_0000_0000_0000\"\n"));
    run("faults: each at its place",
        concat!("text: \"x\"\n",
                "flag: true\n",
                "a: !\"10 / 2\"\n",
                "b: !\"1.5 + 1\"\n",
                "c: !\"{text} + 1\"\n",
                "d: !\"{flag} + 1\"\n",
                "e: !\"{nowhere}\"\n",
                "f: !\"\"\n",
                "g: !\"1 +\"\n",
                "h: !\"(1 + 2\"\n",
                "i: !\"1 2\"\n",
                "j: !\"0x\"\n",
                "k: !\"1 + 1\n",
                "l: 1\n"));
}


fn test_ownkeys() {
    run("named below; no entry of the object",
        concat!("private {\n",
                "    root: \"/opt/rig\"\n",
                "    base: 0x4000_0000\n",
                "    log:  $\"{root}/log\"\n",
                "}\n",
                "title: $\"{root} probe\"\n",
                "hsync: !\"{base} + 0x10\"\n",
                "caps { deep: $\"{log}/deep\" }\n"));
    run("an entry of the object stands before its private key",
        concat!("private { x: \"private\" }\n",
                "x: \"entry\"\n",
                "y: $\"{x}\"\n"));
    run("seen from inside the object only; stated above only",
        concat!("a: $\"{later}\"\n",
                "private { later: \"now\" }\n",
                "inner { private { own: \"mine\" } }\n",
                "b: $\"{own}\"\n"));
    run("no braces: a fault; a second block describes further keys",
        concat!("private: 5\n",
                "private { a: \"1\" }\n",
                "private { b: \"2\" }\n",
                "c: $\"{a}\"\n",
                "d: $\"{b}\"\n"));
}

fn test_named() {
    run("in quotes: template, text of several lines, expression",
        concat!("\"shop.sh report\": \"red\"\n",
                "\"base addr\": 0x20\n",
                "base: 0x10\n",
                "a: $\"{\"shop.sh report\"} failed\"\n",
                "b: !\"{\"base addr\"} + {base}\"\n",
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
                "b: !\"{caps.deep.n} * 2\"\n",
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
                "h: !\"{\"k\"} + 1\"\n",
                "i: $\"{\"k}\"\n",
                "j: !\"{\"k} + 1\"\n"));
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
    run("private: a second block and a path describe further keys",
        concat!("private { r: \"R\" }\n",
                "private { s: \"S\" }\n",
                "private.t: \"T\"\n",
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
    HwutRunner::new(std::env::args().collect(), "HOCON parser: subset (A), annotated tree;", vec![
        ("scalars",   test_scalars),
        ("numbers",   test_numbers),
        ("quoting",   test_quoting),
        ("structure", test_structure),
        ("oneline",   test_oneline),
        ("comments",  test_comments),
        ("refused",   test_refused),
        ("triple",    test_triple),
        ("unclosed",  test_unclosed),
        ("fuzz",      test_fuzz),
        ("faults",    test_faults),
        ("positions", test_positions),
        ("range",    test_range),
        ("escapes",  test_escapes),
        ("operators",test_operators),
        ("template", test_template),
        ("derived",  test_derived),
        ("own-keys", test_ownkeys),
        ("named",   test_named),
        ("binding", test_binding),
        ("paths",   test_paths),
    ]).exit();
}
