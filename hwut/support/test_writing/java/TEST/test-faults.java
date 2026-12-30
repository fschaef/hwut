/* @hwut {
 *     title:      "HWUCON parser: faults"
 *     tools:      ["dev.java"]
 *     build      { framework: "make", target: "%.exe" }
 *     execute:    "%( dev.sh ./%.exe )"
 *     choices {
 *         faults    { requirements: ["test_writing_support.java.hwucon_faults"] }
 *         fuzz      { requirements: ["test_writing_support.java.hwucon_faults"] }
 *         room      { requirements: ["test_writing_support.java.hwucon_faults"] }
 *         refused   { requirements: ["test_writing_support.java.hwucon_faults"] }
 *         unclosed  { requirements: ["test_writing_support.java.hwucon_faults"] }
 *     }
 *     interactive: true
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: The Java port of 'python/TEST/test-faults.py', choice for
 *          choice, held against its GOOD files by '.link'. 'fuzz' draws its
 *          3000 mutations from the same seed as Python, draw for draw, and
 *          bounds every parse by 0.5 s on a thread of its own.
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

final class TestFaults {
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

    /** RETURN: nothing; the three constructs that do not exist here. */
    static void testRefused() {
        run("refused, each by name",
            "include \"other.conf\"\n"
            + "\"include\": \"a.conf\"\n"
            + "a: ${outside.value}\n"
            + "b += appended\n"
            + "d: survives\n");
    }

    /** RETURN: nothing; faults accumulate, the parse completes. */
    static void testFaults() {
        run("faults accumulate",
            "a: 1\n"
            + "a: 2\n"
            + "b: \"unterminated\n"
            + "}\n"
            + "c {\n"
            + "    d: 3\n");
        run("a fault inside an object on one line: one fault each",
            "a { c++: 1 }\n"
            + "b { c = 1 }\n"
            + "d { e: 1 f: 2 }\n"
            + "g { h: ${x} }\n"
            + "i { j { k: 1 x } }\n"
            + "l: [1, ${y}, 2]\n"
            + "m: 1 }\n"
            + "n: 2\n");
        run("one mistake, one fault: an unquoted string is one",
            "a: xx 1\n"
            + "b: [1 zz, 2]\n"
            + "c: [k: 1]\n"
            + "d: =1\n"
            + "e:1\n"
            + "f: [1, 2]\n"
            + "g: yes please\n"
            + "h: 99999999999999999999 x\n"
            + "i: [xx yy, 2]\n"
            + "j: 3\n");
    }

    /** RETURN: nothing; a list whose ']' was forgotten ENDS: the brace closes
     *          the object, the fault is said once. */
    static void testUnclosed() {
        run("a list closed by the object's brace",
            "\"@hwut\" { title: \"B\", choices: [ }\n"
            + "after: 1\n");
        run("a stray character in a list",
            "a: [1, ; 2]\n");
    }

    static final List<String> FUZZ_SEED_TUPLE = List.of(
        "\"@hwut\" {\n"
        + "    title:    \"T\"\n"
        + "    choices:  [\"a\", \"b\"]\n"
        + "    tolerance { eq_pattern: [\"x.*\"] }\n"
        + "    n:        -1.5e3\n"
        + "    f:        true\n"
        + "}\n",
        "hwut {\n"
        + "    target     { clean: \"./c.sh\" }\n"
        + "    dependency { \"a.py\": [\"b.py one\"] }\n"
        + "    ignore:     [\"x\"]   // comment\n"
        + "    # comment\n"
        + "}\n");
    //  WHAT A TYPO IS MADE OF: the characters HWUCON gives meaning to, a few
    //  that it refuses by name, and some ordinary ones.
    static final List<String> FUZZ_ALPHABET = fuzzAlphabet();
    static final int          FUZZ_INPUT_N  = 3000;
    static final long         FUZZ_BOUND_MS = 60000;    // no parse comes near it: it only ends one that never would

    /** RETURN: List of String, every character of Python's alphabet, then
     *          its four pieces of several. */
    static List<String> fuzzAlphabet() {
        List<String> result = new ArrayList<>();
        for (char c : "{}[]\",=:#/\\$ \n\t-+.eE0a".toCharArray()) result.add(String.valueOf(c));
        result.addAll(List.of("\"\"\"", "${", "//", "+="));
        return result;
    }

    /** RETURN: String, 'text' edited by one to four random insertions,
     *          deletions and duplications of a short stretch. */
    static String mutated(DeterministicStream stream, String text) {
        int editN = stream.nextInt(1, 4);
        for (int k = 0; k < editN; ++k) {
            int i = stream.nextInt(0, text.length());
            switch (stream.nextInt(0, 2)) {
                case 0  -> text = text.substring(0, i) + stream.select(FUZZ_ALPHABET) + text.substring(i);
                case 1  -> text = text.substring(0, i) + text.substring(Math.min(i + 1, text.length()));
                default -> {
                    int j = stream.nextInt(0, text.length());
                    text = text.substring(0, i) + text.substring(j, Math.min(j + 5, text.length())) + text.substring(i);
                }
            }
        }
        return text;
    }

    /** RETURN: ExecutorService, one daemon thread a parse runs on. */
    static ExecutorService parser() {
        return Executors.newSingleThreadExecutor(runnable -> {
            Thread thread = new Thread(runnable, "fuzz-parse");
            thread.setDaemon(true);
            return thread;
        });
    }

    /** RETURN: nothing; every mutated header ends and answers faults. */
    static void testFuzz() {
        DeterministicStream  stream  = new DeterministicStream(4711);
        Map<String, Integer> tally   = new LinkedHashMap<>();
        Map<String, String>  example = new LinkedHashMap<>();
        for (String key : List.of("clean", "with faults", "hang", "exception")) tally.put(key, 0);
        ExecutorService executor = parser();
        for (int k = 0; k < FUZZ_INPUT_N; ++k) {
            String text = mutated(stream, stream.select(FUZZ_SEED_TUPLE));
            Future<Hwucon.Result> future = executor.submit(() -> Hwucon.parse(text, "f.hocon"));
            try {
                Hwucon.Result result = future.get(FUZZ_BOUND_MS, TimeUnit.MILLISECONDS);
                tally.merge(result.faultList().isEmpty() ? "clean" : "with faults", 1, Integer::sum);
            } catch (TimeoutException hang) {
                future.cancel(true);
                executor.shutdownNow();
                executor = parser();                      // the hung one is left behind
                tally.merge("hang", 1, Integer::sum);
                example.putIfAbsent("hang", text);
            } catch (ExecutionException error) {
                Throwable cause = error.getCause();
                tally.merge("exception", 1, Integer::sum);
                example.putIfAbsent("exception", cause.getClass().getSimpleName() + ": " + cause.getMessage() + "\n" + text);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                break;
            }
        }
        executor.shutdownNow();
        banner(FUZZ_INPUT_N + " mutated headers");
        for (Map.Entry<String, Integer> e : tally.entrySet())
            System.out.println("    " + PyText.ljust(e.getKey(), 12) + " " + e.getValue());
        for (Map.Entry<String, String> e : example.entrySet())
            System.out.println("FIRST " + e.getKey().toUpperCase() + ":\n" + e.getValue());
    }

    /** RETURN: nothing; the room for faults is the caller's to give: with
     *          none given every fault is collected; with N the reading stops
     *          at the N-th, and there is no document. */
    static void testRoom() {
        String text = "a: 1\n" + "b = 2\n" + "c: yes\n" + "d: [1, ${x}]\n" + "e: 5\n";
        for (int room : new int[] { 0, 1, 2, 3, 9 }) {
            banner(room == 0 ? "room for every fault" : "room for " + room);
            Hwucon.Result result = Hwucon.parse(text, "f.hocon", new Hwucon.Reading().faultMax(room));
            for (Hwucon.ParseFault fault : result.faultList()) System.out.println("FAULT " + fault);
            System.out.println("entries: " + result.document().entryList().size());
        }
    }

    public static void main(String[] args) {
        new HwutRunner(args, "HWUCON parser: faults;")
            .choice("refused",   TestFaults::testRefused)
            .choice("unclosed",  TestFaults::testUnclosed)
            .choice("fuzz",      TestFaults::testFuzz)
            .choice("faults",    TestFaults::testFaults)
            .choice("room",     TestFaults::testRoom)
            .run();
    }
}
