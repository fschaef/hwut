-- @hwut {
--     title:      "DeterministicStream RNG and SelectionMarker spread"
--     tools:      ["dev.ghdl"]
--     build      { framework: "make", target: "%.exe" }
--     execute:    "%( dev.sh ./%.exe )"
--     choices {
--         gauss      { requirements: ["test_writing_support.vhdl_c_testbench.random"] }
--         primitives { requirements: ["test_writing_support.vhdl_c_testbench.random"] }
--         ranges     { requirements: ["test_writing_support.vhdl_c_testbench.random"] }
--         refused    { requirements: ["test_writing_support.vhdl_c_testbench.random"] }
--         sample     { requirements: ["test_writing_support.vhdl_c_testbench.random"] }
--         seed_sweep { requirements: ["test_writing_support.vhdl_c_testbench.random"] }
--         select     { requirements: ["test_writing_support.vhdl_c_testbench.random"] }
--         unchosen   { requirements: ["test_writing_support.vhdl_c_testbench.random"] }
--     }
--     interactive: true
-- }
--
-- SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
-- _____________________________________________________________________________
--
-- PURPOSE: The VHDL port of 'python/TEST/test-deterministic-random.py', choice
--          for choice, held against its GOOD files by '.link'. The stream is
--          VHDL's own (32-bit integers, Schrage); a float prints as Python's
--          repr ('hwut_pytext').
-- _____________________________________________________________________________
use std.textio.all;
use work.hwut_runner.all;
use work.hwut_vhpi.all;
use work.hwut_pytext.all;
use work.deterministic_random.all;

entity test_deterministic_random is
    generic (HWUT_ARGC : natural := 0; HWUT_ARGV1 : string := "");
end entity;

architecture test of test_deterministic_random is
    constant SEED                   : integer := 16#42#;
    constant TOLERANCE_REGION_BEGIN : string  := "##! table numeric={1:1e-12}";
    constant REGION_END             : string  := "####";

    procedure banner(label_text : string) is
    begin print(""); print("--- " & label_text & " ---"); end procedure;

    procedure word(variable text : inout line; w : string) is
        -- RETURN: nothing; 'w' is appended to 'text', a blank before it
        --         unless it is the first -- Python's ' '.join.
    begin
        if text = null then text := new string'(w);
        else                write(text, " " & w);
        end if;
    end procedure;

    procedure say(variable text : inout line) is
    begin print(text.all); deallocate(text); end procedure;

    procedure run_primitives is
        variable s : DeterministicStream;
        variable t : line;
    begin
        banner("next_int(0, 1000000) -- first 20");
        s.init(SEED);
        for i in 0 to 19 loop print("[" & zfill(i, 2) & "] " & integer'image(s.next_int(0, 1000000))); end loop;
        banner("next_float -- first 10 (full precision)");
        s.init(SEED);
        for i in 0 to 9 loop print("[" & zfill(i, 2) & "] " & float_repr(s.next_float)); end loop;
        banner("coin(0.5) -- 40 draws");
        s.init(SEED);
        for i in 0 to 39 loop
            if s.coin(0.5) then word(t, "T"); else word(t, "F"); end if;
        end loop;
        say(t);
    end procedure;

    procedure run_ranges is
        variable s : DeterministicStream;
        variable t : line;
    begin
        banner("next_int(0, 9) -- 30 draws");
        s.init(SEED);
        for i in 0 to 29 loop word(t, integer'image(s.next_int(0, 9))); end loop;
        say(t);
        banner("next_int(5, 5) -- degenerate range returns the bound");
        s.init(SEED);
        for i in 0 to 4 loop word(t, integer'image(s.next_int(5, 5))); end loop;
        say(t);
        banner("next_int(-3, 3) -- spanning zero");
        s.init(SEED);
        for i in 0 to 19 loop word(t, signed_image(s.next_int(-3, 3))); end loop;
        say(t);
    end procedure;

    procedure run_gauss is
        variable s : DeterministicStream;
        variable t : line;
    begin
        banner("gauss(0, 1) -- 10 draws (full precision)");
        s.init(SEED);
        print(TOLERANCE_REGION_BEGIN);
        for i in 0 to 9 loop print("[" & zfill(i, 2) & "] " & float_repr(s.gauss(0.0, 1.0))); end loop;
        print(REGION_END);
        banner("gauss(0, 1) clamped to [-1, 1]");
        s.init(SEED);
        print(TOLERANCE_REGION_BEGIN);
        for i in 0 to 9 loop print("[" & zfill(i, 2) & "] " & float_repr(s.gauss(0.0, 1.0, -1.0, 1.0))); end loop;
        print(REGION_END);
        banner("gauss_int(100, 15) -- 20 draws");
        s.init(SEED);
        for i in 0 to 19 loop word(t, integer'image(s.gauss_int(100.0, 15.0))); end loop;
        say(t);
    end procedure;

    procedure run_sample is
        constant pool : str_list := "alpha" & LF & "beta" & LF & "gamma" & LF & "delta" & LF & "epsilon" & LF;
        constant letter : str_list := "A" & LF & "B" & LF & "C" & LF & "D" & LF & "E" & LF & "F" & LF
                                      & "G" & LF & "H" & LF;
        variable s : DeterministicStream;
        variable t : line;
    begin
        banner("sample_indices(10, 10) -- full permutation");
        s.init(SEED); print(list_repr(s.sample_indices(10, 10)));
        banner("sample_indices(20, 5) -- partial draw");
        s.init(SEED); print(list_repr(s.sample_indices(20, 5)));
        banner("choice from a list -- 20 draws");
        s.init(SEED);
        for i in 0 to 19 loop word(t, item(pool, s.choice(5))); end loop;
        say(t);
        banner("sample(list, 4) -- unique elements");
        s.init(SEED); print(list_repr(s.sample(letter, 4)));
    end procedure;

    procedure run_select is
        constant pool   : str_list := "a" & LF & "b" & LF & "c" & LF & "d" & LF;
        constant branch : str_list := "p" & LF & "q" & LF & "r" & LF;
        variable s : DeterministicStream;
        variable t : line;
    begin
        banner("select over a list -- 20 draws");
        s.init(SEED);
        for i in 0 to 19 loop word(t, item(pool, s.select_index(4))); end loop;
        say(t);
        banner("select over a tuple -- 12 draws");
        s.init(SEED);
        for i in 0 to 11 loop word(t, item(branch, s.select_index(3))); end loop;
        say(t);
    end procedure;

    procedure run_unchosen is
        --  THE CANDIDATES ARE OBJECTS: four lines, each made once -- as the
        --  four str objects of the Python test are.
        variable a      : line := new string'("a");
        variable b      : line := new string'("b");
        variable c      : line := new string'("c");
        variable d      : line := new string'("d");
        variable pool   : line_vector(0 to 3) := (a, b, c, d);
        variable fresh  : line_vector(0 to 3);
        variable sub    : line_vector(0 to 1) := (a, b);
        variable s      : DeterministicStream;
        variable m      : SelectionMarker;
        variable choice : line;
        variable t      : line;
        variable before : line;
    begin
        banner("stable pool -- three full cycles of 4 elements");
        s.init(SEED); reset(m);
        for i in 0 to 11 loop select_unchosen(s, pool, m, choice); word(t, choice.all); end loop;
        say(t);

        banner("FRESH container each call -- identical to the stable pool above");
        s.init(SEED); reset(m);
        for i in 0 to 11 loop
            fresh := (a, b, c, d);                         -- a new vector every call
            select_unchosen(s, fresh, m, choice); word(t, choice.all);
        end loop;
        say(t);

        banner("sub-pool coherence -- draw from [a,b] then the full [a,b,c,d]");
        s.init(SEED); reset(m);
        select_unchosen(s, sub, m, choice);
        t := new string'("first(from sub): " & choice.all & "  then(from full):");
        for i in 0 to 2 loop select_unchosen(s, pool, m, choice); write(t, " " & choice.all); end loop;
        say(t);

        banner("reset() restarts the cycle");
        s.init(SEED); reset(m);
        before := new string'("before reset:");
        for i in 0 to 3 loop select_unchosen(s, pool, m, choice); write(before, " " & choice.all); end loop;
        reset(m);
        t := new string'("after  reset:");
        for i in 0 to 3 loop select_unchosen(s, pool, m, choice); write(t, " " & choice.all); end loop;
        say(before);
        say(t);
    end procedure;

    procedure run_seed_sweep is
        variable s : DeterministicStream;
    begin
        banner("first next_int(0, 1000000) per seed 1..16");
        for seed_i in 1 to 16 loop
            s.init(seed_i);
            print("seed=" & rjust(integer'image(seed_i), 2) & " -> " & integer'image(s.next_int(0, 1000000)));
        end loop;
    end procedure;

    procedure one_case(i : integer) is
        -- RETURN: nothing, where case 'i' is taken; never, where it is refused.
        variable s : DeterministicStream;
        variable n : integer;
        variable x : real;
        variable f : boolean;
    begin
        s.init(1);
        case i is
            when  1 => s.init(0);
            when  2 => s.init(2147483647);
            when  3 => s.init(-1);
            when  4 => s.init(1);
            when  5 => s.init(2147483646);
            when  6 => n := s.next_int(5, 1);
            when  7 => n := s.next_int(-1, 2147483647);
            when  8 => n := s.next_int(0, 2147483645);
            when  9 => n := s.choice(0);
            when 10 => n := s.sample_indices(2, 5)(0);
            when 11 => f := s.coin(1.5);
            when 12 => f := s.coin(-0.5);
            when 13 => x := s.gauss(0.0, -1.5);
            when 14 => x := s.gauss(0.0, 1.0, 5.5, -5.5);
            when others => f := s.coin(0.5);
        end case;
    end procedure;

    function behind(text : string; mark : string) return string is
        -- RETURN: string, what stands in 'text' behind the first 'mark'; all
        --         of it where there is none.
    begin
        for i in text'low to text'high - mark'length + 1 loop
            if text(i to i + mark'length - 1) = mark then return text(i + mark'length to text'high); end if;
        end loop;
        return text;
    end function;

    procedure attempt(label_text : string; done : string; i : integer) is
        -- RETURN: nothing; 'label_text' is printed and what became of case
        --         'i': 'done', or 'refused:' and its message. A failure ends
        --         the simulation (T-1), so the case runs in a child, its
        --         output in files; GHDL says it on stdout, with
        --         '<place>:(assertion failure): ' before the message.
        constant SINK   : string := "test-deterministic-random.work/refused-" & integer'image(i);
        file     said   : text;
        variable got    : line;
        variable status : integer;
    begin
        status := run_into_sinks(SINK & ".out", SINK & ".err");
        if status = RUN_IN_CHILD then
            one_case(i);
            process_exit(0);
        end if;
        if status = 0 then print(label_text & ": " & done); return; end if;
        file_open(said, SINK & ".out", read_mode);
        while not endfile(said) loop
            readline(said, got);
            if behind(got.all, "(assertion failure): ") /= got.all then
                print(label_text & ": refused: " & behind(got.all, "(assertion failure): "));
                exit;
            end if;
        end loop;
        file_close(said);
    end procedure;

    procedure run_refused is
    begin
        banner("seeds and ranges that freeze or cut the stream");
        attempt("seed 0",                   "stands",  1);
        attempt("seed 2147483647",          "stands",  2);
        attempt("seed -1",                  "stands",  3);
        attempt("seed 1",                   "stands",  4);
        attempt("seed 2147483646",          "stands",  5);
        attempt("next_int(5, 1)",           "draws",   6);
        attempt("next_int(-1, 2147483647)", "draws",   7);
        attempt("next_int(0, 2147483645)",  "draws",   8);
        banner("arguments out of their range");
        attempt("choice([])",               "draws",   9);
        attempt("sample([1, 2], 5)",        "draws",  10);
        attempt("coin(1.5)",                "draws",  11);
        attempt("coin(-0.5)",               "draws",  12);
        attempt("gauss(0, -1.5)",           "draws",  13);
        attempt("gauss(0, 1, 5.5, -5.5)",   "draws",  14);
        attempt("coin(0.5)",                "draws",  15);
    end procedure;
begin
    main : process
        variable runner : HwutRunner;
    begin
        runner.init(HWUT_ARGC, HWUT_ARGV1, "DeterministicStream RNG and SelectionMarker spread");
        runner.add("primitives"); runner.add("ranges");   runner.add("gauss"); runner.add("sample");
        runner.add("select");     runner.add("unchosen"); runner.add("seed_sweep");
        runner.add("refused");
        while runner.dispatch loop
            if    runner.choice = "primitives" then run_primitives;
            elsif runner.choice = "ranges"     then run_ranges;
            elsif runner.choice = "gauss"      then run_gauss;
            elsif runner.choice = "sample"     then run_sample;
            elsif runner.choice = "select"     then run_select;
            elsif runner.choice = "unchosen"   then run_unchosen;
            elsif runner.choice = "seed_sweep" then run_seed_sweep;
            elsif runner.choice = "refused"    then run_refused;
            end if;
            runner.choice_done;
        end loop;
        wait;
    end process;
end architecture;
