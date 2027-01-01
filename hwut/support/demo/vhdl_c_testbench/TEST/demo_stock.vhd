-- SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
-- _____________________________________________________________________________
--
-- PURPOSE: THE SHOP'S TWO FILES, read and written for 'shop.vhd' and
--          'fixture.vhd' -- no test.
--
--     TMP/stock.txt      'item quantity', one line per item
--     TMP/journal.txt    'item change source', one line per movement
--
-- A file's lines are a str_list, each ended by LF.
-- _____________________________________________________________________________
use std.textio.all;
use work.hwut_pytext.all;

package demo_stock is
    impure function lines_of(path : string) return str_list;
    procedure put_lines(path : string; line_list : str_list; mode : file_open_kind);
    function word(row : string; n : positive) return string;
    function number_of(text : string) return integer;
    impure function summed(path : string; item_text : string) return integer;
end package;

package body demo_stock is
    impure function lines_of(path : string) return str_list is
        -- RETURN: str_list, the lines of the file 'path'.
        file     f    : text open read_mode is path;
        variable l    : line;
        variable text : line := new string'("");
    begin
        while not endfile(f) loop readline(f, l); text := new string'(text.all & l.all & LF); end loop;
        return text.all;
    end function;

    procedure put_lines(path : string; line_list : str_list; mode : file_open_kind) is
        -- RETURN: nothing; the lines 'line_list' are all the file 'path' holds
        --         ('write_mode'), or stand at its end ('append_mode').
        file     f : text;
        variable l : line;
    begin
        file_open(f, path, mode);
        for i in 0 to item_n(line_list) - 1 loop write(l, item(line_list, i)); writeline(f, l); end loop;
        file_close(f);
    end procedure;

    function word(row : string; n : positive) return string is
        -- RETURN: string, the word 'n' (from 1) of 'row', its words separated
        --         by one blank; "" where it has none.
        variable k     : positive := 1;
        variable first : integer  := row'left;
    begin
        for i in row'range loop
            if row(i) = ' ' then
                if k = n then return row(first to i - 1); end if;
                k := k + 1; first := i + 1;
            end if;
        end loop;
        if k = n then return row(first to row'right); end if;
        return "";
    end function;

    function number_of(text : string) return integer is
        -- RETURN: integer, the number 'text' writes, with or without a sign.
        variable n : natural := 0;
    begin
        for i in text'range loop
            if text(i) >= '0' and text(i) <= '9' then n := 10 * n + character'pos(text(i)) - character'pos('0'); end if;
        end loop;
        if text'length > 0 and text(text'left) = '-' then return -n; end if;
        return n;
    end function;

    impure function summed(path : string; item_text : string) return integer is
        -- RETURN: integer, the sum of the numbers that the lines of 'item_text'
        --         carry in the file 'path'; 0 where it has none.
        constant line_list : str_list := lines_of(path);
        variable sum       : integer := 0;
    begin
        for i in 0 to item_n(line_list) - 1 loop
            if word(item(line_list, i), 1) = item_text then sum := sum + number_of(word(item(line_list, i), 2)); end if;
        end loop;
        return sum;
    end function;
end package body;
