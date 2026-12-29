/* @hwut {
 *     title:      "HWUCON parser: access"
 *     tools:      ["dev.java", "dev.sh"]
 *     build      { framework: "make", target: "%.exe" }
 *     execute:    "$( %{call.sh} ./%.exe )"
 *     choices {
 *         positions { requirements: ["test_writing_support.java.hwucon_access"] }
 *         symbol-tables     { requirements: ["test_writing_support.java.hwucon_access"] }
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

    /** RETURN: nothing; offsets carried: the same text reported at its place
     *          in a larger file, as an unwrapped header would be. */
    static void testPositions() {
        String text = "hwut {\n" + "    title: \"T\"\n" + "}";
        run("plain: as its own file", text);
        run("offset: same text, region begins at line 40, 3 columns stripped", text, 39, 3);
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
        Hwucon.Result result = Hwucon.parse(lines(text, 0, 0), "f.hocon", reading);
        show(result.document(), 0);
        for (Hwucon.ParseFault fault : result.faultList()) System.out.println("FAULT " + fault);
        return reading;
    }

    /** RETURN: nothing; a text's givens extracted and handed to another parse. */
    static void testSymbolTables() {
        run("the shared text", SHARED_TEXT);
        for (List<String> nameSet : List.of(List.<String>of(), List.of("OS.WINDOWS"))) {
            Hwucon.ObjectNode table = Hwucon.givens(Hwucon.parse(lines(SHARED_TEXT, 0, 0), "shared.conf", readingFor(nameSet)).document());
            banner("its givens, read for " + joined(nameSet, "no variant"));
            show(table, 0);
            System.out.println("variants declared: " + String.join(", ", table.variants()));
            runFor("handed in, with {test, choice}, read for ", USING_TEXT, nameSet, table,
                   Hwucon.symbolTable(Map.of("test", "test-a.py", "choice", "fast")));
        }
        run("nothing handed in", USING_TEXT);
        banner("a text without givens");
        System.out.println(Hwucon.givens(Hwucon.parse(lines("a: 1\n", 0, 0), "f.hocon").document()) == null ? "None" : "a table");
    }

    public static void main(String[] args) {
        new HwutRunner(args, "HWUCON parser: access;")
            .choice("positions", TestAccess::testPositions)
            .choice("symbol-tables",   TestAccess::testSymbolTables)
            .run();
    }
}
