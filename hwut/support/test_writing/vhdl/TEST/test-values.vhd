-- @hwut {
--     title:      "HWUCON parser: values"
--     tools:      ["dev.ghdl", "dev.sh"]
--     build      { framework: "make", target: "%.exe" }
--     execute:    "$( %{call.sh} ./%.exe )"
--     choices {
--         escapes   { requirements: ["test_writing_support.vhdl.hwucon_values"] }
--         operators { requirements: ["test_writing_support.vhdl.hwucon_values"] }
--         range     { requirements: ["test_writing_support.vhdl.hwucon_values"] }
--         numbers   { requirements: ["test_writing_support.vhdl.hwucon_values"] }
--         quoting   { requirements: ["test_writing_support.vhdl.hwucon_values"] }
--         scalars   { requirements: ["test_writing_support.vhdl.hwucon_values"] }
--         triple    { requirements: ["test_writing_support.vhdl.hwucon_values"] }
--     }
--     interactive: true
-- }
--
-- SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
-- _____________________________________________________________________________
--
-- PURPOSE: The VHDL port of 'python/TEST/test-values.py', choice for choice,
--          held against its GOOD files by '.link'. A value prints as Python's
--          '%r (type)' prints it.
-- _____________________________________________________________________________
use std.textio.all;
use work.hwut_runner.all;
use work.hwut_pytext.all;
use work.hwucon.all;
use work.deterministic_random.all;

entity test_values is
    generic (HWUT_ARGC : natural := 0; HWUT_ARGV1 : string := "");
end entity;

architecture test of test_values is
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

    procedure run_scalars is
        variable document : HwuconNodeAccess;
        variable faults   : HwuconFaultVectorAccess;
    begin
        run("scalars",
            "a: bare" & LF &
            "b: " & Q & "quoted \" & Q & "x\" & Q & " and \n" & Q & LF &
            "c: 42" & LF &
            "d: -3.14" & LF &
            "e: 1e-6" & LF &
            "f: true" & LF &
            "g: no" & LF &
            "h: make %.exe" & LF &
            "i: " & Q & "colon-bound" & Q & LF &
            "j: null" & LF &
            "k: nihil" & LF & "m: True" & LF & "n: NULL" & LF &
            "l: " & LF);
    end procedure;

    procedure run_numbers is
        variable document : HwuconNodeAccess;
        variable faults   : HwuconFaultVectorAccess;
    begin
        run("decimal, with sign and exponent",
            "a: 42" & LF &
            "b: -0.12" & LF &
            "c: +7e212" & LF &
            "d: 6.02e23" & LF &
            "e: .5" & LF);
        run("the visual helper enters no value",
            "a: 1_000" & LF &
            "b: 7_000.5_5" & LF);
        run("hexadecimal, binary, octal",
            "a: 0xDEAD_BEEF" & LF &
            "b: 0b0111_11_01" & LF &
            "c: 0o3124" & LF &
            "d: 0XFF" & LF &
            "e: -0b1010" & LF);
        run("roman",
            "a: 0rIV" & LF &
            "b: 0rMCMLXXXIV" & LF &
            "c: -0rX" & LF & "d: 0rMMMCMXCIX" & LF);
        run("a sign standing apart from its digits",
            "a: - 0.12" & LF &
            "b: + 7" & LF &
            "c: - 0xFF" & LF &
            "d: - -1.5e3" & LF);
        run("what spells no number is a string, and carries quotes",
            "a: 1.2.3" & LF &
            "b: 0x" & LF &
            "c: 0b012" & LF &
            "d: 1__0" & LF &
            "e: 0rIIII" & LF &
            "f: 0rVX" & LF & "g: 0rMMMM" & LF);
        run("no arithmetic: this language computes nothing",
            "a: 5 - 1" & LF);
    end procedure;

    procedure run_quoting is
        variable document : HwuconNodeAccess;
        variable faults   : HwuconFaultVectorAccess;
    begin
        run("quoted: blanks, comment markers and binders are content",
            "a: " & Q & "make %.exe" & Q & LF &
            "b: " & Q & "not # a comment" & Q & LF &
            "c: " & Q & "x = y" & Q & LF &
            "d: " & Q & "yes" & Q & LF);
        run("unquoted: refused, and shown in the quotes it wants",
            "a: make" & LF &
            "b: strip.pype" & LF &
            "c: [one, two]" & LF &
            "d: 1" & LF);
    end procedure;

    procedure run_triple is
        variable document : HwuconNodeAccess;
        variable faults   : HwuconFaultVectorAccess;
    begin
        run("several lines: indentation and blank ends go",
            "doc: " & Q & Q & Q & LF &
            "    First line." & LF &
            "" & LF &
            "      indented more" & LF &
            "    last line" & LF &
            "    " & Q & Q & Q & LF &
            "after: 1" & LF);
        run("on one line; beside another entry; in a list",
            "a: " & Q & Q & Q & "one line" & Q & Q & Q & ", b: 2" & LF &
            "c: [" & Q & Q & Q & "x" & Q & Q & Q & ", " & Q & "y" & Q & "]" & LF);
        run("as written: a quote, a backslash-n, a comment marker",
            "a: " & Q & Q & Q & "says " & Q & "no" & Q & " \n # not a comment" & Q & Q & Q & LF);
        run("never closed: a fault, at its beginning",
            "a: 1" & LF &
            "b: " & Q & Q & Q & "open" & LF &
            "c: 2" & LF);
    end procedure;

    procedure run_range is
        variable document : HwuconNodeAccess;
        variable faults   : HwuconFaultVectorAccess;
    begin
        run("decimal: the ends of 64-bit signed, and one beyond each",
            "a: 9223372036854775807" & LF &
            "b: -9223372036854775808" & LF &
            "c: - 9223372036854775808" & LF &
            "d: 9223372036854775808" & LF &
            "e: -9223372036854775809" & LF);
        run("hexadecimal, binary, octal: a 64-bit pattern, two's complement",
            "a: 0xFFFF_FFFF_FFFF_FFFF" & LF &
            "b: 0x8000_0000_0000_0000" & LF &
            "c: 0x7FFF_FFFF_FFFF_FFFF" & LF &
            "d: - 0xFFFF_FFFF_FFFF_FFFF" & LF &
            "e: 0b1111111111111111111111111111111111111111111111111111111111111111" & LF &
            "f: 0o1777777777777777777777" & LF &
            "g: 0x1_0000_0000_0000_0000" & LF &
            "h: 0o2000000000000000000000" & LF &
            "i: -0x8000_0000_0000_0000" & LF);
        run("float: beyond a double is a fault, never inf",
            "a: 1.7976931348623157e308" & LF &
            "b: 1e999" & LF &
            "c: -1e999" & LF &
            "d: 1e-999" & LF);
        banner("the unsigned reading");
        parse("a: -1" & LF &
              "b: 0x8000_0000_0000_0000" & LF &
              "c: 42" & LF &
              "d: 0" & LF &
              "e: 9223372036854775807" & LF &
              "f: 1.5" & LF &
              "g: true" & LF &
              "h: " & Q & "7" & Q & LF & LF, "f.hocon", document, faults);
        for i in document.entry'range loop
            if document.entry(i).node.type_name.all = "int" then
                print("    " & document.entry(i).key.all & "  " & document.entry(i).node.value_repr.all & " -> "
                      & to_decimal(as_unsigned64(document.entry(i).node.value.all)));
            else
                print("    " & document.entry(i).key.all & "  " & document.entry(i).node.value_repr.all & " -> None");
            end if;
        end loop;
        free(document); free(faults);
    end procedure;

    procedure run_escapes is
        variable document : HwuconNodeAccess;
        variable faults   : HwuconFaultVectorAccess;
    begin
        run("the four escapes",
            "a: " & Q & "tab\there" & Q & LF &
            "b: " & Q & "line\nbreak" & Q & LF &
            "c: " & Q & "say \" & Q & "so\" & Q & Q & LF &
            "d: " & Q & "back\\slash" & Q & LF &
            "e: " & Q & "C:\\temp" & Q & LF);
        run("no escape: a fault at the backslash, the string refused",
            "a: " & Q & "C:\data" & Q & LF &
            "b: " & Q & "x\qy" & Q & LF &
            "c: " & Q & "\u00e9" & Q & LF &
            "d: " & Q & "two \a and \b" & Q & LF &
            "e: " & Q & "survives" & Q & LF);
        run("in a key",
            Q & "a\qb" & Q & ": 1" & LF &
            "c: 2" & LF);
    end procedure;

    procedure run_operators is
        variable document : HwuconNodeAccess;
        variable faults   : HwuconFaultVectorAccess;
    begin
        run("operator signs are no key",
            "a: 5 - 1" & LF &
            "b: 5 - = 1" & LF &
            "c: 2 * 3" & LF &
            "+: 1" & LF &
            "--: 1" & LF &
            "d: 4" & LF);
        run("a delimiter where a key stands",
            ": 1" & LF &
            "= 2" & LF &
            "e: 5" & LF);
        run("a key may hold such signs among others",
            "a-b: 1" & LF &
            Q & "x+" & Q & ": 2" & LF &
            Q & "-" & Q & ": 3" & LF);
    end procedure;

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

begin
    main : process
        variable runner : HwutRunner;
    begin
        runner.init(HWUT_ARGC, HWUT_ARGV1, "HWUCON parser: values;");
        runner.add("scalars"); runner.add("numbers"); runner.add("quoting");
        runner.add("triple");
        runner.add("range"); runner.add("escapes"); runner.add("operators");
        while runner.dispatch loop
            if    runner.choice = "scalars"   then run_scalars;
            elsif runner.choice = "numbers"   then run_numbers;
            elsif runner.choice = "quoting"   then run_quoting;
            elsif runner.choice = "triple"    then run_triple;
            elsif runner.choice = "range"     then run_range;
            elsif runner.choice = "escapes"   then run_escapes;
            elsif runner.choice = "operators" then run_operators;
            end if;
            runner.choice_done;
        end loop;
        wait;
    end process;
end architecture;
