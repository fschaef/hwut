%% SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
%%_____________________________________________________________________________
%%
%% PURPOSE: HWUCON, THE SPECIFICATION LANGUAGE, PARSED INTO THE
%%          ANNOTATED TREE -- the port of 'python/hwucon.py' (its manual:
%%          '../python/README-hwucon.txt'): every key, value and block
%%          carries its file-relative position; faults are collected, the
%%          parse recovers at the next line and never raises.
%%
%%     -include("hwucon.hrl").
%%     {#hwucon_object{entry_list = Entries}, Faults} = hwucon:parse(<<"a: 1\n">>, <<"f.hocon">>)
%%
%%     {ok, Device} = file:open("rig.conf", [read, binary]),           %% or an io device
%%     {Document, Faults} = hwucon:parse(Device, <<"rig.conf">>)
%%
%% NOTHING IS REFUSED BUT BY A FAULT (README H-67, H-84): bytes that are no
%% text are one fault; a reading that cannot be is one of the kind 'reading',
%% at no place. Then, and where the room for faults is full, the document is
%% empty.
%%
%% VARIANTS AND SYMBOL TABLES (README of 'hwut/hwucon/', sections 5 and 16):
%%
%%     Given = [hwucon:givens(Other), hwucon:symbol_table([{<<"test">>, <<"a">>}])],
%%     {Document, Faults, #{triggered := Triggered}} =
%%         hwucon:parse(Text, <<"f.hocon">>, #{variants => [<<"OS.WINDOWS">>], given => Given})
%%
%% THE PARSER IS BINARY MATCHING over each line's UTF-8 text: the cursor is
%% a record threaded through every function -- line, byte offset, the faults
%% so far -- and every function returns what it read with the cursor after
%% it. The bytes HWUCON gives meaning to are ASCII, so a byte scan never
%% splits a character; a COLUMN is counted in characters, as Python's
%% index is, where a line holds more than ASCII.
%%
%% THE TREE is the records of 'hwucon.hrl'; 'position_text' and
%% 'fault_text' write a position and a fault as Python's '__str__' does.
%%_____________________________________________________________________________
-module(hwucon).
-include("hwucon.hrl").
-export([parse/2, parse/3, givens/1, symbol_table/1, get/2, keys/1, position_text/1, fault_text/1, cleandoc/1, as_unsigned64/1]).

-record(source_line,  {text          :: binary(),        %% one line as read
                       line          :: pos_integer(),   %% its number in the text
                       column_offset :: non_neg_integer()}). %% removed before 'text'
-record(cursor, {lines, n, il = 1, ic = 0, text = <<>>, ascii_f = true,
                 file, faults = [], st,
                 foreign_line = 0}). %% the line whose foreign character the entry read has named (H-83)

%% WHAT ONE READING OF A TEXT KNOWS about variants (README section 16).
-record(st, {names = [],          %% the variants the text is read for, sorted
             apply_f = false,     %% the second reading: the picks stand
             %% Member path -> {Place, BodyPath, Depth, Context, Cell}: for every member
             %% that a section applying states a value of, the entry of the deepest
             %% -- and the cell it is, none where it is none.
             picks = #{},
             applied = #{},       %% the members whose pick stands
             seen = [], triggered = [],
             declared = [],       %% newest first: by the tables, then by the text
             own_declared = [], declared_f = false,
             discard = 0,         %% > 0: a statement read into nothing
             mute = 0,            %% > 0: a section's text read a second time
             %% What the objects state GENERALLY -- what a variant may adapt
             %% (H-73): member path -> object | value.
             general_kind = #{},
             pending = [],        %% every key a section states: {Position, N, OwnerPath, Key, ObjectF}
             paths = #{},         %% AN OBJECT'S PATH IS A NUMBER: {Path, Name} -> Path
             tables = 0,          %% the folded tables read
             rows_seen = #{},     %% {Table, Member} of every row read: a row stands once
             around = [],         %% THE SECTIONS AROUND, innermost first: {Variant, AppliesF}
             self_value = none}). %% {Key, Node}, the general value of the key an entry is read in the place of

%% A section being read -- or an object inside one, which adapts the members of
%% the general object of its name. 'record_f': its entries are picked.
-record(section, {owner_path, body_path, depth, context, record_f}).

%% WHERE A BODY STANDS: its path; whose sections stand in it -- 'self', its own;
%% {Object, Path}, the object the section adapts, none for an object in a
%% section --; the section it is of (none: none); THE SECTIONS OF ITS LEVEL
%% (README H-71), newest first: {Variant, Place, BodyPath, Base}. 'hidden_f': its
%% entries are not seen by one another -- a section read again for one that
%% relates to it.
%%
%% A FOLDED TABLE (README H-85): 'form' says what the entries of the body ARE --
%% {rows, Table, Cells, FaultF, ListF}, the rows of the table numbered 'Table':
%% a cell per column, none for a column whose name is a fault; 'FaultF', the
%% head holds one: no row is held to its count; 'ListF', the rows stand in a
%% list, without names -- or what ONE entry is: {cell, Key, QuotedF}, a cell,
%% which begins with its value, its key standing in the table's head. 'head':
%% the rows of the table the entry being read opens.
-record(body, {path = 0, owner = self, section = none, level = [], hidden_f = false, form = none, head = none}).

-define(TRIPLE, <<"\"\"\"">>).
-define(SUBSTITUTION_MESSAGE, "substitutions '${...}' do not exist here: a "
                              "specification refers to nothing outside its file").
%% EVERY INTEGER IS 64-BIT SIGNED (intend/61): a decimal is a VALUE in the
%% range; hexadecimal, binary and octal are 64-BIT PATTERNS in two's
%% complement (0xFFFF_FFFF_FFFF_FFFF is -1); a float beyond a double is a
%% fault, never inf.
-define(INT64_MIN, -9223372036854775808).
-define(INT64_MAX, 9223372036854775807).
-define(RANGE_TEXT, "(-9223372036854775808 .. 9223372036854775807)").
-define(OPERATOR_SET, "+-*/!%&|^~<>=").
-define(DELIMITER_SET, ",:;[]{}()").
%% A BARE KEY FOLLOWS HOCON'S UNQUOTED TEXT (intend/61 o-10, ruled 2026-12-19):
%% none of these bytes, no '//', no line end; a blank INSIDE it is part of it.
-define(KEY_STOP, "$\"{}[]:=,+#`^?!@*&\\").

%% RETURN: integer, the UNSIGNED reading of a 64-bit integer -- its two's
%%         complement pattern, -1 reads 18446744073709551615 (intend/61
%%         o-6); none where 'Value' is no integer.
as_unsigned64(Value) when is_integer(Value) -> Value band 16#FFFFFFFFFFFFFFFF;
as_unsigned64(_)                            -> none.

%% ------------------------------------------------------------------ public
%% RETURN: {Object, Faults}: the document -- an #hwucon_object{} of every
%%         entry of the outermost level, possibly empty -- and every
%%         #hwucon_fault{} found, in the order found; [] on a clean parse.
%%         'File' names the file for faults; nothing is opened by it.
%%
%% 'Source' IS WHAT IS READ (README H-67, H-84): a binary, the bytes of a text
%% file -- UTF-8, with or without its mark, or UTF-16 behind its mark; a list,
%% characters as they stand (a string, or chardata); or an io device, read
%% from where it stands to its end and not closed. A line ends by LF, CR LF
%% or CR.
parse(Source, File) ->
    {Document, Faults, _} = parse(Source, File, #{}),
    {Document, Faults}.

%% RETURN: {Object, Faults, #{triggered := Names, seen := Names}}, as above, the
%%         text read for the map 'Reading' -- 'variants', the VARIANTS, without
%%         '@', at most one per namespace; 'given', the SYMBOL TABLES handed in
%%         ('givens', 'symbol_table'), the first looked at first; 'fault_max',
%%         THE ROOM FOR FAULTS: N, the reading gives the first N faults and no
%%         document where the text has that many; any may lack.
%%         'triggered' are the variants whose section applied, 'seen' every
%%         variant the text holds a section for.
%%         THE DOCUMENT IS EMPTY where the reading did not reach the text's
%%         end: the bytes are no text; 'Reading' names no variant, two of one
%%         namespace, or one that neither the text nor a symbol table handed
%%         in declares (one fault of the kind 'reading', at no place); or the
%%         room for faults is full. A text that declares nothing reads as it
%%         stands, whatever is named.
parse(Source, File0, Reading) ->
    File  = iolist_to_binary(File0),
    Names = lists:usort([iolist_to_binary(N) || N <- maps:get(variants, Reading, [])]),
    Given = maps:get(given, Reading, []),
    case {decoded(Source), names_wrong(Names, [])} of
        {{no_text, Name, Before}, _} ->
            Lines = binary:split(Before, [<<"\r\n">>, <<"\r">>, <<"\n">>], [global]),
            nothing_read(#hwucon_fault{kind = syntax, file = File, message = <<"no ", Name/binary, " stands here">>,
                                      position = {length(Lines), string:length(lists:last(Lines)) + 1}});
        {Text, none} ->
            Lines    = list_to_tuple([#source_line{text = T, line = N, column_offset = 0}
                                      || {N, T} <- lists:enumerate(binary:split(Text, [<<"\r\n">>, <<"\r">>, <<"\n">>], [global]))]),
            Declared = lists:foldl(fun(V, D) -> case lists:member(V, D) of true -> D; false -> [V | D] end end, [],
                                   [V || #hwucon_object{variants = Vs} <- Given, V <- Vs]),
            Outer    = [{handed, T} || #hwucon_object{entry_list = E, private = P} = T <- Given, E =/= [] orelse P =/= none],
            Read     = fun(St) ->
                               C0 = enter(1, #cursor{lines = Lines, n = tuple_size(Lines), file = File, st = St}),
                               {Document, C} = body(C0, none, #hwucon_object{position = position(C0)}, Outer, #body{}),
                               St1 = C#cursor.st,
                               {Document#hwucon_object{variants = lists:reverse(St1#st.declared)},
                                lists:reverse((check_adapted(C))#cursor.faults), St1}
                       end,
            in_room(maps:get(fault_max, Reading, none), parse_readings(Read, File, #st{names = Names, declared = Declared}));
        {_, Message} -> refused(File, Message)
    end.

%% RETURN: binary, the text of 'Source' in UTF-8, read as its byte order mark
%%         says -- UTF-16 of either order behind its mark, else UTF-8, its mark
%%         dropped; {no_text, Name, Before}, the bytes are no such text:
%%         'Before' stands before the first byte that does not fit, 'Name' is
%%         what it is not.
decoded(Device) when is_pid(Device); is_atom(Device); is_tuple(Device) ->
    ok = io:setopts(Device, [binary]),
    decoded(device_bytes(Device, []));
decoded(Source) when is_list(Source) ->                            %  characters already
    case unicode:characters_to_binary(Source) of
        <<16#EF, 16#BB, 16#BF, Rest/binary>> -> Rest;
        Text when is_binary(Text)            -> Text;
        {_, Before, _}                       -> {no_text, <<"UTF-8">>, Before}
    end;
decoded(<<16#FF, 16#FE, Rest/binary>>)        -> decoded_as(Rest, {utf16, little}, <<"UTF-16">>);
decoded(<<16#FE, 16#FF, Rest/binary>>)        -> decoded_as(Rest, {utf16, big}, <<"UTF-16">>);
decoded(<<16#EF, 16#BB, 16#BF, Rest/binary>>) -> decoded_as(Rest, utf8, <<"UTF-8">>);
decoded(Bytes) when is_binary(Bytes)          -> decoded_as(Bytes, utf8, <<"UTF-8">>).

decoded_as(Bytes, Encoding, Name) ->
    case unicode:characters_to_binary(Bytes, Encoding, utf8) of
        Text when is_binary(Text) -> Text;
        {_, Before, _}            -> {no_text, Name, Before}
    end.

%% RETURN: binary, what the io device holds from where it stands to its end.
device_bytes(Device, Held) ->
    case file:read(Device, 65536) of
        {ok, Data} -> device_bytes(Device, [Held, Data]);
        eof        -> iolist_to_binary(Held)
    end.

%% RETURN: as 'parse/3': the empty document, the one fault that says why
%%         nothing was read, and nothing triggered or seen.
nothing_read(Fault) -> {#hwucon_object{position = {1, 1}}, [Fault], #{triggered => [], seen => []}}.

%% RETURN: as 'parse/3': the reading cannot be, which 'Message' says -- one
%%         fault of the kind 'reading', at no place.
refused(File, Message) ->
    nothing_read(#hwucon_fault{kind = reading, file = File, position = none, message = iolist_to_binary(Message)}).

%% RETURN: as 'parse/3'. THE ROOM FOR FAULTS (intend/67 o-17): where 'Result'
%%         holds 'Max' faults or more, the first 'Max' of them and the empty
%%         document -- what a reading leaves that stopped at the 'Max'-th.
%%         ERLANG READS TO THE END AND THEN CUTS: the faults are threaded
%%         through the cursor, and what a section read twice says is dropped
%%         after it was said.
in_room(none, Result) -> Result;
in_room(Max, {_, Faults, Told} = Result) ->
    Room = max(1, Max),
    case length(Faults) >= Room of
        true  -> {#hwucon_object{position = {1, 1}}, lists:sublist(Faults, Room), Told};
        false -> Result
    end.

%% RETURN: as 'parse/3'. TWO READINGS (README H-73): the first finds where the
%%         sections that apply stand; where none does, it is the answer. The
%%         second puts each section's entry where the general one stands, so
%%         that every relation below it reads the variant's value.
parse_readings(Read, File, #st{names = Names} = St0) ->
    {Document, Faults, St} = Read(St0),
    Known = lists:reverse(St#st.declared),
    case Known =/= [] andalso Names -- Known of
        [Lacking | _] ->
            refused(File, ["'", Lacking, "' is not declared by the text or a symbol table handed in; declared: ",
                           joined([["@", V] || V <- Known, dotted_f(V)], ", ")]);
        _ ->
            %  A VARIANT ADAPTS WHAT STANDS (H-73): an entry picked for a key that
            %  the object does not state as a value is a fault, and applies nowhere.
            Picks = maps:filter(fun(Path, _) -> maps:get(Path, St#st.general_kind, none) == value end, St#st.picks),
            Told  = #{triggered => St#st.triggered, seen => St#st.seen},
            case map_size(Picks) of
                0 -> {Document, Faults, Told};
                _ -> {Document1, Faults1, _} = Read(St0#st{apply_f = true, picks = Picks, paths = St#st.paths}),
                     {Document1, Faults1, Told}
            end
    end.

%% RETURN: iodata, why one of the sorted 'Names' names no variant, or two lie in
%%         one namespace; none, neither.
names_wrong([], _) -> none;
names_wrong([Name | Rest], Before) ->
    Space = namespace_of(Name),
    case dotted_f(Name) andalso section_path(Name) == Name of
        false -> ["'", Name, "' names no variant: a variant is '<NAMESPACE>.<NAME>', without '@'"];
        true  ->
            case [O || O <- Before, namespace_of(O) == Space] of
                []          -> names_wrong(Rest, [Name | Before]);
                [Other | _] -> ["'", Other, "' and '", Name, "' lie in one namespace, '", Space,
                                "': a reading selects one variant of a namespace"]
            end
    end.

%% RETURN: #hwucon_object{}, the SYMBOL TABLE of the text (README H-75): the keys
%%         of its outermost 'given { }' block and the variants it declares, for
%%         'given' of another reading; none, the text states no 'given' block
%%         and declares no variant.
givens(#hwucon_object{private = none, variants = []})                      -> none;
givens(#hwucon_object{private = none, position = Position, variants = Vs}) -> #hwucon_object{position = Position, variants = Vs};
givens(#hwucon_object{private = Own, variants = Vs})                       -> Own#hwucon_object{variants = Vs}.

%% RETURN: #hwucon_object{}, a symbol table of plain values, [{Key, Value}] -- a
%%         value as #hwucon_scalar{} holds it --, every node at 1:1.
symbol_table(Values) ->
    #hwucon_object{position = {1, 1},
                  entry_list = [#hwucon_entry{key = iolist_to_binary(K), key_position = {1, 1},
                                             node = #hwucon_scalar{position = {1, 1}, value = V}} || {K, V} <- Values]}.

%% RETURN: #hwucon_entry{}, the entry named 'Key'; none, no such entry.
get(Key, #hwucon_object{entry_list = Entries}) ->
    case lists:keyfind(Key, #hwucon_entry.key, Entries) of false -> none; Entry -> Entry end.

%% RETURN: [binary], the keys in written order.
keys(#hwucon_object{entry_list = Entries}) -> [E#hwucon_entry.key || E <- Entries].

%% RETURN: binary, 'line:column'.
position_text({Line, Column}) -> iolist_to_binary(io_lib:format("~b:~b", [Line, Column])).

%% RETURN: binary, 'file:line:column: KIND: message'; 'file: READING:
%%         message' for a reading that cannot be -- it stands at no place.
fault_text(#hwucon_fault{kind = reading, file = File, message = Message}) ->
    iolist_to_binary([File, ": READING: ", Message]);
fault_text(#hwucon_fault{kind = Kind, file = File, position = Position, message = Message}) ->
    iolist_to_binary([File, ":", position_text(Position), ": ",
                      string:uppercase(atom_to_list(Kind)), ": ", Message]).

%% ------------------------------------------------------------------ cursor
%% RETURN: cursor, at the beginning of line 'I' (1-based; beyond the last:
%%         at the end).
enter(I, #cursor{n = N} = C) when I > N -> C#cursor{il = I, ic = 0, text = <<>>, ascii_f = true};
enter(I, #cursor{lines = Lines} = C) ->
    Text = case {I, (element(I, Lines))#source_line.text} of
               %  A BYTE ORDER MARK before the first line's text is no part
               %  of it (python hwucon, ruled 2026-12-20).
               {1, <<16#EF, 16#BB, 16#BF, Rest/binary>>} -> Rest;
               {_, Whole}                                 -> Whole
           end,
    C#cursor{il = I, ic = 0, text = Text, ascii_f = ascii_f(Text)}.

%% RETURN: true, the text holds nothing beyond ASCII; false else.
ascii_f(<<C, _/binary>>) when C >= 16#80 -> false;
ascii_f(<<_, Rest/binary>>)              -> ascii_f(Rest);
ascii_f(<<>>)                            -> true.

%% RETURN: true, no character remains; false else.
at_end(#cursor{il = I, n = N}) -> I > N.

%% RETURN: byte, the one 'Ahead' places from here, on this line;
%%         $\n, at this line's end; eof, beyond the last line.
peek(C) -> peek(C, 0).
peek(#cursor{il = I, n = N}, _) when I > N -> eof;
peek(#cursor{ic = Ic, text = Text}, Ahead) ->
    case Ic + Ahead of
        J when J < byte_size(Text) -> binary:at(Text, J);
        _                          -> $\n
    end.

%% RETURN: binary, the CHARACTER at the cursor, stripped as Python's
%%         'peek().strip()' -- <<>> at a line's end, beyond the last line,
%%         and for a blank.
peek_text(C) ->
    case peek(C) of
        eof -> <<>>;
        $\n -> <<>>;
        _   -> <<_:(C#cursor.ic)/binary, Rest/binary>> = C#cursor.text,
               case Rest of
                   <<Char/utf8, _/binary>> -> trim(<<Char/utf8>>);
                   <<Byte, _/binary>>      -> <<Byte>>
               end
    end.

%% RETURN: cursor, 'N' bytes further WITHIN the current line.
skip(N, #cursor{ic = Ic} = C) -> C#cursor{ic = Ic + N}.

%% RETURN: cursor, at the beginning of the next line.
skip_line(#cursor{il = I} = C) -> enter(I + 1, C).

%% RETURN: cursor, past what is left of a faulty entry or value: at the
%%         beginning of the next line -- or, where it stands on this line,
%%         at the closer of 'CloserSet' that closes what was open before the
%%         fault, outside a string. A fault in 'a { c++: 1 }' so leaves the
%%         brace to its object (reported 2026-12-20). An entry stops at '}'
%%         alone, which a body always takes; a value at ']' too, which its
%%         list takes.
skip_entry(CloserSet, #cursor{text = Text, ic = Ic} = C) ->
    case entry_end(Text, Ic, 0, CloserSet) of
        none -> skip_line(C);
        K    -> C#cursor{ic = K}
    end.

entry_end(Text, K, _, _) when K >= byte_size(Text) -> none;
entry_end(Text, K, Depth, CloserSet) ->
    case Text of
        <<_:K/binary, "#", _/binary>>  -> none;
        <<_:K/binary, "//", _/binary>> -> none;
        <<_:K/binary, $", _/binary>>   -> entry_end(Text, string_end(Text, K + 1), Depth, CloserSet);
        <<_:K/binary, B, _/binary>> when B == ${; B == $[ -> entry_end(Text, K + 1, Depth + 1, CloserSet);
        <<_:K/binary, B, _/binary>> when B == $}; B == $] ->
            case Depth == 0 andalso lists:member(B, CloserSet) of
                true  -> K;
                false -> entry_end(Text, K + 1, Depth - 1, CloserSet)
            end;
        _ -> entry_end(Text, K + 1, Depth, CloserSet)
    end.

%% RETURN: integer, the byte offset behind the '"' that closes a string
%%         whose content begins at 'K' -- behind the line's end where none.
string_end(Text, K) when K >= byte_size(Text) -> K + 1;
string_end(Text, K) ->
    case Text of
        <<_:K/binary, $", _/binary>>  -> K + 1;
        <<_:K/binary, $\\, _/binary>> -> string_end(Text, K + 2);
        _                             -> string_end(Text, K + 1)
    end.

%% RETURN: cursor, past the rest of a bare value that is no value -- at the
%%         ',', the closer, the comment or the line's end that ends what
%%         HOCON would read as ONE unquoted string: 'a: xx 1' and the item
%%         '[1 zz]' say one fault, not two (2026-12-20).
skip_unquoted(#cursor{text = Text, ic = Ic} = C) ->
    C#cursor{ic = min(unquoted_end(Text, Ic, 0), byte_size(Text))}.

unquoted_end(Text, K, _) when K >= byte_size(Text) -> K;
unquoted_end(Text, K, Depth) ->
    case Text of
        <<_:K/binary, "#", _/binary>>  -> K;
        <<_:K/binary, "//", _/binary>> -> K;
        <<_:K/binary, $", _/binary>>   -> unquoted_end(Text, string_end(Text, K + 1), Depth);
        <<_:K/binary, B, _/binary>> when B == ${; B == $[ -> unquoted_end(Text, K + 1, Depth + 1);
        <<_:K/binary, B, _/binary>> when B == $}; B == $] ->
            case Depth of
                0 -> K;
                _ -> unquoted_end(Text, K + 1, Depth - 1)
            end;
        <<_:K/binary, $,, _/binary>> when Depth == 0 -> K;
        _ -> unquoted_end(Text, K + 1, Depth)
    end.

%% RETURN: integer >= 0, the number of CHARACTERS of the UTF-8 'Text' -- what
%%         Python's 'len(str)' counts, not the bytes. (The parser takes
%%         nothing of hwut's support.)
char_n(Text) when is_binary(Text) -> length(unicode:characters_to_list(Text)).

%% RETURN: {Line, Column}, file-relative, of the character at the cursor --
%%         past the last line's end where no line remains; {1, 1} for no
%%         text at all.
position(#cursor{n = 0}) -> {1, 1};
position(#cursor{il = I, n = N, lines = Lines}) when I > N ->
    #source_line{line = Line, column_offset = Offset, text = Text} = element(N, Lines),
    {Line, Offset + char_n(Text) + 1};
position(#cursor{il = I, ic = Ic, lines = Lines, text = Text, ascii_f = AsciiF}) ->
    #source_line{line = Line, column_offset = Offset} = element(I, Lines),
    Column = case AsciiF of
                 true  -> Ic;
                 false -> K = min(Ic, byte_size(Text)),
                          <<Prefix:K/binary, _/binary>> = Text,
                          char_n(Prefix) + (Ic - K)
             end,
    {Line, Offset + Column + 1}.

%% RETURN: cursor, with one more fault recorded.
fault(Kind, Position, Message, #cursor{faults = Faults, file = File} = C) ->
    C#cursor{faults = [#hwucon_fault{kind = Kind, file = File, position = Position,
                                    message = iolist_to_binary(Message)} | Faults]}.

%% ------------------------------------------------------------------ parsing
%% RETURN: cursor, its state 'St'.
st(St, C) -> C#cursor{st = St}.

%% RETURN: {Path, Cursor}, the path of the member 'Name' of the object at 'Path':
%%         {k, Key}, {i, Index} of a list, given, the 'given' block, or {'@',
%%         Variant}, a section.
child(Path, Name, #cursor{st = #st{paths = Paths} = St} = C) ->
    case Paths of
        #{{Path, Name} := Id} -> {Id, C};
        _ -> Id = map_size(Paths) + 1,
             {Id, st(St#st{paths = Paths#{{Path, Name} => Id}}, C)}
    end.

%% RETURN: {Il, Ic}, the cursor's place; cursor, at 'Place'.
place(#cursor{il = Il, ic = Ic}) -> {Il, Ic}.
go_to({Il, Ic}, C)               -> (enter(Il, C))#cursor{ic = Ic}.

%% RETURN: {Object, Cursor}, the entries up to 'Terminator' ($} or none for
%%         the end of the text); 'Path' names it from the document. 'Outer' is
%%         what a name of '$"..."' or '!{ ... }' is looked up in, the innermost
%%         first: the objects around it; {self, Key, Node}, the entry of a section
%%         read for 'Key', whose general value is 'Node'; {handed, Object}, a
%%         symbol table handed in.
parse_body(C0, Terminator, Outer, Path) ->
    body(C0, Terminator, #hwucon_object{position = position(C0)}, Outer, #body{path = Path}).

%% RETURN: {Object, Cursor}, 'Object' with the entries up to 'Terminator' --
%%         'Object' is built with its entries reversed: a new one, or one
%%         that stands ('unfinished'): the body then DESCRIBES FURTHER
%%         MEMBERS of it (intend/61 o-10, ruled 2026-12-19).
body(C0, Terminator, Object, Outer, B) ->
    case step_foreign(skip_blank(C0)) of
        {true, C}  -> body(C, Terminator, Object, Outer, B);
        {false, C} -> body_on(C, Terminator, Object, Outer, B)
    end.
body_on(C, Terminator, Object, Outer, B) ->
    case at_end(C) of
        true when Terminator == none ->
            {finished(Object), C};
        true ->
            {finished(Object), fault(syntax, position(C), "unterminated object: '}' missing", C)};
        false ->
            Scope = case B#body.hidden_f of true -> Outer; false -> [Object | Outer] end,
            case peek(C) of
                Terminator -> {finished(Object), skip(1, C)};
                $} -> body(skip(1, fault(syntax, position(C), "unmatched '}'", C)), Terminator, Object, Outer, B);
                $@ when element(1, B#body.form) == rows ->
                      body(after_entry(C, table_section_refused(C, B#body.form), Terminator), Terminator, Object, Outer, B);
                $@ -> {Level, C1} = parse_section(C, owner(Object, B), Scope, B),
                      body(after_entry(C, C1, Terminator), Terminator, Object, Outer, B#body{level = Level});
                _  -> {Object1, C1} = case B#body.section of
                                          none -> parse_entry(C, Object, Scope, B);
                                          _    -> section_entry(C, Object, Scope, B)
                                      end,
                      body(after_entry(C, C1, Terminator), Terminator, Object1, Outer, B)
            end
    end.

%% RETURN: {Object | none, Path}, whose sections stand in the body.
owner(Object, #body{owner = self, path = Path}) -> {Object, Path};
owner(_, #body{owner = Owner})                  -> Owner.

%% RETURN: {Object, Cursor}, one entry of a section read into its body, and its
%%         key noted, to be checked against what the object states
%%         ('check_adapted'). ITS FAULTS ARE SAID HERE, in every reading. In the
%%         first, a value of a section that applies is PICKED for its key where
%%         no deeper section picks one.
section_entry(C, Body, Scope, #body{section = Section} = B) ->
    {Body1, C1} = parse_entry(noted(C, Body, Section, B#body.form), Body, Scope, B),
    case {Section#section.record_f, Body1#hwucon_object.entry_list} of
        {true, [#hwucon_entry{key = Key, node = Node} | Rest]}
          when Rest == Body#hwucon_object.entry_list, not is_record(Node, hwucon_object) ->
            {Member, C2} = child(Section#section.owner_path, {k, Key}, C1),
            #section{body_path = BodyPath, depth = Depth, context = Context} = Section,
            #st{picks = Picks} = St = C2#cursor.st,
            case Picks of
                #{Member := {_, _, Deeper, _, _}} when Deeper >= Depth -> {Body1, C2};
                _ -> Cell = case B#body.form of {cell, _, _} = Form -> Form; _ -> none end,
                     {Body1, st(St#st{picks = Picks#{Member => {place(C), BodyPath, Depth, Context, Cell}}}, C2)}
            end;
        _ -> {Body1, C1}
    end.

%% RETURN: cursor, with the key of the section's entry here noted. ONE MISTAKE,
%%         ONE FAULT: a key stated twice in the section, a path ('a.b') or
%%         'given' -- refused as written -- is not checked against the object too.
%%         'Form': what the entry is -- a cell, a row of a table, none of both.
noted(#cursor{st = #st{mute = 0}} = C, Body, Section, {cell, Key, QuotedF}) ->
    case key_refused(Key, not QuotedF, Body) of
        true  -> C;
        false -> pending(C, Section, Key, peek(C) == ${)
    end;
noted(#cursor{st = #st{mute = 0}} = C, Body, Section, Form) ->
    BareF = peek(C) =/= $",
    case parse_key(C) of
        {none, _} -> C;
        {Key, C1} ->
            %  A key that a foreign character parts from no binder is none: the
            %  entry says that alone (H-83).
            C2 = C1#cursor{ic = gap_end(C1#cursor.text, C1#cursor.ic)},
            LostF    = C2#cursor.ic =/= blank_end(C1#cursor.text, C1#cursor.ic)
                       andalso peek(C2) =/= $: andalso peek(C2) =/= ${,
            case LostF orelse key_refused(Key, BareF, Body) of
                true  -> C;
                false ->
                    %  The columns of a table are passed over, without a word.
                    Ch = case Form == none andalso peek(C2) == $[ of
                             true  -> element(2, parse_head(C2, <<>>));
                             false -> C2
                         end,
                    C3 = case peek(Ch) of
                             $: -> Ch#cursor{ic = gap_end(Ch#cursor.text, Ch#cursor.ic + 1)};
                             _  -> Ch
                         end,
                    pending(C#cursor{foreign_line = C3#cursor.foreign_line}, Section, Key, Form =/= none orelse peek(C3) == ${)
            end
    end;
noted(C, _, _, _) -> C.

%% RETURN: true, the key of a section's entry is not checked against the object:
%%         it is stated twice in the section, or is a path or 'given', bare.
key_refused(Key, BareF, Body) ->
    lists:keymember(Key, #hwucon_entry.key, Body#hwucon_object.entry_list)
    orelse (BareF andalso (dotted_f(Key) orelse Key == <<"given">>)).

%% RETURN: cursor, with 'Key' noted as one the section states, an object's where
%%         'ObjectF' says so.
pending(#cursor{st = #st{pending = Pending} = St} = C, #section{owner_path = OwnerPath}, Key, ObjectF) ->
    st(St#st{pending = [{position(C), length(Pending), OwnerPath, Key, ObjectF} | Pending]}, C).

%% RETURN: cursor, behind the blanks here.
blank_skipped(#cursor{text = Text, ic = Ic} = C) -> C#cursor{ic = blank_end(Text, Ic)}.

%% RETURN: cursor, with a fault for every key a section states that its object
%%         does not state generally, an object as an object and a value as a
%%         value -- the same in every reading. A VARIANT ADAPTS WHAT STANDS
%%         (ruled 2026-12-21, README H-73).
check_adapted(#cursor{st = #st{pending = Pending, general_kind = Kinds}} = C) ->
    Check = fun({Position, _, Path, Key, ObjectF}, {Refused, C0}) ->
                    {Member, C1} = child(Path, {k, Key}, C0),
                    Kind    = maps:get(Member, Kinds, none),
                    UnderF  = maps:is_key(Path, Refused),
                    Refused1 = case ObjectF andalso (UnderF orelse Kind =/= object) of
                                   true  -> Refused#{Member => true};
                                   false -> Refused
                               end,
                    Say = fun(Message) -> {Refused1, fault(syntax, Position, Message, C1)} end,
                    case {Kind, ObjectF} of
                        _ when UnderF   -> {Refused1, C1};
                        {none, _}       -> Say(["'", Key, "': the object states no '", Key, "'; a variant adapts what stands"]);
                        {object, false} -> Say(["'", Key, "' is an object; a variant adapts its members: '", Key, " { ... }'"]);
                        {value, true}   -> Say(["'", Key, "' is a value, not an object; a variant replaces it as a value"]);
                        _               -> {Refused1, C1}
                    end
            end,
    {_, C2} = lists:foldl(Check, {#{}, C}, lists:sort(Pending)),
    C2.

%% RETURN: cursor, where the entry read from 'C' left 'C1' -- at the next
%%         line, with a fault, where something stands on the line after it
%%         that is no ',', comment or '}'. A BLANK NEVER SEPARATES
%%         (intend/61 o-10, ruled 2026-12-19).
after_entry(C, C1, _Terminator) ->
    case (C1#cursor.ic == 0 andalso C1#cursor.il > C#cursor.il) orelse at_end(C1) of
        true  -> C1;                                      % it left its line already
        false ->
            %  A '}' BEHIND A VALUE is no separator's business: it closes
            %  this object, or the body says "unmatched '}'" itself.
            C3 = case step_foreign(C1) of
                     {true, C2} -> case rest_free(C2, $}) of none -> C2; _ -> skip_entry("}", C2) end;
                     _          -> case rest_free(C1, $}) of
                                       none  -> C1;
                                       Found -> skip_entry("}", separator_fault(C1, "a value", Found))
                                   end
                 end,
            case C3#cursor.st#st.mute of 0 -> C3#cursor{foreign_line = 0}; _ -> C3 end
    end.

%% RETURN: cursor, past an item of a list -- with a fault where something
%%         stands after it that is no ',', comment, ']' or '}'.
after_item(C1) ->
    case at_end(C1) of
        true  -> C1;
        false ->
            case step_foreign(C1) of
                {true, C2} ->
                    case rest_free(C2, $]) of
                        none    -> C2;
                        <<"}">> -> C2;
                        _       -> skip_unquoted(C2)
                    end;
                _ -> after_item_on(C1)
            end
    end.
after_item_on(C1) ->
            case rest_free(C1, $]) of
                none     -> C1;
                <<"}">>  -> C1;
                Found    ->
                    %  THE JUNK IS ONE FAULT: stepped over to the next ',', closer
                    %  or line end (python hwucon, 2026-12-20).
                    C2 = separator_fault(C1, "an item", Found),
                    skip_unquoted(C2#cursor{ic = blank_end(C2#cursor.text, C2#cursor.ic)})
            end.

%% RETURN: none, what follows the cursor on its line is a ',', the line's
%%         end, a comment or 'Closer'; else what stands there (binary).
rest_free(#cursor{text = Text, ic = Ic}, Closer) ->
    K = blank_end(Text, Ic),
    case Text of
        <<_:K/binary>>                 -> none;
        <<_:K/binary, "#", _/binary>>  -> none;
        <<_:K/binary, ",", _/binary>>  -> none;
        <<_:K/binary, "//", _/binary>> -> none;
        <<_:K/binary, B, _/binary>> when B == Closer -> none;
        <<_:K/binary, Ch/utf8, _/binary>> -> <<Ch/utf8>>;
        <<_:K/binary, B, _/binary>>    -> <<B>>
    end.

%% RETURN: cursor, with "after <What> stands ',' or the line's end, not ..."
%%         recorded where the stray text begins.
separator_fault(#cursor{text = Text, ic = Ic} = C, What, Found) ->
    fault(syntax, position(C#cursor{ic = blank_end(Text, Ic)}),
          ["after ", What, " stands ',' or the line's end, not ", what_it_is(Found)], C).

%% RETURN: #hwucon_object{}, its entries in written order (collected reversed).
finished(#hwucon_object{entry_list = Entries} = Object) ->
    Object#hwucon_object{entry_list = lists:reverse(Entries)}.

%% RETURN: #hwucon_object{}, an object that stands made ready to be built on:
%%         its entries reversed, as 'body' collects them.
unfinished(#hwucon_object{entry_list = Entries} = Object) ->
    Object#hwucon_object{entry_list = lists:reverse(Entries)}.

%% RETURN: {Object, Cursor}, one 'key: value' pair parsed into 'Object' (the
%%         body's, built reversed); a fault recovers at the next line. 'Scope' is
%%         what is seen from here, 'B' where the entry stands.
parse_entry(C0, Object, Scope, #body{form = {cell, Key, QuotedF}} = B) ->
    %  A CELL of a folded table: its key stands in the table's head, its value
    %  here. All else about it is an entry's affair (README H-86).
    stated(Key, position(C0), QuotedF, C0, C0, Object, Scope, B);
parse_entry(C0, Object, Scope, #body{section = Section, path = AtPath} = B) ->
    KeyPosition = position(C0),
    QuotedF     = peek(C0) == $",
    KeyCol      = C0#cursor.ic,
    case parse_key(C0) of
        {none, C1} -> {Object, skip_entry("}", C1)};
        {<<"include">>, C1} when not QuotedF ->
            %  'include' BARE IS REFUSED, IN QUOTES IT IS A KEY (2026-12-20).
            {Object, skip_entry("}", fault(refused, KeyPosition,
                                     "'include' is not supported: a specification refers to "
                                     "nothing outside its file; a key of that name carries "
                                     "quotes: \"include\"", C1))};
        {Key, C1} ->
            %  Blanks only: a comment between a key and its binder leaves the
            %  key without one.
            %  A FOREIGN CHARACTER IS NAMED AND STEPPED OVER: where the binder
            %  stands behind it, the entry is read on (README H-83).
            {ForeignF, C2} = step_foreign(blank_skipped(C1)),
            #st{around = Around, discard = Discard} = C2#cursor.st,
            VariantsF = Key == <<"variants">> andalso not QuotedF,
            BinderF   = peek(C2) == $: orelse peek(C2) == ${
                        orelse (peek(C2) == $[ andalso (QuotedF orelse Key =/= <<"given">>)),
            Bound = if
                        ForeignF, not BinderF -> {stop, skip_entry("}", C2)};
                        VariantsF             -> true;
                        true                  -> table_binder(Key, QuotedF, KeyCol, B#body.form, C2)
                    end,
            case Bound of
                true ->
                    TopF = AtPath == 0 andalso Section == none andalso Around == [] andalso Discard == 0,
                    {Object, declaration(C2, KeyPosition, TopF)};
                {stop, C3}     -> {Object, C3};
                {ok, C3}       -> stated(Key, KeyPosition, QuotedF, C0, C3, Object, Scope, B);
                {ok, C3, Head} -> stated(Key, KeyPosition, QuotedF, C0, C3, Object, Scope, B#body{head = Head})
            end
    end.

%% RETURN: {Object, Cursor}, 'Object' with what the key 'Key' states: its value
%%         begins at 'C3', its entry began at 'C0'.
stated(Key, KeyPosition, QuotedF, C0, C3, Object, Scope, #body{section = Section, path = AtPath} = B) ->
    case path_of(Key, QuotedF) of
        error ->
            {Object, skip_entry("}", fault(syntax, KeyPosition,
                                     ["'", Key, "' is no path: a name is missing beside a dot"], C3))};
        Path when Section =/= none, length(Path) > 1 orelse (Key == <<"given">> andalso not QuotedF) ->
            {Object, skip_entry("}", fault(syntax, KeyPosition, section_path_message(Key, Path), C3))};
        Path ->
            Entry = {Key, KeyPosition, QuotedF, {place(C0), Scope, AtPath, []}},
            entry_path(Path, Object, true, Scope, Entry, B, C3)
    end.

%% RETURN: as 'binder' -- and {ok, Cursor, Rows}, the key is bound and the
%%         columns of A FOLDED TABLE stood behind it (README H-85). 'Form': the
%%         entry is a row of a table, which is written '<name>: [ ... ]'.
table_binder(Key, QuotedF, KeyCol, {rows, _, _, _, _}, C) ->
    case peek(C) of
        $: ->
            case binder(Key, KeyCol, C) of
                {ok, C1} ->
                    case peek(C1) of
                        $[ -> {ok, C1};
                        _  -> {stop, skip_block("}", fault(syntax, position(C1),
                                                         "a row of a table is written '[ ... ]', a cell per column", C1))}
                    end;
                Stop -> Stop
            end;
        _ ->
            Written = case QuotedF of true -> ["\"", Key, "\""]; false -> Key end,
            {stop, skip_block("}", fault(syntax, position(C), ["a row of a table is written '", Written, ": [ ... ]'"], C))}
    end;
table_binder(Key, QuotedF, KeyCol, _, C) ->
    case peek(C) == $[ andalso (QuotedF orelse Key =/= <<"given">>) of
        true ->
            case parse_head(C, Key) of
                {none, C1} -> {stop, skip_entry("}", C1)};
                {Head, C1} ->
                    case binder(Key, KeyCol, C1) of
                        {ok, C2} -> {ok, C2, Head};
                        Stop     -> Stop
                    end
            end;
        false -> binder(Key, KeyCol, C)
    end.

%% RETURN: {ok, Cursor} at the value, the key bound by ':' or a brace;
%%         {stop, Cursor}, no binder (fault recorded; the cursor where the
%%         parse goes on).
binder(Key, KeyCol, #cursor{text = Text} = C) ->
    case peek(C) of
        $: ->
            {ForeignF, C1} = step_foreign(skip(1, C)),
            case value_missing(Text, C1#cursor.ic) of
                true ->
                    %  A BINDER WITH NO VALUE (intend/61 o-10): nothing is
                    %  written 'null'.
                    C2 = case ForeignF of
                             true  -> C1;
                             false -> fault(syntax, position(C1), "a value is missing after ':'; nothing is written 'null'", C1)
                         end,
                    K = blank_end(Text, C2#cursor.ic),
                    case Text of
                        <<_:K/binary, B, _/binary>> when B == $,; B == $}; B == $] -> {stop, C2#cursor{ic = K}};
                        _ -> {stop, skip_entry("}", C2)}
                    end;
                false -> {ok, skip_space(C1)}
            end;
        ${ -> {ok, C};                                    % a brace binds without a sign
        $= ->
            %  ONLY ':' BINDS (intend/61 o-10, ruled 2026-12-19).
            {stop, skip_entry("}", fault(refused, position(C), "'=' does not exist here: a key is bound with ':'", C))};
        $+ ->
            case peek(C, 1) of
                $= -> {stop, skip_entry("}", fault(refused, position(C), "'+=' does not exist here", C))};
                _  -> {stop, skip_entry("}", stop_fault($+, KeyCol, C))}
            end;
        B when is_integer(B), B =/= $\n ->
            case lists:member(B, ?KEY_STOP) andalso not lists:member(B, ",}]#") of
                true  -> {stop, skip_entry("}", stop_fault(B, KeyCol, C))};
                false -> {stop, skip_entry("}", expected(Key, C))}
            end;
        _ -> {stop, skip_entry("}", expected(Key, C))}
    end.

%% RETURN: cursor, with the fault that 'B' stands in a bare key recorded.
stop_fault(B, KeyCol, #cursor{text = Text} = C) ->
    <<_:KeyCol/binary, Rest/binary>> = Text,
    [Written | _] = binary:split(Rest, [<<":">>, <<"{">>, <<"=">>]),
    fault(syntax, position(C), ["'", B, "' cannot stand in a bare key: a key with it carries quotes: \"",
                                string:trim(Written, both, " \t"), "\""], C).

%% RETURN: true, nothing but blanks, a comment, or a ',', '}' or ']' follows
%%         'I' on the line: a binder stands without its value.
value_missing(Text, I) ->
    K = blank_end(Text, I),
    case Text of
        <<_:K/binary>>                 -> true;
        <<_:K/binary, "//", _/binary>> -> true;
        <<_:K/binary, B, _/binary>>    -> lists:member(B, "#,}]")
    end.

%% RETURN: [Name], the path a key states -- A DOT IN A BARE KEY IS A PATH, as
%%         in HOCON (intend/61 o-10); a key in quotes is one key; error, a
%%         name beside a dot is missing.
path_of(Key, true) -> [Key];
path_of(Key, false) ->
    Path = binary:split(Key, <<".">>, [global]),
    case lists:member(<<>>, Path) of true -> error; false -> Path end.

%% RETURN: iodata, the fault of a path, or of 'given', in a section. A SECTION
%%         ADAPTS ITS OBJECT MEMBER BY MEMBER, an object in it the members of the
%%         object of that name: written as the object is.
section_path_message(_, [_]) -> "'given' stands in no variant section";
section_path_message(Key, Path) ->
    ["a variant section states keys as its object does, not '", Key, "': '", joined(Path, " { "), ": ... }'",
     lists:duplicate(length(Path) - 2, " }")].

%% RETURN: {Object, Cursor}, 'Object' with the member the path 'Path' states
%%         described. 'BuildingF' says 'Object' is the body's, collected
%%         reversed; the objects below stand in written order. The entry is
%%         {Key, KeyPosition, QuotedF, {Place, Scope, Path, Followed}}: where it
%%         began, what was seen from there, the path of the object it stands in,
%%         and the names followed, last first.
entry_path([Name | Rest], Object, BuildingF, Scope, {Key, KeyPosition, QuotedF, {Place, Scope0, Path0, Followed}}, B, C0) ->
    #body{path = Path, section = Section} = B,
    GivenF      = Name == <<"given">> andalso not QuotedF,
    {Member, C} = child(Path, case GivenF of true -> given; false -> {k, Name} end, C0),
    #st{mute = Mute, discard = Discard, apply_f = ApplyF, picks = Picks} = C#cursor.st,
    GeneralF    = Section == none andalso Mute == 0,
    K           = {Key, KeyPosition, QuotedF, {Place, Scope0, Path0, [Name | Followed]}},
    case Picks of
        #{Member := Pick} when ApplyF, not GivenF, Discard == 0, Section == none ->
            C1 = case GeneralF andalso Rest =/= [] of true -> general_kind(Member, object, C); false -> C end,
            overridden(Pick, Member, Object, BuildingF, Scope, K, B, C1);
        _ when Rest == [] ->
            final_member(Name, Object, BuildingF, Scope, K, B#body{path = Member}, GeneralF, C);
        _ when GivenF ->
            Own = case Object#hwucon_object.private of none -> #hwucon_object{position = KeyPosition}; P -> P end,
            {Own1, C1} = entry_path(Rest, Own, false, [Own | Scope], K, B#body{path = Member}, C),
            {Object#hwucon_object{private = Own1}, C1};
        _ ->
            C1 = case GeneralF of true -> general_kind(Member, object, C); false -> C end,
            Step = fun(Child) -> entry_path(Rest, Child, false, [Child | Scope], K, B#body{path = Member}, C1) end,
            case lists:keyfind(Name, #hwucon_entry.key, Object#hwucon_object.entry_list) of
                false ->
                    {Child1, C2} = Step(#hwucon_object{position = KeyPosition}),
                    {added(BuildingF, #hwucon_entry{key = Name, key_position = KeyPosition, node = Child1}, Object), C2};
                #hwucon_entry{node = #hwucon_object{} = Child} ->
                    {Child1, C2} = Step(Child),
                    {replaced(Name, Child1, Object), C2};
                #hwucon_entry{node = Node} ->
                    {Object, skip_entry("}", fault(syntax, KeyPosition,
                                             ["'", Name, "' holds ", kind_text(Node), "; '", Key,
                                              "' cannot describe a member of it"], C1))}
            end
    end.

%% RETURN: cursor, with what an object states generally at 'Member' noted.
general_kind(Member, Kind, #cursor{st = #st{general_kind = Kinds} = St} = C) ->
    st(St#st{general_kind = Kinds#{Member => Kind}}, C).

%% RETURN: {Object, Cursor}, 'Object' with its member 'Name' described: the
%%         'given' block, an object of a section, further members of an object
%%         that stands, or a value. The path of 'B' is the member's.
final_member(<<"given">>, Object, _, Scope, {_, KeyPosition, false, _}, #body{path = Member}, _, C) ->
    %  THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates and
    %  expressions below, part of no result.
    case peek(C) of
        ${ ->
            Own = case Object#hwucon_object.private of
                      none -> #hwucon_object{position = KeyPosition};
                      P    -> unfinished(P)
                  end,
            {Own1, C1} = body(skip(1, C), $}, Own, Scope, #body{path = Member}),
            {Object#hwucon_object{private = Own1}, C1};
        _ ->
            {_, C1} = parse_value(C, false, Scope, 0),
            {Object, fault(syntax, KeyPosition, "'given' holds the keys that templates and expressions "
                                                "name; it is written 'given { ... }'", C1)}
    end;
final_member(Name, Object, BuildingF, Scope0, {Key, KeyPosition, _, _},
             #body{path = Member, section = Section, form = Form, head = Head} = B, GeneralF, C0) ->
    RowF     = is_tuple(Form) andalso element(1, Form) == rows,
    CellF    = is_tuple(Form) andalso element(1, Form) == cell,
    %  AN OBJECT, HOWEVER IT IS WRITTEN: '{ }', a table of named rows, a row.
    BraceF   = peek(C0) == ${ orelse RowF,
    Standing = lists:keyfind(Name, #hwucon_entry.key, Object#hwucon_object.entry_list),
    Stands   = case Standing of #hwucon_entry{node = #hwucon_object{} = O} -> O; _ -> none end,
    Refused  = fun(C1) -> {Object, fault(syntax, KeyPosition,
                                         ["duplicate key '", Key, "'; the first stands, this one is refused"], C1)} end,
    New      = fun(Node, C1) ->
                       {added(BuildingF, #hwucon_entry{key = Name, key_position = KeyPosition, node = Node}, Object), C1}
               end,
    Kind     = fun(ObjectF, C1) when GeneralF -> general_kind(Member, case ObjectF of true -> object; false -> value end, C1);
                  (_, C1)                     -> C1
               end,
    {Scope, Cs} = case Section of
                     none -> {Scope0, C0};
                     _    -> {[{self, Name, general_value(Name, owner(Object, B), Scope0, C0)} | Scope0],
                              st((C0#cursor.st)#st{self_value = none}, C0)}
                 end,
    %  THE OBJECT THAT BEGINS AT THE CURSOR, read by the form it is written in --
    %  'Into' new: a new one.
    Open = fun(Cx0, Into0, Bx) ->
                   Cx   = skip(1, Cx0),
                   Into = case Into0 of new -> #hwucon_object{position = position(Cx)}; _ -> Into0 end,
                   case RowF of
                       true  -> row(Cx, Form, Into, Scope, Bx);
                       false -> body(Cx, $}, Into, Scope, Bx#body{form = Head})
                   end
           end,
    {Twice, C} = row_stated(Form, Member, Cs),
    if
        Twice ->
            %  ONE MISTAKE, ONE FAULT: a row stated twice is refused whole.
            {Object1, C1} = Refused(C),
            {Object1, skip_block("}", C1)};
        Section =/= none, BraceF ->
            %  AN OBJECT IN A SECTION ADAPTS THE MEMBERS of the general object of
            %  its name (ruled 2026-12-21): read as a section of that object.
            {OwnerPath, C1} = child(Section#section.owner_path, {k, Name}, C),
            Into = case Stands of none -> #hwucon_object{position = KeyPosition}; _ -> unfinished(Stands) end,
            {Into1, C2} = Open(C1, Into,
                               #body{path = Member, owner = {none, OwnerPath},
                                     section = Section#section{owner_path = OwnerPath, body_path = Member}}),
            case Standing of
                false                -> New(Into1, C2);
                _ when Stands =/= none -> {replaced(Name, Into1, Object), C2};
                _                    -> Refused(C2)
            end;
        BraceF, Stands =/= none ->
            %  FURTHER MEMBERS OF AN OBJECT THAT STANDS: described, not merged.
            {Child1, C1} = Open(Kind(true, C), unfinished(Stands), #body{path = Member}),
            {replaced(Name, Child1, Object), C1};
        true ->
            Ck   = Kind(BraceF orelse Stands =/= none, C),
            Read = if
                       Head =/= none, not BraceF -> row_list(Ck, Head, Scope, Member);
                       Head =/= none; RowF       -> Open(Ck, new, #body{path = Member});
                       true                      -> parse_value(Ck, CellF, Scope, Member)
                   end,
            case Read of
                %  The value parser has recovered already (line skipped or
                %  cursor at the fault); a second skip here would eat the
                %  NEXT line.
                {none, C1}                      -> {Object, C1};
                {Node, C1} when Standing == false -> New(Node, Kind(is_record(Node, hwucon_object), C1));
                {Node, C1}                      -> Refused(Kind(is_record(Node, hwucon_object), C1))
            end
    end.

%% ------------------------------------------------------------ folded tables
%% RETURN: {true, Cursor}, the member at 'Member' was read as a row of the table
%%         of 'Form' before; {false, Cursor}, it was not, and is noted -- or the
%%         entry is no row, or is read into nothing.
row_stated({rows, Table, _, _, _}, Member, #cursor{st = #st{discard = 0, rows_seen = Seen} = St} = C) ->
    case Seen of
        #{{Table, Member} := _} -> {true, C};
        _                       -> {false, st(St#st{rows_seen = Seen#{{Table, Member} => true}}, C)}
    end;
row_stated(_, _, C) -> {false, C}.

%% RETURN: {Rows, Cursor}, the columns of the folded table 'Key', the cursor on
%%         the '{' or ':' that opens its rows; {none, Cursor}, no table stands
%%         here (fault recorded). A column is a key, written as a key. A COLUMN
%%         THAT IS NONE is a fault, and the rows are read all the same: one
%%         mistake, one fault. Its faults are said only where rows follow:
%%         '[ 1, 2 ]' behind a key is a list whose ':' was forgotten.
parse_head(#cursor{faults = Said} = C0, Key) ->
    head_columns(skip(1, C0#cursor{faults = []}), Key, Said, [], []).

head_columns(C0, Key, Said, Cells, Columns) ->
    case step_foreign(skip_blank(C0)) of
        {true, C}  -> head_columns(C, Key, Said, Cells, Columns);
        {false, C} ->
            case {at_end(C), peek(C)} of
                {true, _} ->
                    {none, fault(syntax, position(C), ["unterminated columns of '", Key, "': ']' missing"], C#cursor{faults = Said})};
                {_, $]} -> head_end(skip(1, C), Key, Said, lists:reverse(Cells));
                {_, First} ->
                    Position = position(C),
                    QuotedF  = First == $",
                    case parse_key(C) of
                        {none, C1} -> head_columns(skip_entry("]", C1), Key, Said, [none | Cells], Columns);
                        {Name, C1} ->
                            C2   = after_cell(C1, "a column", false),
                            Path = case QuotedF of true -> [Name]; false -> binary:split(Name, <<".">>, [global]) end,
                            case column_refused(Name, Path, QuotedF, Columns) of
                                none    -> head_columns(C2, Key, Said, [{cell, Name, QuotedF} | Cells], Columns ++ [{Name, Path}]);
                                Message -> head_columns(fault(syntax, Position, Message, C2), Key, Said, [none | Cells], Columns)
                            end
                    end
            end
    end.

head_end(#cursor{text = Text, ic = Ic} = C0, Key, Said, Cells) ->
    K0 = blank_end(Text, Ic),
    C  = C0#cursor{ic = K0},
    At = fun(I) -> case Text of <<_:I/binary, B, _/binary>> -> B; _ -> none end end,
    K  = case At(K0) of $: -> blank_end(Text, K0 + 1); $[ -> byte_size(Text); _ -> K0 end,
    case At(K) of
        Opener when Opener == ${; Opener == $[ ->
            C1 = case Cells of [] -> fault(syntax, position(C), "a table has a column", C); _ -> C end,
            #cursor{faults = Found, st = #st{tables = N} = St} = C1,
            {{rows, N + 1, Cells, Found =/= [], Opener == $[}, st(St#st{tables = N + 1}, C1#cursor{faults = Found ++ Said})};
        _ ->
            {none, fault(syntax, position(C), ["behind the columns of '", Key, "' stand its rows, '{' or ': ['; a list is written '",
                                               Key, ": [ ... ]'"], C#cursor{faults = Said})}
    end.

%% RETURN: iodata, why the key 'Name', the path 'Path', is no column beside
%%         'Columns' -- {Name, Path} each, in the order written; none, it is one.
column_refused(Name, [First | _] = Path, QuotedF, Columns) ->
    Begins = fun(Longer, Shorter) -> lists:prefix(Shorter, Longer) end,
    Leading = [Column || {_, P} = Column <- Columns, Begins(P, Path)],
    Shorter = lists:keysort(1, [{length(P), Other} || {Other, P} <- Columns, Begins(Path, P)]),
    Same    = fun(Other) -> ["column '", Name, "' and column '", Other, "' state the same member"] end,
    if
        not QuotedF, First == <<"given">>; not QuotedF, First == <<"variants">>; not QuotedF, First == <<"include">> ->
            ["'", Name, "' is no column; a key of that name carries quotes: \"", Name, "\""];
        true ->
            case {lists:member(<<>>, Path), lists:keymember(Path, 2, Columns), Leading, Shorter} of
                {true, _, _, _}             -> ["'", Name, "' is no path: a name is missing beside a dot"];
                {_, true, _, _}             -> ["column '", Name, "' stands twice"];
                %  THE FIRST COLUMN THAT LEADS THROUGH ITS PATH -- or, where none
                %  does, the one whose path is the shortest beginning of it.
                {_, _, [{Other, _} | _], _} -> Same(Other);
                {_, _, _, [{_, Other} | _]} -> Same(Other);
                _                           -> none
            end
    end.

%% RETURN: cursor, past what follows a cell -- or a column, a row: 'What' -- on
%%         its line: a fault where something stands there that is no ',',
%%         comment or ']', the junk stepped over. 'BraceF': a '}' may stand
%%         there, it is its owner's.
after_cell(C1, What, BraceF) ->
    Found = rest_free(C1, $]),
    case step_foreign(C1) of
        {true, C2} ->
            case rest_free(C2, $]) of
                none               -> C2;
                <<"}">> when BraceF -> C2;
                _                  -> skip_unquoted(C2)
            end;
        _ ->
            case Found of
                none               -> C1;
                <<"}">> when BraceF -> C1;
                _ ->
                    C2 = separator_fault(C1, What, Found),
                    skip_unquoted(C2#cursor{ic = blank_end(C2#cursor.text, C2#cursor.ic)})
            end
    end.

%% RETURN: {List, Cursor}, the rows of a folded table up to ']', an object each.
%%         The cursor stands on the '['.
row_list(C0, Rows, Scope, Path) -> row_items(skip(1, C0), Rows, position(C0), [], 0, Scope, Path).

row_items(C0, Rows, Position, Items, N, Scope, Path) ->
    case step_foreign(skip_blank(C0)) of
        {true, C}  -> row_items(C, Rows, Position, Items, N, Scope, Path);
        {false, C} ->
            Done = fun(Cx) -> {#hwucon_list{position = Position, item_list = lists:reverse(Items)}, Cx} end,
            case {at_end(C), peek(C)} of
                {true, _} -> Done(fault(syntax, position(C), "unterminated table: ']' missing", C));
                {_, $}}   -> Done(fault(syntax, position(C), "unterminated table: ']' missing before '}'", C));
                {_, $]}   -> Done(skip(1, C));
                {_, $@}   -> row_items(table_section_refused(C, Rows), Rows, Position, Items, N, Scope, Path);
                {_, $[}   ->
                    C1 = skip(1, C),
                    {Member, Cm}  = child(Path, {i, N}, C1),
                    {Row, C2}     = row(Cm, Rows, #hwucon_object{position = position(C1)}, Scope, #body{path = Member}),
                    C3 = case at_end(C2) orelse (C2#cursor.ic == 0 andalso C2#cursor.il > C1#cursor.il) of
                             true  -> C2;
                             false ->
                                 case {rest_free(C2, $]), foreign_at(C2#cursor.text, blank_end(C2#cursor.text, C2#cursor.ic))} of
                                     {none, _}        -> C2;
                                     {<<"}">>, _}     -> C2;
                                     {Found, none}    ->
                                         Cf = separator_fault(C2, "a row", Found),
                                         skip_unquoted(Cf#cursor{ic = blank_end(Cf#cursor.text, Cf#cursor.ic)});
                                     _                -> C2
                                 end
                         end,
                    row_items(C3, Rows, Position, [Row | Items], N + 1, Scope, Path);
                _ ->
                    Cf = fault(syntax, position(C), "a row of a table is written '[ ... ]', a cell per column", C),
                    row_items(skip_block("]", Cf), Rows, Position, Items, N, Scope, Path)
            end
    end.

%% RETURN: {Object, Cursor}, 'Object' -- built reversed -- with the cells up to
%%         ']' as the members the columns name. The cursor stands behind the
%%         '['. A CELL IS READ BY 'parse_entry', its column as the key: only so
%%         does a variant reach it (README H-86). 'B': where the row stands, as
%%         a body's.
row(C0, {rows, _, _, FaultF, _} = Rows, Object, Outer, B) ->
    {Line, Column} = position(C0),
    row_on(C0, Rows, Object, Outer, B, {Line, Column - 1}, 0, FaultF, C0#cursor.il).

%% 'N' cells are read; 'FaultF': the count is not held against the row; 'Line':
%% the line of the cell read last.
row_on(C0, {rows, _, Cells, HeadFaultF, _} = Rows, Object, Outer, B, Begin, N, FaultF, Line) ->
    case step_foreign(skip_blank(C0)) of
        {true, C}  -> row_on(C, Rows, Object, Outer, B, Begin, N, FaultF, Line);
        {false, C} ->
            Ended = fun(Cx, Fx) ->
                            Lacking = case N < length(Cells) andalso not Fx of
                                          true  -> joined([["'", Key, "'"] || {cell, Key, _} <- lists:nthtail(N, Cells)], ", ");
                                          false -> none
                                      end,
                            case Lacking of
                                none -> {finished(Object), Cx};
                                _    -> {finished(Object), fault(syntax, Begin, ["the row lacks ", Lacking,
                                                                                 "; a cell that holds nothing is written 'null'"], Cx)}
                            end
                    end,
            case peek(C) of
                $] -> Ended(skip(1, C), FaultF);
                _  ->
                    LostF = C#cursor.il > Line andalso row_begins(C, FaultF orelse N >= length(Cells)),
                    case at_end(C) orelse peek(C) == $} orelse LostF of
                        true ->
                            %  THE NEXT ROW, or what holds the table, begins: the ']'
                            %  is missing -- said once, and never where a fault ate it.
                            C1 = case LostF andalso FaultF andalso not HeadFaultF of
                                     true  -> C;
                                     false -> fault(syntax, Begin, "unterminated row: ']' missing", C)
                                 end,
                            Ended(case LostF of true -> go_to({C1#cursor.il, 0}, C1); false -> C1 end, true);
                        false ->
                            {Object1, C1} = cell(C, Rows, Object, Outer, B, N, FaultF),
                            C2 = if
                                     C1#cursor.il == C#cursor.il, C1#cursor.ic == C#cursor.ic -> skip(1, C1);
                                     C1#cursor.faults =:= C#cursor.faults ->
                                         case at_end(C1) of true -> C1; false -> after_cell(C1, "a cell", true) end;
                                     true -> C1
                                 end,
                            row_on(C2, Rows, Object1, Outer, B, Begin, N + 1,
                                   FaultF orelse C2#cursor.faults =/= C#cursor.faults, C#cursor.il)
                    end
            end
    end.

%% RETURN: {Object, Cursor}, 'Object' with the cell at the cursor, the 'N'+1st of
%%         its row, read.
cell(C, {rows, _, Cells, _, _} = Rows, Object, Outer, B, N, FaultF) ->
    Scope = [Object | Outer],
    Cell  = case N < length(Cells) of true -> lists:nth(N + 1, Cells); false -> none end,
    case {peek(C), Cell} of
        {$@, _} -> {Object, table_section_refused(C, Rows)};
        {_, none} ->
            C1 = case N >= length(Cells) andalso not FaultF of
                     true  -> fault(syntax, position(C), ["the row has more cells than the table columns (",
                                                          integer_to_list(length(Cells)), ")"], C);
                     false -> C
                 end,
            %  What stands in no column is read into nothing, without a word.
            {_, C2} = parse_value(C1, true, Scope, 0),
            {Object, C2#cursor{faults = C1#cursor.faults}};
        _ when B#body.section == none -> parse_entry(C, Object, Scope, B#body{form = Cell});
        _                             -> section_entry(C, Object, Scope, B#body{form = Cell})
    end.

%% RETURN: true, what begins at the cursor is the table's next row and no cell:
%%         'key: [' -- or a bare '[' where 'BareF' says that no cell is due:
%%         behind a fault, behind the last column; false, else.
row_begins(C, BareF) ->
    case peek(C) of
        $[  -> BareF;
        eof -> false;
        $\n -> false;
        B when B == $]; B == $}; B == $@; B == $$; B == $!; B == $~; B == ${ -> false;
        _ ->
            case parse_key(C) of
                {none, _} -> false;
                {_, #cursor{text = Text, ic = Ic}} ->
                    K = blank_end(Text, Ic),
                    case Text of
                        <<_:K/binary, $:, _/binary>> ->
                            J = blank_end(Text, K + 1),
                            case Text of <<_:J/binary, $[, _/binary>> -> true; _ -> false end;
                        _ -> false
                    end
            end
    end.

%% RETURN: cursor, past a variant section that stands inside the folded table
%%         'Rows': a fault that names the form that adapts it (README H-86).
table_section_refused(#cursor{text = Text, ic = Ic} = C, {rows, _, _, _, ListF}) ->
    <<_:Ic/binary, $@, Rest/binary>> = Text,
    Named = [$@, binary:part(Rest, 0, section_named_n(Rest, 0))],
    Message = case ListF of
                  true  -> ["a table holds rows only; a variant adapts the list of rows from outside, as a whole: '",
                            Named, " { <table> [ ... ]: [ ... ] }'"];
                  false -> ["a table holds rows only; a variant adapts a cell from outside: '",
                            Named, " { <table> { <row> { <column>: ... } } }'"]
              end,
    skip_block("}]", fault(syntax, position(C), Message, C)).

section_named_n(<<B, Rest/binary>>, N) when B >= $A, B =< $Z; B >= $0, B =< $9; B == $_; B == $. -> section_named_n(Rest, N + 1);
section_named_n(_, N) -> N.

%% RETURN: cursor, past what is left of a faulty entry as 'skip_entry' steps --
%%         and past the '{ }' and '[ ]' it opens, over as many lines as they
%%         take, texts and comments passed over.
skip_block(CloserSet, C) -> skip_block(CloserSet, 0, C).

skip_block(CloserSet, Depth, #cursor{text = Text, ic = Ic} = C) ->
    case at_end(C) of
        true  -> C;
        false ->
            case block_end(Text, Ic, Depth, CloserSet) of
                {at, K}                  -> C#cursor{ic = K};
                {line, D} when D =< 0    -> skip_line(C);
                {line, D}                -> skip_block(CloserSet, D, skip_line(C))
            end
    end.

block_end(Text, K, Depth, _) when K >= byte_size(Text) -> {line, Depth};
block_end(Text, K, Depth, CloserSet) ->
    case Text of
        <<_:K/binary, "#", _/binary>>  -> {line, Depth};
        <<_:K/binary, "//", _/binary>> -> {line, Depth};
        <<_:K/binary, $", _/binary>>   -> block_end(Text, string_end(Text, K + 1), Depth, CloserSet);
        <<_:K/binary, B, _/binary>> when B == ${; B == $[ -> block_end(Text, K + 1, Depth + 1, CloserSet);
        <<_:K/binary, B, _/binary>> when B == $}; B == $] ->
            case Depth == 0 andalso lists:member(B, CloserSet) of
                true  -> {at, K};
                false -> block_end(Text, K + 1, Depth - 1, CloserSet)
            end;
        <<_:K/binary, $,, _/binary>> when Depth =< 0 -> {at, K};
        _ -> block_end(Text, K + 1, Depth, CloserSet)
    end.

%% RETURN: Node, the value that '{Name}' names in the section's entry for 'Name'
%%         (ruled 2026-12-21): what the object states generally ABOVE the section
%%         (H-23) -- or, where the entry is read in the general key's place, the
%%         value standing there; none, none.
general_value(Name, _, _, #cursor{st = #st{self_value = {Name, Held}}}) -> Held;
general_value(Name, {none, _}, Scope, _) ->
    %  An object in a section: its general object is the value the enclosing entry
    %  names, the innermost in scope.
    case [Node || {self, _, Node} <- Scope] of
        [#hwucon_object{} = Stated | _] -> stated_value(Name, Stated);
        _                              -> none
    end;
general_value(Name, {Stated, _}, _, _) -> stated_value(Name, Stated).

stated_value(Name, #hwucon_object{entry_list = Entries}) ->
    case lists:keyfind(Name, #hwucon_entry.key, Entries) of false -> none; #hwucon_entry{node = Node} -> Node end.

%% RETURN: {Object, Cursor}. The entry states the member 'Member' of 'Object',
%%         which a section applying overrides: the statement is read into
%%         nothing -- its faults remain faults -- and, where the member is stated
%%         the first time, THE ENTRY OF THE DEEPEST SECTION THAT APPLIES, the
%%         pick, IS READ HERE, with the scope of this place: every relation below
%%         sees the variant's value (README H-73). Its faults were said where the
%%         section stands; here it is read without a word, '{name}' standing for
%%         the general value.
overridden({PickPlace, BodyPath, Depth, Context, PickCell}, Member, Object, BuildingF, Scope, {_, _, _, {Place, Scope0, Path0, Followed}}, B, C0) ->
    C1 = go_to(Place, C0),
    #st{discard = Discard} = St1 = C1#cursor.st,
    {General, C2} = parse_entry(st(St1#st{discard = Discard + 1}, C1), #hwucon_object{position = position(C1)}, Scope0,
                                #body{path = Path0, form = B#body.form}),
    #st{applied = Applied} = St2 = (C2#cursor.st)#st{discard = Discard},
    case Applied of
        #{Member := _} -> {Object, st(St2, C2)};
        _ ->
            %  THE GENERAL VALUE: the statement just read into nothing holds it,
            %  perhaps down a path.
            Held = lists:foldr(fun(Name, #hwucon_object{} = At) -> stated_value(Name, At); (_, _) -> none end, General, Followed),
            #st{around = Around, mute = Mute} = St2,
            C3 = st(St2#st{applied = Applied#{Member => true}, around = Context, mute = Mute + 1,
                           self_value = {hd(Followed), Held}}, go_to(PickPlace, C2)),
            Section = #section{owner_path = B#body.path, body_path = BodyPath, depth = Depth, context = Context, record_f = false},
            Built   = case BuildingF of true -> Object; false -> unfinished(Object) end,
            {Built1, C4} = parse_entry(C3, Built, Scope, #body{path = BodyPath, owner = {Object, B#body.path}, section = Section,
                                                               form = PickCell}),
            C5 = go_to(place(C2), C4#cursor{faults = C2#cursor.faults}),
            {case BuildingF of true -> Built1; false -> finished(Built1) end,
             st((C5#cursor.st)#st{around = Around, mute = Mute, self_value = none}, C5)}
    end.

%% ------------------------------------------------------- the variant sections
%% RETURN: true, 'Name' holds a dot.
dotted_f(Name) -> binary:match(Name, <<".">>) =/= nomatch.

%% RETURN: binary, the namespace of the variant 'Name': what stands before its
%%         last dot; all of it, where it has none.
namespace_of(Name) ->
    case binary:matches(Name, <<".">>) of
        []   -> Name;
        Dots -> binary:part(Name, 0, element(1, lists:last(Dots)))
    end.

%% RETURN: iodata, the texts, 'Between' between them.
joined(Texts, Between) -> lists:join(Between, Texts).

%% RETURN: binary, the letters, digits and '_' that begin 'Text'.
variant_name(Text) -> binary:part(Text, 0, variant_name_n(Text, 0)).

variant_name_n(<<B, Rest/binary>>, N) when B >= $A, B =< $Z; B >= $a, B =< $z; B >= $0, B =< $9; B == $_ -> variant_name_n(Rest, N + 1);
variant_name_n(_, N) -> N.

%% RETURN: binary, the names parted by dots that begin 'Text' -- 'OS.WINDOWS' of
%%         'OS.WINDOWS {'; <<>>, none does.
section_path(Text) ->
    Name = variant_name(Text),
    N    = byte_size(Name),
    case Text of
        <<_:N/binary, ".", Rest/binary>> when N > 0 ->
            case section_path(Rest) of <<>> -> Name; Further -> <<Name/binary, ".", Further/binary>> end;
        _ -> Name
    end.

%% RETURN: {Word, Cursor}, the variant named behind the '@' here, <<>> where none
%%         is; the cursor behind it and the blanks behind it.
section_word(#cursor{ic = Ic, text = Text} = C) ->
    <<_:Ic/binary, Rest/binary>> = Text,
    Word = section_path(Rest),
    {Word, blank_skipped(C#cursor{ic = Ic + byte_size(Word)})}.

%% RETURN: {Level, Cursor}, the sections of this level with the variant section
%%         '@NAMESPACE.NAME { ... }' here, which is read; its entries belong to
%%         'Owner'. It applies where its variant is read for and every section
%%         around it applies; every section is read for its faults in every
%%         reading (README H-70 .. H-74).
parse_section(C0, Owner, Scope, #body{level = Level} = B) ->
    {ForeignF1, C0a} = step_foreign(skip(1, C0)),
    {Word, C0b}      = section_word(C0a),
    {ForeignF2, C1}  = step_foreign(C0b),
    %  A VARIANT RELATION (ruled 2026-12-21): '@OS.MACOS : @OS.BSD { ... }' --
    %  here MACOS reads as BSD does, and as its own entries say.
    {Base, BasePosition, ForeignF3, C2} =
        case peek(C1) of
            $: -> {ForeignFa, C1a} = step_foreign(blank_skipped(skip(1, C1))),
                  {Named, C1b}     = case peek(C1a) of $@ -> section_word(skip(1, C1a)); _ -> {<<>>, C1a} end,
                  {ForeignFb, C1c} = step_foreign(C1b),
                  {Named, position(C1a), ForeignFa orelse ForeignFb, C1c};
            _  -> {none, none, false, C1}
        end,
    case peek(C2) of
        ${ ->
            C3 = skip(1, C2),
            Wrong = section_wrong(Word, Level, C3),
            case Wrong == none andalso Base =/= none andalso relation_wrong(Word, Base, Level) of
                false when Wrong == none -> section_bodies(Word, Base, position(C0), Owner, Scope, B, C3);
                none                     -> section_bodies(Word, Base, position(C0), Owner, Scope, B, C3);
                false -> refused_section(Word, position(C0), Owner, Scope, B, fault(syntax, position(C0), Wrong, C3));
                Faulty -> section_bodies(Word, none, position(C0), Owner, Scope, B, fault(syntax, BasePosition, Faulty, C3))
            end;
        _ ->
            Shown = case Word of <<>> -> "<NAMESPACE>.<VARIANT>"; _ -> Word end,
            case ForeignF1 orelse ForeignF2 orelse ForeignF3 of
                true  -> {Level, skip_entry("}", C2)};
                false ->
            {Level, skip_entry("}", fault(syntax, position(C2), ["a variant section is written '@", Shown, " { ... }'"], C2))}
            end
    end.

%% RETURN: {Level, Cursor}, the section for 'Word' entered into the level, and
%%         its body read -- after it, in the reading that picks, THE SECTIONS IT
%%         RELATES TO, which apply here as well, beneath it.
section_bodies(Word, Base, Position, Owner, Scope, #body{path = Path, level = Level}, C0) ->
    {BodyPath, C1} = child(Path, {'@', Word}, C0),
    #st{names = Names, apply_f = ApplyF, discard = Discard, around = Around, seen = Seen, triggered = Triggered, mute = Mute} = St
        = C1#cursor.st,
    AppliesF = Discard == 0 andalso lists:member(Word, Names) andalso (Around == [] orelse element(2, hd(Around))),
    RecordF  = AppliesF andalso not ApplyF,
    Context  = [{Word, AppliesF} | Around],
    Level1   = [{Word, place(C1), BodyPath, Base} | Level],
    C2 = st(St#st{around = Context, seen = ordsets:add_element(Word, Seen),
                  triggered = case AppliesF of true -> ordsets:add_element(Word, Triggered); false -> Triggered end}, C1),
    C3 = case RecordF andalso Base =/= none of
             true ->
                 C2a = related(Base, 1, Level1, Position, Owner, Scope, st((C2#cursor.st)#st{mute = Mute + 1}, C2)),
                 st((C2a#cursor.st)#st{mute = Mute}, go_to(place(C1), C2a#cursor{faults = C2#cursor.faults}));
             false -> C2
         end,
    {_, C4} = section_body(#section{owner_path = element(2, Owner), body_path = BodyPath, depth = length(Context),
                                    context = Context, record_f = RecordF}, false, Position, Owner, Scope, C3),
    {Level1, st((C4#cursor.st)#st{around = Around}, C4)}.

%% RETURN: {Level, Cursor}, a section that was refused read for its faults alone.
refused_section(Word, Position, Owner, Scope, #body{path = Path, level = Level}, C0) ->
    {BodyPath, C1} = child(Path, {'@', Word}, C0),
    #st{around = Around} = St = C1#cursor.st,
    Context = [{Word, false} | Around],
    {_, C2} = section_body(#section{owner_path = element(2, Owner), body_path = BodyPath, depth = length(Context),
                                    context = Context, record_f = false}, false, Position, Owner, Scope,
                           st(St#st{around = Context}, C1)),
    {Level, st((C2#cursor.st)#st{around = Around}, C2)}.

%% RETURN: {Object, Cursor}, the entries of the body of 'Section'.
section_body(#section{body_path = BodyPath} = Section, HiddenF, Position, Owner, Scope, C) ->
    body(C, $}, #hwucon_object{position = Position}, Scope,
         #body{path = BodyPath, owner = Owner, section = Section, hidden_f = HiddenF}).

%% RETURN: cursor; the section for 'Base', and those it relates to in turn, read
%%         again, picking, each a step shallower than the one that names it.
related(none, _, _, _, _, _, C) -> C;
related(Base, K, Level, Position, Owner, Scope, #cursor{st = #st{around = Context}} = C) ->
    {_, Place, BodyPath, Further} = lists:keyfind(Base, 1, Level),
    {_, C1} = section_body(#section{owner_path = element(2, Owner), body_path = BodyPath, depth = length(Context) - K / 1000,
                                    context = Context, record_f = true}, true, Position, Owner, Scope, go_to(Place, C)),
    related(Further, K + 1, Level, Position, Owner, Scope, C1).

%% RETURN: iodata, what is wrong with a section for the variant 'Word' at this
%%         place; none, nothing.
section_wrong(<<>>, _, _) -> "'@' alone names no variant: a section is '@<NAMESPACE>.<VARIANT> { ... }'";
section_wrong(Word, Level, #cursor{st = #st{declared = Newest, around = Around}}) ->
    Space    = namespace_of(Word),
    Declared = lists:reverse(Newest),
    KnownF   = lists:member(Word, Declared),
    Root     = fun(Name) -> hd(binary:split(Name, <<".">>)) end,
    Suffix   = <<".", Word/binary>>,
    if
        Space == Word ->
            Full = [["'@", V, "'"] || V <- Declared, byte_size(V) > byte_size(Suffix),
                                      binary:part(V, byte_size(V), -byte_size(Suffix)) == Suffix],
            ["'@", Word, "' names no variant: a section names a variant with its namespace, ",
             case Full of [] -> ["'@<NAMESPACE>.", Word, "'"]; _ -> joined(Full, " or ") end];
        not KnownF ->
            ["'@", Word, "' is not declared",
             case [["@", V] || V <- Declared, dotted_f(V), namespace_of(V) == Space] of
                 []      -> [": 'variants [ ... ]' above declares no namespace '", Space, "'"];
                 Sisters -> ["; '", Space, "' has ", joined(Sisters, ", ")]
             end];
        true ->
            First = case Level of [] -> none; _ -> element(1, lists:last(Level)) end,
            case First =/= none andalso namespace_of(First) =/= Space of
                true ->
                    ["'@", Word, "' stands beside '@", First, "': the sections of one level select within one namespace"];
                false ->
                    case lists:keymember(Word, 1, Level) of
                        true  -> ["'@", Word, "' stands twice at this level"];
                        false ->
                            case [O || {O, _} <- Around, Root(O) == Root(Word)] of
                                [Outer | _] ->
                                    case binary:longest_common_prefix([Word, <<Outer/binary, ".">>]) == byte_size(Outer) + 1 of
                                        true  -> none;
                                        false -> ["'@", Word, "' inside '@", Outer, "' can never apply"]
                                    end;
                                [] -> none
                            end
                    end
            end
    end.

%% RETURN: iodata, what is wrong with the relation of a section for 'Word' to
%%         'Base'; none, nothing.
relation_wrong(Word, <<>>, _) -> ["'@", Word, " :' relates to a section: '@", Word, " : @<NAMESPACE>.<VARIANT> { ... }'"];
relation_wrong(Word, Base, Level) ->
    case {namespace_of(Base) == namespace_of(Word), lists:keymember(Base, 1, Level)} of
        {false, _} -> ["'@", Base, "' lies in another namespace than '@", Word, "': a variant relates to one of its own namespace"];
        {_, false} -> ["'@", Word, " : @", Base, "': no section '@", Base,
                       "' stands above at this level; a variant relates to one stated before it"];
        _          -> none
    end.

%% RETURN: cursor; 'variants [ ... ]' is read (behind the key) -- a tree of names,
%%         '@' before each namespace -- into the declared variants where it is
%%         the text's one declaration at its outermost level ('TopF'); read for
%%         its faults alone, else (README H-70).
declaration(C0, KeyPosition, TopF) ->
    C1 = case peek(C0) of $: -> element(2, step_foreign(blank_skipped(skip(1, C0)))); _ -> C0 end,
    #st{declared_f = DeclaredF} = St = C1#cursor.st,
    case peek(C1) of
        $[ when not TopF ->
            names(["" | []], none, none, false, skip(1, fault(syntax, KeyPosition, "'variants' is declared at the outermost level of a text", C1)));
        $[ when DeclaredF ->
            names([""], none, none, false, skip(1, fault(syntax, KeyPosition, "'variants' is declared once in a text", C1)));
        $[ -> names([""], none, none, true, skip(1, st(St#st{declared_f = true}, C1)));
        _  -> skip_entry("}", fault(syntax, KeyPosition, "'variants' declares the variants of a text: "
                                                        "'variants [ @OS [ WINDOWS, LINUX ] ]'", C1))
    end.

%% RETURN: cursor, behind the declaration. 'Open' are THE LISTS OPEN, innermost
%%         first: the path they declare members of, "" the outermost; 'Last' is
%%         the name just read, none where none was; 'refused' stands for one that
%%         was refused, or is missing. 'Bare' is a namespace whose '[' has not
%%         come yet: {Name, Position}.
names(Open, Last, Bare, KeepF, C0) ->
    case step_foreign(skip_blank(C0)) of
        {true, C}  -> names(Open, Last, Bare, KeepF, C);
        {false, C} -> names_on(Open, Last, Bare, KeepF, C)
    end.
names_on(Open, Last, Bare, KeepF, C1) ->
    Position = position(C1),
    C = case {at_end(C1), Bare, peek(C1)} of
            {false, {Name, At}, B} when B =/= $[ ->
                fault(syntax, At, ["'@", Name, "' declares no variant: '@", Name, " [ <NAME>, ... ]'"], C1);
            _ -> C1
        end,
    case peek(C) of
        eof                        -> fault(syntax, Position, "unterminated declaration: ']' missing", C);
        $] when length(Open) == 1  -> skip(1, C);
        $]                         -> names(tl(Open), none, none, KeepF, skip(1, C));
        $[ when Last == none       ->
            names([refused | Open], none, none, KeepF, skip(1, fault(syntax, Position, "'[' follows a name: '<NAME> [ ... ]'", C)));
        $[                         -> names([Last | Open], none, none, KeepF, skip(1, C));
        Byte ->
            AtF = Byte == $@,
            #cursor{text = Text, ic = Ic} = C2 = case AtF of true -> element(2, step_foreign(skip(1, C))); false -> C end,
            <<_:Ic/binary, Rest/binary>> = Text,
            case variant_name(Rest) of
                <<>> ->
                    Found = peek_text(C2),
                    names(Open, none, none, KeepF,
                          skip(max(1, byte_size(Found)),
                               fault(syntax, Position, [what_it_is(Found), " cannot stand in 'variants [ ... ]'"], C2)));
                Word ->
                    C3 = skip(byte_size(Word), C2),
                    case name_declared(hd(Open), Word, AtF) of
                        {ok, Path} ->
                            Next = case hd(Open) of "" -> {Word, Position}; _ -> none end,
                            names(Open, Path, Next, KeepF, after_name(Position, declared(KeepF, Path, Position, C3)));
                        inside -> names(Open, refused, none, KeepF, after_name(Position, C3));
                        Wrong  -> names(Open, refused, none, KeepF, after_name(Position, fault(syntax, Position, Wrong, C3)))
                    end
            end
    end.

%% RETURN: {ok, Path}, the variant 'Word' declares in the list of 'Prefix';
%%         inside, the list is refused already; iodata, what is wrong with it.
name_declared(refused, _, _) -> inside;
name_declared(Prefix, Word, AtF) ->
    LowerF = lists:any(fun(B) -> B >= $a andalso B =< $z end, binary_to_list(Word)),
    if
        LowerF                  -> ["'", Word, "': a variant is written in capitals, digits and '_'"];
        Prefix == "", not AtF   -> ["'", Word, "': a namespace is written '@", Word, "'"];
        Prefix == ""            -> {ok, Word};
        AtF                     -> ["'@", Word, "': a member is written without '@'"];
        true                    -> {ok, <<Prefix/binary, ".", Word/binary>>}
    end.

%% RETURN: cursor, with 'Path' declared, where 'KeepF' -- or refused, declared
%%         twice. A NAME A TABLE HANDED IN DECLARES TOO is the same name: the
%%         declarations meet, they do not collide.
declared(false, _, _, C) -> C;
declared(true, Path, Position, #cursor{st = #st{own_declared = Own, declared = Declared} = St} = C) ->
    case {lists:member(Path, Own), lists:member(Path, Declared)} of
        {true, _}  -> fault(syntax, Position, ["'@", Path, "' is declared twice"], C);
        {_, true}  -> st(St#st{own_declared = [Path | Own]}, C);
        {_, false} -> st(St#st{own_declared = [Path | Own], declared = [Path | Declared]}, C)
    end.

%% RETURN: cursor; what follows a name on its line is checked.
after_name(Position, #cursor{text = Text} = C0) ->
    #cursor{ic = K} = C = blank_skipped(C0),
    case Text of
        <<_:K/binary, "//", _/binary>>                                                -> C;
        <<_:K/binary, B, _/binary>> when B =/= $,, B =/= $[, B =/= $], B =/= $#          ->
            case foreign_at(Text, K) of
                none -> skip_unquoted(fault(syntax, Position, ["after a name stands ',', '[', ']' or the line's end, not ",
                                                               what_it_is(peek_text(C))], C));
                _    -> C
            end;
        _                                                                             -> C
    end.

%% RETURN: #hwucon_object{}, 'Object' with 'Entry' added -- in front where it
%%         is built reversed, at the end where it stands in written order.
added(true, Entry, #hwucon_object{entry_list = Entries} = Object)  -> Object#hwucon_object{entry_list = [Entry | Entries]};
added(false, Entry, #hwucon_object{entry_list = Entries} = Object) -> Object#hwucon_object{entry_list = Entries ++ [Entry]}.

%% RETURN: #hwucon_object{}, 'Object' with the entry 'Name' holding 'Node'.
replaced(Name, Node, #hwucon_object{entry_list = Entries} = Object) ->
    Entry = lists:keyfind(Name, #hwucon_entry.key, Entries),
    Object#hwucon_object{entry_list = lists:keyreplace(Name, #hwucon_entry.key, Entries, Entry#hwucon_entry{node = Node})}.

%% RETURN: cursor, with the fault that no binder follows the key recorded.
expected(Key, C) ->
    fault(syntax, position(C), ["expected ':' or '{' after key '", Key, "'"], C).

%% RETURN: {Key, Cursor}, the key; {none, Cursor}, no key stands here (fault
%%         recorded). A bare key is HOCON's unquoted text; a key in quotes
%%         is one key.
parse_key(#cursor{text = Text, ic = Ic} = C) ->
    case peek(C) of
        $" ->
            case Text of
                <<_:Ic/binary, "\"\"\"", _/binary>> ->
                    {none, fault(syntax, position(C), "a text of several lines is no key: a key stands in one "
                                                      "pair of double quotes", C)};
                _ ->
                    case parse_quoted(C) of
                        {<<>>, C1} -> {none, fault(syntax, position(C), "a key is not empty", C1)};
                        Read       -> Read
                    end
            end;
        _  ->
            case bare_key(Text, Ic) of
                <<>> -> {none, fault(syntax, position(C), ["expected a key, found ", what_it_is(peek_text(C))], C)};
                Key  ->
                    case Key == <<"$">> orelse all_in(Key, ?OPERATOR_SET) of
                        true  -> {none, fault(syntax, position(C), ["expected a key, found ", what_it_is(Key)], C)};
                        false -> {Key, skip(byte_size(Key), C)}
                    end
            end
    end.

%% RETURN: binary, the bare key that begins at byte 'I' -- HOCON's unquoted
%%         text: up to the first byte of ?KEY_STOP, a foreign character, a '//' or the line's
%%         end, blanks at its end dropped; <<>> where none begins there.
bare_key(Text, I) when I >= byte_size(Text) -> <<>>;
bare_key(Text, I) ->
    <<_:I/binary, Rest/binary>> = Text,
    Key = binary:part(Rest, 0, bare_key_n(Rest, 0)),
    string:trim(Key, trailing, " \t").

%% RETURN: integer, the bytes before the first that ends a bare key, plus 'N'.
bare_key_n(<<"//", _/binary>>, N) -> N;
bare_key_n(<<B, Rest/binary>> = Text, N) ->
    case lists:member(B, ?KEY_STOP) of
        true  -> N;
        false -> case foreign_at(Text, 0) of none -> bare_key_n(Rest, N + 1); _ -> N end
    end;
bare_key_n(<<>>, N) -> N.

%% RETURN: {Node, Cursor}, the value here -- #hwucon_scalar{}, #hwucon_list{}
%%         or #hwucon_object{}; {none, Cursor}, nothing usable stands here
%%         (fault recorded). 'InListF': an empty value is a fault, not
%%         nothing -- in a list there is no key it could belong to. 'Path' names
%%         it from the document.
parse_value(C0, InListF, Scope, Path) ->
    C = skip_space(C0),
    Position = position(C),
    case {peek(C), peek(C, 1)} of
        {${, _}  -> parse_body(skip(1, C), $}, Scope, Path);
        {$[, _}  -> parse_list(skip(1, C), Position, Scope, Path);
        {$~, $[} -> joined_items(skip(2, C), Position, [], 0, false, Scope, Path);
        {$$, $"} -> parse_template(C, Position, Scope);
        {$!, ${} -> parse_derived(C, Position, Scope);
        {$!, $"} -> refused_quoted_expression(C, Position);
        {$", $"} when C#cursor.ic + 2 < byte_size(C#cursor.text) ->
            case peek(C, 2) of
                $" -> scalar(parse_triple_quoted(C), Position);
                _  -> scalar(parse_quoted(C), Position)
            end;
        {$", _}  -> scalar(parse_quoted(C), Position);
        {$$, ${} -> {none, skip_entry("}]", fault(refused, Position, ?SUBSTITUTION_MESSAGE, C))};
        _        -> parse_bare(C, Position, InListF)
    end.

%% RETURN: {Scalar, Cursor} of a read string; {none, Cursor} where none was.
scalar({none, C}, _)          -> {none, C};
scalar({Value, C}, Position) -> {#hwucon_scalar{position = Position, value = Value}, C}.

%% RETURN: {List, Cursor}, the items up to ']'.
parse_list(C, Position, Scope, Path) -> list_items(C, Position, [], 0, Scope, Path).

%% RETURN: {List, Cursor}, the list with the 'N' 'Items' (reversed) and the rest.
list_items(C0, Position, Items, N, Scope, Path) ->
    case step_foreign(skip_blank(C0)) of
        {true, C}  -> list_items(C, Position, Items, N, Scope, Path);
        {false, C} -> list_items_on(C, Position, Items, N, Scope, Path)
    end.
list_items_on(C, Position, Items, N, Scope, Path) ->
    Done = fun(Cx) -> {#hwucon_list{position = Position, item_list = lists:reverse(Items)}, Cx} end,
    case at_end(C) of
        true -> Done(fault(syntax, position(C), "unterminated list: ']' missing", C));
        false ->
            case peek(C) of
                $] -> Done(skip(1, C));
                $, -> list_items(skip(1, C), Position, Items, N, Scope, Path);
                $} ->
                    %  A BRACE CLOSES THE OBJECT AROUND THE LIST: the ']'
                    %  was forgotten. Said once, the brace left to its owner.
                    Done(fault(syntax, position(C), "unterminated list: ']' missing before '}'", C));
                _ ->
                    {Member, Cm} = child(Path, {i, N}, C),
                    case parse_value(Cm, true, Scope, Member) of
                        {none, C1} when C1#cursor.il == C#cursor.il, C1#cursor.ic == C#cursor.ic ->
                            %  NO VALUE READ AND NOTHING CONSUMED: step over
                            %  the character refused, or the loop never ends.
                            list_items(skip(1, C1), Position, Items, N, Scope, Path);
                        {none, C1} -> list_items(C1, Position, Items, N, Scope, Path);
                        {Item, C1} -> list_items(after_item(C1), Position, [Item | Items], N + 1, Scope, Path)
                    end
            end
    end.

%% RETURN: {List, Cursor}, the LIST RELATION '~[ ... ]' (ruled 2026-12-21) with
%%         the 'N' 'Items' (reversed) and the rest: in the order written, every
%%         '{name}' replaced by the items of the LIST the key 'name' holds above
%%         this place; {none, Cursor}, it is faulty (faults recorded). It joins,
%%         and nothing else.
joined_items(C0, Position, Items, N, FaultyF, Scope, Path) ->
    case step_foreign(skip_blank(C0)) of
        {true, C}  -> joined_items(C, Position, Items, N, true, Scope, Path);
        {false, C} -> joined_items_on(C, Position, Items, N, FaultyF, Scope, Path)
    end.
joined_items_on(C, Position, Items, N, FaultyF, Scope, Path) ->
    case peek(C) of
        eof -> {none, fault(syntax, position(C), "unterminated list: ']' missing", C)};
        $}  -> {none, fault(syntax, position(C), "unterminated list: ']' missing before '}'", C)};
        $,  -> joined_items(skip(1, C), Position, Items, N, FaultyF, Scope, Path);
        $] when FaultyF -> {none, skip(1, C)};
        $]  -> {#hwucon_list{position = Position, item_list = lists:reverse(Items)}, skip(1, C)};
        ${  ->
            #cursor{text = Text, il = Il, ic = Ic} = C,
            {More, OkF, C2} = case name_at(Text, Ic, {raw, Il, 0}, C) of
                                  {error, Next, C1}          -> {[], false, C1#cursor{ic = Next}};
                                  {ok, Name, Names, Next, C1} -> joined_name(Name, Names, Scope, position(C), C1#cursor{ic = Next})
                              end,
            C3 = after_item(C2),
            joined_items(C3, Position, lists:reverse(More, Items), N + length(More),
                         FaultyF orelse not OkF orelse C3 =/= C2, Scope, Path);
        _   ->
            {Member, Cm} = child(Path, {i, N}, C),
            case parse_value(Cm, true, Scope, Member) of
                {none, C1} ->
                    C2 = case place(C1) == place(C) of true -> skip(1, C1); false -> C1 end,
                    joined_items(C2, Position, Items, N, true, Scope, Path);
                {Item, C1} ->
                    C2 = after_item(C1),
                    joined_items(C2, Position, [Item | Items], N + 1, FaultyF orelse C2 =/= C1, Scope, Path)
            end
    end.

%% RETURN: {Items, true, Cursor}, those of the list the name stands for; {[],
%%         false, Cursor}, it stands for none (fault recorded).
joined_name(Name, Names, Scope, Position, C) ->
    case lookup(Names, Scope) of
        #hwucon_list{item_list = Items} -> {Items, true, C};
        none -> {[], false, fault(syntax, Position, not_found(Name, Names, Scope), C)};
        Node -> {[], false, fault(syntax, Position, ["'{", Name, "}' holds ", kind_text(Node), "; a list relation joins lists only"], C)}
    end.

%% RETURN: {Text, Cursor}, the text between three double quotes and the next
%%         three, over as many lines as it takes, AS WRITTEN (no escape is
%%         resolved), laid out as a docstring ('cleandoc');
%%         {none, Cursor}, no closing three quotes before the text's end
%%         (fault recorded).
parse_triple_quoted(C0) ->
    Begin = position(C0),
    triple_pieces(skip(3, C0), Begin, []).

%% RETURN: {Text | none, Cursor}, the pieces of the text read on.
triple_pieces(C, Begin, Pieces) ->
    case at_end(C) of
        true ->
            {none, fault(syntax, Begin, "unterminated triple-quoted string: closing '\"\"\"' missing", C)};
        false ->
            #cursor{text = Text, ic = Ic} = C,
            From = min(Ic, byte_size(Text)),
            case binary:match(Text, ?TRIPLE, [{scope, {From, byte_size(Text) - From}}]) of
                {End, 3} ->
                    Piece = binary:part(Text, From, End - From),
                    {cleandoc(lists:join(<<"\n">>, lists:reverse([Piece | Pieces]))),
                     C#cursor{ic = End + 3}};
                nomatch ->
                    triple_pieces(skip_line(C), Begin, [binary:part(Text, From, byte_size(Text) - From) | Pieces])
            end
    end.

%% RETURN: {Text, Cursor}, the string's content, escapes resolved;
%%         {none, Cursor}, it is unterminated at its line's end (fault
%%         recorded). The common case -- no backslash -- is taken in one
%%         step: the closing quote is FOUND, not walked to.
parse_quoted(C) -> parse_quoted(C, false).

%% RETURN: as 'parse_quoted/1' -- with 'RefF' (a template) what stands
%%         between '{' and its '}' AS WRITTEN: there a double quote opens a
%%         key and ends no string (intend/61, ruled 2026-12-19).
parse_quoted(#cursor{text = Text, ic = Ic} = C, RefF) ->
    Begin = position(C),
    case plain_end(Text, Ic + 1, RefF) of
        {ok, End} -> {binary:part(Text, Ic + 1, End - Ic - 1), C#cursor{ic = End + 1}};
        slow      -> quoted(Text, Ic + 1, Begin, [], C, false, RefF)
    end.

%% RETURN: {ok, Index}, the closing quote's index, no backslash before it;
%%         slow, the string must be walked.
plain_end(Text, I, _) when I >= byte_size(Text) -> slow;
plain_end(Text, I, RefF) ->
    case binary:at(Text, I) of
        $"  -> {ok, I};
        $\\ -> slow;
        $\n -> slow;
        ${ when RefF -> slow;
        _   -> plain_end(Text, I + 1, RefF)
    end.

%% RETURN: {Text | none, Cursor}, the string walked from byte 'I' on; none
%%         where it is unterminated, or held a backslash that is no escape
%%         ('FaultyF', fault recorded) -- the cursor behind its quote.
quoted(Text, I, Begin, _Pieces, C, _, _) when I >= byte_size(Text) ->
    {none, fault(syntax, Begin, "unterminated string", C#cursor{ic = I})};
quoted(Text, I, Begin, Pieces, C, FaultyF, RefF) ->
    case binary:at(Text, I) of
        $" when FaultyF -> {none, C#cursor{ic = I + 1}};
        $" -> {iolist_to_binary(lists:reverse(Pieces)), C#cursor{ic = I + 1}};
        $\\ ->
            <<_:(I + 1)/binary, After/binary>> = Text,
            {Escaped, Width} = case After of
                                   <<>>                -> {<<>>, 1};
                                   <<E/utf8, _/binary>> -> {<<E/utf8>>, byte_size(<<E/utf8>>)};
                                   <<B, _/binary>>      -> {<<B>>, 1}
                               end,
            case Escaped of
                <<"n">>  -> quoted(Text, I + 1 + Width, Begin, [<<"\n">> | Pieces], C, FaultyF, RefF);
                <<"t">>  -> quoted(Text, I + 1 + Width, Begin, [<<"\t">> | Pieces], C, FaultyF, RefF);
                <<"\"">> -> quoted(Text, I + 1 + Width, Begin, [Escaped | Pieces], C, FaultyF, RefF);
                <<"\\">> -> quoted(Text, I + 1 + Width, Begin, [Escaped | Pieces], C, FaultyF, RefF);
                <<>>     -> quoted(Text, I + 1 + Width, Begin, Pieces, C, FaultyF, RefF);
                _ ->
                    %  NO ESCAPE: '\q', '\u00e9', 'C:\data' (intend/61 #1).
                    C1 = fault(syntax, place_at(C#cursor.il, I, C),
                               ["'\\", Escaped, "' is no escape; a backslash is written '\\\\'"], C),
                    quoted(Text, I + 1 + Width, Begin, Pieces, C1, true, RefF)
            end;
        ${ when RefF ->
            case Text of
                <<_:I/binary, "{{", _/binary>> -> quoted(Text, I + 2, Begin, [<<"{{">> | Pieces], C, FaultyF, RefF);
                _ ->
                    case reference_end(Text, I) of
                        -1 ->
                            %  NOTHING BEHIND IT CAN BE TOLD from the string
                            %  any more: said once, and the line is left.
                            {none, fault(syntax, place_at(C#cursor.il, I, C),
                                         "'{' opens no name: '}' missing; a brace is written '{{'",
                                         C#cursor{ic = byte_size(Text)})};
                        End -> quoted(Text, End + 1, Begin, [binary:part(Text, I, End + 1 - I) | Pieces], C, FaultyF, RefF)
                    end
            end;
        Byte ->
            quoted(Text, I + 1, Begin, [Byte | Pieces], C, FaultyF, RefF)
    end.

%% RETURN: {Scalar, Cursor}, the bare token here -- a boolean, a number, or
%%         a spelling of nothing; {none, Cursor}, it is none of those (fault
%%         recorded): a string value is written in double quotes.
parse_bare(#cursor{text = Text, ic = Ic} = C, Position, InListF) ->
    Raw0 = token(Text, Ic),
    case sign_apart(Raw0, C) of
        {ok, {range, Message}, C1} -> {none, fault(syntax, Position, Message, C1)};
        {ok, Value, C1} -> {#hwucon_scalar{position = Position, value = Value}, C1};
        no ->
            case Raw0 of
                <<"${", _/binary>> ->
                    {none, skip_entry("}]", fault(refused, position(C), "substitutions '${...}' do not exist here", C))};
                _ ->
                    Raw = case binary:match(Raw0, <<"//">>) of
                              {Cut, 2} -> binary:part(Raw0, 0, Cut);
                              nomatch  -> Raw0
                          end,
                    C1 = skip(byte_size(Raw), C),
                    case Raw of
                        <<>> ->
                            %  NO VALUE STANDS HERE, in a list or behind a key: an
                            %  empty value is no 'null' (python hwucon, 2026-12-20).
                            _ = InListF,
                            {none, skip_unquoted(fault(syntax, Position,
                                                       ["expected a value, found ", what_it_is(peek_text(C1))], C1))};
                        _ ->
                            case retired(Raw) of
                                none -> bare_value(Raw, Position, C1);
                                Remedy ->
                                    {none, skip_unquoted(fault(syntax, Position, ["'", Raw, "' is no value here: write ", Remedy], C1))}
                            end
                    end
            end
    end.

%% RETURN: string, the word to write for a WORD THAT IS NO VALUE ANY MORE
%%         (intend/61 o-10, ruled 2026-12-19): 'yes' and 'no' -- the Norway
%%         problem -- and the other spellings of nothing; none, it is none.
retired(<<"yes">>)   -> "true";
retired(<<"no">>)    -> "false";
retired(<<"nil">>)   -> "null";
retired(<<"none">>)  -> "null";
retired(<<"nihil">>) -> "null";
retired(_)           -> none.

%% RETURN: {Scalar | none, Cursor}, what the bare text 'Raw' says.
bare_value(Raw, Position, C1) ->
                            case interpret(Raw) of
                                not_a_token ->
                                    %  WHAT HOCON READS AS ONE UNQUOTED STRING is one
                                    %  fault, named whole.
                                    C2 = skip_unquoted(C1),
                                    Begin = C1#cursor.ic - byte_size(Raw),
                                    foreign_or(foreign_index(C2#cursor.text, Begin, C2#cursor.ic), C2, fun() ->
                                    Shown = string:trim(binary:part(C2#cursor.text, Begin, C2#cursor.ic - Begin),
                                                        trailing, " \t"),
                                    {none, fault(syntax, Position,
                                                 ["a string is written in double quotes: \"", Shown, "\""], C2)}
                                    end);
                                {range, Message} ->
                                    {none, skip_unquoted(fault(syntax, Position, Message, C1))};
                                Value ->
                                    {#hwucon_scalar{position = Position, value = Value}, C1}
                            end.

%% RETURN: {none, Cursor}, the foreign character at 'I' named; what 'Else' does,
%%         where 'I' is none.
foreign_or(none, _, Else) -> Else();
foreign_or(I, C, _)       -> {none, say_foreign(I, C)}.

%% RETURN: {ok, Number, Cursor}, a lone sign joined to the number after the
%%         blanks behind it; no, it is no such sign.
sign_apart(Sign, #cursor{text = Text, ic = Ic} = C) when Sign == <<"+">>; Sign == <<"-">> ->
    %  A SIGN STANDING APART from its digits: '- 0.12'. The two must make ONE
    %  number: '- -0.12' does not, and is read as what it is.
    From  = blank_end(Text, Ic + 1),
    After = token(Text, From),
    case After =/= <<>> andalso number(After) =/= not_a_token
             andalso number(<<Sign/binary, After/binary>>) of
        false       -> no;
        not_a_token -> no;
        Joined      -> {ok, Joined, C#cursor{ic = From + byte_size(After)}}
    end;
sign_apart(_, _) -> no.

%% RETURN: none, true, false or a number -- what the bare text says;
%%         not_a_token, the text is an unquoted string, which this language
%%         has none of.
interpret(<<"null">>)  -> none;
interpret(<<"true">>)  -> true;
interpret(<<"false">>) -> false;
interpret(Raw) -> number(Raw).

%% RETURN: integer | float, the number the text spells, in whatever radix;
%%         '_' is a visual helper and enters no value; {range, Message}, a
%%         number no value holds (intend/61); not_a_token, the text spells
%%         no number.
number(Raw) ->
    {Sign, Body} = case Raw of
                       <<"-", B/binary>> -> {-1, B};
                       <<"+", B/binary>> -> {1, B};
                       _                 -> {1, Raw}
                   end,
    case Body of
        <<"0", R, Digits/binary>> when R == $r; R == $R ->
            case roman(Digits) of not_a_token -> not_a_token; V -> Sign * V end;
        <<"0", R, Digits/binary>> when R == $x; R == $X -> radix(Raw, Sign, Digits, 16);
        <<"0", R, Digits/binary>> when R == $b; R == $B -> radix(Raw, Sign, Digits, 2);
        <<"0", R, Digits/binary>> when R == $o; R == $O -> radix(Raw, Sign, Digits, 8);
        _ -> decimal(Raw)
    end.

%% RETURN: integer, 'Digits' in 'Radix' -- a 64-BIT PATTERN, two's
%%         complement -- signed; {range, Message} beyond 64 bits or 64-bit
%%         signed; not_a_token, no number.
radix(Raw, Sign, Digits, Radix) ->
    case without_helper(Digits, Radix) of
        none -> not_a_token;
        Text ->
            case binary_to_integer(Text, Radix) of
                P when P >= 1 bsl 64 -> {range, ["'", Raw, "' has more than 64 bits"]};
                P when P > ?INT64_MAX -> signed(Raw, Sign * (P - (1 bsl 64)));
                P                     -> signed(Raw, Sign * P)
            end
    end.

%% RETURN: 'Value' where it lies in 64-bit signed; {range, Message} else.
signed(_, Value) when Value >= ?INT64_MIN, Value =< ?INT64_MAX -> Value;
signed(Raw, _) -> {range, ["'", Raw, "' lies beyond the 64-bit signed integers ", ?RANGE_TEXT]}.

%% RETURN: true, 'Text' is not empty and every byte is one of 'Set'.
all_in(<<>>, _)  -> false;
all_in(Text, Set) -> lists:all(fun(B) -> lists:member(B, Set) end, binary_to_list(Text)).

%% RETURN: iodata, 'Text' named as what it is where a key was expected.
what_it_is(<<"$">>) -> "the template sign '$'";
what_it_is(Text) ->
    case {all_in(Text, ?OPERATOR_SET), all_in(Text, ?DELIMITER_SET)} of
        {true, _} -> ["the operator '", Text, "'"];
        {_, true} -> ["the delimiter '", Text, "'"];
        _         -> ["'", Text, "'"]
    end.

%% RETURN: {Line, Column} of byte 'I' of source line 'Il' -- the column in
%%         characters.
place_at(Il, I, #cursor{lines = Lines}) ->
    #source_line{line = Line, column_offset = Offset, text = Text} = element(Il, Lines),
    K = min(I, byte_size(Text)),
    {Line, Offset + char_n(binary:part(Text, 0, K)) + 1}.

%% ----------------------------------------- '$"..."' and '!{ ... }' (intend/61)
%% RETURN: Node, the value of the key the path 'Path' names, stated ABOVE
%%         this place, looked up from the innermost object outwards -- THE
%%         FIRST NAME decides where the path begins; none where none stands.
lookup(_, []) -> none;
%  In a section's entry '{key}' of its own key: the GENERAL value.
lookup([Key], [{self, Key, Node} | _])       -> Node;
lookup(Path, [{self, _, _} | Outer])         -> lookup(Path, Outer);
lookup(Path, [{handed, Object} | Outer])     -> lookup(Path, [Object | Outer]);
lookup([First | Rest] = Path, [Object | Outer]) ->
    case member(First, Object) of
        false                     -> lookup(Path, Outer);
        #hwucon_entry{node = Node} -> follow(Rest, Node)
    end.

%% RETURN: iodata, the fault for the name 'Name' that no key answers, naming the
%%         symbol tables handed in where the parse has any.
not_found(Name, Path, Scope) ->
    ["'{", Name, "}': no key '", path_text(Path), "' stands above, in this file",
     case [T || {handed, T} <- Scope] of [] -> ""; _ -> ", nor in the symbol tables handed in" end].

%% RETURN: Node, the member the names 'Path' lead to from 'Node'; none.
follow([], Node) -> Node;
follow([Name | Rest], #hwucon_object{} = Object) ->
    case member(Name, Object) of
        false                     -> none;
        #hwucon_entry{node = Node} -> follow(Rest, Node)
    end;
follow(_, _) -> none.

%% RETURN: #hwucon_entry{} | false, the member 'Name' of 'Object': an entry
%%         of it first, then a key of its 'given { }' block.
member(Name, #hwucon_object{entry_list = Entries, private = Private}) ->
    case lists:keyfind(Name, #hwucon_entry.key, Entries) of
        false ->
            case Private of
                none                              -> false;
                #hwucon_object{entry_list = Owned} -> lists:keyfind(Name, #hwucon_entry.key, Owned)
            end;
        Entry -> Entry
    end.

%% RETURN: string, what a node holds, as a fault names it.
kind_text(#hwucon_object{})                     -> "an object";
kind_text(#hwucon_list{})                       -> "a list";
kind_text(#hwucon_scalar{value = none})          -> "nothing";
kind_text(#hwucon_scalar{value = V}) when is_boolean(V) -> "a boolean";
kind_text(#hwucon_scalar{value = V}) when is_integer(V) -> "an integer";
kind_text(#hwucon_scalar{value = V}) when is_float(V)   -> "a float";
kind_text(_)                                    -> "a string".

%% RETURN: {Line, Column} of index 'I' of a template's or an expression's
%%         text: 'Place' is {raw, Il, Byte} -- placed by index -- or {at,
%%         Position}.
place_of({at, Position}, _, _)   -> Position;
place_of({raw, Il, Byte}, I, C) -> place_at(Il, Byte + I, C);
place_of({pieces, Pieces}, I, C) ->
    %  Pieces stand last first: the first whose start lies at or before 'I'.
    {At, Il, Start} = hd([P || {A, _, _} = P <- Pieces, A =< I] ++ [lists:last(Pieces)]),
    place_at(Il, Start + I - At, C).

%% RETURN: integer, the index of the '}' that closes the '{' at byte 'I';
%%         inside the braces a double quote opens a KEY in quotes, which
%%         runs to its own closing quote. -1, it never closes.
reference_end(Text, I) ->
    N = byte_size(Text),
    K = I + 1,
    case K < N andalso binary:at(Text, K) == $" of
        true ->
            case quoted_key_end(Text, K + 1, N) of
                -1 -> -1;
                K2 -> brace_end(Text, K2, N)
            end;
        false -> brace_end(Text, K, N)
    end.

quoted_key_end(_, K, N) when K >= N -> -1;
quoted_key_end(Text, K, N) ->
    case binary:at(Text, K) of
        $"  -> K + 1;
        $\\ -> quoted_key_end(Text, K + 2, N);
        _   -> quoted_key_end(Text, K + 1, N)
    end.

brace_end(_, K, N) when K >= N -> -1;
brace_end(Text, K, N) ->
    case binary:at(Text, K) of
        $} -> K;
        $" -> -1;
        _  -> brace_end(Text, K + 1, N)
    end.

%% RETURN: binary, 'Text' with a string's escapes resolved; error, it holds
%%         a backslash that is no escape, or a double quote.
unescaped(Text) -> unescaped(Text, []).
unescaped(<<>>, Out)                -> iolist_to_binary(lists:reverse(Out));
unescaped(<<"\"", _/binary>>, _)    -> error;
unescaped(<<"\\n", R/binary>>, Out)  -> unescaped(R, [$\n | Out]);
unescaped(<<"\\t", R/binary>>, Out)  -> unescaped(R, [$\t | Out]);
unescaped(<<"\\\"", R/binary>>, Out) -> unescaped(R, [$" | Out]);
unescaped(<<"\\\\", R/binary>>, Out) -> unescaped(R, [$\\ | Out]);
unescaped(<<"\\", _/binary>>, _)    -> error;
unescaped(<<B, R/binary>>, Out)     -> unescaped(R, [B | Out]).

%% RETURN: {ok, Shown, Path, Next, C}, the name between '{' at 'I' and its
%%         '}' as written, the keys it names, and the index behind it;
%%         {error, Next, C}, none stands there (fault recorded) -- 'Next'
%%         the text's end where it never closes. A NAME IS A KEY, WRITTEN AS
%%         A KEY IS WRITTEN (intend/61, ruled 2026-12-19).
name_at(Text, I, Place, C) ->
    case reference_end(Text, I) of
        -1 ->
            {error, byte_size(Text),
             fault(syntax, place_of(Place, I, C), "'{' opens no name: '}' missing; a brace is written '{{'", C)};
        End ->
            Shown = binary:part(Text, I + 1, End - I - 1),
            K     = foreign_index(Text, I + 1, End),
            case K =:= none andalso name_path(Shown) of
                false ->
                    {Code, _} = foreign_at(Text, K),
                    {error, End + 1, fault(syntax, place_of(Place, K, C), foreign_text(Code), C)};
                none -> {error, End + 1,
                         fault(syntax, place_of(Place, I, C),
                               ["'{", Shown, "}' names no key: between the braces stands a key and nothing else"], C)};
                Path -> {ok, Shown, Path, End + 1, C}
            end
    end.

%% RETURN: [Key], the keys the name 'Shown' states; none, it names no key.
name_path(Shown) when byte_size(Shown) >= 2 ->
    case {binary:first(Shown), binary:last(Shown)} of
        {$", $"} ->
            case unescaped(binary:part(Shown, 1, byte_size(Shown) - 2)) of
                error -> none;
                <<>>  -> none;
                Key   -> [Key]
            end;
        _ -> bare_path(Shown)
    end;
name_path(Shown) -> bare_path(Shown).

bare_path(<<>>) -> none;
bare_path(<<B, _/binary>>) when B == $\s; B == $\t -> none;
bare_path(Shown) ->
    case bare_key(Shown, 0) == Shown andalso not all_in(Shown, ?OPERATOR_SET) of
        true  -> path_or_none(binary:split(Shown, <<".">>, [global]));
        false -> none
    end.

path_or_none(Path) ->
    case lists:member(<<>>, Path) of true -> none; false -> Path end.

%% RETURN: iodata, the key a path names, as a fault says it.
path_text(Path) -> lists:join(<<".">>, Path).

%% RETURN: {Scalar | none, Cursor}, the string '$"..."' or '$"""..."""'
%%         spells, every '{name}' replaced by the STRING the key 'name' holds
%%         above; none where faulty (fault recorded). '{{' and '}}' are one
%%         brace.
parse_template(#cursor{il = Il, ic = Ic, faults = Before} = C0, Position, Scope) ->
    C1 = skip(1, C0),
    {Read, C2} = case {peek(C1, 1), peek(C1, 2)} of
                     {$", $"} -> parse_triple_quoted(C1);
                     _        -> parse_quoted(C1, true)
                 end,
    case Read of
        none -> {none, C2};
        Text ->
            RawF = C2#cursor.faults == Before andalso C2#cursor.il == Il
                   andalso C2#cursor.ic - Ic - 3 == byte_size(Text)
                   andalso not ({peek(C1, 1), peek(C1, 2)} == {$", $"}),
            Place = case RawF of true -> {raw, Il, Ic + 2}; false -> {at, Position} end,
            case fill(Text, 0, Place, Scope, [], false, C2) of
                {Out, false, C3} -> {#hwucon_scalar{position = Position, value = iolist_to_binary(Out)}, C3};
                {_, true, C3}    -> {none, C3}
            end
    end.

%% RETURN: {Pieces, FaultyF, Cursor}, the template's text from 'I' on, names
%%         filled in.
fill(Text, I, _, _, Out, FaultyF, C) when I >= byte_size(Text) -> {lists:reverse(Out), FaultyF, C};
fill(Text, I, Place, Scope, Out, FaultyF, C) ->
    case Text of
        <<_:I/binary, "{{", _/binary>> -> fill(Text, I + 2, Place, Scope, [<<"{">> | Out], FaultyF, C);
        <<_:I/binary, "}}", _/binary>> -> fill(Text, I + 2, Place, Scope, [<<"}">> | Out], FaultyF, C);
        <<_:I/binary, "}", _/binary>>  ->
            fill(Text, I + 1, Place, Scope, Out, true,
                 fault(syntax, place_of(Place, I, C), "a lone '}': a brace is written '}}'", C));
        <<_:I/binary, "{", _/binary>>  ->
            case name_at(Text, I, Place, C) of
                {error, Next, C1} -> fill(Text, Next, Place, Scope, Out, true, C1);
                {ok, Name, Path, Next, C1} ->
                    case lookup(Path, Scope) of
                        none ->
                            fill(Text, Next, Place, Scope, Out, true,
                                 fault(syntax, place_of(Place, I, C1),
                                       not_found(Name, Path, Scope), C1));
                        #hwucon_scalar{value = V} when is_binary(V) ->
                            fill(Text, Next, Place, Scope, [V | Out], FaultyF, C1);
                        Node ->
                            fill(Text, Next, Place, Scope, Out, true,
                                 fault(syntax, place_of(Place, I, C1),
                                       ["'{", Name, "}' holds ", kind_text(Node), "; a template fills in strings only"], C1))
                    end
            end;
        <<_:I/binary, Byte, _/binary>> -> fill(Text, I + 1, Place, Scope, [Byte | Out], FaultyF, C)
    end.

%% RETURN: {none, Cursor}; '!"..."', the expression's former spelling, is
%%         refused, naming the one it has now (ruled 2026-12-21); the cursor
%%         steps over it.
refused_quoted_expression(#cursor{text = Line, ic = Ic} = C0, Position) ->
    Next = case expression_end(Line, Ic + 2) of
               End when is_integer(End) -> End + 1;
               _                        -> byte_size(Line)
           end,
    {none, fault(syntax, Position, "an expression is written '!{ ... }', not '!\"...\"'", C0#cursor{ic = Next})}.

%% RETURN: {Scalar | none, Cursor}, the INTEGER '!{ ... }' computes -- '+',
%%         '-', '*' and parentheses over integer literals of any radix and
%%         '{name}' of integer keys above, 64-bit signed at every step; none
%%         where faulty (fault recorded). There is no division. THE BRACES
%%         BOUND IT (ruled 2026-12-21): it closes at the first '}' that
%%         closes no name, on this line or a later one; a line end inside is
%%         a blank.
parse_derived(#cursor{il = Il, ic = Ic} = C0, Position, Scope) ->
    derived_scan(C0#cursor{ic = Ic + 2}, Il, <<>>, [], Position, Scope).

derived_scan(#cursor{n = N} = C, Il, _, _, Position, _) when Il > N ->
    {none, fault(syntax, Position, "unterminated expression: '}' missing", C)};
derived_scan(#cursor{text = Line, ic = Start} = C, Il, Acc, Pieces, Position, Scope) ->
    Pieces1 = [{byte_size(Acc), Il, Start} | Pieces],
    case expression_close(Line, Start) of
        {open, K} ->
            {none, fault(syntax, place_at(Il, K, C), "'{' opens no name: '}' missing", skip_line(C))};
        nomatch ->
            Part = binary:part(Line, Start, byte_size(Line) - Start),
            derived_scan(skip_line(C), Il + 1, <<Acc/binary, Part/binary, $\n>>, Pieces1, Position, Scope);
        End ->
            Part = binary:part(Line, Start, End - Start),
            derived_value(<<Acc/binary, Part/binary>>, Pieces1, C#cursor{ic = End + 1}, Position, Scope)
    end.

derived_value(Text, Pieces, C1, Position, Scope) ->
    D = {Text, {pieces, Pieces}, Scope},
    I0 = d_blank(Text, 0),
    case I0 >= byte_size(Text) of
        true -> {none, d_fault(D, I0, "an expression is empty", C1)};
        false ->
            case d_expression(D, I0, C1) of
                {error, C2} -> {none, C2};
                {ok, Value, I1, C2} ->
                    I2 = d_blank(Text, I1),
                    case I2 < byte_size(Text) of
                        true  -> {none, d_unexpected(D, I2, C2)};
                        false -> {#hwucon_scalar{position = Position, value = Value}, C2}
                    end
            end
    end.

%% RETURN: integer, the index of the '}' that ends the expression from byte
%%         'I' on; nomatch, none on this line; {open, K}, the '{' at 'K'
%%         never closes.
expression_close(Text, I) when I >= byte_size(Text) -> nomatch;
expression_close(Text, I) ->
    case binary:at(Text, I) of
        $} -> I;
        ${ -> case reference_end(Text, I) of
                  -1 -> {open, I};
                  K  -> expression_close(Text, K + 1)
              end;
        _  -> expression_close(Text, I + 1)
    end.

%% RETURN: integer, the index of the double quote that ends the former
%%         spelling '!"..."' from byte 'I' on; nomatch, none ends it;
%%         {open, K}, the '{' at 'K' never closes.
expression_end(Text, I) when I >= byte_size(Text) -> nomatch;
expression_end(Text, I) ->
    case binary:at(Text, I) of
        $" -> I;
        ${ -> case reference_end(Text, I) of
                  -1 -> {open, I};
                  K  -> expression_end(Text, K + 1)
              end;
        _  -> expression_end(Text, I + 1)
    end.

%% RETURN: cursor, with the expression's fault at index 'I' recorded; where a
%%         foreign character stands there, that is the fault (README H-83).
d_fault({Text, Place, _}, I, Message, C) ->
    Said = case foreign_at(Text, I) of {Code, _} -> foreign_text(Code); none -> Message end,
    fault(syntax, place_of(Place, I, C), Said, C).

%% RETURN: integer, the index of the first byte at or after 'I' that is no blank.
d_blank(Text, I) when I < byte_size(Text) ->
    case binary:at(Text, I) of
        B when B == $\s; B == $\t; B == $\n -> d_blank(Text, I + 1);
        _                                  -> I
    end;
d_blank(_, I) -> I.

%% RETURN: cursor, with the fault that the character at 'I' has no place.
d_unexpected({Text, _, _} = D, I, C) when I >= byte_size(Text) -> d_fault(D, I, "the expression ends too early", C);
d_unexpected({Text, _, _} = D, I, C) ->
    case binary:at(Text, I) of
        $/ -> d_fault(D, I, "'/' does not exist here: there is no division", C);
        _  -> <<_:I/binary, Rest/binary>> = Text,
              Char = case Rest of <<Ch/utf8, _/binary>> -> <<Ch/utf8>>; <<B, _/binary>> -> <<B>> end,
              d_fault(D, I, ["'", Char, "' has no place in an expression"], C)
    end.

%% RETURN: {ok, Value, Next, C} where 'Value' lies in 64-bit signed;
%%         {error, C} else (fault recorded at 'At').
d_checked(_, _, Value, Next, C) when Value >= ?INT64_MIN, Value =< ?INT64_MAX -> {ok, Value, Next, C};
d_checked(D, At, _, _, C) ->
    {error, d_fault(D, At, ["the expression leaves the 64-bit signed integers ", ?RANGE_TEXT], C)}.

%% RETURN: {ok, Value, Next, C} of a sum of terms; {error, C}, faulty.
d_expression(D, I, C) ->
    case d_term(D, I, C) of
        {error, _} = E -> E;
        {ok, V, I1, C1} -> d_sum(D, V, I1, C1)
    end.
d_sum({Text, _, _} = D, V, I0, C) ->
    I = d_blank(Text, I0),
    case I < byte_size(Text) andalso binary:at(Text, I) of
        S when S == $+; S == $- ->
            case d_term(D, I + 1, C) of
                {error, _} = E -> E;
                {ok, R, I1, C1} ->
                    case d_checked(D, I, case S of $+ -> V + R; $- -> V - R end, I1, C1) of
                        {ok, V1, I2, C2} -> d_sum(D, V1, I2, C2);
                        E -> E
                    end
            end;
        _ -> {ok, V, I, C}
    end.

%% RETURN: {ok, Value, Next, C} of a product of factors; {error, C}, faulty.
d_term(D, I, C) ->
    case d_factor(D, I, C) of
        {error, _} = E -> E;
        {ok, V, I1, C1} -> d_product(D, V, I1, C1)
    end.
d_product({Text, _, _} = D, V, I0, C) ->
    I = d_blank(Text, I0),
    case I < byte_size(Text) andalso binary:at(Text, I) of
        $* ->
            case d_factor(D, I + 1, C) of
                {error, _} = E -> E;
                {ok, R, I1, C1} ->
                    case d_checked(D, I, V * R, I1, C1) of
                        {ok, V1, I2, C2} -> d_product(D, V1, I2, C2);
                        E -> E
                    end
            end;
        _ -> {ok, V, I, C}
    end.

%% RETURN: {ok, Value, Next, C} of one factor; {error, C}, faulty.
d_factor({Text, Place, Scope} = D, I0, C) ->
    I = d_blank(Text, I0),
    case I < byte_size(Text) andalso binary:at(Text, I) of
        false -> {error, d_unexpected(D, I, C)};
        S when S == $+; S == $- ->
            case d_factor(D, I + 1, C) of
                {ok, V, I1, C1} when S == $- -> d_checked(D, I, -V, I1, C1);
                Other -> Other
            end;
        $( ->
            case d_expression(D, I + 1, C) of
                {error, _} = E -> E;
                {ok, V, I1, C1} ->
                    I2 = d_blank(Text, I1),
                    case I2 < byte_size(Text) andalso binary:at(Text, I2) of
                        $) -> {ok, V, I2 + 1, C1};
                        _  -> {error, d_fault(D, I2, "'(' is not closed: ')' missing", C1)}
                    end
            end;
        ${ ->
            case name_at(Text, I, Place, C) of
                {error, _, C1} -> {error, C1};
                {ok, Name, Path, Next, C1} ->
                    case lookup(Path, Scope) of
                        none -> {error, d_fault(D, I, not_found(Name, Path, element(3, D)), C1)};
                        #hwucon_scalar{value = V} when is_integer(V) -> {ok, V, Next, C1};
                        Node -> {error, d_fault(D, I, ["'{", Name, "}' holds ", kind_text(Node),
                                                       "; an expression computes with integers only"], C1)}
                    end
            end;
        _ ->
            End = literal_end(Text, I),
            case End == I of
                true -> {error, d_unexpected(D, I, C)};
                false ->
                    Raw = binary:part(Text, I, End - I),
                    case number(Raw) of
                        not_a_token      -> {error, d_fault(D, I, ["'", Raw, "' is no integer"], C)};
                        {range, Message} -> {error, d_fault(D, I, Message, C)};
                        V when is_integer(V) -> {ok, V, End, C};
                        _ -> {error, d_fault(D, I, ["'", Raw, "' is a float; an expression computes with integers only"], C)}
                    end
            end
    end.

%% RETURN: integer, the index behind the run of letters, digits, '_' and '.'
%%         from 'I' on.
literal_end(Text, I) when I < byte_size(Text) ->
    case binary:at(Text, I) of
        B when B >= $a, B =< $z; B >= $A, B =< $Z; B >= $0, B =< $9; B == $_; B == $. -> literal_end(Text, I + 1);
        _ -> I
    end;
literal_end(_, I) -> I.

%% RETURN: binary, the text with every '_' removed; none, it carries no
%%         digit, a character that is no digit of 'Radix', or an '_' that
%%         separates nothing.
without_helper(<<>>, _)        -> none;
without_helper(<<"_", _/binary>>, _) -> none;
without_helper(Text, Radix) ->
    case binary:last(Text) == $_ orelse binary:match(Text, <<"__">>) =/= nomatch of
        true  -> none;
        false ->
            Stripped = binary:replace(Text, <<"_">>, <<>>, [global]),
            case Stripped =/= <<>> andalso lists:all(fun(D) -> digit_f(D, Radix) end, binary_to_list(Stripped)) of
                true  -> Stripped;
                false -> none
            end
    end.

%% RETURN: true, the byte 'D' is a digit of the radix; false else.
digit_f(D, 16) -> (D >= $0 andalso D =< $9) orelse (D >= $a andalso D =< $f) orelse (D >= $A andalso D =< $F);
digit_f(D, 8)  -> D >= $0 andalso D =< $7;
digit_f(D, 2)  -> D == $0 orelse D == $1.

-define(DECIMAL_RE, "^[-+]?(?:[0-9](?:_?[0-9])*(?:\\.(?:[0-9](?:_?[0-9])*)?)?|\\.[0-9](?:_?[0-9])*)"
                    "(?:[eE][-+]?[0-9](?:_?[0-9])*)?$").

%% RETURN: integer | float, the decimal the text spells; {range, Message}, a
%%         number no value holds; not_a_token, it spells none.
decimal(Raw) ->
    case re:run(Raw, ?DECIMAL_RE, [{capture, none}]) of
        nomatch -> not_a_token;
        match ->
            Text = binary:replace(Raw, <<"_">>, <<>>, [global]),
            case binary:match(Text, [<<".">>, <<"e">>, <<"E">>]) of
                nomatch -> signed(Raw, binary_to_integer(Text));
                _       -> case to_float(Text) of
                               F when F == inf; F == '-inf' ->
                                   {range, ["'", Raw, "' lies beyond the range of a float"]};
                               F -> F
                           end
            end
    end.

%% RETURN: float, what Python's 'float(Text)' gives for the decimal 'Text'
%%         ('.5', '1e-6', '+7e212' included -- Erlang's own reader wants a
%%         digit on both sides of the point); inf or '-inf' beyond the
%%         double's range.
to_float(Text) ->
    [Sign, Whole, Fraction, Exponent] =
        case re:run(Text, "^([-+]?)([0-9]*)\\.?([0-9]*)(?:[eE]([-+]?[0-9]+))?$",
                    [{capture, all_but_first, binary}]) of
            {match, [S, W, F]}    -> [S, W, F, <<"0">>];
            {match, [S, W, F, E]} -> [S, W, F, E]
        end,
    Mantissa = case {Whole, Fraction} of
                   {<<>>, _} -> <<"0.", Fraction/binary>>;
                   {_, <<>>} -> <<Whole/binary, ".0">>;
                   _         -> <<Whole/binary, ".", Fraction/binary>>
               end,
    Minus = case Sign of <<"-">> -> <<"-">>; _ -> <<>> end,
    ZeroF = binary:replace(<<Whole/binary, Fraction/binary>>, <<"0">>, <<>>, [global]) == <<>>,
    try binary_to_float(<<Minus/binary, Mantissa/binary, "e", Exponent/binary>>)
    catch error:badarg when ZeroF ->
        binary_to_float(<<Minus/binary, "0.0">>);
    error:badarg ->
        %  BEYOND THE DOUBLE: Python's float() says inf; Erlang holds none.
        case Minus of <<"-">> -> '-inf'; _ -> inf end
    end.

-define(ROMAN_RE, "^M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$").

%% RETURN: integer, the number the roman numeral spells; not_a_token, the
%%         text is no roman numeral in the strict form ('IIII', 'VX' are not).
roman(<<>>) -> not_a_token;
roman(Text) ->
    case re:run(Text, ?ROMAN_RE, [{capture, none}]) of
        nomatch -> not_a_token;
        match ->
            {Total, _} = lists:foldl(fun(Char, {T, Previous}) ->
                                             V = roman_value(Char),
                                             {if V < Previous -> T - V; true -> T + V end, max(Previous, V)}
                                     end, {0, 0}, lists:reverse(binary_to_list(Text))),
            Total
    end.

%% RETURN: integer, the value of one roman digit.
roman_value($I) -> 1;    roman_value($V) -> 5;   roman_value($X) -> 10;
roman_value($L) -> 50;   roman_value($C) -> 100; roman_value($D) -> 500;
roman_value($M) -> 1000.

%% ------------------------------------------------------- foreign characters
%% A CHARACTER THAT LOOKS LIKE A BLANK, OR LIKE NOTHING, IS NONE OF THEM (README
%% H-83, ruled 2026-12-22): it ends a token and is a fault where it stands. One
%% fixed list, the same in every parser, never 'string:is_whitespace'.
foreign_ranges() ->
    [{16#0001, 16#0008}, {16#000B, 16#000C}, {16#000E, 16#001F}, {16#007F, 16#00A0},
     {16#00AD, 16#00AD}, {16#061C, 16#061C}, {16#1680, 16#1680}, {16#2000, 16#200B},
     {16#200E, 16#200F}, {16#2028, 16#202F}, {16#205F, 16#2060}, {16#2066, 16#2069},
     {16#3000, 16#3000}, {16#FEFF, 16#FEFF}].

%% RETURN: {Code, Bytes}, the foreign character that begins at byte 'I'; none.
foreign_at(Text, I) ->
    case Text of
        <<_:I/binary, C, _/binary>> when C >= $\s, C < 16#7F -> none;
        <<_:I/binary, C/utf8, _/binary>> ->
            case lists:any(fun({A, B}) -> C >= A andalso C =< B end, foreign_ranges()) of
                true  -> {C, byte_size(<<C/utf8>>)};
                false -> none
            end;
        _ -> none
    end.

%% RETURN: iodata, the fault's message for the foreign character 'Code'.
foreign_text(Code) ->
    io_lib:format("U+~4.16.0B cannot stand outside quotes and comments: a blank is a space or a tab", [Code]).

%% RETURN: integer, the index of the first byte at or after 'I' that begins
%%         neither a blank nor a foreign character.
gap_end(Text, I0) ->
    I = blank_end(Text, I0),
    case foreign_at(Text, I) of
        {_, N} -> gap_end(Text, I + N);
        none   -> I
    end.

%% RETURN: integer, the index of the first foreign character in ['I', 'End')
%%         that stands in no double quotes; none, none does.
foreign_index(_, I, End) when I >= End -> none;
foreign_index(Text, I, End) ->
    case foreign_at(Text, I) of
        none ->
            case binary:at(Text, I) of
                $" -> foreign_index(Text, string_end(Text, I + 1), End);
                _  -> foreign_index(Text, I + 1, End)
            end;
        _ -> I
    end.

%% RETURN: cursor, with the foreign character at byte 'I' of the line recorded as
%%         a fault at its own place -- where the entry being read has named none
%%         on this line yet (README H-83).
say_foreign(_, #cursor{il = Il, foreign_line = Il} = C) -> C;
say_foreign(I, #cursor{il = Il, text = Text, st = #st{mute = Mute}} = C) ->
    {Code, _} = foreign_at(Text, I),
    C1 = fault(syntax, place_at(Il, I, C), foreign_text(Code), C),
    case Mute of
        0 -> C1#cursor{foreign_line = Il};
        _ -> C1
    end.

%% RETURN: {true, Cursor}, a foreign character stood at the cursor, blanks before
%%         it passed over: it is named, and the cursor stands behind it, further
%%         ones and the blanks among them; {false, 'C'}, none did.
step_foreign(#cursor{text = Text, ic = Ic} = C) ->
    K = blank_end(Text, Ic),
    case not at_end(C) andalso foreign_at(Text, K) of
        {_, _} -> {true, (say_foreign(K, C))#cursor{ic = gap_end(Text, K)}};
        _      -> {false, C}
    end.

%% ------------------------------------------------------------------ tokens
%% RETURN: binary, the token from byte 'I' on: up to the first character
%%         that binds, opens, closes or separates, a foreign one, or a blank:
%%         '[^ \t{}\[\]=,:"#]*'. A BLANK IS ' ' OR TAB, as the grammar says
%%         (python hwucon, 2026-12-20).
token(Text, I) when I >= byte_size(Text) -> <<>>;
token(Text, I) ->
    <<_:I/binary, Rest/binary>> = Text,
    binary:part(Rest, 0, token_n(Rest, 0)).

%% RETURN: integer, the bytes of the token at the start of the text, plus 'N'.
token_n(<<C, _/binary>>, N) when C == ${; C == $}; C == $[; C == $]; C == $=; C == $,;
                                 C == $:; C == $"; C == $#; C == $\s; C == $\t -> N;
token_n(<<_, Rest/binary>> = Text, N) ->
    case foreign_at(Text, 0) of none -> token_n(Rest, N + 1); _ -> N end;
token_n(<<>>, N) -> N.

%% RETURN: true, the code 'C' is a blank to Python ('str.isspace'); false.
space_f(C) when C == $\s; C >= $\t, C =< $\r; C >= 16#1c, C =< 16#1f; C == 16#85; C == 16#a0;
                C == 16#1680; C >= 16#2000, C =< 16#200a; C == 16#2028; C == 16#2029;
                C == 16#202f; C == 16#205f; C == 16#3000 -> true;
space_f(_) -> false.

%% RETURN: binary, the UTF-8 'Text' without the blanks at both ends --
%%         Python's 'str.strip()'.
trim(Text) ->
    Chars = unicode:characters_to_list(Text),
    Strip = fun(L) -> lists:dropwhile(fun space_f/1, L) end,
    unicode:characters_to_binary(lists:reverse(Strip(lists:reverse(Strip(Chars))))).

%% RETURN: integer, the index of the first byte at or after 'I' that is no
%%         blank or tab.
blank_end(Text, I) when I < byte_size(Text) ->
    case binary:at(Text, I) of
        B when B == $\s; B == $\t -> blank_end(Text, I + 1);
        _                         -> I
    end;
blank_end(_, I) -> I.

%% RETURN: cursor, past the blanks of the current line -- at the next line
%%         where a comment follows them.
skip_space(#cursor{text = Text, ic = Ic} = C) ->
    I = blank_end(Text, Ic),
    case Text of
        <<_:I/binary, "#", _/binary>>  -> skip_line(C);
        <<_:I/binary, "//", _/binary>> -> skip_line(C);
        _                              -> C#cursor{ic = I}
    end.

%% RETURN: cursor, past blanks, line ends, commas and comments.
skip_blank(#cursor{il = I, n = N} = C) when I > N -> C;
skip_blank(#cursor{text = Text, ic = Ic} = C) ->
    case separator_end(Text, Ic) of
        J when J >= byte_size(Text) -> skip_blank(skip_line(C));
        J ->
            case Text of
                <<_:J/binary, "#", _/binary>>  -> skip_blank(skip_line(C));
                <<_:J/binary, "//", _/binary>> -> skip_blank(skip_line(C));
                _                              -> C#cursor{ic = J}
            end
    end.

%% RETURN: integer, the index of the first byte at or after 'I' that is no
%%         blank, tab or comma.
separator_end(Text, I) when I < byte_size(Text) ->
    case binary:at(Text, I) of
        B when B == $\s; B == $\t; B == $, -> separator_end(Text, I + 1);
        _                                  -> I
    end;
separator_end(_, I) -> I.

%% ------------------------------------------------------------------ layout
%% RETURN: binary, the text laid out as Python's 'inspect.cleandoc' does:
%%         tabs expanded, the indentation common to the lines after the
%%         first removed, the first line's leading blanks removed, empty
%%         lines at both ends dropped.
cleandoc(Text) ->
    Lines = string:split(expandtabs(unicode:characters_to_list(iolist_to_binary(Text))), "\n", all),
    Margin = lists:min([infinity | [length(L) - length(Content)
                                    || L <- tl(Lines), Content <- [string:trim(L, leading, " ")],
                                       Content =/= []]]),
    [First | Rest] = Lines,
    Indented = [string:trim(First, leading, " ")
                | [case Margin of infinity -> L; _ -> lists:nthtail(min(Margin, length(L)), L) end
                   || L <- Rest]],
    Kept = lists:dropwhile(fun(L) -> L == [] end,
                           lists:reverse(lists:dropwhile(fun(L) -> L == [] end, lists:reverse(Indented)))),
    unicode:characters_to_binary(lists:join($\n, Kept)).

%% RETURN: string, 'Chars' with every tab replaced by the blanks to the next
%%         multiple of 8 -- Python's 'str.expandtabs()'.
expandtabs(Chars) -> expandtabs(Chars, 0, []).
expandtabs([], _, Acc) -> lists:reverse(Acc);
expandtabs([$\t | Rest], Column, Acc) ->
    N = 8 - Column rem 8,
    expandtabs(Rest, Column + N, lists:duplicate(N, $\s) ++ Acc);
expandtabs([C | Rest], _, Acc) when C == $\n; C == $\r -> expandtabs(Rest, 0, [C | Acc]);
expandtabs([C | Rest], Column, Acc) -> expandtabs(Rest, Column + 1, [C | Acc]).
