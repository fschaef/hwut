/* @hwut {
 *     title:      "HWUCON parser: faults"
 *     build      { framework: "make", target: "%.exe" }
 *     choices {
 *         faults    { requirements: ["test_writing_support.c.hwucon_faults"] }
 *         fuzz      { requirements: ["test_writing_support.c.hwucon_faults"] }
 *         refused   { requirements: ["test_writing_support.c.hwucon_faults"] }
 *         room      { requirements: ["test_writing_support.c.hwucon_faults"] }
 *         unclosed  { requirements: ["test_writing_support.c.hwucon_faults"] }
 *     }
 *     interactive: true
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: The C port of 'python/TEST/test-faults.py', choice for choice,
 *          held against its GOOD files by '.link'. A value prints as Python's
 *          '%r (type)' prints it; the fuzz draws the same edits from the same
 *          seed ('deterministic_random') and bounds every parse by a timer.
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
run_refused(void)
{
    run("refused, each by name",
        "include \"other.conf\"\n"
        "\"include\": \"a.conf\"\n"
        "a: ${outside.value}\n"
        "b += appended\n"
        "d: survives\n");
}

static void
run_faults(void)
{
    run("faults accumulate",
        "a: 1\n"
        "a: 2\n"
        "b: \"unterminated\n"
        "}\n"
        "c {\n"
        "    d: 3\n");
    run("a fault inside an object on one line: one fault each",
        "a { c++: 1 }\n"
        "b { c = 1 }\n"
        "d { e: 1 f: 2 }\n"
        "g { h: ${x} }\n"
        "i { j { k: 1 x } }\n"
        "l: [1, ${y}, 2]\n"
        "m: 1 }\n"
        "n: 2\n");
    run("one mistake, one fault: an unquoted string is one",
        "a: xx 1\n"
        "b: [1 zz, 2]\n"
        "c: [k: 1]\n"
        "d: =1\n"
        "e:1\n"
        "f: [1, 2]\n"
        "g: yes please\n"
        "h: 99999999999999999999 x\n"
        "i: [xx yy, 2]\n"
        "j: 3\n");
}

static void
run_unclosed(void)
{
    run("a list closed by the object's brace",
        "\"@hwut\" { title: \"B\", choices: [ }\n"
        "after: 1\n");
    run("a stray character in a list",
        "a: [1, ; 2]\n");
}

/* ------------------------------------------------------------------- fuzz */
static const char* FUZZ_SEED[] = {
    "\"@hwut\" {\n"
    "    title:    \"T\"\n"
    "    choices:  [\"a\", \"b\"]\n"
    "    tolerance { eq_pattern: [\"x.*\"] }\n"
    "    n:        -1.5e3\n"
    "    f:        true\n"
    "}\n",
    "hwut {\n"
    "    target     { clean: \"./c.sh\" }\n"
    "    dependency { \"a.py\": [\"b.py one\"] }\n"
    "    ignore:     [\"x\"]   // comment\n"
    "    # comment\n"
    "}\n"
};
/* WHAT A TYPO IS MADE OF: the characters HWUCON gives meaning to, a few that
 * it refuses by name, and some ordinary ones.                             */
static const char* FUZZ_ALPHABET[] = {
    "{", "}", "[", "]", "\"", ",", "=", ":", "#", "/", "\\", "$", " ", "\n", "\t", "-", "+", ".", "e", "E",
    "0", "a", "\"\"\"", "${", "//", "+="
};
#define FUZZ_ALPHABET_N (sizeof(FUZZ_ALPHABET) / sizeof(FUZZ_ALPHABET[0]))
#define FUZZ_INPUT_N    3000
#define FUZZ_BOUND_US   60000000L   /* no parse comes near it: it only ends one that never would */

static char*
mutated(DeterministicStream* stream, const char* original)
/* RETURN: a new text, 'original' edited by one to four random insertions,
 *         deletions and duplications of a short stretch.                  */
{
    char*   text = strdup(original);
    int64_t edit, edit_n = DeterministicStream_next_int(stream, 1, 4);
    for(edit = 0; edit < edit_n; ++edit) {
        size_t n = strlen(text);
        size_t i = (size_t)DeterministicStream_next_int(stream, 0, (int64_t)n);
        char*  piece;  size_t piece_n;
        char*  next;
        switch( DeterministicStream_next_int(stream, 0, 2) ) {
        case 0:
            piece = (char*)FUZZ_ALPHABET[DeterministicStream_select(stream, FUZZ_ALPHABET_N)];
            piece_n = strlen(piece);
            break;
        case 1:
            if( i < n ) memmove(text + i, text + i + 1, n - i);
            continue;
        default: {
            size_t j = (size_t)DeterministicStream_next_int(stream, 0, (int64_t)n);
            piece   = text + j;
            piece_n = n - j < 5 ? n - j : 5;
        }
        }
        next = malloc(n + piece_n + 1);
        memcpy(next, text, i);
        memcpy(next + i, piece, piece_n);
        memcpy(next + i + piece_n, text + i, n - i + 1);
        free(text);
        text = next;
    }
    return text;
}

static sigjmp_buf hang_jump;
static void alarmed(int signal_id) { (void)signal_id; siglongjmp(hang_jump, 1); }

static void
set_timer(long microseconds)
{
    struct itimerval t;
    memset(&t, 0, sizeof(t));
    t.it_value.tv_sec  = microseconds / 1000000;
    t.it_value.tv_usec = microseconds % 1000000;
    setitimer(ITIMER_REAL, &t, NULL);
}

static void
run_fuzz(void)
{
    DeterministicStream stream;
    /* static: what the jump out of a hung parse must still see */
    static int          clean, with_faults, hang, exception;
    static char*        first_hang;
    static char*        text;
    int                 k;
    char                label[64];
    signal(SIGALRM, alarmed);
    DeterministicStream_init(&stream, 4711);
    for(k = 0; k < FUZZ_INPUT_N; ++k) {
        text = mutated(&stream, FUZZ_SEED[DeterministicStream_select(&stream, 2)]);
        HwuconFaultList* volatile fault = malloc(sizeof(HwuconFaultList));
        HwuconFaultList_init(fault);
        if( ! sigsetjmp(hang_jump, 1) ) {
            HwuconNode* document;
            set_timer(FUZZ_BOUND_US);
            document = Hwucon_parse(text, strlen(text), "f.hocon", fault, NULL);
            set_timer(0);
            if( fault->n ) ++with_faults; else ++clean;
            HwuconNode_free(document);
        } else {                                  /* the tree of a hung parse is lost */
            ++hang;
            if( ! first_hang ) first_hang = strdup(text);
        }
        HwuconFaultList_free(fault); free(fault); free(text);
    }
    snprintf(label, sizeof(label), "%d mutated headers", FUZZ_INPUT_N);
    banner(label);
    printf("    %-12s %d\n", "clean", clean);
    printf("    %-12s %d\n", "with faults", with_faults);
    printf("    %-12s %d\n", "hang", hang);
    printf("    %-12s %d\n", "exception", exception);       /* C raises nothing: always 0 */
    if( first_hang ) { printf("FIRST HANG:\n%s\n", first_hang); free(first_hang); }
}

static void
run_room(void)
/* RETURN: nothing; the room for faults is the caller's to give: with none
 *         given every fault is collected; with N the reading stops at the
 *         N-th, and there is no document.                                 */
{
    static const char   text[] = "a: 1\n" "b = 2\n" "c: yes\n" "d: [1, ${x}]\n" "e: 5\n";
    static const size_t room[] = { 0, 1, 2, 3, 9 };
    size_t i, k;
    for(i = 0; i < 5; ++i) {
        HwuconReading   reading;
        HwuconFaultList fault;
        HwuconNode*     document;
        char            label[64], buffer[2048];
        if( room[i] ) snprintf(label, sizeof(label), "room for %d", (int)room[i]);
        else          snprintf(label, sizeof(label), "room for every fault");
        banner(label);
        memset(&reading, 0, sizeof(reading));
        reading.fault_max = room[i];
        HwuconFaultList_init(&fault);
        document = Hwucon_parse(text, strlen(text), "f.hocon", &fault, &reading);
        for(k = 0; k < fault.n; ++k) printf("FAULT %s\n", HwuconFault_to_string(&fault.fault[k], buffer, sizeof(buffer)));
        printf("entries: %d\n", (int)document->entry_n);
        HwuconNode_free(document); HwuconFaultList_free(&fault);
    }
}

int
main(int argc, char** argv)
{
    static const HwutRunner_Choice choice_list[] = {
        { "refused", run_refused }, { "unclosed", run_unclosed },
        { "fuzz", run_fuzz }, { "faults", run_faults }, { "room", run_room },
        { NULL, NULL }
    };
    HwutRunner runner;
    HwutRunner_init(&runner, argc, argv, "HWUCON parser: faults;", choice_list);
    return HwutRunner_run(&runner);
}
