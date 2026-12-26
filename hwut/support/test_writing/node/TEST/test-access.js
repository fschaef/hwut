// @hwut {
//     title:      "HWUCON parser: access"
//     choices {
//         positions       { requirements: ["test_writing_support.node.hwucon_access"] }
//         symbol-tables   { requirements: ["test_writing_support.node.hwucon_access"] }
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

function testPositions() {
    const text = "hwut {\n"
               + "    title: \"T\"\n"
               + "}";
    run("plain: as its own file", text);
    run("offset: same text, region begins at line 40, 3 columns stripped", text, 39, 3);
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
    run(label + joined(variant_set, 'no variant'), text, 0, 0, { variant_set, ...reading });
}

function testSymbolTables() {
    run('the shared text', SHARED_TEXT);
    for (const variant_set of [[], ['OS.WINDOWS']]) {
        const table = givens(parse(lines(SHARED_TEXT), 'shared.conf', { variant_set })[0]);
        banner(`its givens, read for ${joined(variant_set, 'no variant')}`);
        show(table);
        say(`variants declared: ${table.variants.join(', ')}`);
        runFor('handed in, with {test, choice}, read for ', USING_TEXT, variant_set,
               { given: [table, symbolTable({ test: 'test-a.py', choice: 'fast' })] });
    }
    run('nothing handed in', USING_TEXT);
    banner('a text without givens');
    say(givens(parse(lines('a: 1\n'), 'f.hocon')[0]) === null ? 'None' : 'a table');
}


new HwutRunner({
    argv:       process.argv.slice(1),
    title:      'HWUCON parser: access;',
    choice_map: {
        'positions':       testPositions,
        'symbol-tables':   testSymbolTables,
    },
}).run();
