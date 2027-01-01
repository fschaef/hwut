// @hwut {
//     title:     "Demo: a shop's stock -- what the directory's hwut.conf arranges"
//     build     { framework: "make", target: "%.exe"
//                 caps { timeout_sec: 900 } }
//     tolerance { stderr_ignored: true }
//     choices {
//         sell   { requirements: ["$p.region.unordered_table", "$p.compare.stderr_ignored", "$p.conf.collision"] }
//         report { requirements: ["$p.conf.output_file", "$p.region.keyed_table_separator", "$p.conf.dependency",
//                              "$p.conf.frame_scripts", "$p.conf.test_scripts", "$p.compare.stderr_ignored"]
//                  output:   ["<stdout>", "stock.csv"] }
//     }
// }
//
//______________________________________________________________________________
// SUBJECT  the stock of a small shop, kept in two text files in 'TMP/': a
//          delivery comes in, three clerks sell at once, and the stock is
//          reported.
//              stock.txt     'item quantity', one line per item
//              journal.txt   'item change source', one line per movement
// REQUIREMENT  Every movement of the stock is journalled, so that the stock
//              always ADDS UP: opening quantity plus the journal's movements.
//
// THE DIRECTORY ARRANGES WHAT NO SINGLE TEST CAN -- in 'hwut.conf' beside
// this file, read it first. hwut, when it enters this directory:
//
//     on_entry        'make helpers', then 'fixture.exe open': the helper
//                     programs built, a fresh stock and journal
//     on_before_test  'fixture.exe check before $HWUT_TEST $HWUT_CHOICE',
//     on_after_test   'fixture.exe check after ...': around every test run,
//                     whether the stock adds up, into 'TMP/frame.log'
//     on_exit         'fixture.exe close'
//     apps            'delivery.json' is a test, though it carries no
//                     header: JSON has no comment to carry one. 'admit'
//                     takes it out of the files hwut ignores by default;
//                     'execute' says how it is run -- 'shop.exe deliver
//                     delivery.json'.
//     collision       'delivery.json' and 'shop.rs sell' both read the
//                     stock, change it and write it back. Run at the same
//                     time, one would overwrite what the other wrote. The
//                     clerks' mutex holds within one process and does not
//                     help here: NOTHING BUT 'collision' keeps the two
//                     apart. hwut never runs them at once.
//     dependency      'shop.rs report' runs after both, whatever their
//                     verdict: it reports what they left.
//
// STDERR  Every movement of the stock is logged on stderr, as a server would;
// the header says 'stderr_ignored: true': the words there are on purpose.
//
// CHOICES
//
// sell     three clerks sell at once, each in a thread of its own; a mutex lets
//          one at a time at the stock. Printed as '##! table unordered
//          sep={;}': rows of 'item;qty', in any order.
// report   the stock, as '##! table key=0 sep={;}', and the same rows written
//          to 'stock.csv' ('output' names the file; hwut compares it with its
//          own GOOD). Then the frame log of the shop's tests ('##! potpourri':
//          which ran first is free), and the line before this report.
// deliver  (no choice -- 'execute' of 'delivery.json' calls it) books a
//          delivery note: every line on the stock and into the journal.
//          The note is JSON, read by the few lines of 'Json' below: Rust's
//          standard library reads none.
//______________________________________________________________________________
use std::collections::BTreeMap;
use std::io::Write;
use std::sync::Mutex;
use std::thread;

const STOCK:   &str = "TMP/stock.txt";      // 'item quantity'
const JOURNAL: &str = "TMP/journal.txt";    // 'item change source'
const LOG:     &str = "TMP/frame.log";

//  What each clerk sells, one item per sale.
const CLERK_LIST: [(&str, &[&str]); 3] = [("anna",  &["apple", "apple", "pear"]),
                                          ("ben",   &["apple", "plum"]),
                                          ("chloe", &["apple"])];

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

/// RETURN: BTreeMap, the quantity of every item in stock. Exits 1 where there is
///         no stock: 'on_entry' writes it.
fn stock_read() -> BTreeMap<String, i64> {
    summed(STOCK).unwrap_or_else(|error| {
        eprintln!("shop.exe: {} -- 'on_entry' writes it; by hand: 'hwut.execute fixture open'", error);
        std::process::exit(1)
    })
}

/// RETURN: Ok(()), the stock of 'item' is changed by 'delta', the movement
///                 journalled as from 'source' and logged on stderr;
///         Err(String), else -- the shop has no such item and nothing is
///                 changed, or a file cannot be written.
///
/// READ, CHANGE, WRITE BACK: who calls it sees to it that nobody else does so
/// meanwhile -- the clerks by their mutex, two test runs by 'collision'.
fn shift(item: &str, delta: i64, source: &str) -> Result<(), String> {
    let mut stock = stock_read();
    *stock.get_mut(item).ok_or(format!("the shop has no '{}'", item))? += delta;
    let text: String = stock.iter().map(|(name, qty)| format!("{} {}\n", name, qty)).collect();
    std::fs::write(here(STOCK), text).map_err(|e| e.to_string())?;
    let mut journal = std::fs::OpenOptions::new().append(true).open(here(JOURNAL)).map_err(|e| e.to_string())?;
    writeln!(journal, "{} {:+} {}", item, delta, source).map_err(|e| e.to_string())?;
    eprintln!("moved: {} {:+} {}", item, delta, source);
    Ok(())
}

// _____________________________________________________________________________
// THE DELIVERY NOTE, JSON
//
/// One JSON value.
enum Json { Null, Bool(bool), Number(f64), Text(String), List(Vec<Json>), Object(Vec<(String, Json)>) }

impl Json {
    /// RETURN: &Json, the member 'key' of an object; Null where none is.
    fn get(&self, key: &str) -> &Json {
        match self {
            Json::Object(member_list) => member_list.iter().find(|(k, _)| k == key).map(|(_, v)| v).unwrap_or(&Json::Null),
            _ => &Json::Null,
        }
    }

    /// RETURN: String, the text of a string value; its JSON spelling else.
    fn text(&self) -> String {
        match self {
            Json::Text(text) => text.clone(),
            Json::Number(x)  => x.to_string(),
            Json::Bool(b)    => b.to_string(),
            _                => "null".to_string(),
        }
    }
}

/// Reads one JSON text, character by character.
struct JsonReader { char_list: Vec<char>, i: usize }

impl JsonReader {
    /// RETURN: nothing; blanks skipped.
    fn blanks(&mut self) { while self.i < self.char_list.len() && self.char_list[self.i].is_whitespace() { self.i += 1; } }

    /// RETURN: Option<char>, the next character not blank, not consumed.
    fn peek(&mut self) -> Option<char> { self.blanks(); self.char_list.get(self.i).copied() }

    /// RETURN: Ok(()), 'c' was the next character and is consumed;
    ///         Err(String) naming the position, else.
    fn expect(&mut self, c: char) -> Result<(), String> {
        if self.peek() == Some(c) { self.i += 1; Ok(()) } else { Err(format!("'{}' expected at {}", c, self.i)) }
    }

    /// RETURN: Ok(String), the string literal that stands next;
    ///         Err(String), else.
    fn string(&mut self) -> Result<String, String> {
        self.expect('"')?;
        let mut text = String::new();
        while let Some(&c) = self.char_list.get(self.i) {
            self.i += 1;
            match c {
                '"'  => return Ok(text),
                '\\' => {
                    let e = *self.char_list.get(self.i).ok_or("unclosed string")?;
                    self.i += 1;
                    text.push(match e { 'n' => '\n', 't' => '\t', 'r' => '\r', other => other });
                }
                _ => text.push(c),
            }
        }
        Err("unclosed string".to_string())
    }

    /// RETURN: Ok(Json), the value that stands next;
    ///         Err(String), the reason, else.
    fn value(&mut self) -> Result<Json, String> {
        match self.peek() {
            Some('{') => {
                self.i += 1;
                let mut member_list = Vec::new();
                if self.peek() == Some('}') { self.i += 1; return Ok(Json::Object(member_list)); }
                loop {
                    let key = self.string()?;
                    self.expect(':')?;
                    member_list.push((key, self.value()?));
                    if self.peek() == Some(',') { self.i += 1; continue; }
                    self.expect('}')?;
                    return Ok(Json::Object(member_list));
                }
            }
            Some('[') => {
                self.i += 1;
                let mut item_list = Vec::new();
                if self.peek() == Some(']') { self.i += 1; return Ok(Json::List(item_list)); }
                loop {
                    item_list.push(self.value()?);
                    if self.peek() == Some(',') { self.i += 1; continue; }
                    self.expect(']')?;
                    return Ok(Json::List(item_list));
                }
            }
            Some('"') => Ok(Json::Text(self.string()?)),
            Some(_) => {
                let start = self.i;
                while self.i < self.char_list.len() && !",}] \t\r\n".contains(self.char_list[self.i]) { self.i += 1; }
                let word: String = self.char_list[start..self.i].iter().collect();
                match word.as_str() {
                    "true"  => Ok(Json::Bool(true)),
                    "false" => Ok(Json::Bool(false)),
                    "null"  => Ok(Json::Null),
                    _ => word.parse().map(Json::Number).map_err(|_| format!("'{}' is no value", word)),
                }
            }
            None => Err("a value expected at the end".to_string()),
        }
    }
}

/// RETURN: Ok(Json), the JSON text 'text' read;
///         Err(String), the reason, else.
fn json_of(text: &str) -> Result<Json, String> {
    JsonReader { char_list: text.chars().collect(), i: 0 }.value()
}

// _____________________________________________________________________________
// THE CHOICES
//
/// RETURN: Ok(()), the delivery note in 'path' booked and printed;
///         Err(String), the reason, else.
fn deliver(path: &str) -> Result<(), String> {
    let note = json_of(&std::fs::read_to_string(path).map_err(|e| format!("{}: {}", path, e))?)?;
    let Json::List(line_list) = note.get("lines") else { return Err("no 'lines' in the note".to_string()) };
    let quantity = |line: &Json| match line.get("qty") { Json::Number(x) => *x as i64, _ => 0 };
    for line in line_list { shift(&line.get("item").text(), quantity(line), &note.get("note").text())?; }
    println!("delivery note {} from {}:", note.get("note").text(), note.get("supplier").text());
    for line in line_list { println!("    {:<6} +{}", line.get("item").text(), quantity(line)); }
    Ok(())
}

/// RETURN: Ok(()), three clerks sold at once and every sale was printed;
///         Err(String), the failed sales, else.
fn sell() -> Result<(), String> {
    let sale_list = &Mutex::new(Vec::<&str>::new());     // its lock guards the stock as well
    stock_read();                            // exits here where there is no shop
    thread::scope(|scope| {
        let pool: Vec<_> = CLERK_LIST.iter().map(|(name, item_list)| scope.spawn(move || {
            for item in item_list.iter() {
                let mut sale_list = sale_list.lock().unwrap();
                shift(item, -1, name).map_err(|error| format!("a sale failed -- {}: {}", name, error))?;
                sale_list.push(item);
            }
            Ok(())
        })).collect();
        pool.into_iter().map(|clerk| clerk.join().unwrap()).collect::<Result<(), String>>()
    })?;
    println!("sales, item;qty -- in the order the clerks booked them:");
    println!("##! table unordered sep={{;}}");
    for row in sale_list.lock().unwrap().iter() { println!("{};1", row); }
    println!("####");
    Ok(())
}

/// RETURN: Ok(()), the stock and the frame log printed and 'stock.csv'
///         written;
///         Err(String), the reason, else.
fn report() -> Result<(), String> {
    let stock = stock_read();
    let csv: String = stock.iter().map(|(item, qty)| format!("{};{}\n", item, qty)).collect();
    std::fs::write(here("stock.csv"), format!("item;qty\n{}", csv)).map_err(|e| e.to_string())?;
    let mut row_list: Vec<_> = stock.iter().collect();
    row_list.sort_by_key(|(_, qty)| **qty);              // stable: equal quantities stay by item
    println!("stock, item;qty (also written to stock.csv):");
    println!("##! table key=0 sep={{;}}");
    for (item, qty) in row_list { println!("{};{}", item, qty); }
    println!("####");
    let log = std::fs::read_to_string(here(LOG)).map_err(|e| e.to_string())?;
    let line_list: Vec<&str> = log.lines().map(str::trim_end).collect();
    println!("the frame, around the delivery and the sale:");
    println!("##! potpourri");
    for line in line_list.iter().filter(|l| !l.contains("shop.rs report")) { println!("{}", line); }
    println!("####");
    for line in line_list.iter().filter(|l| l.contains("shop.rs report")) { println!("{}", line); }
    Ok(())
}

/// RETURN: never; exits 0 once the command named on the command line was
///         done and '<hwut-end>' printed; 1 where it failed or is no choice.
fn main() {
    let argv: Vec<String> = std::env::args().collect();
    let result = match argv.get(1).map(String::as_str) {
        Some("deliver") => deliver(argv.get(2).map(String::as_str).unwrap_or("")),
        Some("sell")    => sell(),
        Some("report")  => report(),
        _ => { println!("choices: sell, report"); std::process::exit(1); }
    };
    if let Err(error) = result {
        eprintln!("shop.exe: {}", error);
        std::process::exit(1);
    }
    println!("<hwut-end>");
}
