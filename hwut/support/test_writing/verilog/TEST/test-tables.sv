// @hwut {
//     title:      "HWUCON parser: folded tables"
//     build      { framework: "make", target: "%.exe"
//                  caps { toolbox { linux { memory_mb: 2048 } } } }
//     choices {
//         reads      { requirements: ["test_writing_support.verilog.hwucon_tables"] }
//         "variants" { requirements: ["test_writing_support.verilog.hwucon_tables"] }
//         faults     { requirements: ["test_writing_support.verilog.hwucon_tables"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// PURPOSE: FOLDED TABLES, the one subject of this page (ruled 2026-12-25:
//          tests are grouped by subject, in every language): the SystemVerilog port of
//          'python/TEST/test-tables.py', choice for choice, held against its
//          GOOD files by '.link'.
// _____________________________________________________________________________
import hwut_runner::*;
import hwut_pytext::*;
import hwucon::*;

class Test extends HwutRunner;
    localparam string TABLE_TEXT = {
        "variants [ @OS [ LINUX, WINDOWS ], @T [ TCP ] ]\n",
        "given { root: \"/opt\", one: 1, base: [ \"-g\" ] }\n",
        "address [ street, house_number, zip, country ] {\n",
        "    \"Heinz\": [ \"Normalstreet\", 5,    89123, \"West Carolina\" ]\n",
        "    \"Otto\":  [ \"Otherstreet\",  4711, 64021, \"East Cologne\"  ]\n",
        "}\n",
        "person [ name, parents ]: [\n",
        "    [ \"Gerald\", \"Erwin&Marry\"  ]\n",
        "    [ \"Claire\", \"Klaus&Martha\" ]\n",
        "]\n",
        "line [ a, b ]: { r: [ 1, 2 ], s: [ 3, 4 ] }\n",
        "wide [ a      # the first\n",
        "       b ] {\n",
        "    r: [ 1,    # one\n",
        "         \"\303\274\" ]   // two\n",
        "}\n",
        "kind [ dir, log, n, m, flags, sub, none ] {\n",
        "    r: [ \"rig\", $\"{root}/{dir}/log\", 0x10, !{ {n} + {one} }, ~[ {base}, \"-c\" ], { x: 1, y: [ 2 ] }, null ]\n",
        "}\n",
        "name [ \"a.b\", c.d, c.e, \"given\" ] {\n",
        "    x.y:   [ 1, 2, 3, 4 ]\n",
        "    \"x.y\": [ 5, 6, 7, 8 ]\n",
        "}\n",
        "more [ a ] { r: [ 1 ] }\n",
        "more [ b ] { r: [ 2 ] }\n",
        "more { r { c: 3 }, s: 4 }\n",
        "empty [ a ] { }\n",
        "none [ a ]: [ ]\n",
        "deep { y.z [ a ] { r: [ 1 ] } }\n",
        "tool [ exe, call ] {\n",
        "    cc: [ \"gcc\", $\"{exe} -c\" ]\n",
        "    ld: [ \"ld\",  $\"{exe} -o\" ]\n",
        "}\n",
        "box {\n",
        "    @OS.WINDOWS { early { cc { exe: \"cl\" } } }\n",
        "    early [ exe, call ] {\n",
        "        cc: [ \"gcc\", $\"{exe} -c\" ]\n",
        "    }\n",
        "}\n",
        "both [ exe, n ] {\n",
        "    cc: [ \"gcc\", 1 ]\n",
        "    ld: [ \"ld\",  2 ]\n",
        "}\n",
        "nest [ exe, n ] { cc: [ \"gcc\", 1 ] }\n",
        "rows [ a, b ]: [ [ 1, 2 ], [ 3, 4 ] ]\n",
        "cell [ a, sub ] {\n",
        "    r: [ 1, { x: 1\n",
        "              @OS.WINDOWS { x: 2 } } ]\n",
        "}\n",
        "@OS.WINDOWS {\n",
        "    tool { cc { exe: $\"{exe}.exe\" } }\n",
        "    both [ exe ] {\n",
        "        cc: [ \"cl\" ]\n",
        "        ld: [ $\"{exe}.exe\" ]\n",
        "    }\n",
        "    nest { cc { exe: \"cl\", n: 2 } }\n",
        "    @T.TCP { nest { cc { n: 3 } } }\n",
        "    rows [ a, b ]: [ [ 5, 6 ] ]\n",
        "}\n",
        "end: true\n"};

    localparam string TABLE_FAULT_TEXT = {
        "variants [ @OS [ LINUX, WINDOWS ] ]\n",
        "# a column twice\n",
        "t01 [ a, a ] {\n",
        "  r: [ 1, 2 ]\n",
        "  s: [ 3, 4 ]\n",
        "}\n",
        "ok01: true\n",
        "# two columns, one member\n",
        "t02 [ a, a.b ] {\n",
        "  r: [ 1, 2 ]\n",
        "}\n",
        "ok02: true\n",
        "# the same, the longer first\n",
        "t03 [ a.b.c, a.b ] {\n",
        "  r: [ 1, 2 ]\n",
        "}\n",
        "ok03: true\n",
        "# a column that is no path\n",
        "t04 [ a..b, c ] {\n",
        "  r: [ 1, 2 ]\n",
        "}\n",
        "ok04: true\n",
        "# a word of the language\n",
        "t05 [ given, b ] {\n",
        "  r: [ 1, 2 ]\n",
        "}\n",
        "ok05: true\n",
        "# junk behind a column\n",
        "t06 [ a \"b\", c ] {\n",
        "  r: [ 1, 2 ]\n",
        "}\n",
        "ok06: true\n",
        "# no column\n",
        "t07 [ ] {\n",
        "  r: [ ]\n",
        "}\n",
        "ok07: true\n",
        "# a cell missing\n",
        "t08 [ a, b, c ] {\n",
        "  r: [ 1 ]\n",
        "  s: [ 2, 3, 4 ]\n",
        "}\n",
        "ok08: true\n",
        "# cells too many\n",
        "t09 [ a ] {\n",
        "  r: [ 1, 2, 3 ]\n",
        "  s: [ 4 ]\n",
        "}\n",
        "ok09: true\n",
        "# a cell that is no value\n",
        "t10 [ a, b ] {\n",
        "  r: [ yes, 1 ]\n",
        "  s: [ 2, \"x ]\n",
        "  u: [ 3, 4 ]\n",
        "}\n",
        "ok10: true\n",
        "# a blank separates no cells\n",
        "t11 [ a, b ] {\n",
        "  r: [ 1 2, 3 ]\n",
        "}\n",
        "ok11: true\n",
        "# a cell with a key\n",
        "t12 [ a, b ] {\n",
        "  r: [ 1, b: 2 ]\n",
        "}\n",
        "ok12: true\n",
        "# a cell names one behind it\n",
        "t13 [ a, b ] {\n",
        "  r: [ $\"{b}\", \"x\" ]\n",
        "}\n",
        "ok13: true\n",
        "# a row does not end\n",
        "t14 [ a, b ] {\n",
        "  r: [ 1, 2\n",
        "  s: [ 3, 4 ]\n",
        "}\n",
        "ok14: true\n",
        "# a row of a list does not end\n",
        "t15 [ a ]: [\n",
        "  [ 1\n",
        "  [ 2 ]\n",
        "]\n",
        "ok15: true\n",
        "# a row before the brace\n",
        "t16 [ a ] { r: [ 1 }\n",
        "ok16: true\n",
        "# a row twice\n",
        "t17 [ a ] {\n",
        "  r: [ 1 ]\n",
        "  r: [ 2 ]\n",
        "}\n",
        "ok17: true\n",
        "# a row written as an object\n",
        "t18 [ a ] {\n",
        "  r { a: 1 }\n",
        "  s: { a: 1\n",
        "  }\n",
        "  u: [ 1 ]\n",
        "}\n",
        "ok18: true\n",
        "# a row that is a value\n",
        "t19 [ a ] {\n",
        "  r: 1\n",
        "  s: [ 2 ]\n",
        "}\n",
        "ok19: true\n",
        "# the same in a list\n",
        "t20 [ a ]: [\n",
        "  { a: 1 }\n",
        "  1\n",
        "  [ 2 ]\n",
        "]\n",
        "ok20: true\n",
        "# junk behind a row\n",
        "t21 [ a ]: [\n",
        "  [ 1 ] 5\n",
        "  [ 2 ]\n",
        "]\n",
        "ok21: true\n",
        "# a section between the rows\n",
        "t22 [ a ] {\n",
        "  r: [ 1 ]\n",
        "  @OS.WINDOWS { r {\n",
        "    a: 2 } }\n",
        "  s: [ 3 ]\n",
        "}\n",
        "ok22: true\n",
        "# a section in a row\n",
        "t23 [ a ] {\n",
        "  r: [ @OS.WINDOWS { a: 1 } ]\n",
        "}\n",
        "ok23: true\n",
        "# a section in a list of rows\n",
        "t24 [ a ]: [\n",
        "  @OS.WINDOWS { a: 1 }\n",
        "  [ 1 ]\n",
        "]\n",
        "ok24: true\n",
        "# a value stands under the name\n",
        "t25: 1\n",
        "t25 [ a ] {\n",
        "  r: [ 1 ]\n",
        "}\n",
        "ok25: true\n",
        "# the ':' of a list forgotten\n",
        "t26 [ \"a\", \"b\" ]\n",
        "ok26: true\n",
        "# the ':' before rows forgotten\n",
        "t27 [ a ] [ [ 1 ] ]\n",
        "ok27: true\n",
        "# a no-break space\n",
        "t28\302\240[ a,\302\240b ] {\n",
        "  r: [ 1,\302\2402 ]\n",
        "}\n",
        "ok28: true\n",
        "# what the table does not state\n",
        "o29 {\n",
        "  t29 [ a ] { r: [ 1 ] }\n",
        "  @OS.WINDOWS { t29 { r { b: 1 }, s { a: 1 } } }\n",
        "}\n",
        "ok29: true\n",
        "# a cell is a value, and stays one\n",
        "o30 {\n",
        "  t30 [ a ] { r: [ 1 ] }\n",
        "  @OS.WINDOWS { t30 { r { a { x: 1 } } } }\n",
        "}\n",
        "ok30: true\n",
        "# 'given' is no table\n",
        "given [ a ]\n",
        "ok31: true\n"};

    function new();
        // RETURN: the runner of this test.
        super.new("HWUCON parser: folded tables;", '{"reads", "variants", "faults"});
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

    function void test_reads();
        // RETURN: nothing; the choice 'reads' of the Python test.
        parsed_for("read for ", TABLE_TEXT, reading_for());
    endfunction

    function void test_variants();
        // RETURN: nothing; the choice 'variants' of the Python test.
        parsed_for("read for ", TABLE_TEXT, reading_for("OS.WINDOWS"));
        parsed_for("read for ", TABLE_TEXT, reading_for("OS.WINDOWS", "T.TCP"));
    endfunction

    function void test_faults();
        // RETURN: nothing; the choice 'faults' of the Python test.
        parsed_for("faults, read for ", TABLE_FAULT_TEXT, reading_for());
        parsed_for("faults, read for ", TABLE_FAULT_TEXT, reading_for("OS.WINDOWS"));
        parsed("the columns do not end", "t [ a, b");
    endfunction

    virtual task play(string choice);
        // RETURN: nothing; the choice 'choice' ran.
        case (choice)
            "reads":    test_reads();
            "variants": test_variants();
            "faults":   test_faults();
        endcase
    endtask
endclass

module test_tables;
    initial begin
        Test test = new();
        test.run();
    end
endmodule
