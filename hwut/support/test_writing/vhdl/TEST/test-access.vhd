-- @hwut {
--     title:      "HWUCON parser: access"
--     tools:      ["dev.ghdl", "dev.sh"]
--     build      { framework: "make", target: "%.exe" }
--     execute:    "$( %{call.sh} ./%.exe )"
--     choices {
--         positions { requirements: ["test_writing_support.vhdl.hwucon_access"] }
--         symbol-tables     { requirements: ["test_writing_support.vhdl.hwucon_access"] }
--     }
--     interactive: true
-- }
--
-- SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
-- _____________________________________________________________________________
--
-- PURPOSE: The VHDL port of 'python/TEST/test-access.py', choice for choice,
--          held against its GOOD files by '.link'. A value prints as Python's
--          '%r (type)' prints it.
-- _____________________________________________________________________________
use std.textio.all;
use work.hwut_runner.all;
use work.hwut_pytext.all;
use work.hwucon.all;
use work.deterministic_random.all;

entity test_access is
    generic (HWUT_ARGC : natural := 0; HWUT_ARGV1 : string := "");
end entity;

architecture test of test_access is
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

    procedure run_positions is
        constant text : string := "hwut {" & LF & "    title: " & Q & "T" & Q & LF & "}";
    begin
        run("plain: as its own file", text);
        run("offset: same text, region begins at line 40, 3 columns stripped", text, 39, 3);
    end procedure;

    constant SHARED_TEXT : string :=
        "variants [ @OS [ WINDOWS, LINUX ] ]" & LF &
        "given { root: ""/opt/rig""" & LF &
        "        base: 0x4000_0000" & LF &
        "        @OS.WINDOWS { root: ""C:/rig"" } }" & LF &
        "title: ""shared""" & LF;

    constant USING_TEXT : string :=
        "log:   $""{root}/log""" & LF &
        "hsync: !{ {base} + 0x10 }" & LF &
        "run:   $""{test} {choice}""" & LF &
        "given { base: 7 }" & LF &
        "own:   !{ {base} }" & LF &
        "shell: ""sh""" & LF &
        "@OS.WINDOWS { shell: ""pwsh"" }" & LF &
        "lost:  $""{nowhere}""" & LF;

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

    procedure run_symbol_table(variant_set : string) is
        -- RETURN: nothing; the shared text's givens printed and handed to
        --         the parse of 'USING_TEXT', both read for 'variant_set'.
        variable document         : HwuconNodeAccess;
        variable faults           : HwuconFaultVectorAccess;
        variable triggered, error : line;
        variable table, plain     : HwuconTable;
    begin
        parse_for(SHARED_TEXT & LF, "shared.conf", variant_set, NO_TABLES, document, faults, triggered, table, error);
        free(document); free(faults); deallocate(triggered); deallocate(error);
        banner("its givens, read for " & written(variant_set, "no variant"));
        tree_of(table, document);
        show(document);
        free(document);
        print("variants declared: " & written(variants_of(table), "none"));
        symbol_table(plain);
        add_str(plain, "test", "test-a.py");
        add_str(plain, "choice", "fast");
        run_for("handed in, with {test, choice}, read for ", USING_TEXT, variant_set, (table, plain));
        free_table(table); free_table(plain);
    end procedure;

    procedure run_symbol_tables is
        variable document         : HwuconNodeAccess;
        variable faults           : HwuconFaultVectorAccess;
        variable triggered, error : line;
        variable table            : HwuconTable;
    begin
        run("the shared text", SHARED_TEXT);
        run_symbol_table("");
        run_symbol_table("OS.WINDOWS");
        run("nothing handed in", USING_TEXT);
        parse_for("a: 1" & LF & LF, "f.hocon", "", NO_TABLES, document, faults, triggered, table, error);
        banner("a text without givens");
        if table = NO_TABLE then print("None"); else print("a table"); end if;
        free(document); free(faults); free_table(table); deallocate(triggered); deallocate(error);
    end procedure;

begin
    main : process
        variable runner : HwutRunner;
    begin
        runner.init(HWUT_ARGC, HWUT_ARGV1, "HWUCON parser: access;");
        runner.add("positions");
        runner.add("symbol-tables");
        while runner.dispatch loop
            if    runner.choice = "positions" then run_positions;
            elsif runner.choice = "symbol-tables"   then run_symbol_tables;
            end if;
            runner.choice_done;
        end loop;
        wait;
    end process;
end architecture;
