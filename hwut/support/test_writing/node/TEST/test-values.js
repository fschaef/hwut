// @hwut {
//     title:      "HWUCON parser: values"
//     choices {
//         scalars     { requirements: ["test_writing_support.node.hwucon_values"] }
//         numbers     { requirements: ["test_writing_support.node.hwucon_values"] }
//         range       { requirements: ["test_writing_support.node.hwucon_values"] }
//         quoting     { requirements: ["test_writing_support.node.hwucon_values"] }
//         escapes     { requirements: ["test_writing_support.node.hwucon_values"] }
//         triple      { requirements: ["test_writing_support.node.hwucon_values"] }
//         operators   { requirements: ["test_writing_support.node.hwucon_values"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//_____________________________________________________________________________
//
// PURPOSE: The node port of 'python/TEST/test-values.py', choice for choice,
//          held against its GOOD files by '.link'.
//_____________________________________________________________________________
'use strict';
const path = require('path');
const vm   = require('vm');
const { HwutRunner } = require(path.join(__dirname, '..', 'hwut_runner.js'));
const { parse, givens, symbolTable, SourceLine, ListNode, ObjectNode, asUnsigned64 } = require(path.join(__dirname, '..', 'hwucon.js'));
const { DeterministicStream } = require(path.join(__dirname, '..', 'deterministic_random.js'));

const say    = text => console.log(text);

const banner = label => say(`\n--- ${label} ---`);

/* RETURN: array of SourceLine, 'text' split at '\n', offsets applied uniformly. */
function lines(text, lineOffset = 0, columnOffset = 0) {
    return text.split('\n').map((line, i) => new SourceLine(line, i + 1 + lineOffset, columnOffset));
}

/* RETURN: undefined. Prints the annotated tree, positions included. */
function show(node, indent = 0) {
    const pad = '    '.repeat(indent);
    if (node instanceof ObjectNode) {
        say(`${pad}{ at ${node.position}`);
        for (const entry of node.entry_list) {
            say(`${pad}  key '${entry.key}' at ${entry.key_position} ->`);
            show(entry.node, indent + 1);
        }
        say(`${pad}}`);
    } else if (node instanceof ListNode) {
        say(`${pad}[ at ${node.position}`);
        for (const item of node.item_list) show(item, indent + 1);
        say(`${pad}]`);
    } else {
        say(`${pad}${node.repr()} (${node.py_type}) at ${node.position}`);
    }
}

/* RETURN: undefined. Parses 'text' -- for 'reading' -- and prints tree and
 *         faults. */
function run(label, text, lineOffset = 0, columnOffset = 0, reading = {}) {
    banner(label);
    const [document, faultList] = parse(lines(text, lineOffset, columnOffset), 'f.hocon', reading);
    show(document);
    for (const fault of faultList) say(`FAULT ${fault}`);
}

function testScalars() {
    run("scalars",
        "a: bare\n"
        + "b: \"quoted \\\"x\\\" and \\n\"\n"
        + "c: 42\n"
        + "d: -3.14\n"
        + "e: 1e-6\n"
        + "f: true\n"
        + "g: no\n"
        + "h: make %.exe\n"
        + "i: \"colon-bound\"\n"
        + "j: null\n"
        + "k: nihil\nm: True\nn: NULL\n"
        + "l: \n");
}

function testNumbers() {
    run("decimal, with sign and exponent",
        "a: 42\n"
        + "b: -0.12\n"
        + "c: +7e212\n"
        + "d: 6.02e23\n"
        + "e: .5\n");
    run("the visual helper enters no value",
        "a: 1_000\n"
        + "b: 7_000.5_5\n");
    run("hexadecimal, binary, octal",
        "a: 0xDEAD_BEEF\n"
        + "b: 0b0111_11_01\n"
        + "c: 0o3124\n"
        + "d: 0XFF\n"
        + "e: -0b1010\n");
    run("roman",
        "a: 0rIV\n"
        + "b: 0rMCMLXXXIV\n"
        + "c: -0rX\nd: 0rMMMCMXCIX\n");
    run("a sign standing apart from its digits",
        "a: - 0.12\n"
        + "b: + 7\n"
        + "c: - 0xFF\n"
        + "d: - -1.5e3\n");
    run("what spells no number is a string, and carries quotes",
        "a: 1.2.3\n"
        + "b: 0x\n"
        + "c: 0b012\n"
        + "d: 1__0\n"
        + "e: 0rIIII\n"
        + "f: 0rVX\ng: 0rMMMM\n");
    run("no arithmetic: this language computes nothing",
        "a: 5 - 1\n");
}

function testQuoting() {
    run("quoted: blanks, comment markers and binders are content",
        "a: \"make %.exe\"\n"
        + "b: \"not # a comment\"\n"
        + "c: \"x = y\"\n"
        + "d: \"yes\"\n");
    run("unquoted: refused, and shown in the quotes it wants",
        "a: make\n"
        + "b: strip.pype\n"
        + "c: [one, two]\n"
        + "d: 1\n");
}

function testTriple() {
    run("several lines: indentation and blank ends go",
        "doc: \"\"\"\n"
        + "    First line.\n"
        + "\n"
        + "      indented more\n"
        + "    last line\n"
        + "    \"\"\"\n"
        + "after: 1\n");
    run("on one line; beside another entry; in a list",
        "a: \"\"\"one line\"\"\", b: 2\n"
        + "c: [\"\"\"x\"\"\", \"y\"]\n");
    run("as written: a quote, a backslash-n, a comment marker",
        "a: \"\"\"says \"no\" \\n # not a comment\"\"\"\n");
    run("never closed: a fault, at its beginning",
        "a: 1\n"
        + "b: \"\"\"open\n"
        + "c: 2\n");
}

function testRange() {
    run("decimal: the ends of 64-bit signed, and one beyond each",
        "a: 9223372036854775807\n"
        + "b: -9223372036854775808\n"
        + "c: - 9223372036854775808\n"
        + "d: 9223372036854775808\n"
        + "e: -9223372036854775809\n");
    run("hexadecimal, binary, octal: a 64-bit pattern, two's complement",
        "a: 0xFFFF_FFFF_FFFF_FFFF\n"
        + "b: 0x8000_0000_0000_0000\n"
        + "c: 0x7FFF_FFFF_FFFF_FFFF\n"
        + "d: - 0xFFFF_FFFF_FFFF_FFFF\n"
        + "e: 0b1111111111111111111111111111111111111111111111111111111111111111\n"
        + "f: 0o1777777777777777777777\n"
        + "g: 0x1_0000_0000_0000_0000\n"
        + "h: 0o2000000000000000000000\n"
        + "i: -0x8000_0000_0000_0000\n");
    run("float: beyond a double is a fault, never inf",
        "a: 1.7976931348623157e308\n"
        + "b: 1e999\n"
        + "c: -1e999\n"
        + "d: 1e-999\n");
    banner("the unsigned reading");
    const [document] = parse(lines("a: -1\n"
                                  + "b: 0x8000_0000_0000_0000\n"
                                  + "c: 42\n"
                                  + "d: 0\n"
                                  + "e: 9223372036854775807\n"
                                  + "f: 1.5\n"
                                  + "g: true\n"
                                  + "h: \"7\"\n"), 'f.hocon');
    for (const entry of document.entry_list) {
        const u = asUnsigned64(entry.node);
        say(`    ${entry.key}  ${entry.node.repr()} -> ${u === null ? 'None' : u}`);
    }
}

function testEscapes() {
    run("the four escapes",
        "a: \"tab\\there\"\n"
        + "b: \"line\\nbreak\"\n"
        + "c: \"say \\\"so\\\"\"\n"
        + "d: \"back\\\\slash\"\n"
        + "e: \"C:\\\\temp\"\n");
    run("no escape: a fault at the backslash, the string refused",
        "a: \"C:\\data\"\n"
        + "b: \"x\\qy\"\n"
        + "c: \"\\u00e9\"\n"
        + "d: \"two \\a and \\b\"\n"
        + "e: \"survives\"\n");
    run("in a key",
        "\"a\\qb\": 1\n"
        + "c: 2\n");
}

function testOperators() {
    run("operator signs are no key",
        "a: 5 - 1\n"
        + "b: 5 - = 1\n"
        + "c: 2 * 3\n"
        + "+: 1\n"
        + "--: 1\n"
        + "d: 4\n");
    run("a delimiter where a key stands",
        ": 1\n"
        + "= 2\n"
        + "e: 5\n");
    run("a key may hold such signs among others",
        "a-b: 1\n"
        + "\"x+\": 2\n"
        + "\"-\": 3\n");
}


new HwutRunner({
    argv:       process.argv.slice(1),
    title:      'HWUCON parser: values;',
    choice_map: {
        'scalars':     testScalars,
        'numbers':     testNumbers,
        'range':       testRange,
        'quoting':     testQuoting,
        'escapes':     testEscapes,
        'triple':      testTriple,
        'operators':   testOperators,
    },
}).run();
