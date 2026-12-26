// @hwut {
//     title:      "HWUCON parser: access"
//     build      { framework: "make", target: "%.exe"
//                  caps { toolbox { linux { memory_mb: 2048 } } } }
//     choices {
//         positions { requirements: ["test_writing_support.verilog.hwucon_access"] }
//         symbol-tables     { requirements: ["test_writing_support.verilog.hwucon_access"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// PURPOSE: The SystemVerilog port of 'python/TEST/test-access.py', choice for
//          choice, held against its GOOD files by '.link'. A value prints as
//          Python's '%r (type)' prints it.
// _____________________________________________________________________________
import hwut_runner::*;
import hwut_pytext::*;
import hwucon::*;
import deterministic_random::*;

class Test extends HwutRunner;
    localparam string SHARED_TEXT = {
        "variants [ @OS [ WINDOWS, LINUX ] ]\n",
        "given { root: \"/opt/rig\"\n",
        "        base: 0x4000_0000\n",
        "        @OS.WINDOWS { root: \"C:/rig\" } }\n",
        "title: \"shared\"\n"};

    localparam string USING_TEXT = {
        "log:   $\"{root}/log\"\n",
        "hsync: !{ {base} + 0x10 }\n",
        "run:   $\"{test} {choice}\"\n",
        "given { base: 7 }\n",
        "own:   !{ {base} }\n",
        "shell: \"sh\"\n",
        "@OS.WINDOWS { shell: \"pwsh\" }\n",
        "lost:  $\"{nowhere}\"\n"};

    function new();
        // RETURN: the runner of this test.
        super.new("HWUCON parser: access;",
                  '{"positions", "symbol-tables"});
    endfunction

    function void banner(string label);
        // RETURN: nothing; the section heading is printed.
        $display("");
        $display("--- %s ---", label);
    endfunction

    function void lines(string text, ref SourceLine line_list[$], input int line_offset = 0,
                        input int column_offset = 0);
        // RETURN: nothing; 'line_list' holds 'text' split at every newline
        //         (an ending one gives a last, empty line, as Python's
        //         'split'), offsets applied uniformly.
        int begin_ = 0;
        line_list = {};
        for (int i = 0; i <= text.len(); i++) begin
            if (i < text.len() && text[i] != "\n") continue;
            line_list.push_back(SourceLine::make(i > begin_ ? text.substr(begin_, i - 1) : string'(""),
                                                 line_list.size() + 1 + line_offset, column_offset));
            begin_ = i + 1;
        end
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

    function void parsed(string label, string text, int line_offset = 0, int column_offset = 0);
        // RETURN: nothing; 'text' is parsed, its tree and faults printed.
        SourceLine line_list[$] = {};
        Fault      fault_list[$] = {};
        ObjectNode document;
        banner(label);
        lines(text, line_list, line_offset, column_offset);
        document = parse(line_list, "f.hocon", fault_list);
        show(document);
        foreach (fault_list[i]) $display("FAULT %s", fault_list[i].to_string());
    endfunction

    function void test_positions();
        // RETURN: nothing; offsets carried: the same text reported at its
        //         place in a larger file, as an unwrapped header would be.
        string text = {"hwut {\n", "    title: \"T\"\n", "}"};
        parsed("plain: as its own file", text);
        parsed("offset: same text, region begins at line 40, 3 columns stripped", text, 39, 3);
    endfunction

    function string joined(string_list_t name_list, string none);
        // RETURN: the names with ', ' between them; 'none' where there are none.
        string result = none;
        foreach (name_list[i]) result = i == 0 ? name_list[i] : {result, ", ", name_list[i]};
        return result;
    endfunction

    function Reading reading_for(string name_0 = "", string name_1 = "", string name_2 = "");
        // RETURN: the reading for the variants named.
        Reading reading = new();
        if (name_0 != "") reading.variant_set.push_back(name_0);
        if (name_1 != "") reading.variant_set.push_back(name_1);
        if (name_2 != "") reading.variant_set.push_back(name_2);
        return reading;
    endfunction

    function void parsed_for(string label, string text, Reading reading);
        // RETURN: nothing; as 'parsed', 'text' read for 'reading'.
        SourceLine line_list[$] = {};
        Fault      fault_list[$] = {};
        ObjectNode document;
        banner({label, joined(reading.variant_set, "no variant")});
        lines(text, line_list);
        document = parse_for(line_list, "f.hocon", reading, fault_list);
        show(document);
        foreach (fault_list[i]) $display("FAULT %s", fault_list[i].to_string());
    endfunction

    function void test_symbol_tables();
        // RETURN: nothing; the choice 'symbol-tables' of the Python test.
        Reading     reading;
        SymbolTable table_;
        SymbolTable plain;
        string      name;
        SourceLine  line_list[$] = {};
        Fault       fault_list[$] = {};
        parsed("the shared text", SHARED_TEXT);
        for (int i = 0; i < 2; i++) begin
            name    = i == 0 ? "" : "OS.WINDOWS";
            reading = reading_for(name);
            lines(SHARED_TEXT, line_list);
            void'(parse_for(line_list, "shared.conf", reading, fault_list));
            table_ = reading.givens;
            banner({"its givens, read for ", joined(reading.variant_set, "no variant")});
            show(table_.tree());
            $display("variants declared: %s", joined(table_.variants(), "none"));
            plain = new();
            plain.add_str("test", "test-a.py");
            plain.add_str("choice", "fast");
            reading = reading_for(name);
            reading.given.push_back(table_);
            reading.given.push_back(plain);
            parsed_for("handed in, with {test, choice}, read for ", USING_TEXT, reading);
            table_.free();
            plain.free();
        end
        parsed("nothing handed in", USING_TEXT);
        reading = reading_for();
        lines("a: 1\n", line_list);
        void'(parse_for(line_list, "f.hocon", reading, fault_list));
        banner("a text without givens");
        if (reading.givens == null) $display("None");
        else                        $display("a table");
    endfunction

    virtual task play(string choice);
        // RETURN: nothing; the choice 'choice' ran.
        case (choice)
            "positions": test_positions();
            "symbol-tables":   test_symbol_tables();
        endcase
    endtask
endclass

module test_access;
    initial begin
        Test test = new();
        test.run();
    end
endmodule
