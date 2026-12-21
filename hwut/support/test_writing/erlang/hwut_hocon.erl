%% SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
%%_____________________________________________________________________________
%%
%% PURPOSE: THE HOCON SUBSET OF THE SPECIFICATION LANGUAGE, PARSED INTO THE
%%          ANNOTATED TREE -- the port of 'python/hwut_hocon.py' (its manual:
%%          '../python/README-hwut_hocon.txt'): every key, value and block
%%          carries its file-relative position; faults are collected, the
%%          parse recovers at the next line and never raises.
%%
%%     -include("hwut_hocon.hrl").
%%     Lines = [#source_line{text = T, line = N, column_offset = 0} || ...],
%%     {#hocon_object{entry_list = Entries}, Faults} = hwut_hocon:parse(Lines, <<"f.hocon">>)
%%
%% THE PARSER IS BINARY MATCHING over each line's UTF-8 text: the cursor is
%% a record threaded through every function -- line, byte offset, the faults
%% so far -- and every function returns what it read with the cursor after
%% it. The bytes HOCON gives meaning to are ASCII, so a byte scan never
%% splits a character; a COLUMN is counted in characters, as Python's
%% index is, where a line holds more than ASCII.
%%
%% THE TREE is the records of 'hwut_hocon.hrl'; 'position_text' and
%% 'fault_text' write a position and a fault as Python's '__str__' does.
%%_____________________________________________________________________________
-module(hwut_hocon).
-include("hwut_hocon.hrl").
-export([parse/2, get/2, keys/1, position_text/1, fault_text/1, cleandoc/1, as_unsigned64/1]).

-record(cursor, {lines, n, il = 1, ic = 0, text = <<>>, ascii_f = true,
                 file, faults = []}).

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
%% RETURN: {Object, Faults}: the document -- an #hocon_object{} of every
%%         entry of the outermost level, possibly empty -- and every
%%         #hocon_fault{} found, in the order found; [] on a clean parse.
%%         'LineList' are #source_line{}s; 'File' names the file for faults.
parse(LineList, File) ->
    Lines = list_to_tuple(LineList),
    C0 = enter(1, #cursor{lines = Lines, n = tuple_size(Lines), file = iolist_to_binary(File)}),
    {Document, C} = parse_body(C0, none, []),
    {Document, lists:reverse(C#cursor.faults)}.

%% RETURN: #hocon_entry{}, the entry named 'Key'; none, no such entry.
get(Key, #hocon_object{entry_list = Entries}) ->
    case lists:keyfind(Key, #hocon_entry.key, Entries) of false -> none; Entry -> Entry end.

%% RETURN: [binary], the keys in written order.
keys(#hocon_object{entry_list = Entries}) -> [E#hocon_entry.key || E <- Entries].

%% RETURN: binary, 'line:column'.
position_text({Line, Column}) -> iolist_to_binary(io_lib:format("~b:~b", [Line, Column])).

%% RETURN: binary, 'file:line:column: KIND: message'.
fault_text(#hocon_fault{kind = Kind, file = File, position = Position, message = Message}) ->
    iolist_to_binary([File, ":", position_text(Position), ": ",
                      string:uppercase(atom_to_list(Kind)), ": ", Message]).

%% ------------------------------------------------------------------ cursor
%% RETURN: cursor, at the beginning of line 'I' (1-based; beyond the last:
%%         at the end).
enter(I, #cursor{n = N} = C) when I > N -> C#cursor{il = I, ic = 0, text = <<>>, ascii_f = true};
enter(I, #cursor{lines = Lines} = C) ->
    Text = case {I, (element(I, Lines))#source_line.text} of
               %  A BYTE ORDER MARK before the first line's text is no part
               %  of it (python hwut_hocon, ruled 2026-12-20).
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

%% RETURN: {Line, Column}, file-relative, of the character at the cursor --
%%         past the last line's end where no line remains; {1, 1} for no
%%         text at all.
position(#cursor{n = 0}) -> {1, 1};
position(#cursor{il = I, n = N, lines = Lines}) when I > N ->
    #source_line{line = Line, column_offset = Offset, text = Text} = element(N, Lines),
    {Line, Offset + pytext:char_n(Text) + 1};
position(#cursor{il = I, ic = Ic, lines = Lines, text = Text, ascii_f = AsciiF}) ->
    #source_line{line = Line, column_offset = Offset} = element(I, Lines),
    Column = case AsciiF of
                 true  -> Ic;
                 false -> K = min(Ic, byte_size(Text)),
                          <<Prefix:K/binary, _/binary>> = Text,
                          pytext:char_n(Prefix) + (Ic - K)
             end,
    {Line, Offset + Column + 1}.

%% RETURN: cursor, with one more fault recorded.
fault(Kind, Position, Message, #cursor{faults = Faults, file = File} = C) ->
    C#cursor{faults = [#hocon_fault{kind = Kind, file = File, position = Position,
                                    message = iolist_to_binary(Message)} | Faults]}.

%% ------------------------------------------------------------------ parsing
%% RETURN: {Object, Cursor}, the entries up to 'Terminator' ($} or none for
%%         the end of the text). 'Outer' are the objects around it, the
%%         innermost first: where a name of '$"..."' or '!{ ... }' is looked up.
parse_body(C0, Terminator, Outer) ->
    body(C0, Terminator, #hocon_object{position = position(C0)}, Outer).

%% RETURN: {Object, Cursor}, 'Object' with the entries up to 'Terminator' --
%%         'Object' is built with its entries reversed: a new one, or one
%%         that stands ('unfinished'): the body then DESCRIBES FURTHER
%%         MEMBERS of it (intend/61 o-10, ruled 2026-12-19).
body(C0, Terminator, Object, Outer) ->
    C = skip_blank(C0),
    case at_end(C) of
        true when Terminator == none ->
            {finished(Object), C};
        true ->
            {finished(Object), fault(syntax, position(C), "unterminated object: '}' missing", C)};
        false ->
            case peek(C) of
                Terminator -> {finished(Object), skip(1, C)};
                $} -> body(skip(1, fault(syntax, position(C), "unmatched '}'", C)), Terminator, Object, Outer);
                _  -> {Object1, C1} = parse_entry(C, Object, Outer),
                      body(after_entry(C, C1, Terminator), Terminator, Object1, Outer)
            end
    end.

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
            case rest_free(C1, $}) of
                none  -> C1;
                Found -> skip_entry("}", separator_fault(C1, "a value", Found))
            end
    end.

%% RETURN: cursor, past an item of a list -- with a fault where something
%%         stands after it that is no ',', comment, ']' or '}'.
after_item(C1) ->
    case at_end(C1) of
        true  -> C1;
        false ->
            case rest_free(C1, $]) of
                none     -> C1;
                <<"}">>  -> C1;
                Found    ->
                    %  THE JUNK IS ONE FAULT: stepped over to the next ',', closer
                    %  or line end (python hwut_hocon, 2026-12-20).
                    C2 = separator_fault(C1, "an item", Found),
                    skip_unquoted(C2#cursor{ic = blank_end(C2#cursor.text, C2#cursor.ic)})
            end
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

%% RETURN: #hocon_object{}, its entries in written order (collected reversed).
finished(#hocon_object{entry_list = Entries} = Object) ->
    Object#hocon_object{entry_list = lists:reverse(Entries)}.

%% RETURN: #hocon_object{}, an object that stands made ready to be built on:
%%         its entries reversed, as 'body' collects them.
unfinished(#hocon_object{entry_list = Entries} = Object) ->
    Object#hocon_object{entry_list = lists:reverse(Entries)}.

%% RETURN: {Object, Cursor}, one 'key: value' pair parsed into 'Object' (the
%%         body's, built reversed); a fault recovers at the next line.
parse_entry(C0, Object, Outer) ->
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
            C2 = C1#cursor{ic = blank_end(C1#cursor.text, C1#cursor.ic)},
            case binder(Key, KeyCol, C2) of
                {stop, C3} -> {Object, C3};
                {ok, C3} ->
                    case path_of(Key, QuotedF) of
                        error ->
                            {Object, skip_entry("}", fault(syntax, KeyPosition,
                                                     ["'", Key, "' is no path: a name is missing beside a dot"], C3))};
                        Path ->
                            entry_path(Path, Object, true, Outer, {Key, KeyPosition, QuotedF}, C3)
                    end
            end
    end.

%% RETURN: {ok, Cursor} at the value, the key bound by ':' or a brace;
%%         {stop, Cursor}, no binder (fault recorded; the cursor where the
%%         parse goes on).
binder(Key, KeyCol, #cursor{text = Text} = C) ->
    case peek(C) of
        $: ->
            C1 = skip(1, C),
            case value_missing(Text, C1#cursor.ic) of
                true ->
                    %  A BINDER WITH NO VALUE (intend/61 o-10): nothing is
                    %  written 'null'.
                    C2 = fault(syntax, position(C1), "a value is missing after ':'; nothing is written 'null'", C1),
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
                                trim(Written), "\""], C).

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

%% RETURN: {Object, Cursor}, 'Object' with the member the path 'Path' states
%%         described. 'BuildingF' says 'Object' is the body's, collected
%%         reversed; the objects below stand in written order.
entry_path([Name], Object, BuildingF, Outer, {Key, KeyPosition, QuotedF}, C) ->
    Scope = [Object | Outer],
    case Name == <<"given">> andalso not QuotedF of
        true ->
            %  THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates
            %  and expressions below, part of no result.
            case peek(C) of
                ${ ->
                    Own = case Object#hocon_object.private of
                              none -> #hocon_object{position = KeyPosition};
                              P    -> unfinished(P)
                          end,
                    {Own1, C1} = body(skip(1, C), $}, Own, Scope),
                    {Object#hocon_object{private = Own1}, C1};
                _ ->
                    {_, C1} = parse_value(C, false, Scope),
                    {Object, fault(syntax, KeyPosition, "'given' holds the keys that templates and expressions "
                                                        "name; it is written 'given { ... }'", C1)}
            end;
        false ->
            Standing = lists:keyfind(Name, #hocon_entry.key, Object#hocon_object.entry_list),
            case {peek(C), Standing} of
                {${, #hocon_entry{node = #hocon_object{} = Child}} ->
                    %  FURTHER MEMBERS OF AN OBJECT THAT STANDS: described,
                    %  not merged.
                    {Child1, C1} = body(skip(1, C), $}, unfinished(Child), Scope),
                    {replaced(Name, Child1, Object), C1};
                _ ->
                    case parse_value(C, false, Scope) of
                        %  The value parser has recovered already (line
                        %  skipped or cursor at the fault); a second skip
                        %  here would eat the NEXT line.
                        {none, C1} -> {Object, C1};
                        {_, C1} when Standing =/= false ->
                            {Object, fault(syntax, KeyPosition,
                                           ["duplicate key '", Key, "'; the first stands, this one is refused"], C1)};
                        {Node, C1} ->
                            {added(BuildingF, #hocon_entry{key = Name, key_position = KeyPosition, node = Node}, Object), C1}
                    end
            end
    end;
entry_path([Name | Rest], Object, BuildingF, Outer, {Key, KeyPosition, QuotedF} = K, C) ->
    Inner = [Object | Outer],
    case Name == <<"given">> andalso not QuotedF of
        true ->
            Own = case Object#hocon_object.private of none -> #hocon_object{position = KeyPosition}; P -> P end,
            {Own1, C1} = entry_path(Rest, Own, false, Inner, K, C),
            {Object#hocon_object{private = Own1}, C1};
        false ->
            case lists:keyfind(Name, #hocon_entry.key, Object#hocon_object.entry_list) of
                false ->
                    {Child1, C1} = entry_path(Rest, #hocon_object{position = KeyPosition}, false, Inner, K, C),
                    {added(BuildingF, #hocon_entry{key = Name, key_position = KeyPosition, node = Child1}, Object), C1};
                #hocon_entry{node = #hocon_object{} = Child} ->
                    {Child1, C1} = entry_path(Rest, Child, false, Inner, K, C),
                    {replaced(Name, Child1, Object), C1};
                #hocon_entry{node = Node} ->
                    {Object, skip_entry("}", fault(syntax, KeyPosition,
                                             ["'", Name, "' holds ", kind_text(Node), "; '", Key,
                                              "' cannot describe a member of it"], C))}
            end
    end.

%% RETURN: #hocon_object{}, 'Object' with 'Entry' added -- in front where it
%%         is built reversed, at the end where it stands in written order.
added(true, Entry, #hocon_object{entry_list = Entries} = Object)  -> Object#hocon_object{entry_list = [Entry | Entries]};
added(false, Entry, #hocon_object{entry_list = Entries} = Object) -> Object#hocon_object{entry_list = Entries ++ [Entry]}.

%% RETURN: #hocon_object{}, 'Object' with the entry 'Name' holding 'Node'.
replaced(Name, Node, #hocon_object{entry_list = Entries} = Object) ->
    Entry = lists:keyfind(Name, #hocon_entry.key, Entries),
    Object#hocon_object{entry_list = lists:keyreplace(Name, #hocon_entry.key, Entries, Entry#hocon_entry{node = Node})}.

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
%%         text: up to the first byte of ?KEY_STOP, a '//' or the line's
%%         end, blanks at its end dropped; <<>> where none begins there.
bare_key(Text, I) when I >= byte_size(Text) -> <<>>;
bare_key(Text, I) ->
    <<_:I/binary, Rest/binary>> = Text,
    Key = binary:part(Rest, 0, bare_key_n(Rest, 0)),
    string:trim(Key, trailing, " \t").

%% RETURN: integer, the bytes before the first that ends a bare key, plus 'N'.
bare_key_n(<<"//", _/binary>>, N) -> N;
bare_key_n(<<B, Rest/binary>>, N) ->
    case lists:member(B, ?KEY_STOP) of
        true  -> N;
        false -> bare_key_n(Rest, N + 1)
    end;
bare_key_n(<<>>, N) -> N.

%% RETURN: {Node, Cursor}, the value here -- #hocon_scalar{}, #hocon_list{}
%%         or #hocon_object{}; {none, Cursor}, nothing usable stands here
%%         (fault recorded). 'InListF': an empty value is a fault, not
%%         nothing -- in a list there is no key it could belong to.
parse_value(C0, InListF, Scope) ->
    C = skip_space(C0),
    Position = position(C),
    case {peek(C), peek(C, 1)} of
        {${, _}  -> parse_body(skip(1, C), $}, Scope);
        {$[, _}  -> parse_list(skip(1, C), Position, Scope);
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
scalar({Value, C}, Position) -> {#hocon_scalar{position = Position, value = Value}, C}.

%% RETURN: {List, Cursor}, the items up to ']'.
parse_list(C, Position, Scope) -> list_items(C, Position, [], Scope).

%% RETURN: {List, Cursor}, the list with 'Items' (reversed) and the rest.
list_items(C0, Position, Items, Scope) ->
    C = skip_blank(C0),
    Done = fun(Cx) -> {#hocon_list{position = Position, item_list = lists:reverse(Items)}, Cx} end,
    case at_end(C) of
        true -> Done(fault(syntax, position(C), "unterminated list: ']' missing", C));
        false ->
            case peek(C) of
                $] -> Done(skip(1, C));
                $, -> list_items(skip(1, C), Position, Items, Scope);
                $} ->
                    %  A BRACE CLOSES THE OBJECT AROUND THE LIST: the ']'
                    %  was forgotten. Said once, the brace left to its owner.
                    Done(fault(syntax, position(C), "unterminated list: ']' missing before '}'", C));
                _ ->
                    case parse_value(C, true, Scope) of
                        {none, C1} when C1#cursor.il == C#cursor.il, C1#cursor.ic == C#cursor.ic ->
                            %  NO VALUE READ AND NOTHING CONSUMED: step over
                            %  the character refused, or the loop never ends.
                            list_items(skip(1, C1), Position, Items, Scope);
                        {none, C1} -> list_items(C1, Position, Items, Scope);
                        {Item, C1} -> list_items(after_item(C1), Position, [Item | Items], Scope)
                    end
            end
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
        {ok, Value, C1} -> {#hocon_scalar{position = Position, value = Value}, C1};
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
                            %  empty value is no 'null' (python hwut_hocon, 2026-12-20).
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
                                    Shown = string:trim(binary:part(C2#cursor.text, Begin, C2#cursor.ic - Begin),
                                                        trailing, " \t"),
                                    {none, fault(syntax, Position,
                                                 ["a string is written in double quotes: \"", Shown, "\""], C2)};
                                {range, Message} ->
                                    {none, skip_unquoted(fault(syntax, Position, Message, C1))};
                                Value ->
                                    {#hocon_scalar{position = Position, value = Value}, C1}
                            end.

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
    {Line, Offset + pytext:char_n(binary:part(Text, 0, K)) + 1}.

%% ----------------------------------------- '$"..."' and '!{ ... }' (intend/61)
%% RETURN: Node, the value of the key the path 'Path' names, stated ABOVE
%%         this place, looked up from the innermost object outwards -- THE
%%         FIRST NAME decides where the path begins; none where none stands.
lookup(_, []) -> none;
lookup([First | Rest] = Path, [Object | Outer]) ->
    case member(First, Object) of
        false                     -> lookup(Path, Outer);
        #hocon_entry{node = Node} -> follow(Rest, Node)
    end.

%% RETURN: Node, the member the names 'Path' lead to from 'Node'; none.
follow([], Node) -> Node;
follow([Name | Rest], #hocon_object{} = Object) ->
    case member(Name, Object) of
        false                     -> none;
        #hocon_entry{node = Node} -> follow(Rest, Node)
    end;
follow(_, _) -> none.

%% RETURN: #hocon_entry{} | false, the member 'Name' of 'Object': an entry
%%         of it first, then a key of its 'given { }' block.
member(Name, #hocon_object{entry_list = Entries, private = Private}) ->
    case lists:keyfind(Name, #hocon_entry.key, Entries) of
        false ->
            case Private of
                none                              -> false;
                #hocon_object{entry_list = Owned} -> lists:keyfind(Name, #hocon_entry.key, Owned)
            end;
        Entry -> Entry
    end.

%% RETURN: string, what a node holds, as a fault names it.
kind_text(#hocon_object{})                      -> "an object";
kind_text(#hocon_list{})                        -> "a list";
kind_text(#hocon_scalar{value = none})          -> "nothing";
kind_text(#hocon_scalar{value = V}) when is_boolean(V) -> "a boolean";
kind_text(#hocon_scalar{value = V}) when is_integer(V) -> "an integer";
kind_text(#hocon_scalar{value = V}) when is_float(V)   -> "a float";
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
            case name_path(Shown) of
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
                {Out, false, C3} -> {#hocon_scalar{position = Position, value = iolist_to_binary(Out)}, C3};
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
                                       ["'{", Name, "}': no key '", path_text(Path), "' stands above, in this file"], C1));
                        #hocon_scalar{value = V} when is_binary(V) ->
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
                        false -> {#hocon_scalar{position = Position, value = Value}, C2}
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

%% RETURN: cursor, with the expression's fault at index 'I' recorded.
d_fault({_, Place, _}, I, Message, C) -> fault(syntax, place_of(Place, I, C), Message, C).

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
                        none -> {error, d_fault(D, I, ["'{", Name, "}': no key '", path_text(Path), "' stands above, in this file"], C1)};
                        #hocon_scalar{value = V} when is_integer(V) -> {ok, V, Next, C1};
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

%% ------------------------------------------------------------------ tokens
%% RETURN: binary, the token from byte 'I' on: up to the first character
%%         that binds, opens, closes or separates, or a blank:
%%         '[^ \t{}\[\]=,:"#]*'. A BLANK IS ' ' OR TAB, as the grammar says
%%         (python hwut_hocon, 2026-12-20).
token(Text, I) when I >= byte_size(Text) -> <<>>;
token(Text, I) ->
    <<_:I/binary, Rest/binary>> = Text,
    binary:part(Rest, 0, token_n(Rest, 0)).

%% RETURN: integer, the bytes of the token at the start of the text, plus 'N'.
token_n(<<C, _/binary>>, N) when C == ${; C == $}; C == $[; C == $]; C == $=; C == $,;
                                 C == $:; C == $"; C == $#; C == $\s; C == $\t -> N;
token_n(<<_, Rest/binary>>, N) -> token_n(Rest, N + 1);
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
