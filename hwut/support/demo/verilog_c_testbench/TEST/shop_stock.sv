// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// THE SHOP'S TWO FILES -- no test, the package 'shop.sv' and 'fixture.sv'
// share: where they stand, and how they are read and written.
//
//     TMP/stock.txt      'item quantity', one line per item
//     TMP/journal.txt    'item change source', one line per movement
//     TMP/frame.log      what the fixture found around the shop's tests
//
// 'mkdir' and 'remove' are the C library's, reached through DPI-C.
// _____________________________________________________________________________
package shop_stock;

    localparam string STOCK_PATH   = "TMP/stock.txt";
    localparam string JOURNAL_PATH = "TMP/journal.txt";
    localparam string LOG_PATH     = "TMP/frame.log";

    import "DPI-C" function int mkdir(string path, int unsigned mode);
    import "DPI-C" function int remove(string path);

    function automatic bit exists(string path);
        // RETURN: 1, the file 'path' stands and can be read; 0, else.
        int fd;
        fd = $fopen(path, "r");
        if (fd == 0) return 0;
        $fclose(fd);
        return 1;
    endfunction

    function automatic void put_text(string path, bit append_f, string text);
        // RETURN: nothing; 'text' stands at the end of the file 'path' where
        //         'append_f'; it is all the file holds, else.
        int fd;
        if (append_f) fd = $fopen(path, "a");
        else          fd = $fopen(path, "w");
        if (fd == 0) return;
        if (text.len()) $fwrite(fd, "%s", text);
        $fclose(fd);
    endfunction

    function automatic void read_lines(string path, ref string line_list[$]);
        // RETURN: nothing; 'line_list' holds the lines of the file 'path',
        //         without their newline -- none where it cannot be read.
        int    fd;
        string line;
        line_list = {};
        fd = $fopen(path, "r");
        if (fd == 0) return;
        forever begin
            if ($fgets(line, fd) == 0) break;           // never a 'while' condition
            if (line.len() && line[line.len() - 1] == "\n") line = line.substr(0, line.len() - 2);
            line_list.push_back(line);
        end
        $fclose(fd);
    endfunction

    function automatic void read_rows(string path, ref string item_list[$], ref int n_list[$]);
        // RETURN: nothing; 'item_list' and 'n_list' hold the first two words of
        //         every line of the file 'path': a quantity in the stock, a
        //         change in the journal.
        string line_list[$] = {};
        item_list = {};
        n_list    = {};
        read_lines(path, line_list);
        foreach (line_list[i]) begin
            string item;
            int    n;
            if ($sscanf(line_list[i], "%s %d", item, n) != 2) continue;
            item_list.push_back(item);
            n_list.push_back(n);
        end
    endfunction

endpackage
