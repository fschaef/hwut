%% @hwut {
%%     title:      "HWUCON parser: relations"
%%     choices {
%%         own-keys  { requirements: ["test_writing_support.erlang.hwucon_relations"] }
%%         derived   { requirements: ["test_writing_support.erlang.hwucon_relations"] }
%%         template  { requirements: ["test_writing_support.erlang.hwucon_relations"] }
%%         relations         { requirements: ["test_writing_support.erlang.hwucon_relations"] }
%%         relation-faults   { requirements: ["test_writing_support.erlang.hwucon_relations"] }
%%     }
%%     interactive: true
%% }
%%
%% SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
%%_____________________________________________________________________________
%%
%% PURPOSE: The Erlang port of 'python/TEST/test-relations.py', choice for
%%          choice, held against its GOOD files by '.link'.
%%_____________________________________________________________________________
-mode(compile).
-include("../hwut_boot.hrl").
-include("../hwucon.hrl").

-define(Q, "\"\"\"").

main(Argv) ->
    hwut_boot(),
    hwut_runner:run(Argv, "HWUCON parser: relations;",
                    #{"template"  => fun test_template/0,
                      "own-keys"  => fun test_ownkeys/0,
                      "relations"       => fun test_relations/0,
                      "relation-faults" => fun test_relation_faults/0,
                      "derived"   => fun test_derived/0}).

relation_text() ->
    "variants [ @OS [ WINDOWS, LINUX, BSD, MACOS ] ]\n"
    "base:  [\"-Wall\"]\n"
    "extra: [\"-g\", \"-O0\"]\n"
    "all:   ~[ {base}, \"-O2\", {extra} ]\n"
    "none:  ~[]\n"
    "tool {\n"
    "    flags: ~[ {base}, \"-c\" ]\n"
    "    exe:   \"hwut\"\n"
    "    @OS.WINDOWS { flags: ~[ {flags}, \"/utf-8\" ], exe: $\"{exe}.exe\" }\n"
    "    license: \"free\"\n"
    "    shell:   \"sh\"\n"
    "    retries: 1\n"
    "    port:    !{ {retries} * 2 }\n"
    "    @OS.BSD   { shell: \"csh\", retries: 3, port: !{ {port} + 1 } }\n"
    "    @OS.LINUX : @OS.BSD { }\n"
    "    @OS.MACOS : @OS.LINUX { license: \"commercial\" }\n"
    "}\n"
    "env { PATH: \"/bin\" }\n"
    "@OS.WINDOWS { env { PATH: $\"{PATH};C:/rig\" } }\n".

relation_fault_text() ->
    "variants [ @OS [ WINDOWS, LINUX, BSD, MACOS, SOLARIS ], @CPU [ ARM ] ]\n"
    "n: 3\n"
    "a: ~[ {n} ]\n"
    "b: ~[ {nowhere} ]\n"
    "c: ~[ \"x\" \"y\" ]\n"
    "d: ~[ {d} ]\n"
    "t { k: 1\n"
    "    @OS.LINUX : @OS.BSD { k: 2 }\n"
    "    @OS.BSD { k: 3 }\n"
    "    @OS.WINDOWS : @CPU.ARM { k: 4 }\n"
    "    @OS.MACOS : { k: 5 }\n"
    "    @OS.SOLARIS { k: $\"{k}\", j: $\"{j}\" }\n"
    "    j: \"late\" }\n".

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

%% RETURN: ok; list and variant relations, read for no variant and each one.
test_relations() ->
    [run_for("read for ", relation_text(), Names)
     || Names <- [[], ["OS.WINDOWS"], ["OS.BSD"], ["OS.LINUX"], ["OS.MACOS"]]],
    ok.

%% RETURN: ok; the faults of relations, the same for every reading.
test_relation_faults() ->
    [run_for("faults, read for ", relation_fault_text(), Names)
     || Names <- [[], ["OS.LINUX"], ["OS.WINDOWS"], ["OS.SOLARIS"]]],
    ok.

test_ownkeys() ->
    run("named below; no entry of the object",
        "given {\n"
        "    root: \"/opt/rig\"\n"
        "    base: 0x4000_0000\n"
        "    log:  $\"{root}/log\"\n"
        "}\n"
        "title: $\"{root} probe\"\n"
        "hsync: !{ {base} + 0x10 }\n"
        "caps { deep: $\"{log}/deep\" }\n"),
    run("an entry of the object stands before its given key",
        "given { x: \"given\" }\n"
        "x: \"entry\"\n"
        "y: $\"{x}\"\n"),
    run("seen from inside the object only; stated above only",
        "a: $\"{later}\"\n"
        "given { later: \"now\" }\n"
        "inner { given { own: \"mine\" } }\n"
        "b: $\"{own}\"\n"),
    run("no braces: a fault; a second block describes further keys",
        "given: 5\n"
        "given { a: \"1\" }\n"
        "given { b: \"2\" }\n"
        "c: $\"{a}\"\n"
        "d: $\"{b}\"\n").

test_template() ->
    run("names filled in, from the enclosing object outwards",
        "root: \"/opt/gateway\"\n"
        "caps {\n"
        "    log:  $\"{root}/log\"\n"
        "    deep: $\"{log}/deep\"\n"
        "}\n"
        "plain: \"{root} stays as written\"\n"
        "brace: $\"{{root}} and }}\"\n"
        "esc:   $\"\\t{root}\\n\"\n"
        "list:  [$\"{root}/a\", \"{root}\"]\n"),
    run("several lines: laid out first, then filled in",
        "two: \"x\\ny\"\n"
        "doc: $\"\"\"\n"
        "    head {two}\n"
        "      tail {{ok}}\n"
        "    \"\"\"\n"),
    run("faults: each at its place",
        "port: 8080\n"
        "a: $\"{a}\"\n"
        "b: $\"{nowhere}\"\n"
        "c: $\"port {port}\"\n"
        "d: $\"lone } brace\"\n"
        "e: $\"{ root }\"\n"
        "f: $\"{open\"\n"
        "g: $\"{}\"\n"
        "h: $\"{-}\"\n"
        "$\"k\": 1\n"
        "later: \"L\"\n"
        "i: $\"{caps}\"\n"
        "caps { x: 1 }\n"
        "j: $\"{caps}\"\n").

test_derived() ->
    run("computed from keys above",
        "vga_base:  0x4000_1000\n"
        "adr_hsync: !{ {vga_base} + 0x10 }\n"
        "adr_vsync: !{ {vga_base} + 0x14 }\n"
        "stride:    !{ {vga_base} + 4 * (2 + 1) }\n"
        "seconds:   !{ 5 * 60 * 60 }\n"
        "negative:  !{ -(1 + 2) * - 0rIII }\n"
        "pattern:   !{ 0xFFFF_FFFF_FFFF_FFFF + 2 }\n"
        "list:      [!{ 1 + 1 }, !{ {adr_vsync} - {adr_hsync} }]\n"),
    run("over several lines: a line end is a blank",
        "base: 0x4000_0000\n"
        "adr:  !{\n"
        "          {base}\n"
        "        + 4 * ( 2\n"
        "              + 1 ) }\n"
        "next: !{ {\"adr\"} + 1 }, last: 1\n"),
    run("the ends of 64-bit signed: reached, and left",
        "max:  9223372036854775807\n"
        "a: !{ {max} }\n"
        "b: !{ {max} + 1 }\n"
        "c: !{ - {max} - 1 }\n"
        "d: !{ - {max} - 2 }\n"
        "e: !{ {max} * 2 }\n"
        "f: !{ - 0x8000_0000_0000_0000 }\n"),
    run("faults: each at its place",
        "text: \"x\"\n"
        "flag: true\n"
        "a: !{ 10 / 2 }\n"
        "b: !{ 1.5 + 1 }\n"
        "c: !{ {text} + 1 }\n"
        "d: !{ {flag} + 1 }\n"
        "e: !{ {nowhere} }\n"
        "f: !{}\n"
        "g: !{ 1 + }\n"
        "h: !{ (1 + 2 }\n"
        "i: !{ 1 2 }\n"
        "j: !{ 0x }\n"
        "k: !\"1 + 1\"\n"
        "l: !{ 1 + 1\n"
        "l: 1\n").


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
