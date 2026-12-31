// @hwut {
//     title:      "HWUCON parser: faults"
//     build      { framework: "make", target: "%.exe"
//                  caps { memory_mb: 2048 } }
//     choices {
//         faults    { requirements: ["test_writing_support.verilog_c_testbench.hwucon_faults"] }
//         fuzz      { requirements: ["test_writing_support.verilog_c_testbench.hwucon_faults"] }
//         refused   { requirements: ["test_writing_support.verilog_c_testbench.hwucon_faults"] }
//         room      { requirements: ["test_writing_support.verilog_c_testbench.hwucon_faults"] }
//         unclosed  { requirements: ["test_writing_support.verilog_c_testbench.hwucon_faults"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// PURPOSE: The SystemVerilog port of 'python/TEST/test-faults.py', choice
//          for choice, held against its GOOD files by '.link'. A value prints
//          as Python's '%r (type)' prints it; the fuzz draws the same edits
//          from the same seed ('deterministic_random'). SystemVerilog raises
//          nothing and has no timer to end a parse with: 'exception' and
//          'hang' are 0, and a parse that does not end is stopped by hwut's
//          limit on the page -- the parser holds no bound of its own.
// _____________________________________________________________________________
import hwut_runner::*;
import hwut_pytext::*;
import hwucon::*;
import deterministic_random::*;

class Test extends HwutRunner;
    localparam int FUZZ_INPUT_N = 3000;

    function new();
        // RETURN: the runner of this test.
        super.new("HWUCON parser: faults;",
                  '{"refused", "unclosed", "faults", "room", "fuzz"});
    endfunction

    function void banner(string label);
        // RETURN: nothing; the section heading is printed.
        $display("");
        $display("--- %s ---", label);
    endfunction

    function void show(Node node, int indent = 0);
        // RETURN: nothing; the annotated tree is printed, positions included.
        string     pad = "";
        ObjectNode object_;
        ListNode   list_;
        ScalarNode scalar;
        for (int i = 0; i < indent; i++) pad = {pad, "    "};
        if ($cast(object_, node)) begin
            $display("%s{ at %s", pad, object_.position.to_string());
            foreach (object_.entry_list[i]) begin
                $display("%s  key '%s' at %s ->", pad, object_.entry_list[i].key, object_.entry_list[i].key_position.to_string());
                show(object_.entry_list[i].node, indent + 1);
            end
            $display("%s}", pad);
        end else if ($cast(list_, node)) begin
            $display("%s[ at %s", pad, list_.position.to_string());
            foreach (list_.item_list[i]) show(list_.item_list[i], indent + 1);
            $display("%s]", pad);
        end else begin
            void'($cast(scalar, node));
            $display("%s%s (%s) at %s", pad, scalar.value_repr(), scalar.type_name(), scalar.position.to_string());
        end
    endfunction

    function void parsed(string label, string text);
        // RETURN: nothing; 'text' is parsed, its tree and faults printed.
        Fault      fault_list[$] = {};
        ObjectNode document;
        banner(label);
        document = parse(text, "f.hocon", fault_list);
        show(document);
        foreach (fault_list[i]) $display("FAULT %s", fault_list[i].to_string());
    endfunction

    function void test_refused();
        // RETURN: nothing; the choice 'refused' of the Python test.
        parsed("refused, each by name", {"include \"other.conf\"\n",
            "\"include\": \"a.conf\"\n",
            "a: ${outside.value}\n",
            "b += appended\n",
            "d: survives\n"});
    endfunction

    function void test_faults();
        // RETURN: nothing; the choice 'faults' of the Python test.
        parsed("faults accumulate", {"a: 1\n",
            "a: 2\n",
            "b: \"unterminated\n",
            "}\n",
            "c {\n",
            "    d: 3\n"});
        parsed("a fault inside an object on one line: one fault each", {"a { c++: 1 }\n",
            "b { c = 1 }\n",
            "d { e: 1 f: 2 }\n",
            "g { h: ${x} }\n",
            "i { j { k: 1 x } }\n",
            "l: [1, ${y}, 2]\n",
            "m: 1 }\n",
            "n: 2\n"});
        parsed("one mistake, one fault: an unquoted string is one", {"a: xx 1\n",
            "b: [1 zz, 2]\n",
            "c: [k: 1]\n",
            "d: =1\n",
            "e:1\n",
            "f: [1, 2]\n",
            "g: yes please\n",
            "h: 99999999999999999999 x\n",
            "i: [xx yy, 2]\n",
            "j: 3\n"});
    endfunction

    function void test_unclosed();
        // RETURN: nothing; the choice 'unclosed' of the Python test.
        parsed("a list closed by the object's brace", {"\"@hwut\" { title: \"B\", choices: [ }\n",
            "after: 1\n"});
        parsed("a stray character in a list", {"a: [1, ; 2]\n"});
    endfunction

    // ------------------------------------------------------------------ fuzz
    function string slice(string text, int from, int to);
        // RETURN: Python's 'text[from:to]': the characters from 'from' up to
        //         'to' excluded, both bounded by the text's length.
        if (to > text.len()) to = text.len();
        if (from >= to) return "";
        return text.substr(from, to - 1);
    endfunction

    function string mutated(DeterministicStream stream, string text, string alphabet[$]);
        // RETURN: 'text' edited by one to four random insertions, deletions
        //         and duplications of a short stretch -- Python's draws, in
        //         Python's order.
        longint edit_n = stream.next_int(1, 4);
        for (longint edit = 0; edit < edit_n; edit++) begin
            int     i    = int'(stream.next_int(0, text.len()));
            longint what = stream.next_int(0, 2);           // drawn once: a 'case' may read its
            case (what)                                     // expression once per item
                0:       text = {slice(text, 0, i), stream.select(alphabet), slice(text, i, text.len())};
                1:       text = {slice(text, 0, i), slice(text, i + 1, text.len())};
                default: begin
                    int j = int'(stream.next_int(0, text.len()));
                    text = {slice(text, 0, i), slice(text, j, j + 5), slice(text, i, text.len())};
                end
            endcase
        end
        return text;
    endfunction

    function void test_fuzz();
        // RETURN: nothing; every mutated header ends and answers faults --
        //         only the counts are printed.
        string seed_list[$] = '{
            {"\"@hwut\" {\n",
             "    title:    \"T\"\n",
             "    choices:  [\"a\", \"b\"]\n",
             "    tolerance { eq_pattern: [\"x.*\"] }\n",
             "    n:        -1.5e3\n",
             "    f:        true\n",
             "}\n"},
            {"hwut {\n",
             "    target     { clean: \"./c.sh\" }\n",
             "    dependency { \"a.py\": [\"b.py one\"] }\n",
             "    ignore:     [\"x\"]   // comment\n",
             "    # comment\n",
             "}\n"}};
        //  WHAT A TYPO IS MADE OF: the characters HWUCON gives meaning to, a
        //  few that it refuses by name, and some ordinary ones.
        string alphabet[$] = '{
            "{", "}", "[", "]", "\"", ",", "=", ":", "#", "/", "\\", "$", " ", "\n", "\t", "-", "+", ".",
            "e", "E", "0", "a", "\"\"\"", "${", "//", "+="};
        DeterministicStream stream = new(4711);
        int                 clean = 0, with_faults = 0;
        for (int k = 0; k < FUZZ_INPUT_N; k++) begin
            string     text = mutated(stream, stream.select(seed_list), alphabet);
            Fault      fault_list[$] = {};
            ObjectNode document;
            document = parse(text, "f.hocon", fault_list);
            if (fault_list.size()) with_faults += 1;
            else                   clean += 1;
        end
        banner($sformatf("%0d mutated headers", FUZZ_INPUT_N));
        $display("    %s %0d", padded("clean", 12), clean);
        $display("    %s %0d", padded("with faults", 12), with_faults);
        $display("    %s %0d", padded("hang", 12), 0);                  // see PURPOSE
        $display("    %s %0d", padded("exception", 12), 0);             // SystemVerilog raises nothing
    endfunction

    function void test_room();
        // RETURN: nothing; the room for faults is the caller's to give: with
        //         none given every fault is collected; with N the reading
        //         stops at the N-th, and there is no document.
        string text    = {"a: 1\n", "b = 2\n", "c: yes\n", "d: [1, ${x}]\n", "e: 5\n"};
        int    room[5] = '{0, 1, 2, 3, 9};
        foreach (room[i]) begin
            Reading    reading       = new();
            Fault      fault_list[$] = {};
            ObjectNode document;
            reading.fault_max = room[i];
            banner(room[i] == 0 ? "room for every fault" : $sformatf("room for %0d", room[i]));
            document = parse(text, "f.hocon", fault_list, reading);
            foreach (fault_list[k]) $display("FAULT %s", fault_list[k].to_string());
            $display("entries: %0d", document.entry_list.size());
        end
    endfunction

    virtual task play(string choice);
        // RETURN: nothing; the choice 'choice' ran.
        case (choice)
            "refused":   test_refused();
            "unclosed":  test_unclosed();
            "fuzz":      test_fuzz();
            "faults":    test_faults();
            "room":      test_room();
        endcase
    endtask
endclass

module test_faults;
    initial begin
        Test test = new();
        test.run();
    end
endmodule
