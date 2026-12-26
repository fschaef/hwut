#! /usr/bin/env perl
#
# @hwut {
#     title:      "HWUCON parser: values"
#     choices {
#         escapes   { requirements: ["test_writing_support.perl.hwucon_values"] }
#         operators { requirements: ["test_writing_support.perl.hwucon_values"] }
#         range     { requirements: ["test_writing_support.perl.hwucon_values"] }
#         numbers   { requirements: ["test_writing_support.perl.hwucon_values"] }
#         quoting   { requirements: ["test_writing_support.perl.hwucon_values"] }
#         scalars   { requirements: ["test_writing_support.perl.hwucon_values"] }
#         triple    { requirements: ["test_writing_support.perl.hwucon_values"] }
#     }
#     interactive: true
# }
#
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#______________________________________________________________________________
#
# PURPOSE: The Perl port of 'python/TEST/test-values.py', choice for choice,
#          held against its GOOD files by '.link': the two parsers owe the
#          same tree, the same positions, the same faults.
#______________________________________________________________________________
use strict;
use warnings;
use FindBin;
use lib "$FindBin::Bin/..";
use Time::HiRes qw(ualarm);
use Hwut::Runner;
use Hwucon;
use Hwut::DeterministicRandom;
use Hwut::PyText qw(float_repr str_repr);

sub banner { my ($label) = @_; print "\n--- $label ---\n" }

sub lines {
    # RETURN: array ref of SourceLines, 'text' split, offsets applied.
    my ($text, $line_offset, $column_offset) = @_;
    my @text = split /\n/, $text, -1;
    return [map { Hwucon::SourceLine->new($text[$_], $_ + 1 + ($line_offset // 0),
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
    if ($node->isa("Hwucon::Object")) {
        print "$pad\{ at ", $node->position, "\n";
        for my $entry ($node->entry_list) {
            print "$pad  key '", $entry->key, "' at ", $entry->key_position, " ->\n";
            show($entry->node, $indent + 1);
        }
        print "$pad}\n";
    }
    elsif ($node->isa("Hwucon::List")) {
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
    my ($document, $fault_list) = Hwucon::parse(lines($text, $line_offset, $column_offset), "f.hocon");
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
      . "k: nihil\nm: True\nn: NULL\n"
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
      . "c: -0rX\nd: 0rMMMCMXCIX\n");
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
      . "f: 0rVX\ng: 0rMMMM\n");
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
    my ($document) = Hwucon::parse(lines("a: -1\n"
                            . "b: 0x8000_0000_0000_0000\n"
                            . "c: 42\n"
                            . "d: 0\n"
                            . "e: 9223372036854775807\n"
                            . "f: 1.5\n"
                            . "g: true\n"
                            . "h: \"7\"\n"), "f.hocon");
    for my $entry ($document->entry_list) {
        my $u = Hwucon::as_unsigned64($entry->node->value, $entry->node->kind);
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

Hwut::Runner->new(
    argv       => \@ARGV,
    title      => "HWUCON parser: values;",
    choice_map => {
        scalars   => \&test_scalars,
        numbers   => \&test_numbers,
        quoting   => \&test_quoting,
        triple    => \&test_triple,
        range     => \&test_range,
        escapes   => \&test_escapes,
        operators => \&test_operators,
    },
)->run;
