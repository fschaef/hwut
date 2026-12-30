#! /usr/bin/env perl
#
# @hwut {
#     title:      "HWUCON parser: faults"
#     choices {
#         faults    { requirements: ["test_writing_support.perl.hwucon_faults"] }
#         fuzz      { requirements: ["test_writing_support.perl.hwucon_faults"] }
#         room       { requirements: ["test_writing_support.perl.hwucon_faults"] }
#         refused   { requirements: ["test_writing_support.perl.hwucon_faults"] }
#         unclosed  { requirements: ["test_writing_support.perl.hwucon_faults"] }
#     }
#     interactive: true
# }
#
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#______________________________________________________________________________
#
# PURPOSE: The Perl port of 'python/TEST/test-faults.py', choice for
#          choice, held against its GOOD files by '.link': the two parsers
#          owe the same tree, the same positions, the same faults -- and, in
#          'fuzz', the same verdict on 3000 mutated headers drawn from the
#          same seed.
#______________________________________________________________________________
use strict;
use warnings;
use FindBin;
use lib "$FindBin::Bin/..";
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

sub test_refused {
    run("refused, each by name",
        "include \"other.conf\"\n"
      . "\"include\": \"a.conf\"\n"
      . "a: \${outside.value}\n"
      . "b += appended\n"
      . "d: survives\n");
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
    run("one mistake, one fault: an unquoted string is one",
        "a: xx 1\n"
      . "b: [1 zz, 2]\n"
      . "c: [k: 1]\n"
      . "d: =1\n"
      . "e:1\n"
      . "f: [1, 2]\n"
      . "g: yes please\n"
      . "h: 99999999999999999999 x\n"
      . "i: [xx yy, 2]\n"
      . "j: 3\n");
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
my $FUZZ_BOUND_S = 60;              # no parse comes near it: it only ends one that never would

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
            alarm($FUZZ_BOUND_S);
            my (undef, $fault_list) = Hwucon::parse($text, "f.hocon");
            alarm(0);
            $tally{@$fault_list ? "with faults" : "clean"} += 1;
            1;
        };
        next if $ok;
        alarm(0);
        if ($@ eq "Hang\n") { $tally{hang} += 1; $example{hang} //= $text }
        else                { $tally{exception} += 1; $example{exception} //= "$@\n$text" }
    }
    banner("$FUZZ_INPUT_N mutated headers");
    printf "    %-12s %d\n", $_, $tally{$_} for ("clean", "with faults", "hang", "exception");
    for my $key (grep { exists $example{$_} } ("hang", "exception")) {
        print "FIRST ", uc $key, ":\n$example{$key}\n";
    }
}

sub test_room {
    # RETURN: nothing; the room for faults is the caller's to give: with none
    #         given every fault is collected; with N the reading stops at the
    #         N-th, and there is no document.
    my $text = "a: 1\n" . "b = 2\n" . "c: yes\n" . "d: [1, \${x}]\n" . "e: 5\n";
    for my $room (undef, 1, 2, 3, 9) {
        banner(defined $room ? "room for $room" : "room for every fault");
        my ($document, $fault_list) = Hwucon::parse($text, "f.hocon", fault_max => $room);
        print "FAULT $_\n" for @$fault_list;
        print "entries: ", scalar(() = $document->entry_list), "\n";
    }
}

Hwut::Runner->new(
    argv       => \@ARGV,
    title      => "HWUCON parser: faults;",
    choice_map => {
        refused   => \&test_refused,
        unclosed  => \&test_unclosed,
        fuzz      => \&test_fuzz,
        faults    => \&test_faults,
        room      => \&test_room,
    },
)->run;
