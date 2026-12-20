#! /usr/bin/env perl
#
# @hwut {
#     title:      "HOCON parser: subset (A), annotated tree"
#     choices {
#         comments  { features: ["test_writing_support.perl.hocon"] }
#         own-keys  { features: ["test_writing_support.perl.hocon"] }
#         named     { features: ["test_writing_support.perl.hocon"] }
#         binding   { features: ["test_writing_support.perl.hocon"] }
#         paths     { features: ["test_writing_support.perl.hocon"] }
#         derived   { features: ["test_writing_support.perl.hocon"] }
#         escapes   { features: ["test_writing_support.perl.hocon"] }
#         operators { features: ["test_writing_support.perl.hocon"] }
#         range     { features: ["test_writing_support.perl.hocon"] }
#         template  { features: ["test_writing_support.perl.hocon"] }
#         faults    { features: ["test_writing_support.perl.hocon"] }
#         fuzz      { features: ["test_writing_support.perl.hocon"] }
#         numbers   { features: ["test_writing_support.perl.hocon"] }
#         oneline   { features: ["test_writing_support.perl.hocon"] }
#         positions { features: ["test_writing_support.perl.hocon"] }
#         quoting   { features: ["test_writing_support.perl.hocon"] }
#         refused   { features: ["test_writing_support.perl.hocon"] }
#         scalars   { features: ["test_writing_support.perl.hocon"] }
#         structure { features: ["test_writing_support.perl.hocon"] }
#         triple    { features: ["test_writing_support.perl.hocon"] }
#         unclosed  { features: ["test_writing_support.perl.hocon"] }
#     }
#     interactive: true
# }
#
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#______________________________________________________________________________
#
# PURPOSE: The Perl port of 'python/TEST/test-hwut_hocon.py', choice for
#          choice, held against its GOOD files by '.link': the two parsers
#          owe the same tree, the same positions, the same faults -- and, in
#          'fuzz', the same verdict on 3000 mutated headers drawn from the
#          same seed.
#______________________________________________________________________________
use strict;
use warnings;
use FindBin;
use lib "$FindBin::Bin/..";
use Time::HiRes qw(ualarm);
use Hwut::Runner;
use Hwut::Hocon;
use Hwut::DeterministicRandom;
use Hwut::PyText qw(float_repr str_repr);

sub banner { my ($label) = @_; print "\n--- $label ---\n" }

sub lines {
    # RETURN: array ref of SourceLines, 'text' split, offsets applied.
    my ($text, $line_offset, $column_offset) = @_;
    my @text = split /\n/, $text, -1;
    return [map { Hwut::Hocon::SourceLine->new($text[$_], $_ + 1 + ($line_offset // 0),
                                               $column_offset // 0) } 0 .. $#text];
}

#  THE VALUE AS PYTHON'S TEST PRINTS IT: '%r (<type name>)'.
my %TYPE_NAME = (str => "str", int => "int", float => "float", bool => "bool", null => "NoneType");

sub value_repr {
    my ($node) = @_;
    my $kind = $node->kind;
    return "None"                          if $kind eq "null";
    return $node->value ? "True" : "False" if $kind eq "bool";
    return str_repr($node->value)          if $kind eq "str";
    return float_repr($node->value)        if $kind eq "float";
    return $node->value;
}

sub show {
    my ($node, $indent) = @_;
    $indent //= 0;
    my $pad = "    " x $indent;
    if ($node->isa("Hwut::Hocon::Object")) {
        print "$pad\{ at ", $node->position, "\n";
        for my $entry ($node->entry_list) {
            print "$pad  key '", $entry->key, "' at ", $entry->key_position, " ->\n";
            show($entry->node, $indent + 1);
        }
        print "$pad}\n";
    }
    elsif ($node->isa("Hwut::Hocon::List")) {
        print "$pad\[ at ", $node->position, "\n";
        show($_, $indent + 1) for $node->item_list;
        print "$pad]\n";
    }
    else {
        printf "%s%s (%s) at %s\n", $pad, value_repr($node), $TYPE_NAME{$node->kind}, $node->position;
    }
}

sub run {
    my ($label, $text, $line_offset, $column_offset) = @_;
    banner($label);
    my ($document, $fault_list) = Hwut::Hocon::parse(lines($text, $line_offset, $column_offset), "f.hocon");
    show($document);
    print "FAULT $_\n" for @$fault_list;
}

sub test_scalars {
    run("scalars",
        "a: bare\n"
      . "b: \"quoted \\\"x\\\" and \\n\"\n"
      . "c: 42\n"
      . "d: -3.14\n"
      . "e: 1e-6\n"
      . "f: true\n"
      . "g: no\n"
      . "h: make %.exe\n"
      . "i: \"colon-bound\"\n"
      . "j: null\n"
      . "k: nihil\n"
      . "l: \n");
}

sub test_numbers {
    run("decimal, with sign and exponent",
        "a: 42\n"
      . "b: -0.12\n"
      . "c: +7e212\n"
      . "d: 6.02e23\n"
      . "e: .5\n");
    run("the visual helper enters no value",
        "a: 1_000\n"
      . "b: 7_000.5_5\n");
    run("hexadecimal, binary, octal",
        "a: 0xDEAD_BEEF\n"
      . "b: 0b0111_11_01\n"
      . "c: 0o3124\n"
      . "d: 0XFF\n"
      . "e: -0b1010\n");
    run("roman",
        "a: 0rIV\n"
      . "b: 0rMCMLXXXIV\n"
      . "c: -0rX\n");
    run("a sign standing apart from its digits",
        "a: - 0.12\n"
      . "b: + 7\n"
      . "c: - 0xFF\n"
      . "d: - -1.5e3\n");
    run("what spells no number is a string, and carries quotes",
        "a: 1.2.3\n"
      . "b: 0x\n"
      . "c: 0b012\n"
      . "d: 1__0\n"
      . "e: 0rIIII\n"
      . "f: 0rVX\n");
    run("no arithmetic: this language computes nothing",
        "a: 5 - 1\n");
}

sub test_quoting {
    run("quoted: blanks, comment markers and binders are content",
        "a: \"make %.exe\"\n"
      . "b: \"not # a comment\"\n"
      . "c: \"x = y\"\n"
      . "d: \"yes\"\n");
    run("unquoted: refused, and shown in the quotes it wants",
        "a: make\n"
      . "b: strip.pype\n"
      . "c: [one, two]\n"
      . "d: 1\n");
}

sub test_structure {
    run("nesting and key-brace",
        "outer {\n"
      . "    inner: { deep: 1 }\n"
      . "    braced { x: 2 }\n"
      . "}\n");
    run("lists",
        "commas:   [one, two, three]\n"
      . "newlines: [\n"
      . "    1\n"
      . "    2\n"
      . "]\n"
      . "objects:  [ { a: 1 }, { a: 2 } ]\n"
      . "empty:    []\n");
}

sub test_oneline {
    run("two entries, one line, no comma",
        "caps { timeout_sec: 30, network: false }\n");
    run("a quoted value with blanks, beside a following key",
        "a { build: \"make %.exe\", timeout_sec: 5 }\n");
    run("three entries, one line",
        "x { a: 1, b: \"two\", c: { d: 3 } }\n");
}

sub test_comments {
    run("comments",
        "# whole line\n"
      . "a: 1   # trailing\n"
      . "// slashes too\n"
      . "b: 2   // trailing slashes\n"
      . "c: bare value # comment cut\n");
}

sub test_refused {
    run("refused, each by name",
        "include \"other.conf\"\n"
      . "\"include\": \"a.conf\"\n"
      . "a: \${outside.value}\n"
      . "b += appended\n"
      . "d: survives\n");
}

sub test_triple {
    run("several lines: indentation and blank ends go",
        "doc: \"\"\"\n"
      . "    First line.\n"
      . "\n"
      . "      indented more\n"
      . "    last line\n"
      . "    \"\"\"\n"
      . "after: 1\n");
    run("on one line; beside another entry; in a list",
        "a: \"\"\"one line\"\"\", b: 2\n"
      . "c: [\"\"\"x\"\"\", \"y\"]\n");
    run("as written: a quote, a backslash-n, a comment marker",
        "a: \"\"\"says \"no\" \\n # not a comment\"\"\"\n");
    run("never closed: a fault, at its beginning",
        "a: 1\n"
      . "b: \"\"\"open\n"
      . "c: 2\n");
}

sub test_faults {
    run("faults accumulate",
        "a: 1\n"
      . "a: 2\n"
      . "b: \"unterminated\n"
      . "}\n"
      . "c {\n"
      . "    d: 3\n");
    run("a fault inside an object on one line: one fault each",
        "a { c++: 1 }\n"
      . "b { c = 1 }\n"
      . "d { e: 1 f: 2 }\n"
      . "g { h: \${x} }\n"
      . "i { j { k: 1 x } }\n"
      . "l: [1, \${y}, 2]\n"
      . "m: 1 }\n"
      . "n: 2\n");
}

sub test_unclosed {
    run("a list closed by the object's brace",
        "\"\@hwut\" { title: \"B\", choices: [ }\n"
      . "after: 1\n");
    run("a stray character in a list",
        "a: [1, ; 2]\n");
}

my @FUZZ_SEED = (
    "\"\@hwut\" {\n"
  . "    title:    \"T\"\n"
  . "    choices:  [\"a\", \"b\"]\n"
  . "    tolerance { eq_pattern: [\"x.*\"] }\n"
  . "    n:        -1.5e3\n"
  . "    f:        true\n"
  . "}\n",
    "hwut {\n"
  . "    target     { clean: \"./c.sh\" }\n"
  . "    dependency { \"a.py\": [\"b.py one\"] }\n"
  . "    ignore:     [\"x\"]   // comment\n"
  . "    # comment\n"
  . "}\n");

#  WHAT A TYPO IS MADE OF -- the Python test's alphabet, in its order.
my @FUZZ_ALPHABET = ((split //, "{}[]\",=:#/\\\$ \n\t-+.eE0a"), '"""', '${', '//', '+=');
my $FUZZ_INPUT_N  = 3000;
my $FUZZ_BOUND_US = 500_000;

sub mutated {
    # RETURN: string, 'text' edited by one to four random insertions,
    #         deletions and duplications of a short stretch -- the Python
    #         test's edits, draw for draw.
    my ($stream, $text) = @_;
    for (1 .. $stream->next_int(1, 4)) {
        my $i = $stream->next_int(0, length $text);
        my $how = $stream->next_int(0, 2);
        if ($how == 0) {
            $text = substr($text, 0, $i) . $stream->select(\@FUZZ_ALPHABET) . substr($text, $i);
        }
        elsif ($how == 1) {
            $text = substr($text, 0, $i) . ($i + 1 <= length $text ? substr($text, $i + 1) : "");
        }
        else {
            my $j = $stream->next_int(0, length $text);
            $text = substr($text, 0, $i) . substr($text, $j, 5) . substr($text, $i);
        }
    }
    return $text;
}

sub test_fuzz {
    my $stream = Hwut::DeterministicStream->new(4711);
    my %tally  = ("clean" => 0, "with faults" => 0, "hang" => 0, "exception" => 0);
    my %example;
    for (1 .. $FUZZ_INPUT_N) {
        my $text = mutated($stream, $stream->select(\@FUZZ_SEED));
        my $ok = eval {
            local $SIG{ALRM} = sub { die "Hang\n" };
            ualarm($FUZZ_BOUND_US);
            my (undef, $fault_list) = Hwut::Hocon::parse(lines($text), "f.hocon");
            ualarm(0);
            $tally{@$fault_list ? "with faults" : "clean"} += 1;
            1;
        };
        next if $ok;
        ualarm(0);
        if ($@ eq "Hang\n") { $tally{hang} += 1; $example{hang} //= $text }
        else                { $tally{exception} += 1; $example{exception} //= "$@\n$text" }
    }
    banner("$FUZZ_INPUT_N mutated headers");
    printf "    %-12s %d\n", $_, $tally{$_} for ("clean", "with faults", "hang", "exception");
    for my $key (grep { exists $example{$_} } ("hang", "exception")) {
        print "FIRST ", uc $key, ":\n$example{$key}\n";
    }
}

sub test_range {
    run("decimal: the ends of 64-bit signed, and one beyond each",
        "a: 9223372036854775807\n"
      . "b: -9223372036854775808\n"
      . "c: - 9223372036854775808\n"
      . "d: 9223372036854775808\n"
      . "e: -9223372036854775809\n");
    run("hexadecimal, binary, octal: a 64-bit pattern, two's complement",
        "a: 0xFFFF_FFFF_FFFF_FFFF\n"
      . "b: 0x8000_0000_0000_0000\n"
      . "c: 0x7FFF_FFFF_FFFF_FFFF\n"
      . "d: - 0xFFFF_FFFF_FFFF_FFFF\n"
      . "e: 0b1111111111111111111111111111111111111111111111111111111111111111\n"
      . "f: 0o1777777777777777777777\n"
      . "g: 0x1_0000_0000_0000_0000\n"
      . "h: 0o2000000000000000000000\n"
      . "i: -0x8000_0000_0000_0000\n");
    run("float: beyond a double is a fault, never inf",
        "a: 1.7976931348623157e308\n"
      . "b: 1e999\n"
      . "c: -1e999\n"
      . "d: 1e-999\n");
    banner("the unsigned reading");
    my ($document) = Hwut::Hocon::parse(lines("a: -1\n"
                            . "b: 0x8000_0000_0000_0000\n"
                            . "c: 42\n"
                            . "d: 0\n"
                            . "e: 9223372036854775807\n"
                            . "f: 1.5\n"
                            . "g: true\n"
                            . "h: \"7\"\n"), "f.hocon");
    for my $entry ($document->entry_list) {
        my $u = Hwut::Hocon::as_unsigned64($entry->node->value, $entry->node->kind);
        printf "    %s  %s -> %s\n", $entry->key, value_repr($entry->node), defined $u ? $u : "None";
    }
}

sub test_escapes {
    run("the four escapes",
        "a: \"tab\\there\"\n"
      . "b: \"line\\nbreak\"\n"
      . "c: \"say \\\"so\\\"\"\n"
      . "d: \"back\\\\slash\"\n"
      . "e: \"C:\\\\temp\"\n");
    run("no escape: a fault at the backslash, the string refused",
        "a: \"C:\\data\"\n"
      . "b: \"x\\qy\"\n"
      . "c: \"\\u00e9\"\n"
      . "d: \"two \\a and \\b\"\n"
      . "e: \"survives\"\n");
    run("in a key",
        "\"a\\qb\": 1\n"
      . "c: 2\n");
}

sub test_operators {
    run("operator signs are no key",
        "a: 5 - 1\n"
      . "b: 5 - = 1\n"
      . "c: 2 * 3\n"
      . "+: 1\n"
      . "--: 1\n"
      . "d: 4\n");
    run("a delimiter where a key stands",
        ": 1\n"
      . "= 2\n"
      . "e: 5\n");
    run("a key may hold such signs among others",
        "a-b: 1\n"
      . "\"x+\": 2\n"
      . "\"-\": 3\n");
}

sub test_template {
    run("names filled in, from the enclosing object outwards",
        "root: \"/opt/gateway\"\n"
      . "caps {\n"
      . "    log:  \$\"{root}/log\"\n"
      . "    deep: \$\"{log}/deep\"\n"
      . "}\n"
      . "plain: \"{root} stays as written\"\n"
      . "brace: \$\"{{root}} and }}\"\n"
      . "esc:   \$\"\\t{root}\\n\"\n"
      . "list:  [\$\"{root}/a\", \"{root}\"]\n");
    run("several lines: laid out first, then filled in",
        "two: \"x\\ny\"\n"
      . "doc: \$\"\"\"\n"
      . "    head {two}\n"
      . "      tail {{ok}}\n"
      . "    \"\"\"\n");
    run("faults: each at its place",
        "port: 8080\n"
      . "a: \$\"{a}\"\n"
      . "b: \$\"{nowhere}\"\n"
      . "c: \$\"port {port}\"\n"
      . "d: \$\"lone } brace\"\n"
      . "e: \$\"{ root }\"\n"
      . "f: \$\"{open\"\n"
      . "g: \$\"{}\"\n"
      . "h: \$\"{-}\"\n"
      . "\$\"k\": 1\n"
      . "later: \"L\"\n"
      . "i: \$\"{caps}\"\n"
      . "caps { x: 1 }\n"
      . "j: \$\"{caps}\"\n");
}

sub test_derived {
    run("computed from keys above",
        "vga_base:  0x4000_1000\n"
      . "adr_hsync: !\"{vga_base} + 0x10\"\n"
      . "adr_vsync: !\"{vga_base} + 0x14\"\n"
      . "stride:    !\"{vga_base} + 4 * (2 + 1)\"\n"
      . "seconds:   !\"5 * 60 * 60\"\n"
      . "negative:  !\"-(1 + 2) * - 0rIII\"\n"
      . "pattern:   !\"0xFFFF_FFFF_FFFF_FFFF + 2\"\n"
      . "list:      [!\"1 + 1\", !\"{adr_vsync} - {adr_hsync}\"]\n");
    run("the ends of 64-bit signed: reached, and left",
        "max:  9223372036854775807\n"
      . "a: !\"{max}\"\n"
      . "b: !\"{max} + 1\"\n"
      . "c: !\"- {max} - 1\"\n"
      . "d: !\"- {max} - 2\"\n"
      . "e: !\"{max} * 2\"\n"
      . "f: !\"- 0x8000_0000_0000_0000\"\n");
    run("faults: each at its place",
        "text: \"x\"\n"
      . "flag: true\n"
      . "a: !\"10 / 2\"\n"
      . "b: !\"1.5 + 1\"\n"
      . "c: !\"{text} + 1\"\n"
      . "d: !\"{flag} + 1\"\n"
      . "e: !\"{nowhere}\"\n"
      . "f: !\"\"\n"
      . "g: !\"1 +\"\n"
      . "h: !\"(1 + 2\"\n"
      . "i: !\"1 2\"\n"
      . "j: !\"0x\"\n"
      . "k: !\"1 + 1\n"
      . "l: 1\n");
}


sub test_positions {
    my $text = "hwut {\n    title: \"T\"\n}";
    run("plain: as its own file", $text);
    run("offset: same text, region begins at line 40, 3 columns stripped", $text, 39, 3);
}

sub test_ownkeys {
    run("named below; no entry of the object",
        "private {\n"
      . "    root: \"/opt/rig\"\n"
      . "    base: 0x4000_0000\n"
      . "    log:  \$\"{root}/log\"\n"
      . "}\n"
      . "title: \$\"{root} probe\"\n"
      . "hsync: !\"{base} + 0x10\"\n"
      . "caps { deep: \$\"{log}/deep\" }\n");
    run("an entry of the object stands before its private key",
        "private { x: \"private\" }\n"
      . "x: \"entry\"\n"
      . "y: \$\"{x}\"\n");
    run("seen from inside the object only; stated above only",
        "a: \$\"{later}\"\n"
      . "private { later: \"now\" }\n"
      . "inner { private { own: \"mine\" } }\n"
      . "b: \$\"{own}\"\n");
    run("no braces: a fault; a second block describes further keys",
        "private: 5\n"
      . "private { a: \"1\" }\n"
      . "private { b: \"2\" }\n"
      . "c: \$\"{a}\"\n"
      . "d: \$\"{b}\"\n");
}

sub test_named {
    run("in quotes: template, text of several lines, expression",
        "\"shop.sh report\": \"red\"\n"
      . "\"base addr\": 0x20\n"
      . "base: 0x10\n"
      . "a: \$\"{\"shop.sh report\"} failed\"\n"
      . "b: !\"{\"base addr\"} + {base}\"\n"
      . "c: \$\"\"\"\n"
      . "    {\"shop.sh report\"} twice\n"
      . "    \"\"\"\n");
    run("a key is its text however written; an escape in the name",
        "root: \"/opt\"\n"
      . "\"say \\\"hi\\\"\": \"hello\"\n"
      . "a: \$\"{\"root\"}/x\"\n"
      . "b: \$\"{\"say \\\"hi\\\"\"} there\"\n");
    run("by path",
        "caps.log: \"/var\"\n"
      . "caps.deep.n: 3\n"
      . "\"caps.log\": \"one key\"\n"
      . "a: \$\"{caps.log}/x\"\n"
      . "b: !\"{caps.deep.n} * 2\"\n"
      . "c: \$\"{\"caps.log\"}\"\n");
    run("faults",
        "k: \"v\"\n"
      . "n: 3\n"
      . "a: \$\"{\"nope\"}\"\n"
      . "b: \$\"{\"n\"}\"\n"
      . "c: \$\"{\"k\" }\"\n"
      . "d: \$\"{\"\"}\"\n"
      . "e: \$\"{\"a\\qb\"}\"\n"
      . "f: \$\"{k.x}\"\n"
      . "g: \$\"{k..x}\"\n"
      . "h: !\"{\"k\"} + 1\"\n"
      . "i: \$\"{\"k}\"\n"
      . "j: !\"{\"k} + 1\"\n");
}

sub test_binding {
    run("':' binds, a brace binds; '=' and '+=' are refused",
        "a: 1\n"
      . "b = 2\n"
      . "c { x: 1 }\n"
      . "d: { y: 2 }\n"
      . "f += 1\n");
    run("',' and the line's end separate, a blank never does",
        "a: 1, b: 2\n"
      . "c: 3  d: 4\n"
      . "e { x: 1 } f: 2\n"
      . "l: [1, 2\n"
      . "    3]\n"
      . "m: [1 2]\n"
      . "n: true # comment\n"
      . "o: 1 // comment\n");
    run("the retired words, a binder without value",
        "a: yes\n"
      . "b: no\n"
      . "c: nil\n"
      . "d: none\n"
      . "e: nihil\n"
      . "f: null\n"
      . "g: [null, true, false]\n"
      . "h:\n"
      . "i: # comment\n"
      . "j { k: }\n");
    run("a bare key: blanks inside belong to it; '+' wants quotes",
        "a b c: \"abc\"\n"
      . "objective-c: 1\n"
      . "c++: 2\n"
      . "\"c++\": 3\n"
      . "k: \$\"{a b c}!\"\n");
}

sub test_paths {
    run("a dot parts a path; a key in quotes is one key",
        "caps.timeout_sec: 30\n"
      . "caps.log: \"/var\"\n"
      . "\"delivery.json\": 1\n"
      . "a.b.c: true\n");
    run("further members: by a path, by a second brace, mixed",
        "caps { deep.x: 1 }\n"
      . "caps.deep.y: 2\n"
      . "caps { log: \"/var\" }\n"
      . "caps { deep { z: 3 } }\n");
    run("a member stands once",
        "a: 12\n"
      . "a: 13\n"
      . "b.x: 1\n"
      . "b.x: 2\n"
      . "b { x: 3 }\n"
      . "b: 4\n");
    run("what stands above is seen from a later brace of the object",
        "a { q: \"Q\" }\n"
      . "a { y: \$\"{q}\" }\n"
      . "b.r: \"R\"\n"
      . "b.s: \$\"{r}\"\n");
    run("private: a second block and a path describe further keys",
        "private { r: \"R\" }\n"
      . "private { s: \"S\" }\n"
      . "private.t: \"T\"\n"
      . "u: \$\"{r}{s}{t}\"\n");
    run("faults: no object there, a name missing, three quotes, empty",
        "a: 12\n"
      . "a.z: 1\n"
      . "c..d: 1\n"
      . ".e: 1\n"
      . "f.: 1\n"
      . "\"\"\"k\"\"\": 1\n"
      . "\"\": 2\n"
      . "ok: 3\n");
}


Hwut::Runner->new(
    argv       => \@ARGV,
    title      => "HOCON parser: subset (A), annotated tree;",
    choice_map => {
        scalars   => \&test_scalars,
        numbers   => \&test_numbers,
        quoting   => \&test_quoting,
        structure => \&test_structure,
        oneline   => \&test_oneline,
        comments  => \&test_comments,
        refused   => \&test_refused,
        triple    => \&test_triple,
        unclosed  => \&test_unclosed,
        fuzz      => \&test_fuzz,
        faults    => \&test_faults,
        positions => \&test_positions,
        range     => \&test_range,
        escapes   => \&test_escapes,
        operators => \&test_operators,
        template  => \&test_template,
        derived   => \&test_derived,
        "own-keys" => \&test_ownkeys,
        named     => \&test_named,
        binding   => \&test_binding,
        paths     => \&test_paths,
    },
)->run;
