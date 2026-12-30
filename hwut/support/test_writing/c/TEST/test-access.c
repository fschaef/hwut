/* @hwut {
 *     title:      "HWUCON parser: access"
 *     build      { framework: "make", target: "%.exe" }
 *     choices {
 *         positions { requirements: ["test_writing_support.c.hwucon_access"] }
 *         symbol-tables     { requirements: ["test_writing_support.c.hwucon_access"] }
 *         sources   { requirements: ["test_writing_support.c.hwucon_access"] }
 *     }
 *     interactive: true
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: The C port of 'python/TEST/test-access.py', choice for choice,
 *          held against its GOOD files by '.link'. A value prints as Python's
 *          '%r (type)' prints it.
 * _____________________________________________________________________________
 */
#define _POSIX_C_SOURCE 200809L
#include <setjmp.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/time.h>
#include "hwut_runner.h"
#include "hwucon.h"
#include "deterministic_random.h"

static void banner(const char* label) { printf("\n--- %s ---\n", label); }

static FILE* show_out;      /* where 'show' prints; NULL: the standard output */

static void
show(const HwuconNode* node, int indent)
/* RETURN: nothing; the annotated tree is printed, positions included.     */
{
    FILE*  out = show_out ? show_out : stdout;
    char   pad[256], at[32], repr[4096];
    size_t i;
    snprintf(pad, sizeof(pad), "%*s", 4 * indent, "");
    switch( node->kind ) {
    case HWUCON_OBJECT:
        fprintf(out, "%s{ at %s\n", pad, HwuconPosition_to_string(node->position, at, sizeof(at)));
        for(i = 0; i < node->entry_n; ++i) {
            fprintf(out, "%s  key '%s' at %s ->\n", pad, node->entry[i].key,
                   HwuconPosition_to_string(node->entry[i].key_position, at, sizeof(at)));
            show(node->entry[i].node, indent + 1);
        }
        fprintf(out, "%s}\n", pad);
        break;
    case HWUCON_LIST:
        fprintf(out, "%s[ at %s\n", pad, HwuconPosition_to_string(node->position, at, sizeof(at)));
        for(i = 0; i < node->item_n; ++i) show(node->item[i], indent + 1);
        fprintf(out, "%s]\n", pad);
        break;
    default:
        fprintf(out, "%s%s (%s) at %s\n", pad, HwuconNode_value_repr(node, repr, sizeof(repr)),
               HwuconNode_type_name(node), HwuconPosition_to_string(node->position, at, sizeof(at)));
    }
}

static void
run(const char* label, const char* text)
/* RETURN: nothing; 'text' is parsed, its tree and faults printed.         */
{
    HwuconFaultList fault;
    HwuconNode*    document;
    char           buffer[2048];
    size_t         i;
    banner(label);
    HwuconFaultList_init(&fault);
    document = Hwucon_parse(text, strlen(text), "f.hocon", &fault, NULL);
    show(document, 0);
    for(i = 0; i < fault.n; ++i) printf("FAULT %s\n", HwuconFault_to_string(&fault.fault[i], buffer, sizeof(buffer)));
    HwuconNode_free(document); HwuconFaultList_free(&fault);
}

static void
run_positions(void)
{
    const char* text = "hwut {\n" "    title: \"T\"\n" "}";
    run("plain: as its own file", text);
}

static const char SHARED_TEXT[] =
    "variants [ @OS [ WINDOWS, LINUX ] ]\n"
    "given { root: \"/opt/rig\"\n"
    "        base: 0x4000_0000\n"
    "        @OS.WINDOWS { root: \"C:/rig\" } }\n"
    "title: \"shared\"\n";

static const char USING_TEXT[] =
    "log:   $\"{root}/log\"\n"
    "hsync: !{ {base} + 0x10 }\n"
    "run:   $\"{test} {choice}\"\n"
    "given { base: 7 }\n"
    "own:   !{ {base} }\n"
    "shell: \"sh\"\n"
    "@OS.WINDOWS { shell: \"pwsh\" }\n"
    "lost:  $\"{nowhere}\"\n";

/* The variants a text is read for, NULL-ended; none, "no variant".          */
typedef const char* const Names[4];

static size_t
names_n(const char* const* name)
/* RETURN: the number of names before the NULL.                             */
{ size_t n = 0; while( name[n] ) ++n; return n; }

static char*
joined(const char* const* name, size_t n, const char* none, char* buffer)
/* RETURN: 'buffer', the 'n' names with ', ' between them; 'none' for none. */
{
    size_t i;
    strcpy(buffer, n ? "" : none);
    for(i = 0; i < n; ++i) { if( i ) strcat(buffer, ", "); strcat(buffer, name[i]); }
    return buffer;
}

static HwuconNode*
parse_for(const char* text, const char* file, HwuconFaultList* fault, const char* const* name,
          const HwuconNode* const* given, size_t given_n, HwuconNameList* triggered)
/* RETURN: the document of 'text', read for the variants 'name'; empty
 *         where the reading cannot be -- a fault in 'fault' says why.      */
{
    HwuconReading reading;
    memset(&reading, 0, sizeof(reading));
    reading.variant = name;  reading.variant_n = names_n(name);
    reading.given   = given; reading.given_n   = given_n;
    reading.triggered = triggered;
    HwuconFaultList_init(fault);
    return Hwucon_parse(text, strlen(text), file, fault, &reading);
}

static void
show_faults(HwuconFaultList* fault)
/* RETURN: nothing; every fault printed, the list given back.               */
{
    char   buffer[4096];
    size_t i;
    for(i = 0; i < fault->n; ++i) printf("FAULT %s\n", HwuconFault_to_string(&fault->fault[i], buffer, sizeof(buffer)));
    HwuconFaultList_free(fault);
}

static void
run_symbol_tables(void)
{
    static Names set[] = { { NULL }, { "OS.WINDOWS", NULL } };
    HwuconFaultList fault;
    HwuconNode*    document;
    char           title[256], buffer[256];
    size_t         i;
    run("the shared text", SHARED_TEXT);
    for(i = 0; i < 2; ++i) {
        const char*      label = i ? "OS.WINDOWS" : "no variant";
        HwuconNode*      shared = parse_for(SHARED_TEXT, "shared.conf", &fault, set[i], NULL, 0, NULL);
        HwuconNode*      table  = Hwucon_givens(shared);
        HwuconNode*      plain  = Hwucon_symbol_table();
        const HwuconNode* given[2];
        HwuconFaultList_free(&fault);
        HwuconNode_free(shared);
        snprintf(title, sizeof(title), "its givens, read for %s", label);
        banner(title);
        show(table, 0);
        printf("variants declared: %s\n", joined((const char* const*)table->variant, table->variant_n, "none", buffer));
        snprintf(title, sizeof(title), "handed in, with {test, choice}, read for %s", label);
        banner(title);
        Hwucon_symbol_str(plain, "test", "test-a.py");
        Hwucon_symbol_str(plain, "choice", "fast");
        given[0] = table; given[1] = plain;
        document = parse_for(USING_TEXT, "f.hocon", &fault, set[i], given, 2, NULL);
        show(document, 0);
        show_faults(&fault);
        HwuconNode_free(document); HwuconNode_free(table); HwuconNode_free(plain);
    }
    run("nothing handed in", USING_TEXT);
    document = parse_for("a: 1\n", "f.hocon", &fault, set[0], NULL, 0, NULL);
    banner("a text without givens");
    printf("%s\n", Hwucon_givens(document) ? "a table" : "None");
    HwuconNode_free(document);
    HwuconFaultList_free(&fault);
}

static const char SOURCE_TEXT[] = "name: \"probe\"\n"
                                  "city: \"K\xC3\xB6ln \xF0\x9F\x98\x80\"\n"
                                  "port = 7\n"
                                  "last: [1, 2]\n";

typedef struct { char* byte; size_t n; } Bytes;

static Bytes
with_line_end(const char* text, const char* line_end)
/* RETURN: Bytes, 'text' with 'line_end' for each of its newlines; the
 *         caller frees them.                                              */
{
    Bytes  result;
    size_t i, end_n = strlen(line_end);
    result.byte = malloc(2 * strlen(text) + 1);
    result.n    = 0;
    for(i = 0; text[i]; ++i) {
        if( text[i] != '\n' ) { result.byte[result.n++] = text[i]; continue; }
        memcpy(result.byte + result.n, line_end, end_n); result.n += end_n;
    }
    return result;
}

static Bytes
with_mark(Bytes text)
/* RETURN: Bytes, the UTF-8 'text' behind its byte order mark.             */
{
    Bytes result;
    result.byte = malloc(text.n + 3);
    memcpy(result.byte, "\xEF\xBB\xBF", 3);
    memcpy(result.byte + 3, text.byte, text.n);
    result.n = text.n + 3;
    return result;
}

static Bytes
utf16(Bytes text, int big_f)
/* RETURN: Bytes, the UTF-8 'text' as UTF-16 of the byte order 'big_f' says,
 *         behind its mark. The page's own means: C has no such converter. */
{
    Bytes  result;
    size_t i = 0, k;
    result.byte = malloc(4 * text.n + 2);
    result.n    = 0;
    result.byte[result.n++] = (char)(big_f ? 0xFE : 0xFF);
    result.byte[result.n++] = (char)(big_f ? 0xFF : 0xFE);
    while( i < text.n ) {
        unsigned char lead   = (unsigned char)text.byte[i];
        size_t        length = lead < 0x80 ? 1 : lead < 0xE0 ? 2 : lead < 0xF0 ? 3 : 4;
        unsigned long code   = length == 1 ? lead : lead & (0xFFu >> (length + 1));
        unsigned long unit[2];
        size_t        unit_n = 1;
        for(k = 1; k < length; ++k) code = (code << 6) | ((unsigned char)text.byte[i + k] & 0x3F);
        i += length;
        if( code < 0x10000 ) unit[0] = code;
        else { unit[0] = 0xD800 + ((code - 0x10000) >> 10); unit[1] = 0xDC00 + ((code - 0x10000) & 0x3FF); unit_n = 2; }
        for(k = 0; k < unit_n; ++k) {
            result.byte[result.n++] = (char)(big_f ? unit[k] >> 8 : unit[k] & 0xFF);
            result.byte[result.n++] = (char)(big_f ? unit[k] & 0xFF : unit[k] >> 8);
        }
    }
    return result;
}

static char*
shown(Bytes source, int stream_f)
/* RETURN: what reading 'source' gives -- the tree and the faults, as 'run'
 *         prints them; 'stream_f': read from a stream. The caller frees it.*/
{
    HwuconFaultList fault;
    HwuconNode*     document;
    FILE*           out = tmpfile();
    char            buffer[2048];
    char*           result;
    size_t          i, n;
    HwuconFaultList_init(&fault);
    if( stream_f ) {
        FILE* stream = tmpfile();
        fwrite(source.byte, 1, source.n, stream); rewind(stream);
        document = Hwucon_parse_stream(stream, "f.hocon", &fault, NULL);
        fclose(stream);
    } else {
        document = Hwucon_parse(source.byte, source.n, "f.hocon", &fault, NULL);
    }
    show_out = out; show(document, 0); show_out = NULL;
    for(i = 0; i < fault.n; ++i) fprintf(out, "FAULT %s\n", HwuconFault_to_string(&fault.fault[i], buffer, sizeof(buffer)));
    HwuconNode_free(document); HwuconFaultList_free(&fault);
    n = (size_t)ftell(out); rewind(out);
    result = malloc(n + 1);
    n = fread(result, 1, n, out); result[n] = '\0';
    fclose(out);
    return result;
}

static void
run_sources(void)
/* RETURN: nothing; one text in eighteen forms reads alike, and bytes that
 *         are no text are one fault. C KNOWS A TEXT AS ITS BYTES: "a
 *         string" is the text in UTF-8, as 'Hwucon_parse' takes it.       */
{
    static const char* const end_name[] = { "LF", "CR LF", "CR" };
    static const char* const end[]      = { "\n", "\r\n", "\r" };
    static const char* const form_name[] = { "a string", "UTF-8", "UTF-8 with mark", "UTF-16 LE", "UTF-16 BE", "a stream" };
    static const char no_utf8[]  = "a: 1\nb: \"\xff\"\n";
    static const char no_utf16[] = "\xff\xfe" "a\0:\0 \0" "1\0\n\0b\0" "\x00\xd8" "c";
    Bytes  plain;
    char*  first;
    size_t e, f, i;
    plain.byte = (char*)SOURCE_TEXT; plain.n = strlen(SOURCE_TEXT);
    banner("the text, lines ended by LF, a string");
    first = shown(plain, 0);
    printf("%s", first);
    banner("the same text in every form");
    for(e = 0; e < 3; ++e) {
        Bytes text = with_line_end(SOURCE_TEXT, end[e]);
        for(f = 0; f < 6; ++f) {
            Bytes source = f == 2 ? with_mark(text) : f == 3 ? utf16(text, 0) : f == 4 ? utf16(text, 1) : text;
            char* answer = shown(source, f == 5);
            if( ! strcmp(answer, first) ) printf("%-6s %-16s as the first\n", end_name[e], form_name[f]);
            else                          printf("%-6s %-16s DIFFERS:\n%s\n", end_name[e], form_name[f], answer);
            free(answer);
            if( source.byte != text.byte ) free(source.byte);
        }
        free(text.byte);
    }
    free(first);
    banner("bytes that are no text");
    for(i = 0; i < 2; ++i) {
        HwuconFaultList fault;
        HwuconNode*     document;
        HwuconFaultList_init(&fault);
        document = i ? Hwucon_parse(no_utf16, sizeof(no_utf16) - 1, "f.hocon", &fault, NULL)
                     : Hwucon_parse(no_utf8, strlen(no_utf8), "f.hocon", &fault, NULL);
        show_faults(&fault);
        printf("entries: %d\n", (int)document->entry_n);
        HwuconNode_free(document);
    }
}

int
main(int argc, char** argv)
{
    static const HwutRunner_Choice choice_list[] = {
        { "positions", run_positions },
        { "symbol-tables", run_symbol_tables },
        { "sources", run_sources },
        { NULL, NULL }
    };
    HwutRunner runner;
    HwutRunner_init(&runner, argc, argv, "HWUCON parser: access;", choice_list);
    return HwutRunner_run(&runner);
}
