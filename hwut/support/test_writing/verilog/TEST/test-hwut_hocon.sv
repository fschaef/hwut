// @hwut {
//     title:      "HOCON parser: subset (A), annotated tree"
//     build      { framework: "make", target: "%.exe"
//                  caps { platform { linux { memory_mb: 2048 } } } }
//     choices {
//         comments  { features: ["test_writing_support.verilog.hocon"] }
//         own-keys  { features: ["test_writing_support.verilog.hocon"] }
//         named     { features: ["test_writing_support.verilog.hocon"] }
//         binding   { features: ["test_writing_support.verilog.hocon"] }
//         paths     { features: ["test_writing_support.verilog.hocon"] }
//         derived   { features: ["test_writing_support.verilog.hocon"] }
//         escapes   { features: ["test_writing_support.verilog.hocon"] }
//         operators { features: ["test_writing_support.verilog.hocon"] }
//         range     { features: ["test_writing_support.verilog.hocon"] }
//         template  { features: ["test_writing_support.verilog.hocon"] }
//         faults    { features: ["test_writing_support.verilog.hocon"] }
//         fuzz      { features: ["test_writing_support.verilog.hocon"] }
//         numbers   { features: ["test_writing_support.verilog.hocon"] }
//         oneline   { features: ["test_writing_support.verilog.hocon"] }
//         positions { features: ["test_writing_support.verilog.hocon"] }
//         quoting   { features: ["test_writing_support.verilog.hocon"] }
//         refused   { features: ["test_writing_support.verilog.hocon"] }
//         scalars   { features: ["test_writing_support.verilog.hocon"] }
//         structure { features: ["test_writing_support.verilog.hocon"] }
//         triple    { features: ["test_writing_support.verilog.hocon"] }
//         unclosed  { features: ["test_writing_support.verilog.hocon"] }
//     }
//     interactive: true
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// PURPOSE: The SystemVerilog port of 'python/TEST/test-hwut_hocon.py', choice
//          for choice, held against its GOOD files by '.link'. A value prints
//          as Python's '%r (type)' prints it; the fuzz draws the same edits
//          from the same seed ('deterministic_random') and bounds every parse
//          by a timer.
// _____________________________________________________________________________
import hwut_runner::*;
import hwut_pytext::*;
import hwut_hocon::*;
import deterministic_random::*;

class Test extends HwutRunner;
    localparam int FUZZ_INPUT_N = 3000;
    localparam int FUZZ_BOUND_US = 500000;      // one parse takes well under a millisecond

    function new();
        // RETURN: the runner of this test.
        super.new("HOCON parser: subset (A), annotated tree;",
                  '{"scalars", "numbers", "quoting", "structure", "oneline", "comments", "refused",
                    "triple", "unclosed", "fuzz", "faults", "positions", "range", "escapes",
                    "operators", "template", "derived", "own-keys", "named", "binding", "paths"});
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
            "k: nihil\n",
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
            "c: -0rX\n"});
        parsed("a sign standing apart from its digits", {"a: - 0.12\n",
            "b: + 7\n",
            "c: - 0xFF\n",
            "d: - -1.5e3\n"});
        parsed("what spells no number is a string, and carries quotes", {"a: 1.2.3\n",
            "b: 0x\n",
            "c: 0b012\n",
            "d: 1__0\n",
            "e: 0rIIII\n",
            "f: 0rVX\n"});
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

    function void test_refused();
        // RETURN: nothing; the choice 'refused' of the Python test.
        parsed("refused, each by name", {"include \"other.conf\"\n",
            "\"include\": \"a.conf\"\n",
            "a: ${outside.value}\n",
            "b += appended\n",
            "d: survives\n"});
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
        //  WHAT A TYPO IS MADE OF: the characters HOCON gives meaning to, a
        //  few that it refuses by name, and some ordinary ones.
        string alphabet[$] = '{
            "{", "}", "[", "]", "\"", ",", "=", ":", "#", "/", "\\", "$", " ", "\n", "\t", "-", "+", ".",
            "e", "E", "0", "a", "\"\"\"", "${", "//", "+="};
        DeterministicStream stream = new(4711);
        int                 clean = 0, with_faults = 0, hang = 0, exception = 0;
        string              first_hang = "";
        bit                 first_hang_f = 0;
        for (int k = 0; k < FUZZ_INPUT_N; k++) begin
            string     text = mutated(stream, stream.select(seed_list), alphabet);
            SourceLine line_list[$] = {};
            Fault      fault_list[$] = {};
            bit        hang_f;
            ObjectNode document;
            lines(text, line_list);
            document = parse_bounded(line_list, "f.hocon", fault_list, FUZZ_BOUND_US, hang_f);
            if (hang_f) begin
                hang += 1;
                if (!first_hang_f) begin first_hang = text; first_hang_f = 1; end
            end
            else if (fault_list.size()) with_faults += 1;
            else                        clean += 1;
        end
        banner($sformatf("%0d mutated headers", FUZZ_INPUT_N));
        $display("    %s %0d", padded("clean", 12), clean);
        $display("    %s %0d", padded("with faults", 12), with_faults);
        $display("    %s %0d", padded("hang", 12), hang);
        $display("    %s %0d", padded("exception", 12), exception);     // SystemVerilog raises nothing: always 0
        if (first_hang_f) begin
            $display("FIRST HANG:");
            $display("%s", first_hang);
        end
    endfunction

    function void test_positions();
        // RETURN: nothing; offsets carried: the same text reported at its
        //         place in a larger file, as an unwrapped header would be.
        string text = {"hwut {\n", "    title: \"T\"\n", "}"};
        parsed("plain: as its own file", text);
        parsed("offset: same text, region begins at line 40, 3 columns stripped", text, 39, 3);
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
            "adr_hsync: !\"{vga_base} + 0x10\"\n",
            "adr_vsync: !\"{vga_base} + 0x14\"\n",
            "stride:    !\"{vga_base} + 4 * (2 + 1)\"\n",
            "seconds:   !\"5 * 60 * 60\"\n",
            "negative:  !\"-(1 + 2) * - 0rIII\"\n",
            "pattern:   !\"0xFFFF_FFFF_FFFF_FFFF + 2\"\n",
            "list:      [!\"1 + 1\", !\"{adr_vsync} - {adr_hsync}\"]\n"});
        parsed("the ends of 64-bit signed: reached, and left", {"max:  9223372036854775807\n",
            "a: !\"{max}\"\n",
            "b: !\"{max} + 1\"\n",
            "c: !\"- {max} - 1\"\n",
            "d: !\"- {max} - 2\"\n",
            "e: !\"{max} * 2\"\n",
            "f: !\"- 0x8000_0000_0000_0000\"\n"});
        parsed("faults: each at its place", {"text: \"x\"\n",
            "flag: true\n",
            "a: !\"10 / 2\"\n",
            "b: !\"1.5 + 1\"\n",
            "c: !\"{text} + 1\"\n",
            "d: !\"{flag} + 1\"\n",
            "e: !\"{nowhere}\"\n",
            "f: !\"\"\n",
            "g: !\"1 +\"\n",
            "h: !\"(1 + 2\"\n",
            "i: !\"1 2\"\n",
            "j: !\"0x\"\n",
            "k: !\"1 + 1\n",
            "l: 1\n"});
    endfunction

    function void test_ownkeys();
        // RETURN: nothing; the choice 'own-keys' of the Python test.
        parsed("named below; no entry of the object", {"private {\n",
            "    root: \"/opt/rig\"\n",
            "    base: 0x4000_0000\n",
            "    log:  $\"{root}/log\"\n",
            "}\n",
            "title: $\"{root} probe\"\n",
            "hsync: !\"{base} + 0x10\"\n",
            "caps { deep: $\"{log}/deep\" }\n"});
        parsed("an entry of the object stands before its private key", {"private { x: \"private\" }\n",
            "x: \"entry\"\n",
            "y: $\"{x}\"\n"});
        parsed("seen from inside the object only; stated above only", {"a: $\"{later}\"\n",
            "private { later: \"now\" }\n",
            "inner { private { own: \"mine\" } }\n",
            "b: $\"{own}\"\n"});
        parsed("no braces: a fault; a second block describes further keys", {"private: 5\n",
            "private { a: \"1\" }\n",
            "private { b: \"2\" }\n",
            "c: $\"{a}\"\n",
            "d: $\"{b}\"\n"});
    endfunction

    function void test_named();
        // RETURN: nothing; the choice 'named' of the Python test.
        parsed("in quotes: template, text of several lines, expression", {"\"shop.sh report\": \"red\"\n",
            "\"base addr\": 0x20\n",
            "base: 0x10\n",
            "a: $\"{\"shop.sh report\"} failed\"\n",
            "b: !\"{\"base addr\"} + {base}\"\n",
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
            "b: !\"{caps.deep.n} * 2\"\n",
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
            "h: !\"{\"k\"} + 1\"\n",
            "i: $\"{\"k}\"\n",
            "j: !\"{\"k} + 1\"\n"});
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
        parsed("private: a second block and a path describe further keys", {"private { r: \"R\" }\n",
            "private { s: \"S\" }\n",
            "private.t: \"T\"\n",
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
            "scalars":   test_scalars();
            "numbers":   test_numbers();
            "quoting":   test_quoting();
            "structure": test_structure();
            "oneline":   test_oneline();
            "comments":  test_comments();
            "refused":   test_refused();
            "triple":    test_triple();
            "unclosed":  test_unclosed();
            "fuzz":      test_fuzz();
            "faults":    test_faults();
            "positions": test_positions();
            "range":     test_range();
            "escapes":   test_escapes();
            "operators": test_operators();
            "template":  test_template();
            "derived":   test_derived();
            "own-keys":  test_ownkeys();
            "named":    test_named();
            "binding":  test_binding();
            "paths":    test_paths();
        endcase
    endtask
endclass

module test_hwut_hocon;
    initial begin
        Test test = new();
        test.run();
    end
endmodule
