// @hwut {
//     title:      "HWUCON parser: variants"
//     choices {
//         "variants"       { requirements: ["test_writing_support.node.hwucon_variants"] }
//         variant-faults   { requirements: ["test_writing_support.node.hwucon_variants"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//_____________________________________________________________________________
//
// PURPOSE: The node port of 'python/TEST/test-variants.py', choice for choice,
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

const VARIANT_TEXT =
    "variants [\n" +
    "    @OS        [ WINDOWS [ 10 [ SERVER, DESKTOP ], 11 [ SERVER, DESKTOP ] ],\n" +
    "                 LINUX, MACOS, BSD, QNX ]\n" +
    "    @TRANSPORT [ TCP, UDP, CAN, MOST ]\n" +
    "]\n" +
    "# general first, the sections of an object at its end\n" +
    "env { PYTHON:  \"python3\"\n" +
    "      path:    [\"adm/tools\"]\n" +
    "      command: $\"{PYTHON} -m hwut\"\n" +
    "      @OS.WINDOWS { PYTHON: \"python\"\n" +
    "                    @OS.WINDOWS.10 { @OS.WINDOWS.10.SERVER  { PYTHON: \"py -3.9\" }\n" +
    "                                     @OS.WINDOWS.10.DESKTOP { PYTHON: \"py\" } } }\n" +
    "      @OS.LINUX   { path: [\"/usr/local/bin\"] } }\n" +
    "# an object in a section adapts the members it names, no more\n" +
    "greeting { x: \"Hi\", y: \"world\" }\n" +
    "@OS.WINDOWS { greeting { x: \"Hallo\" } }\n" +
    "line: $\"{greeting.x} {greeting.y}\"\n" +
    "# a section above the key it overrides\n" +
    "@OS.BSD { tmp: \"/var/tmp\" }\n" +
    "tmp: \"/tmp\"\n" +
    "log: $\"{tmp}/hwut.log\"\n" +
    "link { port: 5000, retries: 0\n" +
    "       @OS.BSD { @TRANSPORT.TCP { port: 7000 }\n" +
    "                 @TRANSPORT.UDP { port: 7001, retries: 3 } } }\n" +
    "# an object in a list; a given block\n" +
    "step: [ { run: \"make\", @OS.WINDOWS { run: \"nmake\" } }, { run: \"test\" } ]\n" +
    "given { root: \"/opt\"\n" +
    "        @OS.WINDOWS { root: \"C:/hwut\" } }\n" +
    "bin: $\"{root}/bin\"\n";

const VARIANT_FAULT_TEXT =
    "variants [ @OS [ WINDOWS [ 10, 11 ], LINUX ], @TRANSPORT [ TCP, UDP ] ]\n" +
    "a: 1\n" +
    "@OS.WINDOWS.12 { a: 2 }\n" +
    "@WINDOWS { a: 2 }\n" +
    "@OS.WINDOWS a: 2\n" +
    "b { x: 0, @TRANSPORT.TCP { x: 1 }\n" +
    "          @OS.WINDOWS    { x: 2 } }\n" +
    "c { x: 0, @OS.LINUX { x: 1 }\n" +
    "          @OS.LINUX { x: 2 } }\n" +
    "d { x: 0, @OS.LINUX { @OS.WINDOWS.10 { x: 1 } } }\n" +
    "e { b { c: 0 }, @OS.WINDOWS { b.c: 1 }\n" +
    "                @OS.LINUX { given { p: 1 } } }\n" +
    "# a variant adapts what stands: no new key, an object as an object\n" +
    "g { x: 1, h { y: 2 } }\n" +
    "@OS.LINUX { g { z: 3, x { q: 1 }, h: 5, h2 { y: 4 } } }\n" +
    "variants [ @X [ Y ] ]\n" +
    "f { variants [ @X [ Y ] ] }\n" +
    "variants: 5\n";

const DECLARATION_FAULT_TEXT =
    "variants [ @os [ windows ], OS [ A ], @B, @C [ D, D, @E ] ]\n";

/* RETURN: string, the names sorted, ', ' between them; 'none' for none. */
const joined = (nameSet, none) => [...nameSet].sort().join(', ') || none;

/* RETURN: undefined. As 'run', 'text' read for the variants 'variant_set' and
 *         what else 'reading' names. */
function runFor(label, text, variant_set, reading = {}) {
    run(label + joined(variant_set, 'no variant'), text, 0, 0, { variant_set, ...reading });
}

function testVariants() {
    for (const nameSet of [[], ['OS.WINDOWS'], ['OS.WINDOWS', 'OS.WINDOWS.10', 'OS.WINDOWS.10.SERVER'],
                           ['OS.BSD', 'TRANSPORT.UDP']]) {
        const triggered = new Set();
        runFor('read for ', VARIANT_TEXT, nameSet, { triggered });
        say(`triggered: ${joined(triggered, 'none')}`);
    }
}

function testVariantFaults() {
    for (const nameSet of [[], ['OS.LINUX']]) runFor('faults, read for ', VARIANT_FAULT_TEXT, nameSet);
    run('faults of a declaration', DECLARATION_FAULT_TEXT);
    for (const nameSet of [['OS.WINDOWS', 'OS.LINUX'], ['OS.WINDOWS.12'], ['WINDOWS']]) {
        banner(`handed in: ${joined(nameSet, '')}`);
        try {
            parse(lines(VARIANT_FAULT_TEXT), 'f.hocon', { variant_set: nameSet });
            say('read');
        } catch (error) { say(`ValueError: ${error.message}`); }
    }
    banner('a text that declares nothing, read for OS.WINDOWS');
    const triggered = new Set();
    const [document, faultList] = parse(lines('a: 1\n'), 'f.hocon', { variant_set: ['OS.WINDOWS'], triggered });
    show(document);
    say(`faults: ${faultList.length}; triggered: ${joined(triggered, 'none')}`);
}


new HwutRunner({
    argv:       process.argv.slice(1),
    title:      'HWUCON parser: variants;',
    choice_map: {
        'variants':         testVariants,
        'variant-faults':   testVariantFaults,
    },
}).run();
