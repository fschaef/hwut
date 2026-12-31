// @hwut {
//     title:      "HWUCON parser: access"
//     build      { framework: "make", target: "%.exe"
//                  caps { memory_mb: 2048 } }
//     choices {
//         positions { requirements: ["test_writing_support.verilog_c_testbench.hwucon_access"] }
//         symbol-tables     { requirements: ["test_writing_support.verilog_c_testbench.hwucon_access"] }
//         sources   { requirements: ["test_writing_support.verilog_c_testbench.hwucon_access"] }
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
                  '{"positions", "symbol-tables", "sources"});
    endfunction

    function void banner(string label);
        // RETURN: nothing; the section heading is printed.
        $display("");
        $display("--- %s ---", label);
    endfunction

    function string shown(Node node, int indent = 0);
        // RETURN: the annotated tree as text, positions included.
        string     pad = "";
        string     result;
        ObjectNode object_;
        ListNode   list_;
        ScalarNode scalar;
        for (int i = 0; i < indent; i++) pad = {pad, "    "};
        if ($cast(object_, node)) begin
            result = $sformatf("%s{ at %s\n", pad, object_.position.to_string());
            foreach (object_.entry_list[i]) begin
                result = {result, $sformatf("%s  key '%s' at %s ->\n", pad, object_.entry_list[i].key,
                                            object_.entry_list[i].key_position.to_string()),
                          shown(object_.entry_list[i].node, indent + 1)};
            end
            return {result, pad, "}\n"};
        end
        if ($cast(list_, node)) begin
            result = $sformatf("%s[ at %s\n", pad, list_.position.to_string());
            foreach (list_.item_list[i]) result = {result, shown(list_.item_list[i], indent + 1)};
            return {result, pad, "]\n"};
        end
        void'($cast(scalar, node));
        return $sformatf("%s%s (%s) at %s\n", pad, scalar.value_repr(), scalar.type_name(), scalar.position.to_string());
    endfunction

    function void show(Node node);
        // RETURN: nothing; the annotated tree is printed, positions included.
        $write("%s", shown(node));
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

    function void test_positions();
        // RETURN: nothing; every key and value at its line and column.
        string text = {"hwut {\n", "    title: \"T\"\n", "}"};
        parsed("plain: as its own file", text);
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
        Fault      fault_list[$] = {};
        ObjectNode document;
        banner({label, joined(reading.variant_set, "no variant")});
        document = parse(text, "f.hocon", fault_list, reading);
        show(document);
        foreach (fault_list[i]) $display("FAULT %s", fault_list[i].to_string());
    endfunction

    function void test_symbol_tables();
        // RETURN: nothing; the choice 'symbol-tables' of the Python test.
        Reading     reading;
        SymbolTable table_;
        SymbolTable plain;
        string      name;
        Fault       fault_list[$] = {};
        parsed("the shared text", SHARED_TEXT);
        for (int i = 0; i < 2; i++) begin
            name    = i == 0 ? "" : "OS.WINDOWS";
            reading = reading_for(name);
            void'(parse(SHARED_TEXT, "shared.conf", fault_list, reading));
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
        void'(parse("a: 1\n", "f.hocon", fault_list, reading));
        banner("a text without givens");
        if (reading.givens == null) $display("None");
        else                        $display("a table");
    endfunction

    localparam string SOURCE_FILE = "test-access-sources.tmp";

    function string utf16(string text, bit big_f);
        // RETURN: the UTF-8 'text' as the bytes of UTF-16 in the order
        //         'big_f' says, behind its mark, TWO HEXADECIMAL DIGITS A
        //         BYTE: a string holds no U+0000.
        string result = big_f ? "feff" : "fffe";
        int    i = 0;
        while (i < text.len()) begin
            int lead   = text[i] & 8'hFF;
            int length = lead < 'h80 ? 1 : lead < 'hE0 ? 2 : lead < 'hF0 ? 3 : 4;
            int code   = length == 1 ? lead : lead & ('hFF >> (length + 1));
            int unit[$] = {};
            for (int k = 1; k < length; k++) code = (code << 6) | (text[i + k] & 'h3F);
            i += length;
            if (code < 'h10000) unit.push_back(code);
            else begin
                unit.push_back('hD800 + ((code - 'h10000) >> 10));
                unit.push_back('hDC00 + ((code - 'h10000) & 'h3FF));
            end
            foreach (unit[k])
                result = {result, big_f ? $sformatf("%02x%02x", unit[k] >> 8, unit[k] & 'hFF)
                                        : $sformatf("%02x%02x", unit[k] & 'hFF, unit[k] >> 8)};
        end
        return result;
    endfunction

    function string hex_of(string text);
        // RETURN: the bytes of 'text', two hexadecimal digits each.
        string result = "";
        for (int i = 0; i < text.len(); i++) result = {result, $sformatf("%02x", text[i] & 8'hFF)};
        return result;
    endfunction

    function int digit(byte c);
        // RETURN: the value of the hexadecimal digit 'c'.
        return c >= "a" ? c - "a" + 10 : c - "0";
    endfunction

    function ObjectNode parse_bytes(string hex, ref Fault fault_list[$]);
        // RETURN: the document of the bytes 'hex' spells, read as a stream:
        //         they are written to a file, and the file is read.
        int        stream = $fopen(SOURCE_FILE, "wb");
        ObjectNode document;
        for (int i = 0; i + 1 < hex.len(); i += 2) $fwrite(stream, "%c", 8'(16 * digit(hex[i]) + digit(hex[i + 1])));
        $fclose(stream);
        stream   = $fopen(SOURCE_FILE, "rb");
        document = parse_stream(stream, "f.hocon", fault_list);
        $fclose(stream);
        void'($system("rm -f test-access-sources.tmp"));
        return document;
    endfunction

    function string answer_of(ObjectNode document, ref Fault fault_list[$]);
        // RETURN: the tree and the faults, as 'parsed' prints them.
        string result = shown(document);
        foreach (fault_list[i]) result = {result, "FAULT ", fault_list[i].to_string(), "\n"};
        return result;
    endfunction

    function void test_sources();
        // RETURN: nothing; one text in eighteen forms reads alike, and bytes
        //         that are no text are one fault. A STRING OF SystemVerilog
        //         IS BYTES WITHOUT U+0000: "a string" and "UTF-8" are one
        //         and the same, UTF-16 and the stream come from a file.
        string     source       = {"name: \"probe\"\n",
                                   "city: \"K\303\266ln \360\237\230\200\"\n",
                                   "port = 7\n",
                                   "last: [1, 2]\n"};
        string     end_name[3]  = '{"LF", "CR LF", "CR"};
        string     end_[3]      = '{"\n", "\r\n", "\r"};
        string     form_name[6] = '{"a string", "UTF-8", "UTF-8 with mark", "UTF-16 LE", "UTF-16 BE", "a stream"};
        string     first, answer, text;
        Fault      fault_list[$] = {};
        ObjectNode document;
        banner("the text, lines ended by LF, a string");
        document = parse(source, "f.hocon", fault_list);
        first    = answer_of(document, fault_list);
        $write("%s", first);
        banner("the same text in every form");
        foreach (end_[e]) begin
            text = "";
            for (int i = 0; i < source.len(); i++) text = {text, source[i] == "\n" ? end_[e] : string'(source[i])};
            foreach (form_name[f]) begin
                case (f)
                    0, 1:    document = parse(text, "f.hocon", fault_list);
                    2:       document = parse({"\357\273\277", text}, "f.hocon", fault_list);
                    3:       document = parse_bytes(utf16(text, 0), fault_list);
                    4:       document = parse_bytes(utf16(text, 1), fault_list);
                    default: document = parse_bytes(hex_of(text), fault_list);
                endcase
                answer = answer_of(document, fault_list);
                if (answer == first) $display("%-6s %-16s as the first", end_name[e], form_name[f]);
                else                 $display("%-6s %-16s DIFFERS:\n%s", end_name[e], form_name[f], answer);
            end
        end
        banner("bytes that are no text");
        document = parse("a: 1\nb: \"\377\"\n", "f.hocon", fault_list);
        foreach (fault_list[i]) $display("FAULT %s", fault_list[i].to_string());
        $display("entries: %0d", document.entry_list.size());
        document = parse_bytes({utf16("a: 1\nb", 0), "00d8", "6300"}, fault_list);
        foreach (fault_list[i]) $display("FAULT %s", fault_list[i].to_string());
        $display("entries: %0d", document.entry_list.size());
    endfunction

    virtual task play(string choice);
        // RETURN: nothing; the choice 'choice' ran.
        case (choice)
            "positions": test_positions();
            "symbol-tables":   test_symbol_tables();
            "sources":         test_sources();
        endcase
    endtask
endclass

module test_access;
    initial begin
        Test test = new();
        test.run();
    end
endmodule
