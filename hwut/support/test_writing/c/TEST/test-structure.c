/* @hwut {
 *     title:      "HWUCON parser: structure"
 *     build      { framework: "make", target: "%.exe" }
 *     choices {
 *         comments  { requirements: ["test_writing_support.c.hwucon_structure"] }
 *         named     { requirements: ["test_writing_support.c.hwucon_structure"] }
 *         binding   { requirements: ["test_writing_support.c.hwucon_structure"] }
 *         blanks    { requirements: ["test_writing_support.c.hwucon_structure"] }
 *         paths     { requirements: ["test_writing_support.c.hwucon_structure"] }
 *         oneline   { requirements: ["test_writing_support.c.hwucon_structure"] }
 *         structure { requirements: ["test_writing_support.c.hwucon_structure"] }
 *     }
 *     interactive: true
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: The C port of 'python/TEST/test-structure.py', choice for choice,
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

static char*
deep(const char* head, const char* open, const char* middle, const char* close, const char* tail)
/* RETURN: char*, 'head', 1000 times 'open', 'middle', 1000 times 'close', 'tail' as one text; the caller frees it. */
{
    size_t size = strlen(head) + 1000 * strlen(open) + strlen(middle) + 1000 * strlen(close) + strlen(tail) + 1;
    char*  text = (char*)malloc(size);
    int    i;
    strcpy(text, head);
    for(i = 0; i < 1000; ++i) strcat(text + (size_t)i * strlen(open), open);
    strcat(text, middle);
    for(i = 0; i < 1000; ++i) strcat(text, close);
    strcat(text, tail);
    return text;
}

static void
run_structure(void)
{
    run("nesting and key-brace",
        "outer {\n"
        "    inner: { deep: 1 }\n"
        "    braced { x: 2 }\n"
        "}\n");
    run("lists",
        "commas:   [one, two, three]\n"
        "newlines: [\n"
        "    1\n"
        "    2\n"
        "]\n"
        "objects:  [ { a: 1 }, { a: 2 } ]\n"
        "empty:    []\n");
    /* NESTING AS DEEP AS MEMORY ALLOWS: the two texts are made by a loop, as the reference makes them (spec/67 S-5). One level a line. */
    {
        char* part[6];
        char* text;
        size_t size = 1; int i;
        part[0] = deep("given {\n", "o {\n", "", "}\n", "}\n");
        part[1] = deep("given {\nl: ", "[\n", "", "]\n", "}\n");
        part[2] = deep("given {\nm: [\n", "{ m: [\n", "1\n", "] }\n", "]\n}\n");
        part[3] = deep("e: !{ ", "(", "1", ")", " }\n");
        part[4] = deep("f: !{ ", "-", "1", "", " }\n");
        part[5] = deep("given {\n", "o {\n", "x: yes\n", "}\n", "}\nafter: 1\n");
        for(i = 0; i < 5; ++i) size += strlen(part[i]);
        text = (char*)malloc(size); text[0] = 0;
        for(i = 0; i < 5; ++i) strcat(text, part[i]);
        run("1000 nested objects and lists, 1000 brackets", text);
        run("a fault 1000 levels deep: one fault, the rest read", part[5]);
        free(text);
        for(i = 0; i < 6; ++i) free(part[i]);
    }
    run("a byte order mark before the text",
        "﻿bom: 1\n");
}

static void
run_oneline(void)
{
    run("two entries, one line, no comma",
        "caps { timeout_sec: 30, network: false }\n");
    run("a quoted value with blanks, beside a following key",
        "a { build: \"make %.exe\", timeout_sec: 5 }\n");
    run("three entries, one line",
        "x { a: 1, b: \"two\", c: { d: 3 } }\n");
}

static void
run_comments(void)
{
    run("comments",
        "# whole line\n"
        "a: 1   # trailing\n"
        "// slashes too\n"
        "b: 2   // trailing slashes\n"
        "c: bare value # comment cut\n");
}

static void
run_paths(void)
{
    run("a dot parts a path; a key in quotes is one key",
        "caps.timeout_sec: 30\n"
        "caps.log: \"/var\"\n"
        "\"delivery.json\": 1\n"
        "a.b.c: true\n");
    run("further members: by a path, by a second brace, mixed",
        "caps { deep.x: 1 }\n"
        "caps.deep.y: 2\n"
        "caps { log: \"/var\" }\n"
        "caps { deep { z: 3 } }\n");
    run("a member stands once",
        "a: 12\n"
        "a: 13\n"
        "b.x: 1\n"
        "b.x: 2\n"
        "b { x: 3 }\n"
        "b: 4\n");
    run("what stands above is seen from a later brace of the object",
        "a { q: \"Q\" }\n"
        "a { y: $\"{q}\" }\n"
        "b.r: \"R\"\n"
        "b.s: $\"{r}\"\n");
    run("given: a second block and a path describe further keys",
        "given { r: \"R\" }\n"
        "given { s: \"S\" }\n"
        "given.t: \"T\"\n"
        "u: $\"{r}{s}{t}\"\n");
    run("faults: no object there, a name missing, three quotes, empty",
        "a: 12\n"
        "a.z: 1\n"
        "c..d: 1\n"
        ".e: 1\n"
        "f.: 1\n"
        "\"\"\"k\"\"\": 1\n"
        "\"\": 2\n"
        "ok: 3\n");
}

static void
run_blanks(void)
/* RETURN: nothing; the choice 'blanks' of the Python test.  */
{
    run("a no-break space, in a key and in a value",
        "k\302\240: 1\n"
        "k\302\2402: 2\n"
        "\302\240k3: 3\n"
        "caps\302\240{\n"
        "    log: 1\n"
        "}\n"
        "v1:\302\2401\n"
        "v2: 2\302\240\n"
        "v3: tr\302\240ue\n"
        "v4: [1,\302\2402 ]\n"
        "ok: 3\n");
    run("the first and the last character of every range of the list",
        "k1\001: 1\n"
        "k2\010: 1\n"
        "k3\013: 1\n"
        "k4\014: 1\n"
        "k5\016: 1\n"
        "k6\034: 1\n"
        "k7\037: 1\n"
        "k8\177: 1\n"
        "k9\302\237: 1\n"
        "k10\302\255: 1\n"
        "k11\330\234: 1\n"
        "k12\341\232\200: 1\n"
        "k13\342\200\200: 1\n"
        "k14\342\200\213: 1\n"
        "k15\342\200\216: 1\n"
        "k16\342\200\217: 1\n"
        "k17\342\200\250: 1\n"
        "k18\342\200\257: 1\n"
        "k19\342\201\237: 1\n"
        "k20\342\201\240: 1\n"
        "k21\342\201\246: 1\n"
        "k22\342\201\251: 1\n"
        "k23\343\200\200: 1\n"
        "k24\357\273\277: 1\n"
        "ok: 3\n");
    run("their neighbours: a blank, and letters of a key",
        "k1\011: 1\n"
        "k2\302\241: 1\n"
        "k3\302\254: 1\n"
        "k4\302\256: 1\n"
        "k5\342\200\214: 1\n"
        "k6\342\200\215: 1\n"
        "k7\342\200\220: 1\n"
        "k8\342\200\247: 1\n"
        "k9\342\200\260: 1\n"
        "k10\342\201\236: 1\n"
        "k11\343\200\201: 1\n");
    run("no line end but LF, CR LF and CR",
        "a: 1\013\n"
        "b: 1\014\n"
        "c: 1\302\205\n"
        "d: 1\342\200\250\n"
        "e: 1\342\200\251\n"
        "f: 1\n"
        "g: x\n");
    run("quotes and comments keep it",
        "# a\302\240comment\n"
        "\"k\302\240\": 1    #\302\240and one behind a value\n"
        "given { \"n\302\240\": \"v\", s: \"in\302\240side\" }\n"
        "t: $\"{\"n\302\240\"}\"    //\302\240and another\n");
    run("a name in braces is written as a key is",
        "given { n: 1, s: \"x\", l: [1] }\n"
        "a: !{ {n\302\240} + 1 }\n"
        "b: !{ 1 +\302\2401 }\n"
        "c: $\"y{\302\240s}\"\n"
        "d: ~[ {l\302\240} ]\n"
        "ok: 3\n");
    run("variants",
        "variants\302\240[ @OS [ LINUX,\302\240BSD ] ]\n"
        "a: 1\n"
        "@\302\240OS.LINUX { a: 2 }\n"
        "@OS.BSD\302\240: @OS.LINUX { a: 3 }\n");
    run("a column counts characters, not bytes",
        "\"\303\274 \342\202\254 \360\237\230\200\": 1, z: 1\n"
        "b { \"\303\274 \342\202\254 \360\237\230\200\": 1 } c\n"
        "d: $\"\303\274 \342\202\254 \360\237\230\200 {nowhere}\"\n"
        "e: !{ {\"\303\274 \342\202\254 \360\237\230\200\"} }\n"
        "f: [{ \"\303\274 \342\202\254 \360\237\230\200\": 1 }, \"\303\274 \342\202\254 \360\237\230\200\", x]\n"
        "k\303\274 \342\202\254 \360\237\230\200\302\240: 1\n");
}

static void
run_binding(void)
{
    run("':' binds, a brace binds; '=' and '+=' are refused",
        "a: 1\n"
        "b = 2\n"
        "c { x: 1 }\n"
        "d: { y: 2 }\n"
        "f += 1\n");
    run("',' and the line's end separate, a blank never does",
        "a: 1, b: 2\n"
        "c: 3  d: 4\n"
        "e { x: 1 } f: 2\n"
        "l: [1, 2\n"
        "    3]\n"
        "m: [1 2]\n"
        "n: true # comment\n"
        "o: 1 // comment\n");
    run("the retired words, a binder without value",
        "a: yes\n"
        "b: no\n"
        "c: nil\n"
        "d: none\n"
        "e: nihil\n"
        "f: null\n"
        "g: [null, true, false]\n"
        "h:\n"
        "i: # comment\n"
        "j { k: }\n");
    run("a bare key: blanks inside belong to it; '+' wants quotes",
        "a b c: \"abc\"\n"
        "objective-c: 1\n"
        "c++: 2\n"
        "\"c++\": 3\n"
        "k: $\"{a b c}!\"\n");
}

static void
run_named(void)
{
    run("in quotes: template, text of several lines, expression",
        "\"shop.sh report\": \"red\"\n"
        "\"base addr\": 0x20\n"
        "base: 0x10\n"
        "a: $\"{\"shop.sh report\"} failed\"\n"
        "b: !{ {\"base addr\"} + {base} }\n"
        "c: $\"\"\"\n"
        "    {\"shop.sh report\"} twice\n"
        "    \"\"\"\n");
    run("a key is its text however written; an escape in the name",
        "root: \"/opt\"\n"
        "\"say \\\"hi\\\"\": \"hello\"\n"
        "a: $\"{\"root\"}/x\"\n"
        "b: $\"{\"say \\\"hi\\\"\"} there\"\n");
    run("by path",
        "caps.log: \"/var\"\n"
        "caps.deep.n: 3\n"
        "\"caps.log\": \"one key\"\n"
        "a: $\"{caps.log}/x\"\n"
        "b: !{ {caps.deep.n} * 2 }\n"
        "c: $\"{\"caps.log\"}\"\n");
    run("faults",
        "k: \"v\"\n"
        "n: 3\n"
        "a: $\"{\"nope\"}\"\n"
        "b: $\"{\"n\"}\"\n"
        "c: $\"{\"k\" }\"\n"
        "d: $\"{\"\"}\"\n"
        "e: $\"{\"a\\qb\"}\"\n"
        "f: $\"{k.x}\"\n"
        "g: $\"{k..x}\"\n"
        "h: !{ {\"k\"} + 1 }\n"
        "i: $\"{\"k}\"\n"
        "j: !{ {\"k} + 1 }\n");
}

int
main(int argc, char** argv)
{
    static const HwutRunner_Choice choice_list[] = {
        { "structure", run_structure }, { "oneline", run_oneline }, { "comments", run_comments },
        { "paths", run_paths },
        { "binding", run_binding }, { "blanks", run_blanks },
        { "named", run_named },
        { NULL, NULL }
    };
    HwutRunner runner;
    HwutRunner_init(&runner, argc, argv, "HWUCON parser: structure;", choice_list);
    return HwutRunner_run(&runner);
}
