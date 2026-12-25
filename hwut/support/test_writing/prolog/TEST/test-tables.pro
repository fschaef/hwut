% @hwut {
%     title:      "HWUCON parser: folded tables"
%     choices {
%         reads      { requirements: ["test_writing_support.prolog.hwucon_tables"] }
%         "variants" { requirements: ["test_writing_support.prolog.hwucon_tables"] }
%         faults     { requirements: ["test_writing_support.prolog.hwucon_tables"] }
%     }
%     interactive: true
% }
%
% SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
%______________________________________________________________________________
%
% PURPOSE: FOLDED TABLES, the one subject of this page (ruled 2026-12-25:
%          tests are grouped by subject, in every language): the Prolog port of
%          'python/TEST/test-tables.py', choice for choice, held against its
%          GOOD files by '.link'.
%______________________________________________________________________________
:- encoding(utf8).
:- use_module('../hwut_runner.pro').
:- use_module('../hwut_pytext.pro').
:- use_module('../hwucon.pro').
:- initialization(main, main).

table_text(T) :-
    atomics_to_string(
        ["variants [ @OS [ LINUX, WINDOWS ], @T [ TCP ] ]\n",
         "given { root: \"/opt\", one: 1, base: [ \"-g\" ] }\n",
         "address [ street, house_number, zip, country ] {\n",
         "    \"Heinz\": [ \"Normalstreet\", 5,    89123, \"West Carolina\" ]\n",
         "    \"Otto\":  [ \"Otherstreet\",  4711, 64021, \"East Cologne\"  ]\n",
         "}\n",
         "person [ name, parents ]: [\n",
         "    [ \"Gerald\", \"Erwin&Marry\"  ]\n",
         "    [ \"Claire\", \"Klaus&Martha\" ]\n",
         "]\n",
         "line [ a, b ]: { r: [ 1, 2 ], s: [ 3, 4 ] }\n",
         "wide [ a      # the first\n",
         "       b ] {\n",
         "    r: [ 1,    # one\n",
         "         \"\xFC\\" ]   // two\n",
         "}\n",
         "kind [ dir, log, n, m, flags, sub, none ] {\n",
         "    r: [ \"rig\", $\"{root}/{dir}/log\", 0x10, !{ {n} + {one} }, ~[ {base}, \"-c\" ], { x: 1, y: [ 2 ] }, null ]\n",
         "}\n",
         "name [ \"a.b\", c.d, c.e, \"given\" ] {\n",
         "    x.y:   [ 1, 2, 3, 4 ]\n",
         "    \"x.y\": [ 5, 6, 7, 8 ]\n",
         "}\n",
         "more [ a ] { r: [ 1 ] }\n",
         "more [ b ] { r: [ 2 ] }\n",
         "more { r { c: 3 }, s: 4 }\n",
         "empty [ a ] { }\n",
         "none [ a ]: [ ]\n",
         "deep { y.z [ a ] { r: [ 1 ] } }\n",
         "tool [ exe, call ] {\n",
         "    cc: [ \"gcc\", $\"{exe} -c\" ]\n",
         "    ld: [ \"ld\",  $\"{exe} -o\" ]\n",
         "}\n",
         "box {\n",
         "    @OS.WINDOWS { early { cc { exe: \"cl\" } } }\n",
         "    early [ exe, call ] {\n",
         "        cc: [ \"gcc\", $\"{exe} -c\" ]\n",
         "    }\n",
         "}\n",
         "both [ exe, n ] {\n",
         "    cc: [ \"gcc\", 1 ]\n",
         "    ld: [ \"ld\",  2 ]\n",
         "}\n",
         "nest [ exe, n ] { cc: [ \"gcc\", 1 ] }\n",
         "rows [ a, b ]: [ [ 1, 2 ], [ 3, 4 ] ]\n",
         "cell [ a, sub ] {\n",
         "    r: [ 1, { x: 1\n",
         "              @OS.WINDOWS { x: 2 } } ]\n",
         "}\n",
         "@OS.WINDOWS {\n",
         "    tool { cc { exe: $\"{exe}.exe\" } }\n",
         "    both [ exe ] {\n",
         "        cc: [ \"cl\" ]\n",
         "        ld: [ $\"{exe}.exe\" ]\n",
         "    }\n",
         "    nest { cc { exe: \"cl\", n: 2 } }\n",
         "    @T.TCP { nest { cc { n: 3 } } }\n",
         "    rows [ a, b ]: [ [ 5, 6 ] ]\n",
         "}\n",
         "end: true\n"], T).

table_fault_text(T) :-
    atomics_to_string(
        ["variants [ @OS [ LINUX, WINDOWS ] ]\n",
         "# a column twice\n",
         "t01 [ a, a ] {\n",
         "  r: [ 1, 2 ]\n",
         "  s: [ 3, 4 ]\n",
         "}\n",
         "ok01: true\n",
         "# two columns, one member\n",
         "t02 [ a, a.b ] {\n",
         "  r: [ 1, 2 ]\n",
         "}\n",
         "ok02: true\n",
         "# the same, the longer first\n",
         "t03 [ a.b.c, a.b ] {\n",
         "  r: [ 1, 2 ]\n",
         "}\n",
         "ok03: true\n",
         "# a column that is no path\n",
         "t04 [ a..b, c ] {\n",
         "  r: [ 1, 2 ]\n",
         "}\n",
         "ok04: true\n",
         "# a word of the language\n",
         "t05 [ given, b ] {\n",
         "  r: [ 1, 2 ]\n",
         "}\n",
         "ok05: true\n",
         "# junk behind a column\n",
         "t06 [ a \"b\", c ] {\n",
         "  r: [ 1, 2 ]\n",
         "}\n",
         "ok06: true\n",
         "# no column\n",
         "t07 [ ] {\n",
         "  r: [ ]\n",
         "}\n",
         "ok07: true\n",
         "# a cell missing\n",
         "t08 [ a, b, c ] {\n",
         "  r: [ 1 ]\n",
         "  s: [ 2, 3, 4 ]\n",
         "}\n",
         "ok08: true\n",
         "# cells too many\n",
         "t09 [ a ] {\n",
         "  r: [ 1, 2, 3 ]\n",
         "  s: [ 4 ]\n",
         "}\n",
         "ok09: true\n",
         "# a cell that is no value\n",
         "t10 [ a, b ] {\n",
         "  r: [ yes, 1 ]\n",
         "  s: [ 2, \"x ]\n",
         "  u: [ 3, 4 ]\n",
         "}\n",
         "ok10: true\n",
         "# a blank separates no cells\n",
         "t11 [ a, b ] {\n",
         "  r: [ 1 2, 3 ]\n",
         "}\n",
         "ok11: true\n",
         "# a cell with a key\n",
         "t12 [ a, b ] {\n",
         "  r: [ 1, b: 2 ]\n",
         "}\n",
         "ok12: true\n",
         "# a cell names one behind it\n",
         "t13 [ a, b ] {\n",
         "  r: [ $\"{b}\", \"x\" ]\n",
         "}\n",
         "ok13: true\n",
         "# a row does not end\n",
         "t14 [ a, b ] {\n",
         "  r: [ 1, 2\n",
         "  s: [ 3, 4 ]\n",
         "}\n",
         "ok14: true\n",
         "# a row of a list does not end\n",
         "t15 [ a ]: [\n",
         "  [ 1\n",
         "  [ 2 ]\n",
         "]\n",
         "ok15: true\n",
         "# a row before the brace\n",
         "t16 [ a ] { r: [ 1 }\n",
         "ok16: true\n",
         "# a row twice\n",
         "t17 [ a ] {\n",
         "  r: [ 1 ]\n",
         "  r: [ 2 ]\n",
         "}\n",
         "ok17: true\n",
         "# a row written as an object\n",
         "t18 [ a ] {\n",
         "  r { a: 1 }\n",
         "  s: { a: 1\n",
         "  }\n",
         "  u: [ 1 ]\n",
         "}\n",
         "ok18: true\n",
         "# a row that is a value\n",
         "t19 [ a ] {\n",
         "  r: 1\n",
         "  s: [ 2 ]\n",
         "}\n",
         "ok19: true\n",
         "# the same in a list\n",
         "t20 [ a ]: [\n",
         "  { a: 1 }\n",
         "  1\n",
         "  [ 2 ]\n",
         "]\n",
         "ok20: true\n",
         "# junk behind a row\n",
         "t21 [ a ]: [\n",
         "  [ 1 ] 5\n",
         "  [ 2 ]\n",
         "]\n",
         "ok21: true\n",
         "# a section between the rows\n",
         "t22 [ a ] {\n",
         "  r: [ 1 ]\n",
         "  @OS.WINDOWS { r {\n",
         "    a: 2 } }\n",
         "  s: [ 3 ]\n",
         "}\n",
         "ok22: true\n",
         "# a section in a row\n",
         "t23 [ a ] {\n",
         "  r: [ @OS.WINDOWS { a: 1 } ]\n",
         "}\n",
         "ok23: true\n",
         "# a section in a list of rows\n",
         "t24 [ a ]: [\n",
         "  @OS.WINDOWS { a: 1 }\n",
         "  [ 1 ]\n",
         "]\n",
         "ok24: true\n",
         "# a value stands under the name\n",
         "t25: 1\n",
         "t25 [ a ] {\n",
         "  r: [ 1 ]\n",
         "}\n",
         "ok25: true\n",
         "# the ':' of a list forgotten\n",
         "t26 [ \"a\", \"b\" ]\n",
         "ok26: true\n",
         "# the ':' before rows forgotten\n",
         "t27 [ a ] [ [ 1 ] ]\n",
         "ok27: true\n",
         "# a no-break space\n",
         "t28\xA0\[ a,\xA0\b ] {\n",
         "  r: [ 1,\xA0\2 ]\n",
         "}\n",
         "ok28: true\n",
         "# what the table does not state\n",
         "o29 {\n",
         "  t29 [ a ] { r: [ 1 ] }\n",
         "  @OS.WINDOWS { t29 { r { b: 1 }, s { a: 1 } } }\n",
         "}\n",
         "ok29: true\n",
         "# a cell is a value, and stays one\n",
         "o30 {\n",
         "  t30 [ a ] { r: [ 1 ] }\n",
         "  @OS.WINDOWS { t30 { r { a { x: 1 } } } }\n",
         "}\n",
         "ok30: true\n",
         "# 'given' is no table\n",
         "given [ a ]\n",
         "ok31: true\n"], T).

banner(Label) :- format("~n--- ~w ---~n", [Label]).

%   show(+Node, +Indent)
%   RETURN: the annotated tree, positions included.
show(object_node(P, Entries), I) :- !,
    pad(I, Pad), hwucon_position_text(P, PT),
    format("~w{ at ~w~n", [Pad, PT]),
    forall(member(entry(K, KP, Node), Entries),
           (   hwucon_position_text(KP, KT),
               format("~w  key '~w' at ~w ->~n", [Pad, K, KT]),
               I1 is I + 1, show(Node, I1)
           )),
    format("~w}~n", [Pad]).
show(list_node(Items, P), I) :- !,
    pad(I, Pad), hwucon_position_text(P, PT),
    format("~w[ at ~w~n", [Pad, PT]),
    I1 is I + 1, forall(member(Item, Items), show(Item, I1)),
    format("~w]~n", [Pad]).
show(scalar_node(V, P), I) :-
    pad(I, Pad), hwucon_position_text(P, PT), py_repr(V, R), hwucon_type_name(V, T),
    format("~w~w (~w) at ~w~n", [Pad, R, T, PT]).

pad(I, Pad) :- N is 4 * I, length(Cs, N), maplist(=(0' ), Cs), string_codes(Pad, Cs).

%   run(+Label, +Text[, +LineOffset, +ColumnOffset])
%   RETURN: 'Text' parsed, tree
%           and faults printed.
run(Label, Text) :- run(Label, Text, 0, 0).
run(Label, Text, LO, CO) :-
    banner(Label),
    hwucon_lines(Text, LO, CO, Lines),
    hwucon_parse(Lines, "f.hocon", Document, Faults),
    show(Document, 0),
    forall(member(F, Faults), ( hwucon_fault_text(F, T), format("FAULT ~w~n", [T]) )).

%   run_for(+Label, +Text, +Names)
%   RETURN: as 'run', 'Text' read for the variants 'Names'.
run_for(Label, Text, Names) :-
    ( Names == [] -> J = "no variant" ; atomic_list_concat(Names, ', ', J) ),
    string_concat(Label, J, L), banner(L),
    hwucon_lines(Text, 0, 0, Lines),
    catch(( hwucon_parse_for(Lines, "f.hocon", [variants(Names)], Document, Faults, _),
            show(Document, 0),
            forall(member(F, Faults), ( hwucon_fault_text(F, T), format("FAULT ~w~n", [T]) )) ),
          hwucon_refused(M),
          format("ValueError: ~w~n", [M])).

%   Every form of a folded table, read for no variant.
test_reads :- table_text(Text), run_for("read for ", Text, []).

%   The same text read for one variant and for two.
test_variants :-
    table_text(Text),
    forall(member(Names, [["OS.WINDOWS"], ["OS.WINDOWS", "T.TCP"]]), run_for("read for ", Text, Names)).

%   The faults of folded tables, read for no variant and for one.
test_faults :-
    table_fault_text(Text),
    forall(member(Names, [[], ["OS.WINDOWS"]]), run_for("faults, read for ", Text, Names)),
    run("the columns do not end", "t [ a, b").

main :-
    hwut_runner_run("HWUCON parser: folded tables;",
                    [ reads-test_reads,
                      variants-test_variants,
                      faults-test_faults ],
                    []).
