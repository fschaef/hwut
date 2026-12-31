/* @hwut {
 *     title:      "TriggerDispatcher: schedule, priority, and the end of time"
 *     tools:      ["dev.dotnet"]
 *     build      { framework: "make", target: "%.exe" }
 *     execute:    "%( dev.sh ./%.exe )"
 *     choices {
 *         abstract    { requirements: ["test_writing_support.csharp.timeline"] }
 *         cancel      { requirements: ["test_writing_support.csharp.timeline"] }
 *         edges       { requirements: ["test_writing_support.csharp.timeline"] }
 *         priority    { requirements: ["test_writing_support.csharp.timeline"] }
 *         schedule    { requirements: ["test_writing_support.csharp.timeline"] }
 *         stable      { requirements: ["test_writing_support.csharp.timeline"] }
 *         stop        { requirements: ["test_writing_support.csharp.timeline"] }
 *         termination { requirements: ["test_writing_support.csharp.timeline"] }
 *         yielding    { requirements: ["test_writing_support.csharp.timeline"] }
 *     }
 *     interactive: true
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: The C# port of 'python/TEST/test-deterministic-timeline.py', choice
 *          for choice, held against its GOOD files by '.link'. 'Async.Run' is
 *          'asyncio.run': the dispatcher's run yields to a consumer beside it
 *          exactly as there.
 * _____________________________________________________________________________
 */
using System;
using System.Threading;
using System.Threading.Tasks;
using Hwut;

/// A trigger that fires and does NOT override 'OnTermination'.
class MuteTrigger : Trigger
{
    public MuteTrigger(string name, string timeline, string note = "  (no on_termination override)") : base(timeline, name) =>
        Console.WriteLine("SETUP: " + PyText.Ljust(name, 7) + " |" + timeline + "|" + note);

    /// RETURN: Task, ended; says that this trigger fired, and at which tick.
    public override Task Fire(int pseudoTime)
    {
        Console.WriteLine($"  [t:{pseudoTime}] {Name} fires");
        return Task.CompletedTask;
    }
}

/// A trigger that says what it is asked to do, and when.
class SpeakingTrigger(string name, string timeline) : MuteTrigger(name, timeline, "")
{
    /// RETURN: nothing; says that the timeline has passed, and where.
    public override void OnTermination(int endTick) => Console.WriteLine($"  [end:{endTick}] {Name} notified");
}

/// A trigger that fires once, then asks the run to leave.
class StoppingTrigger(string name, string timeline) : SpeakingTrigger(name, timeline)
{
    public TriggerDispatcher Dispatcher;

    /// RETURN: Task, ended; fires, then asks the dispatcher to stop.
    public override async Task Fire(int pseudoTime)
    {
        await base.Fire(pseudoTime);
        Console.WriteLine("  ... asks the dispatcher to stop");
        Dispatcher.Stop();
    }
}

/// A provider: one item per tick, end-of-stream announced at the end.
class ProducingTrigger : Trigger
{
    public string Item;
    public bool   Finished;

    public ProducingTrigger(string name, string timeline) : base(timeline, name) =>
        Console.WriteLine("SETUP: " + PyText.Ljust(name, 7) + " |" + timeline + "|");

    /// RETURN: Task, ended; one item prepared, stamped with its tick.
    public override Task Fire(int pseudoTime)
    {
        Item = "item@" + pseudoTime;
        Console.WriteLine($"  [t:{pseudoTime}] {Name} prepared {Item}");
        return Task.CompletedTask;
    }

    /// RETURN: nothing; end-of-stream announced to the consumer.
    public override void OnTermination(int endTick)
    {
        Finished = true;
        Console.WriteLine($"  [end:{endTick}] {Name} announced end-of-stream");
    }
}

static class TestDeterministicTimeline
{
    /// RETURN: nothing; the section heading is printed.
    static void Banner(string label) => Console.WriteLine("\n--- " + label + " ---");

    /// RETURN: nothing; a dispatcher over 'trigger' ran to completion.
    static void Dispatch(params Trigger[] trigger) => Async.Run(() => new TriggerDispatcher(trigger).Run());

    /// RETURN: nothing; a digit's position is its tick.
    static void RunSchedule()
    {
        Banner("staggered: A at 0, B at 2, C at 4");
        Dispatch(new SpeakingTrigger("A", "1    "),
                 new SpeakingTrigger("B", "  1  "),
                 new SpeakingTrigger("C", "    1"));

        Banner("a SHORT timeline stops contributing; the long one goes on");
        Dispatch(new SpeakingTrigger("SHORT", "11"),
                 new SpeakingTrigger("LONG",  "111111"));

        Banner("the SCHEDULE as built -- '[tick] (priority)name'");
        Console.WriteLine(new TriggerDispatcher(new SpeakingTrigger("A", "12"),
                                                new SpeakingTrigger("B", "21")));
    }

    /// RETURN: nothing; lower digit first within one tick.
    static void RunPriority()
    {
        Banner("digits swap between ticks: B leads at 0, A leads at 1");
        Dispatch(new SpeakingTrigger("A", "21"),
                 new SpeakingTrigger("B", "12"));

        Banner("0 is the strongest digit, 9 the weakest");
        Dispatch(new SpeakingTrigger("WEAK",   "9"),
                 new SpeakingTrigger("STRONG", "0"));
    }

    /// RETURN: nothing; equal digits fire in registration order.
    static void RunStable()
    {
        Banner("three triggers, all digit 1 at tick 0");
        Dispatch(new SpeakingTrigger("first",  "1"),
                 new SpeakingTrigger("second", "1"),
                 new SpeakingTrigger("third",  "1"));

        Banner("registered BACKWARDS -- the order follows registration, not the name");
        Dispatch(new SpeakingTrigger("third",  "1"),
                 new SpeakingTrigger("second", "1"),
                 new SpeakingTrigger("first",  "1"));
    }

    /// RETURN: nothing; the end of the timeline is an event with a stated tick.
    static void RunTermination()
    {
        Banner("end_tick is the LENGTH -- 5 characters, last firing at tick 0");
        Dispatch(new SpeakingTrigger("EARLY", "1    "));

        Banner("a trigger that NEVER fires is notified all the same");
        Dispatch(new SpeakingTrigger("FIRES",  "1  "),
                 new SpeakingTrigger("SILENT", "   "));

        Banner("the LONGEST timeline sets end_tick for everybody");
        Dispatch(new SpeakingTrigger("SHORT", "1"),
                 new SpeakingTrigger("LONG",  "1      "));

        Banner("a trigger that does not override is simply silent at the end");
        Dispatch(new SpeakingTrigger("SPEAKS", "1 "),
                 new MuteTrigger("MUTE",       "1 "));
    }

    /// RETURN: Task, ended once the end is announced; each item was taken as it
    ///         appeared.
    static async Task Consume(ProducingTrigger producer)
    {
        for (int taken = 0; ; ++taken)
        {
            while (producer.Item == null)
            {
                if (producer.Finished)
                {
                    Console.WriteLine($"  consumer saw end-of-stream after {taken} item(s)");
                    return;
                }
                await Task.Yield();
            }
            Console.WriteLine("        consumer took " + producer.Item);
            producer.Item = null;
        }
    }

    /// RETURN: Task, ended; the run yields to a consumer between firings.
    static async Task RunYielding()
    {
        Banner("producer fires at every tick; consumer waits between them");
        var producer = new ProducingTrigger("PROD", "111");
        await Task.WhenAll(new TriggerDispatcher(producer).Run(), Consume(producer));
        Console.WriteLine();
        Console.WriteLine("Each item was taken BEFORE the next tick prepared one: the run yields.");
    }

    /// RETURN: nothing; a stopped run is an ended run: it still announces.
    static void RunStop()
    {
        Banner("stop() after the first tick -- ticks 1.. are not walked, the announcement still comes");
        var stopper = new StoppingTrigger("STOPPER", "1111");
        stopper.Dispatcher = new TriggerDispatcher(stopper, new SpeakingTrigger("OTHER", "1111"));
        Async.Run(() => stopper.Dispatcher.Run());
        Console.WriteLine();
        Console.WriteLine("end_tick is still the timeline's length, not the tick the run stopped at.");
    }

    /// RETURN: Task, ended; a cancellation is an abandonment: it announces
    ///         nothing. The run fired tick 0 when it was called ('Async').
    static async Task RunCancel()
    {
        Banner("cancel() the task carrying run() -- no announcement follows");
        using var cancel = new CancellationTokenSource();
        Task run = new TriggerDispatcher(new SpeakingTrigger("A", "1111111111")).Run(cancel.Token);
        cancel.Cancel();
        try { await run; }
        catch (OperationCanceledException) { Console.WriteLine("  run() was cancelled"); }
        Console.WriteLine();
        Console.WriteLine("No '[end:..]' line above: the triggers were abandoned, not ended.");
    }

    /// RETURN: nothing; degenerate timelines announce and do not fail.
    static void RunEdges()
    {
        Banner("an EMPTY timeline -- end_tick 0");
        Dispatch(new SpeakingTrigger("EMPTY", ""));

        Banner("a timeline of BLANKS -- no digit, so nothing fires");
        Dispatch(new SpeakingTrigger("BLANK", "    "));

        Banner("NO TRIGGERS at all -- nothing to announce, and no failure");
        Dispatch();
        Console.WriteLine("  (dispatcher ran; nothing was scheduled)");

        Banner("a timeline of blanks beside one that fires");
        Dispatch(new SpeakingTrigger("BLANK", "   "),
                 new SpeakingTrigger("FIRES", " 1 "));
    }

    /// RETURN: nothing; 'Fire' refuses; 'OnTermination' is silent.
    static void RunAbstract()
    {
        Banner("the BASE 'fire' is abstract -- it refuses");
        try { Dispatch(new Trigger("1", "BARE")); }
        catch (NotImplementedException)
        {
            Console.WriteLine("  NotImplementedError -- as owed: a trigger must say what it does");
        }

        Banner("the BASE 'on_termination' is optional -- it is silent");
        new Trigger("", "BARE").OnTermination(0);
        Console.WriteLine("  returned quietly; nothing raised, nothing printed");

        Banner("a NAME given is the name kept");
        Console.WriteLine("  name: " + new Trigger("1", "GIVEN").Name);
    }

    static int Main(string[] args) =>
        new HwutRunner(args, "TriggerDispatcher: schedule, priority, and the end of time")
            .Choice("schedule",    RunSchedule)
            .Choice("priority",    RunPriority)
            .Choice("stable",      RunStable)
            .Choice("termination", RunTermination)
            .Choice("yielding",    RunYielding)
            .Choice("stop",        RunStop)
            .Choice("cancel",      RunCancel)
            .Choice("edges",       RunEdges)
            .Choice("abstract",    RunAbstract)
            .Run();
}
