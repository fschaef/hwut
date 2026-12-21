/* SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: The HOCON subset into the annotated tree -- see 'hwut_hocon.h'.
 *          Function for function the Python parser; its regular expressions
 *          are written out as small scanners.
 * _____________________________________________________________________________
 */
#define _POSIX_C_SOURCE 200809L
#include "hwut_hocon.h"
#include "hwut_pytext.h"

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
HoconFaultList_init(HoconFaultList* self)
/* RETURN: nothing; the list is empty.                                      */
{ self->fault = NULL; self->n = 0; self->capacity = 0; }

void
HoconFaultList_free(HoconFaultList* self)
/* RETURN: nothing; every fault's message is given back, the list empty.    */
{
    size_t i;
    for(i = 0; i < self->n; ++i) free(self->fault[i].message);
    free(self->fault);
    HoconFaultList_init(self);
}

char*
HoconPosition_to_string(HoconPosition self, char* buffer, size_t size)
/* RETURN: buffer, 'line:column'.                                           */
{ snprintf(buffer, size, "%d:%d", self.line, self.column); return buffer; }

char*
HoconFault_to_string(const HoconFault* self, char* buffer, size_t size)
/* RETURN: buffer, 'file:line:column: KIND: message'.                       */
{
    snprintf(buffer, size, "%s:%d:%d: %s: %s", self->file, self->position.line, self->position.column,
             self->kind == HOCON_SYNTAX ? "SYNTAX" : "REFUSED", self->message);
    return buffer;
}

static void
_fault(HoconFaultList* list, HoconFaultKind kind, const char* file, HoconPosition position,
       const char* format, ...)
/* RETURN: nothing; one fault more stands at the list's end.                */
{
    char    message[1024];
    va_list arg;
    va_start(arg, format); vsnprintf(message, sizeof(message), format, arg); va_end(arg);
    if( list->n == list->capacity ) {
        list->capacity = list->capacity ? 2 * list->capacity : 8;
        list->fault    = realloc(list->fault, list->capacity * sizeof(HoconFault));
    }
    list->fault[list->n].kind     = kind;
    list->fault[list->n].file     = file;
    list->fault[list->n].position = position;
    list->fault[list->n].message  = strdup(message);
    list->n += 1;
}

unsigned long long
Hocon_as_unsigned64(long long value)
/* RETURN: the unsigned reading of 'value' -- its 64-bit pattern.           */
{ return (unsigned long long)value; }

/* -------------------------------------------------------------- the nodes */
static HoconNode*
_node(HoconNodeKind kind, HoconPosition position)
{ HoconNode* n = calloc(1, sizeof(HoconNode)); n->kind = kind; n->position = position; return n; }

static HoconNode*
_scalar(HoconValueKind value_kind, HoconPosition position)
{ HoconNode* n = _node(HOCON_SCALAR, position); n->value_kind = value_kind; return n; }

void
HoconNode_free(HoconNode* self)
/* RETURN: nothing; the node and every node below it are given back.        */
{
    /* ITS OWN STACK, as the parse's: a tree as deep as memory allows is
     * given back without the call stack (2026-12-20).                      */
    HoconNode** stack = NULL;
    size_t      n = 0, size = 0, i;
    if( ! self ) return;
#   define HOCON_FREE_PUSH(NODE) do { HoconNode* node_ = (NODE); if( node_ ) { \
        if( n == size ) { size = size ? 2 * size : 16; stack = realloc(stack, size * sizeof(*stack)); } \
        stack[n++] = node_; } } while( 0 )
    HOCON_FREE_PUSH(self);
    while( n ) {
        HoconNode* node = stack[--n];
        if( node->kind == HOCON_SCALAR && node->value_kind == HOCON_STR ) free(node->value.s);
        for(i = 0; i < node->item_n; ++i) HOCON_FREE_PUSH(node->item[i]);
        for(i = 0; i < node->entry_n; ++i) { free(node->entry[i].key); HOCON_FREE_PUSH(node->entry[i].node); }
        HOCON_FREE_PUSH(node->private_keys);
        free(node->item); free(node->entry); free(node);
    }
#   undef HOCON_FREE_PUSH
    free(stack);
}

HoconEntry*
HoconNode_get(HoconNode* self, const char* key)
/* RETURN: the entry named 'key' of the object 'self'; NULL, no such entry. */
{
    size_t i;
    for(i = 0; i < self->entry_n; ++i) if( ! strcmp(self->entry[i].key, key) ) return &self->entry[i];
    return NULL;
}

const char*
HoconNode_type_name(const HoconNode* self)
/* RETURN: the name Python's 'type(value).__name__' gives a scalar's value:
 *         'str', 'int', 'float', 'bool', 'NoneType'.                       */
{
    switch( self->value_kind ) {
    case HOCON_NULL:  return "NoneType";
    case HOCON_BOOL:  return "bool";
    case HOCON_INT:   return "int";
    case HOCON_FLOAT: return "float";
    case HOCON_STR:   return "str";
    default:          return "object";
    }
}

char*
HoconNode_value_repr(const HoconNode* self, char* buffer, size_t size)
/* RETURN: buffer, the scalar's value as Python's '%r' prints it.           */
{
    switch( self->value_kind ) {
    case HOCON_NULL:  snprintf(buffer, size, "None"); break;
    case HOCON_BOOL:  snprintf(buffer, size, "%s", pytext_bool(self->value.b)); break;
    case HOCON_INT:   snprintf(buffer, size, "%lld", self->value.i); break;
    case HOCON_FLOAT: pytext_float_repr(buffer, size, self->value.f); break;
    case HOCON_STR:   pytext_str_repr(buffer, size, self->value.s); break;
    default:          snprintf(buffer, size, "<object object>"); break;
    }
    return buffer;
}

static void
_append_item(HoconNode* list, HoconNode* item)
{
    if( list->item_n == list->item_capacity ) {
        list->item_capacity = list->item_capacity ? 2 * list->item_capacity : 4;
        list->item = realloc(list->item, list->item_capacity * sizeof(HoconNode*));
    }
    list->item[list->item_n++] = item;
}

static void
_append_entry(HoconNode* object, char* key, HoconPosition key_position, HoconNode* node)
{
    if( object->entry_n == object->entry_capacity ) {
        object->entry_capacity = object->entry_capacity ? 2 * object->entry_capacity : 4;
        object->entry = realloc(object->entry, object->entry_capacity * sizeof(HoconEntry));
    }
    object->entry[object->entry_n].key          = key;
    object->entry[object->entry_n].key_position = key_position;
    object->entry[object->entry_n].node         = node;
    object->entry_n += 1;
}

/* THE OBJECTS AROUND A PLACE, innermost first: where a name of '$"..."' or
 * '!{ ... }' is looked up -- keys stated above, in this file (intend/61).    */
typedef struct HoconScope { HoconNode* object; const struct HoconScope* outer; } HoconScope;

/* ------------------------------------------------------------- the cursor */
typedef struct {
    const HoconSourceLine* line_list;
    size_t                 line_n, i_line, i_col;
    const char*            text;
    size_t                 text_n;
    const char*            file;
    HoconFaultList*        fault;
} HoconCursor;

static void
HoconCursor_init(HoconCursor* self, const HoconSourceLine* line, size_t line_n, const char* file, HoconFaultList* fault)
/* RETURN: nothing; the cursor stands at the first character.               */
{
    self->line_list = line; self->line_n = line_n; self->i_line = 0; self->i_col = 0;
    self->text      = line_n ? line[0].text : "";
    self->text_n    = strlen(self->text);
    self->file      = file; self->fault = fault;
}

static int
HoconCursor_at_end(const HoconCursor* self)
/* RETURN: 1, no character remains; 0 else.                                 */
{ return self->i_line >= self->line_n; }

static int
HoconCursor_peek(const HoconCursor* self, size_t ahead)
/* RETURN: the character 'ahead' places from here on this line; '\n' at the
 *         line's end; 0 beyond the last line.                              */
{
    size_t i;
    if( self->i_line >= self->line_n ) return 0;
    i = self->i_col + ahead;
    return i < self->text_n ? (unsigned char)self->text[i] : '\n';
}

static void
HoconCursor_skip_line(HoconCursor* self)
/* RETURN: nothing; the cursor stands at the beginning of the next line.    */
{
    self->i_line += 1;
    self->i_col   = 0;
    self->text    = self->i_line < self->line_n ? self->line_list[self->i_line].text : "";
    self->text_n  = strlen(self->text);
}

static void
HoconCursor_skip_unquoted(HoconCursor* self)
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
HoconCursor_skip_entry(HoconCursor* self, const char* closer_set)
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
    HoconCursor_skip_line(self);
}

static void
HoconCursor_skip(HoconCursor* self, size_t n)
/* RETURN: nothing; 'n' characters WITHIN the line are stepped over.        */
{ self->i_col += n; }

static HoconPosition
HoconCursor_position(const HoconCursor* self)
/* RETURN: the file-relative position of the character at the cursor.       */
{
    HoconPosition p;
    if( self->i_line >= self->line_n ) {
        const HoconSourceLine* last;
        if( ! self->line_n ) { p.line = 1; p.column = 1; return p; }
        last     = &self->line_list[self->line_n - 1];
        p.line   = last->line;
        p.column = last->column_offset + (int)strlen(last->text) + 1;
        return p;
    }
    p.line   = self->line_list[self->i_line].line;
    p.column = self->line_list[self->i_line].column_offset + (int)self->i_col + 1;
    return p;
}

/* -------------------------------------------------------- characters, runs */
static int
_space_f(int c)
/* RETURN: 1 for what Python's '\s' is among the ASCII characters.          */
{ return c == ' ' || (c >= '\t' && c <= '\r') || (c >= 0x1c && c <= 0x1f); }

static size_t
_token_length(const char* text, size_t text_n, size_t i)
/* RETURN: the length of the run '[^ \t{}\[\]=,:"#]*' beginning at 'i'. A
 *         BLANK IS ' ' OR TAB, as the grammar says (python hwut_hocon,
 *         2026-12-20).                                                      */
{
    size_t k = i;
    while( k < text_n && text[k] != ' ' && text[k] != '\t' && ! strchr("{}[]=,:\"#", text[k]) ) ++k;
    return k - i;
}

/* A BARE KEY FOLLOWS HOCON'S UNQUOTED TEXT (intend/61 o-10, ruled
 * 2026-12-19): none of these characters, no '//', no line end; a blank INSIDE
 * it is part of the key, a blank at its ends is not.                        */
static const char HOCON_KEY_STOP[] = "$\"{}[]:=,+#`^?!@*&\\";

static size_t
_bare_key_length(const char* text, size_t text_n, size_t i)
/* RETURN: the length of the bare key that begins at 'i' -- up to the first
 *         character of HOCON_KEY_STOP, a '//' or the line's end, blanks at
 *         its end dropped; 0 where none begins there.                      */
{
    size_t k = i;
    while( k < text_n && ! strchr(HOCON_KEY_STOP, text[k])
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

static void
_strip_char(char* out, int c)
/* RETURN: nothing; 'out' holds the character -- empty for a blank, as
 *         Python's 'strip()' leaves it.                                    */
{
    if( ! c || _space_f(c) ) out[0] = '\0';
    else { out[0] = (char)c; out[1] = '\0'; }
}

static void
_skip_space(HoconCursor* cursor)
/* RETURN: nothing; blanks and a comment on the current line are skipped.  */
{
    const char* text = cursor->text;
    size_t      n = cursor->text_n, i = cursor->i_col;
    while( i < n && (text[i] == ' ' || text[i] == '\t') ) ++i;
    cursor->i_col = i;
    if( i < n && (text[i] == '#' || (text[i] == '/' && i + 1 < n && text[i + 1] == '/')) )
        HoconCursor_skip_line(cursor);
}

static void
_skip_blank(HoconCursor* cursor)
/* RETURN: nothing; blanks, newlines, commas and comments are skipped.      */
{
    while( cursor->i_line < cursor->line_n ) {
        const char* text = cursor->text;
        size_t      n = cursor->text_n, i = cursor->i_col;
        int         c;
        while( i < n && (text[i] == ' ' || text[i] == '\t' || text[i] == ',') ) ++i;
        if( i >= n ) { HoconCursor_skip_line(cursor); continue; }
        cursor->i_col = i;
        c = text[i];
        if( c == '#' || (c == '/' && i + 1 < n && text[i + 1] == '/') ) { HoconCursor_skip_line(cursor); continue; }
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
#define HOCON_OUT_OF_RANGE ((HoconValueKind)100)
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

static HoconValueKind
_number_why(const char* raw, long long* i_value, double* f_value, int* why)
/* RETURN: HOCON_INT or HOCON_FLOAT, the number the text spells, in whatever
 *         radix it spells it ('_' enters no value), in '*i_value' or
 *         '*f_value'; HOCON_OUT_OF_RANGE, it spells one no value holds --
 *         '*why' says which end; HOCON_NOT_A_TOKEN, it spells no number.   */
{
    const char* body = (raw[0] == '+' || raw[0] == '-') ? raw + 1 : raw;
    long long   sign = raw[0] == '-' ? -1 : 1;
    char        digit[4096];
    size_t      i, k;
    int         dummy;
    if( ! why ) why = &dummy;

    if( body[0] == '0' && (body[1] == 'r' || body[1] == 'R') ) {
        long long v;
        if( ! _roman(body + 2, &v) ) return HOCON_NOT_A_TOKEN;
        *i_value = sign * v;
        return HOCON_INT;
    }
    if( body[0] == '0' && body[1] && strchr("xXbBoO", body[1]) ) {
        int                radix = (body[1] == 'x' || body[1] == 'X') ? 16 : (body[1] == 'b' || body[1] == 'B') ? 2 : 8;
        const char*        set   = radix == 16 ? "0123456789abcdefABCDEF" : radix == 2 ? "01" : "01234567";
        unsigned long long v     = 0;
        if( ! _without_helper(body + 2, set, digit, sizeof(digit)) ) return HOCON_NOT_A_TOKEN;
        long long pattern;
        for(i = 0; digit[i]; ++i) {
            int                c = digit[i];
            unsigned long long d = (unsigned long long)(c <= '9' ? c - '0' : (c | 0x20) - 'a' + 10);
            if( v > (ULLONG_MAX - d) / (unsigned long long)radix ) { *why = RANGE_BITS; return HOCON_OUT_OF_RANGE; }
            v = v * (unsigned long long)radix + d;
        }
        /* A 64-BIT PATTERN, read in two's complement: 0xFFFF_FFFF_FFFF_FFFF is -1. */
        pattern = v <= (unsigned long long)LLONG_MAX ? (long long)v : -(long long)(ULLONG_MAX - v) - 1;
        if( sign < 0 && pattern == LLONG_MIN ) { *why = RANGE_SIGNED; return HOCON_OUT_OF_RANGE; }
        *i_value = sign < 0 ? -pattern : pattern;
        return HOCON_INT;
    }
    if( ! _decimal_f(raw) ) return HOCON_NOT_A_TOKEN;
    for(i = 0, k = 0; raw[i] && k + 1 < sizeof(digit); ++i) if( raw[i] != '_' ) digit[k++] = raw[i];
    digit[k] = '\0';
    if( strpbrk(digit, ".eE") ) {
        *f_value = strtod(digit, NULL);
        if( isinf(*f_value) ) { *why = RANGE_FLOAT; return HOCON_OUT_OF_RANGE; }
        return HOCON_FLOAT;
    }
    errno    = 0;
    *i_value = strtoll(digit, NULL, 10);
    if( errno == ERANGE ) { *why = RANGE_SIGNED; return HOCON_OUT_OF_RANGE; }
    return HOCON_INT;
}

static HoconValueKind
_number(const char* raw, long long* i_value, double* f_value)
/* RETURN: as '_number_why', the reason left unsaid.                        */
{ return _number_why(raw, i_value, f_value, NULL); }

static HoconNode*
_interpret(const char* raw, HoconPosition position, int* why)
/* RETURN: the scalar the bare text says -- null, a boolean, a number; NULL,
 *         the text is no bare token: an unquoted string, which this
 *         language has none of -- or, '*why' set, a number no value holds. */
{
    HoconNode*         node;
    long long          i_value; double f_value;
    HoconValueKind     kind;
    if( ! strcmp(raw, "null") ) return _scalar(HOCON_NULL, position);
    if( ! strcmp(raw, "true") )  { node = _scalar(HOCON_BOOL, position); node->value.b = 1; return node; }
    if( ! strcmp(raw, "false") ) { node = _scalar(HOCON_BOOL, position); node->value.b = 0; return node; }
    *why = 0;
    kind = _number_why(raw, &i_value, &f_value, why);
    if( kind == HOCON_NOT_A_TOKEN || kind == HOCON_OUT_OF_RANGE ) return NULL;
    node = _scalar(kind, position);
    if( kind == HOCON_INT ) node->value.i = i_value; else node->value.f = f_value;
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
Hocon_cleandoc(const char* text)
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
_parse_triple_quoted(HoconCursor* cursor)
/* RETURN: a new text, the one between three double quotes and the next
 *         three, AS WRITTEN and laid out by 'Hocon_cleandoc'; NULL, no
 *         closing three quotes stand before the end (fault recorded).     */
{
    HoconPosition begin = HoconCursor_position(cursor);
    char*         joined = malloc(1);
    size_t        joined_n = 0, piece_n = 0;
    joined[0] = '\0';
    HoconCursor_skip(cursor, 3);
    while( ! HoconCursor_at_end(cursor) ) {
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
            result = Hocon_cleandoc(joined);
            free(joined);
            return result;
        }
        HoconCursor_skip_line(cursor);
    }
    free(joined);
    _fault(cursor->fault, HOCON_SYNTAX, cursor->file, begin,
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
_parse_quoted_reference(HoconCursor* cursor, int reference_f)
/* RETURN: a new text, the string's content with escapes resolved -- with
 *         'reference_f' (a template) what stands between '{' and its '}' AS
 *         WRITTEN: there a double quote opens a key and ends no string
 *         (intend/61, ruled 2026-12-19); NULL, the string is unterminated at
 *         its line's end, or holds a backslash that is no escape (fault
 *         recorded; the cursor stands behind the closing quote).          */
{
    HoconPosition begin = HoconCursor_position(cursor);
    const char*   text  = cursor->text;
    size_t        n = cursor->text_n, i = cursor->i_col + 1, k = 0;
    char*         piece = malloc(n + 1);
    int           faulty_f = 0;
    while( 1 ) {
        int c;
        if( i >= n ) {
            _fault(cursor->fault, HOCON_SYNTAX, cursor->file, begin, "unterminated string");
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
                HoconPosition at;
                at.line   = cursor->line_list[cursor->i_line].line;
                at.column = cursor->line_list[cursor->i_line].column_offset + (int)i + 1;
                size_t u = _utf8_length(text, n, i + 1);
                _fault(cursor->fault, HOCON_SYNTAX, cursor->file, at,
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
                HoconPosition at;
                at.line   = cursor->line_list[cursor->i_line].line;
                at.column = cursor->line_list[cursor->i_line].column_offset + (int)i + 1;
                _fault(cursor->fault, HOCON_SYNTAX, cursor->file, at, "'{' opens no name: '}' missing; a brace is written '{{'");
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
_parse_quoted(HoconCursor* cursor)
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
_parse_key(HoconCursor* cursor)
/* RETURN: a new text, the key; NULL, no key stands here (fault recorded). A
 *         bare key is HOCON's unquoted text; a key in quotes is one key.  */
{
    size_t n;
    char*  key;
    if( HoconCursor_peek(cursor, 0) == '"' ) {
        HoconPosition begin = HoconCursor_position(cursor);
        if( HoconCursor_peek(cursor, 1) == '"' && HoconCursor_peek(cursor, 2) == '"' ) {
            _fault(cursor->fault, HOCON_SYNTAX, cursor->file, begin,
                   "a text of several lines is no key: a key stands in one pair of double quotes");
            return NULL;
        }
        key = _parse_quoted(cursor);
        if( key && ! *key ) {
            _fault(cursor->fault, HOCON_SYNTAX, cursor->file, begin, "a key is not empty");
            free(key);
            return NULL;
        }
        return key;
    }
    n = cursor->i_col < cursor->text_n ? _bare_key_length(cursor->text, cursor->text_n, cursor->i_col) : 0;
    if( ! n ) {
        char found[2], what[64];
        _strip_char(found, HoconCursor_peek(cursor, 0));
        _fault(cursor->fault, HOCON_SYNTAX, cursor->file, HoconCursor_position(cursor), "expected a key, found %s",
               _what_it_is(found, strlen(found), what, sizeof(what)));
        return NULL;
    }
    if( _operator_run_f(cursor->text + cursor->i_col, n) || (n == 1 && cursor->text[cursor->i_col] == '$') ) {
        char  what[4096];
        _fault(cursor->fault, HOCON_SYNTAX, cursor->file, HoconCursor_position(cursor), "expected a key, found %s",
               _what_it_is(cursor->text + cursor->i_col, n, what, sizeof(what)));
        return NULL;
    }
    key = _copy_n(cursor->text + cursor->i_col, n);
    HoconCursor_skip(cursor, n);
    return key;
}

static HoconNode*
_parse_bare(HoconCursor* cursor, HoconPosition position, int in_list_f)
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
    HoconNode*  node;

    /* A SIGN STANDING APART from its digits: '- 0.12'. */
    if( ! strcmp(raw, "+") || ! strcmp(raw, "-") ) {
        size_t    from    = _blank_end(text, n, at + 1);
        size_t    after_n = _token_length(text, n, from);
        long long i_value; double f_value;
        if( after_n ) {
            char* after = _copy_n(text + from, after_n);
            /* The two must make ONE number: '- -1.5e3' does not (python hwut_hocon). */
            char* both = malloc(after_n + 2);
            int   one_f;
            both[0] = raw[0]; memcpy(both + 1, after, after_n + 1);
            one_f = _number(both, &i_value, &f_value) != HOCON_NOT_A_TOKEN;
            free(both);
            if( one_f && _number(after, &i_value, &f_value) != HOCON_NOT_A_TOKEN ) {
                char*          joined = malloc(after_n + 2);
                HoconValueKind kind;
                joined[0] = raw[0]; memcpy(joined + 1, after, after_n + 1);
                int why = 0;
                cursor->i_col = from + after_n;
                kind = _number_why(joined, &i_value, &f_value, &why);
                if( kind == HOCON_OUT_OF_RANGE ) {
                    char message[4200];
                    _fault(cursor->fault, HOCON_SYNTAX, cursor->file, position, "%s",
                           _range_text(message, sizeof(message), joined, why));
                    free(joined); free(after); free(raw);
                    return NULL;
                }
                node = _scalar(kind, position);
                if( kind == HOCON_INT ) node->value.i = i_value; else if( kind == HOCON_FLOAT ) node->value.f = f_value;
                free(joined); free(after); free(raw);
                return node;
            }
            free(after);
        }
    }
    if( ! strncmp(raw, "${", 2) ) {
        _fault(cursor->fault, HOCON_REFUSED, cursor->file, HoconCursor_position(cursor),
               "substitutions '${...}' do not exist here");
        HoconCursor_skip_entry(cursor, "}]");
        free(raw);
        return NULL;
    }
    if( (cut = strstr(raw, "//")) ) *cut = '\0';
    begin = cursor->i_col;
    HoconCursor_skip(cursor, strlen(raw));
    if( ! *raw ) {
        /* NO VALUE STANDS HERE, in a list or behind a key: an empty value is
         * no 'null' (python hwut_hocon, 2026-12-20).                        */
        char found = (char)HoconCursor_peek(cursor, 0), what[64];
        free(raw);
        _fault(cursor->fault, HOCON_SYNTAX, cursor->file, position, "expected a value, found %s",
               _what_it_is(&found, 1, what, sizeof(what)));
        HoconCursor_skip_unquoted(cursor);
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
            _fault(cursor->fault, HOCON_SYNTAX, cursor->file, position, "'%s' is no value here: write %s", raw, retired[r][1]);
            free(raw);
            HoconCursor_skip_unquoted(cursor);
            return NULL;
        }
    }
    {
        int why = 0;
        if( ! (node = _interpret(raw, position, &why)) ) {
            char message[4200];
            HoconCursor_skip_unquoted(cursor);
            if( why ) _fault(cursor->fault, HOCON_SYNTAX, cursor->file, position, "%s",
                             _range_text(message, sizeof(message), raw, why));
            else {
                /* WHAT HOCON READS AS ONE UNQUOTED STRING is one fault, named
                 * whole: 'a: xx 1' -- "xx 1".                               */
                size_t end = cursor->i_col;
                while( end > begin && (text[end - 1] == ' ' || text[end - 1] == '\t') ) --end;
                _fault(cursor->fault, HOCON_SYNTAX, cursor->file, position, "a string is written in double quotes: \"%.*s\"",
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
typedef struct { char* shown; char** path; size_t path_n; } HoconName;

static void
HoconName_free(HoconName* self)
{
    size_t i;
    for(i = 0; i < self->path_n; ++i) free(self->path[i]);
    free(self->path); free(self->shown);
    self->path = NULL; self->shown = NULL; self->path_n = 0;
}

static char*
HoconName_key(const HoconName* self, char* buffer, size_t size)
/* RETURN: 'buffer', the key the name stands for, as a fault says it: the
 *         path joined by dots.                                             */
{
    size_t i, k = 0;
    buffer[0] = '\0';
    for(i = 0; i < self->path_n; ++i)
        k += (size_t)snprintf(buffer + k, k < size ? size - k : 0, "%s%s", i ? "." : "", self->path[i]);
    return buffer;
}

static HoconEntry*
_member(HoconNode* object, const char* name)
/* RETURN: the member 'name' of 'object': an entry of it first, then a key of
 *         its 'given { }' block; NULL, neither.                          */
{
    HoconEntry* entry = HoconNode_get(object, name);
    if( ! entry && object->private_keys ) entry = HoconNode_get(object->private_keys, name);
    return entry;
}

static HoconNode*
_lookup(const HoconName* name, const HoconScope* scope)
/* RETURN: the value of the key the name stands for, stated ABOVE this place,
 *         looked up from the innermost object outwards -- THE FIRST NAME
 *         decides where the path begins, the rest is followed from there,
 *         member by member; NULL, none stands above, in this file.         */
{
    for(; scope; scope = scope->outer) {
        HoconEntry* entry = _member(scope->object, name->path[0]);
        size_t      k;
        if( ! entry ) continue;
        for(k = 1; k < name->path_n; ++k) {
            if( entry->node->kind != HOCON_OBJECT ) return NULL;
            if( ! (entry = _member(entry->node, name->path[k])) ) return NULL;
        }
        return entry->node;
    }
    return NULL;
}

static const char*
_kind_text(const HoconNode* node)
/* RETURN: what a node holds, as a fault names it.                          */
{
    if( node->kind == HOCON_OBJECT ) return "an object";
    if( node->kind == HOCON_LIST )   return "a list";
    switch( node->value_kind ) {
    case HOCON_NULL:  return "nothing";
    case HOCON_BOOL:  return "a boolean";
    case HOCON_INT:   return "an integer";
    case HOCON_FLOAT: return "a float";
    default:          return "a string";
    }
}

/* One line's part of an expression that spans lines: it begins at index 'at'
 * of the joined text, at 'line' and 'column' (1-based) of the file.        */
typedef struct { size_t at; int line; int column; } HoconPiece;

typedef struct { HoconCursor* cursor; int line; int column; int raw_f; HoconPosition begin;
                 const HoconPiece* piece; size_t piece_n; } HoconPlace;

static HoconPosition
_place_of(const HoconPlace* place, size_t i)
/* RETURN: the file position of index 'i' of a template's or expression's
 *         text; its beginning where the text is not placed by index.      */
{
    HoconPosition p = place->begin;
    if( place->piece_n ) {
        size_t k = place->piece_n - 1;
        while( k > 0 && place->piece[k].at > i ) --k;
        p.line = place->piece[k].line; p.column = place->piece[k].column + (int)(i - place->piece[k].at);
    }
    else if( place->raw_f ) { p.line = place->line; p.column = place->column + (int)i; }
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
_name_at(const char* text, size_t n, size_t i, const HoconPlace* place, HoconName* name, size_t* next)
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
        _fault(place->cursor->fault, HOCON_SYNTAX, place->cursor->file, _place_of(place, i),
               "'{' opens no name: '}' missing; a brace is written '{{'");
        *next = n;
        return 0;
    }
    shown   = text + i + 1;
    shown_n = (size_t)end - i - 1;
    *next   = (size_t)end + 1;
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
        _fault(place->cursor->fault, HOCON_SYNTAX, place->cursor->file, _place_of(place, i),
               "'{%.*s}' names no key: between the braces stands a key and nothing else", (int)shown_n, shown);
        free(name->path); name->path = NULL;
        return 0;
    }
    name->shown = _copy_n(shown, shown_n);
    return 1;
}

static HoconNode*
_parse_template(HoconCursor* cursor, HoconPosition position, const HoconScope* scope)
/* RETURN: the string '$"..."' or '$\"\"\"...\"\"\"' spells, every '{name}'
 *         replaced by the STRING the key 'name' holds above; NULL, faulty
 *         (fault recorded). The text is read as its plain form reads it,
 *         the names are filled in after; '{{' and '}}' are one brace.      */
{
    size_t     begin_line = cursor->i_line, begin_col = cursor->i_col, before = cursor->fault->n;
    char*      text;
    HoconPlace place;
    char*      out;
    size_t     n, i = 0, k = 0, out_capacity;
    int        faulty_f = 0;
    place.cursor = cursor; place.begin = position; place.raw_f = 0; place.piece = NULL; place.piece_n = 0;
    place.line   = cursor->line_list[begin_line].line;
    place.column = cursor->line_list[begin_line].column_offset + (int)begin_col + 3;
    HoconCursor_skip(cursor, 1);                                  /* the '$' */
    if( HoconCursor_peek(cursor, 1) == '"' && HoconCursor_peek(cursor, 2) == '"' ) {
        text = _parse_triple_quoted(cursor);
    } else {
        text = _parse_quoted_reference(cursor, 1);
        place.raw_f = text && cursor->fault->n == before && cursor->i_line == begin_line
                      && cursor->i_col - begin_col - 3 == strlen(text);
    }
    if( ! text ) return NULL;
    n            = strlen(text);
    out_capacity = n + 1;
    out          = malloc(out_capacity);
    while( i < n ) {
        int c = (unsigned char)text[i];
        if( c == '{' && i + 1 < n && text[i + 1] == '{' ) { out[k++] = '{'; i += 2; continue; }
        if( c == '}' && i + 1 < n && text[i + 1] == '}' ) { out[k++] = '}'; i += 2; continue; }
        if( c == '}' ) {
            _fault(cursor->fault, HOCON_SYNTAX, cursor->file, _place_of(&place, i), "a lone '}': a brace is written '}}'");
            faulty_f = 1; i += 1; continue;
        }
        if( c != '{' ) { out[k++] = (char)c; i += 1; continue; }
        {
            size_t           next = 0;
            const HoconNode* node;
            HoconName        name;
            char             key[4096];
            if( ! _name_at(text, n, i, &place, &name, &next) ) { faulty_f = 1; i = next; continue; }
            node = _lookup(&name, scope);
            if( ! node ) {
                _fault(cursor->fault, HOCON_SYNTAX, cursor->file, _place_of(&place, i),
                       "'{%s}': no key '%s' stands above, in this file", name.shown, HoconName_key(&name, key, sizeof(key)));
                faulty_f = 1;
            } else if( node->kind != HOCON_SCALAR || node->value_kind != HOCON_STR ) {
                _fault(cursor->fault, HOCON_SYNTAX, cursor->file, _place_of(&place, i),
                       "'{%s}' holds %s; a template fills in strings only", name.shown, _kind_text(node));
                faulty_f = 1;
            } else {
                size_t v = strlen(node->value.s);
                out_capacity += v;
                out = realloc(out, out_capacity);
                memcpy(out + k, node->value.s, v); k += v;
            }
            HoconName_free(&name);
            i = next;
        }
    }
    out[k] = '\0';
    free(text);
    if( faulty_f ) { free(out); return NULL; }
    {
        HoconNode* node = _scalar(HOCON_STR, position);
        node->value.s = out;
        return node;
    }
}

typedef struct {
    const char*        text;
    size_t             n, i;
    const HoconScope*  scope;
    HoconPlace         place;
    int                faulty_f;
} HoconDerived;

static int
_derived_fault(HoconDerived* self, size_t i, const char* format, ...)
/* RETURN: 0; the expression's first fault recorded.                        */
{
    if( ! self->faulty_f ) {
        char    message[4200];
        va_list arg;
        va_start(arg, format); vsnprintf(message, sizeof(message), format, arg); va_end(arg);
        _fault(self->place.cursor->fault, HOCON_SYNTAX, self->place.cursor->file, _place_of(&self->place, i), "%s", message);
    }
    self->faulty_f = 1;
    return 0;
}

static void
_derived_blank(HoconDerived* self)
{ while( self->i < self->n && (self->text[self->i] == ' ' || self->text[self->i] == '\t' || self->text[self->i] == '\n') ) self->i += 1; }

static int
_derived_unexpected(HoconDerived* self)
/* RETURN: 0; the character here has no place (fault recorded).             */
{
    if( self->i >= self->n ) return _derived_fault(self, self->i, "the expression ends too early");
    if( self->text[self->i] == '/' ) return _derived_fault(self, self->i, "'/' does not exist here: there is no division");
    return _derived_fault(self, self->i, "'%.*s' has no place in an expression",
                          (int)_utf8_length(self->text, self->n, self->i), self->text + self->i);
}

static int
_derived_checked(HoconDerived* self, size_t i, int overflow_f, long long value, long long* out)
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
_derived_leaf(HoconDerived* self, long long* value)
/* RETURN: 1, '*value' the factor here that is no sign and no '(' -- a
 *         '{name}' or an integer literal; 0, faulty (fault recorded).       */
{
    size_t i = self->i;
    int    c = (unsigned char)self->text[i];
    if( c == '{' ) {
        size_t           next = 0;
        const HoconNode* node;
        HoconName        name;
        char             key[4096];
        int              ok = _name_at(self->text, self->n, i, &self->place, &name, &next);
        self->i = next;
        if( ! ok ) { self->faulty_f = 1; return 0; }
        node = _lookup(&name, self->scope);
        if( ! node ) {
            _derived_fault(self, i, "'{%s}': no key '%s' stands above, in this file", name.shown, HoconName_key(&name, key, sizeof(key)));
            HoconName_free(&name);
            return 0;
        }
        if( node->kind != HOCON_SCALAR || node->value_kind != HOCON_INT ) {
            _derived_fault(self, i, "'{%s}' holds %s; an expression computes with integers only", name.shown, _kind_text(node));
            HoconName_free(&name);
            return 0;
        }
        HoconName_free(&name);
        *value = node->value.i;
        return 1;
    }
    {
        size_t         end = i;
        char*          raw;
        long long      i_value; double f_value;
        int            why = 0;
        HoconValueKind kind;
        while( end < self->n && (isalnum((unsigned char)self->text[end]) || self->text[end] == '_' || self->text[end] == '.') ) ++end;
        if( end == i ) return _derived_unexpected(self);
        raw     = _copy_n(self->text + i, end - i);
        self->i = end;
        kind    = _number_why(raw, &i_value, &f_value, &why);
        if( kind == HOCON_NOT_A_TOKEN )  { _derived_fault(self, i, "'%s' is no integer", raw); free(raw); return 0; }
        if( kind == HOCON_OUT_OF_RANGE ) {
            char message[4200];
            _derived_fault(self, i, "%s", _range_text(message, sizeof(message), raw, why));
            free(raw); return 0;
        }
        if( kind == HOCON_FLOAT ) { _derived_fault(self, i, "'%s' is a float; an expression computes with integers only", raw); free(raw); return 0; }
        free(raw);
        *value = i_value;
        return 1;
    }
}

/* THE EXPRESSION KEEPS ITS OWN STACK (python hwut_hocon, ruled 2026-12-20):
 * one frame per rule the descent would call -- a sum, a product, a sign, a
 * bracket -- on the heap, so that brackets nest as deep as memory allows.
 * The order of the steps, and so the fault said first, is the descent's.  */
typedef enum { HOCON_D_SUM, HOCON_D_PRODUCT, HOCON_D_SIGN, HOCON_D_BRACKET } HoconDerivedRule;
typedef struct { HoconDerivedRule rule; int phase, sign; size_t i; long long value; } HoconDerivedFrame;

static void
_derived_push(HoconDerivedFrame** stack, size_t* n, size_t* size, HoconDerivedRule rule, int sign, size_t i)
/* RETURN: nothing; a fresh frame of 'rule' on top of the stack.            */
{
    if( *n == *size ) { *size = *size ? 2 * *size : 16; *stack = realloc(*stack, *size * sizeof(**stack)); }
    (*stack)[*n].rule = rule; (*stack)[*n].phase = 0; (*stack)[*n].sign = sign; (*stack)[*n].i = i; (*stack)[*n].value = 0;
    *n += 1;
}

static int
_derived_expression(HoconDerived* self, long long* out)
/* RETURN: 1, '*out' a sum of terms; 0, faulty (one fault recorded).         */
{
    HoconDerivedFrame* stack = NULL;
    size_t             n = 0, size = 0;
    long long          v = 0;         /* what the frame that ended computed */
    int                ok = 1;
    _derived_push(&stack, &n, &size, HOCON_D_SUM, 0, 0);
    while( n && ok ) {
        HoconDerivedFrame* f = &stack[n - 1];
        switch( f->rule ) {
        case HOCON_D_SUM:
        case HOCON_D_PRODUCT: {
            int product_f = f->rule == HOCON_D_PRODUCT;
            if( f->phase == 0 ) {                     /* its first operand */
                f->phase = 1;
                if( product_f ) {
                    /* A FACTOR: signs and brackets open frames, else a leaf. */
                    goto factor;
                }
                _derived_push(&stack, &n, &size, HOCON_D_PRODUCT, 0, 0);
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
            _derived_push(&stack, &n, &size, HOCON_D_PRODUCT, 0, 0);
            break;
        }
        case HOCON_D_SIGN:                            /* its factor ended   */
            n -= 1;
            if( f->sign == '-' ) ok = _derived_checked(self, f->i, v == LLONG_MIN, v == LLONG_MIN ? 0 : -v, &v);
            break;
        case HOCON_D_BRACKET:                         /* its sum ended      */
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
                _derived_push(&stack, &n, &size, HOCON_D_SIGN, c, i);
                goto factor;
            }
            if( c == '(' ) {
                self->i += 1;
                _derived_push(&stack, &n, &size, HOCON_D_BRACKET, 0, i);
                _derived_push(&stack, &n, &size, HOCON_D_SUM, 0, 0);
                continue;
            }
            ok = _derived_leaf(self, &v);
        }
    }
    free(stack);
    if( ok ) *out = v;
    return ok;
}

static void
HoconCursor_goto(HoconCursor* self, size_t i_line, size_t i_col)
/* RETURN: nothing; the cursor stands at column 'i_col' of line 'i_line'.    */
{
    self->i_line = i_line; self->i_col = i_col;
    self->text   = i_line < self->line_n ? self->line_list[i_line].text : "";
    self->text_n = strlen(self->text);
}

static HoconNode*
_parse_derived(HoconCursor* cursor, HoconPosition position, const HoconScope* scope)
/* RETURN: the INTEGER '!{ ... }' computes -- '+', '-', '*' and parentheses
 *         over integer literals of any radix and '{name}' of integer keys
 *         above, 64-bit signed at every step; NULL, faulty (fault
 *         recorded). There is no division. THE BRACES BOUND IT (ruled
 *         2026-12-21): it closes at the first '}' that closes no name, on
 *         this line or a later one; a line end inside is a blank.          */
{
    size_t       i_line = cursor->i_line, k = cursor->i_col + 2, joined_n = 0, piece_n = 0;
    char*        joined = NULL;
    HoconPiece*  piece  = NULL;
    HoconDerived self;
    long long    value;
    int          ok;
    for(;;) {
        const HoconSourceLine* line;
        size_t                 n, start = k;
        long                   end = -1;
        if( i_line >= cursor->line_n ) {
            _fault(cursor->fault, HOCON_SYNTAX, cursor->file, position, "unterminated expression: '}' missing");
            HoconCursor_goto(cursor, i_line, 0);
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
                    HoconPosition at;
                    at.line = line->line; at.column = line->column_offset + (int)k + 1;
                    _fault(cursor->fault, HOCON_SYNTAX, cursor->file, at, "'{' opens no name: '}' missing");
                    HoconCursor_goto(cursor, i_line + 1, 0);
                    free(joined); free(piece);
                    return NULL;
                }
                k = (size_t)close;
            }
            ++k;
        }
        {
            size_t stop = end >= 0 ? (size_t)end : n;
            piece  = realloc(piece, (piece_n + 1) * sizeof(HoconPiece));
            piece[piece_n].at = joined_n; piece[piece_n].line = line->line;
            piece[piece_n].column = line->column_offset + (int)start + 1;
            piece_n += 1;
            joined = realloc(joined, joined_n + (stop - start) + 2);
            memcpy(joined + joined_n, line->text + start, stop - start);
            joined_n += stop - start;
            joined[joined_n] = '\0';
            if( end >= 0 ) { HoconCursor_goto(cursor, i_line, (size_t)end + 1); break; }
            joined[joined_n++] = '\n';
            joined[joined_n]   = '\0';
        }
        i_line += 1; k = 0;
    }
    self.text = joined; self.n = joined_n; self.i = 0;
    self.scope = scope; self.faulty_f = 0;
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
        HoconNode* node = _scalar(HOCON_INT, position);
        node->value.i = value;
        return node;
    }
}

static const char*
_rest_of_line_free(const HoconCursor* cursor, int closer, size_t* found_n)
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
_separator_fault(HoconCursor* cursor, const char* what, const char* found, size_t found_n)
/* RETURN: nothing; "after <what> stands ',' or the line's end, not ..." is
 *         recorded where the stray text begins.                            */
{
    char          name[64];
    HoconPosition at = HoconCursor_position(cursor);
    at.column += (int)(_blank_end(cursor->text, cursor->text_n, cursor->i_col) - cursor->i_col);
    _fault(cursor->fault, HOCON_SYNTAX, cursor->file, at, "after %s stands ',' or the line's end, not %s",
           what, _what_it_is(found, found_n, name, sizeof(name)));
}

/* WHAT A VALUE ASKS OF THE STACK: nothing (it is read), or a frame for the
 * object or the list it opens.                                            */
typedef enum { HOCON_VALUE_READ, HOCON_VALUE_OBJECT, HOCON_VALUE_LIST } HoconValueStep;

static HoconValueStep
_value_begin(HoconCursor* cursor, int in_list_f, const HoconScope* scope, HoconNode** node, HoconPosition* position)
/* RETURN: HOCON_VALUE_READ, '*node' the value here -- a scalar -- or NULL,
 *         nothing usable stands here (fault recorded); HOCON_VALUE_OBJECT
 *         or HOCON_VALUE_LIST, a '{' or '[' opens one, stepped over: the
 *         caller pushes its frame. '*position' is where the value begins. */
{
    int c;
    _skip_space(cursor);
    *position = HoconCursor_position(cursor);
    *node     = NULL;
    c = HoconCursor_peek(cursor, 0);
    if( c == '{' ) { HoconCursor_skip(cursor, 1); return HOCON_VALUE_OBJECT; }
    if( c == '[' ) { HoconCursor_skip(cursor, 1); return HOCON_VALUE_LIST; }
    if( c == '$' && HoconCursor_peek(cursor, 1) == '"' ) { *node = _parse_template(cursor, *position, scope); return HOCON_VALUE_READ; }
    if( c == '!' && HoconCursor_peek(cursor, 1) == '{' ) { *node = _parse_derived(cursor, *position, scope); return HOCON_VALUE_READ; }
    if( c == '!' && HoconCursor_peek(cursor, 1) == '"' ) {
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
        _fault(cursor->fault, HOCON_SYNTAX, cursor->file, *position, "an expression is written '!{ ... }', not '!\"...\"'");
        cursor->i_col = k < cursor->text_n ? k + 1 : cursor->text_n;
        *node = NULL;
        return HOCON_VALUE_READ;
    }
    if( c == '"' ) {
        char* value;
        if( HoconCursor_peek(cursor, 1) == '"' && HoconCursor_peek(cursor, 2) == '"' ) value = _parse_triple_quoted(cursor);
        else                                                                         value = _parse_quoted(cursor);
        if( value ) { *node = _scalar(HOCON_STR, *position); (*node)->value.s = value; }
        return HOCON_VALUE_READ;
    }
    if( c == '$' && HoconCursor_peek(cursor, 1) == '{' ) {
        _fault(cursor->fault, HOCON_REFUSED, cursor->file, *position,
               "substitutions '${...}' do not exist here: a specification refers to nothing outside its file");
        HoconCursor_skip_entry(cursor, "}]");
        return HOCON_VALUE_READ;
    }
    *node = _parse_bare(cursor, *position, in_list_f);
    return HOCON_VALUE_READ;
}

static void
_after_item(HoconCursor* cursor, HoconNode* list, HoconNode* item, size_t line, size_t column)
/* RETURN: nothing; the item read (NULL: none) entered 'list', and what
 *         follows it on its line checked -- the item began at 'line' and
 *         'column'.                                                        */
{
    size_t      found_n = 0;
    const char* found;
    if( item ) _append_item(list, item);
    /* NO VALUE READ AND NOTHING CONSUMED: step over what was refused. */
    if( ! item && cursor->i_line == line && cursor->i_col == column ) HoconCursor_skip(cursor, 1);
    else if( item && cursor->i_line < cursor->line_n
             && (found = _rest_of_line_free(cursor, ']', &found_n)) && *found != '}' ) {
        _separator_fault(cursor, "an item", found, found_n);
        /* THE JUNK IS ONE FAULT: stepped over to the next ',', closer or
         * line end (python hwut_hocon, 2026-12-20).                         */
        cursor->i_col = _blank_end(cursor->text, cursor->text_n, cursor->i_col);
        HoconCursor_skip_unquoted(cursor);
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

static HoconNode*
_member_object(HoconCursor* cursor, HoconNode* object, const char* name, int quoted_f, const char* key,
               HoconPosition key_position)
/* RETURN: the object the member 'name' of 'object' holds -- made, and empty,
 *         where no such member stands yet; NULL, the member stands and holds
 *         no object: the path 'key' cannot describe a member of it (fault
 *         recorded).                                                       */
{
    HoconEntry* standing;
    if( ! strcmp(name, "given") && ! quoted_f ) {
        if( ! object->private_keys ) object->private_keys = _node(HOCON_OBJECT, key_position);
        return object->private_keys;
    }
    if( ! (standing = HoconNode_get(object, name)) ) {
        HoconNode* result = _node(HOCON_OBJECT, key_position);
        _append_entry(object, strdup(name), key_position, result);
        return result;
    }
    if( standing->node->kind == HOCON_OBJECT ) return standing->node;
    _fault(cursor->fault, HOCON_SYNTAX, cursor->file, key_position, "'%s' holds %s; '%s' cannot describe a member of it",
           name, _kind_text(standing->node), key);
    return NULL;
}

/* WHAT AN ENTRY ASKS OF THE STACK: nothing (it is done), its value, a body
 * read into an object that stands ('into'), or the value 'given' must
 * not have.                                                               */
typedef enum { HOCON_ENTRY_DONE, HOCON_ENTRY_VALUE, HOCON_ENTRY_INTO, HOCON_ENTRY_PRIVATE_VALUE } HoconEntryStep;

/* AN ENTRY WAITING FOR WHAT ITS VALUE OR BODY READS: kept on the heap while
 * the frames above it run.                                                */
typedef struct {
    HoconPosition     key_position;
    char*             key;
    char**            path;
    size_t            path_n;
    HoconScope*       chain;
    HoconNode*        object;          /* where the member is entered      */
    const char*       name;            /* the member's name, in 'path'     */
    int               standing_f;      /* the member stands already        */
    const HoconScope* scope;           /* what the value sees              */
    HoconNode*        into;            /* HOCON_ENTRY_INTO: the object     */
} HoconEntryState;

static void
_entry_free(HoconEntryState* e)
/* RETURN: nothing; what the entry held is freed, 'e' itself too.           */
{
    size_t k;
    for(k = 0; k < e->path_n; ++k) free(e->path[k]);
    free(e->path); free(e->chain); free(e->key); free(e);
}

static HoconEntryStep
_entry_begin(HoconCursor* cursor, HoconNode* object, const HoconScope* scope, HoconEntryState** state)
/* RETURN: HOCON_ENTRY_DONE, the entry is done -- a fault recorded and the
 *         parse recovers at the next line -- and '*state' NULL; else what
 *         the entry waits for, '*state' its state for '_entry_end': its
 *         value (the cursor before it), or a body into '(*state)->into'
 *         (the cursor behind its '{').                                    */
{
    HoconPosition key_position = HoconCursor_position(cursor);
    int           quoted_f     = HoconCursor_peek(cursor, 0) == '"';
    size_t        key_col      = cursor->i_col;
    char*         key          = _parse_key(cursor);
    HoconEntry*   standing = NULL;
    HoconScope*   chain = NULL;
    const char*   name;
    char**        path = NULL;
    size_t        path_n = 0, k;
    int           c;
    HoconEntryStep step = HOCON_ENTRY_DONE;
    *state = NULL;
    if( ! key ) { HoconCursor_skip_entry(cursor, "}"); return HOCON_ENTRY_DONE; }
    if( ! quoted_f && ! strcmp(key, "include") ) {
        /* 'include' BARE IS REFUSED, IN QUOTES IT IS A KEY (2026-12-20). */
        _fault(cursor->fault, HOCON_REFUSED, cursor->file, key_position,
               "'include' is not supported: a specification refers to nothing outside its file; a key of that name carries quotes: \"include\"");
        HoconCursor_skip_entry(cursor, "}");
        free(key);
        return HOCON_ENTRY_DONE;
    }
    /* Blanks only: a comment between a key and its binder leaves the key
     * without one.                                                         */
    cursor->i_col = _blank_end(cursor->text, cursor->text_n, cursor->i_col);
    c = HoconCursor_peek(cursor, 0);
    if( c == ':' ) {
        HoconCursor_skip(cursor, 1);
        if( _value_missing(cursor->text, cursor->text_n, cursor->i_col) ) {
            /* A BINDER WITH NO VALUE (intend/61 o-10, ruled 2026-12-19):
             * nothing is written 'null'.                                   */
            size_t m;
            _fault(cursor->fault, HOCON_SYNTAX, cursor->file, HoconCursor_position(cursor),
                   "a value is missing after ':'; nothing is written 'null'");
            m = _blank_end(cursor->text, cursor->text_n, cursor->i_col);
            if( m < cursor->text_n && strchr(",}]", cursor->text[m]) ) cursor->i_col = m;  /* its closer stays its owner's */
            else                                                       HoconCursor_skip_entry(cursor, "}");
            free(key);
            return HOCON_ENTRY_DONE;
        }
        _skip_space(cursor);
    } else if( c == '{' ) {
        /* a brace binds without a sign */
    } else if( c == '+' && HoconCursor_peek(cursor, 1) == '=' ) {
        _fault(cursor->fault, HOCON_REFUSED, cursor->file, HoconCursor_position(cursor), "'+=' does not exist here");
        HoconCursor_skip_entry(cursor, "}");
        free(key);
        return HOCON_ENTRY_DONE;
    } else if( c == '=' ) {
        /* ONLY ':' BINDS (intend/61 o-10, ruled 2026-12-19): a key is bound
         * once to what holds; nothing is assigned.                         */
        _fault(cursor->fault, HOCON_REFUSED, cursor->file, HoconCursor_position(cursor),
               "'=' does not exist here: a key is bound with ':'");
        HoconCursor_skip_entry(cursor, "}");
        free(key);
        return HOCON_ENTRY_DONE;
    } else if( c && c != '\n' && strchr(HOCON_KEY_STOP, c) && ! strchr(",}]#", c) ) {
        const char* written = cursor->text + key_col;
        size_t      w_n = strcspn(written, ":{="), b = 0;
        while( b < w_n && _space_f((unsigned char)written[b]) ) ++b;
        while( w_n > b && _space_f((unsigned char)written[w_n - 1]) ) --w_n;
        _fault(cursor->fault, HOCON_SYNTAX, cursor->file, HoconCursor_position(cursor),
               "'%c' cannot stand in a bare key: a key with it carries quotes: \"%.*s\"", c, (int)(w_n - b), written + b);
        HoconCursor_skip_entry(cursor, "}");
        free(key);
        return HOCON_ENTRY_DONE;
    } else {
        _fault(cursor->fault, HOCON_SYNTAX, cursor->file, HoconCursor_position(cursor),
               "expected ':' or '{' after key '%s'", key);
        HoconCursor_skip_entry(cursor, "}");
        free(key);
        return HOCON_ENTRY_DONE;
    }

    /* A DOT IN A BARE KEY IS A PATH, as in HOCON (intend/61 o-10, ruled
     * 2026-12-19): 'a.b.c: 1' states the member 'c' of 'b' of 'a'. A key in
     * quotes is one key, dots and all.                                     */
    if( quoted_f || ! strchr(key, '.') ) {
        path = malloc(sizeof(char*)); path[0] = strdup(key); path_n = 1;
    } else {
        size_t from = 0, n = strlen(key), empty_f = 0;
        path = malloc((n + 1) * sizeof(char*));
        for(k = 0; k <= n; ++k) {
            if( k < n && key[k] != '.' ) continue;
            if( k == from ) empty_f = 1;
            path[path_n++] = _copy_n(key + from, k - from);
            from = k + 1;
        }
        if( empty_f ) {
            _fault(cursor->fault, HOCON_SYNTAX, cursor->file, key_position, "'%s' is no path: a name is missing beside a dot", key);
            HoconCursor_skip_entry(cursor, "}");
            goto done;
        }
    }
    chain = malloc(path_n * sizeof(HoconScope));
    for(k = 0; k + 1 < path_n; ++k) {
        object = _member_object(cursor, object, path[k], quoted_f, key, key_position);
        if( ! object ) { HoconCursor_skip_entry(cursor, "}"); goto done; }
        chain[k].object = object; chain[k].outer = scope;
        scope = &chain[k];
    }
    name = path[path_n - 1];

    if( ! strcmp(name, "given") && ! quoted_f ) {
        /* THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates and
         * expressions below, part of no result.                            */
        if( HoconCursor_peek(cursor, 0) != '{' ) { step = HOCON_ENTRY_PRIVATE_VALUE; goto waits; }
        if( ! object->private_keys ) object->private_keys = _node(HOCON_OBJECT, key_position);
        HoconCursor_skip(cursor, 1);
        step = HOCON_ENTRY_INTO;
        object = object->private_keys;
        goto waits;
    }

    standing = HoconNode_get(object, name);
    if( HoconCursor_peek(cursor, 0) == '{' && standing && standing->node->kind == HOCON_OBJECT ) {
        /* FURTHER MEMBERS OF AN OBJECT THAT STANDS: described, not merged; a
         * member stated twice is refused inside, as any key is.            */
        HoconCursor_skip(cursor, 1);
        step   = HOCON_ENTRY_INTO;
        object = standing->node;
        goto waits;
    }
    step = HOCON_ENTRY_VALUE;
waits:
    *state = malloc(sizeof(HoconEntryState));
    (*state)->key_position = key_position; (*state)->key = key;
    (*state)->path = path; (*state)->path_n = path_n; (*state)->chain = chain;
    (*state)->object = object; (*state)->name = name;
    (*state)->standing_f = step == HOCON_ENTRY_VALUE && standing != NULL;
    (*state)->scope = scope; (*state)->into = step == HOCON_ENTRY_INTO ? object : NULL;
    return step;
done:
    for(k = 0; k < path_n; ++k) free(path[k]);
    free(path); free(chain); free(key);
    return HOCON_ENTRY_DONE;
}

static void
_entry_end(HoconCursor* cursor, HoconEntryStep step, HoconEntryState* e, HoconNode* node)
/* RETURN: nothing; what the entry waited for is entered -- 'node' its value
 *         (NULL: the value parser recorded a fault and recovered) -- and
 *         'e' freed.                                                      */
{
    if( step == HOCON_ENTRY_PRIVATE_VALUE ) {
        HoconNode_free(node);
        _fault(cursor->fault, HOCON_SYNTAX, cursor->file, e->key_position,
               "'given' holds the keys that templates and expressions name; it is written 'given { ... }'");
    } else if( step == HOCON_ENTRY_VALUE && node ) {
        if( e->standing_f ) {
            _fault(cursor->fault, HOCON_SYNTAX, cursor->file, e->key_position,
                   "duplicate key '%s'; the first stands, this one is refused", e->key);
            HoconNode_free(node);
        } else
            _append_entry(e->object, strdup(e->name), e->key_position, node);
    }
    _entry_free(e);
}

static void
_after_entry(HoconCursor* cursor, size_t line_before)
/* RETURN: nothing; what follows an entry on its line is checked -- the
 *         entry began on 'line_before'.                                   */
{
    size_t      found_n = 0;
    const char* found;
    if( cursor->i_col == 0 && cursor->i_line > line_before ) return;   /* it left its line already */
    if( cursor->i_line >= cursor->line_n ) return;
    /* A '}' BEHIND A VALUE is no separator's business: it closes this object,
     * or the body says "unmatched '}'" itself.                              */
    if( (found = _rest_of_line_free(cursor, '}', &found_n)) ) {
        _separator_fault(cursor, "a value", found, found_n);
        HoconCursor_skip_entry(cursor, "}");
    }
}

/* THE PARSE KEEPS ITS OWN STACK (python hwut_hocon, ruled 2026-12-20: "a
 * 'stack' instead of recursion ... so that I would not rely on the call
 * stack size"): one frame per object or list being read, on the heap. A
 * value that opens one pushes its frame; the frame below waits -- a body
 * with its entry, a list with its item -- and takes what it reads. Nesting
 * is bounded by memory, not by the call stack. MEASURED before: 10 000
 * nested objects ended in a segmentation fault.                            */
typedef enum { HOCON_FRAME_BODY, HOCON_FRAME_LIST } HoconFrameKind;
typedef struct {
    HoconFrameKind    kind;
    HoconNode*        node;            /* the object or list being read     */
    int               terminator;      /* BODY: '}', or 0 for the text's end */
    HoconScope*       scope;           /* BODY: itself and the objects out  */
    const HoconScope* outer;           /* LIST: what its items see          */
    HoconEntryState*  entry;           /* BODY: the entry that waits        */
    HoconEntryStep    entry_step;
    size_t            line, column;    /* where the waiting entry/item began */
} HoconFrame;

static void
_frame_push(HoconFrame** stack, size_t* n, size_t* size, HoconFrameKind kind, HoconNode* node,
            int terminator, const HoconScope* outer)
/* RETURN: nothing; a frame reading 'node' on top of the stack.             */
{
    HoconFrame* f;
    if( *n == *size ) { *size = *size ? 2 * *size : 16; *stack = realloc(*stack, *size * sizeof(**stack)); }
    f = &(*stack)[(*n)++];
    memset(f, 0, sizeof(*f));
    f->kind = kind; f->node = node; f->terminator = terminator; f->outer = outer;
    if( kind == HOCON_FRAME_BODY ) {
        f->scope = malloc(sizeof(HoconScope));
        f->scope->object = node; f->scope->outer = outer;
    }
}

static HoconNode*
_parse_document(HoconCursor* cursor)
/* RETURN: the object of every entry up to the text's end -- the document. */
{
    HoconFrame* stack = NULL;
    size_t      n = 0, size = 0;
    HoconNode*  done = NULL;           /* what the frame that ended read    */
    int         ended_f = 0;           /* a frame ended, its waiter takes it */
    _frame_push(&stack, &n, &size, HOCON_FRAME_BODY, _node(HOCON_OBJECT, HoconCursor_position(cursor)), 0, NULL);
    while( 1 ) {
        HoconFrame*       f = &stack[n - 1];
        HoconNode*        node;
        HoconPosition     position;
        HoconValueStep    value_step;
        const HoconScope* seen;
        int               c;
        if( f->kind == HOCON_FRAME_BODY ) {
            if( ended_f ) {
                ended_f = 0;
                _entry_end(cursor, f->entry_step, f->entry, done);
                f->entry = NULL;
                _after_entry(cursor, f->line);
            }
            while( 1 ) {
                HoconEntryState* e;
                HoconEntryStep   step;
                _skip_blank(cursor);
                if( HoconCursor_at_end(cursor) ) {
                    if( f->terminator )
                        _fault(cursor->fault, HOCON_SYNTAX, cursor->file, HoconCursor_position(cursor),
                               "unterminated object: '%c' missing", f->terminator);
                    goto ends;
                }
                c = HoconCursor_peek(cursor, 0);
                if( f->terminator && c == f->terminator ) { HoconCursor_skip(cursor, 1); goto ends; }
                if( c == '}' ) {
                    _fault(cursor->fault, HOCON_SYNTAX, cursor->file, HoconCursor_position(cursor), "unmatched '}'");
                    HoconCursor_skip(cursor, 1);
                    continue;
                }
                f->line = cursor->i_line;
                step    = _entry_begin(cursor, f->node, f->scope, &e);
                if( step == HOCON_ENTRY_DONE ) { _after_entry(cursor, f->line); continue; }
                f->entry = e; f->entry_step = step;
                if( step == HOCON_ENTRY_INTO ) {
                    _frame_push(&stack, &n, &size, HOCON_FRAME_BODY, e->into, '}', e->scope);
                    goto next;
                }
                seen       = e->scope;
                value_step = _value_begin(cursor, 0, seen, &node, &position);
                if( value_step == HOCON_VALUE_READ ) {
                    _entry_end(cursor, step, e, node);
                    f->entry = NULL;
                    _after_entry(cursor, f->line);
                    continue;
                }
                goto opens;
            }
        } else {
            if( ended_f ) { ended_f = 0; _after_item(cursor, f->node, done, f->line, f->column); }
            while( 1 ) {
                _skip_blank(cursor);
                if( HoconCursor_at_end(cursor) ) {
                    _fault(cursor->fault, HOCON_SYNTAX, cursor->file, HoconCursor_position(cursor), "unterminated list: ']' missing");
                    goto ends;
                }
                c = HoconCursor_peek(cursor, 0);
                if( c == ']' ) { HoconCursor_skip(cursor, 1); goto ends; }
                if( c == ',' ) { HoconCursor_skip(cursor, 1); continue; }
                if( c == '}' ) {
                    /* A BRACE CLOSES THE OBJECT AROUND THE LIST: the ']' forgotten. */
                    _fault(cursor->fault, HOCON_SYNTAX, cursor->file, HoconCursor_position(cursor),
                           "unterminated list: ']' missing before '}'");
                    goto ends;
                }
                f->line = cursor->i_line; f->column = cursor->i_col;
                seen       = f->outer;
                value_step = _value_begin(cursor, 1, seen, &node, &position);
                if( value_step == HOCON_VALUE_READ ) { _after_item(cursor, f->node, node, f->line, f->column); continue; }
                goto opens;
            }
        }
    opens:
        /* THE VALUE OPENS AN OBJECT OR A LIST: its frame goes on top.       */
        if( value_step == HOCON_VALUE_OBJECT )
            _frame_push(&stack, &n, &size, HOCON_FRAME_BODY, _node(HOCON_OBJECT, HoconCursor_position(cursor)), '}', seen);
        else
            _frame_push(&stack, &n, &size, HOCON_FRAME_LIST, _node(HOCON_LIST, position), 0, seen);
        goto next;
    ends:
        /* THE FRAME ENDS: what it read goes to the frame below.            */
        done = f->node;
        free(f->scope);
        if( --n == 0 ) break;
        ended_f = 1;
    next:
        ;
    }
    free(stack);
    return done;
}

HoconNode*
Hocon_parse(const HoconSourceLine* line, size_t line_n, const char* file, HoconFaultList* fault)
/* RETURN: the document -- an object holding every entry of the outermost
 *         level, possibly none; every fault found appended to 'fault',
 *         none on a clean parse. 'file' names the file in the faults.     */
{
    HoconCursor      cursor;
    HoconNode*       document;
    HoconSourceLine* copy = NULL;
    /* A BYTE ORDER MARK before the first line's text is no part of it
     * (python hwut_hocon, ruled 2026-12-20).                               */
    if( line_n && ! strncmp(line[0].text, "\xEF\xBB\xBF", 3) ) {
        copy = malloc(line_n * sizeof(HoconSourceLine));
        memcpy(copy, line, line_n * sizeof(HoconSourceLine));
        copy[0].text += 3;
        line = copy;
    }
    HoconCursor_init(&cursor, line, line_n, file, fault);
    document = _parse_document(&cursor);
    free(copy);
    return document;
}
