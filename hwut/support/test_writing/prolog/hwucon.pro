/*  SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
    ___________________________________________________________________________

    PURPOSE: Parse HWUCON, the specification language, into the
             ANNOTATED TREE -- the port of 'python/hwucon.py' (its README
             explains the subset: objects, lists, numbers in every radix,
             true and false, null, strings in double quotes, texts of
             several lines in triple quotes, a key bound by ':', a dot in a
             bare key a path; 'include', '${...}', '+=' and '=' refused by
             name). Faults accumulate; the parse never raises.

        hwucon_parse("a: 1\nb: \"x\"\n", "f.hocon", Document, Faults)

        open("rig.conf", read, S, [type(binary)]),              % or a stream
        hwucon_parse(stream(S), "rig.conf", Document, Faults)

    NOTHING IS REFUSED BUT BY A FAULT (README H-67, H-84): bytes that are no
    text are one fault; a reading that cannot be is one of the kind 'reading',
    at no place. Then, and where the room for faults is full, the document is
    empty.

    VARIANTS AND SYMBOL TABLES (README of 'hwut/hwucon/', sections 5 and 16):

        hwucon_symbol_table(["test"-"a.py"], Given),
        hwucon_parse(Text, "f.hocon", [variants(["OS.WINDOWS"]), given([Given])],
                     Document, Faults, Reading)
        Reading                         hwucon_reading(Triggered, Seen, Givens)

    THE TREE, as terms -- the Python dataclasses, field for field:

        position(Line, Column)                          1-based
        object_node(Position, Entries)                  entry(Key, KeyPosition, Node)
        list_node(Items, Position)
        scalar_node(Value, Position)    Value: a string (str), an integer, a
                                        float, true/false (bool), none (None)
        parse_fault(Kind, File, Position, Message)      Kind: syntax | refused |
                                                        reading (Position: none)

    THE PARSER IS A GRAMMAR OVER CODES (DCG). The lines are laid end to end,
    each followed by a newline: the list of codes IS the cursor -- what is
    left of it says where the parse stands, and a position is computed from
    its length through the lines' offsets. Python's regular expressions are
    nonterminals: the decimal, the radix forms, and the roman numeral, whose
    backtracking is the grammar's own. The faults are threaded through every
    nonterminal as a difference list.
    ___________________________________________________________________________
*/
:- module(hwucon,
          [ hwucon_parse/4,             % +Source, +File, -Document, -Faults
            hwucon_parse/6,             % +Source, +File, +Options, -Document, -Faults, -Reading
            hwucon_symbol_table/2,      % +Pairs, -Table
            hwucon_table_object/2,      % +Table, -ObjectNode
            hwucon_table_variants/2,    % +Table, -Variants
            hwucon_get/3,               % +ObjectNode, +Key, -Entry
            hwucon_keys/2,              % +ObjectNode, -Keys
            hwucon_position_text/2,     % +Position, -String
            hwucon_fault_text/2,        % +Fault, -String
            hwucon_type_name/2,         % +Value, -PythonTypeName
            hwucon_as_unsigned64/2      % +Value, -Unsigned
          ]).
:- encoding(utf8).
:- use_module(library(lists)).
:- use_module(library(apply)).
:- use_module(library(assoc)).
:- use_module(library(option)).

/* ------------------------------------------------------------- the faces */

%   source_lines(+Text, -Lines) is det.
%
%   RETURN: Lines, the string 'Text' as source_line terms, numbered from 1:
%           every line end is one -- CR LF, CR, LF (ruled 2026-12-20).
source_lines(Text, Lines) :-
    string_codes(Text, Codes),
    parted(Codes, Parts),
    foldl([P, source_line(S, I0, 0), I0, I]>>( string_codes(S, P), I is I0 + 1 ), Parts, Lines, 1, _).

parted(Codes, [Line|Lines]) :-
    (   append(Line, [E|Rest0], Codes), ( E == 0'\n ; E == 0'\r )
    ->  ( E == 0'\r, Rest0 = [0'\n|Rest] -> true ; Rest = Rest0 ),
        parted(Rest, Lines)
    ;   Line = Codes, Lines = []
    ).

%   decoded(+Bytes, -Decoded) is det.
%
%   RETURN: Decoded, text(Codes), the text the bytes hold, read as their byte
%           order mark says: UTF-16 of either order behind its mark, else
%           UTF-8, its mark dropped; no_text(Name, Before), they are no such
%           text: 'Before' is the codes before the first byte that does not
%           fit, 'Name' what it is not.
decoded([0xFF, 0xFE|Bytes], Decoded)       :- !, utf16(Bytes, little, Out, Out, Decoded).
decoded([0xFE, 0xFF|Bytes], Decoded)       :- !, utf16(Bytes, big, Out, Out, Decoded).
decoded([0xEF, 0xBB, 0xBF|Bytes], Decoded) :- !, utf8(Bytes, Out, Out, Decoded).
decoded(Bytes, Decoded)                    :- utf8(Bytes, Out, Out, Decoded).

utf8([], Out, [], text(Out)) :- !.
utf8([B|Bytes], Out, [B|Tail], Decoded) :- B < 0x80, !, utf8(Bytes, Out, Tail, Decoded).
utf8([B|Bytes], Out, Tail, Decoded) :-
    (   B /\ 0xE0 =:= 0xC0 -> N = 2, Lead is B /\ 0x1F, Least = 0x80
    ;   B /\ 0xF0 =:= 0xE0 -> N = 3, Lead is B /\ 0x0F, Least = 0x800
    ;   B /\ 0xF8 =:= 0xF0 -> N = 4, Lead is B /\ 0x07, Least = 0x10000
    ),
    M is N - 1, length(Follow, M), append(Follow, Rest, Bytes),
    forall(member(F, Follow), F /\ 0xC0 =:= 0x80),
    foldl([F, C0, C]>>( C is C0 * 64 + (F /\ 0x3F) ), Follow, Lead, Code),
    Code >= Least, Code =< 0x10FFFF, \+ ( Code >= 0xD800, Code =< 0xDFFF ), !,
    Tail = [Code|Tail1],
    utf8(Rest, Out, Tail1, Decoded).
utf8(_, Out, [], no_text("UTF-8", Out)).

utf16([], _, Out, [], text(Out)) :- !.
utf16([A, B|Bytes], Order, Out, Tail, Decoded) :-
    unit(Order, A, B, High),
    (   ( High < 0xD800 ; High > 0xDFFF )
    ->  Code = High, Rest = Bytes
    ;   High =< 0xDBFF, Bytes = [C, D|Rest], unit(Order, C, D, Low), Low >= 0xDC00, Low =< 0xDFFF,
        Code is 0x10000 + (High - 0xD800) * 1024 + (Low - 0xDC00)
    ), !,
    Tail = [Code|Tail1],
    utf16(Rest, Order, Out, Tail1, Decoded).
utf16(_, _, Out, [], no_text("UTF-16", Out)).

unit(little, A, B, U) :- U is B * 256 + A.
unit(big, A, B, U)    :- U is A * 256 + B.

%   source_text(+Source, +File, -Text) is det.
%
%   RETURN: Text, text(String) of what 'Source' holds; fault(ParseFault), the
%           bytes of a stream are no text.
source_text(stream(S), File, Text) :- !,
    set_stream(S, type(binary)),
    read_bytes(S, Bytes),
    decoded(Bytes, Decoded),
    (   Decoded = text(Codes)
    ->  string_codes(String, Codes), Text = text(String)
    ;   Decoded = no_text(Name, Before),
        parted(Before, Parts), length(Parts, Line), last(Parts, Last), length(Last, N), Column is N + 1,
        format(string(Message), "no ~w stands here", [Name]),
        Text = fault(parse_fault(syntax, File, position(Line, Column), Message))
    ).
source_text(Source, _, text(String)) :- text_to_string(Source, String).

read_bytes(S, Bytes) :- get_byte(S, B), ( B == -1 -> Bytes = [] ; Bytes = [B|Rest], read_bytes(S, Rest) ).

%!  hwucon_parse(+Source, +File, -Document, -Faults) is det.
%
%   RETURN: Document, the object_node of every entry of the outermost level
%           (possibly none); Faults, every parse_fault found -- [] on a clean
%           parse. 'File' names the file in the faults; nothing is opened by
%           it. Never raises; never fails.
%
%   'Source' IS WHAT IS READ (README H-67, H-84): a string, an atom, or a list
%   of codes or characters, the text; stream(S), the bytes of a text file --
%   UTF-8, with or without its mark, or UTF-16 behind its mark --, read from
%   where the stream stands to its end and not closed. A line ends by LF, CR
%   LF or CR.
hwucon_parse(Source, File, Document, Faults) :- hwucon_parse(Source, File, [], Document, Faults, _).

%!  hwucon_parse(+Source, +File, +Options, -Document, -Faults, -Reading) is det.
%
%   RETURN: Document and Faults, as 'hwucon_parse/4'; Reading, a
%           hwucon_reading(Triggered, Seen, Givens) -- the variants read for
%           whose section applied, and every variant the text holds a section
%           for, both sorted; the SYMBOL TABLE of the text (README H-75), the
%           keys of its outermost 'given { }' block and the variants it
%           declares, 'none' where it states neither.
%           THE DOCUMENT IS EMPTY where the reading did not reach the text's
%           end: the bytes are no text; the options name no variant, two of
%           one namespace, or one that neither the text nor a symbol table
%           handed in declares (one fault of the kind 'reading', at no place);
%           or the room for faults is full. A text that declares nothing reads
%           as it stands, whatever is named.
%
%   Options (README sections 5 and 16): variants(Names), strings without '@', at
%   most one per namespace; given(Tables), the first looked at first;
%   fault_max(N), THE ROOM FOR FAULTS: the reading gives the first N faults and
%   no document where the text has that many. PROLOG READS TO THE END AND THEN
%   CUTS: the faults are a difference list threaded through the grammar.
hwucon_parse(Source, File0, Options, Document, Faults, Reading) :-
    text_to_string(File0, File),
    Nothing = object_node(position(1, 1), []),
    source_text(Source, File, Text),
    (   Text = fault(Fault)
    ->  Document = Nothing, Faults = [Fault], Reading = hwucon_reading([], [], none)
    ;   Text = text(String),
        catch(parse_text(String, File, Options, Document1, Faults1, Reading), hwucon_refused(Message),
              ( Document1 = Nothing, Faults1 = [parse_fault(reading, File, none, Message)],
                Reading = hwucon_reading([], [], none) )),
        (   option(fault_max(Max), Options), Room is max(1, Max), length(Faults1, N), N >= Room
        ->  length(Faults, Room), append(Faults, _, Faults1), Document = Nothing
        ;   Document = Document1, Faults = Faults1
        )
    ).

%   parse_text(+Text, +File, +Options, -Document, -Faults, -Reading) is det.
%
%   RETURN: as 'hwucon_parse/6', of the string 'Text'.
%   THROWS: hwucon_refused(Message), inside the module alone -- the reading
%           cannot be.
parse_text(Text0, File, Options, Document, Faults, hwucon_reading(Triggered, Seen, Givens)) :-
    option(variants(Names0), Options, []), option(given(Tables), Options, []),
    maplist([N, S]>>text_to_string(N, S), Names0, Names1), sort(Names1, Names),
    check_names(Names, []),
    %  A BYTE ORDER MARK before the text is no part of it (ruled 2026-12-20).
    (   sub_string(Text0, 0, 1, _, "\uFEFF") -> sub_string(Text0, 1, _, 0, Text) ; Text = Text0 ),
    source_lines(Text, Lines),
    context(Lines, File, ctx(Total, Starts, _, _), Codes),
    foldl([symbol_table(_, Vs), Ds0, Ds]>>( subtract(Vs, Ds0, New), append(Ds0, New, Ds) ), Tables, [], Declared),
    findall(I, ( nth0(I, Tables, symbol_table(obj(_, Es, Own), _)), \+ ( Es == [], Own == none ) ), Is),
    maplist([I, handed(B)]>>nth0(I, Tables, symbol_table(B, _)), Is, Outer),     % else a declaration of variants alone
    empty_assoc(Empty),
    reading_state(Names, false, Empty, Empty, Declared, First),
    once(phrase(text(ctx(Total, Starts, File, First), Outer, Obj1, Faults1, []), Codes, _)),
    get_st(First, declared, Known),
    (   Known \== [], member(Lacking, Names), \+ memberchk(Lacking, Known)
    ->  include([V]>>once(sub_string(V, _, _, _, ".")), Known, Full), at_list(Full, List),
        refuse("'~w' is not declared by the text or a symbol table handed in; declared: ~w", [Lacking, List])
    ;   true
    ),
    %  A VARIANT ADAPTS WHAT STANDS (H-73): an entry picked for a key that the
    %  object does not state as a value is a fault, and applies nowhere.
    get_st(First, picks, Picks0), get_st(First, general, Kinds),
    assoc_to_list(Picks0, PickList0),
    include([Member-_]>>get_assoc(Member, Kinds, value), PickList0, PickList),
    %  TWO READINGS (README H-73): the first finds where the sections that apply
    %  stand; where none does, it is the answer. The second puts each section's
    %  entry where the general one stands, so that every relation below it reads
    %  the variant's value.
    (   PickList == []
    ->  Obj = Obj1, Faults = Faults1
    ;   list_to_assoc(PickList, Picks), get_st(First, paths, Paths),
        reading_state(Names, true, Picks, Paths, Declared, Second),
        once(phrase(text(ctx(Total, Starts, File, Second), Outer, Obj, Faults, []), Codes, _))
    ),
    finished(Obj, Document),
    get_st(First, triggered, Triggered0), sort(Triggered0, Triggered),
    get_st(First, seen, Seen0), sort(Seen0, Seen),
    Obj = obj(P, _, Private),
    (   Private \== none -> Givens = symbol_table(Private, Known)
    ;   Known == []      -> Givens = none
    ;   Givens = symbol_table(obj(P, [], none), Known)
    ).

%!  hwucon_symbol_table(+Pairs, -Table) is det.
%
%   RETURN: Table, a symbol table of the plain values of 'Pairs', a list of
%           Key-Value, every node at 1:1 -- keys a parse may name as keys stated
%           before its text.
hwucon_symbol_table(Pairs, symbol_table(obj(At, Entries, none), [])) :-
    At = position(1, 1),
    maplist({At}/[K0-V, entry(K, At, scalar_node(V, At))]>>text_to_string(K0, K), Pairs, Written),
    reverse(Written, Entries).

%!  hwucon_table_object(+Table, -ObjectNode) is det.
%
%   RETURN: ObjectNode, the table's keys and values.
hwucon_table_object(symbol_table(B, _), Node) :- finished(B, Node).

%!  hwucon_table_variants(+Table, -Variants) is det.
%
%   RETURN: Variants, those the table declares: "OS", "OS.WINDOWS".
hwucon_table_variants(symbol_table(_, Variants), Variants).

%   check_names(+Names, +Before) is det: every one a variant with its namespace,
%   no two of one namespace; hwucon_refused is thrown, else.
check_names([], _).
check_names([X|Rest], Before) :-
    string_codes(X, Cs), namespace_of(X, Ns),
    (   ( Ns == X ; \+ variant_path(Cs, Cs, []) )
    ->  refuse("'~w' names no variant: a variant is '<NAMESPACE>.<NAME>', without '@'", [X])
    ;   member(Other, Before), namespace_of(Other, Ns)
    ->  refuse("'~w' and '~w' lie in one namespace, '~w': a reading selects one variant of a namespace", [Other, X, Ns])
    ;   check_names(Rest, [X|Before])
    ).

refuse(Format, Args) :- format(string(M), Format, Args), throw(hwucon_refused(M)).

/* WHAT ONE READING OF A TEXT KNOWS about variants (README section 16): a term
   changed in place, the last argument of the context.

       names      the variants the text is read for
       apply      true in the second reading: the picks stand
       picks      for every member that a section applying states a value of, the
                  entry of the deepest: pick(Rest, BodyPath, Depth, Context, Cell),
                  Cell the cell it is, or none
       applied    the members whose pick stands
       seen, triggered
       declared   by the tables handed in, then by the text
       own        declared by the text; 'none', it declares nothing yet
       discard    > 0: a statement read into nothing
       mute       > 0: a section's text read a second time
       general    what the objects state GENERALLY -- what a variant may adapt
                  (H-73): member path -> 'object' or 'value'
       pending    every key a section states: stated(OwnerPath, Key, Kind, Position)
       paths      AN OBJECT'S PATH IS A NUMBER, made of its owner's and the
                  member's name: key(K), item(I), given, or section(Variant)
       around     THE SECTIONS AROUND, innermost first: Variant-Applies
       self       the general value of the key an entry is read in the place of:
                  Key-Node, or none
       foreign    the line whose foreign character the entry read has named
                  (H-83), or none
       tables     the folded tables read
       rows       Table-Member of every row read: a row stands once

   A FOLDED TABLE (README H-85). What the entries of a body ARE: rows(Id, Cells,
   Fault, List), the rows of the table numbered Id -- a cell per column, 'none'
   for a column whose name is a fault; Fault, the head holds one: no row is held
   to its count; List, the rows stand in a list, without names. What ONE entry is:
   cell(Key, Quoted), a cell, which begins with its value, its key standing in
   the table's head. 'none': an entry as written.                               */
reading_state(Names, Apply, Picks, Paths, Declared,
              st(Names, Apply, Picks, [], [], [], Declared, none, 0, 0, General, [], Paths, [], none, none, 0, [])) :-
    empty_assoc(General).

st_field(names, 1).    st_field(apply, 2).      st_field(picks, 3).     st_field(applied, 4).
st_field(seen, 5).     st_field(triggered, 6).  st_field(declared, 7).  st_field(own, 8).
st_field(discard, 9).  st_field(mute, 10).      st_field(general, 11).  st_field(pending, 12).
st_field(paths, 13).   st_field(around, 14).    st_field(self, 15).
st_field(foreign, 16).  st_field(tables, 17).   st_field(rows, 18).

is_rows(X) :- nonvar(X), X = rows(_, _, _, _).
is_cell(X) :- nonvar(X), X = cell(_, _).

get_st(St, Field, V) :- st_field(Field, I), !, arg(I, St, V).
state(ctx(_, _, _, St), Field, V) :- get_st(St, Field, V0), V = V0.
set_state(ctx(_, _, _, St), Field, V) :- st_field(Field, I), !, setarg(I, St, V).
count_state(Ctx, Field, D) :- state(Ctx, Field, N0), N is N0 + D, set_state(Ctx, Field, N).
push_state(Ctx, Field, X) :- state(Ctx, Field, L), set_state(Ctx, Field, [X|L]).

%   at_list(+Variants, -Text) is det: '@' before each, ', ' between them.
at_list(Variants, Text) :-
    maplist([V, A]>>string_concat("@", V, A), Variants, As), atomic_list_concat(As, ', ', A), atom_string(A, Text).

%   child_path(+Ctx, +Path, +Name, -Child) is det: the path of the member 'Name'
%   of the object at 'Path'.
child_path(Ctx, Path, Name, Child) :-
    state(Ctx, paths, Paths),
    (   get_assoc(Path-Name, Paths, Child0) -> Child = Child0
    ;   ( max_path(Paths, N) -> true ; N = 0 ), Child is N + 1,
        put_assoc(Path-Name, Paths, Child, Paths1), put_assoc(count, Paths1, Child, Paths2),
        set_state(Ctx, paths, Paths2)
    ).

max_path(Paths, N) :- get_assoc(count, Paths, N).

%   hwucon_as_unsigned64(+Value, -Unsigned) is semidet: the UNSIGNED reading
%   of a 64-bit integer -- its two's complement pattern, -1 reads
%   18446744073709551615 (intend/61 o-6); fails where Value is no integer.
hwucon_as_unsigned64(V, U) :- integer(V), U is V /\ 0xFFFFFFFFFFFFFFFF.

/* EVERY INTEGER IS 64-BIT SIGNED (intend/61): a decimal is a VALUE in the
   range; hexadecimal, binary and octal are 64-BIT PATTERNS in two's
   complement (0xFFFF_FFFF_FFFF_FFFF is -1); a float beyond a double is a
   fault, never inf. A number no value holds is 'range(Message)'.        */
int64_min(-9223372036854775808).
int64_max(9223372036854775807).
range_text("(-9223372036854775808 .. 9223372036854775807)").

signed_value(Raw, V0, V) :-
    int64_min(Lo), int64_max(Hi),
    (   V0 >= Lo, V0 =< Hi -> V = V0
    ;   range_text(T), format(string(M), "'~s' lies beyond the 64-bit signed integers ~w", [Raw, T]),
        V = range(M)
    ).

all_in(Cs, Set) :- Cs \== [], forall(member(C, Cs), memberchk(C, Set)).

what_it_is(`$`, "the template sign '$'") :- !.
what_it_is(Cs, T) :- all_in(Cs, `+-*/!%&|^~<>=`), !, format(string(T), "the operator '~s'", [Cs]).
what_it_is(Cs, T) :- all_in(Cs, `,:;[]{}()`), !, format(string(T), "the delimiter '~s'", [Cs]).
what_it_is(Cs, T) :- format(string(T), "'~s'", [Cs]).

%!  hwucon_get(+ObjectNode, +Key, -Entry) is semidet.
%
%   RETURN: Entry, the entry named 'Key' (a string); fails where none is.
hwucon_get(object_node(_, Entries), Key, Entry) :-
    Entry = entry(K, _, _), member(Entry, Entries), K == Key, !.

%!  hwucon_keys(+ObjectNode, -Keys) is det.
%
%   RETURN: Keys, the keys in written order.
hwucon_keys(object_node(_, Entries), Keys) :- maplist([entry(K, _, _), K]>>true, Entries, Keys).

%!  hwucon_position_text(+Position, -String) is det.
%
%   RETURN: String, 'line:column'.
hwucon_position_text(position(L, C), S) :- format(string(S), "~d:~d", [L, C]).

%!  hwucon_fault_text(+Fault, -String) is det.
%
%   RETURN: String, 'file:line:column: KIND: message'.
hwucon_fault_text(parse_fault(reading, File, _, Message), S) :- !,
    format(string(S), "~w: READING: ~w", [File, Message]).
hwucon_fault_text(parse_fault(Kind, File, Pos, Message), S) :-
    hwucon_position_text(Pos, P), upcase_atom(Kind, K),
    format(string(S), "~w:~w: ~w: ~w", [File, P, K, Message]).

%!  hwucon_type_name(+Value, -Name) is det.
%
%   RETURN: Name, the name of the Python type the scalar stands for: 'str',
%           'int', 'float', 'bool', 'NoneType'.
hwucon_type_name(V, str) :- string(V), !.
hwucon_type_name(V, int) :- integer(V), !.
hwucon_type_name(V, float) :- float(V), !.
hwucon_type_name(none, 'NoneType') :- !.
hwucon_type_name(_, bool).

/* -------------------------------------------------------------- the cursor

   ctx(Total, Starts, File, State): Total the codes laid out, Starts one
   line(StartIndex, Line, ColumnOffset, Length) per line, the LAST first;
   State what the reading knows about variants.                            */

context(Lines, File, ctx(Total, Starts, File, _), Codes) :-
    foldl(lay, Lines, 0-[], Total-Starts),
    foldl([source_line(T, _, _), C0, C]>>( string_codes(T, Cs), append(Cs, [0'\n], L),
                                           append(C0, L, C) ), Lines, [], Codes).

lay(source_line(T, L, O), I0-S0, I-[line(I0, L, O, N)|S0]) :- string_length(T, N), I is I0 + N + 1.

%   here(-Rest)//
%   RETURN: what is left of the text, consuming nothing.
here(R, R, R).

%   pos(+Ctx, +Rest, -Position)
%   RETURN: the file-relative position of the cursor
%           that has 'Rest' left -- past the last line: the place after its end.
pos(ctx(_, [], _, _), _, position(1, 1)) :- !.
pos(ctx(Total, Starts, _, _), Rest, position(L, C)) :-
    length(Rest, N), I is Total - N,
    (   N =:= 0
    ->  Starts = [line(_, L, O, Len)|_], C is O + Len + 1
    ;   member(line(S, L, O, _), Starts), S =< I, !, C is O + I - S + 1
    ).

position(Ctx, P) --> here(R), { pos(Ctx, R, P) }.

%   peek(-Code)//
%   RETURN: the code at the cursor ('end' past the text), consuming
%           nothing.
peek(C, S, S) :- ( S = [C0|_] -> C = C0 ; C = end ).
peek2(C1, C2, S, S) :- ( S = [C1, C2|_] -> true ; S = [C1] -> C2 = end ; C1 = end, C2 = end ).
peek3(C1, C2, C3, S, S) :- ( S = [C1, C2, C3|_] -> true ; C3 = end, peek2(C1, C2, S, _) ).

at_end([], []).

skip(0) --> !.
skip(N) --> [_], !, { N1 is N - 1 }, skip(N1).
skip(_) --> [].

%   skip_line//
%   RETURN: to the beginning of the next line (past the text: stays).
skip_line --> [C], !, ( { C == 0'\n } -> [] ; skip_line ).
skip_line --> [].

%   skip_entry(+CloserSet)//
%   RETURN: past what is left of a faulty entry or value: to the beginning
%           of the next line -- or, where it stands on this line, before the
%           closer of 'CloserSet' that closes what was open before the
%           fault, outside a string. A fault in 'a { c++: 1 }' so leaves the
%           brace to its object (reported 2026-12-20). An entry stops at '}'
%           alone, which a body always takes; a value at ']' too, which its
%           list takes.
skip_entry(Set, S0, S) :- entry_rest(S0, Set, 0, S).

entry_rest([], _, _, []).
entry_rest([C|T], Set, D, S) :-
    (   C == 0'\n -> S = T
    ;   ( C == 0'# ; C == 0'/, T = [0'/|_] ) -> skip_line([C|T], S)
    ;   C == 0'" -> string_rest(T, T1), entry_rest(T1, Set, D, S)
    ;   memberchk(C, `{[`) -> D1 is D + 1, entry_rest(T, Set, D1, S)
    ;   memberchk(C, `}]`)
    ->  (   D =:= 0, memberchk(C, Set) -> S = [C|T]
        ;   D1 is D - 1, entry_rest(T, Set, D1, S)
        )
    ;   entry_rest(T, Set, D, S)
    ).

%   skip_unquoted//
%   RETURN: past the rest of a bare value that is no value -- before the
%           ',', the closer, the comment or the line's end that ends what
%           HOCON would read as ONE unquoted string: 'a: xx 1' and the item
%           '[1 zz]' say one fault, not two (2026-12-20).
skip_unquoted(S0, S) :- unquoted_rest(S0, 0, S).

unquoted_rest([], _, []).
unquoted_rest([C|T], D, S) :-
    (   C == 0'\n -> S = [C|T]
    ;   ( C == 0'# ; C == 0'/, T = [0'/|_] ) -> S = [C|T]
    ;   C == 0'" -> string_rest(T, T1), unquoted_rest(T1, D, S)
    ;   memberchk(C, `{[`) -> D1 is D + 1, unquoted_rest(T, D1, S)
    ;   memberchk(C, `}]`) -> ( D =:= 0 -> S = [C|T] ; D1 is D - 1, unquoted_rest(T, D1, S) )
    ;   C == 0',, D =:= 0 -> S = [C|T]
    ;   unquoted_rest(T, D, S)
    ).

%   string_rest(+Codes, -Rest): behind the '"' that closes a string whose
%   content begins at 'Codes' -- before the line's end where none does.
string_rest([], []).
string_rest([C|T], R) :-
    (   C == 0'\n -> R = [C|T]
    ;   C == 0'" -> R = T
    ;   C == 0'\\, T = [C2|T2], C2 \== 0'\n -> string_rest(T2, R)
    ;   string_rest(T, R)
    ).

blank(0' ).
blank(0'\t).

blanks --> [C], { blank(C) }, !, blanks.
blanks --> [].

%   skip_space//
%   RETURN: blanks and a comment on the current line.
skip_space --> blanks, ( comment_start -> skip_line ; [] ).

comment_start, [0'#] --> [0'#].
comment_start, `//` --> `//`.

%   skip_blank//
%   RETURN: blanks, newlines, commas and comments.
skip_blank --> [C], { blank(C) ; C == 0', ; C == 0'\n }, !, skip_blank.
skip_blank --> comment_start, !, skip_line, skip_blank.
skip_blank --> [].

%   token(-Codes)//
%   RETURN: the run up to the first code that binds, opens, closes
%           or separates -- [^\s{}\[\]=,:"#]*.
token([C|Cs]) --> [C], { token_code(C) }, !, token(Cs).
token([]) --> [].

%   A BLANK IS ' ' OR TAB, as the grammar says (python hwucon, 2026-12-20).
token_code(C) :- \+ memberchk(C, ` \t\n{}[]=,:"#`), \+ foreign_code(C).

%   A CHARACTER THAT LOOKS LIKE A BLANK, OR LIKE NOTHING, IS NONE OF THEM (README
%   H-83, ruled 2026-12-22): it ends a token and is a fault where it stands. One
%   fixed list, the same in every parser, never 'code_type(C, space)'.
foreign_range(0x0001, 0x0008).
foreign_range(0x000B, 0x000C).
foreign_range(0x000E, 0x001F).
foreign_range(0x007F, 0x00A0).
foreign_range(0x00AD, 0x00AD).
foreign_range(0x061C, 0x061C).
foreign_range(0x1680, 0x1680).
foreign_range(0x2000, 0x200B).
foreign_range(0x200E, 0x200F).
foreign_range(0x2028, 0x202F).
foreign_range(0x205F, 0x2060).
foreign_range(0x2066, 0x2069).
foreign_range(0x3000, 0x3000).
foreign_range(0xFEFF, 0xFEFF).

%   foreign_code(+Code) is semidet: no blank, though it looks like one or like
%   nothing.
foreign_code(C) :- \+ ( C >= 0' , C =< 0'~ ), foreign_range(A, B), C >= A, C =< B, !.

%   foreign_text(+Code, -Message): the fault's message for a foreign character.
foreign_text(C, M) :-
    format(string(M), "U+~|~`0t~16R~4+ cannot stand outside quotes and comments: a blank is a space or a tab", [C]).

%   foreign_in(+Codes, +I, -J) is semidet: 'J' the index of the first foreign code
%   that stands in no double quotes, 'Codes' beginning at 'I'.
foreign_in([C|T], I, J) :-
    (   foreign_code(C) -> J = I
    ;   C == 0'" -> string_rest(T, T1), length(T, N), length(T1, N1), I1 is I + 1 + N - N1, foreign_in(T1, I1, J)
    ;   I1 is I + 1, foreign_in(T, I1, J)
    ).

%   gap//
%   RETURN: behind the blanks and the foreign characters here.
gap --> [C], { blank(C) ; foreign_code(C) }, !, gap.
gap --> [].

%   say_foreign(+Ctx, +Rest, F0, F) is det: the foreign character 'Rest' begins with
%   is a fault at its own place -- where the entry being read has named none on
%   this line yet (README H-83).
say_foreign(Ctx, Rest, F0, F) :-
    pos(Ctx, Rest, position(L, C)),
    (   state(Ctx, foreign, L) -> F0 = F
    ;   ( state(Ctx, mute, 0) -> set_state(Ctx, foreign, L) ; true ),
        Rest = [Code|_], foreign_text(Code, M), fault(Ctx, syntax, position(L, C), M, F0, F)
    ).

%   step_foreign(+Ctx, -Done, F0, F)//
%   RETURN: Done true, a foreign character stood here, blanks before it passed
%           over: it is named, and the cursor stands behind it, further ones and
%           the blanks among them; false, none did, nothing is consumed.
step_foreign(Ctx, Done, F0, F) -->
    here(R0), blanks, here(R1),
    (   { R1 = [C|_], foreign_code(C) }
    ->  { say_foreign(Ctx, R1, F0, F), Done = true }, gap
    ;   rest_is(R0), { Done = false, F0 = F }
    ).

fault(Ctx, Kind, Pos, Message, [parse_fault(Kind, File, Pos, Message)|F], F) :- Ctx = ctx(_, _, File, _).

fault_at(Ctx, Kind, Format, Args, F0, F) -->
    position(Ctx, P), { format(string(M), Format, Args), fault(Ctx, Kind, P, M, F0, F) }.

%   found_text(-Text)//
%   RETURN: what Python's 'peek().strip()' says is here: the
%           code, or '' at a line's end, a blank, or past the text.
found_text(T) --> peek(C), { C == end -> T = "" ; code_type(C, space) -> T = "" ; string_codes(T, [C]) }.

/* -------------------------------------------------------------- the grammar */

/* THE OBJECT WHILE IT IS READ: obj(Position, Entries, Private) -- Entries
   newest first, Private 'none' or the obj of its 'given { }' block
   (intend/61 o-7). It is CHANGED IN PLACE (setarg/3), so that a later line
   can describe further members of an object that stands and a path can
   reach into it (intend/61 o-10); 'finished/2' makes the tree of it.    */

%   finished(+Node, -TreeNode)
%   RETURN: the node as the tree holds it: every obj an object_node of its
%           entries in written order.
finished(obj(P, Es, _), object_node(P, Entries)) :- !,
    reverse(Es, Written), maplist(finished_entry, Written, Entries).
finished(list_node(Is, P), list_node(Ms, P)) :- !, maplist(finished, Is, Ms).
finished(N, N).

finished_entry(entry(K, KP, N), entry(K, KP, M)) :- finished(N, M).

add_entry(B, E) :- arg(2, B, Es), setarg(2, B, [E|Es]).

%   private_of(+B, +Position, -Own): the obj of the 'given { }' block of
%   'B', made where none stands.
private_of(B, P, Own) :-
    arg(3, B, X), ( X == none -> Own = obj(P, [], none), setarg(3, B, Own) ; Own = X ).

%   own_member(+B, +Name, -Node) is semidet: the entry 'Name' of the obj 'B'.
own_member(B, Name, N) :- arg(2, B, Es), member(entry(K, _, N0), Es), K == Name, !, N = N0.

%   member_of(+B, +Name, -Node) is semidet: the member 'Name' of 'B' -- an
%   entry first, then a key of its 'given { }'.
member_of(B, Name, N) :-
    (   own_member(B, Name, N0) -> N = N0
    ;   arg(3, B, Own), Own \== none, own_member(Own, Name, N)
    ).

%   text(+Ctx, +Outer, -Obj, F0, F)//
%   RETURN: the whole text's obj, every key of its sections checked.
text(Ctx, Outer, B, F0, F) --> body(none, Ctx, Outer, 0, B, F0, F1), { check_adapted(Ctx, F1, F) }.

%   body(+Terminator, +Ctx, +Outer, +Path, -Obj, F0, F)//
%   RETURN: a new obj of the entries up to 'Terminator' ('}', or none for
%           the end of the text), named by 'Path' from the document. 'Outer' is
%           what is around, the innermost first, where a name of '$"..."',
%           '!{ ... }' and '~[ ... ]' is looked up: an obj of the text;
%           general(Key, Node), the entry of a section read for 'Key' and its
%           general value ('none': none stands above); handed(Obj), a symbol
%           table's.
body(Term, Ctx, Outer, Path, B, F0, F) -->
    position(Ctx, P), { B = obj(P, [], none) }, body_into(Term, Ctx, Outer, Path, B, F0, F).

%   body_into(+Terminator, +Ctx, +Outer, +Path, +Obj, F0, F)//
%   RETURN: the entries up to 'Terminator' read into 'Obj' -- a new one, or
%           one that stands: the body then DESCRIBES FURTHER MEMBERS of it
%           (intend/61 o-10, ruled 2026-12-19).
body_into(Term, Ctx, Outer, Path, B, F0, F) --> body_of(Term, Ctx, Outer, Path, B, owner(B, Path), none, F0, F).

%   body_of(+Terminator, +Ctx, +Outer, +Path, +Obj, +Owner, +Section, F0, F)//
%   RETURN: as 'body_into', where 'Owner' says whose sections stand here --
%           owner(Obj, Path), Obj 'none' for an object in a section -- and
%           'Section' the one the body is of, or none: section(OwnerPath, Body,
%           BodyPath, Depth, Context, Record), or an object inside one, which
%           adapts the members of the general object of its name.
body_of(Term, Ctx, Outer, Path, B, Owner, Section, F0, F) -->
    body_as(none, Term, Ctx, Outer, Path, B, Owner, Section, F0, F).

%   body_as(+Form, +Terminator, +Ctx, +Outer, +Path, +Obj, +Owner, +Section, F0, F)//
%   RETURN: as 'body_of', where 'Form' says what the entries are: the rows of a
%           folded table, or, none, entries as written.
body_as(Form, Term, Ctx, Outer, Path, B, Owner, Section, F0, F) -->
    body_loop(Form, Term, Ctx, [B|Outer], Path, B, Owner, Section, [], F0, F).

%   'Level': THE SECTIONS OF THIS LEVEL (README H-71), newest first:
%   stands(Variant, Rest, BodyPath, Base), Base the section it relates to.
body_loop(Form, Term, Ctx, Scope, Path, B, Owner, Section, Level, F00, F) -->
    skip_blank, step_foreign(Ctx, Foreign, F00, F0), peek(C),
    (   { Foreign == true }
    ->  body_loop(Form, Term, Ctx, Scope, Path, B, Owner, Section, Level, F0, F)
    ;   { C == end }
    ->  (   { Term == none } -> { F0 = F }
        ;   fault_at(Ctx, syntax, "unterminated object: '}' missing", [], F0, F)
        )
    ;   { C == Term }
    ->  skip(1), { F0 = F }
    ;   { C == 0'} }
    ->  fault_at(Ctx, syntax, "unmatched '}'", [], F0, F1), skip(1),
        body_loop(Form, Term, Ctx, Scope, Path, B, Owner, Section, Level, F1, F)
    ;   here(R0),
        (   { C == 0'@, is_rows(Form) } -> table_section_refused(Ctx, Form, F0, F1), { Level1 = Level }
        ;   { C == 0'@ } -> variant_section(Ctx, Scope, Owner, Path, Level, Level1, F0, F1)
        ;   { Section == none } -> entry_as(Form, Ctx, Scope, B, Path, none, Owner, F0, F1), { Level1 = Level }
        ;   section_entry(Form, Ctx, Scope, Section, Path, Owner, F0, F1), { Level1 = Level }
        ),
        here(R1),
        (   { R1 == [] ; moved_to_next_line(R0, R1) }
        ->  { F1 = F2 }
        ;   %  A '}' BEHIND A VALUE is no separator's business: it closes
            %  this object, or the body says "unmatched '}'" itself.
            step_foreign(Ctx, Behind, F1, F1a),
            rest_of_line_free(0'}, Found),
            (   { Found == none } -> { F1a = F2 }
            ;   { Behind == true } -> skip_entry(`}`), { F1a = F2 }
            ;   separator_fault(Ctx, "a value", Found, F1a, F2), skip_entry(`}`)
            ),
            { state(Ctx, mute, 0) -> set_state(Ctx, foreign, none) ; true }
        ),
        body_loop(Form, Term, Ctx, Scope, Path, B, Owner, Section, Level1, F2, F)
    ).

%   section_entry(+Form, +Ctx, +Scope, +Section, +Path, +Owner, F0, F)//
%   RETURN: one entry of 'Section' read into its body, and its key noted, to be
%           checked against what the object states ('check_adapted'). ITS FAULTS
%           ARE SAID HERE, in every reading. In the first, a value of a section
%           that applies is PICKED for its key where no deeper section picks one.
%           'Form': what the entry is -- a cell, a row of a table, none of both.
section_entry(Form, Ctx, Scope, Section, Path, Owner, F0, F) -->
    here(Begin), peek(C),
    {   Section = section(OwnerPath, Body, BodyPath, Depth, Context, Record),
        arg(2, Body, Before),
        (   state(Ctx, mute, 0), noted_key(Form, Ctx, Begin, C, Key, Bare), \+ own_member(Body, Key, _),
            %  ONE MISTAKE, ONE FAULT: a key stated twice in the section, a path
            %  ('a.b') or 'given' -- refused as written -- is not checked too.
            \+ ( Bare == true, ( Key == "given" ; sub_string(Key, _, _, _, ".") ) )
        ->  noted_kind(Form, Ctx, Begin, C, Kind),
            pos(Ctx, Begin, At), push_state(Ctx, pending, stated(OwnerPath, Key, Kind, At))
        ;   true
        ),
        ( is_cell(Form) -> PickCell = Form ; PickCell = none )
    },
    entry_as(Form, Ctx, Scope, Body, Path, Section, Owner, F0, F),
    {   arg(2, Body, After),
        (   Record == true, After \== Before, After = [entry(K, _, N)|_], \+ functor(N, obj, 3)
        ->  child_path(Ctx, OwnerPath, key(K), Member), state(Ctx, picks, Picks),
            (   get_assoc(Member, Picks, pick(_, _, Deeper, _, _)), Deeper >= Depth -> true
            ;   put_assoc(Member, Picks, pick(Begin, BodyPath, Depth, Context, PickCell), Picks1),
                set_state(Ctx, picks, Picks1)
            )
        ;   true
        )
    }.

%   noted_key(+Form, +Ctx, +Rest, +Code, -Key, -Bare) is semidet: the key of the
%   section's entry that begins at 'Rest' with 'Code', and whether it is written
%   bare; fails where it has none.
noted_key(cell(Key, Quoted), _, _, _, Key, Bare) :- !, ( Quoted == true -> Bare = false ; Bare = true ).
noted_key(_, Ctx, Begin, C, Key, Bare) :-
    ( C == 0'" -> Bare = false ; Bare = true ), peeked_key(Ctx, Begin, false, Key, _).

%   noted_kind(+Form, +Ctx, +Rest, +Code, -Kind) is det: what that entry holds,
%   'object' or 'value'. The columns of a table behind the key are passed over.
noted_kind(Form, Ctx, Begin, C, Kind) :-
    (   is_rows(Form) -> Kind = object
    ;   is_cell(Form) -> ( C == 0'{ -> Kind = object ; Kind = value )
    ;   peeked_key(Ctx, Begin, true, _, Kind)
    ).

%   peeked_key(+Ctx, +Rest, +Head, -Key, -Kind) is semidet: the key that begins at
%   'Rest', and what its entry holds: 'object' ('k { }', 'k: { }') or 'value';
%   fails where no key begins there. No fault is said. 'Head' true: the columns
%   of a table behind the key are passed over.
peeked_key(Ctx, R0, Head, Key, Kind) :-
    phrase(key(Ctx, Key0, _, []), R0, R1), !, Key0 \== none, Key = Key0,
    phrase(blanks, R1, R1b), phrase(gap, R1, R2),
    %  A key that a foreign character parts from no binder is none: the entry says
    %  that alone (H-83).
    ( same_length(R1b, R2) -> true ; R2 = [Binder|_], memberchk(Binder, `:{`) ),
    (   Head == true, R2 = [0'[|_]
    ->  state(Ctx, tables, Tables), once(phrase(table_head(Ctx, "", _, _, []), R2, R2h)),
        set_state(Ctx, tables, Tables)
    ;   R2h = R2
    ),
    ( R2h = [0':|R3] -> phrase(gap, R3, R4) ; R4 = R2h ),
    ( R4 = [0'{|_] -> Kind = object ; Kind = value ), !.

%   check_adapted(+Ctx, F0, F) is det. A VARIANT ADAPTS WHAT STANDS (ruled
%   2026-12-21, README H-73): every key a section states must be stated by its
%   object generally, an object as an object and a value as a value; a fault each,
%   else -- the same in every reading.
check_adapted(Ctx, F0, F) :-
    state(Ctx, pending, Newest), reverse(Newest, Written),
    maplist([S, At-S]>>arg(4, S, At), Written, Keyed), keysort(Keyed, Sorted),
    check_stated(Sorted, Ctx, [], F0, F).

check_stated([], _, _, F, F).
check_stated([At-stated(Path, K, Kind, _)|Rest], Ctx, Refused, F0, F) :-     % 'Refused': no second fault below it
    child_path(Ctx, Path, key(K), Member), state(Ctx, general, Kinds),
    ( get_assoc(Member, Kinds, Is) -> true ; Is = none ),
    ( memberchk(Path, Refused) -> Under = true ; Under = false ),
    (   Under == false, adapts_nothing(Is, Kind, K, M) -> fault(Ctx, syntax, At, M, F0, F1) ; F1 = F0 ),
    (   Kind == object, \+ ( Under == false, Is == object ) -> Refused1 = [Member|Refused] ; Refused1 = Refused ),
    check_stated(Rest, Ctx, Refused1, F1, F).

adapts_nothing(none, _, K, M) :- format(string(M), "'~w': the object states no '~w'; a variant adapts what stands", [K, K]).
adapts_nothing(object, value, K, M) :- format(string(M), "'~w' is an object; a variant adapts its members: '~w { ... }'", [K, K]).
adapts_nothing(value, object, K, M) :- format(string(M), "'~w' is a value, not an object; a variant replaces it as a value", [K]).

%   moved_to_next_line(+Before, +After) is semidet: the codes read between
%   'Before' and 'After' end with a line's end.
moved_to_next_line(R0, R1) :-
    length(R0, N0), length(R1, N1), K is N0 - N1, K > 0, nth1(K, R0, 0'\n).

%   rest_of_line_free(+Closer, -Found)//
%   RETURN: none, what follows a value on its line is a ',', the line's
%           end, a comment, or 'Closer'; else what stands there (a string).
%           A BLANK NEVER SEPARATES (intend/61 o-10, ruled 2026-12-19).
%           Consumes nothing.
rest_of_line_free(Closer, Found) -->
    here(R),
    {   phrase(blanks, R, R2),
        (   R2 = [] -> Found = none
        ;   R2 = [C|T],
            (   memberchk(C, `\n#,`) -> Found = none
            ;   C == 0'/, T = [0'/|_] -> Found = none
            ;   C == Closer -> Found = none
            ;   string_codes(Found, [C])
            )
        )
    }.

%   separator_fault(+Ctx, +What, +Found, F0, F)//
%   RETURN: "after <What> stands ',' or the line's end, not ..." recorded
%           where the stray text begins; consumes nothing.
separator_fault(Ctx, What, Found, F0, F) -->
    here(R),
    {   phrase(blanks, R, R2), pos(Ctx, R2, P), string_codes(Found, FCs), what_it_is(FCs, W),
        format(string(M), "after ~w stands ',' or the line's end, not ~w", [What, W]),
        fault(Ctx, syntax, P, M, F0, F)
    }.

%   key_stop(+Code) is semidet: 'Code' ends a bare key -- A BARE KEY
%   FOLLOWS HOCON'S UNQUOTED TEXT (intend/61 o-10, ruled 2026-12-19); a
%   blank INSIDE it is part of the key.
key_stop(C) :- string_codes("$\"{}[]:=,+#`^?!@*&\\", Stops), memberchk(C, Stops).

%   bare_key(+Codes, -Key) is det: the bare key 'Codes' begin with -- up to
%   the first stop code, a foreign one, a '//', or the line's end -- blanks at its end
%   dropped.
bare_key(Cs, Key) :- bare_run(Cs, Run), reverse(Run, R), drop_blanks(R, R1), reverse(R1, Key).

bare_run([C|Cs], [C|Run]) :- C \== 0'\n, \+ key_stop(C), \+ (C == 0'/, Cs = [0'/|_]), \+ foreign_code(C), !, bare_run(Cs, Run).
bare_run(_, []).

drop_blanks([C|Cs], R) :- blank(C), !, drop_blanks(Cs, R).
drop_blanks(Cs, Cs).

%   entry(+Ctx, +Scope, +Obj, +Path, +Section, +Owner, F0, F)//
%   RETURN: one 'key: value' pair -- or the declaration 'variants [ ... ]' --
%           read into 'Obj', whose path is 'Path'; faults recover at the next
%           line. 'Section' is the one the entry stands in directly, 'Owner'
%           whose sections stand here.
entry(Ctx, Scope, B, Path, Section, Owner, F0, F) --> entry_as(none, Ctx, Scope, B, Path, Section, Owner, F0, F).

%   entry_as(+Form, +Ctx, +Scope, +Obj, +Path, +Section, +Owner, F0, F)//
%   RETURN: as 'entry', where 'Form' says what the entry is: A CELL of a folded
%           table -- its key stands in the table's head, its value here; all else
%           about it is an entry's affair (README H-86) -- a row of one, or, none,
%           an entry as written.
entry_as(cell(Key, Quoted), Ctx, Scope, B, Path, Section, Owner, F0, F) --> !,
    position(Ctx, KeyPos), here(KeyR),
    entry_path(Ctx, Scope, B, Key, KeyPos, Quoted, place(Path, Section, Owner, KeyR, cell(Key, Quoted), none), F0, F).
entry_as(Form, Ctx, Scope, B, Path, Section, Owner, F0, F) -->
    position(Ctx, KeyPos), peek(C0), here(KeyR),
    { Place = place(Path, Section, Owner, KeyR, Form, _) },
    { C0 == 0'" -> Quoted = true ; Quoted = false },
    key(Ctx, Key, F0, F1),
    (   { Key == none }
    ->  skip_entry(`}`), { F1 = F }
    ;   { Key == "include", Quoted == false }
    ->  %  'include' BARE IS REFUSED, IN QUOTES IT IS A KEY (2026-12-20).
        { fault(Ctx, refused, KeyPos,
                "'include' is not supported: a specification refers to nothing outside its file; a key of that name carries quotes: \"include\"",
                F1, F) },
        skip_entry(`}`)
    ;   %  Blanks only: a comment between a key and its binder leaves the
        %  key without one. A FOREIGN CHARACTER IS NAMED AND STEPPED OVER:
        %  where the binder stands behind it, the entry is read on (H-83).
        blanks, step_foreign(Ctx, Foreign, F1, F1a), peek(Binder),
        (   { Foreign == true, \+ memberchk(Binder, `:{`),
              \+ ( Binder == 0'[, ( Quoted == true ; Key \== "given" ) ) }
        ->  skip_entry(`}`), { F1a = F }
        ;   bound_entry(Ctx, Scope, B, Path, Section, Key, KeyPos, Quoted, KeyR, Place, F1a, F)
        )
    ).

%   bound_entry(...)//
%   RETURN: as 'entry//8', the key 'Key' read, the cursor at its binder.
bound_entry(Ctx, Scope, B, Path, Section, Key, KeyPos, Quoted, KeyR, Place, F1, F) -->
    (   { Key == "variants", Quoted == false }
    ->  blanks,
        { Path == 0, Section == none, state(Ctx, around, []), state(Ctx, discard, 0) -> Top = true ; Top = false },
        declaration(Ctx, KeyPos, Top, F1, F)
    ;   { Place = place(_, _, _, _, Form, Head) }, peek(C),
        (   { is_rows(Form) }
        ->  %  A ROW OF A TABLE is written '<name>: [ ... ]'.
            { Head = none },
            (   { C == 0': } -> binder(Ctx, Scope, B, Key, KeyPos, Quoted, KeyR, Place, F1, F)
            ;   { Quoted == true -> format(string(W), "\"~w\"", [Key]) ; W = Key },
                fault_at(Ctx, syntax, "a row of a table is written '~w: [ ... ]'", [W], F1, F), skip_block(`}`)
            )
        ;   { C == 0'[, ( Quoted == true ; Key \== "given" ) }
        ->  %  THE COLUMNS OF A FOLDED TABLE behind the key (README H-85).
            table_head(Ctx, Key, Head, F1, F2),
            (   { Head == none } -> skip_entry(`}`), { F2 = F }
            ;   binder(Ctx, Scope, B, Key, KeyPos, Quoted, KeyR, Place, F2, F)
            )
        ;   { Head = none }, binder(Ctx, Scope, B, Key, KeyPos, Quoted, KeyR, Place, F1, F)
        )
    ).

%   binder(...)//
%   RETURN: as 'entry//8', the cursor at the binder of the key 'Key'.
binder(Ctx, Scope, B, Key, KeyPos, Quoted, KeyR, Place, F1, F) -->
    (   peek2(C, C2),
        (   { C == 0': }
        ->  skip(1), step_foreign(Ctx, Foreign, F1, F1b), here(R),
            (   { value_missing(R, Stop) }
            ->  %  A BINDER WITH NO VALUE (intend/61 o-10): nothing is
                %  written 'null'.
                ( { Foreign == true } -> { F1b = F }
                ; fault_at(Ctx, syntax, "a value is missing after ':'; nothing is written 'null'", [], F1b, F) ),
                ( { Stop == true } -> blanks ; skip_entry(`}`) )
            ;   skip_space, peek(V),
                (   { Place = place(_, _, _, _, Form, _), is_rows(Form), V \== 0'[ }
                ->  fault_at(Ctx, syntax, "a row of a table is written '[ ... ]', a cell per column", [], F1b, F),
                    skip_block(`}`)
                ;   entry_path(Ctx, Scope, B, Key, KeyPos, Quoted, Place, F1b, F)
                )
            )
        ;   { C == 0'{ }
        ->  entry_path(Ctx, Scope, B, Key, KeyPos, Quoted, Place, F1, F)
        ;   { C == 0'+, C2 == 0'= }
        ->  fault_at(Ctx, refused, "'+=' does not exist here", [], F1, F), skip_entry(`}`)
        ;   { C == 0'= }
        ->  %  ONLY ':' BINDS (intend/61 o-10, ruled 2026-12-19).
            fault_at(Ctx, refused, "'=' does not exist here: a key is bound with ':'", [], F1, F), skip_entry(`}`)
        ;   { C \== end, key_stop(C), \+ memberchk(C, `,}]#`) }
        ->  { written(KeyR, W) },
            fault_at(Ctx, syntax, "'~c' cannot stand in a bare key: a key with it carries quotes: \"~s\"",
                     [C, W], F1, F),
            skip_entry(`}`)
        ;   fault_at(Ctx, syntax, "expected ':' or '{' after key '~w'", [Key], F1, F),
            skip_entry(`}`)
        )
    ).

%   written(+Rest, -Codes): the key as written from 'Rest' up to its binder
%   or the line's end, blanks around it dropped.
written(R, W) :-
    phrase(written_run(Run), R, _), drop_blanks(Run, R1), reverse(R1, R2), drop_blanks(R2, R3), reverse(R3, W).

written_run([C|Cs]) --> [C], { \+ memberchk(C, `:{=\n`) }, !, written_run(Cs).
written_run([]) --> [].

%   value_missing(+Rest, -Stop) is semidet: nothing but blanks, a comment, or
%   a ',', '}' or ']' follows on the line -- Stop true for the latter three.
value_missing(R, Stop) :-
    phrase(blanks, R, R2),
    (   R2 = [] -> Stop = false
    ;   R2 = [C|T],
        (   memberchk(C, `,}]`) -> Stop = true
        ;   ( memberchk(C, `\n#`) ; C == 0'/, T = [0'/|_] ) -> Stop = false
        )
    ).

%   entry_path(+Ctx, +Scope, +Obj, +Key, +KeyPos, +Quoted, +Place, F0, F)//
%   RETURN: the member the key states read into 'Obj' -- A DOT IN A BARE
%           KEY IS A PATH, as in HOCON (intend/61 o-10); a key in quotes is
%           one key, dots and all. 'Place' is place(Path, Section, Owner, Begin,
%           Form, Head): those of 'entry_as', what was left where the entry began,
%           and the rows of the table the entry opens, or none.
entry_path(Ctx, Scope, B, Key, KeyPos, Quoted, Place, F0, F) -->
    {   ( Quoted == true ; \+ sub_string(Key, _, _, _, ".") ) -> Path = [Key]
    ;   split_string(Key, ".", "", Path)
    },
    { Place = place(At, Section, _, _, _, _) },
    (   { memberchk("", Path) }
    ->  { format(string(M), "'~w' is no path: a name is missing beside a dot", [Key]),
          fault(Ctx, syntax, KeyPos, M, F0, F) },
        skip_entry(`}`)
    ;   { Section \== none, ( Path = [_, _|_] ; Path == ["given"], Quoted == false ) }
    ->  %  A SECTION ADAPTS ITS OBJECT MEMBER BY MEMBER, an object in it the
        %  members of the object of that name: written as the object is.
        {   Path = [_] -> fault(Ctx, syntax, KeyPos, "'given' stands in no variant section", F0, F)
        ;   atomic_list_concat(Path, ' { ', Opened), Path = [_, _|More],
            maplist([_, " }"]>>true, More, Closers), atomic_list_concat(Closers, Closed),
            format(string(M), "a variant section states keys as its object does, not '~w': '~w: ... }'~w",
                   [Key, Opened, Closed]),
            fault(Ctx, syntax, KeyPos, M, F0, F)
        },
        skip_entry(`}`)
    ;   {   Section == none, state(Ctx, mute, 0) -> General = true ; General = false },
        {   Section == none, state(Ctx, apply, true), state(Ctx, discard, 0) -> Apply = true ; Apply = false },
        walk(Path, Ctx, Scope, B, At, [], walk(Key, KeyPos, Quoted, Place, Scope, General, Apply), F0, F)
    ).

%   walk(+Path, +Ctx, +Scope, +Obj, +ObjPath, +Followed, +Entry, F0, F)//
%   RETURN: the member at the end of 'Path' read, from the obj 'Obj' at 'ObjPath'
%           on; 'Followed' the names behind it, newest first, 'Entry' what does
%           not change on the way. A member that a section applying overrides is
%           read from there.
walk([Name|Rest], Ctx, Scope, B, At, Followed, Entry, F0, F) -->
    {   Entry = walk(Key, KeyPos, Quoted, Place, Scope0, General, Apply),
        ( Name == "given", Quoted == false -> Given = true, As = given ; Given = false, As = key(Name) ),
        child_path(Ctx, At, As, Member),
        ( General == true, Given == false, Rest \== [] -> general_kind(Ctx, Member, object) ; true )
    },
    (   { Apply == true, Given == false, state(Ctx, picks, Picks), get_assoc(Member, Picks, Pick) }
    ->  { reverse([Name|Followed], Names) },
        overridden(Ctx, Pick, Member, Place, Scope0, Scope, B, At, Names, F0, F)
    ;   { Rest == [] }
    ->  final_member(Ctx, Scope, B, Name, Key, KeyPos, Quoted, Member, Place, General, F0, F)
    ;   { member_object(Ctx, B, Name, Quoted, Key, KeyPos, Child, F0, F1) },
        (   { Child == none } -> skip_entry(`}`), { F1 = F }
        ;   walk(Rest, Ctx, [Child|Scope], Child, Member, [Name|Followed], Entry, F1, F)
        )
    ).

%   general_kind(+Ctx, +Member, +Kind) is det: what an object states generally at
%   'Member', 'object' or 'value', is noted.
general_kind(Ctx, Member, Kind) :-
    state(Ctx, general, Kinds), put_assoc(Member, Kinds, Kind, Kinds1), set_state(Ctx, general, Kinds1).

node_kind(N, Kind) :- ( functor(N, obj, 3) -> Kind = object ; Kind = value ).

%   member_object(+Ctx, +B, +Name, +Quoted, +Key, +KeyPos, -Child, F0, F)
%   RETURN: the obj the member 'Name' of 'B' holds -- made, and empty,
%           where none stands yet; none where it stands and holds no object:
%           the path 'Key' cannot describe a member of it (fault recorded).
member_object(Ctx, B, Name, Quoted, Key, KeyPos, Child, F0, F) :-
    (   Name == "given", Quoted == false
    ->  private_of(B, KeyPos, Child), F0 = F
    ;   own_member(B, Name, N)
    ->  (   functor(N, obj, 3) -> Child = N, F0 = F
        ;   kind_text(N, K),
            format(string(M), "'~w' holds ~w; '~w' cannot describe a member of it", [Name, K, Key]),
            fault(Ctx, syntax, KeyPos, M, F0, F), Child = none
        )
    ;   Child = obj(KeyPos, [], none), add_entry(B, entry(Name, KeyPos, Child)), F0 = F
    ).

%   final_member(+Ctx, +Scope, +B, +Name, +Key, +KeyPos, +Quoted, +Member, +Place, +General, F0, F)//
%   RETURN: the member 'Name' of 'B', whose path is 'Member', read: the 'given'
%           block, an object of a section, further members of an object that
%           stands, or a value.
final_member(Ctx, Scope, B, "given", _, KeyPos, false, Member, _, _, F0, F) --> !,
    %  THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates and
    %  expressions below, part of no result.
    peek(C),
    (   { C == 0'{ }
    ->  { private_of(B, KeyPos, Own) }, skip(1), body_into(0'}, Ctx, Scope, Member, Own, F0, F)
    ;   value(Ctx, Scope, 0, false, _, F0, F1),
        { fault(Ctx, syntax, KeyPos,
                "'given' holds the keys that templates and expressions name; it is written 'given { ... }'",
                F1, F) }
    ).
final_member(Ctx, Scope0, B, Name, Key, KeyPos, _, Member, place(_, Section, Owner, _, Form, Head), General, F0, F) -->
    peek(C),
    { is_rows(Form) -> Row = true ; Row = false },
    %  AN OBJECT, HOWEVER IT IS WRITTEN: '{ }', a table of named rows, a row.
    { ( C == 0'{ ; Row == true ) -> Brace = true ; Brace = false },
    {   Section == none -> Scope = Scope0
    ;   general_value(Ctx, Scope0, Name, Owner, Value), set_state(Ctx, self, none),
        Scope = [general(Name, Value)|Scope0]
    },
    { own_member(B, Name, Standing) -> true ; Standing = none },
    { functor(Standing, obj, 3) -> Stands = true ; Stands = false },
    { row_stated(Ctx, Form, Member, Twice) },
    (   { Twice == true }
    ->  %  ONE MISTAKE, ONE FAULT: a row stated twice is refused whole.
        { format(string(M), "duplicate key '~w'; the first stands, this one is refused", [Key]),
          fault(Ctx, syntax, KeyPos, M, F0, F) },
        skip_block(`}`)
    ;   { Brace == true, Section = section(OwnerPath, _, _, Depth, Context, Record) }
    ->  %  AN OBJECT IN A SECTION ADAPTS THE MEMBERS of the general object of its
        %  name (ruled 2026-12-21): read as a section of that object.
        skip(1),
        { ( Stands == true -> Into = Standing ; Into = obj(KeyPos, [], none) ),
          child_path(Ctx, OwnerPath, key(Name), InnerPath) },
        open_object(Form, Head, Ctx, Scope, Member, Into, owner(none, InnerPath),
                    section(InnerPath, Into, Member, Depth, Context, Record), F0, F1),
        { Stands == true -> F1 = F ; enter(Ctx, B, Name, Key, KeyPos, Standing, Into, F1, F) }
    ;   { Brace == true, Stands == true }
    ->  %  FURTHER MEMBERS OF AN OBJECT THAT STANDS: described, not merged.
        { General == true -> general_kind(Ctx, Member, object) ; true },
        skip(1), open_object(Form, Head, Ctx, Scope, Member, Standing, owner(Standing, Member), none, F0, F)
    ;   {   General == true
        ->  ( ( Brace == true ; Stands == true ) -> Kind = object ; Kind = value ), general_kind(Ctx, Member, Kind)
        ;   true
        },
        (   { is_rows(Head), Brace == false }
        ->  row_list(Ctx, Scope, Member, Head, Node, F0, F1)
        ;   { is_rows(Head) ; Row == true }
        ->  skip(1), position(Ctx, At), { Node = obj(At, [], none) },
            open_object(Form, Head, Ctx, Scope, Member, Node, owner(Node, Member), none, F0, F1)
        ;   { is_cell(Form) -> InList = true ; InList = false },
            value(Ctx, Scope, Member, InList, Node, F0, F1)
        ),
        {   Node == none
        ->  F1 = F              % the value recovered already
        ;   ( General == true -> node_kind(Node, Is), general_kind(Ctx, Member, Is) ; true ),
            enter(Ctx, B, Name, Key, KeyPos, Standing, Node, F1, F)
        }
    ).

/* FOLDED TABLES (README H-85 .. H-87) --------------------------------------- */

%   row_stated(+Ctx, +Form, +Member, -Twice) is det: Twice true, the member at
%   'Member' was read as a row of the table of 'Form' before; false, it was not,
%   and is noted -- or the entry is no row, or is read into nothing.
row_stated(Ctx, Form, Member, Twice) :-
    (   is_rows(Form), state(Ctx, discard, 0)
    ->  Form = rows(Id, _, _, _), state(Ctx, rows, Seen),
        (   memberchk(Id-Member, Seen) -> Twice = true
        ;   set_state(Ctx, rows, [Id-Member|Seen]), Twice = false
        )
    ;   Twice = false
    ).

%   open_object(+Form, +Head, +Ctx, +Scope, +Path, +Into, +Owner, +Section, F0, F)//
%   RETURN: THE OBJECT THAT BEGINS AT THE CURSOR read into 'Into', by the form it
%           is written in: a row of the table of 'Form', the rows of the table
%           'Head', or entries.
open_object(Form, Head, Ctx, Scope, Path, Into, Owner, Section, F0, F) -->
    (   { is_rows(Form) } -> row(Form, Ctx, Scope, Path, Into, Owner, Section, F0, F)
    ;   { is_rows(Head) -> As = Head ; As = none },
        body_as(As, 0'}, Ctx, Scope, Path, Into, Owner, Section, F0, F)
    ).

%   table_head(+Ctx, +Key, -Rows, F0, F)//
%   RETURN: the columns of the folded table 'Key', the cursor on the '{' or ':'
%           that opens its rows; none, no table stands here (fault recorded). A
%           column is a key, written as a key. A COLUMN THAT IS NONE is a fault,
%           and the rows are read all the same: one mistake, one fault. Its faults
%           are said only where rows follow: '[ 1, 2 ]' behind a key is a list
%           whose ':' was forgotten.
table_head(Ctx, Key, Rows, F0, F) -->
    skip(1), head_loop(Ctx, [], [], Cells, H0, H, Ended),
    (   { Ended == false }
    ->  fault_at(Ctx, syntax, "unterminated columns of '~w': ']' missing", [Key], F0, F), { Rows = none }
    ;   blanks, here(R),
        {   ( R = [0':|R1] -> phrase(blanks, R1, R2) ; R = [0'[|_] -> R2 = [] ; R2 = R ),
            ( R2 = [Opener0|_], memberchk(Opener0, `{[`) -> Opener = Opener0 ; Opener = none )
        },
        (   { Opener == none }
        ->  fault_at(Ctx, syntax,
                     "behind the columns of '~w' stand its rows, '{' or ': ['; a list is written '~w: [ ... ]'",
                     [Key, Key], F0, F),
            { Rows = none }
        ;   ( { Cells == [] } -> fault_at(Ctx, syntax, "a table has a column", [], H, H1) ; { H1 = H } ),
            {   ( H0 == H1 -> Fault = false ; Fault = true ),
                F0 = H0, H1 = F,
                count_state(Ctx, tables, 1), state(Ctx, tables, Id),
                ( Opener == 0'[ -> List = true ; List = false ),
                Rows = rows(Id, Cells, Fault, List)
            }
        )
    ).

%   'Cells0': the cells read, the last first; 'Columns': Name-Path of every
%   column accepted, in the order written; 'Ended' false: the text ended first.
head_loop(Ctx, Cells0, Columns, Cells, H00, H, Ended) -->
    skip_blank, step_foreign(Ctx, Foreign, H00, H0), peek(C),
    (   { Foreign == true }
    ->  head_loop(Ctx, Cells0, Columns, Cells, H0, H, Ended)
    ;   { C == end }
    ->  { Ended = false, Cells = [], H0 = H }
    ;   { C == 0'] }
    ->  skip(1), { reverse(Cells0, Cells), Ended = true, H0 = H }
    ;   position(Ctx, P), { C == 0'" -> Quoted = true ; Quoted = false },
        key(Ctx, Name, H0, H1),
        (   { Name == none }
        ->  skip_entry(`]`), head_loop(Ctx, [none|Cells0], Columns, Cells, H1, H, Ended)
        ;   after_cell(Ctx, "a column", false, H1, H2),
            {   ( Quoted == true -> Path = [Name] ; split_string(Name, ".", "", Path) ),
                (   column_refused(Name, Path, Quoted, Columns, M)
                ->  fault(Ctx, syntax, P, M, H2, H3), Cells1 = [none|Cells0], Columns1 = Columns
                ;   H3 = H2, Cells1 = [cell(Name, Quoted)|Cells0], append(Columns, [Name-Path], Columns1)
                )
            },
            head_loop(Ctx, Cells1, Columns1, Cells, H3, H, Ended)
        )
    ).

%   column_refused(+Name, +Path, +Quoted, +Columns, -Message) is semidet: why the
%   key 'Name', the path 'Path', is no column beside 'Columns'; fails, it is one.
column_refused(Name, [First|_], false, _, M) :-
    memberchk(First, ["given", "variants", "include"]), !,
    format(string(M), "'~w' is no column; a key of that name carries quotes: \"~w\"", [Name, Name]).
column_refused(Name, Path, _, Columns, M) :-
    (   memberchk("", Path)
    ->  format(string(M), "'~w' is no path: a name is missing beside a dot", [Name])
    ;   member(_-P, Columns), P == Path
    ->  format(string(M), "column '~w' stands twice", [Name])
    %  THE FIRST COLUMN THAT LEADS THROUGH ITS PATH -- or, where none does, the
    %  one whose path is the shortest beginning of it.
    ;   member(Other-P, Columns), append(Path, _, P)
    ->  same_member(Name, Other, M)
    ;   findall(N-O, ( member(O-P, Columns), append(P, _, Path), length(P, N) ), Shorter), Shorter \== [],
        keysort(Shorter, [_-Other|_]), same_member(Name, Other, M)
    ).

same_member(Name, Other, M) :- format(string(M), "column '~w' and column '~w' state the same member", [Name, Other]).

%   after_cell(+Ctx, +What, +Brace, F0, F)//
%   RETURN: past what follows a cell -- or a column, a row: 'What' -- on its line:
%           a fault where something stands there that is no ',', comment or ']',
%           the junk stepped over. 'Brace' true: a '}' may stand there, it is its
%           owner's.
after_cell(Ctx, What, Brace, F00, F) -->
    rest_of_line_free(0'], Found),
    step_foreign(Ctx, Foreign, F00, F0),
    (   { Foreign == true }
    ->  rest_of_line_free(0'], Rest),
        ( { cell_free(Rest, Brace) } -> [] ; skip_unquoted ), { F0 = F }
    ;   { cell_free(Found, Brace) }
    ->  { F0 = F }
    ;   separator_fault(Ctx, What, Found, F0, F), blanks, skip_unquoted
    ).

cell_free(none, _) :- !.
cell_free("}", true).

%   row_list(+Ctx, +Scope, +Path, +Rows, -ListNode, F0, F)//
%   RETURN: the rows of the folded table 'Rows' up to ']', an obj each. The cursor
%           stands on the '['.
row_list(Ctx, Scope, Path, Rows, list_node(Items, P), F0, F) -->
    position(Ctx, P), skip(1), row_items(Ctx, Scope, Path, Rows, [], Items, F0, F).

row_items(Ctx, Scope, Path, Rows, Acc, Items, F00, F) -->
    skip_blank, step_foreign(Ctx, Foreign, F00, F0), peek(C),
    (   { Foreign == true }
    ->  row_items(Ctx, Scope, Path, Rows, Acc, Items, F0, F)
    ;   { C == end }
    ->  fault_at(Ctx, syntax, "unterminated table: ']' missing", [], F0, F), { reverse(Acc, Items) }
    ;   { C == 0'} }
    ->  fault_at(Ctx, syntax, "unterminated table: ']' missing before '}'", [], F0, F), { reverse(Acc, Items) }
    ;   { C == 0'] }
    ->  skip(1), { reverse(Acc, Items), F0 = F }
    ;   { C == 0'@ }
    ->  table_section_refused(Ctx, Rows, F0, F1), row_items(Ctx, Scope, Path, Rows, Acc, Items, F1, F)
    ;   { C == 0'[ }
    ->  here(R0), skip(1), position(Ctx, P),
        { length(Acc, I), child_path(Ctx, Path, item(I), Member), Into = obj(P, [], none) },
        row(Rows, Ctx, Scope, Member, Into, owner(Into, Member), none, F0, F1),
        here(R1),
        (   { R1 == [] ; moved_to_next_line(R0, R1) }
        ->  { F1 = F2 }
        ;   rest_of_line_free(0'], Found),
            { phrase(blanks, R1, Rb), ( Rb = [Cf|_], foreign_code(Cf) -> ForeignAt = true ; ForeignAt = false ) },
            (   { Found \== none, Found \== "}", ForeignAt == false }
            ->  separator_fault(Ctx, "a row", Found, F1, F2), blanks, skip_unquoted
            ;   { F1 = F2 }
            )
        ),
        row_items(Ctx, Scope, Path, Rows, [Into|Acc], Items, F2, F)
    ;   fault_at(Ctx, syntax, "a row of a table is written '[ ... ]', a cell per column", [], F0, F1),
        skip_block(`]`),
        row_items(Ctx, Scope, Path, Rows, Acc, Items, F1, F)
    ).

%   row(+Rows, +Ctx, +Outer, +Path, +Into, +Owner, +Section, F0, F)//
%   RETURN: the obj 'Into' with the cells up to ']' as the members the columns
%           name. The cursor stands behind the '['. A CELL IS READ BY 'entry_as',
%           its column as the key: only so does a variant reach it (README H-86).
%           'Path', 'Owner', 'Section': where the row stands, as a body's.
row(Rows, Ctx, Outer, Path, Into, Owner, Section, F0, F) -->
    here(R),
    { pos(Ctx, R, position(L, C0)), C1 is C0 - 1, Rows = rows(_, _, HeadFault, _) },
    row_loop(Rows, Ctx, [Into|Outer], Path, Into, Owner, Section, position(L, C1), 0, HeadFault, R, F0, F).

%   'N' cells are read; 'Fault' true: the count is not held against the row;
%   'Last': what was left where the cell read last began.
row_loop(Rows, Ctx, Scope, Path, Into, Owner, Section, Begin, N, Fault, Last, F00, F) -->
    skip_blank, step_foreign(Ctx, Foreign, F00, F0), peek(C), here(R),
    { Rows = rows(_, Cells, HeadFault, _), length(Cells, CellN) },
    (   { Foreign == true }
    ->  row_loop(Rows, Ctx, Scope, Path, Into, Owner, Section, Begin, N, Fault, Last, F0, F)
    ;   { C == 0'] }
    ->  skip(1), { row_ended(Ctx, Cells, Begin, N, Fault, F0, F) }
    ;   {   later_line(Last, R), ( ( Fault == true ; N >= CellN ) -> Bare = true ; Bare = false ),
            row_begins(Ctx, R, Bare)
        ->  Lost = true
        ;   Lost = false
        },
        (   { C == end ; C == 0'} ; Lost == true }
        ->  %  THE NEXT ROW, or what holds the table, begins: the ']' is missing --
            %  said once, and never where a fault ate it.
            {   Lost == true, Fault == true, HeadFault == false -> F0 = F
            ;   fault(Ctx, syntax, Begin, "unterminated row: ']' missing", F0, F)
            },
            ( { Lost == true } -> { line_start(Last, R, Start) }, rest_is(Start) ; [] )
        ;   cell(Rows, Ctx, Scope, Path, Into, Owner, Section, N, Fault, C, F0, F1),
            here(R1),
            (   { same_length(R, R1) } -> skip(1), { F1 = F2 }
            ;   { F0 == F1 } -> ( { R1 == [] } -> { F1 = F2 } ; after_cell(Ctx, "a cell", true, F1, F2) )
            ;   { F1 = F2 }
            ),
            { ( Fault == true ; F0 \== F2 ) -> Fault1 = true ; Fault1 = false },
            { N1 is N + 1 },
            row_loop(Rows, Ctx, Scope, Path, Into, Owner, Section, Begin, N1, Fault1, R, F2, F)
        )
    ).

row_ended(Ctx, Cells, Begin, N, Fault, F0, F) :-
    length(Cells, CellN),
    (   N < CellN, Fault == false
    ->  length(Read, N), append(Read, Lacking, Cells),
        findall(Q, ( member(cell(K, _), Lacking), format(string(Q), "'~w'", [K]) ), Qs),
        atomic_list_concat(Qs, ', ', List),
        format(string(M), "the row lacks ~w; a cell that holds nothing is written 'null'", [List]),
        fault(Ctx, syntax, Begin, M, F0, F)
    ;   F0 = F
    ).

%   cell(+Rows, ..., +N, +Fault, +Code, F0, F)//
%   RETURN: the cell at the cursor, which begins with 'Code', the N+1st of its
%           row, read into 'Into'.
cell(Rows, Ctx, Scope, Path, Into, Owner, Section, N, Fault, C, F0, F) -->
    { Rows = rows(_, Cells, _, _), length(Cells, CellN), ( nth0(N, Cells, Cell0) -> Cell = Cell0 ; Cell = none ) },
    (   { C == 0'@ }
    ->  table_section_refused(Ctx, Rows, F0, F)
    ;   { Cell == none }
    ->  (   { N >= CellN, Fault == false }
        ->  fault_at(Ctx, syntax, "the row has more cells than the table columns (~d)", [CellN], F0, F)
        ;   { F0 = F }
        ),
        %  What stands in no column is read into nothing, without a word.
        value(Ctx, Scope, 0, true, _, _, [])
    ;   { Section == none }
    ->  entry_as(Cell, Ctx, Scope, Into, Path, none, Owner, F0, F)
    ;   section_entry(Cell, Ctx, Scope, Section, Path, Owner, F0, F)
    ).

%   later_line(+Before, +After) is semidet: a line's end lies between them.
later_line(R0, R1) :-
    length(R0, N0), length(R1, N1), K is N0 - N1, K > 0, length(Read, K), append(Read, _, R0), memberchk(0'\n, Read).

%   line_start(+Before, +After, -Start) is det: what is left at the beginning of
%   the line 'After' stands in, 'Before' standing in an earlier one.
line_start(R0, R1, Start) :- length(R0, N0), length(R1, N1), K is N0 - N1, line_start_(K, R0, R0, Start).

line_start_(0, _, Best, Best) :- !.
line_start_(K, [C|T], Best, Start) :-
    K1 is K - 1, ( C == 0'\n -> line_start_(K1, T, T, Start) ; line_start_(K1, T, Best, Start) ).

%   row_begins(+Ctx, +Rest, +Bare) is semidet: what begins at 'Rest' is the table's
%   next row and no cell: 'key: [' -- or a bare '[' where 'Bare' says that no
%   cell is due: behind a fault, behind the last column.
row_begins(_, [0'[|_], Bare) :- !, Bare == true.
row_begins(Ctx, R, _) :-
    R = [C|_], \+ memberchk(C, `\n]}@$!~{`),
    phrase(key(Ctx, Key, _, []), R, R1), !, Key \== none,
    phrase(blanks, R1, R2), R2 = [0':|R3], phrase(blanks, R3, R4), R4 = [0'[|_].

%   table_section_refused(+Ctx, +Rows, F0, F)//
%   RETURN: past a variant section that stands inside the folded table 'Rows': a
%           fault that names the form that adapts it (README H-86).
table_section_refused(Ctx, rows(_, _, _, List), F0, F) -->
    here([_|R]), { section_named(R, Cs) },
    (   { List == true }
    ->  fault_at(Ctx, syntax,
                 "a table holds rows only; a variant adapts the list of rows from outside, as a whole: '@~s { <table> [ ... ]: [ ... ] }'",
                 [Cs], F0, F)
    ;   fault_at(Ctx, syntax,
                 "a table holds rows only; a variant adapts a cell from outside: '@~s { <table> { <row> { <column>: ... } } }'",
                 [Cs], F0, F)
    ),
    skip_block(`}]`).

section_named([C|T], [C|Cs]) :-
    ( C >= 0'A, C =< 0'Z ; C >= 0'0, C =< 0'9 ; C == 0'_ ; C == 0'. ), !, section_named(T, Cs).
section_named(_, []).

%   skip_block(+CloserSet)//
%   RETURN: past what is left of a faulty entry as 'skip_entry' steps -- and past
%           the '{ }' and '[ ]' it opens, over as many lines as they take, texts
%           and comments passed over.
skip_block(Set, S0, S) :- block_rest(S0, Set, 0, S).

block_rest([], _, _, []).
block_rest([C|T], Set, D, S) :-
    (   C == 0'\n -> ( D =< 0 -> S = T ; block_rest(T, Set, D, S) )
    ;   ( C == 0'# ; C == 0'/, T = [0'/|_] )
    ->  skip_line([C|T], S1), ( D =< 0 -> S = S1 ; block_rest(S1, Set, D, S) )
    ;   C == 0'" -> string_rest(T, T1), block_rest(T1, Set, D, S)
    ;   memberchk(C, `{[`) -> D1 is D + 1, block_rest(T, Set, D1, S)
    ;   memberchk(C, `}]`)
    ->  (   D =:= 0, memberchk(C, Set) -> S = [C|T]
        ;   D1 is D - 1, block_rest(T, Set, D1, S)
        )
    ;   C == 0',, D =< 0 -> S = [C|T]
    ;   block_rest(T, Set, D, S)
    ).

%   enter(+Ctx, +B, +Name, +Key, +KeyPos, +Standing, +Node, F0, F) is det: 'Node'
%   the value of 'Name' in 'B', which holds 'Standing' for it: none, or a fault.
enter(Ctx, B, Name, Key, KeyPos, Standing, Node, F0, F) :-
    (   Standing == none -> add_entry(B, entry(Name, KeyPos, Node)), F0 = F
    ;   format(string(M), "duplicate key '~w'; the first stands, this one is refused", [Key]),
        fault(Ctx, syntax, KeyPos, M, F0, F)
    ).

%   general_value(+Ctx, +Scope, +Name, +Owner, -Node) is det: the value that
%   '{name}' names in the section's entry for 'Name' (ruled 2026-12-21): what the
%   object states generally ABOVE the section (H-23) -- or, where the entry is read
%   in the general key's place, the value standing there; none, where none is.
general_value(Ctx, Scope, Name, owner(Obj, _), Node) :-
    (   state(Ctx, self, Name-Held) -> Node = Held
    ;   %  An object in a section: its general object is the value the enclosing
        %  entry names, the innermost in scope.
        ( Obj \== none -> O = Obj ; memberchk(general(_, O), Scope) ),
        functor(O, obj, 3), own_member(O, Name, N)
    ->  Node = N
    ;   Node = none
    ).

%   overridden(+Ctx, +Pick, +Member, +Place, +Scope0, +Scope, +B, +At, +Names, F0, F)//
%   RETURN: the cursor behind the entry that began at the 'Begin' of 'Place'. It
%           states the member 'Member' of the obj 'B', at 'At', that a section
%           applying overrides: the statement is read into nothing -- its faults
%           remain faults -- and, where the member is stated the first time, THE
%           ENTRY OF THE DEEPEST SECTION THAT APPLIES IS READ HERE, with the scope
%           of this place, 'Scope': every relation below sees the variant's value
%           (README H-73). Its faults were said where the section stands; here it
%           is read without a word, '{name}' standing for the general value.
overridden(Ctx, pick(Entry, BodyPath, Depth, Context, Cell), Member, place(Path, _, _, Begin, Form, _), Scope0, Scope, B, At, Names, F0, F) -->
    rest_is(Begin),
    { pos(Ctx, Begin, P), Void = obj(P, [], none), count_state(Ctx, discard, 1) },
    entry_as(Form, Ctx, Scope0, Void, Path, none, owner(Void, Path), F0, F),
    {   count_state(Ctx, discard, -1), state(Ctx, applied, Applied),
        (   memberchk(Member, Applied) -> true
        ;   %  THE GENERAL VALUE: the statement just read into nothing holds it,
            %  perhaps down a path.
            ( stated_down(Names, Void, Held) -> true ; Held = none ),
            last(Names, Name), state(Ctx, around, Around),
            set_state(Ctx, applied, [Member|Applied]), set_state(Ctx, around, Context), set_state(Ctx, self, Name-Held),
            count_state(Ctx, mute, 1),
            once(phrase(entry_as(Cell, Ctx, Scope, B, BodyPath, section(At, B, BodyPath, Depth, Context, false),
                                 owner(B, At), _, []),
                        Entry, _)),
            count_state(Ctx, mute, -1), set_state(Ctx, around, Around), set_state(Ctx, self, none)
        )
    }.

stated_down([], N, N).
stated_down([K|Ks], B, N) :- functor(B, obj, 3), own_member(B, K, M), stated_down(Ks, M, N).

/* THE VARIANT SECTIONS and the declaration (README section 16) ------------- */

%   namespace_of(+Name, -Namespace) is det: what stands before the last dot of the
%   variant's name; all of it, where it has none.
namespace_of(Name, Ns) :-
    split_string(Name, ".", "", Parts),
    (   append([I|Is], [_], Parts) -> atomic_list_concat([I|Is], '.', A), atom_string(A, Ns)
    ;   Ns = Name
    ).

%   variant_name(+Codes, -Name, -Rest) is det: the letters, digits and '_' that
%   begin 'Codes', and what follows.
variant_name([C|Cs], [C|Name], Rest) :- C < 128, ( code_type(C, alnum) ; C == 0'_ ), !, variant_name(Cs, Name, Rest).
variant_name(Cs, [], Cs).

%   variant_path(+Codes, -Path, -Rest) is det: the names parted by dots that begin
%   'Codes' -- "OS.WINDOWS" of "OS.WINDOWS {" --, [] where none does.
variant_path(Cs, Path, Rest) :-
    variant_name(Cs, First, R),
    (   First \== [], R = [0'.|R1], variant_path(R1, Further, R2), Further \== []
    ->  append(First, [0'.|Further], Path0), Rest0 = R2
    ;   Path0 = First, Rest0 = R
    ),
    Path = Path0, Rest = Rest0.

%   section_word(-Word)//
%   RETURN: the variant named at the cursor, which stands behind its '@'; "" where
%           none is; it is stepped over, and the blanks behind it.
section_word(Word) --> here(R), { variant_path(R, Cs, R1), string_codes(Word, Cs) }, rest_is(R1), blanks.

%   section_wrong(+Ctx, +Word, +Level, -Message) is semidet: what is wrong with a
%   section for the variant 'Word' at this place; fails where nothing is.
section_wrong(_, "", _, "'@' alone names no variant: a section is '@<NAMESPACE>.<VARIANT> { ... }'") :- !.
section_wrong(Ctx, Word, _, M) :- namespace_of(Word, Word), !,
    state(Ctx, declared, Known), string_concat(".", Word, End),
    findall(T, ( member(V, Known), once(sub_string(V, _, _, 0, End)), format(string(T), "'@~w'", [V]) ), Full),
    ( Full == [] -> format(string(S), "'@<NAMESPACE>.~w'", [Word]) ; atomic_list_concat(Full, ' or ', S) ),
    format(string(M), "'@~w' names no variant: a section names a variant with its namespace, ~w", [Word, S]).
section_wrong(Ctx, Word, _, M) :- state(Ctx, declared, Known), \+ memberchk(Word, Known), !,
    namespace_of(Word, Ns),
    include([V]>>( once(sub_string(V, _, _, _, ".")), namespace_of(V, Ns) ), Known, Sisters),
    (   Sisters == []
    ->  format(string(M), "'@~w' is not declared: 'variants [ ... ]' above declares no namespace '~w'", [Word, Ns])
    ;   at_list(Sisters, List), format(string(M), "'@~w' is not declared; '~w' has ~w", [Word, Ns, List])
    ).
section_wrong(_, Word, Level, M) :- last(Level, stands(First, _, _, _)), \+ same_namespace(First, Word), !,
    format(string(M), "'@~w' stands beside '@~w': the sections of one level select within one namespace", [Word, First]).
section_wrong(_, Word, Level, M) :- memberchk(stands(Word, _, _, _), Level), !,
    format(string(M), "'@~w' stands twice at this level", [Word]).
section_wrong(Ctx, Word, _, M) :-
    state(Ctx, around, Around), split_string(Word, ".", "", [Root|_]),
    member(Outer-_, Around), split_string(Outer, ".", "", [Root|_]), !,
    string_concat(Outer, ".", Begin), \+ sub_string(Word, 0, _, _, Begin),
    format(string(M), "'@~w' inside '@~w' can never apply", [Word, Outer]).

same_namespace(A, B) :- namespace_of(A, Ns), namespace_of(B, Ns).

%   relation_wrong(+Word, +Level, +Base, -Message) is semidet: what is wrong with
%   the relation of a section for 'Word' to 'Base'; fails where nothing is.
relation_wrong(Word, _, "", M) :- !,
    format(string(M), "'@~w :' relates to a section: '@~w : @<NAMESPACE>.<VARIANT> { ... }'", [Word, Word]).
relation_wrong(Word, _, Base, M) :- \+ same_namespace(Word, Base), !,
    format(string(M), "'@~w' lies in another namespace than '@~w': a variant relates to one of its own namespace", [Base, Word]).
relation_wrong(Word, Level, Base, M) :- \+ memberchk(stands(Base, _, _, _), Level),
    format(string(M), "'@~w : @~w': no section '@~w' stands above at this level; a variant relates to one stated before it",
           [Word, Base, Base]).

%   variant_section(+Ctx, +Scope, +Owner, +Path, +Level, -Level1, F0, F)//
%   RETURN: the sections of this level with the one at the cursor,
%           '@NAMESPACE.NAME { ... }', which is read; its entries belong to
%           'Owner'. It applies where its variant is read for and every section
%           around it applies; every section is read for its faults in every
%           reading (README H-70 .. H-74).
variant_section(Ctx, Scope, Owner, Path, Level, Level1, Fa, F) -->
    position(Ctx, At), skip(1), step_foreign(Ctx, Foreign1, Fa, Fb),
    section_word(Word), step_foreign(Ctx, Foreign2, Fb, Fc), peek(C),
    %  A VARIANT RELATION (ruled 2026-12-21): '@OS.MACOS : @OS.BSD { ... }' --
    %  here MACOS reads as BSD does, and as its own entries say.
    (   { C == 0': }
    ->  skip(1), blanks, step_foreign(Ctx, Foreign3, Fc, Fd), position(Ctx, BaseAt), peek(C1),
        ( { C1 == 0'@ } -> skip(1), section_word(Named) ; { Named = "" } ),
        step_foreign(Ctx, Foreign4, Fd, F0)
    ;   { Named = none, BaseAt = none, Foreign3 = false, Foreign4 = false, Fc = F0 }
    ),
    peek(Brace),
    (   { Brace \== 0'{ }
    ->  { Word == "" -> Shown = "<NAMESPACE>.<VARIANT>" ; Shown = Word },
        ( { memberchk(true, [Foreign1, Foreign2, Foreign3, Foreign4]) } -> { F0 = F }
        ; fault_at(Ctx, syntax, "a variant section is written '@~w { ... }'", [Shown], F0, F) ),
        skip_entry(`}`), { Level1 = Level }
    ;   skip(1), here(Begin),
        {   (   section_wrong(Ctx, Word, Level, M)
            ->  Wrong = true, Base = none, fault(Ctx, syntax, At, M, F0, F1)
            ;   Wrong = false,
                (   Named \== none, relation_wrong(Word, Level, Named, M)
                ->  Base = none, fault(Ctx, syntax, BaseAt, M, F0, F1)
                ;   Base = Named, F1 = F0
                )
            ),
            child_path(Ctx, Path, section(Word), BodyPath),
            state(Ctx, around, Around), state(Ctx, names, Names),
            (   Wrong == false, state(Ctx, discard, 0), memberchk(Word, Names), \+ Around = [_-false|_]
            ->  Applies = true, push_state(Ctx, triggered, Word)
            ;   Applies = false
            ),
            ( Applies == true, state(Ctx, apply, false) -> Record = true ; Record = false ),
            Context = [Word-Applies|Around], length(Context, Depth),
            (   Wrong == true -> Level1 = Level
            ;   Level1 = [stands(Word, Begin, BodyPath, Base)|Level], push_state(Ctx, seen, Word)
            ),
            set_state(Ctx, around, Context),
            Owner = owner(_, OwnerPath),
            %  THE SECTIONS IT RELATES TO apply here as well, beneath it: read
            %  again in silence, picking, each a step shallower than the one that
            %  names it.
            (   Record == true
            ->  count_state(Ctx, mute, 1),
                related(Base, 1, Ctx, Scope, Owner, Level, At, Depth, Context),
                count_state(Ctx, mute, -1)
            ;   true
            ),
            Body = obj(At, [], none)
        },
        body_of(0'}, Ctx, Scope, BodyPath, Body, Owner, section(OwnerPath, Body, BodyPath, Depth, Context, Record), F1, F),
        { set_state(Ctx, around, Around) }
    ).

related(Base, I, Ctx, Scope, Owner, Level, At, Depth, Context) :-
    (   memberchk(stands(Base, Begin, BodyPath, Next), Level)
    ->  Body = obj(At, [], none), Into = obj(At, [], none), Owner = owner(_, OwnerPath), Shallower is Depth - I / 1000.0,
        once(phrase(body_of(0'}, Ctx, Scope, BodyPath, Into, Owner,
                            section(OwnerPath, Body, BodyPath, Shallower, Context, true), _, []), Begin, _)),
        I1 is I + 1, related(Next, I1, Ctx, Scope, Owner, Level, At, Depth, Context)
    ;   true
    ).

%   declaration(+Ctx, +KeyPos, +Top, F0, F)//
%   RETURN: 'variants [ ... ]' read at the cursor (behind the key) -- a tree of
%           names, '@' before each namespace -- into the declared variants where it
%           is the text's one declaration at its outermost level ('Top' true); read
%           for its faults alone, else (README H-70).
declaration(Ctx, KeyPos, Top, Fa, F) -->
    peek(C0), ( { C0 == 0': } -> skip(1), blanks, step_foreign(Ctx, _, Fa, F0) ; { Fa = F0 } ), peek(C),
    (   { C \== 0'[ }
    ->  { fault(Ctx, syntax, KeyPos, "'variants' declares the variants of a text: 'variants [ @OS [ WINDOWS, LINUX ] ]'", F0, F) },
        skip_entry(`}`)
    ;   skip(1),
        {   Top == false
        ->  Keep = false, fault(Ctx, syntax, KeyPos, "'variants' is declared at the outermost level of a text", F0, F1)
        ;   \+ state(Ctx, own, none)
        ->  Keep = false, fault(Ctx, syntax, KeyPos, "'variants' is declared once in a text", F0, F1)
        ;   Keep = true, set_state(Ctx, own, []), F0 = F1
        },
        declared_names(Ctx, Keep, [named("")], none, none, F1, F)
    ).

%   declared_names(+Ctx, +Keep, +Open, +Last, +Bare, F0, F)//: 'Open' are THE LISTS
%   OPEN, innermost first: what they declare members of -- named(Path), or refused,
%   and so is what the '[' of a refused name holds; 'Last' the name just read;
%   'Bare' Name-Position, a namespace whose '[' has not come yet.
declared_names(Ctx, Keep, Open, Last, Bare, Fa, F) -->
    skip_blank, step_foreign(Ctx, Foreign, Fa, Fb),
    (   { Foreign == true } -> declared_names(Ctx, Keep, Open, Last, Bare, Fb, F)
    ;   declared_names_on(Ctx, Keep, Open, Last, Bare, Fb, F)
    ).
declared_names_on(Ctx, Keep, Open, Last, Bare, F0, F) -->
    peek(C),
    {   Bare = Name-BareAt, C \== end, C \== 0'[
    ->  format(string(M0), "'@~w' declares no variant: '@~w [ <NAME>, ... ]'", [Name, Name]),
        fault(Ctx, syntax, BareAt, M0, F0, F1)
    ;   F0 = F1
    },
    (   { C == end }
    ->  fault_at(Ctx, syntax, "unterminated declaration: ']' missing", [], F1, F)
    ;   { C == 0'] }
    ->  skip(1), ( { Open = [_, _|_] } -> { Open = [_|Outer] }, declared_names(Ctx, Keep, Outer, none, none, F1, F) ; { F1 = F } )
    ;   { C == 0'[ }
    ->  (   { Last == none }
        ->  fault_at(Ctx, syntax, "'[' follows a name: '<NAME> [ ... ]'", [], F1, F2), { Of = refused }
        ;   { Of = Last, F1 = F2 }
        ),
        skip(1), declared_names(Ctx, Keep, [Of|Open], none, none, F2, F)
    ;   position(Ctx, At),
        ( { C == 0'@ } -> skip(1), step_foreign(Ctx, _, F1, F1a), { Marked = true } ; { Marked = false, F1 = F1a } ),
        here(R), { variant_name(R, WordCs, R1) },
        (   { WordCs == [] }
        ->  found_text(T), { string_codes(T, TCs), what_it_is(TCs, W),
                             format(string(M), "~w cannot stand in 'variants [ ... ]'", [W]), fault(Ctx, syntax, At, M, F1a, F2) },
            skip(1), declared_names(Ctx, Keep, Open, none, none, F2, F)
        ;   rest_is(R1),
            { string_codes(Word, WordCs), Open = [Of|_], declared_name(Of, Ctx, Keep, At, Word, Marked, Named, F1a, F2) },
            behind_name(Ctx, At, F2, F3),
            { Named = named(_), Open = [_] -> Bare1 = Word-At ; Bare1 = none },
            declared_names(Ctx, Keep, Open, Named, Bare1, F3, F)
        )
    ).

%   declared_name(+Of, +Ctx, +Keep, +At, +Word, +Marked, -Named, F0, F) is det:
%   'Word' declared as a member of 'Of', named(Path); refused, with a fault, where
%   it is written wrongly or stands in a list already refused.
declared_name(refused, _, _, _, _, _, refused, F, F) :- !.
declared_name(named(Of), Ctx, Keep, At, Word, Marked, Named, F0, F) :-
    string_codes(Word, Cs),
    (   ( member(C, Cs), C >= 0'a, C =< 0'z
        ->  format(string(M), "'~w': a variant is written in capitals, digits and '_'", [Word])
        ;   Of == "", Marked == false
        ->  format(string(M), "'~w': a namespace is written '@~w'", [Word, Word])
        ;   Of \== "", Marked == true
        ->  format(string(M), "'@~w': a member is written without '@'", [Word])
        )
    ->  Named = refused, fault(Ctx, syntax, At, M, F0, F)
    ;   ( Of == "" -> Path = Word ; format(string(Path), "~w.~w", [Of, Word]) ), Named = named(Path),
        (   Keep == false -> F0 = F
        ;   state(Ctx, own, Own), memberchk(Path, Own)
        ->  format(string(M), "'@~w' is declared twice", [Path]), fault(Ctx, syntax, At, M, F0, F)
        ;   %  A NAME A TABLE HANDED IN DECLARES TOO is the same name: the
            %  declarations meet, they do not collide.
            push_state(Ctx, own, Path), state(Ctx, declared, Known),
            ( memberchk(Path, Known) -> true ; append(Known, [Path], Known1), set_state(Ctx, declared, Known1) ),
            F0 = F
        )
    ).

%   behind_name(+Ctx, +At, F0, F)//
%   RETURN: the cursor where it is, what follows the name at 'At' may; behind the
%           junk, else (a fault).
behind_name(Ctx, At, F0, F) -->
    here(R0), blanks, peek2(C, C1),
    (   { C \== end, \+ memberchk(C, `,[]#\n`), \+ ( C == 0'/, C1 == 0'/ ), \+ foreign_code(C) }
    ->  { what_it_is([C], W), format(string(M), "after a name stands ',', '[', ']' or the line's end, not ~w", [W]),
          fault(Ctx, syntax, At, M, F0, F) },
        skip_unquoted
    ;   rest_is(R0), { F0 = F }
    ).

%   key(+Ctx, -Key, F0, F)//
%   RETURN: the key as a string -- in quotes, or HOCON's unquoted text;
%           none where no key stands here (fault recorded).
key(Ctx, Key, F0, F) -->
    position(Ctx, At), peek3(C, C2, C3),
    (   { C == 0'", C2 == 0'", C3 == 0'" }
    ->  { fault(Ctx, syntax, At, "a text of several lines is no key: a key stands in one pair of double quotes",
                F0, F), Key = none }
    ;   { C == 0'" }
    ->  quoted(Ctx, K, F0, F1),
        (   { K == "" } -> { fault(Ctx, syntax, At, "a key is not empty", F1, F), Key = none }
        ;   { Key = K, F1 = F }
        )
    ;   here(R), { bare_key(R, Cs) },
        (   { Cs == [] }
        ->  { phrase(found_text(T), R, _), string_codes(T, TCs), what_it_is(TCs, W) },
            fault_at(Ctx, syntax, "expected a key, found ~w", [W], F0, F), { Key = none }
        ;   { Cs == `$` ; all_in(Cs, `+-*/!%&|^~<>=`) }
        ->  { what_it_is(Cs, W), pos(Ctx, R, P), format(string(M), "expected a key, found ~w", [W]),
              fault(Ctx, syntax, P, M, F0, F), Key = none }
        ;   { length(Cs, N), string_codes(Key, Cs), F0 = F }, skip(N)
        )
    ).

%   value(+Ctx, +Scope, +Path, +InList, -Node, F0, F)//
%   RETURN: the value here; none where nothing
%           usable stands (fault recorded). 'InList': an empty value is a fault, not
%           null -- in a list there is no key it could belong to. 'Path' names
%           the value from the document.
value(Ctx, Scope, Path, InList, Node, F0, F) -->
    skip_space, position(Ctx, P), peek3(C, C2, C3),
    (   { C == 0'{ }
    ->  skip(1), body(0'}, Ctx, Scope, Path, Node, F0, F)
    ;   { C == 0'[ }
    ->  skip(1), list(Ctx, Scope, Path, P, Node, F0, F)
    ;   { C == 0'~, C2 == 0'[ }
    ->  skip(2), joined_list(Ctx, Scope, Path, P, [], false, Node, F0, F)
    ;   { C == 0'$, C2 == 0'" }
    ->  template(Ctx, Scope, P, Node, F0, F)
    ;   { C == 0'!, C2 == 0'{ }
    ->  derived(Ctx, Scope, P, Node, F0, F)
    ;   { C == 0'!, C2 == 0'" }
    ->  refused_quoted_expression(Ctx, P, Node, F0, F)
    ;   { C == 0'", C2 == 0'", C3 == 0'" }
    ->  triple(Ctx, V, F0, F), { V == none -> Node = none ; Node = scalar_node(V, P) }
    ;   { C == 0'" }
    ->  quoted(Ctx, V, F0, F), { V == none -> Node = none ; Node = scalar_node(V, P) }
    ;   { C == 0'$, C2 == 0'{ }
    ->  { fault(Ctx, refused, P,
                "substitutions '${...}' do not exist here: a specification refers to nothing outside its file",
                F0, F) },
        skip_entry(`}]`), { Node = none }
    ;   bare(Ctx, P, InList, Node, F0, F)
    ).

%   list(+Ctx, +Scope, +Path, +Position, -ListNode, F0, F)//
%   RETURN: the items up to ']'.
list(Ctx, Scope, Path, P, list_node(Items, P), F0, F) --> list_loop(Ctx, Scope, Path, [], Items, F0, F).

list_loop(Ctx, Scope, Path, Acc, Items, F00, F) -->
    skip_blank, step_foreign(Ctx, Foreign, F00, F0), peek(C),
    (   { Foreign == true }
    ->  list_loop(Ctx, Scope, Path, Acc, Items, F0, F)
    ;   { C == end }
    ->  fault_at(Ctx, syntax, "unterminated list: ']' missing", [], F0, F), { reverse(Acc, Items) }
    ;   { C == 0'] }
    ->  skip(1), { reverse(Acc, Items), F0 = F }
    ;   { C == 0', }
    ->  skip(1), list_loop(Ctx, Scope, Path, Acc, Items, F0, F)
    ;   { C == 0'} }
    ->  %  A BRACE CLOSES THE OBJECT AROUND THE LIST: the ']' was forgotten.
        %  Said once, the brace left to its owner.
        fault_at(Ctx, syntax, "unterminated list: ']' missing before '}'", [], F0, F),
        { reverse(Acc, Items) }
    ;   { length(Acc, I), child_path(Ctx, Path, item(I), Member) },
        here(Before), value(Ctx, Scope, Member, true, Item, F0, F1), here(After),
        (   { Item == none }
        ->  %  NO VALUE READ AND NOTHING CONSUMED: step over the code the
            %  value refused, or the loop never ends.
            ( { same_length(Before, After) } -> skip(1) ; [] ),
            list_loop(Ctx, Scope, Path, Acc, Items, F1, F)
        ;   item_end(Ctx, _, F1, F2),
            list_loop(Ctx, Scope, Path, [Item|Acc], Items, F2, F)
        )
    ).

%   item_end(+Ctx, -Ok, F0, F)//
%   RETURN: Ok true, what follows an item on its line may; false, not: one fault,
%           the junk stepped over to the next ',', closer or line end (python
%           hwucon, 2026-12-20).
item_end(Ctx, Ok, F00, F) -->
    step_foreign(Ctx, Foreign, F00, F0),
    rest_of_line_free(0'], Found),
    (   { Foreign == true }
    ->  ( { Found == none ; Found == "}" } -> [] ; skip_unquoted ), { Ok = false, F0 = F }
    ;   { Found == none ; Found == "}" } -> { Ok = true, F0 = F }
    ;   separator_fault(Ctx, "an item", Found, F0, F), blanks, skip_unquoted, { Ok = false }
    ).

%   joined_list(+Ctx, +Scope, +Path, +P, +Acc, +Faulty, -Node, F0, F)//
%   RETURN: the LIST RELATION '~[ ... ]' (ruled 2026-12-21): the list of the items
%           in the order written, every '{name}' replaced by the items of the LIST
%           the key 'name' holds above this place; none, where it is faulty (faults
%           recorded). It joins, and nothing else.
joined_list(Ctx, Scope, Path, P, Acc, Faulty, Node, F00, F) -->
    skip_blank, step_foreign(Ctx, Foreign, F00, F0), peek(C),
    (   { Foreign == true }
    ->  joined_list(Ctx, Scope, Path, P, Acc, true, Node, F0, F)
    ;   { C == end }
    ->  fault_at(Ctx, syntax, "unterminated list: ']' missing", [], F0, F), { Node = none }
    ;   { C == 0'} }
    ->  fault_at(Ctx, syntax, "unterminated list: ']' missing before '}'", [], F0, F), { Node = none }
    ;   { C == 0', }
    ->  skip(1), joined_list(Ctx, Scope, Path, P, Acc, Faulty, Node, F0, F)
    ;   { C == 0'] }
    ->  skip(1), { F0 = F, ( Faulty == true -> Node = none ; reverse(Acc, Items), Node = list_node(Items, P) ) }
    ;   { C == 0'{ }
    ->  position(Ctx, At), here(R),
        { phrase(line_codes(Line), R, _), name_at(Line, 0, Named), joined_items(Named, Scope, Next, Result) },
        skip(Next),
        {   Result = items(Items) -> reverse(Items, Reversed), append(Reversed, Acc, Acc1), F0 = F1, Good = true
        ;   Result = wrong(I, M), At = position(L0, Col0), Col is Col0 + I,
            fault(Ctx, syntax, position(L0, Col), M, F0, F1), Acc1 = Acc, Good = false
        },
        item_end(Ctx, Ok, F1, F2),
        { Faulty == false, Good == true, Ok == true -> Faulty1 = false ; Faulty1 = true },
        joined_list(Ctx, Scope, Path, P, Acc1, Faulty1, Node, F2, F)
    ;   { length(Acc, I), child_path(Ctx, Path, item(I), Member) },
        here(Before), value(Ctx, Scope, Member, true, Item, F0, F1), here(After),
        (   { Item == none }
        ->  ( { same_length(Before, After) } -> skip(1) ; [] ),
            joined_list(Ctx, Scope, Path, P, Acc, true, Node, F1, F)
        ;   item_end(Ctx, Ok, F1, F2),
            { Faulty == false, Ok == true -> Faulty1 = false ; Faulty1 = true },
            joined_list(Ctx, Scope, Path, P, [Item|Acc], Faulty1, Node, F2, F)
        )
    ).

line_codes([C|Cs]) --> [C], { C \== 0'\n }, !, line_codes(Cs).
line_codes([]) --> [].

%   joined_items(+Named, +Scope, -Next, -Result) is det: what the name 'Named', as
%   'name_at' says it, joins: items(Items), or wrong(Index, Message); 'Next' is behind it.
joined_items(bad(Next, I, M), _, Next, wrong(I, M)).
joined_items(ok(Name, Path, Next), Scope, Next, Result) :-
    (   \+ lookup(Path, Scope, _) -> not_found(Name, Path, Scope, M), Result = wrong(0, M)
    ;   lookup(Path, Scope, Node),
        (   Node = list_node(Items, _) -> Result = items(Items)
        ;   kind_text(Node, K), format(string(M), "'{~w}' holds ~w; a list relation joins lists only", [Name, K]),
            Result = wrong(0, M)
        )
    ), !.

%   triple(+Ctx, -Value, F0, F)//
%   RETURN: the text from three double quotes to the
%           next three, AS WRITTEN, laid out as a docstring ('inspect.cleandoc');
%           none where no closing three quotes stand before the text's end.
triple(Ctx, V, F0, F) -->
    position(Ctx, Begin), skip(3), pieces(Pieces, Closed),
    (   { Closed == true }
    ->  { atomic_list_concat_codes(Pieces, Cs), cleandoc(Cs, Clean),
          string_codes(V, Clean), F0 = F }
    ;   { fault(Ctx, syntax, Begin,
                "unterminated triple-quoted string: closing '\"\"\"' missing", F0, F),
          V = none }
    ).

pieces(Pieces, Closed) -->
    (   at_end -> { Pieces = [], Closed = false }
    ;   line_piece(Cs, Found),
        (   { Found == true } -> { Pieces = [Cs], Closed = true }
        ;   { Pieces = [Cs|Ps] }, pieces(Ps, Closed)
        )
    ).

%   line_piece(-Codes, -Found)//
%   RETURN: up to '"""' on this line (consumed, Found
%           true), or the rest of the line and its end (Found false).
line_piece([], true) --> `"""`, !.
line_piece([], false) --> [0'\n], !.
line_piece([], false) --> at_end, !.
line_piece([C|Cs], F) --> [C], line_piece(Cs, F).

%   quoted(+Ctx, -Value, F0, F)//
%   RETURN: the string's content, escapes resolved;
%           none where it is unterminated at its line's end (the cursor stays there).
quoted(Ctx, V, F0, F) --> quoted_as(false, Ctx, V, F0, F).

%   quoted_as(+Reference, +Ctx, -Value, F0, F)//
%   RETURN: as 'quoted' -- with 'Reference' true (a template) what stands
%           between '{' and its '}' AS WRITTEN: there a double quote opens a
%           key and ends no string (intend/61, ruled 2026-12-19).
quoted_as(Ref, Ctx, V, F0, F) -->
    position(Ctx, Begin), skip(1), string_body(Ref, Cs, Ok, Bad),
    ( { Ok = unclosed(_) } -> to_line_end ; [] ),
    {   foldl(bad_escape(Ctx), Bad, F0, F1),
        (   Ok = unclosed(At)
        ->  %  NOTHING BEHIND IT CAN BE TOLD from the string any more: said
            %  once, and the line is left.
            pos(Ctx, At, P), V = none,
            fault(Ctx, syntax, P, "'{' opens no name: '}' missing; a brace is written '{{'", F1, F)
        ;   Ok == true, Bad == [] -> string_codes(V, Cs), F1 = F
        ;   Ok == true -> V = none, F1 = F
        ;   fault(Ctx, syntax, Begin, "unterminated string", F1, F), V = none
        )
    }.

%   NO ESCAPE: '\q', '\u00e9', 'C:\data' (intend/61 #1) -- one fault per
%   backslash before anything but n, t, a quote and a backslash, at it.
bad_escape(Ctx, bad(Rest, E), F0, F) :-
    pos(Ctx, Rest, P), format(string(M), "'\\~c' is no escape; a backslash is written '\\\\'", [E]),
    fault(Ctx, syntax, P, M, F0, F).

%   to_line_end//
%   RETURN: the cursor at the current line's end (not past it).
to_line_end --> [C], { C \== 0'\n }, !, to_line_end.
to_line_end --> [].

string_body(Ref, Cs, Ok, Bad) -->
    peek(C), here(R),
    (   { C == end ; C == 0'\n } -> { Cs = [], Ok = false, Bad = [] }
    ;   { Ref == true, C == 0'{ }
    ->  (   { R = [0'{, 0'{|_] }
        ->  skip(2), { Cs = [0'{, 0'{|Cs1] }, string_body(Ref, Cs1, Ok, Bad)
        ;   { ref_end(R, K) }
        ->  { K1 is K + 1, length(Ref1, K1), append(Ref1, _, R), append(Ref1, Cs1, Cs) },
            skip(K1), string_body(Ref, Cs1, Ok, Bad)
        ;   { Cs = [], Ok = unclosed(R), Bad = [] }
        )
    ;   { C == 0'" } -> skip(1), { Cs = [], Ok = true, Bad = [] }
    ;   { C == 0'\\ }
    ->  here(At), skip(1), peek(E),
        (   { E == end ; E == 0'\n } -> { Cs = [], Ok = false, Bad = [] }
        ;   { escape(E, X) }
        ->  skip(1), { Cs = [X|Cs1] }, string_body(Ref, Cs1, Ok, Bad)
        ;   skip(1), { Bad = [bad(At, E)|Bad1] }, string_body(Ref, Cs, Ok, Bad1)
        )
    ;   skip(1), { Cs = [C|Cs1] }, string_body(Ref, Cs1, Ok, Bad)
    ).

escape(0'n, 0'\n).
escape(0't, 0'\t).
escape(0'", 0'").
escape(0'\\, 0'\\).

%   bare(+Ctx, +Position, +InList, -Node, F0, F)//
%   RETURN: a boolean, a number or a
%           spelling of nothing; none where the token is none of those (a string is
%           written in double quotes).
bare(Ctx, P, InList, Node, F0, F) -->
    here(R), { phrase(token(Raw0), R, _) },
    (   { memberchk(Raw0, [`+`, `-`]),
          R = [_|R1], phrase(blanks, R1, R2), phrase(token(After), R2, R3),
          After \== [], number_value(After, _),
          append(Raw0, After, Joined), number_value(Joined, Value) }
    ->  %  A SIGN STANDING APART from its digits ('- 0.12'): the two are ONE
        %  number, where they make one ('- -1.5e3' makes none).
        rest_is(R3),
        (   { Value = range(M) } -> { fault(Ctx, syntax, P, M, F0, F), Node = none }
        ;   { Node = scalar_node(Value, P), F0 = F }
        )
    ;   { Raw0 = [0'$, 0'{|_] }
    ->  fault_at(Ctx, refused, "substitutions '${...}' do not exist here", [], F0, F),
        skip_entry(`}]`), { Node = none }
    ;   { ( append(Raw, [0'/, 0'/|_], Raw0) -> true ; Raw = Raw0 ), length(Raw, N) },
        skip(N),
        { _ = InList },
        (   { Raw == [] }
        ->  %  NO VALUE STANDS HERE, in a list or behind a key: an empty value
            %  is no 'null' (python hwucon, 2026-12-20).
            peek(C),
            { ( C == end -> Cs = [] ; Cs = [C] ), what_it_is(Cs, W),
              format(string(M), "expected a value, found ~w", [W]),
              fault(Ctx, syntax, P, M, F0, F), Node = none },
            skip_unquoted
        ;   { atom_codes(A, Raw), retired(A, Word) }
        ->  %  WORDS THAT ARE NO VALUE ANY MORE (intend/61 o-10, ruled
            %  2026-12-19): 'yes' and 'no' -- the Norway problem -- and the
            %  other spellings of nothing, each refused with its remedy.
            { format(string(M), "'~s' is no value here: write ~w", [Raw, Word]),
              fault(Ctx, syntax, P, M, F0, F), Node = none },
            skip_unquoted
        ;   { interpret(Raw, Value) }
        ->  (   { Value = range(M) } -> { fault(Ctx, syntax, P, M, F0, F), Node = none }, skip_unquoted
            ;   { Node = scalar_node(Value, P), F0 = F }
            )
        ;   %  WHAT HOCON READS AS ONE UNQUOTED STRING is one fault, named whole.
            here(R1), skip_unquoted, here(R2),
            {   append(Mid, R2, R1), !, append(Raw, Mid, Whole0),
                foreign_in(Whole0, 0, At)
            ->  length(Pre, At), append(Pre, Foreign, R), say_foreign(Ctx, Foreign, F0, F), Node = none
            ;   append(Mid, R2, R1), !, append(Raw, Mid, Whole0),
                reverse(Whole0, W0), drop_blanks(W0, W1), reverse(W1, Whole),
                format(string(M), "a string is written in double quotes: \"~s\"", [Whole]),
                fault(Ctx, syntax, P, M, F0, F), Node = none }
        )
    ).

%   rest_is(+Rest)//
%   RETURN: the cursor moved on to 'Rest'.
rest_is(R, _, R).

%   interpret(+Raw, -Value) is semidet: none for 'null',
%   true/false, or the number Raw spells; fails where Raw is no bare token
%   (an unquoted string, which this language has not).
interpret(Raw, V) :- atom_codes(A, Raw), ( nothing(A) -> V = none ; boolean(A, V) -> true ; number_value(Raw, V) ).

nothing(null).
boolean(true, true). boolean(false, false).

retired(yes, true). retired(no, false). retired(nil, null). retired(none, null). retired(nihil, null).

/* '$"..."' AND '!{ ... }' (intend/61) ------------------------------------- */

%   lookup(+Path, +Scope, -Node) is semidet: the node of the key the names
%   'Path' stand for, stated ABOVE this place, looked up from the innermost
%   object outwards -- THE FIRST NAME decides where the path begins.
lookup(Path, [general(K, V)|Outer], Node) :- !,
    %  In a section's entry '{key}' of its own key: the GENERAL value.
    ( Path == [K] -> V \== none, Node = V ; lookup(Path, Outer, Node) ).
lookup([Name|Rest], [Around|Outer], Node) :-
    ( Around = handed(B) -> true ; B = Around ),
    ( member_of(B, Name, N) -> follow(N, Rest, Node) ; lookup([Name|Rest], Outer, Node) ).

%   not_found(+Name, +Path, +Scope, -Message) is det: the fault for the name as
%   written that no key answers -- naming the symbol tables handed in where the
%   parse has any.
not_found(Name, Path, Scope, M) :-
    atomic_list_concat(Path, '.', PathText),
    ( memberchk(handed(_), Scope) -> Tables = ", nor in the symbol tables handed in" ; Tables = "" ),
    format(string(M), "'{~w}': no key '~w' stands above, in this file~w", [Name, PathText, Tables]).

follow(N, [], N).
follow(N, [K|R], X) :- functor(N, obj, 3), member_of(N, K, N1), follow(N1, R, X).

kind_text(obj(_, _, _), "an object") :- !.
kind_text(object_node(_, _), "an object") :- !.
kind_text(list_node(_, _), "a list") :- !.
kind_text(scalar_node(none, _), "nothing") :- !.
kind_text(scalar_node(V, _), "a boolean") :- ( V == true ; V == false ), !.
kind_text(scalar_node(V, _), "an integer") :- integer(V), !.
kind_text(scalar_node(V, _), "a float") :- float(V), !.
kind_text(_, "a string").

%   place_of(+Place, +I, -Position): 'Place' is raw(Line, Column0) -- the
%   text placed by index -- or at(Position).
place_of(raw(L, C0), I, position(L, C)) :- C is C0 + I.
place_of(at(P), _, P).

%   ref_end(+Codes, -K) is semidet: 'Codes' begin with '{'; K is the index
%   of the '}' that closes it -- inside the braces a double quote opens a
%   KEY in quotes, which runs to its own closing quote; fails where it never
%   closes on its line.
ref_end([0'{|T], K) :-
    ( T = [0'"|T1] -> ref_quoted(T1, 2, I, Rest) ; I = 1, Rest = T ),
    ref_close(Rest, I, K).

ref_quoted([0'"|T], I, I1, T) :- !, I1 is I + 1.
ref_quoted([0'\\, C|T], I, J, R) :- C \== 0'\n, !, I2 is I + 2, ref_quoted(T, I2, J, R).
ref_quoted([C|T], I, J, R) :- C \== 0'\n, C \== 0'\\, I1 is I + 1, ref_quoted(T, I1, J, R).

ref_close([0'}|_], I, I) :- !.
ref_close([C|T], I, K) :- C \== 0'\n, C \== 0'", I1 is I + 1, ref_close(T, I1, K).

%   unescaped(+Codes, -Key) is semidet: 'Codes' with a string's escapes
%   resolved; fails where a backslash is no escape or a double quote stands.
unescaped([], []).
unescaped([0'\\, E|T], [X|R]) :- !, escape(E, X), unescaped(T, R).
unescaped([C|T], [C|R]) :- C \== 0'", C \== 0'\\, unescaped(T, R).

%   name_path(+Shown, -Path) is semidet: the keys the name 'Shown' states. A
%   NAME IS A KEY, WRITTEN AS A KEY IS WRITTEN (intend/61, ruled
%   2026-12-19): bare -- a blank inside belongs to it, a dot parts a path --
%   or in double quotes, with a string's escapes.
name_path(Shown, Path) :-
    (   Shown = [0'"|T], append(Inner, [0'"], T)
    ->  unescaped(Inner, K), K \== [], string_codes(S, K), Path = [S]
    ;   Shown = [C|_], \+ blank(C),
        bare_key(Shown, Shown), \+ all_in(Shown, `+-*/!%&|^~<>=`),
        string_codes(S, Shown), split_string(S, ".", "", Path), \+ memberchk("", Path)
    ).

%   name_at(+Codes, +I, -Result): ok(Shown, Path, Next) -- the name between
%   '{' at 'I' and its '}' as written, the keys it names, 'Next' the index
%   behind the '}' -- or bad(Next, J, Message), the fault at index 'J'.
name_at(Cs, I, R) :-
    length(Pre, I), append(Pre, After, Cs),
    (   ref_end(After, K)
    ->  Next is I + K + 1, K1 is K - 1, After = [_|A1], length(ShownCs, K1), append(ShownCs, _, A1),
        (   I1 is I + 1, foreign_in(ShownCs, I1, J)
        ->  nth0(J, Cs, Code), foreign_text(Code, M), R = bad(Next, J, M)
        ;   name_path(ShownCs, Path)
        ->  string_codes(Shown, ShownCs), R = ok(Shown, Path, Next)
        ;   format(string(M), "'{~s}' names no key: between the braces stands a key and nothing else", [ShownCs]),
            R = bad(Next, I, M)
        )
    ;   length(Cs, N), R = bad(N, I, "'{' opens no name: '}' missing; a brace is written '{{'")
    ).

%   template(+Ctx, +Scope, +P, -Node, F0, F)//: the string '$"..."' or
%   '$"""..."""' spells, every '{name}' replaced by the STRING the key
%   'name' holds above; none where faulty (fault recorded).
template(Ctx, Scope, P, Node, F0, F) -->
    skip(1), here(R0), peek3(_, C2, C3),
    (   { C2 == 0'", C3 == 0'" } -> triple(Ctx, V, F0, F1), { Raw = false }
    ;   quoted_as(true, Ctx, V, F0, F1), here(R1),
        { length(R0, N0), length(R1, N1), Used is N0 - N1,
          ( V \== none, F0 == F1, string_length(V, Len), Used =:= Len + 2 -> Raw = true ; Raw = false ) }
    ),
    {   V == none -> Node = none, F1 = F
    ;   ( Raw == true -> pos(Ctx, R0, position(L, C)), C0 is C + 1, Place = raw(L, C0) ; Place = at(P) ),
        string_codes(V, Cs),
        fill(Cs, 0, Cs, Place, Scope, Ctx, Out, Bad, F1, F),
        ( Bad == true -> Node = none ; string_codes(S, Out), Node = scalar_node(S, P) )
    }.

%   fill(+Rest, +I, +All, +Place, +Scope, +Ctx, -Out, -Bad, F0, F): the
%   template's codes from index 'I' on, names filled in; Bad true where a
%   fault was recorded.
fill([], _, _, _, _, _, [], false, F, F) :- !.
fill([0'{, 0'{|Rest], I, All, Place, Scope, Ctx, [0'{|Out], Bad, F0, F) :- !,
    I1 is I + 2, fill(Rest, I1, All, Place, Scope, Ctx, Out, Bad, F0, F).
fill([0'}, 0'}|Rest], I, All, Place, Scope, Ctx, [0'}|Out], Bad, F0, F) :- !,
    I1 is I + 2, fill(Rest, I1, All, Place, Scope, Ctx, Out, Bad, F0, F).
fill([0'}|Rest], I, All, Place, Scope, Ctx, Out, true, F0, F) :- !,
    place_of(Place, I, Pos), fault(Ctx, syntax, Pos, "a lone '}': a brace is written '}}'", F0, F1),
    I1 is I + 1, fill(Rest, I1, All, Place, Scope, Ctx, Out, _, F1, F).
fill([0'{|_], I, All, Place, Scope, Ctx, Out, Bad, F0, F) :- !,
    name_at(All, I, R), place_of(Place, I, Pos),
    (   R = bad(Next, J, M)
    ->  place_of(Place, J, PosJ), fault(Ctx, syntax, PosJ, M, F0, F1), Piece = [], Here = true
    ;   R = ok(Name, Path, Next),
        (   \+ lookup(Path, Scope, _)
        ->  not_found(Name, Path, Scope, M),
            fault(Ctx, syntax, Pos, M, F0, F1), Piece = [], Here = true
        ;   lookup(Path, Scope, scalar_node(S, _)), string(S)
        ->  string_codes(S, Piece), F1 = F0, Here = false
        ;   lookup(Path, Scope, Node), kind_text(Node, K),
            format(string(M), "'{~w}' holds ~w; a template fills in strings only", [Name, K]),
            fault(Ctx, syntax, Pos, M, F0, F1), Piece = [], Here = true
        )
    ),
    length(All, N), ( Next >= N -> Rest = [] ; length(Pre, Next), append(Pre, Rest, All) ),
    fill(Rest, Next, All, Place, Scope, Ctx, Out1, Bad1, F1, F),
    append(Piece, Out1, Out),
    ( Here == true -> Bad = true ; Bad = Bad1 ).
fill([C|Rest], I, All, Place, Scope, Ctx, [C|Out], Bad, F0, F) :-
    I1 is I + 1, fill(Rest, I1, All, Place, Scope, Ctx, Out, Bad, F0, F).

%   refused_quoted_expression(+Ctx, +P, -Node, F0, F)//: '!"..."', the
%   expression's former spelling, is refused, naming the one it has now
%   (ruled 2026-12-21); the cursor steps over it.
refused_quoted_expression(Ctx, P, none, F0, F) -->
    skip(2), quoted_rest,
    { fault(Ctx, syntax, P, "an expression is written '!{ ... }', not '!\"...\"'", F0, F) }.

quoted_rest --> here(R), { R = [0'{|_] }, !,
    (   { ref_end(R, K) }
    ->  { K1 is K + 1 }, skip(K1), quoted_rest
    ;   to_line_end
    ).
quoted_rest --> [0'"], !.
quoted_rest, [0'\n] --> [0'\n], !.
quoted_rest --> at_end, !.
quoted_rest --> [_], quoted_rest.

%   derived(+Ctx, +Scope, +P, -Node, F0, F)//: the INTEGER '!{ ... }'
%   computes -- '+', '-', '*' and parentheses over integer literals of any
%   radix and '{name}' of integer keys above, 64-bit signed at every step;
%   none where faulty (fault recorded). There is no division. THE BRACES
%   BOUND IT (ruled 2026-12-21): it closes at the first '}' that closes no
%   name, on this line or a later one; a line end inside is a blank.
derived(Ctx, Scope, P, Node, F0, F) -->
    skip(2), here(R0), expression_codes(Cs, Closed),
    (   { Closed = open(At) }
    ->  to_line_end,
        { pos(Ctx, At, PAt), Node = none,
          fault(Ctx, syntax, PAt, "'{' opens no name: '}' missing", F0, F) }
    ;   []
    ),
    {   Closed = open(_)
    ->  true
    ;   Closed == false
    ->  fault(Ctx, syntax, P, "unterminated expression: '}' missing", F0, F), Node = none
    ;   catch(( d_result(Cs, Scope, V), Node = scalar_node(V, P), F0 = F ),
              d_fault(I, M),
              ( length(Pre, I), ( append(Pre, RI, R0) -> true ; RI = [] ),
                %  Where a foreign character stands at 'I', that is the fault (H-83).
                ( nth0(I, Cs, CI), foreign_code(CI) -> foreign_text(CI, Said) ; Said = M ),
                pos(Ctx, RI, Pos), fault(Ctx, syntax, Pos, Said, F0, F), Node = none ))
    }.

%   expression_codes(-Codes, -Closed)//: the codes up to the closing '}'
%   (consumed), over as many lines as it takes -- a line end is one of
%   them; Closed false where the text ends first, open(Rest) where a '{'
%   never closes.
expression_codes(Cs, Closed) --> here(R), { R = [0'{|_] }, !,
    (   { ref_end(R, K) }
    ->  { K1 is K + 1, length(Ref, K1), append(Ref, _, R), append(Ref, Cs1, Cs) },
        skip(K1), expression_codes(Cs1, Closed)
    ;   { Cs = [], Closed = open(R) }
    ).
expression_codes([], true) --> [0'}], !.
expression_codes([], false) --> at_end, !.
expression_codes([C|Cs], Closed) --> [C], expression_codes(Cs, Closed).

%   The expression, by recursive descent over the codes and an index; a
%   fault is thrown as d_fault(Index, Message) -- the first ends it.
%       expression = term   { ("+" | "-") term }
%       term       = factor { "*" factor }
%       factor     = ("+" | "-") factor | "(" expression ")" | "{" name "}" | integer
d_result(Cs, Scope, V) :-
    length(Cs, N), D = d(Cs, N, Scope),
    d_blank(D, 0, I0),
    ( I0 >= N -> throw(d_fault(I0, "an expression is empty")) ; true ),
    d_expression(D, I0, V, I1), d_blank(D, I1, I2),
    ( I2 < N -> d_unexpected(D, I2) ; true ).

d_at(d(Cs, _, _), I, C) :- nth0(I, Cs, C).
d_blank(D, I, J) :- ( d_at(D, I, C), ( C == 0'  ; C == 0'\t ; C == 0'\n ) -> I1 is I + 1, d_blank(D, I1, J) ; J = I ).
d_unexpected(d(_, N, _), I) :- I >= N, !, throw(d_fault(I, "the expression ends too early")).
d_unexpected(D, I) :- d_at(D, I, 0'/), !, throw(d_fault(I, "'/' does not exist here: there is no division")).
d_unexpected(D, I) :- d_at(D, I, C), format(string(M), "'~c' has no place in an expression", [C]), throw(d_fault(I, M)).
d_checked(At, V) :-
    int64_min(Lo), int64_max(Hi),
    (   V >= Lo, V =< Hi -> true
    ;   range_text(T), format(string(M), "the expression leaves the 64-bit signed integers ~w", [T]),
        throw(d_fault(At, M))
    ).

d_expression(D, I, V, J) :- d_term(D, I, V0, I1), d_sum(D, V0, I1, V, J).
d_sum(D, V0, I0, V, J) :-
    d_blank(D, I0, I),
    (   d_at(D, I, S), ( S == 0'+ ; S == 0'- )
    ->  I1 is I + 1, d_term(D, I1, R, I2),
        ( S == 0'+ -> V1 is V0 + R ; V1 is V0 - R ), d_checked(I, V1),
        d_sum(D, V1, I2, V, J)
    ;   V = V0, J = I
    ).

d_term(D, I, V, J) :- d_factor(D, I, V0, I1), d_product(D, V0, I1, V, J).
d_product(D, V0, I0, V, J) :-
    d_blank(D, I0, I),
    (   d_at(D, I, 0'*)
    ->  I1 is I + 1, d_factor(D, I1, R, I2), V1 is V0 * R, d_checked(I, V1),
        d_product(D, V1, I2, V, J)
    ;   V = V0, J = I
    ).

d_factor(D, I0, V, J) :-
    d_blank(D, I0, I),
    D = d(Cs, N, Scope),
    (   I >= N -> d_unexpected(D, I)
    ;   d_at(D, I, C), ( C == 0'+ ; C == 0'- )
    ->  I1 is I + 1, d_factor(D, I1, V0, J),
        ( C == 0'+ -> V = V0 ; V is -V0, d_checked(I, V) )
    ;   d_at(D, I, 0'()
    ->  I1 is I + 1, d_expression(D, I1, V, I2), d_blank(D, I2, I3),
        ( d_at(D, I3, 0')) -> J is I3 + 1 ; throw(d_fault(I3, "'(' is not closed: ')' missing")) )
    ;   d_at(D, I, 0'{)
    ->  name_at(Cs, I, R),
        (   R = bad(_, K, M) -> throw(d_fault(K, M))
        ;   R = ok(Name, Path, J),
            (   \+ lookup(Path, Scope, _)
            ->  not_found(Name, Path, Scope, M), throw(d_fault(I, M))
            ;   lookup(Path, Scope, scalar_node(V, _)), integer(V) -> true
            ;   lookup(Path, Scope, Node), kind_text(Node, K),
                format(string(M), "'{~w}' holds ~w; an expression computes with integers only", [Name, K]),
                throw(d_fault(I, M))
            )
        )
    ;   d_literal(D, I, Lit), Lit \== []
    ->  length(Lit, K), J is I + K,
        (   \+ number_value(Lit, _) -> format(string(M), "'~s' is no integer", [Lit]), throw(d_fault(I, M))
        ;   number_value(Lit, range(M)) -> throw(d_fault(I, M))
        ;   number_value(Lit, V), integer(V) -> true
        ;   format(string(M), "'~s' is a float; an expression computes with integers only", [Lit]), throw(d_fault(I, M))
        )
    ;   d_unexpected(D, I)
    ).

d_literal(D, I, [C|Cs]) :- d_at(D, I, C), C < 128, ( code_type(C, alnum) ; C == 0'_ ; C == 0'. ), !, I1 is I + 1, d_literal(D, I1, Cs).
d_literal(_, _, []).

/* THE NUMBER, in every radix, '_' admitted between digits as a visual helper
   and carried by none of them into the value.                            */

%   number_value(+Codes, -Number) is semidet: the integer or float 'Codes'
%   spell; fails where they spell none.
number_value(Raw, V) :-
    (   Raw = [S|Body], memberchk(S, `+-`) -> true ; Body = Raw, S = 0'+ ),
    ( S == 0'- -> Sign = -1 ; Sign = 1 ),
    (   Body = [0'0, R|Digits], memberchk(R, `rR`)
    ->  phrase(roman(Value), Digits), V is Sign * Value
    ;   Body = [0'0, X|Digits], radix(X, Radix)
    ->  without_helper(Digits, Radix, Stripped),
        foldl([D, A0, A]>>( code_type(D, xdigit(W)), A is A0 * Radix + W ), Stripped, 0, Pattern),
        (   Pattern >= 1 << 64
        ->  format(string(M), "'~s' has more than 64 bits", [Raw]), V = range(M)
        ;   int64_max(Hi), ( Pattern > Hi -> P1 is Pattern - (1 << 64) ; P1 = Pattern ),   % two's complement
            V0 is Sign * P1, signed_value(Raw, V0, V)
        )
    ;   phrase(decimal(Int, Frac, Exp, Kind), Raw),
        (   Kind == int -> number_codes(V0, Int), signed_value(Raw, V0, V)
        ;   float_of(Int, Frac, Exp, F),
            (   ( F =:= inf ; F =:= -inf )
            ->  format(string(M), "'~s' lies beyond the range of a float", [Raw]), V = range(M)
            ;   V = F
            )
        )
    ).

radix(0'x, 16). radix(0'X, 16). radix(0'b, 2). radix(0'B, 2). radix(0'o, 8). radix(0'O, 8).

radix_digit(16, C) :- code_type(C, xdigit(_)), C < 128.
radix_digit(2, C) :- memberchk(C, `01`).
radix_digit(8, C) :- C >= 0'0, C =< 0'7.

%   without_helper(+Codes, +Radix, -Digits) is semidet: Codes with every '_'
%   removed; fails where they carry no digit, a code no digit of the radix,
%   or an '_' that separates nothing.
without_helper(Cs, Radix, Ds) :-
    Cs = [First|_], First \== 0'_, last(Cs, Last), Last \== 0'_,
    \+ append(_, [0'_, 0'_|_], Cs),
    exclude(==(0'_), Cs, Ds), Ds \== [],
    forall(member(D, Ds), radix_digit(Radix, D)).

%   decimal(-Int, -Frac, -Exp, -Kind)//
%   RETURN: [-+]? ( digits ( . digits? )? |
%           . digits ) ( [eE] [-+]? digits )? -- the helper '_' between digits;
%           Int with its sign, Frac and Exp without helpers ([] where absent); Kind
%           int, or float where a point or an exponent stands.
decimal(Int, Frac, Exp, Kind) -->
    sign(S),
    (   digits(D) -> ( "." -> ( digits(F) -> [] ; { F = [] } ), { P = true } ; { F = [], P = false } )
    ;   ".", digits(F), { D = [], P = true }
    ),
    ( [E], { memberchk(E, `eE`) } -> sign(XS), digits(X0), { append(XS, X0, Exp), X = true } ; { Exp = [], X = false } ),
    { append(S, D, Int), ( P == false, X == false -> Kind = int ; Kind = float ), Frac = F }.

sign([0'-]) --> "-", !.
sign([]) --> "+", !.
sign([]) --> [].

%   digits(-Digits)//
%   RETURN: [0-9](_?[0-9])*, the helpers left out.
digits([D|Ds]) --> digit(D), digits_rest(Ds).
digits_rest([D|Ds]) --> "_", digit(D), !, digits_rest(Ds).
digits_rest([D|Ds]) --> digit(D), !, digits_rest(Ds).
digits_rest([]) --> [].
digit(D) --> [D], { D >= 0'0, D =< 0'9 }.

%   float_of(+Int, +Frac, +Exp, -Float)
%   RETURN: Python's 'float(text)' -- written
%           so that Prolog reads it; beyond the double's range inf (or 0.0), as
%           Python's.
float_of(Int0, Frac0, Exp0, V) :-
    ( Int0 == [] -> Int = `0` ; Int0 == `-` -> Int = `-0` ; Int = Int0 ),
    ( Frac0 == [] -> Frac = `0` ; Frac = Frac0 ),
    ( Exp0 == [] -> Exp = `0` ; Exp = Exp0 ),
    append([Int, `.`, Frac, `e`, Exp], Cs),
    catch(number_codes(V, Cs), _, out_of_range(Int, Exp, V)).

out_of_range(Int, Exp, V) :-
    ( Exp = [0'-|_] -> V0 = 0.0 ; V0 = inf ),
    ( Int = [0'-|_] -> V is -V0 ; V is V0 ).

%   roman(-Value)//
%   RETURN: M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})
%           and nothing behind it -- the strict form ('IIII', 'VX' are none) -- not
%           empty; the grammar backtracks as the expression does.
roman(V) --> { true }, roman_digits(Cs), { Cs \== [], roman_value(Cs, V) }.

roman_digits(Cs) -->
    upto(3, 0'M, Ms), group(0'C, 0'D, 0'M, Cs1), group(0'X, 0'L, 0'C, Cs2), group(0'I, 0'V, 0'X, Cs3),
    { append([Ms, Cs1, Cs2, Cs3], Cs) }.

%   group(+One, +Five, +Ten, -Codes)//
%   RETURN: One Ten | One Five | Five? One{0,3}.
group(O, _, T, [O, T]) --> [O, T].
group(O, F, _, [O, F]) --> [O, F].
group(O, F, _, Cs) --> ( [F] -> { Cs = [F|Os] } ; { Cs = Os } ), upto(3, O, Os).

upto(N, C, [C|Cs]) --> { N > 0 }, [C], { N1 is N - 1 }, upto(N1, C, Cs).
upto(_, _, []) --> [].

roman_value(Cs, V) :-
    reverse(Cs, Rs),
    foldl([C, T0-P0, T-P]>>( roman_digit(C, X), ( X < P0 -> T is T0 - X ; T is T0 + X ), P is max(P0, X) ),
          Rs, 0-0, V-_).

roman_digit(0'I, 1). roman_digit(0'V, 5). roman_digit(0'X, 10). roman_digit(0'L, 50).
roman_digit(0'C, 100). roman_digit(0'D, 500). roman_digit(0'M, 1000).

/* THE TEXT OF SEVERAL LINES laid out as Python's 'inspect.cleandoc': tabs
   expanded, the indentation common to the lines after the first removed,
   the first line's leading blanks removed, empty lines at both ends
   dropped.                                                               */
cleandoc(Cs, Clean) :-
    expand_tabs(Cs, 0, Expanded),
    split_codes(Expanded, Lines),
    Lines = [First|Rest],
    foldl(margin, Rest, inf, Margin),
    lstrip_blanks(First, First1),
    (   Margin == inf -> Rest1 = Rest
    ;   maplist(drop(Margin), Rest, Rest1)
    ),
    trim_empty([First1|Rest1], Trimmed),
    atomic_list_concat_codes(Trimmed, Clean).

expand_tabs([], _, []).
expand_tabs([0'\t|Cs], Col, Out) :- !,
    N is 8 - Col mod 8, length(Bs, N), maplist(=(0' ), Bs),
    append(Bs, Out1, Out), Col1 is Col + N, expand_tabs(Cs, Col1, Out1).
expand_tabs([0'\n|Cs], _, [0'\n|Out]) :- !, expand_tabs(Cs, 0, Out).
expand_tabs([C|Cs], Col, [C|Out]) :- Col1 is Col + 1, expand_tabs(Cs, Col1, Out).

split_codes(Cs, [L|Ls]) :- ( append(L, [0'\n|Rest], Cs) -> split_codes(Rest, Ls) ; L = Cs, Ls = [] ).

margin(Line, M0, M) :-
    lstrip_blanks(Line, Content),
    (   Content == [] -> M = M0
    ;   length(Line, N), length(Content, K), I is N - K,
        ( M0 == inf -> M = I ; M is min(M0, I) )
    ).

lstrip_blanks([0' |Cs], R) :- !, lstrip_blanks(Cs, R).
lstrip_blanks(Cs, Cs).

drop(N, L, R) :- ( length(P, N), append(P, R, L) -> true ; R = [] ).

trim_empty(Ls, R) :-
    reverse(Ls, Rev), drop_empty(Rev, Rev1), reverse(Rev1, L1), drop_empty(L1, R).
drop_empty([[]|Ls], R) :- !, drop_empty(Ls, R).
drop_empty(Ls, Ls).

atomic_list_concat_codes([], []).
atomic_list_concat_codes([L], L) :- !.
atomic_list_concat_codes([L|Ls], Cs) :- atomic_list_concat_codes(Ls, Rest), append(L, [0'\n|Rest], Cs).
