%% @hwut {
%%     title:      "HWUCON parser: values"
%%     choices {
%%         escapes   { requirements: ["test_writing_support.erlang.hwucon_values"] }
%%         operators { requirements: ["test_writing_support.erlang.hwucon_values"] }
%%         range     { requirements: ["test_writing_support.erlang.hwucon_values"] }
%%         numbers   { requirements: ["test_writing_support.erlang.hwucon_values"] }
%%         quoting   { requirements: ["test_writing_support.erlang.hwucon_values"] }
%%         scalars   { requirements: ["test_writing_support.erlang.hwucon_values"] }
%%         triple    { requirements: ["test_writing_support.erlang.hwucon_values"] }
%%     }
%%     interactive: true
%% }
%%
%% SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
%%_____________________________________________________________________________
%%
%% PURPOSE: The Erlang port of 'python/TEST/test-values.py', choice for
%%          choice, held against its GOOD files by '.link'.
%%_____________________________________________________________________________
-mode(compile).
-include("../hwut_boot.hrl").
-include("../hwucon.hrl").

-define(Q, "\"\"\"").

main(Argv) ->
    hwut_boot(),
    hwut_runner:run(Argv, "HWUCON parser: values;",
                    #{"scalars"   => fun test_scalars/0,
                      "numbers"   => fun test_numbers/0,
                      "quoting"   => fun test_quoting/0,
                      "triple"    => fun test_triple/0,
                      "range"     => fun test_range/0,
                      "escapes"   => fun test_escapes/0,
                      "operators" => fun test_operators/0}).

test_range() ->
    run("decimal: the ends of 64-bit signed, and one beyond each",
        "a: 9223372036854775807\n"
        "b: -9223372036854775808\n"
        "c: - 9223372036854775808\n"
        "d: 9223372036854775808\n"
        "e: -9223372036854775809\n"),
    run("hexadecimal, binary, octal: a 64-bit pattern, two's complement",
        "a: 0xFFFF_FFFF_FFFF_FFFF\n"
        "b: 0x8000_0000_0000_0000\n"
        "c: 0x7FFF_FFFF_FFFF_FFFF\n"
        "d: - 0xFFFF_FFFF_FFFF_FFFF\n"
        "e: 0b1111111111111111111111111111111111111111111111111111111111111111\n"
        "f: 0o1777777777777777777777\n"
        "g: 0x1_0000_0000_0000_0000\n"
        "h: 0o2000000000000000000000\n"
        "i: -0x8000_0000_0000_0000\n"),
    run("float: beyond a double is a fault, never inf",
        "a: 1.7976931348623157e308\n"
        "b: 1e999\n"
        "c: -1e999\n"
        "d: 1e-999\n"),
    banner("the unsigned reading"),
    {Document, _} = hwucon:parse(lines("a: -1\n"
                                       "b: 0x8000_0000_0000_0000\n"
                                       "c: 42\n"
                                       "d: 0\n"
                                       "e: 9223372036854775807\n"
                                       "f: 1.5\n"
                                       "g: true\n"
                                       "h: \"7\"\n"), "f.hocon"),
    [io:format("    ~ts  ~ts -> ~ts~n",
               [K, pytext:repr(V), case hwucon:as_unsigned64(V) of none -> "None"; U -> integer_to_list(U) end])
     || #hwucon_entry{key = K, node = #hwucon_scalar{value = V}} <- Document#hwucon_object.entry_list],
    ok.

test_escapes() ->
    run("the four escapes",
        "a: \"tab\\there\"\n"
        "b: \"line\\nbreak\"\n"
        "c: \"say \\\"so\\\"\"\n"
        "d: \"back\\\\slash\"\n"
        "e: \"C:\\\\temp\"\n"),
    run("no escape: a fault at the backslash, the string refused",
        "a: \"C:\\data\"\n"
        "b: \"x\\qy\"\n"
        "c: \"\\u00e9\"\n"
        "d: \"two \\a and \\b\"\n"
        "e: \"survives\"\n"),
    run("in a key",
        "\"a\\qb\": 1\n"
        "c: 2\n").

test_operators() ->
    run("operator signs are no key",
        "a: 5 - 1\n"
        "b: 5 - = 1\n"
        "c: 2 * 3\n"
        "+: 1\n"
        "--: 1\n"
        "d: 4\n"),
    run("a delimiter where a key stands",
        ": 1\n"
        "= 2\n"
        "e: 5\n"),
    run("a key may hold such signs among others",
        "a-b: 1\n"
        "\"x+\": 2\n"
        "\"-\": 3\n").

%% RETURN: ok; the section heading is printed.
banner(Label) -> io:format("~n--- ~ts ---~n", [Label]).

%% RETURN: [#source_line{}], 'Text' split at its newlines, the offsets
%%         applied uniformly.
lines(Text) -> lines(Text, 0, 0).
lines(Text, LineOffset, ColumnOffset) ->
    Parts = binary:split(unicode:characters_to_binary(Text), <<"\n">>, [global]),
    [#source_line{text = T, line = I + LineOffset, column_offset = ColumnOffset}
     || {I, T} <- lists:zip(lists:seq(1, length(Parts)), Parts)].

%% RETURN: ok; the annotated tree is printed, positions included.
show(Node) -> show(Node, 0).
show(#hwucon_object{position = P, entry_list = Entries}, Indent) ->
    Pad = pad(Indent),
    io:format("~ts{ at ~ts~n", [Pad, hwucon:position_text(P)]),
    [begin
         io:format("~ts  key '~ts' at ~ts ->~n", [Pad, K, hwucon:position_text(KP)]),
         show(N, Indent + 1)
     end || #hwucon_entry{key = K, key_position = KP, node = N} <- Entries],
    io:format("~ts}~n", [Pad]);
show(#hwucon_list{position = P, item_list = Items}, Indent) ->
    Pad = pad(Indent),
    io:format("~ts[ at ~ts~n", [Pad, hwucon:position_text(P)]),
    [show(I, Indent + 1) || I <- Items],
    io:format("~ts]~n", [Pad]);
show(#hwucon_scalar{position = P, value = V}, Indent) ->
    io:format("~ts~ts (~ts) at ~ts~n", [pad(Indent), pytext:repr(V), type_name(V), hwucon:position_text(P)]).

%% RETURN: string, the blanks of one indentation level times 'Indent'.
pad(Indent) -> lists:duplicate(4 * Indent, $\s).

%% RETURN: string, the name of the value's Python type.
type_name(V) when is_boolean(V)                -> "bool";
type_name(none)                                -> "NoneType";
type_name(V) when is_integer(V)                -> "int";
type_name(V) when is_float(V); V == inf; V == '-inf' -> "float";
type_name(V) when is_binary(V)                 -> "str".

%% RETURN: ok; 'Text' is parsed, its tree and faults printed.
run(Label, Text) -> run(Label, Text, 0, 0).
run(Label, Text, LineOffset, ColumnOffset) ->
    banner(Label),
    {Document, Faults} = hwucon:parse(lines(Text, LineOffset, ColumnOffset), "f.hocon"),
    show(Document),
    [io:format("FAULT ~ts~n", [hwucon:fault_text(F)]) || F <- Faults],
    ok.

%% RETURN: ok; every scalar shape.
test_scalars() ->
    run("scalars",
        "a: bare\n"
        "b: \"quoted \\\"x\\\" and \\n\"\n"
        "c: 42\n"
        "d: -3.14\n"
        "e: 1e-6\n"
        "f: true\n"
        "g: no\n"
        "h: make %.exe\n"
        "i: \"colon-bound\"\n"
        "j: null\n"
        "k: nihil\nm: True\nn: NULL\n"
        "l: \n").

%% RETURN: ok; every radix, the helper, and the split sign.
test_numbers() ->
    run("decimal, with sign and exponent",
        "a: 42\n"
        "b: -0.12\n"
        "c: +7e212\n"
        "d: 6.02e23\n"
        "e: .5\n"),
    run("the visual helper enters no value",
        "a: 1_000\n"
        "b: 7_000.5_5\n"),
    run("hexadecimal, binary, octal",
        "a: 0xDEAD_BEEF\n"
        "b: 0b0111_11_01\n"
        "c: 0o3124\n"
        "d: 0XFF\n"
        "e: -0b1010\n"),
    run("roman",
        "a: 0rIV\n"
        "b: 0rMCMLXXXIV\n"
        "c: -0rX\nd: 0rMMMCMXCIX\n"),
    run("a sign standing apart from its digits",
        "a: - 0.12\n"
        "b: + 7\n"
        "c: - 0xFF\n"
        "d: - -1.5e3\n"),
    run("what spells no number is a string, and carries quotes",
        "a: 1.2.3\n"
        "b: 0x\n"
        "c: 0b012\n"
        "d: 1__0\n"
        "e: 0rIIII\n"
        "f: 0rVX\ng: 0rMMMM\n"),
    run("no arithmetic: this language computes nothing",
        "a: 5 - 1\n").

%% RETURN: ok; the quoted string, and the unquoted word.
test_quoting() ->
    run("quoted: blanks, comment markers and binders are content",
        "a: \"make %.exe\"\n"
        "b: \"not # a comment\"\n"
        "c: \"x = y\"\n"
        "d: \"yes\"\n"),
    run("unquoted: refused, and shown in the quotes it wants",
        "a: make\n"
        "b: strip.pype\n"
        "c: [one, two]\n"
        "d: 1\n").

%% RETURN: ok; the text of several lines.
test_triple() ->
    run("several lines: indentation and blank ends go",
        "doc: \"\"\"\n"
        "    First line.\n"
        "\n"
        "      indented more\n"
        "    last line\n"
        "    \"\"\"\n"
        "after: 1\n"),
    run("on one line; beside another entry; in a list",
        "a: \"\"\"one line\"\"\", b: 2\n"
        "c: [\"\"\"x\"\"\", \"y\"]\n"),
    run("as written: a quote, a backslash-n, a comment marker",
        "a: \"\"\"says \"no\" \\n # not a comment\"\"\"\n"),
    run("never closed: a fault, at its beginning",
        "a: 1\n"
        "b: \"\"\"open\n"
        "c: 2\n").
