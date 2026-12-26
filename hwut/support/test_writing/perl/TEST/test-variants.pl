#! /usr/bin/env perl
#
# @hwut {
#     title:      "HWUCON parser: variants"
#     choices {
#         "variants"        { requirements: ["test_writing_support.perl.hwucon_variants"] }
#         variant-faults    { requirements: ["test_writing_support.perl.hwucon_variants"] }
#     }
#     interactive: true
# }
#
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#______________________________________________________________________________
#
# PURPOSE: The Perl port of 'python/TEST/test-variants.py', choice for choice,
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

my $VARIANT_TEXT =
    "variants [\n" .
    "    \@OS        [ WINDOWS [ 10 [ SERVER, DESKTOP ], 11 [ SERVER, DESKTOP ] ],\n" .
    "                 LINUX, MACOS, BSD, QNX ]\n" .
    "    \@TRANSPORT [ TCP, UDP, CAN, MOST ]\n" .
    "]\n" .
    "# general first, the sections of an object at its end\n" .
    "env { PYTHON:  \"python3\"\n" .
    "      path:    [\"adm/tools\"]\n" .
    "      command: \$\"{PYTHON} -m hwut\"\n" .
    "      \@OS.WINDOWS { PYTHON: \"python\"\n" .
    "                    \@OS.WINDOWS.10 { \@OS.WINDOWS.10.SERVER  { PYTHON: \"py -3.9\" }\n" .
    "                                     \@OS.WINDOWS.10.DESKTOP { PYTHON: \"py\" } } }\n" .
    "      \@OS.LINUX   { path: [\"/usr/local/bin\"] } }\n" .
    "# an object in a section adapts the members it names, no more\n" .
    "greeting { x: \"Hi\", y: \"world\" }\n" .
    "\@OS.WINDOWS { greeting { x: \"Hallo\" } }\n" .
    "line: \$\"{greeting.x} {greeting.y}\"\n" .
    "# a section above the key it overrides\n" .
    "\@OS.BSD { tmp: \"/var/tmp\" }\n" .
    "tmp: \"/tmp\"\n" .
    "log: \$\"{tmp}/hwut.log\"\n" .
    "link { port: 5000, retries: 0\n" .
    "       \@OS.BSD { \@TRANSPORT.TCP { port: 7000 }\n" .
    "                 \@TRANSPORT.UDP { port: 7001, retries: 3 } } }\n" .
    "# an object in a list; a given block\n" .
    "step: [ { run: \"make\", \@OS.WINDOWS { run: \"nmake\" } }, { run: \"test\" } ]\n" .
    "given { root: \"/opt\"\n" .
    "        \@OS.WINDOWS { root: \"C:/hwut\" } }\n" .
    "bin: \$\"{root}/bin\"\n";

my $VARIANT_FAULT_TEXT =
    "variants [ \@OS [ WINDOWS [ 10, 11 ], LINUX ], \@TRANSPORT [ TCP, UDP ] ]\n" .
    "a: 1\n" .
    "\@OS.WINDOWS.12 { a: 2 }\n" .
    "\@WINDOWS { a: 2 }\n" .
    "\@OS.WINDOWS a: 2\n" .
    "b { x: 0, \@TRANSPORT.TCP { x: 1 }\n" .
    "          \@OS.WINDOWS    { x: 2 } }\n" .
    "c { x: 0, \@OS.LINUX { x: 1 }\n" .
    "          \@OS.LINUX { x: 2 } }\n" .
    "d { x: 0, \@OS.LINUX { \@OS.WINDOWS.10 { x: 1 } } }\n" .
    "e { b { c: 0 }, \@OS.WINDOWS { b.c: 1 }\n" .
    "                \@OS.LINUX { given { p: 1 } } }\n" .
    "# a variant adapts what stands: no new key, an object as an object\n" .
    "g { x: 1, h { y: 2 } }\n" .
    "\@OS.LINUX { g { z: 3, x { q: 1 }, h: 5, h2 { y: 4 } } }\n" .
    "variants [ \@X [ Y ] ]\n" .
    "f { variants [ \@X [ Y ] ] }\n" .
    "variants: 5\n";

my $DECLARATION_FAULT_TEXT =
    "variants [ \@os [ windows ], OS [ A ], \@B, \@C [ D, D, \@E ] ]\n";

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

sub test_variants {
    for my $name_list ([], ["OS.WINDOWS"], ["OS.WINDOWS", "OS.WINDOWS.10", "OS.WINDOWS.10.SERVER"],
                       ["OS.BSD", "TRANSPORT.UDP"]) {
        my %triggered;
        run_for("read for ", $VARIANT_TEXT, $name_list, triggered => \%triggered);
        print "triggered: ", joined([keys %triggered], "none"), "\n";
    }
}

sub test_variant_faults {
    run_for("faults, read for ", $VARIANT_FAULT_TEXT, $_) for [], ["OS.LINUX"];
    run("faults of a declaration", $DECLARATION_FAULT_TEXT);
    for my $name_list (["OS.WINDOWS", "OS.LINUX"], ["OS.WINDOWS.12"], ["WINDOWS"]) {
        banner("handed in: " . joined($name_list, ""));
        eval { Hwucon::parse(lines($VARIANT_FAULT_TEXT), "f.hocon", variant_set => $name_list); 1 }
            and print("read\n") or print("ValueError: $@");
    }
    banner("a text that declares nothing, read for OS.WINDOWS");
    my %triggered;
    my ($document, $fault_list) = Hwucon::parse(lines("a: 1\n"), "f.hocon", variant_set => ["OS.WINDOWS"],
                                                     triggered => \%triggered);
    show($document);
    print "faults: ", scalar @$fault_list, "; triggered: ", joined([keys %triggered], "none"), "\n";
}

Hwut::Runner->new(
    argv       => \@ARGV,
    title      => "HWUCON parser: variants;",
    choice_map => {
        variants          => \&test_variants,
        "variant-faults"  => \&test_variant_faults,
    },
)->run;
