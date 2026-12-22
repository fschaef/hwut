/* SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: PARSE THE HOCON SUBSET OF THE SPECIFICATION LANGUAGE INTO THE
 *          ANNOTATED TREE -- the port of 'python/hwut_hocon.py': every key,
 *          every value and every block carries its file-relative position.
 *
 *     HoconSourceLine line[] = { { "a: 1", 1, 0 }, { "b: \"x\"", 2, 0 } };
 *     HoconFaultList  fault;
 *     HoconNode*      document;
 *     HoconFaultList_init(&fault);
 *     document = Hocon_parse(line, 2, "f.hocon", &fault);
 *     ... HoconNode_get(document, "a")->node->value.i ...
 *     HoconNode_free(document); HoconFaultList_free(&fault);
 *
 * THE LANGUAGE, HWUCON ('hwut/hwucon/'), word for word Python's: nested
 * objects, lists, numbers in every radix (with '_' as a visual helper, and
 * roman '0rIV'), 'true'/'false', 'null', '#' and '//' comments, ':' before a
 * value (or a brace directly after a key), ',' or the line's end between two
 * entries. A bare key is HOCON's unquoted text and a dot in it a path; a key
 * in quotes is one key.
 * A STRING VALUE IS WRITTEN IN DOUBLE QUOTES; a text of several lines in
 * triple quotes, laid out as 'inspect.cleandoc' lays it out. 'include',
 * '${...}' and '+=' are refused by name. Every integer is 64-bit signed;
 * hexadecimal, binary and octal are 64-bit patterns (0xFFFF_FFFF_FFFF_FFFF is
 * -1). '$"..."' fills in the strings of keys above, '!{ ... }' computes an
 * integer from them (intend/61), '~[ ... ]' joins lists. '@OS.WINDOWS { }'
 * adapts its object where the text is read for that variant.
 *
 * The parser accumulates faults and recovers at the next line; it never
 * fails. The fault messages are Python's, character for character.
 * _____________________________________________________________________________
 */
#ifndef HWUT_HOCON_H
#define HWUT_HOCON_H

#include <stddef.h>

typedef struct { int line; int column; } HoconPosition;

typedef enum { HOCON_SYNTAX, HOCON_REFUSED } HoconFaultKind;

typedef struct {
    HoconFaultKind kind;
    const char*    file;            /* as given to 'Hocon_parse'            */
    HoconPosition  position;
    char*          message;
} HoconFault;

typedef struct { HoconFault* fault; size_t n, capacity; } HoconFaultList;

typedef struct {
    const char* text;               /* the line, without its newline        */
    int         line;
    int         column_offset;      /* what was removed before 'text'       */
} HoconSourceLine;

typedef enum { HOCON_SCALAR, HOCON_LIST, HOCON_OBJECT } HoconNodeKind;

/* A scalar's value; HOCON_NOT_A_TOKEN only where Python's parser, too, binds
 * its '_NOT_A_TOKEN' marker into a node (a sign before a signed number).   */
typedef enum { HOCON_NULL, HOCON_BOOL, HOCON_INT, HOCON_FLOAT, HOCON_STR, HOCON_NOT_A_TOKEN } HoconValueKind;

struct HoconNode;
typedef struct { char* key; HoconPosition key_position; struct HoconNode* node; } HoconEntry;

typedef struct HoconNode {
    HoconNodeKind  kind;
    HoconPosition  position;
    /* HOCON_SCALAR */
    HoconValueKind value_kind;
    union { int b; long long i; double f; char* s; } value;
    /* HOCON_LIST */
    struct HoconNode** item;   size_t item_n, item_capacity;
    /* HOCON_OBJECT */
    HoconEntry*        entry;  size_t entry_n, entry_capacity;
    struct HoconNode*  private_keys;   /* its 'given { }' block, no entry of it; NULL, none */
    /* THE VARIANTS DECLARED, the document's and a symbol table's: paths
     * without '@' -- "OS", "OS.WINDOWS" -- in the order declared.          */
    char**             variant;  size_t variant_n;
} HoconNode;

/* Names, sorted, each once.                                                */
typedef struct { char** name; size_t n; } HoconNameList;

/* WHAT A TEXT IS READ FOR (README sections 5 and 16); all zero, nothing.
 * 'variant' names the variants the caller reads for, without '@', at most one
 * per namespace: { "OS.WINDOWS", "TRANSPORT.TCP" }. 'given' HANDS IN SYMBOL
 * TABLES, the first looked at first: 'Hocon_givens' of another text, or
 * 'Hocon_symbol_table' of plain values; they stay the caller's and are no
 * part of the tree. 'triggered', where not NULL, takes the variants whose
 * section applied, 'seen' every variant the text holds a section for.      */
typedef struct {
    const char* const*      variant;   size_t variant_n;
    const HoconNode* const* given;     size_t given_n;
    HoconNameList*          triggered;
    HoconNameList*          seen;
} HoconReading;

void        HoconNameList_init(HoconNameList* self);
void        HoconNameList_free(HoconNameList* self);

void        HoconFaultList_init(HoconFaultList* self);
void        HoconFaultList_free(HoconFaultList* self);
char*       HoconFault_to_string(const HoconFault* self, char* buffer, size_t size);
char*       HoconPosition_to_string(HoconPosition self, char* buffer, size_t size);

HoconNode*  Hocon_parse(const HoconSourceLine* line, size_t line_n, const char* file, HoconFaultList* fault);
HoconNode*  Hocon_parse_for(const HoconSourceLine* line, size_t line_n, const char* file, HoconFaultList* fault,
                            const HoconReading* reading, char* error, size_t error_size);
HoconNode*  Hocon_givens(const HoconNode* document);
HoconNode*  Hocon_symbol_table(void);
void        Hocon_symbol_str(HoconNode* table, const char* key, const char* value);
void        Hocon_symbol_int(HoconNode* table, const char* key, long long value);
void        Hocon_symbol_float(HoconNode* table, const char* key, double value);
void        Hocon_symbol_bool(HoconNode* table, const char* key, int value);
void        HoconNode_free(HoconNode* self);
HoconEntry* HoconNode_get(HoconNode* self, const char* key);
const char* HoconNode_type_name(const HoconNode* self);
char*       HoconNode_value_repr(const HoconNode* self, char* buffer, size_t size);

char*       Hocon_cleandoc(const char* text);

/* THE UNSIGNED READING of a 64-bit integer (intend/61 o-6): its two's
 * complement pattern, 0 .. 2^64-1; -1 reads 18446744073709551615. Defined
 * for every value -- the conversion to 'unsigned long long' is.            */
unsigned long long Hocon_as_unsigned64(long long value);

#endif
