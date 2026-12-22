%% SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
%%_____________________________________________________________________________
%%
%% THE ANNOTATED TREE of 'hwucon' -- Python's dataclasses as records.
%% A position is {Line, Column}, 1-based, as an editor counts (columns in
%% characters). A scalar's value: a binary (str), an integer, a float,
%% true/false, none (nothing), or inf/'-inf' where a decimal exceeds the
%% double (Python's float('inf'); Erlang holds no infinity).
%%_____________________________________________________________________________
-record(source_line,  {text          :: binary(),        %% one line as read
                       line          :: pos_integer(),   %% its number in the file
                       column_offset :: non_neg_integer()}). %% removed before 'text'
%% 'private': the #hwucon_object{} of its 'given { }' block, no entry; none, none.
%% 'variants': the variants declared -- <<"OS">>, <<"OS.WINDOWS">> --, in the order
%% declared: the document's and a symbol table's alone.
-record(hwucon_object, {position, entry_list = [] :: list(), private = none, variants = [] :: list()}).
-record(hwucon_list,  {position, item_list  = [] :: list()}).
-record(hwucon_scalar, {position, value}).
-record(hwucon_entry,  {key :: binary(), key_position, node}).
-record(hwucon_fault,  {kind :: syntax | refused, file :: binary(), position,
                       message :: binary()}).
