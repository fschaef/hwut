#! /usr/bin/env perl
#
# @hwut {
#     title:      "HWUCON parser: relations"
#     choices {
#         own-keys  { requirements: ["test_writing_support.perl.hwucon_relations"] }
#         derived   { requirements: ["test_writing_support.perl.hwucon_relations"] }
#         template  { requirements: ["test_writing_support.perl.hwucon_relations"] }
#         relations         { requirements: ["test_writing_support.perl.hwucon_relations"] }
#         relation-faults   { requirements: ["test_writing_support.perl.hwucon_relations"] }
#     }
#     interactive: true
# }
#
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#______________________________________________________________________________
#
# PURPOSE: The Perl port of 'python/TEST/test-relations.py', choice for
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
      . "adr_hsync: !{ {vga_base} + 0x10 }\n"
      . "adr_vsync: !{ {vga_base} + 0x14 }\n"
      . "stride:    !{ {vga_base} + 4 * (2 + 1) }\n"
      . "seconds:   !{ 5 * 60 * 60 }\n"
      . "negative:  !{ -(1 + 2) * - 0rIII }\n"
      . "pattern:   !{ 0xFFFF_FFFF_FFFF_FFFF + 2 }\n"
      . "list:      [!{ 1 + 1 }, !{ {adr_vsync} - {adr_hsync} }]\n");
    run("over several lines: a line end is a blank",
        "base: 0x4000_0000\n"
      . "adr:  !{\n"
      . "          {base}\n"
      . "        + 4 * ( 2\n"
      . "              + 1 ) }\n"
      . "next: !{ {\"adr\"} + 1 }, last: 1\n");
    run("the ends of 64-bit signed: reached, and left",
        "max:  9223372036854775807\n"
      . "a: !{ {max} }\n"
      . "b: !{ {max} + 1 }\n"
      . "c: !{ - {max} - 1 }\n"
      . "d: !{ - {max} - 2 }\n"
      . "e: !{ {max} * 2 }\n"
      . "f: !{ - 0x8000_0000_0000_0000 }\n");
    run("faults: each at its place",
        "text: \"x\"\n"
      . "flag: true\n"
      . "a: !{ 10 / 2 }\n"
      . "b: !{ 1.5 + 1 }\n"
      . "c: !{ {text} + 1 }\n"
      . "d: !{ {flag} + 1 }\n"
      . "e: !{ {nowhere} }\n"
      . "f: !{}\n"
      . "g: !{ 1 + }\n"
      . "h: !{ (1 + 2 }\n"
      . "i: !{ 1 2 }\n"
      . "j: !{ 0x }\n"
      . "k: !\"1 + 1\"\n"
      . "l: !{ 1 + 1\n"
      . "l: 1\n");
}


sub test_ownkeys {
    run("named below; no entry of the object",
        "given {\n"
      . "    root: \"/opt/rig\"\n"
      . "    base: 0x4000_0000\n"
      . "    log:  \$\"{root}/log\"\n"
      . "}\n"
      . "title: \$\"{root} probe\"\n"
      . "hsync: !{ {base} + 0x10 }\n"
      . "caps { deep: \$\"{log}/deep\" }\n");
    run("an entry of the object stands before its given key",
        "given { x: \"given\" }\n"
      . "x: \"entry\"\n"
      . "y: \$\"{x}\"\n");
    run("seen from inside the object only; stated above only",
        "a: \$\"{later}\"\n"
      . "given { later: \"now\" }\n"
      . "inner { given { own: \"mine\" } }\n"
      . "b: \$\"{own}\"\n");
    run("no braces: a fault; a second block describes further keys",
        "given: 5\n"
      . "given { a: \"1\" }\n"
      . "given { b: \"2\" }\n"
      . "c: \$\"{a}\"\n"
      . "d: \$\"{b}\"\n");
}

my $RELATION_TEXT =
    "variants [ \@OS [ WINDOWS, LINUX, BSD, MACOS ] ]\n" .
    "base:  [\"-Wall\"]\n" .
    "extra: [\"-g\", \"-O0\"]\n" .
    "all:   ~[ {base}, \"-O2\", {extra} ]\n" .
    "none:  ~[]\n" .
    "tool {\n" .
    "    flags: ~[ {base}, \"-c\" ]\n" .
    "    exe:   \"hwut\"\n" .
    "    \@OS.WINDOWS { flags: ~[ {flags}, \"/utf-8\" ], exe: \$\"{exe}.exe\" }\n" .
    "    license: \"free\"\n" .
    "    shell:   \"sh\"\n" .
    "    retries: 1\n" .
    "    port:    !{ {retries} * 2 }\n" .
    "    \@OS.BSD   { shell: \"csh\", retries: 3, port: !{ {port} + 1 } }\n" .
    "    \@OS.LINUX : \@OS.BSD { }\n" .
    "    \@OS.MACOS : \@OS.LINUX { license: \"commercial\" }\n" .
    "}\n" .
    "env { PATH: \"/bin\" }\n" .
    "\@OS.WINDOWS { env { PATH: \$\"{PATH};C:/rig\" } }\n";

my $RELATION_FAULT_TEXT =
    "variants [ \@OS [ WINDOWS, LINUX, BSD, MACOS, SOLARIS ], \@CPU [ ARM ] ]\n" .
    "n: 3\n" .
    "a: ~[ {n} ]\n" .
    "b: ~[ {nowhere} ]\n" .
    "c: ~[ \"x\" \"y\" ]\n" .
    "d: ~[ {d} ]\n" .
    "t { k: 1\n" .
    "    \@OS.LINUX : \@OS.BSD { k: 2 }\n" .
    "    \@OS.BSD { k: 3 }\n" .
    "    \@OS.WINDOWS : \@CPU.ARM { k: 4 }\n" .
    "    \@OS.MACOS : { k: 5 }\n" .
    "    \@OS.SOLARIS { k: \$\"{k}\", j: \$\"{j}\" }\n" .
    "    j: \"late\" }\n";

sub joined {
    # RETURN: string, the names sorted, ', ' between them; 'none' for none.
    my ($name_list, $none) = @_;
    return @$name_list ? join(", ", sort @$name_list) : $none;
}

sub run_for {
    # RETURN: nothing; as 'run', 'text' read for the variants 'name_list' and
    #         what else '%reading' names.
    my ($label, $text, $name_list, %reading) = @_;
    banner($label . joined($name_list, "no variant"));
    my ($document, $fault_list) = Hwucon::parse(lines($text), "f.hocon", variant_set => $name_list, %reading);
    show($document);
    print "FAULT $_\n" for @$fault_list;
}

sub test_relations {
    run_for("read for ", $RELATION_TEXT, $_) for [], ["OS.WINDOWS"], ["OS.BSD"], ["OS.LINUX"], ["OS.MACOS"];
}

sub test_relation_faults {
    run_for("faults, read for ", $RELATION_FAULT_TEXT, $_) for [], ["OS.LINUX"], ["OS.WINDOWS"], ["OS.SOLARIS"];
}


Hwut::Runner->new(
    argv       => \@ARGV,
    title      => "HWUCON parser: relations;",
    choice_map => {
        template  => \&test_template,
        derived   => \&test_derived,
        "own-keys" => \&test_ownkeys,
        relations         => \&test_relations,
        "relation-faults" => \&test_relation_faults,
    },
)->run;
