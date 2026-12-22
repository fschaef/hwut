// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// PURPOSE: PARSE HWUCON, THE SPECIFICATION LANGUAGE, INTO THE
//          ANNOTATED TREE -- the port of 'python/hwucon.py'
//          (README-hwucon.txt): every key, every value and every block
//          carries its file-relative position.
//
//     import hwucon::*;
//     SourceLine line_list[$] = {};
//     Fault      fault_list[$] = {};
//     ObjectNode document;
//     line_list.push_back(SourceLine::make("a: 1", 1, 0));
//     document = parse(line_list, "f.hocon", fault_list);
//     ... ScalarNode'(document.get("a")).i ...
//
// VARIANTS AND SYMBOL TABLES (README of 'hwut/hwucon/', sections 5 and 16):
//
//     Reading reading = new();
//     reading.variant_set = '{"OS.WINDOWS", "TRANSPORT.TCP"};
//     reading.given.push_back(table);                       // a SymbolTable
//     document = parse_for(line_list, "f.hocon", reading, fault_list);
//     ... null: reading.error; reading.triggered; reading.givens ...
//
// THE PARSER IS THE C PORT'S ('../c/hwucon.c', through DPI-C:
// 'hwucon_dpi.c'): the subset, the recovery and the fault messages are
// Python's, character for character. 'parse' copies the C tree into the
// classes below, so the tree is SystemVerilog's own -- objects, queues,
// typed values -- and the C tree is freed at once.
//
// THE TREE:
//     Node         'position'; 'kind' SCALAR, LIST or OBJECT
//     ScalarNode   'value_kind' (NULL, BOOL, INT, FLOAT, STR), the value in
//                  'b', 'i', 'f' or 's'; 'value_repr()' is Python's '%r',
//                  'type_name()' Python's 'type(value).__name__'
//     ListNode     'item_list'
//     ObjectNode   'entry_list' of Entry ('key', 'key_position', 'node')
// The parser never fails: it accumulates faults (SYNTAX, REFUSED) and goes
// on at the next line.
// _____________________________________________________________________________
package hwucon;

    import hwut_pytext::*;

    typedef enum { SCALAR, LIST, OBJECT } node_kind_t;
    typedef enum { NULL_, BOOL, INT, FLOAT, STR, NOT_A_TOKEN } value_kind_t;

    import "DPI-C" function void    hwut_sv_hwucon_lines_clear();
    import "DPI-C" function void    hwut_sv_hwucon_lines_add(string text, int line, int column_offset);
    import "DPI-C" function chandle hwut_sv_hwucon_parse(string file, int bound_us);
    import "DPI-C" function void    hwut_sv_hwucon_parse_free(chandle parse);
    import "DPI-C" function chandle hwut_sv_hwucon_document(chandle parse);
    import "DPI-C" function int     hwut_sv_hwucon_fault_n(chandle parse);
    import "DPI-C" function string  hwut_sv_hwucon_fault_field(chandle parse, int i, output int kind,
                                                              output int line, output int column);
    import "DPI-C" function int     hwut_sv_hwucon_node(chandle node, output int line, output int column,
                                                       output int value_kind);
    import "DPI-C" function int     hwut_sv_hwucon_bool(chandle node);
    import "DPI-C" function longint hwut_sv_hwucon_int(chandle node);
    import "DPI-C" function real    hwut_sv_hwucon_float(chandle node);
    import "DPI-C" function string  hwut_sv_hwucon_str(chandle node);
    import "DPI-C" function int     hwut_sv_hwucon_item_n(chandle node);
    import "DPI-C" function chandle hwut_sv_hwucon_item(chandle node, int i);
    import "DPI-C" function int     hwut_sv_hwucon_entry_n(chandle node);
    import "DPI-C" function string  hwut_sv_hwucon_entry(chandle node, int i, output int line,
                                                        output int column, output chandle value);

    import "DPI-C" function void    hwut_sv_hwucon_reading_clear();
    import "DPI-C" function void    hwut_sv_hwucon_variant_add(string name);
    import "DPI-C" function void    hwut_sv_hwucon_given_add(chandle table_);
    import "DPI-C" function string  hwut_sv_hwucon_error(chandle parse);
    import "DPI-C" function string  hwut_sv_hwucon_triggered(chandle parse);
    import "DPI-C" function string  hwut_sv_hwucon_seen(chandle parse);
    import "DPI-C" function chandle hwut_sv_hwucon_givens(chandle parse);
    import "DPI-C" function chandle hwut_sv_hwucon_table_new();
    import "DPI-C" function void    hwut_sv_hwucon_table_free(chandle table_);
    import "DPI-C" function void    hwut_sv_hwucon_table_str(chandle table_, string key, string value);
    import "DPI-C" function void    hwut_sv_hwucon_table_int(chandle table_, string key, longint value);
    import "DPI-C" function void    hwut_sv_hwucon_table_float(chandle table_, string key, real value);
    import "DPI-C" function void    hwut_sv_hwucon_table_bool(chandle table_, string key, int value);
    import "DPI-C" function string  hwut_sv_hwucon_table_variants(chandle table_);

    typedef string string_list_t[$];

    function automatic string_list_t split_names(string joined);
        // RETURN: the names of 'joined', which stand between ','; none for
        //         the empty text.
        string_list_t result = {};
        int           begin_ = 0;
        if (joined.len() == 0) return result;
        for (int i = 0; i <= joined.len(); i++) begin
            if (i < joined.len() && joined[i] != ",") continue;
            result.push_back(joined.substr(begin_, i - 1));
            begin_ = i + 1;
        end
        return result;
    endfunction

    class Position;
        int line;
        int column;

        function new(int line = 0, int column = 0);
            // RETURN: the place 'line':'column' of a file.
            this.line   = line;
            this.column = column;
        endfunction

        function string to_string();
            // RETURN: 'line:column'.
            return $sformatf("%0d:%0d", line, column);
        endfunction
    endclass

    class SourceLine;
        // One line handed to the parser: its text without the newline, its
        // number, and what was removed before the text (an unwrapped header).
        string text;
        int    line;
        int    column_offset;

        static function SourceLine make(string text, int line, int column_offset = 0);
            // RETURN: the source line 'text', number 'line'.
            SourceLine self = new();
            self.text          = text;
            self.line          = line;
            self.column_offset = column_offset;
            return self;
        endfunction
    endclass

    class Fault;
        string   kind;              // 'SYNTAX' or 'REFUSED'
        string   file;
        Position position;
        string   message;

        function string to_string();
            // RETURN: 'file:line:column: KIND: message'.
            return $sformatf("%s:%0d:%0d: %s: %s", file, position.line, position.column, kind, message);
        endfunction
    endclass

    typedef class Entry;

    class Node;
        node_kind_t kind;
        Position    position;
    endclass

    class ScalarNode extends Node;
        value_kind_t value_kind;
        bit          b;
        longint      i;
        real         f;
        string       s;

        function string value_repr();
            // RETURN: the value as Python's '%r' prints it: 'None', 'True',
            //         '42', '-3.14', "'text'".
            case (value_kind)
                NULL_:   return "None";
                BOOL:    return bool_repr(b);
                INT:     return $sformatf("%0d", i);
                FLOAT:   return float_repr(f);
                STR:     return str_repr(s);
                default: return "<object object>";
            endcase
        endfunction

        function longint unsigned as_unsigned64();
            // RETURN: the unsigned reading of the integer -- its 64-bit
            //         pattern, -1 reads 18446744073709551615 (intend/61
            //         o-6); 0 where the scalar is no integer: ask
            //         'value_kind' first.
            longint unsigned pattern = i;                 // the same 64 bits
            return value_kind == INT ? pattern : 0;
        endfunction

        function string type_name();
            // RETURN: the name Python's 'type(value).__name__' gives the
            //         value: 'NoneType', 'bool', 'int', 'float', 'str'.
            case (value_kind)
                NULL_:   return "NoneType";
                BOOL:    return "bool";
                INT:     return "int";
                FLOAT:   return "float";
                STR:     return "str";
                default: return "object";
            endcase
        endfunction
    endclass

    class ListNode extends Node;
        Node item_list[$];
    endclass

    class ObjectNode extends Node;
        Entry entry_list[$];

        function Node get(string key);
            // RETURN: the node of the first entry 'key'; null where none.
            foreach (entry_list[i]) if (entry_list[i].key == key) return entry_list[i].node;
            return null;
        endfunction
    endclass

    class Entry;
        string   key;
        Position key_position;
        Node     node;
    endclass

    class Copier;
        // Copies a C tree into the classes above (a class: Verilator 5.020
        // recurses in methods, not in package functions).
        static function Node copied(chandle handle);
            // RETURN: the SystemVerilog tree of the C node 'handle'.
            int line, column, value_kind;
            int kind = hwut_sv_hwucon_node(handle, line, column, value_kind);
            Position position = new(line, column);
            if (kind == 0) begin
                ScalarNode node = new();
                node.kind       = SCALAR;
                node.position   = position;
                node.value_kind = value_kind_t'(value_kind);
                case (node.value_kind)
                    BOOL:  node.b = hwut_sv_hwucon_bool(handle);
                    INT:   node.i = hwut_sv_hwucon_int(handle);
                    FLOAT: node.f = hwut_sv_hwucon_float(handle);
                    STR:   node.s = hwut_sv_hwucon_str(handle);
                    default: ;
                endcase
                return node;
            end
            if (kind == 1) begin
                ListNode node = new();
                node.kind      = LIST;
                node.position  = position;
                node.item_list = {};
                for (int i = 0; i < hwut_sv_hwucon_item_n(handle); i++) node.item_list.push_back(copied(hwut_sv_hwucon_item(handle, i)));
                return node;
            end
            begin
                ObjectNode node = new();
                node.kind       = OBJECT;
                node.position   = position;
                node.entry_list = {};
                for (int i = 0; i < hwut_sv_hwucon_entry_n(handle); i++) begin
                    Entry   entry = new();
                    chandle value;
                    entry.key          = hwut_sv_hwucon_entry(handle, i, line, column, value);
                    entry.key_position = new(line, column);
                    entry.node         = copied(value);
                    node.entry_list.push_back(entry);
                end
                return node;
            end
        endfunction
    endclass

    class SymbolTable;
        // Keys a parse may name as keys stated before its text (README H-75):
        // the givens of another text ('Reading.givens'), or plain values. The
        // C tree behind it is given back by 'free'.
        chandle handle;

        function new(chandle handle = null);
            // RETURN: the table 'handle'; an empty one of plain values, null.
            this.handle = handle == null ? hwut_sv_hwucon_table_new() : handle;
        endfunction

        function void add_str(string key, string value);
            // RETURN: nothing; 'key' names the string 'value'.
            hwut_sv_hwucon_table_str(handle, key, value);
        endfunction

        function void add_int(string key, longint value);
            // RETURN: nothing; 'key' names the integer 'value'.
            hwut_sv_hwucon_table_int(handle, key, value);
        endfunction

        function void add_float(string key, real value);
            // RETURN: nothing; 'key' names the float 'value'.
            hwut_sv_hwucon_table_float(handle, key, value);
        endfunction

        function void add_bool(string key, bit value);
            // RETURN: nothing; 'key' names the boolean 'value'.
            hwut_sv_hwucon_table_bool(handle, key, int'(value));
        endfunction

        function ObjectNode tree();
            // RETURN: the table's keys and values, as an object.
            ObjectNode result;
            $cast(result, Copier::copied(handle));
            return result;
        endfunction

        function string_list_t variants();
            // RETURN: the variants the table declares: "OS", "OS.WINDOWS".
            return split_names(hwut_sv_hwucon_table_variants(handle));
        endfunction

        function void free();
            // RETURN: nothing; the table is gone.
            hwut_sv_hwucon_table_free(handle);
            handle = null;
        endfunction
    endclass

    class Reading;
        // WHAT A TEXT IS READ FOR: the variants, without '@', at most one per
        // namespace; the symbol tables handed in, the first looked at first.
        string_list_t variant_set;
        SymbolTable   given[$];
        // What the parse says of it: the variants whose section applied, those
        // the text holds a section for, the text's own symbol table (null:
        // none), and why the reading was refused ("": it was not).
        string_list_t triggered;
        string_list_t seen;
        SymbolTable   givens;
        string        error;
    endclass

    function automatic ObjectNode parse_whole(SourceLine line_list[$], string file, Reading reading,
                                              ref Fault fault_list[$], input int bound_us, output bit hang_f);
        // RETURN: the document, the outermost object, of 'line_list', read
        //         for 'reading' (null: for nothing); 'fault_list' holds every
        //         fault, in order, 'file' named in each. Null, the reading was
        //         refused ('reading.error'), or -- 'hang_f' 1, with 'bound_us'
        //         > 0 -- the parse outlasted the bound and was abandoned.
        chandle    parse;
        chandle    root;
        chandle    table_;
        ObjectNode document;
        fault_list = {};
        hang_f     = 0;
        hwut_sv_hwucon_lines_clear();
        hwut_sv_hwucon_reading_clear();
        foreach (line_list[i]) hwut_sv_hwucon_lines_add(line_list[i].text, line_list[i].line, line_list[i].column_offset);
        if (reading != null) begin
            foreach (reading.variant_set[i]) hwut_sv_hwucon_variant_add(reading.variant_set[i]);
            foreach (reading.given[i])       hwut_sv_hwucon_given_add(reading.given[i].handle);
        end
        parse = hwut_sv_hwucon_parse(file, bound_us);
        hwut_sv_hwucon_lines_clear();
        hwut_sv_hwucon_reading_clear();
        if (parse == null) begin
            hang_f = 1;
            return null;
        end
        if (reading != null) begin
            reading.error     = hwut_sv_hwucon_error(parse);
            reading.triggered = split_names(hwut_sv_hwucon_triggered(parse));
            reading.seen      = split_names(hwut_sv_hwucon_seen(parse));
            reading.givens    = null;
            table_            = hwut_sv_hwucon_givens(parse);
            if (table_ != null) reading.givens = new(table_);
        end
        root = hwut_sv_hwucon_document(parse);
        if (root == null) document = null;
        else              $cast(document, Copier::copied(root));
        for (int i = 0; i < hwut_sv_hwucon_fault_n(parse); i++) begin
            Fault fault = new();
            int   kind, line, column;
            fault.message  = hwut_sv_hwucon_fault_field(parse, i, kind, line, column);
            fault.kind     = kind == 0 ? string'("SYNTAX") : string'("REFUSED");
            fault.file     = file;
            fault.position = new(line, column);
            fault_list.push_back(fault);
        end
        hwut_sv_hwucon_parse_free(parse);
        return document;
    endfunction

    function automatic ObjectNode parse_bounded(SourceLine line_list[$], string file, ref Fault fault_list[$],
                                                input int bound_us, output bit hang_f);
        // RETURN: the document of 'line_list', as 'parse' gives it. With
        //         'bound_us' > 0 a parse that outlasts it is abandoned: null,
        //         and 'hang_f' 1.
        return parse_whole(line_list, file, null, fault_list, bound_us, hang_f);
    endfunction

    function automatic ObjectNode parse_for(SourceLine line_list[$], string file, Reading reading,
                                            ref Fault fault_list[$]);
        // RETURN: the document of 'line_list', read for 'reading', and what
        //         the parse says of it there; null, 'reading' names no
        //         variant, two of one namespace, or one that neither the text
        //         nor a table handed in declares: 'reading.error' says which.
        bit hang_f;
        return parse_whole(line_list, file, reading, fault_list, 0, hang_f);
    endfunction

    function automatic ObjectNode parse(SourceLine line_list[$], string file, ref Fault fault_list[$]);
        // RETURN: the document, the outermost object, of 'line_list';
        //         'fault_list' holds every fault, in order, 'file' named in
        //         each -- Python's '(document, fault_list) = parse(...)'.
        bit hang_f;
        return parse_bounded(line_list, file, fault_list, 0, hang_f);
    endfunction

endpackage
