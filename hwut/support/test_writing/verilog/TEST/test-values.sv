// @hwut {
//     title:      "HWUCON parser: values"
//     build      { framework: "make", target: "%.exe"
//                  caps { toolbox { linux { memory_mb: 2048 } } } }
//     choices {
//         escapes   { requirements: ["test_writing_support.verilog.hwucon_values"] }
//         operators { requirements: ["test_writing_support.verilog.hwucon_values"] }
//         range     { requirements: ["test_writing_support.verilog.hwucon_values"] }
//         numbers   { requirements: ["test_writing_support.verilog.hwucon_values"] }
//         quoting   { requirements: ["test_writing_support.verilog.hwucon_values"] }
//         scalars   { requirements: ["test_writing_support.verilog.hwucon_values"] }
//         triple    { requirements: ["test_writing_support.verilog.hwucon_values"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// PURPOSE: The SystemVerilog port of 'python/TEST/test-values.py', choice for
//          choice, held against its GOOD files by '.link'. A value prints as
//          Python's '%r (type)' prints it.
// _____________________________________________________________________________
import hwut_runner::*;
import hwut_pytext::*;
import hwucon::*;
import deterministic_random::*;

class Test extends HwutRunner;
    function new();
        // RETURN: the runner of this test.
        super.new("HWUCON parser: values;",
                  '{"scalars", "numbers", "range", "quoting", "escapes", "triple", "operators"});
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

    function void test_scalars();
        // RETURN: nothing; the choice 'scalars' of the Python test.
        parsed("scalars", {"a: bare\n",
            "b: \"quoted \\\"x\\\" and \\n\"\n",
            "c: 42\n",
            "d: -3.14\n",
            "e: 1e-6\n",
            "f: true\n",
            "g: no\n",
            "h: make %.exe\n",
            "i: \"colon-bound\"\n",
            "j: null\n",
            "k: nihil\nm: True\nn: NULL\n",
            "l: \n"});
    endfunction

    function void test_numbers();
        // RETURN: nothing; the choice 'numbers' of the Python test.
        parsed("decimal, with sign and exponent", {"a: 42\n",
            "b: -0.12\n",
            "c: +7e212\n",
            "d: 6.02e23\n",
            "e: .5\n"});
        parsed("the visual helper enters no value", {"a: 1_000\n",
            "b: 7_000.5_5\n"});
        parsed("hexadecimal, binary, octal", {"a: 0xDEAD_BEEF\n",
            "b: 0b0111_11_01\n",
            "c: 0o3124\n",
            "d: 0XFF\n",
            "e: -0b1010\n"});
        parsed("roman", {"a: 0rIV\n",
            "b: 0rMCMLXXXIV\n",
            "c: -0rX\nd: 0rMMMCMXCIX\n"});
        parsed("a sign standing apart from its digits", {"a: - 0.12\n",
            "b: + 7\n",
            "c: - 0xFF\n",
            "d: - -1.5e3\n"});
        parsed("what spells no number is a string, and carries quotes", {"a: 1.2.3\n",
            "b: 0x\n",
            "c: 0b012\n",
            "d: 1__0\n",
            "e: 0rIIII\n",
            "f: 0rVX\ng: 0rMMMM\n"});
        parsed("no arithmetic: this language computes nothing", {"a: 5 - 1\n"});
    endfunction

    function void test_quoting();
        // RETURN: nothing; the choice 'quoting' of the Python test.
        parsed("quoted: blanks, comment markers and binders are content", {"a: \"make %.exe\"\n",
            "b: \"not # a comment\"\n",
            "c: \"x = y\"\n",
            "d: \"yes\"\n"});
        parsed("unquoted: refused, and shown in the quotes it wants", {"a: make\n",
            "b: strip.pype\n",
            "c: [one, two]\n",
            "d: 1\n"});
    endfunction

    function void test_triple();
        // RETURN: nothing; the choice 'triple' of the Python test.
        parsed("several lines: indentation and blank ends go", {"doc: \"\"\"\n",
            "    First line.\n",
            "\n",
            "      indented more\n",
            "    last line\n",
            "    \"\"\"\n",
            "after: 1\n"});
        parsed("on one line; beside another entry; in a list", {"a: \"\"\"one line\"\"\", b: 2\n",
            "c: [\"\"\"x\"\"\", \"y\"]\n"});
        parsed("as written: a quote, a backslash-n, a comment marker", {"a: \"\"\"says \"no\" \\n # not a comment\"\"\"\n"});
        parsed("never closed: a fault, at its beginning", {"a: 1\n",
            "b: \"\"\"open\n",
            "c: 2\n"});
    endfunction

    function void test_range();
        // RETURN: nothing; the choice 'range' of the Python test.
        parsed("decimal: the ends of 64-bit signed, and one beyond each", {"a: 9223372036854775807\n",
            "b: -9223372036854775808\n",
            "c: - 9223372036854775808\n",
            "d: 9223372036854775808\n",
            "e: -9223372036854775809\n"});
        parsed("hexadecimal, binary, octal: a 64-bit pattern, two's complement", {"a: 0xFFFF_FFFF_FFFF_FFFF\n",
            "b: 0x8000_0000_0000_0000\n",
            "c: 0x7FFF_FFFF_FFFF_FFFF\n",
            "d: - 0xFFFF_FFFF_FFFF_FFFF\n",
            "e: 0b1111111111111111111111111111111111111111111111111111111111111111\n",
            "f: 0o1777777777777777777777\n",
            "g: 0x1_0000_0000_0000_0000\n",
            "h: 0o2000000000000000000000\n",
            "i: -0x8000_0000_0000_0000\n"});
        parsed("float: beyond a double is a fault, never inf", {"a: 1.7976931348623157e308\n",
            "b: 1e999\n",
            "c: -1e999\n",
            "d: 1e-999\n"});
        begin
            SourceLine line_list[$] = {};
            Fault      fault_list[$] = {};
            ObjectNode document;
            banner("the unsigned reading");
            lines({"a: -1\n",
                  "b: 0x8000_0000_0000_0000\n",
                  "c: 42\n",
                  "d: 0\n",
                  "e: 9223372036854775807\n",
                  "f: 1.5\n",
                  "g: true\n",
                  "h: \"7\"\n"}, line_list);
            document = parse(line_list, "f.hocon", fault_list);
            foreach (document.entry_list[k]) begin
                ScalarNode node;
                $cast(node, document.entry_list[k].node);
                if (node.value_kind == INT)
                    $display("    %s  %s -> %0d", document.entry_list[k].key, node.value_repr(), node.as_unsigned64());
                else
                    $display("    %s  %s -> None", document.entry_list[k].key, node.value_repr());
            end
        end
    endfunction

    function void test_escapes();
        // RETURN: nothing; the choice 'escapes' of the Python test.
        parsed("the four escapes", {"a: \"tab\\there\"\n",
            "b: \"line\\nbreak\"\n",
            "c: \"say \\\"so\\\"\"\n",
            "d: \"back\\\\slash\"\n",
            "e: \"C:\\\\temp\"\n"});
        parsed("no escape: a fault at the backslash, the string refused", {"a: \"C:\\data\"\n",
            "b: \"x\\qy\"\n",
            "c: \"\\u00e9\"\n",
            "d: \"two \\a and \\b\"\n",
            "e: \"survives\"\n"});
        parsed("in a key", {"\"a\\qb\": 1\n",
            "c: 2\n"});
    endfunction

    function void test_operators();
        // RETURN: nothing; the choice 'operators' of the Python test.
        parsed("operator signs are no key", {"a: 5 - 1\n",
            "b: 5 - = 1\n",
            "c: 2 * 3\n",
            "+: 1\n",
            "--: 1\n",
            "d: 4\n"});
        parsed("a delimiter where a key stands", {": 1\n",
            "= 2\n",
            "e: 5\n"});
        parsed("a key may hold such signs among others", {"a-b: 1\n",
            "\"x+\": 2\n",
            "\"-\": 3\n"});
    endfunction

    virtual task play(string choice);
        // RETURN: nothing; the choice 'choice' ran.
        case (choice)
            "scalars":   test_scalars();
            "numbers":   test_numbers();
            "quoting":   test_quoting();
            "triple":    test_triple();
            "range":     test_range();
            "escapes":   test_escapes();
            "operators": test_operators();
        endcase
    endtask
endclass

module test_values;
    initial begin
        Test test = new();
        test.run();
    end
endmodule
