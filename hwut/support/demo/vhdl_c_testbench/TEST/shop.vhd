-- @hwut {
--     title:     "Demo: a shop's stock -- what the directory's hwut.conf arranges"
--     tools:     ["dev.ghdl"]
--     build     { framework: "make", target: "%.exe" }
--     execute:   "%( dev.sh ./%.exe %{choice} )"
--     tolerance { stderr_ignored: true }
--     choices {
--         sell   { requirements: ["$p.region.unordered_table", "$p.compare.stderr_ignored", "$p.conf.collision"] }
--         report { requirements: ["$p.conf.output_file", "$p.region.keyed_table_separator", "$p.conf.dependency",
--                              "$p.conf.frame_scripts", "$p.conf.test_scripts", "$p.compare.stderr_ignored"]
--                  output:   ["<stdout>", "stock.csv"] }
--     }
-- }
--
-- SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
-- _____________________________________________________________________________
-- SUBJECT  the stock of a small shop, kept in two text files in 'TMP/': a
--          delivery comes in, three clerks sell at once, and the stock is
--          reported.
--              stock.txt     'item quantity', one line per item
--              journal.txt   'item change source', one line per movement
-- REQUIREMENT  Every movement of the stock is journalled, so that the stock
--              always ADDS UP: opening quantity plus the journal's movements.
--
-- THE DIRECTORY ARRANGES WHAT NO SINGLE TEST CAN -- in 'hwut.conf' beside
-- this file, read it first. hwut, when it enters this directory:
--
--     on_entry        builds the helpers, then 'fixture.exe open': a fresh
--                     stock and journal
--     on_before_test  'fixture.exe check before $HWUT_TEST $HWUT_CHOICE',
--     on_after_test   'fixture.exe check after ...': around every test run,
--                     whether the stock adds up, into 'TMP/frame.log'
--     on_exit         'fixture.exe close'
--     apps            'delivery.json' is a test, though it carries no
--                     header; 'admit' takes it out of the files hwut ignores
--                     by default ('*.json'); 'execute' says how it is run --
--                     'shop.exe deliver delivery.json'.
--     collision       'delivery.json' and 'shop.vhd sell' both read the
--                     stock, change it and write it back. Run at the same
--                     time, one would overwrite what the other wrote. The
--                     clerks' protected type holds within one simulation
--                     and does not help here: NOTHING BUT 'collision' keeps
--                     the two apart. hwut never runs them at once.
--     dependency      'shop.vhd report' runs after both, whatever their
--                     verdict: it reports what they left.
--
-- STDERR  Every movement of the stock is logged on stderr, as a server would;
-- the header says 'stderr_ignored: true': the words there are on purpose.
--
-- CHOICES
--
-- sell     three clerks sell at once, each a process, a drawn time between two
--          sales. A protected type is VHDL's mutex: 'Till' lets one process
--          at a time at the stock. The sales are printed as '##! table
--          unordered sep={;}': rows of 'item;qty', in any order.
-- report   the stock, as '##! table key=0 sep={;}', and the same rows
--          written to 'stock.csv': 'output' names the file, hwut compares it
--          with its own GOOD. Then the frame log of the shop's tests
--          ('##! potpourri': which ran first is free), and before this report.
-- deliver  (no choice -- 'execute' of 'delivery.json' calls it) books a
--          delivery note: every line on the stock and into the journal.
-- _____________________________________________________________________________
use std.textio.all;
use work.hwut_vhpi.all;
use work.hwut_pytext.all;
use work.demo_vhpi.all;
use work.demo_stock.all;

entity shop is
    generic (HWUT_ARGC : natural := 0; HWUT_ARGV1 : string := ""; HERE : string := ".");
end entity;

architecture test of shop is
    constant STOCK_PATH   : string := HERE & "/TMP/stock.txt";
    constant JOURNAL_PATH : string := HERE & "/TMP/journal.txt";
    constant LOG_PATH     : string := HERE & "/TMP/frame.log";

    --  What each clerk sells, one item per sale.
    function clerk_name(c : natural) return string is
        -- RETURN: string, the name of clerk 'c'.
    begin
        case c is when 0 => return "anna"; when 1 => return "ben"; when others => return "chloe"; end case;
    end function;
    function clerk_items(c : natural) return str_list is
        -- RETURN: str_list, what clerk 'c' sells.
    begin
        case c is
            when 0      => return "apple" & LF & "apple" & LF & "pear" & LF;
            when 1      => return "apple" & LF & "plum" & LF;
            when others => return "apple" & LF;
        end case;
    end function;

    impure function stock_read return str_list is
        -- RETURN: str_list, the lines of the stock, 'item quantity' each. Ends
        --         the process (1) where there is none: 'on_entry' writes it.
    begin
        if not exists(STOCK_PATH) then
            eprint("shop.exe: no " & STOCK_PATH & " -- 'on_entry' writes it; by hand: 'hwut.execute fixture open'");
            process_exit(1);
        end if;
        return lines_of(STOCK_PATH);
    end function;

    procedure move(item_text : string; delta : integer; source : string) is
        -- RETURN: nothing; the stock of 'item_text' is changed by 'delta', the
        --         movement journalled as from 'source' and logged on stderr.
        --         Ends the process (1) where the shop has no such item; nothing
        --         is changed then.
        --
        -- READ, CHANGE, WRITE BACK: who calls it sees to it that nobody else
        -- does so meanwhile -- the clerks by 'Till', two test runs by
        -- 'collision'.
        constant old_list : str_list := stock_read;
        variable new_list : line := new string'("");
        variable found_f  : boolean := false;
        variable movement : line;
    begin
        for i in 0 to item_n(old_list) - 1 loop
            if word(item(old_list, i), 1) = item_text then
                new_list := new string'(new_list.all & item_text & " "
                                        & integer'image(number_of(word(item(old_list, i), 2)) + delta) & LF);
                found_f  := true;
            else
                new_list := new string'(new_list.all & item(old_list, i) & LF);
            end if;
        end loop;
        if not found_f then
            eprint("shop.exe: the shop has no '" & item_text & "'");
            process_exit(1);
        end if;
        put_lines(STOCK_PATH, new_list.all, write_mode);
        if delta < 0 then movement := new string'(item_text & " " & integer'image(delta) & " " & source);
        else              movement := new string'(item_text & " +" & integer'image(delta) & " " & source);
        end if;
        put_lines(JOURNAL_PATH, movement.all & LF, append_mode);
        eprint("moved: " & movement.all);
    end procedure;

    type Till is protected
        procedure sell(item_text : string; clerk : string);
        procedure finished;
        impure function sales return str_list;
        impure function finished_n return natural;
    end protected;
    type Till is protected body
        variable sale_text : line := new string'("");
        variable n         : natural := 0;
        procedure sell(item_text : string; clerk : string) is
            -- RETURN: nothing; 'clerk' has sold one 'item_text'.
        begin
            move(item_text, -1, clerk);
            sale_text := new string'(sale_text.all & item_text & ";1" & LF);
        end procedure;
        procedure finished is
            -- RETURN: nothing; one more clerk is done.
        begin n := n + 1; end procedure;
        impure function sales return str_list is
            -- RETURN: str_list, the sales in the order booked.
        begin return sale_text.all; end function;
        impure function finished_n return natural is
            -- RETURN: natural, the clerks done.
        begin return n; end function;
    end protected body;

    shared variable rng    : ClockRandom;
    shared variable till_0 : Till;
    signal sell_go : boolean := false;

    function field(row : string; n : positive) return string is
        -- RETURN: string, the column 'n' (from 1) of the ';'-separated 'row'.
        variable k     : positive := 1;
        variable first : integer  := row'left;
    begin
        for i in row'range loop
            if row(i) = ';' then
                if k = n then return row(first to i - 1); end if;
                k := k + 1; first := i + 1;
            end if;
        end loop;
        if k = n then return row(first to row'right); end if;
        return "";
    end function;

    function contains(text : string; part : string) return boolean is
        -- RETURN: true, 'part' stands somewhere in 'text'; false, else.
    begin
        for i in text'left to text'right - part'length + 1 loop
            if text(i to i + part'length - 1) = part then return true; end if;
        end loop;
        return false;
    end function;

    function rstrip(text : string) return string is
        -- RETURN: string, 'text' without its trailing blanks.
        variable n : integer := text'right;
    begin
        while n >= text'left and text(n) = ' ' loop n := n - 1; end loop;
        return text(text'left to n);
    end function;

    --  THE DELIVERY NOTE: JSON, read as the words it is made of -- a string,
    --  a number, or one of ':,{}[]'.
    impure function json_words(text : string) return str_list is
        -- RETURN: str_list, the words of the JSON 'text': a string without its
        --         quotes (no escapes are read), a number, or a sign.
        variable words : line := new string'("");
        variable i, j  : integer := text'left;
    begin
        while i <= text'right loop
            case text(i) is
                when '"' =>
                    j := i + 1;
                    while text(j) /= '"' loop j := j + 1; end loop;
                    words := new string'(words.all & text(i + 1 to j - 1) & LF);
                    i := j + 1;
                when '0' to '9' | '-' =>
                    j := i;
                    while j < text'right and (text(j + 1) = '-' or (text(j + 1) >= '0' and text(j + 1) <= '9')) loop
                        j := j + 1;
                    end loop;
                    words := new string'(words.all & text(i to j) & LF);
                    i := j + 1;
                when ':' | ',' | '{' | '}' | '[' | ']' =>
                    words := new string'(words.all & text(i) & LF);
                    i := i + 1;
                when others =>
                    i := i + 1;
            end case;
        end loop;
        return words.all;
    end function;

    procedure deliver(path : string) is
        -- RETURN: nothing; books the delivery note in 'path' and prints it.
        constant words : str_list := json_words(lines_of(path));
        variable note, supplier, item_text : line := new string'("");
        variable lines : line := new string'("");       -- 'item;qty' & LF, in order
    begin
        for i in 0 to item_n(words) - 3 loop
            if item(words, i + 1) = ":" then
                if    item(words, i) = "note"     then note      := new string'(item(words, i + 2));
                elsif item(words, i) = "supplier" then supplier  := new string'(item(words, i + 2));
                elsif item(words, i) = "item"     then item_text := new string'(item(words, i + 2));
                elsif item(words, i) = "qty"      then
                    lines := new string'(lines.all & item_text.all & ";" & item(words, i + 2) & LF);
                end if;
            end if;
        end loop;
        for i in 0 to item_n(lines.all) - 1 loop
            move(field(item(lines.all, i), 1), number_of(field(item(lines.all, i), 2)), note.all);
        end loop;
        print("delivery note " & note.all & " from " & supplier.all & ":");
        for i in 0 to item_n(lines.all) - 1 loop
            print("    " & ljust(field(item(lines.all, i), 1), 6) & " +" & field(item(lines.all, i), 2));
        end loop;
    end procedure;

    function csv_row(row : string) return string is
        -- RETURN: string, 'item;quantity' of the stock's line 'row'.
    begin return word(row, 1) & ";" & word(row, 2); end function;

    function before(a : string; b : string; by_quantity_f : boolean) return boolean is
        -- RETURN: true, the stock's line 'a' comes before 'b': by quantity
        --         first where 'by_quantity_f', by item else; false, else.
    begin
        if by_quantity_f and word(a, 2) /= word(b, 2) then return number_of(word(a, 2)) < number_of(word(b, 2)); end if;
        return word(a, 1) < word(b, 1);
    end function;

    function ordered(line_list : str_list; by_quantity_f : boolean) return str_list is
        -- RETURN: str_list, the stock's lines in the order of 'before', each as
        --         'item;quantity'.
        constant N      : natural := item_n(line_list);
        variable result : line := new string'("");
        variable rank   : natural;
    begin
        for r in 0 to N - 1 loop             -- the line that 'r' others come before
            for i in 0 to N - 1 loop
                rank := 0;
                for k in 0 to N - 1 loop
                    if before(item(line_list, k), item(line_list, i), by_quantity_f) then rank := rank + 1; end if;
                end loop;
                if rank = r then result := new string'(result.all & csv_row(item(line_list, i)) & LF); end if;
            end loop;
        end loop;
        return result.all;
    end function;

    procedure report_stock is
        -- RETURN: nothing; prints the stock and the frame log; writes
        --         'stock.csv'.
        constant stock   : str_list := stock_read;
        constant by_size : str_list := ordered(stock, true);
        constant frame   : str_list := lines_of(LOG_PATH);
    begin
        put_lines(HERE & "/stock.csv", "item;qty" & LF & ordered(stock, false), write_mode);
        print("stock, item;qty (also written to stock.csv):");
        print("##! table key=0 sep={;}");
        for i in 0 to item_n(by_size) - 1 loop print(item(by_size, i)); end loop;
        print("####");
        print("the frame, around the delivery and the sale:");
        print("##! potpourri");
        for i in 0 to item_n(frame) - 1 loop
            if not contains(item(frame, i), "shop.vhd report") then print(rstrip(item(frame, i))); end if;
        end loop;
        print("####");
        for i in 0 to item_n(frame) - 1 loop
            if contains(item(frame, i), "shop.vhd report") then print(rstrip(item(frame, i))); end if;
        end loop;
    end procedure;
begin
    main : process
        variable command : line;
        variable stock   : line;
    begin
        rng.init;
        command := new string'(argument(1));
        if command.all = "deliver" then
            deliver(argument(2));
        elsif command.all = "sell" then
            stock := new string'(stock_read);    -- ends here where there is no shop
            sell_go <= true;
            wait for 0 ns;
            while till_0.finished_n < 3 loop wait for 1 ms; end loop;
            print("sales, item;qty -- in the order the clerks booked them:");
            print("##! table unordered sep={;}");
            for i in 0 to item_n(till_0.sales) - 1 loop print(item(till_0.sales, i)); end loop;
            print("####");
        elsif command.all = "report" then
            report_stock;
        else
            print("choices: sell, report");
            process_exit(1);
        end if;
        print("<hwut-end>");
        wait;
    end process;

    clerks : for c in 0 to 2 generate
        clerk : process
            constant item_list : str_list := clerk_items(c);
        begin
            wait until sell_go;
            for i in 0 to item_n(item_list) - 1 loop
                wait for rng.uniform(0.0, 5.0) * 1 ms;
                till_0.sell(item(item_list, i), clerk_name(c));
            end loop;
            till_0.finished;
            wait;
        end process;
    end generate;
end architecture;
