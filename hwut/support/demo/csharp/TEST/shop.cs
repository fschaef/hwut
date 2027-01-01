/* @hwut {
 *     title:     "Demo: a shop's stock -- what the directory's hwut.conf arranges"
 *     tools:     ["dev.dotnet"]
 *     build     { framework: "make", target: "%.exe" }
 *     execute:   "%( dev.sh ./%.exe %{choice} )"
 *     tolerance { stderr_ignored: true }
 *     choices {
 *         sell   { requirements: ["$p.region.unordered_table", "$p.compare.stderr_ignored", "$p.conf.collision"] }
 *         report { requirements: ["$p.conf.output_file", "$p.region.keyed_table_separator", "$p.conf.dependency",
 *                              "$p.conf.frame_scripts", "$p.conf.test_scripts", "$p.compare.stderr_ignored"]
 *                  output:   ["<stdout>", "stock.csv"] }
 *     }
 * }
 * ______________________________________________________________________________
 * SUBJECT  the stock of a small shop, kept in two text files in 'TMP/': a
 *          delivery comes in, three clerks sell at once, and the stock is
 *          reported.
 *              stock.txt     'item quantity', one line per item
 *              journal.txt   'item change source', one line per movement
 * REQUIREMENT  Every movement of the stock is journalled, so that the stock
 *              always ADDS UP: opening quantity plus the journal's movements.
 *
 * THE DIRECTORY ARRANGES WHAT NO SINGLE TEST CAN -- in 'hwut.conf' beside
 * this file, read it first. hwut, when it enters this directory:
 *
 *     on_entry        'make fixture.exe shop.exe ...', then 'fixture.exe open': a
 *                     fresh stock and journal
 *     on_before_test  'fixture.exe check before $HWUT_TEST $HWUT_CHOICE',
 *     on_after_test   'fixture.exe check after ...': around every test run,
 *                     whether the stock adds up, into 'TMP/frame.log' --
 *                     hwut sets the two variables for the run
 *     on_exit         'fixture.exe close'
 *     apps            'delivery.json' is a test, though it carries no
 *                     header: JSON has no comment to carry one. 'admit'
 *                     takes it out of the files hwut ignores by default
 *                     ('*.json'); 'execute' says how it is run --
 *                     'shop.exe deliver delivery.json'.
 *     collision       'delivery.json' and 'shop.cs sell' both read the
 *                     stock, change it and write it back. Run at the same
 *                     time, one would overwrite what the other wrote. The
 *                     clerks' mutex holds within one process and does not
 *                     help here: NOTHING BUT 'collision' keeps the two
 *                     apart. hwut never runs them at once.
 *     dependency      'shop.cs report' runs after both, whatever their
 *                     verdict: it reports what they left.
 *
 * STDERR  Every movement of the stock is logged on stderr, as a server would.
 *
 * A word on stderr fails a run ('unexpected stderr') unless the header says
 * 'stderr_ignored: true': the words there are on purpose, and no error.
 *
 * CHOICES
 *
 * sell     three clerks sell at once, each in a thread of its own; a mutex
 *          lets one at a time at the stock. The sales are printed as '##!
 *          table unordered sep={;}': rows of 'item;qty', in any order -- and
 *          no column is a key, 'apple;1' stands four times.
 *
 * report   the stock, as '##! table key=0 sep={;}', and the same rows
 *          written to 'stock.csv': 'output' names the file, hwut reads it
 *          after the run and compares it with its own GOOD. Then the frame
 *          log of the shop's tests: what 'on_before_test' and 'on_after_test'
 *          found around the delivery and the sale ('##! potpourri': which
 *          ran first is free), and before this report.
 *
 * deliver  (no choice -- 'execute' of 'delivery.json' calls it) books a
 *          delivery note: every line on the stock and into the journal.
 * ______________________________________________________________________________
 */
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Threading;

static class Shop
{
    //  THE DIRECTORY THIS PROGRAM STANDS IN: the parent of its 'shop.out/'.
    static readonly string HERE         = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, ".."));
    static readonly string STOCK_PATH   = Path.Combine(HERE, "TMP", "stock.txt");
    static readonly string JOURNAL_PATH = Path.Combine(HERE, "TMP", "journal.txt");
    static readonly string LOG_PATH     = Path.Combine(HERE, "TMP", "frame.log");

    //  What each clerk sells, one item per sale.
    static readonly (string name, string[] itemList)[] CLERK = [("anna", ["apple", "apple", "pear"]), ("ben", ["apple", "plum"]), ("chloe", ["apple"])];

    /// RETURN: Dictionary, the quantity of every item in stock.
    ///         Exits 1 where there is no stock: 'on_entry' writes it.
    static Dictionary<string, int> StockRead()
    {
        if (!File.Exists(STOCK_PATH))
        {
            Console.Error.WriteLine($"shop.cs: no {STOCK_PATH} -- 'on_entry' writes it; by hand: 'hwut.execute fixture open'");
            Environment.Exit(1);
        }
        return File.ReadLines(STOCK_PATH).Select(line => line.Split(' ')).ToDictionary(word => word[0], word => int.Parse(word[1]));
    }

    /// RETURN: nothing; the stock of 'item' is changed by 'delta', the movement
    ///         journalled as from 'source' and logged on stderr. Throws
    ///         KeyNotFoundException where the shop has no such item; nothing is
    ///         changed then.
    ///
    /// READ, CHANGE, WRITE BACK: who calls it sees to it that nobody else does so
    /// meanwhile -- the clerks by their mutex, two test runs by 'collision'.
    static void Move(string item, int delta, string source)
    {
        Dictionary<string, int> stock = StockRead();
        stock[item] = stock[item] + delta;
        File.WriteAllText(STOCK_PATH, string.Concat(stock.Select(row => $"{row.Key} {row.Value}\n")));
        string movement = $"{item} {delta:+0;-0} {source}";
        File.AppendAllText(JOURNAL_PATH, movement + "\n");
        Console.Error.WriteLine("moved: " + movement);
    }

    /// RETURN: nothing; the delivery note in 'path' was booked and printed.
    static void Deliver(string path)
    {
        using JsonDocument text = JsonDocument.Parse(File.ReadAllText(path));
        JsonElement note = text.RootElement;
        string      name = note.GetProperty("note").GetString();
        var lineList = note.GetProperty("lines").EnumerateArray()
                           .Select(line => (item: line.GetProperty("item").GetString(), qty: line.GetProperty("qty").GetInt32())).ToList();
        foreach ((string item, int qty) in lineList) Move(item, qty, name);
        Console.WriteLine($"delivery note {name} from {note.GetProperty("supplier").GetString()}:");
        foreach ((string item, int qty) in lineList) Console.WriteLine($"    {item,-6} +{qty}");
    }

    /// RETURN: nothing; three clerks sold at once; every sale is printed.
    static void Sell()
    {
        var saleList = new List<string>();
        var mutex    = new Lock();
        StockRead();                         // exits here where there is no shop
        Thread[] pool = CLERK.Select(clerk => new Thread(() =>
        {
            foreach (string item in clerk.itemList)
            {
                lock (mutex)
                {
                    Move(item, -1, clerk.name);
                    saleList.Add(item + ";1");
                }
            }
        })).ToArray();
        foreach (Thread t in pool) t.Start();
        foreach (Thread t in pool) t.Join();
        Console.WriteLine("sales, item;qty -- in the order the clerks booked them:");
        Console.WriteLine("##! table unordered sep={;}");
        foreach (string row in saleList) Console.WriteLine(row);
        Console.WriteLine("####");
    }

    /// RETURN: nothing; the stock and the frame log were printed, 'stock.csv'
    ///         written.
    static void Report()
    {
        string[] row = StockRead().OrderBy(r => r.Value).ThenBy(r => r.Key, StringComparer.Ordinal).Select(r => $"{r.Key};{r.Value}").ToArray();
        File.WriteAllText(Path.Combine(HERE, "stock.csv"), "item;qty\n" + string.Concat(row.Order(StringComparer.Ordinal).Select(r => r + "\n")));
        Console.WriteLine("stock, item;qty (also written to stock.csv):");
        Console.WriteLine("##! table key=0 sep={;}");
        foreach (string r in row) Console.WriteLine(r);
        Console.WriteLine("####");
        ILookup<bool, string> log = File.ReadLines(LOG_PATH).Select(line => line.TrimEnd()).ToLookup(line => line.Contains("shop.cs report"));
        Console.WriteLine("the frame, around the delivery and the sale:");
        Console.WriteLine("##! potpourri");
        foreach (string line in log[false]) Console.WriteLine(line);
        Console.WriteLine("####");
        foreach (string line in log[true]) Console.WriteLine(line);
    }

    static int Main(string[] args)
    {
        switch (args.FirstOrDefault())
        {
            case "deliver" when args.Length > 1: Deliver(args[1]); break;
            case "sell":                         Sell();           break;
            case "report":                       Report();         break;
            default: Console.WriteLine("choices: sell, report"); return 1;
        }
        Console.WriteLine("<hwut-end>");
        return 0;
    }
}
