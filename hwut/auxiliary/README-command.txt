==============================================================================
command -- A COMMAND LINE hwut RUNS, WITHOUT A SHELL
==============================================================================

    hwut {
        env { TOOLS:  "${HOME}/tools"
              PYTHON: "python3"
              path:   ["adm/tools", "${TOOLS}/bin"]
              @WINDOWS { PYTHON: "python" } }
        get_data { revision: "$(${PYTHON} adm/revision.py)" ... }
    }

    on_entry       = "$(make -s fixture.exe) $(./fixture.exe open)"
    on_before_test: "$(./check.sh ${HWUT_TEST} ${HWUT_CHOICE})"


1  WHAT RUNS
______________________________________________________________________________

A '$( <command line> )' in a string hwut reads as a command: 'get_data',
the four directory handlers. The line of 'hwut.execute -c "<command
line>"' is read the same way, without the '$( )'. hwut starts the line's program itself, on
every operating system the same way:

    1. the line is split into words     blanks separate; "..." and '...'
                                        group, the quotes fall
    2. '${NAME}' is expanded            inside its word
    3. the first word is resolved       to the file hwut starts

No shell stands between. A pipe, '&', ';', a redirection, '( )', a
backquote, a '$' that opens no '${NAME}', a wildcard: each is refused,
named by its sign. A backslash is a character; a Windows path is written
as it is.

MORE THAN ONE PROGRAM AND ITS ARGUMENTS is a script of the project's
own: '$( <interpreter> <script> )'. The project sees to it that both are
there.


2  '${NAME}'
______________________________________________________________________________

    what hwut tells the call      '${HWUT_TEST}', '${HWUT_CHOICE}' in
                                  'on_before_test', 'on_after_test'
    'env { }' of the root         the project's variables
    the environment               of the process hwut runs in

in this order. A name stated nowhere is a refusal. What a variable holds
stays inside its word: a value with a blank is one argument, an empty
value an empty argument.


3  THE PROGRAM
______________________________________________________________________________

    a bare name ('git')           searched in 'env.path', then in PATH;
                                  the first file that can be started
    a name with a path separator  taken from the directory the command
    ('./check.sh', 'adm/rev.py')  runs in; never searched

On Windows each candidate is tried with the extensions of PATHEXT. The
same resolving serves every program hwut starts under its supervisor --
a language's 'interpreter' included.


4  'env { }'
______________________________________________________________________________

Stands in 'HWUT_ROOT/setup.conf' alone.

    path: [ "<directory>", ... ]   searched before PATH, in order; a
                                    relative entry counts from the
                                    directory holding 'HWUT_ROOT/'
    <NAME> = "<text>"               a variable; it may name the ones
                                    stated above it, and the
                                    environment's

    @WINDOWS { ... } @LINUX { ... } WHAT IS SPECIAL ON ONE SYSTEM: a
    @MACOS { ... }   @BSD { ... }   HWUCON modulator section, holding
    @QNX { ... }                    variables and 'path' as 'env { }'
                                    does. hwut reads the file under its
                                    system's modulator: there the
                                    section's entries WIN, key by key;
                                    elsewhere the section is left aside.

WHAT IS GENERAL STANDS IN 'env { }' ITSELF and holds on every system. A
line then reads the same everywhere, and what differs stands at one
place:

    env { PYTHON: "python3"             get_data { revision:
          @WINDOWS { PYTHON: "python" } }   "$(${PYTHON} adm/rev.py)" ... }

'@MACOS' is Darwin, '@BSD' every BSD. The PARSER applies the section
(C-5): a misspelt '@WINDWOS' is its fault, on every system. A block left
in 'env { }' -- a lower-case 'windows { }' written before 2026-12-20
among them -- is refused, naming '@WINDOWS'. What is special on one
system may stand in '@<SYSTEM> { }' in ANY object of hwut's
configuration, not in 'env' alone: hwut reads every configuration under
its system's modulator.

'env { }' serves hwut's resolving and expanding. It is not put into the
environment of what hwut starts.


5  THE INTERFACE
______________________________________________________________________________

    project_env(root)             CEnv of a root, once per root and process
    env_at(directory)             CEnv of the root above a directory
    piece_list(text)              a string cut at its '$( )'
    command_list(text)            its command lines alone
    word_list(line)               the words of a line; refuses shell syntax
    expand(text, env, call_db)    '${NAME}' replaced
    resolve(name, cwd, env, path) the file hwut starts; None
    argv(line, cwd, env, call_db) the argv hwut starts
    run(line, cwd, ...)           run to its end, output captured

'CommandRefused' carries what is wrong and the remedy.
