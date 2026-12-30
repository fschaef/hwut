/* SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: PARSE HWUCON, THE SPECIFICATION LANGUAGE, INTO THE
 *          ANNOTATED TREE -- the port of 'python/hwucon.py': every key,
 *          every value and every block carries its file-relative position.
 *
 *     const char      text[] = "a: 1\nb: \"x\"\n";
 *     HwuconFaultList fault;
 *     HwuconNode*     document;
 *     HwuconFaultList_init(&fault);
 *     document = Hwucon_parse(text, strlen(text), "f.hocon", &fault, NULL);
 *     ... HwuconNode_get(document, "a")->node->value.i ...
 *     HwuconNode_free(document); HwuconFaultList_free(&fault);
 *
 * 'Hwucon_parse' READS A TEXT, 'Hwucon_parse_stream' AN OPEN FILE (README
 * H-67): the bytes of a text file as they stand -- UTF-8, with or without
 * its mark, or UTF-16 behind its mark; a line ends by LF, CR LF or CR.
 * Bytes that are no such text are one fault, and the document is empty
 * (H-84). NOTHING IS REFUSED BUT BY A FAULT: a reading that cannot be is a
 * fault of the kind HWUCON_READING, at no place.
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
#ifndef HWUT_HWUCON_H
#define HWUT_HWUCON_H

#include <stddef.h>
#include <stdio.h>

typedef struct { int line; int column; } HwuconPosition;

/* HWUCON_READING: what the text was to be read for cannot be -- a variant
 * that is none; its fault stands at no place ('position.line' is 0).       */
typedef enum { HWUCON_SYNTAX, HWUCON_REFUSED, HWUCON_READING } HwuconFaultKind;

typedef struct {
    HwuconFaultKind kind;
    const char*    file;            /* as given to 'Hwucon_parse'           */
    HwuconPosition  position;
    char*          message;
} HwuconFault;

typedef struct { HwuconFault* fault; size_t n, capacity; } HwuconFaultList;

typedef enum { HWUCON_SCALAR, HWUCON_LIST, HWUCON_OBJECT } HwuconNodeKind;

/* A scalar's value; HWUCON_NOT_A_TOKEN only where Python's parser, too, binds
 * its '_NOT_A_TOKEN' marker into a node (a sign before a signed number).   */
typedef enum { HWUCON_NULL, HWUCON_BOOL, HWUCON_INT, HWUCON_FLOAT, HWUCON_STR, HWUCON_NOT_A_TOKEN } HwuconValueKind;

struct HwuconNode;
typedef struct { char* key; HwuconPosition key_position; struct HwuconNode* node; } HwuconEntry;

typedef struct HwuconNode {
    HwuconNodeKind  kind;
    HwuconPosition  position;
    /* HWUCON_SCALAR */
    HwuconValueKind value_kind;
    union { int b; long long i; double f; char* s; } value;
    /* HWUCON_LIST */
    struct HwuconNode** item;   size_t item_n, item_capacity;
    /* HWUCON_OBJECT */
    HwuconEntry*       entry;  size_t entry_n, entry_capacity;
    struct HwuconNode*  private_keys;   /* its 'given { }' block, no entry of it; NULL, none */
    /* THE VARIANTS DECLARED, the document's and a symbol table's: paths
     * without '@' -- "OS", "OS.WINDOWS" -- in the order declared.          */
    char**             variant;  size_t variant_n;
} HwuconNode;

/* Names, sorted, each once.                                                */
typedef struct { char** name; size_t n; } HwuconNameList;

/* WHAT A TEXT IS READ FOR (README sections 5 and 16); all zero, nothing.
 * 'variant' names the variants the caller reads for, without '@', at most one
 * per namespace: { "OS.WINDOWS", "TRANSPORT.TCP" }. 'given' HANDS IN SYMBOL
 * TABLES, the first looked at first: 'Hwucon_givens' of another text, or
 * 'Hwucon_symbol_table' of plain values; they stay the caller's and are no
 * part of the tree. 'triggered', where not NULL, takes the variants whose
 * section applied, 'seen' every variant the text holds a section for.
 * 'fault_max' IS THE ROOM FOR FAULTS: 0, every fault is collected; N, the
 * reading stops at the N-th fault, and the document is empty.
 * 'allocator' is where the memory comes from: NULL, the C library's.       */
typedef struct {
    /* RETURN: memory of 'size' bytes holding what 'block' held ('block'
     *         NULL: new memory); NULL where 'size' is 0, 'block' given back.*/
    void* (*resize)(void* context, void* block, size_t size);
    void*   context;
} HwuconAllocator;

typedef struct {
    const char* const*      variant;   size_t variant_n;
    const HwuconNode* const* given;     size_t given_n;
    HwuconNameList*         triggered;
    HwuconNameList*         seen;
    size_t                  fault_max;
    const HwuconAllocator*  allocator;
} HwuconReading;

void        HwuconNameList_init(HwuconNameList* self);
void        HwuconNameList_free(HwuconNameList* self);

void        HwuconFaultList_init(HwuconFaultList* self);
void        HwuconFaultList_free(HwuconFaultList* self);
char*       HwuconFault_to_string(const HwuconFault* self, char* buffer, size_t size);
char*       HwuconPosition_to_string(HwuconPosition self, char* buffer, size_t size);

HwuconNode*  Hwucon_parse(const char* text, size_t text_n, const char* file, HwuconFaultList* fault,
                         const HwuconReading* reading);
HwuconNode*  Hwucon_parse_stream(FILE* stream, const char* file, HwuconFaultList* fault,
                                const HwuconReading* reading);
HwuconNode*  Hwucon_givens(const HwuconNode* document);
HwuconNode*  Hwucon_symbol_table(void);
void        Hwucon_symbol_str(HwuconNode* table, const char* key, const char* value);
void        Hwucon_symbol_int(HwuconNode* table, const char* key, long long value);
void        Hwucon_symbol_float(HwuconNode* table, const char* key, double value);
void        Hwucon_symbol_bool(HwuconNode* table, const char* key, int value);
void        HwuconNode_free(HwuconNode* self);
HwuconEntry* HwuconNode_get(HwuconNode* self, const char* key);
const char* HwuconNode_type_name(const HwuconNode* self);
char*       HwuconNode_value_repr(const HwuconNode* self, char* buffer, size_t size);

char*       Hwucon_cleandoc(const char* text);

/* THE UNSIGNED READING of a 64-bit integer (intend/61 o-6): its two's
 * complement pattern, 0 .. 2^64-1; -1 reads 18446744073709551615. Defined
 * for every value -- the conversion to 'unsigned long long' is.            */
unsigned long long Hwucon_as_unsigned64(long long value);

#endif
