// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// THE SHOP'S FIXTURE -- no test, a helper the directory's 'hwut.conf' calls.
//
//     fixture.exe open           a fresh 'TMP/stock.txt', stocked as below,
//                                an empty 'TMP/journal.txt' and an empty
//                                'TMP/frame.log' ('on_entry', and
//                                'hwut.execute fixture open')
//     fixture.exe close          the three removed ('on_exit')
//     fixture.exe check <when> <app> [<choice>]
//                                'when' is 'before' or 'after': whether the
//                                stock adds up around the test run '<app>
//                                <choice>', appended to 'TMP/frame.log'
//                                ('on_before_test', 'on_after_test')
//
// 'hwut.conf' passes '<app>' and '<choice>' as '$HWUT_TEST $HWUT_CHOICE',
// which hwut sets for the run the check stands around; a test without
// choices has none. 'check' concerns the shop's tests alone. The stock ADDS
// UP where every item's quantity is its opening quantity plus every movement
// of the journal. 'check' needs no lock:
// hwut runs it inside the test run it stands around, and 'collision'
// keeps the shop's two writers apart.
// _____________________________________________________________________________
import hwut_runner::*;
import shop_stock::*;

localparam string OPENING_ITEM[3] = '{"apple", "pear", "plum"};
localparam int    OPENING_QTY[3]  = '{10, 5, 5};

function automatic void open_shop();
    // RETURN: nothing; the opening stock, an empty journal and an empty log
    //         stand.
    string text = "";
    foreach (OPENING_ITEM[i]) text = {text, $sformatf("%s %0d\n", OPENING_ITEM[i], OPENING_QTY[i])};
    void'(mkdir("TMP", 'o755));
    put_text(STOCK_PATH,   0, text);
    put_text(JOURNAL_PATH, 0, "");
    put_text(LOG_PATH,     0, "");
endfunction

function automatic void close_shop();
    // RETURN: nothing; stock, journal and log are gone.
    void'(remove(STOCK_PATH));
    void'(remove(JOURNAL_PATH));
    void'(remove(LOG_PATH));
endfunction

function automatic int summed(string path, string item);
    // RETURN: the sum of the numbers that the lines of 'item' carry in the
    //         file 'path'; 0 where it has none.
    string item_list[$] = {};
    int    n_list[$] = {};
    int    sum = 0;
    read_rows(path, item_list, n_list);
    foreach (item_list[i]) if (item_list[i] == item) sum += n_list[i];
    return sum;
endfunction

function automatic bit adds_up();
    // RETURN: 1, if every item's stock is its opening quantity plus its
    //         journal's movements; 0, else.
    foreach (OPENING_ITEM[i])
        if (summed(STOCK_PATH, OPENING_ITEM[i]) != OPENING_QTY[i] + summed(JOURNAL_PATH, OPENING_ITEM[i])) return 0;
    return 1;
endfunction

function automatic void check(string when, string test, string choice);
    // RETURN: nothing; one line was appended to the log, for a shop test run.
    string run = choice.len() ? {test, " ", choice} : test;
    int    fd;
    if (test != "delivery.json" && test != "shop.sv") return;
    fd = $fopen(LOG_PATH, "a");
    if (fd == 0) return;
    $fdisplay(fd, "%-6s %-15s %s", when, run, adds_up() ? "stock adds up" : "STOCK BROKEN");
    $fclose(fd);
endfunction

module fixture;
    initial begin
        string command = hwut_sv_argc() > 1 ? hwut_sv_argv(1) : "";
        if      (command == "open")                         open_shop();
        else if (command == "close")                        close_shop();
        else if (command == "check" && hwut_sv_argc() >= 4) check(hwut_sv_argv(2), hwut_sv_argv(3),
                                                                  hwut_sv_argc() > 4 ? hwut_sv_argv(4) : "");
        else begin
            $fdisplay(32'h8000_0002, "usage: fixture.exe open | close | check before|after <app> <choice>");
            exit_(2);
        end
        exit_(0);
    end
endmodule
