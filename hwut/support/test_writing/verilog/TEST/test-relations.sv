// @hwut {
//     title:      "HWUCON parser: relations"
//     build      { framework: "make", target: "%.exe"
//                  caps { toolbox { linux { memory_mb: 2048 } } } }
//     choices {
//         own-keys  { requirements: ["test_writing_support.verilog.hwucon_relations"] }
//         derived   { requirements: ["test_writing_support.verilog.hwucon_relations"] }
//         template  { requirements: ["test_writing_support.verilog.hwucon_relations"] }
//         relations         { requirements: ["test_writing_support.verilog.hwucon_relations"] }
//         relation-faults   { requirements: ["test_writing_support.verilog.hwucon_relations"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// PURPOSE: The SystemVerilog port of 'python/TEST/test-relations.py', choice
//          for choice, held against its GOOD files by '.link'. A value prints
//          as Python's '%r (type)' prints it.
// _____________________________________________________________________________
import hwut_runner::*;
import hwut_pytext::*;
import hwucon::*;
import deterministic_random::*;

class Test extends HwutRunner;
    localparam string RELATION_TEXT = {
        "variants [ @OS [ WINDOWS, LINUX, BSD, MACOS ] ]\n",
        "base:  [\"-Wall\"]\n",
        "extra: [\"-g\", \"-O0\"]\n",
        "all:   ~[ {base}, \"-O2\", {extra} ]\n",
        "none:  ~[]\n",
        "tool {\n",
        "    flags: ~[ {base}, \"-c\" ]\n",
        "    exe:   \"hwut\"\n",
        "    @OS.WINDOWS { flags: ~[ {flags}, \"/utf-8\" ], exe: $\"{exe}.exe\" }\n",
        "    license: \"free\"\n",
        "    shell:   \"sh\"\n",
        "    retries: 1\n",
        "    port:    !{ {retries} * 2 }\n",
        "    @OS.BSD   { shell: \"csh\", retries: 3, port: !{ {port} + 1 } }\n",
        "    @OS.LINUX : @OS.BSD { }\n",
        "    @OS.MACOS : @OS.LINUX { license: \"commercial\" }\n",
        "}\n",
        "env { PATH: \"/bin\" }\n",
        "@OS.WINDOWS { env { PATH: $\"{PATH};C:/rig\" } }\n"};

    localparam string RELATION_FAULT_TEXT = {
        "variants [ @OS [ WINDOWS, LINUX, BSD, MACOS, SOLARIS ], @CPU [ ARM ] ]\n",
        "n: 3\n",
        "a: ~[ {n} ]\n",
        "b: ~[ {nowhere} ]\n",
        "c: ~[ \"x\" \"y\" ]\n",
        "d: ~[ {d} ]\n",
        "t { k: 1\n",
        "    @OS.LINUX : @OS.BSD { k: 2 }\n",
        "    @OS.BSD { k: 3 }\n",
        "    @OS.WINDOWS : @CPU.ARM { k: 4 }\n",
        "    @OS.MACOS : { k: 5 }\n",
        "    @OS.SOLARIS { k: $\"{k}\", j: $\"{j}\" }\n",
        "    j: \"late\" }\n"};

    function new();
        // RETURN: the runner of this test.
        super.new("HWUCON parser: relations;",
                  '{"template", "derived", "own-keys", "relations", "relation-faults"});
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

    function void test_template();
        // RETURN: nothing; the choice 'template' of the Python test.
        parsed("names filled in, from the enclosing object outwards", {"root: \"/opt/gateway\"\n",
            "caps {\n",
            "    log:  $\"{root}/log\"\n",
            "    deep: $\"{log}/deep\"\n",
            "}\n",
            "plain: \"{root} stays as written\"\n",
            "brace: $\"{{root}} and }}\"\n",
            "esc:   $\"\\t{root}\\n\"\n",
            "list:  [$\"{root}/a\", \"{root}\"]\n"});
        parsed("several lines: laid out first, then filled in", {"two: \"x\\ny\"\n",
            "doc: $\"\"\"\n",
            "    head {two}\n",
            "      tail {{ok}}\n",
            "    \"\"\"\n"});
        parsed("faults: each at its place", {"port: 8080\n",
            "a: $\"{a}\"\n",
            "b: $\"{nowhere}\"\n",
            "c: $\"port {port}\"\n",
            "d: $\"lone } brace\"\n",
            "e: $\"{ root }\"\n",
            "f: $\"{open\"\n",
            "g: $\"{}\"\n",
            "h: $\"{-}\"\n",
            "$\"k\": 1\n",
            "later: \"L\"\n",
            "i: $\"{caps}\"\n",
            "caps { x: 1 }\n",
            "j: $\"{caps}\"\n"});
    endfunction

    function void test_derived();
        // RETURN: nothing; the choice 'derived' of the Python test.
        parsed("computed from keys above", {"vga_base:  0x4000_1000\n",
            "adr_hsync: !{ {vga_base} + 0x10 }\n",
            "adr_vsync: !{ {vga_base} + 0x14 }\n",
            "stride:    !{ {vga_base} + 4 * (2 + 1) }\n",
            "seconds:   !{ 5 * 60 * 60 }\n",
            "negative:  !{ -(1 + 2) * - 0rIII }\n",
            "pattern:   !{ 0xFFFF_FFFF_FFFF_FFFF + 2 }\n",
            "list:      [!{ 1 + 1 }, !{ {adr_vsync} - {adr_hsync} }]\n"});
        parsed("over several lines: a line end is a blank", {"base: 0x4000_0000\n",
            "adr:  !{\n",
            "          {base}\n",
            "        + 4 * ( 2\n",
            "              + 1 ) }\n",
            "next: !{ {\"adr\"} + 1 }, last: 1\n"});
        parsed("the ends of 64-bit signed: reached, and left", {"max:  9223372036854775807\n",
            "a: !{ {max} }\n",
            "b: !{ {max} + 1 }\n",
            "c: !{ - {max} - 1 }\n",
            "d: !{ - {max} - 2 }\n",
            "e: !{ {max} * 2 }\n",
            "f: !{ - 0x8000_0000_0000_0000 }\n"});
        parsed("faults: each at its place", {"text: \"x\"\n",
            "flag: true\n",
            "a: !{ 10 / 2 }\n",
            "b: !{ 1.5 + 1 }\n",
            "c: !{ {text} + 1 }\n",
            "d: !{ {flag} + 1 }\n",
            "e: !{ {nowhere} }\n",
            "f: !{}\n",
            "g: !{ 1 + }\n",
            "h: !{ (1 + 2 }\n",
            "i: !{ 1 2 }\n",
            "j: !{ 0x }\n",
            "k: !\"1 + 1\"\n",
            "l: !{ 1 + 1\n",
            "l: 1\n"});
    endfunction

    function void test_ownkeys();
        // RETURN: nothing; the choice 'own-keys' of the Python test.
        parsed("named below; no entry of the object", {"given {\n",
            "    root: \"/opt/rig\"\n",
            "    base: 0x4000_0000\n",
            "    log:  $\"{root}/log\"\n",
            "}\n",
            "title: $\"{root} probe\"\n",
            "hsync: !{ {base} + 0x10 }\n",
            "caps { deep: $\"{log}/deep\" }\n"});
        parsed("an entry of the object stands before its given key", {"given { x: \"given\" }\n",
            "x: \"entry\"\n",
            "y: $\"{x}\"\n"});
        parsed("seen from inside the object only; stated above only", {"a: $\"{later}\"\n",
            "given { later: \"now\" }\n",
            "inner { given { own: \"mine\" } }\n",
            "b: $\"{own}\"\n"});
        parsed("no braces: a fault; a second block describes further keys", {"given: 5\n",
            "given { a: \"1\" }\n",
            "given { b: \"2\" }\n",
            "c: $\"{a}\"\n",
            "d: $\"{b}\"\n"});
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

    function void test_relations();
        // RETURN: nothing; the choice 'relations' of the Python test.
        parsed_for("read for ", RELATION_TEXT, reading_for());
        parsed_for("read for ", RELATION_TEXT, reading_for("OS.WINDOWS"));
        parsed_for("read for ", RELATION_TEXT, reading_for("OS.BSD"));
        parsed_for("read for ", RELATION_TEXT, reading_for("OS.LINUX"));
        parsed_for("read for ", RELATION_TEXT, reading_for("OS.MACOS"));
    endfunction

    function void test_relation_faults();
        // RETURN: nothing; the choice 'relation-faults' of the Python test.
        parsed_for("faults, read for ", RELATION_FAULT_TEXT, reading_for());
        parsed_for("faults, read for ", RELATION_FAULT_TEXT, reading_for("OS.LINUX"));
        parsed_for("faults, read for ", RELATION_FAULT_TEXT, reading_for("OS.WINDOWS"));
        parsed_for("faults, read for ", RELATION_FAULT_TEXT, reading_for("OS.SOLARIS"));
    endfunction


    virtual task play(string choice);
        // RETURN: nothing; the choice 'choice' ran.
        case (choice)
            "template":  test_template();
            "derived":   test_derived();
            "own-keys":  test_ownkeys();
            "relations":       test_relations();
            "relation-faults": test_relation_faults();
        endcase
    endtask
endclass

module test_relations;
    initial begin
        Test test = new();
        test.run();
    end
endmodule
