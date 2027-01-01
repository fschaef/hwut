% @hwut {
%     title:     "Demo: a shop's stock -- what the directory's hwut.conf arranges"
%     tolerance { stderr_ignored: true }
%     choices {
%         sell   { requirements: ["$p.region.unordered_table", "$p.compare.stderr_ignored", "$p.conf.collision"] }
%         report { requirements: ["$p.conf.output_file", "$p.region.keyed_table_separator", "$p.conf.dependency",
%                              "$p.conf.frame_scripts", "$p.conf.test_scripts", "$p.compare.stderr_ignored"]
%                  output:   ["<stdout>", "stock.csv"] }
%     }
% }
%
/*
______________________________________________________________________________
SUBJECT  the stock of a small shop, kept in two text files in 'TMP/': a
         delivery comes in, three clerks sell at once, and the stock is
         reported.
             stock.txt     'item quantity', one line per item
             journal.txt   'item change source', one line per movement
REQUIREMENT  Every movement of the stock is journalled, so that the stock
             always ADDS UP: opening quantity plus the journal's movements.

THE DIRECTORY ARRANGES WHAT NO SINGLE TEST CAN -- in 'hwut.conf' beside
this file, read it first. hwut, when it enters this directory:

    on_entry        'fixture.pro open': a fresh stock and journal
    on_before_test  'fixture.pro check before $HWUT_TEST $HWUT_CHOICE',
    on_after_test   'fixture.pro check after ...': around every test run,
                    whether the stock adds up, into 'TMP/frame.log' --
                    hwut sets the two variables for the run
    on_exit         'fixture.pro close'
    apps            'delivery.json' is a test, though it carries no
                    header: JSON has no comment to carry one. 'admit'
                    takes it out of the files hwut ignores by default
                    ('*.json'); 'execute' says how it is run --
                    'swipl shop.pro deliver delivery.json'.
    collision       'delivery.json' and 'shop.pro sell' both read the
                    stock, change it and write it back. Run at the same
                    time, one would overwrite what the other wrote. The
                    clerks' mutex holds within one process and does not
                    help here: NOTHING BUT 'collision' keeps the two
                    apart. hwut never runs them at once.
    dependency      'shop.pro report' runs after both, whatever their
                    verdict: it reports what they left.

STDERR  Every movement of the stock is logged on stderr, as a server would.

A word on stderr fails a run ('unexpected stderr') unless the header says
'stderr_ignored: true': the words there are on purpose, and no error.

CHOICES

sell     three clerks sell at once, each in a thread of its own; a mutex
         lets one at a time at the stock. The sales are printed as '##!
         table unordered sep={;}': rows of 'item;qty', in any order -- and
         no column is a key, 'apple;1' stands four times.

report   the stock, as '##! table key=0 sep={;}', and the same rows
         written to 'stock.csv': 'output' names the file, hwut reads it
         after the run and compares it with its own GOOD. Then the frame
         log of the shop's tests: what 'on_before_test' and 'on_after_test'
         found around the delivery and the sale ('##! potpourri': which
         ran first is free), and before this report.

deliver  (no choice -- 'execute' of 'delivery.json' calls it) books a
         delivery note: every line on the stock and into the journal.

PROLOG'S WAYS: 'with_mutex' holds a mutex while a goal runs.
______________________________________________________________________________
*/
:- encoding(utf8).
:- use_module(library(http/json)).
:- initialization(main, main).

:- prolog_load_context(directory, Here), asserta(here(Here)).

stock_path(Path)   :- here(H), directory_file_path(H, 'TMP/stock.txt', Path).
journal_path(Path) :- here(H), directory_file_path(H, 'TMP/journal.txt', Path).
log_path(Path)     :- here(H), directory_file_path(H, 'TMP/frame.log', Path).

%  What each clerk sells, one item per sale.
clerk(anna,  [apple, apple, pear]).
clerk(ben,   [apple, plum]).
clerk(chloe, [apple]).

%   lines(+Path, -Lines)
%   RETURN: Lines, the lines of the file 'Path' as strings, none empty.
lines(Path, Lines) :-
    read_file_to_string(Path, Text, [encoding(utf8)]),
    split_string(Text, "\n", "", Lines0),
    exclude(==(""), Lines0, Lines).

%   stock_read(-Stock)
%   RETURN: Stock, a list of 'Item-Qty' sorted by item. Halts with 1 where
%           there is no stock: 'on_entry' writes it.
stock_read(Stock) :-
    stock_path(Path),
    (   exists_file(Path)
    ->  lines(Path, Lines),
        findall(Item-Qty, ( member(Line, Lines), split_string(Line, " ", "", [Item, Word]), number_string(Qty, Word) ), Rows),
        msort(Rows, Stock)
    ;   format(user_error, "shop.pro: no ~w -- 'on_entry' writes it; by hand: 'hwut.execute fixture open'~n", [Path]),
        halt(1)
    ).

%   move(+Item, +Delta, +Source)
%   RETURN: true. The stock of 'Item', a string, is changed by 'Delta', the
%           movement journalled as from 'Source' and logged on stderr. Throws
%           where the shop has no such item; nothing is changed then.
%
%   READ, CHANGE, WRITE BACK: who calls it sees to it that nobody else does so
%   meanwhile -- the clerks by their mutex, two test runs by 'collision'.
move(Item, Delta, Source) :-
    stock_read(Stock),
    (   select(Item-Qty, Stock, Item-New, Changed)
    ->  New is Qty + Delta
    ;   throw(error(existence_error(item, Item), _))
    ),
    stock_path(Path),
    setup_call_cleanup(open(Path, write, Out),
                       forall(member(I-Q, Changed), format(Out, "~s ~d~n", [I, Q])),
                       close(Out)),
    ( Delta < 0 -> Sign = "" ; Sign = "+" ),
    format(string(Movement), "~s ~s~d ~w~n", [Item, Sign, Delta, Source]),
    journal_path(Journal),
    setup_call_cleanup(open(Journal, append, Log), write(Log, Movement), close(Log)),
    format(user_error, "moved: ~s", [Movement]).

%   deliver(+Path)
%   RETURN: true. Books the delivery note in 'Path' and prints it.
deliver(Path) :-
    setup_call_cleanup(open(Path, read, In, [encoding(utf8)]),
                       json_read_dict(In, Note, [value_string_as(string)]),
                       close(In)),
    forall(member(Line, Note.lines), move(Line.item, Line.qty, Note.note)),
    format("delivery note ~s from ~s:~n", [Note.note, Note.supplier]),
    forall(member(Line, Note.lines),
           format("    ~|~s~t~6+ +~d~n", [Line.item, Line.qty])).

:- dynamic sale/1.

%   sell
%   RETURN: true. Three clerks sell at once; prints every sale. Halts with 1
%           where a sale failed.
sell :-
    stock_read(_),                       % halts here where there is no shop
    findall(Id, ( clerk(Name, Items), thread_create(clerk_sells(Name, Items), Id, []) ), Ids),
    maplist(thread_join, Ids, Ends),
    (   exclude(==(true), Ends, Failures), Failures \== []
    ->  format(user_error, "shop.pro: a sale failed -- ~q~n", [Failures]),
        halt(1)
    ;   true
    ),
    format("sales, item;qty -- in the order the clerks booked them:~n"),
    format("##! table unordered sep={;}~n"),
    forall(sale(Item), format("~s;1~n", [Item])),
    format("####~n").

%   clerk_sells(+Name, +Items)
%   RETURN: true. The clerk 'Name' sold 'Items', one at a time.
clerk_sells(Name, Items) :-
    forall(member(Atom, Items),
           ( atom_string(Atom, Item),
             with_mutex(shop, ( move(Item, -1, Name), assertz(sale(Item)) )) )).

%   report
%   RETURN: true. Prints the stock and the frame log; writes 'stock.csv'.
report :-
    stock_read(Stock),
    sort(2, @=<, Stock, Rows),           % stable: equal quantities stay by item
    here(H), directory_file_path(H, 'stock.csv', Csv),
    setup_call_cleanup(open(Csv, write, Out, [encoding(utf8)]),
                       ( format(Out, "item;qty~n", []),
                         forall(member(Item-Qty, Stock), format(Out, "~s;~d~n", [Item, Qty])) ),
                       close(Out)),
    format("stock, item;qty (also written to stock.csv):~n"),
    format("##! table key=0 sep={;}~n"),
    forall(member(Item-Qty, Rows), format("~s;~d~n", [Item, Qty])),
    format("####~n"),
    log_path(Log),
    lines(Log, Lines),
    format("the frame, around the delivery and the sale:~n"),
    format("##! potpourri~n"),
    forall(( member(L, Lines), \+ sub_string(L, _, _, _, "shop.pro report") ), format("~s~n", [L])),
    format("####~n"),
    forall(( member(L, Lines), sub_string(L, _, _, _, "shop.pro report") ), format("~s~n", [L])).

main :-
    set_stream(user_output, encoding(utf8)),
    current_prolog_flag(argv, Argv),
    (   Argv = [deliver, Path] -> deliver(Path)
    ;   Argv = [sell]          -> sell
    ;   Argv = [report]        -> report
    ;   format("choices: sell, report~n"),
        halt(1)
    ),
    format("<hwut-end>~n").
