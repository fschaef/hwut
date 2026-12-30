#! /usr/bin/env perl
#
# @hwut {
#     title:      "HWUCON parser: access"
#     choices {
#         positions { requirements: ["test_writing_support.perl.hwucon_access"] }
#         symbol-tables     { requirements: ["test_writing_support.perl.hwucon_access"] }
#         sources   { requirements: ["test_writing_support.perl.hwucon_access"] }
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

sub test_positions {
    my $text = "hwut {\n    title: \"T\"\n}";
    run("plain: as its own file", $text);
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
    my ($document, $fault_list) = Hwucon::parse($text, "f.hocon", variant_set => $name_list, %reading);
    show($document);
    print "FAULT $_\n" for @$fault_list;
}

sub test_symbol_tables {
    run("the shared text", $SHARED_TEXT);
    for my $name_list ([], ["OS.WINDOWS"]) {
        my ($shared) = Hwucon::parse($SHARED_TEXT, "shared.conf", variant_set => $name_list);
        my $table    = Hwucon::givens($shared);
        banner("its givens, read for " . joined($name_list, "no variant"));
        show($table);
        print "variants declared: ", join(", ", $table->variants), "\n";
        run_for("handed in, with {test, choice}, read for ", $USING_TEXT, $name_list,
                given => [$table, Hwucon::symbol_table([test => "test-a.py", choice => "fast"])]);
    }
    run("nothing handed in", $USING_TEXT);
    my ($document) = Hwucon::parse("a: 1\n", "f.hocon");
    banner("a text without givens");
    print defined Hwucon::givens($document) ? "a table\n" : "None\n";
}

my $SOURCE_TEXT = "name: \"probe\"\n"
                . "city: \"K\xC3\xB6ln \xF0\x9F\x98\x80\"\n"
                . "port = 7\n"
                . "last: [1, 2]\n";

sub shown {
    # RETURN: string, what reading 'source' gives: the tree and the faults,
    #         as 'run' prints them.
    my ($source) = @_;
    my $answer = "";
    open(my $out, ">", \$answer) or die;
    binmode($out, ":encoding(UTF-8)") if !ref $source && utf8::is_utf8($source);    # characters go out as UTF-8
    my $before = select($out);
    my ($document, $fault_list) = Hwucon::parse($source, "f.hocon");
    show($document);
    print "FAULT $_\n" for @$fault_list;
    select($before);
    close($out);
    return $answer;
}

sub utf16 {
    # RETURN: string of bytes, the UTF-8 'text' as UTF-16 of the byte order
    #         'name' says ("UTF-16LE", "UTF-16BE"), behind its mark.
    my ($text, $name) = @_;
    require Encode;
    return Encode::encode($name, "\x{FEFF}" . Encode::decode("UTF-8", $text));
}

sub test_sources {
    # RETURN: nothing; one text in eighteen forms reads alike, and bytes that
    #         are no text are one fault. "A string" is a string of characters,
    #         "UTF-8" one of bytes: Perl holds both.
    require Encode;
    banner("the text, lines ended by LF, a string");
    my $first = shown($SOURCE_TEXT);
    print $first;
    banner("the same text in every form");
    for my $end (["LF", "\n"], ["CR LF", "\r\n"], ["CR", "\r"]) {
        (my $text = $SOURCE_TEXT) =~ s/\n/$end->[1]/g;
        open(my $stream, "<", \$text) or die;
        my @form = (["a string",        Encode::decode("UTF-8", $text)],
                    ["UTF-8",           $text],
                    ["UTF-8 with mark", "\xEF\xBB\xBF" . $text],
                    ["UTF-16 LE",       utf16($text, "UTF-16LE")],
                    ["UTF-16 BE",       utf16($text, "UTF-16BE")],
                    ["a stream",        $stream]);
        for my $form (@form) {
            my $answer = shown($form->[1]);
            printf "%-6s %-16s %s\n", $end->[0], $form->[0], $answer eq $first ? "as the first" : "DIFFERS:\n$answer";
        }
        close($stream);
    }
    banner("bytes that are no text");
    for my $data ("a: 1\nb: \"\xff\"\n", utf16("a: 1\nb", "UTF-16LE") . "\x00\xd8" . "c\x00") {
        my ($document, $fault_list) = Hwucon::parse($data, "f.hocon");
        print "FAULT $_\n" for @$fault_list;
        print "entries: ", scalar(() = $document->entry_list), "\n";
    }
}

Hwut::Runner->new(
    argv       => \@ARGV,
    title      => "HWUCON parser: access;",
    choice_map => {
        positions => \&test_positions,
        "symbol-tables"   => \&test_symbol_tables,
        sources           => \&test_sources,
    },
)->run;
