/* ______________________________________________________________________________
 * THE SHOP'S FIXTURE -- no test, a helper the directory's 'hwut.conf' calls.
 *
 *     fixture.exe open           a fresh 'TMP/stock.txt', stocked as below,
 *                                an empty 'TMP/journal.txt' and an empty
 *                                'TMP/frame.log' ('on_entry', and
 *                                'hwut.execute fixture open')
 *     fixture.exe close          the three removed ('on_exit')
 *     fixture.exe check <when> <app> [<choice>]
 *                                 'when' is 'before' or 'after': whether the
 *                                 stock adds up around the test run '<app>
 *                                 <choice>', appended to 'TMP/frame.log'
 *                                 ('on_before_test', 'on_after_test')
 *
 * 'hwut.conf' passes '<app>' and '<choice>' as '$HWUT_TEST $HWUT_CHOICE',
 * which hwut sets for the run the check stands around; a test without
 * choices has none. 'check' concerns the shop's tests alone. The stock
 * ADDS UP where every item's quantity is its opening quantity plus every
 * movement of the journal. 'check' needs no lock:
 * hwut runs it inside the test run it stands around, and 'collision'
 * keeps the shop's two writers apart.
 *
 * 'make fixture.exe' builds it -- 'on_entry' does, before it opens the shop.
 * ______________________________________________________________________________
 */
import java.io.IOException;
import java.net.URISyntaxException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

final class Fixture {
    static final Path HERE         = here();
    static final Path STOCK_PATH   = HERE.resolve("TMP").resolve("stock.txt");      // 'item quantity'
    static final Path JOURNAL_PATH = HERE.resolve("TMP").resolve("journal.txt");    // 'item change source'
    static final Path LOG_PATH     = HERE.resolve("TMP").resolve("frame.log");
    static final Map<String, Integer> OPENING_DB = new LinkedHashMap<>();
    static { OPENING_DB.put("apple", 10); OPENING_DB.put("pear", 5); OPENING_DB.put("plum", 5); }
    static final Set<String> SHOP_TEST_SET = Set.of("delivery.json", "shop.java");

    /** RETURN: Path, the directory this program stands in -- the parent of
     *          the classes directory it runs from. */
    static Path here() {
        try { return Path.of(Fixture.class.getProtectionDomain().getCodeSource().getLocation().toURI()).getParent(); }
        catch (URISyntaxException error) { throw new IllegalStateException(error); }
    }

    /** RETURN: nothing; the opening stock, an empty journal and an empty log
     *          were written. */
    static void openShop() throws IOException {
        Files.createDirectories(STOCK_PATH.getParent());
        StringBuilder stock = new StringBuilder();
        for (Map.Entry<String, Integer> e : OPENING_DB.entrySet()) stock.append(e.getKey()).append(' ').append(e.getValue()).append('\n');
        Files.writeString(STOCK_PATH, stock, StandardCharsets.UTF_8);
        Files.write(JOURNAL_PATH, new byte[0]);
        Files.write(LOG_PATH, new byte[0]);
    }

    /** RETURN: nothing; stock, journal and log are removed. */
    static void closeShop() throws IOException {
        for (Path path : List.of(STOCK_PATH, JOURNAL_PATH, LOG_PATH)) Files.deleteIfExists(path);
    }

    /** RETURN: true, if every item's stock is its opening quantity plus its
     *          journal's movements;
     *          false, else. */
    static boolean addsUp() throws IOException {
        Map<String, Integer> expected = new HashMap<>(OPENING_DB), got = new HashMap<>();
        for (String line : Files.readAllLines(JOURNAL_PATH, StandardCharsets.UTF_8)) {
            String[] word = line.split(" ");
            expected.merge(word[0], Integer.valueOf(word[1]), Integer::sum);
        }
        for (String line : Files.readAllLines(STOCK_PATH, StandardCharsets.UTF_8)) {
            String[] word = line.split(" ");
            got.put(word[0], Integer.valueOf(word[1]));
        }
        return got.equals(expected);
    }

    /** RETURN: nothing; one line is appended to the log for a shop test run. */
    static void check(String when, String test, String choice) throws IOException {
        if (!SHOP_TEST_SET.contains(test)) return;
        String run  = (test + " " + choice).strip();
        String line = String.format("%-6s %-15s %s%n", when, run, addsUp() ? "stock adds up" : "STOCK BROKEN");
        Files.writeString(LOG_PATH, line, StandardCharsets.UTF_8, StandardOpenOption.CREATE, StandardOpenOption.APPEND);
    }

    public static void main(String[] args) throws IOException {
        String command = args.length > 0 ? args[0] : "";
        if      (command.equals("open"))                    openShop();
        else if (command.equals("close"))                   closeShop();
        else if (command.equals("check") && args.length >= 3) check(args[1], args[2], args.length > 3 ? args[3] : "");
        else {
            System.err.println("usage: fixture.exe open | close | check before|after <app> <choice>");
            System.exit(2);
        }
    }
}
