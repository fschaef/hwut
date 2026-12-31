/* @hwut {
 *     title:   "Demo: what hwut tolerates, and where it is said"
 *     tools:   ["dev.dotnet"]
 *     build   { framework: "make", target: "%.exe" }
 *     execute: "%( dev.sh ./%.exe %{choice} )"
 *     choices {
 *         plain       { requirements: ["$p", "$p.compare.exact_comparison"] }
 *         tolerance   { requirements: ["$p", "$p.compare.equivalence_pattern", "$p.compare.numeric_ratio"]
 *                       tolerance {
 *                           eq_pattern:    ["(hello|bonjour|hallo|buongiorno|hola|ahoj)"]
 *                           numeric_ratio: 0.01
 *                       } }
 *         constraints { requirements: ["$p", "$p.compare.constraints"]
 *                       tolerance {
 *                           constraints: ["load >= 0 and load <= 100",
 *                                          "even % 2 == 0",
 *                                          "twice == 2 * once"]
 *                       } }
 *         analogies   { requirements: ["$p", "$p.compare.analogies"] }
 *         race        { requirements: ["$p", "$p.region.order_free_block"] }
 *         pool        { requirements: ["$p", "$p.region.potpourri_subset_duplicates"] }
 *         progress    { requirements: ["$p", "$p.compare.visible_nothing"]
 *                       tolerance { nothing: ["[.]+"] } }
 *         lisp        { requirements: ["$p", "$p.compare.analogy_markers"]
 *                       tolerance { analogy: ["{", "}"] } }
 *         clusters    { requirements: ["$p", "$p.region.point_cloud_pair_distance"] }
 *     }
 * }
 * ______________________________________________________________________________
 * A TEST APPLICATION OF HWUT, FOR READING -- the template for every language.
 *
 *     hwut.run                     runs every choice below, compares with GOOD/
 *     hwut.play demo.cs plain    runs one choice and records it in OUT/
 *     hwut.accept demo.cs plain  blesses that recording as GOOD; it runs
 *                                  nothing. Where a GOOD stands, the change
 *                                  is 'hwut.merge's -- or '--force' (also
 *                                  '--as-is') replaces it whole.
 *     hwut.merge                   shows OUTPUT against GOOD, key by key
 *     hwut.config.show demo.cs   prints what hwut READ from the header above
 *
 * The header above is the whole configuration: a title, how the test is
 * built ('make demo.exe', by the Makefile beside it), and one scope per
 * choice. hwut calls 'demo.exe <choice>' and compares what it prints on
 * stdout with 'GOOD/demo.cs--<choice>.txt' -- a link to the Python demo's
 * GOOD: the C# demo prints what the Python demo prints. '<hwut-end>'
 * closes the stream: a stream without it never COMPLETED and is not
 * accepted.
 *
 * The seed is fixed (4711); another seed, another output --
 * and every choice passes anyway. Each shows WHY:
 *
 * plain        nothing varies; nothing is tolerated. The output must equal
 *              GOOD, line by line.
 *
 * tolerance    'eq_pattern': a greeting drawn at random; any greeting the
 *              pattern names is EQUIVALENT to any other.
 *              'numeric_ratio': a value drawn from [19.91, 20.09]. The band
 *              belongs to the GOOD's number, |n| x ratio: GOOD 19.91 against
 *              20.09 differs by 0.18, inside 19.91 x 0.01 = 0.1991. Every pair
 *              from the interval passes; 20.30 would not.
 *
 * constraints  '((name: value))' BINDS a value; the expressions under
 *              'constraints' judge it, not the GOOD's value. 'load' may be
 *              anything from 0 to 100; 'even' any even number; 'twice' must be
 *              twice 'once', whatever 'once' is. A law over two variables is
 *              checked once both are bound. A binding that breaks its law is
 *              red.
 *
 * race         '##! potpourri' ... '####' opens a block whose lines may arrive
 *              in ANY order -- three workers print as they finish. The same
 *              lines must stand on both sides, each once; the order is free.
 *              The program prints the markers, and so does GOOD.
 *
 * analogies    '((x))' is a placeholder: '((a7f3))' against GOOD's '((91c2))'
 *              is equivalent where the mapping holds throughout the stream --
 *              the same handle opened, read and closed. A handle that changes
 *              in mid-stream is red.
 *
 * pool         '##! potpourri subset duplicates': four workers share twelve
 *              jobs; who takes how many is the scheduler's. 'subset': a
 *              worker that got no job is no fault -- every line of the run
 *              must stand in GOOD, not every line of GOOD in the run.
 *              'duplicates': a worker named twice is one line. The GOOD was
 *              recorded from a run in which all four worked.
 *
 * progress     'nothing': a line made only of what the pattern names counts
 *              as no line. A download prints dots while it waits -- none, or
 *              a few lines of them -- and the dots are no fact.
 *
 * lisp         'analogy = ["{", "}"]': the output is Lisp, where '((' is
 *              syntax, so the placeholder is marked otherwise. An object is
 *              printed with its address, '{10044C1F33}'; the address differs
 *              per run, and must be the same object throughout.
 *
 * clusters     '##! point-cloud limit=0.3 pair dist=Linf': three centroids of
 *              a clustering. NOT SEEDED BY THE CLOCK: its points are drawn by
 *              hwut's deterministic stream, seeded 4711, so every run finds the
 *              same -- a test decides in one run. What the cloud tolerates is
 *              what another implementation of the clustering may differ by: the
 *              order in which it finds the centroids, their last digits. 'pair':
 *              each centroid pairs with ONE point of GOOD -- two centroids in
 *              one cluster are red. 'dist=Linf': within 0.3 in x AND in y.
 * ______________________________________________________________________________
 */
using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using Hwut;

static class Demo
{
    static readonly string[] GREETING = ["hello", "bonjour", "hallo", "buongiorno", "hola", "ahoj"];
    static readonly Random   RANDOM   = new(4711);

    /// RETURN: double, drawn uniformly from [low, high).
    static double Uniform(double low, double high) { lock (RANDOM) return low + (high - low) * RANDOM.NextDouble(); }

    /// RETURN: int, drawn uniformly from [low, high], both included.
    static int Randint(int low, int high) => RANDOM.Next(low, high + 1);

    /// RETURN: nothing; every thread of 'pool' was started, then joined.
    static void StartAndJoin(IEnumerable<Thread> pool)
    {
        List<Thread> all = pool.ToList();
        all.ForEach(t => t.Start());
        all.ForEach(t => t.Join());
    }

    /// RETURN: nothing; what never varies is printed.
    static void Plain()
    {
        Console.WriteLine("the first line");
        Console.WriteLine("the second line: 1 2 3");
    }

    /// RETURN: nothing; a greeting and a value, both drawn at random, are printed.
    static void Tolerance()
    {
        Console.WriteLine($"greeting: {GREETING[RANDOM.Next(GREETING.Length)]}, world");
        Console.WriteLine($"value:    {Uniform(19.91, 20.09):0.00}");
    }

    /// RETURN: nothing; bindings, each drawn at random, each lawful, are printed.
    static void Constraints()
    {
        Console.WriteLine($"load  ((load: {Uniform(0.0, 100.0):0.0})) %");
        Console.WriteLine($"even  ((even: {2 * Randint(0, 500)}))");
        int once = Randint(1, 50);
        Console.WriteLine($"once  ((once: {once}))");
        Console.WriteLine($"twice ((twice: {2 * once}))");
    }

    /// RETURN: (long, long), two distinct numbers drawn from [low, high).
    static (long, long) Pair(long low, long high)
    {
        long first = RANDOM.NextInt64(low, high), second = first;
        while (second == first) second = RANDOM.NextInt64(low, high);
        return (first, second);
    }

    /// RETURN: nothing; two handles, each drawn at random, each used
    ///         consistently from opening to closing, are printed.
    static void Analogies()
    {
        (long first, long second) = Pair(0x1000, 0x10000);
        Console.WriteLine($"open  (({first:x4})) input.txt");
        Console.WriteLine($"open  (({second:x4})) output.txt");
        Console.WriteLine($"read  (({first:x4})) 17 lines");
        Console.WriteLine($"write (({second:x4})) 17 lines");
        Console.WriteLine($"close (({first:x4}))");
        Console.WriteLine($"close (({second:x4}))");
    }

    /// RETURN: nothing; three workers printed as they finished; the order is the
    ///         scheduler's, the facts are not. The program frames the unordered
    ///         block itself: '##! potpourri' ... '####'.
    static void Race()
    {
        Console.WriteLine("start");
        Console.WriteLine("##! potpourri");
        StartAndJoin(new[] { ("A", 3), ("B", 5), ("C", 2) }.Select(((string name, int jobs) worker) => new Thread(() =>
        {
            Thread.Sleep((int)Uniform(0.0, 20.0));
            Console.WriteLine($"worker {worker.name} done: {worker.jobs} jobs");
        })));
        Console.WriteLine("####");
        Console.WriteLine("all joined");
    }

    /// RETURN: nothing; four workers took twelve jobs from one queue, each
    ///         reported the job it finished. Who takes how many is the
    ///         scheduler's.
    static void Pool()
    {
        var jobQueue = new ConcurrentQueue<int>(Enumerable.Range(0, 12));
        var doneList = new ConcurrentQueue<string>();
        StartAndJoin(new[] { "A", "B", "C", "D" }.Select(name => new Thread(() =>
        {
            while (jobQueue.TryDequeue(out _))
            {
                Thread.Sleep((int)Uniform(0.0, 5.0));
                doneList.Enqueue("job done by worker " + name);
            }
        })));
        Console.WriteLine("twelve jobs, four workers:");
        Console.WriteLine("##! potpourri subset duplicates");
        foreach (string line in doneList) Console.WriteLine(line);
        Console.WriteLine("####");
        Console.WriteLine($"jobs done: {doneList.Count}");
    }

    /// RETURN: nothing; a download printed dots while it waited; how many is the
    ///         network's.
    static void Progress()
    {
        Console.WriteLine("connecting to mirror");
        for (int i = Randint(0, 3); i > 0; --i) Console.WriteLine(new string('.', Randint(1, 8)));
        Console.WriteLine("connected");
        Console.WriteLine("received 1024 bytes");
    }

    /// RETURN: nothing; a Lisp session at its prompt is printed: two objects, each
    ///         with its address '{...}', drawn by the seed, and each used again.
    static void Lisp()
    {
        (long table, long thread) = Pair(0x1000000000L, 0x1100000000L);
        Console.WriteLine("* (defvar *cache* (make-hash-table))");
        Console.WriteLine($"#<HASH-TABLE :TEST EQL :COUNT 0 {{{table:X}}}>");
        Console.WriteLine("* (defvar *worker* (make-thread (lambda () (loop (sleep 1))) :name \"worker\"))");
        Console.WriteLine($"#<THREAD \"worker\" RUNNING {{{thread:X}}}>");
        Console.WriteLine("* (let ((key (list 1 2))) (setf (gethash key *cache*) *worker*))");
        Console.WriteLine($"#<THREAD \"worker\" RUNNING {{{thread:X}}}>");
        Console.WriteLine("* *cache*");
        Console.WriteLine($"#<HASH-TABLE :TEST EQL :COUNT 1 {{{table:X}}}>");
    }

    /// RETURN: double, the squared distance between 'p' and 'c'.
    static double Distance2((double x, double y) p, (double x, double y) c) => (p.x - c.x) * (p.x - c.x) + (p.y - c.y) * (p.y - c.y);

    /// RETURN: nothing; 90 noisy points around three centres were clustered, the
    ///         centroids printed in the order the run found them.
    static void Clusters()
    {
        //  NO DRAW OF THE CLOCK: hwut's deterministic stream, seeded 4711. Every
        //  run has the same 90 points, in the same order, and the same start.
        var stream    = new DeterministicStream(4711);
        var pointList = new List<(double x, double y)>();
        foreach ((double x, double y) in new[] { (1.0, 1.0), (5.0, 4.0), (9.0, 1.0) })
            for (int i = 0; i < 30; ++i)
                pointList.Add((x + stream.NextInt(-300, 300) / 1000.0, y + stream.NextInt(-300, 300) / 1000.0));
        for (int i = 89; i > 0; --i)
        {
            int j = stream.NextInt(0, i);
            (pointList[i], pointList[j]) = (pointList[j], pointList[i]);
        }
        //  The start: one point of the stream, then twice the point farthest from
        //  every start chosen so far -- one start per cluster.
        var centroidList = new List<(double x, double y)> { stream.Select(pointList) };
        while (centroidList.Count < 3) centroidList.Add(pointList.MaxBy(p => centroidList.Min(c => Distance2(p, c))));
        for (int round = 0; round < 10; ++round)
        {
            ILookup<int, (double x, double y)> member = pointList.ToLookup(p => Enumerable.Range(0, 3).MinBy(i => Distance2(p, centroidList[i])));
            centroidList = Enumerable.Range(0, 3).Select(i => (member[i].Average(p => p.x), member[i].Average(p => p.y))).ToList();
        }
        Console.WriteLine("centroids (x y), in the order found:");
        Console.WriteLine("##! point-cloud limit=0.3 pair dist=Linf");
        foreach ((double x, double y) in centroidList) Console.WriteLine($"    {x,5:0.00} {y,5:0.00}");
        Console.WriteLine("####");
    }

    static int Main(string[] args)
    {
        var choiceDb = new Dictionary<string, Action>
        {
            ["plain"]     = Plain,     ["tolerance"] = Tolerance, ["constraints"] = Constraints,
            ["analogies"] = Analogies, ["race"]      = Race,      ["pool"]        = Pool,
            ["progress"]  = Progress,  ["lisp"]      = Lisp,      ["clusters"]    = Clusters,
        };
        if (args.Length == 0 || !choiceDb.TryGetValue(args[0], out Action choice))
        {
            Console.WriteLine("choices: " + string.Join(", ", choiceDb.Keys));
            return 1;
        }
        choice();
        Console.WriteLine("<hwut-end>");
        return 0;
    }
}
