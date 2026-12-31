==============================================================================
support/test_writing/csharp -- THE PYTHON TEST SUPPORT, IN C#
==============================================================================

1  WHAT STANDS HERE
------------------------------------------------------------------------------
Every module a Python test author is given in '../python' is given to a C#
test author here, namespace 'Hwut', with the same behaviour and the same
printed words:

    HwutRunner.cs            hwut_runner.py             the front end of a test
                                                        application: one choice,
                                                        --interactive
    DeterministicStream.cs   deterministic_random.py    a random stream that is
                                                        the same everywhere
    DeterministicTimeline.cs deterministic_timeline.py  races drawn as strings
    Async.cs                 (asyncio.run)              'await' in one order
    SpaceIterator.cs         space_iterator.py          every combination of a
                                                        parameter basis
    FsmMachine.cs            hwut_fsm.py                a state machine as the
                                                        test's model
    Vterm.cs, VtermNative.cs hwut_vterm.py              a terminal's screen,
                                                        read by a test
    PyText.cs                --                         text as Python prints it
    csc.sh                   --                         builds a test

A test is compiled with these sources: there is no package to install.

A C# test starts:

    /* @hwut {
     *     build   { framework: "make", target: "%.exe" }
     *     choices: ["plain", "tricky"]
     *     interactive: true
     * } */
    using Hwut;
    static class TestX {
        static void Plain()        { ... }
        static async Task Tricky() { ... await Task.Yield(); ... }
        static int Main(string[] args) =>
            new HwutRunner(args, "my title")
                .Choice("plain",  Plain)
                .Choice("tricky", Tricky)
                .Run();
    }

in 'test-x.cs', and beside it the Makefile of 'TEST/': 'make test-x.exe'
calls

    sh csc.sh test-x.exe test-x.cs <the support's *.cs>

which writes the program into 'test-x.out/' and the launcher 'test-x.exe'.
Every target builds into its own directory, so hwut may build several at once.

IN A PROJECT OF YOUR OWN ('dotnet build', an IDE) the sources are included as
they stand, and hwut runs what the project builds:

    <Compile Include="$(HWUT_SUPPORT_CSHARP)/*.cs" />

Where a Python README explains a module ('../python/README-hwut_fsm.txt',
'-hwut_vterm', '-hwut_runner'), it explains the C# class too.

THE NAMES ARE C#'S, THE PYTHON NAMES RECOGNISABLE. Keyword arguments and
defaults are C#'s own, so a call reads as it does in Python:

    Python                              C#
    m = Machine.from_string(text)       var m = FsmMachine.FromString(text);
    m.fire("grant", where=3)            m.Fire("grant", where: 3);
    m.path_to("busy", masked=False)     m.PathTo("busy", masked: false)
    with m.disallowed("x", state="s"):  using (m.Disallowed("x", state: "s")) { ... }
    with Screen(24, 80) as s: ...       using var s = new Screen(24, 80);
    asyncio.run(d.run())                Async.Run(() => d.Run());
    await asyncio.sleep(0)              await Task.Yield();


2  THE SAME GOOD FILES -- THE PROOF THAT THE PORT IS ONE
------------------------------------------------------------------------------
'TEST/' holds one page per Python page, choice for choice. Its GOOD files are
no copies: every one is a '.link' to the Python page's '.txt' (bookkeeper
B-32); 36 cases in five pages. 'adm/TEST/test-ports-follow.py csharp' says
whether one is missing.

WHERE C# DIFFERS FROM PYTHON, and how the port meets it:

    async                  a method called runs AT ONCE up to its first
                           'await'; a coroutine made a task first runs at the
                           caller's next yield. And .NET goes on wherever a
                           thread is free: 'Async.Run' gives all of them the
                           caller's thread and one queue, first come, first
                           served
    task.cancel()          a CancellationToken handed to
                           'TriggerDispatcher.Run'
    exceptions             C#'s where one fits, Python's text the message:
                           FsmError (an ArgumentException), LibraryMissing,
                           ArgumentException for ValueError,
                           IndexOutOfRangeException for IndexError,
                           KeyNotFoundException for KeyError (its message the
                           name quoted), InvalidOperationException for
                           RuntimeError, TimeoutException,
                           NotImplementedException
    values                 a tuple is a C# tuple and prints as Python's by
                           'PyText.Repr'; an array or List prints as a list
    SelectUnchosen         by IDENTITY, so its candidates are of a class: an
                           'int' is boxed anew each time and has none
    no fork                in --interactive mode every choice runs in a process
                           of its own, this program started again with
                           '--hwut-child <choice>'; about 0.05 s each
    text encoding          Console.Out and Console.Error write UTF-8 and '\n',
                           whatever the locale


3  WHAT IT WANTS
------------------------------------------------------------------------------
The .NET SDK, 10 or later (Ubuntu 24.04: 'dotnet-sdk-10.0'), make, a POSIX
shell -- and for the terminal classes alone Linux with glibc, and libvterm AT
RUN TIME ('apt install libvterm0'): it is loaded through P/Invoke, 'libvterm.
so.0' or the file HWUT_LIBVTERM names; no header is needed.

NO NETWORK AND NO PROJECT FILE: 'csc.sh' calls the compiler that every SDK
holds. The launcher sets DOTNET_EnableWriteXorExecute=0; without it .NET maps
its code through a file of 2 TiB, and hwut's cap on a file's size (10 MB) ends
the program before it starts. A program of your own project needs the setting
in its 'execute', or 'caps { file_size_mb: 2097152 }'.


4  NOT HERE, ON PURPOSE
------------------------------------------------------------------------------
HWUCON's parser      the package 'hwucon''s. Its C# port is not released yet.
'script_runner.py'   a fixture for hwut's own tests of its faces.
'hwut.pype'          a face, not a library a test links.
==============================================================================
