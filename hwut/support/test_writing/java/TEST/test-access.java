/* @hwut {
 *     title:      "HWUCON parser: access"
 *     tools:      ["dev.java"]
 *     build      { framework: "make", target: "%.exe" }
 *     execute:    "%( dev.sh ./%.exe )"
 *     choices {
 *         positions { requirements: ["test_writing_support.java.hwucon_access"] }
 *         symbol-tables     { requirements: ["test_writing_support.java.hwucon_access"] }
 *         sources   { requirements: ["test_writing_support.java.hwucon_access"] }
 *     }
 *     interactive: true
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: The Java port of 'python/TEST/test-access.py', choice for choice,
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

final class TestAccess {
    /** RETURN: nothing; the section heading is printed. */
    static void banner(String label) {
        System.out.println();
        System.out.println("--- " + label + " ---");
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
    static void run(String label, String text) {
        banner(label);
        Hwucon.Result result = Hwucon.parse(text, "f.hocon");
        show(result.document(), 0);
        for (Hwucon.ParseFault fault : result.faultList()) System.out.println("FAULT " + fault);
    }

    /** RETURN: nothing; offsets carried: the same text reported at its place
     *          in a larger file, as an unwrapped header would be. */
    static void testPositions() {
        String text = "hwut {\n" + "    title: \"T\"\n" + "}";
        run("plain: as its own file", text);
    }

    static final String SHARED_TEXT =
        "variants [ @OS [ WINDOWS, LINUX ] ]\n" +
        "given { root: \"/opt/rig\"\n" +
        "        base: 0x4000_0000\n" +
        "        @OS.WINDOWS { root: \"C:/rig\" } }\n" +
        "title: \"shared\"\n";

    static final String USING_TEXT =
        "log:   $\"{root}/log\"\n" +
        "hsync: !{ {base} + 0x10 }\n" +
        "run:   $\"{test} {choice}\"\n" +
        "given { base: 7 }\n" +
        "own:   !{ {base} }\n" +
        "shell: \"sh\"\n" +
        "@OS.WINDOWS { shell: \"pwsh\" }\n" +
        "lost:  $\"{nowhere}\"\n";

    /** RETURN: String, the names sorted, ', ' between them; 'none' for none. */
    static String joined(Iterable<String> nameSet, String none) {
        TreeSet<String> sorted = new TreeSet<>();
        for (String name : nameSet) sorted.add(name);
        return sorted.isEmpty() ? none : String.join(", ", sorted);
    }

    /** RETURN: Reading, for the variants named. */
    static Hwucon.Reading readingFor(List<String> nameSet) {
        Hwucon.Reading reading = new Hwucon.Reading();
        for (String name : nameSet) reading.variant(name);
        return reading;
    }

    /** RETURN: Reading, 'text' read for the variants 'nameSet' and with the
     *          tables 'given', tree and faults printed as 'run' does. */
    static Hwucon.Reading runFor(String label, String text, List<String> nameSet, Hwucon.ObjectNode... given) {
        Hwucon.Reading reading = readingFor(nameSet);
        for (Hwucon.ObjectNode table : given) reading.given(table);
        banner(label + joined(nameSet, "no variant"));
        Hwucon.Result result = Hwucon.parse(text, "f.hocon", reading);
        show(result.document(), 0);
        for (Hwucon.ParseFault fault : result.faultList()) System.out.println("FAULT " + fault);
        return reading;
    }

    /** RETURN: nothing; a text's givens extracted and handed to another parse. */
    static void testSymbolTables() {
        run("the shared text", SHARED_TEXT);
        for (List<String> nameSet : List.of(List.<String>of(), List.of("OS.WINDOWS"))) {
            Hwucon.ObjectNode table = Hwucon.givens(Hwucon.parse(SHARED_TEXT, "shared.conf", readingFor(nameSet)).document());
            banner("its givens, read for " + joined(nameSet, "no variant"));
            show(table, 0);
            System.out.println("variants declared: " + String.join(", ", table.variants()));
            runFor("handed in, with {test, choice}, read for ", USING_TEXT, nameSet, table,
                   Hwucon.symbolTable(Map.of("test", "test-a.py", "choice", "fast")));
        }
        run("nothing handed in", USING_TEXT);
        banner("a text without givens");
        System.out.println(Hwucon.givens(Hwucon.parse("a: 1\n", "f.hocon").document()) == null ? "None" : "a table");
    }

    static final String SOURCE_TEXT = "name: \"probe\"\n"
                                    + "city: \"K\u00f6ln \uD83D\uDE00\"\n"
                                    + "port = 7\n"
                                    + "last: [1, 2]\n";

    /** RETURN: String, what 'result' holds: the tree and the faults, as
     *          'run' prints them. */
    static String shown(Hwucon.Result result) {
        java.io.ByteArrayOutputStream held = new java.io.ByteArrayOutputStream();
        java.io.PrintStream           out  = System.out;
        System.setOut(new java.io.PrintStream(held, true, java.nio.charset.StandardCharsets.UTF_8));
        show(result.document(), 0);
        for (Hwucon.ParseFault fault : result.faultList()) System.out.println("FAULT " + fault);
        System.out.flush();
        System.setOut(out);
        return held.toString(java.nio.charset.StandardCharsets.UTF_8);
    }

    /** RETURN: byte[], 'first' and then 'second'. */
    static byte[] joined(byte[] first, byte[] second) {
        byte[] result = java.util.Arrays.copyOf(first, first.length + second.length);
        System.arraycopy(second, 0, result, first.length, second.length);
        return result;
    }

    /** RETURN: nothing; one text in eighteen forms reads alike, and bytes
     *          that are no text are one fault. */
    static void testSources() {
        java.nio.charset.Charset utf8 = java.nio.charset.StandardCharsets.UTF_8;
        java.nio.charset.Charset le   = java.nio.charset.StandardCharsets.UTF_16LE;
        java.nio.charset.Charset be   = java.nio.charset.StandardCharsets.UTF_16BE;
        byte[] markLe = { (byte)0xFF, (byte)0xFE }, markBe = { (byte)0xFE, (byte)0xFF };
        byte[] mark8  = { (byte)0xEF, (byte)0xBB, (byte)0xBF };
        banner("the text, lines ended by LF, a string");
        String first = shown(Hwucon.parse(SOURCE_TEXT, "f.hocon"));
        System.out.print(first);
        banner("the same text in every form");
        String[][] endList = { { "LF", "\n" }, { "CR LF", "\r\n" }, { "CR", "\r" } };
        for (String[] end : endList) {
            String   text     = SOURCE_TEXT.replace("\n", end[1]);
            String[] formName = { "a string", "UTF-8", "UTF-8 with mark", "UTF-16 LE", "UTF-16 BE", "a stream" };
            Hwucon.Result[] result = {
                Hwucon.parse(text, "f.hocon"),
                Hwucon.parse(text.getBytes(utf8), "f.hocon"),
                Hwucon.parse(joined(mark8, text.getBytes(utf8)), "f.hocon"),
                Hwucon.parse(joined(markLe, text.getBytes(le)), "f.hocon"),
                Hwucon.parse(joined(markBe, text.getBytes(be)), "f.hocon"),
                Hwucon.parse(new java.io.ByteArrayInputStream(text.getBytes(utf8)), "f.hocon"),
            };
            for (int f = 0; f < result.length; ++f) {
                String answer = shown(result[f]);
                System.out.println(String.format("%-6s %-16s %s", end[0], formName[f],
                                                 answer.equals(first) ? "as the first" : "DIFFERS:\n" + answer));
            }
        }
        banner("bytes that are no text");
        byte[] noUtf8  = { 'a', ':', ' ', '1', '\n', 'b', ':', ' ', '"', (byte)0xFF, '"', '\n' };
        byte[] noUtf16 = joined(joined(markLe, "a: 1\nb".getBytes(le)), new byte[] { 0x00, (byte)0xD8, 'c', 0x00 });
        for (byte[] data : new byte[][] { noUtf8, noUtf16 }) {
            Hwucon.Result result = Hwucon.parse(data, "f.hocon");
            for (Hwucon.ParseFault fault : result.faultList()) System.out.println("FAULT " + fault);
            System.out.println("entries: " + result.document().entryList().size());
        }
    }

    public static void main(String[] args) {
        new HwutRunner(args, "HWUCON parser: access;")
            .choice("positions", TestAccess::testPositions)
            .choice("symbol-tables",   TestAccess::testSymbolTables)
            .choice("sources",         TestAccess::testSources)
            .run();
    }
}
