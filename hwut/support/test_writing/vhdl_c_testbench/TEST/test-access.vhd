-- @hwut {
--     title:      "HWUCON parser: access"
--     tools:      ["dev.ghdl"]
--     build      { framework: "make", target: "%.exe" }
--     execute:    "%( dev.sh ./%.exe )"
--     choices {
--         positions { requirements: ["test_writing_support.vhdl_c_testbench.hwucon_access"] }
--         symbol-tables     { requirements: ["test_writing_support.vhdl_c_testbench.hwucon_access"] }
--         sources   { requirements: ["test_writing_support.vhdl_c_testbench.hwucon_access"] }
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

    procedure run_positions is
        constant text : string := "hwut {" & LF & "    title: " & Q & "T" & Q & LF & "}";
    begin
        run("plain: as its own file", text);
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

    procedure run_symbol_table(variant_set : string) is
        -- RETURN: nothing; the shared text's givens printed and handed to
        --         the parse of 'USING_TEXT', both read for 'variant_set'.
        variable document         : HwuconNodeAccess;
        variable faults           : HwuconFaultVectorAccess;
        variable triggered : line;
        variable seen      : line;
        variable table, plain     : HwuconTable;
    begin
        parse(SHARED_TEXT, "shared.conf", variant_set, NO_TABLES, document, faults, triggered, seen, table);
        free(document); free(faults); deallocate(triggered); deallocate(seen);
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
        variable triggered : line;
        variable seen      : line;
        variable table            : HwuconTable;
    begin
        run("the shared text", SHARED_TEXT);
        run_symbol_table("");
        run_symbol_table("OS.WINDOWS");
        run("nothing handed in", USING_TEXT);
        parse("a: 1" & LF, "f.hocon", "", NO_TABLES, document, faults, triggered, seen, table);
        banner("a text without givens");
        if table = NO_TABLE then print("None"); else print("a table"); end if;
        free(document); free(faults); free_table(table); deallocate(triggered); deallocate(seen);
    end procedure;

    procedure shown(variable node : inout HwuconNodeAccess; variable text : inout line; indent : natural := 0) is
        -- RETURN: nothing; the annotated tree stands at the end of 'text',
        --         as 'show' prints it.
        constant pad : string(1 to 4 * indent) := (others => ' ');
    begin
        case node.kind is
            when HWUCON_OBJECT =>
                write(text, pad & "{ at " & to_string(node.position) & LF);
                for i in node.entry'range loop
                    write(text, pad & "  key '" & node.entry(i).key.all & "' at " & to_string(node.entry(i).key_position) & " ->" & LF);
                    shown(node.entry(i).node, text, indent + 1);
                end loop;
                write(text, pad & "}" & LF);
            when HWUCON_LIST =>
                write(text, pad & "[ at " & to_string(node.position) & LF);
                for i in node.item'range loop shown(node.item(i), text, indent + 1); end loop;
                write(text, pad & "]" & LF);
            when HWUCON_SCALAR =>
                write(text, pad & node.value_repr.all & " (" & node.type_name.all & ") at " & to_string(node.position) & LF);
        end case;
    end procedure;

    procedure answer_of(variable document : inout HwuconNodeAccess; variable faults : inout HwuconFaultVectorAccess;
                        variable answer : inout line) is
        -- RETURN: nothing; 'answer' is the tree and the faults, as 'run'
        --         prints them; 'document' and 'faults' are given back.
    begin
        deallocate(answer);
        answer := new string'("");
        shown(document, answer);
        for i in faults'range loop write(answer, "FAULT " & faults(i).text.all & LF); end loop;
        free(document); free(faults);
    end procedure;

    function with_line_end(text : string; line_end : string) return string is
        -- RETURN: 'text' with 'line_end' for each of its LF.
    begin
        for i in text'range loop
            if text(i) = LF then
                return text(text'left to i - 1) & line_end & with_line_end(text(i + 1 to text'right), line_end);
            end if;
        end loop;
        return text;
    end function;

    function utf16(text : string; big_f : boolean) return string is
        -- RETURN: the UTF-8 'text' as UTF-16 of the byte order 'big_f' says,
        --         a character each byte, WITHOUT its mark.
        variable lead, length, code, high, low : natural;
        function two(unit : natural) return string is
        begin
            if big_f then return character'val(unit / 256) & character'val(unit mod 256); end if;
            return character'val(unit mod 256) & character'val(unit / 256);
        end function;
    begin
        if text'length = 0 then return ""; end if;
        lead := character'pos(text(text'left));
        if    lead < 16#80# then length := 1; code := lead;
        elsif lead < 16#E0# then length := 2; code := lead mod 32;
        elsif lead < 16#F0# then length := 3; code := lead mod 16;
        else                     length := 4; code := lead mod 8;
        end if;
        for k in 1 to length - 1 loop code := code * 64 + character'pos(text(text'left + k)) mod 64; end loop;
        if code < 16#10000# then
            return two(code) & utf16(text(text'left + length to text'right), big_f);
        end if;
        high := 16#D800# + (code - 16#10000#) / 1024;
        low  := 16#DC00# + (code - 16#10000#) mod 1024;
        return two(high) & two(low) & utf16(text(text'left + length to text'right), big_f);
    end function;

    procedure run_sources is
        -- RETURN: nothing; one text in eighteen forms reads alike, and bytes
        --         that are no text are one fault. A STRING OF VHDL IS BYTES,
        --         U+0000 included: "a string" and "UTF-8" are one and the
        --         same; the stream is a file of character the page writes.
        constant SOURCE_TEXT : string :=
            "name: " & Q & "probe" & Q & LF &
            "city: " & Q & "K" & character'val(16#C3#) & character'val(16#B6#) & "ln "
                     & character'val(16#F0#) & character'val(16#9F#) & character'val(16#98#) & character'val(16#80#) & Q & LF &
            "port = 7" & LF &
            "last: [1, 2]" & LF;
        constant MARK_8  : string := character'val(16#EF#) & character'val(16#BB#) & character'val(16#BF#);
        constant MARK_LE : string := character'val(16#FF#) & character'val(16#FE#);
        constant MARK_BE : string := character'val(16#FE#) & character'val(16#FF#);
        type TextVector is array (natural range <>) of line;
        variable end_name  : TextVector(0 to 2) := (new string'("LF    "), new string'("CR LF "), new string'("CR    "));
        variable form_name : TextVector(0 to 5) := (new string'("a string        "), new string'("UTF-8           "),
                                                    new string'("UTF-8 with mark "), new string'("UTF-16 LE       "),
                                                    new string'("UTF-16 BE       "), new string'("a stream        "));
        variable document      : HwuconNodeAccess;
        variable faults        : HwuconFaultVectorAccess;
        variable first, answer : line;
        variable text          : line;
        file     stream        : HwuconStream;
    begin
        banner("the text, lines ended by LF, a string");
        parse(SOURCE_TEXT, "f.hocon", document, faults);
        answer_of(document, faults, first);
        print(first(first'left to first'right - 1));
        banner("the same text in every form");
        for e in 0 to 2 loop
            deallocate(text);
            case e is
                when 0      => text := new string'(SOURCE_TEXT);
                when 1      => text := new string'(with_line_end(SOURCE_TEXT, CR & LF));
                when others => text := new string'(with_line_end(SOURCE_TEXT, "" & CR));
            end case;
            for f in 0 to 5 loop
                case f is
                    when 0 | 1  => parse(text.all, "f.hocon", document, faults);
                    when 2      => parse(MARK_8 & text.all, "f.hocon", document, faults);
                    when 3      => parse(MARK_LE & utf16(text.all, false), "f.hocon", document, faults);
                    when 4      => parse(MARK_BE & utf16(text.all, true), "f.hocon", document, faults);
                    when others =>
                        file_open(stream, "test-access-sources.tmp", write_mode);
                        for i in text'range loop write(stream, text(i)); end loop;
                        file_close(stream);
                        file_open(stream, "test-access-sources.tmp", read_mode);
                        parse(stream, "f.hocon", document, faults);
                        file_close(stream);
                end case;
                answer_of(document, faults, answer);
                if answer.all = first.all then print(end_name(e).all & " " & form_name(f).all & " as the first");
                else print(end_name(e).all & " " & form_name(f).all & " DIFFERS:" & LF & answer.all);
                end if;
            end loop;
        end loop;
        banner("bytes that are no text");
        parse("a: 1" & LF & "b: " & Q & character'val(16#FF#) & Q & LF, "f.hocon", document, faults);
        for i in faults'range loop print("FAULT " & faults(i).text.all); end loop;
        print("entries: " & integer'image(document.entry'length));
        free(document); free(faults);
        parse(MARK_LE & utf16("a: 1" & LF & "b", false) & character'val(0) & character'val(16#D8#) & "c" & character'val(0),
              "f.hocon", document, faults);
        for i in faults'range loop print("FAULT " & faults(i).text.all); end loop;
        print("entries: " & integer'image(document.entry'length));
        free(document); free(faults);
    end procedure;

begin
    main : process
        variable runner : HwutRunner;
    begin
        runner.init(HWUT_ARGC, HWUT_ARGV1, "HWUCON parser: access;");
        runner.add("positions");
        runner.add("symbol-tables");
        runner.add("sources");
        while runner.dispatch loop
            if    runner.choice = "positions" then run_positions;
            elsif runner.choice = "symbol-tables"   then run_symbol_tables;
            elsif runner.choice = "sources"         then run_sources;
            end if;
            runner.choice_done;
        end loop;
        wait;
    end process;
end architecture;
