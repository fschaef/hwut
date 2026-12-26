// @hwut {
//     title:      "HWUCON parser: variants"
//     build      { framework: "make", target: "%.exe"
//                  caps { toolbox { linux { memory_mb: 2048 } } } }
//     choices {
//         "variants"        { requirements: ["test_writing_support.verilog.hwucon_variants"] }
//         variant-faults    { requirements: ["test_writing_support.verilog.hwucon_variants"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// PURPOSE: The SystemVerilog port of 'python/TEST/test-variants.py', choice
//          for choice, held against its GOOD files by '.link'. A value prints
//          as Python's '%r (type)' prints it.
// _____________________________________________________________________________
import hwut_runner::*;
import hwut_pytext::*;
import hwucon::*;
import deterministic_random::*;

class Test extends HwutRunner;
    localparam string VARIANT_TEXT = {
        "variants [\n",
        "    @OS        [ WINDOWS [ 10 [ SERVER, DESKTOP ], 11 [ SERVER, DESKTOP ] ],\n",
        "                 LINUX, MACOS, BSD, QNX ]\n",
        "    @TRANSPORT [ TCP, UDP, CAN, MOST ]\n",
        "]\n",
        "# general first, the sections of an object at its end\n",
        "env { PYTHON:  \"python3\"\n",
        "      path:    [\"adm/tools\"]\n",
        "      command: $\"{PYTHON} -m hwut\"\n",
        "      @OS.WINDOWS { PYTHON: \"python\"\n",
        "                    @OS.WINDOWS.10 { @OS.WINDOWS.10.SERVER  { PYTHON: \"py -3.9\" }\n",
        "                                     @OS.WINDOWS.10.DESKTOP { PYTHON: \"py\" } } }\n",
        "      @OS.LINUX   { path: [\"/usr/local/bin\"] } }\n",
        "# an object in a section adapts the members it names, no more\n",
        "greeting { x: \"Hi\", y: \"world\" }\n",
        "@OS.WINDOWS { greeting { x: \"Hallo\" } }\n",
        "line: $\"{greeting.x} {greeting.y}\"\n",
        "# a section above the key it overrides\n",
        "@OS.BSD { tmp: \"/var/tmp\" }\n",
        "tmp: \"/tmp\"\n",
        "log: $\"{tmp}/hwut.log\"\n",
        "link { port: 5000, retries: 0\n",
        "       @OS.BSD { @TRANSPORT.TCP { port: 7000 }\n",
        "                 @TRANSPORT.UDP { port: 7001, retries: 3 } } }\n",
        "# an object in a list; a given block\n",
        "step: [ { run: \"make\", @OS.WINDOWS { run: \"nmake\" } }, { run: \"test\" } ]\n",
        "given { root: \"/opt\"\n",
        "        @OS.WINDOWS { root: \"C:/hwut\" } }\n",
        "bin: $\"{root}/bin\"\n"};

    localparam string VARIANT_FAULT_TEXT = {
        "variants [ @OS [ WINDOWS [ 10, 11 ], LINUX ], @TRANSPORT [ TCP, UDP ] ]\n",
        "a: 1\n",
        "@OS.WINDOWS.12 { a: 2 }\n",
        "@WINDOWS { a: 2 }\n",
        "@OS.WINDOWS a: 2\n",
        "b { x: 0, @TRANSPORT.TCP { x: 1 }\n",
        "          @OS.WINDOWS    { x: 2 } }\n",
        "c { x: 0, @OS.LINUX { x: 1 }\n",
        "          @OS.LINUX { x: 2 } }\n",
        "d { x: 0, @OS.LINUX { @OS.WINDOWS.10 { x: 1 } } }\n",
        "e { b { c: 0 }, @OS.WINDOWS { b.c: 1 }\n",
        "                @OS.LINUX { given { p: 1 } } }\n",
        "# a variant adapts what stands: no new key, an object as an object\n",
        "g { x: 1, h { y: 2 } }\n",
        "@OS.LINUX { g { z: 3, x { q: 1 }, h: 5, h2 { y: 4 } } }\n",
        "variants [ @X [ Y ] ]\n",
        "f { variants [ @X [ Y ] ] }\n",
        "variants: 5\n"};

    localparam string DECLARATION_FAULT_TEXT = {
        "variants [ @os [ windows ], OS [ A ], @B, @C [ D, D, @E ] ]\n"};

    function new();
        // RETURN: the runner of this test.
        super.new("HWUCON parser: variants;",
                  '{"variants", "variant-faults"});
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

    function void triggered_by(string name_0 = "", string name_1 = "", string name_2 = "");
        // RETURN: nothing; one reading of 'VARIANT_TEXT' and what triggered.
        Reading reading = reading_for(name_0, name_1, name_2);
        parsed_for("read for ", VARIANT_TEXT, reading);
        $display("triggered: %s", joined(reading.triggered, "none"));
    endfunction

    function void test_variants();
        // RETURN: nothing; the choice 'variants' of the Python test.
        triggered_by();
        triggered_by("OS.WINDOWS");
        triggered_by("OS.WINDOWS", "OS.WINDOWS.10", "OS.WINDOWS.10.SERVER");
        triggered_by("OS.BSD", "TRANSPORT.UDP");
    endfunction

    function void refused_for(Reading reading);
        // RETURN: nothing; why the reading is refused is printed.
        SourceLine line_list[$] = {};
        Fault      fault_list[$] = {};
        ObjectNode document;
        banner({"handed in: ", joined(reading.variant_set, "")});
        lines(VARIANT_FAULT_TEXT, line_list);
        document = parse_for(line_list, "f.hocon", reading, fault_list);
        if (document != null) $display("read");
        else                  $display("ValueError: %s", reading.error);
    endfunction

    function void test_variant_faults();
        // RETURN: nothing; the choice 'variant-faults' of the Python test.
        Reading    reading;
        SourceLine line_list[$] = {};
        Fault      fault_list[$] = {};
        parsed_for("faults, read for ", VARIANT_FAULT_TEXT, reading_for());
        parsed_for("faults, read for ", VARIANT_FAULT_TEXT, reading_for("OS.LINUX"));
        parsed("faults of a declaration", DECLARATION_FAULT_TEXT);
        refused_for(reading_for("OS.LINUX", "OS.WINDOWS"));
        refused_for(reading_for("OS.WINDOWS.12"));
        refused_for(reading_for("WINDOWS"));
        banner("a text that declares nothing, read for OS.WINDOWS");
        reading = reading_for("OS.WINDOWS");
        lines("a: 1\n", line_list);
        show(parse_for(line_list, "f.hocon", reading, fault_list));
        $display("faults: %0d; triggered: %s", fault_list.size(), joined(reading.triggered, "none"));
    endfunction

    virtual task play(string choice);
        // RETURN: nothing; the choice 'choice' ran.
        case (choice)
            "variants":        test_variants();
            "variant-faults":  test_variant_faults();
        endcase
    endtask
endclass

module test_variants;
    initial begin
        Test test = new();
        test.run();
    end
endmodule
