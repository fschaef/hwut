/* SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: HWUCON, THE SPECIFICATION LANGUAGE, PARSED INTO THE
 *          ANNOTATED TREE -- the port of 'python/hwucon.py'
 *          (README-hwucon.txt): every key, every value and every block
 *          carries its file-relative position.
 *
 *     Hwucon.Result r = Hwucon.parse("a: 1\n", "f.hocon");
 *     r.document()     the outermost object, entries in written order
 *     r.faultList()    every fault; empty on a clean parse -- no text makes it throw
 *
 * 'parse' READS A TEXT, BYTES OR A STREAM (README H-67): a String as it
 * stands; a 'byte[]' or an 'InputStream' as the bytes of a text file --
 * UTF-8, with or without its mark, or UTF-16 behind its mark; a line ends by
 * LF, CR LF or CR. NOTHING IS REFUSED BUT BY A FAULT: bytes that are no text
 * are one fault (H-84); a reading that cannot be is one of the kind READING,
 * at no place. Then, and where the room for faults is full, the document is
 * empty.
 *
 * VARIANTS AND SYMBOL TABLES (README of 'hwut/hwucon/', sections 5 and 16):
 *
 *     Hwucon.Reading reading = new Hwucon.Reading().variant("OS.WINDOWS")
 *                                 .given(Hwucon.givens(other)).given(Hwucon.symbolTable(Map.of("test", "a")));
 *     Hwucon.parse(text, "f.hocon", reading);      reading.triggered()
 *
 * THE SUBSET: nested objects, lists, numbers in every radix ('0x', '0b',
 * '0o', '0r' roman; '_' between digits), 'true'/'false', 'null', '#' and
 * '//' comments, ':' before a value (or a brace directly after a key), ',' or
 * the line's end between two entries -- the language HWUCON ('hwut/hwucon/').
 * A bare key is HOCON's unquoted text and a dot in it a path; a key in quotes
 * is one key. A STRING
 * VALUE IS WRITTEN IN DOUBLE QUOTES; a text of several lines in triple quotes,
 * as written, laid out as a docstring ('inspect.cleandoc'). 'include',
 * '${...}' and '+=' are refused by name.
 *
 * A SCALAR'S VALUE is what Python's would be: String, Boolean, Long (every
 * integer is 64-bit signed, intend/61), Double, or null; the parser prints none
 * (a test prints it, with hwut's support). A column counts CHARACTERS
 * (code points), as Python's does.
 * _____________________________________________________________________________
 */
package hwucon;

import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.math.BigInteger;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.function.Consumer;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class Hwucon {
    private Hwucon() {}

    /** WHAT A FAULT IS -- Python's 'E_ParseFault'. */
    public enum FaultKind {
        SYNTAX,     // the text does not parse
        REFUSED,    // a construct that does not exist here, by name
        READING     // what the text was to be read for cannot be; at no place
    }

    /** One place in one file; 1-based, as an editor counts. */
    public record Position(int line, int column) {
        /** RETURN: String, 'line:column'. */
        @Override public String toString() { return line + ":" + column; }
    }

    /** One fault of the parse, where it stands and what it is. A fault of the
     *  kind READING stands at no place: its 'position' is null. */
    public record ParseFault(FaultKind kind, String file, Position position, String message) {
        /** RETURN: String, 'file:line:column: KIND: message'; 'file: KIND:
         *          message' for a fault at no place. */
        @Override public String toString() {
            if (position == null) return file + ": " + kind.name() + ": " + message;
            return file + ":" + position + ": " + kind.name() + ": " + message;
        }
    }

    /** One line as the parser reads it, tied to where it stands in the text;
     *  'columnOffset' counts what was removed before 'text' begins. An inner
     *  name: 'parse' makes the lines. */
    private record SourceLine(String text, int line, int columnOffset) {}

    /** THE FAULTS OF ONE READING, with room for 'room' of them (0: for all).
     *  Where it is full, the cursor stands at the text's end, and nothing
     *  more is taken: the reading stops there (intend/67 o-17). */
    private static final class FaultRoom extends ArrayList<ParseFault> {
        private final Cursor cursor;
        private final int    room;

        FaultRoom(Cursor cursor, int room) { this.cursor = cursor; this.room = room; }

        /** RETURN: boolean, true; 'fault' is taken while there is room. */
        @Override public boolean add(ParseFault fault) {
            if (cursor.stoppedF) return true;
            super.add(fault);
            if (room > 0 && size() >= room) cursor.stop();
            return true;
        }

        /** RETURN: boolean, true; each of 'faultList' is taken while there is room. */
        @Override public boolean addAll(Collection<? extends ParseFault> faultList) {
            for (ParseFault fault : faultList) add(fault);
            return true;
        }
    }

    /** A node of the annotated tree: scalar, list or object. */
    public sealed interface Node permits ScalarNode, ListNode, ObjectNode {
        /** RETURN: Position, where the node begins. */
        Position position();
    }

    /** One scalar value: String, Boolean, Long or BigInteger, Double, null. */
    public record ScalarNode(Object value, Position position) implements Node {}

    /** One list of nodes. */
    public record ListNode(List<Node> itemList, Position position) implements Node {}

    /** One key with its value inside an object. */
    public record Entry(String key, Position keyPosition, Node node) {}

    /** One object: ordered entries, duplicate keys refused at parse. */
    public static final class ObjectNode implements Node {
        private final Position    position;
        private final List<Entry> entryList = new ArrayList<>();
        /** The object of its 'given { }' block, no entry of it; null, none. */
        private ObjectNode        privateKeys = null;
        /** The variants declared, the document's and a symbol table's alone. */
        private List<String>      variantList = List.of();

        /** RETURN: ObjectNode at 'position', without entries. */
        public ObjectNode(Position position) { this.position = position; }

        /** RETURN: Position, where the object begins. */
        @Override public Position position() { return position; }

        /** RETURN: List of Entry, the entries in written order; unmodifiable. */
        public List<Entry> entryList() { return Collections.unmodifiableList(entryList); }

        /** RETURN: List of String, the variants declared -- "OS", "OS.WINDOWS" --
         *          in the order declared; empty for an object that is no
         *          document and no symbol table, or where none is. */
        public List<String> variants() { return variantList; }

        /** RETURN: Entry, the entry named 'key'; null where there is none. */
        public Entry get(String key) {
            for (Entry entry : entryList) if (entry.key().equals(key)) return entry;
            return null;
        }

        /** RETURN: List of String, the keys in written order. */
        public List<String> keys() {
            List<String> result = new ArrayList<>();
            for (Entry entry : entryList) result.add(entry.key());
            return result;
        }
    }

    /** What 'parse' returns: the document and every fault. */
    public record Result(ObjectNode document, List<ParseFault> faultList) {}

    /** WHAT A TEXT IS READ FOR (README sections 5 and 16): the variants, without
     *  '@', at most one per namespace, and the symbol tables handed in, the
     *  first looked at first. The parse fills in which variants 'triggered' --
     *  their section applied -- and which the text holds a section for. */
    public static final class Reading {
        private final Set<String>      variantSet = new TreeSet<>();
        private final List<ObjectNode> given      = new ArrayList<>();
        private final Set<String>      triggered  = new TreeSet<>();
        private final Set<String>      seen       = new TreeSet<>();
        private int                    faultMax   = 0;

        /** RETURN: Reading, this one, with ROOM FOR 'n' FAULTS: the reading
         *          stops at the n-th, and the document is empty; 0 (the
         *          default), every fault is collected. */
        public Reading faultMax(int n) { faultMax = Math.max(0, n); return this; }

        /** RETURN: Reading, this one, for the variant 'name' too. */
        public Reading variant(String name) { variantSet.add(name); return this; }

        /** RETURN: Reading, this one, with 'table' -- of 'givens' or of
         *          'symbolTable' -- behind those handed in before. */
        public Reading given(ObjectNode table) { given.add(table); return this; }

        /** RETURN: Set of String, the variants read for whose section applied. */
        public Set<String> triggered() { return Collections.unmodifiableSet(triggered); }

        /** RETURN: Set of String, every variant the text holds a section for. */
        public Set<String> seen() { return Collections.unmodifiableSet(seen); }
    }

    //  VARIANTS (ruled 2026-12-20, README section 16): '@' and a path of names
    //  opens a section -- '@OS.WINDOWS'.
    private static final Pattern SECTION_PATH_RE    = Pattern.compile("[A-Za-z0-9_]+(?:\\.[A-Za-z0-9_]+)*");
    private static final Pattern VARIANT_NAME_RE    = Pattern.compile("[A-Za-z0-9_]+");
    private static final Pattern VARIANT_WRITTEN_RE = Pattern.compile("[A-Z0-9_]+");
    private static final Pattern HANDED_NAME_RE     = Pattern.compile("[A-Za-z0-9_]+(?:\\.[A-Za-z0-9_]+)+");

    private static final Map<String, Boolean> BOOL_DB  = Map.of("true", true, "false", false);
    private static final Set<String>          NULL_SET = Set.of("null");
    //  WORDS THAT ARE NO VALUE ANY MORE (intend/61 o-10, ruled 2026-12-19):
    //  'yes' and 'no' -- the Norway problem -- and the other spellings of nothing.
    private static final Map<String, String>  RETIRED_DB = Map.of("yes", "true", "no", "false", "nil", "null",
                                                                  "none", "null", "nihil", "null");
    //  A BARE KEY FOLLOWS HOCON'S UNQUOTED TEXT (intend/61 o-10): none of these
    //  characters, no '//', no line end; a blank INSIDE it is part of the key.
    private static final String               KEY_STOP = "$\"{}[]:=,+#`^?!@*&\\";

    private static final Pattern DECIMAL_RE = Pattern.compile(
        "[-+]?(?:[0-9](?:_?[0-9])*(?:\\.(?:[0-9](?:_?[0-9])*)?)?|\\.[0-9](?:_?[0-9])*)(?:[eE][-+]?[0-9](?:_?[0-9])*)?");
    private static final Pattern ROMAN_RE   = Pattern.compile("M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})");
    //  A TOKEN -- a key, or a bare value -- runs to the first character that
    //  binds, opens, closes or separates; blanks end it too.
    /** A CHARACTER THAT LOOKS LIKE A BLANK, OR LIKE NOTHING, IS NONE OF THEM
     *  (README H-83, ruled 2026-12-22): it ends a token and is a fault where
     *  it stands. One fixed list, the same in every parser, never
     *  'Character.isWhitespace'. */
    private static final int[][] FOREIGN_RANGE_LIST = {
        { 0x0001, 0x0008 }, { 0x000B, 0x000C }, { 0x000E, 0x001F }, { 0x007F, 0x00A0 },
        { 0x00AD, 0x00AD }, { 0x061C, 0x061C }, { 0x1680, 0x1680 }, { 0x2000, 0x200B },
        { 0x200E, 0x200F }, { 0x2028, 0x202F }, { 0x205F, 0x2060 }, { 0x2066, 0x2069 },
        { 0x3000, 0x3000 }, { 0xFEFF, 0xFEFF }
    };
    private static final Pattern TOKEN_RE   = Pattern.compile("[^ \t{}\\[\\]=,:\"#" + foreignSet() + "]*");   // A BLANK IS ' ' OR TAB (2026-12-20)
    private static final Pattern QUOTED_PLAIN_RE = Pattern.compile("([^\"\\\\\\n]*)\"");

    //  Returned where a bare token is none of the known forms.
    private static final Object NOT_A_TOKEN = new Object() {
        @Override public String toString() { return "<not a token>"; }
    };

    private static final String TRIPLE_QUOTE = "\"\"\"";

    //  EVERY INTEGER IS 64-BIT SIGNED (intend/61): a decimal is a VALUE in the
    //  range; hexadecimal, binary and octal are 64-BIT PATTERNS in two's
    //  complement (0xFFFF_FFFF_FFFF_FFFF is -1); a float beyond a double is a
    //  fault, never Infinity.
    private static final BigInteger INT64_MIN   = BigInteger.valueOf(Long.MIN_VALUE);
    private static final BigInteger INT64_MAX   = BigInteger.valueOf(Long.MAX_VALUE);
    private static final BigInteger UINT64_TOP  = BigInteger.ONE.shiftLeft(64);
    private static final String     OPERATOR_SET  = "+-*/!%&|^~<>=";
    private static final String     DELIMITER_SET = ",:;[]{}()";
    private static final String     RANGE_TEXT    = "(" + Long.MIN_VALUE + " .. " + Long.MAX_VALUE + ")";

    /** A number no value holds, with the fault's message. */
    private record OutOfRange(String message) {}

    /** RETURN: BigInteger, the UNSIGNED reading of a 64-bit integer -- its two's
     *          complement pattern, -1 reads 18446744073709551615 (intend/61
     *          o-6); null where 'value' is no integer. */
    public static BigInteger asUnsigned64(Object value) {
        if (!(value instanceof Long l)) return null;
        return new BigInteger(Long.toUnsignedString(l));
    }

    /** RETURN: boolean, 'text' is not empty and every character is in 'set'. */
    private static boolean allIn(String text, String set) {
        if (text.isEmpty()) return false;
        for (int i = 0; i < text.length(); ++i) if (set.indexOf(text.charAt(i)) < 0) return false;
        return true;
    }

    /** RETURN: String, 'text' named as what it is where a key was expected. */
    private static String whatItIs(String text) {
        if (text.equals("$"))             return "the template sign '$'";
        if (allIn(text, OPERATOR_SET))    return "the operator '" + text + "'";
        if (allIn(text, DELIMITER_SET))   return "the delimiter '" + text + "'";
        return "'" + text + "'";
    }

    /** RETURN: Object, 'value' as a Long where it lies in 64-bit signed;
     *          OutOfRange else. */
    private static Object signed(String raw, BigInteger value) {
        if (value.compareTo(INT64_MIN) >= 0 && value.compareTo(INT64_MAX) <= 0) return value.longValue();
        return new OutOfRange("'" + raw + "' lies beyond the 64-bit signed integers " + RANGE_TEXT);
    }

    /** RETURN: Position of character index 'i' of line 'lineIndex' -- columns
     *          in code points. */
    private static Position placeAt(Cursor cursor, int lineIndex, int i) {
        SourceLine line = cursor.lineList.get(lineIndex);
        return new Position(line.line(), line.columnOffset() + line.text().codePointCount(0, Math.min(i, line.text().length())) + 1);
    }

    /** Walks the SourceLines character by character; every position it
     *  reports is file-relative through the lines' offsets. */
    private static final class Cursor {
        final List<SourceLine> lineList;
        final int              lineN;
        int                    iLine, iCol;
        String                 text;
        int                    mute;                // > 0: a section's text read a second time
        int                    foreignLine = -1;    // the line whose foreign character the entry read has named (H-83)
        boolean                stoppedF;            // the room for faults is full: the text has ended

        Cursor(List<SourceLine> lineList) {
            this.lineList = lineList;
            this.lineN    = lineList.size();
            this.text     = lineList.isEmpty() ? "" : lineList.get(0).text();
        }

        /** RETURN: boolean, true where no character remains. */
        boolean atEnd() { return iLine >= lineN; }

        /** RETURN: nothing; the cursor stands behind the last line, for good:
         *          the room for faults is full. */
        void stop() { stoppedF = true; iLine = lineN; iCol = 0; text = ""; }

        /** RETURN: String, the character 'ahead' places from here on this
         *          line; "\n" at this line's end; "" beyond the last line. */
        String peek(int ahead) {
            if (iLine >= lineN) return "";
            int i = iCol + ahead;
            return i < text.length() ? String.valueOf(text.charAt(i)) : "\n";
        }

        /** RETURN: String, 'peek(0)'. */
        String peek() { return peek(0); }

        /** RETURN: String, the whole character (code point) here, as a fault
         *          message shows it; "\n" at the line's end, "" at the end. */
        String peekCharacter() {
            if (iLine >= lineN) return "";
            return iCol < text.length() ? new String(Character.toChars(text.codePointAt(iCol))) : "\n";
        }

        /** RETURN: Place, where the cursor stands, for 'restore'. */
        Place saved() { return new Place(iLine, iCol); }

        /** RETURN: nothing; the cursor stands at 'place'. */
        void restore(Place place) {
            if (stoppedF) return;
            iLine = place.iLine();
            iCol  = place.iCol();
            text  = iLine < lineN ? lineList.get(iLine).text() : "";
        }

        /** RETURN: nothing; 'n' characters skipped WITHIN the current line. */
        void skip(int n) { iCol += n; }

        /** RETURN: nothing. Steps over what is left of a faulty entry or
         *  value: to the beginning of the next line -- or, where it stands on
         *  this line, to the closer of 'closerSet' that closes what was open
         *  before the fault, outside a string. A fault in 'a { c++: 1 }' so
         *  leaves the brace to its object (reported 2026-12-20). An entry
         *  stops at '}' alone, which a body always takes; a value at ']'
         *  too, which its list takes. */
        /** RETURN: nothing. Steps over the rest of a bare value that is no
         *  value -- to the ',', the closer, the comment or the line's end that
         *  ends what HOCON would read as ONE unquoted string: 'a: xx 1' and
         *  the item '[1 zz]' say one fault, not two (2026-12-20). */
        void skipUnquoted() {
            int k = iCol, depth = 0, n = text.length();
            while (k < n) {
                char c = text.charAt(k);
                if (c == '"') {
                    for (++k; k < n && text.charAt(k) != '"'; k += text.charAt(k) == '\\' ? 2 : 1) {}
                    ++k;
                    continue;
                }
                if (c == '#' || text.startsWith("//", k)) break;
                if (c == '{' || c == '[') ++depth;
                else if (c == '}' || c == ']') { if (depth == 0) break; --depth; }
                else if (c == ',' && depth == 0) break;
                ++k;
            }
            iCol = Math.min(k, n);
        }

        void skipEntry(String closerSet) {
            int k = iCol, depth = 0, n = text.length();
            while (k < n) {
                char c = text.charAt(k);
                if (c == '"') {
                    for (++k; k < n && text.charAt(k) != '"'; k += text.charAt(k) == '\\' ? 2 : 1) {}
                    ++k;
                    continue;
                }
                if (c == '#' || text.startsWith("//", k)) break;
                if (c == '{' || c == '[') ++depth;
                else if (c == '}' || c == ']') {
                    if (depth == 0 && closerSet.indexOf(c) >= 0) { iCol = k; return; }
                    --depth;
                }
                ++k;
            }
            skipLine();
        }

        /** RETURN: nothing; the cursor stands at the next line's beginning. */
        void skipLine() {
            iLine += 1;
            iCol   = 0;
            text   = iLine < lineN ? lineList.get(iLine).text() : "";
        }

        /** RETURN: Position, file-relative, of the character at the cursor;
         *          past the last line, the place behind its last character. */
        Position position() {
            if (iLine >= lineN) {
                if (lineList.isEmpty()) return new Position(1, 1);
                SourceLine last = lineList.get(lineN - 1);
                return new Position(last.line(), last.columnOffset() + last.text().codePointCount(0, last.text().length()) + 1);
            }
            SourceLine line = lineList.get(iLine);
            return new Position(line.line(), line.columnOffset() + text.codePointCount(0, iCol) + 1);
        }
    }

    private static final Pattern LINE_END_RE = Pattern.compile("\\r\\n|\\r|\\n");

    /** RETURN: Result -- the document, every entry of the outermost level,
     *          possibly none; and every fault found, empty on a clean parse.
     *          Never throws on any text. 'file' names the file for faults;
     *          nothing is opened by it.
     *          THE DOCUMENT IS EMPTY where the reading did not reach the
     *          text's end: the bytes are no text; 'reading' names no variant,
     *          two of one namespace, or one that neither the text nor a
     *          symbol table handed in declares (one fault of the kind
     *          READING, at no place); or the room for faults is full.
     *
     *  'source' IS WHAT IS READ (README H-67, H-84): a String, the text; a
     *  'byte[]', the bytes of a text file; an 'InputStream', read from where
     *  it stands to its end and not closed. */
    public static Result parse(String source, String file) { return parse(source, file, new Reading()); }

    /** RETURN: Result, as 'parse' of a String: of the bytes of a text file. */
    public static Result parse(byte[] source, String file) { return parse(source, file, new Reading()); }

    /** RETURN: Result, as 'parse' of a String: of what 'source' holds.
     *  THROWS: UncheckedIOException, the stream cannot be read. */
    public static Result parse(InputStream source, String file) { return parse(source, file, new Reading()); }

    /** RETURN: Result, as 'parse' of bytes, read for 'reading'.
     *  THROWS: UncheckedIOException, the stream cannot be read. */
    public static Result parse(InputStream source, String file, Reading reading) {
        try                   { return parse(source.readAllBytes(), file, reading); }
        catch (IOException e) { throw new UncheckedIOException(e); }
    }

    /** RETURN: Result, as 'parse' of a String, read for 'reading': the bytes
     *          are read as their byte order mark says -- UTF-16 of either
     *          order behind its mark, else UTF-8, its mark dropped. */
    public static Result parse(byte[] source, String file, Reading reading) {
        boolean wideF = source.length >= 2 && ((source[0] == (byte)0xFF && source[1] == (byte)0xFE)
                                               || (source[0] == (byte)0xFE && source[1] == (byte)0xFF));
        boolean bigF  = wideF && source[0] == (byte)0xFE;
        int     begin = wideF ? 2 : source.length >= 3 && source[0] == (byte)0xEF && source[1] == (byte)0xBB
                                    && source[2] == (byte)0xBF ? 3 : 0;
        int     bad   = wideF ? firstNoUtf16(source, begin, bigF) : firstNoUtf8(source, begin);
        Charset form  = !wideF ? StandardCharsets.UTF_8 : bigF ? StandardCharsets.UTF_16BE : StandardCharsets.UTF_16LE;
        if (bad < 0) return parse(new String(source, begin, source.length - begin, form), file, reading);
        String[] before = LINE_END_RE.split(new String(source, begin, bad - begin, form), -1);
        String   last   = before[before.length - 1];
        return new Result(new ObjectNode(new Position(1, 1)),
                          List.of(new ParseFault(FaultKind.SYNTAX, file,
                                                 new Position(before.length, last.codePointCount(0, last.length()) + 1),
                                                 "no " + (wideF ? "UTF-16" : "UTF-8") + " stands here")));
    }

    /** RETURN: int, the index of the first byte of 'data' from 'i' on that is
     *          no UTF-8 -- a byte that begins no code point, a sequence cut
     *          short, one longer than its value needs, half a surrogate pair,
     *          a value beyond U+10FFFF; -1, every byte fits. */
    private static int firstNoUtf8(byte[] data, int i) {
        final int[] least = { 0, 0, 0x80, 0x800, 0x10000 };
        while (i < data.length) {
            int lead = data[i] & 0xFF;
            if (lead < 0x80) { i += 1; continue; }
            int length = (lead & 0xE0) == 0xC0 ? 2 : (lead & 0xF0) == 0xE0 ? 3 : (lead & 0xF8) == 0xF0 ? 4 : 0;
            if (length == 0 || i + length > data.length) return i;
            int code = lead & (0xFF >> (length + 1));
            for (int k = 1; k < length; ++k) {
                if ((data[i + k] & 0xC0) != 0x80) return i;
                code = (code << 6) | (data[i + k] & 0x3F);
            }
            if (code < least[length] || code > 0x10FFFF || (code >= 0xD800 && code <= 0xDFFF)) return i;
            i += length;
        }
        return -1;
    }

    /** RETURN: int, the index of the first byte of 'data' from 'i' on that is
     *          no UTF-16 of the byte order 'bigF' says -- half a unit, half a
     *          surrogate pair; -1, every byte fits. */
    private static int firstNoUtf16(byte[] data, int i, boolean bigF) {
        while (i < data.length) {
            if (i + 2 > data.length) return i;
            int high = unitAt(data, i, bigF);
            if (high < 0xD800 || high > 0xDFFF) { i += 2; continue; }
            if (high > 0xDBFF || i + 4 > data.length) return i;
            int low = unitAt(data, i + 2, bigF);
            if (low < 0xDC00 || low > 0xDFFF) return i;
            i += 4;
        }
        return -1;
    }

    /** RETURN: int, the unit of UTF-16 at the index 'i' of 'data'. */
    private static int unitAt(byte[] data, int i, boolean bigF) {
        return bigF ? ((data[i] & 0xFF) << 8) | (data[i + 1] & 0xFF) : ((data[i + 1] & 0xFF) << 8) | (data[i] & 0xFF);
    }

    /** RETURN: Result, the empty document and the one fault that says why the
     *          reading cannot be: of the kind READING, at no place. */
    private static Result refused(String file, String message) {
        return new Result(new ObjectNode(new Position(1, 1)), List.of(new ParseFault(FaultKind.READING, file, null, message)));
    }

    /** RETURN: Result, as above, the text read for 'reading'. A text that
     *          declares nothing reads as it stands, whatever is named. */
    public static Result parse(String source, String file, Reading reading) {
        //  A BYTE ORDER MARK before the text is no part of it (ruled 2026-12-20).
        if (source.startsWith("\uFEFF")) source = source.substring(1);
        List<SourceLine> lineList = new ArrayList<>();
        for (String text : LINE_END_RE.split(source, -1)) lineList.add(new SourceLine(text, lineList.size() + 1, 0));
        Map<String, String> namespaceDb = new HashMap<>();
        for (String name : reading.variantSet) {
            if (!HANDED_NAME_RE.matcher(name).matches())
                return refused(file, "'" + name + "' names no variant: a variant is '<NAMESPACE>.<NAME>', without '@'");
            String other = namespaceDb.put(namespaceOf(name), name);
            if (other != null)
                return refused(file, "'" + other + "' and '" + name + "' lie in one namespace, '" + namespaceOf(name)
                                     + "': a reading selects one variant of a namespace");
        }
        reading.triggered.clear();
        reading.seen.clear();
        Variation vary       = reading.variantSet.isEmpty() ? null : new Variation(reading.variantSet);
        Parse     parse      = new Parse(lineList, file, reading, vary);
        Result    result     = parse.result();
        if (vary == null || parse.cursor.stoppedF) return result;
        //  TWO READINGS (README H-73): the first finds where the sections that
        //  apply stand; where none does, it is the answer. The second puts each
        //  section's entry where the general one stands, so that every relation
        //  below it reads the variant's value.
        if (!parse.declared.isEmpty())
            for (String name : reading.variantSet)
                if (!parse.declared.contains(name))
                    return refused(file, "'" + name + "' is not declared by the text or a symbol table handed in; declared: "
                        + String.join(", ", parse.declared.stream().filter(v -> v.contains(".")).map(v -> "@" + v).toList()));
        //  A VARIANT ADAPTS WHAT STANDS (H-73): an entry picked for a key that
        //  the object does not state as a value is a fault, and applies nowhere.
        vary.pickDb.keySet().removeIf(path -> !Boolean.FALSE.equals(parse.generalKind.get(path)));
        if (vary.pickDb.isEmpty()) return result;
        vary.applyF = true;
        return new Parse(lineList, file, reading, vary).result();
    }

    /** RETURN: ObjectNode, the SYMBOL TABLE of the text (README H-75): the keys
     *          of its outermost 'given { }' block and the variants it declares,
     *          for 'Reading.given' of another parse; null, the text states no
     *          'given' block and declares no variant. */
    public static ObjectNode givens(ObjectNode document) {
        ObjectNode block = document.privateKeys;
        if (block == null && document.variantList.isEmpty()) return null;
        ObjectNode table = new ObjectNode(block == null ? document.position : block.position);
        if (block != null) { table.entryList.addAll(block.entryList); table.privateKeys = block.privateKeys; }
        table.variantList = document.variantList;
        return table;
    }

    /** RETURN: ObjectNode, a symbol table of 'valueDb' -- of String, Integer,
     *          Long, Float, Double, Boolean, null, Collection and Map, its
     *          order the map's -- every node at 1:1.
     *  THROWS: IllegalArgumentException, a value of another type. */
    public static ObjectNode symbolTable(Map<String, ?> valueDb) {
        Position   position = new Position(1, 1);
        ObjectNode table    = new ObjectNode(position);
        valueDb.forEach((key, value) -> table.entryList.add(new Entry(key, position, symbolNode(value, position))));
        return table;
    }

    private static Node symbolNode(Object value, Position position) {
        if (value instanceof Map<?, ?> map) {
            ObjectNode result = new ObjectNode(position);
            map.forEach((key, v) -> result.entryList.add(new Entry(String.valueOf(key), position, symbolNode(v, position))));
            return result;
        }
        if (value instanceof Collection<?> list) return new ListNode(list.stream().map(v -> symbolNode(v, position)).toList(), position);
        if (value instanceof Integer i) return new ScalarNode(i.longValue(), position);
        if (value instanceof Float x)   return new ScalarNode(x.doubleValue(), position);
        if (value == null || value instanceof String || value instanceof Long || value instanceof Double || value instanceof Boolean)
            return new ScalarNode(value, position);
        throw new IllegalArgumentException("a symbol table holds no " + value.getClass().getSimpleName());
    }

    /** RETURN: String, the namespace of the variant 'name': what stands before
     *          its last dot; all of it, where it has none. */
    private static String namespaceOf(String name) { return name.contains(".") ? name.substring(0, name.lastIndexOf('.')) : name; }

    /** A place of the text to come back to. */
    private record Place(int iLine, int iCol) {}

    /** A section around a place: its variant, and whether it applies. */
    private record Around(String word, boolean applies) {}

    /** Where the entry of a section that applies stands: its place, the path of
     *  the section's body, how deep it is, the sections around it. */
    private record Pick(Place place, int bodyPath, double depth, List<Around> context, Cell cell) {}

    /** THE ENTRY READ IS A CELL OF A FOLDED TABLE: its key stands in the table's
     *  head, 'key', written in quotes or not. All else about it is an entry's
     *  affair, a variant that adapts it included (README H-86). */
    private record Cell(String key, boolean quotedF) {}

    /** THE ENTRIES READ ARE THE ROWS OF A FOLDED TABLE: 'cellList' holds a Cell
     *  per column, null for a column whose name is a fault; 'faultF', the head
     *  holds one: no row is held to its count. 'listF', the rows stand in a
     *  list, without names. 'rowSet', the path of each row read. */
    private static final class Rows {
        final List<Cell>   cellList;
        final boolean      faultF, listF;
        final Set<Integer> rowSet = new HashSet<>();
        Rows(List<Cell> cellList, boolean faultF, boolean listF) { this.cellList = cellList; this.faultF = faultF; this.listF = listF; }
    }

    /** A member's name below an object's path; it begins with what it is: 'k' a
     *  key, 'i' a list's index, 'g' the 'given' block, '@' a section. */
    private record PathName(int path, String name) {}

    /** What a parse for the variants 'nameSet' knows: for every member that a
     *  section applying states a value of, the entry of the deepest -- found in
     *  the first reading, standing in the second ('applyF'). */
    private static final class Variation {
        final Set<String>            nameSet;
        boolean                      applyF  = false;
        final Map<Integer, Pick>     pickDb  = new HashMap<>();
        final Set<Integer>           applied = new HashSet<>();
        final Map<PathName, Integer> pathDb  = new HashMap<>();     // both readings'
        Variation(Set<String> nameSet) { this.nameSet = nameSet; }
    }

    /** THE OBJECTS AROUND A PLACE, innermost first: where a name of '$"..."',
     *  '!{ ... }' or '~[ ... ]' is looked up (intend/61), then the symbol tables
     *  handed in ('handedF'). A chain, not a list copied per level: a level
     *  costs one link. With 'selfKey', no object: the entry of a section read
     *  for that key -- '{selfKey}' names its general value 'node'; null, none
     *  stands above. */
    record Scope(Node node, Scope outer, String selfKey, boolean handedF) {
        Scope(ObjectNode object, Scope outer) { this(object, outer, null, false); }
    }

    /** RETURN: nothing; what follows an entry on its line is checked -- the
     *          entry began on line 'lineBefore'. */
    private static void afterEntry(Cursor cursor, String file, List<ParseFault> faultList, int lineBefore) {
        if (cursor.iCol == 0 && cursor.iLine > lineBefore) return;   // it left its line already
        if (cursor.iLine >= cursor.lineN) return;
        /* A '}' BEHIND A VALUE is no separator's business: it closes this
         * object, or the body says "unmatched '}'" itself.                  */
        String found = restOfLineFree(cursor, "}");
        if (stepForeign(cursor, file, faultList)) {
            if (restOfLineFree(cursor, "}") != null) cursor.skipEntry("}");
        } else if (found != null) {
            separatorFault(cursor, file, faultList, "a value", found);
            cursor.skipEntry("}");
        }
        if (cursor.mute == 0) cursor.foreignLine = -1;
    }

    /** The object whose sections stand here, and its path; the object is null
     *  for an object in a section. */
    private record Owner(ObjectNode object, int path) {}

    /** A section being read -- or an object inside one, which adapts the members
     *  of the general object of its name. 'recordF': it applies, and its entries
     *  are picked. */
    private record Section(int ownerPath, ObjectNode body, int bodyPath, double depth, List<Around> context, boolean recordF) {}

    /** THE SECTIONS OF ONE LEVEL: the first of them, and every one (H-71). */
    private static final class Level {
        String                          first = null;
        final Map<String, LevelSection> sectionDb = new HashMap<>();
    }
    private record LevelSection(Place place, int path, String base) {}

    /** A key a section states, checked when the text is read (H-73). */
    private record Pending(int path, String key, boolean objectF, Position position) {}

    /** ONE READING OF A TEXT.
     *
     *  THE PARSE KEEPS ITS OWN STACK (python hwucon, ruled 2026-12-20: "a
     *  'stack' instead of recursion ... so that I would not rely on the call
     *  stack size"): what is left to do lies on the heap, innermost last. A
     *  method that needs something read first says 'after(read, rest)' and
     *  returns: 'read' runs next, and 'rest' takes what it left in 'done'.
     *  MEASURED before: 1000 nested objects threw StackOverflowError. */
    private static final class Parse {
        final Cursor                    cursor;
        final String                    file;
        final Reading                   reading;
        final Variation                 vary;                       // null, read for no variant
        final ArrayList<Consumer<Node>> stack     = new ArrayList<>();
        Node                            done      = null;
        final List<ParseFault>          faultList;
        List<ParseFault>                faults;                     // where faults are said; a list nobody reads, else
        Scope                           handed    = null;
        final Set<String>               declared    = new LinkedHashSet<>();
        final Set<String>               ownDeclared = new HashSet<>();
        boolean                         declaredF = false;          // the text declared its own
        //  What the objects state GENERALLY -- what a variant may adapt (H-73):
        //  member path -> true for an object, false for a value.
        final Map<Integer, Boolean>     generalKind = new HashMap<>();
        final List<Pending>             pending     = new ArrayList<>();
        final Map<PathName, Integer>    pathDb;                     // AN OBJECT'S PATH IS A NUMBER
        int                             discard   = 0;              // > 0: a statement read into nothing
        Scope                           selfValue = null;           // the general value of the key an entry is read in the place of
        List<Around>                    around    = List.of();      // THE SECTIONS AROUND, outermost first

        Parse(List<SourceLine> lineList, String file, Reading reading, Variation vary) {
            this.cursor  = new Cursor(lineList);
            this.faultList = new FaultRoom(cursor, reading.faultMax);
            this.faults  = faultList;
            this.file    = file;
            this.reading = reading;
            this.vary    = vary;
            this.pathDb  = vary == null ? new HashMap<>() : vary.pathDb;
            for (int i = reading.given.size() - 1; i >= 0; --i) {
                ObjectNode table = reading.given.get(i);
                if (table.entryList.isEmpty() && table.privateKeys == null) continue;   // a declaration of variants alone
                handed = new Scope(table, handed, null, true);
            }
            for (ObjectNode table : reading.given) declared.addAll(table.variantList);
        }

        /** RETURN: Result, the document -- every entry up to the text's end -- and
         *          every fault. */
        Result result() {
            ObjectNode document = new ObjectNode(cursor.position());
            body(document, null, handed, 0, new Owner(document, 0), null);
            while (!stack.isEmpty()) stack.remove(stack.size() - 1).accept(done);
            document.variantList = List.copyOf(declared);
            checkAdapted();
            //  THE ROOM FOR FAULTS IS FULL: what stands is of a text cut short.
            if (cursor.stoppedF) return new Result(new ObjectNode(new Position(1, 1)), faultList);
            return new Result(document, faultList);
        }

        /** RETURN: nothing; 'read' runs next, then 'rest' with what it read. */
        void after(Runnable read, Consumer<Node> rest) { stack.add(rest); stack.add(ignored -> read.run()); }

        /** RETURN: nothing; a syntax fault is said at 'position'. */
        void fault(Position position, String message) { faults.add(new ParseFault(FaultKind.SYNTAX, file, position, message)); }

        /** RETURN: int, the path of the member 'name' of the object at 'path'
         *          ('PathName'). */
        int child(int path, String name) { return pathDb.computeIfAbsent(new PathName(path, name), k -> pathDb.size() + 1); }

        /** RETURN: nothing; the entries up to 'terminator' ("}", or null, the
         *          text's end) are read into 'node', which is what is 'done'.
         *          'outer' are the objects around it, 'path' names the body from
         *          the document, 'owner' is whose sections stand here, 'section'
         *          the section the body is of (null: none). */
        void body(ObjectNode node, String terminator, Scope outer, int path, Owner owner, Section section) {
            body(node, terminator, outer, path, owner, section, null);
        }

        /** RETURN: nothing; as 'body' -- 'rows': the entries are the rows of that
         *          folded table (null: none). */
        void body(ObjectNode node, String terminator, Scope outer, int path, Owner owner, Section section, Rows rows) {
            bodyGoesOn(node, terminator, new Scope(node, outer), path, owner, section, new Level(), rows);
        }

        private void bodyGoesOn(ObjectNode node, String terminator, Scope scope, int path, Owner owner, Section section,
                                Level level, Rows rows) {
            while (true) {
                skipBlank(cursor);
                if (stepForeign(cursor, file, faults)) continue;
                if (cursor.atEnd()) {
                    if (terminator != null) fault(cursor.position(), "unterminated object: '" + terminator + "' missing");
                    done = node;
                    return;
                }
                String c = cursor.peek();
                if (c.equals(terminator)) { cursor.skip(1); done = node; return; }
                if (!c.equals("}")) break;
                fault(cursor.position(), "unmatched '}'");
                cursor.skip(1);
            }
            int line = cursor.iLine;
            after(() -> {
                      if (section == null) entry(node, scope, path, null, owner, level, rows);
                      else                 sectionEntry(section, scope, path, owner, level, rows);
                  },
                  ignored -> {
                      afterEntry(cursor, file, faults, line);
                      bodyGoesOn(node, terminator, scope, path, owner, section, level, rows);
                  });
        }

        /** RETURN: nothing; one entry of 'section' is read into its body, and its
         *          key noted, to be checked against what the object states
         *          ('checkAdapted'). ITS FAULTS ARE SAID HERE, in every reading.
         *          In the first, a value of a section that applies is PICKED for
         *          its key where no deeper section picks one. */
        void sectionEntry(Section section, Scope scope, int path, Owner owner, Level level, Object form) {
            Place      begin = cursor.saved();
            ObjectNode body  = section.body;
            Cell       cell  = form instanceof Cell c ? c : null;
            String     key   = cell != null ? cell.key() : peekedKey();
            boolean    bareF = cell != null ? !cell.quotedF() : !cursor.peek().equals("\"");
            //  ONE MISTAKE, ONE FAULT: a key stated twice in the section, a path
            //  ('a.b') or 'given' -- refused as written -- is not checked too.
            if (key != null && cursor.mute == 0 && body.get(key) == null && !(bareF && (key.contains(".") || key.equals("given"))))
                pending.add(new Pending(section.ownerPath, key, peekedObjectF(form), cursor.position()));
            int n = body.entryList.size();
            after(() -> entry(body, scope, path, section, owner, level, form),
                  ignored -> {
                      if (!section.recordF || body.entryList.size() <= n) return;
                      Entry last = body.entryList.get(body.entryList.size() - 1);
                      if (last.node() instanceof ObjectNode) return;
                      vary.pickDb.merge(child(section.ownerPath, "k" + last.key()),
                                        new Pick(begin, section.bodyPath, section.depth, section.context, cell),
                                        (standing, pick) -> standing.depth < pick.depth ? pick : standing);
                  });
        }

        /** RETURN: String, the key that begins at the cursor; null, none does. The
         *          cursor stays. */
        String peekedKey() {
            if (cursor.peek().equals("@")) return null;
            Place  place = cursor.saved();
            String key   = parseKey(cursor, file, new ArrayList<>());
            //  A key that a foreign character parts from no binder is none: the
            //  entry says that alone (H-83).
            int k = gapEnd(cursor.text, cursor.iCol);
            if (key != null && k != blankEnd(cursor.text, cursor.iCol)
                && (k >= cursor.text.length() || ":{".indexOf(cursor.text.charAt(k)) < 0)) key = null;
            cursor.restore(place);
            return key;
        }

        /** RETURN: boolean, the entry at the cursor holds an object ('k { }',
         *          'k: { }', a table 'k [ ... ] { }', a row of one). The cursor
         *          stays. 'form': as 'entry' takes it. */
        boolean peekedObjectF(Object form) {
            if (form instanceof Rows) return true;
            if (form instanceof Cell) return cursor.peek().equals("{");
            Place place = cursor.saved();
            parseKey(cursor, file, new ArrayList<>());
            cursor.iCol = gapEnd(cursor.text, cursor.iCol);
            if (cursor.peek().equals("[")) parseHead("", new ArrayList<>());
            if (cursor.peek().equals(":")) { cursor.skip(1); cursor.iCol = gapEnd(cursor.text, cursor.iCol); }
            boolean objectF = cursor.peek().equals("{");
            cursor.restore(place);
            return objectF;
        }

        /** RETURN: nothing. A VARIANT ADAPTS WHAT STANDS (ruled 2026-12-21, README
         *          H-73): every key a section states must be stated by its object
         *          generally, an object as an object and a value as a value; a
         *          fault each, else -- the same in every reading. */
        void checkAdapted() {
            Set<Integer> refused = new HashSet<>();        // paths below a key refused: no second fault there
            pending.sort(Comparator.comparingInt((Pending p) -> p.position.line()).thenComparingInt(p -> p.position.column()));
            for (Pending p : pending) {
                int member = child(p.path, "k" + p.key);
                if (refused.contains(p.path)) { if (p.objectF) refused.add(member); continue; }
                Boolean kind = generalKind.get(member);
                if (p.objectF && !Boolean.TRUE.equals(kind)) refused.add(member);
                if (kind == null)
                    fault(p.position, "'" + p.key + "': the object states no '" + p.key + "'; a variant adapts what stands");
                else if (kind && !p.objectF)
                    fault(p.position, "'" + p.key + "' is an object; a variant adapts its members: '" + p.key + " { ... }'");
                else if (!kind && p.objectF)
                    fault(p.position, "'" + p.key + "' is a value, not an object; a variant replaces it as a value");
            }
        }

        /** RETURN: nothing; one 'key: value' pair -- or a variant section, or the
         *          declaration 'variants [ ... ]' -- is read into 'object', whose
         *          path is 'path'; faults recover at the next line. 'section' is
         *          the one the entry stands in directly, 'owner' whose sections
         *          stand here, 'level' the sections of this level. */
        void entry(ObjectNode object, Scope scope, int path, Section section, Owner owner, Level level) {
            entry(object, scope, path, section, owner, level, null);
        }

        /** RETURN: nothing; as 'entry' -- 'form': a Cell, the entry is a cell of a
         *          folded table and begins with its value; a Rows, it is a row of
         *          one; null, any other. */
        void entry(ObjectNode object, Scope scope, int path, Section section, Owner owner, Level level, Object form) {
            Cell cell = form instanceof Cell c ? c : null;
            Rows rows = form instanceof Rows w ? w : null;
            if (cursor.peek().equals("@") && cell == null) {
                if (rows != null) refusedSection(rows);
                else              section(owner, path, level, scope);
                return;
            }
            Place    begin       = cursor.saved();
            Position keyPosition = cursor.position();
            boolean  quotedF     = cell != null ? cell.quotedF() : cursor.peek().equals("\"");
            int      keyCol      = cursor.iCol;
            String   key         = cell != null ? cell.key() : parseKey(cursor, file, faults);
            if (key == null) { cursor.skipEntry("}"); return; }
            if (!quotedF && key.equals("include")) {
                //  'include' BARE IS REFUSED, IN QUOTES IT IS A KEY (2026-12-20).
                faults.add(new ParseFault(FaultKind.REFUSED, file, keyPosition,
                                          "'include' is not supported: a specification refers to nothing outside its file; a key of that name carries quotes: \"include\""));
                cursor.skipEntry("}");
                return;
            }
            //  Blanks only: a comment between a key and its binder leaves the
            //  key without one.
            //  A cell stands where its value begins; no binder is looked for.
            if (cell == null) cursor.iCol = blankEnd(cursor.text, cursor.iCol);
            //  A FOREIGN CHARACTER IS NAMED AND STEPPED OVER: where the binder
            //  stands behind it, the entry is read on (README H-83).
            if (cell == null && stepForeign(cursor, file, faults) && !cursor.peek().equals(":") && !cursor.peek().equals("{")
                && !(cursor.peek().equals("[") && (quotedF || !key.equals("given")))) {
                cursor.skipEntry("}");
                return;
            }
            if (!quotedF && key.equals("variants")) {
                declaration(keyPosition, path == 0 && section == null && around.isEmpty() && discard == 0);
                return;
            }
            //  A FOLDED TABLE (README H-85): the columns stand behind the key.
            Rows head = null;
            if (rows != null) {
                if (!cursor.peek().equals(":")) {
                    fault(cursor.position(), "a row of a table is written '" + (quotedF ? "\"" + key + "\"" : key) + ": [ ... ]'");
                    skipBlock("}");
                    return;
                }
            } else if (cell == null && cursor.peek().equals("[") && (quotedF || !key.equals("given"))) {
                head = parseHead(key, faults);
                if (head == null) { cursor.skipEntry("}"); return; }
            }
            if (cell == null && !boundF(cursor, key, keyCol, file, faults)) return;
            if (rows != null && !cursor.peek().equals("[")) {
                fault(cursor.position(), "a row of a table is written '[ ... ]', a cell per column");
                skipBlock("}");
                return;
            }
            //  A DOT IN A BARE KEY IS A PATH, as in HOCON (intend/61 o-10): a key
            //  in quotes is one key, dots and all.
            List<String> nameList = quotedF || key.indexOf('.') < 0 ? List.of(key) : List.of(key.split("\\.", -1));
            if (nameList.contains("")) {
                fault(keyPosition, "'" + key + "' is no path: a name is missing beside a dot");
                cursor.skipEntry("}");
                return;
            }
            int last = nameList.size() - 1;
            if (section != null && (last > 0 || (!quotedF && key.equals("given")))) {
                //  A SECTION ADAPTS ITS OBJECT MEMBER BY MEMBER, an object in it the
                //  members of the object of that name: written as the object is.
                fault(keyPosition, last == 0 ? "'given' stands in no variant section"
                      : "a variant section states keys as its object does, not '" + key + "': '"
                        + String.join(" { ", nameList.subList(0, last)) + " { " + nameList.get(last) + ": ... }'" + " }".repeat(last - 1));
                cursor.skipEntry("}");
                return;
            }
            boolean    generalF = section == null && cursor.mute == 0;
            boolean    applyF   = vary != null && vary.applyF && discard == 0 && section == null;
            ObjectNode holder   = object;
            Scope      seen     = scope;
            int        member;
            for (int k = 0, at = path; ; ++k) {
                boolean givenF = !quotedF && nameList.get(k).equals("given");
                member = child(at, givenF ? "g" : "k" + nameList.get(k));
                if (!givenF) {
                    if (generalF && k < last) generalKind.put(member, true);
                    if (applyF && vary.pickDb.containsKey(member)) {
                        overridden(begin, scope, path, holder, at, member, seen, nameList.subList(0, k + 1), form);
                        return;
                    }
                }
                if (k == last) break;
                holder = memberObject(holder, nameList.get(k), quotedF, key, keyPosition, file, faults);
                if (holder == null) { cursor.skipEntry("}"); return; }
                seen = new Scope(holder, seen);
                at   = member;
            }
            stated(holder, nameList.get(last), key, quotedF, keyPosition, seen, member, section, owner, generalF, cell, rows, head);
        }

        /** RETURN: nothing; the value of 'name' -- a member of 'object', at the path
         *          'member' -- is read and entered. The cursor stands before it. */
        private void stated(ObjectNode object, String name, String key, boolean quotedF, Position keyPosition, Scope scope,
                            int member, Section section, Owner owner, boolean generalF, Cell cell, Rows rows, Rows head) {
            //  AN OBJECT, HOWEVER IT IS WRITTEN: '{ }', a table of named rows, a row.
            boolean braceF = cursor.peek().equals("{") || rows != null;
            if (!quotedF && name.equals("given")) {
                //  THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates and
                //  expressions below, part of no result.
                if (!cursor.peek().equals("{")) {
                    after(() -> value(false, scope, 0),
                          ignored -> fault(keyPosition, "'given' holds the keys that templates and expressions name; it is written 'given { ... }'"));
                    return;
                }
                if (object.privateKeys == null) object.privateKeys = new ObjectNode(keyPosition);
                cursor.skip(1);
                body(object.privateKeys, "}", scope, member, new Owner(object.privateKeys, member), null);
                return;
            }
            Entry      standing = object.get(name);
            ObjectNode stands   = standing != null && standing.node() instanceof ObjectNode o ? o : null;
            Consumer<Node> enter = node -> {
                if (standing != null) fault(keyPosition, "duplicate key '" + key + "'; the first stands, this one is refused");
                else                  object.entryList.add(new Entry(name, keyPosition, node));
            };
            Scope seen = scope;
            if (section != null) {
                seen      = new Scope(generalValue(name, owner, scope), scope, name, false);
                selfValue = null;
            }
            if (rows != null && discard == 0 && !rows.rowSet.add(member)) {
                //  ONE MISTAKE, ONE FAULT: a row stated twice is refused whole.
                fault(keyPosition, "duplicate key '" + key + "'; the first stands, this one is refused");
                skipBlock("}");
                return;
            }
            if (section != null && braceF) {
                //  AN OBJECT IN A SECTION ADAPTS THE MEMBERS of the general object of
                //  its name (ruled 2026-12-21): read as a section of that object.
                cursor.skip(1);
                ObjectNode into  = stands != null ? stands : new ObjectNode(keyPosition);
                Section    inner = new Section(child(section.ownerPath, "k" + name), into, member, section.depth, section.context, section.recordF);
                Scope      inside = seen;
                after(() -> {
                          if (rows != null) row(rows, into, inside, member, new Owner(null, inner.ownerPath), inner);
                          else              body(into, "}", inside, member, new Owner(null, inner.ownerPath), inner, head);
                      },
                      ignored -> { if (stands != into) enter.accept(into); });
                return;
            }
            if (generalF) generalKind.put(member, braceF || stands != null);
            if (braceF && stands != null) {
                //  FURTHER MEMBERS OF AN OBJECT THAT STANDS: described, not merged.
                cursor.skip(1);
                if (rows != null) row(rows, stands, seen, member, new Owner(stands, member), null);
                else              body(stands, "}", seen, member, new Owner(stands, member), null, head);
                return;
            }
            Scope at = seen;
            after(() -> {
                      if (head != null && !braceF) rowList(head, at, member);
                      else if (head != null || rows != null) {
                          cursor.skip(1);
                          ObjectNode node = new ObjectNode(cursor.position());
                          if (rows != null) row(rows, node, at, member, new Owner(node, member), null);
                          else              body(node, "}", at, member, new Owner(node, member), null, head);
                      }
                      else value(cell != null, at, member);
                  },
                  node -> {
                      if (node == null) return;              // the value parser has recovered already
                      if (generalF) generalKind.put(member, node instanceof ObjectNode);
                      enter.accept(node);
                  });
        }

        /* ---------------------------------------------------- folded tables */
        /** RETURN: Rows, the columns of the folded table 'key'; the cursor stands
         *          on the '{' or ':' that opens its rows. null, no table stands
         *          here (fault recorded in 'said'). A column is a key, written as
         *          a key. A COLUMN THAT IS NONE is a fault, and the rows are read
         *          all the same: one mistake, one fault. */
        Rows parseHead(String key, List<ParseFault> said) {
            List<ParseFault>   foundList  = new ArrayList<>();   // said only where rows follow: '[ 1, 2 ]' behind
            List<Cell>         cellList   = new ArrayList<>();   // a key is a list whose ':' was forgotten
            List<List<String>> columnList = new ArrayList<>();   // name, then path, of every column that is one
            cursor.skip(1);
            while (true) {
                skipBlank(cursor);
                if (stepForeign(cursor, file, foundList)) continue;
                if (cursor.atEnd()) {
                    said.add(new ParseFault(FaultKind.SYNTAX, file, cursor.position(), "unterminated columns of '" + key + "': ']' missing"));
                    return null;
                }
                if (cursor.peek().equals("]")) { cursor.skip(1); break; }
                Position position = cursor.position();
                boolean  quotedF  = cursor.peek().equals("\"");
                String   name     = parseKey(cursor, file, foundList);
                if (name == null) { cellList.add(null); cursor.skipEntry("]"); continue; }
                String found = restOfLineFree(cursor, "]");
                if (stepForeign(cursor, file, foundList)) {
                    if (restOfLineFree(cursor, "]") != null) cursor.skipUnquoted();
                } else if (found != null) {
                    cursor.iCol = blankEnd(cursor.text, cursor.iCol);
                    foundList.add(new ParseFault(FaultKind.SYNTAX, file, cursor.position(),
                                                 "after a column stands ',' or the line's end, not " + whatItIs(found)));
                    cursor.skipUnquoted();
                }
                List<String> namePath = quotedF ? List.of(name) : List.of(name.split("\\.", -1));
                String       message  = columnRefused(name, namePath, quotedF, columnList);
                if (message != null) foundList.add(new ParseFault(FaultKind.SYNTAX, file, position, message));
                cellList.add(message == null ? new Cell(name, quotedF) : null);
            }
            String text = cursor.text;
            int    k    = cursor.iCol = blankEnd(text, cursor.iCol);
            if (k < text.length() && text.charAt(k) == ':')      k = blankEnd(text, k + 1);
            else if (k < text.length() && text.charAt(k) == '[') k = text.length();
            if (k >= text.length() || (text.charAt(k) != '{' && text.charAt(k) != '[')) {
                said.add(new ParseFault(FaultKind.SYNTAX, file, cursor.position(),
                                        "behind the columns of '" + key + "' stand its rows, '{' or ': ['; a list is written '" + key + ": [ ... ]'"));
                return null;
            }
            if (cellList.isEmpty()) foundList.add(new ParseFault(FaultKind.SYNTAX, file, cursor.position(), "a table has a column"));
            said.addAll(foundList);
            return new Rows(cellList, !foundList.isEmpty(), text.charAt(k) == '[');
        }

        /** RETURN: boolean, the path 'shorter' is the beginning of the path
         *          'longer', or the whole of it. */
        private boolean begins(List<String> longer, List<String> shorter) {
            return shorter.size() <= longer.size() && longer.subList(0, shorter.size()).equals(shorter);
        }

        /** RETURN: String, why the key 'name', the path 'namePath', is no column
         *          beside those of 'columnList' -- the name, then the path, of
         *          each; null, it is one, and 'columnList' has taken it. */
        private String columnRefused(String name, List<String> namePath, boolean quotedF, List<List<String>> columnList) {
            if (!quotedF && List.of("given", "variants", "include").contains(namePath.get(0)))
                return "'" + name + "' is no column; a key of that name carries quotes: \"" + name + "\"";
            if (namePath.contains("")) return "'" + name + "' is no path: a name is missing beside a dot";
            List<String> other = null;
            for (List<String> column : columnList) {
                List<String> path = column.subList(1, column.size());
                if (path.equals(namePath)) return "column '" + name + "' stands twice";
                //  THE FIRST COLUMN THAT LEADS THROUGH ITS PATH ...
                if (other == null && begins(path, namePath)) other = column;
            }
            if (other == null)
                //  ... or, where none does, the one whose path is the shortest
                //  beginning of it.
                for (List<String> column : columnList)
                    if (begins(namePath, column.subList(1, column.size())) && (other == null || column.size() < other.size())) other = column;
            if (other != null) return "column '" + name + "' and column '" + other.get(0) + "' state the same member";
            List<String> column = new ArrayList<>();
            column.add(name);
            column.addAll(namePath);
            columnList.add(column);
            return null;
        }

        /** RETURN: nothing; the rows of a folded table up to ']', an object each,
         *          are the ListNode 'done'. The cursor stands on the '['. */
        void rowList(Rows rows, Scope scope, int path) {
            Position position = cursor.position();
            cursor.skip(1);
            rowListGoesOn(rows, position, new ArrayList<>(), scope, path);
        }

        private void rowListGoesOn(Rows rows, Position position, List<Node> rowList, Scope scope, int path) {
            while (true) {
                skipBlank(cursor);
                if (stepForeign(cursor, file, faults)) continue;
                if (cursor.atEnd() || cursor.peek().equals("}")) {
                    fault(cursor.position(), "unterminated table: ']' missing" + (cursor.atEnd() ? "" : " before '}'"));
                    break;
                }
                if (cursor.peek().equals("]")) { cursor.skip(1); break; }
                if (cursor.peek().equals("@")) { refusedSection(rows); continue; }
                if (!cursor.peek().equals("[")) {
                    fault(cursor.position(), "a row of a table is written '[ ... ]', a cell per column");
                    skipBlock("]");
                    continue;
                }
                cursor.skip(1);
                int        line    = cursor.iLine;
                ObjectNode node    = new ObjectNode(cursor.position());
                int        rowPath = child(path, "i" + rowList.size());
                after(() -> row(rows, node, scope, rowPath, new Owner(node, rowPath), null),
                      read -> {
                          rowList.add(read);
                          if (cursor.iLine < cursor.lineN && !(cursor.iCol == 0 && cursor.iLine > line)) {
                              String found = restOfLineFree(cursor, "]");
                              if (found != null && !found.equals("}") && !foreignF(cursor.text, blankEnd(cursor.text, cursor.iCol))) {
                                  cursor.iCol = blankEnd(cursor.text, cursor.iCol);
                                  fault(cursor.position(), "after a row stands ',' or the line's end, not " + whatItIs(found));
                                  cursor.skipUnquoted();
                              }
                          }
                          rowListGoesOn(rows, position, rowList, scope, path);
                      });
                return;
            }
            done = new ListNode(Collections.unmodifiableList(rowList), position);
        }

        /** RETURN: nothing; the cells up to ']' are read as the members of 'node'
         *          that the columns name; 'node' is what is 'done'. The cursor
         *          stands behind the '['. A CELL IS READ BY 'entry', its column as
         *          the key: only so does a variant reach it (README H-86).
         *          'owner', 'section': as 'body' takes them. */
        void row(Rows rows, ObjectNode node, Scope outer, int path, Owner owner, Section section) {
            Position at = cursor.position();
            //  state: the cells read; 1, the count is not held against the row;
            //  the line of the cell read last.
            rowGoesOn(rows, node, new Position(at.line(), at.column() - 1), new Scope(node, outer), path, owner, section, new Level(),
                      new int[] { 0, rows.faultF ? 1 : 0, cursor.iLine });
        }

        private void rowGoesOn(Rows rows, ObjectNode node, Position begin, Scope scope, int path, Owner owner, Section section,
                               Level level, int[] state) {
            List<Cell> cellList = rows.cellList;
            while (true) {
                skipBlank(cursor);
                if (stepForeign(cursor, file, faults)) continue;
                if (cursor.peek().equals("]")) { cursor.skip(1); break; }
                boolean lostF = cursor.iLine > state[2] && rowBegins(state[1] != 0 || state[0] >= cellList.size());
                if (cursor.atEnd() || cursor.peek().equals("}") || lostF) {
                    //  THE NEXT ROW, or what holds the table, begins: the ']' is
                    //  missing -- said once, and never where a fault ate it.
                    if (!(lostF && state[1] != 0 && !rows.faultF)) fault(begin, "unterminated row: ']' missing");
                    if (lostF) cursor.restore(new Place(cursor.iLine, 0));
                    state[1] = 1;
                    break;
                }
                List<ParseFault> said   = faults;
                int              faultN = said.size();
                Place            before = cursor.saved();
                state[2] = cursor.iLine;
                Cell     cell = state[0] < cellList.size() ? cellList.get(state[0]) : null;
                Runnable read = () -> {
                    state[0] += 1;
                    if (cursor.saved().equals(before)) cursor.skip(1);
                    else if (said.size() == faultN && cursor.iLine < cursor.lineN) {
                        String found = restOfLineFree(cursor, "]");
                        if (stepForeign(cursor, file, faults)) {
                            String again = restOfLineFree(cursor, "]");
                            if (again != null && !again.equals("}")) cursor.skipUnquoted();
                        } else if (found != null && !found.equals("}")) {
                            cursor.iCol = blankEnd(cursor.text, cursor.iCol);
                            fault(cursor.position(), "after a cell stands ',' or the line's end, not " + whatItIs(found));
                            cursor.skipUnquoted();
                        }
                    }
                    if (said.size() > faultN) state[1] = 1;
                };
                if (cursor.peek().equals("@")) { refusedSection(rows); read.run(); continue; }
                if (cell == null) {
                    if (state[0] >= cellList.size() && state[1] == 0)
                        fault(cursor.position(), "the row has more cells than the table columns (" + cellList.size() + ")");
                    faults = new ArrayList<>();
                    after(() -> value(true, scope, 0),
                          ignored -> { faults = said; read.run(); rowGoesOn(rows, node, begin, scope, path, owner, section, level, state); });
                    return;
                }
                after(() -> {
                          if (section == null) entry(node, scope, path, null, owner, level, cell);
                          else                 sectionEntry(section, scope, path, owner, level, cell);
                      },
                      ignored -> { read.run(); rowGoesOn(rows, node, begin, scope, path, owner, section, level, state); });
                return;
            }
            if (state[0] < cellList.size() && state[1] == 0) {
                List<String> lacking = new ArrayList<>();
                for (Cell cell : cellList.subList(state[0], cellList.size())) lacking.add("'" + cell.key() + "'");
                fault(begin, "the row lacks " + String.join(", ", lacking) + "; a cell that holds nothing is written 'null'");
            }
            done = node;
        }

        /** RETURN: boolean, what begins at the cursor is the table's next row and
         *          no cell: 'key: [' -- or a bare '[' where 'bareF' says that no
         *          cell is due: behind a fault, behind the last column. The cursor
         *          stays. */
        private boolean rowBegins(boolean bareF) {
            String c = cursor.peek();
            if (c.equals("[")) return bareF;
            if (c.isEmpty() || c.equals("\n") || "]}@$!~{".contains(c)) return false;
            Place  place = cursor.saved();
            String key   = parseKey(cursor, file, new ArrayList<>());
            String text  = cursor.text;
            int    k     = blankEnd(text, cursor.iCol);
            cursor.restore(place);
            if (key == null || k >= text.length() || text.charAt(k) != ':') return false;
            k = blankEnd(text, k + 1);
            return k < text.length() && text.charAt(k) == '[';
        }

        private static final Pattern SECTION_NAMED_RE = Pattern.compile("@[A-Z0-9_.]*");

        /** RETURN: nothing. A variant section stands inside the folded table of
         *          'rows': a fault that names the form that adapts it, and the
         *          section is stepped over (README H-86). */
        private void refusedSection(Rows rows) {
            Matcher match = SECTION_NAMED_RE.matcher(cursor.text).region(cursor.iCol, cursor.text.length());
            String  named = match.lookingAt() ? match.group() : "@";
            fault(cursor.position(), "a table holds rows only; a variant adapts "
                  + (rows.listF ? "the list of rows from outside, as a whole: '" + named + " { <table> [ ... ]: [ ... ] }'"
                                : "a cell from outside: '" + named + " { <table> { <row> { <column>: ... } } }'"));
            skipBlock("}]");
        }

        /** RETURN: nothing. Steps over what is left of a faulty entry as
         *          'skipEntry' does -- and over the '{ }' and '[ ]' it opens, over
         *          as many lines as they take, texts and comments passed over. */
        private void skipBlock(String closerSet) {
            int depth = 0;
            while (!cursor.atEnd()) {
                String text = cursor.text;
                int    k    = cursor.iCol, n = text.length();
                while (k < n) {
                    char c = text.charAt(k);
                    if (c == '"') { for (++k; k < n && text.charAt(k) != '"'; k += text.charAt(k) == '\\' ? 2 : 1) {} }
                    else if (c == '#' || text.startsWith("//", k)) break;
                    else if (c == '{' || c == '[') ++depth;
                    else if (c == '}' || c == ']') {
                        if (depth == 0 && closerSet.indexOf(c) >= 0) { cursor.iCol = k; return; }
                        --depth;
                    }
                    else if (c == ',' && depth <= 0) { cursor.iCol = k; return; }
                    ++k;
                }
                cursor.skipLine();
                if (depth <= 0) return;
            }
        }

        /** RETURN: Node, the value that '{name}' names in the section's entry for
         *          'name' (ruled 2026-12-21): what the object states generally
         *          ABOVE the section (H-23) -- or, where the entry is read in the
         *          general key's place, the value standing there; null, none. */
        private Node generalValue(String name, Owner owner, Scope scope) {
            if (selfValue != null && selfValue.selfKey.equals(name)) return selfValue.node;
            ObjectNode stated = owner.object;
            if (stated == null) {
                //  An object in a section: its general object is the value the
                //  enclosing entry names, the innermost in scope.
                while (scope != null && scope.selfKey == null) scope = scope.outer;
                if (scope != null && scope.node instanceof ObjectNode o) stated = o;
            }
            Entry entry = stated == null ? null : stated.get(name);
            return entry == null ? null : entry.node();
        }

        /** RETURN: nothing. The entry beginning at 'begin' states the member
         *          'member' of 'object', at 'path', that a section applying
         *          overrides: the statement is read into nothing -- its faults
         *          remain faults -- and, where the member is stated the first time,
         *          THE ENTRY OF THE DEEPEST SECTION THAT APPLIES IS READ HERE, with
         *          the scope of this place: every relation below sees the variant's
         *          value (README H-73). Its faults were said where the section
         *          stands; here it is read without a word, '{name}' standing for
         *          the general value. */
        private void overridden(Place begin, Scope entryScope, int entryPath, ObjectNode object, int path, int member,
                                Scope scope, List<String> nameList, Object form) {
            cursor.restore(begin);
            discard += 1;
            ObjectNode general = new ObjectNode(cursor.position());
            after(() -> entry(general, entryScope, entryPath, null, new Owner(general, entryPath), new Level(), form), ignored -> {
                discard -= 1;
                if (!vary.applied.add(member)) return;
                //  THE GENERAL VALUE: the statement just read into nothing holds it,
                //  perhaps down a path.
                Node held = general;
                for (String further : nameList) {
                    Entry e = held instanceof ObjectNode o ? o.get(further) : null;
                    held = e == null ? null : e.node();
                }
                Pick             pick    = vary.pickDb.get(member);
                Place            behind  = cursor.saved();
                List<Around>     outer   = around;
                List<ParseFault> loud    = faults;
                Section          section = new Section(path, null, pick.bodyPath, pick.depth, pick.context, false);
                cursor.restore(pick.place);
                around    = pick.context;
                selfValue = new Scope(held, null, nameList.get(nameList.size() - 1), false);
                faults    = new ArrayList<>();
                cursor.mute     += 1;
                after(() -> entry(object, scope, pick.bodyPath, section, new Owner(object, path), new Level(), pick.cell), ignored2 -> {
                    cursor.mute     -= 1;
                    faults    = loud;
                    selfValue = null;
                    around    = outer;
                    cursor.restore(behind);
                });
            });
        }

        /** RETURN: String, the variant named behind the '@' at the cursor, "" where
         *          none is; it is stepped over, and the blanks behind it --
         *          foreign characters too, behind the '@' only where it is no
         *          relation's ('baseF'): 'sectionForeignF' is true then. */
        private boolean sectionForeignF;
        private String sectionWord(boolean baseF) {
            cursor.skip(1);
            if (!baseF && stepForeign(cursor, file, faults)) sectionForeignF = true;
            Matcher match = SECTION_PATH_RE.matcher(cursor.text).region(Math.min(cursor.iCol, cursor.text.length()), cursor.text.length());
            String  word  = match.lookingAt() ? match.group() : "";
            cursor.iCol = blankEnd(cursor.text, cursor.iCol + word.length());
            if (stepForeign(cursor, file, faults)) sectionForeignF = true;
            return word;
        }

        /** RETURN: String, what is wrong with a section for the variant 'word' at
         *          this place; null, nothing. */
        private String sectionFault(String word, Level level) {
            if (word.isEmpty()) return "'@' alone names no variant: a section is '@<NAMESPACE>.<VARIANT> { ... }'";
            String namespace = namespaceOf(word);
            if (namespace.equals(word)) {
                List<String> full = declared.stream().filter(v -> v.endsWith("." + word)).map(v -> "'@" + v + "'").toList();
                return "'@" + word + "' names no variant: a section names a variant with its namespace, "
                       + (full.isEmpty() ? "'@<NAMESPACE>." + word + "'" : String.join(" or ", full));
            }
            if (!declared.contains(word)) {
                List<String> member = declared.stream().filter(v -> v.contains(".") && namespaceOf(v).equals(namespace)).map(v -> "@" + v).toList();
                return "'@" + word + "' is not declared"
                       + (member.isEmpty() ? ": 'variants [ ... ]' above declares no namespace '" + namespace + "'"
                                           : "; '" + namespace + "' has " + String.join(", ", member));
            }
            if (level.first != null && !namespaceOf(level.first).equals(namespace))
                return "'@" + word + "' stands beside '@" + level.first + "': the sections of one level select within one namespace";
            if (level.sectionDb.containsKey(word)) return "'@" + word + "' stands twice at this level";
            for (int i = around.size() - 1; i >= 0; --i) {
                String outer = around.get(i).word;
                if (!outer.split("\\.")[0].equals(word.split("\\.")[0])) continue;
                return word.startsWith(outer + ".") ? null : "'@" + word + "' inside '@" + outer + "' can never apply";
            }
            return null;
        }

        /** RETURN: nothing; the variant section '@NAMESPACE.NAME { ... }' at the
         *          cursor is read, at the level 'level' of the body 'path'; its
         *          entries belong to 'owner'. It applies where its variant is read
         *          for and every section around it applies; every section is read
         *          for its faults in every reading (README H-70 .. H-74). */
        void section(Owner owner, int path, Level level, Scope scope) {
            Position position = cursor.position(), basePosition = null;
            sectionForeignF = false;
            String   word = sectionWord(false), base = null;
            //  A VARIANT RELATION (ruled 2026-12-21): '@OS.MACOS : @OS.BSD { ... }' --
            //  here MACOS reads as BSD does, and as its own entries say.
            if (cursor.peek().equals(":")) {
                cursor.skip(1);
                cursor.iCol  = blankEnd(cursor.text, cursor.iCol);
                if (stepForeign(cursor, file, faults)) sectionForeignF = true;
                basePosition = cursor.position();
                base         = cursor.peek().equals("@") ? sectionWord(true) : "";
            }
            if (!cursor.peek().equals("{")) {
                if (!sectionForeignF) fault(cursor.position(), "a variant section is written '@" + (word.isEmpty() ? "<NAMESPACE>.<VARIANT>" : word) + " { ... }'");
                cursor.skipEntry("}");
                return;
            }
            cursor.skip(1);
            Place  place = cursor.saved();
            String wrong = sectionFault(word, level);
            if (wrong != null) { fault(position, wrong); base = null; }
            else if (base != null) {
                String faulty = base.isEmpty() ? "'@" + word + " :' relates to a section: '@" + word + " : @<NAMESPACE>.<VARIANT> { ... }'"
                    : !namespaceOf(base).equals(namespaceOf(word))
                    ? "'@" + base + "' lies in another namespace than '@" + word + "': a variant relates to one of its own namespace"
                    : !level.sectionDb.containsKey(base)
                    ? "'@" + word + " : @" + base + "': no section '@" + base + "' stands above at this level; a variant relates to one stated before it"
                    : null;
                if (faulty != null) { fault(basePosition, faulty); base = null; }
            }
            int bodyPath = child(path, "@" + word);
            if (wrong == null) {
                if (level.first == null) level.first = word;
                level.sectionDb.put(word, new LevelSection(place, bodyPath, base));
                reading.seen.add(word);
            }
            boolean applies = wrong == null && vary != null && discard == 0 && vary.nameSet.contains(word)
                              && around.stream().allMatch(Around::applies);
            if (applies) reading.triggered.add(word);
            List<Around> outer   = around;
            List<Around> context = new ArrayList<>(around);
            context.add(new Around(word, applies));
            around = Collections.unmodifiableList(context);
            Runnable own = () -> {
                cursor.restore(place);
                ObjectNode body = new ObjectNode(position);
                after(() -> body(body, "}", scope, bodyPath, owner,
                                 new Section(owner.path, body, bodyPath, context.size(), context, applies && !vary.applyF)),
                      ignored -> around = outer);
            };
            if (applies && !vary.applyF) related(base, 1, level, scope, owner, position, context, own);
            else                         own.run();
        }

        /** RETURN: nothing. THE SECTIONS 'base' RELATES TO, and it, apply here as
         *          well, beneath the one that names them: read again in silence,
         *          picking, each a step shallower than the one before; then 'rest'. */
        private void related(String base, int k, Level level, Scope scope, Owner owner, Position position, List<Around> context,
                             Runnable rest) {
            if (base == null) { rest.run(); return; }
            LevelSection     further = level.sectionDb.get(base);
            List<ParseFault> loud    = faults;
            cursor.restore(further.place);
            faults = new ArrayList<>();
            cursor.mute  += 1;
            after(() -> body(new ObjectNode(position), "}", scope, further.path, owner,
                             new Section(owner.path, new ObjectNode(position), further.path, context.size() - k / 1000.0, context, true)),
                  ignored -> {
                      cursor.mute  -= 1;
                      faults = loud;
                      related(further.base, k + 1, level, scope, owner, position, context, rest);
                  });
        }

        /** RETURN: nothing; 'variants [ ... ]' is read at the cursor (behind the
         *          key) -- a tree of names, '@' before each namespace -- into
         *          'declared' where it is the text's one declaration at its
         *          outermost level ('topF'); read for its faults alone, else
         *          (README H-70). */
        void declaration(Position keyPosition, boolean topF) {
            if (cursor.peek().equals(":")) {
                cursor.skip(1);
                cursor.iCol = blankEnd(cursor.text, cursor.iCol);
                stepForeign(cursor, file, faults);
            }
            if (!cursor.peek().equals("[")) {
                fault(keyPosition, "'variants' declares the variants of a text: 'variants [ @OS [ WINDOWS, LINUX ] ]'");
                cursor.skipEntry("}");
                return;
            }
            if (!topF)          fault(keyPosition, "'variants' is declared at the outermost level of a text");
            else if (declaredF) fault(keyPosition, "'variants' is declared once in a text");
            boolean keepF = topF && !declaredF;
            if (keepF) declaredF = true;
            cursor.skip(1);
            //  THE LISTS OPEN, innermost last: the path they declare members of (""
            //  the outermost, FAULTY one whose name was refused or is missing).
            final String FAULTY = "?";
            ArrayList<String> open = new ArrayList<>(List.of(""));
            String   last = null, bare = null;
            Position barePosition = null;
            while (true) {
                skipBlank(cursor);
                if (stepForeign(cursor, file, faults)) continue;
                if (cursor.atEnd()) { fault(cursor.position(), "unterminated declaration: ']' missing"); return; }
                String   c        = cursor.peek();
                Position position = cursor.position();
                if (!c.equals("[") && bare != null) {
                    fault(barePosition, "'@" + bare + "' declares no variant: '@" + bare + " [ <NAME>, ... ]'");
                    bare = null;
                }
                if (c.equals("]")) {
                    cursor.skip(1);
                    open.remove(open.size() - 1);
                    last = null;
                    if (open.isEmpty()) return;
                    continue;
                }
                if (c.equals("[")) {
                    cursor.skip(1);
                    if (last == null) fault(position, "'[' follows a name: '<NAME> [ ... ]'");
                    open.add(last == null ? FAULTY : last);
                    last = null;
                    bare = null;
                    continue;
                }
                String  prefix = open.get(open.size() - 1);
                boolean atF    = c.equals("@");
                if (atF) { cursor.skip(1); stepForeign(cursor, file, faults); }
                Matcher match = VARIANT_NAME_RE.matcher(cursor.text).region(Math.min(cursor.iCol, cursor.text.length()), cursor.text.length());
                if (!match.lookingAt()) {
                    String found = cursor.peekCharacter();
                    fault(position, whatItIs(found.strip()) + " cannot stand in 'variants [ ... ]'");
                    cursor.skip(Math.max(1, found.length()));
                    last = null;
                    continue;
                }
                String word = match.group();
                cursor.skip(word.length());
                last = FAULTY;
                if (prefix.equals(FAULTY)) {
                    //  inside a list already refused
                } else if (!VARIANT_WRITTEN_RE.matcher(word).matches())
                    fault(position, "'" + word + "': a variant is written in capitals, digits and '_'");
                else if (prefix.isEmpty() && !atF)
                    fault(position, "'" + word + "': a namespace is written '@" + word + "'");
                else if (!prefix.isEmpty() && atF)
                    fault(position, "'@" + word + "': a member is written without '@'");
                else {
                    last = prefix.isEmpty() ? word : prefix + "." + word;
                    if (keepF && !ownDeclared.add(last)) fault(position, "'@" + last + "' is declared twice");
                    //  A NAME A TABLE HANDED IN DECLARES TOO is the same name: the
                    //  declarations meet, they do not collide.
                    else if (keepF) declared.add(last);
                    if (prefix.isEmpty()) { bare = word; barePosition = position; }
                }
                int k = blankEnd(cursor.text, cursor.iCol);
                if (k < cursor.text.length() && ",[]#".indexOf(cursor.text.charAt(k)) < 0 && !foreignF(cursor.text, k)
                    && !cursor.text.startsWith("//", k)) {
                    fault(position, "after a name stands ',', '[', ']' or the line's end, not "
                                    + whatItIs(new String(Character.toChars(cursor.text.codePointAt(k)))));
                    cursor.iCol = k;
                    cursor.skipUnquoted();
                }
            }
        }

        /** RETURN: nothing; the value here is read, 'done' -- null where nothing
         *          usable stands here (fault recorded). It is the member at 'path';
         *          'inListF': an empty value has no key it could belong to. */
        void value(boolean inListF, Scope scope, int path) {
            ValueBegin v = valueBegin(cursor, file, faults, inListF, scope);
            switch (v.step) {
                case VALUE_OBJECT -> {
                    ObjectNode node = new ObjectNode(cursor.position());
                    body(node, "}", scope, path, new Owner(node, path), null);
                }
                case VALUE_LIST   -> list(v.position, new ArrayList<>(), scope, path);
                case VALUE_JOINED -> joined(v.position, new ArrayList<>(), scope, path, false);
                default           -> done = v.node;
            }
        }

        /** RETURN: String, "]" or "" where the list ends here -- its ']' stepped
         *          over, or missing (fault recorded); null, an item stands here. */
        private boolean listForeignF;                 // it stepped over a foreign character
        private String listEnd() {
            listForeignF = false;
            while (true) {
                skipBlank(cursor);
                if (stepForeign(cursor, file, faults)) { listForeignF = true; continue; }
                if (cursor.atEnd()) { fault(cursor.position(), "unterminated list: ']' missing"); return ""; }
                String c = cursor.peek();
                if (c.equals("]")) { cursor.skip(1); return c; }
                //  A BRACE CLOSES THE OBJECT AROUND THE LIST: the ']' was forgotten.
                //  Said once, the brace left to its owner.
                if (c.equals("}")) { fault(cursor.position(), "unterminated list: ']' missing before '}'"); return ""; }
                if (!c.equals(",")) return null;
                cursor.skip(1);
            }
        }

        /** RETURN: nothing; the list's items from here on are read behind
         *          'itemList', the ListNode 'done'. */
        private void list(Position position, List<Node> itemList, Scope scope, int path) {
            if (listEnd() != null) { done = new ListNode(Collections.unmodifiableList(itemList), position); return; }
            Place before = cursor.saved();
            after(() -> value(true, scope, child(path, "i" + itemList.size())), item -> {
                if (item != null) { itemList.add(item); itemEndF(); }
                //  NO VALUE READ AND NOTHING CONSUMED: step over the character the
                //  value refused, or the loop never ends.
                else if (cursor.saved().equals(before)) cursor.skip(1);
                list(position, itemList, scope, path);
            });
        }

        /** RETURN: boolean, what follows an item on its line may; false, not: one
         *          fault, the junk stepped over to the next ',', closer or line end
         *          (python hwucon, 2026-12-20). */
        private boolean itemEndF() {
            if (cursor.iLine >= cursor.lineN) return true;
            if (stepForeign(cursor, file, faults)) {
                String rest = restOfLineFree(cursor, "]");
                if (rest != null && !rest.equals("}")) cursor.skipUnquoted();
                return false;
            }
            String found = restOfLineFree(cursor, "]");
            if (found == null || found.equals("}")) return true;
            separatorFault(cursor, file, faults, "an item", found);
            cursor.iCol = blankEnd(cursor.text, cursor.iCol);
            cursor.skipUnquoted();
            return false;
        }

        /** RETURN: nothing; the LIST RELATION '~[ ... ]' is read from here on (ruled
         *          2026-12-21): its items in the order written, every '{name}'
         *          replaced by the items of the LIST the key 'name' holds above.
         *          'done' the ListNode; null, faulty (faults recorded). It joins,
         *          and nothing else. */
        private void joined(Position position, List<Node> itemList, Scope scope, int path, boolean faultyF) {
            while (true) {
                String end = listEnd();
                if (listForeignF) faultyF = true;
                if (end != null) {
                    done = faultyF || end.isEmpty() ? null : new ListNode(Collections.unmodifiableList(itemList), position);
                    return;
                }
                if (!cursor.peek().equals("{")) break;
                Position at    = cursor.position();
                int      iLine = cursor.iLine;
                Object[] found = nameAt(cursor.text, cursor.iCol, file, i -> placeAt(cursor, iLine, i), faults);
                Name     name  = (Name) found[0];
                Node     node  = name == null ? null : lookup(name, scope);
                cursor.iCol = (Integer) found[1];
                if (node instanceof ListNode list) itemList.addAll(list.itemList());
                else {
                    faultyF = true;
                    if (name != null)
                        fault(at, node == null ? notFound(name, scope)
                                  : "'{" + name + "}' holds " + kindText(node) + "; a list relation joins lists only");
                }
                if (!itemEndF()) faultyF = true;
            }
            Place   before = cursor.saved();
            boolean soFar  = faultyF;
            after(() -> value(true, scope, child(path, "i" + itemList.size())), item -> {
                boolean okF = item != null;
                if (okF) { itemList.add(item); okF = itemEndF(); }
                else if (cursor.saved().equals(before)) cursor.skip(1);
                joined(position, itemList, scope, path, soFar || !okF);
            });
        }
    }

    /** RETURN: String, the bare key that begins at 'i' -- HOCON's unquoted
     *          text: up to the first character of KEY_STOP, a foreign one, a '//' or the
     *          line's end, blanks at its end dropped; empty where none. */
    private static String bareKey(String text, int i) {
        int k = Math.min(i, text.length());
        while (k < text.length() && KEY_STOP.indexOf(text.charAt(k)) < 0 && !foreignF(text, k) && !text.startsWith("//", k)) ++k;
        int e = k;
        while (e > i && (text.charAt(e - 1) == ' ' || text.charAt(e - 1) == '\t')) --e;
        return i < e ? text.substring(i, e) : "";
    }

    /** RETURN: String, null where what follows a value on its line is a ',',
     *          the line's end, a comment, or 'closer'; else what stands there.
     *          A BLANK NEVER SEPARATES (intend/61 o-10, ruled 2026-12-19). */
    private static String restOfLineFree(Cursor cursor, String closer) {
        String text = cursor.text;
        int    k    = blankEnd(text, cursor.iCol);
        if (k >= text.length() || text.charAt(k) == '#' || text.charAt(k) == ',' || text.startsWith("//", k)) return null;
        String c = new String(Character.toChars(text.codePointAt(k)));
        if (closer != null && c.equals(closer)) return null;
        return c;
    }

    private static void separatorFault(Cursor cursor, String file, List<ParseFault> faultList, String what, String found) {
        Position at = cursor.position();
        faultList.add(new ParseFault(FaultKind.SYNTAX, file,
                                     new Position(at.line(), at.column() + blankEnd(cursor.text, cursor.iCol) - cursor.iCol),
                                     "after " + what + " stands ',' or the line's end, not " + whatItIs(found)));
    }

    /** RETURN: boolean, nothing but blanks, a comment, or a ',', '}' or ']'
     *          follows 'i' on the line: a binder stands without its value. */
    private static boolean valueMissing(String text, int i) {
        int k = blankEnd(text, i);
        return k >= text.length() || "#,}]".indexOf(text.charAt(k)) >= 0 || text.startsWith("//", k);
    }

    /** RETURN: ObjectNode, the object the member 'name' of 'objectNode'
     *          holds -- made, and empty, where none stands yet; null, the
     *          member stands and holds no object (fault recorded). */
    private static ObjectNode memberObject(ObjectNode objectNode, String name, boolean quotedF, String key,
                                           Position keyPosition, String file, List<ParseFault> faultList) {
        if (name.equals("given") && !quotedF) {
            if (objectNode.privateKeys == null) objectNode.privateKeys = new ObjectNode(keyPosition);
            return objectNode.privateKeys;
        }
        Entry standing = objectNode.get(name);
        if (standing == null) {
            ObjectNode result = new ObjectNode(keyPosition);
            objectNode.entryList.add(new Entry(name, keyPosition, result));
            return result;
        }
        if (standing.node() instanceof ObjectNode o) return o;
        faultList.add(new ParseFault(FaultKind.SYNTAX, file, keyPosition,
                                     "'" + name + "' holds " + kindText(standing.node()) + "; '" + key + "' cannot describe a member of it"));
        return null;
    }

    /** RETURN: boolean, the key is bound: the cursor stands before its value, or
     *          at the brace that binds without a sign; false, it is not (fault
     *          recorded, the parse recovered). 'keyCol': where the key began. */
    private static boolean boundF(Cursor cursor, String key, int keyCol, String file, List<ParseFault> faultList) {
        String c = cursor.peek();
        if (c.equals(":")) {
            cursor.skip(1);
            boolean foreignF = stepForeign(cursor, file, faultList);
            if (valueMissing(cursor.text, cursor.iCol)) {
                //  A BINDER WITH NO VALUE (intend/61 o-10): nothing is written 'null'.
                if (!foreignF) faultList.add(new ParseFault(FaultKind.SYNTAX, file, cursor.position(),
                                             "a value is missing after ':'; nothing is written 'null'"));
                int k = blankEnd(cursor.text, cursor.iCol);
                if (k < cursor.text.length() && ",}]".indexOf(cursor.text.charAt(k)) >= 0) cursor.iCol = k;
                else cursor.skipEntry("}");
                return false;
            }
            skipSpace(cursor);
        } else if (c.equals("{")) {
            // a brace binds without a sign
        } else if (c.equals("+") && cursor.peek(1).equals("=")) {
            faultList.add(new ParseFault(FaultKind.REFUSED, file, cursor.position(), "'+=' does not exist here"));
            cursor.skipEntry("}");
            return false;
        } else if (c.equals("=")) {
            //  ONLY ':' BINDS (intend/61 o-10, ruled 2026-12-19).
            faultList.add(new ParseFault(FaultKind.REFUSED, file, cursor.position(),
                                         "'=' does not exist here: a key is bound with ':'"));
            cursor.skipEntry("}");
            return false;
        } else if (!c.isEmpty() && !c.equals("\n") && KEY_STOP.contains(c) && !",}]#".contains(c)) {
            String written = cursor.text.substring(keyCol).split("[:{=]", 2)[0].replaceAll("^[ \t]+|[ \t]+$", "");
            faultList.add(new ParseFault(FaultKind.SYNTAX, file, cursor.position(),
                                         "'" + c + "' cannot stand in a bare key: a key with it carries quotes: \"" + written + "\""));
            cursor.skipEntry("}");
            return false;
        } else {
            faultList.add(new ParseFault(FaultKind.SYNTAX, file, cursor.position(),
                                         "expected ':' or '{' after key '" + key + "'"));
            cursor.skipEntry("}");
            return false;
        }
        return true;
    }

    /** RETURN: String, the key here; null where no key stands here (fault
     *          recorded). */
    private static String parseKey(Cursor cursor, String file, List<ParseFault> faultList) {
        if (cursor.peek().equals("\"")) {
            Position begin = cursor.position();
            if (cursor.text.startsWith(TRIPLE_QUOTE, cursor.iCol)) {
                faultList.add(new ParseFault(FaultKind.SYNTAX, file, begin,
                                             "a text of several lines is no key: a key stands in one pair of double quotes"));
                return null;
            }
            String key = parseQuoted(cursor, file, faultList);
            if (key != null && key.isEmpty()) {
                faultList.add(new ParseFault(FaultKind.SYNTAX, file, begin, "a key is not empty"));
                return null;
            }
            return key;
        }
        String text = bareKey(cursor.text, cursor.iCol);
        if (text.isEmpty() || allIn(text, OPERATOR_SET) || text.equals("$")) {
            faultList.add(new ParseFault(FaultKind.SYNTAX, file, cursor.position(),
                                         "expected a key, found " + whatItIs(text.isEmpty() ? cursor.peekCharacter().strip() : text)));
            return null;
        }
        cursor.skip(text.length());
        return text;
    }

    /** What a value is here: read, or the beginning of an object, a list, or a
     *  list relation. */
    private static final int VALUE_READ = 0, VALUE_OBJECT = 1, VALUE_LIST = 2, VALUE_JOINED = 3;
    private record ValueBegin(int step, Node node, Position position) {}

    /** RETURN: ValueBegin -- VALUE_READ with the value here, a scalar, or
     *          null where nothing usable stands here (fault recorded);
     *          VALUE_OBJECT, VALUE_LIST or VALUE_JOINED, a '{', '[' or '~[' opens
     *          one, stepped over: the caller reads it. 'inListF': an empty value
     *          has no key it could belong to. */
    private static ValueBegin valueBegin(Cursor cursor, String file, List<ParseFault> faultList, boolean inListF,
                                         Scope scope) {
        skipSpace(cursor);
        Position position = cursor.position();
        String   c        = cursor.peek();
        Node     node;
        if (c.equals("{")) {
            cursor.skip(1);
            return new ValueBegin(VALUE_OBJECT, null, position);
        } else if (c.equals("[")) {
            cursor.skip(1);
            return new ValueBegin(VALUE_LIST, null, position);
        } else if (c.equals("~") && cursor.peek(1).equals("[")) {
            cursor.skip(2);
            return new ValueBegin(VALUE_JOINED, null, position);
        } else if (c.equals("$") && cursor.peek(1).equals("\"")) {
            node = parseTemplate(cursor, position, file, faultList, scope);
        } else if (c.equals("!") && cursor.peek(1).equals("{")) {
            node = parseDerived(cursor, position, file, faultList, scope);
        } else if (c.equals("!") && cursor.peek(1).equals("\"")) {
            //  '!"..."', the expression's former spelling: refused, naming
            //  the one it has now (ruled 2026-12-21).
            int k = cursor.iCol + 2;
            while (k < cursor.text.length() && cursor.text.charAt(k) != '"') {
                if (cursor.text.charAt(k) == '{') {
                    int close = referenceEnd(cursor.text, k);
                    if (close == -1) { k = cursor.text.length(); break; }
                    k = close;
                }
                ++k;
            }
            faultList.add(new ParseFault(FaultKind.SYNTAX, file, position,
                                         "an expression is written '!{ ... }', not '!\"...\"'"));
            cursor.iCol = k < cursor.text.length() ? k + 1 : cursor.text.length();
            node = null;
        } else if (c.equals("\"") && cursor.peek(1).equals("\"") && cursor.peek(2).equals("\"")) {
            String value = parseTripleQuoted(cursor, file, faultList);
            node = value == null ? null : new ScalarNode(value, position);
        } else if (c.equals("\"")) {
            String value = parseQuoted(cursor, file, faultList);
            node = value == null ? null : new ScalarNode(value, position);
        } else if (c.equals("$") && cursor.peek(1).equals("{")) {
            faultList.add(new ParseFault(FaultKind.REFUSED, file, position,
                                         "substitutions '${...}' do not exist here: a specification refers to nothing outside its file"));
            cursor.skipEntry("}]");
            node = null;
        } else {
            node = parseBare(cursor, position, file, faultList, inListF);
        }
        return new ValueBegin(VALUE_READ, node, position);
    }

    /** RETURN: String, the text between three double quotes and the next
     *          three, over as many lines as it takes, AS WRITTEN (no escape
     *          resolved), laid out as a docstring ('cleandoc'); null where no
     *          closing three quotes stand before the end (fault recorded). */
    private static String parseTripleQuoted(Cursor cursor, String file, List<ParseFault> faultList) {
        Position begin = cursor.position();
        cursor.skip(3);
        List<String> pieceList = new ArrayList<>();
        while (!cursor.atEnd()) {
            String text = cursor.text;
            int    end  = cursor.iCol <= text.length() ? text.indexOf(TRIPLE_QUOTE, cursor.iCol) : -1;
            if (end >= 0) {
                pieceList.add(text.substring(cursor.iCol, end));
                cursor.iCol = end + 3;
                return cleandoc(String.join("\n", pieceList));
            }
            pieceList.add(cursor.iCol <= text.length() ? text.substring(cursor.iCol) : "");
            cursor.skipLine();
        }
        faultList.add(new ParseFault(FaultKind.SYNTAX, file, begin,
                                     "unterminated triple-quoted string: closing '\"\"\"' missing"));
        return null;
    }

    /** RETURN: String, the quoted string's content, escapes ('\n', '\t',
     *          '\"', '\\'; any other character stands for itself) resolved;
     *          null where it is unterminated at its line's end (fault
     *          recorded, the cursor at the line's end). */
    private static String parseQuoted(Cursor cursor, String file, List<ParseFault> faultList) {
        return parseQuoted(cursor, file, faultList, false);
    }

    /** RETURN: as above -- with 'referenceF' (a template) what stands between
     *          '{' and its '}' AS WRITTEN: there a double quote opens a key
     *          and ends no string (intend/61, ruled 2026-12-19). */
    private static String parseQuoted(Cursor cursor, String file, List<ParseFault> faultList, boolean referenceF) {
        Position begin = cursor.position();
        String   text  = cursor.text;
        int      i     = cursor.iCol + 1;                    // past the opening quote
        Matcher  plain = QUOTED_PLAIN_RE.matcher(text);
        plain.region(Math.min(i, text.length()), text.length());
        if (plain.lookingAt() && !(referenceF && plain.group(1).indexOf('{') >= 0)) {
            cursor.iCol = plain.end();
            return plain.group(1);
        }
        StringBuilder piece   = new StringBuilder();
        boolean       faultyF = false;
        while (true) {
            if (i >= text.length()) {
                faultList.add(new ParseFault(FaultKind.SYNTAX, file, begin, "unterminated string"));
                cursor.iCol = i;
                return null;
            }
            char c = text.charAt(i);
            if (c == '"') {
                cursor.iCol = i + 1;
                return faultyF ? null : piece.toString();
            } else if (c == '\\' && i + 1 < text.length()) {
                String escaped = new String(Character.toChars(text.codePointAt(i + 1)));
                switch (escaped) {
                    case "n"  -> piece.append('\n');
                    case "t"  -> piece.append('\t');
                    case "\"" -> piece.append('"');
                    case "\\" -> piece.append('\\');
                    default   -> {
                        //  NO ESCAPE: '\q', '\u00e9', 'C:\data' (intend/61 #1).
                        faultList.add(new ParseFault(FaultKind.SYNTAX, file, placeAt(cursor, cursor.iLine, i),
                                                     "'\\" + escaped + "' is no escape; a backslash is written '\\\\'"));
                        faultyF = true;
                    }
                }
                i += 1 + escaped.length();
            } else if (c == '\\') {
                i += 1;                                  // at the line's end: unterminated
            } else if (c == '{' && referenceF && !text.startsWith("{{", i)) {
                int end = referenceEnd(text, i);
                if (end == -1) {
                    faultList.add(new ParseFault(FaultKind.SYNTAX, file, placeAt(cursor, cursor.iLine, i),
                                                 "'{' opens no name: '}' missing; a brace is written '{{'"));
                    cursor.iCol = text.length();
                    return null;
                }
                piece.append(text, i, end + 1);
                i = end + 1;
            } else if (c == '{' && referenceF) {
                piece.append("{{");
                i += 2;
            } else {
                piece.append(c);
                i += 1;
            }
        }
    }

    /** RETURN: ScalarNode, the bare token here -- a boolean, a number, or a
     *          spelling of nothing; null where it is none of those (fault
     *          recorded): a string value is written in double quotes. */
    private static ScalarNode parseBare(Cursor cursor, Position position, String file, List<ParseFault> faultList,
                                        boolean inListF) {
        String raw = token(cursor.text, cursor.iCol);
        //  A SIGN STANDING APART from its digits: '- 0.12'; where nothing but
        //  blanks lies between it and a number, the two are one number.
        if (raw.equals("+") || raw.equals("-")) {
            String text  = cursor.text;
            int    start = blankEnd(text, cursor.iCol + 1);
            String after = token(text, start);
            //  The two must make ONE number: '- -1.5e3' does not (python hwucon).
            if (!after.isEmpty() && number(after) != NOT_A_TOKEN && number(raw + after) != NOT_A_TOKEN) {
                cursor.iCol = start + after.length();
                Object joined = number(raw + after);
                if (joined instanceof OutOfRange r) {
                    faultList.add(new ParseFault(FaultKind.SYNTAX, file, position, r.message()));
                    return null;
                }
                return new ScalarNode(joined, position);
            }
        }
        if (raw.startsWith("${")) {
            faultList.add(new ParseFault(FaultKind.REFUSED, file, cursor.position(), "substitutions '${...}' do not exist here"));
            cursor.skipEntry("}]");
            return null;
        }
        int comment = raw.indexOf("//");
        if (comment != -1) raw = raw.substring(0, comment);
        int begin = cursor.iCol;
        cursor.skip(raw.length());
        if (raw.isEmpty()) {
            //  NO VALUE STANDS HERE, in a list or behind a key: an empty value
            //  is no 'null' (python hwucon, 2026-12-20).
            faultList.add(new ParseFault(FaultKind.SYNTAX, file, position,
                                         "expected a value, found " + whatItIs(cursor.peekCharacter())));
            cursor.skipUnquoted();
            return null;
        }
        if (RETIRED_DB.containsKey(raw)) {
            faultList.add(new ParseFault(FaultKind.SYNTAX, file, position,
                                         "'" + raw + "' is no value here: write " + RETIRED_DB.get(raw)));
            cursor.skipUnquoted();
            return null;
        }
        Object value = interpret(raw);
        if (value == NOT_A_TOKEN) {
            //  WHAT HOCON READS AS ONE UNQUOTED STRING is one fault, named whole.
            cursor.skipUnquoted();
            int k = foreignIndex(cursor.text, begin, cursor.iCol);
            if (k != -1) { sayForeign(cursor, k, file, faultList); return null; }
            String shown = cursor.text.substring(begin, cursor.iCol).replaceAll("[ \t]+$", "");
            faultList.add(new ParseFault(FaultKind.SYNTAX, file, position,
                                         "a string is written in double quotes: \"" + shown + "\""));
            return null;
        }
        if (value instanceof OutOfRange r) {
            faultList.add(new ParseFault(FaultKind.SYNTAX, file, position, r.message()));
            cursor.skipUnquoted();
            return null;
        }
        return new ScalarNode(value, position);
    }

    /** RETURN: Object, what the bare text says -- null for the spellings of
     *          nothing, Boolean, an integer or Double; NOT_A_TOKEN where it is
     *          no bare token at all (an unquoted string). */
    private static Object interpret(String raw) {
        if (NULL_SET.contains(raw)) return null;
        if (BOOL_DB.containsKey(raw)) return BOOL_DB.get(raw);
        return number(raw);
    }

    /** RETURN: Object, the number the text spells, in whatever radix -- Long
     *          (BigInteger beyond 64 bits) or Double; '_' enters no value;
     *          NOT_A_TOKEN where it spells no number. */
    private static Object number(String raw) {
        boolean signF = raw.startsWith("+") || raw.startsWith("-");
        String  body  = signF ? raw.substring(1) : raw;
        boolean minus = raw.startsWith("-");
        String  head  = body.length() >= 2 ? body.substring(0, 2) : body;
        if (head.equals("0r") || head.equals("0R")) {
            BigInteger value = roman(body.substring(2));
            //  A refusal is a refusal: it must not be signed.
            return value == null ? NOT_A_TOKEN : integer(minus ? value.negate() : value);
        }
        int radix = switch (head) {
            case "0x", "0X" -> 16;
            case "0b", "0B" -> 2;
            case "0o", "0O" -> 8;
            default         -> 0;
        };
        if (radix != 0) {
            String digitText = withoutHelper(body.substring(2), radix);
            if (digitText == null) return NOT_A_TOKEN;
            BigInteger pattern = new BigInteger(digitText, radix);
            if (pattern.compareTo(UINT64_TOP) >= 0) return new OutOfRange("'" + raw + "' has more than 64 bits");
            if (pattern.compareTo(INT64_MAX) > 0) pattern = pattern.subtract(UINT64_TOP);     // two's complement
            return signed(raw, minus ? pattern.negate() : pattern);
        }
        if (!DECIMAL_RE.matcher(raw).matches()) return NOT_A_TOKEN;
        String text = raw.replace("_", "");
        if (text.contains(".") || text.contains("e") || text.contains("E")) {
            double value = Double.parseDouble(text);
            if (Double.isInfinite(value)) return new OutOfRange("'" + raw + "' lies beyond the range of a float");
            return value;
        }
        return signed(raw, new BigInteger(text));
    }

    /** RETURN: Object, 'value' as a Long (a roman numeral fits always). */
    private static Object integer(BigInteger value) { return value.longValue(); }

    // ---------------------------------------- '$"..."' and '!{ ... }' (intend/61)

    /** What stands between the braces of a reference: 'shown' as written,
     *  'path' the keys it names, outermost first. */
    private record Name(String shown, List<String> path) {
        String key() { return String.join(".", path); }
        @Override public String toString() { return shown; }
    }

    /** RETURN: String, the fault for the name 'name' that no key answers, naming
     *          the symbol tables handed in where the parse has any. */
    private static String notFound(Name name, Scope scope) {
        boolean handedF = false;
        for (; scope != null; scope = scope.outer()) handedF |= scope.handedF();
        return "'{" + name + "}': no key '" + name.key() + "' stands above, in this file"
               + (handedF ? ", nor in the symbol tables handed in" : "");
    }

    /** RETURN: Entry, the member 'name' of 'objectNode' -- an entry of it
     *          first, then a key of its 'given { }' block; null, neither. */
    private static Entry member(ObjectNode objectNode, String name) {
        Entry entry = objectNode.get(name);
        if (entry == null && objectNode.privateKeys != null) entry = objectNode.privateKeys.get(name);
        return entry;
    }

    /** RETURN: Node, the value of the key the name stands for, stated ABOVE
     *          this place, looked up from the innermost object outwards --
     *          THE FIRST NAME decides where the path begins; null where none. */
    private static Node lookup(Name name, Scope scope) {
        for (; scope != null; scope = scope.outer()) {
            if (scope.selfKey() != null) {
                //  In a section's entry '{key}' of its own key: the GENERAL value.
                if (name.path().equals(List.of(scope.selfKey()))) return scope.node();
                continue;
            }
            Entry entry = member((ObjectNode) scope.node(), name.path().get(0));
            if (entry == null) continue;
            for (String further : name.path().subList(1, name.path().size())) {
                if (!(entry.node() instanceof ObjectNode o)) return null;
                entry = member(o, further);
                if (entry == null) return null;
            }
            return entry.node();
        }
        return null;
    }

    /** RETURN: String, what a node holds, as a fault names it. */
    private static String kindText(Node node) {
        if (node instanceof ObjectNode) return "an object";
        if (node instanceof ListNode)   return "a list";
        Object v = ((ScalarNode) node).value();
        if (v == null)            return "nothing";
        if (v instanceof Boolean) return "a boolean";
        if (v instanceof Long)    return "an integer";
        if (v instanceof Double)  return "a float";
        return "a string";
    }

    /** The place of an index of a template's or expression's text. */
    private interface PlaceOf { Position at(int i); }

    /** RETURN: int, the index of the '}' that closes the '{' at 'i'; inside the
     *          braces a double quote opens a KEY in quotes, which runs to its
     *          own closing quote. -1, it never closes. */
    private static int referenceEnd(String text, int i) {
        int k = i + 1, n = text.length();
        if (k < n && text.charAt(k) == '"') {
            ++k;
            while (k < n && text.charAt(k) != '"') k += text.charAt(k) == '\\' ? 2 : 1;
            if (k >= n) return -1;
            ++k;
        }
        while (k < n && text.charAt(k) != '}') {
            if (text.charAt(k) == '"') return -1;
            ++k;
        }
        return k < n ? k : -1;
    }

    /** RETURN: String, 'text' with a string's escapes resolved; null, it
     *          holds a backslash that is no escape, or a double quote. */
    private static String unescaped(String text) {
        StringBuilder out = new StringBuilder();
        int k = 0, n = text.length();
        while (k < n) {
            char c = text.charAt(k);
            if (c == '"') return null;
            if (c != '\\') { out.append(c); ++k; continue; }
            if (k + 1 >= n) return null;
            switch (text.charAt(k + 1)) {
                case 'n'  -> out.append('\n');
                case 't'  -> out.append('\t');
                case '"'  -> out.append('"');
                case '\\' -> out.append('\\');
                default   -> { return null; }
            }
            k += 2;
        }
        return out.toString();
    }

    /** RETURN: Object[] { Name | null, next } -- the key named between '{' at
     *          'i' and its '}' (null: none stands there, fault recorded) and
     *          the index behind the '}', the text's end where it never
     *          closes. A NAME IS A KEY, WRITTEN AS A KEY IS WRITTEN. */
    private static Object[] nameAt(String text, int i, String file, PlaceOf placeOf, List<ParseFault> faultList) {
        int end = referenceEnd(text, i);
        if (end < 0) {
            faultList.add(new ParseFault(FaultKind.SYNTAX, file, placeOf.at(i),
                                         "'{' opens no name: '}' missing; a brace is written '{{'"));
            return new Object[] { null, text.length() };
        }
        String       shown = text.substring(i + 1, end);
        List<String> path  = null;
        int          k     = foreignIndex(text, i + 1, end);
        if (k != -1) {
            faultList.add(new ParseFault(FaultKind.SYNTAX, file, placeOf.at(k), foreignText(text.charAt(k))));
            return new Object[] { null, end + 1 };
        }
        if (shown.length() >= 2 && shown.startsWith("\"") && shown.endsWith("\"")) {
            String key = unescaped(shown.substring(1, shown.length() - 1));
            if (key != null && !key.isEmpty()) path = List.of(key);
        } else if (!shown.isEmpty() && shown.charAt(0) != ' ' && shown.charAt(0) != '\t'
                   && bareKey(shown, 0).equals(shown) && !allIn(shown, OPERATOR_SET)) {
            List<String> parts = List.of(shown.split("\\.", -1));
            if (parts.stream().noneMatch(String::isEmpty)) path = parts;
        }
        if (path == null) {
            faultList.add(new ParseFault(FaultKind.SYNTAX, file, placeOf.at(i),
                                         "'{" + shown + "}' names no key: between the braces stands a key and nothing else"));
            return new Object[] { null, end + 1 };
        }
        return new Object[] { new Name(shown, path), end + 1 };
    }

    /** RETURN: ScalarNode, the string '$"..."' or '$"""..."""' spells, every
     *          '{name}' replaced by the STRING the key 'name' holds above;
     *          null where faulty (fault recorded). '{{' and '}}' are one brace. */
    private static ScalarNode parseTemplate(Cursor cursor, Position position, String file, List<ParseFault> faultList,
                                            Scope scope) {
        int     beginLine = cursor.iLine, beginCol = cursor.iCol;
        String  text;
        PlaceOf placeOf   = i -> position;
        cursor.skip(1);
        if (cursor.peek(1).equals("\"") && cursor.peek(2).equals("\"")) {
            text = parseTripleQuoted(cursor, file, faultList);
        } else {
            int before = faultList.size();
            text = parseQuoted(cursor, file, faultList, true);
            if (text != null && faultList.size() == before && cursor.iLine == beginLine
                && cursor.iCol - beginCol - 3 == text.length())
                placeOf = i -> placeAt(cursor, beginLine, beginCol + 2 + i);
        }
        if (text == null) return null;
        StringBuilder out     = new StringBuilder();
        boolean       faultyF = false;
        int           i       = 0;
        while (i < text.length()) {
            char c = text.charAt(i);
            if (c == '{' && text.startsWith("{{", i)) { out.append('{'); i += 2; continue; }
            if (c == '}' && text.startsWith("}}", i)) { out.append('}'); i += 2; continue; }
            if (c == '}') {
                faultList.add(new ParseFault(FaultKind.SYNTAX, file, placeOf.at(i), "a lone '}': a brace is written '}}'"));
                faultyF = true; i += 1; continue;
            }
            if (c != '{') { out.append(c); i += 1; continue; }
            Object[] found = nameAt(text, i, file, placeOf, faultList);
            Name     name  = (Name) found[0];
            int      next  = (Integer) found[1];
            if (name == null) { faultyF = true; i = next; continue; }
            Node node = lookup(name, scope);
            if (node == null) {
                faultList.add(new ParseFault(FaultKind.SYNTAX, file, placeOf.at(i),
                                             notFound(name, scope)));
                faultyF = true;
            } else if (!(node instanceof ScalarNode s) || !(s.value() instanceof String)) {
                faultList.add(new ParseFault(FaultKind.SYNTAX, file, placeOf.at(i),
                                             "'{" + name + "}' holds " + kindText(node) + "; a template fills in strings only"));
                faultyF = true;
            } else {
                out.append((String) s.value());
            }
            i = next;
        }
        return faultyF ? null : new ScalarNode(out.toString(), position);
    }

    /** RETURN: ScalarNode, the INTEGER '!{ ... }' computes -- '+', '-', '*'
     *          and parentheses over integer literals of any radix and
     *          '{name}' of integer keys above, 64-bit signed at every step;
     *          null where faulty (fault recorded). There is no division.
     *          THE BRACES BOUND IT (ruled 2026-12-21): it closes at the
     *          first '}' that closes no name, on this line or a later one;
     *          a line end inside is a blank. */
    private static ScalarNode parseDerived(Cursor cursor, Position position, String file, List<ParseFault> faultList,
                                           Scope scope) {
        int           iLine  = cursor.iLine, k = cursor.iCol + 2;
        StringBuilder joined = new StringBuilder();
        List<int[]>   pieceList = new ArrayList<>();      // { at, line index, column index }
        while (true) {
            if (iLine >= cursor.lineN) {
                faultList.add(new ParseFault(FaultKind.SYNTAX, file, position, "unterminated expression: '}' missing"));
                cursor.iLine = iLine; cursor.iCol = 0; cursor.text = "";
                return null;
            }
            String text = cursor.lineList.get(iLine).text();
            int    start = k, end = -1;
            for (; k < text.length(); ++k) {
                if (text.charAt(k) == '}') { end = k; break; }
                if (text.charAt(k) == '{') {
                    int close = referenceEnd(text, k);
                    if (close == -1) {
                        faultList.add(new ParseFault(FaultKind.SYNTAX, file, placeAt(cursor, iLine, k),
                                                     "'{' opens no name: '}' missing"));
                        cursor.iLine = iLine + 1; cursor.iCol = 0;
                        cursor.text  = cursor.iLine < cursor.lineN ? cursor.lineList.get(cursor.iLine).text() : "";
                        return null;
                    }
                    k = close;
                }
            }
            pieceList.add(new int[] { joined.length(), iLine, start });
            joined.append(text, start, end >= 0 ? end : text.length());
            if (end >= 0) {
                cursor.iLine = iLine; cursor.iCol = end + 1; cursor.text = text;
                break;
            }
            joined.append('\n');
            iLine += 1; k = 0;
        }
        Derived    self  = new Derived(joined.toString(), scope, file, faultList, i -> {
            int[] piece = pieceList.get(0);
            for (int[] p : pieceList) if (p[0] <= i) piece = p;
            return placeAt(cursor, piece[1], piece[2] + (i - piece[0]));
        });
        BigInteger value = self.result();
        return value == null ? null : new ScalarNode(value.longValue(), position);
    }

    /** The expression of '!{ ... }', read by recursive descent:
     *      expression = term   { ("+" | "-") term }
     *      term       = factor { "*" factor }
     *      factor     = ("+" | "-") factor | "(" expression ")" | "{" name "}" | integer */
    private static final class Derived {
        final String text; final Scope scope; final String file;
        final List<ParseFault> faultList; final PlaceOf placeOf;
        int i = 0; boolean faultyF = false;

        Derived(String text, Scope scope, String file, List<ParseFault> faultList, PlaceOf placeOf) {
            this.text = text; this.scope = scope; this.file = file; this.faultList = faultList; this.placeOf = placeOf;
        }

        /** RETURN: BigInteger, the whole expression's value; null, faulty. */
        BigInteger result() {
            blank();
            if (i >= text.length()) return fault(i, "an expression is empty");
            BigInteger value = expression();
            if (value == null) return null;
            blank();
            if (i < text.length()) return unexpected();
            return value;
        }

        /** RETURN: null; the expression's first fault recorded; where a foreign
         *          character stands at 'at', that is the fault (H-83). */
        BigInteger fault(int at, String message) {
            if (foreignF(text, at)) message = foreignText(text.charAt(at));
            if (!faultyF) faultList.add(new ParseFault(FaultKind.SYNTAX, file, placeOf.at(at), message));
            faultyF = true;
            return null;
        }

        /** RETURN: null; the character here has no place. */
        BigInteger unexpected() {
            if (i >= text.length()) return fault(i, "the expression ends too early");
            String c = new String(Character.toChars(text.codePointAt(i)));
            if (c.equals("/")) return fault(i, "'/' does not exist here: there is no division");
            return fault(i, "'" + c + "' has no place in an expression");
        }

        void blank() { while (i < text.length() && (text.charAt(i) == ' ' || text.charAt(i) == '\t' || text.charAt(i) == '\n')) i += 1; }

        /** RETURN: 'value' where it lies in 64-bit signed; null else. */
        BigInteger checked(int at, BigInteger value) {
            if (value.compareTo(INT64_MIN) >= 0 && value.compareTo(INT64_MAX) <= 0) return value;
            return fault(at, "the expression leaves the 64-bit signed integers " + RANGE_TEXT);
        }

        /** THE EXPRESSION KEEPS ITS OWN STACK (python hwucon, ruled
         *  2026-12-20): one frame per rule the descent would call -- a sum, a
         *  product, a sign, a bracket -- on the heap, so that brackets nest as
         *  deep as memory allows. The order of the steps, and so the fault
         *  said first, is the descent's. */
        private static final int SUM = 0, PRODUCT = 1, SIGN = 2, BRACKET = 3;
        private static final class Step { final int rule; int phase; char op; int at; BigInteger value;
                                          Step(int rule, char op, int at) { this.rule = rule; this.op = op; this.at = at; } }

        /** RETURN: BigInteger, a sum of terms; null, faulty. */
        BigInteger expression() {
            ArrayList<Step> stack = new ArrayList<>();
            stack.add(new Step(SUM, ' ', 0));
            BigInteger v = null;                // what the frame that ended computed
            while (!stack.isEmpty()) {
                Step    f       = stack.get(stack.size() - 1);
                boolean factorF = false;
                if (f.rule == SUM || f.rule == PRODUCT) {
                    boolean productF = f.rule == PRODUCT;
                    if (f.phase == 0) {
                        f.phase = 1;
                        if (!productF) { stack.add(new Step(PRODUCT, ' ', 0)); continue; }
                        factorF = true;
                    } else {
                        if (f.phase == 1) f.value = v;
                        else {
                            f.value = checked(f.at, productF ? f.value.multiply(v)
                                                    : f.op == '+' ? f.value.add(v) : f.value.subtract(v));
                            if (f.value == null) return null;
                        }
                        blank();
                        char    next    = i < text.length() ? text.charAt(i) : 0;
                        boolean goesOnF = productF ? next == '*' : next == '+' || next == '-';
                        if (!goesOnF) { v = f.value; stack.remove(stack.size() - 1); continue; }
                        f.at = i; f.op = next; i += 1; f.phase = 2;
                        if (!productF) { stack.add(new Step(PRODUCT, ' ', 0)); continue; }
                        factorF = true;
                    }
                } else if (f.rule == SIGN) {
                    stack.remove(stack.size() - 1);
                    if (f.op == '-') { v = checked(f.at, v.negate()); if (v == null) return null; }
                } else {
                    stack.remove(stack.size() - 1);
                    blank();
                    if (i >= text.length() || text.charAt(i) != ')') return fault(i, "'(' is not closed: ')' missing");
                    i += 1;
                }
                if (!factorF) continue;
                //  A FACTOR: '+' or '-' and a factor, '(' a sum ')', or a leaf.
                while (true) {
                    blank();
                    if (i >= text.length()) return unexpected();
                    int  at = i;
                    char c  = text.charAt(i);
                    if (c == '+' || c == '-') { i += 1; stack.add(new Step(SIGN, c, at)); continue; }
                    if (c == '(') { i += 1; stack.add(new Step(BRACKET, ' ', at)); stack.add(new Step(SUM, ' ', 0)); break; }
                    v = leaf(c, at);
                    if (v == null) return null;
                    break;
                }
            }
            return v;
        }

        /** RETURN: BigInteger, the factor at 'at' that is no sign and no '(' --
         *          a '{name}' or an integer literal; null, faulty (recorded). */
        BigInteger leaf(char c, int at) {
            if (c == '{') {
                Object[] found = nameAt(text, at, file, placeOf, faultList);
                Name     name  = (Name) found[0];
                i = (Integer) found[1];
                if (name == null) { faultyF = true; return null; }
                Node node = lookup(name, scope);
                if (node == null) return fault(at, notFound(name, scope));
                if (!(node instanceof ScalarNode s) || !(s.value() instanceof Long l))
                    return fault(at, "'{" + name + "}' holds " + kindText(node) + "; an expression computes with integers only");
                return BigInteger.valueOf(l);
            }
            int end = i;
            while (end < text.length() && (text.charAt(end) < 0x80 && Character.isLetterOrDigit(text.charAt(end)) || text.charAt(end) == '_' || text.charAt(end) == '.')) end += 1;
            if (end == i) return unexpected();
            String raw = text.substring(i, end);
            i = end;
            Object value = number(raw);
            if (value == NOT_A_TOKEN)              return fault(at, "'" + raw + "' is no integer");
            if (value instanceof OutOfRange r)     return fault(at, r.message());
            if (value instanceof Double)           return fault(at, "'" + raw + "' is a float; an expression computes with integers only");
            return BigInteger.valueOf((Long) value);
                }
    }

    /** RETURN: String, 'text' with every '_' removed; null where it carries
     *          no digit, a character that is no digit of 'radix', or an '_'
     *          that separates nothing. */
    private static String withoutHelper(String text, int radix) {
        if (text.isEmpty() || text.startsWith("_") || text.endsWith("_")) return null;
        if (text.contains("__"))                                           return null;
        String stripped = text.replace("_", "");
        if (stripped.isEmpty()) return null;
        String digitSet = switch (radix) { case 16 -> "0123456789abcdefABCDEF"; case 2 -> "01"; default -> "01234567"; };
        for (int i = 0; i < stripped.length(); ++i) if (digitSet.indexOf(stripped.charAt(i)) < 0) return null;
        return stripped;
    }

    /** RETURN: BigInteger, the number the roman numeral spells; null where
     *          the text is no roman numeral of the strict form ('IIII', 'VX'
     *          are none). */
    private static BigInteger roman(String text) {
        if (text.isEmpty() || !ROMAN_RE.matcher(text).matches()) return null;
        int total = 0, previous = 0;
        for (int i = text.length() - 1; i >= 0; --i) {
            int value = switch (text.charAt(i)) {
                case 'I' -> 1; case 'V' -> 5; case 'X' -> 10; case 'L' -> 50;
                case 'C' -> 100; case 'D' -> 500; default -> 1000;
            };
            total    = value < previous ? total - value : total + value;
            previous = Math.max(previous, value);
        }
        return BigInteger.valueOf(total);
    }

    /** RETURN: String, the ranges of FOREIGN_RANGE_LIST as a pattern's class
     *          writes them. */
    private static String foreignSet() {
        StringBuilder result = new StringBuilder();
        for (int[] range : FOREIGN_RANGE_LIST) result.append(String.format("\\x{%X}-\\x{%X}", range[0], range[1]));
        return result.toString();
    }

    /** RETURN: boolean, the character at 'i' of 'text' is foreign: no blank,
     *          though it looks like one or like nothing. */
    private static boolean foreignF(String text, int i) {
        if (i >= text.length()) return false;
        char c = text.charAt(i);
        for (int[] range : FOREIGN_RANGE_LIST) if (c >= range[0] && c <= range[1]) return true;
        return false;
    }

    /** RETURN: String, the fault's message for the foreign character 'c'. */
    private static String foreignText(char c) {
        return String.format("U+%04X cannot stand outside quotes and comments: a blank is a space or a tab", (int) c);
    }

    /** RETURN: int, the index of the first character at or after 'i' that is
     *          neither a blank nor foreign. */
    private static int gapEnd(String text, int i) {
        while (i < text.length() && (text.charAt(i) == ' ' || text.charAt(i) == '\t' || foreignF(text, i))) ++i;
        return i;
    }

    /** RETURN: int, the index of the first foreign character in [i, end) that
     *          stands in no double quotes; -1, none. */
    private static int foreignIndex(String text, int i, int end) {
        for (; i < end; ++i) {
            if (foreignF(text, i)) return i;
            if (text.charAt(i) == '"') for (++i; i < end && text.charAt(i) != '"'; i += text.charAt(i) == '\\' ? 2 : 1) { }
        }
        return -1;
    }

    /** RETURN: nothing; the foreign character at index 'i' of the line is a
     *          fault at its own place -- where the entry being read has named
     *          none on this line yet (README H-83). */
    private static void sayForeign(Cursor cursor, int i, String file, List<ParseFault> faultList) {
        if (cursor.foreignLine == cursor.iLine) return;
        if (cursor.mute == 0) cursor.foreignLine = cursor.iLine;
        faultList.add(new ParseFault(FaultKind.SYNTAX, file, placeAt(cursor, cursor.iLine, i), foreignText(cursor.text.charAt(i))));
    }

    /** RETURN: boolean, a foreign character stood at the cursor, blanks before
     *          it passed over: it is named, and the cursor stands behind it,
     *          further ones and the blanks among them. Where none did, the
     *          cursor stays. */
    private static boolean stepForeign(Cursor cursor, String file, List<ParseFault> faultList) {
        if (cursor.iLine >= cursor.lineN) return false;
        int k = blankEnd(cursor.text, cursor.iCol);
        if (!foreignF(cursor.text, k)) return false;
        sayForeign(cursor, k, file, faultList);
        cursor.iCol = gapEnd(cursor.text, k);
        return true;
    }

    /** RETURN: String, the token that begins at 'i' in 'text' (possibly
     *          empty; empty also where 'i' is past the end). */
    private static String token(String text, int i) {
        if (i > text.length()) return "";
        Matcher m = TOKEN_RE.matcher(text);
        m.region(i, text.length());
        return m.lookingAt() ? m.group() : "";
    }

    /** RETURN: int, the index of the first character at or after 'i' that
     *          is no blank (' ' or '\t'). */
    private static int blankEnd(String text, int i) {
        int n = text.length();
        while (i < n && (text.charAt(i) == ' ' || text.charAt(i) == '\t')) ++i;
        return i;
    }

    /** RETURN: nothing; blanks skipped on the current line; a comment ('#'
     *          or '//') skips the rest of the line. */
    private static void skipSpace(Cursor cursor) {
        String text = cursor.text;
        int    n    = text.length();
        int    i    = cursor.iCol;
        while (i < n && (text.charAt(i) == ' ' || text.charAt(i) == '\t')) ++i;
        cursor.iCol = i;
        if (i < n && (text.charAt(i) == '#' || text.startsWith("//", i))) cursor.skipLine();
    }

    /** RETURN: nothing; blanks, line ends, commas and comments skipped. */
    private static void skipBlank(Cursor cursor) {
        while (cursor.iLine < cursor.lineN) {
            String text = cursor.text;
            int    n    = text.length();
            int    i    = cursor.iCol;
            while (i < n && (text.charAt(i) == ' ' || text.charAt(i) == '\t' || text.charAt(i) == ',')) ++i;
            if (i >= n) {
                cursor.skipLine();
                continue;
            }
            cursor.iCol = i;
            char c = text.charAt(i);
            if (c == '#' || (c == '/' && text.startsWith("//", i))) {
                cursor.skipLine();
                continue;
            }
            return;
        }
    }

    /** RETURN: String, 'doc' laid out as Python's 'inspect.cleandoc' (3.13)
     *          lays out a docstring: tabs expanded to columns of 8, the first
     *          line's leading blanks removed, the blanks common to the
     *          following non-blank lines removed from each of them, blank
     *          lines at the beginning and the end dropped. */
    private static String cleandoc(String doc) {
        List<String> lines = new ArrayList<>(List.of(expandTabs(doc).split("\n", -1)));
        int margin = Integer.MAX_VALUE;
        for (int i = 1; i < lines.size(); ++i) {
            String line    = lines.get(i);
            int    content = line.length() - leadingBlanks(line);
            if (content > 0) margin = Math.min(margin, line.length() - content);
        }
        if (!lines.isEmpty()) lines.set(0, lines.get(0).substring(leadingBlanks(lines.get(0))));
        if (margin < Integer.MAX_VALUE)
            for (int i = 1; i < lines.size(); ++i) {
                String line = lines.get(i);
                lines.set(i, line.substring(Math.min(margin, line.length())));
            }
        while (!lines.isEmpty() && lines.get(lines.size() - 1).isEmpty()) lines.remove(lines.size() - 1);
        while (!lines.isEmpty() && lines.get(0).isEmpty()) lines.remove(0);
        return String.join("\n", lines);
    }

    /** RETURN: int, the number of ' ' at the beginning of 'line'. */
    private static int leadingBlanks(String line) {
        int i = 0;
        while (i < line.length() && line.charAt(i) == ' ') ++i;
        return i;
    }

    /** RETURN: String, 'text' with every tab replaced by the blanks up to the
     *          next column of 8 -- columns counted from each '\n' or '\r'
     *          (Python's 'str.expandtabs()'). */
    private static String expandTabs(String text) {
        StringBuilder out = new StringBuilder();
        int column = 0;
        for (int i = 0; i < text.length(); ) {
            int c = text.codePointAt(i);
            i += Character.charCount(c);
            if (c == '\t')                 { int n = 8 - column % 8; out.append(" ".repeat(n)); column += n; }
            else if (c == '\n' || c == '\r') { out.append((char) c); column = 0; }
            else                           { out.appendCodePoint(c); column += 1; }
        }
        return out.toString();
    }
}
