-- @hwut {
--     title:      "HWUCON parser: variants"
--     tools:      ["dev.ghdl"]
--     build      { framework: "make", target: "%.exe" }
--     execute:    "%( dev.sh ./%.exe )"
--     choices {
--         "variants"        { requirements: ["test_writing_support.vhdl_c_testbench.hwucon_variants"] }
--         variant-faults    { requirements: ["test_writing_support.vhdl_c_testbench.hwucon_variants"] }
--     }
--     interactive: true
-- }
--
-- SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
-- _____________________________________________________________________________
--
-- PURPOSE: The VHDL port of 'python/TEST/test-variants.py', choice for
--          choice, held against its GOOD files by '.link'. A value prints as
--          Python's '%r (type)' prints it.
-- _____________________________________________________________________________
use std.textio.all;
use work.hwut_runner.all;
use work.hwut_pytext.all;
use work.hwucon.all;
use work.deterministic_random.all;

entity test_variants is
    generic (HWUT_ARGC : natural := 0; HWUT_ARGV1 : string := "");
end entity;

architecture test of test_variants is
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

    procedure run(label_text : string; text : string) is
        -- RETURN: nothing; 'text' is parsed -- split at every LF, an ending
        --         one giving a last, empty line, as Python's 'split' -- its
        --         tree and faults printed.
        variable document : HwuconNodeAccess;
        variable faults   : HwuconFaultVectorAccess;
    begin
        banner(label_text);
        parse(text, "f.hocon", document, faults);
        show(document);
        for i in faults'range loop print("FAULT " & faults(i).text.all); end loop;
        free(document); free(faults);
    end procedure;

    procedure run_refused is
        variable document : HwuconNodeAccess;
        variable faults   : HwuconFaultVectorAccess;
    begin
        run("refused, each by name",
            "include " & Q & "other.conf" & Q & LF &
            Q & "include" & Q & ": " & Q & "a.conf" & Q & LF &
            "a: ${outside.value}" & LF &
            "b += appended" & LF &
            "d: survives" & LF);
    end procedure;

    constant VARIANT_TEXT : string :=
        "variants [" & LF &
        "    @OS        [ WINDOWS [ 10 [ SERVER, DESKTOP ], 11 [ SERVER, DESKTOP ] ]," & LF &
        "                 LINUX, MACOS, BSD, QNX ]" & LF &
        "    @TRANSPORT [ TCP, UDP, CAN, MOST ]" & LF &
        "]" & LF &
        "# general first, the sections of an object at its end" & LF &
        "env { PYTHON:  ""python3""" & LF &
        "      path:    [""adm/tools""]" & LF &
        "      command: $""{PYTHON} -m hwut""" & LF &
        "      @OS.WINDOWS { PYTHON: ""python""" & LF &
        "                    @OS.WINDOWS.10 { @OS.WINDOWS.10.SERVER  { PYTHON: ""py -3.9"" }" & LF &
        "                                     @OS.WINDOWS.10.DESKTOP { PYTHON: ""py"" } } }" & LF &
        "      @OS.LINUX   { path: [""/usr/local/bin""] } }" & LF &
        "# an object in a section adapts the members it names, no more" & LF &
        "greeting { x: ""Hi"", y: ""world"" }" & LF &
        "@OS.WINDOWS { greeting { x: ""Hallo"" } }" & LF &
        "line: $""{greeting.x} {greeting.y}""" & LF &
        "# a section above the key it overrides" & LF &
        "@OS.BSD { tmp: ""/var/tmp"" }" & LF &
        "tmp: ""/tmp""" & LF &
        "log: $""{tmp}/hwut.log""" & LF &
        "link { port: 5000, retries: 0" & LF &
        "       @OS.BSD { @TRANSPORT.TCP { port: 7000 }" & LF &
        "                 @TRANSPORT.UDP { port: 7001, retries: 3 } } }" & LF &
        "# an object in a list; a given block" & LF &
        "step: [ { run: ""make"", @OS.WINDOWS { run: ""nmake"" } }, { run: ""test"" } ]" & LF &
        "given { root: ""/opt""" & LF &
        "        @OS.WINDOWS { root: ""C:/hwut"" } }" & LF &
        "bin: $""{root}/bin""" & LF;

    constant VARIANT_FAULT_TEXT : string :=
        "variants [ @OS [ WINDOWS [ 10, 11 ], LINUX ], @TRANSPORT [ TCP, UDP ] ]" & LF &
        "a: 1" & LF &
        "@OS.WINDOWS.12 { a: 2 }" & LF &
        "@WINDOWS { a: 2 }" & LF &
        "@OS.WINDOWS a: 2" & LF &
        "b { x: 0, @TRANSPORT.TCP { x: 1 }" & LF &
        "          @OS.WINDOWS    { x: 2 } }" & LF &
        "c { x: 0, @OS.LINUX { x: 1 }" & LF &
        "          @OS.LINUX { x: 2 } }" & LF &
        "d { x: 0, @OS.LINUX { @OS.WINDOWS.10 { x: 1 } } }" & LF &
        "e { b { c: 0 }, @OS.WINDOWS { b.c: 1 }" & LF &
        "                @OS.LINUX { given { p: 1 } } }" & LF &
        "# a variant adapts what stands: no new key, an object as an object" & LF &
        "g { x: 1, h { y: 2 } }" & LF &
        "@OS.LINUX { g { z: 3, x { q: 1 }, h: 5, h2 { y: 4 } } }" & LF &
        "variants [ @X [ Y ] ]" & LF &
        "f { variants [ @X [ Y ] ] }" & LF &
        "variants: 5" & LF;

    constant DECLARATION_FAULT_TEXT : string :=
        "variants [ @os [ windows ], OS [ A ], @B, @C [ D, D, @E ] ]" & LF;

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
        variable triggered : line;
        variable seen      : line;
        variable table            : HwuconTable;
    begin
        banner(label_text & written(variant_set, "no variant"));
        parse(text, "f.hocon", variant_set, given, document, faults, triggered, seen, table);
        show(document);
        for i in faults'range loop print("FAULT " & faults(i).text.all); end loop;
        if triggered_f then print("triggered: " & written(triggered.all, "none")); end if;
        free(document); free(faults); free_table(table); deallocate(triggered); deallocate(seen);
    end procedure;

    procedure run_variants is
    begin
        run_for("read for ", VARIANT_TEXT, "", NO_TABLES, true);
        run_for("read for ", VARIANT_TEXT, "OS.WINDOWS", NO_TABLES, true);
        run_for("read for ", VARIANT_TEXT, "OS.WINDOWS,OS.WINDOWS.10,OS.WINDOWS.10.SERVER", NO_TABLES, true);
        run_for("read for ", VARIANT_TEXT, "OS.BSD,TRANSPORT.UDP", NO_TABLES, true);
    end procedure;

    procedure run_refused(variant_set : string) is
        -- RETURN: nothing; why the reading is refused is printed.
        variable document         : HwuconNodeAccess;
        variable faults           : HwuconFaultVectorAccess;
        variable triggered : line;
        variable seen      : line;
        variable table            : HwuconTable;
    begin
        banner("handed in: " & written(variant_set, ""));
        parse(VARIANT_FAULT_TEXT, "f.hocon", variant_set, NO_TABLES, document, faults, triggered, seen, table);
        for i in faults'range loop print("FAULT " & faults(i).text.all); end loop;
        print("entries: " & integer'image(document.entry'length));
        free(document); free(faults); free_table(table); deallocate(triggered); deallocate(seen);
    end procedure;

    procedure run_variant_faults is
        variable document         : HwuconNodeAccess;
        variable faults           : HwuconFaultVectorAccess;
        variable triggered : line;
        variable seen      : line;
        variable table            : HwuconTable;
    begin
        run_for("faults, read for ", VARIANT_FAULT_TEXT, "");
        run_for("faults, read for ", VARIANT_FAULT_TEXT, "OS.LINUX");
        run("faults of a declaration", DECLARATION_FAULT_TEXT);
        run_refused("OS.LINUX,OS.WINDOWS");
        run_refused("OS.WINDOWS.12");
        run_refused("WINDOWS");
        banner("a text that declares nothing, read for OS.WINDOWS");
        parse("a: 1" & LF, "f.hocon", "OS.WINDOWS", NO_TABLES, document, faults, triggered, seen, table);
        show(document);
        print("faults: " & integer'image(faults'length) & "; triggered: " & written(triggered.all, "none"));
        free(document); free(faults); free_table(table); deallocate(triggered); deallocate(seen);
    end procedure;

begin
    main : process
        variable runner : HwutRunner;
    begin
        runner.init(HWUT_ARGC, HWUT_ARGV1, "HWUCON parser: variants;");
        runner.add("variants"); runner.add("variant-faults");
        while runner.dispatch loop
            if    runner.choice = "variants"        then run_variants;
            elsif runner.choice = "variant-faults"  then run_variant_faults;
            end if;
            runner.choice_done;
        end loop;
        wait;
    end process;
end architecture;
