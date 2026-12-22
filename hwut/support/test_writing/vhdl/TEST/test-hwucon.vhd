-- @hwut {
--     title:      "HWUCON parser: annotated tree"
--     build      { framework: "make", target: "%.exe" }
--     choices {
--         comments  { requirements: ["test_writing_support.vhdl.hwucon"] }
--         own-keys  { requirements: ["test_writing_support.vhdl.hwucon"] }
--         named     { requirements: ["test_writing_support.vhdl.hwucon"] }
--         binding   { requirements: ["test_writing_support.vhdl.hwucon"] }
--         blanks    { requirements: ["test_writing_support.vhdl.hwucon"] }
--         paths     { requirements: ["test_writing_support.vhdl.hwucon"] }
--         derived   { requirements: ["test_writing_support.vhdl.hwucon"] }
--         escapes   { requirements: ["test_writing_support.vhdl.hwucon"] }
--         operators { requirements: ["test_writing_support.vhdl.hwucon"] }
--         range     { requirements: ["test_writing_support.vhdl.hwucon"] }
--         template  { requirements: ["test_writing_support.vhdl.hwucon"] }
--         faults    { requirements: ["test_writing_support.vhdl.hwucon"] }
--         fuzz      { requirements: ["test_writing_support.vhdl.hwucon"] }
--         numbers   { requirements: ["test_writing_support.vhdl.hwucon"] }
--         oneline   { requirements: ["test_writing_support.vhdl.hwucon"] }
--         positions { requirements: ["test_writing_support.vhdl.hwucon"] }
--         quoting   { requirements: ["test_writing_support.vhdl.hwucon"] }
--         refused   { requirements: ["test_writing_support.vhdl.hwucon"] }
--         scalars   { requirements: ["test_writing_support.vhdl.hwucon"] }
--         structure { requirements: ["test_writing_support.vhdl.hwucon"] }
--         triple    { requirements: ["test_writing_support.vhdl.hwucon"] }
--         unclosed  { requirements: ["test_writing_support.vhdl.hwucon"] }
--         relations         { requirements: ["test_writing_support.vhdl.hwucon"] }
--         relation-faults   { requirements: ["test_writing_support.vhdl.hwucon"] }
--         symbol-tables     { requirements: ["test_writing_support.vhdl.hwucon"] }
--         "variants"        { requirements: ["test_writing_support.vhdl.hwucon"] }
--         variant-faults    { requirements: ["test_writing_support.vhdl.hwucon"] }
--     }
--     interactive: true
-- }
--
-- SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
-- _____________________________________________________________________________
--
-- PURPOSE: The VHDL port of 'python/TEST/test-hwucon.py', choice for
--          choice, held against its GOOD files by '.link'. A value prints as
--          Python's '%r (type)' prints it; the fuzz draws the same edits from
--          the same seed ('deterministic_random', VHDL's own) and bounds every
--          parse by a timer.
-- _____________________________________________________________________________
use std.textio.all;
use work.hwut_runner.all;
use work.hwut_pytext.all;
use work.hwucon.all;
use work.deterministic_random.all;

entity test_hwucon is
    generic (HWUT_ARGC : natural := 0; HWUT_ARGV1 : string := "");
end entity;

architecture test of test_hwucon is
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

    procedure run_structure is
        variable document : HwuconNodeAccess;
        variable faults   : HwuconFaultVectorAccess;
    begin
        run("nesting and key-brace",
            "outer {" & LF &
            "    inner: { deep: 1 }" & LF &
            "    braced { x: 2 }" & LF &
            "}" & LF);
        run("lists",
            "commas:   [one, two, three]" & LF &
            "newlines: [" & LF &
            "    1" & LF &
            "    2" & LF &
            "]" & LF &
            "objects:  [ { a: 1 }, { a: 2 } ]" & LF &
            "empty:    []" & LF);
        run("1000 nested objects and lists, 1000 brackets",
            "given {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "given {" & LF &
            "l: [" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "[" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "]" & LF &
            "}" & LF &
            "given {" & LF &
            "m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "{ m: [" & LF &
            "1" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "] }" & LF &
            "]" & LF &
            "}" & LF &
            "e: !{ ((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((1)))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))) }" & LF &
            "f: !{ ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------1 }" & LF);
        run("a fault 1000 levels deep: one fault, the rest read",
            "given {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "o {" & LF &
            "x: yes" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "}" & LF &
            "after: 1" & LF);
        run("a byte order mark before the text",
            character'val(239) & character'val(187) & character'val(191) & "bom: 1" & LF);
    end procedure;

    procedure run_oneline is
        variable document : HwuconNodeAccess;
        variable faults   : HwuconFaultVectorAccess;
    begin
        run("two entries, one line, no comma",
            "caps { timeout_sec: 30, network: false }" & LF);
        run("a quoted value with blanks, beside a following key",
            "a { build: " & Q & "make %.exe" & Q & ", timeout_sec: 5 }" & LF);
        run("three entries, one line",
            "x { a: 1, b: " & Q & "two" & Q & ", c: { d: 3 } }" & LF);
    end procedure;

    procedure run_comments is
        variable document : HwuconNodeAccess;
        variable faults   : HwuconFaultVectorAccess;
    begin
        run("comments",
            "# whole line" & LF &
            "a: 1   # trailing" & LF &
            "// slashes too" & LF &
            "b: 2   // trailing slashes" & LF &
            "c: bare value # comment cut" & LF);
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

    procedure run_faults is
        variable document : HwuconNodeAccess;
        variable faults   : HwuconFaultVectorAccess;
    begin
        run("faults accumulate",
            "a: 1" & LF &
            "a: 2" & LF &
            "b: " & Q & "unterminated" & LF &
            "}" & LF &
            "c {" & LF &
            "    d: 3" & LF);
        run("a fault inside an object on one line: one fault each",
            "a { c++: 1 }" & LF &
            "b { c = 1 }" & LF &
            "d { e: 1 f: 2 }" & LF &
            "g { h: ${x} }" & LF &
            "i { j { k: 1 x } }" & LF &
            "l: [1, ${y}, 2]" & LF &
            "m: 1 }" & LF &
            "n: 2" & LF);
        run("one mistake, one fault: an unquoted string is one",
            "a: xx 1" & LF &
            "b: [1 zz, 2]" & LF &
            "c: [k: 1]" & LF &
            "d: =1" & LF &
            "e:" & character'val(12) & "1" & LF &
            "f: [1," & character'val(12) & " 2]" & LF &
            "g: yes please" & LF &
            "h: 99999999999999999999 x" & LF &
            "i: [xx yy, 2]" & LF &
            "j: 3" & LF);
    end procedure;

    procedure run_unclosed is
        variable document : HwuconNodeAccess;
        variable faults   : HwuconFaultVectorAccess;
    begin
        run("a list closed by the object's brace",
            Q & "@hwut" & Q & " { title: " & Q & "B" & Q & ", choices: [ }" & LF &
            "after: 1" & LF);
        run("a stray character in a list",
            "a: [1, ; 2]" & LF);
    end procedure;

    procedure run_positions is
        constant text : string := "hwut {" & LF & "    title: " & Q & "T" & Q & LF & "}";
    begin
        run("plain: as its own file", text);
        run("offset: same text, region begins at line 40, 3 columns stripped", text, 39, 3);
    end procedure;

    -- -------------------------------------------------------------------- fuzz
    constant FUZZ_SEED_0 : string :=
        Q & "@hwut" & Q & " {" & LF &
        "    title:    " & Q & "T" & Q & LF &
        "    choices:  [" & Q & "a" & Q & ", " & Q & "b" & Q & "]" & LF &
        "    tolerance { eq_pattern: [" & Q & "x.*" & Q & "] }" & LF &
        "    n:        -1.5e3" & LF &
        "    f:        true" & LF &
        "}" & LF;
    constant FUZZ_SEED_1 : string :=
        "hwut {" & LF &
        "    target     { clean: " & Q & "./c.sh" & Q & " }" & LF &
        "    dependency { " & Q & "a.py" & Q & ": [" & Q & "b.py one" & Q & "] }" & LF &
        "    ignore:     [" & Q & "x" & Q & "]   // comment" & LF &
        "    # comment" & LF &
        "}" & LF;
    constant FUZZ_INPUT_N  : positive := 3000;
    constant FUZZ_BOUND_US : positive := 500000;        -- one parse takes well under a millisecond

    function normal(text : string) return string is
        -- RETURN: string, 'text' indexed from 1.
        constant result : string(1 to text'length) := text;
    begin return result; end function;

    procedure mutated(variable stream : inout DeterministicStream; original : string; variable text : inout line) is
        -- RETURN: nothing; 'text' is 'original' edited by one to four random
        --         insertions, deletions and duplications of a short stretch.
        --  WHAT A TYPO IS MADE OF: the characters HWUCON gives meaning to, a
        --  few that it refuses by name, and some ordinary ones.
        variable alphabet : line_vector(0 to 25) := (
            new string'("{"), new string'("}"), new string'("["), new string'("]"), new string'(Q),
            new string'(","), new string'("="), new string'(":"), new string'("#"), new string'("/"),
            new string'("\"), new string'("$"), new string'(" "), new string'("" & LF), new string'("" & HT),
            new string'("-"), new string'("+"), new string'("."), new string'("e"), new string'("E"),
            new string'("0"), new string'("a"), new string'(Q & Q & Q), new string'("${"), new string'("//"),
            new string'("+="));
        variable n, i, j, edit_n : natural;
        variable piece           : line;
        variable next_text       : line;
    begin
        text   := new string'(normal(original));
        edit_n := stream.next_int(1, 4);
        for edit in 1 to edit_n loop
            n := text'length;
            i := stream.next_int(0, n);
            case stream.next_int(0, 2) is
                when 0 =>
                    piece := new string'(alphabet(stream.select_index(alphabet'length)).all);
                when 1 =>
                    if i < n then
                        next_text := new string'(normal(text(1 to i) & text(i + 2 to n)));
                        deallocate(text); text := next_text;
                    end if;
                    next;
                when others =>
                    j     := stream.next_int(0, n);
                    piece := new string'(text(j + 1 to minimum(j + 5, n)));
            end case;
            next_text := new string'(normal(text(1 to i) & piece.all & text(i + 1 to n)));
            deallocate(text); deallocate(piece);
            text := next_text;
        end loop;
        for k in alphabet'range loop deallocate(alphabet(k)); end loop;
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

    procedure run_template is
        variable document : HwuconNodeAccess;
        variable faults   : HwuconFaultVectorAccess;
    begin
        run("names filled in, from the enclosing object outwards",
            "root: " & Q & "/opt/gateway" & Q & LF &
            "caps {" & LF &
            "    log:  $" & Q & "{root}/log" & Q & LF &
            "    deep: $" & Q & "{log}/deep" & Q & LF &
            "}" & LF &
            "plain: " & Q & "{root} stays as written" & Q & LF &
            "brace: $" & Q & "{{root}} and }}" & Q & LF &
            "esc:   $" & Q & "\t{root}\n" & Q & LF &
            "list:  [$" & Q & "{root}/a" & Q & ", " & Q & "{root}" & Q & "]" & LF);
        run("several lines: laid out first, then filled in",
            "two: " & Q & "x\ny" & Q & LF &
            "doc: $" & Q & Q & Q & LF &
            "    head {two}" & LF &
            "      tail {{ok}}" & LF &
            "    " & Q & Q & Q & LF);
        run("faults: each at its place",
            "port: 8080" & LF &
            "a: $" & Q & "{a}" & Q & LF &
            "b: $" & Q & "{nowhere}" & Q & LF &
            "c: $" & Q & "port {port}" & Q & LF &
            "d: $" & Q & "lone } brace" & Q & LF &
            "e: $" & Q & "{ root }" & Q & LF &
            "f: $" & Q & "{open" & Q & LF &
            "g: $" & Q & "{}" & Q & LF &
            "h: $" & Q & "{-}" & Q & LF &
            "$" & Q & "k" & Q & ": 1" & LF &
            "later: " & Q & "L" & Q & LF &
            "i: $" & Q & "{caps}" & Q & LF &
            "caps { x: 1 }" & LF &
            "j: $" & Q & "{caps}" & Q & LF);
    end procedure;

    procedure run_derived is
        variable document : HwuconNodeAccess;
        variable faults   : HwuconFaultVectorAccess;
    begin
        run("computed from keys above",
            "vga_base:  0x4000_1000" & LF &
            "adr_hsync: !{ {vga_base} + 0x10 }" & LF &
            "adr_vsync: !{ {vga_base} + 0x14 }" & LF &
            "stride:    !{ {vga_base} + 4 * (2 + 1) }" & LF &
            "seconds:   !{ 5 * 60 * 60 }" & LF &
            "negative:  !{ -(1 + 2) * - 0rIII }" & LF &
            "pattern:   !{ 0xFFFF_FFFF_FFFF_FFFF + 2 }" & LF &
            "list:      [!{ 1 + 1 }, !{ {adr_vsync} - {adr_hsync} }]" & LF);
        run("over several lines: a line end is a blank",
            "base: 0x4000_0000" & LF &
            "adr:  !{" & LF &
            "          {base}" & LF &
            "        + 4 * ( 2" & LF &
            "              + 1 ) }" & LF &
            "next: !{ {" & Q & "adr" & Q & "} + 1 }, last: 1" & LF);
        run("the ends of 64-bit signed: reached, and left",
            "max:  9223372036854775807" & LF &
            "a: !{ {max} }" & LF &
            "b: !{ {max} + 1 }" & LF &
            "c: !{ - {max} - 1 }" & LF &
            "d: !{ - {max} - 2 }" & LF &
            "e: !{ {max} * 2 }" & LF &
            "f: !{ - 0x8000_0000_0000_0000 }" & LF);
        run("faults: each at its place",
            "text: " & Q & "x" & Q & LF &
            "flag: true" & LF &
            "a: !{ 10 / 2 }" & LF &
            "b: !{ 1.5 + 1 }" & LF &
            "c: !{ {text} + 1 }" & LF &
            "d: !{ {flag} + 1 }" & LF &
            "e: !{ {nowhere} }" & LF &
            "f: !{}" & LF &
            "g: !{ 1 + }" & LF &
            "h: !{ (1 + 2 }" & LF &
            "i: !{ 1 2 }" & LF &
            "j: !{ 0x }" & LF &
            "k: !" & Q & "1 + 1" & Q & LF &
            "l: !{ 1 + 1" & LF &
            "l: 1" & LF);
    end procedure;

    procedure run_fuzz is
        variable stream      : DeterministicStream;
        variable text        : line;
        variable first_hang  : line;
        variable document    : HwuconNodeAccess;
        variable faults      : HwuconFaultVectorAccess;
        variable clean, with_faults, hang, exception : natural := 0;
    begin
        stream.init(4711);
        for k in 1 to FUZZ_INPUT_N loop
            if stream.select_index(2) = 0 then mutated(stream, FUZZ_SEED_0, text);
            else                               mutated(stream, FUZZ_SEED_1, text);
            end if;
            parse(text.all & LF, "f.hocon", document, faults, bound_us => FUZZ_BOUND_US);
            if document = null then                     -- the tree of a hung parse is lost
                hang := hang + 1;
                if first_hang = null then first_hang := new string'(text.all); end if;
            elsif faults'length > 0 then with_faults := with_faults + 1;
            else                         clean       := clean + 1;
            end if;
            free(document); free(faults); deallocate(text);
        end loop;
        banner(integer'image(FUZZ_INPUT_N) & " mutated headers");
        print("    " & ljust("clean", 12)       & " " & integer'image(clean));
        print("    " & ljust("with faults", 12) & " " & integer'image(with_faults));
        print("    " & ljust("hang", 12)        & " " & integer'image(hang));
        print("    " & ljust("exception", 12)   & " " & integer'image(exception));   -- VHDL raises nothing: always 0
        if first_hang /= null then print("FIRST HANG:" & LF & first_hang.all); end if;
    end procedure;
    procedure run_ownkeys is
        variable document : HwuconNodeAccess;
        variable faults   : HwuconFaultVectorAccess;
    begin
        run("named below; no entry of the object",
            "given {" & LF &
            "    root: " & Q & "/opt/rig" & Q & LF &
            "    base: 0x4000_0000" & LF &
            "    log:  $" & Q & "{root}/log" & Q & LF &
            "}" & LF &
            "title: $" & Q & "{root} probe" & Q & LF &
            "hsync: !{ {base} + 0x10 }" & LF &
            "caps { deep: $" & Q & "{log}/deep" & Q & " }" & LF);
        run("an entry of the object stands before its given key",
            "given { x: " & Q & "given" & Q & " }" & LF &
            "x: " & Q & "entry" & Q & LF &
            "y: $" & Q & "{x}" & Q & LF);
        run("seen from inside the object only; stated above only",
            "a: $" & Q & "{later}" & Q & LF &
            "given { later: " & Q & "now" & Q & " }" & LF &
            "inner { given { own: " & Q & "mine" & Q & " } }" & LF &
            "b: $" & Q & "{own}" & Q & LF);
        run("no braces: a fault; a second block describes further keys",
            "given: 5" & LF &
            "given { a: " & Q & "1" & Q & " }" & LF &
            "given { b: " & Q & "2" & Q & " }" & LF &
            "c: $" & Q & "{a}" & Q & LF &
            "d: $" & Q & "{b}" & Q & LF);
    end procedure;

    procedure run_named is
        variable document : HwuconNodeAccess;
        variable faults   : HwuconFaultVectorAccess;
    begin
        run("in quotes: template, text of several lines, expression",
            Q & "shop.sh report" & Q & ": " & Q & "red" & Q & LF &
            Q & "base addr" & Q & ": 0x20" & LF &
            "base: 0x10" & LF &
            "a: $" & Q & "{" & Q & "shop.sh report" & Q & "} failed" & Q & LF &
            "b: !{ {" & Q & "base addr" & Q & "} + {base} }" & LF &
            "c: $" & Q & Q & Q & LF &
            "    {" & Q & "shop.sh report" & Q & "} twice" & LF &
            "    " & Q & Q & Q & LF);
        run("a key is its text however written; an escape in the name",
            "root: " & Q & "/opt" & Q & LF &
            Q & "say \" & Q & "hi\" & Q & Q & ": " & Q & "hello" & Q & LF &
            "a: $" & Q & "{" & Q & "root" & Q & "}/x" & Q & LF &
            "b: $" & Q & "{" & Q & "say \" & Q & "hi\" & Q & Q & "} there" & Q & LF);
        run("by path",
            "caps.log: " & Q & "/var" & Q & LF &
            "caps.deep.n: 3" & LF &
            Q & "caps.log" & Q & ": " & Q & "one key" & Q & LF &
            "a: $" & Q & "{caps.log}/x" & Q & LF &
            "b: !{ {caps.deep.n} * 2 }" & LF &
            "c: $" & Q & "{" & Q & "caps.log" & Q & "}" & Q & LF);
        run("faults",
            "k: " & Q & "v" & Q & LF &
            "n: 3" & LF &
            "a: $" & Q & "{" & Q & "nope" & Q & "}" & Q & LF &
            "b: $" & Q & "{" & Q & "n" & Q & "}" & Q & LF &
            "c: $" & Q & "{" & Q & "k" & Q & " }" & Q & LF &
            "d: $" & Q & "{" & Q & Q & "}" & Q & LF &
            "e: $" & Q & "{" & Q & "a\qb" & Q & "}" & Q & LF &
            "f: $" & Q & "{k.x}" & Q & LF &
            "g: $" & Q & "{k..x}" & Q & LF &
            "h: !{ {" & Q & "k" & Q & "} + 1 }" & LF &
            "i: $" & Q & "{" & Q & "k}" & Q & LF &
            "j: !{ {" & Q & "k} + 1 }" & LF);
    end procedure;

    procedure run_blanks is
    begin
        run("a no-break space, in a key and in a value",
            "k" & character'val(194) & character'val(160) & ": 1" & LF &
            "k" & character'val(194) & character'val(160) & "2: 2" & LF &
            character'val(194) & character'val(160) & "k3: 3" & LF &
            "caps" & character'val(194) & character'val(160) & "{" & LF &
            "    log: 1" & LF &
            "}" & LF &
            "v1:" & character'val(194) & character'val(160) & "1" & LF &
            "v2: 2" & character'val(194) & character'val(160) & LF &
            "v3: tr" & character'val(194) & character'val(160) & "ue" & LF &
            "v4: [1," & character'val(194) & character'val(160) & "2 ]" & LF &
            "ok: 3" & LF);
        run("the first and the last character of every range of the list",
            "k1" & character'val(1) & ": 1" & LF &
            "k2" & character'val(8) & ": 1" & LF &
            "k3" & character'val(11) & ": 1" & LF &
            "k4" & character'val(12) & ": 1" & LF &
            "k5" & character'val(14) & ": 1" & LF &
            "k6" & character'val(28) & ": 1" & LF &
            "k7" & character'val(31) & ": 1" & LF &
            "k8" & character'val(127) & ": 1" & LF &
            "k9" & character'val(194) & character'val(159) & ": 1" & LF &
            "k10" & character'val(194) & character'val(173) & ": 1" & LF &
            "k11" & character'val(216) & character'val(156) & ": 1" & LF &
            "k12" & character'val(225) & character'val(154) & character'val(128) & ": 1" & LF &
            "k13" & character'val(226) & character'val(128) & character'val(128) & ": 1" & LF &
            "k14" & character'val(226) & character'val(128) & character'val(139) & ": 1" & LF &
            "k15" & character'val(226) & character'val(128) & character'val(142) & ": 1" & LF &
            "k16" & character'val(226) & character'val(128) & character'val(143) & ": 1" & LF &
            "k17" & character'val(226) & character'val(128) & character'val(168) & ": 1" & LF &
            "k18" & character'val(226) & character'val(128) & character'val(175) & ": 1" & LF &
            "k19" & character'val(226) & character'val(129) & character'val(159) & ": 1" & LF &
            "k20" & character'val(226) & character'val(129) & character'val(160) & ": 1" & LF &
            "k21" & character'val(226) & character'val(129) & character'val(166) & ": 1" & LF &
            "k22" & character'val(226) & character'val(129) & character'val(169) & ": 1" & LF &
            "k23" & character'val(227) & character'val(128) & character'val(128) & ": 1" & LF &
            "k24" & character'val(239) & character'val(187) & character'val(191) & ": 1" & LF &
            "ok: 3" & LF);
        run("their neighbours: a blank, and letters of a key",
            "k1" & character'val(9) & ": 1" & LF &
            "k2" & character'val(194) & character'val(161) & ": 1" & LF &
            "k3" & character'val(194) & character'val(172) & ": 1" & LF &
            "k4" & character'val(194) & character'val(174) & ": 1" & LF &
            "k5" & character'val(226) & character'val(128) & character'val(140) & ": 1" & LF &
            "k6" & character'val(226) & character'val(128) & character'val(141) & ": 1" & LF &
            "k7" & character'val(226) & character'val(128) & character'val(144) & ": 1" & LF &
            "k8" & character'val(226) & character'val(128) & character'val(167) & ": 1" & LF &
            "k9" & character'val(226) & character'val(128) & character'val(176) & ": 1" & LF &
            "k10" & character'val(226) & character'val(129) & character'val(158) & ": 1" & LF &
            "k11" & character'val(227) & character'val(128) & character'val(129) & ": 1" & LF);
        run("no line end but LF, CR LF and CR",
            "a: 1" & character'val(11) & LF &
            "b: 1" & character'val(12) & LF &
            "c: 1" & character'val(194) & character'val(133) & LF &
            "d: 1" & character'val(226) & character'val(128) & character'val(168) & LF &
            "e: 1" & character'val(226) & character'val(128) & character'val(169) & LF &
            "f: 1" & LF &
            "g: x" & LF);
        run("quotes and comments keep it",
            "# a" & character'val(194) & character'val(160) & "comment" & LF &
            Q & "k" & character'val(194) & character'val(160) & Q & ": 1    #" & character'val(194) &
              character'val(160) & "and one behind a value" & LF &
            "given { " & Q & "n" & character'val(194) & character'val(160) & Q & ": " & Q & "v" & Q & ", s: " & Q &
              "in" & character'val(194) & character'val(160) & "side" & Q & " }" & LF &
            "t: $" & Q & "{" & Q & "n" & character'val(194) & character'val(160) & Q & "}" & Q & "    //" &
              character'val(194) & character'val(160) & "and another" & LF);
        run("a name in braces is written as a key is",
            "given { n: 1, s: " & Q & "x" & Q & ", l: [1] }" & LF &
            "a: !{ {n" & character'val(194) & character'val(160) & "} + 1 }" & LF &
            "b: !{ 1 +" & character'val(194) & character'val(160) & "1 }" & LF &
            "c: $" & Q & "y{" & character'val(194) & character'val(160) & "s}" & Q & LF &
            "d: ~[ {l" & character'val(194) & character'val(160) & "} ]" & LF &
            "ok: 3" & LF);
        run("variants",
            "variants" & character'val(194) & character'val(160) & "[ @OS [ LINUX," & character'val(194) &
              character'val(160) & "BSD ] ]" & LF &
            "a: 1" & LF &
            "@" & character'val(194) & character'val(160) & "OS.LINUX { a: 2 }" & LF &
            "@OS.BSD" & character'val(194) & character'val(160) & ": @OS.LINUX { a: 3 }" & LF);
        run("a column counts characters, not bytes",
            Q & character'val(195) & character'val(188) & " " & character'val(226) & character'val(130) &
              character'val(172) & " " & character'val(240) & character'val(159) & character'val(152) &
              character'val(128) & Q & ": 1, z: 1" & LF &
            "b { " & Q & character'val(195) & character'val(188) & " " & character'val(226) & character'val(130) &
              character'val(172) & " " & character'val(240) & character'val(159) & character'val(152) &
              character'val(128) & Q & ": 1 } c" & LF &
            "d: $" & Q & character'val(195) & character'val(188) & " " & character'val(226) & character'val(130) &
              character'val(172) & " " & character'val(240) & character'val(159) & character'val(152) &
              character'val(128) & " {nowhere}" & Q & LF &
            "e: !{ {" & Q & character'val(195) & character'val(188) & " " & character'val(226) &
              character'val(130) & character'val(172) & " " & character'val(240) & character'val(159) &
              character'val(152) & character'val(128) & Q & "} }" & LF &
            "f: [{ " & Q & character'val(195) & character'val(188) & " " & character'val(226) & character'val(130) &
              character'val(172) & " " & character'val(240) & character'val(159) & character'val(152) &
              character'val(128) & Q & ": 1 }, x]" & LF &
            "k" & character'val(195) & character'val(188) & " " & character'val(226) & character'val(130) &
              character'val(172) & " " & character'val(240) & character'val(159) & character'val(152) &
              character'val(128) & character'val(194) & character'val(160) & ": 1" & LF);
    end procedure;

    procedure run_binding is
        variable document : HwuconNodeAccess;
        variable faults   : HwuconFaultVectorAccess;
    begin
        run("':' binds, a brace binds; '=' and '+=' are refused",
            "a: 1" & LF &
            "b = 2" & LF &
            "c { x: 1 }" & LF &
            "d: { y: 2 }" & LF &
            "f += 1" & LF);
        run("',' and the line's end separate, a blank never does",
            "a: 1, b: 2" & LF &
            "c: 3  d: 4" & LF &
            "e { x: 1 } f: 2" & LF &
            "l: [1, 2" & LF &
            "    3]" & LF &
            "m: [1 2]" & LF &
            "n: true # comment" & LF &
            "o: 1 // comment" & LF);
        run("the retired words, a binder without value",
            "a: yes" & LF &
            "b: no" & LF &
            "c: nil" & LF &
            "d: none" & LF &
            "e: nihil" & LF &
            "f: null" & LF &
            "g: [null, true, false]" & LF &
            "h:" & LF &
            "i: # comment" & LF &
            "j { k: }" & LF);
        run("a bare key: blanks inside belong to it; '+' wants quotes",
            "a b c: " & Q & "abc" & Q & LF &
            "objective-c: 1" & LF &
            "c++: 2" & LF &
            Q & "c++" & Q & ": 3" & LF &
            "k: $" & Q & "{a b c}!" & Q & LF);
    end procedure;

    procedure run_paths is
        variable document : HwuconNodeAccess;
        variable faults   : HwuconFaultVectorAccess;
    begin
        run("a dot parts a path; a key in quotes is one key",
            "caps.timeout_sec: 30" & LF &
            "caps.log: " & Q & "/var" & Q & LF &
            Q & "delivery.json" & Q & ": 1" & LF &
            "a.b.c: true" & LF);
        run("further members: by a path, by a second brace, mixed",
            "caps { deep.x: 1 }" & LF &
            "caps.deep.y: 2" & LF &
            "caps { log: " & Q & "/var" & Q & " }" & LF &
            "caps { deep { z: 3 } }" & LF);
        run("a member stands once",
            "a: 12" & LF &
            "a: 13" & LF &
            "b.x: 1" & LF &
            "b.x: 2" & LF &
            "b { x: 3 }" & LF &
            "b: 4" & LF);
        run("what stands above is seen from a later brace of the object",
            "a { q: " & Q & "Q" & Q & " }" & LF &
            "a { y: $" & Q & "{q}" & Q & " }" & LF &
            "b.r: " & Q & "R" & Q & LF &
            "b.s: $" & Q & "{r}" & Q & LF);
        run("given: a second block and a path describe further keys",
            "given { r: " & Q & "R" & Q & " }" & LF &
            "given { s: " & Q & "S" & Q & " }" & LF &
            "given.t: " & Q & "T" & Q & LF &
            "u: $" & Q & "{r}{s}{t}" & Q & LF);
        run("faults: no object there, a name missing, three quotes, empty",
            "a: 12" & LF &
            "a.z: 1" & LF &
            "c..d: 1" & LF &
            ".e: 1" & LF &
            "f.: 1" & LF &
            Q & Q & Q & "k" & Q & Q & Q & ": 1" & LF &
            Q & Q & ": 2" & LF &
            "ok: 3" & LF);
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

    constant RELATION_TEXT : string :=
        "variants [ @OS [ WINDOWS, LINUX, BSD, MACOS ] ]" & LF &
        "base:  [""-Wall""]" & LF &
        "extra: [""-g"", ""-O0""]" & LF &
        "all:   ~[ {base}, ""-O2"", {extra} ]" & LF &
        "none:  ~[]" & LF &
        "tool {" & LF &
        "    flags: ~[ {base}, ""-c"" ]" & LF &
        "    exe:   ""hwut""" & LF &
        "    @OS.WINDOWS { flags: ~[ {flags}, ""/utf-8"" ], exe: $""{exe}.exe"" }" & LF &
        "    license: ""free""" & LF &
        "    shell:   ""sh""" & LF &
        "    retries: 1" & LF &
        "    port:    !{ {retries} * 2 }" & LF &
        "    @OS.BSD   { shell: ""csh"", retries: 3, port: !{ {port} + 1 } }" & LF &
        "    @OS.LINUX : @OS.BSD { }" & LF &
        "    @OS.MACOS : @OS.LINUX { license: ""commercial"" }" & LF &
        "}" & LF &
        "env { PATH: ""/bin"" }" & LF &
        "@OS.WINDOWS { env { PATH: $""{PATH};C:/rig"" } }" & LF;

    constant RELATION_FAULT_TEXT : string :=
        "variants [ @OS [ WINDOWS, LINUX, BSD, MACOS, SOLARIS ], @CPU [ ARM ] ]" & LF &
        "n: 3" & LF &
        "a: ~[ {n} ]" & LF &
        "b: ~[ {nowhere} ]" & LF &
        "c: ~[ ""x"" ""y"" ]" & LF &
        "d: ~[ {d} ]" & LF &
        "t { k: 1" & LF &
        "    @OS.LINUX : @OS.BSD { k: 2 }" & LF &
        "    @OS.BSD { k: 3 }" & LF &
        "    @OS.WINDOWS : @CPU.ARM { k: 4 }" & LF &
        "    @OS.MACOS : { k: 5 }" & LF &
        "    @OS.SOLARIS { k: $""{k}"", j: $""{j}"" }" & LF &
        "    j: ""late"" }" & LF;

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
        variable triggered, error : line;
        variable table            : HwuconTable;
    begin
        banner("handed in: " & written(variant_set, ""));
        parse_for(VARIANT_FAULT_TEXT & LF, "f.hocon", variant_set, NO_TABLES, document, faults, triggered, table, error);
        if document /= null then print("read"); else print("ValueError: " & error.all); end if;
        free(document); free(faults); free_table(table); deallocate(triggered); deallocate(error);
    end procedure;

    procedure run_variant_faults is
        variable document         : HwuconNodeAccess;
        variable faults           : HwuconFaultVectorAccess;
        variable triggered, error : line;
        variable table            : HwuconTable;
    begin
        run_for("faults, read for ", VARIANT_FAULT_TEXT, "");
        run_for("faults, read for ", VARIANT_FAULT_TEXT, "OS.LINUX");
        run("faults of a declaration", DECLARATION_FAULT_TEXT);
        run_refused("OS.LINUX,OS.WINDOWS");
        run_refused("OS.WINDOWS.12");
        run_refused("WINDOWS");
        banner("a text that declares nothing, read for OS.WINDOWS");
        parse_for("a: 1" & LF & LF, "f.hocon", "OS.WINDOWS", NO_TABLES, document, faults, triggered, table, error);
        show(document);
        print("faults: " & integer'image(faults'length) & "; triggered: " & written(triggered.all, "none"));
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

    procedure run_relations is
    begin
        run_for("read for ", RELATION_TEXT, "");
        run_for("read for ", RELATION_TEXT, "OS.WINDOWS");
        run_for("read for ", RELATION_TEXT, "OS.BSD");
        run_for("read for ", RELATION_TEXT, "OS.LINUX");
        run_for("read for ", RELATION_TEXT, "OS.MACOS");
    end procedure;

    procedure run_relation_faults is
    begin
        run_for("faults, read for ", RELATION_FAULT_TEXT, "");
        run_for("faults, read for ", RELATION_FAULT_TEXT, "OS.LINUX");
        run_for("faults, read for ", RELATION_FAULT_TEXT, "OS.WINDOWS");
        run_for("faults, read for ", RELATION_FAULT_TEXT, "OS.SOLARIS");
    end procedure;


begin
    main : process
        variable runner : HwutRunner;
    begin
        runner.init(HWUT_ARGC, HWUT_ARGV1, "HWUCON parser: annotated tree;");
        runner.add("scalars"); runner.add("numbers"); runner.add("quoting"); runner.add("structure");
        runner.add("oneline"); runner.add("comments"); runner.add("refused"); runner.add("triple");
        runner.add("unclosed"); runner.add("fuzz"); runner.add("faults"); runner.add("positions");
        runner.add("range"); runner.add("escapes"); runner.add("operators"); runner.add("template");
        runner.add("derived"); runner.add("own-keys"); runner.add("named"); runner.add("binding"); runner.add("blanks"); runner.add("paths");
        runner.add("variants"); runner.add("variant-faults"); runner.add("symbol-tables");
        runner.add("relations"); runner.add("relation-faults");
        while runner.dispatch loop
            if    runner.choice = "scalars"   then run_scalars;
            elsif runner.choice = "numbers"   then run_numbers;
            elsif runner.choice = "quoting"   then run_quoting;
            elsif runner.choice = "structure" then run_structure;
            elsif runner.choice = "oneline"   then run_oneline;
            elsif runner.choice = "comments"  then run_comments;
            elsif runner.choice = "refused"   then run_refused;
            elsif runner.choice = "triple"    then run_triple;
            elsif runner.choice = "unclosed"  then run_unclosed;
            elsif runner.choice = "fuzz"      then run_fuzz;
            elsif runner.choice = "faults"    then run_faults;
            elsif runner.choice = "positions" then run_positions;
            elsif runner.choice = "range"     then run_range;
            elsif runner.choice = "escapes"   then run_escapes;
            elsif runner.choice = "operators" then run_operators;
            elsif runner.choice = "template"  then run_template;
            elsif runner.choice = "derived"   then run_derived;
            elsif runner.choice = "own-keys"  then run_ownkeys;
            elsif runner.choice = "named"     then run_named;
            elsif runner.choice = "binding"   then run_binding;
            elsif runner.choice = "blanks"    then run_blanks;
            elsif runner.choice = "paths"     then run_paths;
            elsif runner.choice = "variants"        then run_variants;
            elsif runner.choice = "variant-faults"  then run_variant_faults;
            elsif runner.choice = "symbol-tables"   then run_symbol_tables;
            elsif runner.choice = "relations"       then run_relations;
            elsif runner.choice = "relation-faults" then run_relation_faults;
            end if;
            runner.choice_done;
        end loop;
        wait;
    end process;
end architecture;
