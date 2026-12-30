% @hwut {
%     title:      "HWUCON parser: access"
%     choices {
%         positions { requirements: ["test_writing_support.prolog.hwucon_access"] }
%         sources   { requirements: ["test_writing_support.prolog.hwucon_access"] }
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

%   run(+Label, +Text)
%   RETURN: 'Text' parsed, tree
%           and faults printed.
run(Label, Text) :-
    banner(Label),
    hwucon_parse(Text, "f.hocon", Document, Faults),
    show(Document, 0),
    forall(member(F, Faults), ( hwucon_fault_text(F, T), format("FAULT ~w~n", [T]) )).

test_positions :-
    Text = "hwut {\n    title: \"T\"\n}",
    run("plain: as its own file", Text).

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

%   run_for(+Label, +Text, +Names[, +Given, -Triggered])
%   RETURN: 'Text' read for the variants 'Names' and with the tables 'Given',
%           printed as 'run' prints it; Triggered, [] where the reading was refused.
run_for(Label, Text, Names) :- run_for(Label, Text, Names, [], _).
run_for(Label, Text, Names, Given, Triggered) :-
    joined(Names, "no variant", J), string_concat(Label, J, L), banner(L),
    hwucon_parse(Text, "f.hocon", [variants(Names), given(Given)], Document, Faults, hwucon_reading(Triggered, _, _)),
    show(Document, 0),
    forall(member(F, Faults), ( hwucon_fault_text(F, T), format("FAULT ~w~n", [T]) )).

%   A text's givens extracted and handed to another parse.
test_symbol_tables :-
    shared_text(Shared), using_text(Using),
    run("the shared text", Shared),
    hwucon_symbol_table(["test"-"test-a.py", "choice"-"fast"], Plain),
    forall(member(Names, [[], ["OS.WINDOWS"]]),
           (   hwucon_parse(Shared, "shared.conf", [variants(Names)], _, _, hwucon_reading(_, _, Table)),
               joined(Names, "no variant", J), string_concat("its givens, read for ", J, L), banner(L),
               hwucon_table_object(Table, Object), show(Object, 0),
               hwucon_table_variants(Table, Variants), joined(Variants, "none", V), format("variants declared: ~w~n", [V]),
               run_for("handed in, with {test, choice}, read for ", Using, Names, [Table, Plain], _)
           )),
    run("nothing handed in", Using),
    banner("a text without givens"),
    hwucon_parse("a: 1\n", "f.hocon", [], _, _, hwucon_reading(_, _, Givens)),
    ( Givens == none -> format("None~n") ; format("a table~n") ).

source_text("name: \"probe\"\ncity: \"K\u00f6ln \U0001F600\"\nport = 7\nlast: [1, 2]\n").

%   shown(+Source, -Answer)
%   RETURN: Answer, what reading 'Source' gives: the tree and the faults, as
%           'run' prints them.
shown(Source, Answer) :-
    with_output_to(string(Answer),
                   (   hwucon_parse(Source, "f.hocon", Document, Faults),
                       show(Document, 0),
                       forall(member(F, Faults), ( hwucon_fault_text(F, T), format("FAULT ~w~n", [T]) ))
                   )).

%   shown_file(:Write, -Answer)
%   RETURN: Answer, what reading the bytes gives that 'Write' wrote to a
%           file: A STRING OF PROLOG IS CHARACTERS, bytes come by a stream.
shown_file(Options, Write, Answer) :-
    tmp_file(hwucon_sources, File),
    setup_call_cleanup(open(File, write, Out, Options), call(Write, Out), close(Out)),
    setup_call_cleanup(open(File, read, In, [type(binary)]), shown(stream(In), Answer), close(In)),
    delete_file(File).

%   One text in eighteen forms reads alike; bytes that are no text are one fault.
test_sources :-
    source_text(Source),
    banner("the text, lines ended by LF, a string"),
    shown(Source, First), format("~s", [First]),
    banner("the same text in every form"),
    forall(member(EndName-End, ["LF"-"\n", "CR LF"-"\r\n", "CR"-"\r"]),
           (   split_string(Source, "\n", "", Parts), atomic_list_concat(Parts, End, Atom), atom_string(Atom, Text),
               Put = [Out]>>format(Out, "~s", [Text]),
               shown(Text, A1),
               shown_file([encoding(utf8), bom(false)], Put, A2),
               shown_file([encoding(utf8), bom(true)], Put, A3),
               shown_file([encoding(unicode_le), bom(true)], Put, A4),
               shown_file([encoding(unicode_be), bom(true)], Put, A5),
               shown_file([encoding(utf8), bom(false)], Put, A6),
               forall(member(FormName-Answer, ["a string"-A1, "UTF-8"-A2, "UTF-8 with mark"-A3, "UTF-16 LE"-A4,
                                               "UTF-16 BE"-A5, "a stream"-A6]),
                      (   ( Answer == First -> Said = "as the first" ; string_concat("DIFFERS:\n", Answer, Said) ),
                          format("~w~t~6| ~w~t~23| ~w~n", [EndName, FormName, Said])
                      ))
           )),
    banner("bytes that are no text"),
    forall(member(Bytes, [[0'a, 0':, 0' , 0'1, 10, 0'b, 0':, 0' , 0'", 0xFF, 0'", 10],
                          [0xFF, 0xFE, 0'a, 0, 0':, 0, 0' , 0, 0'1, 0, 10, 0, 0'b, 0, 0x00, 0xD8, 0'c, 0]]),
           (   tmp_file(hwucon_sources, File),
               setup_call_cleanup(open(File, write, Out, [type(binary)]), forall(member(B, Bytes), put_byte(Out, B)), close(Out)),
               setup_call_cleanup(open(File, read, In, [type(binary)]),
                                  hwucon_parse(stream(In), "f.hocon", object_node(_, Entries), Faults), close(In)),
               delete_file(File),
               forall(member(F, Faults), ( hwucon_fault_text(F, T), format("FAULT ~w~n", [T]) )),
               length(Entries, N), format("entries: ~d~n", [N])
           )).

main :-
    hwut_runner_run("HWUCON parser: access;",
                    [ positions-test_positions,
                      'symbol-tables'-test_symbol_tables,
                      sources-test_sources ],
                    []).
