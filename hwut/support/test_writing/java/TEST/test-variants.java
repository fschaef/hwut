/* @hwut {
 *     title:      "HWUCON parser: variants"
 *     tools:      ["dev.java", "dev.sh"]
 *     build      { framework: "make", target: "%.exe" }
 *     execute:    "$( %{call.sh} ./%.exe )"
 *     choices {
 *         "variants"        { requirements: ["test_writing_support.java.hwucon_variants"] }
 *         variant-faults    { requirements: ["test_writing_support.java.hwucon_variants"] }
 *     }
 *     interactive: true
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: The Java port of 'python/TEST/test-variants.py', choice for
 *          choice, held against its GOOD files by '.link'.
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

final class TestVariants {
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

    static final String VARIANT_TEXT =
        "variants [\n" +
        "    @OS        [ WINDOWS [ 10 [ SERVER, DESKTOP ], 11 [ SERVER, DESKTOP ] ],\n" +
        "                 LINUX, MACOS, BSD, QNX ]\n" +
        "    @TRANSPORT [ TCP, UDP, CAN, MOST ]\n" +
        "]\n" +
        "# general first, the sections of an object at its end\n" +
        "env { PYTHON:  \"python3\"\n" +
        "      path:    [\"adm/tools\"]\n" +
        "      command: $\"{PYTHON} -m hwut\"\n" +
        "      @OS.WINDOWS { PYTHON: \"python\"\n" +
        "                    @OS.WINDOWS.10 { @OS.WINDOWS.10.SERVER  { PYTHON: \"py -3.9\" }\n" +
        "                                     @OS.WINDOWS.10.DESKTOP { PYTHON: \"py\" } } }\n" +
        "      @OS.LINUX   { path: [\"/usr/local/bin\"] } }\n" +
        "# an object in a section adapts the members it names, no more\n" +
        "greeting { x: \"Hi\", y: \"world\" }\n" +
        "@OS.WINDOWS { greeting { x: \"Hallo\" } }\n" +
        "line: $\"{greeting.x} {greeting.y}\"\n" +
        "# a section above the key it overrides\n" +
        "@OS.BSD { tmp: \"/var/tmp\" }\n" +
        "tmp: \"/tmp\"\n" +
        "log: $\"{tmp}/hwut.log\"\n" +
        "link { port: 5000, retries: 0\n" +
        "       @OS.BSD { @TRANSPORT.TCP { port: 7000 }\n" +
        "                 @TRANSPORT.UDP { port: 7001, retries: 3 } } }\n" +
        "# an object in a list; a given block\n" +
        "step: [ { run: \"make\", @OS.WINDOWS { run: \"nmake\" } }, { run: \"test\" } ]\n" +
        "given { root: \"/opt\"\n" +
        "        @OS.WINDOWS { root: \"C:/hwut\" } }\n" +
        "bin: $\"{root}/bin\"\n";

    static final String VARIANT_FAULT_TEXT =
        "variants [ @OS [ WINDOWS [ 10, 11 ], LINUX ], @TRANSPORT [ TCP, UDP ] ]\n" +
        "a: 1\n" +
        "@OS.WINDOWS.12 { a: 2 }\n" +
        "@WINDOWS { a: 2 }\n" +
        "@OS.WINDOWS a: 2\n" +
        "b { x: 0, @TRANSPORT.TCP { x: 1 }\n" +
        "          @OS.WINDOWS    { x: 2 } }\n" +
        "c { x: 0, @OS.LINUX { x: 1 }\n" +
        "          @OS.LINUX { x: 2 } }\n" +
        "d { x: 0, @OS.LINUX { @OS.WINDOWS.10 { x: 1 } } }\n" +
        "e { b { c: 0 }, @OS.WINDOWS { b.c: 1 }\n" +
        "                @OS.LINUX { given { p: 1 } } }\n" +
        "# a variant adapts what stands: no new key, an object as an object\n" +
        "g { x: 1, h { y: 2 } }\n" +
        "@OS.LINUX { g { z: 3, x { q: 1 }, h: 5, h2 { y: 4 } } }\n" +
        "variants [ @X [ Y ] ]\n" +
        "f { variants [ @X [ Y ] ] }\n" +
        "variants: 5\n";

    static final String DECLARATION_FAULT_TEXT =
        "variants [ @os [ windows ], OS [ A ], @B, @C [ D, D, @E ] ]\n";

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

    /** RETURN: nothing; one text read for no variant and three sets. */
    static void testVariants() {
        for (List<String> nameSet : List.of(List.<String>of(), List.of("OS.WINDOWS"),
                                            List.of("OS.WINDOWS", "OS.WINDOWS.10", "OS.WINDOWS.10.SERVER"),
                                            List.of("OS.BSD", "TRANSPORT.UDP")))
            System.out.println("triggered: " + joined(runFor("read for ", VARIANT_TEXT, nameSet).triggered(), "none"));
    }

    /** RETURN: nothing; the faults of sections and declarations, the sets refused. */
    static void testVariantFaults() {
        for (List<String> nameSet : List.of(List.<String>of(), List.of("OS.LINUX")))
            runFor("faults, read for ", VARIANT_FAULT_TEXT, nameSet);
        run("faults of a declaration", DECLARATION_FAULT_TEXT);
        for (List<String> nameSet : List.of(List.of("OS.WINDOWS", "OS.LINUX"), List.of("OS.WINDOWS.12"), List.of("WINDOWS"))) {
            banner("handed in: " + joined(nameSet, ""));
            try {
                Hwucon.parse(lines(VARIANT_FAULT_TEXT, 0, 0), "f.hocon", readingFor(nameSet));
                System.out.println("read");
            } catch (IllegalArgumentException error) { System.out.println("ValueError: " + error.getMessage()); }
        }
        banner("a text that declares nothing, read for OS.WINDOWS");
        Hwucon.Reading reading = readingFor(List.of("OS.WINDOWS"));
        Hwucon.Result  result  = Hwucon.parse(lines("a: 1\n", 0, 0), "f.hocon", reading);
        show(result.document(), 0);
        System.out.println("faults: " + result.faultList().size() + "; triggered: " + joined(reading.triggered(), "none"));
    }

    public static void main(String[] args) {
        new HwutRunner(args, "HWUCON parser: variants;")
            .choice("variants",        TestVariants::testVariants)
            .choice("variant-faults",  TestVariants::testVariantFaults)
            .run();
    }
}
