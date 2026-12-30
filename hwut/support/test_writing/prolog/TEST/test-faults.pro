% @hwut {
%     title:      "HWUCON parser: faults"
%     choices {
%         faults    { requirements: ["test_writing_support.prolog.hwucon_faults"] }
%         fuzz      { requirements: ["test_writing_support.prolog.hwucon_faults"] }
%         room      { requirements: ["test_writing_support.prolog.hwucon_faults"] }
%         refused   { requirements: ["test_writing_support.prolog.hwucon_faults"] }
%         unclosed  { requirements: ["test_writing_support.prolog.hwucon_faults"] }
%     }
%     interactive: true
% }
%
% SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
%______________________________________________________________________________
%
% PURPOSE: The Prolog port of 'python/TEST/test-faults.py', choice for
%          choice, held against its GOOD files by '.link'. The fuzz draws its
%          mutations from the deterministic stream exactly as the Python does
%          -- the same 3000 headers from seed 4711 -- and bounds every parse
%          by 'call_with_time_limit'.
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

test_refused :-
    run("refused, each by name",
        "include \"other.conf\"\n\"include\": \"a.conf\"\na: ${outside.value}\nb += appended\nd: survives\n").

test_faults :-
    run("faults accumulate",
        "a: 1\na: 2\nb: \"unterminated\n}\nc {\n    d: 3\n"),
    run("a fault inside an object on one line: one fault each",
        "a { c++: 1 }\nb { c = 1 }\nd { e: 1 f: 2 }\ng { h: ${x} }\ni { j { k: 1 x } }\nl: [1, ${y}, 2]\nm: 1 }\nn: 2\n"),
    run("one mistake, one fault: an unquoted string is one",
        "a: xx 1\nb: [1 zz, 2]\nc: [k: 1]\nd: =1\ne:1\nf: [1, 2]\ng: yes please\nh: 99999999999999999999 x\ni: [xx yy, 2]\nj: 3\n").

test_unclosed :-
    run("a list closed by the object's brace",
        "\"@hwut\" { title: \"B\", choices: [ }\nafter: 1\n"),
    run("a stray character in a list",
        "a: [1, ; 2]\n").

fuzz_seed(["\"@hwut\" {\n    title:    \"T\"\n    choices:  [\"a\", \"b\"]\n    tolerance { eq_pattern: [\"x.*\"] }\n    n:        -1.5e3\n    f:        true\n}\n",
           "hwut {\n    target     { clean: \"./c.sh\" }\n    dependency { \"a.py\": [\"b.py one\"] }\n    ignore:     [\"x\"]   // comment\n    # comment\n}\n"]).

%  WHAT A TYPO IS MADE OF: the characters HWUCON gives meaning to, a few that
%  it refuses by name, and some ordinary ones.
fuzz_alphabet(A) :-
    string_chars("{}[]\",=:#/\\$ \n\t-+.eE0a", Cs),
    maplist([C, S]>>string_chars(S, [C]), Cs, Singles),
    append(Singles, ["\"\"\"", "${", "//", "+="], A).

fuzz_input_n(3000).
fuzz_bound_s(60).               % no parse comes near it: it only ends one that never would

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
    {   catch(call_with_time_limit(Bound,
                  ( hwucon_parse(Text, "f.hocon", _, Faults) -> Verdict = parsed(Faults)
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

test_fuzz :-
    fuzz_seed(Seeds), fuzz_alphabet(Alphabet), fuzz_input_n(N), fuzz_bound_s(Bound),
    dr_stream_new(4711, S0),
    fuzz(N, Seeds, Alphabet, Bound, t(0, 0, 0, 0), t(C, F, H, X), [], Examples, S0, _),
    format(string(L), "~d mutated headers", [N]), banner(L),
    forall(member(K-V, ["clean"-C, "with faults"-F, "hang"-H, "exception"-X]),
           ( py_ljust(K, 12, KT), format("    ~w ~d~n", [KT, V]) )),
    forall(member(K-Text, Examples),
           ( upcase_atom(K, U), format("FIRST ~w:~n~w~n", [U, Text]) )).

%   The room for faults is the caller's to give: with none given every fault
%   is collected; with N the reading stops at the N-th, and there is no
%   document.
test_room :-
    Text = "a: 1\nb = 2\nc: yes\nd: [1, ${x}]\ne: 5\n",
    forall(member(Room, [none, 1, 2, 3, 9]),
           (   ( Room == none -> banner("room for every fault"), Options = []
               ; format(string(L), "room for ~d", [Room]), banner(L), Options = [fault_max(Room)] ),
               hwucon_parse(Text, "f.hocon", Options, object_node(_, Entries), Faults, _),
               forall(member(F, Faults), ( hwucon_fault_text(F, T), format("FAULT ~w~n", [T]) )),
               length(Entries, N), format("entries: ~d~n", [N])
           )).

main :-
    hwut_runner_run("HWUCON parser: faults;",
                    [ refused-test_refused,
                      unclosed-test_unclosed,
                      fuzz-test_fuzz,
                      faults-test_faults, room-test_room ],
                    []).
