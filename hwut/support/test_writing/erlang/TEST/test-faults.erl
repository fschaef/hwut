%% @hwut {
%%     title:      "HWUCON parser: faults"
%%     choices {
%%         faults    { requirements: ["test_writing_support.erlang.hwucon_faults"] }
%%         fuzz      { requirements: ["test_writing_support.erlang.hwucon_faults"] }
%%         room      { requirements: ["test_writing_support.erlang.hwucon_faults"] }
%%         refused   { requirements: ["test_writing_support.erlang.hwucon_faults"] }
%%         unclosed  { requirements: ["test_writing_support.erlang.hwucon_faults"] }
%%     }
%%     interactive: true
%% }
%%
%% SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
%%_____________________________________________________________________________
%%
%% PURPOSE: The Erlang port of 'python/TEST/test-faults.py', choice for
%%          choice, held against its GOOD files by '.link'. The fuzz bound is
%%          a process per parse, killed past it: Python's SIGALRM.
%%_____________________________________________________________________________
-mode(compile).
-include("../hwut_boot.hrl").
-include("../hwucon.hrl").

-define(Q, "\"\"\"").

main(Argv) ->
    hwut_boot(),
    hwut_runner:run(Argv, "HWUCON parser: faults;",
                    #{"refused"   => fun test_refused/0,
                      "unclosed"  => fun test_unclosed/0,
                      "fuzz"      => fun test_fuzz/0,
                      "faults"    => fun test_faults/0,
                      "room"      => fun test_room/0}).

%% RETURN: ok; the room for faults is the caller's to give: with none given
%%         every fault is collected; with N the reading stops at the N-th,
%%         and there is no document.
test_room() ->
    Text = "a: 1\n" "b = 2\n" "c: yes\n" "d: [1, ${x}]\n" "e: 5\n",
    [begin
         banner(case Room of none -> "room for every fault"; _ -> io_lib:format("room for ~b", [Room]) end),
         Reading = case Room of none -> #{}; _ -> #{fault_max => Room} end,
         {Document, Faults, _} = hwucon:parse(Text, "f.hocon", Reading),
         [io:format("FAULT ~ts~n", [hwucon:fault_text(F)]) || F <- Faults],
         io:format("entries: ~b~n", [length(Document#hwucon_object.entry_list)])
     end || Room <- [none, 1, 2, 3, 9]],
    ok.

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

%% RETURN: ok; the three constructs that do not exist here.
test_refused() ->
    run("refused, each by name",
        "include \"other.conf\"\n"
        "\"include\": \"a.conf\"\n"
        "a: ${outside.value}\n"
        "b += appended\n"
        "d: survives\n").

%% RETURN: ok; faults accumulate, the parse completes.
test_faults() ->
    run("faults accumulate",
        "a: 1\n"
        "a: 2\n"
        "b: \"unterminated\n"
        "}\n"
        "c {\n"
        "    d: 3\n"),
    run("a fault inside an object on one line: one fault each",
        "a { c++: 1 }\n"
        "b { c = 1 }\n"
        "d { e: 1 f: 2 }\n"
        "g { h: ${x} }\n"
        "i { j { k: 1 x } }\n"
        "l: [1, ${y}, 2]\n"
        "m: 1 }\n"
        "n: 2\n"),
    run("one mistake, one fault: an unquoted string is one",
        "a: xx 1\n"
        "b: [1 zz, 2]\n"
        "c: [k: 1]\n"
        "d: =1\n"
        "e:1\n"
        "f: [1, 2]\n"
        "g: yes please\n"
        "h: 99999999999999999999 x\n"
        "i: [xx yy, 2]\n"
        "j: 3\n").

%% RETURN: ok; a list whose ']' was forgotten ENDS, the fault said once.
test_unclosed() ->
    run("a list closed by the object's brace",
        "\"@hwut\" { title: \"B\", choices: [ }\n"
        "after: 1\n"),
    run("a stray character in a list",
        "a: [1, ; 2]\n").

-define(FUZZ_SEED_TUPLE,
        {<<"\"@hwut\" {\n"
           "    title:    \"T\"\n"
           "    choices:  [\"a\", \"b\"]\n"
           "    tolerance { eq_pattern: [\"x.*\"] }\n"
           "    n:        -1.5e3\n"
           "    f:        true\n"
           "}\n">>,
         <<"hwut {\n"
           "    target     { clean: \"./c.sh\" }\n"
           "    dependency { \"a.py\": [\"b.py one\"] }\n"
           "    ignore:     [\"x\"]   // comment\n"
           "    # comment\n"
           "}\n">>}).
%%  WHAT A TYPO IS MADE OF: the characters HWUCON gives meaning to, a few
%%  that it refuses by name, and some ordinary ones.
-define(FUZZ_ALPHABET, [<<C>> || C <- "{}[]\",=:#/\\$ \n\t-+.eE0a"] ++
                       [<<"\"\"\"">>, <<"${">>, <<"//">>, <<"+=">>]).
-define(FUZZ_INPUT_N, 3000).
-define(FUZZ_BOUND_MS, 60000).          % no parse comes near it: it only ends one that never would

%% RETURN: {Text, Stream}, 'Text0' edited by one to four random insertions,
%%         deletions and duplications of a short stretch.
mutated(Text0, S0) ->
    {N, S1} = deterministic_random:next_int(1, 4, S0),
    lists:foldl(fun(_, {Text, Si}) ->
                        {I, Sa} = deterministic_random:next_int(0, byte_size(Text), Si),
                        {Head, Tail} = split_binary(Text, I),
                        case deterministic_random:next_int(0, 2, Sa) of
                            {0, Sb} -> {Insert, Sc} = deterministic_random:select(?FUZZ_ALPHABET, Sb),
                                       {<<Head/binary, Insert/binary, Tail/binary>>, Sc};
                            {1, Sb} -> {<<Head/binary, (slice(Tail, 1, byte_size(Tail)))/binary>>, Sb};
                            {_, Sb} -> {J, Sc} = deterministic_random:next_int(0, byte_size(Text), Sb),
                                       {<<Head/binary, (slice(Text, J, J + 5))/binary, Tail/binary>>, Sc}
                        end
                end, {Text0, S1}, lists:seq(1, N)).

%% RETURN: binary, Python's 'Text[From:To]' -- the bounds clamped.
slice(Text, From, To) ->
    F = min(From, byte_size(Text)),
    binary:part(Text, F, max(0, min(To, byte_size(Text)) - F)).

%% RETURN: clean | 'with faults' | hang | {exception, Reason}, the verdict
%%         on one parse of 'Text' run in a process of its own -- killed past
%%         the bound, which is the hang.
bounded_parse(Text) ->
    {Pid, Ref} = spawn_monitor(fun() ->
                                       {_, Faults} = hwucon:parse(Text, "f.hocon"),
                                       exit({parsed, Faults})
                               end),
    receive
        {'DOWN', Ref, process, Pid, {parsed, []}} -> clean;
        {'DOWN', Ref, process, Pid, {parsed, _}}  -> 'with faults';
        {'DOWN', Ref, process, Pid, Reason}       -> {exception, Reason}
    after ?FUZZ_BOUND_MS ->
        exit(Pid, kill),
        receive {'DOWN', Ref, process, Pid, _} -> hang end
    end.

%% RETURN: ok; every mutated header ends and answers faults -- only the
%%         counts are printed, and the first hang and exception if any.
test_fuzz() ->
    {Tally, Example, _} =
        lists:foldl(fun(_, {T, E, S0}) ->
                            {Seed, S1} = deterministic_random:select(?FUZZ_SEED_TUPLE, S0),
                            {Text, S2} = mutated(Seed, S1),
                            {Key, Said} = case bounded_parse(Text) of
                                              {exception, R} -> {exception, io_lib:format("~p~n~ts", [R, Text])};
                                              hang           -> {hang, Text};
                                              K              -> {K, none}
                                          end,
                            {maps:update_with(Key, fun(N) -> N + 1 end, T),
                             case Said of none -> E; _ -> maps:merge(#{Key => Said}, E) end, S2}
                    end, {#{clean => 0, 'with faults' => 0, hang => 0, exception => 0}, #{},
                          deterministic_random:new(4711)},
                    lists:seq(1, ?FUZZ_INPUT_N)),
    banner(io_lib:format("~b mutated headers", [?FUZZ_INPUT_N])),
    [io:format("    ~ts ~b~n", [pytext:ljust(atom_to_list(K), 12), maps:get(K, Tally)])
     || K <- [clean, 'with faults', hang, exception]],
    [io:format("FIRST ~ts:~n~ts~n", [string:uppercase(atom_to_list(K)), maps:get(K, Example)])
     || K <- [hang, exception], is_map_key(K, Example)],
    ok.
