#! /usr/bin/env perl
#______________________________________________________________________________
#
# THE SHOP'S FIXTURE -- no test, a helper the directory's 'hwut.conf' calls.
#
#     fixture.pl open            a fresh 'TMP/stock.txt', stocked as below,
#                                an empty 'TMP/journal.txt' and an empty
#                                'TMP/frame.log' ('on_entry', and
#                                'hwut.execute fixture open')
#     fixture.pl close           the three removed ('on_exit')
#     fixture.pl check <when> <app> [<choice>]
#                                'when' is 'before' or 'after': whether the
#                                stock adds up around the test run '<app>
#                                <choice>', appended to 'TMP/frame.log'
#                                ('on_before_test', 'on_after_test')
#
# 'hwut.conf' passes '<app>' and '<choice>' as '$HWUT_TEST $HWUT_CHOICE',
# which hwut sets for the run the check stands around; a test without
# choices has none. 'check' concerns the shop's tests alone. The stock
# ADDS UP where every item's quantity is its opening quantity plus every
# movement of the journal. 'check' needs no lock:
# hwut runs it inside the test run it stands around, and 'collision'
# keeps the shop's two writers apart.
#______________________________________________________________________________
use strict;
use warnings;
use FindBin;
use File::Path qw(make_path);

my $HERE         = $FindBin::Bin;
my $STOCK_PATH   = "$HERE/TMP/stock.txt";      # 'item quantity'
my $JOURNAL_PATH = "$HERE/TMP/journal.txt";    # 'item change source'
my $LOG_PATH     = "$HERE/TMP/frame.log";
my %OPENING      = (apple => 10, pear => 5, plum => 5);
my %SHOP_TEST    = map { $_ => 1 } ("delivery.json", "shop.pl");


sub written {
    # RETURN: nothing. The file 'path' holds 'text', and nothing else.
    my ($path, $text) = @_;
    open(my $fh, ">", $path) or die "fixture.pl: $path: $!\n";
    print $fh $text;
    close $fh;
}


sub open_shop {
    # RETURN: nothing. Writes the opening stock, an empty journal and an
    #         empty log.
    make_path("$HERE/TMP");
    written($STOCK_PATH, join("", map { "$_ $OPENING{$_}\n" } sort keys %OPENING));
    written($JOURNAL_PATH, "");
    written($LOG_PATH, "");
}


sub close_shop {
    # RETURN: nothing. Removes stock, journal and log.
    -e $_ and unlink $_ for $STOCK_PATH, $JOURNAL_PATH, $LOG_PATH;
}


sub summed {
    # RETURN: hash, per item the sum of the second words of its lines in the
    #         file 'path'.
    my ($path) = @_;
    my %sum;
    open(my $fh, "<", $path) or die "fixture.pl: $path: $!\n";
    while (<$fh>) { my ($item, $n) = split; $sum{$item} += $n }
    close $fh;
    return %sum;
}


sub adds_up {
    # RETURN: 1, if every item's stock is its opening quantity plus its
    #            journal's movements;
    #         0, else.
    my %stock   = summed($STOCK_PATH);
    my %journal = summed($JOURNAL_PATH);
    return (grep { ($stock{$_} // "none") ne $OPENING{$_} + ($journal{$_} // 0) } keys %OPENING) ? 0 : 1;
}


sub check {
    # RETURN: nothing. Appends one line to the log for a shop test run.
    my ($when, $test, $choice) = @_;
    return unless defined $test && $SHOP_TEST{$test};
    (my $run = "$test " . ($choice // "")) =~ s/\s+$//;
    open(my $fh, ">>", $LOG_PATH) or die "fixture.pl: $LOG_PATH: $!\n";
    printf $fh "%-6s %-15s %s\n", $when, $run, adds_up() ? "stock adds up" : "STOCK BROKEN";
    close $fh;
}


my $command = $ARGV[0] // "";
if    ($command eq "open")  { open_shop() }
elsif ($command eq "close") { close_shop() }
elsif ($command eq "check") { check(@ARGV[1 .. 3]) }
else {
    print STDERR "usage: fixture.pl open | close | check before|after <app> <choice>\n";
    exit 2;
}
