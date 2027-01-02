==============================================================================
orchestrator/exploration -- SPECIFICATION, EXPLORATION, SELECTION
==============================================================================

This component is the ORCHESTRATOR's reading end. It answers what the
directory offers and what a wish selects out of it; the orchestrator does
the rest. It depends on nothing of the orchestrator's, and the orchestrator
reaches it through one call.

A TEST DIRECTORY holds test applications. A TEST APPLICATION is a file whose
SPECIFICATION states a title and, optionally, named CHOICES. A CHOICE is the
single argument with which the test application is called; the choice name is
the call. The exploration component reads specifications, builds the set of
what exists, and turns a stated wish into the sequence of what runs.

    directory              wish                 sequence
       |                    |                      |
       v                    v                      v
    +----------+        +--------------+       +------------------+
    | EXPLORE  |        | SELECT       |       | ACT              |
    |          |        |              |       |                  |
    | CTestApp |------->| CTestTaskList|------>| CTestCaseSequence|
    |   Set    |        | .get_test_   |       |                  |
    |          |        |  cases(set)  |       | per-choice       |
    | per-app  |        |              |       | elements         |
    +----------+        +--------------+       +------------------+

      what EXISTS         what is ASKED           what RUNS

EXPLORE is a function of the directory alone. SELECT is the only stage that
carries the user's wish. ACT receives elements that require no further
resolution.


0  WHAT IS CONSIDERED A TEST APPLICATION
______________________________________________________________________________

Four gates, in order. A file passes all four or it is no test application.
(Why each stands: RATIONALE E-41, X-INTERVIEW, X-INFO-DAT, X-TITLE.)

  1  IT IS A CANDIDATE.  A regular file in the TEST directory, the walk one
     directory deep. NOT a candidate:
       - the directory's own 'ignore' globs -- silent. There is NO default
         set (R-102): a data file, a pype, a README is a WALLFLOWER the
         run names until 'ignore' speaks for it;
       - THE FRAMEWORK'S OWN FILES, by name, never by glob: 'hwut.conf',
         'HWUT_ROOT/setup.conf', 'hwut-info.dat', 'hwut-traces.csv',
         'HWUT_ROOT/labels.txt';
       - a BACKUP-SHAPED name -- '*~', '#*#', '*.bak', '*.backup', '*.orig',
         '*.old', '*.save', '*.rej', '*.copy', '*.swp', '*.tmp' -- is a
         candidate whose header is NOT READ: a WALLFLOWER until 'ignore'
         speaks for it (R-103).
       An 'ignore' glob WITHOUT '/' is a name, matched in every test
       directory below its conf; one WITH '/' is anchored at its conf's
       directory, like '.gitignore' (R-103).
       A file a test's 'pype' value reads -- script, system, import -- is
       no wallflower, nor is a constraint module (R-104).

  2  A SPECIFICATION SPEAKS FOR IT, on exactly one carrier: its own HEADER,
     or an entry under 'apps' in 'hwut.conf'. Both is a directory error.

  3  THERE IS NO THIRD CARRIER. A file neither speaks for is SILENT:
     no application, no fault, nothing asked -- whatever it would have
     answered. A face that explores writes, in every explored
     directory holding such files, 'TMP/wallflowers.txt': a '#' header
     saying how to settle them, then one './../<name>' per line; an
     explored directory with none has its list removed. The run's
     closing NOTE is one line, the count and '**/TMP/wallflowers.txt'.
     'hwut.config.ignore --wishlist <list>' ignores one list's files,
     '--wallflowers' every list below the caller; an 'apps' entry makes
     one a test.

  4  IT HAS A TITLE -- or gets one. A specification lacking 'title' is NOT
     refused: the title stands in as '<source file> <title unspecified>',
     which names the file and says what is owed.

WHERE THE CHOICES COME FROM follows the carrier: a HEADER states
'choices'; an 'apps' entry states 'choices'. A header that names
no choice describes one choice-less call -- adding a choice to a page that
carries a header means adding it to the header.


1  THE SPECIFICATION LANGUAGE
______________________________________________________________________________

Specifications are written in HWUCON, the language stated in
the package 'hwucon' ('grammar.txt', 'README.txt'). All keys are
lowercase. 'hwut' is the
marker: a region opened by it and closed by its matching brace is a
specification. THE MARKER makes a file a test application; 'title' names it,
and stands in where it is absent (section 0).

    @hwut {
        title    = "..."
        language: "..."

        <test parameters, general>

        choices {
            <choice-name> {
                <test parameters, specific>
            }
        }
    }

The general parameters stand at the root and hold for every choice. A
parameter repeated inside a choice overwrites the general one for that choice
alone. 'title', 'language' and 'choices' are structural: they are not test
parameters and do not participate.

Where no choice needs parameters of its own, 'choices' is written as a list
of names:

    choices: [one, two, three]

which means the same as a map whose bodies are all empty. Where 'choices' is
absent altogether, the specification describes the single choice-less test
application, and its general parameters are that one call's parameters.

A STRING VALUE IS WRITTEN IN DOUBLE QUOTES:

    title:   "parser",         choices: ["one", "two"]
    numeric: 0.01,             regions: true

A bare token is a boolean ('true', 'false'), a number, or nothing
('null'). An unquoted word that is none of those is refused, and the
message shows the word in the quotes it wants; 'yes', 'no', 'nil', 'none'
and 'nihil' are refused with the word to write instead. A key is bound
with ':' (or stands before its '{'); ',' and the line's end separate
entries, a blank never does. The language is HWUCON, the package 'hwucon'.

Keys may stand bare; they are not values. A key carrying a blank -- a target
naming a choice -- carries quotes.

2  THE TEST PARAMETERS
______________________________________________________________________________

One grammar unit. Every key below may appear at the root of a specification
and inside a choice, with the same meaning in both places -- but those
marked AT THE ROOT ONLY, which are statements a single choice cannot make.

THE APPLICATION IS PREPARED, THE CHOICE IS ASKED (R-112): 'build' and
'deploy' bring the application into the state where it can operate; a choice
is an action demanded of it. 'execute' says how it is called for that action.

    THE CALL
        execute     how the application is started: ONE call, '$( )'. Where
                    none is stated, hwut calls it by its language or its
                    build and appends the choice's name.

                        build { framework: "make", target: "%.exe" }
                        given { run: $"./{build.target} --quiet" }
                        choices { fast { execute: $"$( {run} --mode fast )" }
                                  slow { execute: $"$( {run} --mode slow )" } }

                    THE CALL STATED IS THE CALL THAT RUNS: nothing is
                    appended, not the choice's name either. '%' is the
                    source file's stem (section 4.1). A program built or
                    lying in the directory is called './<name>'; a bare
                    name is searched on PATH.

                    One at the root holds for the choices that state none.
                    TWO CHOICES WITH THE SAME CALL ARE REFUSED, whitespace
                    apart or not: the second would run, stay green and
                    test what the first one tests.

                    Under 'hwut.cov.run' a word of the call that names
                    'build.target' names the coverage target instead.

    BUILD (AT THE ROOT ONLY)
        build       a scope:

                        build {
                            framework: "make"
                            target:    "special.exe"
                            caps { ... }
                        }

                    'framework'  the build framework
                    'target'     what the build makes, and what the test
                                 then runs unless 'execute' states the
                                 call. Stated wherever 'framework' is, in
                                 the header or in 'app_defaults'
                    'caps'       the caps of the BUILD process

                    '%' in 'framework' and 'target' is the SOURCE
                    FILE'S STEM (section 4.1). The coverage-capable
                    target is NOT stated here: it is the language's
                    word, 'language-setup.<lang>.coverage_target'
                    (section 7), and a 'coverage_target' inside 'build'
                    is refused by name.

    TOOLS
        tools       the tools this test -- or this choice -- needs and NO
                    CALL BESIDE IT NAMES, beyond its language's and its
                    directory's: paths of 'HWUT_ROOT/toolbox.conf',
                    "dev.libvterm" (section 16). A case of which a tool is
                    not to be had is skipped, named, never booked
                    (plan/place.py 'place_of'). 'requires' is refused.

    DEPLOY (AT THE ROOT ONLY)
        deploy      the command that puts the built image where the test
                    reaches it -- a flash onto a board, a copy onto a
                    target -- named alone:

                        deploy: "python3 -m hwut_remote serial
                                  --config-file max10.conf flash uut.sof
                                  --image-id-file TMP/image_id"

                    or the scope (intend/26 o-41):

                        deploy {
                            flash: "$( <command> )"
                            caps { ... }
                        }

                    'flash'      the command, split as a shell would and
                                 run DIRECTLY (never through make),
                                 once per run, where the build ran
                    'caps'       the caps of the DEPLOY process

                    The vocabulary is closed and grows; another key is
                    refused by name. The deploy is a plan node between
                    the build and the tests (plan P-20): any exit but 0
                    is 'deploy-failed'; the application's tests fail,
                    not run.

    CANONICALISATION -- the D of Equivalence(D(b_pole), D(b), T)
        pype        pype script that rewrites a stream into canonical
                    form. PYPE-ING IS ONLY EVER APPLIED TO STDOUT --
                    not to stderr (never read as a subject), not to
                    files (not a stream; read whole, after the end).
                    A first word ending in '.pype' is run by the
                    interpreter, whatever the file's she-bang or mode
                    (E-28); any other first word runs as stated.

    WHAT THE TEST PRODUCES
        output      the subjects, in order. Absent: '<stdout>' alone.

                        output: ["<stdout>", "result.csv"]

                    '<stdout>' is the ONE channel name; every other
                    entry is a FILE NAME. Three laws govern here:

                    (1) STDERR IS NEVER SUBJECT TO TESTING. stderr is
                        for ERROR REPORTING; that is its whole job. It
                        is never a nominal, never compared, never
                        pype-d -- '<stderr>' in this list is refused
                        by name. Where error reporting is itself the
                        thing under test, the application FLUSHES IT
                        TO A FILE and names that file here.

                    (2) A FILE IS READ ONLY AFTER THE RUN HAS
                        TERMINATED -- so its content is NOT subject to
                        race conditions: no interleaving to observe,
                        no flush to time. Read, recorded, and REMOVED:
                        the store's record is the product, the file
                        was only the carrier; a stale file can never
                        green a run that stopped producing it.

                    (3) A DECLARED FILE THE RUN DID NOT LEAVE is the
                        verdict 'output-file-not-found', not a
                        silence.

        exit        the exit status the test means (F-11, run O-68):
                    absent, 0; a status 0..255 (none is reserved); or
                    "any". Another status after '<hwut-end>' fails
                    the case 'exit-status'.

                        exit: 3

    TOLERANCE -- the T
        numeric     relative numeric tolerance, ratio in [0..1]
        eq-pattern  equivalence patterns; two elements matching one of
                    them are equivalent
        nothing     visible-nothing patterns; a matching element reads
                    as nothing
        analogy     the marker pair:  analogy: ["((", "))"]. An '='
                    after the opening marker makes EXACT TEXT,
                    '((=01234))': compared character by character,
                    nothing in it read as a number (compare C-27).
        constraints the constraint expressions:
                        constraints: ["x < y + 2",
                                       "abs(sin(z) - x) < epsilon"]
        comment     the marker PAIR of an ignored line, read like
                    'analogy':  comment: ["##", "##"]
        stderr_ignored  true: the test writes to stderr on purpose; a
                    word there is no error. Unstated or false: it fails
                    the run 'unexpected stderr' and refuses an accept.
        A PATH the test prints as '((://<path>))' compares by its parts:
                    '/' and '\\' are one separator there (compare C-28).
                    Elsewhere they differ: no default makes them equal
                    (compare C-18; 'slash' and 'slash_eqv' are gone).

    THE FILE'S OWN, AT THE ROOT ONLY
        same         all choices share ONE nominal file. It saves
                     storage, and it facilitates acceptance: one choice
                     is checked and blessed, the rest must follow.
                     Default is off -- nominals differ per choice. A
                     statement about the SET, so 'same' cannot be a
                     choice attribute.
        interactive  the application serves a SESSION -- choices driven
                     over stdin, several per call, no restart per
                     choice. A property of the file's front end.

    EXECUTION
        caps        the caps of the RUN -- procsitter's scope:

                        caps {
                            timeout_sec: 30
                            network     = false
                        }

                    The vocabulary is fixed; an unknown cap is a fault:

                        timeout_sec           wall clock
                        cpu_sec               CPU time
                        memory_mb             address space
                        file_size_mb          largest file written
                        child_process_max_n   children spawned
                        disk_mb               what it holds on disk: its
                                              scratch ground and the
                                              files it created
                        file_handle_max_n     handles held open
                        network               reachability of the world
                        write_directory_list  where it may write; by
                                              default the test source's
                                              directory and below

                    'caps' stands in two places: inside 'build' it caps
                    the build process, at parameter level it caps the run.
                    One noun, one meaning.

                    A LIMIT NAMES NO TOOLBOX AND NO HOST: 'caps { toolbox
                    { ... } }' is refused. A host states its own limits in
                    the hosts file, and field by field THE LARGER COUNTS
                    (section 15; plan/host_caps.py): a test gets what it
                    asks for, and on a host at least what that host gives.
                    So a LOW limit does not hold on a host that states a
                    higher one.

                    A cap procsitter cannot enforce on a given platform
                    refuses the test: a cap that does not cap is worse
                    than no cap. The runner's '--ignore=<cap>' runs it
                    anyway, knowingly.


2.1  ABSENCE, OFF, AND THE SCOPE
______________________________________________________________________________

ABSENCE IS NOT OFF. A key that is not written takes the default of the
component that owns it (section 9). 'analogy' unstated means compare's own
marker pair; 'analogy' switched off is written:

    analogy: [],           analogy: false,           analogy: null

The same three spellings switch 'comment' and 'constraints' off. A marker
pair set to 'true' is refused: it states no markers and leaves nothing to
read.

A key bound to nothing where a value is required -- 'numeric: null' -- is
refused with the sentence that names the alternative: leave it unstated for
the default, or name a value.

A SCOPE MERGES FIELD BY FIELD, at every depth. The root is the default and
the choice's own value overwrites -- one level down and every level down:

    root:   caps { timeout_sec: 30,  network: false }
    choice: caps { timeout_sec: 5 }
    yields: caps { timeout_sec: 5,   network: false }


3  THE TWO CARRIERS
______________________________________________________________________________

A specification reaches the exploration component on one of TWO carriers.
Nothing else is asked: hwut 1.0's '--hwut-info' is deprecated (X-SILENT,
O-66); its reader stands beside 'hwut.renovate'
('services/lib/renovate/deprecated_hwut_interview.py'), which no walk
reaches.

    HEADER      the specification stands in the source file's own header,
                inside a comment.

    hwut.conf   a file in the TEST directory. Its 'apps' key names test
                application files and carries their specifications.

One file is described by exactly one carrier. 'hwut.conf' describes only
files that carry no header. An 'apps' entry alone may say
'executable: true': the file -- a program of the system, or a script
whose start is the system's business -- is started as it stands. A file
carrying 'hwut { }' is text and never says it (R-110). A file that carries a header and is also named
under 'apps' is a TEST DIRECTORY ERROR.

Nothing above the TEST directory is consulted. 'hwut.propagate global.conf'
webs shared sections into the 'hwut.conf' files of a directory tree; it does
not touch headers. A header is written by hand, always.


4  THE HEADER
______________________________________________________________________________

The region stands inside a comment of the file's own language; no
compiler or interpreter reads it.

    /* @hwut {                              @hwut {
     *     title: "Parser corner cases"        title: "Parser corner cases"
     *     build { framework: "make"           build { framework: "make"
     *             target: "app" }                     target: "app" }
     *     choices {                           choices {
     *         one { }                             one { }
     *         two { tolerance { numeric_ratio: 0.05 } }               two { tolerance { numeric_ratio: 0.05 } }
     *     }                                   }
     * } */                              }

'hwut.parse' shows what was extracted from a file, how it parsed, and the
effective value of every parameter with its provenance.

NO LANGUAGE IS KNOWN (X-DECORATION). The marker '@hwut {' stands within the
file's first eight lines; what stands before it ON ITS LINE is the
DECORATION -- up to two tokens, each at most 8 characters and without a
digit, the last glued to the marker unless it is a quote -- and the same
decoration is stripped from every following header line. So a header is
written in any language's own comment:

    # @hwut {          % @hwut {          REM @hwut {        -- | @hwut {
    #   title: "T"    %   title: "T"    REM   title: "T"  -- |   title: "T"
    # }                % }                REM }              -- | }

and inside any block comment, its opener on the marker's line or on the
line before ('(* @hwut {', '<!--' then '@hwut {'). A line trigger,
a block, nothing at all: 'exploration/TEST/test-detector_unwrapper.py
decoration' reads every style of the languages it lists.

WHERE NO DECORATION FITS -- a language whose comment is longer, a file
that must not carry a header at all (a data file, a generated source) --
the test application is named under 'apps' in its directory's 'hwut.conf'
(section 5) and carries no header.


4.1  '%' IS THE SOURCE FILE'S STEM
______________________________________________________________________________

hwut'S ONE VARIABLE. '%' is the stem of the test application's source file
-- 'test-parse.c' gives 'test-parse' -- and '%%' is one literal '%'. It
holds in four keys:

    build.framework                        header, 'apps'
    build.target                           header, 'apps'
    execute                                header, 'apps'      '$( ./%.exe )'
    language-setup.<lang>.coverage_target  HWUT_ROOT/setup.conf     '%.cov.exe'

Everywhere else it is an ordinary character. To HWUCON it is one here too:
hwut puts the stem in when it evaluates the tree, after the relations are
filled. So '$"$( ./{build.target} )"' reads '$( ./%.exe )' in the tree and
starts './test-parse.exe'. A 'target { }' of 'hwut.conf' is the directory's
word, and a directory has no stem.


5  hwut.conf
______________________________________________________________________________

    hwut {
        on_entry  = "$(./setup.sh)"
        on_exit   = "$(./teardown.sh)"
        ignore    = ["*.gen.c"]

        collision: ["test-net.py", "test-port.py two"]

        dependency {
            "test-b.py"     = ["test-a.py"]
            "test-c.py two" = ["test-a.py", "test-b.py one"]
        }

        apps {
            test-gen.c {
                title: "generated parser"
                build { framework: "make", target: "%.exe" }
                choices: ["one", "two"]
            }
        }
    }

'on_entry' and 'on_exit' name scripts run on entering and leaving the
directory -- by 'hwut.run' and 'hwut.play' alike (services E-207) --
the author's helpers, no verdict: the tests run whatever they did, and
one that exits non-zero is said at the end of the run,
'NOTE  <directory>  on_entry exited 1: <command>' (services E-158).
'on_before_test' and 'on_after_test' do the same around EACH test run,
told which by 'HWUT_TEST' and 'HWUT_CHOICE' -- they expand in the
command line as '${NAME}', and stand in the command's environment:

    on_entry       = "$(make -s fixture.exe) $(./fixture.exe open)"
    on_before_test: "$(./check.sh before ${HWUT_TEST} ${HWUT_CHOICE})"

A HANDLER IS A STRING, and what runs is each '$( <command line> )' in
it, in order, in the directory; the first that does not exit 0 ends it.
One stating no '$( )' runs nothing, and that is said. The program of a
line is started by hwut itself, WITHOUT A SHELL: no pipe, no '&&', no
redirection -- who needs more writes '$( <interpreter> <script> )'
('auxiliary/README-command.txt'). Every script of a directory
-- these four and the targets of 'hwut.execute' -- runs under the
procsitter with 'script_caps { ... }', the words of 'caps { }', a minute
of wall clock where it states none; it flows down the tree (services
E-161). What a host states in its 'caps' stands over it as over a test's.
'admit' takes glob expressions OUT of the ignored ones -- the default set,
the backup-shaped names ('*~', '*.orig', '*.bak', ... -- finder.py, read as
wallflowers, R-103) and 'ignore''s own; a backup-shaped name meant as a
test is one again (services E-159). 'ignore' adds glob expressions; there
is no default set (R-102). A glob with '/' is anchored at the directory of
the conf that states it, one without is a name (R-103). Both ADD UP down the tree: a directory's own globs join its
parent's, so what a parent ignores stays ignored below it unless an 'admit'
takes it out (R-98).

'skip' says what a directory does NOT RUN ON ONE SYSTEM (R-111). The
directory states the empty list; that system's section names the cases,
each as 'hwut.run' names one -- '<file>' for every choice of a file,
'<file> <choice>' for one:

    hwut {
        skip: []
        @OS.WINDOWS {
            skip: ["test-exit.sh signal", "test-board.py"]
        }
    }

The section replaces the list whole (HWUCON H-73: a variant adapts what
stands -- without 'skip: []' the section is the parser's fault). The
cases are SKIPPED there -- counted in RESULTS, not booked, their last
verdict kept -- and one NOTE per directory says how many and where. Named
in a wish, such a case is still not run. A file that matches no test
application of the directory, or a choice its file does not declare, is
REFUSED by name; a case in 'skip' outside every '@OS.<SYSTEM> { }' is a
fault. Not inherited: the directory's own. 'ignore', by contrast, is
silent: a file it names is no test anywhere.

'collision' and 'dependency' state how test applications stand to one
another; both are written in TARGETS (section 5.1).

'collision' names the applications that cannot run AT THE SAME TIME. What is
not named may run in parallel. The orchestrator and procsitter may in
addition watch -- lsof and kin -- whether two running applications touch one
resource.

'dependency' names, per target, what must have RUN FIRST. It is an ordering
relation and not a success relation: a dependant runs once its dependencies
have run to completion, whatever their verdict. A cycle is a directory
failure; every case whose dependencies cannot be met reports '[MISDEP]'.

'target' binds the USER-DEFINED TARGETS of 'hwut.execute' (services E-7)
in a dictionary of its own -- an open-ended namespace of user-chosen
names, local, never inherited:

    hwut {
        target {
            clean: "./clean.sh"
        }
    }

'on_entry' and 'on_exit' are STANDARD targets with fixed semantics and
their own top-level keys; a standard name inside 'target { }' is refused
by name. A directory binding any target is walked by 'hwut.execute':
definition is membership.


5.1  'app_defaults'
______________________________________________________________________________

'hwut.conf' may carry a 'app_defaults' scope of test parameters. Every
application of the directory receives them, and they DO NOT OVERWRITE: what
an application states itself stands.

    hwut {
        app_defaults {
            tolerance { comment: ["/*", "*/"] }
            caps      { timeout_sec: 5 }
        }
    }

The three sources, outermost first: 'app_defaults', the application's own
root, the choice. A value taken from 'app_defaults' reports its provenance
as 'hwut.conf:<line>' (section 7.1).


5.1a  VARIANTS
______________________________________________________________________________

ONE CONFIGURATION, READ FOR WHAT IS SELECTED (HWUCON README section 16).
'HWUT_ROOT/setup.conf' declares the project's variants, outside 'hwut { }':

    variants [ @OPT [ O0, O3 ], @LOAD [ SLOW ] ]
    hwut {
        app_defaults { caps { timeout_sec: 30
                              @LOAD.SLOW { timeout_sec: 600 } } }
    }

Any configuration below -- a header, a 'hwut.conf', the root's own -- states
what differs in a section beside what it adapts:

    build { framework: "make", target: "%.exe"
            @OPT.O3 { target: "%-O3.exe" } }
    choices { fast { execute: $"$( ./{build.target} --mode fast )" }
              slow { execute: $"$( ./{build.target} --mode slow )" } }

'--variant=OPT.O3,LOAD.SLOW' of 'hwut.run', 'hwut.cov.run', 'hwut.play' and
'hwut.config.show' says what is read. The adapted value stands where the general one stands, so every
relation below names it: the call above starts './shop-O3.exe'.

    a key the object does not state        a fault: a variant adapts
    a section nobody declares              a fault, whatever is selected
    two variants of ONE namespace          REFUSED, naming both
    a name the root does not declare       REFUSED, naming what is declared
    a variant no section applied for       a NOTE at the end of the run

The namespace 'OS' is hwut's: it selects this system itself. An inner
'HWUT_ROOT/setup.conf' declares its own; nothing above reaches it. Every
other face reads for no variant.


5.2  TARGETS
______________________________________________________________________________

A TARGET is a file name, or a file name and a choice name with one blank
between -- the call itself:

    test-a.py           every choice of the file
    "test-a.py two"     that one choice

Quotes are needed only where a choice is named, a bare key ending at the
blank.

'apps' carries the specifications of header-less files; an entry uses
the vocabulary of sections 1 and 2, entire and unchanged.

'language-setup' (section 7) and 'apps' hold user-chosen names and
nothing else, as 'choices' does. A user-chosen name never stands beside
a framework key.


6  EXCLUSIVITY
______________________________________________________________________________

    KEY                          HEADER  hwut.conf  HWUT_ROOT/setup.conf
    ------------------------------------------------------------------
    title                          x        x          -
    language                       x        x          -
    choices                        x        x          -
    every test parameter (2)       x        x          -

    on_entry, on_exit, ignore      -        x          -
    skip (in '@OS.<SYSTEM>')       -        x          -
    collision, dependency          -        x          -
    target                         -        x          -
    apps                           -        x          -

    variants [ ] (outside 'hwut')  -        -          x
    language-setup                 -        -          x
    procsitter                     -        -          x

'on_entry', 'on_exit', 'ignore', 'collision' and 'dependency' are properties
of the directory; no file owns them. A file cannot state what it collides
with or depends on, since the statement is about a PAIR.

THE CLIMB ENDS AT 'TEST/TMP' (R-76). Ascending from a directory that
stands under a test directory's transient root -- a 'TMP' beside a
'GOOD/' -- stops there and finds no root conf: what a run makes under
'TMP/' is outside every tree, and a fixture built there does not read
the enclosing project's 'HWUT_ROOT/setup.conf' as its own.

A 'HWUT_ROOT/setup.conf' CLOSES A BUBBLE (RQ-9, services E-200). From inside
there is no way out: every climb -- configuration, labels, features --
ends at the NEAREST root. From outside every way in: a walk that selects
or runs enters each inner root it meets and resets the configuration from
that file alone, so a case has one verdict wherever hwut is called;
labels and features of a run are its bubble's ('inner_root_tuple'). The
wish may stay out -- '--no-bubbles', or '!<hwut-root>' in a wishlist
(E-202) -- and the walk then names each bubble it passes in a NOTE, as a
walk that MAINTAINS a root's own files (feature registry, sanitize,
renovate) always does.

'language-setup' is the ROOT'S ALONE (R-73): a language's tooling is read
in one place, and a nearer 'hwut.conf' stating it is refused by name. The
project's variants are declared there too (5.1a). 'apps' is the
carrier for header-less files; a header describes one file and needs no
such key.

A case requiring a cap the procsitter does not enforce on this platform
is REFUSED (R-48); the run names the cap at its start. Who runs may
tolerate it for that run: '--ignore=<cap>'. 'procsitter { <platform> {
<cap> = false } }' in the root conf (R-80) is struck since 2026-12-01 and
refused by name.

'free_disk_min_mb: <n>' is the FLOOR of free space on every disk a case
runs on (procsitter's default: 128). No case starts where its disk would
fall below it with room for twice the case's 'disk_mb'; a case waits
while another on that disk may make room, and is 'disk-short' where none
can (R-99, scheduler S-5). A property of the disk: the root's alone.

'get_data { revision: ... local_changes_detect: ... local_changes_hint:
... }' says how the project's configuration management is asked (R-108):
each value fixed or '$( <command line> )', started without a shell
beside 'HWUT_ROOT/' ('auxiliary/README-command.txt'); the hint is prose. The root's alone, and REQUIRED:
'hwut.run', 'hwut.report' and 'hwut.requirements.report' refuse a root
without it, a command exiting non-zero, and a revision that is not one
line of [A-Za-z0-9._+-] (exit 2). Output of 'local_changes_detect' other
than lines naming hwut's own records (BOOK/, BOOK/book.csv, the roster)
makes the revision '<revision>+changes'. The values are asked by the
service 'auxiliary/revision.py' (R-109), once per root and process; this
validator says what the keys mean and refuses a fault at its position.

'service { install, faces, prepare { linux, windows, macos }, github { },
jenkins { } }' says what a service that runs hwut elsewhere is told of the
project (spec/88 section 6; 'service_conf.py' has every key). Its '$( )' run
there, at the top of the repository, never here. The root's alone.
'platforms/service_file.py' makes the service's own file of it.

The root of 'hwut.conf' carries directory keys only. It carries no test
parameters for the directory at large.


7  LANGUAGE
______________________________________________________________________________

THE LANGUAGE IS THE ACTIVATION KEY (R-73). A test application's language
selects ONE ENTRY of 'language-setup' in 'HWUT_ROOT/setup.conf', and
everything HWUT does with the file follows from that entry:

    hwut {
        language-setup {
            python   { extensions  = [".py", ".pyw"]
                       interpreter: "$( python3 )"
                       coverage    = "coverage" }
            c        { extensions  = [".c"]
                       coverage    = "gcov"
                       coverage_target: "%.cov.exe" }
            dep4711_c { interpreter: "$( dep4711-run )" }
        }
    }

    extensions       the file extensions that select this entry where a
                     header states no 'language'; each with its dot. An
                     extension two entries claim is refused at the root.
    interpreter      the call for an INTERPRETED test, an argv prefix;
                     the entry's own name where unstated
    coverage         the ONE coverage tool, one hwut drives (coverage
                     D-46); absent where it drives none for the language
    format           what that tool writes, one it offers (coverage D-49);
                     absent for the tool's default
    coverage_target  the coverage-capable build target of a COMPILED
                     test, built and run in place of 'build.target'
                     under 'hwut.cov.run'; '%' the source file's stem (4.1)

Any other key, 'profiler' among them (R-73, 2026-12-01), is refused as an
unknown key of the language.

The entry's NAME is the language, and the name is free: 'dep4711_c' is
a language. A file selects it with 'language: "dep4711_c"'.

HOW A FILE'S LANGUAGE IS FOUND, in this order:

    1  the header's (or 'apps' entry's) 'language' word
    2  the entry whose 'extensions' claims the file's extension --
       DERIVED, and said so: 'hwut.config.show' marks it
    3  none: the file is refused -- "no interpreter for '<file>'" --
       unless its 'apps' entry says 'executable: true' (then it is
       started as it stands) or it states a 'build'. hwut reads no
       '#!' line, on any system (R-110)

A language with no 'language-setup' entry is called by its own name
(R-10): 'language: "heartfun"' calls 'heartfun test-app.hf'.

'language-setup' STANDS IN 'HWUT_ROOT/setup.conf' AND NOWHERE ELSE. The
framework ships no table: the boundary face writes one when it places
the root conf (services E-25), and 'hwut.config.show --root-conf-template'
prints that text for pasting into a root conf placed by hand.

'--language=<name>' on every face SELECTS the test applications of a
language; several are a union. It states nothing about any file (R-75).


7.1  WHAT THE FRAMEWORK READ
______________________________________________________________________________

'hwut.parse' prints the complete configuration IN THE SPECIFICATION
LANGUAGE: what is printed can be read back, and the shape an author writes
is the shape he is shown.

    test-a.py {
        title: "Tolerances"
        choices {
            two {
                caps {
                    timeout_sec: 30.0            # app
                    network     = true            # default
                }
                tolerance { numeric_ratio: 0.05 }
                comment: "//"                    # hwut.conf:3
            }
        }
    }

The PROVENANCE stands in a comment, and only where the value is not this
choice's own word:

    (nothing)       the author wrote it here
    app             the application's root, reaching every choice
    hwut.conf:<n>   'app_defaults', or the 'apps' entry carrying the
                    application; the line is the key's own
    default         the component that owns the parameter declared it

'--no-default' drops every line that reads 'default'. What remains is what
somebody stated.

'--provenance' names the PLACE of every stated value instead of the short
word -- 'test-a.py:5' -- the author's own file included.

'--gnu' puts the place at the LINE'S BEGINNING, in the GNU error format,
where an editor's error parser looks for it:

    test-a.py:4:17:             caps {
    test-a.py:4:17:                 timeout_sec: 30.0
    test-a.py:1:9:                  network: true
    test-a.py:4:17:             }
    test-a.py:5:23:             tolerance { numeric_ratio: 0.05 }
    hwut.conf:2:19:             tolerance { whitespace: false }

The places stand in a column of their own, padded to the longest of them,
and the specification's own indentation stands underneath.

EVERY LINE CARRIES A PLACE. A line with none of its own -- a brace, a title,
a defaulted value -- takes the place of what ENCLOSES it: the scope's first
stated member, else the specification's own head. So every entry in an
editor's error list jumps somewhere the author can edit.

A file whose specification carries a fault prints no tree and its faults
instead -- the service shows what exploration will do, and exploration
refuses rather than guesses.


8  THE READING PIPELINE
______________________________________________________________________________

    source file                          hwut.conf
        |                                    |
    +----------------+                       |
    | DETECTOR       |                       |
    +----------------+                       |
        |                                    |
    +----------------+                       |
    | UNWRAPPER      |                       |
    +----------------+                       |
        |                                    |
        +------------------+-----------------+
                           |
                +----------------------+
                | HOCON PARSER         |   annotated tree
                +----------------------+
                           |
                +----------------------+
                | VALIDATOR            |   refuse, or emit
                +----------------------+
                           |
                       plain tree

THE DETECTOR finds the first occurrence of 'hwut' followed by its brace, at
any position in the file, and the matching closing brace.

THE UNWRAPPER strips the longest common leading prefix of the region's lines
and tolerates a trailing closer on the last line. No table of comment
syntaxes exists; the prefix is discovered. What is taken out keeps the way
back: each line's place in the file and the number of characters taken off
it. The facade puts every position back before it hands the tree on. No position anywhere in the system is
region-relative.

'hwut.conf' enters the pipeline at the HOCON parser; the whole file is the
text.

THE HOCON PARSER produces the ANNOTATED TREE: every key, every value and
every block carries its position in the source file. It does not live here, nor
in hwut: it is the package 'hwucon' (repository 'fschaef/hwucon'),
whose TEST directory holds its GOOD files. The parsers of sixteen
more languages come with it and are measured against the same files. It states its own fault record, which
'reader.py' converts into the engine's.

Between the parser and hwut stands 'auxiliary/hwucon_facade.py', and with it
what is HWUT's and not HOCON's: the detector and the unwrapper
('auxiliary/hwucon_head.py') know that a specification may live inside a
comment. The validator, here, knows the vocabulary.

THE VALIDATOR reads the annotated tree, checks it against the vocabulary and
the exclusivity of section 6, and refuses by name with a position. On
acceptance it emits the PLAIN TREE. The annotated tree lives between parser
and validator and nowhere else; no consumer downstream knows it existed.

The plain tree is built of typed, slotted, frozen dataclasses. A field the
author did not state is 'None'.


9  THE RELATION TABLE
______________________________________________________________________________

One table relates HWUT's parameter names to the configuration members that
carry them:

    RELATION = {
        "tolerance.numeric_ratio": (ConfigurationFace, "numeric_tolerance_ratio"),
        "caps.timeout_sec":        (ProcsitterConfig,  "max_wall_clock_sec"),
        "tolerance.analogy":       (ConfigurationFace, "analogy_marker_pair"),
        ...
    }

Every class it names stands in 'engine/configuration/', one file per module
(2026-12-01): the reader finds every parameter and its default there. One
entry names one member; where one word of HWUT's is several fields of
compare's, compare's flat face carries it (R-56).

It serves both directions:

    write     the parsed values into a fresh configuration ('replace')
    read      the default the component DECLARES for the member

A configuration is a frozen dataclass, so its default stands in its
declaration and is read without constructing anything. No component
maintains a table for HWUT and none states a default in HWUT's words; a
component takes part by declaring its configuration, and by nothing else.

A plain entry names ONE member. An ADAPTED entry names several and carries
two tiny functions:

    forward     our value      -> {member: value, ...}
    backward    {member: ...}  -> our value

'forward' writes; 'backward' DERIVES the default from the component's own
declarations. Compare declares a flag and two analogy markers; backward
reads all three and hands back the marker pair this vocabulary speaks in.
So no default is restated here, and no component is asked for a second
declaration to keep in step with its own.

A scope of the grammar relates leaf by leaf: 'caps' is HWUT's word for a
group of parameters, 'timeout_sec' is procsitter's word for one of them.

What leaves instantiation is a COMPLETE configuration: every member carries
the value that will apply, and a customer does not hunt for a blank. Where a
component declares 'None', 'None' IS that value: it documents that the thing
is absent -- no build framework, no canonicalisation -- and nothing
substitutes for it.

The RECORD keeps its own 'None's for a different reason: the store must know
what was CHOSEN.

The table is checked AT IMPORT against the classes it names: a member
renamed or a default forgotten in a component fails at the import of
'relation.py', naming parameter, class and member.

A parameter name the table does not carry is refused, not defaulted.

Default provision is part of each owner's contract, and the contract is
checked in TEST/test-defaults.py: the table and the vocabulary cover each
other exactly, every related member exists on its class and declares a
default, and the declared values are printed -- a changed default is a
visible contract change.


10  EXPLORE -- CTestAppSet
______________________________________________________________________________

Exploration reads 'hwut.conf' first: its directory keys govern what follows.
It then reads the headers of the directory's files, omitting the default and
configured ignore globs.

Two things happen per choice.

    RESOLUTION      a general parameter is written into every choice that
                    does not overwrite it. Records are frozen; resolution
                    builds new ones.

    INSTANTIATION   the consumer configurations are built -- compare's
                    Configuration and the rest -- with the default table
                    supplying every field the record leaves 'None'.

The record is kept beside the instantiated configurations. The record says
what the author CHOSE; the configuration says what will happen. The store
records the record, so a default setting adds nothing to an entry and a
deliberate one is recorded the day it is used.

The choice-less specification is normalised at construction into the single
entry 'None'. The list form of 'choices' is normalised into the map form.
Every element therefore has one shape.

    CTestApp("test-myprog.py", { "one": ..., "two": ... })
    CTestApp("test-lonely.sh", { None:  ... })

'CTestAppSet' holds these elements. It states what exists. It carries no
selection and no order.


11  SELECT -- CTestTaskList
______________________________________________________________________________

    class CTestTaskList:
        def get_test_cases(self, app_set: CTestAppSet) -> CTestCaseSequence

'get_test_cases' is the whole interface. What a 'CTestTaskList' holds and how
it decides is not fixed here: name patterns over applications, named choices,
expected durations, coverage requirements, and further criteria all satisfy
the same signature.

A task that names an application or a choice which 'app_set' does not carry
is refused at the door, by name.


12  ACT -- CTestCaseSequence
______________________________________________________________________________

A 'CTestCase' is one (file, choice) pair together with the record and the
instantiated configurations that apply to it. The choice-less test
application appears as 'CTestCase(file, None, ...)' -- absence is data.

An element carries its own origin ('header' or 'hwut.conf') as a field, and
the position at which its specification begins.

'CTestCaseSequence' is a flat, ordered sequence of such elements. Run, diff,
merge, and accept each act on one element and read nothing else.

BACKUP-SHAPED NAMES (E-41, R-103). A file whose name matches
'BACKUP_NAME_GLOB_TUPLE' ('*~', '#*#', '*.bak', '*.backup', '*.orig',
'*.old', '*.save', '*.rej', '*.copy', '*.swp', '*.tmp') is not read for a
header ('finder.backup_shaped_f') and lands in 'silent_tuple', a
wallflower. An ignored file ('ignore' in 'hwut.conf') is silent. A pype, or a system
of pypes, is a CANONICALISER the test names: it carries no '@hwut' block,
so the header reader passes it, and until 'ignore' names it the run
lists it as a wallflower (R-102).

THE TOLERANCE SCOPE (E-42) holds every lexical tolerance and there is no
second place one may be written:

    tolerance { numeric_ratio  whitespace  regions
                eq_pattern  nothing  analogy  constraints  comment }

Each is a RELATION key 'tolerance.<leaf>', so 'hwut.config.show' prints it
inside the braces and 'default_of' derives its default from compare's
own declaration. The five that moved in from the root ('eq-pattern',
'nothing', 'analogy', 'constraints', 'comment') are REFUSED where they
stood, by a message naming the new place; 'eq-pattern' is spelled
'eq_pattern' inside the scope, which has one convention.

WHAT A TOLERANCE IS FOR, AND THE LAW ABOVE IT.

    A TEST'S OUTPUT MUST BE DETERMINED BY THE BEHAVIOUR OF THE UNIT
    UNDER TEST -- BY NOTHING ELSE.

That is the law, and every tolerance in the scope above serves it.
A page that carries a FOREIGN FACT -- one the unit does not decide --
has exactly two lawful remedies, and blessing is neither:

    DROP IT       do not print it. The shortest answer, and the right
                  one wherever the fact was never the test's to keep.

    TOLERATE IT   name it with an 'eq_pattern' (or the scope's other
                  keys) so the comparison passes over it while the
                  behaviour around it stays pinned exactly.

A foreign fact is anything another module, machine, or morning
decides: a wall clock or a calendar date; a path, a temporary
directory, a process id; a count of something the unit does not
count; and -- the one most often missed -- A LIST OR CENSUS THAT
ANOTHER MODULE OWNS. A registry of handlers, a table of verdict
words, a set of known options: the unit under test neither fills nor
maintains these, so they move when a stranger moves, and a page that
prints them reports on the stranger.

THE TEST OF FOREIGNNESS is not 'does it vary between runs' -- a
registry is perfectly steady until the day it is not. It is: COULD
THIS LINE MOVE WITHOUT THE UNIT UNDER TEST CHANGING? If yes, the
fact is foreign, whatever its constancy today.

PREFER TOLERATING TO DROPPING WHERE THE ASSERTION LIVES IN THE SAME
LINE. An error that echoes an offending name and then lists the
known ones is one line carrying both: the echo is the behaviour, the
list is the census. A pattern over the list alone keeps the echo
pinned and lets the census move ('known handlers: [a-z, \-]+'), where
dropping the line would have thrown the assertion out with it.

A PAGE THAT MOVED BECAUSE THE UNIT MOVED IS A DIFFERENT THING
ENTIRELY, and is re-recorded, not tolerated. Which of the two a
given page is, is settled by DATING: find the ruling that changed
the behaviour and check that the nominal predates it. Where no such
ruling stands, the page is evidence of a defect and must not be
blessed.


13  THE REQUIREMENT IDS AND THE LINKS -- 'feature_db.py', 'feature_relation.py',
    'feature_link.py', 'link_rename.py'
______________________________________________________________________________

hwut KNOWS THE REQUIREMENT IDS AND NOTHING OF HOW THEY ARE STRUCTURED
(spec/47; intend/47). One file is the contract; whoever writes it -- hwurq
from its tree, a requirements tool's export -- hwut reads it:

    <top>/HWUT_ROOT/requirement_db.csv     'reqif_id ; (requirement)', one row
                                       per requirement: the ReqIF id
                                       obligatory, the requirement id not;
                                       a link names either, '~' the
                                       requirement column alone
                                       ('requirements { source: "<file>" }'
                                       of the root conf names another)
    <top>/HWUT_ROOT/requirement-old-to-new.csv
                                       old spelling ; new id
    a test's '@hwut { }' block,        requirements: ["<id>", "$p.<id>"]
    a 'hwut.conf'                      requirements { names: { p: "..." } }

'<top>' is the nearest 'HWUT_ROOT/setup.conf' (intend/45 R-2): one
project, one file of ids; a project of its own below is not walked
('forest_gate_of'). 'HWUT_ROOT/REQUIREMENTS/' and 'RETIRED_REQUIREMENTS/' are
hwurq's: hwut never reads them -- it looks only whether REQUIREMENTS/ stands,
for the hint that the file may be stale.

'requirements' is a test parameter: at the root, in a choice, in
'app_defaults'. A choice's list replaces the root's; '[]' links the choice
to nothing. '$<name>' at a link's beginning stands for what the 'names' of
the 'hwut.conf' files above say ('feature_name_db' of the DirectorySpec,
inherited, a deeper conf setting a name anew).

'feature_db.py'        source_of(directory) the file; feature_db_of(dir)
                       -> CFeatureDb | None, read once per state: the ids
                       sorted, the NOTEs (a row out of order); every fault
                       with file and line raised together (FeatureDbFault),
                       and a faulty file is not used; glob_tuple(pattern)
                       ('*', '?' as fnmatch, '[' a letter); nearest_text
                       (the siblings first, book D-91); outside_why;
                       old_table_of
'feature_relation.py'  relation_of_tree(root) -> CRelation: per TEST
                       directory every link (test, choice, id) with
                       '$<name>' resolved, the links whose name nothing
                       names, the runs linking nothing; 'run_db()' the
                       runs of each id
'feature_link.py'      link_view_of(directory, ground) -> CLinkView: per id
                       its state (implemented where a run links it, open)
                       and verdict (the worst of its runs'), the links
                       outside, the NONSENSE? runs; outside_link_list,
                       unproven_by_removal, feature_label_case_set(root,
                       'rq/<id|glob>') the runs of the label
'link_rename.py'       pair_list_of(list text); rename_plan(root, pairs)
                       -> CLinkPlan, every link and 'names' value mapped
                       through all pairs at once, refused whole on an
                       error; plan_written(plan); link_removed(text, link)

'suggestion.py' holds 'did you mean' (moved from 'services/lib/cmdline',
which re-exports it), so the engine's own refusals of a name can say it.

The faces are 'services/lib/features/' (hwut.requirements.report, rename).
The tree, its queries, its document and its faces are hwurq's
('fschaef/hwurq', 'hwurq.*'). The files of the past -- the forest, the doc
file and the map of before in 'HWUT_ROOT/', a TEST directory's
'hwut-features.conf', 'hwut-root-features.conf', 'hwut-feature-map.conf'
-- are read by nothing.


______________________________________________________________________________

14  THE TOOLBOX OF A PROJECT -- 'toolbox_conf.py', 'toolbox_tree.py',
    'tools_conf.py'
______________________________________________________________________________

    tool_db_of(root)              -> CToolTree, faults
    read_toolbox(text, file, ...) -> the same, of a text

'HWUT_ROOT/toolbox.conf' says what a test may ask for: ONE TREE under the word
'toolbox', any depth (intend/85).

    toolbox {
        make { doc: "GNU make.", probe: "make", call: "make" }
        dev  { doc:      "The compilers, in a container."
               given     { in: $"podman exec -i -w %{{directory}} dev-%{{run}}" }
               probe:    "podman"
               launch:   "$( podman run -d --name dev-%{run} image sleep inf )"
               alive:    "$( podman exec dev-%{run} true )"
               shutdown: "$( podman rm -f dev-%{run} )"
               toolbox { gcc     { probe: $"$( {in} which gcc )"
                                   call:  $"{in} gcc" }
                         execute { probe: $"$( {in} true )"
                                   call:  $"{in}" } } }
    }

A NAMESPACE has a 'toolbox' of its own: a name, a scope for its variables
('given'), and what is in it. Every other entry is a TOOL: its 'probe' (how
one sees that it is there), its 'call', where it can be called, its 'jobs'
(how many cases use it at a time; a deploy has it alone to its last test).
'doc' is owed in the outer toolbox. A TOOL IS NAMED BY ITS PATH, the names
from the outer toolbox down: 'make', 'dev.gcc'. A path is one tool; nothing is
searched.

A PROBE is a "$( )", called on this machine as it is written, or the name of a
program, or a list of names. A NAME IS LOOKED FOR WHERE THE TOOL RUNS: inside
its place, by the start word 'execute' of that place or of the nearest one
around it ('sh' has to stand there); on this machine, where there is none, and
for 'execute' itself, which is the door. 'library:<x>', a shared library, is
looked for likewise: what runs in a container loads the library of the container.

A PLACE is a namespace with a script -- 'setup', 'launch', 'alive',
'shutdown', 'teardown', once per run -- or with a tool 'execute', the START
WORD, "start this inside me". What is in it is there and not here; what is
built in it is started in it (plan, section 11). A namespace with neither is a
grouping: its tools are where it is. A place may stand in another: the outer
one is launched first and shut down last. 'alive' is owed by every place that
is launched (intend/80 F-4).

'local' and 'toolbox' are no names in a toolbox: the one is a host.
'tools.conf' and 'toolboxes { }' of 'setup.conf' are refused, with what to
write.

What is handed on ('CToolTree'): the tools of this machine under their paths,
and each place under its path, its tools held by it under theirs. The
variables of hwut in it stay as written (CText).

______________________________________________________________________________

15  THE HOSTS OF A RUN -- 'hosts_conf.py'
______________________________________________________________________________

    told_f(path)                 -> bool, the word of a command line is one
    hosts_of(path, tree)         -> CHosts; HostsRefused with every fault

The hosts file is no part of the project: 'hwut.run <file>' names it. It holds
'hosts { }' and nothing else: which hosts there are, how each is reached --
'kind', login, 'root', 'jobs', the scripts of the bring-up --, what it
PROVIDES and what it gives.

    hosts {
        local { provides: [ "make" ] }
        r1    { provides: [ "dev" ], caps { timeout_sec: 900 } }
        r2    { provides: [ "dev.gcc", "dev.execute" ] }
    }

'provides' takes paths of the toolbox: a tool, or a namespace, that is every
tool in it. 'local' is this host, and states 'provides' and 'caps' alone. WHAT
NO HOST PROVIDES, NO HOST HAS; without a hosts file this host has the whole
toolbox. The order of the file is the order of preference.

'caps' are the limits of a case there: over what the test states, field by
field, the larger holds -- 'none' the largest, a given 'network' counts, of
two lists of directories both --, and both stand over 'HWUT_ROOT/setup.conf'.
They hold for the run of a case, its build, its deploy and the scripts of its
directory.

    key_tuple_of(kind)           -> the keys that a host of that kind may state

A HOST HAS A KIND, 'ssh' where it states none. The kinds and the keys of each
are those of 'engine/platforms' ('kind_key_db'): the reader asks there and
knows no kind itself (spec/42 ruling 14: the keys are the kind's).

    host 'a': 'kind' is one of: ssh
    host 'a': 'password' is no key => kind, user, port, key, root, jobs, setup,
        launch, shutdown, teardown
______________________________________________________________________________

16  A TOOL CALL -- 'variables.py', 'auxiliary/hwucon_facade.py'
______________________________________________________________________________

TWO BRACKETS, EACH SAYS WHO RUNS IT (intend/85 law 27):

    $( <program> <argument>... )    a system call: this machine, as written
    %( <path> <argument>... )       a tool call: the tool of that path

    language-setup { erlang { interpreter: "%( dev.erlang )" } }
    choices        { slow   { execute: "%( dev.erlang shop.erl %{choice} )" } }
    hwut           { on_entry: "%( dev.erlang fixture.erl )" }

A TOOL CALL IS THE NEED: what it names is not said again in 'tools:'. It
stands in 'execute' -- a header's, a choice's, that of 'app_defaults' --, in
'interpreter', in the four handlers and in the targets of 'hwut.execute'. Not
in 'toolbox.conf', a script of a host, 'get_data' or a deploy: this machine
runs those, and they say how a tool is reached.

A TOOL MAY NAME ITS ARGUMENTS, in its call: 'sim { call: "qemu -kernel
%{kernel} -D %{log}" }' has those of '%( sim ./a.elf run.log )' at their
places, in the order of first appearance; one too few or too many is refused.
A tool that names none has them all behind it. Behind an 'interpreter' hwut
gives the file and the choice.

THE BRACKET FALLS WHERE THE CONFIGURATION IS READ, before '%' is the stem of a
file: 'call_line' makes of it a line whose first word is the variable
'%{toolbox.<path>}', which no author writes; 'call_text' writes the bracket
back.

'tools:' stands with a language, in a 'hwut.conf', with a test, with a choice
and with a handler. A case needs all of them together: its language's, its
directories', its own, its choice's. A handler needs its own and its directory's.

    %{choice}         'execute'

The line is split into words first: a choice with a blank stays one word, a
call becomes as many words as it has. Refused at the reading, each with what
stands there or the line to write: a path that names no tool, or a namespace;
a tool without a 'call'; '%{choice}' without choices; '%{call.<tool>}' and
'%{probe.<tool>}', the spelling of before. In a handler '%' is a character;
'%%{' says '%{'.