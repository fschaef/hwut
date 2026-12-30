/* @hwut {
 *     title:      "HWUCON parser: relations"
 *     build      { framework: "make", target: "%.exe" }
 *     choices {
 *         own-keys  { requirements: ["test_writing_support.c.hwucon_relations"] }
 *         derived   { requirements: ["test_writing_support.c.hwucon_relations"] }
 *         template  { requirements: ["test_writing_support.c.hwucon_relations"] }
 *         relations         { requirements: ["test_writing_support.c.hwucon_relations"] }
 *         relation-faults   { requirements: ["test_writing_support.c.hwucon_relations"] }
 *     }
 *     interactive: true
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: The C port of 'python/TEST/test-relations.py', choice for choice,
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
run_template(void)
{
    run("names filled in, from the enclosing object outwards",
        "root: \"/opt/gateway\"\n"
        "caps {\n"
        "    log:  $\"{root}/log\"\n"
        "    deep: $\"{log}/deep\"\n"
        "}\n"
        "plain: \"{root} stays as written\"\n"
        "brace: $\"{{root}} and }}\"\n"
        "esc:   $\"\\t{root}\\n\"\n"
        "list:  [$\"{root}/a\", \"{root}\"]\n");
    run("several lines: laid out first, then filled in",
        "two: \"x\\ny\"\n"
        "doc: $\"\"\"\n"
        "    head {two}\n"
        "      tail {{ok}}\n"
        "    \"\"\"\n");
    run("faults: each at its place",
        "port: 8080\n"
        "a: $\"{a}\"\n"
        "b: $\"{nowhere}\"\n"
        "c: $\"port {port}\"\n"
        "d: $\"lone } brace\"\n"
        "e: $\"{ root }\"\n"
        "f: $\"{open\"\n"
        "g: $\"{}\"\n"
        "h: $\"{-}\"\n"
        "$\"k\": 1\n"
        "later: \"L\"\n"
        "i: $\"{caps}\"\n"
        "caps { x: 1 }\n"
        "j: $\"{caps}\"\n");
}

static void
run_derived(void)
{
    run("computed from keys above",
        "vga_base:  0x4000_1000\n"
        "adr_hsync: !{ {vga_base} + 0x10 }\n"
        "adr_vsync: !{ {vga_base} + 0x14 }\n"
        "stride:    !{ {vga_base} + 4 * (2 + 1) }\n"
        "seconds:   !{ 5 * 60 * 60 }\n"
        "negative:  !{ -(1 + 2) * - 0rIII }\n"
        "pattern:   !{ 0xFFFF_FFFF_FFFF_FFFF + 2 }\n"
        "list:      [!{ 1 + 1 }, !{ {adr_vsync} - {adr_hsync} }]\n");
    run("over several lines: a line end is a blank",
        "base: 0x4000_0000\n"
        "adr:  !{\n"
        "          {base}\n"
        "        + 4 * ( 2\n"
        "              + 1 ) }\n"
        "next: !{ {\"adr\"} + 1 }, last: 1\n");
    run("the ends of 64-bit signed: reached, and left",
        "max:  9223372036854775807\n"
        "a: !{ {max} }\n"
        "b: !{ {max} + 1 }\n"
        "c: !{ - {max} - 1 }\n"
        "d: !{ - {max} - 2 }\n"
        "e: !{ {max} * 2 }\n"
        "f: !{ - 0x8000_0000_0000_0000 }\n");
    run("faults: each at its place",
        "text: \"x\"\n"
        "flag: true\n"
        "a: !{ 10 / 2 }\n"
        "b: !{ 1.5 + 1 }\n"
        "c: !{ {text} + 1 }\n"
        "d: !{ {flag} + 1 }\n"
        "e: !{ {nowhere} }\n"
        "f: !{}\n"
        "g: !{ 1 + }\n"
        "h: !{ (1 + 2 }\n"
        "i: !{ 1 2 }\n"
        "j: !{ 0x }\n"
        "k: !\"1 + 1\"\n"
        "l: !{ 1 + 1\n"
        "l: 1\n");
}


static void
run_ownkeys(void)
{
    run("named below; no entry of the object",
        "given {\n"
        "    root: \"/opt/rig\"\n"
        "    base: 0x4000_0000\n"
        "    log:  $\"{root}/log\"\n"
        "}\n"
        "title: $\"{root} probe\"\n"
        "hsync: !{ {base} + 0x10 }\n"
        "caps { deep: $\"{log}/deep\" }\n");
    run("an entry of the object stands before its given key",
        "given { x: \"given\" }\n"
        "x: \"entry\"\n"
        "y: $\"{x}\"\n");
    run("seen from inside the object only; stated above only",
        "a: $\"{later}\"\n"
        "given { later: \"now\" }\n"
        "inner { given { own: \"mine\" } }\n"
        "b: $\"{own}\"\n");
    run("no braces: a fault; a second block describes further keys",
        "given: 5\n"
        "given { a: \"1\" }\n"
        "given { b: \"2\" }\n"
        "c: $\"{a}\"\n"
        "d: $\"{b}\"\n");
}


static const char RELATION_TEXT[] =
    "variants [ @OS [ WINDOWS, LINUX, BSD, MACOS ] ]\n"
    "base:  [\"-Wall\"]\n"
    "extra: [\"-g\", \"-O0\"]\n"
    "all:   ~[ {base}, \"-O2\", {extra} ]\n"
    "none:  ~[]\n"
    "tool {\n"
    "    flags: ~[ {base}, \"-c\" ]\n"
    "    exe:   \"hwut\"\n"
    "    @OS.WINDOWS { flags: ~[ {flags}, \"/utf-8\" ], exe: $\"{exe}.exe\" }\n"
    "    license: \"free\"\n"
    "    shell:   \"sh\"\n"
    "    retries: 1\n"
    "    port:    !{ {retries} * 2 }\n"
    "    @OS.BSD   { shell: \"csh\", retries: 3, port: !{ {port} + 1 } }\n"
    "    @OS.LINUX : @OS.BSD { }\n"
    "    @OS.MACOS : @OS.LINUX { license: \"commercial\" }\n"
    "}\n"
    "env { PATH: \"/bin\" }\n"
    "@OS.WINDOWS { env { PATH: $\"{PATH};C:/rig\" } }\n";

static const char RELATION_FAULT_TEXT[] =
    "variants [ @OS [ WINDOWS, LINUX, BSD, MACOS, SOLARIS ], @CPU [ ARM ] ]\n"
    "n: 3\n"
    "a: ~[ {n} ]\n"
    "b: ~[ {nowhere} ]\n"
    "c: ~[ \"x\" \"y\" ]\n"
    "d: ~[ {d} ]\n"
    "t { k: 1\n"
    "    @OS.LINUX : @OS.BSD { k: 2 }\n"
    "    @OS.BSD { k: 3 }\n"
    "    @OS.WINDOWS : @CPU.ARM { k: 4 }\n"
    "    @OS.MACOS : { k: 5 }\n"
    "    @OS.SOLARIS { k: $\"{k}\", j: $\"{j}\" }\n"
    "    j: \"late\" }\n";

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
run_for(const char* label, const char* text, const char* const* name)
/* RETURN: nothing; as 'run', 'text' read for the variants 'name'.          */
{
    HwuconFaultList fault;
    char           title[256], buffer[256];
    HwuconNode*    document;
    snprintf(title, sizeof(title), "%s%s", label, joined(name, names_n(name), "no variant", buffer));
    banner(title);
    document = parse_for(text, "f.hocon", &fault, name, NULL, 0, NULL);
    show(document, 0);
    show_faults(&fault);
    HwuconNode_free(document);
}

static void
run_relations(void)
{
    static Names set[] = { { NULL }, { "OS.WINDOWS", NULL }, { "OS.BSD", NULL }, { "OS.LINUX", NULL }, { "OS.MACOS", NULL } };
    size_t i;
    for(i = 0; i < 5; ++i) run_for("read for ", RELATION_TEXT, set[i]);
}

static void
run_relation_faults(void)
{
    static Names set[] = { { NULL }, { "OS.LINUX", NULL }, { "OS.WINDOWS", NULL }, { "OS.SOLARIS", NULL } };
    size_t i;
    for(i = 0; i < 4; ++i) run_for("faults, read for ", RELATION_FAULT_TEXT, set[i]);
}

int
main(int argc, char** argv)
{
    static const HwutRunner_Choice choice_list[] = {
        { "template", run_template }, { "derived", run_derived }, { "own-keys", run_ownkeys },
        { "relations", run_relations }, { "relation-faults", run_relation_faults },
        { NULL, NULL }
    };
    HwutRunner runner;
    HwutRunner_init(&runner, argc, argv, "HWUCON parser: relations;", choice_list);
    return HwutRunner_run(&runner);
}
