-- @hwut {
--     title:      "HWUCON parser: structure"
--     tools:      ["dev.ghdl", "dev.sh"]
--     build      { framework: "make", target: "%.exe" }
--     execute:    "$( %{call.sh} ./%.exe )"
--     choices {
--         comments  { requirements: ["test_writing_support.vhdl.hwucon_structure"] }
--         named     { requirements: ["test_writing_support.vhdl.hwucon_structure"] }
--         binding   { requirements: ["test_writing_support.vhdl.hwucon_structure"] }
--         blanks    { requirements: ["test_writing_support.vhdl.hwucon_structure"] }
--         paths     { requirements: ["test_writing_support.vhdl.hwucon_structure"] }
--         oneline   { requirements: ["test_writing_support.vhdl.hwucon_structure"] }
--         structure { requirements: ["test_writing_support.vhdl.hwucon_structure"] }
--     }
--     interactive: true
-- }
--
-- SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
-- _____________________________________________________________________________
--
-- PURPOSE: The VHDL port of 'python/TEST/test-structure.py', choice for
--          choice, held against its GOOD files by '.link'. A value prints as
--          Python's '%r (type)' prints it.
-- _____________________________________________________________________________
use std.textio.all;
use work.hwut_runner.all;
use work.hwut_pytext.all;
use work.hwucon.all;
use work.deterministic_random.all;

entity test_structure is
    generic (HWUT_ARGC : natural := 0; HWUT_ARGV1 : string := "");
end entity;

architecture test of test_structure is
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

    function repeated(text : string; n : natural) return string is
        -- RETURN: 'text', 'n' times. The deep texts are MADE, not written out: a
        --         '&' over 1000 lines cost GHDL 4.1 half a gigabyte (2026-12-22).
        variable result : string(1 to n * text'length);
    begin
        for i in 0 to n - 1 loop
            result(i * text'length + 1 to (i + 1) * text'length) := text;
        end loop;
        return result;
    end function;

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
            repeated("o {" & LF, 1000) &
            repeated("}" & LF, 1001) &
            "given {" & LF &
            "l: [" & LF &
            repeated("[" & LF, 999) &
            repeated("]" & LF, 1000) &
            "}" & LF &
            "given {" & LF &
            "m: [" & LF &
            repeated("{ m: [" & LF, 1000) &
            "1" & LF &
            repeated("] }" & LF, 1000) &
            "]" & LF &
            "}" & LF &
            "e: !{ " & repeated("(", 1000) & "1" & repeated(")", 1000) & " }" & LF &
            "f: !{ " & repeated("-", 1000) & "1 }" & LF);
        run("a fault 1000 levels deep: one fault, the rest read",
            "given {" & LF &
            repeated("o {" & LF, 1000) &
            "x: yes" & LF &
            repeated("}" & LF, 1001) &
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
              character'val(128) & Q & ": 1 }, " & Q & character'val(195) & character'val(188) & " " &
              character'val(226) & character'val(130) & character'val(172) & " " & character'val(240) &
              character'val(159) & character'val(152) & character'val(128) & Q & ", x]" & LF &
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
        runner.init(HWUT_ARGC, HWUT_ARGV1, "HWUCON parser: structure;");
        runner.add("structure");
        runner.add("oneline"); runner.add("comments");
        runner.add("named"); runner.add("binding"); runner.add("blanks"); runner.add("paths");
        while runner.dispatch loop
            if    runner.choice = "structure" then run_structure;
            elsif runner.choice = "oneline"   then run_oneline;
            elsif runner.choice = "comments"  then run_comments;
            elsif runner.choice = "named"     then run_named;
            elsif runner.choice = "binding"   then run_binding;
            elsif runner.choice = "blanks"    then run_blanks;
            elsif runner.choice = "paths"     then run_paths;
            end if;
            runner.choice_done;
        end loop;
        wait;
    end process;
end architecture;
