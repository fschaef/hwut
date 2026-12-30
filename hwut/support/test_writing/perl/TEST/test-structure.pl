#! /usr/bin/env perl
#
# @hwut {
#     title:      "HWUCON parser: structure"
#     choices {
#         comments  { requirements: ["test_writing_support.perl.hwucon_structure"] }
#         named     { requirements: ["test_writing_support.perl.hwucon_structure"] }
#         binding   { requirements: ["test_writing_support.perl.hwucon_structure"] }
#         blanks    { requirements: ["test_writing_support.perl.hwucon_structure"] }
#         paths     { requirements: ["test_writing_support.perl.hwucon_structure"] }
#         oneline   { requirements: ["test_writing_support.perl.hwucon_structure"] }
#         structure { requirements: ["test_writing_support.perl.hwucon_structure"] }
#     }
#     interactive: true
# }
#
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#______________________________________________________________________________
#
# PURPOSE: The Perl port of 'python/TEST/test-structure.py', choice for
#          choice, held against its GOOD files by '.link': the two parsers owe
#          the same tree, the same positions, the same faults.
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
    my ($label, $text) = @_;
    banner($label);
    my ($document, $fault_list) = Hwucon::parse($text, "f.hocon");
    show($document);
    print "FAULT $_\n" for @$fault_list;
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
    # NESTING AS DEEP AS MEMORY ALLOWS: the two texts are made by a loop, as the reference makes them (spec/67 S-5). One level a line.
    run("1000 nested objects and lists, 1000 brackets",
        "given {\n" . ("o {\n" x 1000) . ("}\n" x 1000) . "}\n"
        . "given {\nl: " . ("[\n" x 1000) . ("]\n" x 1000) . "}\n"
        . "given {\nm: [\n" . ("{ m: [\n" x 1000) . "1\n" . ("] }\n" x 1000) . "]\n}\n"
        . "e: !{ " . ("(" x 1000) . "1" . (")" x 1000) . " }\n"
        . "f: !{ " . ("-" x 1000) . "1 }\n");
    run("a fault 1000 levels deep: one fault, the rest read",
        "given {\n" . ("o {\n" x 1000) . "x: yes\n" . ("}\n" x 1000) . "}\n"
        . "after: 1\n");
    run("a byte order mark before the text",
        "﻿bom: 1\n");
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

sub test_named {
    run("in quotes: template, text of several lines, expression",
        "\"shop.sh report\": \"red\"\n"
      . "\"base addr\": 0x20\n"
      . "base: 0x10\n"
      . "a: \$\"{\"shop.sh report\"} failed\"\n"
      . "b: !{ {\"base addr\"} + {base} }\n"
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
      . "b: !{ {caps.deep.n} * 2 }\n"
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
      . "h: !{ {\"k\"} + 1 }\n"
      . "i: \$\"{\"k}\"\n"
      . "j: !{ {\"k} + 1 }\n");
}

sub test_blanks {
    run("a no-break space, in a key and in a value",
        "k\xC2\xA0: 1\n"
      . "k\xC2\xA02: 2\n"
      . "\xC2\xA0k3: 3\n"
      . "caps\xC2\xA0{\n"
      . "    log: 1\n"
      . "}\n"
      . "v1:\xC2\xA01\n"
      . "v2: 2\xC2\xA0\n"
      . "v3: tr\xC2\xA0ue\n"
      . "v4: [1,\xC2\xA02 ]\n"
      . "ok: 3\n");
    run("the first and the last character of every range of the list",
        "k1\x01: 1\n"
      . "k2\x08: 1\n"
      . "k3\x0B: 1\n"
      . "k4\x0C: 1\n"
      . "k5\x0E: 1\n"
      . "k6\x1C: 1\n"
      . "k7\x1F: 1\n"
      . "k8\x7F: 1\n"
      . "k9\xC2\x9F: 1\n"
      . "k10\xC2\xAD: 1\n"
      . "k11\xD8\x9C: 1\n"
      . "k12\xE1\x9A\x80: 1\n"
      . "k13\xE2\x80\x80: 1\n"
      . "k14\xE2\x80\x8B: 1\n"
      . "k15\xE2\x80\x8E: 1\n"
      . "k16\xE2\x80\x8F: 1\n"
      . "k17\xE2\x80\xA8: 1\n"
      . "k18\xE2\x80\xAF: 1\n"
      . "k19\xE2\x81\x9F: 1\n"
      . "k20\xE2\x81\xA0: 1\n"
      . "k21\xE2\x81\xA6: 1\n"
      . "k22\xE2\x81\xA9: 1\n"
      . "k23\xE3\x80\x80: 1\n"
      . "k24\xEF\xBB\xBF: 1\n"
      . "ok: 3\n");
    run("their neighbours: a blank, and letters of a key",
        "k1\x09: 1\n"
      . "k2\xC2\xA1: 1\n"
      . "k3\xC2\xAC: 1\n"
      . "k4\xC2\xAE: 1\n"
      . "k5\xE2\x80\x8C: 1\n"
      . "k6\xE2\x80\x8D: 1\n"
      . "k7\xE2\x80\x90: 1\n"
      . "k8\xE2\x80\xA7: 1\n"
      . "k9\xE2\x80\xB0: 1\n"
      . "k10\xE2\x81\x9E: 1\n"
      . "k11\xE3\x80\x81: 1\n");
    run("no line end but LF, CR LF and CR",
        "a: 1\x0B\n"
      . "b: 1\x0C\n"
      . "c: 1\xC2\x85\n"
      . "d: 1\xE2\x80\xA8\n"
      . "e: 1\xE2\x80\xA9\n"
      . "f: 1\n"
      . "g: x\n");
    run("quotes and comments keep it",
        "# a\xC2\xA0comment\n"
      . "\"k\xC2\xA0\": 1    #\xC2\xA0and one behind a value\n"
      . "given { \"n\xC2\xA0\": \"v\", s: \"in\xC2\xA0side\" }\n"
      . "t: \$\"{\"n\xC2\xA0\"}\"    //\xC2\xA0and another\n");
    run("a name in braces is written as a key is",
        "given { n: 1, s: \"x\", l: [1] }\n"
      . "a: !{ {n\xC2\xA0} + 1 }\n"
      . "b: !{ 1 +\xC2\xA01 }\n"
      . "c: \$\"y{\xC2\xA0s}\"\n"
      . "d: ~[ {l\xC2\xA0} ]\n"
      . "ok: 3\n");
    run("variants",
        "variants\xC2\xA0[ \@OS [ LINUX,\xC2\xA0BSD ] ]\n"
      . "a: 1\n"
      . "\@\xC2\xA0OS.LINUX { a: 2 }\n"
      . "\@OS.BSD\xC2\xA0: \@OS.LINUX { a: 3 }\n");
    run("a column counts characters, not bytes",
        "\"\xC3\xBC \xE2\x82\xAC \xF0\x9F\x98\x80\": 1, z: 1\n"
      . "b { \"\xC3\xBC \xE2\x82\xAC \xF0\x9F\x98\x80\": 1 } c\n"
      . "d: \$\"\xC3\xBC \xE2\x82\xAC \xF0\x9F\x98\x80 {nowhere}\"\n"
      . "e: !{ {\"\xC3\xBC \xE2\x82\xAC \xF0\x9F\x98\x80\"} }\n"
      . "f: [{ \"\xC3\xBC \xE2\x82\xAC \xF0\x9F\x98\x80\": 1 }, \"\xC3\xBC \xE2\x82\xAC \xF0\x9F\x98\x80\", x]\n"
      . "k\xC3\xBC \xE2\x82\xAC \xF0\x9F\x98\x80\xC2\xA0: 1\n");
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
    run("given: a second block and a path describe further keys",
        "given { r: \"R\" }\n"
      . "given { s: \"S\" }\n"
      . "given.t: \"T\"\n"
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
    title      => "HWUCON parser: structure;",
    choice_map => {
        structure => \&test_structure,
        oneline   => \&test_oneline,
        comments  => \&test_comments,
        named     => \&test_named,
        binding   => \&test_binding,
        blanks    => \&test_blanks,
        paths     => \&test_paths,
    },
)->run;
