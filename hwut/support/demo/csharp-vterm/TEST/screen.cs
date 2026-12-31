/* @hwut {
 *     title:     "Demo: a terminal program's screen, as a person sees it"
 *     tools:     ["dev.dotnet", "dev.libvterm"]
 *     build     { framework: "make", target: "%.exe" }
 *     execute:   "%( dev.sh ./%.exe %{choice} )"
 *     tolerance { regions:    false
 *                 comment:    false
 *                 whitespace: false }
 *     choices {
 *         open   { requirements: ["$p.screen.terminal_screen", "$p.screen.as_seen"] }
 *         scroll { requirements: ["$p.screen.terminal_screen", "$p.screen.as_seen"] }
 *     }
 * }
 * ______________________________________________________________________________
 * SUBJECT  the screen of 'viewer.cs', a full-screen file viewer, run in a
 *          terminal of 9 rows and 40 columns and driven by its keys.
 * REQUIREMENT  The viewer shows a title bar in reverse video, the file's lines
 *              as they fit, and a status line -- the keys flush left, the lines
 *              shown flush right; 'j' and the down key go one line further,
 *              'k' one back.
 *
 * 'Terminal' runs the viewer ('viewer.exe', which the Makefile builds
 * with this test) on a pseudo-terminal: the viewer cannot tell it from a
 * real one. The test PRESSES KEYS and is told what CHANGED: three regions
 * are declared -- title, body, status -- and after every key, once the
 * viewer has gone quiet, each region whose text changed is printed. A
 * redraw that changes nothing is not told: the title is told once.
 *
 * THE SCREEN IS COMPARED AS A PERSON SEES IT -- three tolerances switched
 * off, in the header:
 *
 *     regions = false     the file shown is a GOOD file of hwut, with a
 *                         '##! potpourri' ... '####' block. On this screen
 *                         those are characters, not a region to open.
 *     comment = false     '## ...' lines are characters too, not notes.
 *     whitespace = false  the status line's two halves stand flush left and
 *                         flush right: every blank between them counts. A
 *                         half moved by one column is red. (A line's leading
 *                         and trailing blanks are stripped all the same.)
 *
 * libvterm must be installed ('apt install libvterm0'); where it is not, the
 * test prints why and probes nothing -- its output differs from GOOD and the
 * reason stands in the difference.
 *
 * CHOICES  open    the viewer opened, then quit.
 *          scroll  down, down, 'j', then 'k': three lines on, one back.
 * ______________________________________________________________________________
 */
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Hwut;

static class ScreenOfViewer
{
    //  THE DIRECTORY THIS TEST STANDS IN: the parent of its 'screen.out/'.
    static readonly string HERE = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, ".."));
    const string SAMPLE = """
        ## demo.py race -- three workers
        start
        ##! potpourri
        worker B done: 5 jobs
        worker A done: 3 jobs
        worker C done: 2 jobs
        ####
        all joined
        ## the order between the markers is
        ## free; the lines are not.

        """;

    /// RETURN: nothing; the viewer ran on the sample, 'key's were pressed, the
    ///         viewer quit, and what changed after each step is printed.
    static void View(params string[] key)
    {
        string path = Path.Combine(HERE, "TMP", "race.txt");
        Directory.CreateDirectory(Path.GetDirectoryName(path));
        File.WriteAllText(path, SAMPLE);
        using var terminal = new Terminal(9, 40);
        terminal.Region("title",  0);
        terminal.Region("body",   1, rowN: 7);
        terminal.Region("status", -1);
        //  One region that changed, its rows as they stand on the screen, from
        //  the first column.
        terminal.OnChange += (name, lineList) => Console.WriteLine("-- " + name + "\n" + string.Join("\n", lineList));
        Console.WriteLine("> viewer.exe race.txt");
        terminal.Run([Path.Combine(HERE, "viewer.exe"), path]);
        string attribute = terminal.Cell(0, 1).AttributeText;
        Console.WriteLine("title bar: " + (attribute.Length == 0 ? "plain" : attribute));
        foreach (string each in key)
        {
            Console.WriteLine("> " + each);
            if (each.Length == 1) terminal.Send(each); else terminal.Press(each);
        }
        terminal.Send("q");
        Console.WriteLine("> q -- exit status " + terminal.Wait());
    }

    static int Main(string[] args)
    {
        try
        {
            switch (args.FirstOrDefault())
            {
                case "open":   View(); break;
                case "scroll": View("down", "down", "j", "k"); break;
                default:       Console.WriteLine("choices: open, scroll"); return 1;
            }
        }
        catch (LibraryMissing error) { Console.WriteLine(error.Message); return 1; }
        Console.WriteLine("<hwut-end>");
        return 0;
    }
}
