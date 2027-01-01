#! /usr/bin/env node
/*
______________________________________________________________________________
THE SHOP'S FIXTURE -- no test, a helper the directory's 'hwut.conf' calls.

    node fixture.js open       a fresh 'TMP/stock.txt', stocked as below,
                               an empty 'TMP/journal.txt' and an empty
                               'TMP/frame.log' ('on_entry', and
                               'hwut.execute fixture open')
    node fixture.js close      the three removed ('on_exit')
    node fixture.js check <when> <app> [<choice>]
                               'when' is 'before' or 'after': whether the
                               stock adds up around the test run '<app>
                               <choice>', appended to 'TMP/frame.log'
                               ('on_before_test', 'on_after_test')

'hwut.conf' passes '<app>' and '<choice>' as '$HWUT_TEST $HWUT_CHOICE',
which hwut sets for the run the check stands around; a test without
choices has none. 'check' concerns the shop's tests alone. The stock
ADDS UP where every item's quantity is its opening quantity plus every
movement of the journal. 'check' needs no lock:
hwut runs it inside the test run it stands around, and 'collision'
keeps the shop's two writers apart.
______________________________________________________________________________
*/
'use strict';
const fs   = require('fs');
const path = require('path');

const STOCK_PATH   = path.join(__dirname, 'TMP', 'stock.txt');      // 'item quantity'
const JOURNAL_PATH = path.join(__dirname, 'TMP', 'journal.txt');    // 'item change source'
const LOG_PATH     = path.join(__dirname, 'TMP', 'frame.log');
const OPENING_DB   = { apple: 10, pear: 5, plum: 5 };
const SHOP_TEST_LIST = ['delivery.json', 'shop.js'];

/* RETURN: undefined. 'file' removed, where it stands. */
const removed = file => { if (fs.existsSync(file)) fs.unlinkSync(file); };

/* RETURN: undefined. Writes the opening stock, an empty journal and an empty
 *         log. */
function openShop() {
    fs.mkdirSync(path.dirname(STOCK_PATH), { recursive: true });
    fs.writeFileSync(STOCK_PATH, Object.entries(OPENING_DB).map(([item, qty]) => `${item} ${qty}\n`).join(''));
    fs.writeFileSync(JOURNAL_PATH, '');
    fs.writeFileSync(LOG_PATH, '');
}

/* RETURN: undefined. Removes stock, journal and log. */
function closeShop() {
    for (const file of [STOCK_PATH, JOURNAL_PATH, LOG_PATH]) removed(file);
}

/* RETURN: array of [item, number], the first two words of every line of
 *         'file'. */
const rows = file => fs.readFileSync(file, 'utf8').split('\n').filter(line => line !== '')
                       .map(line => line.split(' ')).map(([item, n]) => [item, Number(n)]);

/* RETURN: true, if every item's stock is its opening quantity plus its
 *               journal's movements;
 *         false, else. */
function addsUp() {
    const expected = { ...OPENING_DB }, got = Object.fromEntries(rows(STOCK_PATH));
    for (const [item, delta] of rows(JOURNAL_PATH)) expected[item] += delta;
    return Object.keys(expected).every(item => expected[item] === got[item]);
}

/* RETURN: undefined. Appends one line to the log for a shop test run;
 *         nothing for any other test. */
function check(when, test, choice = '') {
    if (!SHOP_TEST_LIST.includes(test)) return;
    const run = `${test} ${choice || ''}`.trim();
    fs.appendFileSync(LOG_PATH, `${when.padEnd(6)} ${run.padEnd(15)} ${addsUp() ? 'stock adds up' : 'STOCK BROKEN'}\n`);
}

const command = process.argv[2] || '';
if      (command === 'open')  openShop();
else if (command === 'close') closeShop();
else if (command === 'check') check(...process.argv.slice(3, 6));
else {
    process.stderr.write('usage: fixture.js open | close | check before|after <app> <choice>\n');
    process.exit(2);
}
