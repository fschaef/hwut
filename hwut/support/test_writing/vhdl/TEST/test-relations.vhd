-- @hwut {
--     title:      "HWUCON parser: relations"
--     tools:      ["dev.ghdl", "dev.sh"]
--     build      { framework: "make", target: "%.exe" }
--     execute:    "$( %{call.sh} ./%.exe )"
--     choices {
--         own-keys  { requirements: ["test_writing_support.vhdl.hwucon_relations"] }
--         derived   { requirements: ["test_writing_support.vhdl.hwucon_relations"] }
--         template  { requirements: ["test_writing_support.vhdl.hwucon_relations"] }
--         relations         { requirements: ["test_writing_support.vhdl.hwucon_relations"] }
--         relation-faults   { requirements: ["test_writing_support.vhdl.hwucon_relations"] }
--     }
--     interactive: true
-- }
--
-- SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
-- _____________________________________________________________________________
--
-- PURPOSE: The VHDL port of 'python/TEST/test-relations.py', choice for
--          choice, held against its GOOD files by '.link'. A value prints as
--          Python's '%r (type)' prints it.
-- _____________________________________________________________________________
use std.textio.all;
use work.hwut_runner.all;
use work.hwut_pytext.all;
use work.hwucon.all;
use work.deterministic_random.all;

entity test_relations is
    generic (HWUT_ARGC : natural := 0; HWUT_ARGV1 : string := "");
end entity;

architecture test of test_relations is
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
        runner.init(HWUT_ARGC, HWUT_ARGV1, "HWUCON parser: relations;");
        runner.add("template");
        runner.add("derived"); runner.add("own-keys");
        runner.add("relations"); runner.add("relation-faults");
        while runner.dispatch loop
            if    runner.choice = "template"  then run_template;
            elsif runner.choice = "derived"   then run_derived;
            elsif runner.choice = "own-keys"  then run_ownkeys;
            elsif runner.choice = "relations"       then run_relations;
            elsif runner.choice = "relation-faults" then run_relation_faults;
            end if;
            runner.choice_done;
        end loop;
        wait;
    end process;
end architecture;
