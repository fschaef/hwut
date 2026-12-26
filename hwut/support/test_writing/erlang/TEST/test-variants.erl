%% @hwut {
%%     title:      "HWUCON parser: variants"
%%     choices {
%%         "variants"        { requirements: ["test_writing_support.erlang.hwucon_variants"] }
%%         variant-faults    { requirements: ["test_writing_support.erlang.hwucon_variants"] }
%%     }
%%     interactive: true
%% }
%%
%% SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
%%_____________________________________________________________________________
%%
%% PURPOSE: The Erlang port of 'python/TEST/test-variants.py', choice for
%%          choice, held against its GOOD files by '.link'.
%%_____________________________________________________________________________
-mode(compile).
-include("../hwut_boot.hrl").
-include("../hwucon.hrl").

-define(Q, "\"\"\"").

main(Argv) ->
    hwut_boot(),
    hwut_runner:run(Argv, "HWUCON parser: variants;",
                    #{"variants"        => fun test_variants/0,
                      "variant-faults"  => fun test_variant_faults/0}).

variant_text() ->
    "variants [\n"
    "    @OS        [ WINDOWS [ 10 [ SERVER, DESKTOP ], 11 [ SERVER, DESKTOP ] ],\n"
    "                 LINUX, MACOS, BSD, QNX ]\n"
    "    @TRANSPORT [ TCP, UDP, CAN, MOST ]\n"
    "]\n"
    "# general first, the sections of an object at its end\n"
    "env { PYTHON:  \"python3\"\n"
    "      path:    [\"adm/tools\"]\n"
    "      command: $\"{PYTHON} -m hwut\"\n"
    "      @OS.WINDOWS { PYTHON: \"python\"\n"
    "                    @OS.WINDOWS.10 { @OS.WINDOWS.10.SERVER  { PYTHON: \"py -3.9\" }\n"
    "                                     @OS.WINDOWS.10.DESKTOP { PYTHON: \"py\" } } }\n"
    "      @OS.LINUX   { path: [\"/usr/local/bin\"] } }\n"
    "# an object in a section adapts the members it names, no more\n"
    "greeting { x: \"Hi\", y: \"world\" }\n"
    "@OS.WINDOWS { greeting { x: \"Hallo\" } }\n"
    "line: $\"{greeting.x} {greeting.y}\"\n"
    "# a section above the key it overrides\n"
    "@OS.BSD { tmp: \"/var/tmp\" }\n"
    "tmp: \"/tmp\"\n"
    "log: $\"{tmp}/hwut.log\"\n"
    "link { port: 5000, retries: 0\n"
    "       @OS.BSD { @TRANSPORT.TCP { port: 7000 }\n"
    "                 @TRANSPORT.UDP { port: 7001, retries: 3 } } }\n"
    "# an object in a list; a given block\n"
    "step: [ { run: \"make\", @OS.WINDOWS { run: \"nmake\" } }, { run: \"test\" } ]\n"
    "given { root: \"/opt\"\n"
    "        @OS.WINDOWS { root: \"C:/hwut\" } }\n"
    "bin: $\"{root}/bin\"\n".

variant_fault_text() ->
    "variants [ @OS [ WINDOWS [ 10, 11 ], LINUX ], @TRANSPORT [ TCP, UDP ] ]\n"
    "a: 1\n"
    "@OS.WINDOWS.12 { a: 2 }\n"
    "@WINDOWS { a: 2 }\n"
    "@OS.WINDOWS a: 2\n"
    "b { x: 0, @TRANSPORT.TCP { x: 1 }\n"
    "          @OS.WINDOWS    { x: 2 } }\n"
    "c { x: 0, @OS.LINUX { x: 1 }\n"
    "          @OS.LINUX { x: 2 } }\n"
    "d { x: 0, @OS.LINUX { @OS.WINDOWS.10 { x: 1 } } }\n"
    "e { b { c: 0 }, @OS.WINDOWS { b.c: 1 }\n"
    "                @OS.LINUX { given { p: 1 } } }\n"
    "# a variant adapts what stands: no new key, an object as an object\n"
    "g { x: 1, h { y: 2 } }\n"
    "@OS.LINUX { g { z: 3, x { q: 1 }, h: 5, h2 { y: 4 } } }\n"
    "variants [ @X [ Y ] ]\n"
    "f { variants [ @X [ Y ] ] }\n"
    "variants: 5\n".

declaration_fault_text() ->
    "variants [ @os [ windows ], OS [ A ], @B, @C [ D, D, @E ] ]\n".

%% RETURN: string, the names, ', ' between them; 'None' where there are none.
joined([], None) -> None;
joined(Names, _) -> lists:join(", ", Names).

%% RETURN: [name], the variants that triggered -- [] where the reading was
%%         refused; 'Text' is read for the variants 'Names' and with the tables
%%         'Given', and printed as 'run' prints it.
run_for(Label, Text, Names) -> run_for(Label, Text, Names, []).
run_for(Label, Text, Names, Given) ->
    banner([Label, joined(Names, "no variant")]),
    case hwucon:parse(lines(Text), "f.hocon", #{variants => Names, given => Given}) of
        {refused, Message} -> io:format("ValueError: ~ts~n", [Message]), [];
        {Document, Faults, #{triggered := Triggered}} ->
            show(Document),
            [io:format("FAULT ~ts~n", [hwucon:fault_text(F)]) || F <- Faults],
            Triggered
    end.

%% RETURN: ok; one text read for no variant and three sets.
test_variants() ->
    [io:format("triggered: ~ts~n", [joined(run_for("read for ", variant_text(), Names), "none")])
     || Names <- [[], ["OS.WINDOWS"], ["OS.WINDOWS", "OS.WINDOWS.10", "OS.WINDOWS.10.SERVER"], ["OS.BSD", "TRANSPORT.UDP"]]],
    ok.

%% RETURN: ok; the faults of sections and declarations, the sets refused.
test_variant_faults() ->
    [run_for("faults, read for ", variant_fault_text(), Names) || Names <- [[], ["OS.LINUX"]]],
    run("faults of a declaration", declaration_fault_text()),
    [run_for("handed in: ", variant_fault_text(), Names)
     || Names <- [["OS.LINUX", "OS.WINDOWS"], ["OS.WINDOWS.12"], ["WINDOWS"]]],
    banner("a text that declares nothing, read for OS.WINDOWS"),
    {Document, Faults, #{triggered := Triggered}} =
        hwucon:parse(lines("a: 1\n"), "f.hocon", #{variants => ["OS.WINDOWS"]}),
    show(Document),
    io:format("faults: ~b; triggered: ~ts~n", [length(Faults), joined(Triggered, "none")]).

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
