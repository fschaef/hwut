// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//_____________________________________________________________________________
//
// PURPOSE: 'async' AND 'await' THAT RUN THE SAME WAY EVERY TIME -- what
//          'asyncio.run' is to the timeline ('TriggerDispatcher') and its
//          tests.
//
//     Async.Run(Main);                         asyncio.run(main())
//     await Task.Yield();                      await asyncio.sleep(0)
//     await Task.WhenAll(A(), B());            await asyncio.gather(a(), b())
//     cancel.Cancel(); await task;             task.cancel(); await task
//
// .NET continues an awaiting method on whatever thread of its pool is free: two
// methods then run at once, and what a test prints depends on the machine.
// 'Run' gives them ONE thread, the caller's, and one queue: whoever yields goes
// to its end, first come, first served -- asyncio's order.
//
// ONE DIFFERENCE TO asyncio, C#'s own: a method called runs AT ONCE up to its
// first 'await'; a coroutine made a task first runs at the caller's next yield.
//_____________________________________________________________________________
#nullable disable
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Hwut
{
    public static class Async
    {
        /// THE LOOP: what is to be continued, in the order it asked for it.
        sealed class Loop : SynchronizationContext
        {
            readonly Queue<(SendOrPostCallback step, object state)> ready = new();

            /// RETURN: nothing; 'step' stands at the queue's end. Called from
            ///         any thread: a timer, a pipe that was read.
            public override void Post(SendOrPostCallback step, object state)
            {
                lock (ready) { ready.Enqueue((step, state)); Monitor.Pulse(ready); }
            }

            /// RETURN: nothing, once 'main' has ended; the steps were taken in
            ///         turn on this thread, which slept while there was none.
            public void Walk(Task main)
            {
                main.ContinueWith(_ => Post(_ => { }, null), TaskScheduler.Default);
                while (!main.IsCompleted)
                {
                    (SendOrPostCallback step, object state) next;
                    lock (ready)
                    {
                        while (ready.Count == 0) Monitor.Wait(ready);
                        next = ready.Dequeue();
                    }
                    next.step(next.state);
                }
            }
        }

        /// RETURN: nothing, once 'main' and all it awaits have ended; throws
        ///         what 'main' threw (OperationCanceledException where it was
        ///         cancelled). What 'main' did not await is abandoned where it
        ///         stands.
        public static void Run(Func<Task> main)
        {
            SynchronizationContext before = SynchronizationContext.Current;
            var loop = new Loop();
            SynchronizationContext.SetSynchronizationContext(loop);
            try
            {
                Task task = main();
                loop.Walk(task);
                task.GetAwaiter().GetResult();
            }
            finally { SynchronizationContext.SetSynchronizationContext(before); }
        }
    }
}
