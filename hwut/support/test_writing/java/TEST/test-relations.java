/* @hwut {
 *     title:      "HWUCON parser: relations"
 *     tools:      ["dev.java", "dev.sh"]
 *     build      { framework: "make", target: "%.exe" }
 *     execute:    "$( %{call.sh} ./%.exe )"
 *     choices {
 *         own-keys  { requirements: ["test_writing_support.java.hwucon_relations"] }
 *         derived   { requirements: ["test_writing_support.java.hwucon_relations"] }
 *         template  { requirements: ["test_writing_support.java.hwucon_relations"] }
 *         relations         { requirements: ["test_writing_support.java.hwucon_relations"] }
 *         relation-faults   { requirements: ["test_writing_support.java.hwucon_relations"] }
 *     }
 *     interactive: true
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: The Java port of 'python/TEST/test-relations.py', choice for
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

final class TestRelations {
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
            + "adr_hsync: !{ {vga_base} + 0x10 }\n"
            + "adr_vsync: !{ {vga_base} + 0x14 }\n"
            + "stride:    !{ {vga_base} + 4 * (2 + 1) }\n"
            + "seconds:   !{ 5 * 60 * 60 }\n"
            + "negative:  !{ -(1 + 2) * - 0rIII }\n"
            + "pattern:   !{ 0xFFFF_FFFF_FFFF_FFFF + 2 }\n"
            + "list:      [!{ 1 + 1 }, !{ {adr_vsync} - {adr_hsync} }]\n");
        run("over several lines: a line end is a blank",
            "base: 0x4000_0000\n"
            + "adr:  !{\n"
            + "          {base}\n"
            + "        + 4 * ( 2\n"
            + "              + 1 ) }\n"
            + "next: !{ {\"adr\"} + 1 }, last: 1\n");
        run("the ends of 64-bit signed: reached, and left",
            "max:  9223372036854775807\n"
            + "a: !{ {max} }\n"
            + "b: !{ {max} + 1 }\n"
            + "c: !{ - {max} - 1 }\n"
            + "d: !{ - {max} - 2 }\n"
            + "e: !{ {max} * 2 }\n"
            + "f: !{ - 0x8000_0000_0000_0000 }\n");
        run("faults: each at its place",
            "text: \"x\"\n"
            + "flag: true\n"
            + "a: !{ 10 / 2 }\n"
            + "b: !{ 1.5 + 1 }\n"
            + "c: !{ {text} + 1 }\n"
            + "d: !{ {flag} + 1 }\n"
            + "e: !{ {nowhere} }\n"
            + "f: !{}\n"
            + "g: !{ 1 + }\n"
            + "h: !{ (1 + 2 }\n"
            + "i: !{ 1 2 }\n"
            + "j: !{ 0x }\n"
            + "k: !\"1 + 1\"\n"
            + "l: !{ 1 + 1\n"
            + "l: 1\n");
    }


    static void testOwnkeys() {
        run("named below; no entry of the object",
            "given {\n"
            + "    root: \"/opt/rig\"\n"
            + "    base: 0x4000_0000\n"
            + "    log:  $\"{root}/log\"\n"
            + "}\n"
            + "title: $\"{root} probe\"\n"
            + "hsync: !{ {base} + 0x10 }\n"
            + "caps { deep: $\"{log}/deep\" }\n");
        run("an entry of the object stands before its given key",
            "given { x: \"given\" }\n"
            + "x: \"entry\"\n"
            + "y: $\"{x}\"\n");
        run("seen from inside the object only; stated above only",
            "a: $\"{later}\"\n"
            + "given { later: \"now\" }\n"
            + "inner { given { own: \"mine\" } }\n"
            + "b: $\"{own}\"\n");
        run("no braces: a fault; a second block describes further keys",
            "given: 5\n"
            + "given { a: \"1\" }\n"
            + "given { b: \"2\" }\n"
            + "c: $\"{a}\"\n"
            + "d: $\"{b}\"\n");
    }

    static final String RELATION_TEXT =
        "variants [ @OS [ WINDOWS, LINUX, BSD, MACOS ] ]\n" +
        "base:  [\"-Wall\"]\n" +
        "extra: [\"-g\", \"-O0\"]\n" +
        "all:   ~[ {base}, \"-O2\", {extra} ]\n" +
        "none:  ~[]\n" +
        "tool {\n" +
        "    flags: ~[ {base}, \"-c\" ]\n" +
        "    exe:   \"hwut\"\n" +
        "    @OS.WINDOWS { flags: ~[ {flags}, \"/utf-8\" ], exe: $\"{exe}.exe\" }\n" +
        "    license: \"free\"\n" +
        "    shell:   \"sh\"\n" +
        "    retries: 1\n" +
        "    port:    !{ {retries} * 2 }\n" +
        "    @OS.BSD   { shell: \"csh\", retries: 3, port: !{ {port} + 1 } }\n" +
        "    @OS.LINUX : @OS.BSD { }\n" +
        "    @OS.MACOS : @OS.LINUX { license: \"commercial\" }\n" +
        "}\n" +
        "env { PATH: \"/bin\" }\n" +
        "@OS.WINDOWS { env { PATH: $\"{PATH};C:/rig\" } }\n";

    static final String RELATION_FAULT_TEXT =
        "variants [ @OS [ WINDOWS, LINUX, BSD, MACOS, SOLARIS ], @CPU [ ARM ] ]\n" +
        "n: 3\n" +
        "a: ~[ {n} ]\n" +
        "b: ~[ {nowhere} ]\n" +
        "c: ~[ \"x\" \"y\" ]\n" +
        "d: ~[ {d} ]\n" +
        "t { k: 1\n" +
        "    @OS.LINUX : @OS.BSD { k: 2 }\n" +
        "    @OS.BSD { k: 3 }\n" +
        "    @OS.WINDOWS : @CPU.ARM { k: 4 }\n" +
        "    @OS.MACOS : { k: 5 }\n" +
        "    @OS.SOLARIS { k: $\"{k}\", j: $\"{j}\" }\n" +
        "    j: \"late\" }\n";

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

    /** RETURN: nothing; list and variant relations, read for no variant and each. */
    static void testRelations() {
        for (String name : List.of("", "OS.WINDOWS", "OS.BSD", "OS.LINUX", "OS.MACOS"))
            runFor("read for ", RELATION_TEXT, name.isEmpty() ? List.of() : List.of(name));
    }

    /** RETURN: nothing; the faults of relations, the same for every reading. */
    static void testRelationFaults() {
        for (String name : List.of("", "OS.LINUX", "OS.WINDOWS", "OS.SOLARIS"))
            runFor("faults, read for ", RELATION_FAULT_TEXT, name.isEmpty() ? List.of() : List.of(name));
    }


    public static void main(String[] args) {
        new HwutRunner(args, "HWUCON parser: relations;")
            .choice("template", TestRelations::testTemplate)
            .choice("derived",  TestRelations::testDerived)
            .choice("own-keys", TestRelations::testOwnkeys)
            .choice("relations",       TestRelations::testRelations)
            .choice("relation-faults", TestRelations::testRelationFaults)
            .run();
    }
}
