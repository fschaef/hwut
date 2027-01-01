==============================================================================
THE DEMONSTRATION OVER C# -- one test directory, everything a test
directory can say, each thing shown once
==============================================================================

    hwut --plain                    every test here: 25 ok
    hwut.requirements.report            every feature, and the run that proves
                                    it -- this port's are 'demo.csharp.*'
    hwut.play <file> <choice>       one choice, built, run and shown
    hwut.config.show <file>         what hwut read, and from where

The Python demonstration ('../../python/TEST') in C#, file for file, with the
C# port of the test writing support (support/test_writing/csharp, namespace
'Hwut'). Its GOOD files are LINKS to the Python demonstration's
('GOOD/*.link'): the C# tests print what the Python tests print. 'shop.cs
report' does not, by nature -- it names a C# file ('../RATIONALE.txt',
DEMO-CSHARP-1).

Every test application is a file whose header ('@hwut { }', in the
file's first comment) is its whole configuration; 'hwut.conf' is what the
directory says. A file's comment says what each of its choices shows.
Where a run is seeded by the clock or the scheduler its output differs
from run to run, and every choice passes anyway.

A C# TEST IS BUILT, then run: its header says 'build { framework: "make",
target: "%.exe" }', and hwut runs 'make x.exe' here, by the 'Makefile' beside
it. 'make x.exe' compiles 'x.cs' and the support into 'x.out/' -- each its own
directory, so tests build at once -- and writes the launcher 'x.exe'. The .NET
SDK 10. No project file, no NuGet.

FILE              WHAT IT SHOWS
------------------------------------------------------------------------------
demo.cs           THE COMPARISON'S TOLERANCES, one per choice
                  plain        exact, line by line
                  tolerance    'eq_pattern', 'numeric_ratio'
                  constraints  '((name: value))' judged by laws
                  analogies    '((handle))' consistent throughout
                  race         '##! potpourri': lines in any order
                  pool         '##! potpourri subset duplicates'
                  progress     'nothing': lines that count as none
                  lisp         'analogy' markers of one's own
                  clusters     '##! point-cloud ... pair dist=Linf'

chamber.cs        REGIONS, UNITS, LAWS: '##! verbatim', '##! table',
                  '##! point-cloud', '##! ignore'; '((settle: 201 s))'
                  against 'settle <= 4 min'; a string law; a 'tolerance'
                  for every choice; '##' notes

protocol.sh       AN ORDER LAW AS A PYPE, fed live by a C# producer
producer.cs       (built on entry):
                  clean, broken (the violation report as GOOD), slow
                  ('tick:' and a wait guard over 'pype.time()')
door.cs           A PYPE THAT BINDS ITS VERDICT: 'door.pype' fires the
door.pype         door's events into a state machine; a known-broken
                  door whose GOOD is its breach report

garage.cs         CASES GENERATED, NOT WRITTEN: 'SpaceIterator',
garage-space.conf 'Hwucon', 'DeterministicStream', 'TriggerDispatcher'
garage-cases.conf (races drawn as strings); 'HwutRunner' as front end,
                  'interactive: true';
                  chosen cases as a table of 'hwucon', read for
                  variants, their numbers relations. The parser is
                  the package 'hwucon''s, no part of the support

shop.cs           THE DIRECTORY'S WORD -- read 'hwut.conf' with it:
delivery.json     'on_entry'/'on_exit', 'on_before_test'/'on_after_test',
fixture.cs        'script_caps', 'ignore', 'admit', 'app_defaults',
hwut.conf         'collision', 'dependency', 'apps' (a test without a
                  header), 'execute', a choice-less test, 'target'
                  ('hwut.execute fixture open'); 'output' files;
                  'stderr_ignored'; '##! table unordered sep={;}'.
                  Stock and journal are two text files in 'TMP/'.

A TERMINAL PROGRAM'S SCREEN -- not here: it needs libvterm, which pip does
not install. 'hwut.support csharp-vterm <dir>' writes that demonstration.

build.cs          A PYPE NAMED IN THE HEADER, 'pype: "build.pypes"': a
build.pypes       system of two scripts; push/pop over nested
normalise.pype    directories, '<exit>', 'import:', a repeat group,
build.pype        'quantity(s)', '<bol>'/'<eol>', globs, 'flush';
compiler.pype     'same: true' -- serial and parallel share one GOOD;
                  'choices' as a list

Makefile          the builds -- and the ONE line that says where the
                  support stands ('HWUT-SUPPORT-PATH')

MAKE IT IMPORTABLE
------------------------------------------------------------------------------
Where the support was written to '<dir>' (the port at '<dir>/csharp'), one
line makes it reach a test of your own:

    export HWUT_SUPPORT_CSHARP=<dir>/csharp

A test then writes

    using Hwut;

and is built by

    sh $HWUT_SUPPORT_CSHARP/csc.sh my-test.exe my-test.cs $HWUT_SUPPORT_CSHARP/*.cs

-- which the 'Makefile' here does for 'make my-test.exe'. In a project of your
own, 'dotnet build' takes the sources as they stand:

    <Compile Include="$(HWUT_SUPPORT_CSHARP)/*.cs" />

NOT HERE, ON PURPOSE
------------------------------------------------------------------------------
'language-setup', 'variants', 'procsitter', 'free_disk_min_mb'
                  the root's alone ('HWUT_ROOT/setup.conf')
'##! unaccepted', '##! constraint-violation'
                  written by hwut itself, into a recording or a GOOD
'diff_display_parameters'
                  how a difference is shown, not what passes
script_runner     a fixture for hwut's own tests of its faces
==============================================================================
