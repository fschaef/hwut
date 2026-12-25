/* @hwut {
 *     title:      "HWUCON parser: folded tables"
 *     build      { framework: "make", target: "%.exe" }
 *     choices {
 *         reads      { requirements: ["test_writing_support.c.hwucon_tables"] }
 *         "variants" { requirements: ["test_writing_support.c.hwucon_tables"] }
 *         faults     { requirements: ["test_writing_support.c.hwucon_tables"] }
 *     }
 *     interactive: true
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: FOLDED TABLES, the one subject of this page (ruled 2026-12-25:
 *          tests are grouped by subject, in every language): the C port of
 *          'python/TEST/test-tables.py', choice for choice, held against its
 *          GOOD files by '.link'.
 * _____________________________________________________________________________
 */
#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "hwut_runner.h"
#include "hwucon.h"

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

static const char TABLE_TEXT[] =
    "variants [ @OS [ LINUX, WINDOWS ], @T [ TCP ] ]\n"
    "given { root: \"/opt\", one: 1, base: [ \"-g\" ] }\n"
    "address [ street, house_number, zip, country ] {\n"
    "    \"Heinz\": [ \"Normalstreet\", 5,    89123, \"West Carolina\" ]\n"
    "    \"Otto\":  [ \"Otherstreet\",  4711, 64021, \"East Cologne\"  ]\n"
    "}\n"
    "person [ name, parents ]: [\n"
    "    [ \"Gerald\", \"Erwin&Marry\"  ]\n"
    "    [ \"Claire\", \"Klaus&Martha\" ]\n"
    "]\n"
    "line [ a, b ]: { r: [ 1, 2 ], s: [ 3, 4 ] }\n"
    "wide [ a      # the first\n"
    "       b ] {\n"
    "    r: [ 1,    # one\n"
    "         \"\303\274\" ]   // two\n"
    "}\n"
    "kind [ dir, log, n, m, flags, sub, none ] {\n"
    "    r: [ \"rig\", $\"{root}/{dir}/log\", 0x10, !{ {n} + {one} }, ~[ {base}, \"-c\" ], { x: 1, y: [ 2 ] }, null ]\n"
    "}\n"
    "name [ \"a.b\", c.d, c.e, \"given\" ] {\n"
    "    x.y:   [ 1, 2, 3, 4 ]\n"
    "    \"x.y\": [ 5, 6, 7, 8 ]\n"
    "}\n"
    "more [ a ] { r: [ 1 ] }\n"
    "more [ b ] { r: [ 2 ] }\n"
    "more { r { c: 3 }, s: 4 }\n"
    "empty [ a ] { }\n"
    "none [ a ]: [ ]\n"
    "deep { y.z [ a ] { r: [ 1 ] } }\n"
    "tool [ exe, call ] {\n"
    "    cc: [ \"gcc\", $\"{exe} -c\" ]\n"
    "    ld: [ \"ld\",  $\"{exe} -o\" ]\n"
    "}\n"
    "box {\n"
    "    @OS.WINDOWS { early { cc { exe: \"cl\" } } }\n"
    "    early [ exe, call ] {\n"
    "        cc: [ \"gcc\", $\"{exe} -c\" ]\n"
    "    }\n"
    "}\n"
    "both [ exe, n ] {\n"
    "    cc: [ \"gcc\", 1 ]\n"
    "    ld: [ \"ld\",  2 ]\n"
    "}\n"
    "nest [ exe, n ] { cc: [ \"gcc\", 1 ] }\n"
    "rows [ a, b ]: [ [ 1, 2 ], [ 3, 4 ] ]\n"
    "cell [ a, sub ] {\n"
    "    r: [ 1, { x: 1\n"
    "              @OS.WINDOWS { x: 2 } } ]\n"
    "}\n"
    "@OS.WINDOWS {\n"
    "    tool { cc { exe: $\"{exe}.exe\" } }\n"
    "    both [ exe ] {\n"
    "        cc: [ \"cl\" ]\n"
    "        ld: [ $\"{exe}.exe\" ]\n"
    "    }\n"
    "    nest { cc { exe: \"cl\", n: 2 } }\n"
    "    @T.TCP { nest { cc { n: 3 } } }\n"
    "    rows [ a, b ]: [ [ 5, 6 ] ]\n"
    "}\n"
    "end: true\n";

static const char TABLE_FAULT_TEXT[] =
    "variants [ @OS [ LINUX, WINDOWS ] ]\n"
    "# a column twice\n"
    "t01 [ a, a ] {\n"
    "  r: [ 1, 2 ]\n"
    "  s: [ 3, 4 ]\n"
    "}\n"
    "ok01: true\n"
    "# two columns, one member\n"
    "t02 [ a, a.b ] {\n"
    "  r: [ 1, 2 ]\n"
    "}\n"
    "ok02: true\n"
    "# the same, the longer first\n"
    "t03 [ a.b.c, a.b ] {\n"
    "  r: [ 1, 2 ]\n"
    "}\n"
    "ok03: true\n"
    "# a column that is no path\n"
    "t04 [ a..b, c ] {\n"
    "  r: [ 1, 2 ]\n"
    "}\n"
    "ok04: true\n"
    "# a word of the language\n"
    "t05 [ given, b ] {\n"
    "  r: [ 1, 2 ]\n"
    "}\n"
    "ok05: true\n"
    "# junk behind a column\n"
    "t06 [ a \"b\", c ] {\n"
    "  r: [ 1, 2 ]\n"
    "}\n"
    "ok06: true\n"
    "# no column\n"
    "t07 [ ] {\n"
    "  r: [ ]\n"
    "}\n"
    "ok07: true\n"
    "# a cell missing\n"
    "t08 [ a, b, c ] {\n"
    "  r: [ 1 ]\n"
    "  s: [ 2, 3, 4 ]\n"
    "}\n"
    "ok08: true\n"
    "# cells too many\n"
    "t09 [ a ] {\n"
    "  r: [ 1, 2, 3 ]\n"
    "  s: [ 4 ]\n"
    "}\n"
    "ok09: true\n"
    "# a cell that is no value\n"
    "t10 [ a, b ] {\n"
    "  r: [ yes, 1 ]\n"
    "  s: [ 2, \"x ]\n"
    "  u: [ 3, 4 ]\n"
    "}\n"
    "ok10: true\n"
    "# a blank separates no cells\n"
    "t11 [ a, b ] {\n"
    "  r: [ 1 2, 3 ]\n"
    "}\n"
    "ok11: true\n"
    "# a cell with a key\n"
    "t12 [ a, b ] {\n"
    "  r: [ 1, b: 2 ]\n"
    "}\n"
    "ok12: true\n"
    "# a cell names one behind it\n"
    "t13 [ a, b ] {\n"
    "  r: [ $\"{b}\", \"x\" ]\n"
    "}\n"
    "ok13: true\n"
    "# a row does not end\n"
    "t14 [ a, b ] {\n"
    "  r: [ 1, 2\n"
    "  s: [ 3, 4 ]\n"
    "}\n"
    "ok14: true\n"
    "# a row of a list does not end\n"
    "t15 [ a ]: [\n"
    "  [ 1\n"
    "  [ 2 ]\n"
    "]\n"
    "ok15: true\n"
    "# a row before the brace\n"
    "t16 [ a ] { r: [ 1 }\n"
    "ok16: true\n"
    "# a row twice\n"
    "t17 [ a ] {\n"
    "  r: [ 1 ]\n"
    "  r: [ 2 ]\n"
    "}\n"
    "ok17: true\n"
    "# a row written as an object\n"
    "t18 [ a ] {\n"
    "  r { a: 1 }\n"
    "  s: { a: 1\n"
    "  }\n"
    "  u: [ 1 ]\n"
    "}\n"
    "ok18: true\n"
    "# a row that is a value\n"
    "t19 [ a ] {\n"
    "  r: 1\n"
    "  s: [ 2 ]\n"
    "}\n"
    "ok19: true\n"
    "# the same in a list\n"
    "t20 [ a ]: [\n"
    "  { a: 1 }\n"
    "  1\n"
    "  [ 2 ]\n"
    "]\n"
    "ok20: true\n"
    "# junk behind a row\n"
    "t21 [ a ]: [\n"
    "  [ 1 ] 5\n"
    "  [ 2 ]\n"
    "]\n"
    "ok21: true\n"
    "# a section between the rows\n"
    "t22 [ a ] {\n"
    "  r: [ 1 ]\n"
    "  @OS.WINDOWS { r {\n"
    "    a: 2 } }\n"
    "  s: [ 3 ]\n"
    "}\n"
    "ok22: true\n"
    "# a section in a row\n"
    "t23 [ a ] {\n"
    "  r: [ @OS.WINDOWS { a: 1 } ]\n"
    "}\n"
    "ok23: true\n"
    "# a section in a list of rows\n"
    "t24 [ a ]: [\n"
    "  @OS.WINDOWS { a: 1 }\n"
    "  [ 1 ]\n"
    "]\n"
    "ok24: true\n"
    "# a value stands under the name\n"
    "t25: 1\n"
    "t25 [ a ] {\n"
    "  r: [ 1 ]\n"
    "}\n"
    "ok25: true\n"
    "# the ':' of a list forgotten\n"
    "t26 [ \"a\", \"b\" ]\n"
    "ok26: true\n"
    "# the ':' before rows forgotten\n"
    "t27 [ a ] [ [ 1 ] ]\n"
    "ok27: true\n"
    "# a no-break space\n"
    "t28\302\240[ a,\302\240b ] {\n"
    "  r: [ 1,\302\2402 ]\n"
    "}\n"
    "ok28: true\n"
    "# what the table does not state\n"
    "o29 {\n"
    "  t29 [ a ] { r: [ 1 ] }\n"
    "  @OS.WINDOWS { t29 { r { b: 1 }, s { a: 1 } } }\n"
    "}\n"
    "ok29: true\n"
    "# a cell is a value, and stays one\n"
    "o30 {\n"
    "  t30 [ a ] { r: [ 1 ] }\n"
    "  @OS.WINDOWS { t30 { r { a { x: 1 } } } }\n"
    "}\n"
    "ok30: true\n"
    "# 'given' is no table\n"
    "given [ a ]\n"
    "ok31: true\n";

static void
run_reads(void)
{
    static Names none = { NULL };
    run_for("read for ", TABLE_TEXT, none);
}

static void
run_variants(void)
{
    static Names set[] = { { "OS.WINDOWS", NULL }, { "OS.WINDOWS", "T.TCP", NULL } };
    size_t i;
    for(i = 0; i < 2; ++i) run_for("read for ", TABLE_TEXT, set[i]);
}

static void
run_faults(void)
{
    static Names set[] = { { NULL }, { "OS.WINDOWS", NULL } };
    size_t i;
    for(i = 0; i < 2; ++i) run_for("faults, read for ", TABLE_FAULT_TEXT, set[i]);
    run("the columns do not end", "t [ a, b");
}

int
main(int argc, char** argv)
{
    static const HwutRunner_Choice choice_list[] = {
        { "reads", run_reads }, { "variants", run_variants }, { "faults", run_faults },
        { NULL, NULL }
    };
    HwutRunner runner;
    HwutRunner_init(&runner, argc, argv, "HWUCON parser: folded tables;", choice_list);
    return HwutRunner_run(&runner);
}
