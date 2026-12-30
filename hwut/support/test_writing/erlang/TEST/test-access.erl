%% @hwut {
%%     title:      "HWUCON parser: access"
%%     choices {
%%         positions { requirements: ["test_writing_support.erlang.hwucon_access"] }
%%         sources   { requirements: ["test_writing_support.erlang.hwucon_access"] }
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
                      "symbol-tables"   => fun test_symbol_tables/0,
                      "sources"         => fun test_sources/0}).

source_text() ->
    "name: \"probe\"\n"
    "city: \"K\x{f6}ln \x{1F600}\"\n"
    "port = 7\n"
    "last: [1, 2]\n".

%% RETURN: string, a file's name no other run of the page uses.
scratch() -> filename:join(os:getenv("TMPDIR", "/tmp"), "hwucon-sources-" ++ os:getpid() ++ ".tmp").

%% RETURN: binary, what reading 'Source' gives -- the tree and the faults, as
%%         'run' prints them: what this process prints is gathered in a file.
shown(Source) ->
    File = scratch() ++ ".out",
    {ok, Out} = file:open(File, [write, {encoding, utf8}]),
    Leader = group_leader(),
    group_leader(Out, self()),
    {Document, Faults} = hwucon:parse(Source, "f.hocon"),
    show(Document),
    [io:format("FAULT ~ts~n", [hwucon:fault_text(F)]) || F <- Faults],
    group_leader(Leader, self()),
    ok = file:close(Out),
    {ok, Answer} = file:read_file(File),
    ok = file:delete(File),
    Answer.

%% RETURN: binary, 'Text' as UTF-16 of the byte order 'Order', behind its mark.
utf16(Text, Order) -> unicode:characters_to_binary([16#FEFF | Text], unicode, {utf16, Order}).

%% RETURN: ok; one text in eighteen forms reads alike, and bytes that are no
%%         text are one fault. "A string" is a list of characters, "UTF-8" a
%%         binary; the stream is a file the page writes.
test_sources() ->
    banner("the text, lines ended by LF, a string"),
    First = shown(source_text()),
    io:format("~ts", [First]),
    banner("the same text in every form"),
    [begin
         Text  = lists:flatten(string:replace(source_text(), "\n", End, all)),
         Bytes = unicode:characters_to_binary(Text),
         ok = file:write_file(scratch(), Bytes),
         {ok, Stream} = file:open(scratch(), [read, binary]),
         FormList = [{"a string", Text}, {"UTF-8", Bytes}, {"UTF-8 with mark", <<16#EF, 16#BB, 16#BF, Bytes/binary>>},
                     {"UTF-16 LE", utf16(Text, little)}, {"UTF-16 BE", utf16(Text, big)}, {"a stream", Stream}],
         [io:format("~-6s ~-16s ~ts~n", [EndName, FormName,
                                         case shown(Source) of First -> "as the first"; Answer -> ["DIFFERS:\n", Answer] end])
          || {FormName, Source} <- FormList],
         ok = file:close(Stream),
         ok = file:delete(scratch())
     end || {EndName, End} <- [{"LF", "\n"}, {"CR LF", "\r\n"}, {"CR", "\r"}]],
    banner("bytes that are no text"),
    [begin
         {Document, Faults} = hwucon:parse(Data, "f.hocon"),
         [io:format("FAULT ~ts~n", [hwucon:fault_text(F)]) || F <- Faults],
         io:format("entries: ~b~n", [length(Document#hwucon_object.entry_list)])
     end || Data <- [<<"a: 1\nb: \"", 16#FF, "\"\n">>, <<(utf16("a: 1\nb", little))/binary, 16#00, 16#D8, $c, 0>>]],
    ok.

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
    case hwucon:parse(Text, "f.hocon", #{variants => Names, given => Given}) of
        {Document, Faults, #{triggered := Triggered}} ->
            show(Document),
            [io:format("FAULT ~ts~n", [hwucon:fault_text(F)]) || F <- Faults],
            Triggered
    end.

%% RETURN: ok; a text's givens extracted and handed to another parse.
test_symbol_tables() ->
    run("the shared text", shared_text()),
    [begin
         {Shared, _, _} = hwucon:parse(shared_text(), "shared.conf", #{variants => Names}),
         Table = hwucon:givens(Shared),
         banner(["its givens, read for ", joined(Names, "no variant")]),
         show(Table),
         io:format("variants declared: ~ts~n", [joined(Table#hwucon_object.variants, "none")]),
         run_for("handed in, with {test, choice}, read for ", using_text(), Names,
                 [Table, hwucon:symbol_table([{"test", <<"test-a.py">>}, {"choice", <<"fast">>}])])
     end || Names <- [[], ["OS.WINDOWS"]]],
    run("nothing handed in", using_text()),
    {Document, _} = hwucon:parse("a: 1\n", "f.hocon"),
    banner("a text without givens"),
    io:format("~ts~n", [case hwucon:givens(Document) of none -> "None"; _ -> "a table" end]).

%% RETURN: ok; the section heading is printed.
banner(Label) -> io:format("~n--- ~ts ---~n", [Label]).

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
run(Label, Text) ->
    banner(Label),
    {Document, Faults} = hwucon:parse(Text, "f.hocon"),
    show(Document),
    [io:format("FAULT ~ts~n", [hwucon:fault_text(F)]) || F <- Faults],
    ok.

%% RETURN: ok; offsets carried: the same text at its place in a larger file.
test_positions() ->
    Text = "hwut {\n    title: \"T\"\n}",
    run("plain: as its own file", Text).

