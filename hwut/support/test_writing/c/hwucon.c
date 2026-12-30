/* SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: HWUCON into the annotated tree -- see 'hwucon.h'.
 *          Function for function the Python parser; its regular expressions
 *          are written out as small scanners.
 * _____________________________________________________________________________
 */
#define _POSIX_C_SOURCE 200809L
#include "hwucon.h"

#include <ctype.h>
#include <errno.h>
#include <limits.h>
#include <math.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static char*
_copy_n(const char* text, size_t n)
/* RETURN: a new string, the first 'n' characters of 'text' (fewer where it
 *         ends before); NULL where no memory is left. 'strndup' is POSIX,
 *         Windows has none (intend/59 N-33).                               */
{
    size_t length = 0;
    char*  result;
    while( length < n && text[length] ) ++length;
    result = malloc(length + 1);
    if( ! result ) return NULL;
    memcpy(result, text, length);
    result[length] = '\0';
    return result;
}

/* ------------------------------------------------------------- the faults */
void
HwuconFaultList_init(HwuconFaultList* self)
/* RETURN: nothing; the list is empty.                                      */
{ self->fault = NULL; self->n = 0; self->capacity = 0; }

void
HwuconFaultList_free(HwuconFaultList* self)
/* RETURN: nothing; every fault's message is given back, the list empty.    */
{
    size_t i;
    for(i = 0; i < self->n; ++i) free(self->fault[i].message);
    free(self->fault);
    HwuconFaultList_init(self);
}

char*
HwuconPosition_to_string(HwuconPosition self, char* buffer, size_t size)
/* RETURN: buffer, 'line:column'.                                           */
{ snprintf(buffer, size, "%d:%d", self.line, self.column); return buffer; }

char*
HwuconFault_to_string(const HwuconFault* self, char* buffer, size_t size)
/* RETURN: buffer, 'file:line:column: KIND: message'; 'file: READING:
 *         message' for a reading that cannot be -- it stands at no place.  */
{
    if( self->kind == HWUCON_READING ) snprintf(buffer, size, "%s: READING: %s", self->file, self->message);
    else snprintf(buffer, size, "%s:%d:%d: %s: %s", self->file, self->position.line, self->position.column,
                  self->kind == HWUCON_SYNTAX ? "SYNTAX" : "REFUSED", self->message);
    return buffer;
}

static void
_fault(HwuconFaultList* list, HwuconFaultKind kind, const char* file, HwuconPosition position,
       const char* format, ...)
/* RETURN: nothing; one fault more stands at the list's end.                */
{
    char*   message;
    int     message_n;
    va_list arg;
    va_start(arg, format); message_n = vsnprintf(NULL, 0, format, arg); va_end(arg);
    message = malloc((size_t)message_n + 1);
    va_start(arg, format); vsnprintf(message, (size_t)message_n + 1, format, arg); va_end(arg);
    if( list->n == list->capacity ) {
        list->capacity = list->capacity ? 2 * list->capacity : 8;
        list->fault    = realloc(list->fault, list->capacity * sizeof(HwuconFault));
    }
    list->fault[list->n].kind     = kind;
    list->fault[list->n].file     = file;
    list->fault[list->n].position = position;
    list->fault[list->n].message  = message;
    list->n += 1;
}

unsigned long long
Hwucon_as_unsigned64(long long value)
/* RETURN: the unsigned reading of 'value' -- its 64-bit pattern.           */
{ return (unsigned long long)value; }

/* -------------------------------------------------------------- the nodes */
static HwuconNode*
_node(HwuconNodeKind kind, HwuconPosition position)
{ HwuconNode* n = calloc(1, sizeof(HwuconNode)); n->kind = kind; n->position = position; return n; }

static HwuconNode*
_scalar(HwuconValueKind value_kind, HwuconPosition position)
{ HwuconNode* n = _node(HWUCON_SCALAR, position); n->value_kind = value_kind; return n; }

void
HwuconNode_free(HwuconNode* self)
/* RETURN: nothing; the node and every node below it are given back.        */
{
    /* ITS OWN STACK, as the parse's: a tree as deep as memory allows is
     * given back without the call stack (2026-12-20).                      */
    HwuconNode** stack = NULL;
    size_t      n = 0, size = 0, i;
    if( ! self ) return;
#   define HWUCON_FREE_PUSH(NODE) do { HwuconNode* node_ = (NODE); if( node_ ) { \
        if( n == size ) { size = size ? 2 * size : 16; stack = realloc(stack, size * sizeof(*stack)); } \
        stack[n++] = node_; } } while( 0 )
    HWUCON_FREE_PUSH(self);
    while( n ) {
        HwuconNode* node = stack[--n];
        if( node->kind == HWUCON_SCALAR && node->value_kind == HWUCON_STR ) free(node->value.s);
        for(i = 0; i < node->item_n; ++i) HWUCON_FREE_PUSH(node->item[i]);
        for(i = 0; i < node->entry_n; ++i) { free(node->entry[i].key); HWUCON_FREE_PUSH(node->entry[i].node); }
        HWUCON_FREE_PUSH(node->private_keys);
        for(i = 0; i < node->variant_n; ++i) free(node->variant[i]);
        free(node->variant);
        free(node->item); free(node->entry); free(node);
    }
#   undef HWUCON_FREE_PUSH
    free(stack);
}

HwuconEntry*
HwuconNode_get(HwuconNode* self, const char* key)
/* RETURN: the entry named 'key' of the object 'self'; NULL, no such entry. */
{
    size_t i;
    for(i = 0; i < self->entry_n; ++i) if( ! strcmp(self->entry[i].key, key) ) return &self->entry[i];
    return NULL;
}

const char*
HwuconNode_type_name(const HwuconNode* self)
/* RETURN: the name Python's 'type(value).__name__' gives a scalar's value:
 *         'str', 'int', 'float', 'bool', 'NoneType'.                       */
{
    switch( self->value_kind ) {
    case HWUCON_NULL:  return "NoneType";
    case HWUCON_BOOL:  return "bool";
    case HWUCON_INT:  return "int";
    case HWUCON_FLOAT: return "float";
    case HWUCON_STR:  return "str";
    default:          return "object";
    }
}

/* TEXT AS PYTHON PRINTS IT, what 'HwuconNode_value_repr' needs of it: the
 * parser stands alone and takes nothing of hwut's support.                 */
static char*
_text_float_repr(char* buffer, size_t size, double x)
/* RETURN: buffer, 'x' as Python's 'repr(float)' writes it -- the shortest
 *         decimal that reads back to the same double, fixed notation where
 *         the decimal point falls in (-4, 16], exponential else.          */
{
    char   text[40], digits[40];
    int    precision, exponent, point, n, i;
    char*  p;
    const char* sign;

    if( isnan(x) )         { snprintf(buffer, size, "nan");  return buffer; }
    if( isinf(x) )         { snprintf(buffer, size, x < 0 ? "-inf" : "inf"); return buffer; }
    if( x == 0.0 )         { snprintf(buffer, size, signbit(x) ? "-0.0" : "0.0"); return buffer; }

    for(precision = 0; precision <= 16; ++precision) {
        snprintf(text, sizeof(text), "%.*e", precision, x);
        if( strtod(text, NULL) == x ) break;
    }
    /* text: [-]d[.ddd]e[+-]xx */
    sign = text[0] == '-' ? "-" : "";
    p    = text + (text[0] == '-');
    n    = 0;
    for(; *p && *p != 'e'; ++p) if( *p != '.' ) digits[n++] = *p;
    digits[n] = '\0';
    exponent = atoi(p + 1);
    while( n > 1 && digits[n - 1] == '0' ) digits[--n] = '\0';
    point = exponent + 1;                     /* value = 0.<digits> * 10^point */

    if( point > -4 && point <= 16 ) {
        char out[64]; int k = 0;
        if( point <= 0 ) {
            k += sprintf(out + k, "0.");
            for(i = 0; i < -point; ++i) out[k++] = '0';
            k += sprintf(out + k, "%s", digits);
        } else if( point >= n ) {
            k += sprintf(out + k, "%s", digits);
            for(i = 0; i < point - n; ++i) out[k++] = '0';
            k += sprintf(out + k, ".0");
        } else {
            memcpy(out, digits, (size_t)point); k = point;
            out[k++] = '.';
            k += sprintf(out + k, "%s", digits + point);
        }
        out[k] = '\0';
        snprintf(buffer, size, "%s%s", sign, out);
    } else {
        int e = point - 1;
        if( n > 1 ) snprintf(buffer, size, "%s%c.%se%c%02d", sign, digits[0], digits + 1,
                             e < 0 ? '-' : '+', abs(e));
        else        snprintf(buffer, size, "%s%ce%c%02d", sign, digits[0],
                             e < 0 ? '-' : '+', abs(e));
    }
    return buffer;
}

static char*
_text_str_repr(char* buffer, size_t size, const char* s)
/* RETURN: buffer, 's' in the quotes Python's repr chooses -- single, or double
 *         where it holds a single quote and no double one -- the backslash,
 *         that quote and what does not print escaped; UTF-8 as it stands.  */
{
    size_t i, k = 0, length = strlen(s);
    int    single_f = memchr(s, '\'', length) != NULL;
    int    double_f = memchr(s, '"',  length) != NULL;
    char   quote    = (single_f && ! double_f) ? '"' : '\'';
    char   piece[8];

    if( size == 0 ) return buffer;
#   define PUT(text) do { const char* q_ = (text);                        \
                          while( *q_ && k + 1 < size ) buffer[k++] = *q_++; } while(0)
    piece[0] = quote; piece[1] = '\0'; PUT(piece);
    for(i = 0; i < length; ++i) {
        unsigned char c = (unsigned char)s[i];
        if     ( c == '\\' )  PUT("\\\\");
        else if( c == (unsigned char)quote ) { piece[0] = '\\'; piece[1] = quote; piece[2] = '\0'; PUT(piece); }
        else if( c == '\n' )  PUT("\\n");
        else if( c == '\t' )  PUT("\\t");
        else if( c == '\r' )  PUT("\\r");
        else if( c < 0x20 || c == 0x7f ) {
            snprintf(piece, sizeof(piece), "\\x%02x", c); PUT(piece);
        }
        else { piece[0] = (char)c; piece[1] = '\0'; PUT(piece); }
    }
    piece[0] = quote; piece[1] = '\0'; PUT(piece);
#   undef PUT
    buffer[k] = '\0';
    return buffer;
}

char*
HwuconNode_value_repr(const HwuconNode* self, char* buffer, size_t size)
/* RETURN: buffer, the scalar's value as Python's '%r' prints it.           */
{
    switch( self->value_kind ) {
    case HWUCON_NULL:  snprintf(buffer, size, "None"); break;
    case HWUCON_BOOL:  snprintf(buffer, size, "%s", self->value.b ? "True" : "False"); break;
    case HWUCON_INT:  snprintf(buffer, size, "%lld", self->value.i); break;
    case HWUCON_FLOAT: _text_float_repr(buffer, size, self->value.f); break;
    case HWUCON_STR:  _text_str_repr(buffer, size, self->value.s); break;
    default:          snprintf(buffer, size, "<object object>"); break;
    }
    return buffer;
}

static void
_append_item(HwuconNode* list, HwuconNode* item)
{
    if( list->item_n == list->item_capacity ) {
        list->item_capacity = list->item_capacity ? 2 * list->item_capacity : 4;
        list->item = realloc(list->item, list->item_capacity * sizeof(HwuconNode*));
    }
    list->item[list->item_n++] = item;
}

static void
_append_entry(HwuconNode* object, char* key, HwuconPosition key_position, HwuconNode* node)
{
    if( object->entry_n == object->entry_capacity ) {
        object->entry_capacity = object->entry_capacity ? 2 * object->entry_capacity : 4;
        object->entry = realloc(object->entry, object->entry_capacity * sizeof(HwuconEntry));
    }
    object->entry[object->entry_n].key          = key;
    object->entry[object->entry_n].key_position = key_position;
    object->entry[object->entry_n].node         = node;
    object->entry_n += 1;
}

static HwuconNode*
_node_copy(const HwuconNode* node)
/* RETURN: a new tree, 'node' and all below it, positions included: a node has
 *         one owner in C, where Python's lists share theirs. On its own
 *         stack, as 'HwuconNode_free'.                                     */
{
    typedef struct { const HwuconNode* from; HwuconNode** to; } Pair;
    Pair*      stack = malloc(16 * sizeof(Pair));
    size_t     n = 1, size = 16, i;
    HwuconNode* result = NULL;
    stack[0].from = node; stack[0].to = &result;
    while( n ) {
        const HwuconNode* from = stack[--n].from;
        HwuconNode**     to   = stack[n].to;
        HwuconNode*      copy = malloc(sizeof(HwuconNode));
        *copy = *from; *to = copy;
        if( from->kind == HWUCON_SCALAR && from->value_kind == HWUCON_STR ) copy->value.s = strdup(from->value.s);
        copy->item  = from->item_n ? malloc(from->item_n * sizeof(HwuconNode*)) : NULL;
        copy->entry = from->entry_n ? malloc(from->entry_n * sizeof(HwuconEntry)) : NULL;
        copy->variant = from->variant_n ? malloc(from->variant_n * sizeof(char*)) : NULL;
        copy->item_capacity = from->item_n; copy->entry_capacity = from->entry_n;
        for(i = 0; i < from->variant_n; ++i) copy->variant[i] = strdup(from->variant[i]);
        if( n + from->item_n + from->entry_n + 1 > size ) {
            size  = 2 * (n + from->item_n + from->entry_n + 1);
            stack = realloc(stack, size * sizeof(Pair));
        }
        for(i = 0; i < from->item_n; ++i) { stack[n].from = from->item[i]; stack[n++].to = &copy->item[i]; }
        for(i = 0; i < from->entry_n; ++i) {
            copy->entry[i]     = from->entry[i];
            copy->entry[i].key = strdup(from->entry[i].key);
            stack[n].from = from->entry[i].node; stack[n++].to = &copy->entry[i].node;
        }
        if( from->private_keys ) { stack[n].from = from->private_keys; stack[n++].to = &copy->private_keys; }
    }
    free(stack);
    return result;
}

HwuconNode*
Hwucon_givens(const HwuconNode* document)
/* RETURN: a new object, the SYMBOL TABLE of the text (README H-75): the keys
 *         of its outermost 'given { }' block and the variants it declares,
 *         ready to be handed to another parse; the caller frees it. NULL,
 *         the text states no 'given' block and declares no variant.        */
{
    HwuconNode* result;
    size_t     i;
    if( ! document->private_keys && ! document->variant_n ) return NULL;
    result = document->private_keys ? _node_copy(document->private_keys) : _node(HWUCON_OBJECT, document->position);
    result->variant_n = document->variant_n;
    result->variant   = document->variant_n ? malloc(document->variant_n * sizeof(char*)) : NULL;
    for(i = 0; i < document->variant_n; ++i) result->variant[i] = strdup(document->variant[i]);
    return result;
}

HwuconNode*
Hwucon_symbol_table(void)
/* RETURN: a new, empty symbol table of plain values, for the setters below;
 *         every node of it stands at 1:1. The caller frees it.            */
{ HwuconPosition p; p.line = 1; p.column = 1; return _node(HWUCON_OBJECT, p); }

static HwuconNode*
_table_scalar(HwuconNode* table, const char* key, HwuconValueKind kind)
/* RETURN: the scalar of 'kind' that 'key' now names in 'table'.            */
{
    HwuconNode* node = _scalar(kind, table->position);
    _append_entry(table, strdup(key), table->position, node);
    return node;
}

void Hwucon_symbol_str(HwuconNode* table, const char* key, const char* value)
/* RETURN: nothing; 'key' names the string 'value'.                         */
{ _table_scalar(table, key, HWUCON_STR)->value.s = strdup(value); }

void Hwucon_symbol_int(HwuconNode* table, const char* key, long long value)
/* RETURN: nothing; 'key' names the integer 'value'.                        */
{ _table_scalar(table, key, HWUCON_INT)->value.i = value; }

void Hwucon_symbol_float(HwuconNode* table, const char* key, double value)
/* RETURN: nothing; 'key' names the float 'value'.                          */
{ _table_scalar(table, key, HWUCON_FLOAT)->value.f = value; }

void Hwucon_symbol_bool(HwuconNode* table, const char* key, int value)
/* RETURN: nothing; 'key' names the boolean 'value'.                        */
{ _table_scalar(table, key, HWUCON_BOOL)->value.b = value != 0; }

void
HwuconNameList_init(HwuconNameList* self)
/* RETURN: nothing; the list is empty.                                      */
{ self->name = NULL; self->n = 0; }

void
HwuconNameList_free(HwuconNameList* self)
/* RETURN: nothing; the names are given back, the list empty.               */
{
    size_t i;
    for(i = 0; i < self->n; ++i) free(self->name[i]);
    free(self->name);
    HwuconNameList_init(self);
}

static void
_name_list_add(HwuconNameList* self, const char* name)
/* RETURN: nothing; 'name' stands in the list, once, the list sorted.       */
{
    size_t i = 0;
    if( ! self ) return;
    while( i < self->n && strcmp(self->name[i], name) < 0 ) ++i;
    if( i < self->n && ! strcmp(self->name[i], name) ) return;
    self->name = realloc(self->name, (self->n + 1) * sizeof(char*));
    memmove(self->name + i + 1, self->name + i, (self->n - i) * sizeof(char*));
    self->name[i] = strdup(name);
    self->n += 1;
}

/* THE OBJECTS AROUND A PLACE, innermost first: where a name of '$"..."',
 * '!{ ... }' or '~[ ... ]' is looked up -- keys stated above, in this file
 * (intend/61), then the symbol tables handed in. With 'self_key', no object:
 * the entry of a section read for that key -- '{self_key}' names its general
 * value 'object'; NULL, none stands above.                                 */
typedef struct HwuconScope {
    const HwuconNode*        object;
    const struct HwuconScope* outer;
    const char*              self_key;
} HwuconScope;

/* A place of the text to come back to.                                     */
typedef struct { size_t i_line, i_col; } HwuconSpot;

/* THE SECTIONS AROUND A PLACE, innermost first (README section 16): the
 * variant, whether it applies -- it does where all around it apply -- and
 * how many stand around and with it.                                       */
typedef struct HwuconAround {
    const struct HwuconAround* outer;
    const char*               word;
    int                       applies;
    int                       depth;
} HwuconAround;

/* A FOLDED TABLE (README H-85). A CELL is an entry whose key stands in the
 * table's head: 'key', written in quotes or not, and the path it is. THE ROWS
 * of a table: a cell per column, NULL for a column whose name is a fault;
 * 'fault_f', the head holds one: no row is held to its count; 'list_f', the
 * rows stand in a list, without names.                                     */
typedef struct { const char* key; int quoted_f; const char** path; size_t path_n; } HwuconCell;
typedef struct { const HwuconCell** cell; size_t n; int fault_f, list_f; } HwuconRows;

/* Where the entry of a section that applies stands: its place, the path of
 * the section's body, its depth, the sections around it -- and the cell it
 * is, where it is one.                                                     */
typedef struct { HwuconSpot place; int body_path; double depth; const HwuconAround* context;
                 const HwuconCell* cell; } HwuconPick;

/* AN OBJECT'S PATH IS A NUMBER, given on its first meeting and kept for the
 * second reading: the index of its record. 'name' begins with what it is:
 * 'k' a key, 'i' a list's index, 'g' the 'given' block, '@' a section.     */
typedef enum { HWUCON_KIND_NONE, HWUCON_KIND_VALUE, HWUCON_KIND_OBJECT } HwuconGeneralKind;
typedef struct {
    int              parent;
    char*            name;
    size_t           next;             /* in its bucket; 0, the last        */
    HwuconGeneralKind general_kind;     /* what its object states GENERALLY  */
    HwuconPick*      pick;             /* the entry of a section over it    */
    int              applied_f;        /* that entry stands in the tree     */
    int              refused_f;        /* no second fault below it          */
    const HwuconRows* row_of;           /* the table that read it as a row   */
} HwuconPath;

/* A key a section states, checked when the text is read (H-73).            */
typedef struct { int owner_path; const char* key; int object_f; HwuconPosition position; size_t order; } HwuconPending;

typedef struct { const char* path; int own_f; } HwuconDeclared;

/* A section being read -- or an object inside one, which adapts the members
 * of the general object of its name.                                       */
typedef struct {
    int                owner_path;     /* the object adapted                */
    HwuconNode*        body;
    int                body_path;
    double             depth;
    const HwuconAround* context;
    int                record_f;       /* it applies: its entries are picked */
} HwuconSection;

/* THE SECTIONS OF ONE LEVEL (README H-71).                                 */
typedef struct HwuconLevelSection {
    struct HwuconLevelSection* next;
    const char*               word;
    HwuconSpot                place;   /* behind its '{'                    */
    int                       body_path;
    const char*               base;    /* the section it relates to, NULL   */
} HwuconLevelSection;
typedef struct { const char* space; const char* first; HwuconLevelSection* section; } HwuconLevel;

typedef struct HwuconBlock { struct HwuconBlock* next; size_t used, size; } HwuconBlock;

typedef struct {
    const char* text;               /* the line, without its line end       */
    int         line;
    int         column_offset;      /* what was removed before 'text'       */
} HwuconSourceLine;

/* ------------------------------------------------------------- the cursor */
typedef struct {
    const HwuconSourceLine* line_list;
    size_t                 line_n, i_line, i_col;
    const char*            text;
    size_t                 text_n;
    const char*            file;
    HwuconFaultList*       fault;
    /* THE ROOM FOR FAULTS (intend/67 o-17): 'loud' is the caller's list;
     * holding 'fault_stop' faults it is full, and the text has ended.
     * 'fault_stop' 0: there is no end to it.                              */
    const HwuconFaultList* loud;
    size_t                 fault_stop;
    /* the variants */
    const char* const*     name;       /* those the text is read for        */
    size_t                 name_n;
    int                    apply_f;    /* the second reading: picks stand   */
    HwuconNameList*        seen;
    HwuconNameList*        triggered;
    HwuconDeclared*        declared;   size_t declared_n;
    int                    declared_f; /* the text declared its own         */
    HwuconPath*            path;       size_t path_n, path_size;
    size_t*                bucket;     size_t bucket_n;
    HwuconPending*         pending;    size_t pending_n, pending_size;
    int                    discard;    /* > 0: a statement read into nothing */
    int                    mute;       /* > 0: a section's text read again  */
    size_t                 foreign_line; /* 1 + the line whose foreign character the entry
                                          * read has named (H-83); 0, none  */
    HwuconFaultList        silent;     /* where a muted reading says faults */
    const char*            self_key;   /* the general value for '{key}' ... */
    const HwuconNode*      self_node;  /* ... where an entry is read in its place */
    const HwuconAround*    around;
    int                    handed_f;   /* symbol tables are handed in       */
    /* what lives as long as the parse */
    HwuconBlock*           block;
    HwuconNode**           trash;      size_t trash_n, trash_size;
} HwuconCursor;

static void*
_keep(HwuconCursor* self, size_t size)
/* RETURN: zeroed memory of 'size' bytes that lives as long as the parse.   */
{
    HwuconBlock* block = self->block;
    void*       result;
    size = (size + 15) & ~(size_t)15;
    if( ! block || block->used + size > block->size ) {
        size_t n = size > 65536 ? size : 65536;
        block = calloc(1, ((sizeof(HwuconBlock) + 15) & ~(size_t)15) + n);
        block->next = self->block; block->size = n;
        self->block = block;
    }
    result = (char*)block + ((sizeof(HwuconBlock) + 15) & ~(size_t)15) + block->used;
    block->used += size;
    return result;
}

static const char*
_keep_n(HwuconCursor* self, const char* text, size_t n)
/* RETURN: the first 'n' characters of 'text', living as long as the parse. */
{ char* result = _keep(self, n + 1); memcpy(result, text, n); return result; }

static HwuconNode*
_discarded(HwuconCursor* self, HwuconNode* node)
/* RETURN: 'node', which stands in no tree: given back with the parse.      */
{
    if( ! node ) return NULL;
    if( self->trash_n == self->trash_size ) {
        self->trash_size = self->trash_size ? 2 * self->trash_size : 16;
        self->trash      = realloc(self->trash, self->trash_size * sizeof(HwuconNode*));
    }
    self->trash[self->trash_n++] = node;
    return node;
}

static const HwuconScope*
_scope(HwuconCursor* self, const HwuconNode* object, const HwuconScope* outer, const char* self_key)
/* RETURN: the scope of 'object' inside 'outer'.                            */
{
    HwuconScope* scope = _keep(self, sizeof(HwuconScope));
    scope->object = object; scope->outer = outer; scope->self_key = self_key;
    return scope;
}

static int
_child(HwuconCursor* self, int parent, char kind, const char* name)
/* RETURN: the path of the member 'name' of the object at 'parent'; 'kind' as
 *         'HwuconPath.name' begins.                                         */
{
    unsigned long hash = 2166136261u ^ (unsigned long)parent;
    const char*   p;
    size_t        i;
    hash = (hash * 16777619u) ^ (unsigned char)kind;
    for(p = name; *p; ++p) hash = ((hash * 16777619u) ^ (unsigned char)*p) & 0xffffffffu;
    if( self->path_n >= self->bucket_n ) {
        /* The table grows with the paths: every record is put in anew.     */
        size_t* old = self->bucket;
        size_t  k, old_n = self->bucket_n;
        self->bucket_n = old_n ? 4 * old_n : 256;
        self->bucket   = calloc(self->bucket_n, sizeof(size_t));
        free(old);
        for(k = 1; k < self->path_n; ++k) {
            unsigned long h = 2166136261u ^ (unsigned long)self->path[k].parent;
            for(p = self->path[k].name; *p; ++p) h = ((h * 16777619u) ^ (unsigned char)*p) & 0xffffffffu;
            self->path[k].next = self->bucket[h % self->bucket_n];
            self->bucket[h % self->bucket_n] = k;
        }
    }
    for(i = self->bucket[hash % self->bucket_n]; i; i = self->path[i].next)
        if( self->path[i].parent == parent && self->path[i].name[0] == kind && ! strcmp(self->path[i].name + 1, name) )
            return (int)i;
    if( self->path_n >= self->path_size ) {
        self->path_size = self->path_size ? 2 * self->path_size : 256;
        self->path      = realloc(self->path, self->path_size * sizeof(HwuconPath));
        if( ! self->path_n ) { memset(&self->path[0], 0, sizeof(HwuconPath)); self->path_n = 1; }
    }
    i = self->path_n++;
    memset(&self->path[i], 0, sizeof(HwuconPath));
    self->path[i].parent  = parent;
    self->path[i].name    = _keep(self, strlen(name) + 2);
    self->path[i].name[0] = kind;
    memcpy(self->path[i].name + 1, name, strlen(name));
    self->path[i].next    = self->bucket[hash % self->bucket_n];
    self->bucket[hash % self->bucket_n] = i;
    return (int)i;
}

static int
_child_item(HwuconCursor* self, int parent, size_t i)
/* RETURN: the path of the i-th item of the list at 'parent'.               */
{ char name[32]; snprintf(name, sizeof(name), "%lu", (unsigned long)i); return _child(self, parent, 'i', name); }

static const char*
_declared(const HwuconCursor* self, const char* path)
/* RETURN: 'path', where a variant of that path is declared; NULL, else.    */
{
    size_t i;
    for(i = 0; i < self->declared_n; ++i) if( ! strcmp(self->declared[i].path, path) ) return self->declared[i].path;
    return NULL;
}

static void
_declare(HwuconCursor* self, const char* path, int own_f)
/* RETURN: nothing; the variant 'path' is declared -- 'own_f' by the text
 *         itself, else by a symbol table handed in.                        */
{
    size_t i;
    for(i = 0; i < self->declared_n; ++i)
        if( ! strcmp(self->declared[i].path, path) ) { self->declared[i].own_f |= own_f; return; }
    self->declared = realloc(self->declared, (self->declared_n + 1) * sizeof(HwuconDeclared));
    self->declared[self->declared_n].path  = _keep_n(self, path, strlen(path));
    self->declared[self->declared_n].own_f = own_f;
    self->declared_n += 1;
}

static void
HwuconCursor_init(HwuconCursor* self, const HwuconSourceLine* line, size_t line_n, const char* file, HwuconFaultList* fault)
/* RETURN: nothing; the cursor stands at the first character.               */
{
    memset(self, 0, sizeof(*self));
    self->line_list = line; self->line_n = line_n; self->i_line = 0; self->i_col = 0;
    self->text      = line_n ? line[0].text : "";
    self->text_n    = strlen(self->text);
    self->file      = file; self->fault = fault; self->loud = fault;
}

static int
_stopped_f(const HwuconCursor* self)
/* RETURN: 1, the room for faults is full: nothing more is read; 0, else.   */
{ return self->fault_stop && self->loud->n >= self->fault_stop; }

static HwuconSpot
HwuconCursor_spot(const HwuconCursor* self)
/* RETURN: the cursor's place, for 'HwuconCursor_goto'.                     */
{ HwuconSpot spot; spot.i_line = self->i_line; spot.i_col = self->i_col; return spot; }

static void
HwuconCursor_goto(HwuconCursor* self, size_t i_line, size_t i_col)
/* RETURN: nothing; the cursor stands at column 'i_col' of line 'i_line'.    */
{
    self->i_line = i_line; self->i_col = i_col;
    self->text   = i_line < self->line_n ? self->line_list[i_line].text : "";
    self->text_n = strlen(self->text);
}

static int
HwuconCursor_at_end(const HwuconCursor* self)
/* RETURN: 1, no character remains; 0 else.                                 */
{ return self->i_line >= self->line_n || _stopped_f(self); }

static int
HwuconCursor_peek(const HwuconCursor* self, size_t ahead)
/* RETURN: the character 'ahead' places from here on this line; '\n' at the
 *         line's end; 0 beyond the last line.                              */
{
    size_t i;
    if( self->i_line >= self->line_n || _stopped_f(self) ) return 0;
    i = self->i_col + ahead;
    return i < self->text_n ? (unsigned char)self->text[i] : '\n';
}

static void
HwuconCursor_skip_line(HwuconCursor* self)
/* RETURN: nothing; the cursor stands at the beginning of the next line.    */
{
    self->i_line += 1;
    self->i_col   = 0;
    self->text    = self->i_line < self->line_n ? self->line_list[self->i_line].text : "";
    self->text_n  = strlen(self->text);
}

static void
HwuconCursor_skip_unquoted(HwuconCursor* self)
/* RETURN: nothing; the rest of a bare value that is no value stepped over --
 *         to the ',', the closer, the comment or the line's end that ends
 *         what HOCON would read as ONE unquoted string. 'a: xx 1' and the
 *         item '[1 zz]' so say one fault, not two (2026-12-20).             */
{
    const char* text  = self->text;
    size_t      n     = self->text_n, k = self->i_col;
    int         depth = 0;
    while( k < n ) {
        char c = text[k];
        if( c == '"' ) {
            for(++k; k < n && text[k] != '"'; k += text[k] == '\\' ? 2 : 1) {}
            ++k;
            continue;
        }
        if( c == '#' || (c == '/' && k + 1 < n && text[k + 1] == '/') ) break;
        if( c == '{' || c == '[' ) ++depth;
        else if( c == '}' || c == ']' ) { if( depth == 0 ) break; --depth; }
        else if( c == ',' && depth == 0 ) break;
        ++k;
    }
    self->i_col = k < n ? k : n;
}

static void
HwuconCursor_skip_entry(HwuconCursor* self, const char* closer_set)
/* RETURN: nothing; what is left of a faulty entry or value is stepped over:
 *         to the beginning of the next line -- or, where it stands on this
 *         line, to the closer of 'closer_set' that closes what was open
 *         before the fault, outside a string. A fault in 'a { c++: 1 }' so
 *         leaves the brace to its object (reported 2026-12-20). An entry
 *         stops at '}' alone, which a body always takes; a value at ']'
 *         too, which its list takes.                                        */
{
    const char* text  = self->text;
    size_t      n     = self->text_n, k = self->i_col;
    int         depth = 0;
    while( k < n ) {
        char c = text[k];
        if( c == '"' ) {
            for(++k; k < n && text[k] != '"'; k += text[k] == '\\' ? 2 : 1) {}
            ++k;
            continue;
        }
        if( c == '#' || (c == '/' && k + 1 < n && text[k + 1] == '/') ) break;
        if( c == '{' || c == '[' ) ++depth;
        else if( c == '}' || c == ']' ) {
            if( depth == 0 && strchr(closer_set, c) ) { self->i_col = k; return; }
            --depth;
        }
        ++k;
    }
    HwuconCursor_skip_line(self);
}

static void
HwuconCursor_skip(HwuconCursor* self, size_t n)
/* RETURN: nothing; 'n' characters WITHIN the line are stepped over.        */
{ self->i_col += n; }

static int
_code_point_n(const char* text, size_t n)
/* RETURN: the number of code points that begin in the first 'n' bytes of
 *         'text', UTF-8: A COLUMN COUNTS CODE POINTS, not bytes (README
 *         H-7, ruled 2026-12-22). MEASURED before: 'z' in 'ue: 1, z: 1'
 *         stood one column too far for the two bytes of an umlaut.         */
{
    size_t i;
    int    result = 0;
    for(i = 0; i < n; ++i) result += ((unsigned char)text[i] & 0xC0) != 0x80;
    return result;
}

static int
_column_at(const HwuconSourceLine* line, size_t i)
/* RETURN: the file-relative column of the byte 'i' of 'line'.              */
{ return line->column_offset + _code_point_n(line->text, i) + 1; }

static HwuconPosition
HwuconCursor_position(const HwuconCursor* self)
/* RETURN: the file-relative position of the character at the cursor.       */
{
    HwuconPosition p;
    if( self->i_line >= self->line_n ) {
        const HwuconSourceLine* last;
        if( ! self->line_n ) { p.line = 1; p.column = 1; return p; }
        last     = &self->line_list[self->line_n - 1];
        p.line   = last->line;
        p.column = _column_at(last, strlen(last->text));
        return p;
    }
    p.line   = self->line_list[self->i_line].line;
    p.column = _column_at(&self->line_list[self->i_line], self->i_col);
    return p;
}

/* -------------------------------------------------------- characters, runs */
static int
_space_f(int c)
/* RETURN: 1 for what Python's '\s' is among the ASCII characters.          */
{ return c == ' ' || (c >= '\t' && c <= '\r') || (c >= 0x1c && c <= 0x1f); }

/* A CHARACTER THAT LOOKS LIKE A BLANK, OR LIKE NOTHING, IS NONE OF THEM
 * (README H-83, ruled 2026-12-22): it ends a token and is a fault where it
 * stands. One fixed list, the same in every parser, never 'isspace'.        */
static const unsigned HWUCON_FOREIGN[][2] = {
    { 0x0001, 0x0008 }, { 0x000B, 0x000C }, { 0x000E, 0x001F }, { 0x007F, 0x00A0 },
    { 0x00AD, 0x00AD }, { 0x061C, 0x061C }, { 0x1680, 0x1680 }, { 0x2000, 0x200B },
    { 0x200E, 0x200F }, { 0x2028, 0x202F }, { 0x205F, 0x2060 }, { 0x2066, 0x2069 },
    { 0x3000, 0x3000 }, { 0xFEFF, 0xFEFF }
};

static size_t
_foreign(const char* text, size_t n, size_t i, unsigned* code)
/* RETURN: the bytes of the foreign character at 'i', '*code' its code point
 *         ('code' may be NULL); 0, none stands there.                      */
{
    unsigned c, k;
    size_t   length = 1;
    if( i >= n ) return 0;
    c = (unsigned char)text[i];
    if( c >= 0xC0 ) {
        length = c >= 0xF0 ? 4 : c >= 0xE0 ? 3 : 2;
        if( length == 4 || i + length > n ) return 0;
        c &= length == 3 ? 0x0F : 0x1F;
        for(k = 1; k < length; ++k) {
            if( ((unsigned char)text[i + k] & 0xC0) != 0x80 ) return 0;
            c = (c << 6) | ((unsigned char)text[i + k] & 0x3F);
        }
    } else if( c >= 0x80 ) return 0;
    for(k = 0; k < sizeof(HWUCON_FOREIGN) / sizeof(HWUCON_FOREIGN[0]); ++k) {
        if( c < HWUCON_FOREIGN[k][0] || c > HWUCON_FOREIGN[k][1] ) continue;
        if( code ) *code = c;
        return length;
    }
    return 0;
}

static size_t
_token_length(const char* text, size_t text_n, size_t i)
/* RETURN: the length of the run '[^ \t{}\[\]=,:"#]*' beginning at 'i'. A
 *         BLANK IS ' ' OR TAB, as the grammar says (python hwucon,
 *         2026-12-20).                                                      */
{
    size_t k = i;
    while( k < text_n && text[k] != ' ' && text[k] != '\t' && ! strchr("{}[]=,:\"#", text[k])
           && ! _foreign(text, text_n, k, NULL) ) ++k;
    return k - i;
}

/* A BARE KEY FOLLOWS HOCON'S UNQUOTED TEXT (intend/61 o-10, ruled
 * 2026-12-19): none of these characters, no '//', no line end; a blank INSIDE
 * it is part of the key, a blank at its ends is not.                        */
static const char HWUCON_KEY_STOP[] = "$\"{}[]:=,+#`^?!@*&\\";

static size_t
_bare_key_length(const char* text, size_t text_n, size_t i)
/* RETURN: the length of the bare key that begins at 'i' -- up to the first
 *         character of HWUCON_KEY_STOP, a foreign one ('_foreign'), a '//'
 *         or the line's end, blanks at
 *         its end dropped; 0 where none begins there.                      */
{
    size_t k = i;
    while( k < text_n && ! strchr(HWUCON_KEY_STOP, text[k]) && ! _foreign(text, text_n, k, NULL)
           && ! (text[k] == '/' && k + 1 < text_n && text[k + 1] == '/') ) ++k;
    while( k > i && (text[k - 1] == ' ' || text[k - 1] == '\t') ) --k;
    return k - i;
}

static size_t
_blank_end(const char* text, size_t text_n, size_t i)
/* RETURN: the index of the first character at or after 'i' that is no
 *         blank.                                                           */
{
    while( i < text_n && (text[i] == ' ' || text[i] == '\t') ) ++i;
    return i;
}

static size_t
_gap_end(const char* text, size_t text_n, size_t i)
/* RETURN: the index of the first character at or after 'i' that is neither a
 *         blank nor foreign.                                               */
{
    while( 1 ) {
        size_t k = _foreign(text, text_n, i, NULL);
        if( k ) i += k;
        else if( i < text_n && (text[i] == ' ' || text[i] == '\t') ) ++i;
        else return i;
    }
}

static size_t
_foreign_index(const char* text, size_t i, size_t end)
/* RETURN: the index of the first foreign character in [i, end) that stands
 *         in no double quotes; 'end', none.                                */
{
    for(; i < end; ++i) {
        if( _foreign(text, end, i, NULL) ) return i;
        if( text[i] == '"' ) for(++i; i < end && text[i] != '"'; i += text[i] == '\\' ? 2 : 1) {}
    }
    return end;
}

static const char HWUCON_FOREIGN_TEXT[] = "U+%04X cannot stand outside quotes and comments: a blank is a space or a tab";

static void
_say_foreign(HwuconCursor* cursor, size_t i)
/* RETURN: nothing; the foreign character at 'i' of the line is a fault at its
 *         own place -- where the entry being read has named none on this line
 *         yet (README H-83).                                               */
{
    HwuconPosition at;
    unsigned       code = 0;
    if( cursor->foreign_line == cursor->i_line + 1 ) return;
    if( ! cursor->mute ) cursor->foreign_line = cursor->i_line + 1;
    at.line   = cursor->line_list[cursor->i_line].line;
    at.column = _column_at(&cursor->line_list[cursor->i_line], i);
    _foreign(cursor->text, cursor->text_n, i, &code);
    _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, at, HWUCON_FOREIGN_TEXT, code);
}

static int
_step_foreign(HwuconCursor* cursor)
/* RETURN: 1, a foreign character stood at the cursor, blanks before it passed
 *         over: it is named, and the cursor stands behind it, further ones
 *         and the blanks among them; 0, none did, the cursor stays.        */
{
    size_t k = _blank_end(cursor->text, cursor->text_n, cursor->i_col);
    if( cursor->i_line >= cursor->line_n || ! _foreign(cursor->text, cursor->text_n, k, NULL) ) return 0;
    _say_foreign(cursor, k);
    cursor->i_col = _gap_end(cursor->text, cursor->text_n, k);
    return 1;
}

static void
_strip_char(char* out, int c)
/* RETURN: nothing; 'out' holds the character -- empty for a blank, as
 *         Python's 'strip()' leaves it.                                    */
{
    if( ! c || _space_f(c) ) out[0] = '\0';
    else { out[0] = (char)c; out[1] = '\0'; }
}

static void
_skip_space(HwuconCursor* cursor)
/* RETURN: nothing; blanks and a comment on the current line are skipped.  */
{
    const char* text = cursor->text;
    size_t      n = cursor->text_n, i = cursor->i_col;
    while( i < n && (text[i] == ' ' || text[i] == '\t') ) ++i;
    cursor->i_col = i;
    if( i < n && (text[i] == '#' || (text[i] == '/' && i + 1 < n && text[i + 1] == '/')) )
        HwuconCursor_skip_line(cursor);
}

static void
_skip_blank(HwuconCursor* cursor)
/* RETURN: nothing; blanks, newlines, commas and comments are skipped.      */
{
    while( cursor->i_line < cursor->line_n ) {
        const char* text = cursor->text;
        size_t      n = cursor->text_n, i = cursor->i_col;
        int         c;
        while( i < n && (text[i] == ' ' || text[i] == '\t' || text[i] == ',') ) ++i;
        if( i >= n ) { HwuconCursor_skip_line(cursor); continue; }
        cursor->i_col = i;
        c = text[i];
        if( c == '#' || (c == '/' && i + 1 < n && text[i + 1] == '/') ) { HwuconCursor_skip_line(cursor); continue; }
        return;
    }
}

/* ------------------------------------------------------------ the numbers */
static size_t
_digit_run(const char* s, size_t i, size_t n)
/* RETURN: the length of '[0-9](?:_?[0-9])*' at 'i'; 0 where none.         */
{
    size_t k = i;
    if( k >= n || s[k] < '0' || s[k] > '9' ) return 0;
    ++k;
    while( 1 ) {
        if( k < n && s[k] >= '0' && s[k] <= '9' ) { ++k; continue; }
        if( k + 1 < n && s[k] == '_' && s[k + 1] >= '0' && s[k + 1] <= '9' ) { k += 2; continue; }
        break;
    }
    return k - i;
}

static int
_decimal_f(const char* s)
/* RETURN: 1 where 's' matches Python's '_DECIMAL_RE' whole.                */
{
    size_t n = strlen(s), i = 0, d;
    if( i < n && (s[i] == '+' || s[i] == '-') ) ++i;
    if( (d = _digit_run(s, i, n)) ) {
        i += d;
        if( i < n && s[i] == '.' ) { ++i; i += _digit_run(s, i, n); }
    } else if( i < n && s[i] == '.' && (d = _digit_run(s, i + 1, n)) ) {
        i += 1 + d;
    } else return 0;
    if( i < n && (s[i] == 'e' || s[i] == 'E') ) {
        size_t k = i + 1;
        if( k < n && (s[k] == '+' || s[k] == '-') ) ++k;
        if( ! (d = _digit_run(s, k, n)) ) return 0;
        i = k + d;
    }
    return i == n;
}

static int
_roman_group(const char* s, size_t i, int group);

static int
_roman_rest(const char* s, size_t i, int group)
/* RETURN: 1 where the groups from 'group' on match 's' from 'i' to its end. */
{ return group == 4 ? s[i] == '\0' : _roman_group(s, i, group); }

static int
_roman_group(const char* s, size_t i, int group)
/* RETURN: 1 where 'M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$'
 *         matches from group 'group' on -- with the regex's backtracking.  */
{
    static const char one[] = "MCXI", five[] = " DLV", ten[] = " MCX";
    int k, f;
    if( group == 0 ) {
        for(k = 3; k >= 0; --k) {
            int j, ok = 1;
            for(j = 0; j < k; ++j) if( s[i + (size_t)j] != 'M' ) { ok = 0; break; }
            if( ok && _roman_rest(s, i + (size_t)k, 1) ) return 1;
        }
        return 0;
    }
    if( s[i] == one[group] && s[i + 1] == ten[group] && _roman_rest(s, i + 2, group + 1) ) return 1;
    if( s[i] == one[group] && s[i + 1] == five[group] && _roman_rest(s, i + 2, group + 1) ) return 1;
    for(f = 1; f >= 0; --f) {
        size_t at = i;
        if( f ) { if( s[at] != five[group] ) continue; ++at; }
        for(k = 3; k >= 0; --k) {
            int j, ok = 1;
            for(j = 0; j < k; ++j) if( s[at + (size_t)j] != one[group] ) { ok = 0; break; }
            if( ok && _roman_rest(s, at + (size_t)k, group + 1) ) return 1;
        }
    }
    return 0;
}

static int
_roman(const char* text, long long* value)
/* RETURN: 1, '*value' the number the roman numeral spells; 0, the text is
 *         no roman numeral -- 'IIII' and 'VX' among them.                  */
{
    long long total = 0; int previous = 0;
    size_t    n = strlen(text), i;
    if( ! n || ! _roman_group(text, 0, 0) ) return 0;
    for(i = n; i > 0; --i) {
        int v = 0;
        switch( text[i - 1] ) {
        case 'I': v = 1; break;    case 'V': v = 5; break;   case 'X': v = 10; break;
        case 'L': v = 50; break;   case 'C': v = 100; break; case 'D': v = 500; break;
        case 'M': v = 1000; break;
        }
        total    = v < previous ? total - v : total + v;
        previous = v > previous ? v : previous;
    }
    *value = total;
    return 1;
}

static int
_without_helper(const char* text, const char* digit_set, char* out, size_t size)
/* RETURN: 1, 'out' holds the digits with every '_' removed; 0, the text
 *         carries no digit, a character no digit of the radix, or an '_'
 *         that separates nothing.                                         */
{
    size_t n = strlen(text), i, k = 0;
    if( ! n || text[0] == '_' || text[n - 1] == '_' || strstr(text, "__") ) return 0;
    for(i = 0; i < n; ++i) {
        if( text[i] == '_' ) continue;
        if( ! strchr(digit_set, text[i]) ) return 0;
        if( k + 1 < size ) out[k++] = text[i];
    }
    out[k] = '\0';
    return k > 0;
}

/* A NUMBER THAT NO VALUE HOLDS (intend/61): '_number' answers this kind and
 * '_range_text' says why.                                                  */
#define HWUCON_OUT_OF_RANGE ((HwuconValueKind)100)
enum { RANGE_SIGNED = 1, RANGE_BITS = 2, RANGE_FLOAT = 3 };

static char*
_range_text(char* buffer, size_t size, const char* raw, int why)
/* RETURN: 'buffer', the fault's message for a number out of range.          */
{
    if( why == RANGE_BITS )       snprintf(buffer, size, "'%s' has more than 64 bits", raw);
    else if( why == RANGE_FLOAT ) snprintf(buffer, size, "'%s' lies beyond the range of a float", raw);
    else snprintf(buffer, size, "'%s' lies beyond the 64-bit signed integers (%lld .. %lld)", raw, LLONG_MIN, LLONG_MAX);
    return buffer;
}

static HwuconValueKind
_number_why(const char* raw, long long* i_value, double* f_value, int* why)
/* RETURN: HWUCON_INT or HWUCON_FLOAT, the number the text spells, in whatever
 *         radix it spells it ('_' enters no value), in '*i_value' or
 *         '*f_value'; HWUCON_OUT_OF_RANGE, it spells one no value holds --
 *         '*why' says which end; HWUCON_NOT_A_TOKEN, it spells no number.   */
{
    const char* body = (raw[0] == '+' || raw[0] == '-') ? raw + 1 : raw;
    long long   sign = raw[0] == '-' ? -1 : 1;
    char        digit[4096];
    size_t      i, k;
    int         dummy;
    if( ! why ) why = &dummy;

    if( body[0] == '0' && (body[1] == 'r' || body[1] == 'R') ) {
        long long v;
        if( ! _roman(body + 2, &v) ) return HWUCON_NOT_A_TOKEN;
        *i_value = sign * v;
        return HWUCON_INT;
    }
    if( body[0] == '0' && body[1] && strchr("xXbBoO", body[1]) ) {
        int                radix = (body[1] == 'x' || body[1] == 'X') ? 16 : (body[1] == 'b' || body[1] == 'B') ? 2 : 8;
        const char*        set   = radix == 16 ? "0123456789abcdefABCDEF" : radix == 2 ? "01" : "01234567";
        unsigned long long v     = 0;
        if( ! _without_helper(body + 2, set, digit, sizeof(digit)) ) return HWUCON_NOT_A_TOKEN;
        long long pattern;
        for(i = 0; digit[i]; ++i) {
            int                c = digit[i];
            unsigned long long d = (unsigned long long)(c <= '9' ? c - '0' : (c | 0x20) - 'a' + 10);
            if( v > (ULLONG_MAX - d) / (unsigned long long)radix ) { *why = RANGE_BITS; return HWUCON_OUT_OF_RANGE; }
            v = v * (unsigned long long)radix + d;
        }
        /* A 64-BIT PATTERN, read in two's complement: 0xFFFF_FFFF_FFFF_FFFF is -1. */
        pattern = v <= (unsigned long long)LLONG_MAX ? (long long)v : -(long long)(ULLONG_MAX - v) - 1;
        if( sign < 0 && pattern == LLONG_MIN ) { *why = RANGE_SIGNED; return HWUCON_OUT_OF_RANGE; }
        *i_value = sign < 0 ? -pattern : pattern;
        return HWUCON_INT;
    }
    if( ! _decimal_f(raw) ) return HWUCON_NOT_A_TOKEN;
    for(i = 0, k = 0; raw[i] && k + 1 < sizeof(digit); ++i) if( raw[i] != '_' ) digit[k++] = raw[i];
    digit[k] = '\0';
    if( strpbrk(digit, ".eE") ) {
        *f_value = strtod(digit, NULL);
        if( isinf(*f_value) ) { *why = RANGE_FLOAT; return HWUCON_OUT_OF_RANGE; }
        return HWUCON_FLOAT;
    }
    errno    = 0;
    *i_value = strtoll(digit, NULL, 10);
    if( errno == ERANGE ) { *why = RANGE_SIGNED; return HWUCON_OUT_OF_RANGE; }
    return HWUCON_INT;
}

static HwuconValueKind
_number(const char* raw, long long* i_value, double* f_value)
/* RETURN: as '_number_why', the reason left unsaid.                        */
{ return _number_why(raw, i_value, f_value, NULL); }

static HwuconNode*
_interpret(const char* raw, HwuconPosition position, int* why)
/* RETURN: the scalar the bare text says -- null, a boolean, a number; NULL,
 *         the text is no bare token: an unquoted string, which this
 *         language has none of -- or, '*why' set, a number no value holds. */
{
    HwuconNode*        node;
    long long          i_value; double f_value;
    HwuconValueKind    kind;
    if( ! strcmp(raw, "null") ) return _scalar(HWUCON_NULL, position);
    if( ! strcmp(raw, "true") )  { node = _scalar(HWUCON_BOOL, position); node->value.b = 1; return node; }
    if( ! strcmp(raw, "false") ) { node = _scalar(HWUCON_BOOL, position); node->value.b = 0; return node; }
    *why = 0;
    kind = _number_why(raw, &i_value, &f_value, why);
    if( kind == HWUCON_NOT_A_TOKEN || kind == HWUCON_OUT_OF_RANGE ) return NULL;
    node = _scalar(kind, position);
    if( kind == HWUCON_INT ) node->value.i = i_value; else node->value.f = f_value;
    return node;
}

/* ---------------------------------------------------------------- strings */
static size_t
_utf8_length(const char* text, size_t n, size_t i)
/* RETURN: the bytes of the character beginning at 'i' (one where the text
 *         is no UTF-8 there): Python counts characters, not bytes.        */
{
    unsigned char c = (unsigned char)text[i];
    size_t        k = c >= 0xF0 ? 4 : c >= 0xE0 ? 3 : c >= 0xC0 ? 2 : 1;
    return i + k <= n ? k : 1;
}

char*
Hwucon_cleandoc(const char* text)
/* RETURN: a new text, 'text' laid out as Python 3.13's 'inspect.cleandoc':
 *         tabs expanded, the blank indentation common to the lines after
 *         the first removed, the first line's leading blanks removed, empty
 *         lines at both ends dropped.                                      */
{
    size_t  n = 0, line_n = 1, i, k, column = 0, margin = (size_t)-1, first, last;
    char*   expanded;
    char**  line;
    char*   result;
    for(i = 0; text[i]; ++i) n += text[i] == '\t' ? 8 : 1;
    expanded = malloc(n + 1);
    for(i = 0, k = 0; text[i]; ++i) {
        if( text[i] == '\t' ) { do { expanded[k++] = ' '; ++column; } while( column % 8 ); }
        else { expanded[k++] = text[i]; column = (text[i] == '\n' || text[i] == '\r') ? 0 : column + 1; }
        if( text[i] == '\n' ) ++line_n;
    }
    expanded[k] = '\0';
    line = malloc(line_n * sizeof(char*));
    line[0] = expanded;
    for(i = 0, k = 1; expanded[i]; ++i) if( expanded[i] == '\n' ) { expanded[i] = '\0'; line[k++] = expanded + i + 1; }
    for(i = 1; i < line_n; ++i) {
        size_t indent = strspn(line[i], " ");
        if( line[i][indent] && indent < margin ) margin = indent;
    }
    line[0] += strspn(line[0], " ");
    if( margin != (size_t)-1 )
        for(i = 1; i < line_n; ++i) { size_t len = strlen(line[i]); line[i] += len < margin ? len : margin; }
    last = line_n;
    while( last && ! *line[last - 1] ) --last;
    first = 0;
    while( first < last && ! *line[first] ) ++first;
    for(i = first, n = 0; i < last; ++i) n += strlen(line[i]) + 1;
    result = malloc(n + 1); result[0] = '\0';
    for(i = first, k = 0; i < last; ++i) {
        size_t len = strlen(line[i]);
        memcpy(result + k, line[i], len); k += len;
        if( i + 1 < last ) result[k++] = '\n';
    }
    result[k] = '\0';
    free(line); free(expanded);
    return result;
}

static char*
_parse_triple_quoted(HwuconCursor* cursor)
/* RETURN: a new text, the one between three double quotes and the next
 *         three, AS WRITTEN and laid out by 'Hwucon_cleandoc'; NULL, no
 *         closing three quotes stand before the end (fault recorded).     */
{
    HwuconPosition begin = HwuconCursor_position(cursor);
    char*         joined = malloc(1);
    size_t        joined_n = 0, piece_n = 0;
    joined[0] = '\0';
    HwuconCursor_skip(cursor, 3);
    while( ! HwuconCursor_at_end(cursor) ) {
        const char* text  = cursor->text;
        size_t      from  = cursor->i_col < cursor->text_n ? cursor->i_col : cursor->text_n;
        const char* end   = strstr(text + from, "\"\"\"");
        size_t      piece = end ? (size_t)(end - text) - from : cursor->text_n - from;
        joined = realloc(joined, joined_n + piece + 2);
        if( piece_n++ ) joined[joined_n++] = '\n';
        memcpy(joined + joined_n, text + from, piece); joined_n += piece;
        joined[joined_n] = '\0';
        if( end ) {
            char* result;
            cursor->i_col = (size_t)(end - text) + 3;
            result = Hwucon_cleandoc(joined);
            free(joined);
            return result;
        }
        HwuconCursor_skip_line(cursor);
    }
    free(joined);
    _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, begin,
           "unterminated triple-quoted string: closing '\"\"\"' missing");
    return NULL;
}

static long
_reference_end(const char* text, size_t n, size_t i)
/* RETURN: the index of the '}' that closes the '{' at 'i'. Inside the braces
 *         a double quote opens a KEY in quotes, which runs to its own closing
 *         quote (an escaped one inside it is no end); -1, the brace, or the
 *         key in quotes, never closes.                                     */
{
    size_t k = i + 1;
    if( k < n && text[k] == '"' ) {
        ++k;
        while( k < n && text[k] != '"' ) k += text[k] == '\\' ? 2 : 1;
        if( k >= n ) return -1;
        ++k;
    }
    while( k < n && text[k] != '}' ) {
        if( text[k] == '"' ) return -1;
        ++k;
    }
    return k < n ? (long)k : -1;
}

static char*
_parse_quoted_reference(HwuconCursor* cursor, int reference_f)
/* RETURN: a new text, the string's content with escapes resolved -- with
 *         'reference_f' (a template) what stands between '{' and its '}' AS
 *         WRITTEN: there a double quote opens a key and ends no string
 *         (intend/61, ruled 2026-12-19); NULL, the string is unterminated at
 *         its line's end, or holds a backslash that is no escape (fault
 *         recorded; the cursor stands behind the closing quote).          */
{
    HwuconPosition begin = HwuconCursor_position(cursor);
    const char*   text  = cursor->text;
    size_t        n = cursor->text_n, i = cursor->i_col + 1, k = 0;
    char*         piece = malloc(n + 1);
    int           faulty_f = 0;
    while( 1 ) {
        int c;
        if( i >= n ) {
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, begin, "unterminated string");
            cursor->i_col = i;
            free(piece);
            return NULL;
        }
        c = (unsigned char)text[i];
        if( c == '"' ) {
            cursor->i_col = i + 1; piece[k] = '\0';
            if( faulty_f ) { free(piece); return NULL; }
            return piece;
        }
        if( c == '\\' && i + 1 < n ) {
            int e = (unsigned char)text[i + 1];
            if( e == 'n' || e == 't' || e == '"' || e == '\\' ) {
                piece[k++] = e == 'n' ? '\n' : e == 't' ? '\t' : (char)e;
            } else {
                /* NO ESCAPE: '\q', '\u00e9', 'C:\data' (intend/61 #1).     */
                HwuconPosition at;
                at.line   = cursor->line_list[cursor->i_line].line;
                at.column = _column_at(&cursor->line_list[cursor->i_line], i);
                size_t u = _utf8_length(text, n, i + 1);
                _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, at,
                       "'\\%.*s' is no escape; a backslash is written '\\\\'", (int)u, text + i + 1);
                faulty_f = 1;
                i += u - 1;
            }
            i += 2;
        } else if( c == '\\' ) {
            i += 1;                                /* at the line's end: unterminated */
        } else if( c == '{' && reference_f && ! (i + 1 < n && text[i + 1] == '{') ) {
            long end = _reference_end(text, n, i);
            if( end == -1 ) {
                /* NOTHING BEHIND IT CAN BE TOLD from the string any more:
                 * said once, and the line is left.                         */
                HwuconPosition at;
                at.line   = cursor->line_list[cursor->i_line].line;
                at.column = _column_at(&cursor->line_list[cursor->i_line], i);
                _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, at, "'{' opens no name: '}' missing; a brace is written '{{'");
                cursor->i_col = n;
                free(piece);
                return NULL;
            }
            memcpy(piece + k, text + i, (size_t)end + 1 - i); k += (size_t)end + 1 - i;
            i = (size_t)end + 1;
        } else if( c == '{' && reference_f ) {
            piece[k++] = '{'; piece[k++] = '{'; i += 2;
        } else { piece[k++] = (char)c; i += 1; }
    }
}

static char*
_parse_quoted(HwuconCursor* cursor)
/* RETURN: as '_parse_quoted_reference', no template's braces known.        */
{ return _parse_quoted_reference(cursor, 0); }

/* ----------------------------------------------------------------- values */

static int
_operator_run_f(const char* text, size_t n)
/* RETURN: 1, the 'n' characters are operator signs alone -- no key.        */
{
    size_t i;
    if( ! n ) return 0;
    for(i = 0; i < n; ++i) if( ! strchr("+-*/!%&|^~<>=", text[i]) ) return 0;
    return 1;
}

static char*
_what_it_is(const char* text, size_t n, char* buffer, size_t size)
/* RETURN: 'buffer', the text named as what it is where a key was expected:
 *         "the operator '-'", "the delimiter ':'", "the template sign '$'",
 *         or the text in quotes alone.                                     */
{
    size_t i, delimiter_f = n > 0;
    for(i = 0; i < n; ++i) if( ! strchr(",:;[]{}()", text[i]) ) delimiter_f = 0;
    if( n == 1 && text[0] == '$' )    snprintf(buffer, size, "the template sign '$'");
    else if( _operator_run_f(text, n) ) snprintf(buffer, size, "the operator '%.*s'", (int)n, text);
    else if( delimiter_f )             snprintf(buffer, size, "the delimiter '%.*s'", (int)n, text);
    else                               snprintf(buffer, size, "'%.*s'", (int)n, text);
    return buffer;
}

static char*
_parse_key(HwuconCursor* cursor)
/* RETURN: a new text, the key; NULL, no key stands here (fault recorded). A
 *         bare key is HOCON's unquoted text; a key in quotes is one key.  */
{
    size_t n;
    char*  key;
    if( HwuconCursor_peek(cursor, 0) == '"' ) {
        HwuconPosition begin = HwuconCursor_position(cursor);
        if( HwuconCursor_peek(cursor, 1) == '"' && HwuconCursor_peek(cursor, 2) == '"' ) {
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, begin,
                   "a text of several lines is no key: a key stands in one pair of double quotes");
            return NULL;
        }
        key = _parse_quoted(cursor);
        if( key && ! *key ) {
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, begin, "a key is not empty");
            free(key);
            return NULL;
        }
        return key;
    }
    n = cursor->i_col < cursor->text_n ? _bare_key_length(cursor->text, cursor->text_n, cursor->i_col) : 0;
    if( ! n ) {
        char found[2], what[64];
        _strip_char(found, HwuconCursor_peek(cursor, 0));
        _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, HwuconCursor_position(cursor), "expected a key, found %s",
               _what_it_is(found, strlen(found), what, sizeof(what)));
        return NULL;
    }
    if( _operator_run_f(cursor->text + cursor->i_col, n) || (n == 1 && cursor->text[cursor->i_col] == '$') ) {
        char  what[4096];
        _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, HwuconCursor_position(cursor), "expected a key, found %s",
               _what_it_is(cursor->text + cursor->i_col, n, what, sizeof(what)));
        return NULL;
    }
    key = _copy_n(cursor->text + cursor->i_col, n);
    HwuconCursor_skip(cursor, n);
    return key;
}

static HwuconNode*
_parse_bare(HwuconCursor* cursor, HwuconPosition position, int in_list_f)
/* RETURN: the scalar of the bare token here -- a boolean, a number, a
 *         spelling of nothing; NULL, the token is none of those (fault
 *         recorded): a string value is written in double quotes.          */
{
    const char* text = cursor->text;
    size_t      n    = cursor->text_n;
    size_t      at   = cursor->i_col < n ? cursor->i_col : n;
    size_t      raw_n = _token_length(text, n, at);
    char*       raw  = _copy_n(text + at, raw_n);
    char*       cut;
    size_t      begin;
    HwuconNode*  node;

    /* A SIGN STANDING APART from its digits: '- 0.12'. */
    if( ! strcmp(raw, "+") || ! strcmp(raw, "-") ) {
        size_t    from    = _blank_end(text, n, at + 1);
        size_t    after_n = _token_length(text, n, from);
        long long i_value; double f_value;
        if( after_n ) {
            char* after = _copy_n(text + from, after_n);
            /* The two must make ONE number: '- -1.5e3' does not (python hwucon). */
            char* both = malloc(after_n + 2);
            int   one_f;
            both[0] = raw[0]; memcpy(both + 1, after, after_n + 1);
            one_f = _number(both, &i_value, &f_value) != HWUCON_NOT_A_TOKEN;
            free(both);
            if( one_f && _number(after, &i_value, &f_value) != HWUCON_NOT_A_TOKEN ) {
                char*          joined = malloc(after_n + 2);
                HwuconValueKind kind;
                joined[0] = raw[0]; memcpy(joined + 1, after, after_n + 1);
                int why = 0;
                cursor->i_col = from + after_n;
                kind = _number_why(joined, &i_value, &f_value, &why);
                if( kind == HWUCON_OUT_OF_RANGE ) {
                    char message[4200];
                    _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, position, "%s",
                           _range_text(message, sizeof(message), joined, why));
                    free(joined); free(after); free(raw);
                    return NULL;
                }
                node = _scalar(kind, position);
                if( kind == HWUCON_INT ) node->value.i = i_value; else if( kind == HWUCON_FLOAT ) node->value.f = f_value;
                free(joined); free(after); free(raw);
                return node;
            }
            free(after);
        }
    }
    if( ! strncmp(raw, "${", 2) ) {
        _fault(cursor->fault, HWUCON_REFUSED, cursor->file, HwuconCursor_position(cursor),
               "substitutions '${...}' do not exist here");
        HwuconCursor_skip_entry(cursor, "}]");
        free(raw);
        return NULL;
    }
    if( (cut = strstr(raw, "//")) ) *cut = '\0';
    begin = cursor->i_col;
    HwuconCursor_skip(cursor, strlen(raw));
    if( ! *raw ) {
        /* NO VALUE STANDS HERE, in a list or behind a key: an empty value is
         * no 'null' (python hwucon, 2026-12-20).                        */
        char found = (char)HwuconCursor_peek(cursor, 0), what[64];
        free(raw);
        _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, position, "expected a value, found %s",
               _what_it_is(&found, 1, what, sizeof(what)));
        HwuconCursor_skip_unquoted(cursor);
        return NULL;
    }
    {
        /* WORDS THAT ARE NO VALUE ANY MORE (intend/61 o-10, ruled 2026-12-19):
         * 'yes' and 'no' -- the Norway problem -- and the other spellings of
         * nothing, each refused with its remedy.                           */
        static const char* retired[][2] = { { "yes", "true" }, { "no", "false" }, { "nil", "null" },
                                            { "none", "null" }, { "nihil", "null" } };
        size_t r;
        for(r = 0; r < sizeof(retired) / sizeof(retired[0]); ++r) {
            if( strcmp(raw, retired[r][0]) ) continue;
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, position, "'%s' is no value here: write %s", raw, retired[r][1]);
            free(raw);
            HwuconCursor_skip_unquoted(cursor);
            return NULL;
        }
    }
    {
        int why = 0;
        if( ! (node = _interpret(raw, position, &why)) ) {
            char   message[4200];
            size_t at;
            HwuconCursor_skip_unquoted(cursor);
            if( why ) _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, position, "%s",
                             _range_text(message, sizeof(message), raw, why));
            else if( (at = _foreign_index(text, begin, cursor->i_col)) != cursor->i_col )
                _say_foreign(cursor, at);
            else {
                /* WHAT HOCON READS AS ONE UNQUOTED STRING is one fault, named
                 * whole: 'a: xx 1' -- "xx 1".                               */
                size_t end = cursor->i_col;
                while( end > begin && (text[end - 1] == ' ' || text[end - 1] == '\t') ) --end;
                _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, position, "a string is written in double quotes: \"%.*s\"",
                       (int)(end - begin), text + begin);
            }
        }
    }
    free(raw);
    return node;
}

/* ------------------------------------------- '$"..."' and '!{ ... }' (intend/61) */
/* WHAT STANDS BETWEEN THE BRACES OF A REFERENCE: 'shown' as written (quotes
 * included), 'path' the keys it names, outermost first -- one for a key in
 * quotes, one per dot-parted name of a bare one.                           */
typedef struct { char* shown; char** path; size_t path_n; } HwuconName;

static void
HwuconName_free(HwuconName* self)
{
    size_t i;
    for(i = 0; i < self->path_n; ++i) free(self->path[i]);
    free(self->path); free(self->shown);
    self->path = NULL; self->shown = NULL; self->path_n = 0;
}

static char*
HwuconName_key(const HwuconName* self, char* buffer, size_t size)
/* RETURN: 'buffer', the key the name stands for, as a fault says it: the
 *         path joined by dots.                                             */
{
    size_t i, k = 0;
    buffer[0] = '\0';
    for(i = 0; i < self->path_n; ++i)
        k += (size_t)snprintf(buffer + k, k < size ? size - k : 0, "%s%s", i ? "." : "", self->path[i]);
    return buffer;
}

static HwuconEntry*
_member(const HwuconNode* object, const char* name)
/* RETURN: the member 'name' of 'object': an entry of it first, then a key of
 *         its 'given { }' block; NULL, neither.                          */
{
    HwuconEntry* entry = HwuconNode_get((HwuconNode*)object, name);
    if( ! entry && object->private_keys ) entry = HwuconNode_get(object->private_keys, name);
    return entry;
}

static const HwuconNode*
_lookup(const HwuconName* name, const HwuconScope* scope)
/* RETURN: the value of the key the name stands for, stated ABOVE this place,
 *         looked up from the innermost object outwards -- THE FIRST NAME
 *         decides where the path begins, the rest is followed from there,
 *         member by member; in a section's entry '{key}' of its own key is
 *         the GENERAL value; NULL, none stands above, in this file.        */
{
    for(; scope; scope = scope->outer) {
        HwuconEntry* entry;
        size_t      k;
        if( scope->self_key ) {
            if( name->path_n == 1 && ! strcmp(name->path[0], scope->self_key) ) return scope->object;
            continue;
        }
        entry = _member(scope->object, name->path[0]);
        if( ! entry ) continue;
        for(k = 1; k < name->path_n; ++k) {
            if( entry->node->kind != HWUCON_OBJECT ) return NULL;
            if( ! (entry = _member(entry->node, name->path[k])) ) return NULL;
        }
        return entry->node;
    }
    return NULL;
}

static const char*
_nor_handed(const HwuconCursor* cursor)
/* RETURN: what the fault of a name not found adds where symbol tables are
 *         handed in; "", else.                                             */
{ return cursor->handed_f ? ", nor in the symbol tables handed in" : ""; }

static const char*
_kind_text(const HwuconNode* node)
/* RETURN: what a node holds, as a fault names it.                          */
{
    if( node->kind == HWUCON_OBJECT ) return "an object";
    if( node->kind == HWUCON_LIST )   return "a list";
    switch( node->value_kind ) {
    case HWUCON_NULL:  return "nothing";
    case HWUCON_BOOL:  return "a boolean";
    case HWUCON_INT:  return "an integer";
    case HWUCON_FLOAT: return "a float";
    default:          return "a string";
    }
}

/* One line's part of an expression that spans lines: it begins at index 'at'
 * of the joined text, at 'line' and 'column' (1-based) of the file.        */
typedef struct { size_t at; int line; int column; } HwuconPiece;

typedef struct { HwuconCursor* cursor; const char* text; int line; int column; int raw_f; HwuconPosition begin;
                 const HwuconPiece* piece; size_t piece_n; } HwuconPlace;

static HwuconPosition
_place_of(const HwuconPlace* place, size_t i)
/* RETURN: the file position of index 'i' of a template's or expression's
 *         text; its beginning where the text is not placed by index.      */
{
    HwuconPosition p = place->begin;
    if( place->piece_n ) {
        size_t k = place->piece_n - 1;
        while( k > 0 && place->piece[k].at > i ) --k;
        p.line = place->piece[k].line; p.column = place->piece[k].column
            + _code_point_n(place->text + place->piece[k].at, i - place->piece[k].at);
    }
    else if( place->raw_f ) { p.line = place->line; p.column = place->column + _code_point_n(place->text, i); }
    return p;
}

static char*
_unescaped(const char* text, size_t n)
/* RETURN: a new text, 'text' with a string's escapes resolved; NULL, it holds
 *         a backslash that is no escape, or a double quote not escaped.    */
{
    char*  out = malloc(n + 1);
    size_t k = 0, j = 0;
    while( k < n ) {
        int c = (unsigned char)text[k];
        if( c == '"' ) { free(out); return NULL; }
        if( c != '\\' ) { out[j++] = (char)c; ++k; continue; }
        if( k + 1 >= n || ! strchr("nt\"\\", text[k + 1]) ) { free(out); return NULL; }
        out[j++] = text[k + 1] == 'n' ? '\n' : text[k + 1] == 't' ? '\t' : text[k + 1];
        k += 2;
    }
    out[j] = '\0';
    return out;
}

static int
_name_at(const char* text, size_t n, size_t i, const HwuconPlace* place, HwuconName* name, size_t* next)
/* RETURN: 1, '*name' the key named between '{' at 'i' and its '}'; 0, none
 *         stands there (fault recorded). '*next' is the index behind the
 *         closing '}', or 'n' where it never closes. A NAME IS A KEY,
 *         WRITTEN AS A KEY IS WRITTEN, AND NOTHING ELSE (intend/61, ruled
 *         2026-12-18 and -19): bare, as a bare key is -- a blank inside it
 *         belongs to it, a dot parts a path -- or in double quotes, with a
 *         string's escapes.                                               */
{
    long        end = _reference_end(text, n, i);
    const char* shown;
    size_t      shown_n;
    name->shown = NULL; name->path = NULL; name->path_n = 0;
    if( end == -1 ) {
        _fault(place->cursor->fault, HWUCON_SYNTAX, place->cursor->file, _place_of(place, i),
               "'{' opens no name: '}' missing; a brace is written '{{'");
        *next = n;
        return 0;
    }
    shown   = text + i + 1;
    shown_n = (size_t)end - i - 1;
    *next   = (size_t)end + 1;
    {
        size_t   k    = _foreign_index(text, i + 1, (size_t)end);
        unsigned code = 0;
        if( k != (size_t)end ) {
            _foreign(text, n, k, &code);
            _fault(place->cursor->fault, HWUCON_SYNTAX, place->cursor->file, _place_of(place, k), HWUCON_FOREIGN_TEXT, code);
            return 0;
        }
    }
    if( shown_n >= 2 && shown[0] == '"' && shown[shown_n - 1] == '"' ) {
        char* key = _unescaped(shown + 1, shown_n - 2);
        if( key && *key ) {
            name->path = malloc(sizeof(char*)); name->path[0] = key; name->path_n = 1;
        } else free(key);
    } else if( shown_n && shown[0] != ' ' && shown[0] != '\t'
               && _bare_key_length(shown, shown_n, 0) == shown_n && ! _operator_run_f(shown, shown_n) ) {
        size_t from = 0, k, part_n = 1, ok = 1;
        for(k = 0; k < shown_n; ++k) if( shown[k] == '.' ) ++part_n;
        name->path = calloc(part_n, sizeof(char*));
        for(k = 0; k <= shown_n; ++k) {
            if( k < shown_n && shown[k] != '.' ) continue;
            if( k == from ) ok = 0;
            name->path[name->path_n++] = _copy_n(shown + from, k - from);
            from = k + 1;
        }
        if( ! ok ) { size_t m; for(m = 0; m < name->path_n; ++m) free(name->path[m]); free(name->path); name->path = NULL; name->path_n = 0; }
    }
    if( ! name->path_n ) {
        _fault(place->cursor->fault, HWUCON_SYNTAX, place->cursor->file, _place_of(place, i),
               "'{%.*s}' names no key: between the braces stands a key and nothing else", (int)shown_n, shown);
        free(name->path); name->path = NULL;
        return 0;
    }
    name->shown = _copy_n(shown, shown_n);
    return 1;
}

static HwuconNode*
_parse_template(HwuconCursor* cursor, HwuconPosition position, const HwuconScope* scope)
/* RETURN: the string '$"..."' or '$\"\"\"...\"\"\"' spells, every '{name}'
 *         replaced by the STRING the key 'name' holds above; NULL, faulty
 *         (fault recorded). The text is read as its plain form reads it,
 *         the names are filled in after; '{{' and '}}' are one brace.      */
{
    size_t     begin_line = cursor->i_line, begin_col = cursor->i_col, before = cursor->fault->n;
    char*      text;
    HwuconPlace place;
    char*      out;
    size_t     n, i = 0, k = 0, out_capacity;
    int        faulty_f = 0;
    place.cursor = cursor; place.begin = position; place.raw_f = 0; place.piece = NULL; place.piece_n = 0;
    place.line   = cursor->line_list[begin_line].line;
    place.column = _column_at(&cursor->line_list[begin_line], begin_col) + 2;
    HwuconCursor_skip(cursor, 1);                                  /* the '$' */
    if( HwuconCursor_peek(cursor, 1) == '"' && HwuconCursor_peek(cursor, 2) == '"' ) {
        text = _parse_triple_quoted(cursor);
    } else {
        text = _parse_quoted_reference(cursor, 1);
        place.raw_f = text && cursor->fault->n == before && cursor->i_line == begin_line
                      && cursor->i_col - begin_col - 3 == strlen(text);
    }
    if( ! text ) return NULL;
    place.text   = text;
    n            = strlen(text);
    out_capacity = n + 1;
    out          = malloc(out_capacity);
    while( i < n ) {
        int c = (unsigned char)text[i];
        if( c == '{' && i + 1 < n && text[i + 1] == '{' ) { out[k++] = '{'; i += 2; continue; }
        if( c == '}' && i + 1 < n && text[i + 1] == '}' ) { out[k++] = '}'; i += 2; continue; }
        if( c == '}' ) {
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, _place_of(&place, i), "a lone '}': a brace is written '}}'");
            faulty_f = 1; i += 1; continue;
        }
        if( c != '{' ) { out[k++] = (char)c; i += 1; continue; }
        {
            size_t           next = 0;
            const HwuconNode* node;
            HwuconName       name;
            char             key[4096];
            if( ! _name_at(text, n, i, &place, &name, &next) ) { faulty_f = 1; i = next; continue; }
            node = _lookup(&name, scope);
            if( ! node ) {
                _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, _place_of(&place, i),
                       "'{%s}': no key '%s' stands above, in this file%s", name.shown, HwuconName_key(&name, key, sizeof(key)),
                       _nor_handed(cursor));
                faulty_f = 1;
            } else if( node->kind != HWUCON_SCALAR || node->value_kind != HWUCON_STR ) {
                _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, _place_of(&place, i),
                       "'{%s}' holds %s; a template fills in strings only", name.shown, _kind_text(node));
                faulty_f = 1;
            } else {
                size_t v = strlen(node->value.s);
                out_capacity += v;
                out = realloc(out, out_capacity);
                memcpy(out + k, node->value.s, v); k += v;
            }
            HwuconName_free(&name);
            i = next;
        }
    }
    out[k] = '\0';
    free(text);
    if( faulty_f ) { free(out); return NULL; }
    {
        HwuconNode* node = _scalar(HWUCON_STR, position);
        node->value.s = out;
        return node;
    }
}

typedef struct {
    const char*        text;
    size_t             n, i;
    const HwuconScope*  scope;
    HwuconPlace        place;
    int                faulty_f;
} HwuconDerived;

static int
_derived_fault(HwuconDerived* self, size_t i, const char* format, ...)
/* RETURN: 0; the expression's first fault recorded; where a foreign
 *         character stands at 'i', that is the fault (README H-83).        */
{
    unsigned code;
    if( ! self->faulty_f && _foreign(self->text, self->n, i, &code) ) {
        _fault(self->place.cursor->fault, HWUCON_SYNTAX, self->place.cursor->file, _place_of(&self->place, i),
               HWUCON_FOREIGN_TEXT, code);
        self->faulty_f = 1;
    }
    if( ! self->faulty_f ) {
        char    message[4200];
        va_list arg;
        va_start(arg, format); vsnprintf(message, sizeof(message), format, arg); va_end(arg);
        _fault(self->place.cursor->fault, HWUCON_SYNTAX, self->place.cursor->file, _place_of(&self->place, i), "%s", message);
    }
    self->faulty_f = 1;
    return 0;
}

static void
_derived_blank(HwuconDerived* self)
{ while( self->i < self->n && (self->text[self->i] == ' ' || self->text[self->i] == '\t' || self->text[self->i] == '\n') ) self->i += 1; }

static int
_derived_unexpected(HwuconDerived* self)
/* RETURN: 0; the character here has no place (fault recorded).             */
{
    if( self->i >= self->n ) return _derived_fault(self, self->i, "the expression ends too early");
    if( self->text[self->i] == '/' ) return _derived_fault(self, self->i, "'/' does not exist here: there is no division");
    return _derived_fault(self, self->i, "'%.*s' has no place in an expression",
                          (int)_utf8_length(self->text, self->n, self->i), self->text + self->i);
}

static int
_derived_checked(HwuconDerived* self, size_t i, int overflow_f, long long value, long long* out)
/* RETURN: 1, '*out' = 'value'; 0, the step left 64-bit signed.             */
{
    if( overflow_f ) return _derived_fault(self, i, "the expression leaves the 64-bit signed integers (%lld .. %lld)", LLONG_MIN, LLONG_MAX);
    *out = value;
    return 1;
}

static int
_mul_overflow_f(long long a, long long b)
/* RETURN: 1, 'a * b' leaves 64-bit signed.                                 */
{
    if( ! a || ! b ) return 0;
    if( a > 0 ) return b > 0 ? a > LLONG_MAX / b : b < LLONG_MIN / a;
    return b > 0 ? a < LLONG_MIN / b : a != 0 && b < LLONG_MAX / a;
}

static int
_derived_leaf(HwuconDerived* self, long long* value)
/* RETURN: 1, '*value' the factor here that is no sign and no '(' -- a
 *         '{name}' or an integer literal; 0, faulty (fault recorded).       */
{
    size_t i = self->i;
    int    c = (unsigned char)self->text[i];
    if( c == '{' ) {
        size_t           next = 0;
        const HwuconNode* node;
        HwuconName       name;
        char             key[4096];
        int              ok = _name_at(self->text, self->n, i, &self->place, &name, &next);
        self->i = next;
        if( ! ok ) { self->faulty_f = 1; return 0; }
        node = _lookup(&name, self->scope);
        if( ! node ) {
            _derived_fault(self, i, "'{%s}': no key '%s' stands above, in this file%s", name.shown,
                           HwuconName_key(&name, key, sizeof(key)), _nor_handed(self->place.cursor));
            HwuconName_free(&name);
            return 0;
        }
        if( node->kind != HWUCON_SCALAR || node->value_kind != HWUCON_INT ) {
            _derived_fault(self, i, "'{%s}' holds %s; an expression computes with integers only", name.shown, _kind_text(node));
            HwuconName_free(&name);
            return 0;
        }
        HwuconName_free(&name);
        *value = node->value.i;
        return 1;
    }
    {
        size_t         end = i;
        char*          raw;
        long long      i_value; double f_value;
        int            why = 0;
        HwuconValueKind kind;
        while( end < self->n && (isalnum((unsigned char)self->text[end]) || self->text[end] == '_' || self->text[end] == '.') ) ++end;
        if( end == i ) return _derived_unexpected(self);
        raw     = _copy_n(self->text + i, end - i);
        self->i = end;
        kind    = _number_why(raw, &i_value, &f_value, &why);
        if( kind == HWUCON_NOT_A_TOKEN )  { _derived_fault(self, i, "'%s' is no integer", raw); free(raw); return 0; }
        if( kind == HWUCON_OUT_OF_RANGE ) {
            char message[4200];
            _derived_fault(self, i, "%s", _range_text(message, sizeof(message), raw, why));
            free(raw); return 0;
        }
        if( kind == HWUCON_FLOAT ) { _derived_fault(self, i, "'%s' is a float; an expression computes with integers only", raw); free(raw); return 0; }
        free(raw);
        *value = i_value;
        return 1;
    }
}

/* THE EXPRESSION KEEPS ITS OWN STACK (python hwucon, ruled 2026-12-20):
 * one frame per rule the descent would call -- a sum, a product, a sign, a
 * bracket -- on the heap, so that brackets nest as deep as memory allows.
 * The order of the steps, and so the fault said first, is the descent's.  */
typedef enum { HWUCON_D_SUM, HWUCON_D_PRODUCT, HWUCON_D_SIGN, HWUCON_D_BRACKET } HwuconDerivedRule;
typedef struct { HwuconDerivedRule rule; int phase, sign; size_t i; long long value; } HwuconDerivedFrame;

static void
_derived_push(HwuconDerivedFrame** stack, size_t* n, size_t* size, HwuconDerivedRule rule, int sign, size_t i)
/* RETURN: nothing; a fresh frame of 'rule' on top of the stack.            */
{
    if( *n == *size ) { *size = *size ? 2 * *size : 16; *stack = realloc(*stack, *size * sizeof(**stack)); }
    (*stack)[*n].rule = rule; (*stack)[*n].phase = 0; (*stack)[*n].sign = sign; (*stack)[*n].i = i; (*stack)[*n].value = 0;
    *n += 1;
}

static int
_derived_expression(HwuconDerived* self, long long* out)
/* RETURN: 1, '*out' a sum of terms; 0, faulty (one fault recorded).         */
{
    HwuconDerivedFrame* stack = NULL;
    size_t             n = 0, size = 0;
    long long          v = 0;         /* what the frame that ended computed */
    int                ok = 1;
    _derived_push(&stack, &n, &size, HWUCON_D_SUM, 0, 0);
    while( n && ok ) {
        HwuconDerivedFrame* f = &stack[n - 1];
        switch( f->rule ) {
        case HWUCON_D_SUM:
        case HWUCON_D_PRODUCT: {
            int product_f = f->rule == HWUCON_D_PRODUCT;
            if( f->phase == 0 ) {                     /* its first operand */
                f->phase = 1;
                if( product_f ) {
                    /* A FACTOR: signs and brackets open frames, else a leaf. */
                    goto factor;
                }
                _derived_push(&stack, &n, &size, HWUCON_D_PRODUCT, 0, 0);
                break;
            }
            if( f->phase == 1 ) f->value = v;         /* the first operand  */
            else if( product_f ) {
                int overflow_f = _mul_overflow_f(f->value, v);
                if( ! (ok = _derived_checked(self, f->i, overflow_f, overflow_f ? 0 : f->value * v, &f->value)) ) break;
            } else {
                int overflow_f = f->sign == '+' ? ((v > 0 && f->value > LLONG_MAX - v) || (v < 0 && f->value < LLONG_MIN - v))
                                                : ((v < 0 && f->value > LLONG_MAX + v) || (v > 0 && f->value < LLONG_MIN + v));
                if( ! (ok = _derived_checked(self, f->i, overflow_f,
                                             overflow_f ? 0 : f->sign == '+' ? f->value + v : f->value - v, &f->value)) ) break;
            }
            _derived_blank(self);
            if( self->i >= self->n
                || (product_f ? self->text[self->i] != '*'
                              : self->text[self->i] != '+' && self->text[self->i] != '-') ) {
                v = f->value; n -= 1;                 /* it ends            */
                break;
            }
            f->i = self->i; f->sign = self->text[self->i]; self->i += 1; f->phase = 2;
            if( product_f ) goto factor;
            _derived_push(&stack, &n, &size, HWUCON_D_PRODUCT, 0, 0);
            break;
        }
        case HWUCON_D_SIGN:                           /* its factor ended   */
            n -= 1;
            if( f->sign == '-' ) ok = _derived_checked(self, f->i, v == LLONG_MIN, v == LLONG_MIN ? 0 : -v, &v);
            break;
        case HWUCON_D_BRACKET:                        /* its sum ended      */
            n -= 1;
            _derived_blank(self);
            if( self->i >= self->n || self->text[self->i] != ')' )
                ok = _derived_fault(self, self->i, "'(' is not closed: ')' missing");
            else
                self->i += 1;
            break;
        }
        continue;
    factor:
        /* A FACTOR: '+' or '-' and a factor, '(' a sum ')', or a leaf.      */
        _derived_blank(self);
        if( self->i >= self->n ) { ok = _derived_unexpected(self); continue; }
        {
            size_t i = self->i;
            int    c = (unsigned char)self->text[i];
            if( c == '+' || c == '-' ) {
                self->i += 1;
                _derived_push(&stack, &n, &size, HWUCON_D_SIGN, c, i);
                goto factor;
            }
            if( c == '(' ) {
                self->i += 1;
                _derived_push(&stack, &n, &size, HWUCON_D_BRACKET, 0, i);
                _derived_push(&stack, &n, &size, HWUCON_D_SUM, 0, 0);
                continue;
            }
            ok = _derived_leaf(self, &v);
        }
    }
    free(stack);
    if( ok ) *out = v;
    return ok;
}

static HwuconNode*
_parse_derived(HwuconCursor* cursor, HwuconPosition position, const HwuconScope* scope)
/* RETURN: the INTEGER '!{ ... }' computes -- '+', '-', '*' and parentheses
 *         over integer literals of any radix and '{name}' of integer keys
 *         above, 64-bit signed at every step; NULL, faulty (fault
 *         recorded). There is no division. THE BRACES BOUND IT (ruled
 *         2026-12-21): it closes at the first '}' that closes no name, on
 *         this line or a later one; a line end inside is a blank.          */
{
    size_t       i_line = cursor->i_line, k = cursor->i_col + 2, joined_n = 0, piece_n = 0;
    char*        joined = NULL;
    HwuconPiece*  piece  = NULL;
    HwuconDerived self;
    long long    value;
    int          ok;
    for(;;) {
        const HwuconSourceLine* line;
        size_t                 n, start = k;
        long                   end = -1;
        if( i_line >= cursor->line_n ) {
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, position, "unterminated expression: '}' missing");
            HwuconCursor_goto(cursor, i_line, 0);
            free(joined); free(piece);
            return NULL;
        }
        line = &cursor->line_list[i_line];
        n    = strlen(line->text);
        while( k < n ) {
            if( line->text[k] == '}' ) { end = (long)k; break; }
            if( line->text[k] == '{' ) {
                long close = _reference_end(line->text, n, k);
                if( close == -1 ) {
                    HwuconPosition at;
                    at.line = line->line; at.column = _column_at(line, k);
                    _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, at, "'{' opens no name: '}' missing");
                    HwuconCursor_goto(cursor, i_line + 1, 0);
                    free(joined); free(piece);
                    return NULL;
                }
                k = (size_t)close;
            }
            ++k;
        }
        {
            size_t stop = end >= 0 ? (size_t)end : n;
            piece  = realloc(piece, (piece_n + 1) * sizeof(HwuconPiece));
            piece[piece_n].at = joined_n; piece[piece_n].line = line->line;
            piece[piece_n].column = _column_at(line, start);
            piece_n += 1;
            joined = realloc(joined, joined_n + (stop - start) + 2);
            memcpy(joined + joined_n, line->text + start, stop - start);
            joined_n += stop - start;
            joined[joined_n] = '\0';
            if( end >= 0 ) { HwuconCursor_goto(cursor, i_line, (size_t)end + 1); break; }
            joined[joined_n++] = '\n';
            joined[joined_n]   = '\0';
        }
        i_line += 1; k = 0;
    }
    self.text = joined; self.n = joined_n; self.i = 0;
    self.scope = scope; self.faulty_f = 0;
    self.place.text   = joined;
    self.place.cursor = cursor; self.place.begin = position; self.place.raw_f = 1;
    self.place.line   = piece[0].line; self.place.column = piece[0].column;
    self.place.piece  = piece; self.place.piece_n = piece_n;
    _derived_blank(&self);
    if( self.i >= self.n )                    { _derived_fault(&self, self.i, "an expression is empty"); ok = 0; }
    else if( ! _derived_expression(&self, &value) ) ok = 0;
    else {
        _derived_blank(&self);
        if( self.i < self.n ) { _derived_unexpected(&self); ok = 0; }
        else                  ok = 1;
    }
    free(joined); free(piece);
    if( ! ok ) return NULL;
    {
        HwuconNode* node = _scalar(HWUCON_INT, position);
        node->value.i = value;
        return node;
    }
}

static const char*
_rest_of_line_free(const HwuconCursor* cursor, int closer, size_t* found_n)
/* RETURN: NULL, what follows a value on its line is a ',', the line's end, a
 *         comment, or 'closer' (0: none); else what stands there, '*found_n'
 *         its bytes, for the fault. A BLANK NEVER SEPARATES (intend/61 o-10,
 *         ruled 2026-12-19): two entries, two items, stand apart by ',' or
 *         the line's end.                                                  */
{
    const char* text = cursor->text;
    size_t      n = cursor->text_n, k = _blank_end(text, n, cursor->i_col);
    if( k >= n || text[k] == '#' || text[k] == ',' || (text[k] == '/' && k + 1 < n && text[k + 1] == '/') ) return NULL;
    if( closer && text[k] == closer ) return NULL;
    *found_n = _utf8_length(text, n, k);
    return text + k;
}

static void
_separator_fault(HwuconCursor* cursor, const char* what, const char* found, size_t found_n)
/* RETURN: nothing; "after <what> stands ',' or the line's end, not ..." is
 *         recorded where the stray text begins.                            */
{
    char          name[64];
    HwuconPosition at = HwuconCursor_position(cursor);
    at.column += (int)(_blank_end(cursor->text, cursor->text_n, cursor->i_col) - cursor->i_col);
    _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, at, "after %s stands ',' or the line's end, not %s",
           what, _what_it_is(found, found_n, name, sizeof(name)));
}

/* WHAT A VALUE ASKS OF THE STACK: nothing (it is read), or a frame for the
 * object or the list it opens.                                            */
typedef enum { HWUCON_VALUE_READ, HWUCON_VALUE_OBJECT, HWUCON_VALUE_LIST, HWUCON_VALUE_JOINED } HwuconValueStep;

static HwuconValueStep
_value_begin(HwuconCursor* cursor, int in_list_f, const HwuconScope* scope, HwuconNode** node, HwuconPosition* position)
/* RETURN: HWUCON_VALUE_READ, '*node' the value here -- a scalar -- or NULL,
 *         nothing usable stands here (fault recorded); HWUCON_VALUE_OBJECT
 *         or HWUCON_VALUE_LIST, a '{' or '[' opens one, HWUCON_VALUE_JOINED, a
 *         '~[' opens a list relation, stepped over: the caller pushes its
 *         frame. '*position' is where the value begins. */
{
    int c;
    _skip_space(cursor);
    *position = HwuconCursor_position(cursor);
    *node     = NULL;
    c = HwuconCursor_peek(cursor, 0);
    if( c == '{' ) { HwuconCursor_skip(cursor, 1); return HWUCON_VALUE_OBJECT; }
    if( c == '[' ) { HwuconCursor_skip(cursor, 1); return HWUCON_VALUE_LIST; }
    if( c == '~' && HwuconCursor_peek(cursor, 1) == '[' ) { HwuconCursor_skip(cursor, 2); return HWUCON_VALUE_JOINED; }
    if( c == '$' && HwuconCursor_peek(cursor, 1) == '"' ) { *node = _parse_template(cursor, *position, scope); return HWUCON_VALUE_READ; }
    if( c == '!' && HwuconCursor_peek(cursor, 1) == '{' ) { *node = _parse_derived(cursor, *position, scope); return HWUCON_VALUE_READ; }
    if( c == '!' && HwuconCursor_peek(cursor, 1) == '"' ) {
        /* '!"..."', the expression's former spelling: refused, naming the one
         * it has now (ruled 2026-12-21).                                    */
        size_t k = cursor->i_col + 2;
        while( k < cursor->text_n && cursor->text[k] != '"' ) {
            if( cursor->text[k] == '{' ) {
                long close = _reference_end(cursor->text, cursor->text_n, k);
                if( close == -1 ) { k = cursor->text_n; break; }
                k = (size_t)close;
            }
            ++k;
        }
        _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, *position, "an expression is written '!{ ... }', not '!\"...\"'");
        cursor->i_col = k < cursor->text_n ? k + 1 : cursor->text_n;
        *node = NULL;
        return HWUCON_VALUE_READ;
    }
    if( c == '"' ) {
        char* value;
        if( HwuconCursor_peek(cursor, 1) == '"' && HwuconCursor_peek(cursor, 2) == '"' ) value = _parse_triple_quoted(cursor);
        else                                                                         value = _parse_quoted(cursor);
        if( value ) { *node = _scalar(HWUCON_STR, *position); (*node)->value.s = value; }
        return HWUCON_VALUE_READ;
    }
    if( c == '$' && HwuconCursor_peek(cursor, 1) == '{' ) {
        _fault(cursor->fault, HWUCON_REFUSED, cursor->file, *position,
               "substitutions '${...}' do not exist here: a specification refers to nothing outside its file");
        HwuconCursor_skip_entry(cursor, "}]");
        return HWUCON_VALUE_READ;
    }
    *node = _parse_bare(cursor, *position, in_list_f);
    return HWUCON_VALUE_READ;
}

static void
_after_item(HwuconCursor* cursor, HwuconNode* list, HwuconNode* item, size_t line, size_t column)
/* RETURN: nothing; the item read (NULL: none) entered 'list', and what
 *         follows it on its line checked -- the item began at 'line' and
 *         'column'.                                                        */
{
    size_t      found_n = 0;
    const char* found;
    if( item ) _append_item(list, item);
    /* NO VALUE READ AND NOTHING CONSUMED: step over what was refused. */
    if( ! item && cursor->i_line == line && cursor->i_col == column ) HwuconCursor_skip(cursor, 1);
    else if( item && cursor->i_line < cursor->line_n
             && (found = _rest_of_line_free(cursor, ']', &found_n)) && *found != '}' ) {
        if( _step_foreign(cursor) ) {
            if( (found = _rest_of_line_free(cursor, ']', &found_n)) && *found != '}' ) HwuconCursor_skip_unquoted(cursor);
            return;
        }
        _separator_fault(cursor, "an item", found, found_n);
        /* THE JUNK IS ONE FAULT: stepped over to the next ',', closer or
         * line end (python hwucon, 2026-12-20).                         */
        cursor->i_col = _blank_end(cursor->text, cursor->text_n, cursor->i_col);
        HwuconCursor_skip_unquoted(cursor);
    }
}

static int
_value_missing(const char* text, size_t n, size_t i)
/* RETURN: 1, nothing but blanks, a comment, or a ',', '}' or ']' follows 'i'
 *         on the line: a binder stands without its value; 0 else.          */
{
    size_t k = _blank_end(text, n, i);
    return k >= n || strchr("#,}]", text[k]) || (text[k] == '/' && k + 1 < n && text[k + 1] == '/');
}

static HwuconNode*
_member_object(HwuconCursor* cursor, HwuconNode* object, const char* name, int quoted_f, const char* key,
               HwuconPosition key_position)
/* RETURN: the object the member 'name' of 'object' holds -- made, and empty,
 *         where no such member stands yet; NULL, the member stands and holds
 *         no object: the path 'key' cannot describe a member of it (fault
 *         recorded).                                                       */
{
    HwuconEntry* standing;
    if( ! strcmp(name, "given") && ! quoted_f ) {
        if( ! object->private_keys ) object->private_keys = _node(HWUCON_OBJECT, key_position);
        return object->private_keys;
    }
    if( ! (standing = HwuconNode_get(object, name)) ) {
        HwuconNode* result = _node(HWUCON_OBJECT, key_position);
        _append_entry(object, strdup(name), key_position, result);
        return result;
    }
    if( standing->node->kind == HWUCON_OBJECT ) return standing->node;
    _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, key_position, "'%s' holds %s; '%s' cannot describe a member of it",
           name, _kind_text(standing->node), key);
    return NULL;
}

/* ------------------------------------------------------------ the variants */
static size_t
_variant_path_length(const char* text)
/* RETURN: the length of the names parted by dots that begin 'text' --
 *         'OS.WINDOWS' of 'OS.WINDOWS {'; 0, none begins there.            */
{
    size_t k = 0, end = 0;
    while( 1 ) {
        size_t from = k;
        while( isalnum((unsigned char)text[k]) || text[k] == '_' ) ++k;
        if( k == from ) return end;
        end = k;
        if( text[k] != '.' ) return end;
        ++k;
    }
}

static size_t
_namespace_length(const char* word)
/* RETURN: the length of the namespace of the variant 'word' -- what stands
 *         before its last dot; all of it, where it has none.               */
{ const char* dot = strrchr(word, '.'); return dot ? (size_t)(dot - word) : strlen(word); }

static int
_same_namespace_f(const char* a, const char* b)
/* RETURN: 1, the variants 'a' and 'b' lie in one namespace; 0 else.        */
{ size_t n = _namespace_length(a); return n == _namespace_length(b) && ! strncmp(a, b, n); }

/* A text that grows: the lists of variants a fault names.                  */
typedef struct { char* text; size_t n, size; } HwuconText;

static void
HwuconText_add(HwuconText* self, const char* format, ...)
/* RETURN: nothing; the formatted text stands at the end of 'self->text'.   */
{
    va_list arg;
    int     n;
    va_start(arg, format); n = vsnprintf(NULL, 0, format, arg); va_end(arg);
    if( self->n + (size_t)n + 1 > self->size ) {
        self->size = 2 * (self->n + (size_t)n + 1);
        self->text = realloc(self->text, self->size);
    }
    va_start(arg, format); vsnprintf(self->text + self->n, (size_t)n + 1, format, arg); va_end(arg);
    self->n += (size_t)n;
}

static void
_declaration(HwuconCursor* cursor, HwuconPosition key_position, int top_f)
/* RETURN: nothing; 'variants [ ... ]' is read at the cursor (behind the
 *         key) -- a tree of names, '@' before each namespace -- into
 *         'cursor->declared' where it is the text's one declaration at its
 *         outermost level ('top_f'); read for its faults alone, else
 *         (README H-70).                                                   */
{
    /* THE LISTS OPEN, innermost last: the path they declare members of ("":
     * the outermost; NULL: one that follows no name). 'last' is the name
     * just read, 'FAULTY' where it was refused: its '[' too.              */
    static const char FAULTY[] = "?";
    const char**      stack;
    size_t            n = 1, size = 16;
    const char*       last = NULL;
    const char*       bare = NULL;                 /* a namespace without '[' yet */
    HwuconPosition    bare_position = key_position;
    int               keep_f;
    if( HwuconCursor_peek(cursor, 0) == ':' ) {
        HwuconCursor_skip(cursor, 1);
        cursor->i_col = _blank_end(cursor->text, cursor->text_n, cursor->i_col);
        _step_foreign(cursor);
    }
    if( HwuconCursor_peek(cursor, 0) != '[' ) {
        _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, key_position,
               "'variants' declares the variants of a text: 'variants [ @OS [ WINDOWS, LINUX ] ]'");
        HwuconCursor_skip_entry(cursor, "}");
        return;
    }
    if( ! top_f )
        _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, key_position, "'variants' is declared at the outermost level of a text");
    else if( cursor->declared_f )
        _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, key_position, "'variants' is declared once in a text");
    keep_f = top_f && ! cursor->declared_f;
    if( keep_f ) cursor->declared_f = 1;
    HwuconCursor_skip(cursor, 1);
    stack = malloc(size * sizeof(char*));
    stack[0] = "";
    while( 1 ) {
        int           c, at_f;
        const char*   prefix;
        const char*   word;
        const char*   rest;
        HwuconPosition position;
        size_t        k;
        char          what[64];
        _skip_blank(cursor);
        if( _step_foreign(cursor) ) continue;
        if( HwuconCursor_at_end(cursor) ) {
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, HwuconCursor_position(cursor), "unterminated declaration: ']' missing");
            break;
        }
        c        = HwuconCursor_peek(cursor, 0);
        position = HwuconCursor_position(cursor);
        if( c != '[' && bare ) {
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, bare_position,
                   "'@%s' declares no variant: '@%s [ <NAME>, ... ]'", bare, bare);
            bare = NULL;
        }
        if( c == ']' ) {
            HwuconCursor_skip(cursor, 1);
            last = NULL;
            if( --n == 0 ) break;
            continue;
        }
        if( c == '[' ) {
            HwuconCursor_skip(cursor, 1);
            if( ! last ) _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, position, "'[' follows a name: '<NAME> [ ... ]'");
            if( n == size ) { size *= 2; stack = realloc(stack, size * sizeof(char*)); }
            stack[n++] = last == FAULTY ? NULL : last;
            last = NULL; bare = NULL;
            continue;
        }
        prefix = stack[n - 1];
        at_f   = c == '@';
        if( at_f ) { HwuconCursor_skip(cursor, 1); _step_foreign(cursor); }
        rest = cursor->i_col < cursor->text_n ? cursor->text + cursor->i_col : "";
        for(k = 0; isalnum((unsigned char)rest[k]) || rest[k] == '_'; ++k) {}
        last = NULL;
        if( ! k ) {
            char        found[2];
            const char* shown = rest;
            size_t      shown_n = _utf8_length(rest, strlen(rest), 0);
            _strip_char(found, (unsigned char)*rest);
            if( ! *found ) { shown = ""; shown_n = 0; }
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, position, "%s cannot stand in 'variants [ ... ]'",
                   _what_it_is(shown, shown_n, what, sizeof(what)));
            HwuconCursor_skip(cursor, shown_n ? shown_n : 1);
            continue;
        }
        word = _keep_n(cursor, rest, k);
        HwuconCursor_skip(cursor, k);
        if( ! prefix )
            last = FAULTY;                         /* inside a list already refused */
        else if( strpbrk(word, "abcdefghijklmnopqrstuvwxyz") ) {
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, position,
                   "'%s': a variant is written in capitals, digits and '_'", word);
            last = FAULTY;
        } else if( ! *prefix && ! at_f ) {
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, position, "'%s': a namespace is written '@%s'", word, word);
            last = FAULTY;
        } else if( *prefix && at_f ) {
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, position, "'@%s': a member is written without '@'", word);
            last = FAULTY;
        } else {
            const char* path = word;
            size_t      i;
            int         own_f = 0;
            if( *prefix ) {
                char* joined = _keep(cursor, strlen(prefix) + k + 2);
                sprintf(joined, "%s.%s", prefix, word);
                path = joined;
            }
            for(i = 0; i < cursor->declared_n; ++i)
                if( cursor->declared[i].own_f && ! strcmp(cursor->declared[i].path, path) ) own_f = 1;
            if( own_f && keep_f )
                _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, position, "'@%s' is declared twice", path);
            else if( keep_f )
                /* A NAME A TABLE HANDED IN DECLARES TOO is the same name:
                 * the declarations meet, they do not collide.              */
                _declare(cursor, path, 1);
            last = path;
            if( ! *prefix ) { bare = word; bare_position = position; }
        }
        k = _blank_end(cursor->text, cursor->text_n, cursor->i_col);
        if( k < cursor->text_n && ! strchr(",[]#", cursor->text[k]) && ! _foreign(cursor->text, cursor->text_n, k, NULL)
            && ! (cursor->text[k] == '/' && k + 1 < cursor->text_n && cursor->text[k + 1] == '/') ) {
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, position,
                   "after a name stands ',', '[', ']' or the line's end, not %s",
                   _what_it_is(cursor->text + k, _utf8_length(cursor->text, cursor->text_n, k), what, sizeof(what)));
            cursor->i_col = k;
            HwuconCursor_skip_unquoted(cursor);
        }
    }
    free(stack);
}

static HwuconRows* _parse_head(HwuconCursor* cursor, const char* key);
static size_t      _key_path(HwuconCursor* cursor, const char* key, int quoted_f, const char*** name);

static char*
_peeked_key(HwuconCursor* cursor, int* object_f, int row_f, int head_f)
/* RETURN: a new text, the key that begins at the cursor, '*object_f' 1 where
 *         its entry holds an object ('k { }', 'k: { }' -- with 'head_f', a
 *         table 'k [ ... ] { }': its columns are passed over -- or a row of
 *         one, 'row_f'); NULL, no key begins there. The cursor stays, no
 *         fault is said.                                                   */
{
    HwuconSpot      place = HwuconCursor_spot(cursor);
    HwuconFaultList* fault = cursor->fault;
    char*           key;
    if( HwuconCursor_peek(cursor, 0) == '@' ) return NULL;
    cursor->fault = &cursor->silent;
    key           = _parse_key(cursor);
    cursor->fault = fault;
    if( key && _gap_end(cursor->text, cursor->text_n, cursor->i_col) != _blank_end(cursor->text, cursor->text_n, cursor->i_col) ) {
        /* A key that a foreign character parts from no binder is none: the
         * entry says that alone (H-83).                                    */
        size_t k = _gap_end(cursor->text, cursor->text_n, cursor->i_col);
        if( k >= cursor->text_n || (cursor->text[k] != ':' && cursor->text[k] != '{') ) { free(key); key = NULL; }
    }
    cursor->i_col = _gap_end(cursor->text, cursor->text_n, cursor->i_col);
    if( head_f && ! row_f && HwuconCursor_peek(cursor, 0) == '[' ) {
        cursor->fault = &cursor->silent;
        (void)_parse_head(cursor, "");
        cursor->fault = fault;
    }
    if( HwuconCursor_peek(cursor, 0) == ':' ) {
        HwuconCursor_skip(cursor, 1);
        cursor->i_col = _gap_end(cursor->text, cursor->text_n, cursor->i_col);
    }
    *object_f = row_f || HwuconCursor_peek(cursor, 0) == '{';
    HwuconCursor_goto(cursor, place.i_line, place.i_col);
    return key;
}

static int
_pending_cmp(const void* a, const void* b)
/* RETURN: the order of two keys stated in sections: by place, then as read. */
{
    const HwuconPending* x = a;
    const HwuconPending* y = b;
    if( x->position.line   != y->position.line )   return x->position.line   < y->position.line   ? -1 : 1;
    if( x->position.column != y->position.column ) return x->position.column < y->position.column ? -1 : 1;
    return x->order < y->order ? -1 : x->order > y->order;
}

static void
_check_adapted(HwuconCursor* cursor)
/* RETURN: nothing. A VARIANT ADAPTS WHAT STANDS (ruled 2026-12-21, README
 *         H-73): every key a section states must be stated by its object
 *         generally, an object as an object and a value as a value; a fault
 *         each, else -- the same in every reading.                         */
{
    size_t i;
    if( cursor->pending_n ) qsort(cursor->pending, cursor->pending_n, sizeof(HwuconPending), _pending_cmp);
    for(i = 0; i < cursor->pending_n; ++i) {
        const HwuconPending* p      = &cursor->pending[i];
        int                 member = _child(cursor, p->owner_path, 'k', p->key);
        HwuconGeneralKind   kind   = cursor->path[member].general_kind;
        if( cursor->path[p->owner_path].refused_f ) {
            if( p->object_f ) cursor->path[member].refused_f = 1;
            continue;
        }
        if( p->object_f && kind != HWUCON_KIND_OBJECT ) cursor->path[member].refused_f = 1;
        if( kind == HWUCON_KIND_NONE )
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, p->position,
                   "'%s': the object states no '%s'; a variant adapts what stands", p->key, p->key);
        else if( kind == HWUCON_KIND_OBJECT && ! p->object_f )
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, p->position,
                   "'%s' is an object; a variant adapts its members: '%s { ... }'", p->key, p->key);
        else if( kind == HWUCON_KIND_VALUE && p->object_f )
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, p->position,
                   "'%s' is a value, not an object; a variant replaces it as a value", p->key);
    }
}

/* ----------------------------------------------------------------- the parse */
/* THE PARSE KEEPS ITS OWN STACK (python hwucon, ruled 2026-12-20: "a
 * 'stack' instead of recursion ... so that I would not rely on the call
 * stack size"): one frame per object, list, entry or section being read, on
 * the heap. What a frame needs read first it pushes, and ends its step; when
 * that frame has ended, 'HwuconParse.done' holds what it read and the frame
 * below goes on in its next 'phase'. Nesting is bounded by memory, not by
 * the call stack. MEASURED before: 10 000 nested objects ended in a
 * segmentation fault.                                                      */
typedef enum { HWUCON_FRAME_BODY, HWUCON_FRAME_ENTRY, HWUCON_FRAME_SECTION, HWUCON_FRAME_LIST,
               HWUCON_FRAME_JOINED,
               HWUCON_FRAME_ROW,           /* the cells of one row of a table  */
               HWUCON_FRAME_ROWS           /* the rows of a table, in a list   */
} HwuconFrameKind;

typedef enum {
    HWUCON_P_BEGIN,
    HWUCON_P_READ,             /* BODY, LIST, JOINED: the entry or item ended */
    HWUCON_P_DONE,             /* ENTRY: nothing is left to do               */
    HWUCON_P_VALUE,            /* ENTRY: its value                           */
    HWUCON_P_GIVEN_VALUE,      /* ENTRY: the value 'given' must not have     */
    HWUCON_P_SECTION_OBJECT,   /* ENTRY: an object in a section              */
    HWUCON_P_DISCARDED,        /* ENTRY: overridden, its statement           */
    HWUCON_P_PICKED,           /* ENTRY: overridden, the section's entry     */
    HWUCON_P_BASE,             /* SECTION: one it relates to                 */
    HWUCON_P_BODY              /* SECTION: its own body                      */
} HwuconPhase;

typedef struct {
    HwuconFrameKind     kind;
    HwuconPhase         phase;
    HwuconNode*         node;            /* what is read; ENTRY: the object the member is entered in */
    const HwuconScope*  scope;           /* what is seen from here          */
    int                 path;
    HwuconNode*         owner;           /* whose sections stand here       */
    int                 owner_path;
    const HwuconSection* section;         /* the one read, or read in; NULL  */
    HwuconLevel*        level;
    size_t              line, column;    /* where the entry or item began   */
    int                 terminator;      /* BODY: '}', or 0, the text's end */
    HwuconSpot          begin;           /* BODY of a section: its entry's  */
    size_t              entry_n;         /* and the entries before it       */
    int                 faulty_f;        /* JOINED                          */
    /* ENTRY */
    HwuconPosition      key_position;
    const char*         key;
    const char**        name;            /* the key's path ...              */
    size_t              name_n;          /* ... as far as it is followed    */
    int                 member;          /* the path of what it states      */
    int                 general_f;
    HwuconNode*         standing;        /* what the member holds already   */
    HwuconNode*         into;
    /* what a silent reading puts back; SECTION: its body                   */
    HwuconSpot          after;
    HwuconFaultList*    fault;
    const HwuconAround*  around;
    const HwuconLevelSection* base;
    HwuconPosition      position;
    int                 base_k;
    /* a folded table. ENTRY: 'cell', it is that cell and begins with its
     * value; 'rows', it is a row of that table. BODY: 'rows', its entries
     * are rows. ROW, ROWS: 'rows', the table read; ROW: 'cell', the one
     * being read, 'cell_n' those read, 'fault_f' the count is not held
     * against the row, 'fault_n' the faults before the cell, 'silent_f' it
     * is read into nothing.                                                */
    const HwuconCell*   cell;
    HwuconRows*         rows;
    size_t              cell_n, fault_n;
    int                 fault_f, silent_f;
} HwuconFrame;

typedef struct { HwuconCursor cursor; HwuconFrame* stack; size_t n, size; HwuconNode* done; } HwuconParse;

static HwuconFrame*
_push(HwuconParse* p, HwuconFrameKind kind, HwuconNode* node, const HwuconScope* scope, int path)
/* RETURN: the new top frame, zeroed but for what is given; every pointer to
 *         another frame is void from here on.                              */
{
    HwuconFrame* f;
    if( p->n == p->size ) { p->size = p->size ? 2 * p->size : 16; p->stack = realloc(p->stack, p->size * sizeof(HwuconFrame)); }
    f = &p->stack[p->n++];
    memset(f, 0, sizeof(*f));
    f->kind = kind; f->node = node; f->scope = scope; f->path = path;
    return f;
}

static HwuconFrame*
_push_body(HwuconParse* p, HwuconNode* node, int terminator, const HwuconScope* outer, int path)
/* RETURN: the new top frame: the entries up to 'terminator' into 'node',
 *         whose sections are its own.                                      */
{
    HwuconFrame* f = _push(p, HWUCON_FRAME_BODY, node, _scope(&p->cursor, node, outer, NULL), path);
    f->terminator = terminator; f->owner = node; f->owner_path = path;
    f->level      = _keep(&p->cursor, sizeof(HwuconLevel));
    return f;
}

static HwuconFrame*
_push_section_body(HwuconParse* p, HwuconNode* node, const HwuconScope* outer, int path,
                   HwuconNode* owner, const HwuconSection* section)
/* RETURN: the new top frame: the entries of the body of 'section'.         */
{
    HwuconFrame* f = _push_body(p, node, '}', outer, path);
    f->owner = owner; f->owner_path = section->owner_path; f->section = section;
    return f;
}

static HwuconFrame*
_push_entry(HwuconParse* p, HwuconNode* object, const HwuconScope* scope, int path, HwuconNode* owner,
            int owner_path, const HwuconSection* section, HwuconLevel* level)
/* RETURN: the new top frame: one entry -- a key's, a section, or the
 *         declaration -- into 'object'.                                    */
{
    HwuconFrame* f = _push(p, HWUCON_FRAME_ENTRY, object, scope, path);
    f->owner = owner; f->owner_path = owner_path; f->section = section; f->level = level;
    return f;
}

static void
_end(HwuconParse* p, HwuconNode* done)
/* RETURN: nothing; the top frame has ended, 'done' is what it read.        */
{ p->n -= 1; p->done = done; }

static const HwuconSection*
_section(HwuconCursor* cursor, int owner_path, HwuconNode* body, int body_path, double depth,
         const HwuconAround* context, int record_f)
/* RETURN: the section so described, living as long as the parse.           */
{
    HwuconSection* s = _keep(cursor, sizeof(HwuconSection));
    s->owner_path = owner_path; s->body = body; s->body_path = body_path;
    s->depth = depth; s->context = context; s->record_f = record_f;
    return s;
}

static void
_value(HwuconParse* p, int in_list_f, const HwuconScope* scope, int path, long item)
/* RETURN: nothing; the value here is 'p->done' -- NULL, nothing usable -- or
 *         a frame that reads it stands on top. It is the member at 'path';
 *         with 'item' >= 0, that item of the list there.                   */
{
    HwuconNode*    node;
    HwuconPosition  position;
    HwuconValueStep step = _value_begin(&p->cursor, in_list_f, scope, &node, &position);
    if( step == HWUCON_VALUE_READ ) { p->done = node; return; }
    if( item >= 0 ) path = _child_item(&p->cursor, path, (size_t)item);
    if( step == HWUCON_VALUE_OBJECT )
        _push_body(p, _node(HWUCON_OBJECT, HwuconCursor_position(&p->cursor)), '}', scope, path);
    else
        _push(p, step == HWUCON_VALUE_LIST ? HWUCON_FRAME_LIST : HWUCON_FRAME_JOINED,
              _node(HWUCON_LIST, position), scope, path);
}

static void
_after_entry(HwuconCursor* cursor, size_t line_before)
/* RETURN: nothing; what follows an entry on its line is checked -- the
 *         entry began on 'line_before'.                                   */
{
    size_t      found_n = 0;
    const char* found;
    if( cursor->i_col == 0 && cursor->i_line > line_before ) return;   /* it left its line already */
    if( cursor->i_line >= cursor->line_n ) return;
    /* A '}' BEHIND A VALUE is no separator's business: it closes this object,
     * or the body says "unmatched '}'" itself.                              */
    if( _step_foreign(cursor) ) {
        if( _rest_of_line_free(cursor, '}', &found_n) ) HwuconCursor_skip_entry(cursor, "}");
    } else if( (found = _rest_of_line_free(cursor, '}', &found_n)) ) {
        _separator_fault(cursor, "a value", found, found_n);
        HwuconCursor_skip_entry(cursor, "}");
    }
    if( ! cursor->mute ) cursor->foreign_line = 0;
}

static void
_section_entry_begin(HwuconCursor* cursor, HwuconFrame* f, const HwuconCell* cell, int row_f)
/* RETURN: nothing; the key of the section's entry at the cursor is noted, to
 *         be checked against what the object states ('_check_adapted'). ONE
 *         MISTAKE, ONE FAULT: a key stated twice in the section, a path
 *         ('a.b') or 'given' -- refused as written -- is not checked.
 *         'cell': the entry is that cell; 'row_f': it is a row of a table.  */
{
    int   bare_f   = cell ? ! cell->quoted_f : HwuconCursor_peek(cursor, 0) != '"';
    int   object_f = cell ? HwuconCursor_peek(cursor, 0) == '{' : 0;
    char* key      = cell ? strdup(cell->key) : _peeked_key(cursor, &object_f, row_f, 0);
    f->begin   = HwuconCursor_spot(cursor);
    f->entry_n = f->section->body->entry_n;
    if( key && ! cursor->mute && ! HwuconNode_get(f->section->body, key)
        && ! (bare_f && (strchr(key, '.') || ! strcmp(key, "given"))) ) {
        HwuconPending* pending;
        /* The columns of a table behind the key are passed over.           */
        if( ! cell && ! row_f ) free(_peeked_key(cursor, &object_f, 0, 1));
        if( cursor->pending_n == cursor->pending_size ) {
            cursor->pending_size = cursor->pending_size ? 2 * cursor->pending_size : 16;
            cursor->pending      = realloc(cursor->pending, cursor->pending_size * sizeof(HwuconPending));
        }
        pending = &cursor->pending[cursor->pending_n];
        pending->owner_path = f->section->owner_path;
        pending->key        = _keep_n(cursor, key, strlen(key));
        pending->object_f   = object_f;
        pending->position   = HwuconCursor_position(cursor);
        pending->order      = cursor->pending_n++;
    }
    free(key);
}

static void
_section_entry_end(HwuconCursor* cursor, const HwuconFrame* f)
/* RETURN: nothing; a value the section's entry stated is PICKED for its key,
 *         where the section applies and no deeper one picks it.            */
{
    const HwuconSection* section = f->section;
    const HwuconNode*   body    = section->body;
    const HwuconEntry*  entry;
    int                 member;
    HwuconPick*         pick;
    if( ! section->record_f || body->entry_n <= f->entry_n ) return;
    entry = &body->entry[body->entry_n - 1];
    if( entry->node->kind == HWUCON_OBJECT ) return;
    member = _child(cursor, section->owner_path, 'k', entry->key);
    pick   = cursor->path[member].pick;
    if( pick && pick->depth >= section->depth ) return;
    pick = _keep(cursor, sizeof(HwuconPick));
    pick->place = f->begin; pick->body_path = section->body_path;
    pick->depth = section->depth; pick->context = section->context;
    pick->cell  = f->kind == HWUCON_FRAME_ROW ? f->cell : NULL;
    cursor->path[member].pick = pick;
}

static void
_body_step(HwuconParse* p, HwuconFrame* f)
/* RETURN: nothing; the body has read on: an entry waits on top, or the body
 *         has ended.                                                       */
{
    HwuconCursor* cursor = &p->cursor;
    int          c;
    if( f->phase == HWUCON_P_READ ) {
        if( f->section ) _section_entry_end(cursor, f);
        _after_entry(cursor, f->line);
        f->phase = HWUCON_P_BEGIN;
    }
    _skip_blank(cursor);
    if( _step_foreign(cursor) ) return;
    if( HwuconCursor_at_end(cursor) ) {
        if( f->terminator )
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, HwuconCursor_position(cursor),
                   "unterminated object: '%c' missing", f->terminator);
        _end(p, f->node);
        return;
    }
    c = HwuconCursor_peek(cursor, 0);
    if( f->terminator && c == f->terminator ) { HwuconCursor_skip(cursor, 1); _end(p, f->node); return; }
    if( c == '}' ) {
        _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, HwuconCursor_position(cursor), "unmatched '}'");
        HwuconCursor_skip(cursor, 1);
        return;
    }
    f->line  = cursor->i_line;
    f->phase = HWUCON_P_READ;
    if( f->section ) _section_entry_begin(cursor, f, NULL, f->rows != NULL);
    {
        HwuconRows* rows = f->rows;
        _push_entry(p, f->section ? f->section->body : f->node, f->scope, f->path, f->owner, f->owner_path, f->section, f->level)->rows = rows;
    }
}

static void
_list_step(HwuconParse* p, HwuconFrame* f)
/* RETURN: nothing; the list has read on: an item waits, or the list ended. */
{
    HwuconCursor* cursor = &p->cursor;
    int          c;
    if( f->phase == HWUCON_P_READ ) {
        _after_item(cursor, f->node, p->done, f->line, f->column);
        f->phase = HWUCON_P_BEGIN;
    }
    _skip_blank(cursor);
    if( _step_foreign(cursor) ) return;
    if( HwuconCursor_at_end(cursor) ) {
        _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, HwuconCursor_position(cursor), "unterminated list: ']' missing");
        _end(p, f->node);
        return;
    }
    c = HwuconCursor_peek(cursor, 0);
    if( c == ']' ) { HwuconCursor_skip(cursor, 1); _end(p, f->node); return; }
    if( c == ',' ) { HwuconCursor_skip(cursor, 1); return; }
    if( c == '}' ) {
        /* A BRACE CLOSES THE OBJECT AROUND THE LIST: the ']' forgotten.     */
        _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, HwuconCursor_position(cursor),
               "unterminated list: ']' missing before '}'");
        _end(p, f->node);
        return;
    }
    f->line  = cursor->i_line; f->column = cursor->i_col;
    f->phase = HWUCON_P_READ;
    _value(p, 1, f->scope, f->path, (long)f->node->item_n);
}

static void
_joined_name(HwuconCursor* cursor, HwuconFrame* f)
/* RETURN: nothing; the items of the list that the '{name}' here names stand
 *         in the list relation; it is faulty (fault recorded), else.       */
{
    HwuconPosition   at    = HwuconCursor_position(cursor);
    HwuconPlace      place;
    HwuconName       name;
    size_t           next = 0, i;
    char             key[4096];
    const HwuconNode* node;
    int              ok;
    memset(&place, 0, sizeof(place));
    place.cursor = cursor; place.begin = at; place.raw_f = 1;
    place.text   = cursor->text;
    place.line   = at.line; place.column = at.column - _code_point_n(cursor->text, cursor->i_col);
    ok = _name_at(cursor->text, cursor->text_n, cursor->i_col, &place, &name, &next);
    cursor->i_col = next;
    if( ! ok ) { f->faulty_f = 1; return; }
    node = _lookup(&name, f->scope);
    if( ! node ) {
        _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, at, "'{%s}': no key '%s' stands above, in this file%s",
               name.shown, HwuconName_key(&name, key, sizeof(key)), _nor_handed(cursor));
        f->faulty_f = 1;
    } else if( node->kind != HWUCON_LIST ) {
        _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, at, "'{%s}' holds %s; a list relation joins lists only",
               name.shown, _kind_text(node));
        f->faulty_f = 1;
    } else
        for(i = 0; i < node->item_n; ++i) _append_item(f->node, _node_copy(node->item[i]));
    HwuconName_free(&name);
}

static void
_joined_step(HwuconParse* p, HwuconFrame* f)
/* RETURN: nothing; the LIST RELATION '~[ ... ]' has read on (ruled
 *         2026-12-21): its items in the order written, every '{name}'
 *         replaced by the items of the LIST the key 'name' holds above. It
 *         joins, and nothing else. It ends in NULL where it is faulty.     */
{
    HwuconCursor* cursor = &p->cursor;
    size_t       found_n = 0;
    const char*  found;
    if( f->phase == HWUCON_P_BEGIN ) {
        int c, ends_f = 0;
        _skip_blank(cursor);
        if( _step_foreign(cursor) ) { f->faulty_f = 1; return; }
        c = HwuconCursor_peek(cursor, 0);
        if( HwuconCursor_at_end(cursor) ) {
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, HwuconCursor_position(cursor), "unterminated list: ']' missing");
            ends_f = f->faulty_f = 1;
        } else if( c == ']' ) {
            HwuconCursor_skip(cursor, 1);
            ends_f = 1;
        } else if( c == ',' ) {
            HwuconCursor_skip(cursor, 1);
            return;
        } else if( c == '}' ) {
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, HwuconCursor_position(cursor),
                   "unterminated list: ']' missing before '}'");
            ends_f = f->faulty_f = 1;
        }
        if( ends_f ) {
            if( f->faulty_f ) { _discarded(cursor, f->node); _end(p, NULL); }
            else              _end(p, f->node);
            return;
        }
        if( c != '{' ) {
            f->line  = cursor->i_line; f->column = cursor->i_col;
            f->phase = HWUCON_P_READ;
            _value(p, 1, f->scope, f->path, (long)f->node->item_n);
            return;
        }
        _joined_name(cursor, f);
    } else {
        f->phase = HWUCON_P_BEGIN;
        if( ! p->done ) {
            f->faulty_f = 1;
            if( cursor->i_line == f->line && cursor->i_col == f->column ) HwuconCursor_skip(cursor, 1);
            return;
        }
        _append_item(f->node, p->done);
    }
    if( cursor->i_line < cursor->line_n && (found = _rest_of_line_free(cursor, ']', &found_n)) && *found != '}' ) {
        f->faulty_f   = 1;
        if( _step_foreign(cursor) ) {
            if( (found = _rest_of_line_free(cursor, ']', &found_n)) && *found != '}' ) HwuconCursor_skip_unquoted(cursor);
            return;
        }
        _separator_fault(cursor, "an item", found, found_n);
        cursor->i_col = _blank_end(cursor->text, cursor->text_n, cursor->i_col);
        HwuconCursor_skip_unquoted(cursor);
    }
}

/* ---------------------------------------------------------- folded tables */
static void
_skip_block(HwuconCursor* cursor, const char* closer_set)
/* RETURN: nothing; what is left of a faulty entry is stepped over as
 *         'HwuconCursor_skip_entry' does -- and the '{ }' and '[ ]' it
 *         opens, over as many lines as they take, texts and comments passed
 *         over.                                                            */
{
    int depth = 0;
    while( ! HwuconCursor_at_end(cursor) ) {
        const char* text = cursor->text;
        size_t      n = cursor->text_n, k = cursor->i_col;
        while( k < n ) {
            char c = text[k];
            if( c == '"' ) { for(++k; k < n && text[k] != '"'; k += text[k] == '\\' ? 2 : 1) {} }
            else if( c == '#' || (c == '/' && k + 1 < n && text[k + 1] == '/') ) break;
            else if( c == '{' || c == '[' ) ++depth;
            else if( c == '}' || c == ']' ) {
                if( depth == 0 && strchr(closer_set, c) ) { cursor->i_col = k; return; }
                --depth;
            }
            else if( c == ',' && depth <= 0 ) { cursor->i_col = k; return; }
            ++k;
        }
        HwuconCursor_skip_line(cursor);
        if( depth <= 0 ) return;
    }
}

static void
_refused_section(HwuconCursor* cursor, const HwuconRows* rows)
/* RETURN: nothing; a variant section stands inside the folded table of
 *         'rows': a fault that names the form that adapts it, and the
 *         section is stepped over (README H-86).                           */
{
    const char* named = cursor->text + cursor->i_col;
    size_t      k     = 1;
    while( named[k] && (isupper((unsigned char)named[k]) || isdigit((unsigned char)named[k]) || named[k] == '_' || named[k] == '.') ) ++k;
    if( rows->list_f )
        _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, HwuconCursor_position(cursor),
               "a table holds rows only; a variant adapts the list of rows from outside, as a whole: "
               "'%.*s { <table> [ ... ]: [ ... ] }'", (int)k, named);
    else
        _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, HwuconCursor_position(cursor),
               "a table holds rows only; a variant adapts a cell from outside: "
               "'%.*s { <table> { <row> { <column>: ... } } }'", (int)k, named);
    _skip_block(cursor, "}]");
}

static int
_row_begins(HwuconCursor* cursor, int bare_f)
/* RETURN: 1, what begins at the cursor is the table's next row and no cell:
 *         'key: [' -- or a bare '[' where 'bare_f' says that no cell is due:
 *         behind a fault, behind the last column; 0, else. The cursor
 *         stays.                                                           */
{
    HwuconSpot       place = HwuconCursor_spot(cursor);
    HwuconFaultList* fault = cursor->fault;
    int              c     = HwuconCursor_peek(cursor, 0), result;
    char*            key;
    size_t           k;
    if( c == '[' ) return bare_f;
    if( c == 0 || c == '\n' || strchr("]}@$!~{", c) ) return 0;
    cursor->fault = &cursor->silent;
    key           = _parse_key(cursor);
    cursor->fault = fault;
    k      = _blank_end(cursor->text, cursor->text_n, cursor->i_col);
    result = key && k < cursor->text_n && cursor->text[k] == ':';
    if( result ) {
        k      = _blank_end(cursor->text, cursor->text_n, k + 1);
        result = k < cursor->text_n && cursor->text[k] == '[';
    }
    free(key);
    HwuconCursor_goto(cursor, place.i_line, place.i_col);
    return result;
}

static int
_path_begins(const HwuconCell* longer, const HwuconCell* shorter)
/* RETURN: 1, the path of 'shorter' is the beginning of the path of
 *         'longer', or the whole of it; 0, else.                           */
{
    size_t i;
    if( shorter->path_n > longer->path_n ) return 0;
    for(i = 0; i < shorter->path_n; ++i) if( strcmp(shorter->path[i], longer->path[i]) ) return 0;
    return 1;
}

static int
_column_refused(HwuconCursor* cursor, HwuconCell* cell, const HwuconCell** column, size_t column_n,
                char* buffer, size_t size)
/* RETURN: 1, the key of 'cell' is no column beside the 'column_n' of
 *         'column' that are one: 'buffer' says why; 0, it is one, and
 *         'cell' holds its path.                                           */
{
    const char*       key   = cell->key;
    size_t            first = cell->quoted_f ? strlen(key) : strcspn(key, ".");
    const HwuconCell* other = NULL;
    size_t            i;
    if( ! cell->quoted_f && (   (first == 5 && ! strncmp(key, "given", 5))
                             || (first == 8 && ! strncmp(key, "variants", 8))
                             || (first == 7 && ! strncmp(key, "include", 7))) ) {
        snprintf(buffer, size, "'%s' is no column; a key of that name carries quotes: \"%s\"", key, key);
        return 1;
    }
    cell->path_n = _key_path(cursor, key, cell->quoted_f, &cell->path);
    if( ! cell->path_n ) {
        snprintf(buffer, size, "'%s' is no path: a name is missing beside a dot", key);
        return 1;
    }
    for(i = 0; i < column_n; ++i)
        if( column[i] && column[i]->path_n == cell->path_n && _path_begins(column[i], cell) ) {
            snprintf(buffer, size, "column '%s' stands twice", key);
            return 1;
        }
    /* THE FIRST COLUMN THAT LEADS THROUGH ITS PATH -- or, where none does,
     * the one whose path is the shortest beginning of it.                  */
    for(i = 0; i < column_n && ! other; ++i)
        if( column[i] && _path_begins(column[i], cell) ) other = column[i];
    if( ! other )
        for(i = 0; i < column_n; ++i)
            if( column[i] && _path_begins(cell, column[i]) && (! other || column[i]->path_n < other->path_n) ) other = column[i];
    if( other ) {
        snprintf(buffer, size, "column '%s' and column '%s' state the same member", key, other->key);
        return 1;
    }
    return 0;
}

static HwuconRows*
_parse_head(HwuconCursor* cursor, const char* key)
/* RETURN: the columns of the folded table 'key', the cursor on the '{' or
 *         ':' that opens its rows; NULL, no table stands here (fault
 *         recorded). A column is a key, written as a key. A COLUMN THAT IS
 *         NONE is a fault, and the rows are read all the same: one mistake,
 *         one fault. Its faults are said only where rows follow: '[ 1, 2 ]'
 *         behind a key is a list whose ':' was forgotten.                  */
{
    HwuconFaultList*   said = cursor->fault;
    HwuconFaultList    found;
    const HwuconCell** column = NULL;
    size_t             n = 0, size = 0, k, i;
    HwuconRows*        rows;
    char               why[4096];
    HwuconFaultList_init(&found);
    cursor->fault = &found;
    HwuconCursor_skip(cursor, 1);
    while( 1 ) {
        HwuconPosition position;
        HwuconCell*    cell;
        char*          name;
        const char*    stray;
        size_t         stray_n = 0;
        int            quoted_f;
        _skip_blank(cursor);
        if( _step_foreign(cursor) ) continue;
        if( HwuconCursor_at_end(cursor) ) {
            cursor->fault = said;
            _fault(said, HWUCON_SYNTAX, cursor->file, HwuconCursor_position(cursor),
                   "unterminated columns of '%s': ']' missing", key);
            HwuconFaultList_free(&found);
            free(column);
            return NULL;
        }
        if( HwuconCursor_peek(cursor, 0) == ']' ) { HwuconCursor_skip(cursor, 1); break; }
        if( n == size ) { size = size ? 2 * size : 8; column = realloc(column, size * sizeof(HwuconCell*)); }
        position = HwuconCursor_position(cursor);
        quoted_f = HwuconCursor_peek(cursor, 0) == '"';
        name     = _parse_key(cursor);
        if( ! name ) { column[n++] = NULL; HwuconCursor_skip_entry(cursor, "]"); continue; }
        stray = _rest_of_line_free(cursor, ']', &stray_n);
        if( _step_foreign(cursor) ) {
            if( _rest_of_line_free(cursor, ']', &stray_n) ) HwuconCursor_skip_unquoted(cursor);
        } else if( stray ) {
            _separator_fault(cursor, "a column", stray, stray_n);
            cursor->i_col = _blank_end(cursor->text, cursor->text_n, cursor->i_col);
            HwuconCursor_skip_unquoted(cursor);
        }
        cell = _keep(cursor, sizeof(HwuconCell));
        cell->key = _keep_n(cursor, name, strlen(name)); cell->quoted_f = quoted_f;
        cell->path = NULL; cell->path_n = 0;
        free(name);
        if( _column_refused(cursor, cell, column, n, why, sizeof(why)) ) {
            _fault(&found, HWUCON_SYNTAX, cursor->file, position, "%s", why);
            cell = NULL;
        }
        column[n++] = cell;
    }
    cursor->fault = said;
    k = cursor->i_col = _blank_end(cursor->text, cursor->text_n, cursor->i_col);
    if( k < cursor->text_n && cursor->text[k] == ':' )      k = _blank_end(cursor->text, cursor->text_n, k + 1);
    else if( k < cursor->text_n && cursor->text[k] == '[' ) k = cursor->text_n;
    if( k >= cursor->text_n || (cursor->text[k] != '{' && cursor->text[k] != '[') ) {
        _fault(said, HWUCON_SYNTAX, cursor->file, HwuconCursor_position(cursor),
               "behind the columns of '%s' stand its rows, '{' or ': ['; a list is written '%s: [ ... ]'", key, key);
        HwuconFaultList_free(&found);
        free(column);
        return NULL;
    }
    if( ! n ) _fault(&found, HWUCON_SYNTAX, cursor->file, HwuconCursor_position(cursor), "a table has a column");
    rows = _keep(cursor, sizeof(HwuconRows));
    rows->cell = _keep(cursor, (n ? n : 1) * sizeof(HwuconCell*));
    for(i = 0; i < n; ++i) rows->cell[i] = column[i];
    rows->n = n; rows->fault_f = found.n > 0; rows->list_f = cursor->text[k] == '[';
    for(i = 0; i < found.n; ++i) {
        _fault(said, found.fault[i].kind, found.fault[i].file, found.fault[i].position, "%s", found.fault[i].message);
    }
    HwuconFaultList_free(&found);
    free(column);
    return rows;
}

static HwuconFrame*
_push_row(HwuconParse* p, HwuconRows* rows, HwuconNode* node, const HwuconScope* outer, int path,
          const HwuconSection* section)
/* RETURN: the new top frame: the cells up to ']' -- the cursor stands behind
 *         the '[' -- as the members of 'node' that the columns name. A CELL
 *         IS READ AS AN ENTRY, its column as the key: only so does a variant
 *         reach it (README H-86). 'section': the one the row is read in.    */
{
    HwuconCursor* cursor = &p->cursor;
    HwuconFrame*  f      = _push(p, HWUCON_FRAME_ROW, node, _scope(cursor, node, outer, NULL), path);
    f->rows     = rows;
    f->position = HwuconCursor_position(cursor);
    f->position.column -= 1;
    f->owner    = section ? NULL : node;
    f->owner_path = section ? section->owner_path : path;
    f->section  = section;
    f->level    = _keep(cursor, sizeof(HwuconLevel));
    f->fault_f  = rows->fault_f;
    f->line     = cursor->i_line;
    return f;
}

static void
_row_step(HwuconParse* p, HwuconFrame* f)
/* RETURN: nothing; the row has read on: a cell waits on top, or the row has
 *         ended.                                                           */
{
    HwuconCursor*     cursor = &p->cursor;
    HwuconRows*       rows   = f->rows;
    const HwuconCell* cell;
    int               lost_f, after_f = 0;
    if( f->phase == HWUCON_P_READ ) {
        if( f->silent_f ) { cursor->fault = f->fault; _discarded(cursor, p->done); }
        else if( f->section ) _section_entry_end(cursor, f);
        after_f = 1;
    } else {
        _skip_blank(cursor);
        if( _step_foreign(cursor) ) return;
        if( HwuconCursor_peek(cursor, 0) == ']' ) { HwuconCursor_skip(cursor, 1); goto ended; }
        lost_f = cursor->i_line > f->line && _row_begins(cursor, f->fault_f || f->cell_n >= rows->n);
        if( HwuconCursor_at_end(cursor) || HwuconCursor_peek(cursor, 0) == '}' || lost_f ) {
            /* THE NEXT ROW, or what holds the table, begins: the ']' is
             * missing -- said once, and never where a fault ate it.        */
            if( ! (lost_f && f->fault_f && ! rows->fault_f) )
                _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, f->position, "unterminated row: ']' missing");
            if( lost_f ) HwuconCursor_goto(cursor, cursor->i_line, 0);
            f->fault_f = 1;
            goto ended;
        }
        f->fault   = cursor->fault;
        f->fault_n = cursor->fault->n;
        f->after   = HwuconCursor_spot(cursor);
        f->line    = cursor->i_line;
        cell       = f->cell_n < rows->n ? rows->cell[f->cell_n] : NULL;
        f->cell    = cell;
        f->silent_f = 0;
        if( HwuconCursor_peek(cursor, 0) == '@' ) {
            _refused_section(cursor, rows);
            after_f = 1;
        } else if( ! cell ) {
            const HwuconScope* scope = f->scope;
            if( f->cell_n >= rows->n && ! f->fault_f )
                _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, HwuconCursor_position(cursor),
                       "the row has more cells than the table columns (%d)", (int)rows->n);
            f->silent_f   = 1;
            cursor->fault = &cursor->silent;
            f->phase      = HWUCON_P_READ;
            _value(p, 1, scope, 0, -1);
            return;
        } else {
            HwuconNode*          object = f->section ? f->section->body : f->node;
            const HwuconScope*   scope  = f->scope;
            int                  path   = f->path, owner_path = f->owner_path;
            HwuconNode*          owner  = f->owner;
            const HwuconSection* section = f->section;
            HwuconLevel*         level  = f->level;
            if( section ) _section_entry_begin(cursor, f, cell, 0);
            f->phase = HWUCON_P_READ;
            _push_entry(p, object, scope, path, owner, owner_path, section, level)->cell = cell;
            return;
        }
    }
    if( after_f ) {
        size_t      found_n = 0;
        const char* found;
        f->phase   = HWUCON_P_BEGIN;
        f->cell_n += 1;
        if( cursor->i_line == f->after.i_line && cursor->i_col == f->after.i_col ) HwuconCursor_skip(cursor, 1);
        else if( f->fault->n == f->fault_n && cursor->i_line < cursor->line_n ) {
            found = _rest_of_line_free(cursor, ']', &found_n);
            if( _step_foreign(cursor) ) {
                if( (found = _rest_of_line_free(cursor, ']', &found_n)) && *found != '}' ) HwuconCursor_skip_unquoted(cursor);
            } else if( found && *found != '}' ) {
                _separator_fault(cursor, "a cell", found, found_n);
                cursor->i_col = _blank_end(cursor->text, cursor->text_n, cursor->i_col);
                HwuconCursor_skip_unquoted(cursor);
            }
        }
        if( f->fault->n > f->fault_n ) f->fault_f = 1;
        return;
    }
ended:
    if( f->cell_n < rows->n && ! f->fault_f ) {
        HwuconText lacking = { NULL, 0, 0 };
        size_t     i;
        for(i = f->cell_n; i < rows->n; ++i) HwuconText_add(&lacking, "%s'%s'", i > f->cell_n ? ", " : "", rows->cell[i]->key);
        _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, f->position,
               "the row lacks %s; a cell that holds nothing is written 'null'", lacking.text);
        free(lacking.text);
    }
    _end(p, f->node);
}

static void
_rows_step(HwuconParse* p, HwuconFrame* f)
/* RETURN: nothing; the rows of a table that stand in a list have read on: a
 *         row waits on top, or the list has ended.                         */
{
    HwuconCursor* cursor = &p->cursor;
    int           c;
    if( f->phase == HWUCON_P_READ ) {
        size_t      found_n = 0;
        const char* found;
        _append_item(f->node, p->done);
        f->phase = HWUCON_P_BEGIN;
        if( cursor->i_line < cursor->line_n && ! (cursor->i_col == 0 && cursor->i_line > f->line)
            && (found = _rest_of_line_free(cursor, ']', &found_n)) && *found != '}'
            && ! _foreign(cursor->text, cursor->text_n, (size_t)(found - cursor->text), NULL) ) {
            _separator_fault(cursor, "a row", found, found_n);
            cursor->i_col = _blank_end(cursor->text, cursor->text_n, cursor->i_col);
            HwuconCursor_skip_unquoted(cursor);
        }
    }
    _skip_blank(cursor);
    if( _step_foreign(cursor) ) return;
    c = HwuconCursor_peek(cursor, 0);
    if( HwuconCursor_at_end(cursor) || c == '}' ) {
        _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, HwuconCursor_position(cursor),
               "unterminated table: ']' missing%s", HwuconCursor_at_end(cursor) ? "" : " before '}'");
        _end(p, f->node);
        return;
    }
    if( c == ']' ) { HwuconCursor_skip(cursor, 1); _end(p, f->node); return; }
    if( c == '@' ) { _refused_section(cursor, f->rows); return; }
    if( c != '[' ) {
        _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, HwuconCursor_position(cursor),
               "a row of a table is written '[ ... ]', a cell per column");
        _skip_block(cursor, "]");
        return;
    }
    HwuconCursor_skip(cursor, 1);
    f->line  = cursor->i_line;
    f->phase = HWUCON_P_READ;
    {
        HwuconRows*        rows  = f->rows;
        const HwuconScope* scope = f->scope;
        int                path  = _child_item(cursor, f->path, f->node->item_n);
        _push_row(p, rows, _node(HWUCON_OBJECT, HwuconCursor_position(cursor)), scope, path, NULL);
    }
}

static int
_entry_binder(HwuconCursor* cursor, const char* key, size_t key_col)
/* RETURN: 1, the key is bound: the cursor stands before its value, or at
 *         the brace that binds without a sign; 0, it is not (fault
 *         recorded, the parse recovered).                                  */
{
    int c = HwuconCursor_peek(cursor, 0);
    if( c == '{' ) return 1;
    if( c == ':' ) {
        size_t k;
        int    foreign_f;
        HwuconCursor_skip(cursor, 1);
        foreign_f = _step_foreign(cursor);
        if( ! _value_missing(cursor->text, cursor->text_n, cursor->i_col) ) { _skip_space(cursor); return 1; }
        /* A BINDER WITH NO VALUE (intend/61 o-10, ruled 2026-12-19): nothing
         * is written 'null'.                                               */
        if( ! foreign_f )
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, HwuconCursor_position(cursor),
               "a value is missing after ':'; nothing is written 'null'");
        k = _blank_end(cursor->text, cursor->text_n, cursor->i_col);
        if( k < cursor->text_n && strchr(",}]", cursor->text[k]) ) { cursor->i_col = k; return 0; }  /* its closer stays its owner's */
    } else if( c == '+' && HwuconCursor_peek(cursor, 1) == '=' ) {
        _fault(cursor->fault, HWUCON_REFUSED, cursor->file, HwuconCursor_position(cursor), "'+=' does not exist here");
    } else if( c == '=' ) {
        /* ONLY ':' BINDS (intend/61 o-10, ruled 2026-12-19): a key is bound
         * once to what holds; nothing is assigned.                         */
        _fault(cursor->fault, HWUCON_REFUSED, cursor->file, HwuconCursor_position(cursor),
               "'=' does not exist here: a key is bound with ':'");
    } else if( c && c != '\n' && strchr(HWUCON_KEY_STOP, c) && ! strchr(",}]#", c) ) {
        const char* written = cursor->text + key_col;
        size_t      w_n = strcspn(written, ":{="), b = 0;
        while( b < w_n && (written[b] == ' ' || written[b] == '\t') ) ++b;
        while( w_n > b && (written[w_n - 1] == ' ' || written[w_n - 1] == '\t') ) --w_n;
        _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, HwuconCursor_position(cursor),
               "'%c' cannot stand in a bare key: a key with it carries quotes: \"%.*s\"", c, (int)(w_n - b), written + b);
    } else {
        _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, HwuconCursor_position(cursor),
               "expected ':' or '{' after key '%s'", key);
    }
    HwuconCursor_skip_entry(cursor, "}");
    return 0;
}

static size_t
_key_path(HwuconCursor* cursor, const char* key, int quoted_f, const char*** name)
/* RETURN: the number of names of the path 'key' is, '*name' the names; 0, a
 *         name is missing beside a dot. A DOT IN A BARE KEY IS A PATH, as in
 *         HOCON (intend/61 o-10, ruled 2026-12-19): 'a.b.c: 1' states the
 *         member 'c' of 'b' of 'a'. A key in quotes is one key, dots and
 *         all.                                                             */
{
    size_t      n = 1, i = 0;
    const char* k;
    if( ! quoted_f ) for(k = key; *k; ++k) n += *k == '.';
    *name = _keep(cursor, n * sizeof(char*));
    if( n == 1 ) { (*name)[0] = key; return 1; }
    for(k = key; ; ++k) {
        size_t length = strcspn(k, ".");
        if( ! length ) return 0;
        (*name)[i++] = _keep_n(cursor, k, length);
        k += length;
        if( ! *k ) return n;
    }
}

static void
_section_path_fault(HwuconCursor* cursor, const HwuconFrame* f)
/* RETURN: nothing; the fault of a path, or of 'given', in a section. A
 *         SECTION ADAPTS ITS OBJECT MEMBER BY MEMBER, an object in it the
 *         members of the object of that name: written as the object is.    */
{
    HwuconText remedy = { NULL, 0, 0 };
    size_t    k;
    if( f->name_n == 1 ) {
        _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, f->key_position, "'given' stands in no variant section");
        return;
    }
    for(k = 0; k + 1 < f->name_n; ++k) HwuconText_add(&remedy, "%s { ", f->name[k]);
    HwuconText_add(&remedy, "%s: ... }'", f->name[k]);
    for(k = 2; k < f->name_n; ++k) HwuconText_add(&remedy, " }");
    _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, f->key_position,
           "a variant section states keys as its object does, not '%s': '%s", f->key, remedy.text);
    free(remedy.text);
}

static const HwuconNode*
_general_value(HwuconCursor* cursor, const HwuconFrame* f, const HwuconScope* scope, const char* name)
/* RETURN: the value that '{name}' names in the section's entry for 'name'
 *         (ruled 2026-12-21): what the object states generally ABOVE the
 *         section (H-23) -- or, where the entry is read in the general
 *         key's place, the value standing there; NULL, none.               */
{
    const HwuconNode* stated = f->owner;
    HwuconEntry*     entry;
    if( cursor->self_key && ! strcmp(cursor->self_key, name) ) return cursor->self_node;
    if( ! stated ) {
        /* An object in a section: its general object is the value the
         * enclosing entry names, the innermost in scope.                   */
        while( scope && ! scope->self_key ) scope = scope->outer;
        if( scope && scope->object && scope->object->kind == HWUCON_OBJECT ) stated = scope->object;
    }
    entry = stated ? HwuconNode_get((HwuconNode*)stated, name) : NULL;
    return entry ? entry->node : NULL;
}

static void
_entry_begin(HwuconParse* p, HwuconFrame* f)
/* RETURN: nothing; the entry at the cursor is begun: it has ended -- a fault
 *         recorded, the parse recovered -- or it waits for what it needs
 *         read, in the phase that takes it.                                */
{
    HwuconCursor*     cursor      = &p->cursor;
    const HwuconSpot  begin       = HwuconCursor_spot(cursor);
    const HwuconScope* entry_scope = f->scope;
    const int         entry_path  = f->path;
    int               quoted_f    = HwuconCursor_peek(cursor, 0) == '"';
    char*             key;
    const char*       name;
    HwuconEntry*      standing;
    int               apply_f, object_f;
    size_t            k, name_n;
    const HwuconCell* cell = f->cell;
    HwuconRows*       rows = f->rows;
    HwuconRows*       head = NULL;

    if( HwuconCursor_peek(cursor, 0) == '@' && ! cell ) {
        if( rows ) { _refused_section(cursor, rows); _end(p, NULL); return; }
        {
        HwuconNode*  owner = f->owner;
        int         owner_path = f->owner_path, path = f->path;
        HwuconLevel* level = f->level;
        HwuconFrame* s;
        const HwuconScope* scope = f->scope;
        f->phase = HWUCON_P_DONE;
        s = _push(p, HWUCON_FRAME_SECTION, NULL, scope, path);
        s->owner = owner; s->owner_path = owner_path; s->level = level;
        return;
        }
    }
    f->key_position = HwuconCursor_position(cursor);
    if( cell ) {
        /* A CELL: its key stands in the table's head, its value here.      */
        f->key = cell->key; quoted_f = cell->quoted_f;
    } else {
        key = _parse_key(cursor);
        if( ! key ) { HwuconCursor_skip_entry(cursor, "}"); _end(p, NULL); return; }
        f->key = _keep_n(cursor, key, strlen(key));
        free(key);
    }
    if( ! quoted_f && ! strcmp(f->key, "include") ) {
        /* 'include' BARE IS REFUSED, IN QUOTES IT IS A KEY (2026-12-20). */
        _fault(cursor->fault, HWUCON_REFUSED, cursor->file, f->key_position,
               "'include' is not supported: a specification refers to nothing outside its file; a key of that name carries quotes: \"include\"");
        HwuconCursor_skip_entry(cursor, "}");
        _end(p, NULL);
        return;
    }
    /* Blanks only: a comment between a key and its binder leaves the key
     * without one.                                                         */
    if( ! cell ) cursor->i_col = _blank_end(cursor->text, cursor->text_n, cursor->i_col);
    if( ! cell && _step_foreign(cursor) ) {
        /* A FOREIGN CHARACTER IS NAMED AND STEPPED OVER: where the binder
         * stands behind it, the entry is read on (README H-83).            */
        int c = HwuconCursor_peek(cursor, 0);
        if( c != ':' && c != '{' && ! (c == '[' && (quoted_f || strcmp(f->key, "given"))) ) {
            HwuconCursor_skip_entry(cursor, "}");
            _end(p, NULL);
            return;
        }
    }
    if( ! quoted_f && ! strcmp(f->key, "variants") ) {
        _declaration(cursor, f->key_position, f->path == 0 && ! f->section && ! cursor->around && ! cursor->discard);
        _end(p, NULL);
        return;
    }
    /* A FOLDED TABLE (README H-85): the columns stand behind the key.      */
    if( rows ) {
        if( HwuconCursor_peek(cursor, 0) != ':' ) {
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, HwuconCursor_position(cursor),
                   quoted_f ? "a row of a table is written '\"%s\": [ ... ]'" : "a row of a table is written '%s: [ ... ]'", f->key);
            _skip_block(cursor, "}");
            _end(p, NULL);
            return;
        }
    } else if( ! cell && HwuconCursor_peek(cursor, 0) == '[' && (quoted_f || strcmp(f->key, "given")) ) {
        head = _parse_head(cursor, f->key);
        if( ! head ) { HwuconCursor_skip_entry(cursor, "}"); _end(p, NULL); return; }
    }
    if( ! cell && ! _entry_binder(cursor, f->key, begin.i_col) ) { _end(p, NULL); return; }
    if( rows && HwuconCursor_peek(cursor, 0) != '[' ) {
        _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, HwuconCursor_position(cursor),
               "a row of a table is written '[ ... ]', a cell per column");
        _skip_block(cursor, "}");
        _end(p, NULL);
        return;
    }
    name_n = _key_path(cursor, f->key, quoted_f, &f->name);
    if( ! name_n ) {
        _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, f->key_position, "'%s' is no path: a name is missing beside a dot", f->key);
        HwuconCursor_skip_entry(cursor, "}");
        _end(p, NULL);
        return;
    }
    f->name_n = name_n;
    if( f->section && (name_n > 1 || (! quoted_f && ! strcmp(f->key, "given"))) ) {
        _section_path_fault(cursor, f);
        HwuconCursor_skip_entry(cursor, "}");
        _end(p, NULL);
        return;
    }

    f->general_f = ! f->section && ! cursor->mute;
    apply_f      = cursor->apply_f && ! cursor->discard && ! f->section;
    for(k = 0; ; ++k) {
        int given_f = ! quoted_f && ! strcmp(f->name[k], "given");
        if( given_f ) f->member = _child(cursor, f->path, 'g', "");
        else {
            f->member = _child(cursor, f->path, 'k', f->name[k]);
            if( f->general_f && k + 1 < name_n ) cursor->path[f->member].general_kind = HWUCON_KIND_OBJECT;
            if( apply_f && cursor->path[f->member].pick ) {
                /* A SECTION THAT APPLIES OVERRIDES IT: the statement is read
                 * into nothing -- its faults remain faults.                */
                HwuconCursor_goto(cursor, begin.i_line, begin.i_col);
                cursor->discard += 1;
                f->name_n = k + 1;
                f->into   = _discarded(cursor, _node(HWUCON_OBJECT, HwuconCursor_position(cursor)));
                f->phase  = HWUCON_P_DISCARDED;
                {
                    HwuconFrame* again = _push_entry(p, f->into, entry_scope, entry_path, f->into, entry_path, NULL,
                                                     _keep(cursor, sizeof(HwuconLevel)));
                    again->cell = cell; again->rows = rows;
                }
                return;
            }
        }
        if( k + 1 == name_n ) break;
        f->node = _member_object(cursor, f->node, f->name[k], quoted_f, f->key, f->key_position);
        if( ! f->node ) { HwuconCursor_skip_entry(cursor, "}"); _end(p, NULL); return; }
        f->scope = _scope(cursor, f->node, f->scope, NULL);
        f->path  = f->member;
    }
    name = f->name[name_n - 1];

    if( ! quoted_f && ! strcmp(name, "given") ) {
        /* THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates and
         * expressions below, part of no result.                            */
        if( HwuconCursor_peek(cursor, 0) != '{' ) {
            f->phase = HWUCON_P_GIVEN_VALUE;
            _value(p, 0, f->scope, 0, -1);
            return;
        }
        if( ! f->node->private_keys ) f->node->private_keys = _node(HWUCON_OBJECT, f->key_position);
        HwuconCursor_skip(cursor, 1);
        f->phase = HWUCON_P_DONE;
        _push_body(p, f->node->private_keys, '}', f->scope, f->member);
        return;
    }
    if( f->section ) {
        f->scope = _scope(cursor, _general_value(cursor, f, f->scope, name), f->scope, name);
        cursor->self_key = NULL; cursor->self_node = NULL;
    }
    standing    = HwuconNode_get(f->node, name);
    f->standing = standing ? standing->node : NULL;
    /* AN OBJECT, HOWEVER IT IS WRITTEN: '{ }', a table of named rows, a row. */
    object_f    = HwuconCursor_peek(cursor, 0) == '{' || rows;
    if( rows && ! cursor->discard ) {
        if( cursor->path[f->member].row_of == rows ) {
            /* ONE MISTAKE, ONE FAULT: a row stated twice is refused whole.  */
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, f->key_position,
                   "duplicate key '%s'; the first stands, this one is refused", f->key);
            _skip_block(cursor, "}");
            _end(p, NULL);
            return;
        }
        cursor->path[f->member].row_of = rows;
    }
    if( f->section && object_f ) {
        /* AN OBJECT IN A SECTION ADAPTS THE MEMBERS of the general object of
         * its name (ruled 2026-12-21): read as a section of that object.   */
        const HwuconSection* outer = f->section;
        const HwuconSection* inner;
        const HwuconScope*   scope = f->scope;
        HwuconNode*          into;
        HwuconCursor_skip(cursor, 1);
        into = f->into = f->standing && f->standing->kind == HWUCON_OBJECT ? f->standing : _node(HWUCON_OBJECT, f->key_position);
        f->phase = HWUCON_P_SECTION_OBJECT;
        inner    = _section(cursor, _child(cursor, outer->owner_path, 'k', name), f->into, f->member,
                            outer->depth, outer->context, outer->record_f);
        if( rows ) _push_row(p, rows, into, scope, inner->body_path, inner);
        else       _push_section_body(p, into, scope, inner->body_path, NULL, inner)->rows = head;
        return;
    }
    if( f->general_f )
        cursor->path[f->member].general_kind = object_f
            || (f->standing && f->standing->kind == HWUCON_OBJECT) ? HWUCON_KIND_OBJECT : HWUCON_KIND_VALUE;
    if( object_f && f->standing && f->standing->kind == HWUCON_OBJECT ) {
        /* FURTHER MEMBERS OF AN OBJECT THAT STANDS: described, not merged; a
         * member stated twice is refused inside, as any key is.            */
        HwuconNode*        into  = f->standing;
        const HwuconScope* scope = f->scope;
        int                member = f->member;
        HwuconCursor_skip(cursor, 1);
        f->phase = HWUCON_P_DONE;
        if( rows ) _push_row(p, rows, into, scope, member, NULL);
        else       _push_body(p, into, '}', scope, member)->rows = head;
        return;
    }
    f->phase = HWUCON_P_VALUE;
    {
        const HwuconScope* scope  = f->scope;
        int                member = f->member;
        if( head && ! object_f ) {
            /* THE ROWS STAND IN A LIST, an object each.                    */
            HwuconNode* list = _node(HWUCON_LIST, HwuconCursor_position(cursor));
            HwuconCursor_skip(cursor, 1);
            _push(p, HWUCON_FRAME_ROWS, list, scope, member)->rows = head;
        } else if( head || rows ) {
            HwuconCursor_skip(cursor, 1);
            if( rows ) _push_row(p, rows, _node(HWUCON_OBJECT, HwuconCursor_position(cursor)), scope, member, NULL);
            else       _push_body(p, _node(HWUCON_OBJECT, HwuconCursor_position(cursor)), '}', scope, member)->rows = head;
        } else
            _value(p, cell != NULL, scope, member, -1);
    }
}

static void
_enter(HwuconCursor* cursor, HwuconFrame* f, HwuconNode* node)
/* RETURN: nothing; 'node' is the value of the entry's member -- or refused,
 *         where one stands already: the first stands.                      */
{
    if( f->standing ) {
        _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, f->key_position,
               "duplicate key '%s'; the first stands, this one is refused", f->key);
        _discarded(cursor, node);
    } else
        _append_entry(f->node, strdup(f->name[f->name_n - 1]), f->key_position, node);
}

static void
_overridden(HwuconParse* p, HwuconFrame* f)
/* RETURN: nothing; the general statement is read into nothing, and, where it
 *         states its key the first time, THE ENTRY OF THE DEEPEST SECTION
 *         THAT APPLIES IS READ HERE, with the scope of this place: every
 *         relation below sees the variant's value (README H-73). Its faults
 *         were said where the section stands; here it is read without a
 *         word, '{name}' standing for the general value.                   */
{
    HwuconCursor*       cursor = &p->cursor;
    const HwuconPick*   pick   = cursor->path[f->member].pick;
    const HwuconNode*   held   = f->into;
    const HwuconSection* section;
    size_t              k;
    cursor->discard -= 1;
    if( cursor->path[f->member].applied_f ) { _end(p, NULL); return; }
    cursor->path[f->member].applied_f = 1;
    /* THE GENERAL VALUE: the statement just read into nothing holds it,
     * perhaps down a path.                                                 */
    for(k = 0; k < f->name_n && held; ++k) {
        const HwuconEntry* entry = held->kind == HWUCON_OBJECT ? HwuconNode_get((HwuconNode*)held, f->name[k]) : NULL;
        held = entry ? entry->node : NULL;
    }
    f->after  = HwuconCursor_spot(cursor);
    f->around = cursor->around;
    f->fault  = cursor->fault;
    f->phase  = HWUCON_P_PICKED;
    HwuconCursor_goto(cursor, pick->place.i_line, pick->place.i_col);
    cursor->around   = pick->context;
    cursor->self_key = f->name[f->name_n - 1]; cursor->self_node = held;
    cursor->fault    = &cursor->silent;
    cursor->mute    += 1;
    section = _section(cursor, f->path, NULL, pick->body_path, pick->depth, pick->context, 0);
    _push_entry(p, f->node, f->scope, pick->body_path, f->node, f->path, section, _keep(cursor, sizeof(HwuconLevel)))->cell = pick->cell;
}

static void
_unmuted(HwuconCursor* cursor, const HwuconFrame* f)
/* RETURN: nothing; a silent reading has ended: what was found is said again. */
{ cursor->mute -= 1; cursor->fault = f->fault; }

static void
_entry_step(HwuconParse* p, HwuconFrame* f)
/* RETURN: nothing; the entry has gone on, or ended.                        */
{
    HwuconCursor* cursor = &p->cursor;
    switch( f->phase ) {
    case HWUCON_P_BEGIN:    _entry_begin(p, f); return;
    case HWUCON_P_DISCARDED: _overridden(p, f);  return;
    case HWUCON_P_PICKED:
        _unmuted(cursor, f);
        cursor->self_key = NULL; cursor->self_node = NULL;
        cursor->around   = f->around;
        HwuconCursor_goto(cursor, f->after.i_line, f->after.i_col);
        break;
    case HWUCON_P_GIVEN_VALUE:
        _discarded(cursor, p->done);
        _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, f->key_position,
               "'given' holds the keys that templates and expressions name; it is written 'given { ... }'");
        break;
    case HWUCON_P_SECTION_OBJECT:
        if( f->standing != f->into ) _enter(cursor, f, f->into);
        break;
    case HWUCON_P_VALUE:
        /* NULL: the value parser has recovered already.                    */
        if( ! p->done ) break;
        if( f->general_f )
            cursor->path[f->member].general_kind = p->done->kind == HWUCON_OBJECT ? HWUCON_KIND_OBJECT : HWUCON_KIND_VALUE;
        _enter(cursor, f, p->done);
        break;
    default:
        break;
    }
    _end(p, NULL);
}

static char*
_section_fault(HwuconCursor* cursor, const char* word, const HwuconLevel* level)
/* RETURN: a new text, what is wrong with a section for the variant 'word' at
 *         this place; NULL, nothing.                                       */
{
    HwuconText               text = { NULL, 0, 0 };
    size_t                   i, n = strlen(word), space_n = _namespace_length(word);
    const HwuconLevelSection* s;
    const HwuconAround*      around;
    int                      found_f = 0;
    if( ! *word ) {
        HwuconText_add(&text, "'@' alone names no variant: a section is '@<NAMESPACE>.<VARIANT> { ... }'");
        return text.text;
    }
    if( space_n == n ) {
        HwuconText_add(&text, "'@%s' names no variant: a section names a variant with its namespace, ", word);
        for(i = 0; i < cursor->declared_n; ++i) {
            const char* v   = cursor->declared[i].path;
            size_t      v_n = strlen(v);
            if( v_n <= n || v[v_n - n - 1] != '.' || strcmp(v + v_n - n, word) ) continue;
            HwuconText_add(&text, "%s'@%s'", found_f ? " or " : "", v);
            found_f = 1;
        }
        if( ! found_f ) HwuconText_add(&text, "'@<NAMESPACE>.%s'", word);
        return text.text;
    }
    if( ! _declared(cursor, word) ) {
        HwuconText_add(&text, "'@%s' is not declared", word);
        for(i = 0; i < cursor->declared_n; ++i) {
            const char* v = cursor->declared[i].path;
            if( ! strchr(v, '.') || ! _same_namespace_f(v, word) ) continue;
            if( ! found_f ) HwuconText_add(&text, "; '%.*s' has ", (int)space_n, word);
            HwuconText_add(&text, "%s@%s", found_f ? ", " : "", v);
            found_f = 1;
        }
        if( ! found_f ) HwuconText_add(&text, ": 'variants [ ... ]' above declares no namespace '%.*s'", (int)space_n, word);
        return text.text;
    }
    if( level->first && ! _same_namespace_f(level->first, word) ) {
        HwuconText_add(&text, "'@%s' stands beside '@%s': the sections of one level select within one namespace", word, level->first);
        return text.text;
    }
    for(s = level->section; s; s = s->next) if( ! strcmp(s->word, word) ) {
        HwuconText_add(&text, "'@%s' stands twice at this level", word);
        return text.text;
    }
    for(around = cursor->around; around; around = around->outer) {
        size_t root_n = strcspn(word, "."), outer_n = strlen(around->word);
        if( strcspn(around->word, ".") != root_n || strncmp(around->word, word, root_n) ) continue;
        if( strncmp(word, around->word, outer_n) || word[outer_n] != '.' )
            HwuconText_add(&text, "'@%s' inside '@%s' can never apply", word, around->word);
        break;
    }
    return text.text;
}

static const HwuconLevelSection*
_level_section(const HwuconLevel* level, const char* word)
/* RETURN: the section for 'word' that stands at this level; NULL, none.    */
{
    const HwuconLevelSection* s;
    for(s = level->section; s && strcmp(s->word, word); s = s->next) {}
    return s;
}

static const char*
_section_word(HwuconCursor* cursor, int base_f, int* foreign_f)
/* RETURN: the variant named behind the '@' at the cursor, "" where none is;
 *         it is stepped over, and the blanks behind it -- foreign characters
 *         too, behind the '@' only where it is no relation's ('base_f'):
 *         '*foreign_f' is 1 then.                                          */
{
    const char* rest;
    const char* word;
    HwuconCursor_skip(cursor, 1);
    if( ! base_f && _step_foreign(cursor) ) *foreign_f = 1;
    rest = cursor->i_col < cursor->text_n ? cursor->text + cursor->i_col : "";
    word = _keep_n(cursor, rest, _variant_path_length(rest));
    HwuconCursor_skip(cursor, strlen(word));
    cursor->i_col = _blank_end(cursor->text, cursor->text_n, cursor->i_col);
    if( _step_foreign(cursor) ) *foreign_f = 1;
    return word;
}

static void
_section_begin(HwuconParse* p, HwuconFrame* f)
/* RETURN: nothing; the head of the variant section '@NAMESPACE.NAME { ... }'
 *         at the cursor is read: the frame has ended (fault recorded), or
 *         waits to read its bodies. It applies where its variant is handed
 *         in and every section around it applies; every section is read for
 *         its faults in every reading (README H-70 .. H-74).               */
{
    HwuconCursor*      cursor   = &p->cursor;
    HwuconPosition     position = HwuconCursor_position(cursor), base_position = position;
    HwuconLevelSection* self;
    HwuconAround*      around;
    int                foreign_f = 0;
    const char*        word = _section_word(cursor, 0, &foreign_f);
    const char*        base = NULL;
    char*              fault;
    int                ok_f, applies = 0;
    size_t             i;
    /* A VARIANT RELATION (ruled 2026-12-21): '@OS.MACOS : @OS.BSD { ... }' --
     * here MACOS reads as BSD does, and as its own entries say.            */
    if( HwuconCursor_peek(cursor, 0) == ':' ) {
        HwuconCursor_skip(cursor, 1);
        cursor->i_col = _blank_end(cursor->text, cursor->text_n, cursor->i_col);
        if( _step_foreign(cursor) ) foreign_f = 1;
        base_position = HwuconCursor_position(cursor);
        base          = HwuconCursor_peek(cursor, 0) == '@' ? _section_word(cursor, 1, &foreign_f) : "";
    }
    if( HwuconCursor_peek(cursor, 0) != '{' ) {
        if( ! foreign_f ) _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, HwuconCursor_position(cursor),
               "a variant section is written '@%s { ... }'", *word ? word : "<NAMESPACE>.<VARIANT>");
        HwuconCursor_skip_entry(cursor, "}");
        _end(p, NULL);
        return;
    }
    HwuconCursor_skip(cursor, 1);
    f->position = position;
    f->after    = HwuconCursor_spot(cursor);
    fault       = _section_fault(cursor, word, f->level);
    ok_f        = ! fault;
    if( fault ) _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, position, "%s", fault);
    free(fault);
    if( ok_f && base ) {
        const char* faulty = base;
        base = NULL;
        if( ! *faulty )
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, base_position,
                   "'@%s :' relates to a section: '@%s : @<NAMESPACE>.<VARIANT> { ... }'", word, word);
        else if( ! _same_namespace_f(faulty, word) )
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, base_position,
                   "'@%s' lies in another namespace than '@%s': a variant relates to one of its own namespace", faulty, word);
        else if( ! _level_section(f->level, faulty) )
            _fault(cursor->fault, HWUCON_SYNTAX, cursor->file, base_position,
                   "'@%s : @%s': no section '@%s' stands above at this level; a variant relates to one stated before it",
                   word, faulty, faulty);
        else
            base = faulty;
    }
    f->member = _child(cursor, f->path, '@', word);
    if( ok_f ) {
        if( ! f->level->first ) f->level->first = word;
        _name_list_add(cursor->seen, word);
        self = _keep(cursor, sizeof(HwuconLevelSection));
        self->word = word; self->place = f->after; self->body_path = f->member; self->base = base;
        self->next = f->level->section;
        f->base    = base ? _level_section(f->level, base) : NULL;
        f->level->section = self;
        if( ! cursor->discard && (! cursor->around || cursor->around->applies) )
            for(i = 0; i < cursor->name_n; ++i) applies |= ! strcmp(cursor->name[i], word);
        if( applies ) _name_list_add(cursor->triggered, word);
    }
    around = _keep(cursor, sizeof(HwuconAround));
    around->outer = cursor->around; around->word = word; around->applies = applies;
    around->depth = cursor->around ? cursor->around->depth + 1 : 1;
    cursor->around = around;
    /* THE SECTIONS IT RELATES TO apply here as well, beneath it, in the
     * reading that picks.                                                  */
    if( ! applies || cursor->apply_f ) f->base = NULL;
    f->phase = HWUCON_P_BASE;
    f->fault = cursor->fault;
}

static void
_section_step(HwuconParse* p, HwuconFrame* f)
/* RETURN: nothing; the section has gone on: a body waits on top -- of one it
 *         relates to, read again in silence, picking, each a step shallower
 *         than the one that names it; then its own -- or it has ended.     */
{
    HwuconCursor*      cursor = &p->cursor;
    const HwuconAround* around;
    HwuconNode*        body;
    if( f->phase == HWUCON_P_BEGIN ) { _section_begin(p, f); return; }
    around = cursor->around;
    if( f->phase == HWUCON_P_BODY ) { cursor->around = around->outer; _end(p, NULL); return; }
    if( f->base_k ) _unmuted(cursor, f);
    body = _discarded(cursor, _node(HWUCON_OBJECT, f->position));
    if( f->base ) {
        const HwuconLevelSection* base = f->base;
        const HwuconSection*     section;
        f->base    = base->base ? _level_section(f->level, base->base) : NULL;
        f->base_k += 1;
        section    = _section(cursor, f->owner_path, _discarded(cursor, _node(HWUCON_OBJECT, f->position)),
                              base->body_path, around->depth - f->base_k / 1000.0, around, 1);
        HwuconCursor_goto(cursor, base->place.i_line, base->place.i_col);
        cursor->mute += 1;
        cursor->fault = &cursor->silent;
        _push_section_body(p, body, f->scope, base->body_path, f->owner, section);
        return;
    }
    HwuconCursor_goto(cursor, f->after.i_line, f->after.i_col);
    f->phase = HWUCON_P_BODY;
    _push_section_body(p, body, f->scope, f->member, f->owner,
                       _section(cursor, f->owner_path, body, f->member, around->depth, around,
                                around->applies && ! cursor->apply_f));
}

static HwuconNode*
_parse_document(HwuconParse* p, const HwuconScope* outer)
/* RETURN: the object of every entry up to the text's end -- the document --
 *         read inside 'outer', the symbol tables handed in.                */
{
    HwuconCursor* cursor = &p->cursor;
    HwuconNode*  document;
    size_t       i;
    _push_body(p, _node(HWUCON_OBJECT, HwuconCursor_position(cursor)), 0, outer, 0);
    while( p->n ) {
        HwuconFrame* f = &p->stack[p->n - 1];
        switch( f->kind ) {
        case HWUCON_FRAME_BODY:   _body_step(p, f);    break;
        case HWUCON_FRAME_ENTRY:  _entry_step(p, f);   break;
        case HWUCON_FRAME_SECTION: _section_step(p, f); break;
        case HWUCON_FRAME_LIST:   _list_step(p, f);    break;
        case HWUCON_FRAME_JOINED:  _joined_step(p, f);  break;
        case HWUCON_FRAME_ROW:     _row_step(p, f);     break;
        case HWUCON_FRAME_ROWS:    _rows_step(p, f);    break;
        }
    }
    document = p->done;
    if( cursor->declared_n ) {
        document->variant   = malloc(cursor->declared_n * sizeof(char*));
        document->variant_n = cursor->declared_n;
        for(i = 0; i < cursor->declared_n; ++i) document->variant[i] = strdup(cursor->declared[i].path);
    }
    _check_adapted(cursor);
    return document;
}

static int
_name_cmp(const void* a, const void* b)
/* RETURN: the order of two names.                                          */
{ return strcmp(*(const char* const*)a, *(const char* const*)b); }

static char*
_names_ok(const char** name, size_t name_n)
/* RETURN: NULL, every one of the sorted names is one of a variant, no two
 *         of one namespace; else what is wrong with them, the caller's to
 *         free.                                                            */
{
    HwuconText text = { NULL, 0, 0 };
    size_t     i, k;
    for(i = 0; i < name_n; ++i) {
        size_t n = strlen(name[i]);
        if( ! n || _variant_path_length(name[i]) != n || ! strchr(name[i], '.') ) {
            HwuconText_add(&text, "'%s' names no variant: a variant is '<NAMESPACE>.<NAME>', without '@'", name[i]);
            return text.text;
        }
        for(k = 0; k < i; ++k) if( _same_namespace_f(name[k], name[i]) ) {
            HwuconText_add(&text, "'%s' and '%s' lie in one namespace, '%.*s': a reading selects one variant of a namespace",
                           name[k], name[i], (int)_namespace_length(name[i]), name[i]);
            return text.text;
        }
    }
    return NULL;
}

static char*
_names_declared(const HwuconCursor* cursor)
/* RETURN: NULL, every variant the text is read for is declared -- or the
 *         text declares nothing; else which is not, the caller's to free.  */
{
    HwuconText text = { NULL, 0, 0 };
    size_t    i, k;
    if( ! cursor->declared_n ) return NULL;
    for(i = 0; i < cursor->name_n && _declared(cursor, cursor->name[i]); ++i) {}
    if( i == cursor->name_n ) return NULL;
    HwuconText_add(&text, "'%s' is not declared by the text or a symbol table handed in; declared: ", cursor->name[i]);
    for(k = 0, i = 0; i < cursor->declared_n; ++i)
        if( strchr(cursor->declared[i].path, '.') ) HwuconText_add(&text, "%s@%s", k++ ? ", " : "", cursor->declared[i].path);
    return text.text;
}

static void
_reading_begin(HwuconCursor* cursor, const HwuconReading* reading)
/* RETURN: nothing; the cursor stands at the text's beginning, and of what an
 *         earlier reading found only the picks are left.                   */
{
    size_t i, k;
    HwuconCursor_goto(cursor, 0, 0);
    cursor->declared_n = 0; cursor->declared_f = 0; cursor->pending_n = 0;
    for(i = 0; i < reading->given_n; ++i)
        for(k = 0; k < reading->given[i]->variant_n; ++k) _declare(cursor, reading->given[i]->variant[k], 0);
    for(i = 0; i < cursor->path_n; ++i) {
        cursor->path[i].general_kind = HWUCON_KIND_NONE;
        cursor->path[i].applied_f    = 0;
        cursor->path[i].refused_f    = 0;
    }
}

static int
_picks_that_stand(HwuconCursor* cursor)
/* RETURN: 1, a section's entry is picked for a value some object states; 0,
 *         none. A VARIANT ADAPTS WHAT STANDS (H-73): an entry picked for a
 *         key its object does not state as a value is a fault, and applies
 *         nowhere.                                                         */
{
    size_t i;
    int    result = 0;
    for(i = 0; i < cursor->path_n; ++i) {
        if( cursor->path[i].general_kind != HWUCON_KIND_VALUE ) cursor->path[i].pick = NULL;
        if( cursor->path[i].pick ) result = 1;
    }
    return result;
}

static void
_faults_cut(HwuconFaultList* self, size_t n)
/* RETURN: nothing; the first 'n' faults stand, the others are given back.  */
{ while( self->n > n ) free(self->fault[--self->n].message); }

static HwuconNode*
_nothing_read(HwuconNode* document)
/* RETURN: the empty document, 'document' given back: what a reading leaves
 *         that did not reach the text's end.                               */
{
    HwuconPosition first;
    first.line = 1; first.column = 1;
    HwuconNode_free(document);
    return _node(HWUCON_OBJECT, first);
}

static HwuconNode*
_reading_fault(HwuconFaultList* fault, const char* file, char* message)
/* RETURN: the empty document; the reading that cannot be stands in 'fault',
 *         of the kind HWUCON_READING and at no place; 'message' is given
 *         back.                                                            */
{
    HwuconPosition nowhere;
    nowhere.line = 0; nowhere.column = 0;
    _fault(fault, HWUCON_READING, file, nowhere, "%s", message);
    free(message);
    return _nothing_read(NULL);
}

static HwuconNode*
_parse_lines(const HwuconSourceLine* line, size_t line_n, const char* file, HwuconFaultList* fault,
             const HwuconReading* reading)
/* RETURN: the document, read for the variants and with the symbol tables of
 *         'reading' ('HwuconReading'); every fault found appended to 'fault'.
 *         THE EMPTY DOCUMENT where the reading did not reach the text's end:
 *         'reading' names no variant, two of one namespace, or one that
 *         neither the text nor a symbol table handed in declares -- one
 *         fault of the kind HWUCON_READING says which -- or the room for
 *         faults is full. A text that declares nothing reads as it stands,
 *         whatever is named.                                               */
{
    HwuconParse       p;
    HwuconCursor*     cursor   = &p.cursor;
    HwuconNode*       document = NULL;
    const HwuconScope* outer    = NULL;
    const char**      name     = NULL;
    char*             refused  = NULL;
    size_t            i, name_n = 0, fault_n = fault->n;
    if( reading->allocator )
        return _reading_fault(fault, file, strdup("an allocator is not taken yet: the memory is the C library's"));
    if( reading->variant_n ) {
        const char** sorted = malloc(reading->variant_n * sizeof(char*));
        for(i = 0; i < reading->variant_n; ++i) sorted[i] = reading->variant[i];
        qsort(sorted, reading->variant_n, sizeof(char*), _name_cmp);
        for(i = 0; i < reading->variant_n; ++i)
            if( ! name_n || strcmp(sorted[name_n - 1], sorted[i]) ) sorted[name_n++] = sorted[i];
        name    = sorted;
        refused = _names_ok(name, name_n);
        if( refused ) { free(name); return _reading_fault(fault, file, refused); }
    }
    memset(&p, 0, sizeof(p));
    HwuconCursor_init(cursor, line, line_n, file, fault);
    cursor->name = name; cursor->name_n = name_n;
    cursor->seen = reading->seen; cursor->triggered = reading->triggered;
    cursor->fault_stop = reading->fault_max ? fault_n + reading->fault_max : 0;
    HwuconFaultList_init(&cursor->silent);
    (void)_child(cursor, 0, 'g', "");                  /* the document is path 0 */
    for(i = reading->given_n; i > 0; --i) {
        const HwuconNode* table = reading->given[i - 1];
        if( ! table->entry_n && ! table->private_keys ) continue;   /* a declaration of variants alone */
        outer = _scope(cursor, table, outer, NULL);
        cursor->handed_f = 1;
    }
    _reading_begin(cursor, reading);
    document = _parse_document(&p, outer);
    if( name_n && ! _stopped_f(cursor) ) {
        /* TWO READINGS (README H-73): the first finds where the sections
         * that apply stand; where none does, it is the answer. The second
         * puts each section's entry where the general one stands, so that
         * every relation below it reads the variant's value.              */
        refused = _names_declared(cursor);
        if( refused ) {
            _faults_cut(fault, fault_n);
            document = _nothing_read(document);
            _fault(fault, HWUCON_READING, file, document->position, "%s", refused);
            fault->fault[fault->n - 1].position.line   = 0;
            fault->fault[fault->n - 1].position.column = 0;
            free(refused);
        } else if( _picks_that_stand(cursor) ) {
            HwuconNode_free(document);
            _faults_cut(fault, fault_n);
            cursor->apply_f = 1;
            _reading_begin(cursor, reading);
            document = _parse_document(&p, outer);
        }
    }
    if( _stopped_f(cursor) ) {
        /* THE ROOM FOR FAULTS IS FULL (o-17): what was said after the last
         * that fits is of a text cut short, and so is the document.        */
        _faults_cut(fault, cursor->fault_stop);
        document = _nothing_read(document);
    }
    for(i = 0; i < cursor->trash_n; ++i) HwuconNode_free(cursor->trash[i]);
    while( cursor->block ) { HwuconBlock* next = cursor->block->next; free(cursor->block); cursor->block = next; }
    HwuconFaultList_free(&cursor->silent);
    free(cursor->trash); free(cursor->path); free(cursor->bucket); free(cursor->declared); free(cursor->pending);
    free(p.stack); free(name);
    return document;
}

/* ------------------------------------------------------- what 'parse' reads */
typedef struct { char* text; size_t n; int line, column; } HwuconDecoded;

static void
_decoded_step(HwuconDecoded* self, unsigned long code, int* cr_f)
/* RETURN: nothing; the code point stands at the text's end in UTF-8, and
 *         line and column are those behind it. 'cr_f': the one before it
 *         was a CR, so that a LF now ends no second line.                  */
{
    char* out = self->text + self->n;
    if(      code < 0x80 )    { *out++ = (char)code; }
    else if( code < 0x800 )   { *out++ = (char)(0xC0 | (code >> 6));  *out++ = (char)(0x80 | (code & 0x3F)); }
    else if( code < 0x10000 ) { *out++ = (char)(0xE0 | (code >> 12)); *out++ = (char)(0x80 | ((code >> 6) & 0x3F));
                                *out++ = (char)(0x80 | (code & 0x3F)); }
    else                      { *out++ = (char)(0xF0 | (code >> 18)); *out++ = (char)(0x80 | ((code >> 12) & 0x3F));
                                *out++ = (char)(0x80 | ((code >> 6) & 0x3F)); *out++ = (char)(0x80 | (code & 0x3F)); }
    self->n = (size_t)(out - self->text);
    if(      code == '\n' && *cr_f ) { }
    else if( code == '\n' || code == '\r' ) { self->line += 1; self->column = 1; }
    else                                    { self->column += 1; }
    *cr_f = code == '\r';
}

static size_t
_utf8_code(const unsigned char* at, size_t n, unsigned long* code)
/* RETURN: the number of bytes of the code point that begins at 'at', 'n'
 *         bytes remaining, '*code' it; 0, no code point of UTF-8 begins
 *         there -- a byte that begins none, a sequence cut short, one
 *         longer than its value needs, half a surrogate pair, or a value
 *         beyond U+10FFFF.                                                 */
{
    static const unsigned long least[5] = { 0, 0, 0x80, 0x800, 0x10000 };
    size_t        i, length;
    unsigned long value;
    if(      at[0] < 0x80 )           { *code = at[0]; return 1; }
    else if( (at[0] & 0xE0) == 0xC0 ) { length = 2; value = at[0] & 0x1F; }
    else if( (at[0] & 0xF0) == 0xE0 ) { length = 3; value = at[0] & 0x0F; }
    else if( (at[0] & 0xF8) == 0xF0 ) { length = 4; value = at[0] & 0x07; }
    else                              return 0;
    if( length > n ) return 0;
    for(i = 1; i < length; ++i) {
        if( (at[i] & 0xC0) != 0x80 ) return 0;
        value = (value << 6) | (at[i] & 0x3F);
    }
    if( value < least[length] || value > 0x10FFFF || (value >= 0xD800 && value <= 0xDFFF) ) return 0;
    *code = value;
    return length;
}

static size_t
_utf16_code(const unsigned char* at, size_t n, int big_f, unsigned long* code)
/* RETURN: the number of bytes of the code point that begins at 'at', 'n'
 *         bytes remaining, '*code' it; 0, no code point of UTF-16 begins
 *         there -- half a unit, or half a surrogate pair.                  */
{
    unsigned long unit, low;
    if( n < 2 ) return 0;
    unit = big_f ? ((unsigned long)at[0] << 8) | at[1] : ((unsigned long)at[1] << 8) | at[0];
    if( unit < 0xD800 || unit > 0xDFFF ) { *code = unit; return 2; }
    if( unit > 0xDBFF || n < 4 ) return 0;
    low = big_f ? ((unsigned long)at[2] << 8) | at[3] : ((unsigned long)at[3] << 8) | at[2];
    if( low < 0xDC00 || low > 0xDFFF ) return 0;
    *code = 0x10000 + ((unit - 0xD800) << 10) + (low - 0xDC00);
    return 4;
}

static const char*
_decoded(HwuconDecoded* self, const char* text, size_t text_n)
/* RETURN: NULL, 'self->text' holds the 'text_n' bytes at 'text' as UTF-8,
 *         'self->n' bytes and a zero behind them -- read as their byte
 *         order mark says: UTF-16 of either order behind its mark, else
 *         UTF-8, its mark dropped. Else the name of what they are not,
 *         "UTF-8" or "UTF-16"; 'self->line' and 'self->column' are the
 *         place of the first byte that does not fit. The caller frees
 *         'self->text'.                                                    */
{
    const unsigned char* at    = (const unsigned char*)text;
    const unsigned char* end   = at + text_n;
    int                  wide_f = 0, big_f = 0, cr_f = 0;
    if(      text_n >= 2 && at[0] == 0xFF && at[1] == 0xFE ) { wide_f = 1; at += 2; }
    else if( text_n >= 2 && at[0] == 0xFE && at[1] == 0xFF ) { wide_f = 1; big_f = 1; at += 2; }
    else if( text_n >= 3 && at[0] == 0xEF && at[1] == 0xBB && at[2] == 0xBF ) { at += 3; }
    /* a unit of UTF-16 is at most three bytes of UTF-8, a pair four        */
    self->text = malloc((wide_f ? 2 : 1) * text_n + 1);
    self->n    = 0; self->line = 1; self->column = 1;
    while( at < end ) {
        unsigned long code   = 0;
        size_t        length = wide_f ? _utf16_code(at, (size_t)(end - at), big_f, &code)
                                      : _utf8_code(at, (size_t)(end - at), &code);
        if( ! length ) return wide_f ? "UTF-16" : "UTF-8";
        _decoded_step(self, code, &cr_f);
        at += length;
    }
    self->text[self->n] = '\0';
    return NULL;
}

static HwuconSourceLine*
_source_lines(char* text, size_t text_n, size_t* line_n)
/* RETURN: the lines of 'text', '*line_n' of them, numbered from 1; the
 *         caller frees them. EVERY LINE END IS ONE (ruled 2026-12-20): CR
 *         LF, CR alone and LF alone; each is replaced by a zero in 'text',
 *         which the lines point into.                                      */
{
    HwuconSourceLine* result;
    size_t            i, n = 1;
    for(i = 0; i < text_n; ++i) n += text[i] == '\n' || (text[i] == '\r' && text[i + 1] != '\n');
    result = malloc(n * sizeof(HwuconSourceLine));
    result[0].text = text; result[0].line = 1; result[0].column_offset = 0;
    for(n = 1, i = 0; i < text_n; ++i) {
        if( text[i] != '\n' && text[i] != '\r' ) continue;
        if( text[i] == '\r' && text[i + 1] == '\n' ) { text[i] = '\0'; ++i; }
        text[i] = '\0';
        result[n].text = text + i + 1; result[n].line = (int)n + 1; result[n].column_offset = 0;
        n += 1;
    }
    *line_n = n;
    return result;
}

HwuconNode*
Hwucon_parse(const char* text, size_t text_n, const char* file, HwuconFaultList* fault, const HwuconReading* reading)
/* RETURN: the document -- an object holding every entry of the outermost
 *         level, possibly none -- of the 'text_n' bytes at 'text'; every
 *         fault found appended to 'fault', none on a clean parse. 'file'
 *         names the file in the faults. 'reading' says what the text is
 *         read for ('HwuconReading'); NULL: for no variant, no symbol table
 *         handed in, every fault collected.
 *         THE EMPTY DOCUMENT where the reading did not reach the text's
 *         end: the bytes are no text (one fault: 'no UTF-8 stands here'),
 *         the reading cannot be (one fault of the kind HWUCON_READING), or
 *         the room for faults is full. THE CALLER FREES IT, always
 *         ('HwuconNode_free').
 *
 * THE BYTES ARE THOSE OF A TEXT FILE (README H-67): UTF-8, with or without
 * its mark, or UTF-16 of either order behind its mark; a line ends by LF,
 * CR LF or CR.                                                             */
{
    static const HwuconReading nothing;
    HwuconDecoded     decoded;
    HwuconSourceLine* line;
    HwuconNode*       document;
    size_t            line_n;
    const char*       not_this = _decoded(&decoded, text, text_n);
    if( ! reading ) reading = &nothing;
    if( not_this ) {
        HwuconPosition at;
        at.line = decoded.line; at.column = decoded.column;
        _fault(fault, HWUCON_SYNTAX, file, at, "no %s stands here", not_this);
        free(decoded.text);
        return _nothing_read(NULL);
    }
    line     = _source_lines(decoded.text, decoded.n, &line_n);
    document = _parse_lines(line, line_n, file, fault, reading);
    free(line); free(decoded.text);
    return document;
}

HwuconNode*
Hwucon_parse_stream(FILE* stream, const char* file, HwuconFaultList* fault, const HwuconReading* reading)
/* RETURN: the document of what 'stream' holds from where it stands to its
 *         end, as 'Hwucon_parse' reads it; the stream stays open, and the
 *         caller's. Open it for bytes ("rb"): the line ends are the
 *         parser's to read.                                                */
{
    char*       text   = NULL;
    size_t      n      = 0, size = 0, got;
    HwuconNode* document;
    do {
        size = size ? 2 * size : 4096;
        text = realloc(text, size);
        got  = fread(text + n, 1, size - n, stream);
        n   += got;
    } while( n == size );
    document = Hwucon_parse(text, n, file, fault, reading);
    free(text);
    return document;
}
