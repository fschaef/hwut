// @hwut {
//     title:      "HWUCON parser: access"
//     choices {
//         positions       { requirements: ["test_writing_support.node.hwucon_access"] }
//         symbol-tables   { requirements: ["test_writing_support.node.hwucon_access"] }
//         sources         { requirements: ["test_writing_support.node.hwucon_access"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//_____________________________________________________________________________
//
// PURPOSE: The node port of 'python/TEST/test-access.py', choice for choice,
//          held against its GOOD files by '.link'.
//_____________________________________________________________________________
'use strict';
const fs   = require('fs');
const os   = require('os');
const path = require('path');
const vm   = require('vm');
const { HwutRunner } = require(path.join(__dirname, '..', 'hwut_runner.js'));
const { parse, givens, symbolTable, ListNode, ObjectNode, asUnsigned64 } = require(path.join(__dirname, '..', 'hwucon.js'));
const { DeterministicStream } = require(path.join(__dirname, '..', 'deterministic_random.js'));

const say    = text => console.log(text);

const banner = label => say(`\n--- ${label} ---`);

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
function run(label, text, reading = {}) {
    banner(label);
    const [document, faultList] = parse(text, 'f.hocon', reading);
    show(document);
    for (const fault of faultList) say(`FAULT ${fault}`);
}

function testPositions() {
    const text = "hwut {\n"
               + "    title: \"T\"\n"
               + "}";
    run("plain: as its own file", text);
}

const SHARED_TEXT =
    "variants [ @OS [ WINDOWS, LINUX ] ]\n" +
    "given { root: \"/opt/rig\"\n" +
    "        base: 0x4000_0000\n" +
    "        @OS.WINDOWS { root: \"C:/rig\" } }\n" +
    "title: \"shared\"\n";

const USING_TEXT =
    "log:   $\"{root}/log\"\n" +
    "hsync: !{ {base} + 0x10 }\n" +
    "run:   $\"{test} {choice}\"\n" +
    "given { base: 7 }\n" +
    "own:   !{ {base} }\n" +
    "shell: \"sh\"\n" +
    "@OS.WINDOWS { shell: \"pwsh\" }\n" +
    "lost:  $\"{nowhere}\"\n";

/* RETURN: string, the names sorted, ', ' between them; 'none' for none. */
const joined = (nameSet, none) => [...nameSet].sort().join(', ') || none;

/* RETURN: undefined. As 'run', 'text' read for the variants 'variant_set' and
 *         what else 'reading' names. */
function runFor(label, text, variant_set, reading = {}) {
    run(label + joined(variant_set, 'no variant'), text, { variant_set, ...reading });
}

function testSymbolTables() {
    run('the shared text', SHARED_TEXT);
    for (const variant_set of [[], ['OS.WINDOWS']]) {
        const table = givens(parse(SHARED_TEXT, 'shared.conf', { variant_set })[0]);
        banner(`its givens, read for ${joined(variant_set, 'no variant')}`);
        show(table);
        say(`variants declared: ${table.variants.join(', ')}`);
        runFor('handed in, with {test, choice}, read for ', USING_TEXT, variant_set,
               { given: [table, symbolTable({ test: 'test-a.py', choice: 'fast' })] });
    }
    run('nothing handed in', USING_TEXT);
    banner('a text without givens');
    say(givens(parse('a: 1\n', 'f.hocon')[0]) === null ? 'None' : 'a table');
}


const SOURCE_TEXT = 'name: "probe"\n'
                  + 'city: "K\u00f6ln \u{1F600}"\n'
                  + 'port = 7\n'
                  + 'last: [1, 2]\n';

/* RETURN: string, what reading 'source' gives: the tree and the faults, as
 *         'run' prints them. */
function shown(source) {
    const line_list = [];
    const out       = console.log;
    console.log = text => line_list.push(`${text}\n`);
    try {
        const [document, faultList] = parse(source, 'f.hocon');
        show(document);
        for (const fault of faultList) console.log(`FAULT ${fault}`);
    } finally { console.log = out; }
    return line_list.join('');
}

/* RETURN: Buffer, 'text' as UTF-16 of the byte order 'big_f' says, behind
 *         its mark. */
function utf16(text, big_f) {
    const data = Buffer.from(`\uFEFF${text}`, 'utf16le');
    return big_f ? data.swap16() : data;
}

/* RETURN: undefined. One text in eighteen forms reads alike; bytes that are
 *         no text are one fault. NODE HAS NO STREAM FOR 'parse': "a stream"
 *         is what 'fs.readFileSync' gives of a file, the bytes. */
function testSources() {
    banner('the text, lines ended by LF, a string');
    const first = shown(SOURCE_TEXT);
    process.stdout.write(first);
    banner('the same text in every form');
    for (const [endName, end] of [['LF', '\n'], ['CR LF', '\r\n'], ['CR', '\r']]) {
        const text = SOURCE_TEXT.replaceAll('\n', end);
        const file = path.join(os.tmpdir(), `hwucon-sources-${process.pid}.tmp`);
        fs.writeFileSync(file, text);
        const formList = [['a string',        text],
                          ['UTF-8',           Buffer.from(text, 'utf8')],
                          ['UTF-8 with mark', Buffer.concat([Buffer.from([0xEF, 0xBB, 0xBF]), Buffer.from(text, 'utf8')])],
                          ['UTF-16 LE',       utf16(text, false)],
                          ['UTF-16 BE',       utf16(text, true)],
                          ['a stream',        fs.readFileSync(file)]];
        fs.unlinkSync(file);
        for (const [formName, source] of formList) {
            const answer = shown(source);
            say(`${endName.padEnd(6)} ${formName.padEnd(16)} ${answer === first ? 'as the first' : 'DIFFERS:\n' + answer}`);
        }
    }
    banner('bytes that are no text');
    for (const data of [Buffer.from('a: 1\nb: "\xff"\n', 'latin1'),
                        Buffer.concat([utf16('a: 1\nb', false), Buffer.from([0x00, 0xD8]), Buffer.from('c', 'utf16le')])]) {
        const [document, faultList] = parse(data, 'f.hocon');
        for (const fault of faultList) say(`FAULT ${fault}`);
        say(`entries: ${document.entry_list.length}`);
    }
}

new HwutRunner({
    argv:       process.argv.slice(1),
    title:      'HWUCON parser: access;',
    choice_map: {
        'positions':       testPositions,
        'symbol-tables':   testSymbolTables,
        'sources':         testSources,
    },
}).run();
