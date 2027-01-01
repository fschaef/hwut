#! /usr/bin/env escript
%%_____________________________________________________________________________
%% THE SHOP'S FIXTURE -- no test, a helper the directory's 'hwut.conf' calls.
%%
%%     fixture.erl open           a fresh 'TMP/stock.txt', stocked as below,
%%                                an empty 'TMP/journal.txt' and an empty
%%                                'TMP/frame.log' ('on_entry', and
%%                                'hwut.execute fixture open')
%%     fixture.erl close          the three removed ('on_exit')
%%     fixture.erl check <when> <app> [<choice>]
%%                                 'when' is 'before' or 'after': whether the
%%                                 stock adds up around the test run '<app>
%%                                 <choice>', appended to 'TMP/frame.log'
%%                                 ('on_before_test', 'on_after_test')
%%
%% 'hwut.conf' passes '<app>' and '<choice>' as '$HWUT_TEST $HWUT_CHOICE',
%% which hwut sets for the run the check stands around; a test without
%% choices has none. 'check' concerns the shop's tests alone. The stock
%% ADDS UP where every item's quantity is its opening quantity plus every
%% movement of the journal. 'check' needs no lock:
%% hwut runs it inside the test run it stands around, and 'collision'
%% keeps the shop's two writers apart.
%%_____________________________________________________________________________
%% INTERPRETED, not '-mode(compile)': it runs around every test of the
%% directory, twice, and compiling it would cost each run more than it does.

-define(OPENING, #{"apple" => 10, "pear" => 5, "plum" => 5}).
-define(SHOP_TESTS, ["delivery.json", "shop.erl"]).

%% RETURN: never; the VM halts with 0 once the command 'Argv' names was
%%         done; with 2, naming the commands on stderr, else.
main(Argv) ->
    case Argv of
        ["open"]                    -> open_shop();
        ["close"]                   -> close_shop();
        ["check", When, Test]       -> check(When, Test, "");
        ["check", When, Test, C | _] -> check(When, Test, C);
        _ -> io:put_chars(standard_error,
                          "usage: fixture.erl open | close | check before|after <app> <choice>\n"),
             halt(2)
    end.

%% RETURN: string, the path of 'Name' in this directory's 'TMP'.
in_tmp(Name) -> filename:join([filename:dirname(filename:absname(escript:script_name())), "TMP", Name]).

stock_path()   -> in_tmp("stock.txt").      % 'item quantity'
journal_path() -> in_tmp("journal.txt").    % 'item change source'
log_path()     -> in_tmp("frame.log").

%% RETURN: ok; the opening stock, an empty journal and an empty log are
%%         written.
open_shop() ->
    ok = filelib:ensure_dir(stock_path()),
    ok = file:write_file(stock_path(), [io_lib:format("~s ~b~n", [I, Q]) || {I, Q} <- maps:to_list(?OPENING)]),
    ok = file:write_file(journal_path(), <<>>),
    ok = file:write_file(log_path(), <<>>).

%% RETURN: ok; stock, journal and log are removed.
close_shop() ->
    [file:delete(P) || P <- [stock_path(), journal_path(), log_path()]],
    ok.

%% RETURN: number, the sum of the second words of the lines of 'Item' in the
%%         file 'Path'.
summed(Path, Item) ->
    {ok, Text} = file:read_file(Path),
    Rows = [string:lexemes(L, " ") || L <- string:lexemes(binary_to_list(Text), "\n")],
    lists:sum([list_to_integer(N) || [I, N | _] <- Rows, I == Item]).

%% RETURN: true, if every item's stock is its opening quantity plus its
%%         journal's movements;
%%         false, else.
adds_up() ->
    lists:all(fun({Item, Qty}) ->
                      summed(stock_path(), Item) == Qty + summed(journal_path(), Item)
              end, maps:to_list(?OPENING)).

%% RETURN: ok; one line is appended to the log for a run of a shop test.
check(When, Test, Choice) ->
    case lists:member(Test, ?SHOP_TESTS) of
        false -> ok;
        true  ->
            Run = string:trim(Test ++ " " ++ Choice),
            ok  = file:write_file(log_path(),
                                  io_lib:format("~ts ~ts ~s~n",
                                                [string:pad(When, 6), string:pad(Run, 15), case adds_up() of true  -> "stock adds up";
                                                                              false -> "STOCK BROKEN" end]),
                                  [append])
    end.
