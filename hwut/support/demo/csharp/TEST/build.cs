/* @hwut {
 *     title:   "Demo: a recursive build, serial and parallel -- one summary, by a pype system"
 *     tools:   ["dev.dotnet"]
 *     build   { framework: "make", target: "%.exe" }
 *     execute: "%( dev.sh ./%.exe %{choice} )"
 *     pype:    "build.pypes"
 *     same:    true
 *     choices: ["serial", "parallel"]
 *     requirements: ["$p.pype.in_header", "$p.pype.system", "$p.compare.same_nominal", "$p.conf.choices_as_list",
 *                 "$p.pype.push_pop", "$p.pype.entry_exit", "$p.pype.import", "$p.pype.repeat_group",
 *                 "$p.pype.quantity", "$p.pype.anchors_globs_flush"]
 *     tolerance { constraints: ["compile < 5 s", "breaches == 0"] }
 * }
 * ______________________________________________________________________________
 * SUBJECT  the log of a recursive build -- configure, then the directories
 *          'lib', 'app' and, inside 'app', 'app/plugins' -- and the summary
 *          a pype system makes of it.
 * REQUIREMENT  A parallel build builds what the serial build builds: the same
 *              sources, the same warnings, the same archives and the same
 *              program, linked from the same parts.
 *
 * The application only REPORTS the build as it happens, as 'make -w' would.
 * (The build of THIS application -- 'make build.exe' -- is hwut's, before
 * the run; what it prints is no part of the output.) The header's 'pype =
 * "build.pypes"' puts a SYSTEM of two pype scripts between the application
 * and the comparison (hwut runs it; the application prints no '<hwut-end>'):
 *
 *     build.pypes       --> normalise.pype         stdin to the first
 *                       normalise.pype --> build.pype
 *     normalise.pype    a parallel build tags each line with its job,
 *                       'job2: cc -c ...'; the tag goes, every other line
 *                       passes unchanged ('flush')
 *     build.pype        the summary, sorted -- see its own comments: scopes
 *                       pushed on 'Entering directory' and popped on
 *                       'Leaving' (nested: 'app/plugins' inside 'app'),
 *                       '<entry>'/'<exit>' around each, a vocabulary
 *                       imported from 'compiler.pype', a repeat group over
 *                       the parts of a link, durations read as quantities
 *
 * 'same: true': BOTH CHOICES SHARE ONE GOOD, 'GOOD/build.cs.txt'. Serial
 * or parallel, the summary must be the same -- that is the requirement, and
 * the header says it once. 'choices' is a list: no choice states anything
 * of its own.
 *
 * The laws: the compile times sum to under 5 s ('((compile: ...))', in
 * s, whatever unit the log used), and nothing in the log broke the build's
 * grammar ('((breaches: 0))').
 *
 * A HEADER'S PYPE READS THE OUTPUT AFTER THE RUN: the whole stream at once.
 * Time as the pype sees it -- 'pype.time()', 'tick:' -- is no time of the
 * build here; a pype that judges time is fed live ('protocol.sh slow').
 * ______________________________________________________________________________
 */
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;

static class Build
{
    /// What one directory does: its sources, its warnings and its product.
    record Directory(string[] SourceList, string WarningOf, string Warning, string Product);

    static readonly Random RANDOM = new(4711);
    static readonly Dictionary<string, Directory> DIRECTORY_DB = new()
    {
        ["lib"]         = new(["lib/str.c", "lib/num.c", "lib/map.c"],
                              "lib/num.c", "lib/num.c:14:9: warning: unused variable 'n'",
                              "ar rcs lib/libcore.a lib/str.o lib/num.o lib/map.o"),
        ["app/plugins"] = new(["app/plugins/png.c", "app/plugins/svg.c"],
                              "app/plugins/svg.c", "app/plugins/svg.c:3:1: warning: implicit declaration of 'xml_open'",
                              "ar rcs app/plugins/libplug.a app/plugins/png.o app/plugins/svg.o"),
        ["app"]         = new(["app/main.c", "app/cli.c"], null, null,
                              "ld -o app/demo app/main.o app/cli.o lib/libcore.a app/plugins/libplug.a"),
    };

    /// YIELD: string, each line that building directory 'name' prints, its
    ///        sources compiled in the time each takes.
    static IEnumerable<string> CompileLines(string name)
    {
        Directory spec = DIRECTORY_DB[name];
        foreach (string source in spec.SourceList)
        {
            double took;
            lock (RANDOM) took = 0.04 + 0.08 * RANDOM.NextDouble();
            Thread.Sleep((int)(took * 1000.0));
            string spent = took < 0.1 ? $"{(int)(took * 1000)} ms" : $"{took:0.00} s";
            yield return $"cc -c {source} -o {source[..^2]}.o (took {spent})";
            if (source == spec.WarningOf) yield return spec.Warning;
        }
    }

    /// YIELD: string, each line of the block 'make -w' prints for 'name' at
    ///        'level', the block of 'inner' (null: none) nested before the
    ///        product.
    static IEnumerable<string> DirectoryBlock(string name, int level, string inner)
    {
        yield return $"make[{level}]: Entering directory '{name}'";
        foreach (string line in CompileLines(name)) yield return line;
        if (inner != null) foreach (string line in DirectoryBlock(inner, level + 1, null)) yield return line;
        yield return DIRECTORY_DB[name].Product;
        yield return $"make[{level}]: Leaving directory '{name}'";
    }

    /// RETURN: nothing; one directory was built after the other.
    static void Serial()
    {
        foreach (string line in DirectoryBlock("lib", 1, null).Concat(DirectoryBlock("app", 1, "app/plugins"))) Console.WriteLine(line);
    }

    /// RETURN: nothing; 'lib' and 'app' were built at once. Each job printed its
    ///         block whole when done ('make -O'), every line tagged with the
    ///         job; which job finishes first is the scheduler's.
    static void Parallel()
    {
        var gate = new Lock();
        Thread[] pool = new[] { ("job1", "lib", null), ("job2", "app", "app/plugins") }
            .Select(((string tag, string name, string inner) job) => new Thread(() =>
            {
                List<string> block = DirectoryBlock(job.name, 1, job.inner).ToList();
                lock (gate) block.ForEach(line => Console.WriteLine(job.tag + ": " + line));
            })).ToArray();
        foreach (Thread t in pool) t.Start();
        foreach (Thread t in pool) t.Join();
    }

    static int Main(string[] args)
    {
        if (args.FirstOrDefault() is not ("serial" or "parallel"))
        {
            Console.WriteLine("choices: serial, parallel");
            return 1;
        }
        Console.WriteLine("configure: checking for cc... cc");
        Console.WriteLine("configure: checking for ar... ar");
        Console.WriteLine("make: Entering directory 'demo'");
        if (args[0] == "serial") Serial(); else Parallel();
        Console.WriteLine("make: Leaving directory 'demo'");
        return 0;
    }
}
