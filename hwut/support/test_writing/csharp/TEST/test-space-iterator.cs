/* @hwut {
 *     title:      "space_iterator: every combination of a parameter basis"
 *     tools:      ["dev.dotnet"]
 *     build      { framework: "make", target: "%.exe" }
 *     execute:    "%( dev.sh ./%.exe )"
 *     choices {
 *         product { requirements: ["test_writing_support.csharp.space"] }
 *         edges   { requirements: ["test_writing_support.csharp.space"] }
 *     }
 *     interactive: true
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: The C# port of 'python/TEST/test-space-iterator.py', held against
 *          its GOOD files by '.link'.
 * _____________________________________________________________________________
 */
using System;
using System.Collections;
using System.Linq;
using Hwut;

static class TestSpaceIterator
{
    /// RETURN: nothing; the section heading is printed.
    static void Banner(string label) => Console.WriteLine("\n--- " + label + " ---");

    /// RETURN: nothing; every point of 'basis', one per line, then the count.
    static void Points(params IList[] basis)
    {
        int n = 0;
        foreach (object[] point in SpaceIterator.Product(basis))
        {
            Console.WriteLine("  (" + string.Join(", ", point) + ")");
            n += 1;
        }
        Console.WriteLine("  " + n + " point(s)");
    }

    /// RETURN: nothing; three dimensions, the rightmost changes fastest.
    static void RunProduct()
    {
        Banner("[0, 2, 4] x [otto, heinz] x [1, 2] -- 3 * 2 * 2 points");
        Points(new[] { 0, 2, 4 }, new[] { "otto", "heinz" }, new[] { 1, 2 });
    }

    /// RETURN: nothing; the empty basis, an empty dimension, one dimension.
    static void RunEdges()
    {
        Banner("an EMPTY basis -- one point, the empty one");
        Points();
        Banner("a basis with an EMPTY dimension -- nothing");
        Points(new[] { 1, 2 }, Array.Empty<int>(), new[] { 3 });
        Banner("ONE dimension -- its values one by one");
        Points(new[] { "a", "b", "c" });
    }

    static int Main(string[] args) =>
        new HwutRunner(args, "space_iterator: every combination of a parameter basis")
            .Choice("product", RunProduct)
            .Choice("edges",   RunEdges)
            .Run();
}
