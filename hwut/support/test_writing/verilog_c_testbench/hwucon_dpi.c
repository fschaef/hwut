/* SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: THE DPI-C FACE OF '../c/hwucon.c' for 'hwucon.sv'. The C
 *          port parses; this file holds the bytes it is given, runs the parse
 *          and lets SystemVerilog walk the tree and the faults through
 *          'chandle's: a parse ('HwutSvParse*'), a node ('HwuconNode*').
 * _____________________________________________________________________________
 */
#define _POSIX_C_SOURCE 200809L
#include <stdlib.h>
#include <string.h>
#include "hwucon.h"

typedef struct {
    HwuconNode*    document;            /* empty where the reading did not reach the end */
    HwuconFaultList fault;
    char*          file;
    HwuconNameList  triggered, seen;
} HwutSvParse;

/* WHAT THE NEXT PARSE READS: the bytes of a text, held until then.         */
static char*  _text;
static size_t _text_n, _text_capacity;

void
hwut_sv_hwucon_text_clear(void)
/* RETURN: nothing; no byte is held.                                        */
{ _text_n = 0; }

static void
_text_room(size_t n)
/* RETURN: nothing; 'n' bytes more fit behind those held.                   */
{
    if( _text_n + n <= _text_capacity ) return;
    while( _text_n + n > _text_capacity ) _text_capacity = _text_capacity ? 2 * _text_capacity : 4096;
    _text = realloc(_text, _text_capacity);
}

void
hwut_sv_hwucon_text_add(const char* text)
/* RETURN: nothing; the bytes of the string 'text' are held for the next
 *         parse, behind those held.                                        */
{
    size_t n = strlen(text);
    _text_room(n);
    memcpy(_text + _text_n, text, n);
    _text_n += n;
}

void
hwut_sv_hwucon_byte_add(int byte)
/* RETURN: nothing; one byte more is held -- what a stream gave: A STRING OF
 *         SystemVerilog HOLDS NO U+0000, so UTF-16 comes this way alone.   */
{
    _text_room(1);
    _text[_text_n++] = (char)byte;
}

/* WHAT THE NEXT PARSE READS FOR: held as the lines are.                    */
static char**            _variant;
static size_t            _variant_n;
static size_t            _fault_max;
static const HwuconNode** _given;
static size_t            _given_n;

void
hwut_sv_hwucon_reading_clear(void)
/* RETURN: nothing; no variant and no symbol table is held.                 */
{
    while( _variant_n ) free(_variant[--_variant_n]);
    _given_n = 0; _fault_max = 0;
}

void
hwut_sv_hwucon_fault_max(int n)
/* RETURN: nothing; the next parse has room for 'n' faults; 0: for all.     */
{ _fault_max = n > 0 ? (size_t)n : 0; }

void
hwut_sv_hwucon_variant_add(const char* name)
/* RETURN: nothing; the next parse reads for the variant 'name' too.        */
{
    _variant = realloc(_variant, (_variant_n + 1) * sizeof(char*));
    _variant[_variant_n++] = strdup(name);
}

void
hwut_sv_hwucon_given_add(void* table)
/* RETURN: nothing; the symbol table is handed to the next parse, behind
 *         those handed in before.                                          */
{
    _given = realloc(_given, (_given_n + 1) * sizeof(HwuconNode*));
    _given[_given_n++] = table;
}

static HwuconNode*
_parsed(HwutSvParse* self)
/* RETURN: the document of the bytes held, read for what is held; empty
 *         where the reading did not reach the text's end.                  */
{
    HwuconReading reading;
    memset(&reading, 0, sizeof(reading));
    reading.fault_max = _fault_max;
    reading.variant   = (const char* const*)_variant; reading.variant_n = _variant_n;
    reading.given     = _given;                       reading.given_n   = _given_n;
    reading.triggered = &self->triggered;             reading.seen      = &self->seen;
    return Hwucon_parse(_text ? _text : "", _text_n, self->file, &self->fault, &reading);
}

void*
hwut_sv_hwucon_parse(const char* file)
/* RETURN: the parse of the bytes held, for what 'hwut_sv_hwucon_reading_...'
 *         and its kin hold, 'file' named in its faults.                    */
{
    HwutSvParse* self = calloc(1, sizeof(HwutSvParse));
    self->file = strdup(file);
    HwuconFaultList_init(&self->fault);
    HwuconNameList_init(&self->triggered); HwuconNameList_init(&self->seen);
    self->document = _parsed(self);
    return self;
}

void
hwut_sv_hwucon_parse_free(void* parse)
/* RETURN: nothing; the parse, its tree and its faults are gone.            */
{
    HwutSvParse* self = parse;
    if( ! self ) return;
    HwuconNode_free(self->document);
    HwuconFaultList_free(&self->fault);
    HwuconNameList_free(&self->triggered); HwuconNameList_free(&self->seen);
    free(self->file);
    free(self);
}

void* hwut_sv_hwucon_document(void* parse)
/* RETURN: the parse's document, the outermost object.                      */
{ return ((HwutSvParse*)parse)->document; }

int hwut_sv_hwucon_fault_n(void* parse)
/* RETURN: the number of the parse's faults.                                */
{ return (int)((HwutSvParse*)parse)->fault.n; }

const char*
hwut_sv_hwucon_fault_field(void* parse, int i, int* kind, int* line, int* column)
/* RETURN: the i-th fault's message; '*kind' 0 SYNTAX, 1 REFUSED, 2 READING,
 *         '*line' and '*column' its position (0: it stands at no place).   */
{
    const HwuconFault* fault = &((HwutSvParse*)parse)->fault.fault[i];
    *kind   = fault->kind == HWUCON_SYNTAX ? 0 : fault->kind == HWUCON_REFUSED ? 1 : 2;
    *line   = fault->position.line;
    *column = fault->position.column;
    return fault->message;
}

static const char*
_joined(char* const* name, size_t n)
/* RETURN: the names, ',' between them; valid until the next call.          */
{
    static char* text;
    size_t       i, size = 1;
    for(i = 0; i < n; ++i) size += strlen(name[i]) + 1;
    text    = realloc(text, size);
    text[0] = '\0';
    for(i = 0; i < n; ++i) { if( i ) strcat(text, ","); strcat(text, name[i]); }
    return text;
}

const char* hwut_sv_hwucon_triggered(void* parse)
/* RETURN: the variants whose section applied, ',' between them.            */
{ return _joined(((HwutSvParse*)parse)->triggered.name, ((HwutSvParse*)parse)->triggered.n); }

const char* hwut_sv_hwucon_seen(void* parse)
/* RETURN: the variants the text holds a section for, ',' between them.     */
{ return _joined(((HwutSvParse*)parse)->seen.name, ((HwutSvParse*)parse)->seen.n); }

/* ----------------------------------------------------- the symbol tables */
void* hwut_sv_hwucon_givens(void* parse)
/* RETURN: the symbol table of the parsed text; NULL, it has none.          */
{ HwuconNode* d = ((HwutSvParse*)parse)->document; return d ? Hwucon_givens(d) : NULL; }

void* hwut_sv_hwucon_table_new(void)
/* RETURN: a symbol table of plain values, empty.                           */
{ return Hwucon_symbol_table(); }

void hwut_sv_hwucon_table_free(void* table)
/* RETURN: nothing; the symbol table is gone.                               */
{ HwuconNode_free(table); }

void hwut_sv_hwucon_table_str(void* table, const char* key, const char* value)
/* RETURN: nothing; 'key' names the string 'value'.                         */
{ Hwucon_symbol_str(table, key, value); }

void hwut_sv_hwucon_table_int(void* table, const char* key, long long value)
/* RETURN: nothing; 'key' names the integer 'value'.                        */
{ Hwucon_symbol_int(table, key, value); }

void hwut_sv_hwucon_table_float(void* table, const char* key, double value)
/* RETURN: nothing; 'key' names the float 'value'.                          */
{ Hwucon_symbol_float(table, key, value); }

void hwut_sv_hwucon_table_bool(void* table, const char* key, int value)
/* RETURN: nothing; 'key' names the boolean 'value'.                        */
{ Hwucon_symbol_bool(table, key, value); }

const char* hwut_sv_hwucon_table_variants(void* table)
/* RETURN: the variants the table declares, ',' between them.               */
{ return _joined(((HwuconNode*)table)->variant, ((HwuconNode*)table)->variant_n); }

/* ------------------------------------------------------------- the tree */
int
hwut_sv_hwucon_node(void* node, int* line, int* column, int* value_kind)
/* RETURN: the node's kind -- 0 scalar, 1 list, 2 object; '*line', '*column'
 *         its position; '*value_kind' a scalar's: 0 null, 1 bool, 2 int,
 *         3 float, 4 str, 5 the parser's marker.                           */
{
    const HwuconNode* self = node;
    *line       = self->position.line;
    *column     = self->position.column;
    *value_kind = (int)self->value_kind;
    return self->kind == HWUCON_SCALAR ? 0 : self->kind == HWUCON_LIST ? 1 : 2;
}

int hwut_sv_hwucon_bool(void* node)
/* RETURN: a bool scalar's value, 0 or 1.                                   */
{ return ((HwuconNode*)node)->value.b != 0; }

long long hwut_sv_hwucon_int(void* node)
/* RETURN: an int scalar's value.                                           */
{ return ((HwuconNode*)node)->value.i; }

double hwut_sv_hwucon_float(void* node)
/* RETURN: a float scalar's value.                                          */
{ return ((HwuconNode*)node)->value.f; }

const char* hwut_sv_hwucon_str(void* node)
/* RETURN: a str scalar's value.                                            */
{ const char* s = ((HwuconNode*)node)->value.s; return s ? s : ""; }

int hwut_sv_hwucon_item_n(void* node)
/* RETURN: the number of a list's items.                                    */
{ return (int)((HwuconNode*)node)->item_n; }

void* hwut_sv_hwucon_item(void* node, int i)
/* RETURN: a list's i-th item.                                              */
{ return ((HwuconNode*)node)->item[i]; }

int hwut_sv_hwucon_entry_n(void* node)
/* RETURN: the number of an object's entries.                               */
{ return (int)((HwuconNode*)node)->entry_n; }

const char*
hwut_sv_hwucon_entry(void* node, int i, int* line, int* column, void** value)
/* RETURN: an object's i-th key; '*line', '*column' the key's position,
 *         '*value' its node.                                               */
{
    const HwuconEntry* entry = &((HwuconNode*)node)->entry[i];
    *line   = entry->key_position.line;
    *column = entry->key_position.column;
    *value  = entry->node;
    return entry->key;
}

/* A SCALAR AS PYTHON'S '%r' PRINTS IT, for 'ScalarNode.value_repr' of
 * 'hwucon.sv', which holds its value in SystemVerilog: the C port prints
 * it, so that this face takes nothing of hwut's support.                   */
const char*
hwut_sv_hwucon_float_repr(double x)
/* RETURN: Python's 'repr(x)' -- the shortest text that reads back as 'x'. */
{
    static char buffer[64];
    HwuconNode   node;
    memset(&node, 0, sizeof(node));
    node.kind = HWUCON_SCALAR; node.value_kind = HWUCON_FLOAT; node.value.f = x;
    return HwuconNode_value_repr(&node, buffer, sizeof(buffer));
}

const char*
hwut_sv_hwucon_str_repr(const char* text)
/* RETURN: Python's 'repr(text)' of the str whose UTF-8 bytes 'text' holds;
 *         cut at 64 KiB.                                                   */
{
    static char buffer[1 << 16];
    HwuconNode   node;
    memset(&node, 0, sizeof(node));
    node.kind = HWUCON_SCALAR; node.value_kind = HWUCON_STR; node.value.s = (char*)(text ? text : "");
    return HwuconNode_value_repr(&node, buffer, sizeof(buffer));
}
