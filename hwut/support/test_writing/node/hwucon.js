// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//_____________________________________________________________________________
//
// PURPOSE: Parse HWUCON, the specification language, into the
//          ANNOTATED TREE -- the port of 'python/hwucon.py' (read
//          '../python/README-hwucon.txt'): every key, every value and
//          every block carries its file-relative position.
//
//     const { parse } = require(path.join(__dirname, '..', 'hwucon.js'));
//     const [document, faultList] = parse(fs.readFileSync('f.hocon'), 'f.hocon');
//     document.get('a').node.value;  String(faultList[0]);  // 'f.hocon:3:5: SYNTAX: ...'
//
// VARIANTS AND SYMBOL TABLES (README of 'hwut/hwucon/', sections 5 and 16):
//
//     const triggered = new Set();
//     parse(text, 'f.hocon', { variant_set: ['OS.WINDOWS'], triggered,
//                                  given: [givens(other), { test: 'test-a.js' }] });
//
// THE LANGUAGE, HWUCON ('hwut/hwucon/'): nested objects, lists, numbers
// (decimal, 0x, 0b, 0o, roman 0r, '_' between digits), 'true'/'false',
// 'null', '#' and '//' comments, ':' before a value (or a brace directly after
// a key), ',' or the line's end between two entries. A bare key is HOCON's
// unquoted text and a dot in it a path; a key in quotes is one key. A string
// value is written in
// double quotes; a text of several lines in triple quotes, laid out as a
// docstring ('inspect.cleandoc'). 'include', '${...}' and '+=' are REFUSED by
// name. The parser accumulates faults and recovers at the next line; it
// never throws for a text.
//
// 'parse' READS A STRING OR BYTES (README H-67): a Buffer or Uint8Array holds
// the bytes of a text file -- UTF-8, with or without its mark, or UTF-16
// behind its mark; a line ends by LF, CR LF or CR. THERE IS NO STREAM: node's
// streams answer later, 'parse' answers at once -- a file is
// 'fs.readFileSync(path)', without an encoding. NOTHING IS REFUSED BUT BY A
// FAULT: bytes that are no text are one fault (H-84); a reading that cannot
// be is one of the kind READING, at no place. Then, and where the room for
// faults is full, the document is empty.
//
// PYTHON'S TYPES IN JS (where node differs): JS has one number. A
// ScalarNode therefore carries 'py_type' -- 'str', 'int', 'float', 'bool' or
// 'NoneType' -- the type Python's parser gives the value, and 'repr()' writes
// the value as Python's '%r' does ('-1500.0' for the float, '42' for the
// int). EVERY INTEGER IS 64 BIT, SIGNED (README H-32); more is a fault. An
// int is a JS number where it is a safe integer, a BigInt beyond, up to
// that range. Columns count code points, as Python's
// string indices do.
//_____________________________________________________________________________
'use strict';

//  TEXT AS PYTHON PRINTS IT, what 'valueRepr' needs of it: the parser stands
//  alone and requires no other module.
//  WHAT PYTHON'S 'str.isprintable' REFUSES: categories Other and Separator.
const NOT_PRINTABLE_RE = /^[\p{C}\p{Z}]$/u;

/* RETURN: string, 'x' as Python's 'repr(float)' writes it -- the shortest
 *         decimal that reads back to the same double (JS's own shortest
 *         digits), fixed notation where the decimal point falls in (-4, 16],
 *         exponential with a signed two-digit exponent else; 'nan', 'inf',
 *         '-inf', '-0.0' as Python writes them. */
function floatRepr(x) {
    if (Number.isNaN(x))     return 'nan';
    if (x === Infinity)      return 'inf';
    if (x === -Infinity)     return '-inf';
    if (x === 0)             return Object.is(x, -0) ? '-0.0' : '0.0';
    const m = /^(-?)(\d)(?:\.(\d+))?e([-+]\d+)$/.exec(x.toExponential());
    const sign   = m[1];
    let   digits = (m[2] + (m[3] || '')).replace(/0+$/, '') || '0';
    const point  = parseInt(m[4], 10) + 1;     // value = 0.<digits> * 10^point
    if (point > -4 && point <= 16) {
        const n = digits.length;
        if (point <= 0) return sign + '0.' + '0'.repeat(-point) + digits;
        if (point >= n) return sign + digits + '0'.repeat(point - n) + '.0';
        return sign + digits.slice(0, point) + '.' + digits.slice(point);
    }
    const mantissa = digits.length > 1 ? digits[0] + '.' + digits.slice(1) : digits;
    const e        = point - 1;
    return sign + mantissa + 'e' + (e < 0 ? '-' : '+') + String(Math.abs(e)).padStart(2, '0');
}

/* RETURN: string, 's' in the quotes Python's repr chooses -- single, or
 *         double where it holds a single quote and no double one -- the
 *         backslash, that quote and what does not print escaped: '\n', '\t',
 *         '\r', and '\xNN', '\uNNNN', '\UNNNNNNNN' for what Python's
 *         'str.isprintable' refuses (Unicode's categories Other and
 *         Separator, the blank excepted; by node's Unicode tables, which may
 *         be a version apart from Python's for characters assigned lately). */
function strRepr(s) {
    s = String(s);
    const quote = (s.includes("'") && !s.includes('"')) ? '"' : "'";
    let out = '';
    for (const c of s) {
        const n = c.codePointAt(0);
        if      (c === '\\')  out += '\\\\';
        else if (c === quote) out += '\\' + quote;
        else if (c === '\n')  out += '\\n';
        else if (c === '\t')  out += '\\t';
        else if (c === '\r')  out += '\\r';
        else if (c !== ' ' && NOT_PRINTABLE_RE.test(c))
            out += n < 0x100   ? '\\x' + n.toString(16).padStart(2, '0')
                 : n < 0x10000 ? '\\u' + n.toString(16).padStart(4, '0')
                 :               '\\U' + n.toString(16).padStart(8, '0');
        else out += c;
    }
    return quote + out + quote;
}

const E_ParseFault = Object.freeze({ SYNTAX: 'SYNTAX', REFUSED: 'REFUSED', READING: 'READING' });

class Position {
    /* RETURN: Position, one place in one file; 1-based, as an editor counts. */
    constructor(line, column) { this.line = line; this.column = column; Object.freeze(this); }

    /* RETURN: string, 'line:column'. */
    toString() { return `${this.line}:${this.column}`; }
}

class ParseFault {
    /* RETURN: ParseFault, one fault of the parse: 'kind' (an E_ParseFault
     *         name), 'file', 'position', 'message'. A fault of the kind
     *         READING stands at no place: its 'position' is null. */
    constructor(kind, file, position, message) {
        this.kind = kind; this.file = file; this.position = position; this.message = message;
        Object.freeze(this);
    }

    /* RETURN: string, 'file:line:column: KIND: message'; 'file: KIND:
     *         message' for a fault at no place. */
    toString() {
        if (this.position === null) return `${this.file}: ${this.kind}: ${this.message}`;
        return `${this.file}:${this.position}: ${this.kind}: ${this.message}`;
    }
}

class FaultList extends Array {
    /* The faults of one reading, with room for 'capacity' of them (null: for
     * all). Where it is full, 'full_f' is set and nothing more is taken: the
     * reading stops there. */
    static get [Symbol.species]() { return Array; }

    /* RETURN: FaultList, empty, with room for 'capacity' faults. */
    static withRoom(capacity) {
        const self = new FaultList();
        self.capacity = capacity === null ? null : Math.max(1, capacity);
        self.full_f   = false;
        return self;
    }

    /* RETURN: number, the length; 'fault' is taken while there is room. */
    push(fault) {
        if (this.full_f) return this.length;
        super.push(fault);
        if (this.capacity !== null && this.length >= this.capacity) this.full_f = true;
        return this.length;
    }
}

class SourceLine {
    /* RETURN: SourceLine, one line as the parser reads it, tied to where it
     *         stands in the text; 'column_offset' counts what was removed
     *         before 'text' begins. An inner name: 'parse' makes the lines. */
    constructor(text, line, column_offset) {
        this.text = text; this.line = line; this.column_offset = column_offset;
        Object.freeze(this);
    }
}

class ScalarNode {
    /* RETURN: ScalarNode, one scalar value -- string, number (or BigInt),
     *         boolean or null -- at 'position'; 'py_type' is the type Python
     *         gives it (inferred where not given: a number that is an integer
     *         is 'int'). */
    constructor(value, position, py_type) {
        this.value    = value;
        this.position = position;
        this.py_type  = py_type || (value === null ? 'NoneType'
                                  : typeof value === 'string'  ? 'str'
                                  : typeof value === 'boolean' ? 'bool'
                                  : typeof value === 'bigint'  ? 'int'
                                  : Number.isInteger(value)    ? 'int' : 'float');
        Object.freeze(this);
    }

    /* RETURN: string, the value as Python's '%r' writes it: "'text'", '42',
     *         '-1500.0', 'True', 'None'. */
    repr() {
        switch (this.py_type) {
        case 'NoneType': return 'None';
        case 'bool':     return this.value ? 'True' : 'False';
        case 'str':      return strRepr(this.value);
        case 'float':    return floatRepr(this.value);
        default:         return String(this.value);
        }
    }
}

class ListNode {
    /* RETURN: ListNode, one list of nodes ('item_list', frozen) at 'position'. */
    constructor(item_list, position) {
        this.item_list = Object.freeze([...item_list]); this.position = position;
        Object.freeze(this);
    }
}

class Entry {
    /* RETURN: Entry, one key with its value inside an object. */
    constructor(key, key_position, node) {
        this.key = key; this.key_position = key_position; this.node = node;
        Object.freeze(this);
    }
}

class ObjectNode {
    /* RETURN: ObjectNode at 'position', its entries in written order. */
    constructor(position, entry_list = []) {
        this.position   = position;
        this.entry_list = entry_list;
        this.given    = null;      // the object of its 'given { }' block, no entry; null, none
        this.variants   = null;      // the variants declared -- 'OS', 'OS.WINDOWS' --, the document's
                                     // and a symbol table's alone; null, none
    }

    /* RETURN: Entry, the entry named 'key'; null, no such entry. */
    get(key) {
        for (const entry of this.entry_list) if (entry.key === key) return entry;
        return null;
    }

    /* RETURN: array of strings, the keys in written order. */
    keys() { return this.entry_list.map(entry => entry.key); }
}

/* A symbol table handed in by the caller of 'parse': the outermost scope,
 * below every object of the text. */
class Handed extends ObjectNode {}

class SelfValue {
    /* RETURN: SelfValue, in a scope: the entry of a section being read for
     *         'key' -- '{key}' names the general value 'node'; null, where
     *         none stands above. */
    constructor(key, node) { this.key = key; this.node = node; }
}

/*  VARIANTS (ruled 2026-12-20, README section 16): '@' and a path of names
 *  opens a section -- '@OS.WINDOWS' -- which applies where the caller reads
 *  for that variant.                                                       */
const SECTION_PATH_RE    = /[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*/y;
const VARIANT_NAME_RE    = /[A-Za-z0-9_]+/y;
const VARIANT_WRITTEN_RE = /^[A-Z0-9_]+$/;
const HANDED_NAME_RE     = /^[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+$/;
const FAULTY             = Symbol('FAULTY');  // a declared name refused: its '[' too

const BOOL_DB  = { true: true, false: false };
const NULL_SET = ['null'];
//  WORDS THAT ARE NO VALUE ANY MORE (intend/61 o-10, ruled 2026-12-19): 'yes'
//  and 'no' -- the Norway problem -- and the other spellings of nothing.
const RETIRED_DB = { yes: 'true', no: 'false', nil: 'null', none: 'null', nihil: 'null' };
//  A BARE KEY FOLLOWS HOCON'S UNQUOTED TEXT (intend/61 o-10): none of these
//  characters, no '//', no line end; a blank INSIDE it is part of the key.
const KEY_STOP = '$"{}[]:=,+#`^?!@*&\\';
const SIGN_SET = ['+', '-'];

const DECIMAL_RE = new RegExp('^[-+]?'
    + '(?:[0-9](?:_?[0-9])*(?:\\.(?:[0-9](?:_?[0-9])*)?)?'
    + '|\\.[0-9](?:_?[0-9])*)'
    + '(?:[eE][-+]?[0-9](?:_?[0-9])*)?$');
const RADIX_DB       = { '0x': 16, '0X': 16, '0b': 2, '0B': 2, '0o': 8, '0O': 8 };
const RADIX_PREFIX   = { 16: '0x', 2: '0b', 8: '0o' };
const RADIX_DIGIT_DB = { 16: '0123456789abcdefABCDEF', 2: '01', 8: '01234567' };
const ROMAN_RE       = /^M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$/;
const ROMAN_VALUE_DB = { I: 1, V: 5, X: 10, L: 50, C: 100, D: 500, M: 1000 };

const NOT_A_TOKEN = Symbol('NOT_A_TOKEN');   // a bare token that is none: an unquoted string

//  A CHARACTER THAT LOOKS LIKE A BLANK, OR LIKE NOTHING, IS NONE OF THEM
//  (README H-83, ruled 2026-12-22): it ends a token and is a fault where it
//  stands. One fixed list, the same in every parser, never '\s'.
const FOREIGN_RANGE_LIST = [
    [0x0001, 0x0008], [0x000B, 0x000C], [0x000E, 0x001F], [0x007F, 0x00A0],
    [0x00AD, 0x00AD], [0x061C, 0x061C], [0x1680, 0x1680], [0x2000, 0x200B],
    [0x200E, 0x200F], [0x2028, 0x202F], [0x205F, 0x2060], [0x2066, 0x2069],
    [0x3000, 0x3000], [0xFEFF, 0xFEFF]];
const FOREIGN_SET = FOREIGN_RANGE_LIST.map(([a, b]) => `${String.fromCharCode(a)}-${String.fromCharCode(b)}`).join('');
const FOREIGN_RE  = new RegExp(`^[${FOREIGN_SET}]`);
const TOKEN_RE        = new RegExp(`[^ \\t{}\\[\\]=,:"#${FOREIGN_SET}]*`, 'uy');   // A BLANK IS ' ' OR TAB (2026-12-20)
const QUOTED_PLAIN_RE = /([^"\\\n]*)"/y;
const ESCAPE_DB       = { n: '\n', t: '\t', '"': '"', '\\': '\\' };
const TRIPLE_QUOTE    = '"""';
const SURROGATE_RE    = /[\uD800-\uDFFF]/;

//  EVERY INTEGER IS 64-BIT SIGNED (intend/61): a decimal is a VALUE in the
//  range; hexadecimal, binary and octal are 64-BIT PATTERNS in two's
//  complement (0xFFFF_FFFF_FFFF_FFFF is -1); a float beyond a double is a
//  fault, never Infinity.
const INT64_MIN    = -(1n << 63n);
const INT64_MAX    = (1n << 63n) - 1n;
const UINT64_TOP   = 1n << 64n;
const OPERATOR_SET  = '+-*/!%&|^~<>=';
const DELIMITER_SET = ',:;[]{}()';
const RANGE_TEXT    = `(${INT64_MIN} .. ${INT64_MAX})`;

class OutOfRange {
    /* RETURN: OutOfRange, a number no value holds, with the fault's message. */
    constructor(message) { this.message = message; }
}

/* RETURN: BigInt, the UNSIGNED reading of a 64-bit integer -- its two's
 *         complement pattern, -1 reads 18446744073709551615n (intend/61 o-6);
 *         null where 'node' holds no integer. */
function asUnsigned64(node) {
    if (!node || node.py_type !== 'int') return null;
    return BigInt.asUintN(64, BigInt(node.value));
}

/* RETURN: boolean, 'text' is not empty and every character is in 'set'. */
function allIn(text, set) { return text.length > 0 && [...text].every(c => set.includes(c)); }

/* RETURN: string, 'text' named as what it is where a key was expected. */
function whatItIs(text) {
    if (text === '$')                return "the template sign '$'";
    if (allIn(text, OPERATOR_SET))   return `the operator '${text}'`;
    if (allIn(text, DELIMITER_SET))  return `the delimiter '${text}'`;
    return `'${text}'`;
}

/* RETURN: [int, 'int'], 'big' where it lies in 64-bit signed; OutOfRange else. */
function signed(raw, big) {
    if (big >= INT64_MIN && big <= INT64_MAX) return [intOf(big), 'int'];
    return new OutOfRange(`'${raw}' lies beyond the 64-bit signed integers ${RANGE_TEXT}`);
}

/* RETURN: boolean, the character 'c' is foreign: no blank, though it looks
 *         like one or like nothing (README H-83). */
function foreignF(c) { return c !== undefined && FOREIGN_RE.test(c); }

/* RETURN: string, the fault's message for the foreign character 'c'. */
function foreignText(c) {
    const code = c.charCodeAt(0).toString(16).toUpperCase().padStart(4, '0');
    return `U+${code} cannot stand outside quotes and comments: a blank is a space or a tab`;
}

/* RETURN: string, the run of token characters in 'text' from index 'i' on
 *         (possibly empty). */
function tokenAt(text, i) {
    TOKEN_RE.lastIndex = i;
    return TOKEN_RE.exec(text)[0];
}

/* RETURN: string, the bare key that begins at 'i' -- HOCON's unquoted text: up
 *         to the first character of KEY_STOP, a foreign one, a '//' or the line's end,
 *         blanks at its end dropped; empty where none begins there. */
function bareKey(text, i) {
    let k = i;
    while (k < text.length && !KEY_STOP.includes(text[k]) && !foreignF(text[k])
           && !text.startsWith('//', k)) k += 1;
    return text.slice(i, k).replace(/[ \t]+$/, '');
}

class Cursor {
    /* RETURN: Cursor at the first character of the SourceLine list
     *         'line_list'; every position it reports is file-relative. 'vary'
     *         is the Variation of the parse, null where no variant is handed
     *         in; 'declared' the variants the symbol tables declare; 'seen'
     *         and 'triggered' Sets, or null. */
    constructor(line_list, vary = null, declared = [], seen = null, triggered = null) {
        this.line_list = line_list;
        this.line_n    = line_list.length;
        this.i_line    = 0;
        this.i_col     = 0;
        this.text      = line_list.length ? line_list[0].text : '';
        this.vary      = vary;
        this.seen      = seen;
        this.triggered = triggered;
        this.discard   = 0;                    // > 0: a statement read into nothing
        this.declared  = new Set(declared);    // in the order declared: by the tables, then by the text
        this.declared_f   = false;             // the text declared its own
        this.own_declared = new Set();
        //  What the objects state GENERALLY -- what a variant may adapt (H-73):
        //  member path -> true for an object, false for a value.
        this.general_kind = new Map();
        this.pending      = [];                // every key a section states: [owner_path, key, object_f, position]
        this.mute         = 0;                 // > 0: a section's text read a second time
        this.foreign_line = -1;                // the line whose foreign character the entry read has named (H-83)
        this.self_value   = null;              // the general value of the key an entry is read in the place of
        this.section_stack = [];               // THE SECTIONS AROUND, outermost first: [variant, applies]
        //  AN OBJECT'S PATH IS A NUMBER, given on its first meeting and kept
        //  by the variation for the second reading.
        this.path_db = vary === null ? new Map() : vary.path_db;
    }

    /* RETURN: integer, the path of the member 'name' of the object at 'path';
     *         'name' begins with what it is: 'k' a key, 'i' a list's index,
     *         'g' the 'given' block, '@' a section. */
    child(path, name) {
        const id = `${path} ${name}`;
        let result = this.path_db.get(id);
        if (result === undefined) { result = this.path_db.size + 1; this.path_db.set(id, result); }
        return result;
    }

    /* RETURN: [line index, column index], the cursor's place, for 'restore'. */
    saved() { return [this.i_line, this.i_col]; }

    /* RETURN: undefined. The cursor stands at 'place', from 'saved'. */
    restore(place) {
        [this.i_line, this.i_col] = place;
        this.text = this.i_line < this.line_n ? this.line_list[this.i_line].text : '';
    }

    /* RETURN: boolean, no character remains. */
    at_end() { return this.i_line >= this.line_n; }

    /* RETURN: string, the character 'ahead' places from here on this line
     *         (a whole code point); '\n' at this line's end; '' beyond the
     *         last line. */
    peek(ahead = 0) {
        if (this.i_line >= this.line_n) return '';
        const i = this.i_col + ahead;
        if (i >= this.text.length) return '\n';
        return String.fromCodePoint(this.text.codePointAt(i));
    }

    /* RETURN: undefined. Steps one character; line ends step to the next line. */
    advance() {
        if (this.i_line >= this.line_n) return;
        if (this.i_col < this.text.length) this.i_col += this.peek().length;
        else                               this.skip_line();
    }

    /* RETURN: undefined. Steps 'n' code units WITHIN the current line; the
     *         caller has seen that they are there. */
    skip(n) { this.i_col += n; }

    /* RETURN: undefined. Steps over what is left of a faulty entry or value:
     * to the beginning of the next line -- or, where it stands on this line,
     * to the closer of 'closer_set' that closes what was open before the
     * fault, outside a string. A fault in 'a { c++: 1 }' so leaves the brace
     * to its object (reported 2026-12-20). An entry stops at '}' alone,
     * which a body always takes; a value at ']' too, which its list takes. */
    /* RETURN: undefined. Steps over the rest of a bare value that is no value --
     * to the ',', the closer, the comment or the line's end that ends what
     * HOCON would read as ONE unquoted string: 'a: xx 1' and the item
     * '[1 zz]' say one fault, not two (2026-12-20). */
    skip_unquoted() {
        const text = this.text;
        let k = this.i_col, depth = 0;
        while (k < text.length) {
            const c = text[k];
            if (c === '"') {
                for (++k; k < text.length && text[k] !== '"'; k += text[k] === '\\' ? 2 : 1) {}
                ++k;
                continue;
            }
            if (c === '#' || text.startsWith('//', k)) break;
            if (c === '{' || c === '[') ++depth;
            else if (c === '}' || c === ']') { if (depth === 0) break; --depth; }
            else if (c === ',' && depth === 0) break;
            ++k;
        }
        this.i_col = Math.min(k, text.length);
    }

    skip_entry(closer_set) {
        const text = this.text;
        let k = this.i_col, depth = 0;
        while (k < text.length) {
            const c = text[k];
            if (c === '"') {
                for (++k; k < text.length && text[k] !== '"'; k += text[k] === '\\' ? 2 : 1) {}
                ++k;
                continue;
            }
            if (c === '#' || text.startsWith('//', k)) break;
            if (c === '{' || c === '[') ++depth;
            else if (c === '}' || c === ']') {
                if (depth === 0 && closer_set.includes(c)) { this.i_col = k; return; }
                --depth;
            }
            ++k;
        }
        this.skip_line();
    }

    /* RETURN: undefined. Steps to the beginning of the next line. */
    skip_line() {
        this.i_line += 1;
        this.i_col   = 0;
        this.text    = this.i_line < this.line_n ? this.line_list[this.i_line].text : '';
    }

    /* RETURN: Position, file-relative, of the character at the cursor --
     *         columns in code points. */
    position() {
        if (this.i_line >= this.line_n) {
            if (!this.line_list.length) return new Position(1, 1);
            const last = this.line_list[this.line_list.length - 1];
            return new Position(last.line, last.column_offset + codePointLength(last.text) + 1);
        }
        const line = this.line_list[this.i_line];
        const col  = SURROGATE_RE.test(this.text) ? codePointLength(this.text.slice(0, this.i_col)) : this.i_col;
        return new Position(line.line, line.column_offset + col + 1);
    }
}

/* RETURN: integer, the number of code points of 's'. */
function codePointLength(s) {
    if (!SURROGATE_RE.test(s)) return s.length;
    let n = 0;
    for (const _ of s) n += 1;          // eslint-disable-line no-unused-vars
    return n;
}

/* RETURN: what 'generator' returns: it is run to its end, and every
 *         generator it yields is run first, its result sent back.
 *
 * THE PARSE KEEPS ITS OWN STACK (python hwucon, ruled 2026-12-20: "a
 * 'stack' instead of recursion ... so that I would not rely on the call
 * stack size"). A function that would call one of its kind yields it: the
 * nesting of a text is bounded by memory, not by the call stack. MEASURED
 * before: 1000 nested objects raised "Maximum call stack size exceeded". */
function driven(generator, fault_list = null) {
    const stack = [generator];
    let value;
    for (;;) {
        //  THE ROOM FOR FAULTS IS FULL (intend/67 o-17): the reading stops.
        if (fault_list !== null && fault_list.full_f) {
            for (const running of stack.reverse()) running.return();
            return null;
        }
        const step = stack[stack.length - 1].next(value);
        if (step.done) {
            stack.pop();
            if (!stack.length) return step.value;
            value = step.value;
        } else {
            stack.push(step.value);
            value = undefined;
        }
    }
}

class Variation {
    /* RETURN: Variation, what a parse for the variants 'name_set' knows: for
     *         every member that a section applying states a value of, the
     *         entry of the deepest -- recorded in the first reading, standing
     *         in the second ('apply_f'). */
    constructor(name_set) {
        this.name_set   = name_set;
        this.apply_f    = false;
        this.pick_db    = new Map();    // member path -> { place, body_path, depth, context }
        this.applied    = new Set();    // members whose section entry stands
        this.path_db    = new Map();    // both readings'
    }
}

/* RETURN: number, the offset of the first byte of 'data' from 'i' on that
 *         is no UTF-8 -- a byte that begins no code point, a sequence cut
 *         short, one longer than its value needs, half a surrogate pair, a
 *         value beyond U+10FFFF; -1, every byte fits. */
function firstNoUtf8(data, i) {
    const least = [0, 0, 0x80, 0x800, 0x10000];
    while (i < data.length) {
        const lead = data[i];
        if (lead < 0x80) { i += 1; continue; }
        const length = (lead & 0xE0) === 0xC0 ? 2 : (lead & 0xF0) === 0xE0 ? 3 : (lead & 0xF8) === 0xF0 ? 4 : 0;
        if (!length || i + length > data.length) return i;
        let code = lead & (0xFF >> (length + 1));
        for (let k = 1; k < length; ++k) {
            if ((data[i + k] & 0xC0) !== 0x80) return i;
            code = code * 64 + (data[i + k] & 0x3F);
        }
        if (code < least[length] || code > 0x10FFFF || (code >= 0xD800 && code <= 0xDFFF)) return i;
        i += length;
    }
    return -1;
}

/* RETURN: number, the offset of the first byte of 'data' from 'i' on that
 *         is no UTF-16 of the byte order 'big_f' says -- half a unit, half a
 *         surrogate pair; -1, every byte fits. */
function firstNoUtf16(data, i, big_f) {
    const unit = k => (big_f ? data[k] * 256 + data[k + 1] : data[k + 1] * 256 + data[k]);
    while (i < data.length) {
        if (i + 2 > data.length) return i;
        const high = unit(i);
        if (high < 0xD800 || high > 0xDFFF) { i += 2; continue; }
        if (high > 0xDBFF || i + 4 > data.length) return i;
        const low = unit(i + 2);
        if (low < 0xDC00 || low > 0xDFFF) return i;
        i += 4;
    }
    return -1;
}

/* RETURN: [string, null], the text the bytes 'data' hold, read as their
 *         byte order mark says: UTF-16 of either order behind its mark,
 *         else UTF-8, its mark dropped;
 *         [null, ParseFault], they are no such text: 'no UTF-8 stands
 *         here' (or UTF-16), at the first byte that does not fit. */
function decoded(data, file) {
    const wide_f = data.length >= 2 && ((data[0] === 0xFF && data[1] === 0xFE) || (data[0] === 0xFE && data[1] === 0xFF));
    const big_f  = wide_f && data[0] === 0xFE;
    const begin  = wide_f ? 2 : (data.length >= 3 && data[0] === 0xEF && data[1] === 0xBB && data[2] === 0xBF) ? 3 : 0;
    const bad    = wide_f ? firstNoUtf16(data, begin, big_f) : firstNoUtf8(data, begin);
    const text_of = bytes => {
        if (!wide_f) return Buffer.from(bytes).toString('utf8');
        const little = Buffer.from(bytes);
        if (big_f) little.swap16();
        return little.toString('utf16le');
    };
    if (bad < 0) return [text_of(data.subarray(begin)), null];
    const line_list = text_of(data.subarray(begin, bad)).split(LINE_END_RE);
    return [null, new ParseFault(E_ParseFault.SYNTAX, file,
                                 new Position(line_list.length, [...line_list[line_list.length - 1]].length + 1),
                                 `no ${wide_f ? 'UTF-16' : 'UTF-8'} stands here`)];
}

const LINE_END_RE = /\r\n|\r|\n/;

/* RETURN: [ObjectNode, array of ParseFault] -- the document, every entry of
 *         the outermost level (possibly empty), and every fault found (empty
 *         on a clean parse). 'file' names the file for faults; nothing is
 *         opened by it. Never throws on any text.
 *         THE DOCUMENT IS EMPTY where the reading did not reach the text's
 *         end: the bytes are no text; 'variant_set' names no variant, two
 *         of one namespace, or one that neither the text nor a symbol table
 *         handed in declares (one fault of the kind READING, at no place);
 *         or the room for faults is full.
 *
 * 'source' IS WHAT IS READ (README H-67, H-84): a string, the text; a Buffer
 * or Uint8Array, the bytes of a text file -- UTF-16 behind FF FE or FE FF,
 * else UTF-8, with or without its mark. The mark is no part of the text;
 * every line end is one -- CR LF, CR, LF. Throws a TypeError where 'source'
 * is neither.
 *
 * 'fault_max' IS THE ROOM FOR FAULTS (intend/67 o-17): null, every fault is
 * collected; N, the reading stops at the N-th -- 1, and anything below it,
 * at the first.
 *
 * 'variant_set' names the VARIANTS the text is read for (README section 16):
 * without '@', at most one per namespace. 'given' HANDS IN SYMBOL TABLES
 * (README H-75): what 'givens' gives of another text, an object of plain
 * values, or an array of these, the first looked at first. 'triggered', a Set,
 * collects the variants whose section applied; 'seen' every variant the text
 * holds a section for. */
function parse(source, file, { variant_set = [], given = null, seen = null, triggered = null,
                               fault_max = null } = {}) {
    const nothing = fault => [new ObjectNode(new Position(1, 1)), fault === null ? [] : [fault]];
    const reading = message => nothing(new ParseFault(E_ParseFault.READING, file, null, message));
    if (source instanceof Uint8Array) {
        const [text, fault] = decoded(source, file);
        if (fault !== null) return nothing(fault);
        source = text;
    }
    if (typeof source !== 'string')
        throw new TypeError(`'parse' reads a string or bytes; it was handed ${source === null ? 'null' : typeof source}`);
    //  A BYTE ORDER MARK before the text is no part of it (ruled 2026-12-20).
    if (source.startsWith('\uFEFF')) source = source.slice(1);
    const line_list    = source.split(LINE_END_RE).map((text, i) => new SourceLine(text, i + 1, 0));
    const name_list    = [...new Set(variant_set)].sort();
    const namespace_db = new Map();
    for (const name of name_list) {
        if (!HANDED_NAME_RE.test(name))
            return reading(`'${name}' names no variant: a variant is '<NAMESPACE>.<NAME>', without '@'`);
        const namespace = namespaceOf(name);
        if (namespace_db.has(namespace))
            return reading(`'${namespace_db.get(namespace)}' and '${name}' lie in one namespace, '${namespace}': `
                           + 'a reading selects one variant of a namespace');
        namespace_db.set(namespace, name);
    }
    const table_list = (given === null ? [] : Array.isArray(given) ? given : [given])
                       .map(table => (table instanceof ObjectNode ? table : symbolTable(table)));
    let   outer      = null;
    for (const table of [...table_list].reverse()) {
        if (!table.entry_list.length && table.given === null) continue;   // a declaration of variants alone
        const handed = new Handed(table.position, table.entry_list);
        handed.given = table.given;
        outer = { object: handed, outer };
    }
    const declared = table_list.flatMap(table => table.variants || []);

    const read = vary => {
        const fault_list = FaultList.withRoom(fault_max);
        const cursor     = new Cursor(line_list, vary, declared, seen, triggered);
        const document   = driven(parseBody(cursor, null, file, fault_list, outer), fault_list);
        if (document !== null) {
            document.variants = cursor.declared.size ? [...cursor.declared] : null;
            checkAdapted(cursor, file, fault_list);
        }
        //  THE ROOM FOR FAULTS IS FULL: what stands is of a text cut short.
        if (fault_list.full_f) return [new ObjectNode(new Position(1, 1)), [...fault_list], cursor, true];
        return [document, [...fault_list], cursor, false];
    };
    if (!name_list.length) return read(null).slice(0, 2);
    //  TWO READINGS (README H-73): the first finds where the sections that
    //  apply stand; where none does, it is the answer. The second puts each
    //  section's entry where the general one stands, so that every relation
    //  below it reads the variant's value.
    const vary = new Variation(new Set(name_list));
    const [document, fault_list, cursor, stopped_f] = read(vary);
    if (stopped_f) return [document, fault_list];
    const lacking = cursor.declared.size ? name_list.find(name => !cursor.declared.has(name)) : undefined;
    if (lacking !== undefined)
        return reading(`'${lacking}' is not declared by the text or a symbol table handed in; declared: `
                       + [...cursor.declared].filter(v => v.includes('.')).map(v => `@${v}`).join(', '));
    //  A VARIANT ADAPTS WHAT STANDS (H-73): an entry picked for a key that the
    //  object does not state as a value is a fault, and applies nowhere.
    for (const path of [...vary.pick_db.keys()])
        if (cursor.general_kind.get(path) !== false) vary.pick_db.delete(path);
    if (!vary.pick_db.size) return [document, fault_list];
    vary.apply_f = true;
    return read(vary).slice(0, 2);
}

/* RETURN: ObjectNode, the SYMBOL TABLE of the text: the keys of its outermost
 *         'given { }' block and the variants it declares, for the 'given' of
 *         another parse; null, the text states no 'given' block and declares
 *         no variant. */
function givens(document) {
    const block = document.given;
    if (block === null && document.variants === null) return null;
    const table = new ObjectNode(block === null ? document.position : block.position,
                                 block === null ? [] : [...block.entry_list]);
    table.given  = block === null ? null : block.given;
    table.variants = document.variants;
    return table;
}

/* RETURN: ObjectNode, a symbol table of the plain object 'value_db' -- of
 *         strings, numbers, BigInts, booleans, null, arrays and objects; a
 *         ScalarNode says a float that is whole -- every node at 'position'.
 *         Throws a TypeError for a value of another type. */
function symbolTable(value_db, position = new Position(1, 1)) {
    const nodeOf = value => {
        if (value instanceof ScalarNode || value instanceof ListNode || value instanceof ObjectNode) return value;
        if (Array.isArray(value)) return new ListNode(value.map(nodeOf), position);
        if (value !== null && typeof value === 'object') return symbolTable(value, position);
        if (value === null || ['string', 'number', 'bigint', 'boolean'].includes(typeof value))
            return new ScalarNode(value, position);
        throw new TypeError(`a symbol table holds no ${typeof value}`);
    };
    return new ObjectNode(position, Object.entries(value_db).map(([key, value]) => new Entry(key, position, nodeOf(value))));
}

/* RETURN: string, the namespace of the variant 'name': what stands before its
 *         last dot; all of it, where it has none. */
function namespaceOf(name) { return name.includes('.') ? name.slice(0, name.lastIndexOf('.')) : name; }

/* RETURN: string, the fault for the name 'name' that no key answers, naming
 *         the handed-in symbol tables where the parse has any. */
function notFound(name, scope) {
    let handed_f = false;
    for (; scope; scope = scope.outer) handed_f = handed_f || scope.object instanceof Handed;
    return `'{${name}}': no key '${name.key()}' stands above, in this file`
           + (handed_f ? ', nor in the symbol tables handed in' : '');
}

/* RETURN: ObjectNode, the entries up to 'terminator' ('}', or null for the
 *         end of the text) -- 'into' itself where it is given: the body then
 *         DESCRIBES FURTHER MEMBERS of an object that stands (intend/61
 *         o-10, ruled 2026-12-19). 'outer' are the objects around it, a
 *         chain { object, outer } innermost first, null outside: where a name
 *         of '$"..."' or '!{ ... }' is looked up. 'path' names the body from
 *         the document; 'owner', { object, path }, the object whose sections
 *         stand here -- the body's own where null; 'section' the section the
 *         body is of. A generator, run by 'driven'. */
function* parseBody(cursor, terminator, file, fault_list, outer, into = null, path = 0, owner = null, section = null,
                    form = null) {
    const result = into !== null ? into : new ObjectNode(cursor.position());
    //  A CHAIN, innermost first: a level costs one pair, not a copy.
    const scope  = { object: result, outer };
    if (owner === null) owner = { object: result, path };
    const level  = newLevel();
    while (true) {
        skipBlank(cursor);
        if (stepForeign(cursor, file, fault_list)) continue;
        if (cursor.at_end()) {
            if (terminator !== null)
                fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, cursor.position(),
                                               `unterminated object: '${terminator}' missing`));
            return result;
        }
        const c = cursor.peek();
        if (c === terminator) { cursor.skip(1); return result; }
        if (c === '}') {
            fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, cursor.position(), "unmatched '}'"));
            cursor.skip(1);
        } else {
            const lineBefore = cursor.i_line;
            if (section === null) yield parseEntry(cursor, result, file, fault_list, scope, path, null, owner, level, form);
            else                  yield sectionEntry(cursor, section, file, fault_list, scope, path, owner, level, form);
            if (cursor.i_col === 0 && cursor.i_line > lineBefore) continue;   // it left its line already
            if (cursor.i_line >= cursor.line_n) continue;
            /* A '}' BEHIND A VALUE is no separator's business: it closes this
             * object, or the body says "unmatched '}'" itself.            */
            const found = restOfLineFree(cursor, '}');
            if (stepForeign(cursor, file, fault_list)) {
                if (restOfLineFree(cursor, '}') !== null) cursor.skip_entry('}');
            } else if (found !== null) {
                separatorFault(cursor, file, fault_list, 'a value', found);
                cursor.skip_entry('}');
            }
            if (!cursor.mute) cursor.foreign_line = -1;
        }
    }
}

/* RETURN: object, THE SECTIONS OF A LEVEL, none yet: the first of them and,
 *         by variant, every one: { place, path, base } (README H-71). */
function newLevel() { return { first: null, section_db: new Map() }; }

/* RETURN: undefined. Reads one entry of the section 'section' into its body
 *         and notes its key, to be checked against what the object states
 *         ('checkAdapted'). ITS FAULTS ARE SAID HERE, in every reading. In the
 *         first reading, a value of a section that applies is PICKED for its
 *         key where no deeper section picks one. */
function* sectionEntry(cursor, section, file, fault_list, scope, path, owner, level, form = null) {
    const begin = cursor.saved(), body = section.body;
    const cellF = form instanceof Cell;
    const key   = cellF ? form.key : peekedKey(cursor);
    const bareF = cellF ? !form.quoted_f : cursor.peek() !== '"';
    //  ONE MISTAKE, ONE FAULT: a key stated twice in the section, a path
    //  ('a.b') or 'given' -- refused as written -- is not checked too.
    if (key !== null && !cursor.mute && body.get(key) === null && !(bareF && (key.includes('.') || key === 'given')))
        cursor.pending.push([section.owner_path, key, peekedObjectF(cursor, form), cursor.position()]);
    const n = body.entry_list.length;
    yield parseEntry(cursor, body, file, fault_list, scope, path, section, owner, level, form);
    if (!section.record_f || body.entry_list.length <= n) return;
    const entry = body.entry_list[body.entry_list.length - 1];
    if (entry.node instanceof ObjectNode) return;
    const member_path = cursor.child(section.owner_path, `k${entry.key}`);
    const standing    = cursor.vary.pick_db.get(member_path);
    if (standing === undefined || standing.depth < section.depth)
        cursor.vary.pick_db.set(member_path, { place: begin, body_path: section.body_path,
                                               depth: section.depth, context: section.context,
                                               form: cellF ? form : null });
}

/* RETURN: string, the key that begins at the cursor; null, none does. The
 *         cursor stays. */
function peekedKey(cursor) {
    if (cursor.peek() === '@') return null;
    const place = cursor.saved(), key = parseKey(cursor, '', []);
    //  A key that a foreign character parts from no binder is none: the entry
    //  says that alone (H-83).
    const k      = gapEnd(cursor.text, cursor.i_col);
    const lost_f = key !== null && k !== blankEnd(cursor.text, cursor.i_col)
                   && cursor.text[k] !== ':' && cursor.text[k] !== '{';
    cursor.restore(place);
    return lost_f ? null : key;
}

/* RETURN: boolean, the entry at the cursor holds an object ('k { }',
 *         'k: { }', a table 'k [ ... ] { }', a row of one). The cursor stays.
 *         'form': as 'parseEntry' takes it. */
function peekedObjectF(cursor, form = null) {
    if (form instanceof Rows) return true;
    if (form instanceof Cell) return cursor.peek() === '{';
    const place = cursor.saved();
    parseKey(cursor, '', []);
    cursor.i_col = gapEnd(cursor.text, cursor.i_col);
    if (cursor.peek() === '[') parseHead(cursor, '', [], '');
    if (cursor.peek() === ':') { cursor.skip(1); cursor.i_col = gapEnd(cursor.text, cursor.i_col); }
    const object_f = cursor.peek() === '{';
    cursor.restore(place);
    return object_f;
}

/* RETURN: undefined. A VARIANT ADAPTS WHAT STANDS (ruled 2026-12-21, README
 *         H-73): every key a section states must be stated by its object
 *         generally, an object as an object and a value as a value; a fault
 *         each, else -- the same in every reading. */
function checkAdapted(cursor, file, fault_list) {
    const refused = new Set();          // paths below a key refused: no second fault there
    cursor.pending.sort((a, b) => a[3].line - b[3].line || a[3].column - b[3].column);
    for (const [path, key, object_f, position] of cursor.pending) {
        const member_path = cursor.child(path, `k${key}`);
        if (refused.has(path)) { if (object_f) refused.add(member_path); continue; }
        const kind = cursor.general_kind.get(member_path);
        if (object_f && kind !== true) refused.add(member_path);
        let message;
        if (kind === undefined)      message = `'${key}': the object states no '${key}'; a variant adapts what stands`;
        else if (kind && !object_f)  message = `'${key}' is an object; a variant adapts its members: '${key} { ... }'`;
        else if (!kind && object_f)  message = `'${key}' is a value, not an object; a variant replaces it as a value`;
        else continue;
        fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, position, message));
    }
}

/* RETURN: null, what follows a value on its line is a ',', the line's end, a
 *         comment, or 'closer'; else what stands there (one code point). A
 *         BLANK NEVER SEPARATES (intend/61 o-10, ruled 2026-12-19). */
function restOfLineFree(cursor, closer) {
    const text = cursor.text;
    const k    = blankEnd(text, cursor.i_col);
    if (k >= text.length || text[k] === '#' || text[k] === ',' || text.startsWith('//', k)) return null;
    if (closer !== null && text[k] === closer) return null;
    return String.fromCodePoint(text.codePointAt(k));
}

/* RETURN: undefined. "after <what> stands ',' or the line's end, not ..."
 *         recorded where the stray text begins. */
function separatorFault(cursor, file, fault_list, what, found) {
    const at = cursor.position();
    fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file,
        new Position(at.line, at.column + blankEnd(cursor.text, cursor.i_col) - cursor.i_col),
        `after ${what} stands ',' or the line's end, not ${whatItIs(found)}`));
}

/* RETURN: boolean, nothing but blanks, a comment, or a ',', '}' or ']'
 *         follows 'i' on the line: a binder stands without its value. */
function valueMissing(text, i) {
    const k = blankEnd(text, i);
    return k >= text.length || '#,}]'.includes(text[k]) || text.startsWith('//', k);
}

/* RETURN: ObjectNode, the object the member 'name' of 'object_node' holds --
 *         made, and empty, where none stands yet; null, the member stands
 *         and holds no object: the path 'key' cannot describe a member of
 *         it (fault recorded). */
function memberObject(object_node, name, quoted_f, key, key_position, file, fault_list) {
    if (name === 'given' && !quoted_f) {
        if (object_node.given === null) object_node.given = new ObjectNode(key_position);
        return object_node.given;
    }
    const standing = object_node.get(name);
    if (standing === null) {
        const result = new ObjectNode(key_position);
        object_node.entry_list.push(new Entry(name, key_position, result));
        return result;
    }
    if (standing.node instanceof ObjectNode) return standing.node;
    fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, key_position,
                                   `'${name}' holds ${kindText(standing.node)}; '${key}' cannot describe a member of it`));
    return null;
}

/* RETURN: undefined. Parses one 'key: value' pair -- or a variant section, or
 *         the declaration 'variants [ ... ]' -- into 'object_node', whose path
 *         is 'path'; faults recover at the next line. 'section': the one the
 *         entry stands in directly; 'owner', { object, path }: whose sections
 *         stand here; 'level': the sections of this level. */
function* parseEntry(cursor, object_node, file, fault_list, scope, path = 0, section = null,
                     owner = { object: object_node, path }, level = newLevel(), form = null) {
    //  'form': a Cell, the entry is a cell of a folded table and begins with
    //  its value; a Rows, it is a row of one; null, any other.
    const cell = form instanceof Cell ? form : null;
    const rows = form instanceof Rows ? form : null;
    if (cursor.peek() === '@' && cell === null) {
        if (rows !== null) { refusedSection(cursor, rows, file, fault_list); return; }
        yield parseSection(cursor, owner, path, level, file, fault_list, scope);
        return;
    }
    const begin        = cursor.saved(), entry_scope = scope, entry_path = path;
    const key_position = cursor.position();
    const quoted_f     = cell !== null ? cell.quoted_f : cursor.peek() === '"';
    const keyCol       = cursor.i_col;
    const key          = cell !== null ? cell.key : parseKey(cursor, file, fault_list);
    if (key === null) { cursor.skip_entry('}'); return; }

    if (!quoted_f && key === 'include') {
        //  'include' BARE IS REFUSED, IN QUOTES IT IS A KEY (2026-12-20).
        fault_list.push(new ParseFault(E_ParseFault.REFUSED, file, key_position,
            "'include' is not supported: a specification refers to nothing outside its file; a key of that name carries quotes: \"include\""));
        cursor.skip_entry('}');
        return;
    }

    //  Blanks only: a comment between a key and its binder leaves the key
    //  without one.
    //  A cell stands where its value begins; no binder is looked for.
    if (cell === null) cursor.i_col = blankEnd(cursor.text, cursor.i_col);
    //  A FOREIGN CHARACTER IS NAMED AND STEPPED OVER: where the binder stands
    //  behind it, the entry is read on (README H-83).
    if (cell === null && stepForeign(cursor, file, fault_list) && cursor.peek() !== ':' && cursor.peek() !== '{'
        && !(cursor.peek() === '[' && (quoted_f || key !== 'given'))) {
        cursor.skip_entry('}');
        return;
    }
    if (!quoted_f && key === 'variants') {
        declaration(cursor, key_position, path === 0 && section === null && !cursor.section_stack.length
                                          && !cursor.discard, file, fault_list);
        return;
    }
    //  A FOLDED TABLE (README H-85): the columns stand behind the key.
    let head = null;
    if (rows !== null) {
        if (cursor.peek() !== ':') {
            fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, cursor.position(),
                `a row of a table is written '${quoted_f ? `"${key}"` : key}: [ ... ]'`));
            skipBlock(cursor);
            return;
        }
    } else if (cell === null && cursor.peek() === '[' && (quoted_f || key !== 'given')) {
        head = parseHead(cursor, file, fault_list, key);
        if (head === null) { cursor.skip_entry('}'); return; }
    }
    const c = cursor.peek();
    if (cell !== null) {
        // the head bound it
    } else if (c === ':') {
        cursor.skip(1);
        const foreign_f = stepForeign(cursor, file, fault_list);
        if (valueMissing(cursor.text, cursor.i_col)) {
            //  A BINDER WITH NO VALUE (intend/61 o-10): nothing is written 'null'.
            if (!foreign_f) fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, cursor.position(),
                                           "a value is missing after ':'; nothing is written 'null'"));
            const k = blankEnd(cursor.text, cursor.i_col);
            if (k < cursor.text.length && ',}]'.includes(cursor.text[k])) cursor.i_col = k;
            else cursor.skip_entry('}');
            return;
        }
        skipSpace(cursor);
    } else if (c === '{') {
        // a brace binds without a sign
    } else if (c === '+' && cursor.peek(1) === '=') {
        fault_list.push(new ParseFault(E_ParseFault.REFUSED, file, cursor.position(), "'+=' does not exist here"));
        cursor.skip_entry('}');
        return;
    } else if (c === '=') {
        //  ONLY ':' BINDS (intend/61 o-10, ruled 2026-12-19).
        fault_list.push(new ParseFault(E_ParseFault.REFUSED, file, cursor.position(),
                                       "'=' does not exist here: a key is bound with ':'"));
        cursor.skip_entry('}');
        return;
    } else if (c && c !== '\n' && KEY_STOP.includes(c) && !',}]#'.includes(c)) {
        const written = cursor.text.slice(keyCol).split(/[:{=]/)[0].replace(/^[ \t]+|[ \t]+$/g, '');
        fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, cursor.position(),
                                       `'${c}' cannot stand in a bare key: a key with it carries quotes: "${written}"`));
        cursor.skip_entry('}');
        return;
    } else {
        fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, cursor.position(),
                                       `expected ':' or '{' after key '${key}'`));
        cursor.skip_entry('}');
        return;
    }

    if (rows !== null && cursor.peek() !== '[') {
        fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, cursor.position(),
                                       "a row of a table is written '[ ... ]', a cell per column"));
        skipBlock(cursor);
        return;
    }

    //  A DOT IN A BARE KEY IS A PATH, as in HOCON (intend/61 o-10): a key in
    //  quotes is one key, dots and all.
    const name_list = quoted_f || !key.includes('.') ? [key] : key.split('.');
    if (!name_list.every(part => part.length > 0)) {
        fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, key_position,
                                       `'${key}' is no path: a name is missing beside a dot`));
        cursor.skip_entry('}');
        return;
    }
    if (section !== null && (name_list.length > 1 || (key === 'given' && !quoted_f))) {
        //  A SECTION ADAPTS ITS OBJECT MEMBER BY MEMBER, an object in it the
        //  members of the object of that name: written as the object is.
        fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, key_position,
            name_list.length === 1 ? "'given' stands in no variant section"
            : `a variant section states keys as its object does, not '${key}': `
              + `'${name_list.slice(0, -1).join(' { ')} { ${name_list[name_list.length - 1]}: ... }'`
              + ' }'.repeat(name_list.length - 2)));
        cursor.skip_entry('}');
        return;
    }

    const general_f = section === null && !cursor.mute;
    const apply_f   = cursor.vary !== null && cursor.vary.apply_f && !cursor.discard && section === null;
    const last      = name_list.length - 1;
    let   member_path;
    for (let k = 0; ; k += 1) {
        const given_f = name_list[k] === 'given' && !quoted_f;
        member_path = cursor.child(path, given_f ? 'g' : `k${name_list[k]}`);
        if (!given_f) {
            if (general_f && k < last) cursor.general_kind.set(member_path, true);
            if (apply_f && cursor.vary.pick_db.has(member_path)) {
                yield overridden(cursor, begin, entry_scope, entry_path, object_node, path, member_path,
                                 file, fault_list, scope, name_list.slice(0, k + 1), form);
                return;
            }
        }
        if (k === last) break;
        object_node = memberObject(object_node, name_list[k], quoted_f, key, key_position, file, fault_list);
        if (object_node === null) { cursor.skip_entry('}'); return; }
        scope = { object: object_node, outer: scope };
        path  = member_path;
    }
    const name = name_list[last];

    if (name === 'given' && !quoted_f) {
        // THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates and
        // expressions below, part of no result.
        if (cursor.peek() !== '{') {
            yield parseValue(cursor, file, fault_list, false, scope, 0);
            fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, key_position,
                "'given' holds the keys that templates and expressions name; it is written 'given { ... }'"));
            return;
        }
        if (object_node.given === null) object_node.given = new ObjectNode(key_position);
        cursor.skip(1);
        yield parseBody(cursor, '}', file, fault_list, scope, object_node.given, member_path);
        return;
    }

    if (section !== null) {
        scope = { object: new SelfValue(name, generalValue(cursor, name, owner, scope)), outer: scope };
        cursor.self_value = null;
    }
    const standing = object_node.get(name);
    //  AN OBJECT, HOWEVER IT IS WRITTEN: '{ }', a table of named rows, a row.
    const object_f = cursor.peek() === '{' || rows !== null;
    /* RETURN: generator, the reading of the object that begins at the cursor,
     *         by the form it is written in. */
    const body = (into, body_path, body_owner = null, body_section = null) => {
        cursor.skip(1);
        if (rows !== null) return parseRow(cursor, rows, file, fault_list, scope, into, body_path, body_owner, body_section);
        return parseBody(cursor, '}', file, fault_list, scope, into, body_path, body_owner, body_section, head);
    };
    if (rows !== null && !cursor.discard) {
        const row_key = `${path}/${name}`;
        if (rows.row_set.has(row_key)) {
            //  ONE MISTAKE, ONE FAULT: a row stated twice is refused whole.
            fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, key_position,
                                           `duplicate key '${key}'; the first stands, this one is refused`));
            skipBlock(cursor);
            return;
        }
        rows.row_set.add(row_key);
    }
    if (section !== null && object_f) {
        //  AN OBJECT IN A SECTION ADAPTS THE MEMBERS of the general object of
        //  its name (ruled 2026-12-21): read as a section of that object.
        const into  = standing !== null && standing.node instanceof ObjectNode ? standing.node : new ObjectNode(key_position);
        const inner = { ...section, owner_path: cursor.child(section.owner_path, `k${name}`), body: into, body_path: member_path };
        yield body(into, member_path, { object: null, path: inner.owner_path }, inner);
        if (standing === null) object_node.entry_list.push(new Entry(name, key_position, into));
        else if (standing.node !== into)
            fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, key_position,
                                           `duplicate key '${key}'; the first stands, this one is refused`));
        return;
    }
    if (general_f)
        cursor.general_kind.set(member_path, object_f
                                             || (standing !== null && standing.node instanceof ObjectNode));
    if (object_f && standing !== null && standing.node instanceof ObjectNode) {
        //  FURTHER MEMBERS OF AN OBJECT THAT STANDS: described, not merged.
        yield body(standing.node, member_path);
        return;
    }

    let node;
    if (head !== null && !object_f) node = yield parseRowList(cursor, head, file, fault_list, scope, member_path);
    else if (head !== null || rows !== null) node = yield body(null, member_path);
    else node = yield parseValue(cursor, file, fault_list, cell !== null, scope, member_path);
    if (node === null) return;          // the value parser has recovered already
    if (general_f) cursor.general_kind.set(member_path, node instanceof ObjectNode);
    if (standing !== null) {
        fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, key_position,
                                       `duplicate key '${key}'; the first stands, this one is refused`));
        return;
    }
    object_node.entry_list.push(new Entry(name, key_position, node));
}

/* RETURN: node | null, the value that '{name}' names in the section's entry
 *         for 'name' (ruled 2026-12-21): what the object states generally
 *         ABOVE the section (H-23) -- or, where the entry is read in the
 *         general key's place, the value standing there; null, none. */
function generalValue(cursor, name, owner, scope) {
    const held = cursor.self_value;
    if (held !== null && held.key === name) return held.node;
    let stated = owner.object;
    if (stated === null) {
        //  An object in a section: its general object is the value the
        //  enclosing entry names, the innermost in scope.
        while (scope && !(scope.object instanceof SelfValue)) scope = scope.outer;
        if (scope && scope.object.node instanceof ObjectNode) stated = scope.object.node;
    }
    const entry = stated !== null ? stated.get(name) : null;
    return entry !== null ? entry.node : null;
}

/* RETURN: undefined. The entry beginning at 'begin' states a member of the
 *         object at 'path' that a section applying overrides: the statement is
 *         read into nothing -- its faults remain faults -- and, where the
 *         member is stated the first time, THE ENTRY OF THE DEEPEST SECTION
 *         THAT APPLIES IS READ HERE, with the scope of this place: every
 *         relation below sees the variant's value (README H-73). Its faults
 *         were said where the section stands; here it is read without a word,
 *         '{name}' standing for the general value. */
function* overridden(cursor, begin, entry_scope, entry_path, object_node, path, member_path, file, fault_list,
                     scope, name_list, form = null) {
    const vary = cursor.vary;
    cursor.restore(begin);
    cursor.discard += 1;
    let held = new ObjectNode(cursor.position());
    yield parseEntry(cursor, held, file, fault_list, entry_scope, entry_path, null, undefined, undefined, form);
    cursor.discard -= 1;
    if (vary.applied.has(member_path)) return;
    vary.applied.add(member_path);
    //  THE GENERAL VALUE: the statement just read into nothing holds it,
    //  perhaps down a path.
    for (const further of name_list) {
        const entry = held instanceof ObjectNode ? held.get(further) : null;
        held = entry !== null ? entry.node : null;
        if (held === null) break;
    }
    const pick  = vary.pick_db.get(member_path);
    const after = cursor.saved(), stack = cursor.section_stack;
    cursor.restore(pick.place);
    cursor.section_stack = [...pick.context];
    cursor.self_value    = new SelfValue(name_list[name_list.length - 1], held);
    cursor.mute         += 1;
    yield parseEntry(cursor, object_node, file, [], scope, pick.body_path,
                     { owner_path: path, body: null, body_path: pick.body_path, depth: pick.depth,
                       context: pick.context, record_f: false },
                     { object: object_node, path }, undefined, pick.form);
    cursor.mute         -= 1;
    cursor.self_value    = null;
    cursor.section_stack = stack;
    cursor.restore(after);
}

/* ------------------------------------------------------------ folded tables */
/* THE ENTRY READ IS A CELL OF A FOLDED TABLE: its key stands in the table's
 * head, 'key', written in quotes or not. All else about it is an entry's
 * affair, a variant that adapts it included (README H-86). */
class Cell {
    constructor(key, quoted_f) { this.key = key; this.quoted_f = quoted_f; }
}

/* THE ENTRIES READ ARE THE ROWS OF A FOLDED TABLE: 'cell_list' holds a Cell
 * per column, null for a column whose name is a fault; 'fault_f', the head
 * holds one: no row is held to its count. 'list_f', the rows stand in a list,
 * without names. 'row_set', path and name of each row read. */
class Rows {
    constructor(cell_list, fault_f, list_f) {
        this.cell_list = cell_list; this.fault_f = fault_f; this.list_f = list_f; this.row_set = new Set();
    }
}

/* RETURN: Rows, the columns of the folded table 'key'; the cursor stands on
 *         the '{' or ':' that opens its rows. null, no table stands here
 *         (fault recorded). A column is a key, written as a key. A COLUMN
 *         THAT IS NONE is a fault, and the rows are read all the same: one
 *         mistake, one fault. */
function parseHead(cursor, file, fault_list, key) {
    const found_list = [];     // said only where rows follow: '[ 1, 2 ]' behind
    const cell_list  = [];     // a key is a list whose ':' was forgotten
    const column_list = [];    // [name, path] of every column that is one
    cursor.skip(1);
    while (true) {
        skipBlank(cursor);
        if (stepForeign(cursor, file, found_list)) continue;
        if (cursor.at_end()) {
            fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, cursor.position(),
                                           `unterminated columns of '${key}': ']' missing`));
            return null;
        }
        if (cursor.peek() === ']') { cursor.skip(1); break; }
        const position = cursor.position();
        const quoted_f = cursor.peek() === '"';
        const name     = parseKey(cursor, file, found_list);
        if (name === null) { cell_list.push(null); cursor.skip_entry(']'); continue; }
        let found = restOfLineFree(cursor, ']');
        if (stepForeign(cursor, file, found_list)) {
            found = restOfLineFree(cursor, ']');
            if (found !== null) cursor.skip_unquoted();
        } else if (found !== null) {
            cursor.i_col = blankEnd(cursor.text, cursor.i_col);
            found_list.push(new ParseFault(E_ParseFault.SYNTAX, file, cursor.position(),
                `after a column stands ',' or the line's end, not ${whatItIs(found)}`));
            cursor.skip_unquoted();
        }
        const name_path = quoted_f ? [name] : name.split('.');
        const message   = columnRefused(name, name_path, quoted_f, column_list);
        if (message !== null) found_list.push(new ParseFault(E_ParseFault.SYNTAX, file, position, message));
        cell_list.push(message === null ? new Cell(name, quoted_f) : null);
    }
    const text = cursor.text;
    let   k    = cursor.i_col = blankEnd(text, cursor.i_col);
    if (text[k] === ':')      k = blankEnd(text, k + 1);
    else if (text[k] === '[') k = text.length;
    if (text[k] !== '{' && text[k] !== '[') {
        fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, cursor.position(),
            `behind the columns of '${key}' stand its rows, '{' or ': ['; a list is written '${key}: [ ... ]'`));
        return null;
    }
    if (!cell_list.length) found_list.push(new ParseFault(E_ParseFault.SYNTAX, file, cursor.position(), 'a table has a column'));
    for (const fault of found_list) fault_list.push(fault);
    return new Rows(cell_list, found_list.length > 0, text[k] === '[');
}

/* RETURN: string, why the key 'name', the path 'name_path', is no column
 *         beside those of 'column_list'; null, it is one, and 'column_list'
 *         has taken it. */
function columnRefused(name, name_path, quoted_f, column_list) {
    if (!quoted_f && ['given', 'variants', 'include'].includes(name_path[0]))
        return `'${name}' is no column; a key of that name carries quotes: "${name}"`;
    if (!name_path.every(part => part.length > 0)) return `'${name}' is no path: a name is missing beside a dot`;
    const begins = (longer, shorter) => shorter.length <= longer.length && shorter.every((part, i) => part === longer[i]);
    if (column_list.some(([, path]) => path.length === name_path.length && begins(path, name_path)))
        return `column '${name}' stands twice`;
    //  THE FIRST COLUMN THAT LEADS THROUGH ITS PATH -- or, where none does,
    //  the one whose path is the shortest beginning of it.
    let other = column_list.find(([, path]) => begins(path, name_path));
    if (other === undefined)
        for (const column of column_list)
            if (begins(name_path, column[1]) && (other === undefined || column[1].length < other[1].length)) other = column;
    if (other !== undefined) return `column '${name}' and column '${other[0]}' state the same member`;
    column_list.push([name, name_path]);
    return null;
}

/* RETURN: ListNode, the rows of a folded table up to ']', an object each. A
 *         generator, run by 'driven'. */
function* parseRowList(cursor, rows, file, fault_list, scope, path) {
    const position = cursor.position();
    const row_list = [];
    cursor.skip(1);
    while (true) {
        skipBlank(cursor);
        if (stepForeign(cursor, file, fault_list)) continue;
        if (cursor.at_end() || cursor.peek() === '}') {
            fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, cursor.position(),
                "unterminated table: ']' missing" + (cursor.at_end() ? '' : " before '}'")));
            break;
        }
        if (cursor.peek() === ']') { cursor.skip(1); break; }
        if (cursor.peek() === '@') { refusedSection(cursor, rows, file, fault_list); continue; }
        if (cursor.peek() !== '[') {
            fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, cursor.position(),
                                           "a row of a table is written '[ ... ]', a cell per column"));
            skipBlock(cursor, ']');
            continue;
        }
        cursor.skip(1);
        const line = cursor.i_line;
        row_list.push(yield parseRow(cursor, rows, file, fault_list, scope, null, cursor.child(path, `i${row_list.length}`)));
        if (cursor.i_line >= cursor.line_n || (cursor.i_col === 0 && cursor.i_line > line)) continue;
        const found = restOfLineFree(cursor, ']');
        if (found !== null && !foreignF(found) && found !== '}') {
            cursor.i_col = blankEnd(cursor.text, cursor.i_col);
            fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, cursor.position(),
                `after a row stands ',' or the line's end, not ${whatItIs(found)}`));
            cursor.skip_unquoted();
        }
    }
    return new ListNode(row_list, position);
}

/* RETURN: ObjectNode, the cells up to ']' as the members the columns name --
 *         'into' itself, where it is given. A CELL IS READ BY 'parseEntry',
 *         its column as the key: only so does a variant reach it (README
 *         H-86). 'owner', 'section': as 'parseBody' takes them. A generator,
 *         run by 'driven'. */
function* parseRow(cursor, rows, file, fault_list, outer, into = null, path = 0, owner = null, section = null) {
    const result = into !== null ? into : new ObjectNode(cursor.position());
    const begin  = new Position(cursor.position().line, cursor.position().column - 1);
    const scope  = { object: result, outer };
    if (owner === null) owner = { object: result, path };
    const level     = newLevel();
    const cell_list = rows.cell_list;
    let   n         = 0;                // cells read
    let   fault_f   = rows.fault_f;     // the count is not held against the row
    let   line      = cursor.i_line;
    while (true) {
        skipBlank(cursor);
        if (stepForeign(cursor, file, fault_list)) continue;
        if (cursor.peek() === ']') { cursor.skip(1); break; }
        const lost_f = cursor.i_line > line && rowBegins(cursor, fault_f || n >= cell_list.length);
        if (cursor.at_end() || cursor.peek() === '}' || lost_f) {
            //  THE NEXT ROW, or what holds the table, begins: the ']' is
            //  missing -- said once, and never where a fault ate it.
            if (!(lost_f && fault_f && !rows.fault_f))
                fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, begin, "unterminated row: ']' missing"));
            if (lost_f) cursor.restore([cursor.i_line, 0]);
            fault_f = true;
            break;
        }
        const fault_n = fault_list.length;
        const before  = [cursor.i_line, cursor.i_col];
        line = cursor.i_line;
        const cell = n < cell_list.length ? cell_list[n] : null;
        if (cursor.peek() === '@') refusedSection(cursor, rows, file, fault_list);
        else if (cell === null) {
            if (n >= cell_list.length && !fault_f)
                fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, cursor.position(),
                    `the row has more cells than the table columns (${cell_list.length})`));
            yield parseValue(cursor, file, [], true, scope, 0);
        } else if (section === null) yield parseEntry(cursor, result, file, fault_list, scope, path, null, owner, level, cell);
        else yield sectionEntry(cursor, section, file, fault_list, scope, path, owner, level, cell);
        n += 1;
        if (cursor.i_line === before[0] && cursor.i_col === before[1]) cursor.skip(1);
        else if (fault_list.length === fault_n && cursor.i_line < cursor.line_n) {
            const found = restOfLineFree(cursor, ']');
            if (stepForeign(cursor, file, fault_list)) {
                const again = restOfLineFree(cursor, ']');
                if (again !== null && again !== '}') cursor.skip_unquoted();
            } else if (found !== null && found !== '}') {
                cursor.i_col = blankEnd(cursor.text, cursor.i_col);
                fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, cursor.position(),
                    `after a cell stands ',' or the line's end, not ${whatItIs(found)}`));
                cursor.skip_unquoted();
            }
        }
        if (fault_list.length > fault_n) fault_f = true;
    }
    if (n < cell_list.length && !fault_f)
        fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, begin,
            `the row lacks ${cell_list.slice(n).map(cell => `'${cell.key}'`).join(', ')}; `
            + "a cell that holds nothing is written 'null'"));
    return result;
}

/* RETURN: boolean, what begins at the cursor is the table's next row and no
 *         cell: 'key: [' -- or a bare '[' where 'bare_f' says that no cell is
 *         due: behind a fault, behind the last column. The cursor stays. */
function rowBegins(cursor, bare_f) {
    const c = cursor.peek();
    if (c === '[') return bare_f;
    if (!c || c === '\n' || ']}@$!~{'.includes(c)) return false;
    const place = cursor.saved();
    const key   = parseKey(cursor, '', []);
    const text  = cursor.text;
    const k     = blankEnd(text, cursor.i_col);
    cursor.restore(place);
    return key !== null && text[k] === ':' && text[blankEnd(text, k + 1)] === '[';
}

/* RETURN: undefined. A variant section stands inside the folded table of
 *         'rows': a fault that names the form that adapts it, and the section
 *         is stepped over (README H-86). */
function refusedSection(cursor, rows, file, fault_list) {
    const named = /^@[A-Z0-9_.]*/.exec(cursor.text.slice(cursor.i_col))[0];
    fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, cursor.position(),
        'a table holds rows only; a variant adapts '
        + (rows.list_f ? `the list of rows from outside, as a whole: '${named} { <table> [ ... ]: [ ... ] }'`
                       : `a cell from outside: '${named} { <table> { <row> { <column>: ... } } }'`)));
    skipBlock(cursor, '}]');
}

/* RETURN: undefined. Steps over what is left of a faulty entry as
 *         'Cursor.skip_entry' does -- and over the '{ }' and '[ ]' it opens,
 *         over as many lines as they take, texts and comments passed over. */
function skipBlock(cursor, closer_set = '}') {
    let depth = 0;
    while (!cursor.at_end()) {
        const text = cursor.text;
        let   k    = cursor.i_col;
        while (k < text.length) {
            const c = text[k];
            if (c === '"') {
                k += 1;
                while (k < text.length && text[k] !== '"') k += text[k] === '\\' ? 2 : 1;
            } else if (c === '#' || text.startsWith('//', k)) break;
            else if (c === '{' || c === '[') depth += 1;
            else if (c === '}' || c === ']') {
                if (depth === 0 && closer_set.includes(c)) { cursor.i_col = k; return; }
                depth -= 1;
            } else if (c === ',' && depth <= 0) { cursor.i_col = k; return; }
            k += 1;
        }
        cursor.skip_line();
        if (depth <= 0) return;
    }
}

/* RETURN: string, the variant named behind the '@' at the cursor, '' where
 *         none is; it is stepped over, and the blanks behind it. 'step' steps
 *         over a foreign character behind the '@'. */
function sectionWord(cursor, step) {
    cursor.skip(1);
    step();
    SECTION_PATH_RE.lastIndex = cursor.i_col;
    const match = SECTION_PATH_RE.exec(cursor.text);
    const word  = match === null ? '' : match[0];
    cursor.i_col = blankEnd(cursor.text, cursor.i_col + word.length);
    return word;
}

/* RETURN: string, what is wrong with a section for the variant 'word' at this
 *         place; null, nothing. */
function sectionFault(cursor, word, level) {
    if (!word) return "'@' alone names no variant: a section is '@<NAMESPACE>.<VARIANT> { ... }'";
    const declared = [...cursor.declared], namespace = namespaceOf(word);
    if (namespace === word) {
        const full_list = declared.filter(v => v.endsWith(`.${word}`)).map(v => `'@${v}'`);
        return `'@${word}' names no variant: a section names a variant with its namespace, `
               + (full_list.length ? full_list.join(' or ') : `'@<NAMESPACE>.${word}'`);
    }
    if (!cursor.declared.has(word)) {
        const member_list = declared.filter(v => v.includes('.') && namespaceOf(v) === namespace).map(v => `@${v}`);
        return `'@${word}' is not declared`
               + (member_list.length ? `; '${namespace}' has ${member_list.join(', ')}`
                                     : `: 'variants [ ... ]' above declares no namespace '${namespace}'`);
    }
    if (level.first !== null && namespaceOf(level.first) !== namespace)
        return `'@${word}' stands beside '@${level.first}': the sections of one level select within one namespace`;
    if (level.section_db.has(word)) return `'@${word}' stands twice at this level`;
    for (const [outer] of [...cursor.section_stack].reverse()) {
        if (outer.split('.')[0] !== word.split('.')[0]) continue;
        return word.startsWith(`${outer}.`) ? null : `'@${word}' inside '@${outer}' can never apply`;
    }
    return null;
}

/* RETURN: undefined. Reads the variant section '@NAMESPACE.NAME { ... }' at the
 *         cursor, at the level 'level' of the body 'path'; its entries belong
 *         to 'owner'. It applies where its variant is handed in and every
 *         section around it applies; every section is read for its faults in
 *         every reading (README H-70 .. H-74). */
function* parseSection(cursor, owner, path, level, file, fault_list, scope) {
    const position = cursor.position();
    const say      = (at, message) => fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, at, message));
    let   foreign_f = false;
    const step     = () => { if (stepForeign(cursor, file, fault_list)) foreign_f = true; };
    const word     = sectionWord(cursor, step);
    step();
    //  A VARIANT RELATION (ruled 2026-12-21): '@OS.MACOS : @OS.BSD { ... }' --
    //  here MACOS reads as BSD does, and as its own entries say.
    let base = null, base_position = null;
    if (cursor.peek() === ':') {
        cursor.skip(1);
        cursor.i_col  = blankEnd(cursor.text, cursor.i_col);
        step();
        base_position = cursor.position();
        base          = cursor.peek() === '@' ? sectionWord(cursor, () => {}) : '';
        step();
    }
    if (cursor.peek() !== '{') {
        if (!foreign_f) say(cursor.position(), `a variant section is written '@${word || '<NAMESPACE>.<VARIANT>'} { ... }'`);
        cursor.skip_entry('}');
        return;
    }
    cursor.skip(1);
    const place = cursor.saved(), fault = sectionFault(cursor, word, level);
    if (fault !== null) say(position, fault);
    else if (base !== null) {
        const wrong = base === '' ? `'@${word} :' relates to a section: '@${word} : @<NAMESPACE>.<VARIANT> { ... }'`
            : namespaceOf(base) !== namespaceOf(word)
            ? `'@${base}' lies in another namespace than '@${word}': a variant relates to one of its own namespace`
            : !level.section_db.has(base)
            ? `'@${word} : @${base}': no section '@${base}' stands above at this level; a variant relates to one stated before it`
            : null;
        if (wrong !== null) { say(base_position, wrong); base = null; }
    }
    const body_path = cursor.child(path, `@${word}`), vary = cursor.vary;
    if (fault === null) {
        if (level.first === null) level.first = word;
        level.section_db.set(word, { place, path: body_path, base });
        if (cursor.seen !== null) cursor.seen.add(word);
    }
    const applies = fault === null && vary !== null && !cursor.discard && vary.name_set.has(word)
                    && cursor.section_stack.every(([, f]) => f);
    if (applies && cursor.triggered !== null) cursor.triggered.add(word);
    cursor.section_stack.push([word, applies]);
    const depth = cursor.section_stack.length, context = [...cursor.section_stack];
    if (applies && !vary.apply_f) {
        //  THE SECTIONS IT RELATES TO apply here as well, beneath it: read again
        //  in silence, picking, each a step shallower than the one that names it.
        const after = cursor.saved();
        for (let k = 1; base !== null; k += 1) {
            const further = level.section_db.get(base);
            cursor.restore(further.place);
            cursor.mute += 1;
            yield parseBody(cursor, '}', file, [], scope, new ObjectNode(position), further.path, owner,
                            { owner_path: owner.path, body: new ObjectNode(position), body_path: further.path,
                              depth: depth - k / 1000, context, record_f: true });
            cursor.mute -= 1;
            base = further.base;
        }
        cursor.restore(after);
    }
    const body = new ObjectNode(position);
    yield parseBody(cursor, '}', file, fault_list, scope, body, body_path, owner,
                    { owner_path: owner.path, body, body_path, depth, context, record_f: applies && !vary.apply_f });
    cursor.section_stack.pop();
}

/* RETURN: undefined. Reads 'variants [ ... ]' at the cursor (behind the key) --
 *         a tree of names, '@' before each namespace -- into 'cursor.declared'
 *         where it is the text's one declaration at its outermost level
 *         ('top_f'); read for its faults alone, else (README H-70). */
function declaration(cursor, key_position, top_f, file, fault_list) {
    const say = (at, message) => fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, at, message));
    if (cursor.peek() === ':') {
        cursor.skip(1);
        cursor.i_col = blankEnd(cursor.text, cursor.i_col);
        stepForeign(cursor, file, fault_list);
    }
    if (cursor.peek() !== '[') {
        say(key_position, "'variants' declares the variants of a text: 'variants [ @OS [ WINDOWS, LINUX ] ]'");
        cursor.skip_entry('}');
        return;
    }
    if (!top_f)                 say(key_position, "'variants' is declared at the outermost level of a text");
    else if (cursor.declared_f) say(key_position, "'variants' is declared once in a text");
    const keep_f = top_f && !cursor.declared_f;
    if (keep_f) cursor.declared_f = true;
    cursor.skip(1);
    //  THE LISTS OPEN, innermost last: the path they declare members of ('' the
    //  outermost, null one that follows no name).
    const stack = [''];
    let   last  = null, bare_namespace = null;
    while (true) {
        skipBlank(cursor);
        if (stepForeign(cursor, file, fault_list)) continue;
        if (cursor.at_end()) { say(cursor.position(), "unterminated declaration: ']' missing"); return; }
        const c = cursor.peek(), position = cursor.position();
        if (c !== '[' && bare_namespace !== null) {
            const [name, at] = bare_namespace;
            say(at, `'@${name}' declares no variant: '@${name} [ <NAME>, ... ]'`);
            bare_namespace = null;
        }
        if (c === ']') {
            cursor.skip(1); stack.pop(); last = null;
            if (!stack.length) return;
            continue;
        }
        if (c === '[') {
            cursor.skip(1);
            if (last === null) say(position, "'[' follows a name: '<NAME> [ ... ]'");
            stack.push(last === FAULTY ? null : last);
            last = null; bare_namespace = null;
            continue;
        }
        const prefix = stack[stack.length - 1], at_f = c === '@';
        if (at_f) { cursor.skip(1); stepForeign(cursor, file, fault_list); }
        VARIANT_NAME_RE.lastIndex = cursor.i_col;
        const match = VARIANT_NAME_RE.exec(cursor.text);
        last = null;
        if (match === null) {
            say(position, `${whatItIs(cursor.peek().trim())} cannot stand in 'variants [ ... ]'`);
            cursor.skip(cursor.peek().length || 1);
            continue;
        }
        const word = match[0];
        cursor.skip(word.length);
        if (prefix === null) last = FAULTY;             // inside a list already refused
        else if (!VARIANT_WRITTEN_RE.test(word)) {
            say(position, `'${word}': a variant is written in capitals, digits and '_'`);
            last = FAULTY;
        } else if (prefix === '' && !at_f) {
            say(position, `'${word}': a namespace is written '@${word}'`);
            last = FAULTY;
        } else if (prefix !== '' && at_f) {
            say(position, `'@${word}': a member is written without '@'`);
            last = FAULTY;
        } else {
            last = prefix === '' ? word : `${prefix}.${word}`;
            if (keep_f && cursor.own_declared.has(last)) say(position, `'@${last}' is declared twice`);
            else if (keep_f) {
                //  A NAME A TABLE HANDED IN DECLARES TOO is the same name: the
                //  declarations meet, they do not collide.
                cursor.own_declared.add(last);
                cursor.declared.add(last);
            }
            if (prefix === '') bare_namespace = [word, position];
        }
        const k = blankEnd(cursor.text, cursor.i_col);
        if (k < cursor.text.length && !',[]#'.includes(cursor.text[k]) && !foreignF(cursor.text[k]) && !cursor.text.startsWith('//', k)) {
            const rest = String.fromCodePoint(cursor.text.codePointAt(k));
            say(position, `after a name stands ',', '[', ']' or the line's end, not ${whatItIs(rest)}`);
            cursor.i_col = k;
            cursor.skip_unquoted();
        }
    }
}

/* RETURN: string, the key; null, no key stands here (fault recorded). */
function parseKey(cursor, file, fault_list) {
    if (cursor.peek() === '"') {
        const begin = cursor.position();
        if (cursor.text.startsWith(TRIPLE_QUOTE, cursor.i_col)) {
            fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, begin,
                "a text of several lines is no key: a key stands in one pair of double quotes"));
            return null;
        }
        const key = parseQuoted(cursor, file, fault_list);
        if (key === '') {
            fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, begin, 'a key is not empty'));
            return null;
        }
        return key;
    }
    const text = bareKey(cursor.text, cursor.i_col);
    if (!text || allIn(text, OPERATOR_SET) || text === '$') {
        fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, cursor.position(),
                                       `expected a key, found ${whatItIs(text || cursor.peek().trim())}`));
        return null;
    }
    cursor.skip(text.length);
    return text;
}

/* RETURN: ScalarNode | ListNode | ObjectNode, the value here; null, nothing
 *         usable stands here (fault recorded). 'in_list_f' says an empty
 *         value is a fault rather than null. */
function* parseValue(cursor, file, fault_list, in_list_f, scope, path) {
    skipSpace(cursor);
    const position = cursor.position();
    const c = cursor.peek();
    if (c === '{') { cursor.skip(1); return yield parseBody(cursor, '}', file, fault_list, scope, null, path); }
    if (c === '[') { cursor.skip(1); return yield parseList(cursor, position, file, fault_list, scope, path); }
    if (c === '~' && cursor.peek(1) === '[') return yield parseJoined(cursor, position, file, fault_list, scope, path);
    if (c === '$' && cursor.peek(1) === '"') return parseTemplate(cursor, position, file, fault_list, scope);
    if (c === '!' && cursor.peek(1) === '{') return parseDerived(cursor, position, file, fault_list, scope);
    if (c === '!' && cursor.peek(1) === '"') {
        //  '!"..."', the expression's former spelling: refused, naming the one
        //  it has now (ruled 2026-12-21).
        let k = cursor.i_col + 2;
        while (k < cursor.text.length && cursor.text[k] !== '"') {
            if (cursor.text[k] === '{') {
                const close = referenceEnd(cursor.text, k);
                if (close === -1) { k = cursor.text.length; break; }
                k = close;
            }
            ++k;
        }
        fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, position,
                                       "an expression is written '!{ ... }', not '!\"...\"'"));
        cursor.i_col = k < cursor.text.length ? k + 1 : cursor.text.length;
        return null;
    }
    if (c === '"' && cursor.peek(1) === '"' && cursor.peek(2) === '"') {
        const value = parseTripleQuoted(cursor, file, fault_list);
        return value === null ? null : new ScalarNode(value, position, 'str');
    }
    if (c === '"') {
        const value = parseQuoted(cursor, file, fault_list);
        return value === null ? null : new ScalarNode(value, position, 'str');
    }
    if (c === '$' && cursor.peek(1) === '{') {
        fault_list.push(new ParseFault(E_ParseFault.REFUSED, file, position,
            "substitutions '${...}' do not exist here: a specification refers to nothing outside its file"));
        cursor.skip_entry('}]');
        return null;
    }
    return parseBare(cursor, position, file, fault_list, in_list_f);
}

/* RETURN: ListNode, the items up to ']' (a fault where it is missing). */
function* parseList(cursor, position, file, fault_list, scope, path) {
    const item_list = [];
    while (true) {
        skipBlank(cursor);
        if (stepForeign(cursor, file, fault_list)) continue;
        if (cursor.at_end()) {
            fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, cursor.position(),
                                           "unterminated list: ']' missing"));
            break;
        }
        const c = cursor.peek();
        if (c === ']') { cursor.skip(1); break; }
        if (c === ',') { cursor.skip(1); continue; }
        if (c === '}') {
            //  A BRACE CLOSES THE OBJECT AROUND THE LIST: the ']' was forgotten.
            fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, cursor.position(),
                                           "unterminated list: ']' missing before '}'"));
            break;
        }
        const beforeLine = cursor.i_line, beforeCol = cursor.i_col;
        const item = yield parseValue(cursor, file, fault_list, true, scope, cursor.child(path, `i${item_list.length}`));
        if (item !== null) item_list.push(item);
        //  NO VALUE READ AND NOTHING CONSUMED: step over the refused character.
        if (item === null && cursor.i_line === beforeLine && cursor.i_col === beforeCol) {
            cursor.skip(cursor.peek().length);
        } else if (item !== null && cursor.i_line < cursor.line_n) {
            const found = restOfLineFree(cursor, ']');
            if (stepForeign(cursor, file, fault_list)) {
                if (![null, '}'].includes(restOfLineFree(cursor, ']'))) cursor.skip_unquoted();
            } else if (found !== null && found !== '}') {
                separatorFault(cursor, file, fault_list, 'an item', found);
                //  THE JUNK IS ONE FAULT: stepped over to the next ',', closer
                //  or line end (python hwucon, 2026-12-20).
                cursor.i_col = blankEnd(cursor.text, cursor.i_col);
                cursor.skip_unquoted();
            }
        }
    }
    return new ListNode(item_list, position);
}

/* RETURN: ListNode, the LIST RELATION '~[ ... ]' (ruled 2026-12-21): the items
 *         in the order written, every '{name}' replaced by the items of the
 *         LIST the key 'name' holds above this place; null, faulty (faults
 *         recorded). It joins, and nothing else. */
function* parseJoined(cursor, position, file, fault_list, scope, path) {
    const say = (at, message) => fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, at, message));
    cursor.skip(2);
    const item_list = [];
    let   faulty_f  = false;
    while (true) {
        skipBlank(cursor);
        if (stepForeign(cursor, file, fault_list)) { faulty_f = true; continue; }
        if (cursor.at_end()) { say(cursor.position(), "unterminated list: ']' missing"); return null; }
        const c = cursor.peek();
        if (c === ']') { cursor.skip(1); break; }
        if (c === ',') { cursor.skip(1); continue; }
        if (c === '}') { say(cursor.position(), "unterminated list: ']' missing before '}'"); return null; }
        const beforeLine = cursor.i_line, beforeCol = cursor.i_col;
        if (c === '{') {
            const at = cursor.position();
            const [name, next] = nameAt(cursor.text, cursor.i_col, file, i => columnAt(cursor, i), fault_list);
            const node = name === null ? null : lookup(name, scope);
            cursor.i_col = next;
            if (node instanceof ListNode) item_list.push(...node.item_list);
            else {
                faulty_f = true;
                if (name !== null)
                    say(at, node === null ? notFound(name, scope)
                                          : `'{${name}}' holds ${kindText(node)}; a list relation joins lists only`);
            }
        } else {
            const item = yield parseValue(cursor, file, fault_list, true, scope, cursor.child(path, `i${item_list.length}`));
            if (item === null) {
                faulty_f = true;
                if (cursor.i_line === beforeLine && cursor.i_col === beforeCol) cursor.skip(cursor.peek().length);
                continue;
            }
            item_list.push(item);
        }
        if (cursor.i_line >= cursor.line_n) continue;
        const found = restOfLineFree(cursor, ']');
        if (stepForeign(cursor, file, fault_list)) {
            faulty_f = true;
            if (![null, '}'].includes(restOfLineFree(cursor, ']'))) cursor.skip_unquoted();
        } else if (found !== null && found !== '}') {
            separatorFault(cursor, file, fault_list, 'an item', found);
            faulty_f     = true;
            cursor.i_col = blankEnd(cursor.text, cursor.i_col);
            cursor.skip_unquoted();
        }
    }
    return faulty_f ? null : new ListNode(item_list, position);
}

/* RETURN: string, 'line' with every tab expanded to the next multiple of 8
 *         columns, as Python's 'str.expandtabs()' ('\n' and '\r' restart
 *         the count). */
function expandTabs(text) {
    let out = '', column = 0;
    for (const c of text) {
        if (c === '\t') { const n = 8 - (column % 8); out += ' '.repeat(n); column += n; }
        else if (c === '\n' || c === '\r') { out += c; column = 0; }
        else { out += c; column += 1; }
    }
    return out;
}

/* RETURN: string, 'doc' laid out as Python's 'inspect.cleandoc' lays out a
 *         docstring: tabs expanded, the indentation (in blanks) common to
 *         the lines after the first removed, the first line's leading blanks
 *         removed, empty lines at both ends dropped. */
function cleandoc(doc) {
    const lines = expandTabs(doc).split('\n');
    let margin = Infinity;
    for (const line of lines.slice(1)) {
        const content = line.replace(/^ +/, '').length;
        if (content) margin = Math.min(margin, line.length - content);
    }
    if (lines.length) lines[0] = lines[0].replace(/^ +/, '');
    if (margin < Infinity) for (let i = 1; i < lines.length; i += 1) lines[i] = lines[i].slice(margin);
    while (lines.length && !lines[lines.length - 1]) lines.pop();
    while (lines.length && !lines[0]) lines.shift();
    return lines.join('\n');
}

/* RETURN: string, the text between three double quotes and the next three,
 *         over as many lines as it takes, AS WRITTEN (no escape resolved),
 *         laid out by 'cleandoc'; null, no closing three quotes stand before
 *         the text's end (fault recorded at the opening). */
function parseTripleQuoted(cursor, file, fault_list) {
    const begin = cursor.position();
    cursor.skip(3);
    const piece_list = [];
    while (!cursor.at_end()) {
        const text = cursor.text;
        const end  = text.indexOf(TRIPLE_QUOTE, cursor.i_col);
        if (end >= 0) {
            piece_list.push(text.slice(cursor.i_col, end));
            cursor.i_col = end + 3;
            return cleandoc(piece_list.join('\n'));
        }
        piece_list.push(text.slice(cursor.i_col));
        cursor.skip_line();
    }
    fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, begin,
                                   `unterminated triple-quoted string: closing '"""' missing`));
    return null;
}

/* RETURN: string, the quoted string's content, escapes ('\n', '\t', '\"',
 *         '\\'; any other escaped character stands for itself) resolved;
 *         null, the string is unterminated at its line's end (fault
 *         recorded). */
function parseQuoted(cursor, file, fault_list, reference_f = false) {
    //  With 'reference_f' (a template) what stands between '{' and its '}' is
    //  taken AS WRITTEN: there a double quote opens a key and ends no string.
    const begin = cursor.position();
    const text  = cursor.text;
    let   i     = cursor.i_col + 1;          // past the opening quote

    QUOTED_PLAIN_RE.lastIndex = i;
    const match = QUOTED_PLAIN_RE.exec(text);
    if (match !== null && !(reference_f && match[1].includes('{'))) {
        cursor.i_col = QUOTED_PLAIN_RE.lastIndex;
        return match[1];
    }
    const piece_list = [];
    let   faulty_f   = false;
    while (true) {
        if (i >= text.length) {
            fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, begin, 'unterminated string'));
            cursor.i_col = i;
            return null;
        }
        const c = text[i];
        if (c === '"') { cursor.i_col = i + 1; return faulty_f ? null : piece_list.join(''); }
        if (c === '\\' && i + 1 < text.length) {
            const escaped = String.fromCodePoint(text.codePointAt(i + 1));
            if (Object.prototype.hasOwnProperty.call(ESCAPE_DB, escaped)) {
                piece_list.push(ESCAPE_DB[escaped]);
            } else {
                //  NO ESCAPE: '\q', '\u00e9', 'C:\data' (intend/61 #1).
                fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, columnAt(cursor, i),
                    `'\\${escaped}' is no escape; a backslash is written '\\\\'`));
                faulty_f = true;
            }
            i += 1 + escaped.length;
        } else if (c === '\\') {
            i += 1;                          // at the line's end: unterminated
        } else if (c === '{' && reference_f && !text.startsWith('{{', i)) {
            const end = referenceEnd(text, i);
            if (end === -1) {
                fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, columnAt(cursor, i),
                                               "'{' opens no name: '}' missing; a brace is written '{{'"));
                cursor.i_col = text.length;
                return null;
            }
            piece_list.push(text.slice(i, end + 1));
            i = end + 1;
        } else if (c === '{' && reference_f) {
            piece_list.push('{{');
            i += 2;
        } else {
            piece_list.push(c);
            i += 1;
        }
    }
}

/* RETURN: Position of code unit 'i' of the cursor's current line -- columns
 *         in code points. */
function columnAt(cursor, i) {
    const line = cursor.line_list[cursor.i_line];
    return new Position(line.line, line.column_offset + codePointLength(line.text.slice(0, i)) + 1);
}

/* ------------------------------------------ '$"..."' and '!{ ... }' (intend/61) */

/* RETURN: Entry | null, the member 'name' of 'object_node': an entry of it
 *         first, then a key of its 'given { }' block. */
function member(object_node, name) {
    let entry = object_node.get(name);
    if (entry === null && object_node.given !== null) entry = object_node.given.get(name);
    return entry;
}

/* RETURN: node of the key the name ({ shown, path }) stands for, stated ABOVE
 *         this place, looked up from the innermost object outwards -- THE
 *         FIRST NAME decides where the path begins; null where none stands. */
function lookup(name, scope) {
    for (; scope; scope = scope.outer) {
        if (scope.object instanceof SelfValue) {
            //  In a section's entry '{key}' of its own key: the GENERAL value.
            if (name.path.length === 1 && name.path[0] === scope.object.key) return scope.object.node;
            continue;
        }
        let entry = member(scope.object, name.path[0]);
        if (entry === null) continue;
        for (const further of name.path.slice(1)) {
            if (!(entry.node instanceof ObjectNode)) return null;
            entry = member(entry.node, further);
            if (entry === null) return null;
        }
        return entry.node;
    }
    return null;
}

/* RETURN: string, what a node holds, as a fault names it. */
function kindText(node) {
    if (node instanceof ObjectNode) return 'an object';
    if (node instanceof ListNode)   return 'a list';
    return { NoneType: 'nothing', bool: 'a boolean', int: 'an integer', float: 'a float', str: 'a string' }[node.py_type];
}

/* RETURN: integer, the index of the '}' that closes the '{' at 'i'; inside
 *         the braces a double quote opens a KEY in quotes, which runs to its
 *         own closing quote. -1, it never closes. */
function referenceEnd(text, i) {
    let k = i + 1;
    const n = text.length;
    if (k < n && text[k] === '"') {
        k += 1;
        while (k < n && text[k] !== '"') k += text[k] === '\\' ? 2 : 1;
        if (k >= n) return -1;
        k += 1;
    }
    while (k < n && text[k] !== '}') {
        if (text[k] === '"') return -1;
        k += 1;
    }
    return k < n ? k : -1;
}

/* RETURN: string, 'text' with a string's escapes resolved; null, it holds a
 *         backslash that is no escape, or a double quote not escaped. */
function unescaped(text) {
    let out = '', k = 0;
    while (k < text.length) {
        const c = text[k];
        if (c === '"') return null;
        if (c !== '\\') { out += c; k += 1; continue; }
        if (k + 1 >= text.length || !Object.prototype.hasOwnProperty.call(ESCAPE_DB, text[k + 1])) return null;
        out += ESCAPE_DB[text[k + 1]]; k += 2;
    }
    return out;
}

/* RETURN: [name | null, next] -- the key named between '{' at 'i' and its
 *         '}', { shown, path } (null: none stands there, fault recorded),
 *         and the index behind the '}', the text's end where it never
 *         closes. A NAME IS A KEY, WRITTEN AS A KEY IS WRITTEN. */
function nameAt(text, i, file, placeOf, fault_list) {
    const end = referenceEnd(text, i);
    if (end < 0) {
        fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, placeOf(i),
                                       "'{' opens no name: '}' missing; a brace is written '{{'"));
        return [null, text.length];
    }
    const shown = text.slice(i + 1, end);
    let   path  = null;
    const k     = foreignIndex(text, i + 1, end);
    if (k !== -1) {
        fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, placeOf(k), foreignText(text[k])));
        return [null, end + 1];
    }
    if (shown.length >= 2 && shown[0] === '"' && shown[shown.length - 1] === '"') {
        const key = unescaped(shown.slice(1, -1));
        if (key) path = [key];
    } else if (shown && shown[0] !== ' ' && shown[0] !== '\t' && bareKey(shown, 0) === shown
               && !allIn(shown, OPERATOR_SET) && shown.split('.').every(part => part.length > 0)) {
        path = shown.split('.');
    }
    if (path === null) {
        fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, placeOf(i),
                                       `'{${shown}}' names no key: between the braces stands a key and nothing else`));
        return [null, end + 1];
    }
    return [{ shown, path, toString() { return shown; }, key() { return path.join('.'); } }, end + 1];
}

/* RETURN: ScalarNode, the string '$"..."' or '$"""..."""' spells, every
 *         '{name}' replaced by the STRING the key 'name' holds above; null
 *         where faulty (fault recorded). '{{' and '}}' are one brace. */
function parseTemplate(cursor, position, file, fault_list, scope) {
    const beginLine = cursor.i_line, beginCol = cursor.i_col;
    const line      = cursor.line_list[beginLine];
    cursor.skip(1);
    let text, placeOf = () => position;
    if (cursor.peek(1) === '"' && cursor.peek(2) === '"') {
        text = parseTripleQuoted(cursor, file, fault_list);
    } else {
        const before = fault_list.length;
        text = parseQuoted(cursor, file, fault_list, true);
        if (text !== null && fault_list.length === before && cursor.i_line === beginLine
            && cursor.i_col - beginCol - 3 === text.length)
            placeOf = i => new Position(line.line, line.column_offset
                                        + codePointLength(line.text.slice(0, beginCol + 2 + i)) + 1);
    }
    if (text === null) return null;
    let out = '', faulty_f = false, i = 0;
    while (i < text.length) {
        const c = text[i];
        if (c === '{' && text.startsWith('{{', i)) { out += '{'; i += 2; continue; }
        if (c === '}' && text.startsWith('}}', i)) { out += '}'; i += 2; continue; }
        if (c === '}') {
            fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, placeOf(i), "a lone '}': a brace is written '}}'"));
            faulty_f = true; i += 1; continue;
        }
        if (c !== '{') { out += c; i += 1; continue; }
        const [name, next] = nameAt(text, i, file, placeOf, fault_list);
        if (name === null) { faulty_f = true; i = next; continue; }
        const node = lookup(name, scope);
        if (node === null) {
            fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, placeOf(i),
                                           notFound(name, scope)));
            faulty_f = true;
        } else if (!(node instanceof ScalarNode) || node.py_type !== 'str') {
            fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, placeOf(i),
                                           `'{${name}}' holds ${kindText(node)}; a template fills in strings only`));
            faulty_f = true;
        } else {
            out += node.value;
        }
        i = next;
    }
    return faulty_f ? null : new ScalarNode(out, position, 'str');
}

/* RETURN: ScalarNode, the INTEGER '!{ ... }' computes -- '+', '-', '*' and
 *         parentheses over integer literals of any radix and '{name}' of
 *         integer keys above, 64-bit signed at every step; null where faulty
 *         (fault recorded). There is no division. */
function parseDerived(cursor, position, file, fault_list, scope) {
    //  THE BRACES BOUND IT (ruled 2026-12-21): it closes at the first '}' that
    //  closes no name, on this line or a later one; a line end inside is a
    //  blank.
    let i_line = cursor.i_line, k = cursor.i_col + 2, joined = '';
    const piece_list = [];                  // [at, line, the text before the piece]
    for (;;) {
        if (i_line >= cursor.line_n) {
            fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, position, "unterminated expression: '}' missing"));
            cursor.i_line = i_line; cursor.i_col = 0; cursor.text = '';
            return null;
        }
        const line = cursor.line_list[i_line], text = line.text, start = k;
        let end = -1;
        for (; k < text.length; ++k) {
            if (text[k] === '}') { end = k; break; }
            if (text[k] === '{') {
                const close = referenceEnd(text, k);
                if (close === -1) {
                    fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file,
                        new Position(line.line, line.column_offset + codePointLength(text.slice(0, k)) + 1),
                        "'{' opens no name: '}' missing"));
                    cursor.i_line = i_line; cursor.skip_line();
                    return null;
                }
                k = close;
            }
        }
        piece_list.push([joined.length, line, start]);
        joined += text.slice(start, end >= 0 ? end : text.length);
        if (end >= 0) { cursor.i_line = i_line; cursor.i_col = end + 1; cursor.text = text; break; }
        joined += '\n';
        i_line += 1; k = 0;
    }
    const self = new Derived(joined, scope, file, fault_list, i => {
        let piece = piece_list[0];
        for (const p of piece_list) if (p[0] <= i) piece = p;
        const [at, line, start] = piece;
        return new Position(line.line, line.column_offset
                            + codePointLength(line.text.slice(0, start + (i - at))) + 1);
    });
    const value = self.result();
    return value === null ? null : new ScalarNode(intOf(value), position, 'int');
}

class Derived {
    /* The expression of '!{ ... }', read by recursive descent:
     *     expression = term   { ("+" | "-") term }
     *     term       = factor { "*" factor }
     *     factor     = ("+" | "-") factor | "(" expression ")" | "{" name "}" | integer */
    constructor(text, scope, file, fault_list, placeOf) {
        this.text = text; this.i = 0; this.scope = scope; this.file = file;
        this.fault_list = fault_list; this.placeOf = placeOf; this.faulty_f = false;
    }

    /* RETURN: BigInt, the value of the whole expression; null, faulty. */
    result() {
        this.blank();
        if (this.i >= this.text.length) return this.fault(this.i, 'an expression is empty');
        const value = driven(this.expression());
        if (value === null) return null;
        this.blank();
        if (this.i < this.text.length) return this.unexpected();
        return value;
    }

    /* RETURN: null; the expression's first fault recorded; where a foreign
     *         character stands at 'i', that is the fault (H-83). */
    fault(i, message) {
        if (foreignF(this.text[i])) message = foreignText(this.text[i]);
        if (!this.faulty_f)
            this.fault_list.push(new ParseFault(E_ParseFault.SYNTAX, this.file, this.placeOf(i), message));
        this.faulty_f = true;
        return null;
    }

    /* RETURN: null; the character here has no place. */
    unexpected() {
        if (this.i >= this.text.length) return this.fault(this.i, 'the expression ends too early');
        const c = String.fromCodePoint(this.text.codePointAt(this.i));
        if (c === '/') return this.fault(this.i, "'/' does not exist here: there is no division");
        return this.fault(this.i, `'${c}' has no place in an expression`);
    }

    /* RETURN: undefined. Skips blanks. */
    blank() { while (this.i < this.text.length && (this.text[this.i] === ' ' || this.text[this.i] === '\t' || this.text[this.i] === '\n')) this.i += 1; }

    /* RETURN: BigInt 'value' where it lies in 64-bit signed; null else. */
    checked(i, value) {
        if (value >= INT64_MIN && value <= INT64_MAX) return value;
        return this.fault(i, `the expression leaves the 64-bit signed integers ${RANGE_TEXT}`);
    }

    /* RETURN: BigInt | null, a sum of terms. */
    *expression() {
        let value = yield this.term();
        while (value !== null) {
            this.blank();
            const c = this.text[this.i];
            if (this.i >= this.text.length || (c !== '+' && c !== '-')) return value;
            const i = this.i++;
            const right = yield this.term();
            if (right === null) return null;
            value = this.checked(i, c === '+' ? value + right : value - right);
        }
        return null;
    }

    /* RETURN: BigInt | null, a product of factors. */
    *term() {
        let value = yield this.factor();
        while (value !== null) {
            this.blank();
            if (this.i >= this.text.length || this.text[this.i] !== '*') return value;
            const i = this.i++;
            const right = yield this.factor();
            if (right === null) return null;
            value = this.checked(i, value * right);
        }
        return null;
    }

    /* RETURN: BigInt | null, one factor. */
    *factor() {
        this.blank();
        if (this.i >= this.text.length) return this.unexpected();
        const i = this.i, c = this.text[i];
        if (c === '+' || c === '-') {
            this.i += 1;
            const value = yield this.factor();
            if (value === null) return null;
            return c === '+' ? value : this.checked(i, -value);
        }
        if (c === '(') {
            this.i += 1;
            const value = yield this.expression();
            if (value === null) return null;
            this.blank();
            if (this.i >= this.text.length || this.text[this.i] !== ')') return this.fault(this.i, "'(' is not closed: ')' missing");
            this.i += 1;
            return value;
        }
        if (c === '{') {
            const [name, next] = nameAt(this.text, i, this.file, this.placeOf, this.fault_list);
            this.i = next;
            if (name === null) { this.faulty_f = true; return null; }
            const node = lookup(name, this.scope);
            if (node === null) return this.fault(i, notFound(name, this.scope));
            if (!(node instanceof ScalarNode) || node.py_type !== 'int')
                return this.fault(i, `'{${name}}' holds ${kindText(node)}; an expression computes with integers only`);
            return BigInt(node.value);
        }
        let end = i;
        while (end < this.text.length && /[A-Za-z0-9_.]/.test(this.text[end])) end += 1;
        if (end === i) return this.unexpected();
        const raw = this.text.slice(i, end);
        this.i = end;
        const value = number(raw);
        if (value === NOT_A_TOKEN)          return this.fault(i, `'${raw}' is no integer`);
        if (value instanceof OutOfRange)    return this.fault(i, value.message);
        if (value[1] === 'float')           return this.fault(i, `'${raw}' is a float; an expression computes with integers only`);
        return BigInt(value[0]);
    }
}

/* RETURN: integer, the index of the first character at or after 'i' in
 *         'text' that is no blank (' ' or tab). */
function blankEnd(text, i) {
    while (i < text.length && (text[i] === ' ' || text[i] === '\t')) i += 1;
    return i;
}

/* RETURN: integer, the index of the first character at or after 'i' that is
 *         neither a blank nor foreign. */
function gapEnd(text, i) {
    while (i < text.length && (text[i] === ' ' || text[i] === '\t' || foreignF(text[i]))) i += 1;
    return i;
}

/* RETURN: integer, the index of the first foreign character in [i, end) that
 *         stands in no double quotes; -1, none. */
function foreignIndex(text, i, end) {
    for (; i < end; i += 1) {
        if (foreignF(text[i])) return i;
        if (text[i] === '"') for (i += 1; i < end && text[i] !== '"'; i += text[i] === '\\' ? 2 : 1);
    }
    return -1;
}

/* RETURN: undefined. The foreign character at index 'i' of the line is a fault
 *         at its own place -- where the entry being read has named none on
 *         this line yet (README H-83). */
function sayForeign(cursor, i, file, fault_list) {
    if (cursor.foreign_line === cursor.i_line) return;
    if (!cursor.mute) cursor.foreign_line = cursor.i_line;
    fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, columnAt(cursor, i), foreignText(cursor.text[i])));
}

/* RETURN: boolean, a foreign character stood at the cursor, blanks before it
 *         passed over: it is named, and the cursor stands behind it, further
 *         ones and the blanks among them. Where none did, the cursor stays. */
function stepForeign(cursor, file, fault_list) {
    if (cursor.i_line >= cursor.line_n) return false;
    const k = blankEnd(cursor.text, cursor.i_col);
    if (!foreignF(cursor.text[k])) return false;
    sayForeign(cursor, k, file, fault_list);
    cursor.i_col = gapEnd(cursor.text, k);
    return true;
}

/* RETURN: ScalarNode, the bare token here: a boolean, a number, or
 *         'null' (an empty value outside a list is null);
 *         null, the token is none of those (fault recorded) -- a string is
 *         written in double quotes. */
function parseBare(cursor, position, file, fault_list, in_list_f) {
    let raw = tokenAt(cursor.text, cursor.i_col);

    //  A SIGN STANDING APART from its digits: '- 0.12'.
    if (SIGN_SET.includes(raw)) {
        const text  = cursor.text;
        const after = tokenAt(text, blankEnd(text, cursor.i_col + 1));
        //  The two must make ONE number: '- -1.5e3' does not (python hwucon).
        if (after && number(after) !== NOT_A_TOKEN && number(raw + after) !== NOT_A_TOKEN) {
            cursor.i_col = blankEnd(text, cursor.i_col + 1) + after.length;
            const joined = number(raw + after);
            if (joined instanceof OutOfRange) {
                fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, position, joined.message));
                return null;
            }
            return scalarOf(joined, position);
        }
    }
    if (raw.startsWith('${')) {
        fault_list.push(new ParseFault(E_ParseFault.REFUSED, file, cursor.position(),
                                       "substitutions '${...}' do not exist here"));
        cursor.skip_entry('}]');
        return null;
    }
    const iComment = raw.indexOf('//');
    if (iComment !== -1) raw = raw.slice(0, iComment);
    const begin = cursor.i_col;
    cursor.skip(raw.length);

    if (!raw) {
        //  NO VALUE STANDS HERE, in a list or behind a key: an empty value is
        //  no 'null' (python hwucon, 2026-12-20).
        fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, position,
                                       `expected a value, found ${whatItIs(cursor.peek())}`));
        cursor.skip_unquoted();
        return null;
    }
    if (Object.prototype.hasOwnProperty.call(RETIRED_DB, raw)) {
        fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, position,
                                       `'${raw}' is no value here: write ${RETIRED_DB[raw]}`));
        cursor.skip_unquoted();
        return null;
    }
    const value = interpret(raw);
    if (value === NOT_A_TOKEN) {
        //  WHAT HOCON READS AS ONE UNQUOTED STRING is one fault, named whole.
        cursor.skip_unquoted();
        const k = foreignIndex(cursor.text, begin, cursor.i_col);
        if (k !== -1) { sayForeign(cursor, k, file, fault_list); return null; }
        const shown = cursor.text.slice(begin, cursor.i_col).replace(/[ \t]+$/, '');
        fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, position,
                                       `a string is written in double quotes: "${shown}"`));
        return null;
    }
    if (value instanceof OutOfRange) {
        fault_list.push(new ParseFault(E_ParseFault.SYNTAX, file, position, value.message));
        cursor.skip_unquoted();
        return null;
    }
    return scalarOf(value, position);
}

/* RETURN: ScalarNode of 'value' -- [number, 'int'|'float'] from 'number',
 *         or a boolean, or null -- at 'position'. */
function scalarOf(value, position) {
    if (Array.isArray(value)) return new ScalarNode(value[0], position, value[1]);
    return new ScalarNode(value, position);
}

/* RETURN: null, boolean, or [value, 'int'|'float'] -- what the bare text
 *         says; null for 'null'; NOT_A_TOKEN where it is
 *         no bare token at all (an unquoted string). */
function interpret(raw) {
    if (NULL_SET.includes(raw)) return null;
    if (Object.prototype.hasOwnProperty.call(BOOL_DB, raw)) return BOOL_DB[raw];
    return number(raw);
}

/* RETURN: number or BigInt, the integer 'value' (a BigInt) as JS holds it:
 *         a number where it is a safe integer, the BigInt else. */
function intOf(value) {
    const n = Number(value);
    return Number.isSafeInteger(n) ? n : value;
}

/* RETURN: [value, 'int'|'float'], the number the text spells, in whatever
 *         radix it spells it ('_' enters no value); NOT_A_TOKEN, the text
 *         spells no number. */
function number(raw) {
    const signF = SIGN_SET.includes(raw.slice(0, 1));
    const body  = signF ? raw.slice(1) : raw;
    const sign  = raw.slice(0, 1) === '-' ? -1n : 1n;
    const prefix = body.slice(0, 2);
    if (prefix === '0r' || prefix === '0R') {
        const value = roman(body.slice(2));
        return value === NOT_A_TOKEN ? value : [intOf(sign * BigInt(value)), 'int'];
    }
    if (Object.prototype.hasOwnProperty.call(RADIX_DB, prefix)) {
        const radix = RADIX_DB[prefix];
        const digitText = withoutHelper(body.slice(2), RADIX_DIGIT_DB[radix]);
        if (digitText === null) return NOT_A_TOKEN;
        let pattern = BigInt(RADIX_PREFIX[radix] + digitText);
        if (pattern >= UINT64_TOP) return new OutOfRange(`'${raw}' has more than 64 bits`);
        if (pattern > INT64_MAX) pattern -= UINT64_TOP;                 // two's complement
        return signed(raw, sign * pattern);
    }
    if (!DECIMAL_RE.test(raw)) return NOT_A_TOKEN;
    const text = raw.replace(/_/g, '');
    if (/[.eE]/.test(text)) {
        const value = Number(text);
        if (!Number.isFinite(value)) return new OutOfRange(`'${raw}' lies beyond the range of a float`);
        return [value, 'float'];
    }
    const digits = text.replace(/^[-+]/, '');
    return signed(raw, (text[0] === '-' ? -1n : 1n) * BigInt(digits));
}

/* RETURN: string, 'text' with every '_' removed; null, the text carries no
 *         digit, a character that is no digit of the radix ('digitSet'), or
 *         an '_' that separates nothing. */
function withoutHelper(text, digitSet) {
    if (!text || text[0] === '_' || text[text.length - 1] === '_') return null;
    if (text.includes('__')) return null;
    const stripped = text.replace(/_/g, '');
    if (!stripped) return null;
    for (const c of stripped) if (!digitSet.includes(c)) return null;
    return stripped;
}

/* RETURN: integer, the number the roman numeral 'text' spells (the strict
 *         form); NOT_A_TOKEN, the text is no roman numeral ('IIII', 'VX'). */
function roman(text) {
    if (!text || !ROMAN_RE.test(text)) return NOT_A_TOKEN;
    let total = 0, previous = 0;
    for (const character of [...text].reverse()) {
        const value = ROMAN_VALUE_DB[character];
        total = value < previous ? total - value : total + value;
        previous = Math.max(previous, value);
    }
    return total;
}

/* RETURN: undefined. Skips blanks and comments on the current line. */
function skipSpace(cursor) {
    const text = cursor.text;
    const n    = text.length;
    let   i    = cursor.i_col;
    while (i < n && (text[i] === ' ' || text[i] === '\t')) i += 1;
    cursor.i_col = i;
    if (i < n && (text[i] === '#' || text.startsWith('//', i))) cursor.skip_line();
}

/* RETURN: undefined. Skips blanks, newlines, commas and comments. */
function skipBlank(cursor) {
    while (cursor.i_line < cursor.line_n) {
        const text = cursor.text;
        const n    = text.length;
        let   i    = cursor.i_col;
        while (i < n && (text[i] === ' ' || text[i] === '\t' || text[i] === ',')) i += 1;
        if (i >= n) { cursor.skip_line(); continue; }
        cursor.i_col = i;
        const c = text[i];
        if (c === '#' || (c === '/' && text.startsWith('//', i))) { cursor.skip_line(); continue; }
        return;
    }
}

module.exports = { parse, givens, symbolTable, E_ParseFault, Position, ParseFault,
                   ScalarNode, ListNode, Entry, ObjectNode, asUnsigned64 };
