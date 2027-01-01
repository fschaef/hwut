#! /usr/bin/env node
//
// @hwut {
//     title:     "Demo: a shop's stock -- what the directory's hwut.conf arranges"
//     tolerance { stderr_ignored: true }
//     choices {
//         sell   { requirements: ["$p.region.unordered_table", "$p.compare.stderr_ignored", "$p.conf.collision"] }
//         report { requirements: ["$p.conf.output_file", "$p.region.keyed_table_separator", "$p.conf.dependency",
//                              "$p.conf.frame_scripts", "$p.conf.test_scripts", "$p.compare.stderr_ignored"]
//                  output:   ["<stdout>", "stock.csv"] }
//     }
// }
//
/*
______________________________________________________________________________
SUBJECT  the stock of a small shop, kept in two text files in 'TMP/': a
         delivery comes in, three clerks sell at once, and the stock is
         reported.
             stock.txt     'item quantity', one line per item
             journal.txt   'item change source', one line per movement
REQUIREMENT  Every movement of the stock is journalled, so that the stock
             always ADDS UP: opening quantity plus the journal's movements.

THE DIRECTORY ARRANGES WHAT NO SINGLE TEST CAN -- in 'hwut.conf' beside
this file, read it first. hwut, when it enters this directory:

    on_entry        'fixture.js open': a fresh stock and journal
    on_before_test  'fixture.js check before $HWUT_TEST $HWUT_CHOICE',
    on_after_test   'fixture.js check after ...': around every test run,
                    whether the stock adds up, into 'TMP/frame.log' --
                    hwut sets the two variables for the run
    on_exit         'fixture.js close'
    apps            'delivery.json' is a test, though it carries no
                    header: JSON has no comment to carry one. 'admit'
                    takes it out of the files hwut ignores by default
                    ('*.json'); 'execute' says how it is run --
                    'node shop.js deliver delivery.json'.
    collision       'delivery.json' and 'shop.js sell' both read the
                    stock, change it and write it back. Run at the same
                    time, one would overwrite what the other wrote. The
                    clerks' mutex holds within one process and does not
                    help here: NOTHING BUT 'collision' keeps the two
                    apart. hwut never runs them at once.
    dependency      'shop.js report' runs after both, whatever their
                    verdict: it reports what they left.

STDERR  Every movement of the stock is logged on stderr, as a server would.

A word on stderr fails a run ('unexpected stderr') unless the header says
'stderr_ignored: true': the words there are on purpose, and no error.

CHOICES

sell     three clerks sell at once, each in a worker thread of its own; a mutex
         lets one at a time at the stock. The sales are printed as '##!
         table unordered sep={;}': rows of 'item;qty', in any order -- and
         no column is a key, 'apple;1' stands four times.

report   the stock, as '##! table key=0 sep={;}', and the same rows
         written to 'stock.csv': 'output' names the file, hwut reads it
         after the run and compares it with its own GOOD. Then the frame
         log of the shop's tests: what 'on_before_test' and 'on_after_test'
         found around the delivery and the sale ('##! potpourri': which
         ran first is free), and before this report.

deliver  (no choice -- 'execute' of 'delivery.json' calls it) books a
         delivery note: every line on the stock and into the journal.

THE MUTEX is a word of shared memory: 'Atomics.wait' sleeps on it,
'Atomics.notify' wakes one sleeper.
______________________________________________________________________________
*/
'use strict';
const fs   = require('fs');
const path = require('path');
const { Worker, isMainThread, parentPort, workerData } = require('worker_threads');

const STOCK_PATH   = path.join(__dirname, 'TMP', 'stock.txt');
const JOURNAL_PATH = path.join(__dirname, 'TMP', 'journal.txt');
const LOG_PATH     = path.join(__dirname, 'TMP', 'frame.log');

//  What each clerk sells, one item per sale.
const CLERK_DB = { anna:  ['apple', 'apple', 'pear'],
                   ben:   ['apple', 'plum'],
                   chloe: ['apple'] };

/* RETURN: object, the quantity of every item in stock.
 *         Exits 1 where there is no stock: 'on_entry' writes it. */
function stockRead() {
    if (!fs.existsSync(STOCK_PATH)) {
        process.stderr.write(`shop.js: no ${STOCK_PATH} -- 'on_entry' writes it; by hand: `
                             + "'hwut.execute fixture open'\n");
        process.exit(1);
    }
    return Object.fromEntries(fs.readFileSync(STOCK_PATH, 'utf8').split('\n').filter(line => line !== '')
                                .map(line => line.split(' ')).map(([item, qty]) => [item, Number(qty)]));
}

/* RETURN: undefined. The stock of 'item' is changed by 'delta', the movement
 *         journalled as from 'source' and logged on stderr. Throws where the
 *         shop has no such item; nothing is changed then.
 *
 * READ, CHANGE, WRITE BACK: who calls it sees to it that nobody else does so
 * meanwhile -- the clerks by their mutex, two test runs by 'collision'. */
function move(item, delta, source) {
    const stock = stockRead();
    if (!(item in stock)) throw new Error(`the shop has no '${item}'`);
    stock[item] += delta;
    fs.writeFileSync(STOCK_PATH, Object.entries(stock).map(([name, qty]) => `${name} ${qty}\n`).join(''));
    const movement = `${item} ${delta < 0 ? '' : '+'}${delta} ${source}\n`;
    fs.appendFileSync(JOURNAL_PATH, movement);
    fs.writeSync(2, `moved: ${movement}`);
}

/* RETURN: undefined; 'action' is done while no other thread does one under
 *         the same 'mutex' -- an Int32Array of one word in shared memory,
 *         0 where it is free, 1 where it is held. */
function locked(mutex, action) {
    while (Atomics.compareExchange(mutex, 0, 0, 1) !== 0) Atomics.wait(mutex, 0, 1);
    try     { action(); }
    finally { Atomics.store(mutex, 0, 0); Atomics.notify(mutex, 0, 1); }
}

/* RETURN: undefined. Books the delivery note in 'file' and prints it. */
function deliver(file) {
    const note = JSON.parse(fs.readFileSync(file, 'utf8'));
    for (const line of note.lines) move(line.item, line.qty, note.note);
    console.log(`delivery note ${note.note} from ${note.supplier}:`);
    for (const line of note.lines) console.log(`    ${line.item.padEnd(6)} +${line.qty}`);
}

/* RETURN: undefined. ONE CLERK, in a worker thread: sells 'item_list', one
 *         at a time under 'mutex', each sale posted to the main thread -- or
 *         the error that stopped it. */
function clerk({ name, item_list, mutex }) {
    try {
        for (const item of item_list) {
            locked(mutex, () => move(item, -1, name));
            parentPort.postMessage({ sale: `${item};1` });
        }
    } catch (error) {
        parentPort.postMessage({ error: `${name}: ${error.message}` });
    }
}

/* RETURN: Promise of undefined. Three clerks sell at once; prints every
 *         sale in the order booked. */
async function sell() {
    const saleList = [], errorList = [];
    const mutex = new Int32Array(new SharedArrayBuffer(4));
    stockRead();                         // exits here where there is no shop
    const pool = Object.entries(CLERK_DB).map(([name, item_list]) => new Promise(resolve => {
        const worker = new Worker(__filename, { workerData: { name, item_list, mutex } });
        worker.on('message', m => m.sale ? saleList.push(m.sale) : errorList.push(m.error));
        worker.on('error', error => errorList.push(`${name}: ${error.message}`));
        worker.on('exit', resolve);
    }));
    await Promise.all(pool);
    if (errorList.length) {
        process.stderr.write(`shop.js: a sale failed -- ${errorList.join('; ')}\n`);
        process.exit(1);
    }
    console.log('sales, item;qty -- in the order the clerks booked them:');
    console.log('##! table unordered sep={;}');
    for (const row of saleList) console.log(row);
    console.log('####');
}

/* RETURN: undefined. Prints the stock and the frame log; writes
 *         'stock.csv'. */
function report() {
    const byItem  = (a, b) => a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0;
    const sorted  = Object.entries(stockRead()).sort(byItem);
    const rowList = [...sorted].sort((a, b) => a[1] - b[1]);      // stable: equal quantities stay by item
    fs.writeFileSync(path.join(__dirname, 'stock.csv'),
                     'item;qty\n' + sorted.map(([item, qty]) => `${item};${qty}\n`).join(''));
    console.log('stock, item;qty (also written to stock.csv):');
    console.log('##! table key=0 sep={;}');
    for (const [item, qty] of rowList) console.log(`${item};${qty}`);
    console.log('####');
    const lineList = fs.readFileSync(LOG_PATH, 'utf8').split('\n').filter(l => l !== '').map(l => l.trimEnd());
    console.log('the frame, around the delivery and the sale:');
    console.log('##! potpourri');
    for (const line of lineList) if (!line.includes('shop.js report')) console.log(line);
    console.log('####');
    for (const line of lineList) if (line.includes('shop.js report')) console.log(line);
}

/* RETURN: Promise of undefined; the command of the command line done and
 *         '<hwut-end>' printed -- exit status 1 and the choices named, where
 *         it names none. */
async function main() {
    const command = process.argv[2] || '';
    if      (command === 'deliver') deliver(process.argv[3]);
    else if (command === 'sell')    await sell();
    else if (command === 'report')  report();
    else {
        console.log('choices: sell, report');
        process.exit(1);
    }
    console.log('<hwut-end>');
}

if (isMainThread) main();
else              clerk(workerData);
