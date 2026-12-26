%% @hwut {
%%     title:      "HWUCON parser: access"
%%     choices {
%%         positions { requirements: ["test_writing_support.erlang.hwucon_access"] }
%%         symbol-tables     { requirements: ["test_writing_support.erlang.hwucon_access"] }
%%     }
%%     interactive: true
%% }
%%
%% SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
%%_____________________________________________________________________________
%%
%% PURPOSE: The Erlang port of 'python/TEST/test-access.py', choice for
%%          choice, held against its GOOD files by '.link'.
%%_____________________________________________________________________________
-mode(compile).
-include("../hwut_boot.hrl").
-include("../hwucon.hrl").

-define(Q, "\"\"\"").

main(Argv) ->
    hwut_boot(),
    hwut_runner:run(Argv, "HWUCON parser: access;",
                    #{"positions" => fun test_positions/0,
                      "symbol-tables"   => fun test_symbol_tables/0}).

shared_text() ->
    "variants [ @OS [ WINDOWS, LINUX ] ]\n"
    "given { root: \"/opt/rig\"\n"
    "        base: 0x4000_0000\n"
    "        @OS.WINDOWS { root: \"C:/rig\" } }\n"
    "title: \"shared\"\n".

using_text() ->
    "log:   $\"{root}/log\"\n"
    "hsync: !{ {base} + 0x10 }\n"
    "run:   $\"{test} {choice}\"\n"
    "given { base: 7 }\n"
    "own:   !{ {base} }\n"
    "shell: \"sh\"\n"
    "@OS.WINDOWS { shell: \"pwsh\" }\n"
    "lost:  $\"{nowhere}\"\n".

%% RETURN: string, the names, ', ' between them; 'None' where there are none.
joined([], None) -> None;
joined(Names, _) -> lists:join(", ", Names).

run_for(Label, Text, Names, Given) ->
    banner([Label, joined(Names, "no variant")]),
    case hwucon:parse(lines(Text), "f.hocon", #{variants => Names, given => Given}) of
        {refused, Message} -> io:format("ValueError: ~ts~n", [Message]), [];
        {Document, Faults, #{triggered := Triggered}} ->
            show(Document),
            [io:format("FAULT ~ts~n", [hwucon:fault_text(F)]) || F <- Faults],
            Triggered
    end.

%% RETURN: ok; a text's givens extracted and handed to another parse.
test_symbol_tables() ->
    run("the shared text", shared_text()),
    [begin
         {Shared, _, _} = hwucon:parse(lines(shared_text()), "shared.conf", #{variants => Names}),
         Table = hwucon:givens(Shared),
         banner(["its givens, read for ", joined(Names, "no variant")]),
         show(Table),
         io:format("variants declared: ~ts~n", [joined(Table#hwucon_object.variants, "none")]),
         run_for("handed in, with {test, choice}, read for ", using_text(), Names,
                 [Table, hwucon:symbol_table([{"test", <<"test-a.py">>}, {"choice", <<"fast">>}])])
     end || Names <- [[], ["OS.WINDOWS"]]],
    run("nothing handed in", using_text()),
    {Document, _} = hwucon:parse(lines("a: 1\n"), "f.hocon"),
    banner("a text without givens"),
    io:format("~ts~n", [case hwucon:givens(Document) of none -> "None"; _ -> "a table" end]).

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

%% RETURN: ok; offsets carried: the same text at its place in a larger file.
test_positions() ->
    Text = "hwut {\n    title: \"T\"\n}",
    run("plain: as its own file", Text),
    run("offset: same text, region begins at line 40, 3 columns stripped", Text, 39, 3).

