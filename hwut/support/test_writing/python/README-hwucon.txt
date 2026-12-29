==============================================================================
hwucon -- THE SPECIFICATION LANGUAGE
==============================================================================

THE LANGUAGE IS STATED IN 'hwut/hwucon/': 'grammar.txt' for what a text
looks like, 'README.txt' for what it means, rule by rule (H-n), each rule
with the test that shows it. Where this file and those two differ, THEY
HOLD (ruled 2026-12-19). This file stays as the page of the Python parser
and of hwut's own use of the language; its section numbers are what the
feature texts point to.

A HWUT specification is written in a subset of HOCON. This file states the
subset: what it admits, what it refuses, and what each form means. It is
support for WRITING TESTS, given to every language HWUT supports. The Python
implementation stands in 'hwut/hwucon/parser.py', where hwut reads its
own specifications; 'hwucon.py' here hands it on to tests. The GOOD files
in 'TEST/' are the description the other ports are measured against.

A specification is COOKED, NOT COOKING: it states values, it does not
compute them. What needs explaining is explained in a comment:

    timeout_sec: 18000             # 5 hours: 5 * 60 * 60 seconds

Two forms take values from keys stated above -- a template fills in strings
(section 2.2), an expression combines integers (section 3.1) -- because they
show a STRUCTURE the reader would otherwise have to guess: that a hundred
paths share one root, that two addresses are offsets of one base.

The parser depends on nothing but the standard library and names no engine
type. It hands back an ANNOTATED TREE -- every key, every value and every
block carrying its position in the file -- and a list of faults. It never
raises.


1  THE GRAMMAR
______________________________________________________________________________

    document:    entry*
    entry:       key ":" value
                | key ":"? object
    key:         path | string
    path:        bare-key ( "." bare-key )*
    value:       object | list | string | number | boolean | nothing
                | template | expression

    object:      "{" ( entry ( separator entry )* )? "}"
    list:        "[" ( value ( separator value )* )? "]"
    separator:   "," | line break

ONLY ':' BINDS: a binding states, it does not assign; '=' is refused. A
comma and the line's end separate; a blank never does:

    choices: ["one", "two"]        a: 1, b: 2
    choices: ["one" "two"]         <- refused: after an item stands ','

A brace directly after a key binds without a sign, as in HOCON:

    caps { timeout_sec: 30 }       caps: { timeout_sec: 30 }

A DOT IN A BARE KEY IS A PATH (HOCON): 'caps.timeout_sec: 30' states the
member 'timeout_sec' of 'caps'. A later line describes FURTHER members of
an object that stands; a member stands once ('a: 12' then 'a: 13' is a
fault). A file name as a key carries quotes: '"test-gen.c" { }'. The full
grammar: 'hwut/hwucon/grammar.txt'.


2  STRINGS CARRY QUOTES
______________________________________________________________________________

    title:   "parser"              choices: ["one", "two"]
    pype:    "strip.pype"          app:     "sub/dir/test.py"

Real HOCON admits the unquoted string and pays for it: an unquoted value
runs to the end of the line, so a comment marker ends a value, two entries
cannot share a line without ambiguity, and 'yes' is a boolean while 'yes
please' is a string. Here a bare token is a boolean, a number, or a spelling
of nothing ('null') -- and it ends at a blank. Anything else is a string
and carries quotes.

What quotes preserve, that nothing else can:

    a: "not # a comment"           the marker is content
    a: "x = y"                     the binder is content
    a: "make %.exe"                the blanks are content

Inside a string, '\n', '\t', '\"' and '\\' are the escapes, and there is
no other: '\q' is a fault, and so is the backslash of '"C:\data"'. A
backslash is written '\\'.

A TEXT OF SEVERAL LINES stands between three double quotes:

    doc: """
        Routes a burst of frames and prints them in the order they
        leave.
        """

It is taken as written -- no escape is resolved, a quote and a comment
marker are content -- and laid out as a docstring is: the indentation
common to its lines is removed, blank lines at its beginning and end are
dropped. It ends at the next three double quotes; one that never closes
is a fault.

2.2  TEMPLATES

A string after '$' FILLS IN the strings of keys stated above:

    root_dir: "/opt/rig"
    log_dir:  $"{root_dir}/log"            reads "/opt/rig/log"
    doc:      $"""
        Logs go to {log_dir}.
        """

Between the braces stands a KEY and nothing else. It is looked up from the
innermost object outwards, among the keys stated ABOVE it in the same file;
nothing is inherited, nothing comes from elsewhere. The key must hold a
string: '{n}' of an integer is a fault (an expression, section 3.1, computes
with integers). '{{' and '}}' are one brace each; a lone brace is a fault.

A text of several lines is laid out first, then filled: the indentation is
the template's, never the filled-in values'.

The value is the filled-in string. Where the specification is shown,
'hwut.config.show' prints it, and '--provenance' adds the form as written.

2.3  GIVEN KEYS

A key that exists only to be named by templates and expressions stands in
a 'given' block:

    given {
        root_dir: "/opt/rig"
        vga_base: 0x4000_0000
    }
    log_dir:   $"{root_dir}/log"
    adr_hsync: !{ {vga_base} + 0x10 }

The keys of the block are seen from the object that states it and from
every object inside that one, below the block -- as any key above is. They
are NO ENTRIES of the object: whoever reads the tree never meets them, so
no consumer has to know them. An entry of the object stands before a
given key of the same name.

'given' is the dialect's word at every depth (before 2026-12-20:
'private'): no key and no choice of a test can carry that name. 'given:
5', without braces, is a fault; a second block, or 'given.x', describes
further given keys.

A KEY may stand bare -- a key is not a value. A bare key follows HOCON's
unquoted text: a blank inside belongs to it; '$ " { } [ ] : = , + # ` ^ ?
! @ * & \' and '//' end it. A key holding one of those, or a dot that is
no path, carries quotes:

    timeout_sec:     1             bare
    "test-gen.c":    1             a file name
    "test-a.py two": 1             a target naming a choice


3  NUMBERS
______________________________________________________________________________

    decimal     42      -0.12     +7e212     6.02e23     .5
    hexadecimal 0xDEAD_BEEF        0XFF
    binary      0b0111_11_01
    octal       0o3124
    roman       0rIV    0rMCMLXXXIV          -0rX

'_' is a VISUAL HELPER: it may stand anywhere between digits, and it enters
no value. It may not begin or end the digits, and two in a row are refused.

A SIGN MAY STAND APART from its digits, in any radix:

    timeout_sec: - 0.12            reads as -0.12

The roman form is the strict one: 'IIII' and 'VX' are refused, 'IV' and
'MCMLXXXIV' are read.

There is NO ARITHMETIC on a bare value. '5 - 1' is not four; it is the
number five followed by '-', and the fault says so: "expected a key, found
the operator '-'". Where a computation shows structure, section 3.1 states
it in quotes.

What spells no number in any radix is a string, and carries quotes: '1.2.3'
is a version, '0x' is a fragment, '0b012' is not binary.

EVERY INTEGER IS 64-BIT SIGNED. A decimal outside -9223372036854775808 ..
9223372036854775807 is a fault. Hexadecimal, binary and octal spell a 64-bit
PATTERN, read in two's complement: 0xFFFF_FFFF_FFFF_FFFF is -1, and a pattern
of more than 64 bits is a fault. Where a consumer needs the unsigned reading,
each port offers one ('as_unsigned64'; Fortran and bash hand back decimal
text). A float beyond the range of a double is a fault, never Infinity.

3.1  EXPRESSIONS

A string after '!' COMPUTES an integer:

    vga_base:  0x4000_0000
    adr_hsync: !{ {vga_base} + 0x10 }
    adr_vsync: !{ {vga_base} + 0x14 }

'+', '-', '*' and parentheses, over integer literals of any radix and keys
of integers stated above (looked up as a template's are). There is NO
DIVISION and no float. Every step stays inside the 64-bit signed integers;
one that leaves them is a fault.


4  BOOLEANS AND NOTHING
______________________________________________________________________________

    true    false    null

One spelling each. 'yes', 'no', 'nil', 'none' and 'nihil' are refused with
the word to write (a 'NO' that means Norway is a string, in quotes). A ':'
with no value is refused: nothing is written 'null'.

    analogy: null                  analogy: nihil   <- refused: write null

What NOTHING means is each key's own affair, and the parser decides none of
it. In a HWUT specification, a key bound to nothing switches a feature off
where the key has an off, and is refused where a value is required -- see
the exploration component's README.


5  COMMENTS
______________________________________________________________________________

    # to the end of the line        // to the end of the line

A comment may follow a value on the same line. Inside a string, neither
marker means anything.


6  REFUSED, BY NAME
______________________________________________________________________________

    include "other.conf"        a specification refers to nothing
    a: ${outside.value}        outside its own file
    a += "appended"             no accumulation

'include' bare is refused; '"include"' in quotes is a key like any other.

'${...}' is not the template: a template fills in only keys stated above,
in quotes, after '$' (section 2.2).

Each is refused with its own message, saying what does not exist rather
than what was unexpected. The first two are refused for one reason: a
specification is read from the file it stands in, and from nowhere else.

Real HOCON's object merging, value concatenation, path expressions
('a.b.c: 1'), duration and size units ('30s', '4MB') are not here either.
A duplicate key is a fault: the first stands, the second is refused.


7  FAULTS
______________________________________________________________________________

Faults are VALUES, not exceptions. The parser accumulates them, recovers at
the next line, and completes: a file with four mistakes reports four, not
the first.

Every fault carries a position -- the line and column an editor shows. The
positions are those of the text handed in, lines and columns from 1.
Where a specification lives inside a comment block of another language,
hwut reads it out and brings every place back to the file's; that is
hwut's affair ('auxiliary/hwucon_facade.py'), none of the parser's.

    ParseFault(kind, file, position, message)
    E_ParseFault.SYNTAX     the text does not parse
    E_ParseFault.REFUSED    a construct that does not exist here

The engine converts these into its own fault record; this component knows
nothing of that record.


8  WHAT THE PARSER HANDS BACK
______________________________________________________________________________

    parse(source, file) -> (ObjectNode, [ParseFault])

    source          a text, bytes, or a stream ('read()')

    ObjectNode      position, entry_list
    Entry           key, key_position, node
    ScalarNode      value, position, form    str | int | float | bool | None
                                             'form': a template's or an
                                             expression's text, else None
    ListNode        item_list, position

The parser has 'parse' alone for reading (ruled 2026-12-23): it parts the
lines, drops a byte order mark and reads bytes as their mark says.
