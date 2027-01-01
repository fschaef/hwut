// @hwut {
//     title:     "Demo: a shop's stock -- what the directory's hwut.conf arranges"
//     build     { framework: "make", target: "%.exe"
//                 caps { memory_mb: 2048, file_size_mb: 256, disk_mb: 1024 } }
//     tolerance { stderr_ignored: true }
//     choices {
//         sell   { requirements: ["$p.region.unordered_table", "$p.compare.stderr_ignored", "$p.conf.collision"] }
//         report { requirements: ["$p.conf.output_file", "$p.region.keyed_table_separator", "$p.conf.dependency",
//                              "$p.conf.frame_scripts", "$p.conf.test_scripts", "$p.compare.stderr_ignored"]
//                  output:   ["<stdout>", "stock.csv"] }
//     }
// }
//
// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// SUBJECT  the stock of a small shop, kept in two text files in 'TMP/': a
//          delivery comes in, three clerks sell at once, and the stock is
//          reported.
//              stock.txt     'item quantity', one line per item
//              journal.txt   'item change source', one line per movement
// REQUIREMENT  Every movement of the stock is journalled, so that the stock
//              always ADDS UP: opening quantity plus the journal's movements.
//
// THE DIRECTORY ARRANGES WHAT NO SINGLE TEST CAN -- in 'hwut.conf' beside
// this file, read it first. hwut, when it enters this directory:
//
//     on_entry        builds the helpers ('make'), then 'fixture.exe open':
//                     a fresh stock and journal
//     on_before_test  'fixture.exe check before $HWUT_TEST $HWUT_CHOICE',
//     on_after_test   'fixture.exe check after ...': around every test run,
//                     whether the stock adds up, into 'TMP/frame.log' --
//                     hwut sets the two variables for the run
//     on_exit         'fixture.exe close'
//     apps            'delivery.json' is a test, though it carries no
//                     header: JSON has no comment to carry one. 'admit'
//                     takes it out of the files hwut ignores by default
//                     ('*.json'); 'execute' says how it is run --
//                     'shop.exe deliver delivery.json'.
//     collision       'delivery.json' and 'shop.sv sell' both read the
//                     stock, change it and write it back. Run at the same
//                     time, one would overwrite what the other wrote. The
//                     clerks' mutex holds within one process and does not
//                     help here: NOTHING BUT 'collision' keeps the two
//                     apart. hwut never runs them at once.
//     dependency      'shop.sv report' runs after both, whatever their
//                     verdict: it reports what they left.
//
// STDERR  Every movement of the stock is logged on stderr, as a server would.
//
// A word on stderr fails a run ('unexpected stderr') unless the header says
// 'stderr_ignored: true': the words there are on purpose, and no error.
//
// THE DELIVERY NOTE, JSON, is read by 'hwucon' -- HWUCON reads JSON as it
// stands, the note's outer object bound to a key.
//
// CHOICES
//
// sell     three clerks sell at once, each a PROCESS of the simulation, a
//          delay drawn between two sales; a 'semaphore' of one key, the
//          language's mutex, lets one at a time at the stock. The sales are
//          printed as '##! table unordered sep={;}': rows of 'item;qty', in
//          any order -- and no column is a key, 'apple;1' stands four times.
//
// report   the stock, as '##! table key=0 sep={;}', and the same rows
//          written to 'stock.csv': 'output' names the file, hwut reads it
//          after the run and compares it with its own GOOD. Then the frame
//          log of the shop's tests: what 'on_before_test' and
//          'on_after_test' found around the delivery and the sale ('##!
//          potpourri': which ran first is free), and before this report.
//
// deliver  (no choice -- 'execute' of 'delivery.json' calls it) books a
//          delivery note: every line on the stock and into the journal.
// _____________________________________________________________________________
import hwut_runner::*;
import hwucon::*;
import deterministic_random::*;
import shop_stock::*;

module shop;
    timeunit 1ms;
    timeprecision 1us;

    DeterministicStream stream;
    semaphore           mutex = new(1);

    function automatic void stock_read(ref string item_list[$], ref int qty_list[$]);
        // RETURN: nothing; 'item_list' holds every item in stock, 'qty_list'
        //         its quantity. Exits 1 where there is no stock: 'on_entry'
        //         writes it.
        if (!exists(STOCK_PATH)) begin
            $fdisplay(32'h8000_0002, "shop.exe: no %s -- 'on_entry' writes it; by hand: 'hwut.execute fixture open'",
                      STOCK_PATH);
            exit_(1);
        end
        read_rows(STOCK_PATH, item_list, qty_list);
    endfunction

    function automatic void move(string item, int delta, string source);
        // RETURN: nothing; the stock of 'item' is changed by 'delta', the
        //         movement journalled as from 'source' and logged on stderr.
        //         Exits 1 where the shop has no such item; nothing is changed
        //         then.
        //
        // READ, CHANGE, WRITE BACK: who calls it sees to it that nobody else
        // does so meanwhile -- the clerks by their mutex, two test runs by
        // 'collision'.
        string item_list[$] = {};
        int    qty_list[$] = {};
        string text = "", movement;
        bit    found_f = 0;
        stock_read(item_list, qty_list);
        foreach (item_list[i]) begin
            if (item_list[i] == item) begin qty_list[i] += delta; found_f = 1; end
            text = {text, $sformatf("%s %0d\n", item_list[i], qty_list[i])};
        end
        if (!found_f) begin
            $fdisplay(32'h8000_0002, "shop.exe: the shop has no '%s'", item);
            exit_(1);
        end
        put_text(STOCK_PATH, 0, text);
        movement = $sformatf("%s %s%0d %s", item, delta < 0 ? "" : "+", delta, source);
        put_text(JOURNAL_PATH, 1, {movement, "\n"});
        $fdisplay(32'h8000_0002, "moved: %s", movement);
    endfunction

    function automatic void deliver(string path);
        // RETURN: nothing; the delivery note in 'path' was booked and printed.
        string     text_list[$] = {};
        string     text = "delivery: ";
        Fault      fault_list[$] = {};
        ObjectNode document, note;
        ListNode   lines;
        ScalarNode name, supplier;
        string     item[$] = {};
        int        qty[$] = {};
        read_lines(path, text_list);
        foreach (text_list[i]) text = {text, i == 0 ? "" : "\n", text_list[i]};
        document = parse(text, path, fault_list);
        foreach (fault_list[i]) $fdisplay(32'h8000_0002, "%s", fault_list[i].to_string());
        if (fault_list.size() || !$cast(note, document.get("delivery"))) begin
            $fdisplay(32'h8000_0002, "shop.exe: '%s' is no delivery note", path);
            exit_(1);
        end
        void'($cast(name, note.get("note")));
        void'($cast(supplier, note.get("supplier")));
        void'($cast(lines, note.get("lines")));
        foreach (lines.item_list[i]) begin
            ObjectNode line;
            ScalarNode field;
            void'($cast(line, lines.item_list[i]));
            void'($cast(field, line.get("item")));   item.push_back(field.s);
            void'($cast(field, line.get("qty")));    qty.push_back(int'(field.i));
        end
        foreach (item[i]) move(item[i], qty[i], name.s);
        $display("delivery note %s from %s:", name.s, supplier.s);
        foreach (item[i]) $display("    %-6s +%0d", item[i], qty[i]);
    endfunction

    task automatic clerk(string name, string item_list[$], ref string sale_list[$]);
        // RETURN: nothing; the clerk 'name' sold 'item_list', one item per
        //         sale, each noted in 'sale_list'.
        foreach (item_list[i]) begin
            #(5.0 * stream.next_float());
            mutex.get(1);
            move(item_list[i], -1, name);
            sale_list.push_back({item_list[i], ";1"});
            mutex.put(1);
        end
    endtask

    task automatic sell();
        // RETURN: nothing; three clerks sold at once; every sale was printed.
        string sale_list[$] = {};
        string anna[$] = {}, ben[$] = {}, chloe[$] = {};
        string stock[$] = {};
        int    qty[$] = {};
        //  What each clerk sells, one item per sale.
        anna.push_back("apple"); anna.push_back("apple"); anna.push_back("pear");
        ben.push_back("apple");  ben.push_back("plum");
        chloe.push_back("apple");
        stock_read(stock, qty);              // exits here where there is no shop
        fork
            clerk("anna",  anna,  sale_list);
            clerk("ben",   ben,   sale_list);
            clerk("chloe", chloe, sale_list);
        join
        $display("sales, item;qty -- in the order the clerks booked them:");
        $display("##! table unordered sep={;}");
        foreach (sale_list[i]) $display("%s", sale_list[i]);
        $display("####");
    endtask

    function automatic void report();
        // RETURN: nothing; the stock and the frame log were printed;
        //         'stock.csv' was written.
        string item_list[$] = {};
        int    qty_list[$] = {};
        string line_list[$] = {};
        string text = "item;qty\n";
        int    order[$] = {};
        stock_read(item_list, qty_list);
        foreach (item_list[i]) begin         // 'order': by item
            int k = 0;
            while (k < order.size() && item_list[order[k]] < item_list[i]) k++;
            order.insert(k, i);
        end
        foreach (order[k]) text = {text, $sformatf("%s;%0d\n", item_list[order[k]], qty_list[order[k]])};
        put_text("stock.csv", 0, text);
        $display("stock, item;qty (also written to stock.csv):");
        $display("##! table key=0 sep={;}");
        while (order.size()) begin           // the smallest quantity first
            int least = 0;
            foreach (order[k]) if (qty_list[order[k]] < qty_list[order[least]]) least = k;
            $display("%s;%0d", item_list[order[least]], qty_list[order[least]]);
            order.delete(least);
        end
        $display("####");
        read_lines(LOG_PATH, line_list);
        $display("the frame, around the delivery and the sale:");
        $display("##! potpourri");
        foreach (line_list[i]) if (!contains(line_list[i], "shop.sv report")) $display("%s", line_list[i]);
        $display("####");
        foreach (line_list[i]) if (contains(line_list[i], "shop.sv report")) $display("%s", line_list[i]);
    endfunction

    function automatic bit contains(string text, string part);
        // RETURN: 1, 'part' stands in 'text'; 0, else.
        for (int i = 0; i + part.len() <= text.len(); i++)
            if (text.substr(i, i + part.len() - 1) == part) return 1;
        return 0;
    endfunction

    initial begin
        string  command = hwut_sv_argc() > 1 ? hwut_sv_argv(1) : "";
        longint seed = 0;
        int     fd;
        fd = $fopen("/dev/urandom", "rb");
        if (fd != 0) begin void'($fread(seed, fd)); $fclose(fd); end
        seed   = (seed ^ (seed >> 31)) & 'h7FFFFFFF;
        stream = new(seed == 0 ? 1 : seed);
        if      (command == "deliver" && hwut_sv_argc() > 2) deliver(hwut_sv_argv(2));
        else if (command == "sell")                         sell();
        else if (command == "report")                       report();
        else begin
            $display("choices: sell, report");
            exit_(1);
        end
        $display("<hwut-end>");
        exit_(0);
    end
endmodule
