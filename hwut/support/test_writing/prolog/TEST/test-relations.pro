% @hwut {
%     title:      "HWUCON parser: relations"
%     choices {
%         own-keys  { requirements: ["test_writing_support.prolog.hwucon_relations"] }
%         derived   { requirements: ["test_writing_support.prolog.hwucon_relations"] }
%         template  { requirements: ["test_writing_support.prolog.hwucon_relations"] }
%         relations         { requirements: ["test_writing_support.prolog.hwucon_relations"] }
%         relation-faults   { requirements: ["test_writing_support.prolog.hwucon_relations"] }
%     }
%     interactive: true
% }
%
% SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
%______________________________________________________________________________
%
% PURPOSE: The Prolog port of 'python/TEST/test-relations.py', choice for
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

test_template :-
    run("names filled in, from the enclosing object outwards",
        "root: \"/opt/gateway\"\ncaps {\n    log:  $\"{root}/log\"\n    deep: $\"{log}/deep\"\n}\nplain: \"{root} stays as written\"\nbrace: $\"{{root}} and }}\"\nesc:   $\"\\t{root}\\n\"\nlist:  [$\"{root}/a\", \"{root}\"]\n"),
    run("several lines: laid out first, then filled in",
        "two: \"x\\ny\"\ndoc: $\"\"\"\n    head {two}\n      tail {{ok}}\n    \"\"\"\n"),
    run("faults: each at its place",
        "port: 8080\na: $\"{a}\"\nb: $\"{nowhere}\"\nc: $\"port {port}\"\nd: $\"lone } brace\"\ne: $\"{ root }\"\nf: $\"{open\"\ng: $\"{}\"\nh: $\"{-}\"\n$\"k\": 1\nlater: \"L\"\ni: $\"{caps}\"\ncaps { x: 1 }\nj: $\"{caps}\"\n").

test_derived :-
    run("computed from keys above",
        "vga_base:  0x4000_1000\nadr_hsync: !{ {vga_base} + 0x10 }\nadr_vsync: !{ {vga_base} + 0x14 }\nstride:    !{ {vga_base} + 4 * (2 + 1) }\nseconds:   !{ 5 * 60 * 60 }\nnegative:  !{ -(1 + 2) * - 0rIII }\npattern:   !{ 0xFFFF_FFFF_FFFF_FFFF + 2 }\nlist:      [!{ 1 + 1 }, !{ {adr_vsync} - {adr_hsync} }]\n"),
    run("over several lines: a line end is a blank",
        "base: 0x4000_0000\nadr:  !{\n          {base}\n        + 4 * ( 2\n              + 1 ) }\nnext: !{ {\"adr\"} + 1 }, last: 1\n"),
    run("the ends of 64-bit signed: reached, and left",
        "max:  9223372036854775807\na: !{ {max} }\nb: !{ {max} + 1 }\nc: !{ - {max} - 1 }\nd: !{ - {max} - 2 }\ne: !{ {max} * 2 }\nf: !{ - 0x8000_0000_0000_0000 }\n"),
    run("faults: each at its place",
        "text: \"x\"\nflag: true\na: !{ 10 / 2 }\nb: !{ 1.5 + 1 }\nc: !{ {text} + 1 }\nd: !{ {flag} + 1 }\ne: !{ {nowhere} }\nf: !{}\ng: !{ 1 + }\nh: !{ (1 + 2 }\ni: !{ 1 2 }\nj: !{ 0x }\nk: !\"1 + 1\"\nl: !{ 1 + 1\nl: 1\n").


/* ---------------------------------------------------------------- the fuzz */

%   mutated(+Alphabet, +Text0, -Text)//
%   RETURN: 'Text0' edited by one to four
%           random insertions, deletions and duplications of a short stretch -- the
%           stream threaded as the Python consumes it.
mutated(Alphabet, T0, T) --> dr_next_int(1, 4, N), edits(N, Alphabet, T0, T).

edits(0, _, T, T) --> !.
edits(N, Alphabet, T0, T) -->
    { string_length(T0, Len) }, dr_next_int(0, Len, I), dr_next_int(0, 2, Op),
    edit(Op, Alphabet, I, Len, T0, T1),
    { N1 is N - 1 }, edits(N1, Alphabet, T1, T).

edit(0, Alphabet, I, _, T0, T) --> !,
    dr_select(Alphabet, Insert),
    { sub_string(T0, 0, I, After, Head), sub_string(T0, I, After, 0, Tail),
      atomic_list_concat([Head, Insert, Tail], A), atom_string(A, T) }.
edit(1, _, I, Len, T0, T) --> !,
    {   sub_string(T0, 0, I, _, Head),
        ( I < Len -> J is I + 1 ; J = Len ), sub_string(T0, J, _, 0, Tail),
        string_concat(Head, Tail, T) }.
edit(_, _, I, Len, T0, T) -->
    dr_next_int(0, Len, J),
    {   K is min(5, Len - J), sub_string(T0, J, K, _, Stretch),
        sub_string(T0, 0, I, _, Head), sub_string(T0, I, _, 0, Tail),
        atomic_list_concat([Head, Stretch, Tail], A), atom_string(A, T) }.

%   fuzz(+N, +Seeds, +Alphabet, +Bound, +Tally0, -Tally, +Example0, -Example)//
fuzz(0, _, _, _, T, T, E, E) --> !.
fuzz(N, Seeds, Alphabet, Bound, T0, T, E0, E) -->
    dr_select(Seeds, Seed), mutated(Alphabet, Seed, Text),
    {   hwucon_lines(Text, 0, 0, Lines),
        catch(call_with_time_limit(Bound,
                  ( hwucon_parse(Lines, "f.hocon", _, Faults) -> Verdict = parsed(Faults)
                  ; Verdict = failed )),
              Error, Verdict = raised(Error)),
        verdict(Verdict, Text, T0, T1, E0, E1),
        N1 is N - 1
    },
    fuzz(N1, Seeds, Alphabet, Bound, T1, T, E1, E).

verdict(parsed([]), _, t(C, F, H, X), t(C1, F, H, X), E, E) :- !, C1 is C + 1.
verdict(parsed(_), _, t(C, F, H, X), t(C, F1, H, X), E, E) :- !, F1 is F + 1.
verdict(raised(time_limit_exceeded), Text, t(C, F, H, X), t(C, F, H1, X), E0, E) :- !,
    H1 is H + 1, first_example(hang, Text, E0, E).
verdict(Other, Text, t(C, F, H, X), t(C, F, H, X1), E0, E) :-
    X1 is X + 1, format(string(S), "~q\n~w", [Other, Text]), first_example(exception, S, E0, E).

first_example(Key, Text, E0, E) :- ( memberchk(Key-_, E0) -> E = E0 ; append(E0, [Key-Text], E) ).

test_ownkeys :-
    run("named below; no entry of the object",
        "given {\n    root: \"/opt/rig\"\n    base: 0x4000_0000\n    log:  $\"{root}/log\"\n}\ntitle: $\"{root} probe\"\nhsync: !{ {base} + 0x10 }\ncaps { deep: $\"{log}/deep\" }\n"),
    run("an entry of the object stands before its given key",
        "given { x: \"given\" }\nx: \"entry\"\ny: $\"{x}\"\n"),
    run("seen from inside the object only; stated above only",
        "a: $\"{later}\"\ngiven { later: \"now\" }\ninner { given { own: \"mine\" } }\nb: $\"{own}\"\n"),
    run("no braces: a fault; a second block describes further keys",
        "given: 5\ngiven { a: \"1\" }\ngiven { b: \"2\" }\nc: $\"{a}\"\nd: $\"{b}\"\n").

%   text_of(+Lines, -Text)
%   RETURN: the lines as one string.
text_of(Lines, T) :- atomic_list_concat(Lines, A), atom_string(A, T).

relation_text(T) :-
    text_of(
        ["variants [ @OS [ WINDOWS, LINUX, BSD, MACOS ] ]\n",
         "base:  [\"-Wall\"]\n",
         "extra: [\"-g\", \"-O0\"]\n",
         "all:   ~[ {base}, \"-O2\", {extra} ]\n",
         "none:  ~[]\n",
         "tool {\n",
         "    flags: ~[ {base}, \"-c\" ]\n",
         "    exe:   \"hwut\"\n",
         "    @OS.WINDOWS { flags: ~[ {flags}, \"/utf-8\" ], exe: $\"{exe}.exe\" }\n",
         "    license: \"free\"\n",
         "    shell:   \"sh\"\n",
         "    retries: 1\n",
         "    port:    !{ {retries} * 2 }\n",
         "    @OS.BSD   { shell: \"csh\", retries: 3, port: !{ {port} + 1 } }\n",
         "    @OS.LINUX : @OS.BSD { }\n",
         "    @OS.MACOS : @OS.LINUX { license: \"commercial\" }\n",
         "}\n",
         "env { PATH: \"/bin\" }\n",
         "@OS.WINDOWS { env { PATH: $\"{PATH};C:/rig\" } }\n"], T).

relation_fault_text(T) :-
    text_of(
        ["variants [ @OS [ WINDOWS, LINUX, BSD, MACOS, SOLARIS ], @CPU [ ARM ] ]\n",
         "n: 3\n",
         "a: ~[ {n} ]\n",
         "b: ~[ {nowhere} ]\n",
         "c: ~[ \"x\" \"y\" ]\n",
         "d: ~[ {d} ]\n",
         "t { k: 1\n",
         "    @OS.LINUX : @OS.BSD { k: 2 }\n",
         "    @OS.BSD { k: 3 }\n",
         "    @OS.WINDOWS : @CPU.ARM { k: 4 }\n",
         "    @OS.MACOS : { k: 5 }\n",
         "    @OS.SOLARIS { k: $\"{k}\", j: $\"{j}\" }\n",
         "    j: \"late\" }\n"], T).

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

%   List and variant relations, read for no variant and each one.
test_relations :-
    relation_text(Text),
    forall(member(Names, [[], ["OS.WINDOWS"], ["OS.BSD"], ["OS.LINUX"], ["OS.MACOS"]]), run_for("read for ", Text, Names)).

%   The faults of relations, the same for every reading.
test_relation_faults :-
    relation_fault_text(Text),
    forall(member(Names, [[], ["OS.LINUX"], ["OS.WINDOWS"], ["OS.SOLARIS"]]), run_for("faults, read for ", Text, Names)).


main :-
    hwut_runner_run("HWUCON parser: relations;",
                    [ template-test_template,
                      'own-keys'-test_ownkeys,
                      relations-test_relations,
                      'relation-faults'-test_relation_faults,
                      derived-test_derived ],
                    []).
