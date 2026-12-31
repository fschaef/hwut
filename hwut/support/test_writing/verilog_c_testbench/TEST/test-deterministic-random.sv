// @hwut {
//     title:      "DeterministicStream RNG and SelectionMarker spread"
//     build      { framework: "make", target: "%.exe"
//                  caps { memory_mb: 2048 } }
//     choices {
//         gauss      { requirements: ["test_writing_support.verilog_c_testbench.random"] }
//         primitives { requirements: ["test_writing_support.verilog_c_testbench.random"] }
//         ranges     { requirements: ["test_writing_support.verilog_c_testbench.random"] }
//         refused    { requirements: ["test_writing_support.verilog_c_testbench.random"] }
//         sample     { requirements: ["test_writing_support.verilog_c_testbench.random"] }
//         seed_sweep { requirements: ["test_writing_support.verilog_c_testbench.random"] }
//         select     { requirements: ["test_writing_support.verilog_c_testbench.random"] }
//         unchosen   { requirements: ["test_writing_support.verilog_c_testbench.random"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// PURPOSE: The SystemVerilog port of 'python/TEST/test-deterministic-random.py',
//          choice for choice, held against its GOOD files by '.link'.
// _____________________________________________________________________________
import hwut_runner::*;
import hwut_pytext::*;
import deterministic_random::*;

import "DPI-C" getpid = function int hwut_sv_getpid();
import "DPI-C" unlink = function int hwut_sv_unlink_raw(string path);

function automatic void hwut_sv_unlink(string path);
    // RETURN: nothing; the file 'path' is gone.
    void'(hwut_sv_unlink_raw(path));
endfunction

class Test extends HwutRunner;
    localparam longint SEED = 'h42;
    localparam string  TOLERANCE_REGION_BEGIN = "##! table numeric={1:1e-12}";
    localparam string  REGION_END             = "####";

    function new();
        // RETURN: the runner of this test.
        super.new("DeterministicStream RNG and SelectionMarker spread",
                  '{"primitives", "ranges", "gauss", "sample", "select", "unchosen", "seed_sweep",
                    "refused"});
    endfunction

    function void banner(string label);
        // RETURN: nothing; the section heading is printed.
        $display("");
        $display("--- %s ---", label);
    endfunction

    function string index_list_repr(int index[$]);
        // RETURN: the indices as Python prints a list of int.
        string text[$] = {};
        foreach (index[i]) text.push_back($sformatf("%0d", index[i]));
        return {"[", join_text(text), "]"};
    endfunction

    function void run_primitives();
        // RETURN: nothing; the bare generator: next_int, next_float, coin.
        DeterministicStream s;
        string              said[$] = {};
        banner("next_int(0, 1000000) -- first 20");
        s = new(SEED);
        for (int i = 0; i < 20; i++) $display("[%02d] %0d", i, s.next_int(0, 1000000));
        banner("next_float -- first 10 (full precision)");
        s = new(SEED);
        for (int i = 0; i < 10; i++) $display("[%02d] %s", i, float_repr(s.next_float()));
        banner("coin(0.5) -- 40 draws");
        s = new(SEED);
        for (int i = 0; i < 40; i++) said.push_back(s.coin(0.5) ? string'("T") : string'("F"));
        $display("%s", join_text(said, " "));
    endfunction

    function void run_ranges();
        // RETURN: nothing; next_int over small and degenerate ranges.
        DeterministicStream s;
        string              said[$] = {};
        banner("next_int(0, 9) -- 30 draws");
        s = new(SEED);
        for (int i = 0; i < 30; i++) said.push_back($sformatf("%0d", s.next_int(0, 9)));
        $display("%s", join_text(said, " "));
        banner("next_int(5, 5) -- degenerate range returns the bound");
        s = new(SEED);
        said = {};
        for (int i = 0; i < 5; i++) said.push_back($sformatf("%0d", s.next_int(5, 5)));
        $display("%s", join_text(said, " "));
        banner("next_int(-3, 3) -- spanning zero");
        s = new(SEED);
        said = {};
        for (int i = 0; i < 20; i++) begin
            longint n = s.next_int(-3, 3);
            said.push_back($sformatf("%s%0d", n >= 0 ? string'("+") : string'(""), n));     // '%+d'
        end
        $display("%s", join_text(said, " "));
    endfunction

    function void run_gauss();
        // RETURN: nothing; the libm path: gauss, clamped gauss, gauss_int --
        //         the two full-precision blocks framed as a 'table' region
        //         with a per-column numeric tolerance (see the Python test).
        DeterministicStream s;
        string              said[$] = {};
        banner("gauss(0, 1) -- 10 draws (full precision)");
        s = new(SEED);
        $display("%s", TOLERANCE_REGION_BEGIN);
        for (int i = 0; i < 10; i++) $display("[%02d] %s", i, float_repr(s.gauss(0.0, 1.0)));
        $display("%s", REGION_END);
        banner("gauss(0, 1) clamped to [-1, 1]");
        s = new(SEED);
        $display("%s", TOLERANCE_REGION_BEGIN);
        for (int i = 0; i < 10; i++) $display("[%02d] %s", i, float_repr(s.gauss(0.0, 1.0, -1.0, 1.0)));
        $display("%s", REGION_END);
        banner("gauss_int(100, 15) -- 20 draws");
        s = new(SEED);
        for (int i = 0; i < 20; i++) said.push_back($sformatf("%0d", s.gauss_int(100.0, 15.0)));
        $display("%s", join_text(said, " "));
    endfunction

    function void run_sample();
        // RETURN: nothing; sample_indices (Fisher-Yates) and sample over a list.
        DeterministicStream s;
        int                 index[$] = {};
        string              said[$] = {};
        string              pool[$] = '{"alpha", "beta", "gamma", "delta", "epsilon"};
        string              letter[$] = '{"A", "B", "C", "D", "E", "F", "G", "H"};
        banner("sample_indices(10, 10) -- full permutation");
        s = new(SEED);
        s.sample_indices(10, 10, index);
        $display("%s", index_list_repr(index));
        banner("sample_indices(20, 5) -- partial draw");
        s = new(SEED);
        s.sample_indices(20, 5, index);
        $display("%s", index_list_repr(index));
        banner("choice from a list -- 20 draws");
        s = new(SEED);
        for (int i = 0; i < 20; i++) said.push_back(s.choice(pool));
        $display("%s", join_text(said, " "));
        banner("sample(list, 4) -- unique elements");
        s = new(SEED);
        s.sample(letter, 4, said);
        $display("%s", list_repr(said));
    endfunction

    function void run_select();
        // RETURN: nothing; stateless select: same state + same pool -> same
        //         element.
        DeterministicStream s;
        string              said[$] = {};
        string              pool[$] = '{"a", "b", "c", "d"};
        string              branches[$] = '{"p", "q", "r"};
        banner("select over a list -- 20 draws");
        s = new(SEED);
        for (int i = 0; i < 20; i++) said.push_back(s.select(pool));
        $display("%s", join_text(said, " "));
        banner("select over a tuple -- 12 draws");
        s = new(SEED);
        said = {};
        for (int i = 0; i < 12; i++) said.push_back(s.select(branches));
        $display("%s", join_text(said, " "));
    endfunction

    function void run_unchosen();
        // RETURN: nothing; select_unchosen spread is keyed by the candidate,
        //         not by the container: a stable pool, a FRESH pool every
        //         call, sub-pool coherence, and reset.
        DeterministicStream s;
        SelectionMarker     m;
        string              said[$] = {};
        string              before_reset[$] = {};
        string              after_reset[$] = {};
        string              first;
        string              pool[$] = '{"a", "b", "c", "d"};
        string              sub[$]  = '{"a", "b"};
        banner("stable pool -- three full cycles of 4 elements");
        s = new(SEED);
        m = new();
        for (int i = 0; i < 12; i++) said.push_back(s.select_unchosen(pool, m));
        $display("%s", join_text(said, " "));
        banner("FRESH container each call -- identical to the stable pool above");
        s = new(SEED);
        m = new();
        said = {};
        for (int i = 0; i < 12; i++) begin
            string fresh[$] = '{"a", "b", "c", "d"};          // a new queue every call
            said.push_back(s.select_unchosen(fresh, m));
        end
        $display("%s", join_text(said, " "));
        banner("sub-pool coherence -- draw from [a,b] then the full [a,b,c,d]");
        s = new(SEED);
        m = new();
        first = s.select_unchosen(sub, m);
        said = {};
        for (int i = 0; i < 3; i++) said.push_back(s.select_unchosen(pool, m));
        $display("first(from sub): %s  then(from full): %s", first, join_text(said, " "));
        banner("reset() restarts the cycle");
        s = new(SEED);
        m = new();
        for (int i = 0; i < 4; i++) before_reset.push_back(s.select_unchosen(pool, m));
        m.reset();
        for (int i = 0; i < 4; i++) after_reset.push_back(s.select_unchosen(pool, m));
        $display("before reset: %s", join_text(before_reset, " "));
        $display("after  reset: %s", join_text(after_reset, " "));
    endfunction

    function void run_seed_sweep();
        // RETURN: nothing; the first next_int per seed -- pins seed handling.
        banner("first next_int(0, 1000000) per seed 1..16");
        for (int seed = 1; seed <= 16; seed++) begin
            DeterministicStream s = new(seed);
            $display("seed=%2d -> %0d", seed, s.next_int(0, 1000000));
        end
    endfunction

    function void one_case(string label);
        // RETURN: nothing, where the case 'label' is taken; never, where it is
        //         refused.
        DeterministicStream s = new(1);
        string              pair[$] = '{"1", "2"};
        string              none[$] = {};
        string              drawn[$] = {};
        case (label)
            "seed 0":                   s = new(0);
            "seed 2147483647":          s = new(2147483647);
            "seed -1":                  s = new(-1);
            "seed 1":                   s = new(1);
            "seed 2147483646":          s = new(2147483646);
            "next_int(5, 1)":           void'(s.next_int(5, 1));
            "next_int(-1, 2147483647)": void'(s.next_int(-1, 2147483647));
            "next_int(0, 2147483645)":  void'(s.next_int(0, 2147483645));
            "choice([])":               void'(s.choice(none));
            "sample([1, 2], 5)":        s.sample(pair, 5, drawn);
            "coin(1.5)":                void'(s.coin(1.5));
            "coin(-0.5)":               void'(s.coin(-0.5));
            "gauss(0, -1.5)":           void'(s.gauss(0.0, -1.5));
            "gauss(0, 1, 5.5, -5.5)":   void'(s.gauss(0.0, 1.0, 5.5, -5.5));
            "coin(0.5)":                void'(s.coin(0.5));
        endcase
    endfunction

    function void attempt(string label, string done);
        // RETURN: nothing; 'label' is printed and what became of the case:
        //         'done', or 'refused:' and its message. '$fatal' ends the
        //         simulation (T-1), so the case runs in a child, its output
        //         in a file; before the message stands the simulator's word
        //         of where: '[0] %Fatal: <file>:<line>: Assertion failed in
        //         <scope>: '.
        string sink = $sformatf("/tmp/hwut_refused_%0d_%0d", $urandom, hwut_sv_getpid());
        string text, said;
        int    pid, status, file, at, got;
        pid = hwut_sv_fork_into_sinks(sink, "/dev/null");
        if (pid == 0) begin
            one_case(label);
            hwut_sv_exit(0);
        end
        void'(hwut_sv_reap(pid, 1, status));
        file = $fopen(sink, "r");
        //  THE CLOSE STANDS IN A BLOCK OF ITS OWN: where the two share one, the
        //  simulator (Verilator 5.020) closes before it reads (measured
        //  2026-12-22).
        if (file != 0) got = $fgets(text, file);
        if (file != 0 && got >= 0) $fclose(file);
        hwut_sv_unlink(sink);
        if (status == 0 || got == 0) begin
            $display("%s: %s", label, status == 0 ? done : "refused without a word");
            return;
        end
        at   = find_text(text, "Assertion failed in ");
        text = text.substr(at, text.len() - 1);
        at   = find_text(text, ": ");
        said = text.substr(at + 2, text.len() - 2);                  // no newline
        $display("%s: refused: %s", label, said);
    endfunction

    function int find_text(string text, string wanted);
        // RETURN: the index of the first 'wanted' in 'text'; 0 where none.
        for (int i = 0; i + wanted.len() <= text.len(); i++)
            if (text.substr(i, i + wanted.len() - 1) == wanted) return i;
        return 0;
    endfunction

    function void run_refused();
        // RETURN: nothing; each degenerate seed, range and argument, refused.
        banner("seeds and ranges that freeze or cut the stream");
        attempt("seed 0",                   "stands");
        attempt("seed 2147483647",          "stands");
        attempt("seed -1",                  "stands");
        attempt("seed 1",                   "stands");
        attempt("seed 2147483646",          "stands");
        attempt("next_int(5, 1)",           "draws");
        attempt("next_int(-1, 2147483647)", "draws");
        attempt("next_int(0, 2147483645)",  "draws");
        banner("arguments out of their range");
        attempt("choice([])",               "draws");
        attempt("sample([1, 2], 5)",        "draws");
        attempt("coin(1.5)",                "draws");
        attempt("coin(-0.5)",               "draws");
        attempt("gauss(0, -1.5)",           "draws");
        attempt("gauss(0, 1, 5.5, -5.5)",   "draws");
        attempt("coin(0.5)",                "draws");
    endfunction

    virtual task play(string choice);
        // RETURN: nothing; the choice 'choice' ran.
        case (choice)
            "primitives": run_primitives();
            "ranges":     run_ranges();
            "gauss":      run_gauss();
            "sample":     run_sample();
            "select":     run_select();
            "unchosen":   run_unchosen();
            "seed_sweep": run_seed_sweep();
            "refused":    run_refused();
        endcase
    endtask
endclass

module test_deterministic_random;
    initial begin
        Test test = new();
        test.run();
    end
endmodule
