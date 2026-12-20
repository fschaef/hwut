/* @hwut {
 *     title:      "HOCON parser: subset (A), annotated tree"
 *     build      { framework: "make", target: "%.exe" }
 *     choices {
 *         comments  { features: ["test_writing_support.java.hocon"] }
 *         own-keys  { features: ["test_writing_support.java.hocon"] }
 *         named     { features: ["test_writing_support.java.hocon"] }
 *         binding   { features: ["test_writing_support.java.hocon"] }
 *         paths     { features: ["test_writing_support.java.hocon"] }
 *         derived   { features: ["test_writing_support.java.hocon"] }
 *         escapes   { features: ["test_writing_support.java.hocon"] }
 *         operators { features: ["test_writing_support.java.hocon"] }
 *         range     { features: ["test_writing_support.java.hocon"] }
 *         template  { features: ["test_writing_support.java.hocon"] }
 *         faults    { features: ["test_writing_support.java.hocon"] }
 *         fuzz      { features: ["test_writing_support.java.hocon"] }
 *         numbers   { features: ["test_writing_support.java.hocon"] }
 *         oneline   { features: ["test_writing_support.java.hocon"] }
 *         positions { features: ["test_writing_support.java.hocon"] }
 *         quoting   { features: ["test_writing_support.java.hocon"] }
 *         refused   { features: ["test_writing_support.java.hocon"] }
 *         scalars   { features: ["test_writing_support.java.hocon"] }
 *         structure { features: ["test_writing_support.java.hocon"] }
 *         triple    { features: ["test_writing_support.java.hocon"] }
 *         unclosed  { features: ["test_writing_support.java.hocon"] }
 *     }
 *     interactive: true
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: The Java port of 'python/TEST/test-hwut_hocon.py', choice for
 *          choice, held against its GOOD files by '.link'. 'fuzz' draws its
 *          3000 mutations from the same seed as Python, draw for draw, and
 *          bounds every parse by 0.5 s on a thread of its own.
 * _____________________________________________________________________________
 */
import hwut.DeterministicStream;
import hwut.Hocon;
import hwut.HwutRunner;
import hwut.PyText;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

final class TestHwutHocon {
    /** RETURN: nothing; the section heading is printed. */
    static void banner(String label) {
        System.out.println();
        System.out.println("--- " + label + " ---");
    }

    /** RETURN: List of SourceLine, 'text' split at '\n', offsets applied
     *          uniformly. */
    static List<Hocon.SourceLine> lines(String text, int lineOffset, int columnOffset) {
        List<Hocon.SourceLine> result = new ArrayList<>();
        String[] part = text.split("\n", -1);
        for (int i = 0; i < part.length; ++i) result.add(new Hocon.SourceLine(part[i], i + 1 + lineOffset, columnOffset));
        return result;
    }

    /** RETURN: nothing; the annotated tree printed, positions included. */
    static void show(Hocon.Node node, int indent) {
        String pad = "    ".repeat(indent);
        if (node instanceof Hocon.ObjectNode object) {
            System.out.println(pad + "{ at " + object.position());
            for (Hocon.Entry entry : object.entryList()) {
                System.out.println(pad + "  key '" + entry.key() + "' at " + entry.keyPosition() + " ->");
                show(entry.node(), indent + 1);
            }
            System.out.println(pad + "}");
        } else if (node instanceof Hocon.ListNode list) {
            System.out.println(pad + "[ at " + list.position());
            for (Hocon.Node item : list.itemList()) show(item, indent + 1);
            System.out.println(pad + "]");
        } else if (node instanceof Hocon.ScalarNode scalar) {
            System.out.println(pad + PyText.repr(scalar.value()) + " (" + PyText.typeName(scalar.value()) + ") at "
                               + scalar.position());
        }
    }

    /** RETURN: nothing; 'text' parsed, tree and faults printed. */
    static void run(String label, String text) { run(label, text, 0, 0); }

    /** RETURN: nothing; 'text' parsed with the offsets, tree and faults printed. */
    static void run(String label, String text, int lineOffset, int columnOffset) {
        banner(label);
        Hocon.Result result = Hocon.parse(lines(text, lineOffset, columnOffset), "f.hocon");
        show(result.document(), 0);
        for (Hocon.ParseFault fault : result.faultList()) System.out.println("FAULT " + fault);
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
            + "k: nihil\n"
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
            + "c: -0rX\n");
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
            + "f: 0rVX\n");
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

    /** RETURN: nothing; objects, lists, nesting. */
    static void testStructure() {
        run("nesting and key-brace",
            "outer {\n"
            + "    inner: { deep: 1 }\n"
            + "    braced { x: 2 }\n"
            + "}\n");
        run("lists",
            "commas:   [one, two, three]\n"
            + "newlines: [\n"
            + "    1\n"
            + "    2\n"
            + "]\n"
            + "objects:  [ { a: 1 }, { a: 2 } ]\n"
            + "empty:    []\n");
    }

    /** RETURN: nothing; entries sharing a line, without commas. */
    static void testOneline() {
        run("two entries, one line, no comma",
            "caps { timeout_sec: 30, network: false }\n");
        run("a quoted value with blanks, beside a following key",
            "a { build: \"make %.exe\", timeout_sec: 5 }\n");
        run("three entries, one line",
            "x { a: 1, b: \"two\", c: { d: 3 } }\n");
    }

    /** RETURN: nothing; both comment forms, whole-line and trailing. */
    static void testComments() {
        run("comments",
            "# whole line\n"
            + "a: 1   # trailing\n"
            + "// slashes too\n"
            + "b: 2   // trailing slashes\n"
            + "c: bare value # comment cut\n");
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
    //  WHAT A TYPO IS MADE OF: the characters HOCON gives meaning to, a few
    //  that it refuses by name, and some ordinary ones.
    static final List<String> FUZZ_ALPHABET = fuzzAlphabet();
    static final int          FUZZ_INPUT_N  = 3000;
    static final long         FUZZ_BOUND_MS = 500;      // one parse takes well under a millisecond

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
            Future<Hocon.Result> future = executor.submit(() -> Hocon.parse(lines(text, 0, 0), "f.hocon"));
            try {
                Hocon.Result result = future.get(FUZZ_BOUND_MS, TimeUnit.MILLISECONDS);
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

    /** RETURN: nothing; offsets carried: the same text reported at its place
     *          in a larger file, as an unwrapped header would be. */
    static void testPositions() {
        String text = "hwut {\n" + "    title: \"T\"\n" + "}";
        run("plain: as its own file", text);
        run("offset: same text, region begins at line 40, 3 columns stripped", text, 39, 3);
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
        Hocon.Result result = Hocon.parse(lines("a: -1\n"
                                              + "b: 0x8000_0000_0000_0000\n"
                                              + "c: 42\n"
                                              + "d: 0\n"
                                              + "e: 9223372036854775807\n"
                                              + "f: 1.5\n"
                                              + "g: true\n"
                                              + "h: \"7\"\n", 0, 0), "f.hocon");
        for (Hocon.Entry entry : result.document().entryList()) {
            Object     value = ((Hocon.ScalarNode) entry.node()).value();
            BigInteger u     = Hocon.asUnsigned64(value);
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

    static void testTemplate() {
        run("names filled in, from the enclosing object outwards",
            "root: \"/opt/gateway\"\n"
            + "caps {\n"
            + "    log:  $\"{root}/log\"\n"
            + "    deep: $\"{log}/deep\"\n"
            + "}\n"
            + "plain: \"{root} stays as written\"\n"
            + "brace: $\"{{root}} and }}\"\n"
            + "esc:   $\"\\t{root}\\n\"\n"
            + "list:  [$\"{root}/a\", \"{root}\"]\n");
        run("several lines: laid out first, then filled in",
            "two: \"x\\ny\"\n"
            + "doc: $\"\"\"\n"
            + "    head {two}\n"
            + "      tail {{ok}}\n"
            + "    \"\"\"\n");
        run("faults: each at its place",
            "port: 8080\n"
            + "a: $\"{a}\"\n"
            + "b: $\"{nowhere}\"\n"
            + "c: $\"port {port}\"\n"
            + "d: $\"lone } brace\"\n"
            + "e: $\"{ root }\"\n"
            + "f: $\"{open\"\n"
            + "g: $\"{}\"\n"
            + "h: $\"{-}\"\n"
            + "$\"k\": 1\n"
            + "later: \"L\"\n"
            + "i: $\"{caps}\"\n"
            + "caps { x: 1 }\n"
            + "j: $\"{caps}\"\n");
    }

    static void testDerived() {
        run("computed from keys above",
            "vga_base:  0x4000_1000\n"
            + "adr_hsync: !\"{vga_base} + 0x10\"\n"
            + "adr_vsync: !\"{vga_base} + 0x14\"\n"
            + "stride:    !\"{vga_base} + 4 * (2 + 1)\"\n"
            + "seconds:   !\"5 * 60 * 60\"\n"
            + "negative:  !\"-(1 + 2) * - 0rIII\"\n"
            + "pattern:   !\"0xFFFF_FFFF_FFFF_FFFF + 2\"\n"
            + "list:      [!\"1 + 1\", !\"{adr_vsync} - {adr_hsync}\"]\n");
        run("the ends of 64-bit signed: reached, and left",
            "max:  9223372036854775807\n"
            + "a: !\"{max}\"\n"
            + "b: !\"{max} + 1\"\n"
            + "c: !\"- {max} - 1\"\n"
            + "d: !\"- {max} - 2\"\n"
            + "e: !\"{max} * 2\"\n"
            + "f: !\"- 0x8000_0000_0000_0000\"\n");
        run("faults: each at its place",
            "text: \"x\"\n"
            + "flag: true\n"
            + "a: !\"10 / 2\"\n"
            + "b: !\"1.5 + 1\"\n"
            + "c: !\"{text} + 1\"\n"
            + "d: !\"{flag} + 1\"\n"
            + "e: !\"{nowhere}\"\n"
            + "f: !\"\"\n"
            + "g: !\"1 +\"\n"
            + "h: !\"(1 + 2\"\n"
            + "i: !\"1 2\"\n"
            + "j: !\"0x\"\n"
            + "k: !\"1 + 1\n"
            + "l: 1\n");
    }


    static void testOwnkeys() {
        run("named below; no entry of the object",
            "private {\n"
            + "    root: \"/opt/rig\"\n"
            + "    base: 0x4000_0000\n"
            + "    log:  $\"{root}/log\"\n"
            + "}\n"
            + "title: $\"{root} probe\"\n"
            + "hsync: !\"{base} + 0x10\"\n"
            + "caps { deep: $\"{log}/deep\" }\n");
        run("an entry of the object stands before its private key",
            "private { x: \"private\" }\n"
            + "x: \"entry\"\n"
            + "y: $\"{x}\"\n");
        run("seen from inside the object only; stated above only",
            "a: $\"{later}\"\n"
            + "private { later: \"now\" }\n"
            + "inner { private { own: \"mine\" } }\n"
            + "b: $\"{own}\"\n");
        run("no braces: a fault; a second block describes further keys",
            "private: 5\n"
            + "private { a: \"1\" }\n"
            + "private { b: \"2\" }\n"
            + "c: $\"{a}\"\n"
            + "d: $\"{b}\"\n");
    }

    static void testNamed() {
        run("in quotes: template, text of several lines, expression",
            "\"shop.sh report\": \"red\"\n"
            + "\"base addr\": 0x20\n"
            + "base: 0x10\n"
            + "a: $\"{\"shop.sh report\"} failed\"\n"
            + "b: !\"{\"base addr\"} + {base}\"\n"
            + "c: $\"\"\"\n"
            + "    {\"shop.sh report\"} twice\n"
            + "    \"\"\"\n");
        run("a key is its text however written; an escape in the name",
            "root: \"/opt\"\n"
            + "\"say \\\"hi\\\"\": \"hello\"\n"
            + "a: $\"{\"root\"}/x\"\n"
            + "b: $\"{\"say \\\"hi\\\"\"} there\"\n");
        run("by path",
            "caps.log: \"/var\"\n"
            + "caps.deep.n: 3\n"
            + "\"caps.log\": \"one key\"\n"
            + "a: $\"{caps.log}/x\"\n"
            + "b: !\"{caps.deep.n} * 2\"\n"
            + "c: $\"{\"caps.log\"}\"\n");
        run("faults",
            "k: \"v\"\n"
            + "n: 3\n"
            + "a: $\"{\"nope\"}\"\n"
            + "b: $\"{\"n\"}\"\n"
            + "c: $\"{\"k\" }\"\n"
            + "d: $\"{\"\"}\"\n"
            + "e: $\"{\"a\\qb\"}\"\n"
            + "f: $\"{k.x}\"\n"
            + "g: $\"{k..x}\"\n"
            + "h: !\"{\"k\"} + 1\"\n"
            + "i: $\"{\"k}\"\n"
            + "j: !\"{\"k} + 1\"\n");
    }

    static void testBinding() {
        run("':' binds, a brace binds; '=' and '+=' are refused",
            "a: 1\n"
            + "b = 2\n"
            + "c { x: 1 }\n"
            + "d: { y: 2 }\n"
            + "f += 1\n");
        run("',' and the line's end separate, a blank never does",
            "a: 1, b: 2\n"
            + "c: 3  d: 4\n"
            + "e { x: 1 } f: 2\n"
            + "l: [1, 2\n"
            + "    3]\n"
            + "m: [1 2]\n"
            + "n: true # comment\n"
            + "o: 1 // comment\n");
        run("the retired words, a binder without value",
            "a: yes\n"
            + "b: no\n"
            + "c: nil\n"
            + "d: none\n"
            + "e: nihil\n"
            + "f: null\n"
            + "g: [null, true, false]\n"
            + "h:\n"
            + "i: # comment\n"
            + "j { k: }\n");
        run("a bare key: blanks inside belong to it; '+' wants quotes",
            "a b c: \"abc\"\n"
            + "objective-c: 1\n"
            + "c++: 2\n"
            + "\"c++\": 3\n"
            + "k: $\"{a b c}!\"\n");
    }

    static void testPaths() {
        run("a dot parts a path; a key in quotes is one key",
            "caps.timeout_sec: 30\n"
            + "caps.log: \"/var\"\n"
            + "\"delivery.json\": 1\n"
            + "a.b.c: true\n");
        run("further members: by a path, by a second brace, mixed",
            "caps { deep.x: 1 }\n"
            + "caps.deep.y: 2\n"
            + "caps { log: \"/var\" }\n"
            + "caps { deep { z: 3 } }\n");
        run("a member stands once",
            "a: 12\n"
            + "a: 13\n"
            + "b.x: 1\n"
            + "b.x: 2\n"
            + "b { x: 3 }\n"
            + "b: 4\n");
        run("what stands above is seen from a later brace of the object",
            "a { q: \"Q\" }\n"
            + "a { y: $\"{q}\" }\n"
            + "b.r: \"R\"\n"
            + "b.s: $\"{r}\"\n");
        run("private: a second block and a path describe further keys",
            "private { r: \"R\" }\n"
            + "private { s: \"S\" }\n"
            + "private.t: \"T\"\n"
            + "u: $\"{r}{s}{t}\"\n");
        run("faults: no object there, a name missing, three quotes, empty",
            "a: 12\n"
            + "a.z: 1\n"
            + "c..d: 1\n"
            + ".e: 1\n"
            + "f.: 1\n"
            + "\"\"\"k\"\"\": 1\n"
            + "\"\": 2\n"
            + "ok: 3\n");
    }


    public static void main(String[] args) {
        new HwutRunner(args, "HOCON parser: subset (A), annotated tree;")
            .choice("scalars",   TestHwutHocon::testScalars)
            .choice("numbers",   TestHwutHocon::testNumbers)
            .choice("quoting",   TestHwutHocon::testQuoting)
            .choice("structure", TestHwutHocon::testStructure)
            .choice("oneline",   TestHwutHocon::testOneline)
            .choice("comments",  TestHwutHocon::testComments)
            .choice("refused",   TestHwutHocon::testRefused)
            .choice("triple",    TestHwutHocon::testTriple)
            .choice("unclosed",  TestHwutHocon::testUnclosed)
            .choice("fuzz",      TestHwutHocon::testFuzz)
            .choice("faults",    TestHwutHocon::testFaults)
            .choice("positions", TestHwutHocon::testPositions)
            .choice("range",    TestHwutHocon::testRange)
            .choice("escapes",  TestHwutHocon::testEscapes)
            .choice("operators",TestHwutHocon::testOperators)
            .choice("template", TestHwutHocon::testTemplate)
            .choice("derived",  TestHwutHocon::testDerived)
            .choice("own-keys", TestHwutHocon::testOwnkeys)
            .choice("named",    TestHwutHocon::testNamed)
            .choice("binding",  TestHwutHocon::testBinding)
            .choice("paths",    TestHwutHocon::testPaths)
            .run();
    }
}
