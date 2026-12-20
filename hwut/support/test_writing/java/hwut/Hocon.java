/* SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: THE HOCON SUBSET OF THE SPECIFICATION LANGUAGE, PARSED INTO THE
 *          ANNOTATED TREE -- the port of 'python/hwut_hocon.py'
 *          (README-hwut_hocon.txt): every key, every value and every block
 *          carries its file-relative position.
 *
 *     Hocon.Result r = Hocon.parse(List.of(new Hocon.SourceLine("a: 1", 1, 0)), "f.hocon");
 *     r.document()     the outermost object, entries in written order
 *     r.faultList()    every fault; empty on a clean parse -- it NEVER throws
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
 * integer is 64-bit signed, intend/61), Double, or null. 'PyText.repr' and
 * 'PyText.typeName' print it as Python prints it. A column counts CHARACTERS
 * (code points), as Python's does.
 * _____________________________________________________________________________
 */
package hwut;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class Hocon {
    private Hocon() {}

    /** WHAT A FAULT IS -- Python's 'E_ParseFault'. */
    public enum FaultKind {
        SYNTAX,     // the text does not parse
        REFUSED     // a construct that does not exist here, by name
    }

    /** One place in one file; 1-based, as an editor counts. */
    public record Position(int line, int column) {
        /** RETURN: String, 'line:column'. */
        @Override public String toString() { return line + ":" + column; }
    }

    /** One fault of the parse, where it stands and what it is. */
    public record ParseFault(FaultKind kind, String file, Position position, String message) {
        /** RETURN: String, 'file:line:column: KIND: message'. */
        @Override public String toString() { return file + ":" + position + ": " + kind.name() + ": " + message; }
    }

    /** One line as the parser reads it, tied to where it stands on disk;
     *  'columnOffset' counts what was removed before 'text' begins. */
    public record SourceLine(String text, int line, int columnOffset) {}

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
        /** The object of its 'private { }' block, no entry of it; null, none. */
        private ObjectNode        privateKeys = null;

        /** RETURN: ObjectNode at 'position', without entries. */
        public ObjectNode(Position position) { this.position = position; }

        /** RETURN: Position, where the object begins. */
        @Override public Position position() { return position; }

        /** RETURN: List of Entry, the entries in written order; unmodifiable. */
        public List<Entry> entryList() { return Collections.unmodifiableList(entryList); }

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
    private static final Pattern TOKEN_RE   = Pattern.compile("[^\\s{}\\[\\]=,:\"#]*", Pattern.UNICODE_CHARACTER_CLASS);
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

        Cursor(List<SourceLine> lineList) {
            this.lineList = lineList;
            this.lineN    = lineList.size();
            this.text     = lineList.isEmpty() ? "" : lineList.get(0).text();
        }

        /** RETURN: boolean, true where no character remains. */
        boolean atEnd() { return iLine >= lineN; }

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

        /** RETURN: nothing; 'n' characters skipped WITHIN the current line. */
        void skip(int n) { iCol += n; }

        /** RETURN: nothing. Steps over what is left of a faulty entry or
         *  value: to the beginning of the next line -- or, where it stands on
         *  this line, to the closer of 'closerSet' that closes what was open
         *  before the fault, outside a string. A fault in 'a { c++: 1 }' so
         *  leaves the brace to its object (reported 2026-12-20). An entry
         *  stops at '}' alone, which a body always takes; a value at ']'
         *  too, which its list takes. */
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

    /** RETURN: Result -- [0] the document, every entry of the outermost
     *          level, possibly none; [1] every fault found, empty on a clean
     *          parse. Never throws on any text. 'file' names the file for
     *          faults. */
    public static Result parse(List<SourceLine> lineList, String file) {
        List<ParseFault> faultList = new ArrayList<>();
        Cursor           cursor    = new Cursor(lineList);
        ObjectNode       document  = parseBody(cursor, null, file, faultList, List.of());
        return new Result(document, faultList);
    }

    /** RETURN: ObjectNode, the entries up to 'terminator' ("}", or null for
     *          the end of the text). */
    private static ObjectNode parseBody(Cursor cursor, String terminator, String file, List<ParseFault> faultList,
                                        List<ObjectNode> outer) {
        return parseBody(cursor, terminator, file, faultList, outer, null);
    }

    /** RETURN: ObjectNode, the entries up to 'terminator' -- 'into' itself
     *          where it is given: the body then DESCRIBES FURTHER MEMBERS of an
     *          object that stands (intend/61 o-10, ruled 2026-12-19). */
    private static ObjectNode parseBody(Cursor cursor, String terminator, String file, List<ParseFault> faultList,
                                        List<ObjectNode> outer, ObjectNode into) {
        //  'outer' are the objects around this one, outermost first: where a
        //  name of '$"..."' or '!"..."' is looked up (intend/61).
        ObjectNode       result = into != null ? into : new ObjectNode(cursor.position());
        List<ObjectNode> scope  = new ArrayList<>(outer);
        scope.add(result);
        while (true) {
            skipBlank(cursor);
            if (cursor.atEnd()) {
                if (terminator != null)
                    faultList.add(new ParseFault(FaultKind.SYNTAX, file, cursor.position(),
                                                 "unterminated object: '" + terminator + "' missing"));
                return result;
            }
            String c = cursor.peek();
            if (c.equals(terminator)) {
                cursor.skip(1);
                return result;
            } else if (c.equals("}")) {
                faultList.add(new ParseFault(FaultKind.SYNTAX, file, cursor.position(), "unmatched '}'"));
                cursor.skip(1);
            } else {
                int lineBefore = cursor.iLine;
                parseEntry(cursor, result, file, faultList, scope);
                if (cursor.iCol == 0 && cursor.iLine > lineBefore) continue;   // it left its line already
                if (cursor.iLine >= cursor.lineN) continue;
                /* A '}' BEHIND A VALUE is no separator's business: it closes
                 * this object, or the body says "unmatched '}'" itself.      */
                String found = restOfLineFree(cursor, "}");
                if (found != null) {
                    separatorFault(cursor, file, faultList, "a value", found);
                    cursor.skipEntry("}");
                }
            }
        }
    }

    /** RETURN: String, the bare key that begins at 'i' -- HOCON's unquoted
     *          text: up to the first character of KEY_STOP, a '//' or the
     *          line's end, blanks at its end dropped; empty where none. */
    private static String bareKey(String text, int i) {
        int k = Math.min(i, text.length());
        while (k < text.length() && KEY_STOP.indexOf(text.charAt(k)) < 0 && !text.startsWith("//", k)) ++k;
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
        if (name.equals("private") && !quotedF) {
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

    /** RETURN: nothing; one 'key: value' pair parsed into 'objectNode';
     *          faults recover at the next line. */
    private static void parseEntry(Cursor cursor, ObjectNode objectNode, String file, List<ParseFault> faultList,
                                   List<ObjectNode> scope) {
        Position keyPosition = cursor.position();
        boolean  quotedF     = cursor.peek().equals("\"");
        int      keyCol      = cursor.iCol;
        String   key         = parseKey(cursor, file, faultList);
        if (key == null) {
            cursor.skipEntry("}");
            return;
        }
        if (!quotedF && key.equals("include")) {
            //  'include' BARE IS REFUSED, IN QUOTES IT IS A KEY (2026-12-20).
            faultList.add(new ParseFault(FaultKind.REFUSED, file, keyPosition,
                                         "'include' is not supported: a specification refers to nothing outside its file; a key of that name carries quotes: \"include\""));
            cursor.skipEntry("}");
            return;
        }
        //  Blanks only: a comment between a key and its binder leaves the key
        //  without one.
        cursor.iCol = blankEnd(cursor.text, cursor.iCol);
        String c = cursor.peek();
        if (c.equals(":")) {
            cursor.skip(1);
            if (valueMissing(cursor.text, cursor.iCol)) {
                //  A BINDER WITH NO VALUE (intend/61 o-10): nothing is written 'null'.
                faultList.add(new ParseFault(FaultKind.SYNTAX, file, cursor.position(),
                                             "a value is missing after ':'; nothing is written 'null'"));
                int k = blankEnd(cursor.text, cursor.iCol);
                if (k < cursor.text.length() && ",}]".indexOf(cursor.text.charAt(k)) >= 0) cursor.iCol = k;
                else cursor.skipEntry("}");
                return;
            }
            skipSpace(cursor);
        } else if (c.equals("{")) {
            // a brace binds without a sign
        } else if (c.equals("+") && cursor.peek(1).equals("=")) {
            faultList.add(new ParseFault(FaultKind.REFUSED, file, cursor.position(), "'+=' does not exist here"));
            cursor.skipEntry("}");
            return;
        } else if (c.equals("=")) {
            //  ONLY ':' BINDS (intend/61 o-10, ruled 2026-12-19).
            faultList.add(new ParseFault(FaultKind.REFUSED, file, cursor.position(),
                                         "'=' does not exist here: a key is bound with ':'"));
            cursor.skipEntry("}");
            return;
        } else if (!c.isEmpty() && !c.equals("\n") && KEY_STOP.contains(c) && !",}]#".contains(c)) {
            String written = cursor.text.substring(keyCol).split("[:{=]", 2)[0].strip();
            faultList.add(new ParseFault(FaultKind.SYNTAX, file, cursor.position(),
                                         "'" + c + "' cannot stand in a bare key: a key with it carries quotes: \"" + written + "\""));
            cursor.skipEntry("}");
            return;
        } else {
            faultList.add(new ParseFault(FaultKind.SYNTAX, file, cursor.position(),
                                         "expected ':' or '{' after key '" + key + "'"));
            cursor.skipEntry("}");
            return;
        }
        //  A DOT IN A BARE KEY IS A PATH, as in HOCON (intend/61 o-10): a key
        //  in quotes is one key, dots and all.
        String[] path = quotedF || key.indexOf('.') < 0 ? new String[] { key } : key.split("\\.", -1);
        for (String part : path) {
            if (part.isEmpty()) {
                faultList.add(new ParseFault(FaultKind.SYNTAX, file, keyPosition,
                                             "'" + key + "' is no path: a name is missing beside a dot"));
                cursor.skipEntry("}");
                return;
            }
        }
        scope = new ArrayList<>(scope);
        for (int k = 0; k + 1 < path.length; ++k) {
            objectNode = memberObject(objectNode, path[k], quotedF, key, keyPosition, file, faultList);
            if (objectNode == null) { cursor.skipEntry("}"); return; }
            scope.add(objectNode);
        }
        String name = path[path.length - 1];
        if (name.equals("private") && !quotedF) {
            //  THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates and
            //  expressions below, part of no result.
            if (!cursor.peek().equals("{")) {
                parseValue(cursor, file, faultList, false, scope);
                faultList.add(new ParseFault(FaultKind.SYNTAX, file, keyPosition,
                    "'private' holds the keys that templates and expressions name; it is written 'private { ... }'"));
                return;
            }
            if (objectNode.privateKeys == null) objectNode.privateKeys = new ObjectNode(keyPosition);
            cursor.skip(1);
            parseBody(cursor, "}", file, faultList, scope, objectNode.privateKeys);
            return;
        }
        Entry standing = objectNode.get(name);
        if (cursor.peek().equals("{") && standing != null && standing.node() instanceof ObjectNode o) {
            //  FURTHER MEMBERS OF AN OBJECT THAT STANDS: described, not merged.
            cursor.skip(1);
            parseBody(cursor, "}", file, faultList, scope, o);
            return;
        }
        Node node = parseValue(cursor, file, faultList, false, scope);
        //  The value parser has recovered already (line skipped or cursor at
        //  the fault); a second skip here would eat the NEXT line.
        if (node == null) return;
        if (standing != null) {
            faultList.add(new ParseFault(FaultKind.SYNTAX, file, keyPosition,
                                         "duplicate key '" + key + "'; the first stands, this one is refused"));
            return;
        }
        objectNode.entryList.add(new Entry(name, keyPosition, node));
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

    /** RETURN: Node, the value here -- scalar, list or object; null where
     *          nothing usable stands here (fault recorded). 'inListF': an
     *          empty value is a fault, not null -- no key it could belong to. */
    private static Node parseValue(Cursor cursor, String file, List<ParseFault> faultList, boolean inListF,
                                   List<ObjectNode> scope) {
        skipSpace(cursor);
        Position position = cursor.position();
        String   c        = cursor.peek();
        if (c.equals("{")) {
            cursor.skip(1);
            return parseBody(cursor, "}", file, faultList, scope);
        } else if (c.equals("[")) {
            cursor.skip(1);
            return parseList(cursor, position, file, faultList, scope);
        } else if (c.equals("$") && cursor.peek(1).equals("\"")) {
            return parseTemplate(cursor, position, file, faultList, scope);
        } else if (c.equals("!") && cursor.peek(1).equals("\"")) {
            return parseDerived(cursor, position, file, faultList, scope);
        } else if (c.equals("\"") && cursor.peek(1).equals("\"") && cursor.peek(2).equals("\"")) {
            String value = parseTripleQuoted(cursor, file, faultList);
            return value == null ? null : new ScalarNode(value, position);
        } else if (c.equals("\"")) {
            String value = parseQuoted(cursor, file, faultList);
            return value == null ? null : new ScalarNode(value, position);
        } else if (c.equals("$") && cursor.peek(1).equals("{")) {
            faultList.add(new ParseFault(FaultKind.REFUSED, file, position,
                                         "substitutions '${...}' do not exist here: a specification refers to nothing outside its file"));
            cursor.skipEntry("}]");
            return null;
        }
        return parseBare(cursor, position, file, faultList, inListF);
    }

    /** RETURN: ListNode, the items up to ']' -- or up to the '}' of the
     *          object around it, or the end, each said once as a fault. */
    private static ListNode parseList(Cursor cursor, Position position, String file, List<ParseFault> faultList,
                                      List<ObjectNode> scope) {
        List<Node> itemList = new ArrayList<>();
        while (true) {
            skipBlank(cursor);
            if (cursor.atEnd()) {
                faultList.add(new ParseFault(FaultKind.SYNTAX, file, cursor.position(), "unterminated list: ']' missing"));
                break;
            }
            String c = cursor.peek();
            if (c.equals("]")) {
                cursor.skip(1);
                break;
            } else if (c.equals(",")) {
                cursor.skip(1);
            } else if (c.equals("}")) {
                //  A BRACE CLOSES THE OBJECT AROUND THE LIST: the ']' was
                //  forgotten. Said once, the brace left to its owner.
                faultList.add(new ParseFault(FaultKind.SYNTAX, file, cursor.position(),
                                             "unterminated list: ']' missing before '}'"));
                break;
            } else {
                int  beforeLine = cursor.iLine, beforeCol = cursor.iCol;
                Node item = parseValue(cursor, file, faultList, true, scope);
                if (item != null) itemList.add(item);
                //  NO VALUE READ AND NOTHING CONSUMED: step over the character
                //  the value refused, or the loop never ends.
                if (item == null && cursor.iLine == beforeLine && cursor.iCol == beforeCol) cursor.skip(1);
                else if (item != null && cursor.iLine < cursor.lineN) {
                    String found = restOfLineFree(cursor, "]");
                    if (found != null && !found.equals("}")) {
                        separatorFault(cursor, file, faultList, "an item", found);
                        skipSpace(cursor);
                        if (cursor.iLine < cursor.lineN && !cursor.peek().equals("]") && !cursor.peek().equals("}"))
                            cursor.iCol = blankEnd(cursor.text, cursor.iCol);
                    }
                }
            }
        }
        return new ListNode(Collections.unmodifiableList(itemList), position);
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
            //  The two must make ONE number: '- -1.5e3' does not (python hwut_hocon).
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
        cursor.skip(raw.length());
        if (raw.isEmpty()) {
            if (inListF) {
                faultList.add(new ParseFault(FaultKind.SYNTAX, file, position,
                                             "expected a value, found '" + cursor.peekCharacter().strip() + "'"));
                return null;
            }
            return new ScalarNode(null, position);                 // an empty value is null
        }
        if (RETIRED_DB.containsKey(raw)) {
            faultList.add(new ParseFault(FaultKind.SYNTAX, file, position,
                                         "'" + raw + "' is no value here: write " + RETIRED_DB.get(raw)));
            return null;
        }
        Object value = interpret(raw);
        if (value == NOT_A_TOKEN) {
            faultList.add(new ParseFault(FaultKind.SYNTAX, file, position,
                                         "a string is written in double quotes: \"" + raw + "\""));
            return null;
        }
        if (value instanceof OutOfRange r) {
            faultList.add(new ParseFault(FaultKind.SYNTAX, file, position, r.message()));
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

    // ---------------------------------------- '$"..."' and '!"..."' (intend/61)

    /** What stands between the braces of a reference: 'shown' as written,
     *  'path' the keys it names, outermost first. */
    private record Name(String shown, List<String> path) {
        String key() { return String.join(".", path); }
        @Override public String toString() { return shown; }
    }

    /** RETURN: Entry, the member 'name' of 'objectNode' -- an entry of it
     *          first, then a key of its 'private { }' block; null, neither. */
    private static Entry member(ObjectNode objectNode, String name) {
        Entry entry = objectNode.get(name);
        if (entry == null && objectNode.privateKeys != null) entry = objectNode.privateKeys.get(name);
        return entry;
    }

    /** RETURN: Node, the value of the key the name stands for, stated ABOVE
     *          this place, looked up from the innermost object outwards --
     *          THE FIRST NAME decides where the path begins; null where none. */
    private static Node lookup(Name name, List<ObjectNode> scope) {
        for (int k = scope.size() - 1; k >= 0; --k) {
            Entry entry = member(scope.get(k), name.path().get(0));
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
                                            List<ObjectNode> scope) {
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
                                             "'{" + name + "}': no key '" + name.key() + "' stands above, in this file"));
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

    /** RETURN: ScalarNode, the INTEGER '!"..."' computes -- '+', '-', '*' and
     *          parentheses over integer literals of any radix and '{name}' of
     *          integer keys above, 64-bit signed at every step; null where
     *          faulty (fault recorded). There is no division. */
    private static ScalarNode parseDerived(Cursor cursor, Position position, String file, List<ParseFault> faultList,
                                           List<ObjectNode> scope) {
        int beginLine = cursor.iLine, beginCol = cursor.iCol;
        //  THE SCAN KNOWS THE BRACES (intend/61, ruled 2026-12-19): a double
        //  quote inside '{ }' opens a key.
        int end = -1;
        for (int k = beginCol + 2; k < cursor.text.length(); ++k) {
            if (cursor.text.charAt(k) == '"') { end = k; break; }
            if (cursor.text.charAt(k) == '{') {
                int close = referenceEnd(cursor.text, k);
                if (close == -1) {
                    faultList.add(new ParseFault(FaultKind.SYNTAX, file, placeAt(cursor, beginLine, k),
                                                 "'{' opens no name: '}' missing; a brace is written '{{'"));
                    cursor.iCol = cursor.text.length();
                    return null;
                }
                k = close;
            }
        }
        if (end < 0) {
            faultList.add(new ParseFault(FaultKind.SYNTAX, file, position, "unterminated expression"));
            cursor.iCol = cursor.text.length();
            return null;
        }
        String text = cursor.text.substring(beginCol + 2, end);
        cursor.iCol = end + 1;
        Derived    self  = new Derived(text, scope, file, faultList, i -> placeAt(cursor, beginLine, beginCol + 2 + i));
        BigInteger value = self.result();
        return value == null ? null : new ScalarNode(value.longValue(), position);
    }

    /** The expression of '!"..."', read by recursive descent:
     *      expression = term   { ("+" | "-") term }
     *      term       = factor { "*" factor }
     *      factor     = ("+" | "-") factor | "(" expression ")" | "{" name "}" | integer */
    private static final class Derived {
        final String text; final List<ObjectNode> scope; final String file;
        final List<ParseFault> faultList; final PlaceOf placeOf;
        int i = 0; boolean faultyF = false;

        Derived(String text, List<ObjectNode> scope, String file, List<ParseFault> faultList, PlaceOf placeOf) {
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

        /** RETURN: null; the expression's first fault recorded. */
        BigInteger fault(int at, String message) {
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

        void blank() { while (i < text.length() && (text.charAt(i) == ' ' || text.charAt(i) == '\t')) i += 1; }

        /** RETURN: 'value' where it lies in 64-bit signed; null else. */
        BigInteger checked(int at, BigInteger value) {
            if (value.compareTo(INT64_MIN) >= 0 && value.compareTo(INT64_MAX) <= 0) return value;
            return fault(at, "the expression leaves the 64-bit signed integers " + RANGE_TEXT);
        }

        BigInteger expression() {
            BigInteger value = term();
            while (value != null) {
                blank();
                if (i >= text.length() || (text.charAt(i) != '+' && text.charAt(i) != '-')) return value;
                int  at = i; char sign = text.charAt(i); i += 1;
                BigInteger right = term();
                if (right == null) return null;
                value = checked(at, sign == '+' ? value.add(right) : value.subtract(right));
            }
            return null;
        }

        BigInteger term() {
            BigInteger value = factor();
            while (value != null) {
                blank();
                if (i >= text.length() || text.charAt(i) != '*') return value;
                int at = i; i += 1;
                BigInteger right = factor();
                if (right == null) return null;
                value = checked(at, value.multiply(right));
            }
            return null;
        }

        BigInteger factor() {
            blank();
            if (i >= text.length()) return unexpected();
            int  at = i;
            char c  = text.charAt(i);
            if (c == '+' || c == '-') {
                i += 1;
                BigInteger value = factor();
                if (value == null) return null;
                return c == '+' ? value : checked(at, value.negate());
            }
            if (c == '(') {
                i += 1;
                BigInteger value = expression();
                if (value == null) return null;
                blank();
                if (i >= text.length() || text.charAt(i) != ')') return fault(i, "'(' is not closed: ')' missing");
                i += 1;
                return value;
            }
            if (c == '{') {
                Object[] found = nameAt(text, at, file, placeOf, faultList);
                Name     name  = (Name) found[0];
                i = (Integer) found[1];
                if (name == null) { faultyF = true; return null; }
                Node node = lookup(name, scope);
                if (node == null) return fault(at, "'{" + name + "}': no key '" + name.key() + "' stands above, in this file");
                if (!(node instanceof ScalarNode s) || !(s.value() instanceof Long l))
                    return fault(at, "'{" + name + "}' holds " + kindText(node) + "; an expression computes with integers only");
                return BigInteger.valueOf(l);
            }
            int end = i;
            while (end < text.length() && (Character.isLetterOrDigit(text.charAt(end)) || text.charAt(end) == '_' || text.charAt(end) == '.')) end += 1;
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
    public static String cleandoc(String doc) {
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
