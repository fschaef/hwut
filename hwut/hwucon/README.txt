==============================================================================
HWUCON -- THE LANGUAGE
==============================================================================

HWUCON is a language for stating configuration: keys, values, objects and
lists, in a text a person writes and reads. It began as a subset of HOCON
and is no subset any more.

0  THE LANGUAGE AT A GLANCE
______________________________________________________________________________

One text, holding every form the language has. What each form MEANS stands
in the section named beside it; this section only shows them together, so
that a reader who meets HWUCON here sees the whole before the parts.

    #  A comment runs to the line's end; so does one after '//'.    H-13
    variants [ @OS [ LINUX, WINDOWS, MACOS, BSD ] ]   # declared    H-70

    given {                      # named below, never in the tree   H-43
        root:     "/opt/rig"
        vga_base: 0x4000_0000
    }

    title:   "probe"             # a string carries quotes          H-14
    retries: 3                   # an integer, 64-bit signed        H-32
    ratio:   -0.5                # a float (a double)               H-27
    verbose: true                # 'true' or 'false', and no more   H-18
    owner:   null                # nothing is spelt 'null'          H-17

    log_dir:   $"{root}/log"     # a template: strings filled in    H-21
    adr_hsync: !{ {vga_base} + 0x10 }    # an expression: integers  H-37

    base:  ["-Wall", "-O2"]      # a list: ',' or the line's end    H-10
    flags: ~[ {base}, "-c" ]     # a list relation: lists joined    H-76

    tool {                       # an object                        H-6
        exe:   "rig"
        shell: "sh"
        @OS.WINDOWS { exe: $"{exe}.exe" }   # special there         H-71
        @OS.BSD     { shell: "csh" }
        @OS.MACOS : @OS.BSD { }  # reads as BSD does                H-77
    }
    tool.timeout_sec: 30         # a path: a further member         H-9

    port [ name, baud ] {        # a folded table: keys once        H-85
        console: [ "ttyS0", 115200 ]
        debug:   [ "ttyS1", 9600   ]
    }

    note: """
        A text of several lines stands
        between three double quotes.
        """                      # a text of several lines          H-16

IT READS INTO ONE OBJECT (H-6), and into nothing else -- no file is
opened, no environment looked up (H-2). 'given' and the sections are gone
from it; what the caller named decides what 'tool' holds:

    read for no variant   tool { exe: "rig",     shell: "sh"  ... }
    read for OS.WINDOWS   tool { exe: "rig.exe", shell: "sh"  ... }
    read for OS.MACOS     tool { exe: "rig",     shell: "csh" ... }

and everywhere title "probe", retries 3, log_dir "/opt/rig/log",
adr_hsync 1073741840, flags ["-Wall", "-O2", "-c"], timeout_sec 30, and
port { console { name: "ttyS0", baud: 115200 }, debug { name: "ttyS1",
baud: 9600 } } -- the table read as if each row were written out.
(Measured on the reference, 2026-12-27: no fault in any reading.)

WHERE THE RULES STAND. Sections 1 to 12 are the language itself; 15 is the
way to other formats and back, 16 and 17 variants and relations:

    1  the law it all follows      10 given keys
    2  the tree, and positions     11 faults
    3  separating                  12 using it from a program
    4  strings                     15 to other formats and back
    5  booleans and nothing        16 variants
    6  templates   -- a relation   17 relations: what the four forms
    7  numbers                        above have in common, the list
    8  expressions -- a relation      relation and the variant relation
    9  what is refused by name       18  folded tables

Sections 13 and 14 are the RECORD -- what changed on 2026-12-19, and every
ruling behind the rules. They carry no rule of their own; a reader who
wants the language may pass them by.

'grammar.txt' says what a text may LOOK like. This file says what it MEANS:
one rule per statement, numbered H-n, each naming the test that shows it.

THESE TWO FILES ARE THE BASIS OF EVERY PARSER of the language (ruled
2026-12-19). A parser is right where it agrees with them, and it shows
that by printing, for every choice named below, the same GOOD file as the
reference. The parsers themselves stand elsewhere for now:

    hwut/hwucon/parser.py                   the reference, in Python
    hwut/support/test_writing/<language>/   the sixteen others, each with
                                            the pages named below
    hwut/support/test_writing/python/TEST/GOOD/test-<subject>.py--*.txt
                                            the GOOD files

A PAGE HAS ONE SUBJECT, in every language (ruled 2026-12-25):

    test-values      scalars, numbers, range, quoting, escapes, triple,
                     operators
    test-structure   structure, oneline, comments, binding, blanks, paths,
                     named
    test-relations   template, derived, own-keys, relations, relation-faults
    test-variants    variants, variant-faults
    test-tables      reads, variants, faults
    test-faults      refused, unclosed, faults, room, fuzz
    test-access      positions, symbol-tables, sources: how a parser hands over what
                     it read, apart from the language

The reference moved here as 'parser.py' on 2026-12-22 (intend/67). What a
test author imports is called 'hwucon' in every language, as the language is;
until that day it was 'hwut_hocon'. The rulings behind the rules:
'hwut/support/test_writing/RATIONALE.txt' T-3 .. T-19.

    shown by: <choice>      a choice of the page above that lists it --
                            'test-tables' aside, each name stands once; its
                            GOOD file is the proof, and every implementation
                            prints the same file, byte for byte
    shown by: formats '<c>' a choice of 'TEST/test-formats.sh' in this
                            directory (section 15)
    shown by: stress '<c>'  a choice of 'TEST/test-parser-stress.py' in this
                            directory: the reference under stress (H-82)
    shown by: tables '<c>'  a choice of 'TEST/test-tables.py' in this
                            directory (section 18)
    shown by: NONE          measured on the reference parser on the date
                            given; no test holds it yet (section 14)

State: 2026-12-25. Seventeen implementations: Python (the reference), C,
C++, SystemVerilog, VHDL, Perl, node, Java, Rust, Go, bash, PowerShell,
Erlang, Guile, Haskell, Prolog, Fortran. The reference has seven pages in
'hwut/support/test_writing/python/TEST', 30 choices in all -- 'test-tables'
holds the folded tables of section 18. Every implementation has the same
seven and prints the GOOD file of each choice, byte for byte.
'hwut/adm/TEST/test-ports-follow.py' shows a port red that lacks one.


1  THE LAW: COOKED, NOT COOKING
______________________________________________________________________________

    +----------------------------------------------------------------------+
    |  A HWUCON text is COOKED. It states what holds. It does nothing.     |
    |                                                                      |
    |  There is     a key bound to a value, and a value that STANDS IN A   |
    |               RELATION to keys stated above: a template, an          |
    |               expression, a list relation, a variant relation        |
    |               (section 17).                                          |
    |  There is no  include, no append ('+='), no operation on values,     |
    |               no reference to a file, to the environment, to a       |
    |               command.                                               |
    |                                                                      |
    |  A RELATION IS NO OPERATION. '!{ {vga_base} + 0x10 }' does nothing   |
    |  to anything: like a template it pulls states together to describe   |
    |  another state. It is a mathematical relationship -- true before     |
    |  the text is read, true after, the same whoever reads it. An         |
    |  operation acts: it changes, appends, fetches. The language has      |
    |  relations and no operations.                                        |
    |                                                                      |
    |  READING ONLY READS. Whatever happens next -- a file named in the    |
    |  text is opened, an environment variable is looked up, a command     |
    |  is run -- is an ACT OF WHOEVER RECEIVES THE VALUES, started by      |
    |  him, in his code, under his control.                                |
    +----------------------------------------------------------------------+

Ruled by Frank-Rene Schaefer, 2026-12-17 .. 2026-12-19. Every rule below
follows from this box; a proposal that contradicts it is refused by it.

What follows from it, for whoever uses the language:

    - A text from an unknown hand can be READ without risk. Acting on it
      is another matter, and it is the receiver's.
    - A value is the same on every machine, on every day, whoever reads it.
    - Nobody has to ask where a value came from: it stands in the text.
    - A file name in a text is a string. So is '${HOME}'. So is a command.

The library MAY offer the receiver a 'parameter pipe': a function he calls
on a value he has received, with what he chooses to hand in -- for
instance 'get_with_env_replacements(env, "parameter-name")'. That is an
action he starts. It is no part of reading, and reading never calls it.
(Ruled 2026-12-19; not built. In hwut the receiver does this today: the
'$( )' and '${NAME}' of 'setup.conf' are run and filled by hwut's command
layer, after the tree is read.)

H-1  COOKED, NOT COOKING. A text states values; it does not compute them.
     What needs explaining is explained in a comment:

         timeout_sec: 18000             # 5 hours = 5 * 60 * 60 seconds

H-2  READING IS A PURE FUNCTION. A text goes in; a tree and a list of
     faults come out. Reading opens no file, reads no environment, runs no
     command, and never raises. A text from an unknown hand can be read
     without risk.
     shown by: fuzz (no hang, no exception)

H-3  EVERY VALUE COMES FROM THE TEXT ITSELF. Nothing is inherited, nothing
     is included, nothing arrives from outside. A file's name may stand in
     a text as a value like any other; opening it is the act of whoever
     reads the tree, never of the reader of the text.
     shown by: refused

H-4  ONE RESULT IN EVERY LANGUAGE. The seventeen implementations give the
     same tree and the same faults, message and position included.
     shown by: every choice (each port's GOOD is a link to Python's)

H-5  FOUR FORMS RELATE A VALUE TO WHAT STANDS ABOVE (section 17): the
     template fills in strings, the expression combines integers, the
     list relation joins lists, the variant relation reads one variant
     as another. They exist because they show a STRUCTURE a reader would
     otherwise have to guess: a hundred paths share one root; two
     addresses are offsets of one base; Windows' flags are everybody's
     and one more. They are not there to explain a number (H-1).


2  THE TREE
______________________________________________________________________________

H-6  A text reads into one OBJECT, the document. An object holds ENTRIES
     in the order written; an entry is a key and a value. A value is an
     object, a list, or a scalar: a string, an integer, a float, a
     boolean, or NOTHING.
     shown by: scalars, structure

H-81 ORDER IS A LIST'S, ACCESS IS AN OBJECT'S (ruled 2026-12-21: "wer
     reihenfolge moechte nimmt listen, ansonsten ist der zugang ueber
     keys"). A list is a sequence: its order is part of its value (H-76).
     An object is reached by its keys: the order of its entries carries
     no meaning. Two objects with the same members are the same, in
     whatever order they were written; whoever needs an order states a
     list. The tree keeps the written order (H-6) for the reader's eye,
     for positions and for writing a text back -- never as information.
     shown by: stress 'order' (every order of six members reads to one
     mapping, the written order kept)

H-7  EVERY KEY AND EVERY VALUE CARRIES ITS POSITION: the line and column
     an editor shows, 1-based. A COLUMN COUNTS CODE POINTS, not bytes: in
     '"ü": 1, z: 1' the 'z' stands in column 9. Where the text stands
     inside another file (a comment block), the caller hands over lines that
     carry their offsets, and every position is that file's.
     shown by: positions, blanks

H-8  A MEMBER STANDS ONCE. Stated twice, the second is a fault and the
     first stands; nothing is overwritten. A later line may DESCRIBE
     FURTHER MEMBERS of an object that stands -- by a path or by a second
     '{ }':

         caps.timeout_sec: 30
         caps { log: "/var" }           caps holds both
         caps.log: "/tmp"               a fault: 'log' stands already

     An object and a plain value under one key is a fault.
     shown by: paths, faults

H-9  A DOT IN A BARE KEY IS A PATH, as in HOCON: 'a.b.c: 1' states the
     member 'c' of 'b' of 'a'. A key in quotes is one key, dots and all:
     a FILE NAME AS A KEY CARRIES QUOTES ('"test-gen.c" { ... }').
     'c..d', '.e', 'f.' are faults.
     shown by: paths

H-67 EVERY LINE END IS ONE: CR LF, CR alone, LF -- a text from Windows or
     an old Mac reads as from Linux. A BYTE ORDER MARK before the text is
     no part of it: the first key is the key as written, its column
     counted from the character after the mark. A FILE IS READ AS ITS
     MARK SAYS: UTF-16, little or big endian, where it begins with one;
     else UTF-8. Ruled 2026-12-20 ("BOM should not become part of the
     key ... read utf8 and windows utf16"; "simply treat any newline
     representation as newline").
     EVERY PARSER READS A TEXT, BYTES OR A STREAM by its one 'parse' and
     does all of this itself (ruled 2026-12-23; the reference 2026-12-29,
     the sixteen ports 2026-12-30). No caller parts lines. What a
     language lacks, it says: node has no stream; Haskell and Prolog take
     bytes through a stream alone; bash reads bytes, and UTF-16, from its
     standard input alone.
     shown by: structure; access: sources; TEST/test-parser-stress.py
               line-ends, blanks

H-84 BYTES THAT ARE NO TEXT ARE ONE FAULT, and the document is empty:
     'f.conf:2:5: SYNTAX: no UTF-8 stands here' ('no UTF-16' behind that
     mark), at the first byte that does not fit. A stream that cannot be
     read is the language's own error where the language has one (Java
     'UncheckedIOException', Rust 'io::Result'), a fault of the kind
     READING where it has none to give (Go; ruled 2026-12-30). In all
     seventeen parsers.
     shown by: access: sources; TEST/test-parser-stress.py line-ends

H-90 A READING THAT CANNOT BE IS A FAULT, NOT AN EXCEPTION (ruled
     2026-12-29: "for hwucon, we can create a little world without it").
     Where 'parse' is asked to read for no variant by name, for two of
     one namespace, or for one neither the text nor a symbol table handed
     in declares, it gives ONE fault of the kind READING and an empty
     document. Such a fault stands at no place: 'f.conf: READING:
     <message>'. Three kinds, then: SYNTAX, REFUSED, READING. What stays
     the language's own error is a caller's mistake no text can cause: a
     source of a type 'parse' does not read (and that too is a READING
     fault in Go).
     shown by: variants: variant-faults

H-91 THE ROOM FOR FAULTS IS THE CALLER'S TO GIVE (ruled 2026-12-29: "I
     would make the list optional, i.e. optional to early abort. in C,
     this may become crucial"). With none given, every fault is
     collected. With room for N, the reading is over at the N-th fault:
     the first N faults and AN EMPTY DOCUMENT -- full means stopped, and
     what stood would be of a text cut short. A room below one counts as
     one. The reference, C, C++, SystemVerilog, VHDL, node, Perl, Java,
     Go, Rust and Guile stop reading there; Erlang, Haskell, Prolog,
     Fortran, bash and PowerShell read to the end and then cut -- the
     answer is the same, the time is not.
     shown by: faults: room

H-83 A CHARACTER THAT LOOKS LIKE A BLANK, OR LIKE NOTHING, IS NONE OF THEM.
     A blank is a space or a tab. A no-break space, a zero-width space, a
     control character is a FAULT where it stands -- in a key as in a value,
     before, inside or behind it, in a name between braces -- and is named by
     its code point, for the eye cannot tell it:

         U+00A0 cannot stand outside quotes and comments: a blank is a
         space or a tab

     Ruled 2026-12-22. MEASURED before: 'k<U+00A0>: 1' bound a key of two
     characters that no eye tells from 'k', and said nothing.
     INSIDE QUOTES AND COMMENTS IT STAYS AS IT IS: a key or a value that is
     to hold one carries quotes.
     ONE FIXED LIST, 95 code points, the same in every parser -- never what a
     language calls white space, for they differ:

         0001-0008   000B-000C   000E-001F   control characters
         007F-00A0   DEL, control characters (0085 is one), no-break space
         00AD        soft hyphen
         061C        Arabic letter mark
         1680        Ogham space mark
         2000-200B   spaces of a width, zero-width space
         200E-200F   marks of the writing direction
         2028-202F   line and paragraph separator, directions, narrow
                     no-break space
         205F-2060   mathematical space, word joiner
         2066-2069   isolates of the writing direction
         3000        ideographic space
         FEFF        zero-width no-break space; before the text it is the
                     byte order mark, and no part of it (H-67)

     NOT IN IT, each for its reason: 0009, a blank; 000A and 000D, line ends
     (H-67); U+0000, for no text of C or bash can hold it -- there it ends
     the text; 200C and 200D (zero-width non-joiner and joiner), for Persian
     and Indic words are spelt with them: they are letters of a key.
     NONE OF THEM ENDS A LINE, whatever an editor makes of 000B, 000C, 0085,
     2028 or 2029: only LF, CR LF and CR do (H-67), and the line numbers
     behind them stay right.
     THE READING GOES ON behind it: where the binder follows, the entry
     stands, and 'caps<U+00A0>{' leaves its object whole. An entry names the
     first of a line, no further one. A name inside a text of several lines,
     or beside an escape, is placed where its template begins, as every fault
     of a name there.
     shown by: blanks; TEST/test-parser-stress.py blanks


3  SEPARATING
______________________________________________________________________________

H-10 ',' AND THE LINE'S END SEPARATE; A BLANK NEVER DOES. Two entries,
     two list items, stand apart by one of them:

         choices: ["one", "two"]         choices: ["one" "two"]   a fault
         a: 1, b: 2                      a: 1  b: 2               a fault
     shown by: binding, oneline, structure

H-11 ONLY ':' BINDS. A key is bound once to what holds; nothing is
     assigned, so '=' does not exist. A brace directly after a key binds
     without a sign:

         caps { timeout_sec: 30 }       caps: { timeout_sec: 30 }
     shown by: binding

H-12 KEY, ':' AND THE BEGINNING OF THE VALUE STAND ON ONE LINE. A ':'
     with no value behind it is a fault: nothing is written 'null'.
     shown by: binding

H-13 A COMMENT runs from '#' or '//' to the line's end. It may follow a
     value. Inside a string neither marker means anything.
     shown by: comments, quoting


4  STRINGS
______________________________________________________________________________

H-14 A STRING CARRIES DOUBLE QUOTES. There is no unquoted string: a bare
     word that is no boolean, no number and not 'null' is a fault, and the
     fault shows the remedy:

         a: make        FAULT: a string is written in double quotes: "make"

     What the quotes keep: '#' is content, ':' is content, blanks are
     content.
     shown by: quoting

H-15 THE ESCAPES are

         \n   line end        \t   TAB        \"   a quote        \\   a backslash

     and there is no other. A backslash before anything else is a fault,
     at the backslash, and the string is refused:

         a: "C:\data"  FAULT: '\d' is no escape; a backslash is written '\\'

     A regular expression in a string doubles its backslashes.
     shown by: escapes

H-16 A TEXT OF SEVERAL LINES stands between three double quotes. It is
     taken AS WRITTEN -- no escape exists in it, a quote and a comment
     marker are content -- and then laid out: the indentation common to
     its lines is removed, blank lines at its beginning and end are
     dropped. One that never closes is a fault.
     shown by: triple


5  BOOLEANS AND NOTHING
______________________________________________________________________________

H-17 NOTHING IS SPELT 'null', and in no other way. 'nil', 'none',
     'nihil' are faults that name the remedy; so is a ':' with no value
     (H-12). What nothing MEANS is the affair of whoever reads the tree.
     shown by: scalars, binding

H-18 A BOOLEAN IS 'true' OR 'false'. 'yes' and 'no' are faults that name
     the remedy -- the Norway problem ('NO') does not arise.
     shown by: scalars, binding

H-19 THESE WORDS ARE LOWER CASE. 'True', 'NULL' are bare words and
     faults (H-14).
     shown by: scalars

H-20 A BARE KEY IS HOCON'S UNQUOTED TEXT: a hyphen may stand in it, a
     blank INSIDE it belongs to it ('a b c: 1' is the key "a b c"); none of
     $ " { } [ ] : = , + # ` ^ ? ! @ * & \ and no '//' -- a key with one of
     them carries quotes ('"c++": 1'), and the fault says so. A key is not
     empty, and a text of several lines is no key.
     shown by: binding, paths


6  TEMPLATES
______________________________________________________________________________

One of the four RELATIONS; section 17 says what they have in common.

H-21 A STRING AFTER '$' FILLS IN the strings of keys:

         root_dir: "/opt/rig"
         log_dir:  $"{root_dir}/log"        reads "/opt/rig/log"
     shown by: template

H-22 BETWEEN THE BRACES STANDS A KEY, WRITTEN AS THE KEY IS WRITTEN, AND
     NOTHING ELSE: '{name}', '{a.b}' by path, '{"a key"}' in quotes. THE
     SCAN KNOWS THE BRACES: a '"' inside them opens the key and ends
     neither the template nor the expression. An expression, a format, a
     blank beside the name, an empty '{}' is a fault. '{{' and '}}' are one
     brace each; a lone '}' and a '{' that never closes are faults.
     shown by: template, named

H-23 WHERE A NAME IS LOOKED UP: among the keys stated ABOVE the place, in
     the same text, from the innermost object outwards. A key stated below
     does not exist yet. So a text reads from top to bottom and no cycle
     can arise. In a variant section a key names its general value
     (H-78).
     shown by: template

H-24 THE KEY MUST HOLD A STRING. An integer, a float, a boolean, nothing,
     an object, a list: a fault that names what it holds.

         n:   3
         bad: $"{n} files"   FAULT: '{n}' holds an integer; a template
                                     fills in strings only
     shown by: template

H-25 '$' BEFORE A TEXT OF SEVERAL LINES is the same. The text is laid out
     FIRST (H-16), then filled: a filled-in value is never re-indented.
     shown by: template

H-26 A PLAIN STRING STAYS AS WRITTEN. '{3}' and '$' in '"..."' mean
     nothing to the language.
     shown by: template, quoting


7  NUMBERS
______________________________________________________________________________

H-27 THE FORMS:

         decimal      42     -0.12     +7e212     6.02e23     .5
         hexadecimal  0xDEAD_BEEF      0XFF
         binary       0b0111_11_01
         octal        0o3124
         roman        0rIV   0rMCMLXXXIV   -0rX

     With '.' or an exponent a decimal is a FLOAT (a double); every other
     form is an INTEGER.
     shown by: numbers

H-28 '_' IS A VISUAL HELPER between two digits; it enters no value. It
     does not begin or end the digits, and two in a row are refused.
     shown by: numbers

H-29 A SIGN MAY STAND APART from its digits, in any form: '- 0.12' is
     -0.12. Two signs make no number.
     shown by: numbers

H-30 THE ROMAN FORM IS THE STRICT ONE, 1 to 3999, capital letters:
     'IIII' and 'VX' are refused.
     shown by: numbers ('0rMMMCMXCIX' is 3999, '0rMMMM' is refused)

H-31 WHAT SPELLS NO NUMBER IS A BARE WORD, and a fault (H-14): '1.2.3',
     '0x', '0b012'.
     shown by: numbers

H-32 EVERY INTEGER IS 64-BIT SIGNED. A decimal is a VALUE: outside
     -9223372036854775808 .. 9223372036854775807 it is a fault.
     shown by: range

H-33 HEXADECIMAL, BINARY AND OCTAL SPELL A 64-BIT PATTERN, read in two's
     complement: 0xFFFF_FFFF_FFFF_FFFF is -1, 0x8000_0000_0000_0000 is
     -9223372036854775808. More than 64 bits is a fault. A sign applies to
     the pattern's value: '- 0xFFFF_FFFF_FFFF_FFFF' is 1.
     shown by: range

H-34 THE UNSIGNED READING of an integer is offered by every
     implementation as a function of its own, defined for every integer:
     -1 reads 18446744073709551615. It hands back the language's unsigned
     type where it has one, else the decimal text (Fortran, bash).
     shown by: range

H-35 A FLOAT BEYOND A DOUBLE IS A FAULT, never Infinity.
     shown by: range

H-36 THERE IS NO ARITHMETIC ON BARE VALUES. '5 - 1' is the number five
     and then a '-' where a key should stand:

         a: 5 - 1      FAULT: expected a key, found the operator '-'

     A run of operator signs, or a delimiter, where a key is expected is
     named as what it is, never as a key.
     shown by: operators


8  EXPRESSIONS
______________________________________________________________________________

One of the four RELATIONS; section 17 says what they have in common.

H-37 '!{ ... }' COMPUTES AN INTEGER (ruled 2026-12-21: braces, not
     quotes -- "aufwand ist immer vernachlaessigbar gegenueber eleganz"):

         vga_base:  0x4000_0000
         adr_hsync: !{ {vga_base} + 0x10 }
         adr_vsync: !{ {vga_base} + 0x14 }
         stride:    !{   {vga_base}
                       + 4 * (2 + 1) }

     '+', '-', '*' and parentheses, over integers of any form of section 7
     and '{name}' of a key stated above (H-23) that holds an INTEGER. It
     need not name a key. THE BRACES BOUND IT: it closes at the first '}'
     that closes no name, ON THIS LINE OR A LATER ONE ("klar ueber mehrere
     zeilen"); a line end inside is a blank. A '"' opens a key only inside
     a name's braces. The former spelling '!"..."' is a fault that names
     this one. A '{' that never closes, and an
     expression the text ends in, are faults.
     shown by: derived

H-38 NO DIVISION, NO FLOAT. '/' is a fault that says so; a float literal
     or a key that holds one is a fault.
     shown by: derived

H-39 EVERY STEP STAYS INSIDE THE 64-BIT SIGNED INTEGERS. A step that
     leaves them is a fault; nothing wraps, nothing saturates.
     shown by: derived


9  REFUSED BY NAME
______________________________________________________________________________

Each is refused with a message of its own, which says what does not exist
rather than what was unexpected.

H-40 'include' does not exist (H-3). The bare word is refused with a
     message that names the quotes; '"include": "a.conf"' in quotes is a
     key like any other (ruled 2026-12-20), so that no reader who knows
     HOCON takes the key for the statement.
     shown by: refused

H-41 '${...}' does not exist. It is not the template: a template stands in
     quotes after '$' and sees keys stated above only (H-21, H-23).
     shown by: refused

H-42 '+=' does not exist: nothing accumulates.
     shown by: refused


10 GIVEN KEYS
______________________________________________________________________________

H-43 'given { ... }' HOLDS KEYS THAT ONLY TEMPLATES AND EXPRESSIONS
     NAME -- what the text is GIVEN to describe the rest (ruled 2026-12-20,
     before: 'private'):

         given {
             root_dir: "/opt/rig"
             vga_base: 0x4000_0000
         }
         log_dir:   $"{root_dir}/log"
         adr_hsync: !{ {vga_base} + 0x10 }

     They are seen from the object that states the block and from every
     object inside it, below the block (H-23).
     shown by: own-keys

H-44 THEY ARE NO ENTRIES. The block is no part of the tree: whoever reads
     the tree never meets it. A reader that refuses unknown keys needs to
     know none of them.
     shown by: own-keys

H-45 AN ENTRY OF THE OBJECT STANDS BEFORE A GIVEN KEY of the same name.
     shown by: own-keys

H-46 'given' IS THE LANGUAGE'S WORD AT EVERY DEPTH. 'given: 5',
     without braces, is a fault; a second block, or 'given.x: ...',
     describes further given keys (H-8). No key can be called 'given'
     unless it is quoted. 'private', the earlier word, is a key like any
     other since 2026-12-20.
     shown by: own-keys, paths

H-75 THE GIVENS OF A TEXT ARE ITS SYMBOL TABLE, and a caller may hand
     symbol tables to a parse (ruled 2026-12-20: "parsers can extract
     givens and inject according symbol tables"):

         shared, _ = parse(shared_lines, "shared.conf", {"OS.WINDOWS"})
         document, fault_list = parse(lines, "x.conf", {"OS.WINDOWS"},
             given=[givens(shared), symbol_table({"test": "test-a.py"})])

     'givens(document)' is the outermost 'given { }' block, read for the
     variants the text was read for, and THE VARIANTS IT DECLARES (H-70):
     a text that hands its givens on hands its declaration on, so that
     'setup.conf' declares once for every text read with its givens.
     None, the text states no block and declares nothing. A handed-in table
     is looked at AFTER every object of the text: its keys stand before
     the text, and a key of the text of the same name stands before
     them. No table is part of the tree. A name found nowhere says that
     the tables were looked at too. The text stays cooked: what it is
     read with is the receiver's act (section 1), as the variants are.
     The reference only, for now.
     shown by: symbol-tables


11 FAULTS
______________________________________________________________________________

H-47 FAULTS ARE VALUES. The reader collects them, recovers at the next
     line, and finishes: a text with four mistakes reports four. Where
     the line closes an object after the fault, the reader recovers at
     that brace: 'a { c++: 1 }' is one fault, not two. What HOCON would
     read as one unquoted string is one fault, named whole: 'a: xx 1'
     says 'a string is written in double quotes: "xx 1"'.
     shown by: faults, unclosed; TEST/test-parser-stress.py one-fault

H-48 A FAULT IS: its kind, the file's name, its position (H-7), its
     message. The kinds are SYNTAX (the text does not parse) and REFUSED
     (a form that does not exist here, section 9).
     shown by: faults, refused

H-49 A VALUE WITH A FAULT IN IT IS NO VALUE: its entry is absent from the
     tree. Nothing is guessed in its place.
     shown by: escapes, range, template, derived

H-50 NO TEXT MAKES THE READER HANG OR RAISE.
     shown by: fuzz (3000 edited texts), unclosed

H-68 NESTING IS BOUNDED BY MEMORY, NOT BY A CALL STACK. Every parser
     keeps its own stack of what it reads -- objects, lists, an
     expression's brackets and signs -- and calls no function of its kind
     (ruled 2026-12-20). Where a language's own calls stand on the heap
     (Erlang, Go, Guile, Haskell, Perl, Prolog), its parser may call
     itself.
     shown by: structure (1000 levels, every parser); TEST/
     test-parser-stress.py deep (10 000 levels under a limit of 100
     frames, the reference -- of
     objects, lists, expressions, names, relations and variant sections)

H-82 READING TAKES TIME IN PROPORTION TO THE TEXT, within the range a
     configuration can have. No mechanism of the parser is paid for again
     per entry. The stress page holds the mechanisms in EQUIVALENCE CLASSES
     -- one class per mechanism whose cost may grow with one dimension of
     the text:

       size       entries, members of one object, paths into one, keys
                  stated twice, a list's items, a string's characters,
                  faults
       depth      objects, lists, both, an expression's brackets and
                  signs, a name far down, never closed; a list relation,
                  a section, a section adapting every level, a key naming
                  its general value -- all 10 000 levels down
       relations  a chain of expressions, of templates; list relations
                  on one list; names found nowhere; names looked up 200
                  levels down; one expression of n names, of n lines,
                  never closed; one template of n names; given keys
       variants   sections at one level; one section adapting n keys, or
                  n keys nowhere stated; a chain of variant relations; n
                  keys naming their general value; n variants declared

     Each class is read big ('scale', 'deep', 'relations', 'variants'):
     it ends. In 'growth' each is read at n, 2n, 3n and 4n -- up to 400
     entries, up to 40 levels of nesting -- and the SLOPE IS CONSTANT:
     what a further unit costs, counted in executed instructions of
     Python, differs from the whole by less than 5 % at every step (a
     purely quadratic parse: by 40 %). Measured 2026-12-22: by less than
     1 %. BEYOND THAT RANGE NOTHING IS CLAIMED.
     WHAT IS NOT COUNTED: work a C function does inside one instruction of
     Python, such as a regular expression. There the slope says nothing,
     and only the bounds of 'scale' hold: 30 s for each big text. A
     string's characters are read by C alone; that class is left out of
     'growth' and held by a coarse bound, 1 000 000 characters within 1 s
     (measured 2026-12-22: 0.006 s). The sixteen others are held to the
     reference by their GOOD files, not by this page.
     shown by: stress 'scale', 'deep', 'relations', 'variants', 'growth'


12 USING IT, AND ENFORCING STRUCTURE
______________________________________________________________________________

USING IT. One call reads a text; the caller then walks the tree. In the
reference (Python); every other implementation offers the same under its
own names:

    from hwut.hwucon import parse, as_unsigned64

    with open("rig.conf", "rb") as stream:
        document, fault_list = parse(stream, "rig.conf")

    for fault in fault_list: print(fault)        # 'rig.conf:3:10: SYNTAX: ...'
    entry: document.get("adr_hsync")            # None, the key is absent
    entry.node.value                             # the value
    entry.key_position, entry.node.position      # where it stands (H-7)
    entry.node.form                              # '!{ {vga_base} + 0x10 }',
                                                 # None for a plain value
    as_unsigned64(entry.node.value)              # the unsigned reading (H-34)

    ObjectNode   position, entry_list            get(key) -> Entry | None
    Entry        key, key_position, node
    ScalarNode   value, position, form           str | int | float | bool | None
    ListNode     item_list, position

H-51 THE CALLER DECIDES WHAT A FAULT MEANS FOR HIM. The reader hands back
     the tree it could read AND the faults (H-47); it refuses nothing by
     itself. A caller that needs a clean text checks that the list is
     empty.
     shown by: faults

ENFORCING STRUCTURE. The language knows no key and no type of a key: every
text that follows the grammar reads. Which keys may stand where, of which
kind, is the RECEIVER'S law, and he enforces it on the tree:

    - walk the tree; for each entry, look its key up in his own table of
      what may stand in this object;
    - an unknown key, a value of the wrong kind, a missing key: a fault of
      HIS, at the position the tree carries (H-7), so that his message
      points into the text as the reader's do;
    - keys of a 'given' block never reach him (H-44).

hwut does exactly this for its own files ('engine/orchestrator/
exploration/validator.py': "VOCABULARY: unknown key 'root_dir'").

H-52 NOTHING GENERIC FOR THIS EXISTS YET: no schema text, no checker in
     the library. Whether structure is stated in a HWUCON text of its own
     (a schema), and what that text may say, is OPEN (section 14, o-5).
     shown by: NONE


13 BUILT 2026-12-19: WHAT CHANGED, AND THE CONVERTER
______________________________________________________________________________

THE RECORD, no rule of its own (section 0): what a text written before
this date needs.

Ruled by Frank-Rene on 2026-12-19 and built (intend/61 o-10):

    only ':' binds; '=' is refused                         H-11
    only ',' and the line's end separate                   H-10
    'null' alone; 'true' / 'false' alone                   H-17, H-18
    a ':' with no value is a fault                         H-12
    a bare key is HOCON's unquoted text                    H-20
    a dot in a bare key is a path; members are described,
    never overwritten                                      H-8, H-9
    a name in braces is written as its key is written      H-22
    'a: 1//c' is 1 and a comment                           H-13

A TEXT WRITTEN BEFORE was rewritten by a converter, 'convert.py': 580
files of hwut's own tree on 2026-12-19. It went on 2026-12-27: no text of
the old spelling was left, and it did not know the variant sections that
came after it ('@OS.WINDOWS { }' it would have put into quotes). A text
of the old spelling is rewritten by hand, by the list above; the parser
names each place.


14 RULINGS, AND WHAT IS STILL OPEN
______________________________________________________________________________

THE RECORD, no rule of its own (section 0).

What was open while this was written, as it was ruled; o-5 and o-13 stand
open. Every rule above is shown by a test but H-52, which says what does
not exist.

o-1 .. o-3  RULED 2026-12-19 and built: a comment marker ends a key as it
     ends a value (H-13, H-20); a name is written as its key is written
     (H-22); a key in three quotes and an empty key are faults (H-20).

o-4  MERGING TWO TEXTS is no part of the language (H-3, H-8). Whoever
     reads two files merges two trees himself. SHARING NAMES is built
     (2026-12-20, H-75): one text's givens handed to another's parse. A first
     thought of Frank-Rene's, 2026-12-19: "a symbol table might be shared
     by AST walkers" -- the texts stay apart, and those who walk them
     share what names mean.

o-5  NOT HERE YET, for a life outside hwut: a conformance suite that runs
     without hwut (texts in, the expected tree and faults out); packages
     per language; editor colouring; a schema (H-52).

o-6  RULED 2026-12-19: a brace after a key binds with or without ':'
     (HOCON does both); '!"..."' stands -- A RELATION IS NO OPERATION
     (section 1); the tree moved in one cut, by the converter.

o-7  RULED 2026-12-20: 'hwut.renovate' does not call the converter.
     "hwut 1.0 hat mit hwucon nichts zu tun": renovate carries hwut 1.0's
     words into hwut 2.0's; the converter carries a text of the earlier
     spelling into HWUCON's. Two jobs, two tools.

o-8  RULED 2026-12-20 and built (section 15): 'hwucon.to.<name>' and
     'hwucon.from.<name>', <name> one of json, toml, xml, hocon. 'to'
     writes the cooked value; a text that does not convert writes nothing;
     what a format does not cover is an error naming the command line
     option that helps. They stand in this directory alone.

o-9  RULED 2026-12-20 and built (H-40): 'include' bare is refused, with a
     message naming the quotes; '"include"' in quotes is a key like any
     other, as HOCON has it. A JSON or TOML key 'include' needs no option
     any more.


o-10 RULED 2026-12-20 and built (section 16): 'modulators' became
     VARIANTS ("variants ist viel besser, das ist das was ich aus der SW
     entwicklung kenne"); the text declares them in namespaces, the
     caller names a set, one per namespace; a section inside a section
     refines; a section replaces member by member (m-1 as built); a bare
     '@WINDOWS' is no section (the base namespace is mandatory, o-1 (a) of
     the request); the parse says which named variants applied, the
     caller warns ("das triggered").
     RULED 2026-12-21: a variant adapts what stands ("a variant may only
     adapt things that are already there"), and an object in a section
     adapts the members it names (o-10 m-1 widened, (a)): H-73.

o-11 RULED 2026-12-21 and built (section 17): relations -- the list
     relation '~[ ]', a section's key naming its general value, the
     variant relation '@A.X : @A.Y'; order belongs to lists (H-81);
     'private' is a key like any other.

o-12 RULED 2026-12-21 and built in all seventeen: an expression is
     written '!{ ... }', over as many lines as it needs (H-37); '!"..."'
     (o-6) is refused and converted. HOCON's '${...}' is NOT taken up: the
     same characters would mean another thing (a lookup through the whole
     document and the environment) -- strings stay '$"..."', lists
     '~[ ... ]'.

o-13 OPEN (2026-12-21): WHERE THE RECORD AND THE RELATIONS STAND. Section 0
     opens the file with one whole text, and 6, 8, 13, 14 say at their head
     what they are (T-20). Two moves are NOT made, and both wait on a
     ruling: the record (13, 14) to the back, and the four relations into
     one part beside each other. Either renumbers 15, 16 and 17, which
     seven places outside this file cite BY NUMBER -- among them
     'auxiliary/RATIONALE-command.txt', which is append-only. The remedy,
     if the moves are wanted: those places cite the H-number instead, as
     'grammar.txt' already does, and the numbers are then free to move.


15 TO OTHER FORMATS AND BACK
______________________________________________________________________________

    bin/hwucon.to.<name>   [options] [<file>] [-o <file>]   HWUCON -> <name>
    bin/hwucon.from.<name> [options] [<file>] [-o <file>]   <name> -> HWUCON

    <name>: json, toml, xml, hocon, csv. The text comes from <file> or the
    standard input; the result goes to the standard output or to '-o'.

H-60 'to' WRITES THE COOKED VALUES (H-1): every template filled, every
     expression computed, the 'given' blocks gone, comments gone. It is
     the way a HWUCON text reaches a tool that does not know the language.
     shown by: formats 'to'

H-61 ALL OR NOTHING. A text with a fault, or holding one thing the other
     format does not cover, writes NOTHING: exit 1, and on the standard
     error one 'error: <where>: <what>' per reason, below it '=> <option>'.
     Exit 2: the command line is not understood. No half tree ever
     reaches a pipeline.
     shown by: formats 'to-refused', 'usage'

H-62 WHAT IS NOT COVERED IS REFUSED, NAMING THE OPTION THAT HELPS. No
     converter guesses. The options, each offered only by the face whose
     format has the construct:

     to.json     --big-integer=number|string    an integer beyond +-2**53,
                                                which readers holding
                                                doubles round
     to.toml     --null=omit|string             TOML has no null
     to.xml      --unwritable=drop|mark         a character XML 1.0 admits
                                                nowhere
     to.hocon    (none: a cooked text is HOCON)
     to.csv      --null=empty|string            CSV has no null
                 --root=<key>                   the table to write, where
                                                the text states several keys
                 --row-name=<column>            elements with names: the
                                                column for the names
                 --delimiter=comma|semicolon|tab
     every to    --variant=<NAMESPACE>.<NAME>   a variant section: read
                 --variant=none                 for the variants named, or
                                                for none (H-74)

     from.json   --duplicate=first|last         a key twice in one object
                 --root=<key>                   a document that is a list
                                                or one value
                 --big-integer=float|string     an integer beyond 64 bits
                 --non-finite=null|string       inf, nan
     from.toml   --date=string                  a date or time
                 --non-finite=null|string
     from.xml    --non-finite=null|string
     from.hocon  --include=key|comment          'include "f"': written
                                                'include_1: "f"', or kept
                                                as a comment
                 --substitution=relation|value  '${path}' (H-64)
                 --unresolved=string|omit       '${path}' of no key in the
                                                text: HOCON asks the
                                                environment, here the
                                                receiver's act (section 1)
                 --append=value                 'key += item'
                 --duplicate=last               a key stated again
                 --root, --big-integer, --non-finite as from.json
     from.csv    --root=<key>                   the name of the table (H-89)
                 --integer=<column>,...         the cells of these columns
                 --float=<column>,...           are no strings
                 --boolean=<column>,...
                 --empty=null                   an empty cell of such a
                                                column
                 --delimiter=comma|semicolon|tab
                 --big-integer, --non-finite as from.json
     every from  --key <old>=<new>              a key no text states: the
                                                empty key (H-20)
                 --control=drop|keep            a control character in a
                                                string: no escape spells it;
                                                a carriage return only
                                                drops -- kept, it would end
                                                the line (H-67)
     shown by: formats 'to-refused', 'from-json', 'from-toml',
               'hocon-refused', 'keys'

H-63 'from' WRITES WHAT READS BACK. Every 'hwucon.from.<name>' parses the
     HWUCON it wrote and compares the tree with the one it was given; a
     difference is exit 3, said as a defect of the converter, and nothing
     is written.
     The order of an object's keys is not compared: it means nothing (H-81).
     shown by: formats 'round' (to <name>, from <name>: the same values)

H-88 'from' FOLDS. Elements of ONE KIND are written as a folded table
     (section 18), whatever format they came from. An object or a list is
     folded where
       - it holds two elements or more, each an object of two members or
         more,
       - all of them have the SAME keys: one that is missing is never filled
         with 'null', for absent and null are different trees,
       - no cell is an object, and no comment stands inside an element,
       - each row takes one line of 79 columns. The cells of a column stand
         below each other where that fits too.
     The columns stand in the order of the first element. Where a cell is a
     relation ('from.hocon'), every element must have that order: a relation
     sees what stands before it. 'to.hocon' folds nothing: HOCON has no table.
     In a program: 'plain.written(tree)', with 'width=None' for rows of any
     length and 'fold_f=False' for none.
     shown by: formats 'fold'; tables 'folded'

H-89 A CSV DOCUMENT IS A FOLDED TABLE, always, one row or none included. Its
     first line names the columns; '--root' names the table, for the document
     does not. A CELL IS TEXT, unless the caller names its column (ruled
     2026-12-23): NOTHING IS GUESSED, '01067' stays "01067".

         hwucon.from.csv --root=place --integer=id place.csv

         id,zip,city             place [ id, zip, city ]: [
         1,01067,Dresden             [ 1, "01067", "Dresden" ]
         2,89073,Ulm                 [ 2, "89073", "Ulm"     ]
                                 ]

     'to.csv' writes the elements of one key, all with the same keys. A string
     and a number look alike there: who reads it back names the columns again.
     shown by: formats 'from-csv', 'csv-refused', 'to-csv'

H-64 HOCON's '${path}' AS A RELATION. '--substitution=relation' writes
     '$"...{name}..."' where every key named holds a string, '!{ {name} }'
     where the value is one integer key alone -- the name the shortest
     that finds the key by H-23. A key below, a key hidden by a nearer one,
     a list, an object, a float or a boolean has no relation: refused,
     naming '--substitution=value', which writes the value it has.
     shown by: formats 'hocon-relation', 'hocon-value'

H-65 WHAT 'from.hocon' CARRIES WITHOUT A WORD: '=' reads ':'; an unquoted
     string gets its quotes ('10 seconds' is "10 seconds"); values side by
     side are joined; '\uXXXX' is its character; a text in three quotes
     is the string it holds; the braces around the document go; a later
     block of an object describes further members (H-8). COMMENTS STAY
     with their entries, a blank line before an entry stays one; comments
     inside a list and the columns of the text do not.
     shown by: formats 'from-hocon'

H-66 THE XML DOCUMENT is this directory's own, since XML has neither
     objects nor lists nor types: '<hwucon>' of '<entry key="...">', each
     holding one of <string> <integer> <float> <boolean> <null/> <object>
     <list>. 'hwucon.from.xml' reads this document and no other: an XML
     document of another shape has no one tree.
     shown by: formats 'from-xml'

TOML WRITES of every object its values first and its tables after: the
same values come back, in TOML's order ('round'). JSON, TOML and XML carry
no comments here: 'to' cooks them away, and the readers of JSON and TOML
at hand give none.

'hwucon.from.hocon' reads HOCON as HOCON defines it, where 'yes' is a
string. It is no reader of hwut's EARLIER SPELLING (section 13), which
took 'yes' for true and two entries on a line without ','.

NOT DONE HERE, because it lies outside this directory: the faces are not
on hwut's PATH ('hwut/bin'), not in the package ('adm/packaging/build.py'
lists 'hwucon/' file by file), and this directory's tests link no feature
of 'HWUT_ROOT/REQUIREMENTS'.


16 VARIANTS
______________________________________________________________________________

Ruled by Frank-Rene Schaefer, 2026-12-20: "attributes that open sections
... become capitals"; "The caller of the hwucon-parser may set a [variant]
... [it] does not appear in the AST, but the modified AST appears as
modulated"; "'@' is perfect"; the declaration 'variants [ ... ]' beside
'given { }', so that "typos can be caught"; a base namespace for every
variant, "relative mutuality"; "a namespace may be used on several
levels"; "variants ist viel besser"; the parse reports what "triggered".

    variants [ @OS [ WINDOWS, LINUX, MACOS ] ]
    env { PYTHON:  "python3"
          command: $"{PYTHON} -m hwut"
          @OS.WINDOWS { PYTHON: "python" } }

          read for OS.WINDOWS:   env { PYTHON: "python",  command: "python -m hwut" }
          read for OS.LINUX:     env { PYTHON: "python3", command: "python3 -m hwut" }
          read for no variant:   the same

H-70 A TEXT DECLARES ITS VARIANTS, once, at its outermost level, before
     the sections that name them:

         variants [
             @OS        [ WINDOWS [ 10 [ SERVER, DESKTOP ], 11 ], LINUX ]
             @TRANSPORT [ TCP, UDP, CAN ]
         ]

     A tree of names: '@' before each NAMESPACE, its members bare, each
     optionally followed by the list of its own. A name is capitals,
     digits and '_' -- '10' is a name, not a number. 'variants' is a word
     of the language at every level, as 'given' is: it never reaches the
     tree; a key of that name carries quotes. A declaration handed in with
     the givens of another text counts as the text's own (H-75).
     Faults: a name in lower case, a namespace without '@' or without
     members, a member with '@', a name declared twice, 'variants'
     twice, below the outermost level, or without '[ ]'.
     shown by: variant-faults

H-71 A SECTION NAMES A DECLARED VARIANT WITH ITS NAMESPACE:
     '@OS.WINDOWS { ... }', '@OS.WINDOWS.10.SERVER { ... }'. Its namespace
     is its path without the last name. Any object may hold sections, at
     any depth -- an object in a list, a 'given' block -- and A NAMESPACE
     MAY SERVE ON ANY NUMBER OF LEVELS. AT ONE LEVEL (one '{ }') ALL
     SECTIONS SELECT WITHIN ONE NAMESPACE, each named once: at most one of
     them applies, and no order between siblings exists. A section states
     keys of its own object, each one name: a path ('a.b') and 'given'
     are faults. Faults also: an undeclared variant ('@OS.WINDOWS.12'
     names the declared siblings), a bare '@WINDOWS' (it names
     '@OS.WINDOWS' where that is declared), two namespaces or one name
     twice at a level, a key the object does not state (H-73).
     shown by: variants, variant-faults

H-72 A SECTION INSIDE A SECTION REFINES: it applies where both are named
     -- a conjunction. Inside '@OS.WINDOWS', the next level selects within
     'OS.WINDOWS' ('@OS.WINDOWS.10') or within another namespace
     ('@TRANSPORT.TCP'). A section of the same base whose path does not
     continue the one around it can never apply and is a fault:
     '@OS.LINUX { @OS.WINDOWS.10 { } }'.
     shown by: variants, variant-faults

H-73 THE CALLER NAMES THE VARIANTS the text is read for -- a set, AT MOST
     ONE PER NAMESPACE ("relative mutuality"): 'OS.WINDOWS' and 'OS.LINUX'
     together are refused, by a fault of the kind READING (H-90); 'OS.WINDOWS', 'OS.WINDOWS.10' and
     'TRANSPORT.TCP' lie in three namespaces. A name opens itself only:
     who wants the general and the special setting names both. A name
     the text (or a table handed in) does not declare is refused. A text
     that declares nothing reads as it stands, whatever is named.

         parse(text, file, {"OS.WINDOWS", "TRANSPORT.TCP"},
               triggered=triggered)

     The reader never looks at the system it runs on: the text stays
     COOKED (section 1).
     THE TREE SHOWS THE RESULT, NEVER A SECTION. A VARIANT ADAPTS WHAT
     STANDS (ruled 2026-12-21): every key a section states, its object
     states generally -- a value as a value, an object as an object; a
     key the object lacks, or one of the other kind, is a fault. AN
     OBJECT IN A SECTION ADAPTS THE MEMBERS it names, recursively, and
     leaves the others:

         greeting { x: "Hi", y: "world" }
         @PLACE.HOME { greeting { x: "Hallo" } }
              read for PLACE.HOME:  greeting { x: "Hallo", y: "world" }

     Of every value, the entry of the DEEPEST section that applies stands
     WHERE THE GENERAL ENTRY STANDS -- first stated -- and every general
     statement of it goes. Every relation below that place reads the
     variant's value; a relation above it is a fault as before (H-23). A
     list is a value: adapted as a whole. The reference reads a text with
     a section that applies twice: the first reading finds the sections,
     the second puts each value where it applies.
     'triggered', a set, receives every named variant whose section
     applied somewhere: WHAT A VARIANT THAT APPLIED NOWHERE MEANS IS THE
     CALLER'S (H-51) -- hwut reads every file for its system, and most
     have no section.
     shown by: variants, symbol-tables

H-74 THE FAULTS OF A TEXT ARE THE SAME FOR EVERY READING: a section that
     does not apply is read for its faults.
     'hwucon.to.<name> --variant=<NAMESPACE>.<NAME>' (once per variant)
     or '--variant=none' reads the text for those variants, or for none;
     without the option a text holding a section is REFUSED, naming the
     option -- a section is never written as data. A named variant that
     applied nowhere is a WARNING on the standard error; the exit status
     stays 0. 'hwucon.from.*' writes a key '@OS' of another format in
     quotes: a key.
     shown by: variant-faults; formats 'variants'

IN EVERY PARSER since 2026-12-22. How the variants and the symbol tables are
handed in, and what comes back beside the tree, is said at the head of each
port's module, in the manner of its language. A reading refused (H-73) is one
fault of the kind READING, in every language (H-90).


17 RELATIONS
______________________________________________________________________________

Ruled by Frank-Rene Schaefer, 2026-12-21: "every list a sequence"; a list
relation 'quotes ... we are bounded ..., we only relate, we do not
operate'; "das mit den flags, da stimme ich zu"; a variant relation is
'"y ist so wie x" ... "aber hier ein bisschen anders"'.

A RELATION is a value stated as standing in a relation to values stated
above it. It acts on nothing: the keys it names keep their values, and
it is true before the text is read and after (section 1). Four forms:

    form                written           relates                 rules
    ------------------  ----------------  ----------------------  ---------
    template            $"{root}/log"     strings: filled in      H-21..H-26
    expression          !{ {base} + 0x10 } integers: combined     H-37..H-39
    list relation       ~[ {a}, "x", {b} ] lists: joined          H-76
    variant relation    @OS.MACOS : @OS.BSD { ... }               H-77
                                          a variant: read as
                                          another, then adapted

    base:  ["-Wall"]
    extra: ["-g", "-O0"]
    all:   ~[ {base}, "-O2", {extra} ]      # ["-Wall", "-O2", "-g", "-O0"]
    tool {
        flags:   ~[ {base}, "-c" ]
        retries: 1
        port:    !{ {retries} * 2 }
        @OS.WINDOWS { flags: ~[ {flags}, "/utf-8" ] }
        @OS.BSD     { retries: 3, port: !{ {port} + 1 } }
        @OS.LINUX : @OS.BSD { }
    }
          read for OS.WINDOWS:  tool { flags: ["-Wall", "-c", "/utf-8"], retries: 1, port: 2 }
          read for OS.LINUX:    tool { flags: ["-Wall", "-c"],           retries: 3, port: 7 }

WHAT HOLDS FOR EVERY RELATION:

H-76 A LIST RELATION JOINS LISTS. '~[ ... ]' holds items as a list does
     (section 3); an item '{name}' -- written as its key is written,
     H-22 -- names a key stated above (H-23) that holds a LIST, and stands
     for its items, in their order; any other item is a value as in a
     list. The result is one list, in the order written: A LIST IS A
     SEQUENCE. Nothing is taken out, filtered, sorted or made unique --
     who wants another list states it. '~[]' is the empty list. A name
     that holds no list, or none stated above, is a fault.
     shown by: relations, relation-faults

H-77 A VARIANT RELATES TO A VARIANT: '@OS.MACOS : @OS.BSD { ... }' --
     where OS.MACOS is named, the object reads as it reads for OS.BSD,
     and then as MACOS's own entries say; '@OS.LINUX : @OS.BSD { }'
     reads as BSD does. It relates; it copies nothing and inherits
     nothing (H-3): the text says once what BSD and MACOS share. The base
     is a section of the SAME LEVEL, of the SAME NAMESPACE, STATED ABOVE
     it -- so relations chain ('@OS.MACOS : @OS.LINUX', LINUX on BSD) and
     never run in a circle. Everything of section 16 holds for both: the
     deepest section wins, a variant adapts what stands (H-73), only the
     variant the caller names counts as triggered. A base not stated
     above at that level, of another namespace, or missing after ':' is
     a fault.
     shown by: relations, relation-faults

H-78 NAMES ARE LOOKED UP ABOVE (H-23), in every form. The one addition:
     IN A VARIANT SECTION, THE KEY AN ENTRY ADAPTS NAMES ITS GENERAL
     VALUE -- '{flags}' in '@OS.WINDOWS { flags: ~[ {flags}, "/utf-8" ] }'
     is the 'flags' the object states generally, as it stands where the
     general key stands (H-73): a relation of the general value reads the
     variant's values below it ('port' above: 3 * 2 + 1). In an object in
     a section the same holds for its members. The general key must be
     stated ABOVE the section; a name of a key stated below it is a
     fault, as everywhere.
     shown by: relations, relation-faults

H-79 THE TREE HOLDS WHAT A RELATION YIELDS: the string, the integer, the
     list -- beside the text as written ('form' of the node), for whoever
     asks where a value came from. Every item of a joined list keeps the
     position where it was stated. The formats of section 15 write the
     value: 'all: ["-Wall", "-O2", "-g", "-O0"]'.
     shown by: relations (positions)

H-80 THE FAULTS OF A RELATION ARE THE FAULTS OF ITS PLACE: they are said
     where the relation is written, the same for every reading (H-74) --
     a section that does not apply is read for its faults, its base and
     its names too. A relation that fails yields no value: the key is
     missing, as for any faulty value.
     shown by: relation-faults

IN EVERY PARSER since 2026-12-22. 'hwucon.from.*' writes no list relation: a list
from another format is a list.


18 FOLDED TABLES
______________________________________________________________________________

ELEMENTS OF ONE KIND, THEIR KEYS WRITTEN ONCE: the columns stand behind the
key, a row holds a value for each (Frank-Rene's idea, 2026-12-23).

    address [ street, house_number, zip, country ] {
        "Heinz": [ "Normalstreet", 5,    89123, "West Carolina" ]
        "Otto":  [ "Otherstreet",  4711, 64021, "East Cologne"  ]
    }

    person [ name, parents, profession ]: [
        [ "Gerald", "Erwin&Marry",  "Comedian"    ]
        [ "Claire", "Klaus&Martha", "Book Writer" ]
    ]

H-85 A FOLDED TABLE READS AS WRITTEN OUT. The first is the object

         address { "Heinz" { street: "Normalstreet", house_number: 5, ... }
                   "Otto"  { street: "Otherstreet",  ...                  } }

     the second the list of three-membered objects. THE TREE KNOWS NO TABLE:
     what asks it cannot tell which form was written, and every rule above
     holds as for the form written out:
       - A COLUMN IS A KEY, written as a key: in quotes where it must be, a
         dot in a bare one a path (H-9). The name of a row too.
       - A CELL IS ANY VALUE, relations included. '{name}' in a cell sees
         the cells before it in its row, and what stands above (H-23).
       - Rows, cells and columns are parted by ',' or the line's end (H-10).
         A row may run over several lines.
       - A table under a key that holds an object describes FURTHER MEMBERS
         of it (H-8): a second table may add columns to the same rows.
       - A CELL'S POSITION IS ITS OWN, as its key's: a fault points at the
         cell, not at the column.
     A row holds AS MANY CELLS AS THERE ARE COLUMNS. A cell that holds nothing
     is written 'null' (H-17), and reads as null: absent and null are
     different trees. A table has at least one column.
     The columns state names, no types.
     shown by: tables 'reads', 'positions', 'random'

H-86 A VARIANT REACHES A CELL AS IT REACHES ANY VALUE: from outside, by the
     names of its table, its row and its column (H-73):

         @OS.WINDOWS { address { "Heinz" { zip: 1 } } }

     The cell is adapted where it stands; a cell behind it that names it reads
     the adapted value. In a section a table may be written too, and adapts
     the cells it holds. The rows of a list have no names: a list is a value,
     adapted as a whole.
     BETWEEN THE BRACES OF A TABLE STAND ROWS ONLY: a section there, or in a
     row, is a fault that names this form.
     shown by: tables 'variants', 'random'

H-87 ONE MISTAKE IN A TABLE IS ONE FAULT, and the rows behind it are read. A
     column that is none -- stated twice, no path, 'given', 'variants' or
     'include' without quotes -- is said once, in the head; a row whose ']' is
     missing ends where the next begins. 'choices [ "a", "b" ]', a list whose
     ':' was forgotten, is told so.
     shown by: tables 'faults', 'mutated'

ALL SEVENTEEN IMPLEMENTATIONS READ TABLES (2026-12-25, intend/67 T-3): each
port answers the page 'test-tables' of 'hwut/support/test_writing/python/TEST'
-- 'reads', 'variants', 'faults' -- by link, and so reads what
'hwucon.from.*' folded (H-88). The faults are the reference's, word for word.
     shown by: the page 'test-tables' of every port
The work per row is constant.
     shown by: tables 'growth'
