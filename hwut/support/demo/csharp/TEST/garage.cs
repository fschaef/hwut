/* @hwut {
 *     title:    "Demo: a garage's space counter -- a space, a stream and races, generated"
 *     tools:    ["dev.dotnet"]
 *     build    { framework: "make", target: "%.exe" }
 *     execute:  "%( dev.sh ./%.exe )"
 *     interactive: true
 *     choices {
 *         space       { requirements: ["$p.conf.space_from_hwucon", "$p.conf.space_iterator", "$p.conf.hwut_runner"]
 *                       tolerance { constraints: ["mismatches == 0"] } }
 *         borders     { requirements: ["$p.conf.table_from_hwucon", "$p.conf.relation_from_hwucon", "$p.conf.hwut_runner"]
 *                       tolerance { constraints: ["mismatches == 0"] } }
 *         sizes       { requirements: ["$p.conf.variants_from_hwucon", "$p.conf.table_from_hwucon", "$p.conf.hwut_runner"]
 *                       tolerance { constraints: ["mismatches == 0"] } }
 *         random      { requirements: ["$p.pype.deterministic_stream", "$p.conf.relation_from_hwucon", "$p.conf.hwut_runner"]
 *                       tolerance { constraints: ["mismatches == 0"] } }
 *         race-naive  { requirements: ["$p.pype.deterministic_timeline", "$p.conf.space_iterator", "$p.conf.hwut_runner"]
 *                       tolerance { constraints: ["overbooked > 0"] } }
 *         race-atomic { requirements: ["$p.pype.deterministic_timeline", "$p.conf.space_iterator", "$p.conf.hwut_runner"]
 *                       tolerance { constraints: ["overbooked == 0"] } }
 *     }
 * }
 * ______________________________________________________________________________
 * SUBJECT  the counter of free spaces at a garage's gates: which cars it
 *          admits, which it refuses, and how many stand inside.
 * REQUIREMENT  The garage admits a car only while a space is free, lets a car
 *              out only while one stands inside, and never holds more cars
 *              than it has spaces -- also when two gates admit at once.
 *
 * No choice writes its cases out by hand. Each GENERATES them, with one of
 * hwut's helpers for writing tests -- the C# port, namespace 'Hwut':
 *
 * space        'garage-space.conf' states the tested space -- capacities,
 *              cars arriving, cars leaving -- in HWUCON, read by
 *              'Hwucon.Parser'. A reviewer edits the space without reading
 *              C#. 'SpaceIterator.Product' walks every combination: 3 x 5 x
 *              4 = 60 cases. Each is printed as one cell of a matrix, and
 *              checked against the model: admitted = min(arriving,
 *              capacity), out = min(leaving, admitted).
 *
 * borders      'garage-cases.conf' holds CHOSEN cases as a folded table of
 *              HWUCON: a case a row, with what is expected of it. A row
 *              says what it means -- "one too many" is 'size + 1' cars, a
 *              relation, not a number that happens to fit.
 *
 * sizes        the same table, the text read once for '@GARAGE.SMALL' and
 *              once for '@GARAGE.LARGE': a variant sets 'size', and every
 *              row follows.
 *
 * random       'new DeterministicStream(4711)' draws 1000 cars arriving and
 *              leaving at a garage of 5. The draw is the same on every
 *              machine and in every language hwut supports -- the stream is
 *              a linear congruential generator, not System.Random -- so
 *              the GOOD is exact (it is the Python demo's), and a failing run
 *              can be replayed by its seed.
 *
 * race-naive   two gates, one free space. A gate CHECKS whether a space is
 *              free, and later ADMITS its car. 'TriggerDispatcher' runs the
 *              two gates as Triggers on timelines drawn as strings -- '1 1 '
 *              fires at tick 0 and tick 2 -- so every interleaving is played
 *              exactly, not hoped for with sleeps. 'SpaceIterator'
 *              generates all six interleavings of two two-step gates in four
 *              ticks. Where both gates check before either admits, both
 *              admit: the garage is overbooked. The law is 'overbooked > 0':
 *              the GOOD is the accepted violation report.
 *
 * race-atomic  the same six interleavings, the gate checking and admitting
 *              in ONE step under the counter's lock. 'overbooked == 0'.
 *
 * THE FRONT END is hwut's HwutRunner: the choice map below is the whole
 * command line. The header says
 * 'interactive: true': hwut starts the application ONCE and asks for the
 * choices one after another in that one session -- each choice in a
 * process of its own (.NET has no fork); a choice's output equals what it prints when
 * run alone.
 * ______________________________________________________________________________
 */
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using Hwut;

/// The unit under test: a counter of the spaces a garage has.
class Counter(int capacity)
{
    public readonly int Capacity = capacity;
    public int          Occupied;

    /// The number of spaces free now -- negative where the garage is overbooked.
    public int Free => Capacity - Occupied;

    /// RETURN: bool, true, a car was admitted, if a space was free; false, else
    ///         (the car is refused).
    public bool Arrive()
    {
        if (Free <= 0) return false;
        Occupied += 1;
        return true;
    }

    /// RETURN: bool, true, a car drove out, if one stood inside; false, else.
    public bool Leave()
    {
        if (Occupied == 0) return false;
        Occupied -= 1;
        return true;
    }
}

/// A gate on a timeline: its first tick checks, its second admits.
class Gate(string name, string timeline, Counter garage, bool atomicF, Action<string> log) : Trigger(timeline, name)
{
    bool checkedF, sawFreeF;

    /// RETURN: Task, ended; the gate's next step was performed at 'pseudoTime'.
    public override Task Fire(int pseudoTime)
    {
        if (!checkedF && atomicF)
        {
            sawFreeF = garage.Arrive();
            log(sawFreeF ? Name + " checks+admits" : Name + " refuses");
        }
        else if (!checkedF)
        {
            sawFreeF = garage.Free > 0;
            log($"{Name} sees {garage.Free} free");
        }
        else if (atomicF) log(Name + (sawFreeF ? " opens" : " stays shut"));
        else if (sawFreeF)
        {
            garage.Occupied += 1;                     // the naive admit
            log(Name + " admits");
        }
        else log(Name + " refuses");
        checkedF = true;
        return Task.CompletedTask;
    }
}

static class Garage
{
    /// RETURN: ObjectNode, the document of 'file', which stands beside this
    ///         test, read for the variants 'variantList' names (none: the text
    ///         as it stands). Every fault the HWUCON reader found is printed
    ///         with '!!' first.
    static Hwucon.ObjectNode ReadConf(string file, params string[] variantList)
    {
        Hwucon.Result result = Hwucon.Parser.Parse(File.ReadAllBytes(file), file, new Hwucon.Reading { Variants = variantList });
        foreach (Hwucon.ParseFault fault in result.FaultList) Console.WriteLine("!! " + fault);
        return result.Document;
    }

    /// RETURN: int, the number 'node' holds.
    static int Number(Hwucon.Node node) => (int)(long)((Hwucon.ScalarNode)node).Value;

    // _________________________________________________________________________
    // space -- every combination, walked by SpaceIterator
    //

    /// RETURN: int, the cars 'garage' refused of 'arriving' ones; then 'leaving'
    ///         cars drove out.
    static int Driven(Counter garage, int arriving, int leaving)
    {
        int refused = Enumerable.Range(0, arriving).Count(_ => !garage.Arrive());
        for (int i = 0; i < leaving; ++i) garage.Leave();
        return refused;
    }

    /// RETURN: nothing; every case of the space is printed as a matrix cell.
    static void Space()
    {
        var space = (Hwucon.ObjectNode)ReadConf("garage-space.conf")["space"];
        int[][] valueList = space.EntryList.Select(e => ((Hwucon.ListNode)e.Node).ItemList.Select(Number).ToArray()).ToArray();
        (int[] capacityList, int[] arrivingList, int[] leavingList) = (valueList[0], valueList[1], valueList[2]);
        Console.WriteLine("space: " + string.Join("  x  ", space.Keys.Zip(valueList, (name, values) => $"{name} {PyText.Repr(values)}")));
        Console.WriteLine("cell: cars inside / cars refused at the gate ('!!' differs from the model)");
        int mismatchN = 0;
        var cellDb = new Dictionary<(int, int), List<string>>();
        foreach (object[] point in SpaceIterator.Product(capacityList, arrivingList, leavingList))
        {
            (int capacity, int arriving, int leaving) = ((int)point[0], (int)point[1], (int)point[2]);
            var  garage   = new Counter(capacity);
            int  refused  = Driven(garage, arriving, leaving);
            int  admitted = Math.Min(arriving, capacity);
            bool sameF    = garage.Occupied == admitted - Math.Min(leaving, admitted) && refused == arriving - admitted;
            if (!sameF) ++mismatchN;
            cellDb.TryAdd((capacity, arriving), new());
            cellDb[(capacity, arriving)].Add($"{garage.Occupied}/{refused}{(sameF ? "  " : "!!")}");
        }
        foreach (int capacity in capacityList)
        {
            Console.WriteLine($"capacity {capacity}   {string.Join("  ", leavingList.Select(l => $"leave {l,-3}"))}".TrimEnd());
            foreach (int arriving in arrivingList)
                Console.WriteLine($"  arrive {arriving}   {string.Join("  ", cellDb[(capacity, arriving)].Select(c => $"{c,-9}"))}".TrimEnd());
        }
        Console.WriteLine($"cases {cellDb.Values.Sum(c => c.Count)}, differing from the model ((mismatches: {mismatchN}))");
    }

    // _________________________________________________________________________
    // borders, sizes -- chosen cases from a table of HWUCON, read for a variant
    //
    /// RETURN: int, the number of rows of the table 'borders' that differ from
    ///         what the garage did. Prints the garage's size as the text read
    ///         for 'variantList' has it, and a line per row.
    static int BorderCases(params string[] variantList)
    {
        Hwucon.ObjectNode document = ReadConf("garage-cases.conf", variantList);
        int size = Number(document["size"]), mismatchN = 0;
        Console.WriteLine($"garage of {size}");
        foreach (Hwucon.Entry row in ((Hwucon.ObjectNode)document["borders"]).EntryList)
        {
            var cell     = (Hwucon.ObjectNode)row.Node;
            int arriving = Number(cell["arriving"]), leaving = Number(cell["leaving"]);
            int inside   = Number(cell["inside"]),   refused = Number(cell["refused"]);
            var garage   = new Counter(size);
            int gotRefused = Driven(garage, arriving, leaving);
            bool differsF  = garage.Occupied != inside || gotRefused != refused;
            if (differsF) ++mismatchN;
            Console.WriteLine($"  {row.Key,-21} arrive {arriving,2}, leave {leaving,2}: inside {garage.Occupied,2}, refused {gotRefused,2}"
                              + (differsF ? $"  !! expected {inside}, {refused}" : ""));
        }
        return mismatchN;
    }

    /// RETURN: nothing; every row of the table 'borders' is printed, the text read as it stands.
    static void Borders() => Console.WriteLine($"rows differing from the table ((mismatches: {BorderCases()}))");

    /// RETURN: nothing; the table 'borders' is printed for a small and for a large garage.
    static void Sizes()
    {
        int mismatchN = 0;
        foreach (string variant in new[] { "GARAGE.SMALL", "GARAGE.LARGE" })
        {
            Console.WriteLine($"read for {variant}");
            mismatchN += BorderCases(variant);
        }
        Console.WriteLine($"rows differing from the table ((mismatches: {mismatchN}))");
    }

    // _________________________________________________________________________
    // random -- a deterministic stream of arrivals and departures
    //
    /// RETURN: nothing; the summary of the drawn cars, model-checked, is printed.
    ///         Seed, capacity and the number of cars stand in 'garage-cases.conf'.
    static void RandomStream()
    {
        var setup = (Hwucon.ObjectNode)ReadConf("garage-cases.conf")["random"];
        int seed = Number(setup["seed"]), capacity = Number(setup["capacity"]), carN = Number(setup["cars"]);
        var stream = new DeterministicStream(seed);
        var garage = new Counter(capacity);
        int model = 0, arriveN = 0, refusedN = 0, leaveN = 0, emptyN = 0, mismatchN = 0;
        int[] histogram = new int[capacity + 1];
        string strip = "";
        for (int i = 0; i < carN; ++i)
        {
            if (stream.Coin(0.55))
            {
                ++arriveN;
                if (!garage.Arrive()) ++refusedN;
                model = Math.Min(capacity, model + 1);
                strip += '+';
            }
            else
            {
                ++leaveN;
                if (!garage.Leave()) ++emptyN;
                model = Math.Max(0, model - 1);
                strip += '-';
            }
            if (garage.Occupied != model) ++mismatchN;
            histogram[garage.Occupied] += 1;
        }
        Console.WriteLine($"seed {seed}, garage of {capacity}, {carN} cars drawn: '+' arrives, '-' leaves");
        Console.WriteLine("first 60: " + strip[..60]);
        Console.WriteLine($"arrivals {arriveN}, refused {refusedN}; departures {leaveN}, from an empty garage {emptyN}");
        Console.WriteLine("cars inside after each event:");
        for (int n = 0; n < histogram.Length; ++n) Console.WriteLine($"    {n}  {histogram[n],4}  {new string('#', histogram[n] / 10)}");
        Console.WriteLine($"steps differing from the model ((mismatches: {mismatchN}))");
    }

    // _________________________________________________________________________
    // race -- two gates on drawn timelines
    //
    /// YIELD: (string a, string b), every pair of timelines in four ticks in which
    ///        each of two gates fires twice, never at the same tick.
    static IEnumerable<(string a, string b)> InterleavingList()
    {
        int[] tick = [0, 1, 2, 3];
        static string Line(int x, int y) => string.Concat(Enumerable.Range(0, 4).Select(t => t == x || t == y ? '1' : ' '));
        foreach (object[] point in SpaceIterator.Product(tick, tick, tick, tick))
        {
            int[] p = point.Cast<int>().ToArray();
            if (p[0] < p[1] && p[2] < p[3] && p.Distinct().Count() == 4) yield return (Line(p[0], p[1]), Line(p[2], p[3]));
        }
    }

    /// RETURN: nothing; every interleaving of two gates at one space was played.
    static void Race(bool atomicF)
    {
        Console.WriteLine("one free space, two gates, one car at each; timelines: a digit fires");
        Console.WriteLine("    gate A  gate B  what happens                                    inside");
        int overbookedN = 0;
        foreach ((string a, string b) in InterleavingList())
        {
            var garage    = new Counter(1);
            var eventList = new List<string>();
            Async.Run(() => new TriggerDispatcher(new Gate("A", a, garage, atomicF, eventList.Add),
                                                  new Gate("B", b, garage, atomicF, eventList.Add)).Run());
            bool overF = garage.Occupied > garage.Capacity;
            if (overF) ++overbookedN;
            Console.WriteLine($"    \"{a}\"  \"{b}\"  {string.Join(", ", eventList),-46}  {garage.Occupied} {(overF ? "!!" : "")}".TrimEnd());
        }
        Console.WriteLine($"interleavings overbooking the garage ((overbooked: {overbookedN})) of {InterleavingList().Count()}");
    }

    static int Main(string[] args) =>
        new HwutRunner(args, "Demo: a garage's space counter -- a space, a stream and races, generated;")
            .Choice("space",       Space)
            .Choice("borders",     Borders)
            .Choice("sizes",       Sizes)
            .Choice("random",      RandomStream)
            .Choice("race-naive",  () => Race(false))
            .Choice("race-atomic", () => Race(true))
            .Run();
}
