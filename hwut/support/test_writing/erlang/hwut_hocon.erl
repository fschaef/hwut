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
    Text = (element(I, Lines))#source_line.text,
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
%%         innermost first: where a name of '$"..."' or '!"..."' is looked up.
parse_body(C0, Terminator, Outer) ->
    body(C0, Terminator, #hocon_object{position = position(C0)}, Outer).

%% RETURN: {Object, Cursor}, 'Object' with the entries up to 'Terminator'.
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
                      body(C1, Terminator, Object1, Outer)
            end
    end.

%% RETURN: #hocon_object{}, its entries in written order (collected reversed).
finished(#hocon_object{entry_list = Entries} = Object) ->
    Object#hocon_object{entry_list = lists:reverse(Entries)}.

%% RETURN: {Object, Cursor}, one 'key = value' pair parsed into 'Object';
%%         a fault recovers at the next line.
parse_entry(C0, #hocon_object{entry_list = Entries} = Object, Outer) ->
    KeyPosition = position(C0),
    case parse_key(C0) of
        {none, C1} -> {Object, skip_line(C1)};
        {<<"include">>, C1} ->
            {Object, skip_line(fault(refused, KeyPosition,
                                     "'include' does not exist here: a specification refers to "
                                     "nothing outside its file", C1))};
        {Key, C1} ->
            C2 = skip_space(C1),
            Bound = case peek(C2) of
                        B when B == $=; B == $: -> {ok, skip_space(skip(1, C2))};
                        ${ -> {ok, C2};                 % a brace binds without a sign
                        $+ -> case peek(C2, 1) of
                                  $= -> {stop, fault(refused, position(C2), "'+=' does not exist here", C2)};
                                  _  -> {stop, expected(Key, C2)}
                              end;
                        _  -> {stop, expected(Key, C2)}
                    end,
            case Bound of
                {stop, C3} -> {Object, skip_line(C3)};
                {ok, C3} ->
                    case parse_value(C3, false, [Object | Outer]) of
                        %  The value parser has recovered already (line
                        %  skipped or cursor at the fault); a second skip
                        %  here would eat the NEXT line.
                        {none, C4} -> {Object, C4};
                        {Node, C4} ->
                            case lists:keymember(Key, #hocon_entry.key, Entries) of
                                true ->
                                    {Object, fault(syntax, KeyPosition,
                                                   ["duplicate key '", Key, "'; the first stands, "
                                                    "this one is refused"], C4)};
                                false ->
                                    Entry = #hocon_entry{key = Key, key_position = KeyPosition, node = Node},
                                    {Object#hocon_object{entry_list = [Entry | Entries]}, C4}
                            end
                    end
            end
    end.

%% RETURN: cursor, with the fault that no binder follows the key recorded.
expected(Key, C) ->
    fault(syntax, position(C), ["expected '=', ':' or '{' after key '", Key, "'"], C).

%% RETURN: {Key, Cursor}, the key; {none, Cursor}, no key stands here (fault
%%         recorded). A key runs to the first character that binds, opens,
%%         closes or separates.
parse_key(C) ->
    case peek(C) of
        $" -> parse_quoted(C);
        _  ->
            case token(C#cursor.text, C#cursor.ic) of
                <<>> -> {none, fault(syntax, position(C), ["expected a key, found ", what_it_is(peek_text(C))], C)};
                Key  ->
                    case Key == <<"$">> orelse all_in(Key, ?OPERATOR_SET) of
                        true  -> {none, fault(syntax, position(C), ["expected a key, found ", what_it_is(Key)], C)};
                        false -> {Key, skip(byte_size(Key), C)}
                    end
            end
    end.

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
        {$!, $"} -> parse_derived(C, Position, Scope);
        {$", $"} when C#cursor.ic + 2 < byte_size(C#cursor.text) ->
            case peek(C, 2) of
                $" -> scalar(parse_triple_quoted(C), Position);
                _  -> scalar(parse_quoted(C), Position)
            end;
        {$", _}  -> scalar(parse_quoted(C), Position);
        {$$, ${} -> {none, skip_line(fault(refused, Position, ?SUBSTITUTION_MESSAGE, C))};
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
                        {Item, C1} -> list_items(C1, Position, [Item | Items], Scope)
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
parse_quoted(#cursor{text = Text, ic = Ic} = C) ->
    Begin = position(C),
    case plain_end(Text, Ic + 1) of
        {ok, End} -> {binary:part(Text, Ic + 1, End - Ic - 1), C#cursor{ic = End + 1}};
        slow      -> quoted(Text, Ic + 1, Begin, [], C, false)
    end.

%% RETURN: {ok, Index}, the closing quote's index, no backslash before it;
%%         slow, the string must be walked.
plain_end(Text, I) when I >= byte_size(Text) -> slow;
plain_end(Text, I) ->
    case binary:at(Text, I) of
        $"  -> {ok, I};
        $\\ -> slow;
        $\n -> slow;
        _   -> plain_end(Text, I + 1)
    end.

%% RETURN: {Text | none, Cursor}, the string walked from byte 'I' on; none
%%         where it is unterminated, or held a backslash that is no escape
%%         ('FaultyF', fault recorded) -- the cursor behind its quote.
quoted(Text, I, Begin, _Pieces, C, _) when I >= byte_size(Text) ->
    {none, fault(syntax, Begin, "unterminated string", C#cursor{ic = I})};
quoted(Text, I, Begin, Pieces, C, FaultyF) ->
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
                <<"n">>  -> quoted(Text, I + 1 + Width, Begin, [<<"\n">> | Pieces], C, FaultyF);
                <<"t">>  -> quoted(Text, I + 1 + Width, Begin, [<<"\t">> | Pieces], C, FaultyF);
                <<"\"">> -> quoted(Text, I + 1 + Width, Begin, [Escaped | Pieces], C, FaultyF);
                <<"\\">> -> quoted(Text, I + 1 + Width, Begin, [Escaped | Pieces], C, FaultyF);
                <<>>     -> quoted(Text, I + 1 + Width, Begin, Pieces, C, FaultyF);
                _ ->
                    %  NO ESCAPE: '\q', '\u00e9', 'C:\data' (intend/61 #1).
                    C1 = fault(syntax, place_at(C#cursor.il, I, C),
                               ["'\\", Escaped, "' is no escape; a backslash is written '\\\\'"], C),
                    quoted(Text, I + 1 + Width, Begin, Pieces, C1, true)
            end;
        Byte ->
            quoted(Text, I + 1, Begin, [Byte | Pieces], C, FaultyF)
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
                    {none, skip_line(fault(refused, position(C), "substitutions '${...}' do not exist here", C))};
                _ ->
                    Raw = case binary:match(Raw0, <<"//">>) of
                              {Cut, 2} -> binary:part(Raw0, 0, Cut);
                              nomatch  -> Raw0
                          end,
                    C1 = skip(byte_size(Raw), C),
                    case Raw of
                        <<>> when InListF ->
                            {none, fault(syntax, Position, ["expected a value, found '", peek_text(C1), "'"], C1)};
                        <<>> ->
                            {#hocon_scalar{position = Position, value = none}, C1};   % empty: nothing
                        _ ->
                            case interpret(Raw) of
                                not_a_token ->
                                    {none, fault(syntax, Position,
                                                 ["a string is written in double quotes: \"", Raw, "\""], C1)};
                                {range, Message} ->
                                    {none, fault(syntax, Position, Message, C1)};
                                Value ->
                                    {#hocon_scalar{position = Position, value = Value}, C1}
                            end
                    end
            end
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
interpret(Raw) when Raw == <<"null">>; Raw == <<"nil">>; Raw == <<"none">>; Raw == <<"nihil">> -> none;
interpret(Raw) when Raw == <<"true">>;  Raw == <<"yes">> -> true;
interpret(Raw) when Raw == <<"false">>; Raw == <<"no">>  -> false;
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

%% ----------------------------------------- '$"..."' and '!"..."' (intend/61)
%% RETURN: Node, the value of the key 'Name' stated ABOVE this place, looked
%%         up from the innermost object outwards; none where none stands.
lookup(_, []) -> none;
lookup(Name, [#hocon_object{entry_list = Entries} | Outer]) ->
    case lists:keyfind(Name, #hocon_entry.key, Entries) of
        false -> lookup(Name, Outer);
        Entry -> Entry#hocon_entry.node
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
place_of({raw, Il, Byte}, I, C) -> place_at(Il, Byte + I, C).

%% RETURN: {ok, Name, Next, C}, the key between '{' at 'I' and its '}', and
%%         the index behind it; {error, Next, C}, none stands there (fault
%%         recorded) -- 'Next' the text's end where it never closes.
name_at(Text, I, Place, C) ->
    case binary:match(Text, <<"}">>, [{scope, {I + 1, byte_size(Text) - I - 1}}]) of
        nomatch ->
            {error, byte_size(Text),
             fault(syntax, place_of(Place, I, C), "'{' opens no name: '}' missing; a brace is written '{{'", C)};
        {End, 1} ->
            Name = binary:part(Text, I + 1, End - I - 1),
            case Name =/= <<>> andalso token(Name, 0) == Name andalso not all_in(Name, ?OPERATOR_SET) of
                true  -> {ok, Name, End + 1, C};
                false -> {error, End + 1,
                          fault(syntax, place_of(Place, I, C),
                                ["'{", Name, "}' names no key: between the braces stands a key and nothing else"], C)}
            end
    end.

%% RETURN: {Scalar | none, Cursor}, the string '$"..."' or '$"""..."""'
%%         spells, every '{name}' replaced by the STRING the key 'name' holds
%%         above; none where faulty (fault recorded). '{{' and '}}' are one
%%         brace.
parse_template(#cursor{il = Il, ic = Ic, faults = Before} = C0, Position, Scope) ->
    C1 = skip(1, C0),
    {Read, C2} = case {peek(C1, 1), peek(C1, 2)} of
                     {$", $"} -> parse_triple_quoted(C1);
                     _        -> parse_quoted(C1)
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
                {ok, Name, Next, C1} ->
                    case lookup(Name, Scope) of
                        none ->
                            fill(Text, Next, Place, Scope, Out, true,
                                 fault(syntax, place_of(Place, I, C1),
                                       ["'{", Name, "}': no key '", Name, "' stands above, in this file"], C1));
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

%% RETURN: {Scalar | none, Cursor}, the INTEGER '!"..."' computes -- '+',
%%         '-', '*' and parentheses over integer literals of any radix and
%%         '{name}' of integer keys above, 64-bit signed at every step; none
%%         where faulty (fault recorded). There is no division.
parse_derived(#cursor{text = Line, il = Il, ic = Ic} = C0, Position, Scope) ->
    case binary:match(Line, <<"\"">>, [{scope, {Ic + 2, byte_size(Line) - Ic - 2}}]) of
        nomatch ->
            {none, fault(syntax, Position, "unterminated expression", C0#cursor{ic = byte_size(Line)})};
        {End, 1} ->
            Text = binary:part(Line, Ic + 2, End - Ic - 2),
            C1 = C0#cursor{ic = End + 1},
            D = {Text, {raw, Il, Ic + 2}, Scope},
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
            end
    end.

%% RETURN: cursor, with the expression's fault at index 'I' recorded.
d_fault({_, Place, _}, I, Message, C) -> fault(syntax, place_of(Place, I, C), Message, C).

%% RETURN: integer, the index of the first byte at or after 'I' that is no blank.
d_blank(Text, I) -> blank_end(Text, I).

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
                {ok, Name, Next, C1} ->
                    case lookup(Name, Scope) of
                        none -> {error, d_fault(D, I, ["'{", Name, "}': no key '", Name, "' stands above, in this file"], C1)};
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
%%         that binds, opens, closes or separates, or a blank -- Python's
%%         '[^\s{}\[\]=,:"#]*' (\s: every Unicode blank).
token(Text, I) when I >= byte_size(Text) -> <<>>;
token(Text, I) ->
    <<_:I/binary, Rest/binary>> = Text,
    binary:part(Rest, 0, token_n(Rest, 0)).

%% RETURN: integer, the bytes of the token at the start of the text, plus 'N'.
token_n(<<C, _/binary>>, N) when C == ${; C == $}; C == $[; C == $]; C == $=; C == $,;
                                 C == $:; C == $"; C == $# -> N;
token_n(<<C/utf8, Rest/binary>> = Text, N) ->
    case space_f(C) of
        true  -> N;
        false -> token_n(Rest, N + (byte_size(Text) - byte_size(Rest)))
    end;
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
