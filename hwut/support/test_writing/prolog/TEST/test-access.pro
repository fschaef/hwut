% @hwut {
%     title:      "HWUCON parser: access"
%     choices {
%         positions { requirements: ["test_writing_support.prolog.hwucon_access"] }
%         symbol-tables     { requirements: ["test_writing_support.prolog.hwucon_access"] }
%     }
%     interactive: true
% }
%
% SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
%______________________________________________________________________________
%
% PURPOSE: The Prolog port of 'python/TEST/test-access.py', choice for choice,
%          held against its GOOD files by '.link'.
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

test_positions :-
    Text = "hwut {\n    title: \"T\"\n}",
    run("plain: as its own file", Text),
    run("offset: same text, region begins at line 40, 3 columns stripped", Text, 39, 3).

%   text_of(+Lines, -Text)
%   RETURN: the lines as one string.
text_of(Lines, T) :- atomic_list_concat(Lines, A), atom_string(A, T).

shared_text(T) :-
    text_of(
        ["variants [ @OS [ WINDOWS, LINUX ] ]\n",
         "given { root: \"/opt/rig\"\n",
         "        base: 0x4000_0000\n",
         "        @OS.WINDOWS { root: \"C:/rig\" } }\n",
         "title: \"shared\"\n"], T).

using_text(T) :-
    text_of(
        ["log:   $\"{root}/log\"\n",
         "hsync: !{ {base} + 0x10 }\n",
         "run:   $\"{test} {choice}\"\n",
         "given { base: 7 }\n",
         "own:   !{ {base} }\n",
         "shell: \"sh\"\n",
         "@OS.WINDOWS { shell: \"pwsh\" }\n",
         "lost:  $\"{nowhere}\"\n"], T).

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

%   A text's givens extracted and handed to another parse.
test_symbol_tables :-
    shared_text(Shared), using_text(Using),
    run("the shared text", Shared),
    hwucon_symbol_table(["test"-"test-a.py", "choice"-"fast"], Plain),
    forall(member(Names, [[], ["OS.WINDOWS"]]),
           (   parse_for(Shared, "shared.conf", [variants(Names)], _, _, hwucon_reading(_, _, Table)),
               joined(Names, "no variant", J), string_concat("its givens, read for ", J, L), banner(L),
               hwucon_table_object(Table, Object), show(Object, 0),
               hwucon_table_variants(Table, Variants), joined(Variants, "none", V), format("variants declared: ~w~n", [V]),
               run_for("handed in, with {test, choice}, read for ", Using, Names, [Table, Plain], _)
           )),
    run("nothing handed in", Using),
    banner("a text without givens"),
    parse_for("a: 1\n", "f.hocon", [], _, _, hwucon_reading(_, _, Givens)),
    ( Givens == none -> format("None~n") ; format("a table~n") ).

main :-
    hwut_runner_run("HWUCON parser: access;",
                    [ positions-test_positions,
                      'symbol-tables'-test_symbol_tables ],
                    []).
