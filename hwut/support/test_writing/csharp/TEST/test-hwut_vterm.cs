/* @hwut {
 *     title:      "A terminal's screen read by a test: libvterm through P/Invoke."
 *     tools:      ["dev.dotnet", "dev.libvterm"]
 *     build      { framework: "make", target: "%.exe" }
 *     execute:    "%( dev.sh ./%.exe )"
 *     choices {
 *         attributes { requirements: ["test_writing_support.csharp.vterm"] }
 *         colours    { requirements: ["test_writing_support.csharp.vterm"] }
 *         events     { requirements: ["test_writing_support.csharp.vterm"] }
 *         keys       { requirements: ["test_writing_support.csharp.vterm"] }
 *         missing    { requirements: ["test_writing_support.csharp.vterm"] }
 *         regions    { requirements: ["test_writing_support.csharp.vterm"] }
 *         screen     { requirements: ["test_writing_support.csharp.vterm"] }
 *         text       { requirements: ["test_writing_support.csharp.vterm"] }
 *         unnoticed  { requirements: ["test_writing_support.csharp.vterm"] }
 *     }
 *     interactive: true
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: The C# port of 'python/TEST/test-hwut_vterm.py', choice for choice,
 *          held against its GOOD files by '.link'. WANTS libvterm -- found at
 *          run time, no header needed to build. The two APPLICATIONS a terminal
 *          runs here are the Python test's, unchanged, run by 'python3 -c':
 *          they are the system under test, and what they print is in the shared
 *          GOOD files.
 * _____________________________________________________________________________
 */
using System;
using System.Collections.Generic;
using System.Linq;
using Hwut;

static class TestHwutVterm
{
    const string ESC = "\x1b";

    /// RETURN: string, 'text', or '(none)' where it is empty.
    static string OrNone(string text) => text.Length == 0 ? "(none)" : text;

    /// RETURN: nothing; every row that holds something, framed, then the cursor.
    static void Shown(Screen screen)
    {
        List<string> lineList = screen.LineList();
        for (int row = 0; row < lineList.Count; ++row)
            if (lineList[row].Length > 0) Console.WriteLine($"    {row} |{lineList[row]}|");
        Console.WriteLine("    cursor " + screen.Cursor());
    }

    /// RETURN: Action, 'function' run on a library that is there; one line where
    ///         it is not.
    static Action Probe(Action function) => () =>
    {
        try { function(); }
        catch (LibraryMissing error) { Console.WriteLine("NOT PROBED: " + error.Message); }
    };

    static void RunText()
    {
        using (var screen = new Screen(4, 12))
        {
            Console.WriteLine("-- plain, then carriage return and line feed");
            screen.Feed("hello\r\nworld");
            Shown(screen);
        }
        using (var screen = new Screen(4, 12))
        {
            Console.WriteLine("-- UTF-8: two bytes, one cell; a wide character, two");
            screen.Feed("ä日x");
            Shown(screen);
            for (int column = 0; column < 4; ++column)
            {
                Cell cell = screen.Cell(0, column);
                Console.WriteLine($"    column {column}: {PyText.StrRepr(cell.Text),-6} width {cell.Width}");
            }
        }
        using (var screen = new Screen(3, 5))
        {
            Console.WriteLine("-- seven characters on five columns: the line wraps");
            screen.Feed("abcdefg");
            Shown(screen);
        }
        using (var screen = new Screen(2, 4))
        {
            Console.WriteLine("-- a str is sent as UTF-8; the bytes taken are counted");
            Console.WriteLine("    taken: " + screen.Feed("aä"));
            Console.WriteLine("-- a place off the screen");
            try { screen.Cell(2, 0); }
            catch (IndexOutOfRangeException error) { Console.WriteLine("    IndexError: " + error.Message); }
        }
    }

    static void RunScreen()
    {
        using var screen = new Screen(5, 20);
        Console.WriteLine("-- three lines, then '<esc>[2;4H' (it counts from 1) and 'X'");
        screen.Feed("first line\r\nsecond line\r\nthird line");
        screen.Feed(ESC + "[2;4H" + "X");
        Shown(screen);
        Console.WriteLine("-- erase to the end of that line");
        screen.Feed(ESC + "[K");
        Shown(screen);
        Console.WriteLine("-- clear the screen, home, one word");
        screen.Feed(ESC + "[2J" + ESC + "[H" + "clean");
        Shown(screen);
    }

    static void RunAttributes()
    {
        using var screen = new Screen(3, 20);
        foreach ((string name, string code) in Vterm.ATTRIBUTE_SGR_DB) screen.Feed($"{ESC}[{code}m{name[0]}{ESC}[0m");
        Console.WriteLine("-- one cell per attribute, set by its own code");
        int column = 0;
        foreach ((string name, _) in Vterm.ATTRIBUTE_SGR_DB)
        {
            Cell cell = screen.Cell(0, column++);
            //  'conceal' IS NOT KNOWN TO EVERY LIBRARY: said, not pinned.
            string said = name == "conceal" ? "conceal, or (none) on libvterm 0.1" : OrNone(cell.AttributeText);
            Console.WriteLine("    " + PyText.StrRepr(cell.Text) + "  " + said);
        }
        Console.WriteLine("-- bold, underline and reverse at once; then reset");
        screen.Feed("\r\n" + ESC + "[1;4;7mA" + ESC + "[0mB");
        for (int at = 0; at < 2; ++at)
        {
            Cell cell = screen.Cell(1, at);
            Console.WriteLine("    " + PyText.StrRepr(cell.Text) + "  " + OrNone(cell.AttributeText));
        }
        Console.WriteLine("-- double underline (SGR 21) is underlined");
        screen.Feed(ESC + "[21mD");
        Console.WriteLine("    " + PyText.StrRepr("D") + "  " + screen.Cell(1, 2).AttributeText);
    }

    static void RunColours()
    {
        using var screen = new Screen(2, 20);
        screen.Feed("d" + ESC + "[31mr" + ESC + "[0m" + ESC + "[38;5;196mp" + ESC + "[0m" + ESC + "[38;2;10;20;30mt" + ESC + "[0m");
        screen.Feed(ESC + "[48;2;1;2;3mb" + ESC + "[0m");
        string[] what = ["default", "indexed 31", "palette 196", "direct 10;20;30", "background 1;2;3"];
        for (int column = 0; column < what.Length; ++column)
        {
            Cell cell = screen.Cell(0, column);
            string said = "fg " + PyText.Repr(cell.Foreground) + "  bg " + PyText.Repr(cell.Background);
            //  THE EIGHT NAMED COLOURS ARE THE LIBRARY'S OWN PALETTE: that one is
            //  a colour and mostly red is the claim, not its shade.
            if (what[column] == "indexed 31" && cell.Foreground is var (red, green, blue))
                said = "fg mostly red: " + PyText.Bool(red > 2 * Math.Max(green, blue));
            Console.WriteLine($"    {what[column],-18} {PyText.StrRepr(cell.Text)}  {said}");
        }
    }

    //  THE APPLICATIONS UNDER OBSERVATION -- the Python test's own, word for
    //  word: the system under test is the same, so the GOOD files can be.
    const string SEEING_APP = """

        import os, sys, tty, termios
        print("streams are terminals: %s %s %s"
              % (sys.stdin.isatty(), sys.stdout.isatty(), sys.stderr.isatty()))
        try:    os.close(os.open("/dev/tty", os.O_RDWR)); print("controlling terminal: yes")
        except OSError: print("controlling terminal: no")
        print("size: %d columns, %d rows" % tuple(os.get_terminal_size()))
        print("TERM=%s COLUMNS=%s" % (os.environ.get("TERM"), os.environ.get("COLUMNS")))
        old = termios.tcgetattr(0); tty.setraw(0)
        sys.stdout.write("\x1b[6;9H\x1b[6n"); sys.stdout.flush()
        reply = b""
        while not reply.endswith(b"R"): reply += os.read(0, 1)
        sys.stdout.write("\r\x1b[7;1Hthe terminal answered: %r" % reply); sys.stdout.flush()
        while True:
            key = os.read(0, 32)
            sys.stdout.write("\x1b[9;1H\x1b[Kread: %r" % key); sys.stdout.flush()
            if key == b"q": break
        termios.tcsetattr(0, termios.TCSADRAIN, old)
        print("\r\nleaving"); sys.exit(3)

        """;

    const string DRAWING_APP = """

        import os, sys, tty, termios
        old = termios.tcgetattr(0); tty.setraw(0)
        count, foot = 0, "q=quit"
        def draw():
            out = "\x1b[2J\x1b[1;1H\x1b[7m the head \x1b[0m"
            out += "\x1b[3;1Hcount: %d\x1b[4;1H(press n)" % count
            out += "\x1b[8;1H%s" % foot
            sys.stdout.write(out); sys.stdout.flush()
        draw()
        while True:
            key = os.read(0, 1)
            if   key == b"n": count += 1
            elif key == b"f": foot = "q=quit  f=pressed"
            elif key == b"q": break
            draw()
        termios.tcsetattr(0, termios.TCSADRAIN, old)

        """;

    static string[] Python(string program) => ["python3", "-c", program];

    static void RunUnnoticed()
    {
        Dictionary<string, string> environment = Terminal.OwnEnvironment();
        environment["COLUMNS"] = "300";
        using var terminal = new Terminal(10, 44);
        bool running = terminal.Run(Python(SEEING_APP), environment);
        Console.WriteLine("-- still running after its first screen: " + PyText.Bool(running));
        Shown(terminal);
        terminal.Send("q");
        Console.WriteLine("-- after 'q': exit status " + terminal.Wait());
        Shown(terminal);
    }

    static void RunKeys()
    {
        using var terminal = new Terminal(10, 44);
        string pressed = "(start)";
        terminal.Region("read", 8);
        terminal.OnChange += (name, lineList) => Console.WriteLine($"    {pressed,-22} {lineList[0]}");
        terminal.Run(Python(SEEING_APP));
        foreach (string[] key in new string[][] { ["up"], ["enter"], ["tab"], ["escape"], ["f5"], ["delete"],
                                                  ["c", "ctrl"], ["x", "alt"], ["up", "shift"] })
        {
            pressed = string.Join(" ", key.Reverse());
            terminal.Press(key[0], key[1..]);
        }
        pressed = "send 'ä'";
        terminal.Send("ä");
        pressed = "send 'q'";
        terminal.Send("q");
        terminal.Wait();
    }

    static void RunRegions()
    {
        //  A LONGER PAUSE THAN THE DEFAULT: three redraws typed at once must be
        //  ONE report on a loaded machine too.
        using var terminal = new Terminal(8, 30, settleS: 0.3);
        terminal.Region("head", 0);
        terminal.Region("body", 2, rowN: 2);
        terminal.Region("foot", -1);
        terminal.OnChange += (name, lineList) => Console.WriteLine($"    changed  {name,-5} {PyText.Repr(lineList)}");
        Console.WriteLine("-- run");
        terminal.Run(Python(DRAWING_APP));
        foreach ((string label, string text) in new[] { ("'n'", "n"), ("'n'", "n"), ("'r': a redraw, nothing new", "r"), ("'f'", "f"),
                                                        ("'nnn', typed at once", "nnn"), ("'q'", "q") })
        {
            Console.WriteLine("-- " + label);
            terminal.Send(text);
        }
        int? status = terminal.Wait();
        Console.WriteLine($"-- exit status {status}; a region asked by name: {PyText.Repr(terminal.RegionText("body"))}");
        try { terminal.RegionText("nosuch"); }
        catch (KeyNotFoundException error) { Console.WriteLine("-- no such region: KeyError " + error.Message); }
    }

    static void RunEvents()
    {
        using var terminal = new Terminal(4, 20);
        terminal.OnEvent += told => Console.WriteLine("    " + told);
        foreach ((string label, string text) in new[] { ("'ab'", "ab"), ("a line feed and 'c'", "\r\nc"),
                                                        ("the cursor to row 4, hidden", ESC + "[4;1H" + ESC + "[?25l"),
                                                        ("the alternate screen", ESC + "[?1049h"), ("the bell", "\a"),
                                                        ("nothing that draws: a reset of attributes", ESC + "[0m") })
        {
            Console.WriteLine("-- fed: " + label);
            terminal.Feed(text);
        }
        Console.WriteLine("-- asked where the cursor is, nobody running: the answer waits");
        terminal.Feed(ESC + "[2;5H" + ESC + "[6n");
        Console.WriteLine("    answer() = " + PyText.BytesRepr(terminal.Answer()));
        Console.WriteLine("-- a key pressed with nobody running");
        terminal.Press(0, "f1");
        Console.WriteLine("    answer() = " + PyText.BytesRepr(terminal.Answer()));
    }

    static void RunMissing()
    {
        Environment.SetEnvironmentVariable(Vterm.LIBRARY_VARIABLE, "/nowhere/libvterm.so");
        Vterm.ResetLibrary();
        try
        {
            using var screen = new Screen();
            Console.WriteLine("a Screen stands on a library that is not there");
        }
        catch (LibraryMissing error)
        {
            //  THE SYSTEM'S OWN WORDS for the failed load are left out; what this
            //  module says -- the line, and the way to install -- stands.
            string[] lineList = error.Message.Split('\n');
            Console.WriteLine("LibraryMissing: " + lineList[0].Split(" -- ")[0]);
            foreach (string line in lineList.Skip(1)) Console.WriteLine(line);
        }
    }

    static int Main(string[] args) =>
        new HwutRunner(args, "A terminal's screen read by a test: libvterm through P/Invoke.")
            .Choice("text",       Probe(RunText))
            .Choice("screen",     Probe(RunScreen))
            .Choice("attributes", Probe(RunAttributes))
            .Choice("colours",    Probe(RunColours))
            .Choice("unnoticed",  Probe(RunUnnoticed))
            .Choice("keys",       Probe(RunKeys))
            .Choice("regions",    Probe(RunRegions))
            .Choice("events",     Probe(RunEvents))
            .Choice("missing",    RunMissing)
            .Run();
}
