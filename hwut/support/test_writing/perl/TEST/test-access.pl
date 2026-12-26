#! /usr/bin/env perl
#
# @hwut {
#     title:      "HWUCON parser: access"
#     choices {
#         positions { requirements: ["test_writing_support.perl.hwucon_access"] }
#         symbol-tables     { requirements: ["test_writing_support.perl.hwucon_access"] }
#     }
#     interactive: true
# }
#
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#______________________________________________________________________________
#
# PURPOSE: The Perl port of 'python/TEST/test-access.py', choice for choice,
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

sub test_positions {
    my $text = "hwut {\n    title: \"T\"\n}";
    run("plain: as its own file", $text);
    run("offset: same text, region begins at line 40, 3 columns stripped", $text, 39, 3);
}

my $SHARED_TEXT =
    "variants [ \@OS [ WINDOWS, LINUX ] ]\n" .
    "given { root: \"/opt/rig\"\n" .
    "        base: 0x4000_0000\n" .
    "        \@OS.WINDOWS { root: \"C:/rig\" } }\n" .
    "title: \"shared\"\n";

my $USING_TEXT =
    "log:   \$\"{root}/log\"\n" .
    "hsync: !{ {base} + 0x10 }\n" .
    "run:   \$\"{test} {choice}\"\n" .
    "given { base: 7 }\n" .
    "own:   !{ {base} }\n" .
    "shell: \"sh\"\n" .
    "\@OS.WINDOWS { shell: \"pwsh\" }\n" .
    "lost:  \$\"{nowhere}\"\n";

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

sub test_symbol_tables {
    run("the shared text", $SHARED_TEXT);
    for my $name_list ([], ["OS.WINDOWS"]) {
        my ($shared) = Hwucon::parse(lines($SHARED_TEXT), "shared.conf", variant_set => $name_list);
        my $table    = Hwucon::givens($shared);
        banner("its givens, read for " . joined($name_list, "no variant"));
        show($table);
        print "variants declared: ", join(", ", $table->variants), "\n";
        run_for("handed in, with {test, choice}, read for ", $USING_TEXT, $name_list,
                given => [$table, Hwucon::symbol_table([test => "test-a.py", choice => "fast"])]);
    }
    run("nothing handed in", $USING_TEXT);
    my ($document) = Hwucon::parse(lines("a: 1\n"), "f.hocon");
    banner("a text without givens");
    print defined Hwucon::givens($document) ? "a table\n" : "None\n";
}

Hwut::Runner->new(
    argv       => \@ARGV,
    title      => "HWUCON parser: access;",
    choice_map => {
        positions => \&test_positions,
        "symbol-tables"   => \&test_symbol_tables,
    },
)->run;
