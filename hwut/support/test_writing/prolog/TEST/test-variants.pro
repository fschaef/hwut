% @hwut {
%     title:      "HWUCON parser: variants"
%     choices {
%         "variants"        { requirements: ["test_writing_support.prolog.hwucon_variants"] }
%         variant-faults    { requirements: ["test_writing_support.prolog.hwucon_variants"] }
%     }
%     interactive: true
% }
%
% SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
%______________________________________________________________________________
%
% PURPOSE: The Prolog port of 'python/TEST/test-variants.py', choice for
%          choice, held against its GOOD files by '.link'.
%______________________________________________________________________________
:- encoding(utf8).
:- use_module('../hwut_runner.pro').
:- use_module('../hwut_pytext.pro').
:- use_module('../hwucon.pro').
:- use_module('../deterministic_random.pro').
:- use_module(library(time)).
:- initialization(main, main).

banner(Label) :- format("~n--- ~w ---~n", [Label]).

%   show(+Node, +Indent)
%   RETURN: the annotated tree, positions included.
show(object_node(P, Entries), I) :- !,
    pad(I, Pad), hwucon_position_text(P, PT),
    format("~w{ at ~w~n", [Pad, PT]),
    forall(member(entry(K, KP, Node), Entries),
           (   hwucon_position_text(KP, KT),
               format("~w  key '~w' at ~w ->~n", [Pad, K, KT]),
               I1 is I + 1, show(Node, I1)
           )),
    format("~w}~n", [Pad]).
show(list_node(Items, P), I) :- !,
    pad(I, Pad), hwucon_position_text(P, PT),
    format("~w[ at ~w~n", [Pad, PT]),
    I1 is I + 1, forall(member(Item, Items), show(Item, I1)),
    format("~w]~n", [Pad]).
show(scalar_node(V, P), I) :-
    pad(I, Pad), hwucon_position_text(P, PT), py_repr(V, R), hwucon_type_name(V, T),
    format("~w~w (~w) at ~w~n", [Pad, R, T, PT]).

pad(I, Pad) :- N is 4 * I, length(Cs, N), maplist(=(0' ), Cs), string_codes(Pad, Cs).

%   run(+Label, +Text[, +LineOffset, +ColumnOffset])
%   RETURN: 'Text' parsed, tree
%           and faults printed.
run(Label, Text) :- run(Label, Text, 0, 0).
run(Label, Text, LO, CO) :-
    banner(Label),
    hwucon_lines(Text, LO, CO, Lines),
    hwucon_parse(Lines, "f.hocon", Document, Faults),
    show(Document, 0),
    forall(member(F, Faults), ( hwucon_fault_text(F, T), format("FAULT ~w~n", [T]) )).

%   text_of(+Lines, -Text)
%   RETURN: the lines as one string.
text_of(Lines, T) :- atomic_list_concat(Lines, A), atom_string(A, T).

variant_text(T) :-
    text_of(
        ["variants [\n",
         "    @OS        [ WINDOWS [ 10 [ SERVER, DESKTOP ], 11 [ SERVER, DESKTOP ] ],\n",
         "                 LINUX, MACOS, BSD, QNX ]\n",
         "    @TRANSPORT [ TCP, UDP, CAN, MOST ]\n",
         "]\n",
         "# general first, the sections of an object at its end\n",
         "env { PYTHON:  \"python3\"\n",
         "      path:    [\"adm/tools\"]\n",
         "      command: $\"{PYTHON} -m hwut\"\n",
         "      @OS.WINDOWS { PYTHON: \"python\"\n",
         "                    @OS.WINDOWS.10 { @OS.WINDOWS.10.SERVER  { PYTHON: \"py -3.9\" }\n",
         "                                     @OS.WINDOWS.10.DESKTOP { PYTHON: \"py\" } } }\n",
         "      @OS.LINUX   { path: [\"/usr/local/bin\"] } }\n",
         "# an object in a section adapts the members it names, no more\n",
         "greeting { x: \"Hi\", y: \"world\" }\n",
         "@OS.WINDOWS { greeting { x: \"Hallo\" } }\n",
         "line: $\"{greeting.x} {greeting.y}\"\n",
         "# a section above the key it overrides\n",
         "@OS.BSD { tmp: \"/var/tmp\" }\n",
         "tmp: \"/tmp\"\n",
         "log: $\"{tmp}/hwut.log\"\n",
         "link { port: 5000, retries: 0\n",
         "       @OS.BSD { @TRANSPORT.TCP { port: 7000 }\n",
         "                 @TRANSPORT.UDP { port: 7001, retries: 3 } } }\n",
         "# an object in a list; a given block\n",
         "step: [ { run: \"make\", @OS.WINDOWS { run: \"nmake\" } }, { run: \"test\" } ]\n",
         "given { root: \"/opt\"\n",
         "        @OS.WINDOWS { root: \"C:/hwut\" } }\n",
         "bin: $\"{root}/bin\"\n"], T).

variant_fault_text(T) :-
    text_of(
        ["variants [ @OS [ WINDOWS [ 10, 11 ], LINUX ], @TRANSPORT [ TCP, UDP ] ]\n",
         "a: 1\n",
         "@OS.WINDOWS.12 { a: 2 }\n",
         "@WINDOWS { a: 2 }\n",
         "@OS.WINDOWS a: 2\n",
         "b { x: 0, @TRANSPORT.TCP { x: 1 }\n",
         "          @OS.WINDOWS    { x: 2 } }\n",
         "c { x: 0, @OS.LINUX { x: 1 }\n",
         "          @OS.LINUX { x: 2 } }\n",
         "d { x: 0, @OS.LINUX { @OS.WINDOWS.10 { x: 1 } } }\n",
         "e { b { c: 0 }, @OS.WINDOWS { b.c: 1 }\n",
         "                @OS.LINUX { given { p: 1 } } }\n",
         "# a variant adapts what stands: no new key, an object as an object\n",
         "g { x: 1, h { y: 2 } }\n",
         "@OS.LINUX { g { z: 3, x { q: 1 }, h: 5, h2 { y: 4 } } }\n",
         "variants [ @X [ Y ] ]\n",
         "f { variants [ @X [ Y ] ] }\n",
         "variants: 5\n"], T).

declaration_fault_text(T) :-
    text_of(
        ["variants [ @os [ windows ], OS [ A ], @B, @C [ D, D, @E ] ]\n"], T).

%   joined(+Names, +None, -Text)
%   RETURN: the names, ', ' between them; 'None' where there are none.
joined([], None, None) :- !.
joined(Names, _, T) :- atomic_list_concat(Names, ', ', T).

%   parse_for(+Text, +File, +Options, -Document, -Faults, -Reading)
%   RETURN: what 'hwucon_parse_for' makes of the lines of 'Text'.
parse_for(Text, File, Options, Document, Faults, Reading) :-
    hwucon_lines(Text, 0, 0, Lines), hwucon_parse_for(Lines, File, Options, Document, Faults, Reading).

%   run_for(+Label, +Text, +Names[, +Given, -Triggered])
%   RETURN: 'Text' read for the variants 'Names' and with the tables 'Given',
%           printed as 'run' prints it; Triggered, [] where the reading was refused.
run_for(Label, Text, Names) :- run_for(Label, Text, Names, [], _).
run_for(Label, Text, Names, Given, Triggered) :-
    joined(Names, "no variant", J), string_concat(Label, J, L), banner(L),
    catch(( parse_for(Text, "f.hocon", [variants(Names), given(Given)], Document, Faults, hwucon_reading(Triggered, _, _)),
            show(Document, 0),
            forall(member(F, Faults), ( hwucon_fault_text(F, T), format("FAULT ~w~n", [T]) )) ),
          hwucon_refused(M),
          ( format("ValueError: ~w~n", [M]), Triggered = [] )).

%   One text read for no variant and three sets.
test_variants :-
    variant_text(Text),
    forall(member(Names, [[], ["OS.WINDOWS"], ["OS.WINDOWS", "OS.WINDOWS.10", "OS.WINDOWS.10.SERVER"],
                          ["OS.BSD", "TRANSPORT.UDP"]]),
           ( run_for("read for ", Text, Names, [], Found), joined(Found, "none", T), format("triggered: ~w~n", [T]) )).

%   The faults of sections and declarations, the sets refused.
test_variant_faults :-
    variant_fault_text(Text), declaration_fault_text(Declaration),
    forall(member(Names, [[], ["OS.LINUX"]]), run_for("faults, read for ", Text, Names)),
    run("faults of a declaration", Declaration),
    forall(member(Names, [["OS.LINUX", "OS.WINDOWS"], ["OS.WINDOWS.12"], ["WINDOWS"]]),
           run_for("handed in: ", Text, Names)),
    banner("a text that declares nothing, read for OS.WINDOWS"),
    parse_for("a: 1\n", "f.hocon", [variants(["OS.WINDOWS"])], Document, Faults, hwucon_reading(Triggered, _, _)),
    show(Document, 0), length(Faults, N), joined(Triggered, "none", T), format("faults: ~d; triggered: ~w~n", [N, T]).

main :-
    hwut_runner_run("HWUCON parser: variants;",
                    [ variants-test_variants,
                      'variant-faults'-test_variant_faults ],
                    []).
