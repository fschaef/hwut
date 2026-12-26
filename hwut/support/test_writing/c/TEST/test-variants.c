/* @hwut {
 *     title:      "HWUCON parser: variants"
 *     build      { framework: "make", target: "%.exe" }
 *     choices {
 *         "variants"        { requirements: ["test_writing_support.c.hwucon_variants"] }
 *         variant-faults    { requirements: ["test_writing_support.c.hwucon_variants"] }
 *     }
 *     interactive: true
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: The C port of 'python/TEST/test-variants.py', choice for choice,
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

/* ------------------------------------------------- variants, relations, tables */
static const char VARIANT_TEXT[] =
    "variants [\n"
    "    @OS        [ WINDOWS [ 10 [ SERVER, DESKTOP ], 11 [ SERVER, DESKTOP ] ],\n"
    "                 LINUX, MACOS, BSD, QNX ]\n"
    "    @TRANSPORT [ TCP, UDP, CAN, MOST ]\n"
    "]\n"
    "# general first, the sections of an object at its end\n"
    "env { PYTHON:  \"python3\"\n"
    "      path:    [\"adm/tools\"]\n"
    "      command: $\"{PYTHON} -m hwut\"\n"
    "      @OS.WINDOWS { PYTHON: \"python\"\n"
    "                    @OS.WINDOWS.10 { @OS.WINDOWS.10.SERVER  { PYTHON: \"py -3.9\" }\n"
    "                                     @OS.WINDOWS.10.DESKTOP { PYTHON: \"py\" } } }\n"
    "      @OS.LINUX   { path: [\"/usr/local/bin\"] } }\n"
    "# an object in a section adapts the members it names, no more\n"
    "greeting { x: \"Hi\", y: \"world\" }\n"
    "@OS.WINDOWS { greeting { x: \"Hallo\" } }\n"
    "line: $\"{greeting.x} {greeting.y}\"\n"
    "# a section above the key it overrides\n"
    "@OS.BSD { tmp: \"/var/tmp\" }\n"
    "tmp: \"/tmp\"\n"
    "log: $\"{tmp}/hwut.log\"\n"
    "link { port: 5000, retries: 0\n"
    "       @OS.BSD { @TRANSPORT.TCP { port: 7000 }\n"
    "                 @TRANSPORT.UDP { port: 7001, retries: 3 } } }\n"
    "# an object in a list; a given block\n"
    "step: [ { run: \"make\", @OS.WINDOWS { run: \"nmake\" } }, { run: \"test\" } ]\n"
    "given { root: \"/opt\"\n"
    "        @OS.WINDOWS { root: \"C:/hwut\" } }\n"
    "bin: $\"{root}/bin\"\n";

static const char VARIANT_FAULT_TEXT[] =
    "variants [ @OS [ WINDOWS [ 10, 11 ], LINUX ], @TRANSPORT [ TCP, UDP ] ]\n"
    "a: 1\n"
    "@OS.WINDOWS.12 { a: 2 }\n"
    "@WINDOWS { a: 2 }\n"
    "@OS.WINDOWS a: 2\n"
    "b { x: 0, @TRANSPORT.TCP { x: 1 }\n"
    "          @OS.WINDOWS    { x: 2 } }\n"
    "c { x: 0, @OS.LINUX { x: 1 }\n"
    "          @OS.LINUX { x: 2 } }\n"
    "d { x: 0, @OS.LINUX { @OS.WINDOWS.10 { x: 1 } } }\n"
    "e { b { c: 0 }, @OS.WINDOWS { b.c: 1 }\n"
    "                @OS.LINUX { given { p: 1 } } }\n"
    "# a variant adapts what stands: no new key, an object as an object\n"
    "g { x: 1, h { y: 2 } }\n"
    "@OS.LINUX { g { z: 3, x { q: 1 }, h: 5, h2 { y: 4 } } }\n"
    "variants [ @X [ Y ] ]\n"
    "f { variants [ @X [ Y ] ] }\n"
    "variants: 5\n";

static const char DECLARATION_FAULT_TEXT[] =
    "variants [ @os [ windows ], OS [ A ], @B, @C [ D, D, @E ] ]\n";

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
run_for(const char* label, const char* text, const char* const* name)
/* RETURN: nothing; as 'run', 'text' read for the variants 'name'.          */
{
    HwuconFaultList fault;
    char           title[256], buffer[256], error[1024];
    HwuconNode*    document;
    snprintf(title, sizeof(title), "%s%s", label, joined(name, names_n(name), "no variant", buffer));
    banner(title);
    document = parse_for(text, "f.hocon", &fault, name, NULL, 0, NULL, error);
    show(document, 0);
    show_faults(&fault);
    HwuconNode_free(document);
}

static void
run_variants(void)
{
    static Names set[] = { { NULL }, { "OS.WINDOWS", NULL },
                           { "OS.WINDOWS", "OS.WINDOWS.10", "OS.WINDOWS.10.SERVER", NULL },
                           { "OS.BSD", "TRANSPORT.UDP", NULL } };
    size_t i;
    for(i = 0; i < 4; ++i) {
        HwuconFaultList fault;
        HwuconNameList  triggered;
        char           title[256], buffer[256], error[1024];
        HwuconNode*    document;
        HwuconNameList_init(&triggered);
        document = parse_for(VARIANT_TEXT, "f.hocon", &fault, set[i], NULL, 0, &triggered, error);
        snprintf(title, sizeof(title), "read for %s", joined(set[i], names_n(set[i]), "no variant", buffer));
        banner(title);
        show(document, 0);
        show_faults(&fault);
        printf("triggered: %s\n", joined((const char* const*)triggered.name, triggered.n, "none", buffer));
        HwuconNameList_free(&triggered);
        HwuconNode_free(document);
    }
}

static void
run_variant_faults(void)
{
    static Names read[]    = { { NULL }, { "OS.LINUX", NULL } };
    static Names refused[] = { { "OS.LINUX", "OS.WINDOWS", NULL }, { "OS.WINDOWS.12", NULL }, { "WINDOWS", NULL } };
    static Names windows   = { "OS.WINDOWS", NULL };
    HwuconFaultList fault;
    HwuconNameList  triggered;
    HwuconNode*    document;
    char           title[256], buffer[256], error[1024];
    size_t         i;
    for(i = 0; i < 2; ++i) run_for("faults, read for ", VARIANT_FAULT_TEXT, read[i]);
    run("faults of a declaration", DECLARATION_FAULT_TEXT);
    for(i = 0; i < 3; ++i) {
        snprintf(title, sizeof(title), "handed in: %s", joined(refused[i], names_n(refused[i]), "", buffer));
        banner(title);
        document = parse_for(VARIANT_FAULT_TEXT, "f.hocon", &fault, refused[i], NULL, 0, NULL, error);
        if( document ) printf("read\n");
        else           printf("ValueError: %s\n", error);
        HwuconNode_free(document);
        HwuconFaultList_free(&fault);
    }
    banner("a text that declares nothing, read for OS.WINDOWS");
    HwuconNameList_init(&triggered);
    document = parse_for("a: 1\n", "f.hocon", &fault, windows, NULL, 0, &triggered, error);
    show(document, 0);
    printf("faults: %d; triggered: %s\n", (int)fault.n,
           joined((const char* const*)triggered.name, triggered.n, "none", buffer));
    HwuconNode_free(document);
    HwuconNameList_free(&triggered);
    HwuconFaultList_free(&fault);
}

int
main(int argc, char** argv)
{
    static const HwutRunner_Choice choice_list[] = {
        { "variants", run_variants }, { "variant-faults", run_variant_faults },
        { NULL, NULL }
    };
    HwutRunner runner;
    HwutRunner_init(&runner, argc, argv, "HWUCON parser: variants;", choice_list);
    return HwutRunner_run(&runner);
}
