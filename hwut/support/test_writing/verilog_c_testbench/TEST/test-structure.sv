// @hwut {
//     title:      "HWUCON parser: structure"
//     build      { framework: "make", target: "%.exe"
//                  caps { memory_mb: 2048 } }
//     choices {
//         comments  { requirements: ["test_writing_support.verilog_c_testbench.hwucon_structure"] }
//         named     { requirements: ["test_writing_support.verilog_c_testbench.hwucon_structure"] }
//         binding   { requirements: ["test_writing_support.verilog_c_testbench.hwucon_structure"] }
//         blanks    { requirements: ["test_writing_support.verilog_c_testbench.hwucon_structure"] }
//         paths     { requirements: ["test_writing_support.verilog_c_testbench.hwucon_structure"] }
//         oneline   { requirements: ["test_writing_support.verilog_c_testbench.hwucon_structure"] }
//         structure { requirements: ["test_writing_support.verilog_c_testbench.hwucon_structure"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// PURPOSE: The SystemVerilog port of 'python/TEST/test-structure.py', choice
//          for choice, held against its GOOD files by '.link'. A value prints
//          as Python's '%r (type)' prints it.
// _____________________________________________________________________________
import hwut_runner::*;
import hwut_pytext::*;
import hwucon::*;
import deterministic_random::*;

class Test extends HwutRunner;
    function new();
        // RETURN: the runner of this test.
        super.new("HWUCON parser: structure;",
                  '{"structure", "oneline", "comments", "binding", "blanks", "paths", "named"});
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

    function void test_structure();
        // RETURN: nothing; the choice 'structure' of the Python test.
        parsed("nesting and key-brace", {"outer {\n",
            "    inner: { deep: 1 }\n",
            "    braced { x: 2 }\n",
            "}\n"});
        parsed("lists", {"commas:   [one, two, three]\n",
            "newlines: [\n",
            "    1\n",
            "    2\n",
            "]\n",
            "objects:  [ { a: 1 }, { a: 2 } ]\n",
            "empty:    []\n"});
        // NESTING AS DEEP AS MEMORY ALLOWS: the two texts are made by a loop, as the reference makes them (spec/67 S-5). One level a line.
        parsed("1000 nested objects and lists, 1000 brackets", {"given {\n", {1000{"o {\n"}}, {1000{"}\n"}}, "}\n",
            "given {\nl: ", {1000{"[\n"}}, {1000{"]\n"}}, "}\n",
            "given {\nm: [\n", {1000{"{ m: [\n"}}, "1\n", {1000{"] }\n"}}, "]\n}\n",
            "e: !{ ", {1000{"("}}, "1", {1000{")"}}, " }\n",
            "f: !{ ", {1000{"-"}}, "1 }\n"});
        parsed("a fault 1000 levels deep: one fault, the rest read", {"given {\n", {1000{"o {\n"}}, "x: yes\n", {1000{"}\n"}}, "}\n",
            "after: 1\n"});
        parsed("a byte order mark before the text", {"﻿bom: 1\n"});
    endfunction

    function void test_oneline();
        // RETURN: nothing; the choice 'oneline' of the Python test.
        parsed("two entries, one line, no comma", {"caps { timeout_sec: 30, network: false }\n"});
        parsed("a quoted value with blanks, beside a following key", {"a { build: \"make %.exe\", timeout_sec: 5 }\n"});
        parsed("three entries, one line", {"x { a: 1, b: \"two\", c: { d: 3 } }\n"});
    endfunction

    function void test_comments();
        // RETURN: nothing; the choice 'comments' of the Python test.
        parsed("comments", {"# whole line\n",
            "a: 1   # trailing\n",
            "// slashes too\n",
            "b: 2   // trailing slashes\n",
            "c: bare value # comment cut\n"});
    endfunction

    function void test_named();
        // RETURN: nothing; the choice 'named' of the Python test.
        parsed("in quotes: template, text of several lines, expression", {"\"shop.sh report\": \"red\"\n",
            "\"base addr\": 0x20\n",
            "base: 0x10\n",
            "a: $\"{\"shop.sh report\"} failed\"\n",
            "b: !{ {\"base addr\"} + {base} }\n",
            "c: $\"\"\"\n",
            "    {\"shop.sh report\"} twice\n",
            "    \"\"\"\n"});
        parsed("a key is its text however written; an escape in the name", {"root: \"/opt\"\n",
            "\"say \\\"hi\\\"\": \"hello\"\n",
            "a: $\"{\"root\"}/x\"\n",
            "b: $\"{\"say \\\"hi\\\"\"} there\"\n"});
        parsed("by path", {"caps.log: \"/var\"\n",
            "caps.deep.n: 3\n",
            "\"caps.log\": \"one key\"\n",
            "a: $\"{caps.log}/x\"\n",
            "b: !{ {caps.deep.n} * 2 }\n",
            "c: $\"{\"caps.log\"}\"\n"});
        parsed("faults", {"k: \"v\"\n",
            "n: 3\n",
            "a: $\"{\"nope\"}\"\n",
            "b: $\"{\"n\"}\"\n",
            "c: $\"{\"k\" }\"\n",
            "d: $\"{\"\"}\"\n",
            "e: $\"{\"a\\qb\"}\"\n",
            "f: $\"{k.x}\"\n",
            "g: $\"{k..x}\"\n",
            "h: !{ {\"k\"} + 1 }\n",
            "i: $\"{\"k}\"\n",
            "j: !{ {\"k} + 1 }\n"});
    endfunction

    function void test_blanks();
        // RETURN: nothing; the choice 'blanks' of the Python test.
        parsed("a no-break space, in a key and in a value", {"k\302\240: 1\n",
            "k\302\2402: 2\n",
            "\302\240k3: 3\n",
            "caps\302\240{\n",
            "    log: 1\n",
            "}\n",
            "v1:\302\2401\n",
            "v2: 2\302\240\n",
            "v3: tr\302\240ue\n",
            "v4: [1,\302\2402 ]\n",
            "ok: 3\n"});
        parsed("the first and the last character of every range of the list", {"k1\001: 1\n",
            "k2\010: 1\n",
            "k3\013: 1\n",
            "k4\014: 1\n",
            "k5\016: 1\n",
            "k6\034: 1\n",
            "k7\037: 1\n",
            "k8\177: 1\n",
            "k9\302\237: 1\n",
            "k10\302\255: 1\n",
            "k11\330\234: 1\n",
            "k12\341\232\200: 1\n",
            "k13\342\200\200: 1\n",
            "k14\342\200\213: 1\n",
            "k15\342\200\216: 1\n",
            "k16\342\200\217: 1\n",
            "k17\342\200\250: 1\n",
            "k18\342\200\257: 1\n",
            "k19\342\201\237: 1\n",
            "k20\342\201\240: 1\n",
            "k21\342\201\246: 1\n",
            "k22\342\201\251: 1\n",
            "k23\343\200\200: 1\n",
            "k24\357\273\277: 1\n",
            "ok: 3\n"});
        parsed("their neighbours: a blank, and letters of a key", {"k1\011: 1\n",
            "k2\302\241: 1\n",
            "k3\302\254: 1\n",
            "k4\302\256: 1\n",
            "k5\342\200\214: 1\n",
            "k6\342\200\215: 1\n",
            "k7\342\200\220: 1\n",
            "k8\342\200\247: 1\n",
            "k9\342\200\260: 1\n",
            "k10\342\201\236: 1\n",
            "k11\343\200\201: 1\n"});
        parsed("no line end but LF, CR LF and CR", {"a: 1\013\n",
            "b: 1\014\n",
            "c: 1\302\205\n",
            "d: 1\342\200\250\n",
            "e: 1\342\200\251\n",
            "f: 1\n",
            "g: x\n"});
        parsed("quotes and comments keep it", {"# a\302\240comment\n",
            "\"k\302\240\": 1    #\302\240and one behind a value\n",
            "given { \"n\302\240\": \"v\", s: \"in\302\240side\" }\n",
            "t: $\"{\"n\302\240\"}\"    //\302\240and another\n"});
        parsed("a name in braces is written as a key is", {"given { n: 1, s: \"x\", l: [1] }\n",
            "a: !{ {n\302\240} + 1 }\n",
            "b: !{ 1 +\302\2401 }\n",
            "c: $\"y{\302\240s}\"\n",
            "d: ~[ {l\302\240} ]\n",
            "ok: 3\n"});
        parsed("variants", {"variants\302\240[ @OS [ LINUX,\302\240BSD ] ]\n",
            "a: 1\n",
            "@\302\240OS.LINUX { a: 2 }\n",
            "@OS.BSD\302\240: @OS.LINUX { a: 3 }\n"});
        parsed("a column counts characters, not bytes", {"\"\303\274 \342\202\254 \360\237\230\200\": 1, z: 1\n",
            "b { \"\303\274 \342\202\254 \360\237\230\200\": 1 } c\n",
            "d: $\"\303\274 \342\202\254 \360\237\230\200 {nowhere}\"\n",
            "e: !{ {\"\303\274 \342\202\254 \360\237\230\200\"} }\n",
            "f: [{ \"\303\274 \342\202\254 \360\237\230\200\": 1 }, \"\303\274 \342\202\254 \360\237\230\200\", x]\n",
            "k\303\274 \342\202\254 \360\237\230\200\302\240: 1\n"});
    endfunction

    function void test_binding();
        // RETURN: nothing; the choice 'binding' of the Python test.
        parsed("':' binds, a brace binds; '=' and '+=' are refused", {"a: 1\n",
            "b = 2\n",
            "c { x: 1 }\n",
            "d: { y: 2 }\n",
            "f += 1\n"});
        parsed("',' and the line's end separate, a blank never does", {"a: 1, b: 2\n",
            "c: 3  d: 4\n",
            "e { x: 1 } f: 2\n",
            "l: [1, 2\n",
            "    3]\n",
            "m: [1 2]\n",
            "n: true # comment\n",
            "o: 1 // comment\n"});
        parsed("the retired words, a binder without value", {"a: yes\n",
            "b: no\n",
            "c: nil\n",
            "d: none\n",
            "e: nihil\n",
            "f: null\n",
            "g: [null, true, false]\n",
            "h:\n",
            "i: # comment\n",
            "j { k: }\n"});
        parsed("a bare key: blanks inside belong to it; '+' wants quotes", {"a b c: \"abc\"\n",
            "objective-c: 1\n",
            "c++: 2\n",
            "\"c++\": 3\n",
            "k: $\"{a b c}!\"\n"});
    endfunction

    function void test_paths();
        // RETURN: nothing; the choice 'paths' of the Python test.
        parsed("a dot parts a path; a key in quotes is one key", {"caps.timeout_sec: 30\n",
            "caps.log: \"/var\"\n",
            "\"delivery.json\": 1\n",
            "a.b.c: true\n"});
        parsed("further members: by a path, by a second brace, mixed", {"caps { deep.x: 1 }\n",
            "caps.deep.y: 2\n",
            "caps { log: \"/var\" }\n",
            "caps { deep { z: 3 } }\n"});
        parsed("a member stands once", {"a: 12\n",
            "a: 13\n",
            "b.x: 1\n",
            "b.x: 2\n",
            "b { x: 3 }\n",
            "b: 4\n"});
        parsed("what stands above is seen from a later brace of the object", {"a { q: \"Q\" }\n",
            "a { y: $\"{q}\" }\n",
            "b.r: \"R\"\n",
            "b.s: $\"{r}\"\n"});
        parsed("given: a second block and a path describe further keys", {"given { r: \"R\" }\n",
            "given { s: \"S\" }\n",
            "given.t: \"T\"\n",
            "u: $\"{r}{s}{t}\"\n"});
        parsed("faults: no object there, a name missing, three quotes, empty", {"a: 12\n",
            "a.z: 1\n",
            "c..d: 1\n",
            ".e: 1\n",
            "f.: 1\n",
            "\"\"\"k\"\"\": 1\n",
            "\"\": 2\n",
            "ok: 3\n"});
    endfunction

    virtual task play(string choice);
        // RETURN: nothing; the choice 'choice' ran.
        case (choice)
            "structure": test_structure();
            "oneline":   test_oneline();
            "comments":  test_comments();
            "named":    test_named();
            "binding":  test_binding();
            "blanks":   test_blanks();
            "paths":    test_paths();
        endcase
    endtask
endclass

module test_structure;
    initial begin
        Test test = new();
        test.run();
    end
endmodule
