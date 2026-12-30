// @hwut {
//     title:      "HWUCON parser: faults"
//     choices {
//         room       { requirements: ["test_writing_support.node.hwucon_faults"] }
//         refused    { requirements: ["test_writing_support.node.hwucon_faults"] }
//         unclosed   { requirements: ["test_writing_support.node.hwucon_faults"] }
//         faults     { requirements: ["test_writing_support.node.hwucon_faults"] }
//         fuzz       { requirements: ["test_writing_support.node.hwucon_faults"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//_____________________________________________________________________________
//
// PURPOSE: The node port of 'python/TEST/test-faults.py', choice for choice,
//          held against its GOOD files by '.link'.
//          'fuzz' bounds each parse by a 'vm' script timeout -- node's way
//          to interrupt running code, where Python sets an interval timer.
//_____________________________________________________________________________
'use strict';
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

function testRefused() {
    run("refused, each by name",
        "include \"other.conf\"\n"
        + "\"include\": \"a.conf\"\n"
        + "a: ${outside.value}\n"
        + "b += appended\n"
        + "d: survives\n");
}

function testFaults() {
    run("faults accumulate",
        "a: 1\n"
        + "a: 2\n"
        + "b: \"unterminated\n"
        + "}\n"
        + "c {\n"
        + "    d: 3\n");
    run("a fault inside an object on one line: one fault each",
        "a { c++: 1 }\n"
        + "b { c = 1 }\n"
        + "d { e: 1 f: 2 }\n"
        + "g { h: ${x} }\n"
        + "i { j { k: 1 x } }\n"
        + "l: [1, ${y}, 2]\n"
        + "m: 1 }\n"
        + "n: 2\n");
    run("one mistake, one fault: an unquoted string is one",
        "a: xx 1\n"
        + "b: [1 zz, 2]\n"
        + "c: [k: 1]\n"
        + "d: =1\n"
        + "e:1\n"
        + "f: [1, 2]\n"
        + "g: yes please\n"
        + "h: 99999999999999999999 x\n"
        + "i: [xx yy, 2]\n"
        + "j: 3\n");
}

function testUnclosed() {
    run("a list closed by the object's brace",
        "\"@hwut\" { title: \"B\", choices: [ }\n"
        + "after: 1\n");
    run("a stray character in a list",
        "a: [1, ; 2]\n");
}

const FUZZ_SEED_TUPLE = [
    "\"@hwut\" {\n"
    + "    title:    \"T\"\n"
    + "    choices:  [\"a\", \"b\"]\n"
    + "    tolerance { eq_pattern: [\"x.*\"] }\n"
    + "    n:        -1.5e3\n"
    + "    f:        true\n"
    + "}\n",
    "hwut {\n"
    + "    target     { clean: \"./c.sh\" }\n"
    + "    dependency { \"a.py\": [\"b.py one\"] }\n"
    + "    ignore:     [\"x\"]   // comment\n"
    + "    # comment\n"
    + "}\n"];

//  WHAT A TYPO IS MADE OF: the characters HWUCON gives meaning to, a few
//  that it refuses by name, and some ordinary ones.
const FUZZ_ALPHABET = [...'{}[]",=:#/\\$ \n\t-+.eE0a', '"""', '${', '//', '+='];

const FUZZ_INPUT_N  = 3000;

const FUZZ_BOUND_MS = 60000;          // no parse comes near it: it only ends one that never would

/* RETURN: string, 'text' edited by one to four random insertions, deletions
 *         and duplications of a short stretch. */
function mutated(stream, text) {
    const n = stream.next_int(1, 4);
    for (let k = 0; k < n; k += 1) {
        const i = stream.next_int(0, text.length);
        switch (stream.next_int(0, 2)) {
        case 0:  text = text.slice(0, i) + stream.select(FUZZ_ALPHABET) + text.slice(i); break;
        case 1:  text = text.slice(0, i) + text.slice(i + 1); break;
        default: {
            const j = stream.next_int(0, text.length);
            text = text.slice(0, i) + text.slice(j, j + 5) + text.slice(i);
        }
        }
    }
    return text;
}

function testFuzz() {
    //  THE BOUND: a 'vm' script with a timeout interrupts even a parse that
    //  loops -- node's counterpart of Python's SIGALRM.
    const context = vm.createContext({ parse, text: '', result: null });
    const script  = new vm.Script('result = parse(text, "f.hocon")');
    const stream  = new DeterministicStream(4711);
    const tally   = { 'clean': 0, 'with faults': 0, 'hang': 0, 'exception': 0 };
    const example = {};
    for (let k = 0; k < FUZZ_INPUT_N; k += 1) {
        const text = mutated(stream, stream.select(FUZZ_SEED_TUPLE));
        context.text = text;
        try {
            script.runInContext(context, { timeout: FUZZ_BOUND_MS });
            const [, faultList] = context.result;
            tally[faultList.length ? 'with faults' : 'clean'] += 1;
        } catch (error) {
            if (error && error.code === 'ERR_SCRIPT_EXECUTION_TIMEOUT') {
                tally.hang += 1;
                if (!('hang' in example)) example.hang = text;
            } else {
                tally.exception += 1;
                if (!('exception' in example))
                    example.exception = `${error && error.name}: ${error && error.message}\n${text}`;
            }
        }
    }
    banner(`${FUZZ_INPUT_N} mutated headers`);
    for (const [key, n] of Object.entries(tally)) say(`    ${key.padEnd(12)} ${n}`);
    for (const [key, text] of Object.entries(example)) say(`FIRST ${key.toUpperCase()}:\n${text}`);
}


/* RETURN: undefined. The room for faults is the caller's to give: with none
 *         given every fault is collected; with N the reading stops at the
 *         N-th, and there is no document. */
function testRoom() {
    const text = "a: 1\n" + "b = 2\n" + "c: yes\n" + "d: [1, ${x}]\n" + "e: 5\n";
    for (const room of [null, 1, 2, 3, 9]) {
        banner(room === null ? 'room for every fault' : `room for ${room}`);
        const [document, faultList] = parse(text, 'f.hocon', room === null ? {} : { fault_max: room });
        for (const fault of faultList) say(`FAULT ${fault}`);
        say(`entries: ${document.entry_list.length}`);
    }
}

new HwutRunner({
    argv:       process.argv.slice(1),
    title:      'HWUCON parser: faults;',
    choice_map: {
        'refused':    testRefused,
        'unclosed':   testUnclosed,
        'faults':     testFaults,
        'room':       testRoom,
        'fuzz':       testFuzz,
    },
}).run();
