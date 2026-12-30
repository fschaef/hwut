%% @hwut {
%%     title:      "HWUCON parser: structure"
%%     choices {
%%         comments  { requirements: ["test_writing_support.erlang.hwucon_structure"] }
%%         named     { requirements: ["test_writing_support.erlang.hwucon_structure"] }
%%         binding   { requirements: ["test_writing_support.erlang.hwucon_structure"] }
%%         blanks    { requirements: ["test_writing_support.erlang.hwucon_structure"] }
%%         paths     { requirements: ["test_writing_support.erlang.hwucon_structure"] }
%%         oneline   { requirements: ["test_writing_support.erlang.hwucon_structure"] }
%%         structure { requirements: ["test_writing_support.erlang.hwucon_structure"] }
%%     }
%%     interactive: true
%% }
%%
%% SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
%%_____________________________________________________________________________
%%
%% PURPOSE: The Erlang port of 'python/TEST/test-structure.py', choice for
%%          choice, held against its GOOD files by '.link'.
%%_____________________________________________________________________________
-mode(compile).
-include("../hwut_boot.hrl").
-include("../hwucon.hrl").

-define(Q, "\"\"\"").

main(Argv) ->
    hwut_boot(),
    hwut_runner:run(Argv, "HWUCON parser: structure;",
                    #{"structure" => fun test_structure/0,
                      "oneline"   => fun test_oneline/0,
                      "comments"  => fun test_comments/0,
                      "named"     => fun test_named/0,
                      "binding"   => fun test_binding/0,
                      "blanks"    => fun test_blanks/0,
                      "paths"     => fun test_paths/0}).

test_named() ->
    run("in quotes: template, text of several lines, expression",
        "\"shop.sh report\": \"red\"\n"
        "\"base addr\": 0x20\n"
        "base: 0x10\n"
        "a: $\"{\"shop.sh report\"} failed\"\n"
        "b: !{ {\"base addr\"} + {base} }\n"
        "c: $\"\"\"\n"
        "    {\"shop.sh report\"} twice\n"
        "    \"\"\"\n"),
    run("a key is its text however written; an escape in the name",
        "root: \"/opt\"\n"
        "\"say \\\"hi\\\"\": \"hello\"\n"
        "a: $\"{\"root\"}/x\"\n"
        "b: $\"{\"say \\\"hi\\\"\"} there\"\n"),
    run("by path",
        "caps.log: \"/var\"\n"
        "caps.deep.n: 3\n"
        "\"caps.log\": \"one key\"\n"
        "a: $\"{caps.log}/x\"\n"
        "b: !{ {caps.deep.n} * 2 }\n"
        "c: $\"{\"caps.log\"}\"\n"),
    run("faults",
        "k: \"v\"\n"
        "n: 3\n"
        "a: $\"{\"nope\"}\"\n"
        "b: $\"{\"n\"}\"\n"
        "c: $\"{\"k\" }\"\n"
        "d: $\"{\"\"}\"\n"
        "e: $\"{\"a\\qb\"}\"\n"
        "f: $\"{k.x}\"\n"
        "g: $\"{k..x}\"\n"
        "h: !{ {\"k\"} + 1 }\n"
        "i: $\"{\"k}\"\n"
        "j: !{ {\"k} + 1 }\n").

test_blanks() ->
    run("a no-break space, in a key and in a value",
        "k\x{A0}: 1\n"
        "k\x{A0}2: 2\n"
        "\x{A0}k3: 3\n"
        "caps\x{A0}{\n"
        "    log: 1\n"
        "}\n"
        "v1:\x{A0}1\n"
        "v2: 2\x{A0}\n"
        "v3: tr\x{A0}ue\n"
        "v4: [1,\x{A0}2 ]\n"
        "ok: 3\n"),
    run("the first and the last character of every range of the list",
        "k1\x{1}: 1\n"
        "k2\x{8}: 1\n"
        "k3\x{B}: 1\n"
        "k4\x{C}: 1\n"
        "k5\x{E}: 1\n"
        "k6\x{1C}: 1\n"
        "k7\x{1F}: 1\n"
        "k8\x{7F}: 1\n"
        "k9\x{9F}: 1\n"
        "k10\x{AD}: 1\n"
        "k11\x{61C}: 1\n"
        "k12\x{1680}: 1\n"
        "k13\x{2000}: 1\n"
        "k14\x{200B}: 1\n"
        "k15\x{200E}: 1\n"
        "k16\x{200F}: 1\n"
        "k17\x{2028}: 1\n"
        "k18\x{202F}: 1\n"
        "k19\x{205F}: 1\n"
        "k20\x{2060}: 1\n"
        "k21\x{2066}: 1\n"
        "k22\x{2069}: 1\n"
        "k23\x{3000}: 1\n"
        "k24\x{FEFF}: 1\n"
        "ok: 3\n"),
    run("their neighbours: a blank, and letters of a key",
        "k1\x{9}: 1\n"
        "k2\x{A1}: 1\n"
        "k3\x{AC}: 1\n"
        "k4\x{AE}: 1\n"
        "k5\x{200C}: 1\n"
        "k6\x{200D}: 1\n"
        "k7\x{2010}: 1\n"
        "k8\x{2027}: 1\n"
        "k9\x{2030}: 1\n"
        "k10\x{205E}: 1\n"
        "k11\x{3001}: 1\n"),
    run("no line end but LF, CR LF and CR",
        "a: 1\x{B}\n"
        "b: 1\x{C}\n"
        "c: 1\x{85}\n"
        "d: 1\x{2028}\n"
        "e: 1\x{2029}\n"
        "f: 1\n"
        "g: x\n"),
    run("quotes and comments keep it",
        "# a\x{A0}comment\n"
        "\"k\x{A0}\": 1    #\x{A0}and one behind a value\n"
        "given { \"n\x{A0}\": \"v\", s: \"in\x{A0}side\" }\n"
        "t: $\"{\"n\x{A0}\"}\"    //\x{A0}and another\n"),
    run("a name in braces is written as a key is",
        "given { n: 1, s: \"x\", l: [1] }\n"
        "a: !{ {n\x{A0}} + 1 }\n"
        "b: !{ 1 +\x{A0}1 }\n"
        "c: $\"y{\x{A0}s}\"\n"
        "d: ~[ {l\x{A0}} ]\n"
        "ok: 3\n"),
    run("variants",
        "variants\x{A0}[ @OS [ LINUX,\x{A0}BSD ] ]\n"
        "a: 1\n"
        "@\x{A0}OS.LINUX { a: 2 }\n"
        "@OS.BSD\x{A0}: @OS.LINUX { a: 3 }\n"),
    run("a column counts characters, not bytes",
        "\"\x{FC} \x{20AC} \x{1F600}\": 1, z: 1\n"
        "b { \"\x{FC} \x{20AC} \x{1F600}\": 1 } c\n"
        "d: $\"\x{FC} \x{20AC} \x{1F600} {nowhere}\"\n"
        "e: !{ {\"\x{FC} \x{20AC} \x{1F600}\"} }\n"
        "f: [{ \"\x{FC} \x{20AC} \x{1F600}\": 1 }, \"\x{FC} \x{20AC} \x{1F600}\", x]\n"
        "k\x{FC} \x{20AC} \x{1F600}\x{A0}: 1\n").

test_binding() ->
    run("':' binds, a brace binds; '=' and '+=' are refused",
        "a: 1\n"
        "b = 2\n"
        "c { x: 1 }\n"
        "d: { y: 2 }\n"
        "f += 1\n"),
    run("',' and the line's end separate, a blank never does",
        "a: 1, b: 2\n"
        "c: 3  d: 4\n"
        "e { x: 1 } f: 2\n"
        "l: [1, 2\n"
        "    3]\n"
        "m: [1 2]\n"
        "n: true # comment\n"
        "o: 1 // comment\n"),
    run("the retired words, a binder without value",
        "a: yes\n"
        "b: no\n"
        "c: nil\n"
        "d: none\n"
        "e: nihil\n"
        "f: null\n"
        "g: [null, true, false]\n"
        "h:\n"
        "i: # comment\n"
        "j { k: }\n"),
    run("a bare key: blanks inside belong to it; '+' wants quotes",
        "a b c: \"abc\"\n"
        "objective-c: 1\n"
        "c++: 2\n"
        "\"c++\": 3\n"
        "k: $\"{a b c}!\"\n").

test_paths() ->
    run("a dot parts a path; a key in quotes is one key",
        "caps.timeout_sec: 30\n"
        "caps.log: \"/var\"\n"
        "\"delivery.json\": 1\n"
        "a.b.c: true\n"),
    run("further members: by a path, by a second brace, mixed",
        "caps { deep.x: 1 }\n"
        "caps.deep.y: 2\n"
        "caps { log: \"/var\" }\n"
        "caps { deep { z: 3 } }\n"),
    run("a member stands once",
        "a: 12\n"
        "a: 13\n"
        "b.x: 1\n"
        "b.x: 2\n"
        "b { x: 3 }\n"
        "b: 4\n"),
    run("what stands above is seen from a later brace of the object",
        "a { q: \"Q\" }\n"
        "a { y: $\"{q}\" }\n"
        "b.r: \"R\"\n"
        "b.s: $\"{r}\"\n"),
    run("given: a second block and a path describe further keys",
        "given { r: \"R\" }\n"
        "given { s: \"S\" }\n"
        "given.t: \"T\"\n"
        "u: $\"{r}{s}{t}\"\n"),
    run("faults: no object there, a name missing, three quotes, empty",
        "a: 12\n"
        "a.z: 1\n"
        "c..d: 1\n"
        ".e: 1\n"
        "f.: 1\n"
        "\"\"\"k\"\"\": 1\n"
        "\"\": 2\n"
        "ok: 3\n").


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

%% RETURN: ok; objects, lists, nesting.
test_structure() ->
    run("nesting and key-brace",
        "outer {\n"
        "    inner: { deep: 1 }\n"
        "    braced { x: 2 }\n"
        "}\n"),
    run("lists",
        "commas:   [one, two, three]\n"
        "newlines: [\n"
        "    1\n"
        "    2\n"
        "]\n"
        "objects:  [ { a: 1 }, { a: 2 } ]\n"
        "empty:    []\n"),
    %  NESTING AS DEEP AS MEMORY ALLOWS: the two texts are made by a loop, as the reference makes them (spec/67 S-5). One level a line.
    run("1000 nested objects and lists, 1000 brackets",
        "given {\n" ++ lists:append(lists:duplicate(1000, "o {\n")) ++ lists:append(lists:duplicate(1000, "}\n")) ++ "}\n"
        ++ "given {\nl: " ++ lists:append(lists:duplicate(1000, "[\n")) ++ lists:append(lists:duplicate(1000, "]\n")) ++ "}\n"
        ++ "given {\nm: [\n" ++ lists:append(lists:duplicate(1000, "{ m: [\n")) ++ "1\n" ++ lists:append(lists:duplicate(1000, "] }\n")) ++ "]\n}\n"
        ++ "e: !{ " ++ lists:append(lists:duplicate(1000, "(")) ++ "1" ++ lists:append(lists:duplicate(1000, ")")) ++ " }\n"
        ++ "f: !{ " ++ lists:append(lists:duplicate(1000, "-")) ++ "1 }\n"),
    run("a fault 1000 levels deep: one fault, the rest read",
        "given {\n" ++ lists:append(lists:duplicate(1000, "o {\n")) ++ "x: yes\n" ++ lists:append(lists:duplicate(1000, "}\n")) ++ "}\n"
        ++ "after: 1\n"),
    run("a byte order mark before the text",
        "﻿bom: 1\n").

%% RETURN: ok; entries sharing a line, without commas.
test_oneline() ->
    run("two entries, one line, no comma",
        "caps { timeout_sec: 30, network: false }\n"),
    run("a quoted value with blanks, beside a following key",
        "a { build: \"make %.exe\", timeout_sec: 5 }\n"),
    run("three entries, one line",
        "x { a: 1, b: \"two\", c: { d: 3 } }\n").

%% RETURN: ok; both comment forms, whole-line and trailing.
test_comments() ->
    run("comments",
        "# whole line\n"
        "a: 1   # trailing\n"
        "// slashes too\n"
        "b: 2   // trailing slashes\n"
        "c: bare value # comment cut\n").
