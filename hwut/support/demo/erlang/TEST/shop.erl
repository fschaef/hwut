%% @hwut {
%%     title:     "Demo: a shop's stock -- what the directory's hwut.conf arranges"
%%     tolerance { stderr_ignored: true }
%%     choices {
%%         sell   { requirements: ["$p.region.unordered_table", "$p.compare.stderr_ignored", "$p.conf.collision"] }
%%         report { requirements: ["$p.conf.output_file", "$p.region.keyed_table_separator", "$p.conf.dependency",
%%                              "$p.conf.frame_scripts", "$p.conf.test_scripts", "$p.compare.stderr_ignored"]
%%                  output:   ["<stdout>", "stock.csv"] }
%%     }
%% }
%%
%%_____________________________________________________________________________
%% SUBJECT  the stock of a small shop, kept in two text files in 'TMP/': a
%%          delivery comes in, three clerks sell at once, and the stock is
%%          reported.
%%              stock.txt     'item quantity', one line per item
%%              journal.txt   'item change source', one line per movement
%% REQUIREMENT  Every movement of the stock is journalled, so that the stock
%%              always ADDS UP: opening quantity plus the journal's movements.
%%
%% THE DIRECTORY ARRANGES WHAT NO SINGLE TEST CAN -- in 'hwut.conf' beside
%% this file, read it first. hwut, when it enters this directory:
%%
%%     on_entry        'fixture.erl open': a fresh stock and journal
%%     on_before_test  'fixture.erl check before $HWUT_TEST $HWUT_CHOICE',
%%     on_after_test   'fixture.erl check after ...': around every test run,
%%                     whether the stock adds up, into 'TMP/frame.log' --
%%                     hwut sets the two variables for the run
%%     on_exit         'fixture.erl close'
%%     apps            'delivery.json' is a test, though it carries no
%%                     header: JSON has no comment to carry one. 'admit'
%%                     takes it out of the files hwut ignores by default
%%                     ('*.json'); 'execute' says how it is run --
%%                     'escript shop.erl deliver delivery.json'.
%%     collision       'delivery.json' and 'shop.erl sell' both read the
%%                     stock, change it and write it back. Run at the same
%%                     time, one would overwrite what the other wrote. The
%%                     process 'till' holds within one VM and does not help
%%                     here: NOTHING BUT 'collision' keeps the two apart.
%%                     hwut never runs them at once.
%%     dependency      'shop.erl report' runs after both, whatever their
%%                     verdict: it reports what they left.
%%
%% STDERR  Every movement of the stock is logged on stderr, as a server would.
%% A word on stderr fails a run ('unexpected stderr') unless the header says
%% 'stderr_ignored: true': the words there are on purpose, and no error.
%%
%% CHOICES
%%
%% sell     three clerks sell at once, each a process of its own. Erlang's
%%          mutex is a process as well: 'till' alone touches the stock, one
%%          message at a time. The sales are printed as '##! table unordered
%%          sep={;}': rows of 'item;qty', in any order -- and no column is a
%%          key, 'apple;1' stands four times.
%%
%% report   the stock, as '##! table key=0 sep={;}', and the same rows
%%          written to 'stock.csv': 'output' names the file, hwut reads it
%%          after the run and compares it with its own GOOD. Then the frame
%%          log of the shop's tests: what 'on_before_test' and 'on_after_test'
%%          found around the delivery and the sale ('##! potpourri': which
%%          ran first is free), and before this report.
%%
%% deliver  (no choice -- 'execute' of 'delivery.json' calls it) books a
%%          delivery note: every line on the stock and into the journal.
%%_____________________________________________________________________________
-mode(compile).

%% What each clerk sells, one item per sale.
-define(CLERKS, [{"anna",  ["apple", "apple", "pear"]},
                 {"ben",   ["apple", "plum"]},
                 {"chloe", ["apple"]}]).

%% RETURN: never; the VM halts with 0 after the command 'Argv' names and
%%         '<hwut-end>'; with 1, where there is no stock, a sale
%%         failed, or 'Argv' names no command.
main(Argv) ->
    case Argv of
        ["deliver", Path | _] -> deliver(Path);
        ["sell" | _]          -> sell();
        ["report" | _]        -> report();
        _                     -> io:format("choices: sell, report~n"), halt(1)
    end,
    io:format("<hwut-end>~n").

%% RETURN: string, the path of 'Name' in this directory.
here(Name) -> filename:join(filename:dirname(filename:absname(escript:script_name())), Name).

stock_path()   -> here("TMP/stock.txt").
journal_path() -> here("TMP/journal.txt").
log_path()     -> here("TMP/frame.log").

%% RETURN: map, the quantity of every item in stock. Halts with 1 where there
%%         is no stock, saying so on stderr -- 'on_entry' writes it.
stock_read() ->
    case file:read_file(stock_path()) of
        {ok, Text} ->
            Rows = [string:lexemes(L, " ") || L <- string:lexemes(binary_to_list(Text), "\n")],
            maps:from_list([{Item, list_to_integer(Qty)} || [Item, Qty] <- Rows]);
        {error, _} ->
            io:put_chars(standard_error,
                         ["shop.erl: no ", stock_path(), " -- 'on_entry' writes it; by hand: "
                          "'hwut.execute fixture open'\n"]),
            halt(1)
    end.

%% RETURN: ok; the stock of 'Item' is changed by 'Delta', the movement
%%         journalled as from 'Source' and logged on stderr. Crashes where
%%         the shop has no such item; nothing is changed then.
%%
%% READ, CHANGE, WRITE BACK: who calls it sees to it that nobody else does so
%% meanwhile -- the clerks by the process 'till', two test runs by
%% 'collision'.
move(Item, Delta, Source) ->
    Stock    = maps:update_with(Item, fun(Qty) -> Qty + Delta end, stock_read()),
    Sign     = case Delta < 0 of true -> ""; false -> "+" end,
    Movement = io_lib:format("~s ~s~b ~s~n", [Item, Sign, Delta, Source]),
    ok = file:write_file(stock_path(), [io_lib:format("~s ~b~n", [I, Q]) || {I, Q} <- maps:to_list(Stock)]),
    ok = file:write_file(journal_path(), Movement, [append]),
    io:put_chars(standard_error, ["moved: ", Movement]).

%% RETURN: ok; the delivery note in 'Path' is booked and printed.
deliver(Path) ->
    {ok, Text} = file:read_file(Path),
    #{<<"note">> := Note, <<"supplier">> := Supplier, <<"lines">> := Lines} = json_object(Text),
    [move(binary_to_list(Item), Qty, binary_to_list(Note)) || #{<<"item">> := Item, <<"qty">> := Qty} <- Lines],
    io:format("delivery note ~ts from ~ts:~n", [Note, Supplier]),
    [io:format("    ~ts +~b~n", [string:pad(Item, 6), Qty])
     || #{<<"item">> := Item, <<"qty">> := Qty} <- Lines],
    ok.

%% RETURN: ok; three clerks sell at once, a process each; every sale is
%%         printed. Crashes where a sale fails.
sell() ->
    stock_read(),                        % halts here where there is no shop
    Self = self(),
    Till = spawn_link(fun() -> till(Self, []) end),
    Refs = [monitor(process, spawn_link(fun() -> clerk(Till, Name, Items) end)) || {Name, Items} <- ?CLERKS],
    [receive {'DOWN', Ref, process, _, _} -> ok end || Ref <- Refs],
    Till ! close,
    Sales = receive {sales, List} -> List end,
    io:format("sales, item;qty -- in the order the clerks booked them:~n"),
    io:format("##! table unordered sep={;}~n"),
    [io:format("~s;1~n", [Item]) || Item <- Sales],
    io:format("####~n").

%% RETURN: ok; the clerk 'Name' sold 'Items', one at a time.
clerk(Till, Name, Items) ->
    [begin
         Till ! {sell, self(), Item, Name},
         receive sold -> ok end
     end || Item <- Items],
    ok.

%% RETURN: never the stock to two at once: THE PROCESS BY WHICH ALL SALES GO.
%%         After 'close', {sales, Items} is sent to 'Owner', in the order
%%         sold.
till(Owner, Sold) ->
    receive
        {sell, Clerk, Item, Name} ->
            move(Item, -1, Name),
            Clerk ! sold,
            till(Owner, [Item | Sold]);
        close ->
            Owner ! {sales, lists:reverse(Sold)}
    end.

%% RETURN: ok; prints the stock and the frame log; writes 'stock.csv'.
report() ->
    Stock = stock_read(),
    ok = file:write_file(here("stock.csv"),
                         ["item;qty\n", [io_lib:format("~s;~b~n", [I, Q]) || {I, Q} <- lists:sort(maps:to_list(Stock))]]),
    io:format("stock, item;qty (also written to stock.csv):~n"),
    io:format("##! table key=0 sep={;}~n"),
    [io:format("~s;~b~n", [I, Q]) || {Q, I} <- lists:sort([{Q, I} || {I, Q} <- maps:to_list(Stock)])],
    io:format("####~n"),
    {ok, Log} = file:read_file(log_path()),
    Lines = [string:trim(L, trailing) || L <- string:split(Log, "\n", all), L =/= <<>>],
    Mine  = fun(L) -> string:find(L, "shop.erl report") =/= nomatch end,
    io:format("the frame, around the delivery and the sale:~n"),
    io:format("##! potpourri~n"),
    [io:format("~ts~n", [L]) || L <- Lines, not Mine(L)],
    io:format("####~n"),
    [io:format("~ts~n", [L]) || L <- Lines, Mine(L)],
    ok.

%% ____________________________________________________________________________
%% A JSON READER for the delivery note: OTP 25 has no 'json' module (27
%% has). Objects, arrays, strings without escapes, integers -- what a note
%% holds; anything else crashes the run.
%%
%% RETURN: map, the JSON object 'Text' holds; its keys and strings binaries.
json_object(Text) ->
    {Value, Rest} = json_value(skip(Text)),
    <<>> = skip(Rest),
    true = is_map(Value),
    Value.

%% RETURN: binary, 'Text' without the white space it begins with.
skip(<<C, Rest/binary>>) when C == $\s; C == $\t; C == $\n; C == $\r -> skip(Rest);
skip(Text) -> Text.

%% RETURN: {Value, Rest}, the JSON value 'Text' begins with, and what follows.
json_value(<<${, Rest/binary>>) -> json_members(skip(Rest), #{});
json_value(<<$[, Rest/binary>>) -> json_items(skip(Rest), []);
json_value(<<$", Rest/binary>>) ->
    [String, After] = binary:split(Rest, <<"\"">>),
    {String, After};
json_value(Text) ->
    {match, [Digits]} = re:run(Text, "^-?[0-9]+", [{capture, first, binary}]),
    {binary_to_integer(Digits), binary:part(Text, byte_size(Digits), byte_size(Text) - byte_size(Digits))}.

%% RETURN: {Map, Rest}, the object's members after '{' put into 'Map'.
json_members(<<$}, Rest/binary>>, Map) -> {Map, Rest};
json_members(<<$,, Rest/binary>>, Map) -> json_members(skip(Rest), Map);
json_members(Text, Map) ->
    {Key, AfterKey}   = json_value(Text),
    <<$:, AfterColon/binary>> = skip(AfterKey),
    {Value, Rest}     = json_value(skip(AfterColon)),
    json_members(skip(Rest), Map#{Key => Value}).

%% RETURN: {List, Rest}, the array's items after '[' ('Items' reversed).
json_items(<<$], Rest/binary>>, Items) -> {lists:reverse(Items), Rest};
json_items(<<$,, Rest/binary>>, Items) -> json_items(skip(Rest), Items);
json_items(Text, Items) ->
    {Value, Rest} = json_value(Text),
    json_items(skip(Rest), [Value | Items]).
