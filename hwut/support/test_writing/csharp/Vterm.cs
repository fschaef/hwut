// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//_____________________________________________________________________________
//
// PURPOSE: A TERMINAL'S SCREEN, READ BY A TEST -- the port of
//          'python/hwut_vterm.py' (README-hwut_vterm.txt), over libvterm.
//
//     using var screen = new Screen(24, 80);
//     screen.Feed("\x1b[1mbold\x1b[0m plain");
//     screen.Line(0);                  // "bold plain"
//     screen.Cell(0, 0).BoldF;         // true
//     screen.Cursor();                 // (0, 10)
//
//     using var terminal = new Terminal(24, 80);
//     terminal.Region("foot", -1);
//     terminal.OnChange += (name, lineList) => Console.WriteLine(name + " " + lineList[0]);
//     terminal.Run(["my-app"]);
//     terminal.Press("down");
//     terminal.Send("q");
//     Console.WriteLine(terminal.Wait());
//
// THE LIBRARY IS FOUND, NOT SHIPPED: the file HWUT_LIBVTERM names, else the
// system's 'libvterm.so.0' (Debian: 'libvterm0'). Where neither loads, a Screen
// throws 'LibraryMissing', whose text says how to install it.
//
// THE CELL'S LAYOUT IS MEASURED, NOT ASSUMED: libvterm's 'VTermScreenCell'
// changed between versions. Once per library a scratch terminal is fed one
// attribute at a time, and the bit or the bytes that changed are where that
// attribute stands.
//_____________________________________________________________________________
#nullable disable
using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using Hwut.Native;

namespace Hwut
{
    /// 'libvterm' WAS NOT FOUND. Its message is Python's text: what is wrong,
    /// then how to install the library.
    public class LibraryMissing(string message) : Exception(message) { }

    /// ONE CELL OF THE SCREEN, AS PLAIN VALUES. 'Text' is what stands in it --
    /// "" for a cell nothing was written to, and for the right half of a wide
    /// character. 'Foreground' and 'Background' are (red, green, blue), or null
    /// where the cell wears the terminal's default.
    public sealed record Cell(string Text, int Width, bool BoldF, bool ItalicF, bool UnderlineF, bool BlinkF, bool ReverseF,
                              bool ConcealF, bool StrikeF, (int Red, int Green, int Blue)? Foreground,
                              (int Red, int Green, int Blue)? Background)
    {
        /// The attributes that are set, by name, in the order of
        /// 'Vterm.ATTRIBUTE_SGR_DB', separated by blanks -- 'bold reverse'.
        public string AttributeText => string.Join(" ", Vterm.ATTRIBUTE_SGR_DB.Select(e => e.name).Zip(
            [BoldF, ItalicF, UnderlineF, BlinkF, ReverseF, ConcealF, StrikeF]).Where(e => e.Second).Select(e => e.First));
    }

    /// ONE THING THE TERMINAL DID, as libvterm reports it (the RAW layer).
    ///
    ///     Kind  "damage"    rows 'Row'..'RowEnd' and columns 'Column'..
    ///                       'ColumnEnd' changed, the ends EXCLUDED
    ///           "cursor"    the cursor stands at ('Row', 'Column'); 'Value' (a
    ///                       bool) says whether it is visible
    ///           "property"  the property 'Name' is now 'Value' (an int; null
    ///                       where the value is a text)
    ///           "bell"      the bell rang
    /// Fields a kind does not use are null.
    public sealed record VtermEvent(string Kind, int? Row = null, int? Column = null, int? RowEnd = null, int? ColumnEnd = null,
                                    string Name = null, object Value = null)
    {
        /// RETURN: string, the event on one line, as Python's test prints it.
        public override string ToString() => Kind switch
        {
            "damage"   => $"damage    rows {Row}..{RowEnd}  columns {Column}..{ColumnEnd}",
            "cursor"   => $"cursor    ({Row}, {Column}){(Value is true ? "" : "  hidden")}",
            "property" => $"property  {Name} = {PyText.Str(Value)}",
            _          => Kind,
        };
    }

    /// THE LIBRARY, loaded once and measured once, and the tables a test presses
    /// keys and reads attributes by.
    public static class Vterm
    {
        /// THE ENVIRONMENT VARIABLE that names the library's file.
        public const string LIBRARY_VARIABLE = "HWUT_LIBVTERM";

        //  WHAT IS THE SAME IN EVERY VERSION: six code points of four bytes, then
        //  the width; everything behind them is measured.
        internal const int CHARS_BYTE_N = 24, CELL_BYTE_N = 128;

        /// THE ATTRIBUTES A CELL IS ASKED FOR, each with the SGR code that sets
        /// it -- in this order everywhere.
        public static readonly (string name, string code)[] ATTRIBUTE_SGR_DB = [
            ("bold", "1"), ("italic", "3"), ("underline", "4"), ("blink", "5"), ("reverse", "7"), ("conceal", "8"), ("strike", "9")];

        /// WHAT A PERSON IS TOLD where the library is not found.
        public const string INSTALL_HINT =
            "HINT: install the library, or name its file:\n"
            + "    Debian, Ubuntu   apt install libvterm0\n"
            + "    Fedora           dnf install libvterm\n"
            + "    Arch             pacman -S libvterm\n"
            + "    macOS            brew install libvterm\n"
            + "    elsewhere        export " + LIBRARY_VARIABLE + "=<path>/libvterm.so\n"
            + "    or work inside   hwut.dev.podman.enter   (the image holds it)";

        /// THE PROPERTIES A TERMINAL REPORTS, by libvterm's number; the two whose
        /// value is a text (4, 5) are not carried.
        internal static readonly string[] PROPERTY_NAME = ["", "cursor-visible", "cursor-blink", "alternate-screen", "title",
                                                           "icon-name", "reverse-video", "cursor-shape", "mouse", "focus-report"];
        internal static readonly int[]    PROPERTY_PLAIN = [1, 2, 3, 6, 7, 8, 9];

        /// THE KEYS THAT ARE NOT A CHARACTER, by the name a test presses them
        /// under ('VTermKey'; function keys 'f1'..'f12' stand at 256 + n).
        public static readonly IReadOnlyDictionary<string, int> KEY_DB =
            new[] { "enter", "tab", "backspace", "escape", "up", "down", "left", "right", "insert", "delete", "home", "end", "pageup", "pagedown" }
            .Select((name, i) => (name, i + 1)).Concat(Enumerable.Range(1, 12).Select(n => ("f" + n, 256 + n)))
            .ToDictionary(e => e.Item1, e => e.Item2);
        /// THE MODIFIERS, by name.
        public static readonly IReadOnlyDictionary<string, int> MODIFIER_DB =
            new Dictionary<string, int> { ["shift"] = 1, ["alt"] = 2, ["ctrl"] = 4 };

        /// WHERE A CELL'S FIELDS STAND in this library's 'VTermScreenCell': per
        /// attribute a byte and its bits, the red byte of each colour, and the
        /// colours a plain cell wears.
        internal sealed record Layout((int at, int bits)[] Mask, int ForegroundI, int BackgroundI,
                                      byte[] DefaultFg, byte[] DefaultBg);

        static string libraryName;             // the loaded library, once
        static IntPtr handle;
        static Layout layout;                  // its measured layout, once
        internal static bool ConvertF;         // colours pass 'convert_color_to_rgb' first (0.2 and later)

        /// RETURN: string, 'libvterm found: <name>' where the library loads; the
        ///         text of 'LibraryMissing' -- what is wrong and how to install
        ///         it -- else.
        public static string DetectionText()
        {
            try { Load(); return "libvterm found: " + libraryName; }
            catch (LibraryMissing error) { return error.Message; }
        }

        /// RETURN: nothing; the loaded library and its measured layout are
        ///         forgotten: the next Screen loads anew what HWUT_LIBVTERM and
        ///         the system then say.
        public static void ResetLibrary() { libraryName = null; layout = null; }

        /// RETURN: nothing; libvterm is loaded, once; throws LibraryMissing where
        ///         none is found.
        internal static void Load()
        {
            if (libraryName != null) return;
            string file = Environment.GetEnvironmentVariable(LIBRARY_VARIABLE);
            bool   namedF = !string.IsNullOrEmpty(file);
            string reason = "";
            foreach (string candidate in namedF ? [file] : new[] { "libvterm.so.0", "libvterm.so", "libvterm.0.dylib", "libvterm.dylib" })
            {
                try { handle = NativeLibrary.Load(candidate); }
                catch (Exception error) when (error is DllNotFoundException or BadImageFormatException) { reason = error.Message; continue; }
                Lib.Use(handle);
                ConvertF    = Lib.Has(handle, "vterm_screen_convert_color_to_rgb");
                libraryName = candidate;
                return;
            }
            throw new LibraryMissing((namedF ? $"libvterm cannot be loaded from '{file}' -- {reason.Split('\n')[0]}"
                                             : $"libvterm is not installed, and '{LIBRARY_VARIABLE}' names no file")
                                     + "\n" + INSTALL_HINT);
        }

        /// RETURN: Layout, the measured one; null while it is being measured.
        internal static Layout LayoutOrNull => layout;

        /// RETURN: Layout, where this library's cell keeps each attribute and
        ///         each colour -- measured once on a scratch terminal, then
        ///         remembered; throws LibraryMissing where there is no library.
        internal static Layout Measured()
        {
            if (layout != null) return layout;
            byte[] plain = CellAfter("");
            //  NOTHING MOVED: this library does not know the attribute.
            var mask = ATTRIBUTE_SGR_DB.Select(e => Changed(plain, CellAfter(e.code)).DefaultIfEmpty((CHARS_BYTE_N + 1, 0)).First()).ToArray();
            //  UNDERLINE IS A NUMBER OF TWO BITS (single, double, curly): any of
            //  them is 'underlined', so the double's bit joins the mask.
            int underline = Array.FindIndex(ATTRIBUTE_SGR_DB, e => e.name == "underline");
            foreach ((int at, int bits) in Changed(plain, CellAfter("21")))
                if (at == mask[underline].Item1) mask[underline].Item2 |= bits;
            int foregroundI = ColourAt("38"), backgroundI = ColourAt("48");
            //  THE DEFAULT IS WHAT A PLAIN CELL WEARS, read as every cell will be
            //  read from now on.
            layout = new Layout(mask, foregroundI, backgroundI, [], []);
            byte[] raw = CellAfter("");
            return layout = layout with { DefaultFg = raw[foregroundI..(foregroundI + 3)], DefaultBg = raw[backgroundI..(backgroundI + 3)] };
        }

        /// RETURN: byte[], the raw cell (0, 0) of a fresh terminal after
        ///         '<esc>[<sequence>m' (nothing for "") and one 'X'.
        static byte[] CellAfter(string sequence)
        {
            using var scratch = new Screen(2, 4);
            scratch.Feed((sequence.Length == 0 ? "" : "\x1b[" + sequence + "m") + "X");
            return scratch.Raw(0, 0);
        }

        /// YIELD: (int at, int bits), every byte behind the width in which 'raw'
        ///        differs from 'plain', and the bits that do.
        static IEnumerable<(int at, int bits)> Changed(byte[] plain, byte[] raw) =>
            Enumerable.Range(CHARS_BYTE_N + 1, CELL_BYTE_N - CHARS_BYTE_N - 1).Where(i => plain[i] != raw[i]).Select(i => (i, plain[i] ^ raw[i]));

        /// RETURN: int, the offset of the red byte of the colour '<code>;2;1;2;3'
        ///         sets; throws InvalidOperationException where it stands nowhere.
        static int ColourAt(string code)
        {
            int at = CellAfter(code + ";2;1;2;3").AsSpan(CHARS_BYTE_N + 1).IndexOf(new byte[] { 1, 2, 3 });
            return at >= 0 ? CHARS_BYTE_N + 1 + at
                   : throw new InvalidOperationException("libvterm keeps the colour " + code + " nowhere this binding can see");
        }
    }

    /// A TERMINAL'S SCREEN: bytes go in, the grid of cells is read back. No
    /// process (see 'Terminal'). The terminal is the library's memory: 'using',
    /// as Python's 'with'.
    public class Screen : IDisposable
    {
        public readonly int RowN, ColumnN;
        internal IntPtr     vterm, screen, state;
        readonly byte[]     cellBuffer = new byte[Vterm.CELL_BYTE_N];

        /// RETURN: Screen of 'rowN' rows and 'columnN' columns, blank, the cursor
        ///         at (0, 0), the alternate screen enabled (a full-screen
        ///         application draws on it); throws LibraryMissing where libvterm
        ///         is not found.
        public Screen(int rowN = 24, int columnN = 80)
        {
            RowN    = rowN;
            ColumnN = columnN;
            Vterm.Load();
            vterm = Lib.vterm_new(rowN, columnN);
            Lib.vterm_set_utf8(vterm, 1);
            screen = Lib.vterm_obtain_screen(vterm);
            state  = Lib.vterm_obtain_state(vterm);
            Lib.vterm_screen_enable_altscreen(screen, 1);
            Lib.vterm_screen_reset(screen, 1);
        }

        /// RETURN: nothing; the terminal's memory is freed; a second call does
        ///         nothing.
        public virtual void Dispose()
        {
            if (vterm == IntPtr.Zero) return;
            Lib.vterm_free(vterm);
            vterm = screen = state = IntPtr.Zero;
        }

        /// RETURN: long, the number of bytes the terminal took of 'data' -- all of
        ///         them, where it works as documented.
        public virtual long Feed(byte[] data) => Lib.InputWrite(vterm, data);

        /// RETURN: long, 'Feed' of 'text' sent as UTF-8.
        public long Feed(string text) => Feed(Encoding.UTF8.GetBytes(text));

        /// RETURN: (int Row, int Column), where the cursor stands, from 0.
        public (int Row, int Column) Cursor() => Lib.CursorPos(state) is var p ? (p[0], p[1]) : default;

        /// RETURN: byte[], the library's own cell at that place, its colours
        ///         resolved to red, green, blue where the library keeps them
        ///         otherwise (once the layout is measured).
        internal byte[] Raw(int row, int column)
        {
            Array.Clear(cellBuffer);
            Lib.GetCell(screen, row, column, cellBuffer);
            //  THE COLOUR'S STRUCTURE begins one byte before its red: the type
            //  byte the conversion reads and rewrites.
            if (Vterm.LayoutOrNull is { } layout && Vterm.ConvertF)
                Lib.ConvertColours(screen, cellBuffer, [layout.ForegroundI - 1, layout.BackgroundI - 1]);
            return (byte[])cellBuffer.Clone();
        }

        /// RETURN: Cell, what stands at that place, if it is on the screen; throws
        ///         IndexOutOfRangeException (Python's IndexError, its text) else.
        public Cell Cell(int row, int column)
        {
            if (row < 0 || row >= RowN || column < 0 || column >= ColumnN)
                throw new IndexOutOfRangeException($"({row}, {column}) is not on a screen of {RowN} x {ColumnN}");
            Vterm.Layout layout = Vterm.Measured();
            byte[] raw  = Raw(row, column);
            string text = string.Concat(Enumerable.Range(0, Vterm.CHARS_BYTE_N / 4).Select(i => BitConverter.ToInt32(raw, 4 * i))
                                                  .Where(code => code != 0 && code != -1).Select(char.ConvertFromUtf32));
            bool[] on   = layout.Mask.Select(m => (raw[m.at] & m.bits) != 0).ToArray();
            (int, int, int)? Colour(int i, byte[] plain) =>
                raw.AsSpan(i, 3).SequenceEqual(plain) ? null : (raw[i], raw[i + 1], raw[i + 2]);
            return new Cell(text, Math.Max(1, (int)raw[Vterm.CHARS_BYTE_N]), on[0], on[1], on[2], on[3], on[4], on[5], on[6],
                            Colour(layout.ForegroundI, layout.DefaultFg), Colour(layout.BackgroundI, layout.DefaultBg));
        }

        /// RETURN: string, the row's characters, blanks at its end dropped; a cell
        ///         nothing was written to reads as a blank.
        public string Line(int row) => Text(row, 0, ColumnN);

        /// RETURN: List<string>, every row as 'Line' gives it, top first.
        public List<string> LineList() => Enumerable.Range(0, RowN).Select(Line).ToList();

        /// RETURN: string, the cells of 'row' from 'column' for 'columnN' columns
        ///         -- a wide character's right half skipped, an unwritten cell a
        ///         blank -- trailing blanks dropped.
        internal string Text(int row, int column, int columnN)
        {
            var text = new StringBuilder();
            for (int at = column; at < column + columnN; )
            {
                Cell cell = Cell(row, at);
                text.Append(cell.Text.Length == 0 ? " " : cell.Text);
                at += cell.Width;
            }
            return text.ToString().TrimEnd();
        }
    }

    /// A TERMINAL AN APPLICATION RUNS IN. Set up first, then run: the application
    /// is started on a pseudo-terminal of this size and cannot tell this from a
    /// terminal a person sits at -- its three streams are a terminal, its
    /// controlling one, the size and TERM answer, and what it ASKS the terminal
    /// is answered by libvterm.
    ///
    /// TWO LAYERS OF OBSERVATION:
    ///     OnEvent    RAW: every VtermEvent -- damage, cursor, property, bell --
    ///                in its order; print them only where the test feeds the
    ///                bytes.
    ///     OnChange   REGIONS: a named rectangle's text, told once it has CHANGED
    ///                and the application has gone QUIET ('SettleS' without a
    ///                byte), in the order the regions were declared.
    public class Terminal : Screen
    {
        public readonly double SettleS;
        /// Called with every raw event.
        public event Action<VtermEvent> OnEvent;
        /// Called with a region's name and rows once its text changed.
        public event Action<string, List<string>> OnChange;

        readonly Recorder recorder;
        readonly List<(string name, int row, int rowN, int column, int columnN)> regionList = [];
        readonly Dictionary<string, List<string>> toldDb = [];
        List<byte> answer = [];
        int        master = -1;                 // -1: nothing runs
        int        process;                     // 0: never started
        int?       status;                      // the exit status, once reaped
        bool       endedF;

        /// RETURN: Terminal, blank, nothing running in it; throws LibraryMissing
        ///         where libvterm is not found. 'settleS' is how long the
        ///         application must write nothing before its screen is taken as
        ///         drawn.
        public Terminal(int rowN = 24, int columnN = 80, double settleS = 0.1) : base(rowN, columnN)
        {
            const int DAMAGE_MERGE_ROW = 1;     // damage is told per row, once flushed
            SettleS  = settleS;
            recorder = new Recorder(vterm, screen, Vterm.PROPERTY_PLAIN);
            Lib.vterm_screen_set_damage_merge(screen, DAMAGE_MERGE_ROW);
        }

        //  --------------------------------------------------- observation
        /// RETURN: nothing; the rectangle 'name' is observed from now on: 'rowN'
        ///         rows from 'row', 'columnN' columns from 'column' (to the right
        ///         edge where null). A NEGATIVE 'row' counts from the bottom: -1
        ///         is the last row. What stands there now is known, not news.
        public void Region(string name, int row, int rowN = 1, int column = 0, int? columnN = null)
        {
            regionList.RemoveAll(r => r.name == name);
            regionList.Add((name, row < 0 ? row + RowN : row, rowN, column, columnN ?? ColumnN - column));
            toldDb[name] = RegionText(name);
        }

        /// RETURN: List<string>, the region's rows as they stand now, blanks at
        ///         each row's end dropped, if it was declared; throws
        ///         KeyNotFoundException, else -- its message the name quoted, as
        ///         Python's KeyError says it.
        public List<string> RegionText(string name)
        {
            foreach (var r in regionList.Where(r => r.name == name))
                return Enumerable.Range(r.row, r.rowN).Select(row => Text(row, r.column, r.columnN)).ToList();
            throw new KeyNotFoundException(PyText.StrRepr(name));
        }

        /// RETURN: List<string>, the names of the regions whose text differs from
        ///         what was last told -- each told to 'OnChange', in the order of
        ///         declaration.
        public List<string> Report()
        {
            var changedList = new List<string>();
            foreach (var r in regionList.ToList())
            {
                List<string> lineList = RegionText(r.name);
                if (lineList.SequenceEqual(toldDb[r.name])) continue;
                toldDb[r.name] = lineList;
                changedList.Add(r.name);
                OnChange?.Invoke(r.name, lineList);
            }
            return changedList;
        }

        /// RETURN: nothing; what libvterm reported since the last call is told to
        ///         'OnEvent', in its order.
        void Tell()
        {
            foreach (object[] e in recorder.TakeEvents())
                OnEvent?.Invoke((string)e[0] switch
                {
                    "damage"   => new VtermEvent("damage", (int)e[1], (int)e[3], (int)e[2], (int)e[4]),
                    "cursor"   => new VtermEvent("cursor", (int)e[1], (int)e[2], Value: e[3]),
                    "property" => new VtermEvent("property", Name: (int)e[1] < Vterm.PROPERTY_NAME.Length && (int)e[1] > 0
                                                                   ? Vterm.PROPERTY_NAME[(int)e[1]] : "property-" + e[1], Value: e[2]),
                    _          => new VtermEvent((string)e[0]),
                });
        }

        //  ----------------------------------------------- bytes in and out
        /// RETURN: long, the number of bytes the terminal took. The raw events of
        ///         what was fed are told before this returns; what the terminal
        ///         answered goes to the application, where one runs.
        public override long Feed(byte[] data)
        {
            long takenN = base.Feed(data);
            Lib.vterm_screen_flush_damage(screen);
            Forward();
            Tell();
            return takenN;
        }

        /// RETURN: byte[], what the terminal said since the last call and no
        ///         application took -- the reply to a question fed by hand, the
        ///         sequence of a key pressed with nothing running.
        public byte[] Answer()
        {
            byte[] data = answer.ToArray();
            answer.Clear();
            return data;
        }

        /// RETURN: nothing; the terminal's words reach the application, if one
        ///         runs; they wait in 'Answer()' otherwise.
        void Forward()
        {
            answer.AddRange(recorder.TakeAnswer());
            if (master < 0 || answer.Count == 0) return;
            if (!Posix.Write(master, Answer())) endedF = true;
        }

        /// RETURN: bool, true if the application still runs after it. 'text' is
        ///         typed, character by character, as a keyboard sends it; then the
        ///         screen is given 'reactS' to begin answering and is read until
        ///         quiet.
        public bool Send(string text, double reactS = 1.0)
        {
            foreach (Rune c in text.EnumerateRunes()) Lib.vterm_keyboard_unichar(vterm, (uint)c.Value, 0);
            Forward();
            return Pump(reactS);
        }

        /// RETURN: bool, true if the application still runs after it, if 'key' and
        ///         the modifiers have names here; throws KeyNotFoundException
        ///         (Python's KeyError) else. 'key' is a name of Vterm.KEY_DB
        ///         ('enter', 'up', 'f5', ...) or one character; the modifiers
        ///         'shift', 'alt', 'ctrl' -- 'Press("c", "ctrl")' is Ctrl-C. Then
        ///         as 'Send'.
        public bool Press(string key, params string[] modifier) => Press(1.0, key, modifier);

        /// RETURN: bool, as above, with the time the screen is given to begin.
        public bool Press(double reactS, string key, params string[] modifier)
        {
            static int Code(IReadOnlyDictionary<string, int> db, string name) =>
                db.TryGetValue(name, out int code) ? code : throw new KeyNotFoundException(PyText.StrRepr(name));
            int mask = modifier.Aggregate(0, (sum, name) => sum | Code(Vterm.MODIFIER_DB, name));
            if (PyText.Length(key) == 1) Lib.vterm_keyboard_unichar(vterm, (uint)key.EnumerateRunes().First().Value, mask);
            else                         Lib.vterm_keyboard_key(vterm, Code(Vterm.KEY_DB, key), mask);
            Forward();
            return Pump(reactS);
        }

        //  -------------------------------------------------- the application
        /// RETURN: bool, true if the application still runs once its first screen
        ///         stands; throws InvalidOperationException (Python's
        ///         RuntimeError) where one was run here already, or where the
        ///         pseudo-terminal or the process cannot be made.
        ///
        /// 'argv' is started (searched on PATH) on a pseudo-terminal of this
        /// terminal's size: stdin, stdout and stderr are that terminal, and it is
        /// the application's controlling one. 'env' is its environment (null: this
        /// process's); TERM is 'xterm-256color', LINES and COLUMNS are taken OUT,
        /// since they would overrule the size the terminal answers. 'cwd' null:
        /// this directory. 'startS' is how long its first screen may take.
        public bool Run(IReadOnlyList<string> argv, IReadOnlyDictionary<string, string> env = null, string cwd = null, double startS = 10.0)
        {
            if (process != 0) throw new InvalidOperationException("an application already runs in this terminal");
            var environment = new Dictionary<string, string>(env ?? OwnEnvironment()) { ["TERM"] = "xterm-256color" };
            environment.Remove("LINES");
            environment.Remove("COLUMNS");
            object[] pty = Posix.OpenPty(RowN, ColumnN);
            master  = (int)pty[0];
            process = Posix.Spawn(argv.ToArray(), environment.Select(e => e.Key + "=" + e.Value).ToArray(), (string)pty[1], cwd);
            endedF  = false;
            return Pump(startS);
        }

        /// RETURN: Dictionary<string, string>, a copy of this process's
        ///         environment -- to change and hand to 'Run'.
        public static Dictionary<string, string> OwnEnvironment() =>
            Environment.GetEnvironmentVariables().Cast<DictionaryEntry>().ToDictionary(e => (string)e.Key, e => (string)e.Value);

        /// RETURN: int, the application's exit status (minus the signal that ended
        ///         it) where it has ended; null while it runs or where none was run.
        int? Poll() => process == 0 ? null : status ??= (int?)Posix.WaitPid(process, false);

        /// RETURN: bool, true if the application still runs. READ UNTIL QUIET: wait
        ///         up to 'firstS' for the application to write at all, then go on
        ///         reading until it has written nothing for 'SettleS'. Then the
        ///         changed regions are reported.
        public bool Pump(double firstS = 1.0)
        {
            double waitS = firstS;
            while (master >= 0 && !endedF)
            {
                if (Posix.Readable(master, (int)Math.Round(waitS * 1000)) <= 0) break;
                byte[] data = Posix.Read(master, 65536);
                if (data.Length == 0) { endedF = true; break; }     // the last writer closed: it ended
                Feed(data);
                waitS = SettleS;
            }
            Report();
            return process != 0 && Poll() == null && !endedF;
        }

        /// RETURN: (int Row, int Column), in characters, where 'text' stands on the
        ///         screen, once it does; throws TimeoutException carrying the
        ///         screen where it does not within 'timeoutS'.
        public (int Row, int Column) Expect(string text, double timeoutS = 10.0)
        {
            var clock = Stopwatch.StartNew();
            while (true)
            {
                List<string> lineList = LineList();
                for (int row = 0; row < lineList.Count; ++row)
                {
                    int at = lineList[row].IndexOf(text, StringComparison.Ordinal);
                    if (at >= 0) return (row, PyText.Length(lineList[row][..at]));
                }
                if (clock.Elapsed.TotalSeconds >= timeoutS || endedF || master < 0)
                    throw new TimeoutException($"'{text}' did not appear; the screen:\n" + string.Join("\n", lineList));
                Pump(SettleS);
            }
        }

        /// RETURN: int, the application's exit status, once it has ended and its
        ///         last words are on the screen; null where none was run; throws
        ///         TimeoutException where it still runs after 'timeoutS' -- it is
        ///         killed first.
        public int? Wait(double timeoutS = 10.0)
        {
            if (process == 0) return null;
            var clock = Stopwatch.StartNew();
            while (Pump(SettleS))
                if (clock.Elapsed.TotalSeconds >= timeoutS)
                {
                    Kill();
                    throw new TimeoutException("the application still ran after " + timeoutS.ToString("0.0", CultureInfo.InvariantCulture) + " s");
                }
            double lastS = Math.Max(timeoutS, clock.Elapsed.TotalSeconds + 0.1);
            while (Poll() == null)
            {
                if (clock.Elapsed.TotalSeconds >= lastS)
                {
                    Kill();
                    throw new TimeoutException("the application closed its terminal and did not end");
                }
                Thread.Sleep(5);
            }
            return status;
        }

        /// RETURN: nothing; the application, where it still runs, is killed and
        ///         reaped.
        void Kill()
        {
            if (process == 0 || Poll() != null) return;
            Posix.Kill(process);
            status = (int?)Posix.WaitPid(process, true);
        }

        /// RETURN: nothing; an application still running is killed, the
        ///         pseudo-terminal closed, the terminal's memory freed.
        public override void Dispose()
        {
            Kill();
            if (master >= 0) { Posix.Close(master); master = -1; }
            base.Dispose();
            recorder.Dispose();
        }
    }
}
