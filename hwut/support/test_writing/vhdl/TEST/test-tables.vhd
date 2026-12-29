-- @hwut {
--     title:      "HWUCON parser: folded tables"
--     tools:      ["dev.ghdl", "dev.sh"]
--     build      { framework: "make", target: "%.exe" }
--     execute:    "$( %{call.sh} ./%.exe )"
--     choices {
--         reads      { requirements: ["test_writing_support.vhdl.hwucon_tables"] }
--         "variants" { requirements: ["test_writing_support.vhdl.hwucon_tables"] }
--         faults     { requirements: ["test_writing_support.vhdl.hwucon_tables"] }
--     }
--     interactive: true
-- }
--
-- SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
-- _____________________________________________________________________________
--
-- PURPOSE: FOLDED TABLES, the one subject of this page (ruled 2026-12-25:
--          tests are grouped by subject, in every language): the VHDL port of
--          'python/TEST/test-tables.py', choice for choice, held against its
--          GOOD files by '.link'.
-- _____________________________________________________________________________
use std.textio.all;
use work.hwut_runner.all;
use work.hwut_pytext.all;
use work.hwucon.all;

entity test_tables is
    generic (HWUT_ARGC : natural := 0; HWUT_ARGV1 : string := "");
end entity;

architecture test of test_tables is
    constant Q : string := """";                        -- one double quote

    procedure banner(label_text : string) is
    begin print(""); print("--- " & label_text & " ---"); end procedure;

    procedure show(variable node : inout HwuconNodeAccess; indent : natural := 0) is
        -- RETURN: nothing; the annotated tree is printed, positions included.
        constant pad : string(1 to 4 * indent) := (others => ' ');
    begin
        case node.kind is
            when HWUCON_OBJECT =>
                print(pad & "{ at " & to_string(node.position));
                for i in node.entry'range loop
                    print(pad & "  key '" & node.entry(i).key.all & "' at " & to_string(node.entry(i).key_position) & " ->");
                    show(node.entry(i).node, indent + 1);
                end loop;
                print(pad & "}");
            when HWUCON_LIST =>
                print(pad & "[ at " & to_string(node.position));
                for i in node.item'range loop show(node.item(i), indent + 1); end loop;
                print(pad & "]");
            when HWUCON_SCALAR =>
                print(pad & node.value_repr.all & " (" & node.type_name.all & ") at " & to_string(node.position));
        end case;
    end procedure;

    procedure run(label_text : string; text : string; line_offset : integer := 0; column_offset : integer := 0) is
        -- RETURN: nothing; 'text' is parsed -- split at every LF, an ending
        --         one giving a last, empty line, as Python's 'split' -- its
        --         tree and faults printed.
        variable document : HwuconNodeAccess;
        variable faults   : HwuconFaultVectorAccess;
    begin
        banner(label_text);
        parse(text & LF, "f.hocon", document, faults, line_offset, column_offset);
        show(document);
        for i in faults'range loop print("FAULT " & faults(i).text.all); end loop;
        free(document); free(faults);
    end procedure;

    constant TABLE_TEXT : string :=
        "variants [ @OS [ LINUX, WINDOWS ], @T [ TCP ] ]" & LF &
        "given { root: ""/opt"", one: 1, base: [ ""-g"" ] }" & LF &
        "address [ street, house_number, zip, country ] {" & LF &
        "    ""Heinz"": [ ""Normalstreet"", 5,    89123, ""West Carolina"" ]" & LF &
        "    ""Otto"":  [ ""Otherstreet"",  4711, 64021, ""East Cologne""  ]" & LF &
        "}" & LF &
        "person [ name, parents ]: [" & LF &
        "    [ ""Gerald"", ""Erwin&Marry""  ]" & LF &
        "    [ ""Claire"", ""Klaus&Martha"" ]" & LF &
        "]" & LF &
        "line [ a, b ]: { r: [ 1, 2 ], s: [ 3, 4 ] }" & LF &
        "wide [ a      # the first" & LF &
        "       b ] {" & LF &
        "    r: [ 1,    # one" & LF &
        "         """ & character'val(195) & character'val(188) & """ ]   // two" & LF &
        "}" & LF &
        "kind [ dir, log, n, m, flags, sub, none ] {" & LF &
        "    r: [ ""rig"", $""{root}/{dir}/log"", 0x10, !{ {n} + {one} }, ~[ {base}, ""-c"" ], { x: 1, y: [ 2 ] }, null ]" & LF &
        "}" & LF &
        "name [ ""a.b"", c.d, c.e, ""given"" ] {" & LF &
        "    x.y:   [ 1, 2, 3, 4 ]" & LF &
        "    ""x.y"": [ 5, 6, 7, 8 ]" & LF &
        "}" & LF &
        "more [ a ] { r: [ 1 ] }" & LF &
        "more [ b ] { r: [ 2 ] }" & LF &
        "more { r { c: 3 }, s: 4 }" & LF &
        "empty [ a ] { }" & LF &
        "none [ a ]: [ ]" & LF &
        "deep { y.z [ a ] { r: [ 1 ] } }" & LF &
        "tool [ exe, call ] {" & LF &
        "    cc: [ ""gcc"", $""{exe} -c"" ]" & LF &
        "    ld: [ ""ld"",  $""{exe} -o"" ]" & LF &
        "}" & LF &
        "box {" & LF &
        "    @OS.WINDOWS { early { cc { exe: ""cl"" } } }" & LF &
        "    early [ exe, call ] {" & LF &
        "        cc: [ ""gcc"", $""{exe} -c"" ]" & LF &
        "    }" & LF &
        "}" & LF &
        "both [ exe, n ] {" & LF &
        "    cc: [ ""gcc"", 1 ]" & LF &
        "    ld: [ ""ld"",  2 ]" & LF &
        "}" & LF &
        "nest [ exe, n ] { cc: [ ""gcc"", 1 ] }" & LF &
        "rows [ a, b ]: [ [ 1, 2 ], [ 3, 4 ] ]" & LF &
        "cell [ a, sub ] {" & LF &
        "    r: [ 1, { x: 1" & LF &
        "              @OS.WINDOWS { x: 2 } } ]" & LF &
        "}" & LF &
        "@OS.WINDOWS {" & LF &
        "    tool { cc { exe: $""{exe}.exe"" } }" & LF &
        "    both [ exe ] {" & LF &
        "        cc: [ ""cl"" ]" & LF &
        "        ld: [ $""{exe}.exe"" ]" & LF &
        "    }" & LF &
        "    nest { cc { exe: ""cl"", n: 2 } }" & LF &
        "    @T.TCP { nest { cc { n: 3 } } }" & LF &
        "    rows [ a, b ]: [ [ 5, 6 ] ]" & LF &
        "}" & LF &
        "end: true" & LF;

    constant TABLE_FAULT_TEXT : string :=
        "variants [ @OS [ LINUX, WINDOWS ] ]" & LF &
        "# a column twice" & LF &
        "t01 [ a, a ] {" & LF &
        "  r: [ 1, 2 ]" & LF &
        "  s: [ 3, 4 ]" & LF &
        "}" & LF &
        "ok01: true" & LF &
        "# two columns, one member" & LF &
        "t02 [ a, a.b ] {" & LF &
        "  r: [ 1, 2 ]" & LF &
        "}" & LF &
        "ok02: true" & LF &
        "# the same, the longer first" & LF &
        "t03 [ a.b.c, a.b ] {" & LF &
        "  r: [ 1, 2 ]" & LF &
        "}" & LF &
        "ok03: true" & LF &
        "# a column that is no path" & LF &
        "t04 [ a..b, c ] {" & LF &
        "  r: [ 1, 2 ]" & LF &
        "}" & LF &
        "ok04: true" & LF &
        "# a word of the language" & LF &
        "t05 [ given, b ] {" & LF &
        "  r: [ 1, 2 ]" & LF &
        "}" & LF &
        "ok05: true" & LF &
        "# junk behind a column" & LF &
        "t06 [ a ""b"", c ] {" & LF &
        "  r: [ 1, 2 ]" & LF &
        "}" & LF &
        "ok06: true" & LF &
        "# no column" & LF &
        "t07 [ ] {" & LF &
        "  r: [ ]" & LF &
        "}" & LF &
        "ok07: true" & LF &
        "# a cell missing" & LF &
        "t08 [ a, b, c ] {" & LF &
        "  r: [ 1 ]" & LF &
        "  s: [ 2, 3, 4 ]" & LF &
        "}" & LF &
        "ok08: true" & LF &
        "# cells too many" & LF &
        "t09 [ a ] {" & LF &
        "  r: [ 1, 2, 3 ]" & LF &
        "  s: [ 4 ]" & LF &
        "}" & LF &
        "ok09: true" & LF &
        "# a cell that is no value" & LF &
        "t10 [ a, b ] {" & LF &
        "  r: [ yes, 1 ]" & LF &
        "  s: [ 2, ""x ]" & LF &
        "  u: [ 3, 4 ]" & LF &
        "}" & LF &
        "ok10: true" & LF &
        "# a blank separates no cells" & LF &
        "t11 [ a, b ] {" & LF &
        "  r: [ 1 2, 3 ]" & LF &
        "}" & LF &
        "ok11: true" & LF &
        "# a cell with a key" & LF &
        "t12 [ a, b ] {" & LF &
        "  r: [ 1, b: 2 ]" & LF &
        "}" & LF &
        "ok12: true" & LF &
        "# a cell names one behind it" & LF &
        "t13 [ a, b ] {" & LF &
        "  r: [ $""{b}"", ""x"" ]" & LF &
        "}" & LF &
        "ok13: true" & LF &
        "# a row does not end" & LF &
        "t14 [ a, b ] {" & LF &
        "  r: [ 1, 2" & LF &
        "  s: [ 3, 4 ]" & LF &
        "}" & LF &
        "ok14: true" & LF &
        "# a row of a list does not end" & LF &
        "t15 [ a ]: [" & LF &
        "  [ 1" & LF &
        "  [ 2 ]" & LF &
        "]" & LF &
        "ok15: true" & LF &
        "# a row before the brace" & LF &
        "t16 [ a ] { r: [ 1 }" & LF &
        "ok16: true" & LF &
        "# a row twice" & LF &
        "t17 [ a ] {" & LF &
        "  r: [ 1 ]" & LF &
        "  r: [ 2 ]" & LF &
        "}" & LF &
        "ok17: true" & LF &
        "# a row written as an object" & LF &
        "t18 [ a ] {" & LF &
        "  r { a: 1 }" & LF &
        "  s: { a: 1" & LF &
        "  }" & LF &
        "  u: [ 1 ]" & LF &
        "}" & LF &
        "ok18: true" & LF &
        "# a row that is a value" & LF &
        "t19 [ a ] {" & LF &
        "  r: 1" & LF &
        "  s: [ 2 ]" & LF &
        "}" & LF &
        "ok19: true" & LF &
        "# the same in a list" & LF &
        "t20 [ a ]: [" & LF &
        "  { a: 1 }" & LF &
        "  1" & LF &
        "  [ 2 ]" & LF &
        "]" & LF &
        "ok20: true" & LF &
        "# junk behind a row" & LF &
        "t21 [ a ]: [" & LF &
        "  [ 1 ] 5" & LF &
        "  [ 2 ]" & LF &
        "]" & LF &
        "ok21: true" & LF &
        "# a section between the rows" & LF &
        "t22 [ a ] {" & LF &
        "  r: [ 1 ]" & LF &
        "  @OS.WINDOWS { r {" & LF &
        "    a: 2 } }" & LF &
        "  s: [ 3 ]" & LF &
        "}" & LF &
        "ok22: true" & LF &
        "# a section in a row" & LF &
        "t23 [ a ] {" & LF &
        "  r: [ @OS.WINDOWS { a: 1 } ]" & LF &
        "}" & LF &
        "ok23: true" & LF &
        "# a section in a list of rows" & LF &
        "t24 [ a ]: [" & LF &
        "  @OS.WINDOWS { a: 1 }" & LF &
        "  [ 1 ]" & LF &
        "]" & LF &
        "ok24: true" & LF &
        "# a value stands under the name" & LF &
        "t25: 1" & LF &
        "t25 [ a ] {" & LF &
        "  r: [ 1 ]" & LF &
        "}" & LF &
        "ok25: true" & LF &
        "# the ':' of a list forgotten" & LF &
        "t26 [ ""a"", ""b"" ]" & LF &
        "ok26: true" & LF &
        "# the ':' before rows forgotten" & LF &
        "t27 [ a ] [ [ 1 ] ]" & LF &
        "ok27: true" & LF &
        "# a no-break space" & LF &
        "t28" & character'val(194) & character'val(160) & "[ a," & character'val(194) & character'val(160) & "b ] {" & LF &
        "  r: [ 1," & character'val(194) & character'val(160) & "2 ]" & LF &
        "}" & LF &
        "ok28: true" & LF &
        "# what the table does not state" & LF &
        "o29 {" & LF &
        "  t29 [ a ] { r: [ 1 ] }" & LF &
        "  @OS.WINDOWS { t29 { r { b: 1 }, s { a: 1 } } }" & LF &
        "}" & LF &
        "ok29: true" & LF &
        "# a cell is a value, and stays one" & LF &
        "o30 {" & LF &
        "  t30 [ a ] { r: [ 1 ] }" & LF &
        "  @OS.WINDOWS { t30 { r { a { x: 1 } } } }" & LF &
        "}" & LF &
        "ok30: true" & LF &
        "# 'given' is no table" & LF &
        "given [ a ]" & LF &
        "ok31: true" & LF;

    function written(names : string; none : string) return string is
        -- RETURN: string, the names -- ',' between them -- with ', ' between
        --         them; 'none' where there are none.
    begin
        if names'length = 0 then return none; end if;
        for i in names'range loop
            if names(i) = ',' then
                return names(names'left to i) & " " & written(names(i + 1 to names'right), "");
            end if;
        end loop;
        return names;
    end function;

    procedure run_for(label_text : string; text : string; variant_set : string; given : HwuconTableVector := NO_TABLES;
                      triggered_f : boolean := false) is
        -- RETURN: nothing; as 'run', 'text' read for 'variant_set' with the
        --         tables 'given'; with 'triggered_f' what triggered, too.
        variable document         : HwuconNodeAccess;
        variable faults           : HwuconFaultVectorAccess;
        variable triggered, error : line;
        variable table            : HwuconTable;
    begin
        banner(label_text & written(variant_set, "no variant"));
        parse_for(text & LF, "f.hocon", variant_set, given, document, faults, triggered, table, error);
        show(document);
        for i in faults'range loop print("FAULT " & faults(i).text.all); end loop;
        if triggered_f then print("triggered: " & written(triggered.all, "none")); end if;
        free(document); free(faults); free_table(table); deallocate(triggered); deallocate(error);
    end procedure;

    procedure run_reads is
    begin
        run_for("read for ", TABLE_TEXT, "");
    end procedure;

    procedure run_variants is
    begin
        run_for("read for ", TABLE_TEXT, "OS.WINDOWS");
        run_for("read for ", TABLE_TEXT, "OS.WINDOWS,T.TCP");
    end procedure;

    procedure run_faults is
    begin
        run_for("faults, read for ", TABLE_FAULT_TEXT, "");
        run_for("faults, read for ", TABLE_FAULT_TEXT, "OS.WINDOWS");
        run("the columns do not end", "t [ a, b");
    end procedure;

begin
    main : process
        variable runner : HwutRunner;
    begin
        runner.init(HWUT_ARGC, HWUT_ARGV1, "HWUCON parser: folded tables;");
        runner.add("reads"); runner.add("variants"); runner.add("faults");
        while runner.dispatch loop
            if    runner.choice = "reads"    then run_reads;
            elsif runner.choice = "variants" then run_variants;
            elsif runner.choice = "faults"   then run_faults;
            end if;
            runner.choice_done;
        end loop;
        wait;
    end process;
end architecture;
