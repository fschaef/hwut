#! /usr/bin/env swipl
/*
______________________________________________________________________________
THE SHOP'S FIXTURE -- no test, a helper the directory's 'hwut.conf' calls.

    fixture.pro open           a fresh 'TMP/stock.txt', stocked as below,
                               an empty 'TMP/journal.txt' and an empty
                               'TMP/frame.log' ('on_entry', and
                               'hwut.execute fixture open')
    fixture.pro close          the three removed ('on_exit')
    fixture.pro check <when> <app> [<choice>]
                                'when' is 'before' or 'after': whether the
                                stock adds up around the test run '<app>
                                <choice>', appended to 'TMP/frame.log'
                                ('on_before_test', 'on_after_test')

'hwut.conf' passes '<app>' and '<choice>' as '$HWUT_TEST $HWUT_CHOICE',
which hwut sets for the run the check stands around; a test without
choices has none. 'check' concerns the shop's tests alone. The stock
ADDS UP where every item's quantity is its opening quantity plus every
movement of the journal. 'check' needs no lock:
hwut runs it inside the test run it stands around, and 'collision'
keeps the shop's two writers apart.
______________________________________________________________________________
*/
:- encoding(utf8).
:- initialization(main, main).

:- prolog_load_context(directory, Here), asserta(here(Here)).

stock_path(Path)   :- here(H), directory_file_path(H, 'TMP/stock.txt', Path).      % 'item quantity'
journal_path(Path) :- here(H), directory_file_path(H, 'TMP/journal.txt', Path).    % 'item change source'
log_path(Path)     :- here(H), directory_file_path(H, 'TMP/frame.log', Path).

opening(apple, 10).
opening(pear,   5).
opening(plum,   5).

shop_test("delivery.json").
shop_test("shop.pro").

remove_if_there(Path) :- ( exists_file(Path) -> delete_file(Path) ; true ).

%   written(+Path, :Goal)
%   RETURN: true. The file 'Path' holds what 'Goal' prints, and nothing else.
written(Path, Goal) :-
    with_output_to(string(Text), Goal),
    setup_call_cleanup(open(Path, write, S), write(S, Text), close(S)).

%   open_shop
%   RETURN: true. Writes the opening stock, an empty journal and an empty log.
open_shop :-
    stock_path(Stock), journal_path(Journal), log_path(Log),
    file_directory_name(Stock, Dir), make_directory_path(Dir),
    written(Stock, forall(opening(Item, Qty), format("~w ~d~n", [Item, Qty]))),
    written(Journal, true),
    written(Log, true).

%   close_shop
%   RETURN: true. Removes stock, journal and log.
close_shop :-
    stock_path(Stock), journal_path(Journal), log_path(Log),
    maplist(remove_if_there, [Stock, Journal, Log]).

%   summed(+Path, +Item, -Sum)
%   RETURN: Sum, the sum of the second words of the lines of 'Item' in the
%           file 'Path'; 0 where it has none.
summed(Path, Item, Sum) :-
    read_file_to_string(Path, Text, []),
    split_string(Text, "\n", "", Lines),
    atom_string(Item, Name),
    findall(N, ( member(Line, Lines), split_string(Line, " ", "", [Name, Word | _]), number_string(N, Word) ), Ns),
    sum_list(Ns, Sum).

%   adds_up
%   RETURN: success, if every item's stock is its opening quantity plus its
%           journal's movements;
%           failure, else.
adds_up :-
    stock_path(Stock), journal_path(Journal),
    forall(opening(Item, Qty),
           ( summed(Stock, Item, Got), summed(Journal, Item, Moved), Got =:= Qty + Moved )).

%   check(+When, +Test, +Choice)
%   RETURN: true. Appends one line to the log for a shop test run.
check(When, Test, Choice) :-
    (   shop_test(Test)
    ->  ( Choice == "" -> Run = Test ; atomic_list_concat([Test, ' ', Choice], Run) ),
        ( adds_up -> Verdict = "stock adds up" ; Verdict = "STOCK BROKEN" ),
        log_path(Log),
        setup_call_cleanup(open(Log, append, S, [encoding(utf8)]),
                           format(S, "~|~w~t~6+ ~|~w~t~15+ ~s~n", [When, Run, Verdict]),
                           close(S))
    ;   true
    ).

main :-
    current_prolog_flag(argv, Argv0),
    maplist([A, S]>>atom_string(A, S), Argv0, Argv),
    (   Argv = ["open"]                    -> open_shop
    ;   Argv = ["close"]                   -> close_shop
    ;   Argv = ["check", When, Test]       -> check(When, Test, "")
    ;   Argv = ["check", When, Test, Choice] -> check(When, Test, Choice)
    ;   format(user_error, "usage: fixture.pro open | close | check before|after <app> <choice>~n", []),
        halt(2)
    ).
