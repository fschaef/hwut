/* @hwut {
 *     title:      "HWUCON parser: values"
 *     tools:      ["dev.java", "dev.sh"]
 *     build      { framework: "make", target: "%.exe" }
 *     execute:    "$( %{call.sh} ./%.exe )"
 *     choices {
 *         escapes   { requirements: ["test_writing_support.java.hwucon_values"] }
 *         operators { requirements: ["test_writing_support.java.hwucon_values"] }
 *         range     { requirements: ["test_writing_support.java.hwucon_values"] }
 *         numbers   { requirements: ["test_writing_support.java.hwucon_values"] }
 *         quoting   { requirements: ["test_writing_support.java.hwucon_values"] }
 *         scalars   { requirements: ["test_writing_support.java.hwucon_values"] }
 *         triple    { requirements: ["test_writing_support.java.hwucon_values"] }
 *     }
 *     interactive: true
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: The Java port of 'python/TEST/test-values.py', choice for choice,
 *          held against its GOOD files by '.link'.
 * _____________________________________________________________________________
 */
import hwut.DeterministicStream;
import hwucon.Hwucon;
import hwut.HwutRunner;
import hwut.PyText;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

final class TestValues {
    /** RETURN: nothing; the section heading is printed. */
    static void banner(String label) {
        System.out.println();
        System.out.println("--- " + label + " ---");
    }

    /** RETURN: List of SourceLine, 'text' split at '\n', offsets applied
     *          uniformly. */
    static List<Hwucon.SourceLine> lines(String text, int lineOffset, int columnOffset) {
        List<Hwucon.SourceLine> result = new ArrayList<>();
        String[] part = text.split("\n", -1);
        for (int i = 0; i < part.length; ++i) result.add(new Hwucon.SourceLine(part[i], i + 1 + lineOffset, columnOffset));
        return result;
    }

    /** RETURN: nothing; the annotated tree printed, positions included. */
    static void show(Hwucon.Node node, int indent) {
        String pad = "    ".repeat(indent);
        if (node instanceof Hwucon.ObjectNode object) {
            System.out.println(pad + "{ at " + object.position());
            for (Hwucon.Entry entry : object.entryList()) {
                System.out.println(pad + "  key '" + entry.key() + "' at " + entry.keyPosition() + " ->");
                show(entry.node(), indent + 1);
            }
            System.out.println(pad + "}");
        } else if (node instanceof Hwucon.ListNode list) {
            System.out.println(pad + "[ at " + list.position());
            for (Hwucon.Node item : list.itemList()) show(item, indent + 1);
            System.out.println(pad + "]");
        } else if (node instanceof Hwucon.ScalarNode scalar) {
            System.out.println(pad + PyText.repr(scalar.value()) + " (" + PyText.typeName(scalar.value()) + ") at "
                               + scalar.position());
        }
    }

    /** RETURN: nothing; 'text' parsed, tree and faults printed. */
    static void run(String label, String text) { run(label, text, 0, 0); }

    /** RETURN: nothing; 'text' parsed with the offsets, tree and faults printed. */
    static void run(String label, String text, int lineOffset, int columnOffset) {
        banner(label);
        Hwucon.Result result = Hwucon.parse(lines(text, lineOffset, columnOffset), "f.hocon");
        show(result.document(), 0);
        for (Hwucon.ParseFault fault : result.faultList()) System.out.println("FAULT " + fault);
    }

    /** RETURN: nothing; every scalar shape. */
    static void testScalars() {
        run("scalars",
            "a: bare\n"
            + "b: \"quoted \\\"x\\\" and \\n\"\n"
            + "c: 42\n"
            + "d: -3.14\n"
            + "e: 1e-6\n"
            + "f: true\n"
            + "g: no\n"
            + "h: make %.exe\n"
            + "i: \"colon-bound\"\n"
            + "j: null\n"
            + "k: nihil\nm: True\nn: NULL\n"
            + "l: \n");
    }

    /** RETURN: nothing; every radix, the helper, and the split sign. */
    static void testNumbers() {
        run("decimal, with sign and exponent",
            "a: 42\n"
            + "b: -0.12\n"
            + "c: +7e212\n"
            + "d: 6.02e23\n"
            + "e: .5\n");
        run("the visual helper enters no value",
            "a: 1_000\n"
            + "b: 7_000.5_5\n");
        run("hexadecimal, binary, octal",
            "a: 0xDEAD_BEEF\n"
            + "b: 0b0111_11_01\n"
            + "c: 0o3124\n"
            + "d: 0XFF\n"
            + "e: -0b1010\n");
        run("roman",
            "a: 0rIV\n"
            + "b: 0rMCMLXXXIV\n"
            + "c: -0rX\nd: 0rMMMCMXCIX\n");
        run("a sign standing apart from its digits",
            "a: - 0.12\n"
            + "b: + 7\n"
            + "c: - 0xFF\n"
            + "d: - -1.5e3\n");
        run("what spells no number is a string, and carries quotes",
            "a: 1.2.3\n"
            + "b: 0x\n"
            + "c: 0b012\n"
            + "d: 1__0\n"
            + "e: 0rIIII\n"
            + "f: 0rVX\ng: 0rMMMM\n");
        run("no arithmetic: this language computes nothing",
            "a: 5 - 1\n");
    }

    /** RETURN: nothing; the quoted string, and the unquoted word. */
    static void testQuoting() {
        run("quoted: blanks, comment markers and binders are content",
            "a: \"make %.exe\"\n"
            + "b: \"not # a comment\"\n"
            + "c: \"x = y\"\n"
            + "d: \"yes\"\n");
        run("unquoted: refused, and shown in the quotes it wants",
            "a: make\n"
            + "b: strip.pype\n"
            + "c: [one, two]\n"
            + "d: 1\n");
    }

    /** RETURN: nothing; the text of several lines. */
    static void testTriple() {
        run("several lines: indentation and blank ends go",
            "doc: \"\"\"\n"
            + "    First line.\n"
            + "\n"
            + "      indented more\n"
            + "    last line\n"
            + "    \"\"\"\n"
            + "after: 1\n");
        run("on one line; beside another entry; in a list",
            "a: \"\"\"one line\"\"\", b: 2\n"
            + "c: [\"\"\"x\"\"\", \"y\"]\n");
        run("as written: a quote, a backslash-n, a comment marker",
            "a: \"\"\"says \"no\" \\n # not a comment\"\"\"\n");
        run("never closed: a fault, at its beginning",
            "a: 1\n"
            + "b: \"\"\"open\n"
            + "c: 2\n");
    }

    static void testRange() {
        run("decimal: the ends of 64-bit signed, and one beyond each",
            "a: 9223372036854775807\n"
            + "b: -9223372036854775808\n"
            + "c: - 9223372036854775808\n"
            + "d: 9223372036854775808\n"
            + "e: -9223372036854775809\n");
        run("hexadecimal, binary, octal: a 64-bit pattern, two's complement",
            "a: 0xFFFF_FFFF_FFFF_FFFF\n"
            + "b: 0x8000_0000_0000_0000\n"
            + "c: 0x7FFF_FFFF_FFFF_FFFF\n"
            + "d: - 0xFFFF_FFFF_FFFF_FFFF\n"
            + "e: 0b1111111111111111111111111111111111111111111111111111111111111111\n"
            + "f: 0o1777777777777777777777\n"
            + "g: 0x1_0000_0000_0000_0000\n"
            + "h: 0o2000000000000000000000\n"
            + "i: -0x8000_0000_0000_0000\n");
        run("float: beyond a double is a fault, never inf",
            "a: 1.7976931348623157e308\n"
            + "b: 1e999\n"
            + "c: -1e999\n"
            + "d: 1e-999\n");
        banner("the unsigned reading");
        Hwucon.Result result = Hwucon.parse(lines("a: -1\n"
                                              + "b: 0x8000_0000_0000_0000\n"
                                              + "c: 42\n"
                                              + "d: 0\n"
                                              + "e: 9223372036854775807\n"
                                              + "f: 1.5\n"
                                              + "g: true\n"
                                              + "h: \"7\"\n", 0, 0), "f.hocon");
        for (Hwucon.Entry entry : result.document().entryList()) {
            Object     value = ((Hwucon.ScalarNode) entry.node()).value();
            BigInteger u     = Hwucon.asUnsigned64(value);
            System.out.println("    " + entry.key() + "  " + PyText.repr(value) + " -> " + (u == null ? "None" : u.toString()));
        }
    }

    static void testEscapes() {
        run("the four escapes",
            "a: \"tab\\there\"\n"
            + "b: \"line\\nbreak\"\n"
            + "c: \"say \\\"so\\\"\"\n"
            + "d: \"back\\\\slash\"\n"
            + "e: \"C:\\\\temp\"\n");
        run("no escape: a fault at the backslash, the string refused",
            "a: \"C:\\data\"\n"
            + "b: \"x\\qy\"\n"
            + "c: \"\\u00e9\"\n"
            + "d: \"two \\a and \\b\"\n"
            + "e: \"survives\"\n");
        run("in a key",
            "\"a\\qb\": 1\n"
            + "c: 2\n");
    }

    static void testOperators() {
        run("operator signs are no key",
            "a: 5 - 1\n"
            + "b: 5 - = 1\n"
            + "c: 2 * 3\n"
            + "+: 1\n"
            + "--: 1\n"
            + "d: 4\n");
        run("a delimiter where a key stands",
            ": 1\n"
            + "= 2\n"
            + "e: 5\n");
        run("a key may hold such signs among others",
            "a-b: 1\n"
            + "\"x+\": 2\n"
            + "\"-\": 3\n");
    }

    public static void main(String[] args) {
        new HwutRunner(args, "HWUCON parser: values;")
            .choice("scalars",   TestValues::testScalars)
            .choice("numbers",   TestValues::testNumbers)
            .choice("quoting",   TestValues::testQuoting)
            .choice("triple",    TestValues::testTriple)
            .choice("range",    TestValues::testRange)
            .choice("escapes",  TestValues::testEscapes)
            .choice("operators",TestValues::testOperators)
            .run();
    }
}
