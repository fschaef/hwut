/* ______________________________________________________________________________
 * A TERMINAL FILE VIEWER -- the program 'screen.cs' tests; no test itself.
 *
 *     viewer.exe <file>           ('make viewer.exe' builds it)
 *
 * Full screen, on the terminal's alternate screen: a title bar (reverse
 * video), as many lines of the file as fit, and a status line: the keys
 * flush left, the lines shown flush right. Keys: 'j' or down one line
 * further, 'k' or up one line back, 'q' quits.
 *
 * THE TERMINAL IS WRITTEN AS BYTES, and read as keys: 'Console.ReadKey' takes
 * it raw, without an echo, and knows the arrows. .NET writes the keypad mode
 * ('ESC [?1h ESC =') when a program first reads a key -- it draws nothing.
 * ______________________________________________________________________________
 */
using System;
using System.IO;
using System.Linq;
using System.Text;

static class Viewer
{
    /// RETURN: nothing; the whole screen is drawn with the file's line 'top'
    ///         first, after 'before' -- in ONE write: a screen that stood half
    ///         drawn for a moment would be seen half drawn.
    static void Draw(Stream output, string before, string name, string[] line, int top, int rowN, int columnN)
    {
        string[] shown = line.Skip(top).Take(rowN - 2).ToArray();
        var text = new StringBuilder(before).Append("\x1b[H\x1b[2J\x1b[7m").Append((" " + name).PadRight(columnN)[..columnN]).Append("\x1b[0m\r\n");
        foreach (string each in shown) text.Append(each[..Math.Min(columnN, each.Length)]).Append("\r\n");
        for (int i = shown.Length; i < rowN - 2; ++i) text.Append("\r\n");
        const string KEYS = "j k q";
        string where = $"lines {top + 1}-{top + shown.Length} of {line.Length}";
        text.Append($"\x1b[{rowN};1H").Append(KEYS).Append(where.PadLeft(columnN - 1 - KEYS.Length));
        output.Write(Encoding.UTF8.GetBytes(text.ToString()));
        output.Flush();
    }

    static int Main(string[] args)
    {
        string[] line   = File.ReadAllLines(args[0]);
        int      rowN   = Console.WindowHeight, columnN = Console.WindowWidth, top = 0;
        string   before = "\x1b[?1049h";            // the alternate screen, with the first draw
        using Stream output = Console.OpenStandardOutput();
        try
        {
            while (true)
            {
                Draw(output, before, Path.GetFileName(args[0]), line, top, rowN, columnN);
                before = "";
                ConsoleKeyInfo key = Console.ReadKey(intercept: true);
                if (key.KeyChar == 'q') return 0;
                if (key.KeyChar == 'j' || key.Key == ConsoleKey.DownArrow) top = Math.Min(top + 1, Math.Max(0, line.Length - (rowN - 2)));
                if (key.KeyChar == 'k' || key.Key == ConsoleKey.UpArrow)   top = Math.Max(top - 1, 0);
            }
        }
        finally { output.Write("\x1b[?1049l"u8); output.Flush(); }
    }
}
