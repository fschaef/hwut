// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//_____________________________________________________________________________
//
// PURPOSE: A STATE MACHINE AS A TEST'S MODEL OF THE SYSTEM UNDER TEST -- the
//          port of 'Machine' in 'python/hwut_fsm.py' (README-hwut_fsm.txt). The
//          states it may be in, the events that move it, the states it must
//          never reach. A test FIRES the events it observes; every event the
//          model does not allow, and every forbidden state entered, is WRITTEN
//          as a line -- so it lands in the GOOD file.
//
//     var m = FsmMachine.FromString("""
//         initial: idle
//         forbidden: crashed
//         idle    ---( request )---> waiting ---( grant )---> busy
//         busy    ---( release )---> idle
//         :       ---( fault )--->   crashed
//         """);
//     m.Fire("request", where: 1);     // true
//     m.Fire("release", where: 2);     // BREACH line 2: 'release' in 'waiting' -- allowed: grant
//     m.Report();
//
// The same model text, the same words, the same sorted reports as Python, and
// Python's keywords under C#'s names: 'm.PathTo("busy", masked: false)'. A
// MODEL THAT CANNOT BE MEANT throws FsmError where it is read. 'where' is an
// object: an integer names a line ('line 3'), any other value stands as its
// text, null names no place. Python's 'with m.disallowed(...):' is
// 'using (m.Disallowed(...)) { ... }'.
//_____________________________________________________________________________
#nullable disable
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;

namespace Hwut
{
    /// A MODEL THAT CANNOT BE MEANT; its message is Python's text, named with
    /// its line where read from text. Thrown where the model is read or a word
    /// it never names is asked for, never while events are fired.
    public class FsmError(string message) : ArgumentException(message) { }

    public sealed class FsmMachine
    {
        /// One transition of the model: 'Source' ---( Event )---> 'Target'.
        public readonly record struct Transition(string Source, string Event, string Target);

        /// One transition fired: where, from, by, to.
        public readonly record struct Step(object Where, string State, string Event, string Target);

        /// A block during which a mask or a forbidden state stands; its end,
        /// however it is left, lifts it: 'using (m.Disallowed(...)) { ... }'.
        sealed class Phase(Action leave) : IDisposable { public void Dispose() => leave(); }

        //  THE TEXT OF A MODEL (see 'FromString').
        static readonly Regex ARROW_RE = new(@"-+\s*\(\s*([^()]*?)\s*\)\s*-*>");
        static readonly Regex NAME_RE  = new(@"\A(?:state\s+)?([A-Za-z_][\w.\-]*)\z");
        static readonly Regex KEY_RE   = new(@"\A(initial|forbidden|final)\s*:\s*(.*)\z", RegexOptions.Singleline);

        public readonly string  Name;
        public readonly bool    DfaF;
        public readonly string  Initial;
        readonly Action<string> write;
        readonly Dictionary<(string state, string ev), SortedSet<string>> edgeDb = new();
        readonly HashSet<string> modelForbidden, finalSet;
        readonly List<string>    stateTuple, eventTuple;

        Dictionary<(string state, string ev), object> maskDb;    // state null: every state -> since
        Dictionary<string, object>  forbidDb;                    // state -> since
        Dictionary<string, object>  permitDb;                    // model-forbidden state -> since
        SortedSet<string>           current;
        Dictionary<string, int>     visitDb;
        Dictionary<Transition, int> takenDb;
        List<Step>                  traceList;

        /// The breaches seen so far.
        public int BreachN { get; private set; }

        /// RETURN: SortedSet<string>, 'items' in the order Python sorts them.
        static SortedSet<string> Sorted(IEnumerable<string> items = null) => new(items ?? [], StringComparer.Ordinal);

        /// RETURN: string, 'items' each in single quotes, separated by ', '.
        static string Quoted(IEnumerable<string> items) => string.Join(", ", items.Select(s => "'" + s + "'"));

        /// RETURN: FsmMachine over 'transitions', standing in 'initial', if
        ///         success; throws FsmError, else -- a DFA ('dfaF') with two
        ///         transitions for one (state, event); a forbidden or final
        ///         state no transition names.
        ///
        /// 'states' names states no transition touches (yet). 'write' takes one
        /// line -- every breach and report goes through it; null writes a line
        /// to Console.Out.
        public FsmMachine(IEnumerable<Transition> transitions, string initial, IEnumerable<string> forbidden = null,
                          IEnumerable<string> final = null, bool dfaF = true, string name = "fsm",
                          Action<string> write = null, IEnumerable<string> states = null)
        {
            Name       = name;
            DfaF       = dfaF;
            Initial    = initial;
            this.write = write ?? (line => Console.WriteLine(line));
            SortedSet<string> stateSet = Sorted(states);
            stateSet.Add(initial);
            foreach (Transition t in transitions)
            {
                if (!edgeDb.TryGetValue((t.Source, t.Event), out SortedSet<string> targetSet))
                    edgeDb[(t.Source, t.Event)] = targetSet = Sorted();
                if (dfaF && targetSet.Count > 0 && !targetSet.Contains(t.Target))
                    throw new FsmError($"'{t.Source}' --({t.Event})--> '{targetSet.Min}' and '{t.Target}': "
                                       + "a DFA moves one way per event -- or 'DFA=False'");
                targetSet.Add(t.Target);
                stateSet.Add(t.Source);
                stateSet.Add(t.Target);
            }
            modelForbidden = new(forbidden ?? []);
            finalSet       = new(final ?? []);
            foreach ((string word, HashSet<string> chosen) in new[] { ("forbidden", modelForbidden), ("final", finalSet) })
            {
                SortedSet<string> unknown = Sorted(chosen.Except(stateSet));
                if (unknown.Count > 0)
                    throw new FsmError(word + " state(s) " + Quoted(unknown) + ": named nowhere else in the model");
            }
            stateTuple = stateSet.ToList();
            eventTuple = Sorted(edgeDb.Keys.Select(k => k.ev)).ToList();
            Reset();
        }

        // --------------------------------------------------------- reading
        /// RETURN: FsmMachine, the model the text states, if success; throws
        ///         FsmError naming the line, else.
        ///
        /// One statement per line; '#' starts a comment:
        ///     initial: A              where the machine starts; default: the
        ///                             first state the text names
        ///     forbidden: X, Y         states the system must never enter
        ///     final: A, B             states it may end in
        ///     state A                 a state, transitions or not
        ///     A ---( ev )---> B ---( ev2 )---> C     transitions, chained
        ///     :  ---( ev )---> D      ':' is the state that began the line above
        public static FsmMachine FromString(string text, bool dfaF = true, string name = "fsm", Action<string> write = null)
        {
            var transitions = new List<Transition>();
            var states      = new List<string>();
            var declared    = new Dictionary<string, List<string>>();
            var lineOf      = new Dictionary<(string, string), (string target, int number)>();
            string first = null, previousHead = null;
            int number = 0;
            foreach (string raw in SplitLines(text))
            {
                ++number;
                string line = raw.Split('#')[0].Trim();
                if (line.Length == 0) continue;
                Match key = KEY_RE.Match(line);
                if (key.Success)
                {
                    string word = key.Groups[1].Value;
                    List<string> nameList = key.Groups[2].Value.Split(',').Where(part => part.Trim().Length > 0)
                                               .Select(part => NameOf(part, number)).ToList();
                    if (word == "initial" && nameList.Count != 1)
                        throw new FsmError($"line {number}: 'initial:' names one state");
                    if (!declared.TryAdd(word, nameList)) declared[word].AddRange(nameList);
                    continue;
                }
                //  [state, event, state, event, state ...]: odd places are events
                string[] part = ARROW_RE.Split(line);
                if (part.Length == 1)
                {
                    previousHead = NameOf(line, number);
                    first ??= previousHead;
                    states.Add(previousHead);
                    continue;
                }
                for (int i = 1; i < part.Length; i += 2)
                    if (part[i].Trim().Length == 0)
                        throw new FsmError($"line {number}: an arrow names no event -- '---( event )--->'");
                if (part[0].Trim() != ":") previousHead = NameOf(part[0], number);
                else if (previousHead == null)
                    throw new FsmError($"line {number}: ':' stands for the state of the line above, and none stands there");
                first ??= previousHead;
                string source = previousHead;
                for (int i = 1; i < part.Length; i += 2)
                {
                    string target = NameOf(part[i + 1], number), ev = part[i].Trim();
                    //  THE DFA'S CONFLICT NAMED WHERE IT STANDS: both lines.
                    if (dfaF && lineOf.TryGetValue((source, ev), out var before) && before.target != target)
                        throw new FsmError($"line {number}: '{source}' --({ev})--> '{target}', and line {before.number}: "
                                           + $"--> '{before.target}' -- a DFA moves one way per event, or 'DFA=False'");
                    lineOf.TryAdd((source, ev), (target, number));
                    transitions.Add(new Transition(source, ev, target));
                    source = target;
                }
            }
            if (first == null && !declared.ContainsKey("initial")) throw new FsmError("the model names no state");
            return new FsmMachine(transitions, declared.GetValueOrDefault("initial", [first])[0],
                                  declared.GetValueOrDefault("forbidden"), declared.GetValueOrDefault("final"),
                                  dfaF, name, write, states);
        }

        /// RETURN: string, the model in the text 'FromString' reads, one
        ///         transition per line, sorted -- what a GOOD file can show of
        ///         it (Python's 'to_string').
        public override string ToString()
        {
            var lineList = new List<string> { "initial: " + Initial };
            if (modelForbidden.Count > 0) lineList.Add("forbidden: " + string.Join(", ", Sorted(modelForbidden)));
            if (finalSet.Count > 0)       lineList.Add("final: " + string.Join(", ", Sorted(finalSet)));
            var named = new HashSet<string> { Initial };
            foreach (Transition t in EdgeList())
            {
                lineList.Add($"{t.Source} ---( {t.Event} )---> {t.Target}");
                named.Add(t.Source);
                named.Add(t.Target);
            }
            lineList.AddRange(stateTuple.Where(s => !named.Contains(s) && !modelForbidden.Contains(s)).Select(s => "state " + s));
            return string.Join("\n", lineList);
        }

        // --------------------------------------------------------- running
        /// RETURN: nothing; the machine stands in its initial state again, under
        ///         the model as written: what was seen is forgotten, and so is
        ///         every mask and every state forbidden or permitted since.
        public void Reset()
        {
            maskDb    = new();
            forbidDb  = modelForbidden.ToDictionary(s => s, s => (object)null);
            permitDb  = new();
            current   = Sorted([Initial]);
            visitDb   = new() { [Initial] = 1 };
            takenDb   = new();
            traceList = new();
            BreachN   = 0;
        }

        /// RETURN: bool, true where 'ev' moved the machine and entered no
        ///         forbidden state; false where it was not allowed where the
        ///         machine stands -- a BREACH line is written and the machine
        ///         stays -- or where it entered a forbidden state, which is
        ///         written too. 'where' is the place the breach line names.
        public bool Fire(string ev, object where = null)
        {
            SortedSet<string> moved  = Sorted();
            var               masked = new List<string>();
            foreach (string state in current)
            {
                if (!edgeDb.TryGetValue((state, ev), out SortedSet<string> targetSet)) continue;
                if (MaskedF(state, ev)) { masked.Add(state); continue; }
                foreach (string target in targetSet)
                {
                    moved.Add(target);
                    var edge = new Transition(state, ev, target);
                    takenDb[edge] = takenDb.GetValueOrDefault(edge) + 1;
                    traceList.Add(new Step(where, state, ev, target));
                }
            }
            if (moved.Count == 0)
            {
                List<string> allowed = Allowed();
                string hint = allowed.Count == 0 ? "no event leaves it" : "allowed: " + string.Join(", ", allowed);
                if (!eventTuple.Contains(ev)) hint = "an event the model never names";
                else if (masked.Count > 0)
                    hint = "disallowed" + SinceText(maskDb.TryGetValue((masked[0], ev), out object since) ? since : maskDb[(null, ev)]);
                Breach(where, $"'{ev}' in {Here()} -- {hint}");
                return false;
            }
            current = moved;
            foreach (string state in moved) visitDb[state] = visitDb.GetValueOrDefault(state) + 1;
            List<string> entered = moved.Where(forbidDb.ContainsKey).ToList();
            foreach (string state in entered)
                Breach(where, $"'{state}' entered by '{ev}' -- "
                              + (modelForbidden.Contains(state) && forbidDb[state] == null
                                 ? "a forbidden state" : "forbidden" + SinceText(forbidDb[state])));
            return entered.Count == 0;
        }

        /// RETURN: nothing; one breach more, written as 'BREACH <where>: <text>'.
        void Breach(object where, string text)
        {
            ++BreachN;
            write("BREACH" + WhereText(where) + ": " + text);
        }

        // ----------------------------------------------- the law, changing
        /// RETURN: HashSet<string>, a copy of the states forbidden NOW -- the
        ///         model's, less those permitted, with those forbidden since.
        public HashSet<string> Forbidden() => forbidDb.Keys.ToHashSet();

        /// RETURN: bool, true if 'ev' is disallowed in 'state' now -- in every
        ///         state, or in that one.
        bool MaskedF(string state, string ev) => maskDb.ContainsKey((null, ev)) || maskDb.ContainsKey((state, ev));

        /// RETURN: nothing, where 'ev' and 'state' (either may be null) are
        ///         named by the model; throws FsmError naming what is not, else.
        void Known(string ev, string state)
        {
            if (ev != null && !eventTuple.Contains(ev))
                throw new FsmError($"'{ev}': an event the model never names -- events: " + string.Join(", ", eventTuple));
            if (state != null && !stateTuple.Contains(state))
                throw new FsmError($"'{state}': a state the model never names -- states: " + string.Join(", ", stateTuple));
        }

        /// RETURN: nothing; from now on 'ev' is a breach -- in 'state' alone, or
        ///         in every state where null -- until 'Allow' lifts it; the
        ///         breach line says 'disallowed since <where>'. A mask already
        ///         standing keeps its 'where'. Throws FsmError where the model
        ///         names no such event or state.
        public void Disallow(string ev, string state = null, object where = null)
        {
            Known(ev, state);
            maskDb.TryAdd((state, ev), where);
        }

        /// RETURN: nothing; the mask 'Disallow(ev, state)' set is lifted; a mask
        ///         set for another scope stays. 'where' is not kept. Throws
        ///         FsmError where the model names no such event or state.
        public void Allow(string ev, string state = null, object where = null)
        {
            Known(ev, state);
            maskDb.Remove((state, ev));
        }

        /// RETURN: nothing; from now on entering 'state' is a breach, until
        ///         'Permit'. Where the machine STANDS in it, one BREACH line is
        ///         written at once. Throws FsmError where the model names no
        ///         such state.
        public void Forbid(string state, object where = null)
        {
            Known(null, state);
            if (!forbidDb.TryAdd(state, where)) return;
            permitDb.Remove(state);
            if (current.Contains(state)) Breach(where, $"stands in '{state}' -- forbidden{SinceText(where)}");
        }

        /// RETURN: nothing; 'state' is no longer forbidden -- a state of the
        ///         model's own 'forbidden:' too, until 'Forbid' again (the
        ///         report says 'permitted' for that one). Throws FsmError where
        ///         the model names no such state.
        public void Permit(string state, object where = null)
        {
            Known(null, state);
            if (forbidDb.Remove(state) && modelForbidden.Contains(state)) permitDb[state] = where;
        }

        /// RETURN: IDisposable, 'ev' disallowed (see 'Disallow') until it is
        ///         disposed of -- 'using (m.Disallowed(...)) { ... }'.
        public IDisposable Disallowed(string ev, string state = null, object where = null)
        {
            Disallow(ev, state, where);
            return new Phase(() => Allow(ev, state));
        }

        /// RETURN: IDisposable, 'state' forbidden (see 'Forbid') until it is
        ///         disposed of.
        public IDisposable Forbidding(string state, object where = null)
        {
            Forbid(state, where);
            return new Phase(() => Permit(state));
        }

        /// RETURN: string, where the machine stands: "'idle'", or "{'a', 'b'}"
        ///         for a set.
        string Here() => current.Count == 1 ? Quoted(current) : "{" + Quoted(current) + "}";

        // ------------------------------------------------------- questions
        /// The one state the machine stands in; throws FsmError where it is a
        /// set of states ('dfaF' false): ask 'Current'.
        public string State => current.Count == 1 ? current.Min
                               : throw new FsmError($"the machine stands in {Here()}: ask 'current()'");

        /// Every state the machine stands in, sorted.
        public IReadOnlyCollection<string> Current => current;

        /// RETURN: bool, true if the machine stands in 'state'.
        public bool InState(string state) => current.Contains(state);

        /// RETURN: bool, true if 'ev' would move the machine now.
        public bool Can(string ev) => current.Any(s => edgeDb.ContainsKey((s, ev)) && !MaskedF(s, ev));

        /// RETURN: List<string>, the events that would move the machine now,
        ///         sorted.
        public List<string> Allowed() =>
            Sorted(edgeDb.Keys.Where(k => current.Contains(k.state) && !MaskedF(k.state, k.ev)).Select(k => k.ev)).ToList();

        /// Every transition fired, in order.
        public IReadOnlyList<Step> Trace => traceList;

        // ------------------------------------------------- the model alone
        /// RETURN: List<Transition>, every transition of the model, sorted by
        ///         source, event and target; without the masked ones where
        ///         'masked'.
        List<Transition> EdgeList(bool masked = false) =>
            edgeDb.Where(e => !masked || !MaskedF(e.Key.state, e.Key.ev))
                  .OrderBy(e => e.Key.state, StringComparer.Ordinal).ThenBy(e => e.Key.ev, StringComparer.Ordinal)
                  .SelectMany(e => e.Value.Select(target => new Transition(e.Key.state, e.Key.ev, target))).ToList();

        /// RETURN: List<string>, the shortest sequence of events from 'start' --
        ///         the initial state where null, "now" for where the machine
        ///         stands -- into 'state', if one exists (empty where 'start'
        ///         is 'state'); among equally short paths the one first in
        ///         event order; under the masks standing now unless not
        ///         'masked'; null, else: 'state' cannot be reached from there.
        public List<string> PathTo(string state, string start = null, bool masked = true)
        {
            SortedSet<string> startSet = start == "now" ? Sorted(current) : Sorted([start ?? Initial]);
            if (startSet.Contains(state)) return [];
            ILookup<string, Transition> successor = EdgeList(masked).ToLookup(t => t.Source);
            var queue = new Queue<(string state, List<string> path)>(startSet.Select(s => (s, new List<string>())));
            var seen  = new HashSet<string>(startSet);
            while (queue.TryDequeue(out var head))
                foreach (Transition t in successor[head.state])
                {
                    if (!seen.Add(t.Target)) continue;
                    List<string> path = [.. head.path, t.Event];
                    if (t.Target == state) return path;
                    queue.Enqueue((t.Target, path));
                }
            return null;
        }

        /// RETURN: bool, true if 'state' can be reached from 'start' (see
        ///         'PathTo').
        public bool StateReachable(string state, string start = null, bool masked = true) => PathTo(state, start, masked) != null;

        /// RETURN: SortedSet<string>, the states forbidden now where 'masked',
        ///         the model's own else.
        SortedSet<string> ForbiddenOf(bool masked) => Sorted(masked ? forbidDb.Keys : modelForbidden);

        /// RETURN: List<string>, the states no path from the initial state
        ///         reaches, forbidden ones left out -- sorted; under the masks
        ///         unless not 'masked'.
        public List<string> Unreachable(bool masked = true) =>
            stateTuple.Where(s => !ForbiddenOf(masked).Contains(s) && !StateReachable(s, null, masked)).ToList();

        /// RETURN: List<string>, the states no event leaves that are neither
        ///         final nor forbidden -- where a system would hang -- sorted;
        ///         under the masks unless not 'masked'.
        public List<string> DeadEnds(bool masked = true)
        {
            HashSet<string> left = EdgeList(masked).Select(t => t.Source).ToHashSet();
            return stateTuple.Where(s => !left.Contains(s) && !finalSet.Contains(s) && !ForbiddenOf(masked).Contains(s)).ToList();
        }

        /// RETURN: List<string>, the forbidden states the model lets the system
        ///         reach from the initial state -- sorted; under the masks and
        ///         the states forbidden now unless not 'masked'.
        public List<string> ForbiddenReachable(bool masked = true) =>
            ForbiddenOf(masked).Where(s => StateReachable(s, null, masked)).ToList();

        /// RETURN: int, how many findings the MODEL has, each written as one
        ///         line 'MODEL: ...' -- states no path reaches, dead ends,
        ///         forbidden states it lets be reached (with the shortest way
        ///         there); under the masks standing now unless not 'masked'; 0
        ///         for none.
        public int Check(bool masked = true)
        {
            List<string> lineList = [
                .. Unreachable(masked).Select(s => $"MODEL: '{s}' cannot be reached"),
                .. DeadEnds(masked).Select(s => $"MODEL: '{s}' is a dead end -- no event leaves it"),
                .. ForbiddenReachable(masked).Select(s => $"MODEL: forbidden '{s}' is reachable: " + string.Join(" ", PathTo(s, null, masked)))];
            lineList.ForEach(write);
            return lineList.Count;
        }

        // --------------------------------------------------------- the end
        /// RETURN: int, the breaches seen, counting a non-final end; written
        ///         before it, sorted, what the events covered of the model --
        ///         states counted without the forbidden ones:
        ///             fsm: 3 of 3 states visited, 3 of 4 transitions taken, 1 breach
        ///               taken      idle ---( request )---> waiting   x2
        ///               not taken  busy ---( fault )---> crashed
        ///               never in   ...
        ///               ended in   'idle'
        ///         then the masks and forbidden or permitted states still
        ///         standing; a machine with final states that ends elsewhere
        ///         adds a BREACH line.
        public int Report()
        {
            List<Transition> allEdge = EdgeList();
            bool endF   = finalSet.Count == 0 || current.Overlaps(finalSet);
            int  breach = BreachN + (endF ? 0 : 1);
            //  A FORBIDDEN STATE IS NO GOAL OF COVERAGE: counted out.
            List<string> goal = stateTuple.Where(s => !modelForbidden.Contains(s)).ToList();
            write($"{Name}: {goal.Count(visitDb.ContainsKey)} of {goal.Count} states visited, {takenDb.Count} of {allEdge.Count} "
                  + $"transitions taken, {breach} breach{(breach == 1 ? "" : "es")}");
            foreach (Transition t in allEdge)
            {
                int n = takenDb.GetValueOrDefault(t);
                write($"  {(n > 0 ? "taken    " : "not taken")}  {t.Source} ---( {t.Event} )---> {t.Target}{(n > 1 ? "   x" + n : "")}");
            }
            foreach (string s in goal.Where(s => !visitDb.ContainsKey(s))) write($"  never in   '{s}'");
            write("  ended in   " + Here());
            //  A PHASE NEVER LIFTED IS SAID: what still stands at the end.
            foreach (var mask in maskDb.OrderBy(m => m.Key.ev, StringComparer.Ordinal).ThenBy(m => m.Key.state ?? "", StringComparer.Ordinal))
                write($"  disallowed '{mask.Key.ev}' {(mask.Key.state == null ? "in every state" : $"in '{mask.Key.state}'")}{SinceText(mask.Value)}");
            foreach (string s in Sorted(forbidDb.Keys.Except(modelForbidden))) write($"  forbidden  '{s}'{SinceText(forbidDb[s])}");
            foreach (string s in Sorted(permitDb.Keys)) write($"  permitted  '{s}'{SinceText(permitDb[s])}");
            if (!endF) write("BREACH: ended in " + Here() + " -- final: " + string.Join(", ", Sorted(finalSet)));
            return breach;
        }

        // --------------------------------------------------------- helpers
        /// RETURN: string, the state named by 'text' -- 'A' or 'state A' -- if
        ///         success; throws FsmError naming line 'number', else.
        static string NameOf(string text, int number)
        {
            Match found = NAME_RE.Match(text.Trim());
            return found.Success ? found.Groups[1].Value
                   : throw new FsmError($"line {number}: '{text.Trim()}' names no state -- a state is a word ('A', 'state A')");
        }

        /// RETURN: string, " line 3" for the integer 3, " <text>" for any other
        ///         value, "" for null -- the place a breach line names.
        static string WhereText(object where) => where switch { null => "", int or long => " line " + where, _ => " " + where };

        /// RETURN: string, " since line 9" for 9, " since <text>" for a text, ""
        ///         for null -- when a mask or a forbidden state began.
        static string SinceText(object where) => where == null ? "" : " since" + WhereText(where);

        /// RETURN: string[], 'text' cut at its line boundaries as Python's
        ///         'str.splitlines' cuts; no empty last piece after a final one.
        internal static string[] SplitLines(string text)
        {
            string[] line = Regex.Split(text, "\r\n|[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]");
            return line[^1].Length == 0 ? line[..^1] : line;
        }
    }
}
