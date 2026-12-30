-- SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
-- _____________________________________________________________________________
--
-- PURPOSE: PARSE HWUCON, THE SPECIFICATION LANGUAGE, INTO THE
--          ANNOTATED TREE -- the port of 'python/hwucon.py': every key,
--          every value and every block carries its file-relative position.
--          A THIN FACE over the C parser '../c/hwucon.c' by VHPIDIRECT;
--          the tree it builds is handed over into VHDL's own records.
--
--     variable document : HwuconNodeAccess;
--     variable faults   : HwuconFaultVectorAccess;
--     parse("a: 1" & LF & "b: ""x""" & LF, "f.hocon", document, faults);
--     document.entry(0).key.all                  -- "a"
--     document.entry(0).node.value.all           -- "1"
--     for i in faults'range loop print(faults(i).text.all); end loop;
--     free(document); free(faults);
--
-- 'parse' READS A TEXT OR A STREAM (README H-67): a string, every character
-- one byte of a text file, or a file of character:
--
--     file stream : HwuconStream open read_mode is "rig.conf";
--     parse(stream, "rig.conf", document, faults);
--
-- THE SUBSET, word for word Python's: nested objects, lists, numbers in every
-- radix (with '_' as a visual helper, and roman '0rIV'), true and false,
-- null, '#' and '//' comments, ':' before a value (or a brace directly after
-- a key; '=' is refused), a dot in a bare key a path.
-- VARIANTS AND SYMBOL TABLES (README of 'hwut/hwucon/', sections 5 and 16):
--     symbol_table(table);  add_str(table, "test", "test-a.py");
--     parse(text, "f.hocon", "OS.WINDOWS,TRANSPORT.TCP", (0 => table),
--           document, faults, triggered, givens);
--
-- A STRING VALUE IS WRITTEN IN DOUBLE QUOTES; a text of several lines in
-- triple quotes. 'include', '${...}' and '+=' are refused by name. The parser
-- accumulates faults and recovers at the next line; it never fails.
--
-- A SCALAR'S VALUE is kept as Python prints it -- 'value_repr' (repr) and
-- 'type_name' ('str', 'int', 'float', 'bool', 'NoneType') -- and as a text,
-- 'value': a str as it stands, a number in its repr, 'True'/'False', 'None'.
-- VHDL's 32-bit integer holds no 0xDEAD_BEEF; the text holds every one.
-- A string of Python's str(fault) stands in 'text' -- a function cannot take
-- a record holding an access value, so it is made when the fault is.
-- _____________________________________________________________________________
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;
use work.hwut_vhpi.all;

package hwucon is
    type HwuconPosition is record
        line   : integer;
        column : integer;
    end record;
    function to_string(position : HwuconPosition) return string;

    type HwuconNodeKind is (HWUCON_SCALAR, HWUCON_LIST, HWUCON_OBJECT);

    type HwuconNode;
    type HwuconNodeAccess is access HwuconNode;
    type HwuconNodeVector is array (natural range <>) of HwuconNodeAccess;
    type HwuconNodeVectorAccess is access HwuconNodeVector;

    type HwuconEntry is record
        key          : line;
        key_position : HwuconPosition;
        node         : HwuconNodeAccess;
    end record;
    type HwuconEntryVector is array (natural range <>) of HwuconEntry;
    type HwuconEntryVectorAccess is access HwuconEntryVector;

    type HwuconNode is record
        kind       : HwuconNodeKind;
        position   : HwuconPosition;
        type_name  : line;                      -- Python's type of the value
        value_repr : line;                      -- a scalar's repr; "" else
        value      : line;                      -- a scalar's text;  "" else
        item       : HwuconNodeVectorAccess;    -- a list's items
        entry      : HwuconEntryVectorAccess;   -- an object's entries, in order
    end record;

    -- HWUCON_READING: what the text was to be read for cannot be; such a
    -- fault stands at no place (line 0): 'file: READING: message'.
    type HwuconFaultKind is (HWUCON_SYNTAX, HWUCON_REFUSED, HWUCON_READING);
    type HwuconFault is record
        kind     : HwuconFaultKind;
        file_name : line;
        position : HwuconPosition;
        message  : line;
        text     : line;                        -- 'file:line:column: KIND: message'
    end record;
    type HwuconFaultVector is array (natural range <>) of HwuconFault;
    type HwuconFaultVectorAccess is access HwuconFaultVector;

    -- 'parse' READS A TEXT OR A STREAM (README H-67). EVERY CHARACTER IS ONE
    -- BYTE of a text file: UTF-8, with or without its mark, or UTF-16 behind
    -- its mark; a line ends by LF, CR LF or CR. 'fault_max' IS THE ROOM FOR
    -- FAULTS: 0, every fault is collected; N, the reading stops at the N-th.
    -- THE DOCUMENT IS EMPTY where the reading did not reach the text's end:
    -- the bytes are no text, the reading cannot be (one fault of the kind
    -- HWUCON_READING, at no place), or the room for faults is full.
    type HwuconStream is file of character;
    procedure parse(text : string; file_name : string;
                    variable document : out HwuconNodeAccess;
                    variable faults   : out HwuconFaultVectorAccess;
                    fault_max : natural := 0);
    procedure parse(file stream : HwuconStream; file_name : string;
                    variable document : out HwuconNodeAccess;
                    variable faults   : out HwuconFaultVectorAccess;
                    fault_max : natural := 0);
    -- A SYMBOL TABLE: keys a parse may name as keys stated before its text
    -- (README H-75) -- the givens of another text, or plain values. A handle;
    -- 'NO_TABLE', none. 'free_table' gives it back.
    subtype HwuconTable is integer;
    constant NO_TABLE : HwuconTable := 0;
    type HwuconTableVector is array (natural range <>) of HwuconTable;
    constant NO_TABLES : HwuconTableVector(1 to 0) := (others => NO_TABLE);

    -- THE SAME 'parse', READ FOR SOMETHING: the variants 'variant_set' names
    -- -- without '@', ',' between them, at most one per namespace -- with the
    -- symbol tables 'given' handed in, the first looked at first.
    procedure parse(text : string; file_name : string; variant_set : string; given : HwuconTableVector;
                    variable document  : out HwuconNodeAccess;
                    variable faults    : out HwuconFaultVectorAccess;
                    variable triggered : inout line;
                    variable givens    : out HwuconTable;
                    fault_max : natural := 0);
    procedure parse(file stream : HwuconStream; file_name : string; variant_set : string; given : HwuconTableVector;
                    variable document  : out HwuconNodeAccess;
                    variable faults    : out HwuconFaultVectorAccess;
                    variable triggered : inout line;
                    variable givens    : out HwuconTable;
                    fault_max : natural := 0);
    procedure symbol_table(variable table : out HwuconTable);
    procedure add_str  (table : HwuconTable; key : string; value : string);
    procedure add_int  (table : HwuconTable; key : string; value_text : string);
    procedure add_float(table : HwuconTable; key : string; value : real);
    procedure add_bool (table : HwuconTable; key : string; value : boolean);
    procedure tree_of(table : HwuconTable; variable node : out HwuconNodeAccess);
    impure function variants_of(table : HwuconTable) return string;
    procedure free_table(variable table : inout HwuconTable);
    procedure get(variable node : inout HwuconNodeAccess; key : string; variable found : out HwuconNodeAccess);
    procedure free(variable node : inout HwuconNodeAccess);
    procedure free(variable faults : inout HwuconFaultVectorAccess);
    impure function cleandoc(text : string) return string;

    -- THE UNSIGNED READING of an integer (intend/61 o-6): its 64-bit pattern
    -- from the integer's text ('value' of a node whose 'type_name' is
    -- "int"); -1 reads 2^64-1. 'to_decimal' writes such a vector in decimal.
    function as_unsigned64(value_text : string) return unsigned;
    function to_decimal(value : unsigned) return string;
end package;

package body hwucon is
    impure function hwut_vhpi_hwucon_parse(text : string; file_name : string) return integer;
    attribute foreign of hwut_vhpi_hwucon_parse : function is "VHPIDIRECT libhwut_vhdl.so hwut_vhpi_hwucon_parse";
    impure function hwut_vhpi_hwucon_parse(text : string; file_name : string) return integer is
    begin assert false severity failure; return 0; end function;

    procedure hwut_vhpi_hwucon_fault_max(n : integer);
    attribute foreign of hwut_vhpi_hwucon_fault_max : procedure is "VHPIDIRECT libhwut_vhdl.so hwut_vhpi_hwucon_fault_max";
    procedure hwut_vhpi_hwucon_fault_max(n : integer) is begin assert false severity failure; end procedure;

    impure function hwut_vhpi_hwucon_root(h : integer) return integer;
    attribute foreign of hwut_vhpi_hwucon_root : function is "VHPIDIRECT libhwut_vhdl.so hwut_vhpi_hwucon_root";
    impure function hwut_vhpi_hwucon_root(h : integer) return integer is
    begin assert false severity failure; return 0; end function;

    procedure hwut_vhpi_hwucon_free(h : integer);
    attribute foreign of hwut_vhpi_hwucon_free : procedure is "VHPIDIRECT libhwut_vhdl.so hwut_vhpi_hwucon_free";
    procedure hwut_vhpi_hwucon_free(h : integer) is begin assert false severity failure; end procedure;

    impure function hwut_vhpi_hwucon_fault_n(h : integer) return integer;
    attribute foreign of hwut_vhpi_hwucon_fault_n : function is "VHPIDIRECT libhwut_vhdl.so hwut_vhpi_hwucon_fault_n";
    impure function hwut_vhpi_hwucon_fault_n(h : integer) return integer is
    begin assert false severity failure; return 0; end function;

    procedure hwut_vhpi_hwucon_fault(h : integer; i : integer);
    attribute foreign of hwut_vhpi_hwucon_fault : procedure is "VHPIDIRECT libhwut_vhdl.so hwut_vhpi_hwucon_fault";
    procedure hwut_vhpi_hwucon_fault(h : integer; i : integer) is begin assert false severity failure; end procedure;

    procedure hwut_vhpi_hwucon_node(h : integer);
    attribute foreign of hwut_vhpi_hwucon_node : procedure is "VHPIDIRECT libhwut_vhdl.so hwut_vhpi_hwucon_node";
    procedure hwut_vhpi_hwucon_node(h : integer) is begin assert false severity failure; end procedure;

    impure function hwut_vhpi_hwucon_item(h : integer; i : integer) return integer;
    attribute foreign of hwut_vhpi_hwucon_item : function is "VHPIDIRECT libhwut_vhdl.so hwut_vhpi_hwucon_item";
    impure function hwut_vhpi_hwucon_item(h : integer; i : integer) return integer is
    begin assert false severity failure; return 0; end function;

    impure function hwut_vhpi_hwucon_entry(h : integer; i : integer) return integer;
    attribute foreign of hwut_vhpi_hwucon_entry : function is "VHPIDIRECT libhwut_vhdl.so hwut_vhpi_hwucon_entry";
    impure function hwut_vhpi_hwucon_entry(h : integer; i : integer) return integer is
    begin assert false severity failure; return 0; end function;

    procedure hwut_vhpi_hwucon_cleandoc(text : string);
    attribute foreign of hwut_vhpi_hwucon_cleandoc : procedure is "VHPIDIRECT libhwut_vhdl.so hwut_vhpi_hwucon_cleandoc";
    procedure hwut_vhpi_hwucon_cleandoc(text : string) is begin assert false severity failure; end procedure;

    procedure hwut_vhpi_hwucon_read_for(names : string);
    attribute foreign of hwut_vhpi_hwucon_read_for : procedure is "VHPIDIRECT libhwut_vhdl.so hwut_vhpi_hwucon_read_for";
    procedure hwut_vhpi_hwucon_read_for(names : string) is begin assert false severity failure; end procedure;

    procedure hwut_vhpi_hwucon_hand_in(h : integer);
    attribute foreign of hwut_vhpi_hwucon_hand_in : procedure is "VHPIDIRECT libhwut_vhdl.so hwut_vhpi_hwucon_hand_in";
    procedure hwut_vhpi_hwucon_hand_in(h : integer) is begin assert false severity failure; end procedure;

    procedure hwut_vhpi_hwucon_triggered(h : integer);
    attribute foreign of hwut_vhpi_hwucon_triggered : procedure is "VHPIDIRECT libhwut_vhdl.so hwut_vhpi_hwucon_triggered";
    procedure hwut_vhpi_hwucon_triggered(h : integer) is begin assert false severity failure; end procedure;

    impure function hwut_vhpi_hwucon_givens(h : integer) return integer;
    attribute foreign of hwut_vhpi_hwucon_givens : function is "VHPIDIRECT libhwut_vhdl.so hwut_vhpi_hwucon_givens";
    impure function hwut_vhpi_hwucon_givens(h : integer) return integer is
    begin assert false severity failure; return 0; end function;

    impure function hwut_vhpi_hwucon_table_new return integer;
    attribute foreign of hwut_vhpi_hwucon_table_new : function is "VHPIDIRECT libhwut_vhdl.so hwut_vhpi_hwucon_table_new";
    impure function hwut_vhpi_hwucon_table_new return integer is
    begin assert false severity failure; return 0; end function;

    procedure hwut_vhpi_hwucon_table_add(h : integer; key : string; kind : string; value : string);
    attribute foreign of hwut_vhpi_hwucon_table_add : procedure is "VHPIDIRECT libhwut_vhdl.so hwut_vhpi_hwucon_table_add";
    procedure hwut_vhpi_hwucon_table_add(h : integer; key : string; kind : string; value : string) is begin assert false severity failure; end procedure;

    procedure hwut_vhpi_hwucon_table_variants(h : integer);
    attribute foreign of hwut_vhpi_hwucon_table_variants : procedure is "VHPIDIRECT libhwut_vhdl.so hwut_vhpi_hwucon_table_variants";
    procedure hwut_vhpi_hwucon_table_variants(h : integer) is begin assert false severity failure; end procedure;

    impure function hwut_vhpi_hwucon_table_root(h : integer) return integer;
    attribute foreign of hwut_vhpi_hwucon_table_root : function is "VHPIDIRECT libhwut_vhdl.so hwut_vhpi_hwucon_table_root";
    impure function hwut_vhpi_hwucon_table_root(h : integer) return integer is
    begin assert false severity failure; return 0; end function;

    procedure hwut_vhpi_hwucon_nodes_free;
    attribute foreign of hwut_vhpi_hwucon_nodes_free : procedure is "VHPIDIRECT libhwut_vhdl.so hwut_vhpi_hwucon_nodes_free";
    procedure hwut_vhpi_hwucon_nodes_free is begin assert false severity failure; end procedure;

    procedure hwut_vhpi_hwucon_table_free(h : integer);
    attribute foreign of hwut_vhpi_hwucon_table_free : procedure is "VHPIDIRECT libhwut_vhdl.so hwut_vhpi_hwucon_table_free";
    procedure hwut_vhpi_hwucon_table_free(h : integer) is begin assert false severity failure; end procedure;

    function to_string(position : HwuconPosition) return string is
        -- RETURN: string, 'line:column' -- Python's str(Position).
    begin return integer'image(position.line) & ":" & integer'image(position.column); end function;

    function after_item(list : string; n : natural) return string is
        -- RETURN: string, what stands after the n-th LF of 'list' -- its
        --         last field, which may hold LFs of its own.
        variable k : natural := 0;
    begin
        for i in list'range loop
            if list(i) = LF then
                k := k + 1;
                if k = n then return list(i + 1 to list'right); end if;
            end if;
        end loop;
        return "";
    end function;

    -- A LIST IN ONE STRING, every item ended by LF: what the glue hands back.
    -- The package takes hwut's glue ('hwut_vhpi') and nothing else of it.
    function normal(text : string) return string is
        -- RETURN: string, 'text' indexed from 1.
        constant result : string(1 to text'length) := text;
    begin return result; end function;

    function item(list : string; i : natural) return string is
        -- RETURN: string, item 'i' (from 0) of 'list', without its LF,
        --         indexed from 1; "" where 'list' has no such item.
        variable k       : natural  := 0;
        variable begin_i : positive := list'left;
    begin
        for j in list'range loop
            if list(j) = LF then
                if k = i then return normal(list(begin_i to j - 1)); end if;
                k := k + 1; begin_i := j + 1;
            end if;
        end loop;
        return "";
    end function;

    procedure node_of(h : integer; variable node : out HwuconNodeAccess) is
        -- RETURN: nothing; 'node' is a new VHDL tree of the C node 'h' and
        --         everything below it.
        variable n       : HwuconNodeAccess;
        variable text    : line;
        variable count   : natural;
        variable child_h : integer;
    begin
        hwut_vhpi_hwucon_node(h);
        text := new string'(result & LF);
        n    := new HwuconNode;
        if    item(text.all, 0) = "object" then n.kind := HWUCON_OBJECT;
        elsif item(text.all, 0) = "list"   then n.kind := HWUCON_LIST;
        else                                     n.kind := HWUCON_SCALAR;
        end if;
        n.position   := (integer'value(item(text.all, 1)), integer'value(item(text.all, 2)));
        count        := integer'value(item(text.all, 3));
        n.type_name  := new string'(item(text.all, 4));
        n.value_repr := new string'(item(text.all, 5));
        n.value      := new string'(after_item(text(text'left to text'right - 1), 6));
        if n.kind = HWUCON_LIST then
            n.item := new HwuconNodeVector(0 to count - 1);
            for i in 0 to count - 1 loop
                node_of(hwut_vhpi_hwucon_item(h, i), n.item(i));
            end loop;
        elsif n.kind = HWUCON_OBJECT then
            n.entry := new HwuconEntryVector(0 to count - 1);
            for i in 0 to count - 1 loop
                child_h := hwut_vhpi_hwucon_entry(h, i);
                deallocate(text);
                text := new string'(result & LF);
                n.entry(i).key_position := (integer'value(item(text.all, 0)), integer'value(item(text.all, 1)));
                n.entry(i).key          := new string'(after_item(text(text'left to text'right - 1), 2));
                node_of(child_h, n.entry(i).node);
            end loop;
        end if;
        deallocate(text);
        node := n;
    end procedure;

    procedure parse_text(text : string; file_name : string;
                         variable h        : out integer;
                         variable document : out HwuconNodeAccess;
                         variable faults   : out HwuconFaultVectorAccess) is
        -- RETURN: nothing; as 'parse', for what 'hwut_vhpi_hwucon_read_for',
        --         '_hand_in' and '_fault_max' named. 'h' is the document's
        --         handle, still open.
        variable c    : integer;
        variable f    : HwuconFaultVectorAccess;
        variable said : line;
    begin
        c := hwut_vhpi_hwucon_parse(text, file_name);
        h := c;
        node_of(hwut_vhpi_hwucon_root(c), document);
        f := new HwuconFaultVector(0 to hwut_vhpi_hwucon_fault_n(c) - 1);
        for i in f'range loop
            hwut_vhpi_hwucon_fault(c, i);
            said := new string'(result & LF);
            f(i).text := new string'(item(said.all, 0));
            if    item(said.all, 1) = "syntax"  then f(i).kind := HWUCON_SYNTAX;
            elsif item(said.all, 1) = "refused" then f(i).kind := HWUCON_REFUSED;
            else                                     f(i).kind := HWUCON_READING;
            end if;
            f(i).position := (integer'value(item(said.all, 2)), integer'value(item(said.all, 3)));
            f(i).message  := new string'(after_item(said(said'left to said'right - 1), 4));
            f(i).file_name := new string'(file_name);
            deallocate(said);
        end loop;
        faults := f;
    end procedure;

    procedure read_whole(file stream : HwuconStream; variable text : inout line) is
        -- RETURN: nothing; 'text' is what 'stream' holds from where it stands
        --         to its end, a character each byte.
        variable held : line := new string(1 to 4096);
        variable grown   : line;
        variable n       : natural := 0;
        variable c       : character;
    begin
        while not endfile(stream) loop
            read(stream, c);
            if n = held'length then
                grown := new string(1 to 2 * n);
                grown(1 to n) := held.all;
                deallocate(held);
                held := grown;
            end if;
            n := n + 1;
            held(n) := c;
        end loop;
        deallocate(text);
        text := new string'(held(1 to n));
        deallocate(held);
    end procedure;

    procedure parse(text : string; file_name : string;
                    variable document : out HwuconNodeAccess;
                    variable faults   : out HwuconFaultVectorAccess;
                    fault_max : natural := 0) is
        -- RETURN: nothing; 'document' is the annotated tree of 'text' -- its
        --         root object -- and 'faults' every fault found, in order,
        --         'file_name' naming the file in them; the parse never fails.
        variable h : integer;
    begin
        hwut_vhpi_hwucon_read_for("");
        hwut_vhpi_hwucon_fault_max(fault_max);
        parse_text(text, file_name, h, document, faults);
        hwut_vhpi_hwucon_free(h);
    end procedure;

    procedure parse(text : string; file_name : string; variant_set : string; given : HwuconTableVector;
                    variable document  : out HwuconNodeAccess;
                    variable faults    : out HwuconFaultVectorAccess;
                    variable triggered : inout line;
                    variable givens    : out HwuconTable;
                    fault_max : natural := 0) is
        -- RETURN: nothing; 'document' and 'faults' as 'parse' gives them, read
        --         for the variants 'variant_set' names with the symbol tables
        --         'given' handed in. 'triggered' is the variants whose section
        --         applied, written as 'variant_set' is; 'givens' the text's
        --         own symbol table, or NO_TABLE. A READING THAT CANNOT BE is
        --         one fault of the kind HWUCON_READING, and the document is
        --         empty.
        variable h : integer;
    begin
        hwut_vhpi_hwucon_read_for(variant_set);
        for i in given'range loop hwut_vhpi_hwucon_hand_in(given(i)); end loop;
        hwut_vhpi_hwucon_fault_max(fault_max);
        parse_text(text, file_name, h, document, faults);
        deallocate(triggered);
        hwut_vhpi_hwucon_triggered(h);
        triggered := new string'(result);
        givens    := hwut_vhpi_hwucon_givens(h);
        hwut_vhpi_hwucon_free(h);
    end procedure;

    procedure parse(file stream : HwuconStream; file_name : string;
                    variable document : out HwuconNodeAccess;
                    variable faults   : out HwuconFaultVectorAccess;
                    fault_max : natural := 0) is
        -- RETURN: nothing; as 'parse' of a text: of what 'stream' holds from
        --         where it stands to its end. It stays open.
        variable text : line;
    begin
        read_whole(stream, text);
        parse(text.all, file_name, document, faults, fault_max);
        deallocate(text);
    end procedure;

    procedure parse(file stream : HwuconStream; file_name : string; variant_set : string; given : HwuconTableVector;
                    variable document  : out HwuconNodeAccess;
                    variable faults    : out HwuconFaultVectorAccess;
                    variable triggered : inout line;
                    variable givens    : out HwuconTable;
                    fault_max : natural := 0) is
        -- RETURN: nothing; as 'parse' of a text, read for something: of what
        --         'stream' holds from where it stands to its end.
        variable text : line;
    begin
        read_whole(stream, text);
        parse(text.all, file_name, variant_set, given, document, faults, triggered, givens, fault_max);
        deallocate(text);
    end procedure;

    procedure symbol_table(variable table : out HwuconTable) is
        -- RETURN: nothing; 'table' is a symbol table of plain values, empty.
    begin table := hwut_vhpi_hwucon_table_new; end procedure;

    procedure add_str(table : HwuconTable; key : string; value : string) is
        -- RETURN: nothing; 'key' names the string 'value'.
    begin hwut_vhpi_hwucon_table_add(table, key, "str", value); end procedure;

    procedure add_int(table : HwuconTable; key : string; value_text : string) is
        -- RETURN: nothing; 'key' names the integer 'value_text' writes in
        --         decimal: 64 bits, which VHDL's integer does not hold.
    begin hwut_vhpi_hwucon_table_add(table, key, "int", value_text); end procedure;

    procedure add_float(table : HwuconTable; key : string; value : real) is
        -- RETURN: nothing; 'key' names the float 'value'.
    begin hwut_vhpi_hwucon_table_add(table, key, "float", real'image(value)); end procedure;

    procedure add_bool(table : HwuconTable; key : string; value : boolean) is
        -- RETURN: nothing; 'key' names the boolean 'value'.
    begin hwut_vhpi_hwucon_table_add(table, key, "bool", boolean'image(value)); end procedure;

    procedure tree_of(table : HwuconTable; variable node : out HwuconNodeAccess) is
        -- RETURN: nothing; 'node' is a new VHDL tree of the table's keys and
        --         values, an object.
    begin
        node_of(hwut_vhpi_hwucon_table_root(table), node);
        hwut_vhpi_hwucon_nodes_free;
    end procedure;

    impure function variants_of(table : HwuconTable) return string is
        -- RETURN: string, the variants the table declares, ',' between them:
        --         "OS,OS.WINDOWS".
    begin hwut_vhpi_hwucon_table_variants(table); return result; end function;

    procedure free_table(variable table : inout HwuconTable) is
        -- RETURN: nothing; the table is given back; 'table' is NO_TABLE.
    begin
        if table /= NO_TABLE then hwut_vhpi_hwucon_table_free(table); end if;
        table := NO_TABLE;
    end procedure;

    procedure get(variable node : inout HwuconNodeAccess; key : string; variable found : out HwuconNodeAccess) is
        -- RETURN: nothing; 'found' is the node the object 'node' binds 'key'
        --         to -- the last entry so keyed; null where none is.
    begin
        found := null;
        if node = null or node.kind /= HWUCON_OBJECT then return; end if;
        for i in node.entry'range loop
            if node.entry(i).key.all = key then found := node.entry(i).node; end if;
        end loop;
    end procedure;

    procedure free(variable node : inout HwuconNodeAccess) is
        -- RETURN: nothing; 'node' and everything below it are given back;
        --         'node' is null.
    begin
        if node = null then return; end if;
        if node.item /= null then
            for i in node.item'range loop free(node.item(i)); end loop;
            deallocate(node.item);
        end if;
        if node.entry /= null then
            for i in node.entry'range loop
                deallocate(node.entry(i).key);
                free(node.entry(i).node);
            end loop;
            deallocate(node.entry);
        end if;
        deallocate(node.type_name); deallocate(node.value_repr); deallocate(node.value);
        deallocate(node);
    end procedure;

    procedure free(variable faults : inout HwuconFaultVectorAccess) is
        -- RETURN: nothing; every fault is given back; 'faults' is null.
    begin
        if faults = null then return; end if;
        for i in faults'range loop
            deallocate(faults(i).file_name); deallocate(faults(i).message); deallocate(faults(i).text);
        end loop;
        deallocate(faults);
    end procedure;

    function as_unsigned64(value_text : string) return unsigned is
        -- RETURN: the 64-bit two's complement pattern of the decimal
        --         integer 'value_text', read unsigned.
        variable result   : unsigned(63 downto 0) := (others => '0');
        variable negative : boolean := false;
    begin
        for i in value_text'range loop
            if value_text(i) = '-' then
                negative := true;
            elsif value_text(i) /= '+' then
                result := resize(result * 10, 64)
                          + to_unsigned(character'pos(value_text(i)) - character'pos(character'('0')), 64);
            end if;
        end loop;
        if negative then result := (not result) + 1; end if;
        return result;
    end function;

    function to_decimal(value : unsigned) return string is
        -- RETURN: 'value' in decimal digits, no sign.
        variable rest   : unsigned(value'length - 1 downto 0) := value;
        variable digits : string(1 to 24);
        variable k      : natural := digits'right + 1;
    begin
        loop
            k := k - 1;
            digits(k) := character'val(character'pos(character'('0')) + to_integer(rest mod 10));
            rest := rest / 10;
            exit when rest = 0;
        end loop;
        return digits(k to digits'right);
    end function;

    impure function cleandoc(text : string) return string is
        -- RETURN: string, 'text' laid out as Python's 'inspect.cleandoc' lays
        --         it out -- the common indentation and the blank lines at
        --         both ends removed; what a triple-quoted value holds.
    begin hwut_vhpi_hwucon_cleandoc(text); return result; end function;
end package body;
