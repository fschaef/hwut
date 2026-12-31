/* ______________________________________________________________________________
 * THE SHOP'S FIXTURE -- no test, a helper the directory's 'hwut.conf' calls.
 *
 *     fixture.exe open            a fresh 'TMP/shop.db', stocked as below, and
 *                                 an empty 'TMP/frame.log' ('on_entry', and
 *                                 'hwut.execute fixture open')
 *     fixture.exe close           both removed ('on_exit')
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
 * movement of the journal.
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
    static readonly string HERE     = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, ".."));
    static readonly string DB_PATH  = Path.Combine(HERE, "TMP", "shop.db");
    static readonly string LOG_PATH = Path.Combine(HERE, "TMP", "frame.log");
    static readonly (string item, int qty)[] OPENING = [("apple", 10), ("pear", 5), ("plum", 5)];
    static readonly string[] SHOP_TEST = ["delivery.json", "shop.cs"];

    /// RETURN: nothing; a fresh, stocked database and an empty log were written.
    static void OpenShop()
    {
        Directory.CreateDirectory(Path.GetDirectoryName(DB_PATH));
        CloseShop();
        using (var db = new Sqlite(DB_PATH))
        {
            db.Execute("BEGIN");
            db.Execute("CREATE TABLE opening (item TEXT PRIMARY KEY, qty INTEGER)");
            db.Execute("CREATE TABLE stock   (item TEXT PRIMARY KEY, qty INTEGER)");
            db.Execute("CREATE TABLE journal (item TEXT, delta INTEGER, source TEXT)");
            foreach ((string item, int qty) in OPENING)
            {
                db.Execute("INSERT INTO opening VALUES (?, ?)", item, qty);
                db.Execute("INSERT INTO stock   VALUES (?, ?)", item, qty);
            }
            db.Execute("COMMIT");
        }
        File.WriteAllText(LOG_PATH, "");
    }

    /// RETURN: nothing; the database and the log are removed.
    static void CloseShop()
    {
        File.Delete(DB_PATH);
        File.Delete(LOG_PATH);
    }

    /// RETURN: bool, true, if every item's stock is its opening quantity plus its
    ///         journal's movements; false, else.
    static bool AddsUp()
    {
        using var db = new Sqlite(DB_PATH);
        return db.Query("SELECT o.item, o.qty + COALESCE(SUM(j.delta), 0), s.qty"
                        + "  FROM opening o JOIN stock s ON s.item = o.item"
                        + "  LEFT JOIN journal j ON j.item = o.item GROUP BY o.item")
                 .All(row => row[1].Equals(row[2]));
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
