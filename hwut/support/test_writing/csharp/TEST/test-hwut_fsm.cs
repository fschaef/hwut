/* @hwut {
 *     title:      "hwut_fsm: a state machine as the test's model of the system"
 *     tools:      ["dev.dotnet"]
 *     build      { framework: "make", target: "%.exe" }
 *     execute:    "%( dev.sh ./%.exe )"
 *     choices {
 *         syntax    { requirements: ["test_writing_support.csharp.fsm"] }
 *         refused   { requirements: ["test_writing_support.csharp.fsm"] }
 *         dfa       { requirements: ["test_writing_support.csharp.fsm"] }
 *         nfa       { requirements: ["test_writing_support.csharp.fsm"] }
 *         forbidden { requirements: ["test_writing_support.csharp.fsm"] }
 *         model     { requirements: ["test_writing_support.csharp.fsm"] }
 *         report    { requirements: ["test_writing_support.csharp.fsm"] }
 *         masks     { requirements: ["test_writing_support.csharp.fsm"] }
 *     }
 *     interactive: true
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: The C# port of 'python/TEST/test-hwut_fsm.py', choice for choice,
 *          held against its GOOD files by '.link'.
 * _____________________________________________________________________________
 */
using System;
using System.Collections.Generic;
using System.Linq;
using Hwut;

static class TestHwutFsm
{
    //  THE PROTOCOL OF EVERY CHOICE: a request is waited on, granted, released;
    //  a fault while busy crashes it -- which must never happen.
    const string PROTOCOL = """

            initial:   idle
            forbidden: crashed
            final:     idle
            idle    ---( request )---> waiting ---( grant )---> busy
            busy    ---( release )---> idle
            :       ---( fault )--->   crashed       # the state that began line 6
            waiting ---( cancel )---> idle

        """;

    /// RETURN: nothing; the section heading is printed.
    static void Banner(string label) => Console.WriteLine("\n--- " + label + " ---");

    /// RETURN: string, a path as Python prints the tuple, 'None' for null.
    static string Path(List<string> eventList) => eventList == null ? "None" : PyText.TupleRepr(eventList);

    /// RETURN: nothing; 'call' ran; what it refused is printed.
    static void Attempt(Action call)
    {
        try { call(); }
        catch (FsmError error) { Console.WriteLine("FsmError: " + error.Message); }
    }

    /// RETURN: nothing; models read from text and written back.
    static void RunSyntax()
    {
        Banner("the protocol, written back");
        Console.WriteLine(FsmMachine.FromString(PROTOCOL));
        Banner("the author's form: 'state', a chain, ':', blanks around '-->'");
        Console.WriteLine(FsmMachine.FromString("""
                state A ---( event )---> state B
                :                ---(event2)---> state C ---(event) --> state D
                state E          # no transition yet
            """));
    }

    /// RETURN: nothing; each model that cannot be meant, and why.
    static void RunRefused()
    {
        foreach (string text in new[] { "A ---( x )---> B\n: ---( x )---> C",
                                        "A ---(  )---> B",
                                        ": ---( x )---> B",
                                        "A B ---( x )---> C",
                                        "initial: A, B\nA ---( x )---> B",
                                        "forbidden: Q\nA ---( x )---> B",
                                        "# nothing but a comment" })
        {
            Banner(text.Replace("\n", " | "));
            Attempt(() => { FsmMachine.FromString(text); Console.WriteLine("accepted"); });
        }
    }

    /// RETURN: nothing; events fired, one machine.
    static void RunDfa()
    {
        FsmMachine m = FsmMachine.FromString(PROTOCOL);
        int number = 0;
        foreach (string ev in new[] { "request", "release", "grant", "release", "jump", "request" })
        {
            bool moved = m.Fire(ev, where: ++number);
            Console.WriteLine($"    {ev,-8} -> {PyText.Bool(moved),-5} now {m.State,-8} allowed: {string.Join(", ", m.Allowed())}");
        }
        Banner("questions where it stands");
        Console.WriteLine("can('grant')   " + PyText.Bool(m.Can("grant")));
        Console.WriteLine("can('release') " + PyText.Bool(m.Can("release")));
        Console.WriteLine("in_state('waiting') " + PyText.Bool(m.InState("waiting")));
        Console.WriteLine("trace: " + string.Join(" ", m.Trace.Select(s => $"{s.Where}:{s.Event}>{s.Target}")));
    }

    /// RETURN: nothing; 'dfaF' false: several states at once.
    static void RunNfa()
    {
        FsmMachine m = FsmMachine.FromString("""
            A ---( x )---> B ---( y )---> D
            : ---( x )---> C ---( y )---> E
            C ---( z )---> F
            """, dfaF: false);
        foreach (string ev in new[] { "x", "z", "y" })
        {
            m.Fire(ev, where: "t=" + ev);
            Console.WriteLine("    after " + ev + ": " + string.Join(", ", m.Current));
        }
        Banner("'state' asked of a set");
        m.Reset(); m.Fire("x");
        Attempt(() => Console.WriteLine(m.State));
    }

    /// RETURN: nothing; a forbidden state entered.
    static void RunForbidden()
    {
        FsmMachine m = FsmMachine.FromString(PROTOCOL);
        int number = 0;
        foreach (string ev in new[] { "request", "grant", "fault" })
        {
            bool moved = m.Fire(ev, where: ++number);
            Console.WriteLine($"    {ev,-8} -> {PyText.Bool(moved)}");
        }
        Console.WriteLine("now in " + m.State + " -- breaches: " + m.BreachN);
    }

    /// RETURN: nothing; the model alone.
    static void RunModel()
    {
        FsmMachine m = FsmMachine.FromString(PROTOCOL + "\n    state limbo\n    limbo ---( kick )---> idle\n");
        int found = m.Check();
        Console.WriteLine("check: " + found);
        Banner("path_to");
        foreach (string state in new[] { "busy", "crashed", "limbo", "idle" })
            Console.WriteLine($"    {state,-8} {Path(m.PathTo(state))}");
        m.Fire("request");
        Console.WriteLine("    busy from now: " + Path(m.PathTo("busy", start: "now")));
        Console.WriteLine("    state_reachable('idle', start='now'): " + PyText.Bool(m.StateReachable("idle", start: "now")));
    }

    /// RETURN: nothing; coverage, and an end outside the final states.
    static void RunReport()
    {
        FsmMachine m = FsmMachine.FromString(PROTOCOL, name: "protocol");
        foreach (string ev in new[] { "request", "grant", "release", "request", "grant" }) m.Fire(ev);
        int breach = m.Report();
        Console.WriteLine("report returns " + breach);
    }

    /// RETURN: nothing; the law changing while the machine runs.
    static void RunMasks()
    {
        FsmMachine m = FsmMachine.FromString(PROTOCOL);
        Banner("'grant' disallowed in every state, since line 2");
        m.Disallow("grant", where: 2);
        m.Fire("request", where: 3);
        Console.WriteLine("    allowed now: " + string.Join(", ", m.Allowed()) + " -- can('grant'): " + PyText.Bool(m.Can("grant")));
        m.Fire("grant", where: 4);
        Console.WriteLine("    path_to('busy'):               " + Path(m.PathTo("busy")));
        Console.WriteLine("    path_to('busy', masked=False): " + Path(m.PathTo("busy", masked: false)));
        int found = m.Check();
        Console.WriteLine("    check(): " + found);
        found = m.Check(masked: false);
        Console.WriteLine("    check(masked=False): " + found);
        Banner("allowed again; 'busy' forbidden while standing in it");
        m.Allow("grant", where: 5);
        m.Fire("grant", where: 6);
        m.Forbid("busy", where: 7);
        m.Fire("release", where: 8);
        m.Fire("request", where: 9);
        m.Fire("grant", where: 10);
        Banner("permitted: 'busy', and the model's own 'crashed'");
        m.Permit("busy", where: 11);
        m.Permit("crashed", where: 12);
        bool moved = m.Fire("fault", where: 13);
        Console.WriteLine("    fault -> " + PyText.Bool(moved) + " -- now in " + m.State);
        Banner("a phase: 'release' disallowed in 'busy' for a block");
        m.Reset();
        m.Fire("request"); m.Fire("grant");
        using (m.Disallowed("release", state: "busy", where: "phase")) m.Fire("release", where: 20);
        m.Fire("release", where: 21);
        m.Disallow("cancel", where: 22);
        m.Report();
        Banner("refused: a word the model never names");
        Attempt(() => m.Disallow("jump"));
        Attempt(() => m.Forbid("limbo"));
        Attempt(() => m.Allow("grant", state: "nowhere"));
    }

    static int Main(string[] args) =>
        new HwutRunner(args, "hwut_fsm: a state machine as the test's model of the system")
            .Choice("syntax",    RunSyntax)
            .Choice("refused",   RunRefused)
            .Choice("dfa",       RunDfa)
            .Choice("nfa",       RunNfa)
            .Choice("forbidden", RunForbidden)
            .Choice("model",     RunModel)
            .Choice("report",    RunReport)
            .Choice("masks",     RunMasks)
            .Run();
}
