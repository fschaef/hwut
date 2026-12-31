-- @hwut {
--     title:      "HWUCON parser: faults"
--     tools:      ["dev.ghdl"]
--     build      { framework: "make", target: "%.exe" }
--     execute:    "%( dev.sh ./%.exe )"
--     choices {
--         faults    { requirements: ["test_writing_support.vhdl_c_testbench.hwucon_faults"] }
--         fuzz      { requirements: ["test_writing_support.vhdl_c_testbench.hwucon_faults"] }
--         refused   { requirements: ["test_writing_support.vhdl_c_testbench.hwucon_faults"] }
--         room      { requirements: ["test_writing_support.vhdl_c_testbench.hwucon_faults"] }
--         unclosed  { requirements: ["test_writing_support.vhdl_c_testbench.hwucon_faults"] }
--     }
--     interactive: true
-- }
--
-- SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
-- _____________________________________________________________________________
--
-- PURPOSE: The VHDL port of 'python/TEST/test-faults.py', choice for
--          choice, held against its GOOD files by '.link'. A value prints as
--          Python's '%r (type)' prints it; the fuzz draws the same edits from
--          the same seed ('deterministic_random', VHDL's own). VHDL raises
--          nothing and has no timer to end a parse with: 'exception' and
--          'hang' are 0, and a parse that does not end is stopped by hwut's
--          limit on the page -- the parser holds no bound of its own.
-- _____________________________________________________________________________
use std.textio.all;
use work.hwut_runner.all;
use work.hwut_pytext.all;
use work.hwucon.all;
use work.deterministic_random.all;

entity test_faults is
    generic (HWUT_ARGC : natural := 0; HWUT_ARGV1 : string := "");
end entity;

architecture test of test_faults is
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

    procedure run_fuzz is
        variable stream      : DeterministicStream;
        variable text        : line;
        variable document    : HwuconNodeAccess;
        variable faults      : HwuconFaultVectorAccess;
        variable clean, with_faults : natural := 0;
    begin
        stream.init(4711);
        for k in 1 to FUZZ_INPUT_N loop
            if stream.select_index(2) = 0 then mutated(stream, FUZZ_SEED_0, text);
            else                               mutated(stream, FUZZ_SEED_1, text);
            end if;
            parse(text.all, "f.hocon", document, faults);
            if faults'length > 0 then with_faults := with_faults + 1;
            else                      clean       := clean + 1;
            end if;
            free(document); free(faults); deallocate(text);
        end loop;
        banner(integer'image(FUZZ_INPUT_N) & " mutated headers");
        print("    " & ljust("clean", 12)       & " " & integer'image(clean));
        print("    " & ljust("with faults", 12) & " " & integer'image(with_faults));
        print("    " & ljust("hang", 12)        & " " & integer'image(0));           -- see PURPOSE
        print("    " & ljust("exception", 12)   & " " & integer'image(0));           -- VHDL raises nothing
    end procedure;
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

    procedure run_room is
        -- RETURN: nothing; the room for faults is the caller's to give: with
        --         none given every fault is collected; with N the reading
        --         stops at the N-th, and there is no document.
        constant text : string := "a: 1" & LF & "b = 2" & LF & "c: yes" & LF & "d: [1, ${x}]" & LF & "e: 5" & LF;
        type RoomVector is array (0 to 4) of natural;
        constant room : RoomVector := (0, 1, 2, 3, 9);
        variable document : HwuconNodeAccess;
        variable faults   : HwuconFaultVectorAccess;
    begin
        for i in room'range loop
            if room(i) = 0 then banner("room for every fault");
            else                banner("room for " & integer'image(room(i)));
            end if;
            parse(text, "f.hocon", document, faults, room(i));
            for k in faults'range loop print("FAULT " & faults(k).text.all); end loop;
            print("entries: " & integer'image(document.entry'length));
            free(document); free(faults);
        end loop;
    end procedure;

begin
    main : process
        variable runner : HwutRunner;
    begin
        runner.init(HWUT_ARGC, HWUT_ARGV1, "HWUCON parser: faults;");
        runner.add("refused");
        runner.add("unclosed"); runner.add("fuzz"); runner.add("faults"); runner.add("room");
        while runner.dispatch loop
            if    runner.choice = "refused"   then run_refused;
            elsif runner.choice = "unclosed"  then run_unclosed;
            elsif runner.choice = "fuzz"      then run_fuzz;
            elsif runner.choice = "faults"    then run_faults;
            elsif runner.choice = "room"      then run_room;
            end if;
            runner.choice_done;
        end loop;
        wait;
    end process;
end architecture;
