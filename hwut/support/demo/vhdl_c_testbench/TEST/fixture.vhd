-- SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
-- _____________________________________________________________________________
-- THE SHOP'S FIXTURE -- no test, a helper the directory's 'hwut.conf' calls.
--
--     fixture.exe open           a fresh 'TMP/stock.txt', stocked as below,
--                                an empty 'TMP/journal.txt' and an empty
--                                'TMP/frame.log' ('on_entry', and
--                                'hwut.execute fixture open')
--     fixture.exe close          the three removed ('on_exit')
--     fixture.exe check <when> <app> [<choice>]
--                                 'when' is 'before' or 'after': whether the
--                                 stock adds up around the test run '<app>
--                                 <choice>', appended to 'TMP/frame.log'
--                                 ('on_before_test', 'on_after_test')
--
-- 'hwut.conf' passes '<app>' and '<choice>' as '$HWUT_TEST $HWUT_CHOICE',
-- which hwut sets for the run the check stands around; a test without
-- choices has none. 'check' concerns the shop's tests alone. The stock ADDS
-- UP where every item's quantity is its opening quantity plus every movement
-- of the journal. 'check' needs no lock:
-- hwut runs it inside the test run it stands around, and 'collision'
-- keeps the shop's two writers apart.
-- _____________________________________________________________________________
use std.textio.all;
use work.hwut_vhpi.all;
use work.hwut_pytext.all;
use work.demo_vhpi.all;
use work.demo_stock.all;

entity fixture is
    generic (HWUT_ARGC : natural := 0; HWUT_ARGV1 : string := ""; HERE : string := ".");
end entity;

architecture helper of fixture is
    constant TMP_PATH     : string := HERE & "/TMP";
    constant STOCK_PATH   : string := TMP_PATH & "/stock.txt";
    constant JOURNAL_PATH : string := TMP_PATH & "/journal.txt";
    constant LOG_PATH     : string := TMP_PATH & "/frame.log";
    constant OPENING      : str_list := "apple 10" & LF & "pear 5" & LF & "plum 5" & LF;

    procedure open_shop is
        -- RETURN: nothing; the opening stock, an empty journal and an empty log
        --         stand.
    begin
        make_directory(TMP_PATH);
        put_lines(STOCK_PATH, OPENING, write_mode);
        put_lines(JOURNAL_PATH, "", write_mode);
        put_lines(LOG_PATH, "", write_mode);
    end procedure;

    procedure close_shop is
        -- RETURN: nothing; stock, journal and log do not stand.
    begin remove(STOCK_PATH); remove(JOURNAL_PATH); remove(LOG_PATH); end procedure;

    impure function adds_up return boolean is
        -- RETURN: true, if every item's stock is its opening quantity plus its
        --         journal's movements; false, else.
    begin
        for i in 0 to item_n(OPENING) - 1 loop
            if summed(STOCK_PATH, word(item(OPENING, i), 1))
               /= number_of(word(item(OPENING, i), 2)) + summed(JOURNAL_PATH, word(item(OPENING, i), 1)) then
                return false;
            end if;
        end loop;
        return true;
    end function;

    procedure check(when_text : string; test : string; choice : string) is
        -- RETURN: nothing; one line more in the log, for a shop test run.
        file     f       : text;
        variable l       : line;
        variable verdict : line := new string'("STOCK BROKEN");
    begin
        if test /= "delivery.json" and test /= "shop.vhd" then return; end if;
        if adds_up then verdict := new string'("stock adds up"); end if;
        file_open(f, LOG_PATH, append_mode);
        if choice = "" then write(l, ljust(when_text, 6) & " " & ljust(test, 15) & " " & verdict.all);
        else                write(l, ljust(when_text, 6) & " " & ljust(test & " " & choice, 15) & " " & verdict.all);
        end if;
        writeline(f, l);
        file_close(f);
    end procedure;
begin
    main : process
        variable command : line;
    begin
        command := new string'(argument(1));
        if    command.all = "open"  then open_shop;
        elsif command.all = "close" then close_shop;
        elsif command.all = "check" then check(argument(2), argument(3), argument(4));
        else
            eprint("usage: fixture.exe open | close | check before|after <app> <choice>");
            process_exit(2);
        end if;
        wait;
    end process;
end architecture;
