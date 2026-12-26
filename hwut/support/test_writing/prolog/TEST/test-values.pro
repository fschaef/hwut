% @hwut {
%     title:      "HWUCON parser: values"
%     choices {
%         escapes   { requirements: ["test_writing_support.prolog.hwucon_values"] }
%         operators { requirements: ["test_writing_support.prolog.hwucon_values"] }
%         range     { requirements: ["test_writing_support.prolog.hwucon_values"] }
%         numbers   { requirements: ["test_writing_support.prolog.hwucon_values"] }
%         quoting   { requirements: ["test_writing_support.prolog.hwucon_values"] }
%         scalars   { requirements: ["test_writing_support.prolog.hwucon_values"] }
%         triple    { requirements: ["test_writing_support.prolog.hwucon_values"] }
%     }
%     interactive: true
% }
%
% SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
%______________________________________________________________________________
%
% PURPOSE: The Prolog port of 'python/TEST/test-values.py', choice for choice,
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

test_triple :-
    run("several lines: indentation and blank ends go",
        "doc: \"\"\"\n    First line.\n\n      indented more\n    last line\n    \"\"\"\nafter: 1\n"),
    run("on one line; beside another entry; in a list",
        "a: \"\"\"one line\"\"\", b: 2\nc: [\"\"\"x\"\"\", \"y\"]\n"),
    run("as written: a quote, a backslash-n, a comment marker",
        "a: \"\"\"says \"no\" \\n # not a comment\"\"\"\n"),
    run("never closed: a fault, at its beginning",
        "a: 1\nb: \"\"\"open\nc: 2\n").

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

main :-
    hwut_runner_run("HWUCON parser: values;",
                    [ scalars-test_scalars,
                      numbers-test_numbers,
                      quoting-test_quoting,
                      triple-test_triple,
                      range-test_range,
                      escapes-test_escapes,
                      operators-test_operators ],
                    []).
