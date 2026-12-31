// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//_____________________________________________________________________________
//
// PURPOSE: RACES DRAWN AS STRINGS -- the port of
//          'python/deterministic_timeline.py': the position of a digit in a
//          trigger's timeline is its tick, the digit its priority within the
//          tick (0 first), equal digits in registration order.
//
//         Trigger A: "1  12 1"
//         Trigger B: " 1  1 2"
//
//     class MyTrigger(string timeline, string name) : Trigger(timeline, name) {
//         public override Task Fire(int pseudoTime) {
//             Console.WriteLine(Name + " fired"); return Task.CompletedTask;
//         }
//     }
//     Async.Run(() => new TriggerDispatcher(a, b, c).Run());
//
// 'Run' fires every trigger due at a tick in order and YIELDS after each, so a
// consumer beside it takes what was produced before the next tick. THE END OF
// THE TIMELINE IS AN EVENT: every trigger is told 'OnTermination(endTick)',
// 'endTick' the length of the longest timeline -- also after 'Stop()'. A
// cancelled run announces nothing: a cancellation is an abandonment, not an
// ending.
//_____________________________________________________________________________
#nullable disable
using System;
using System.Collections.Generic;
using System.Linq;
using System.Runtime.CompilerServices;
using System.Threading;
using System.Threading.Tasks;

namespace Hwut
{
    /// ONE DISPATCHABLE EVENT OF A TIMELINE. 'Fire' REFUSES in the base -- a
    /// trigger that does nothing at its tick has no reason to stand in the
    /// timeline -- but the class is not 'abstract', as Python's is not: a
    /// Trigger can be made, and refuses only when it fires.
    public class Trigger
    {
        /// The timeline: a digit '0'..'9' at position t fires at tick t, the
        /// digit its priority (lower first); anything else is no firing.
        public readonly string Timeline;
        /// The name a report prints.
        public readonly string Name;

        /// RETURN: Trigger on 'timeline', named 'name' -- 'trigger-<identity>'
        ///         where 'name' is null or empty.
        public Trigger(string timeline, string name = "")
        {
            Timeline = timeline;
            Name     = string.IsNullOrEmpty(name) ? "trigger-" + RuntimeHelpers.GetHashCode(this) : name;
        }

        /// RETURN: Task, the action this trigger performs at 'pseudoTime', a
        ///         tick its timeline marked with a digit; it may await. Throws
        ///         NotImplementedException in the base: a derived class says
        ///         what it does.
        public virtual Task Fire(int pseudoTime) =>
            throw new NotImplementedException("Trigger.Fire: a trigger must say what it does");

        /// RETURN: nothing; the action this trigger performs once the timeline
        ///         has passed -- announcing end-of-stream, typically. 'endTick'
        ///         is the timeline's length. Does nothing in the base; it
        ///         awaits nothing: the run is over, nobody is left to yield to.
        public virtual void OnTermination(int endTick) { }
    }

    public sealed class TriggerDispatcher
    {
        readonly List<Trigger>                               triggerList;
        readonly List<List<(int priority, Trigger trigger)>> triggerTimeDb;
        bool                                                 runningF = true;

        /// RETURN: TriggerDispatcher over 'triggers', its timeline built: one
        ///         entry per tick up to the longest timeline; entry t holds
        ///         the firings whose timeline carries a digit at position t,
        ///         by priority, equal ones in registration order.
        public TriggerDispatcher(params Trigger[] triggers)
        {
            triggerList = triggers.ToList();
            int endTick = triggerList.Select(t => t.Timeline.Length).DefaultIfEmpty(0).Max();
            triggerTimeDb = Enumerable.Range(0, endTick).Select(tick =>
                triggerList.Where(t => tick < t.Timeline.Length && char.IsAsciiDigit(t.Timeline[tick]))
                           .Select(t => (t.Timeline[tick] - '0', t))
                           .OrderBy(firing => firing.Item1)          // LINQ's order is stable
                           .ToList()).ToList();
        }

        /// RETURN: nothing; the run leaves the timeline at the next firing and
        ///         still announces termination on its way out.
        public void Stop() => runningF = false;

        /// RETURN: Task, ended once the timeline is walked -- or 'Stop()' cut
        ///         it short -- and every trigger was told
        ///         'OnTermination(endTick)'. It yields after every firing.
        ///         Throws what a 'Fire' throws, OperationCanceledException
        ///         where 'cancel' was asked for -- and then announces nothing.
        public async Task Run(CancellationToken cancel = default)
        {
            for (int pseudoTime = 0; pseudoTime < triggerTimeDb.Count && runningF; ++pseudoTime)
                foreach ((_, Trigger trigger) in triggerTimeDb[pseudoTime])
                {
                    if (!runningF) break;
                    await trigger.Fire(pseudoTime);
                    await Task.Yield();
                    cancel.ThrowIfCancellationRequested();
                }
            foreach (Trigger trigger in triggerList) trigger.OnTermination(triggerTimeDb.Count);
        }

        /// RETURN: string, the built timeline, one line per scheduled firing --
        ///         '[tick] (priority)name' -- after the line
        ///         'TriggerDispatcher'; ticks ascending, within a tick in the
        ///         order of the run (Python's 'repr').
        public override string ToString() =>
            string.Join("\n", new[] { "TriggerDispatcher" }.Concat(
                triggerTimeDb.SelectMany((tick, t) => tick.Select(f => $"[{t}] ({f.priority}){f.trigger.Name}"))));
    }
}
