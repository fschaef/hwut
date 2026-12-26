/* @hwut {
 *     title:      "HWUCON parser: values"
 *     build      { framework: "make", target: "%.exe" }
 *     choices {
 *         escapes   { requirements: ["test_writing_support.c.hwucon_values"] }
 *         operators { requirements: ["test_writing_support.c.hwucon_values"] }
 *         range     { requirements: ["test_writing_support.c.hwucon_values"] }
 *         numbers   { requirements: ["test_writing_support.c.hwucon_values"] }
 *         quoting   { requirements: ["test_writing_support.c.hwucon_values"] }
 *         scalars   { requirements: ["test_writing_support.c.hwucon_values"] }
 *         triple    { requirements: ["test_writing_support.c.hwucon_values"] }
 *     }
 *     interactive: true
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: The C port of 'python/TEST/test-values.py', choice for choice,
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
run_scalars(void)
{
    run("scalars",
        "a: bare\n"
        "b: \"quoted \\\"x\\\" and \\n\"\n"
        "c: 42\n"
        "d: -3.14\n"
        "e: 1e-6\n"
        "f: true\n"
        "g: no\n"
        "h: make %.exe\n"
        "i: \"colon-bound\"\n"
        "j: null\n"
        "k: nihil\nm: True\nn: NULL\n"
        "l: \n");
}

static void
run_numbers(void)
{
    run("decimal, with sign and exponent",
        "a: 42\n"
        "b: -0.12\n"
        "c: +7e212\n"
        "d: 6.02e23\n"
        "e: .5\n");
    run("the visual helper enters no value",
        "a: 1_000\n"
        "b: 7_000.5_5\n");
    run("hexadecimal, binary, octal",
        "a: 0xDEAD_BEEF\n"
        "b: 0b0111_11_01\n"
        "c: 0o3124\n"
        "d: 0XFF\n"
        "e: -0b1010\n");
    run("roman",
        "a: 0rIV\n"
        "b: 0rMCMLXXXIV\n"
        "c: -0rX\nd: 0rMMMCMXCIX\n");
    run("a sign standing apart from its digits",
        "a: - 0.12\n"
        "b: + 7\n"
        "c: - 0xFF\n"
        "d: - -1.5e3\n");
    run("what spells no number is a string, and carries quotes",
        "a: 1.2.3\n"
        "b: 0x\n"
        "c: 0b012\n"
        "d: 1__0\n"
        "e: 0rIIII\n"
        "f: 0rVX\ng: 0rMMMM\n");
    run("no arithmetic: this language computes nothing",
        "a: 5 - 1\n");
}

static void
run_quoting(void)
{
    run("quoted: blanks, comment markers and binders are content",
        "a: \"make %.exe\"\n"
        "b: \"not # a comment\"\n"
        "c: \"x = y\"\n"
        "d: \"yes\"\n");
    run("unquoted: refused, and shown in the quotes it wants",
        "a: make\n"
        "b: strip.pype\n"
        "c: [one, two]\n"
        "d: 1\n");
}

static void
run_triple(void)
{
    run("several lines: indentation and blank ends go",
        "doc: \"\"\"\n"
        "    First line.\n"
        "\n"
        "      indented more\n"
        "    last line\n"
        "    \"\"\"\n"
        "after: 1\n");
    run("on one line; beside another entry; in a list",
        "a: \"\"\"one line\"\"\", b: 2\n"
        "c: [\"\"\"x\"\"\", \"y\"]\n");
    run("as written: a quote, a backslash-n, a comment marker",
        "a: \"\"\"says \"no\" \\n # not a comment\"\"\"\n");
    run("never closed: a fault, at its beginning",
        "a: 1\n"
        "b: \"\"\"open\n"
        "c: 2\n");
}

static void
run_range(void)
{
    run("decimal: the ends of 64-bit signed, and one beyond each",
        "a: 9223372036854775807\n"
        "b: -9223372036854775808\n"
        "c: - 9223372036854775808\n"
        "d: 9223372036854775808\n"
        "e: -9223372036854775809\n");
    run("hexadecimal, binary, octal: a 64-bit pattern, two's complement",
        "a: 0xFFFF_FFFF_FFFF_FFFF\n"
        "b: 0x8000_0000_0000_0000\n"
        "c: 0x7FFF_FFFF_FFFF_FFFF\n"
        "d: - 0xFFFF_FFFF_FFFF_FFFF\n"
        "e: 0b1111111111111111111111111111111111111111111111111111111111111111\n"
        "f: 0o1777777777777777777777\n"
        "g: 0x1_0000_0000_0000_0000\n"
        "h: 0o2000000000000000000000\n"
        "i: -0x8000_0000_0000_0000\n");
    run("float: beyond a double is a fault, never inf",
        "a: 1.7976931348623157e308\n"
        "b: 1e999\n"
        "c: -1e999\n"
        "d: 1e-999\n");
    {
        Lines          l = lines("a: -1\n"
                              "b: 0x8000_0000_0000_0000\n"
                              "c: 42\n"
                              "d: 0\n"
                              "e: 9223372036854775807\n"
                              "f: 1.5\n"
                              "g: true\n"
                              "h: \"7\"\n", 0, 0);
        HwuconFaultList fault;
        HwuconNode*    document;
        char           repr[256];
        size_t         i;
        banner("the unsigned reading");
        HwuconFaultList_init(&fault);
        document = Hwucon_parse(l.line, l.n, "f.hocon", &fault);
        for(i = 0; i < document->entry_n; ++i) {
            const HwuconNode* node = document->entry[i].node;
            printf("    %s  %s -> ", document->entry[i].key, HwuconNode_value_repr(node, repr, sizeof(repr)));
            if( node->value_kind == HWUCON_INT ) printf("%llu\n", Hwucon_as_unsigned64(node->value.i));
            else                                printf("None\n");
        }
        HwuconNode_free(document); HwuconFaultList_free(&fault); Lines_free(&l);
    }
}

static void
run_escapes(void)
{
    run("the four escapes",
        "a: \"tab\\there\"\n"
        "b: \"line\\nbreak\"\n"
        "c: \"say \\\"so\\\"\"\n"
        "d: \"back\\\\slash\"\n"
        "e: \"C:\\\\temp\"\n");
    run("no escape: a fault at the backslash, the string refused",
        "a: \"C:\\data\"\n"
        "b: \"x\\qy\"\n"
        "c: \"\\u00e9\"\n"
        "d: \"two \\a and \\b\"\n"
        "e: \"survives\"\n");
    run("in a key",
        "\"a\\qb\": 1\n"
        "c: 2\n");
}

static void
run_operators(void)
{
    run("operator signs are no key",
        "a: 5 - 1\n"
        "b: 5 - = 1\n"
        "c: 2 * 3\n"
        "+: 1\n"
        "--: 1\n"
        "d: 4\n");
    run("a delimiter where a key stands",
        ": 1\n"
        "= 2\n"
        "e: 5\n");
    run("a key may hold such signs among others",
        "a-b: 1\n"
        "\"x+\": 2\n"
        "\"-\": 3\n");
}

int
main(int argc, char** argv)
{
    static const HwutRunner_Choice choice_list[] = {
        { "scalars", run_scalars }, { "numbers", run_numbers }, { "quoting", run_quoting },
        { "triple", run_triple },
        { "range", run_range }, { "escapes", run_escapes }, { "operators", run_operators },
        { NULL, NULL }
    };
    HwutRunner runner;
    HwutRunner_init(&runner, argc, argv, "HWUCON parser: values;", choice_list);
    return HwutRunner_run(&runner);
}
