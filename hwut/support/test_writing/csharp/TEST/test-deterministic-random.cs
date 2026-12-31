/* @hwut {
 *     title:      "DeterministicStream RNG and SelectionMarker spread"
 *     tools:      ["dev.dotnet"]
 *     build      { framework: "make", target: "%.exe" }
 *     execute:    "%( dev.sh ./%.exe )"
 *     choices {
 *         gauss      { requirements: ["test_writing_support.csharp.random"] }
 *         primitives { requirements: ["test_writing_support.csharp.random"] }
 *         ranges     { requirements: ["test_writing_support.csharp.random"] }
 *         refused    { requirements: ["test_writing_support.csharp.random"] }
 *         sample     { requirements: ["test_writing_support.csharp.random"] }
 *         seed_sweep { requirements: ["test_writing_support.csharp.random"] }
 *         select     { requirements: ["test_writing_support.csharp.random"] }
 *         unchosen   { requirements: ["test_writing_support.csharp.random"] }
 *     }
 *     interactive: true
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: The C# port of 'python/TEST/test-deterministic-random.py', choice
 *          for choice, held against its GOOD files by '.link'. 'gauss' prints
 *          its full-precision blocks inside the Python test's tolerance region
 *          ('##! table numeric={1:1e-12}'): libm's last bits may differ.
 * _____________________________________________________________________________
 */
using System;
using System.Collections.Generic;
using System.Linq;
using Hwut;

static class TestDeterministicRandom
{
    const int    SEED                   = 0x42;
    const string TOLERANCE_REGION_BEGIN = "##! table numeric={1:1e-12}";
    const string REGION_END             = "####";

    /// RETURN: nothing; the section heading is printed.
    static void Banner(string label) => Console.WriteLine("\n--- " + label + " ---");

    /// RETURN: List<T>, what 'draw' gives, 'n' times.
    static List<T> Draws<T>(int n, Func<T> draw) => Enumerable.Range(0, n).Select(_ => draw()).ToList();

    /// RETURN: nothing; 'value's on one line, a blank between two.
    static void Line<T>(IEnumerable<T> value) => Console.WriteLine(string.Join(" ", value));

    /// RETURN: nothing; 'value's one per line, each behind its number.
    static void Numbered<T>(IEnumerable<T> value)
    {
        int i = 0;
        foreach (T each in value) Console.WriteLine($"[{i++:00}] {PyText.Str(each)}");
    }

    /// RETURN: nothing; the bare generator: NextInt, NextFloat, Coin.
    static void RunPrimitives()
    {
        Banner("next_int(0, 1000000) -- first 20");
        var s = new DeterministicStream(SEED);
        Numbered(Draws(20, () => s.NextInt(0, 1000000)));

        Banner("next_float -- first 10 (full precision)");
        s = new DeterministicStream(SEED);
        Numbered(Draws(10, s.NextFloat));

        Banner("coin(0.5) -- 40 draws");
        s = new DeterministicStream(SEED);
        Line(Draws(40, () => s.Coin(0.5) ? "T" : "F"));
    }

    /// RETURN: nothing; NextInt over small and degenerate ranges.
    static void RunRanges()
    {
        Banner("next_int(0, 9) -- 30 draws");
        var s = new DeterministicStream(SEED);
        Line(Draws(30, () => s.NextInt(0, 9)));

        Banner("next_int(5, 5) -- degenerate range returns the bound");
        s = new DeterministicStream(SEED);
        Line(Draws(5, () => s.NextInt(5, 5)));

        Banner("next_int(-3, 3) -- spanning zero");
        s = new DeterministicStream(SEED);
        Line(Draws(20, () => s.NextInt(-3, 3).ToString("+0;-0;+0")));
    }

    /// RETURN: nothing; the libm path: Gauss, clamped Gauss, GaussInt. The two
    ///         full-precision blocks stand in a 'table' tolerance region.
    static void RunGauss()
    {
        Banner("gauss(0, 1) -- 10 draws (full precision)");
        var s = new DeterministicStream(SEED);
        Console.WriteLine(TOLERANCE_REGION_BEGIN);
        Numbered(Draws(10, () => s.Gauss(0.0, 1.0)));
        Console.WriteLine(REGION_END);

        Banner("gauss(0, 1) clamped to [-1, 1]");
        s = new DeterministicStream(SEED);
        Console.WriteLine(TOLERANCE_REGION_BEGIN);
        Numbered(Draws(10, () => s.Gauss(0.0, 1.0, -1.0, 1.0)));
        Console.WriteLine(REGION_END);

        Banner("gauss_int(100, 15) -- 20 draws");
        s = new DeterministicStream(SEED);
        Line(Draws(20, () => s.GaussInt(100.0, 15.0)));
    }

    /// RETURN: nothing; SampleIndices (Fisher-Yates) and Sample over a list.
    static void RunSample()
    {
        Banner("sample_indices(10, 10) -- full permutation");
        Console.WriteLine(PyText.Repr(new DeterministicStream(SEED).SampleIndices(10, 10)));

        Banner("sample_indices(20, 5) -- partial draw");
        Console.WriteLine(PyText.Repr(new DeterministicStream(SEED).SampleIndices(20, 5)));

        Banner("choice from a list -- 20 draws");
        var s = new DeterministicStream(SEED);
        Line(Draws(20, () => s.Choice(["alpha", "beta", "gamma", "delta", "epsilon"])));

        Banner("sample(list, 4) -- unique elements");
        Console.WriteLine(PyText.Repr(new DeterministicStream(SEED).Sample(["A", "B", "C", "D", "E", "F", "G", "H"], 4)));
    }

    /// RETURN: nothing; stateless Select: same state + same pool -> same element.
    static void RunSelect()
    {
        Banner("select over a list -- 20 draws");
        var s = new DeterministicStream(SEED);
        Line(Draws(20, () => s.Select(new List<string> { "a", "b", "c", "d" })));

        Banner("select over a tuple -- 12 draws");
        s = new DeterministicStream(SEED);
        Line(Draws(12, () => s.Select(new[] { "p", "q", "r" })));
    }

    /// RETURN: nothing; SelectUnchosen's spread is identity-keyed, not keyed by
    ///         the container: a stable pool, a fresh container each call, a
    ///         sub-pool then the full pool, and 'Reset'.
    static void RunUnchosen()
    {
        Banner("stable pool -- three full cycles of 4 elements");
        var pool = new List<string> { "a", "b", "c", "d" };
        var s = new DeterministicStream(SEED);
        var m = new SelectionMarker();
        Line(Draws(12, () => s.SelectUnchosen(pool, m)));

        Banner("FRESH container each call -- identical to the stable pool above");
        s = new DeterministicStream(SEED);
        m = new SelectionMarker();
        Line(Draws(12, () => s.SelectUnchosen(new List<string>(pool), m)));

        Banner("sub-pool coherence -- draw from [a,b] then the full [a,b,c,d]");
        s = new DeterministicStream(SEED);
        m = new SelectionMarker();
        string first = s.SelectUnchosen(pool.GetRange(0, 2), m);
        Console.WriteLine("first(from sub): " + first + "  then(from full): "
                          + string.Join(" ", Draws(3, () => s.SelectUnchosen(pool, m))));

        Banner("reset() restarts the cycle");
        s = new DeterministicStream(SEED);
        m = new SelectionMarker();
        Console.WriteLine("before reset: " + string.Join(" ", Draws(4, () => s.SelectUnchosen(pool, m))));
        m.Reset();
        Console.WriteLine("after  reset: " + string.Join(" ", Draws(4, () => s.SelectUnchosen(pool, m))));
    }

    /// RETURN: nothing; the first NextInt per seed -- pins seed handling.
    static void RunSeedSweep()
    {
        Banner("first next_int(0, 1000000) per seed 1..16");
        for (int seed = 1; seed <= 16; ++seed)
            Console.WriteLine($"seed={seed,2} -> {new DeterministicStream(seed).NextInt(0, 1000000)}");
    }

    /// RETURN: nothing; 'label' is printed and what became of 'call': 'done', or
    ///         'refused:' and the message of what it threw (T-1).
    static void Attempt(string label, string done, Action call)
    {
        try
        {
            call();
            Console.WriteLine(label + ": " + done);
        }
        catch (ArgumentException error) { Console.WriteLine(label + ": refused: " + error.Message); }
    }

    /// RETURN: nothing; each degenerate seed, range and argument, refused.
    static void RunRefused()
    {
        Banner("seeds and ranges that freeze or cut the stream");
        foreach (long seed in new long[] { 0, 2147483647, -1, 1, 2147483646 })
            Attempt("seed " + seed, "stands", () => new DeterministicStream(seed));
        var s = new DeterministicStream(1);
        Attempt("next_int(5, 1)",           "draws", () => s.NextInt(5, 1));
        Attempt("next_int(-1, 2147483647)", "draws", () => s.NextInt(-1, 2147483647));
        Attempt("next_int(0, 2147483645)",  "draws", () => s.NextInt(0, 2147483645));
        Banner("arguments out of their range");
        Attempt("choice([])",             "draws", () => s.Choice(Array.Empty<int>()));
        Attempt("sample([1, 2], 5)",      "draws", () => s.Sample(new[] { 1, 2 }, 5));
        Attempt("coin(1.5)",              "draws", () => s.Coin(1.5));
        Attempt("coin(-0.5)",             "draws", () => s.Coin(-0.5));
        Attempt("gauss(0, -1.5)",         "draws", () => s.Gauss(0, -1.5));
        Attempt("gauss(0, 1, 5.5, -5.5)", "draws", () => s.Gauss(0, 1, 5.5, -5.5));
        Attempt("coin(0.5)",              "draws", () => s.Coin(0.5));
    }

    static int Main(string[] args) =>
        new HwutRunner(args, "DeterministicStream RNG and SelectionMarker spread")
            .Choice("primitives", RunPrimitives)
            .Choice("ranges",     RunRanges)
            .Choice("gauss",      RunGauss)
            .Choice("sample",     RunSample)
            .Choice("select",     RunSelect)
            .Choice("unchosen",   RunUnchosen)
            .Choice("seed_sweep", RunSeedSweep)
            .Choice("refused",    RunRefused)
            .Run();
}
