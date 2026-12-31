/* ______________________________________________________________________________
 * THE PRODUCER OF 'protocol.sh clean' -- no test, a program the test runs.
 *
 *     producer.exe                (the Makefile builds it, on 'on_entry')
 *
 * Five clients talk to a service at once, each in a thread of its own: a
 * request, a moment later its response; then the service shuts down. The
 * order of the lines is the scheduler's. It prints no '<hwut-end>': the
 * pype that reads it does, at '<eof>'.
 * ______________________________________________________________________________
 */
using System;
using System.Linq;
using System.Threading;

static class Producer
{
    /// RETURN: nothing; the current thread slept up to 20 ms, drawn at random.
    static void Pause() => Thread.Sleep(Random.Shared.Next(21));

    static void Main()
    {
        Thread[] pool = Enumerable.Range(1, 5).Select(n => new Thread(() =>
        {
            Pause(); Console.WriteLine("request " + n);
            Pause(); Console.WriteLine("response " + n);
        })).ToArray();
        foreach (Thread t in pool) t.Start();
        foreach (Thread t in pool) t.Join();
        Console.WriteLine("shutdown");
    }
}
