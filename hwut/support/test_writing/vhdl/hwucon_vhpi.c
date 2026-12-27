/* SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: THE VHPIDIRECT FACE OF '../c/hwucon.c' for 'hwucon.vhd'. The C
 *          port parses; this file runs the parse and lets VHDL walk the tree
 *          and the faults through handles: a document, a node, a symbol
 *          table. As SystemVerilog has 'hwucon_dpi.c'.
 *
 * It stands apart from 'hwut_vhpi.c', the glue of hwut's own modules, and
 * takes from it the plumbing alone ('hwut_vhpi.h'): a text in, the one
 * result out, the handle table. Where HWUCON leaves hwut's tree (intend/67
 * o-10) this file and 'hwucon.vhd' go with it; nothing in 'hwut_vhpi.c'
 * names HWUCON.
 *
 * Built into 'libhwut_vhdl.so' beside 'hwut_vhpi.c'; the 'foreign'
 * attributes of 'hwucon.vhd' name the functions below.
 * _____________________________________________________________________________
 */
#define _POSIX_C_SOURCE 200809L
#define _DEFAULT_SOURCE
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "hwucon.h"
#include "hwut_vhpi.h"

/* The kinds of this file's handles: numbers no kind of 'hwut_vhpi.c' has.  */
enum { KIND_HWUCON_DOCUMENT = 100, KIND_HWUCON_NODE, KIND_HWUCON_TABLE };

typedef struct { HwuconNode* document; HwuconFaultList fault; char* file;               /* faults point at 'file' */
                 HwuconNameList triggered, seen; } HwuconDocument;

/* WHAT THE NEXT PARSE READS FOR: the variants and the symbol tables; the
 * parse takes them, and none are left for the one after it.                */
static char**            hwucon_variant;
static size_t            hwucon_variant_n;
static const HwuconNode** hwucon_given;
static size_t            hwucon_given_n;

void hwut_vhpi_hwucon_read_for(const HwutVhpi_String* names)
/* RETURN: nothing; the next parse reads for the variants 'names', which stand
 *         between ',' -- "" for none -- and no symbol table is handed in.  */
{
    char* copy = strdup(HwutVhpi_text(0, names));
    char* p;
    while( hwucon_variant_n ) free(hwucon_variant[--hwucon_variant_n]);
    hwucon_given_n = 0;
    for(p = copy; *p; ) {
        size_t n = strcspn(p, ",");
        char   more = p[n];
        p[n] = '\0';
        hwucon_variant = realloc(hwucon_variant, (hwucon_variant_n + 1) * sizeof(char*));
        hwucon_variant[hwucon_variant_n++] = strdup(p);
        p += n + (more != '\0');
    }
    free(copy);
}

void hwut_vhpi_hwucon_hand_in(int h)
/* RETURN: nothing; the symbol table 'h' is handed to the next parse, behind
 *         those handed in before.                                          */
{
    HwuconNode* table = (HwuconNode*)HwutVhpi_object(h, KIND_HWUCON_TABLE);
    if( ! table ) return;
    hwucon_given = realloc(hwucon_given, (hwucon_given_n + 1) * sizeof(HwuconNode*));
    hwucon_given[hwucon_given_n++] = table;
}

int hwut_vhpi_hwucon_parse(const HwutVhpi_String* text, int line_offset, int column_offset,
                          const HwutVhpi_String* file)
/* RETURN: the handle of the parsed document, if success -- 'text' split at
 *         every '\n' (an ending one gives a last, empty line), line i
 *         numbered i + 1 + line_offset, every line 'column_offset' columns
 *         in; -2 where what 'hwut_vhpi_hwucon_read_for' named is refused:
 *         the result says why.                                              */
{
    char              error[4096];
    HwuconReading     reading;
    HwuconSourceLine* line;
    HwuconDocument*   document;
    char*             copy;
    size_t n = 1;
    size_t k;
    char*  p;
    copy = strdup(HwutVhpi_text(0, text));
    for(p = copy; *p; ++p) n += *p == '\n';
    line = malloc(n * sizeof(HwuconSourceLine));
    for(p = copy, k = 0; ; ) {
        char* end = strchr(p, '\n');
        line[k].text = p; line[k].line = (int)k + 1 + line_offset; line[k].column_offset = column_offset;
        ++k;
        if( ! end ) break;
        *end = '\0'; p = end + 1;
    }
    document = calloc(1, sizeof(HwuconDocument));
    document->file = strdup(HwutVhpi_text(1, file));
    HwuconFaultList_init(&document->fault);
    HwuconNameList_init(&document->triggered); HwuconNameList_init(&document->seen);
    reading.variant   = (const char* const*)hwucon_variant; reading.variant_n = hwucon_variant_n;
    reading.given     = hwucon_given;                      reading.given_n   = hwucon_given_n;
    reading.triggered = &document->triggered;              reading.seen      = &document->seen;
    document->document = Hwucon_parse_for(line, n, document->file, &document->fault, &reading, error, sizeof(error));
    while( hwucon_variant_n ) free(hwucon_variant[--hwucon_variant_n]);
    hwucon_given_n = 0;
    if( ! document->document ) {
        HwuconFaultList_free(&document->fault);
        HwuconNameList_free(&document->triggered); HwuconNameList_free(&document->seen);
        free(document->file); free(document); free(line); free(copy);
        HwutVhpi_result_text(error);
        return -2;
    }
    /* the tree keeps no pointer into the lines: the parser copies (C-1) */
    free(line); free(copy);
    return HwutVhpi_handle_new(document, KIND_HWUCON_DOCUMENT);
}

static HwuconDocument* _document(int h) { return (HwuconDocument*)HwutVhpi_object(h, KIND_HWUCON_DOCUMENT); }

int hwut_vhpi_hwucon_root(int h)
/* RETURN: a node handle of the document's root object.                     */
{ return HwutVhpi_handle_new(_document(h)->document, KIND_HWUCON_NODE); }

void hwut_vhpi_hwucon_free(int h)
/* RETURN: nothing; the document, its faults and EVERY node handle are gone. */
{
    HwuconDocument* d = _document(h);
    if( ! d ) return;
    HwutVhpi_handles_free(KIND_HWUCON_NODE);
    HwuconNode_free(d->document); HwuconFaultList_free(&d->fault);
    HwuconNameList_free(&d->triggered); HwuconNameList_free(&d->seen);
    free(d->file); free(d);
    HwutVhpi_handle_free(h);
}

int hwut_vhpi_hwucon_fault_n(int h)
/* RETURN: the number of faults the parse found.                            */
{ return (int)_document(h)->fault.n; }

void hwut_vhpi_hwucon_fault(int h, int i)
/* RETURN: nothing; the result is fault 'i' as Python's str(fault) writes it,
 *         then '\n', its kind ('syntax' or 'refused'), its line and column,
 *         each ended by '\n', and its message.                             */
{
    const HwuconFault* f = &_document(h)->fault.fault[i];
    size_t size = strlen(f->message) * 2 + 4096;
    char*  b    = malloc(size);
    char*  t    = malloc(size);
    snprintf(t, size, "%s\n%s\n%d\n%d\n%s", HwuconFault_to_string(f, b, size),
             f->kind == HWUCON_SYNTAX ? "syntax" : "refused", f->position.line, f->position.column, f->message);
    HwutVhpi_result_text(t);
    free(b); free(t);
}

static HwuconNode* _node(int h) { return (HwuconNode*)HwutVhpi_object(h, KIND_HWUCON_NODE); }

void hwut_vhpi_hwucon_node(int h)
/* RETURN: nothing; the result describes the node, one field per line:
 *         kind ('scalar', 'list', 'object'), line, column, count (items or
 *         entries; 0 for a scalar), Python's type name, the value's repr --
 *         and, for a scalar, its value as text (a str as it stands, a bool
 *         'True'/'False', a number as repr'd, nothing as 'None').          */
{
    const HwuconNode* n = _node(h);
    size_t size = 1 << 16;
    char*  repr = malloc(size);
    char*  t    = malloc(2 * size + 256);
    const char* kind = n->kind == HWUCON_OBJECT ? "object" : n->kind == HWUCON_LIST ? "list" : "scalar";
    size_t count = n->kind == HWUCON_OBJECT ? n->entry_n : n->kind == HWUCON_LIST ? n->item_n : 0;
    int    k = snprintf(t, 2 * size + 256, "%s\n%d\n%d\n%zu\n%s\n%s\n", kind, n->position.line, n->position.column,
                        count, HwuconNode_type_name(n), n->kind == HWUCON_SCALAR ? HwuconNode_value_repr(n, repr, size) : "");
    if( n->kind == HWUCON_SCALAR ) {
        switch( n->value_kind ) {
        case HWUCON_STR:  snprintf(t + k, 2 * size + 256 - (size_t)k, "%s", n->value.s); break;
        case HWUCON_BOOL: snprintf(t + k, 2 * size + 256 - (size_t)k, "%s", n->value.b ? "True" : "False"); break;
        case HWUCON_NULL: snprintf(t + k, 2 * size + 256 - (size_t)k, "None"); break;
        default:         snprintf(t + k, 2 * size + 256 - (size_t)k, "%s", repr); break;
        }
    }
    HwutVhpi_result_text(t);
    free(repr); free(t);
}

int hwut_vhpi_hwucon_item(int h, int i)
/* RETURN: a node handle of item 'i' of the list node 'h'.                  */
{ return HwutVhpi_handle_new(_node(h)->item[i], KIND_HWUCON_NODE); }

int hwut_vhpi_hwucon_entry(int h, int i)
/* RETURN: a node handle of entry 'i' of the object node 'h'; the result is
 *         the entry's key line, key column and key, each but the last ended
 *         by '\n'.                                                         */
{
    const HwuconEntry* e = &_node(h)->entry[i];
    size_t size = strlen(e->key) + 64;
    char*  t    = malloc(size);
    snprintf(t, size, "%d\n%d\n%s", e->key_position.line, e->key_position.column, e->key);
    HwutVhpi_result_text(t);
    free(t);
    return HwutVhpi_handle_new(e->node, KIND_HWUCON_NODE);
}

static void
_result_names(char* const* name, size_t n)
/* RETURN: nothing; the result is the names, ',' between them.              */
{
    size_t i, size = 1;
    char*  t;
    for(i = 0; i < n; ++i) size += strlen(name[i]) + 1;
    t = malloc(size);
    t[0] = '\0';
    for(i = 0; i < n; ++i) { if( i ) strcat(t, ","); strcat(t, name[i]); }
    HwutVhpi_result_text(t);
    free(t);
}

void hwut_vhpi_hwucon_triggered(int h)
/* RETURN: nothing; the result is the variants whose section applied.       */
{ _result_names(_document(h)->triggered.name, _document(h)->triggered.n); }

void hwut_vhpi_hwucon_seen(int h)
/* RETURN: nothing; the result is the variants the text holds a section for. */
{ _result_names(_document(h)->seen.name, _document(h)->seen.n); }

static HwuconNode* _table(int h) { return (HwuconNode*)HwutVhpi_object(h, KIND_HWUCON_TABLE); }

int hwut_vhpi_hwucon_givens(int h)
/* RETURN: the handle of the document's symbol table; 0, it has none.       */
{ HwuconNode* t = Hwucon_givens(_document(h)->document); return t ? HwutVhpi_handle_new(t, KIND_HWUCON_TABLE) : 0; }

int hwut_vhpi_hwucon_table_new(void)
/* RETURN: the handle of an empty symbol table of plain values.             */
{ return HwutVhpi_handle_new(Hwucon_symbol_table(), KIND_HWUCON_TABLE); }

void hwut_vhpi_hwucon_table_add(int h, const HwutVhpi_String* key, const HwutVhpi_String* kind, const HwutVhpi_String* value)
/* RETURN: nothing; 'key' names 'value' in the table: the text itself (kind
 *         "str"), or what it spells ("int", "float", "bool": "true").      */
{
    HwuconNode*  t = _table(h);
    const char* k = HwutVhpi_text(0, key);
    const char* v = HwutVhpi_text(2, value);
    switch( *HwutVhpi_text(1, kind) ) {
    case 'i': Hwucon_symbol_int(t, k, strtoll(v, NULL, 10)); break;
    case 'f': Hwucon_symbol_float(t, k, strtod(v, NULL));    break;
    case 'b': Hwucon_symbol_bool(t, k, *v == 't');           break;
    default:  Hwucon_symbol_str(t, k, v);                    break;
    }
}

void hwut_vhpi_hwucon_table_variants(int h)
/* RETURN: nothing; the result is the variants the table declares.          */
{ _result_names(_table(h)->variant, _table(h)->variant_n); }

int hwut_vhpi_hwucon_table_root(int h)
/* RETURN: a node handle of the table, an object; 'hwut_vhpi_hwucon_nodes_free'
 *         gives back it and those below it.                                */
{ return HwutVhpi_handle_new(_table(h), KIND_HWUCON_NODE); }

void hwut_vhpi_hwucon_nodes_free(void)
/* RETURN: nothing; every node handle is gone.                              */
{ HwutVhpi_handles_free(KIND_HWUCON_NODE); }

void hwut_vhpi_hwucon_table_free(int h)
/* RETURN: nothing; the symbol table is gone.                               */
{ HwuconNode_free(_table(h)); HwutVhpi_handle_free(h); }

void hwut_vhpi_hwucon_cleandoc(const HwutVhpi_String* text)
/* RETURN: nothing; the result is 'text' laid out as inspect.cleandoc does. */
{ char* t = Hwucon_cleandoc(HwutVhpi_text(0, text)); HwutVhpi_result_text(t); free(t); }
