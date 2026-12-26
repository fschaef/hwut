// @hwut {
//     title:      "HWUCON parser: relations"
//     choices {
//         template          { requirements: ["test_writing_support.node.hwucon_relations"] }
//         derived           { requirements: ["test_writing_support.node.hwucon_relations"] }
//         own-keys          { requirements: ["test_writing_support.node.hwucon_relations"] }
//         relations         { requirements: ["test_writing_support.node.hwucon_relations"] }
//         relation-faults   { requirements: ["test_writing_support.node.hwucon_relations"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//_____________________________________________________________________________
//
// PURPOSE: The node port of 'python/TEST/test-relations.py', choice for choice,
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

function testTemplate() {
    run("names filled in, from the enclosing object outwards",
        "root: \"/opt/gateway\"\n"
        + "caps {\n"
        + "    log:  $\"{root}/log\"\n"
        + "    deep: $\"{log}/deep\"\n"
        + "}\n"
        + "plain: \"{root} stays as written\"\n"
        + "brace: $\"{{root}} and }}\"\n"
        + "esc:   $\"\\t{root}\\n\"\n"
        + "list:  [$\"{root}/a\", \"{root}\"]\n");
    run("several lines: laid out first, then filled in",
        "two: \"x\\ny\"\n"
        + "doc: $\"\"\"\n"
        + "    head {two}\n"
        + "      tail {{ok}}\n"
        + "    \"\"\"\n");
    run("faults: each at its place",
        "port: 8080\n"
        + "a: $\"{a}\"\n"
        + "b: $\"{nowhere}\"\n"
        + "c: $\"port {port}\"\n"
        + "d: $\"lone } brace\"\n"
        + "e: $\"{ root }\"\n"
        + "f: $\"{open\"\n"
        + "g: $\"{}\"\n"
        + "h: $\"{-}\"\n"
        + "$\"k\": 1\n"
        + "later: \"L\"\n"
        + "i: $\"{caps}\"\n"
        + "caps { x: 1 }\n"
        + "j: $\"{caps}\"\n");
}

function testDerived() {
    run("computed from keys above",
        "vga_base:  0x4000_1000\n"
        + "adr_hsync: !{ {vga_base} + 0x10 }\n"
        + "adr_vsync: !{ {vga_base} + 0x14 }\n"
        + "stride:    !{ {vga_base} + 4 * (2 + 1) }\n"
        + "seconds:   !{ 5 * 60 * 60 }\n"
        + "negative:  !{ -(1 + 2) * - 0rIII }\n"
        + "pattern:   !{ 0xFFFF_FFFF_FFFF_FFFF + 2 }\n"
        + "list:      [!{ 1 + 1 }, !{ {adr_vsync} - {adr_hsync} }]\n");
    run("over several lines: a line end is a blank",
        "base: 0x4000_0000\n"
        + "adr:  !{\n"
        + "          {base}\n"
        + "        + 4 * ( 2\n"
        + "              + 1 ) }\n"
        + "next: !{ {\"adr\"} + 1 }, last: 1\n");
    run("the ends of 64-bit signed: reached, and left",
        "max:  9223372036854775807\n"
        + "a: !{ {max} }\n"
        + "b: !{ {max} + 1 }\n"
        + "c: !{ - {max} - 1 }\n"
        + "d: !{ - {max} - 2 }\n"
        + "e: !{ {max} * 2 }\n"
        + "f: !{ - 0x8000_0000_0000_0000 }\n");
    run("faults: each at its place",
        "text: \"x\"\n"
        + "flag: true\n"
        + "a: !{ 10 / 2 }\n"
        + "b: !{ 1.5 + 1 }\n"
        + "c: !{ {text} + 1 }\n"
        + "d: !{ {flag} + 1 }\n"
        + "e: !{ {nowhere} }\n"
        + "f: !{}\n"
        + "g: !{ 1 + }\n"
        + "h: !{ (1 + 2 }\n"
        + "i: !{ 1 2 }\n"
        + "j: !{ 0x }\n"
        + "k: !\"1 + 1\"\n"
        + "l: !{ 1 + 1\n"
        + "l: 1\n");
}

function testOwnkeys() {
    run("named below; no entry of the object",
        "given {\n"
        + "    root: \"/opt/rig\"\n"
        + "    base: 0x4000_0000\n"
        + "    log:  $\"{root}/log\"\n"
        + "}\n"
        + "title: $\"{root} probe\"\n"
        + "hsync: !{ {base} + 0x10 }\n"
        + "caps { deep: $\"{log}/deep\" }\n");
    run("an entry of the object stands before its given key",
        "given { x: \"given\" }\n"
        + "x: \"entry\"\n"
        + "y: $\"{x}\"\n");
    run("seen from inside the object only; stated above only",
        "a: $\"{later}\"\n"
        + "given { later: \"now\" }\n"
        + "inner { given { own: \"mine\" } }\n"
        + "b: $\"{own}\"\n");
    run("no braces: a fault; a second block describes further keys",
        "given: 5\n"
        + "given { a: \"1\" }\n"
        + "given { b: \"2\" }\n"
        + "c: $\"{a}\"\n"
        + "d: $\"{b}\"\n");
}

const RELATION_TEXT =
    "variants [ @OS [ WINDOWS, LINUX, BSD, MACOS ] ]\n" +
    "base:  [\"-Wall\"]\n" +
    "extra: [\"-g\", \"-O0\"]\n" +
    "all:   ~[ {base}, \"-O2\", {extra} ]\n" +
    "none:  ~[]\n" +
    "tool {\n" +
    "    flags: ~[ {base}, \"-c\" ]\n" +
    "    exe:   \"hwut\"\n" +
    "    @OS.WINDOWS { flags: ~[ {flags}, \"/utf-8\" ], exe: $\"{exe}.exe\" }\n" +
    "    license: \"free\"\n" +
    "    shell:   \"sh\"\n" +
    "    retries: 1\n" +
    "    port:    !{ {retries} * 2 }\n" +
    "    @OS.BSD   { shell: \"csh\", retries: 3, port: !{ {port} + 1 } }\n" +
    "    @OS.LINUX : @OS.BSD { }\n" +
    "    @OS.MACOS : @OS.LINUX { license: \"commercial\" }\n" +
    "}\n" +
    "env { PATH: \"/bin\" }\n" +
    "@OS.WINDOWS { env { PATH: $\"{PATH};C:/rig\" } }\n";

const RELATION_FAULT_TEXT =
    "variants [ @OS [ WINDOWS, LINUX, BSD, MACOS, SOLARIS ], @CPU [ ARM ] ]\n" +
    "n: 3\n" +
    "a: ~[ {n} ]\n" +
    "b: ~[ {nowhere} ]\n" +
    "c: ~[ \"x\" \"y\" ]\n" +
    "d: ~[ {d} ]\n" +
    "t { k: 1\n" +
    "    @OS.LINUX : @OS.BSD { k: 2 }\n" +
    "    @OS.BSD { k: 3 }\n" +
    "    @OS.WINDOWS : @CPU.ARM { k: 4 }\n" +
    "    @OS.MACOS : { k: 5 }\n" +
    "    @OS.SOLARIS { k: $\"{k}\", j: $\"{j}\" }\n" +
    "    j: \"late\" }\n";

/* RETURN: string, the names sorted, ', ' between them; 'none' for none. */
const joined = (nameSet, none) => [...nameSet].sort().join(', ') || none;

/* RETURN: undefined. As 'run', 'text' read for the variants 'variant_set' and
 *         what else 'reading' names. */
function runFor(label, text, variant_set, reading = {}) {
    run(label + joined(variant_set, 'no variant'), text, 0, 0, { variant_set, ...reading });
}

function testRelations() {
    for (const nameSet of [[], ['OS.WINDOWS'], ['OS.BSD'], ['OS.LINUX'], ['OS.MACOS']])
        runFor('read for ', RELATION_TEXT, nameSet);
}

function testRelationFaults() {
    for (const nameSet of [[], ['OS.LINUX'], ['OS.WINDOWS'], ['OS.SOLARIS']])
        runFor('faults, read for ', RELATION_FAULT_TEXT, nameSet);
}


new HwutRunner({
    argv:       process.argv.slice(1),
    title:      'HWUCON parser: relations;',
    choice_map: {
        'template':          testTemplate,
        'derived':           testDerived,
        'own-keys':          testOwnkeys,
        'relations':         testRelations,
        'relation-faults':   testRelationFaults,
    },
}).run();
