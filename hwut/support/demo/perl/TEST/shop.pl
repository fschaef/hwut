#! /usr/bin/env perl
#
# @hwut {
#     title:     "Demo: a shop's stock -- what the directory's hwut.conf arranges"
#     tolerance { stderr_ignored: true }
#     choices {
#         sell   { requirements: ["$p.region.unordered_table", "$p.compare.stderr_ignored", "$p.conf.collision"] }
#         report { requirements: ["$p.conf.output_file", "$p.region.keyed_table_separator", "$p.conf.dependency",
#                              "$p.conf.frame_scripts", "$p.conf.test_scripts", "$p.compare.stderr_ignored"]
#                  output:   ["<stdout>", "stock.csv"] }
#     }
# }
#
#______________________________________________________________________________
#
# SUBJECT  the stock of a small shop, kept in two text files in 'TMP/': a
#          delivery comes in, three clerks sell at once, and the stock is
#          reported.
#              stock.txt     'item quantity', one line per item
#              journal.txt   'item change source', one line per movement
# REQUIREMENT  Every movement of the stock is journalled, so that the stock
#              always ADDS UP: opening quantity plus the journal's movements.
#
# THE DIRECTORY ARRANGES WHAT NO SINGLE TEST CAN -- in 'hwut.conf' beside
# this file, read it first. hwut, when it enters this directory:
#
#     on_entry        'fixture.pl open': a fresh stock and journal
#     on_before_test  'fixture.pl check before $HWUT_TEST $HWUT_CHOICE',
#     on_after_test   'fixture.pl check after ...': around every test run,
#                     whether the stock adds up, into 'TMP/frame.log' --
#                     hwut sets the two variables for the run
#     on_exit         'fixture.pl close'
#     apps            'delivery.json' is a test, though it carries no
#                     header: JSON has no comment to carry one. 'admit'
#                     takes it out of the files hwut ignores by default
#                     ('*.json'); 'execute' says how it is run --
#                     'shop.pl deliver delivery.json'.
#     collision       'delivery.json' and 'shop.pl sell' both read the
#                     stock, change it and write it back. Run at the same
#                     time, one would overwrite what the other wrote. The
#                     clerks' mutex holds within one process and does not
#                     help here: NOTHING BUT 'collision' keeps the two
#                     apart. hwut never runs them at once.
#     dependency      'shop.pl report' runs after both, whatever their
#                     verdict: it reports what they left.
#
# STDERR  Every movement of the stock is logged on stderr, as a server would.
#
# A word on stderr fails a run ('unexpected stderr') unless the header says
# 'stderr_ignored: true': the words there are on purpose, and no error.
#
# CHOICES
#
# sell     three clerks sell at once, each in a thread of its own; a mutex
#          lets one at a time at the stock. The sales are printed as '##!
#          table unordered sep={;}': rows of 'item;qty', in any order -- and
#          no column is a key, 'apple;1' stands four times.
#
# report   the stock, as '##! table key=0 sep={;}', and the same rows
#          written to 'stock.csv': 'output' names the file, hwut reads it
#          after the run and compares it with its own GOOD. Then the frame
#          log of the shop's tests: what 'on_before_test' and 'on_after_test'
#          found around the delivery and the sale ('##! potpourri': which
#          ran first is free), and before this report.
#
# deliver  (no choice -- 'execute' of 'delivery.json' calls it) books a
#          delivery note: every line on the stock and into the journal.
#______________________________________________________________________________
use strict;
use warnings;
use FindBin;
use JSON::PP;
use threads;
use threads::shared;

my $HERE         = $FindBin::Bin;
my $STOCK_PATH   = "$HERE/TMP/stock.txt";
my $JOURNAL_PATH = "$HERE/TMP/journal.txt";
my $LOG_PATH     = "$HERE/TMP/frame.log";

#  What each clerk sells, one item per sale.
my @CLERK = (["anna",  ["apple", "apple", "pear"]],
             ["ben",   ["apple", "plum"]],
             ["chloe", ["apple"]]);


sub stock_read {
    # RETURN: hash, the quantity of every item in stock.
    # Exits 1 where there is no stock: 'on_entry' writes it.
    open(my $fh, "<", $STOCK_PATH) or do {
        print STDERR "shop.pl: no $STOCK_PATH -- 'on_entry' writes it; by hand: "
                   . "'hwut.execute fixture open'\n";
        exit 1;
    };
    my %stock = map { split } <$fh>;
    close $fh;
    return %stock;
}


sub move {
    # RETURN: nothing. The stock of 'item' is changed by 'delta', the movement
    #         journalled as from 'source' and logged on stderr. Dies where the
    #         shop has no such item; nothing is changed then.
    #
    # READ, CHANGE, WRITE BACK: who calls it sees to it that nobody else does
    # so meanwhile -- the clerks by their mutex, two test runs by 'collision'.
    my ($item, $delta, $source) = @_;
    my %stock = stock_read();
    die "the shop has no '$item'\n" unless exists $stock{$item};
    $stock{$item} += $delta;
    open(my $fh, ">", $STOCK_PATH) or die "$STOCK_PATH: $!\n";
    print $fh "$_ $stock{$_}\n" for sort keys %stock;
    close $fh;
    my $movement = sprintf("%s %+d %s\n", $item, $delta, $source);
    open($fh, ">>", $JOURNAL_PATH) or die "$JOURNAL_PATH: $!\n";
    print $fh $movement;
    close $fh;
    print STDERR "moved: $movement";
}


sub deliver {
    # RETURN: nothing. Books the delivery note in 'path' and prints it.
    my ($path) = @_;
    open(my $fh, "<", $path) or die "shop.pl: $path: $!\n";
    my $note = decode_json(do { local $/; <$fh> });
    close $fh;
    move($_->{item}, $_->{qty}, $note->{note}) for @{$note->{lines}};
    print "delivery note $note->{note} from $note->{supplier}:\n";
    printf "    %-6s +%d\n", $_->{item}, $_->{qty} for @{$note->{lines}};
}


sub sell {
    # RETURN: nothing. Three clerks sell at once; prints every sale. Dies
    #         where a sale fails.
    my @sale  :shared;
    my $mutex :shared;
    stock_read();                            # exits here where there is no shop
    my @pool  = map {
        my ($name, $item_list) = @$_;
        threads->create(sub {
            for my $item (@$item_list) {
                lock($mutex);                # held to the end of the block
                move($item, -1, $name);
                push @sale, "$item;1";
            }
        });
    } @CLERK;
    $_->join for @pool;
    my @error = grep { defined } map { $_->error } @pool;
    die "shop.pl: a sale failed -- @error" if @error;
    print "sales, item;qty -- in the order the clerks booked them:\n";
    print "##! table unordered sep={;}\n";
    print "$_\n" for @sale;
    print "####\n";
}


sub report {
    # RETURN: nothing. Prints the stock and the frame log; writes 'stock.csv'.
    my %stock = stock_read();
    my @row   = map { [$_, $stock{$_}] } sort { $stock{$a} <=> $stock{$b} || $a cmp $b } keys %stock;
    open(my $fh, ">", "$HERE/stock.csv") or die "shop.pl: stock.csv: $!\n";
    print $fh "item;qty\n";
    printf $fh "%s;%d\n", @$_ for sort { $a->[0] cmp $b->[0] } @row;
    close $fh;
    print "stock, item;qty (also written to stock.csv):\n";
    print "##! table key=0 sep={;}\n";
    printf "%s;%d\n", @$_ for @row;
    print "####\n";
    open($fh, "<", $LOG_PATH) or die "shop.pl: $LOG_PATH: $!\n";
    my @line = map { s/\s+$//r } <$fh>;
    close $fh;
    print "the frame, around the delivery and the sale:\n";
    print "##! potpourri\n";
    print "$_\n" for grep { index($_, "shop.pl report") < 0 } @line;
    print "####\n";
    print "$_\n" for grep { index($_, "shop.pl report") >= 0 } @line;
}


my $command = $ARGV[0] // "";
if    ($command eq "deliver") { deliver($ARGV[1]) }
elsif ($command eq "sell")    { sell() }
elsif ($command eq "report")  { report() }
else {
    print "choices: sell, report\n";
    exit 1;
}
print "<hwut-end>\n";
