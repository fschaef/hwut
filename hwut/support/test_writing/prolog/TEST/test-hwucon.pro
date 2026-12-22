% @hwut {
%     title:      "HWUCON parser: annotated tree"
%     choices {
%         comments  { requirements: ["test_writing_support.prolog.hwucon"] }
%         own-keys  { requirements: ["test_writing_support.prolog.hwucon"] }
%         named     { requirements: ["test_writing_support.prolog.hwucon"] }
%         binding   { requirements: ["test_writing_support.prolog.hwucon"] }
%         blanks    { requirements: ["test_writing_support.prolog.hwucon"] }
%         paths     { requirements: ["test_writing_support.prolog.hwucon"] }
%         derived   { requirements: ["test_writing_support.prolog.hwucon"] }
%         escapes   { requirements: ["test_writing_support.prolog.hwucon"] }
%         operators { requirements: ["test_writing_support.prolog.hwucon"] }
%         range     { requirements: ["test_writing_support.prolog.hwucon"] }
%         template  { requirements: ["test_writing_support.prolog.hwucon"] }
%         faults    { requirements: ["test_writing_support.prolog.hwucon"] }
%         fuzz      { requirements: ["test_writing_support.prolog.hwucon"] }
%         numbers   { requirements: ["test_writing_support.prolog.hwucon"] }
%         oneline   { requirements: ["test_writing_support.prolog.hwucon"] }
%         positions { requirements: ["test_writing_support.prolog.hwucon"] }
%         quoting   { requirements: ["test_writing_support.prolog.hwucon"] }
%         refused   { requirements: ["test_writing_support.prolog.hwucon"] }
%         scalars   { requirements: ["test_writing_support.prolog.hwucon"] }
%         structure { requirements: ["test_writing_support.prolog.hwucon"] }
%         triple    { requirements: ["test_writing_support.prolog.hwucon"] }
%         unclosed  { requirements: ["test_writing_support.prolog.hwucon"] }
%         relations         { requirements: ["test_writing_support.prolog.hwucon"] }
%         relation-faults   { requirements: ["test_writing_support.prolog.hwucon"] }
%         symbol-tables     { requirements: ["test_writing_support.prolog.hwucon"] }
%         "variants"        { requirements: ["test_writing_support.prolog.hwucon"] }
%         variant-faults    { requirements: ["test_writing_support.prolog.hwucon"] }
%     }
%     interactive: true
% }
%
% SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
%______________________________________________________________________________
%
% PURPOSE: The Prolog port of 'python/TEST/test-hwucon.py', choice for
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

test_scalars :-
    run("scalars",
        "a: bare\nb: \"quoted \\\"x\\\" and \\n\"\nc: 42\nd: -3.14\ne: 1e-6\nf: true\ng: no\nh: make %.exe\ni: \"colon-bound\"\nj: null\nk: nihil\nm: True\nn: NULL\nl: \n").

test_numbers :-
    run("decimal, with sign and exponent",
        "a: 42\nb: -0.12\nc: +7e212\nd: 6.02e23\ne: .5\n"),
    run("the visual helper enters no value",
        "a: 1_000\nb: 7_000.5_5\n"),
    run("hexadecimal, binary, octal",
        "a: 0xDEAD_BEEF\nb: 0b0111_11_01\nc: 0o3124\nd: 0XFF\ne: -0b1010\n"),
    run("roman",
        "a: 0rIV\nb: 0rMCMLXXXIV\nc: -0rX\nd: 0rMMMCMXCIX\n"),
    run("a sign standing apart from its digits",
        "a: - 0.12\nb: + 7\nc: - 0xFF\nd: - -1.5e3\n"),
    run("what spells no number is a string, and carries quotes",
        "a: 1.2.3\nb: 0x\nc: 0b012\nd: 1__0\ne: 0rIIII\nf: 0rVX\ng: 0rMMMM\n"),
    run("no arithmetic: this language computes nothing",
        "a: 5 - 1\n").

test_quoting :-
    run("quoted: blanks, comment markers and binders are content",
        "a: \"make %.exe\"\nb: \"not # a comment\"\nc: \"x = y\"\nd: \"yes\"\n"),
    run("unquoted: refused, and shown in the quotes it wants",
        "a: make\nb: strip.pype\nc: [one, two]\nd: 1\n").

test_structure :-
    run("nesting and key-brace",
        "outer {\n    inner: { deep: 1 }\n    braced { x: 2 }\n}\n"),
    run("lists",
        "commas:   [one, two, three]\nnewlines: [\n    1\n    2\n]\nobjects:  [ { a: 1 }, { a: 2 } ]\nempty:    []\n"),
    run("1000 nested objects and lists, 1000 brackets",
        "given {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\ngiven {\nl: [\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n}\ngiven {\nm: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n1\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n]\n}\ne: !{ ((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((1)))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))) }\nf: !{ ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------1 }\n"),
    run("a fault 1000 levels deep: one fault, the rest read",
        "given {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\nx: yes\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\nafter: 1\n"),
    run("a byte order mark before the text",
        "﻿bom: 1\n").

test_oneline :-
    run("two entries, one line, no comma",
        "caps { timeout_sec: 30, network: false }\n"),
    run("a quoted value with blanks, beside a following key",
        "a { build: \"make %.exe\", timeout_sec: 5 }\n"),
    run("three entries, one line",
        "x { a: 1, b: \"two\", c: { d: 3 } }\n").

test_comments :-
    run("comments",
        "# whole line\na: 1   # trailing\n// slashes too\nb: 2   // trailing slashes\nc: bare value # comment cut\n").

test_refused :-
    run("refused, each by name",
        "include \"other.conf\"\n\"include\": \"a.conf\"\na: ${outside.value}\nb += appended\nd: survives\n").

test_triple :-
    run("several lines: indentation and blank ends go",
        "doc: \"\"\"\n    First line.\n\n      indented more\n    last line\n    \"\"\"\nafter: 1\n"),
    run("on one line; beside another entry; in a list",
        "a: \"\"\"one line\"\"\", b: 2\nc: [\"\"\"x\"\"\", \"y\"]\n"),
    run("as written: a quote, a backslash-n, a comment marker",
        "a: \"\"\"says \"no\" \\n # not a comment\"\"\"\n"),
    run("never closed: a fault, at its beginning",
        "a: 1\nb: \"\"\"open\nc: 2\n").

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

test_positions :-
    Text = "hwut {\n    title: \"T\"\n}",
    run("plain: as its own file", Text),
    run("offset: same text, region begins at line 40, 3 columns stripped", Text, 39, 3).

test_range :-
    run("decimal: the ends of 64-bit signed, and one beyond each",
        "a: 9223372036854775807\nb: -9223372036854775808\nc: - 9223372036854775808\nd: 9223372036854775808\ne: -9223372036854775809\n"),
    run("hexadecimal, binary, octal: a 64-bit pattern, two's complement",
        "a: 0xFFFF_FFFF_FFFF_FFFF\nb: 0x8000_0000_0000_0000\nc: 0x7FFF_FFFF_FFFF_FFFF\nd: - 0xFFFF_FFFF_FFFF_FFFF\ne: 0b1111111111111111111111111111111111111111111111111111111111111111\nf: 0o1777777777777777777777\ng: 0x1_0000_0000_0000_0000\nh: 0o2000000000000000000000\ni: -0x8000_0000_0000_0000\n"),
    run("float: beyond a double is a fault, never inf",
        "a: 1.7976931348623157e308\nb: 1e999\nc: -1e999\nd: 1e-999\n"),
    banner("the unsigned reading"),
    hwucon_lines("a: -1\nb: 0x8000_0000_0000_0000\nc: 42\nd: 0\ne: 9223372036854775807\nf: 1.5\ng: true\nh: \"7\"\n", 0, 0, Lines),
    hwucon_parse(Lines, "f.hocon", object_node(_, Entries), _),
    forall(member(entry(K, _, scalar_node(V, _)), Entries),
           (   py_repr(V, R),
               ( hwucon_as_unsigned64(V, U) -> format("    ~w  ~w -> ~d~n", [K, R, U])
               ; format("    ~w  ~w -> None~n", [K, R]) )
           )).

test_escapes :-
    run("the four escapes",
        "a: \"tab\\there\"\nb: \"line\\nbreak\"\nc: \"say \\\"so\\\"\"\nd: \"back\\\\slash\"\ne: \"C:\\\\temp\"\n"),
    run("no escape: a fault at the backslash, the string refused",
        "a: \"C:\\data\"\nb: \"x\\qy\"\nc: \"\\u00e9\"\nd: \"two \\a and \\b\"\ne: \"survives\"\n"),
    run("in a key",
        "\"a\\qb\": 1\nc: 2\n").

test_operators :-
    run("operator signs are no key",
        "a: 5 - 1\nb: 5 - = 1\nc: 2 * 3\n+: 1\n--: 1\nd: 4\n"),
    run("a delimiter where a key stands",
        ": 1\n= 2\ne: 5\n"),
    run("a key may hold such signs among others",
        "a-b: 1\n\"x+\": 2\n\"-\": 3\n").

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

fuzz_seed(["\"@hwut\" {\n    title:    \"T\"\n    choices:  [\"a\", \"b\"]\n    tolerance { eq_pattern: [\"x.*\"] }\n    n:        -1.5e3\n    f:        true\n}\n",
           "hwut {\n    target     { clean: \"./c.sh\" }\n    dependency { \"a.py\": [\"b.py one\"] }\n    ignore:     [\"x\"]   // comment\n    # comment\n}\n"]).

%  WHAT A TYPO IS MADE OF: the characters HWUCON gives meaning to, a few that
%  it refuses by name, and some ordinary ones.
fuzz_alphabet(A) :-
    string_chars("{}[]\",=:#/\\$ \n\t-+.eE0a", Cs),
    maplist([C, S]>>string_chars(S, [C]), Cs, Singles),
    append(Singles, ["\"\"\"", "${", "//", "+="], A).

fuzz_input_n(3000).
fuzz_bound_s(0.5).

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

test_fuzz :-
    fuzz_seed(Seeds), fuzz_alphabet(Alphabet), fuzz_input_n(N), fuzz_bound_s(Bound),
    dr_stream_new(4711, S0),
    fuzz(N, Seeds, Alphabet, Bound, t(0, 0, 0, 0), t(C, F, H, X), [], Examples, S0, _),
    format(string(L), "~d mutated headers", [N]), banner(L),
    forall(member(K-V, ["clean"-C, "with faults"-F, "hang"-H, "exception"-X]),
           ( py_ljust(K, 12, KT), format("    ~w ~d~n", [KT, V]) )),
    forall(member(K-Text, Examples),
           ( upcase_atom(K, U), format("FIRST ~w:~n~w~n", [U, Text]) )).

test_ownkeys :-
    run("named below; no entry of the object",
        "given {\n    root: \"/opt/rig\"\n    base: 0x4000_0000\n    log:  $\"{root}/log\"\n}\ntitle: $\"{root} probe\"\nhsync: !{ {base} + 0x10 }\ncaps { deep: $\"{log}/deep\" }\n"),
    run("an entry of the object stands before its given key",
        "given { x: \"given\" }\nx: \"entry\"\ny: $\"{x}\"\n"),
    run("seen from inside the object only; stated above only",
        "a: $\"{later}\"\ngiven { later: \"now\" }\ninner { given { own: \"mine\" } }\nb: $\"{own}\"\n"),
    run("no braces: a fault; a second block describes further keys",
        "given: 5\ngiven { a: \"1\" }\ngiven { b: \"2\" }\nc: $\"{a}\"\nd: $\"{b}\"\n").

test_named :-
    run("in quotes: template, text of several lines, expression",
        "\"shop.sh report\": \"red\"\n\"base addr\": 0x20\nbase: 0x10\na: $\"{\"shop.sh report\"} failed\"\nb: !{ {\"base addr\"} + {base} }\nc: $\"\"\"\n    {\"shop.sh report\"} twice\n    \"\"\"\n"),
    run("a key is its text however written; an escape in the name",
        "root: \"/opt\"\n\"say \\\"hi\\\"\": \"hello\"\na: $\"{\"root\"}/x\"\nb: $\"{\"say \\\"hi\\\"\"} there\"\n"),
    run("by path",
        "caps.log: \"/var\"\ncaps.deep.n: 3\n\"caps.log\": \"one key\"\na: $\"{caps.log}/x\"\nb: !{ {caps.deep.n} * 2 }\nc: $\"{\"caps.log\"}\"\n"),
    run("faults",
        "k: \"v\"\nn: 3\na: $\"{\"nope\"}\"\nb: $\"{\"n\"}\"\nc: $\"{\"k\" }\"\nd: $\"{\"\"}\"\ne: $\"{\"a\\qb\"}\"\nf: $\"{k.x}\"\ng: $\"{k..x}\"\nh: !{ {\"k\"} + 1 }\ni: $\"{\"k}\"\nj: !{ {\"k} + 1 }\n").

test_blanks :-
    run("a no-break space, in a key and in a value",
        "k\xA0\: 1\nk\xA0\2: 2\n\xA0\k3: 3\ncaps\xA0\{\n    log: 1\n}\nv1:\xA0\1\nv2: 2\xA0\\nv3: tr\xA0\ue\nv4: [1,\xA0\2 ]\nok: 3\n"),
    run("the first and the last character of every range of the list",
        "k1\x1\: 1\nk2\x8\: 1\nk3\xB\: 1\nk4\xC\: 1\nk5\xE\: 1\nk6\x1C\: 1\nk7\x1F\: 1\nk8\x7F\: 1\nk9\x9F\: 1\nk10\xAD\: 1\nk11\x61C\: 1\nk12\x1680\: 1\nk13\x2000\: 1\nk14\x200B\: 1\nk15\x200E\: 1\nk16\x200F\: 1\nk17\x2028\: 1\nk18\x202F\: 1\nk19\x205F\: 1\nk20\x2060\: 1\nk21\x2066\: 1\nk22\x2069\: 1\nk23\x3000\: 1\nk24\xFEFF\: 1\nok: 3\n"),
    run("their neighbours: a blank, and letters of a key",
        "k1\x9\: 1\nk2\xA1\: 1\nk3\xAC\: 1\nk4\xAE\: 1\nk5\x200C\: 1\nk6\x200D\: 1\nk7\x2010\: 1\nk8\x2027\: 1\nk9\x2030\: 1\nk10\x205E\: 1\nk11\x3001\: 1\n"),
    run("no line end but LF, CR LF and CR",
        "a: 1\xB\\nb: 1\xC\\nc: 1\x85\\nd: 1\x2028\\ne: 1\x2029\\nf: 1\ng: x\n"),
    run("quotes and comments keep it",
        "# a\xA0\comment\n\"k\xA0\\": 1    #\xA0\and one behind a value\ngiven { \"n\xA0\\": \"v\", s: \"in\xA0\side\" }\nt: $\"{\"n\xA0\\"}\"    //\xA0\and another\n"),
    run("a name in braces is written as a key is",
        "given { n: 1, s: \"x\", l: [1] }\na: !{ {n\xA0\} + 1 }\nb: !{ 1 +\xA0\1 }\nc: $\"y{\xA0\s}\"\nd: ~[ {l\xA0\} ]\nok: 3\n"),
    run("variants",
        "variants\xA0\[ @OS [ LINUX,\xA0\BSD ] ]\na: 1\n@\xA0\OS.LINUX { a: 2 }\n@OS.BSD\xA0\: @OS.LINUX { a: 3 }\n"),
    run("a column counts characters, not bytes",
        "\"\xFC\ \x20AC\ \x1F600\\": 1, z: 1\nb { \"\xFC\ \x20AC\ \x1F600\\": 1 } c\nd: $\"\xFC\ \x20AC\ \x1F600\ {nowhere}\"\ne: !{ {\"\xFC\ \x20AC\ \x1F600\\"} }\nf: [{ \"\xFC\ \x20AC\ \x1F600\\": 1 }, \"\xFC\ \x20AC\ \x1F600\\", x]\nk\xFC\ \x20AC\ \x1F600\\xA0\: 1\n").

test_binding :-
    run("':' binds, a brace binds; '=' and '+=' are refused",
        "a: 1\nb = 2\nc { x: 1 }\nd: { y: 2 }\nf += 1\n"),
    run("',' and the line's end separate, a blank never does",
        "a: 1, b: 2\nc: 3  d: 4\ne { x: 1 } f: 2\nl: [1, 2\n    3]\nm: [1 2]\nn: true # comment\no: 1 // comment\n"),
    run("the retired words, a binder without value",
        "a: yes\nb: no\nc: nil\nd: none\ne: nihil\nf: null\ng: [null, true, false]\nh:\ni: # comment\nj { k: }\n"),
    run("a bare key: blanks inside belong to it; '+' wants quotes",
        "a b c: \"abc\"\nobjective-c: 1\nc++: 2\n\"c++\": 3\nk: $\"{a b c}!\"\n").

test_paths :-
    run("a dot parts a path; a key in quotes is one key",
        "caps.timeout_sec: 30\ncaps.log: \"/var\"\n\"delivery.json\": 1\na.b.c: true\n"),
    run("further members: by a path, by a second brace, mixed",
        "caps { deep.x: 1 }\ncaps.deep.y: 2\ncaps { log: \"/var\" }\ncaps { deep { z: 3 } }\n"),
    run("a member stands once",
        "a: 12\na: 13\nb.x: 1\nb.x: 2\nb { x: 3 }\nb: 4\n"),
    run("what stands above is seen from a later brace of the object",
        "a { q: \"Q\" }\na { y: $\"{q}\" }\nb.r: \"R\"\nb.s: $\"{r}\"\n"),
    run("given: a second block and a path describe further keys",
        "given { r: \"R\" }\ngiven { s: \"S\" }\ngiven.t: \"T\"\nu: $\"{r}{s}{t}\"\n"),
    run("faults: no object there, a name missing, three quotes, empty",
        "a: 12\na.z: 1\nc..d: 1\n.e: 1\nf.: 1\n\"\"\"k\"\"\": 1\n\"\": 2\nok: 3\n").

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

%   List and variant relations, read for no variant and each one.
test_relations :-
    relation_text(Text),
    forall(member(Names, [[], ["OS.WINDOWS"], ["OS.BSD"], ["OS.LINUX"], ["OS.MACOS"]]), run_for("read for ", Text, Names)).

%   The faults of relations, the same for every reading.
test_relation_faults :-
    relation_fault_text(Text),
    forall(member(Names, [[], ["OS.LINUX"], ["OS.WINDOWS"], ["OS.SOLARIS"]]), run_for("faults, read for ", Text, Names)).


main :-
    hwut_runner_run("HWUCON parser: annotated tree;",
                    [ scalars-test_scalars,
                      numbers-test_numbers,
                      quoting-test_quoting,
                      structure-test_structure,
                      oneline-test_oneline,
                      comments-test_comments,
                      refused-test_refused,
                      triple-test_triple,
                      unclosed-test_unclosed,
                      fuzz-test_fuzz,
                      faults-test_faults,
                      positions-test_positions,
                      range-test_range,
                      escapes-test_escapes,
                      operators-test_operators,
                      template-test_template,
                      'own-keys'-test_ownkeys,
                      named-test_named,
                      binding-test_binding,
                      blanks-test_blanks,
                      paths-test_paths,
                      variants-test_variants,
                      'variant-faults'-test_variant_faults,
                      'symbol-tables'-test_symbol_tables,
                      relations-test_relations,
                      'relation-faults'-test_relation_faults,
                      derived-test_derived ],
                    []).
