// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//_____________________________________________________________________________
//
// PURPOSE: FRONT END OF A HWUT TEST APPLICATION IN C# -- the port of
//          'python/hwut_runner.py': the same modes, the same words.
//
//     app <choice>         one choice; test output on stdout and stderr,
//                          '<hwut-end>' after it. '-' runs a choice-less test.
//     app --interactive    choices started over stdin, output into two named
//                          sink files per choice, 'done' on the original stdout.
//     app                  the choice-less test; where the application has
//                          choices, refused, naming them.
//
// USAGE:
//
//     using Hwut;
//     static class TestX {
//         static void Plain()        { ... }
//         static async Task Tricky() { ... await Task.Yield(); ... }
//         static int Main(string[] args) =>
//             new HwutRunner(args, "What this tests")
//                 .Choice("plain",  Plain)
//                 .Choice("tricky", Tricky)
//                 .Run();
//     }
//
// A choice-less test gives its one function under the name null. A choice that
// returns a 'Task' runs in 'Async.Run', one step at a time (see 'Async').
// 'args' is 'Main's own: the program's name is not in it, as it is in
// Python's 'sys.argv'.
//
// THE INTERACTIVE PROTOCOL is Python's, line for line:
//     DOWN  run <choice> <sink-out> <sink-err> | quit | q | exit
//     UP    done <choice> <status> | fail <choice> <reason> | bye
// EVERY CHOICE RUNS IN A PROCESS OF ITS OWN -- this program started again with
// '--hwut-child <choice>' (.NET cannot fork): a choice that exits or crashes
// ends that choice, not the session, and no choice inherits another's state.
// Between choices 'Console.Out' and 'Console.Error' lead nowhere, so a stray
// print never reaches the UP channel.
//
// TEXT IS UTF-8 on 'Console.Out' and 'Console.Error' whatever the locale says,
// and a line ends in '\n': Python writes so, and the GOOD files are its.
//_____________________________________________________________________________
#nullable disable
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;

namespace Hwut
{
    public sealed class HwutRunner
    {
        /// THE ARGUMENT a session gives the process it starts for one choice.
        public const string CHILD_FLAG = "--hwut-child";

        //  THE KEY OF THE CHOICE-LESS TEST: a dictionary takes no null.
        const string NONE = "-";

        readonly string[]                   args;
        readonly Dictionary<string, Action> choiceDb = new();
        bool                                noneF;
        bool                                parallelF;
        TextWriter                          control;            // UP channel
        int                                 pendingN;
        readonly object                     gate = new();

        /// RETURN: HwutRunner, with no choice yet; 'Choice' adds them, 'Run'
        ///         starts. 'args' is the command line as 'Main' receives it;
        ///         'title' is taken as Python's runner takes it and not read:
        ///         the '@hwut' header speaks (O-66).
        public HwutRunner(string[] args, string title)
        {
            this.args = args;
            InstallUtf8();
        }

        /// RETURN: HwutRunner, the one choice-less test 'function'.
        public HwutRunner(string[] args, string title, Action function) : this(args, title) => Choice(null, function);

        /// RETURN: this; the choice 'name' runs 'function' -- null names the
        ///         single choice-less test, which then is the only one;
        ///         throws ArgumentException where it is not.
        public HwutRunner Choice(string name, Action function)
        {
            if (noneF || (name == null && choiceDb.Count > 0))
                throw new ArgumentException("a choice-less test has one function and no choices");
            noneF = name == null;
            choiceDb[name ?? NONE] = function;
            return this;
        }

        /// RETURN: this; as above, for a function that awaits: 'Async.Run'
        ///         carries it to its end.
        public HwutRunner Choice(string name, Func<Task> function) => Choice(name, () => Async.Run(function));

        /// RETURN: this; taken as Python's runner takes it and not read (O-66).
        public HwutRunner Happy(params string[] pattern) => this;

        /// RETURN: this; taken as Python's runner takes it and not read (O-66).
        public HwutRunner Same(bool flag) => this;

        /// RETURN: this; 'flag' true => interactive choices run concurrently,
        ///         each in its process; false (default) => one after the other.
        public HwutRunner Parallel(bool flag) { parallelF = flag; return this; }

        /// RETURN: int, the status 'Main' returns: 0 after a choice, or a
        ///         session ended; 1 where a choice is missing, unknown, or
        ///         threw -- what it threw on stderr.
        public int Run()
        {
            string word = args.Length > 0 ? args[0] : null;
            int    status;
            if (word == "--interactive") status = ModeInteractive();
            else if (word == CHILD_FLAG && args.Length == 2)
                status = RunChoice(args[1], Environment.GetEnvironmentVariable("HWUT_NO_TERMINAL") == null);
            else if (word == null && !noneF)
            {
                Console.WriteLine("error: a choice is required: " + string.Join(", ", SortedChoiceList())
                                  + " -- name one, or let 'hwut.play' ask.");
                status = 1;
            }
            else if (choiceDb.ContainsKey(word ?? NONE)) status = RunChoice(word ?? NONE, true);
            else                                         status = ChoiceDoesNotExist(word);
            Console.Out.Flush(); Console.Error.Flush();
            return status;
        }

        // --------------------------------------------------------- the modes
        /// RETURN: int, 0 where the function of 'choice' returned -- after it
        ///         '<hwut-end>' where 'endF' (R-70); 1 where it threw: what it
        ///         threw, and where, on stderr.
        int RunChoice(string choice, bool endF)
        {
            try
            {
                choiceDb[choice]();
                if (endF) Console.WriteLine("<hwut-end>");
                return 0;
            }
            catch (Exception error)
            {
                Console.Out.Flush();
                Console.Error.WriteLine(error);
                return 1;
            }
        }

        /// RETURN: int, 1; the unavailable choice, the available ones and the
        ///         closest by Levenshtein distance are said.
        int ChoiceDoesNotExist(string word)
        {
            if (noneF)
            {
                Console.WriteLine("error: '" + word + "': this application has no choices -- call it without one.");
                return 1;
            }
            Console.WriteLine("error: choice '" + word + "' not available.");
            Console.WriteLine("error: available: " + string.Join(", ", SortedChoiceList()) + ".");
            string suggestion = LevenshteinBestMatch(word, SortedChoiceList());
            if (suggestion != null) Console.WriteLine("error: did you mean '" + suggestion + "'?");
            return 1;
        }

        /// RETURN: int, 0, once the session ended ('quit' or end of input) and
        ///         every choice it started is reported. The original stdout is
        ///         the UP channel.
        int ModeInteractive()
        {
            control = Console.Out;
            Console.SetOut(TextWriter.Null);
            Console.SetError(TextWriter.Null);
            using var input = new StreamReader(Console.OpenStandardInput(), new UTF8Encoding(false));
            string line;
            while ((line = input.ReadLine()) != null)
            {
                line = line.Trim();
                if (line.Length > 0 && !Interprete(line)) break;
            }
            lock (gate) while (pendingN > 0) Monitor.Wait(gate);
            Up("bye");
            return 0;
        }

        /// RETURN: string[], the fields of a DOWN line: split at blanks; a
        ///         backslash makes the next character part of the field --
        ///         '\ ' a blank, '\\' a backslash (B-45: an absolute path may
        ///         hold a space).
        static string[] WireFields(string line) =>
            Regex.Matches(line, @"(?:\\.|[^\s\\])+")
                 .Select(m => Regex.Replace(m.Value, @"\\(.)", "$1")).ToArray();

        /// RETURN: bool, true where the session goes on; false where it ends.
        ///         One DOWN command is interpreted; replies go UP.
        bool Interprete(string line)
        {
            string[] field = WireFields(line);
            if (field.Length == 1 && field[0] is "quit" or "q" or "exit") return false;
            if (field.Length == 4 && field[0] == "run")
            {
                string choice = FindChoice(field[1]);
                if (choice == null) Up("fail " + field[1] + " unknown-choice");
                else                RunChild(field[1], choice, field[2], field[3]);
            }
            else Up("fail - bad-command");
            return true;
        }

        /// RETURN: string, the choice 'token' names -- by name, by decimal
        ///         index into the sorted list, '-' the choice-less test;
        ///         null where none.
        string FindChoice(string token)
        {
            if (choiceDb.ContainsKey(token)) return token;
            List<string> sorted = SortedChoiceList();
            return token.All(char.IsAsciiDigit) && int.TryParse(token, out int i) && i < sorted.Count
                   ? sorted[i] : null;
        }

        /// RETURN: nothing; the choice runs in a process of its own, stdout
        ///         into 'sinkOut', stderr into 'sinkErr', and 'done <token>
        ///         <status>' goes UP when it ended -- before this returns
        ///         where sequential, later where parallel. A process that
        ///         cannot be started is 'done <token> 1', its reason in
        ///         'sinkErr'.
        void RunChild(string token, string choice, string sinkOut, string sinkErr)
        {
            lock (gate) ++pendingN;
            Task ended = Task.Run(() =>
            {
                int status;
                try { status = Child(choice, sinkOut, sinkErr); }
                catch (Exception error)
                {
                    try { File.WriteAllText(sinkErr, error.Message + "\n"); } catch (IOException) { }
                    status = 1;
                }
                Up("done " + token + " " + status);
                lock (gate) { --pendingN; Monitor.PulseAll(gate); }
            });
            if (!parallelF) ended.Wait();
        }

        /// RETURN: int, the exit status of this program run for 'choice', its
        ///         two streams in the files named; throws where it cannot be
        ///         started.
        static int Child(string choice, string sinkOut, string sinkErr)
        {
            //  THIS PROGRAM AGAIN: 'dotnet exec x.dll', or a program of its
            //  own, whose file is then no '.dll'.
            var own = new List<string> { Environment.ProcessPath };
            string assembly = Environment.GetCommandLineArgs()[0];
            if (Path.GetFileNameWithoutExtension(Environment.ProcessPath) == "dotnet")
                own.AddRange(new[] { "exec", assembly });
            own.AddRange(new[] { CHILD_FLAG, choice });

            var start = new ProcessStartInfo { UseShellExecute = false };
            if (OperatingSystem.IsWindows())
            {
                start.FileName = own[0];
                foreach (string word in own.Skip(1)) start.ArgumentList.Add(word);
                start.RedirectStandardInput = start.RedirectStandardOutput = start.RedirectStandardError = true;
                using Process process = Process.Start(start);
                process.StandardInput.Close();
                using FileStream output = File.Create(sinkOut), error = File.Create(sinkErr);
                Task.WaitAll(process.StandardOutput.BaseStream.CopyToAsync(output),
                             process.StandardError.BaseStream.CopyToAsync(error));
                process.WaitForExit();
                return process.ExitCode;
            }
            //  A SHELL OPENS THE FILES and becomes the program: .NET starts a
            //  process with pipes alone, and a pipe that a grandchild still
            //  holds would keep the session waiting.
            start.FileName = "/bin/sh";
            foreach (string word in new[] { "-c", "o=$1; e=$2; shift 2; exec \"$@\" < /dev/null > \"$o\" 2> \"$e\"",
                                            "sh", sinkOut, sinkErr }.Concat(own)) start.ArgumentList.Add(word);
            using Process shell = Process.Start(start);
            shell.WaitForExit();
            return shell.ExitCode;
        }

        /// RETURN: nothing; 'message' and a newline are written and flushed on
        ///         the UP channel, whole, whatever thread writes.
        void Up(string message)
        {
            lock (control) { control.Write(message + "\n"); control.Flush(); }
        }

        // ----------------------------------------------------------- helpers
        /// RETURN: List<string>, the choices sorted; '-' alone for a
        ///         choice-less application.
        List<string> SortedChoiceList() => choiceDb.Keys.Order(StringComparer.Ordinal).ToList();

        /// RETURN: nothing; Console.Out and Console.Error write UTF-8, '\n'
        ///         ending a line, and a number is written alike on every machine:
        ///         '1.5', whatever the user's settings say.
        static void InstallUtf8()
        {
            CultureInfo.CurrentCulture = CultureInfo.DefaultThreadCurrentCulture = CultureInfo.InvariantCulture;
            Console.SetOut(new StreamWriter(Console.OpenStandardOutput(), new UTF8Encoding(false)) { AutoFlush = true, NewLine = "\n" });
            Console.SetError(new StreamWriter(Console.OpenStandardError(), new UTF8Encoding(false)) { AutoFlush = true, NewLine = "\n" });
        }

        /// RETURN: string, the element of 'haystack' least distant from
        ///         'needle' (the first of equally distant ones); null where
        ///         'needle' is null or 'haystack' is empty.
        public static string LevenshteinBestMatch(string needle, IReadOnlyList<string> haystack) =>
            needle == null ? null : haystack.MinBy(key => LevenshteinDistance(needle, key));

        /// RETURN: int >= 0, the Levenshtein distance between 'a' and 'b'.
        public static int LevenshteinDistance(string a, string b)
        {
            int[] previous = Enumerable.Range(0, b.Length + 1).ToArray();
            for (int i = 1; i <= a.Length; ++i)
            {
                int[] current = new int[b.Length + 1];
                current[0] = i;
                for (int j = 1; j <= b.Length; ++j)
                    current[j] = Math.Min(Math.Min(current[j - 1] + 1, previous[j] + 1),
                                          previous[j - 1] + (a[i - 1] == b[j - 1] ? 0 : 1));
                previous = current;
            }
            return previous[b.Length];
        }
    }
}
