/* @hwut {
 *     title:      "HWUCON parser: access"
 *     build      { framework: "make", target: "%.exe" }
 *     choices {
 *         positions { requirements: ["test_writing_support.c.hwucon_access"] }
 *         symbol-tables     { requirements: ["test_writing_support.c.hwucon_access"] }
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

typedef struct { char* copy; HwuconSourceLine* line; size_t n; } Lines;

static Lines
lines(const char* text, int line_offset, int column_offset)
/* RETURN: Lines, 'text' split at every newline (an ending one gives a last,
 *         empty line, as Python's 'split'), offsets applied uniformly.    */
{
    Lines  result;
    size_t i, n = 1;
    char*  p;
    for(i = 0; text[i]; ++i) n += text[i] == '\n';
    result.copy = strdup(text);
    result.line = malloc(n * sizeof(HwuconSourceLine));
    result.n    = 0;
    for(p = result.copy; ; ) {
        char* end = strchr(p, '\n');
        result.line[result.n].text          = p;
        result.line[result.n].line          = (int)result.n + 1 + line_offset;
        result.line[result.n].column_offset = column_offset;
        result.n += 1;
        if( ! end ) break;
        *end = '\0'; p = end + 1;
    }
    return result;
}

static void Lines_free(Lines* self) { free(self->copy); free(self->line); }

static void
show(const HwuconNode* node, int indent)
/* RETURN: nothing; the annotated tree is printed, positions included.     */
{
    char   pad[256], at[32], repr[4096];
    size_t i;
    snprintf(pad, sizeof(pad), "%*s", 4 * indent, "");
    switch( node->kind ) {
    case HWUCON_OBJECT:
        printf("%s{ at %s\n", pad, HwuconPosition_to_string(node->position, at, sizeof(at)));
        for(i = 0; i < node->entry_n; ++i) {
            printf("%s  key '%s' at %s ->\n", pad, node->entry[i].key,
                   HwuconPosition_to_string(node->entry[i].key_position, at, sizeof(at)));
            show(node->entry[i].node, indent + 1);
        }
        printf("%s}\n", pad);
        break;
    case HWUCON_LIST:
        printf("%s[ at %s\n", pad, HwuconPosition_to_string(node->position, at, sizeof(at)));
        for(i = 0; i < node->item_n; ++i) show(node->item[i], indent + 1);
        printf("%s]\n", pad);
        break;
    default:
        printf("%s%s (%s) at %s\n", pad, HwuconNode_value_repr(node, repr, sizeof(repr)),
               HwuconNode_type_name(node), HwuconPosition_to_string(node->position, at, sizeof(at)));
    }
}

static void
run_offset(const char* label, const char* text, int line_offset, int column_offset)
/* RETURN: nothing; 'text' is parsed, its tree and faults printed.         */
{
    Lines          l = lines(text, line_offset, column_offset);
    HwuconFaultList fault;
    HwuconNode*    document;
    char           buffer[2048];
    size_t         i;
    banner(label);
    HwuconFaultList_init(&fault);
    document = Hwucon_parse(l.line, l.n, "f.hocon", &fault);
    show(document, 0);
    for(i = 0; i < fault.n; ++i) printf("FAULT %s\n", HwuconFault_to_string(&fault.fault[i], buffer, sizeof(buffer)));
    HwuconNode_free(document); HwuconFaultList_free(&fault); Lines_free(&l);
}

static void run(const char* label, const char* text) { run_offset(label, text, 0, 0); }

static void
run_positions(void)
{
    const char* text = "hwut {\n" "    title: \"T\"\n" "}";
    run("plain: as its own file", text);
    run_offset("offset: same text, region begins at line 40, 3 columns stripped", text, 39, 3);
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
          const HwuconNode* const* given, size_t given_n, HwuconNameList* triggered, char* error)
/* RETURN: the document of 'text', read for the variants 'name'; NULL, refused
 *         ('error', 1024 bytes, says why).                                 */
{
    HwuconReading reading;
    Lines        l = lines(text, 0, 0);
    HwuconNode*  document;
    memset(&reading, 0, sizeof(reading));
    reading.variant = name;  reading.variant_n = names_n(name);
    reading.given   = given; reading.given_n   = given_n;
    reading.triggered = triggered;
    HwuconFaultList_init(fault);
    document = Hwucon_parse_for(l.line, l.n, file, fault, &reading, error, 1024);
    Lines_free(&l);
    return document;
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
    char           title[256], buffer[256], error[1024];
    size_t         i;
    run("the shared text", SHARED_TEXT);
    for(i = 0; i < 2; ++i) {
        const char*      label = i ? "OS.WINDOWS" : "no variant";
        HwuconNode*      shared = parse_for(SHARED_TEXT, "shared.conf", &fault, set[i], NULL, 0, NULL, error);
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
        document = parse_for(USING_TEXT, "f.hocon", &fault, set[i], given, 2, NULL, error);
        show(document, 0);
        show_faults(&fault);
        HwuconNode_free(document); HwuconNode_free(table); HwuconNode_free(plain);
    }
    run("nothing handed in", USING_TEXT);
    document = parse_for("a: 1\n", "f.hocon", &fault, set[0], NULL, 0, NULL, error);
    banner("a text without givens");
    printf("%s\n", Hwucon_givens(document) ? "a table" : "None");
    HwuconNode_free(document);
    HwuconFaultList_free(&fault);
}

int
main(int argc, char** argv)
{
    static const HwutRunner_Choice choice_list[] = {
        { "positions", run_positions },
        { "symbol-tables", run_symbol_tables },
        { NULL, NULL }
    };
    HwutRunner runner;
    HwutRunner_init(&runner, argc, argv, "HWUCON parser: access;", choice_list);
    return HwutRunner_run(&runner);
}
