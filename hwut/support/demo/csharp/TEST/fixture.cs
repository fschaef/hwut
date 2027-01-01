/* ______________________________________________________________________________
 * THE SHOP'S FIXTURE -- no test, a helper the directory's 'hwut.conf' calls.
 *
 *     fixture.exe open           a fresh 'TMP/stock.txt', stocked as below,
 *                                an empty 'TMP/journal.txt' and an empty
 *                                'TMP/frame.log' ('on_entry', and
 *                                'hwut.execute fixture open')
 *     fixture.exe close          the three removed ('on_exit')
 *     fixture.exe check <when> <app> [<choice>]
 *                                 'when' is 'before' or 'after': whether the
 *                                 stock adds up around the test run '<app>
 *                                 <choice>', appended to 'TMP/frame.log'
 *                                 ('on_before_test', 'on_after_test')
 *
 * 'hwut.conf' passes '<app>' and '<choice>' as '$HWUT_TEST $HWUT_CHOICE',
 * which hwut sets for the run the check stands around; a test without
 * choices has none. 'check' concerns the shop's tests alone. The stock
 * ADDS UP where every item's quantity is its opening quantity plus every
 * movement of the journal. 'check' needs no lock:
 * hwut runs it inside the test run it stands around, and 'collision'
 * keeps the shop's two writers apart.
 *
 * 'make fixture.exe' builds it -- 'on_entry' does, before it opens the shop.
 * ______________________________________________________________________________
 */
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;

static class Fixture
{
    //  THE DIRECTORY THIS PROGRAM STANDS IN: the parent of its 'fixture.out/'.
    static readonly string HERE         = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, ".."));
    static readonly string STOCK_PATH   = Path.Combine(HERE, "TMP", "stock.txt");      // 'item quantity'
    static readonly string JOURNAL_PATH = Path.Combine(HERE, "TMP", "journal.txt");    // 'item change source'
    static readonly string LOG_PATH     = Path.Combine(HERE, "TMP", "frame.log");
    static readonly (string item, int qty)[] OPENING = [("apple", 10), ("pear", 5), ("plum", 5)];
    static readonly string[] SHOP_TEST = ["delivery.json", "shop.cs"];

    /// RETURN: nothing; the opening stock, an empty journal and an empty log
    ///         were written.
    static void OpenShop()
    {
        Directory.CreateDirectory(Path.Combine(HERE, "TMP"));
        File.WriteAllText(STOCK_PATH, string.Concat(OPENING.Select(row => $"{row.item} {row.qty}\n")));
        File.WriteAllText(JOURNAL_PATH, "");
        File.WriteAllText(LOG_PATH, "");
    }

    /// RETURN: nothing; stock, journal and log are removed.
    static void CloseShop()
    {
        foreach (string path in new[] { STOCK_PATH, JOURNAL_PATH, LOG_PATH }) File.Delete(path);
    }

    /// RETURN: bool, true, if every item's stock is its opening quantity plus its
    ///         journal's movements; false, else.
    static bool AddsUp()
    {
        Dictionary<string, int> got = File.ReadLines(STOCK_PATH).Select(line => line.Split(' ')).ToDictionary(w => w[0], w => int.Parse(w[1]));
        ILookup<string, int> movement = File.ReadLines(JOURNAL_PATH).Select(line => line.Split(' ')).ToLookup(w => w[0], w => int.Parse(w[1]));
        return OPENING.All(row => got.GetValueOrDefault(row.item) == row.qty + movement[row.item].Sum());
    }

    /// RETURN: nothing; one line is appended to the log for a shop test run.
    static void Check(string when, string test, string choice)
    {
        if (!SHOP_TEST.Contains(test)) return;
        File.AppendAllText(LOG_PATH, $"{when,-6} {(test + " " + choice).Trim(),-15} {(AddsUp() ? "stock adds up" : "STOCK BROKEN")}\n");
    }

    static int Main(string[] args)
    {
        switch (args.FirstOrDefault())
        {
            case "open":                          OpenShop(); return 0;
            case "close":                         CloseShop(); return 0;
            case "check" when args.Length >= 3:   Check(args[1], args[2], args.ElementAtOrDefault(3) ?? ""); return 0;
        }
        Console.Error.WriteLine("usage: fixture.exe open | close | check before|after <app> <choice>");
        return 2;
    }
}
