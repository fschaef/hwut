// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//______________________________________________________________________________
//
// THE SHOP'S FIXTURE -- no test, a helper the directory's 'hwut.conf' calls.
//
//     fixture.exe open           a fresh 'TMP/stock.txt', stocked as below,
//                                an empty 'TMP/journal.txt' and an empty
//                                'TMP/frame.log' ('on_entry', and
//                                'hwut.execute fixture open')
//     fixture.exe close          the three removed ('on_exit')
//     fixture.exe check <when> <app> [<choice>]
//                                'when' is 'before' or 'after': whether the
//                                stock adds up around the test run '<app>
//                                <choice>', appended to 'TMP/frame.log'
//                                ('on_before_test', 'on_after_test')
//
// 'hwut.conf' passes '<app>' and '<choice>' as '$HWUT_TEST $HWUT_CHOICE',
// which hwut sets for the run the check stands around; a test without
// choices has none. 'check' concerns the shop's tests alone. The stock ADDS
// UP where every item's quantity is its opening quantity plus every movement
// of the journal. 'check' needs no lock:
// hwut runs it inside the test run it stands around, and 'collision'
// keeps the shop's two writers apart.
//______________________________________________________________________________
use std::collections::BTreeMap;
use std::io::Write;

const STOCK:   &str = "TMP/stock.txt";      // 'item quantity'
const JOURNAL: &str = "TMP/journal.txt";    // 'item change source'
const LOG:     &str = "TMP/frame.log";
const OPENING_LIST: [(&str, i64); 3] = [("apple", 10), ("pear", 5), ("plum", 5)];
const SHOP_TEST_LIST: [&str; 2] = ["delivery.json", "shop.rs"];

/// RETURN: String, the path of 'name' in the directory this program stands in
///         -- the test directory, where the Makefile built it.
fn here(name: &str) -> String {
    let directory = std::env::current_exe().ok().and_then(|p| p.parent().map(|d| d.to_path_buf())).unwrap_or_default();
    directory.join(name).to_string_lossy().into_owned()
}

/// RETURN: Ok(BTreeMap), per item the sum of the second words of its lines in
///         the file 'name' -- the quantities of the stock, the movements of
///         the journal;
///         Err(String), where it cannot be read.
fn summed(name: &str) -> Result<BTreeMap<String, i64>, String> {
    let text = std::fs::read_to_string(here(name)).map_err(|e| format!("{}: {}", here(name), e))?;
    let mut sum = BTreeMap::new();
    for line in text.lines() {
        let word: Vec<&str> = line.split(' ').collect();
        *sum.entry(word[0].to_string()).or_insert(0) += word[1].parse::<i64>().map_err(|e| e.to_string())?;
    }
    Ok(sum)
}

/// RETURN: Ok(()), the opening stock, an empty journal and an empty log written;
///         Err(String), the reason, else.
fn open_shop() -> Result<(), String> {
    let _ = std::fs::create_dir_all(here("TMP"));
    let stock: String = OPENING_LIST.iter().map(|(item, qty)| format!("{} {}\n", item, qty)).collect();
    for (name, text) in [(STOCK, stock.as_str()), (JOURNAL, ""), (LOG, "")] {
        std::fs::write(here(name), text).map_err(|e| format!("{}: {}", here(name), e))?;
    }
    Ok(())
}

/// RETURN: nothing; stock, journal and log are removed.
fn close_shop() {
    for name in [STOCK, JOURNAL, LOG] { let _ = std::fs::remove_file(here(name)); }
}

/// RETURN: Ok(true), if every item's stock is its opening quantity plus its
///                   journal's movements;
///         Ok(false), else;
///         Err(String), where stock or journal cannot be read.
fn adds_up() -> Result<bool, String> {
    let (stock, journal) = (summed(STOCK)?, summed(JOURNAL)?);
    Ok(OPENING_LIST.iter().all(|(item, qty)| stock.get(*item) == Some(&(qty + journal.get(*item).unwrap_or(&0)))))
}

/// RETURN: Ok(()), one line appended to the log for a shop test run (none
///         for another test's);
///         Err(String), the reason, else.
fn check(when: &str, test: &str, choice: &str) -> Result<(), String> {
    if !SHOP_TEST_LIST.contains(&test) { return Ok(()); }
    let run = format!("{} {}", test, choice).trim().to_string();
    let verdict = if adds_up()? { "stock adds up" } else { "STOCK BROKEN" };
    let mut log = std::fs::OpenOptions::new().append(true).create(true).open(here(LOG)).map_err(|e| e.to_string())?;
    writeln!(log, "{:<6} {:<15} {}", when, run, verdict).map_err(|e| e.to_string())
}

/// RETURN: never; exits 0 where the command was done, 1 where it failed, 2
///         where the command line cannot be read.
fn main() {
    let argv: Vec<String> = std::env::args().collect();
    let word = |i: usize| argv.get(i).map(String::as_str).unwrap_or("");
    let result = match word(1) {
        "open"  => open_shop(),
        "close" => { close_shop(); Ok(()) }
        "check" => check(word(2), word(3), word(4)),
        _ => {
            eprintln!("usage: fixture.exe open | close | check before|after <app> <choice>");
            std::process::exit(2);
        }
    };
    if let Err(error) = result {
        eprintln!("fixture.exe: {}", error);
        std::process::exit(1);
    }
}
