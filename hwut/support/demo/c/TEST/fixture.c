/* SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * THE SHOP'S FIXTURE -- no test, a helper the directory's 'hwut.conf' calls.
 *
 *     fixture.exe open            a fresh 'TMP/stock.txt', stocked as below,
 *                                 an empty 'TMP/journal.txt' and an empty
 *                                 'TMP/frame.log' ('on_entry', and
 *                                 'hwut.execute fixture open')
 *     fixture.exe close           the three removed ('on_exit')
 *     fixture.exe check <when> <app> [<choice>]
 *                                 'when' is 'before' or 'after': whether the
 *                                 stock adds up around the test run '<app>
 *                                 <choice>', appended to 'TMP/frame.log'
 *                                 ('on_before_test', 'on_after_test')
 *
 * 'hwut.conf' passes '<app>' and '<choice>' as '$HWUT_TEST $HWUT_CHOICE',
 * which hwut sets for the run the check stands around; a test without
 * choices has none. 'check' concerns the shop's tests alone. The stock ADDS
 * UP where every item's quantity is its opening quantity plus every movement
 * of the journal. 'check' needs no lock: hwut runs it inside the test run it
 * stands around, and 'collision' keeps the shop's two writers apart.
 *
 * Built by 'on_entry' ('make fixture.exe'), before it opens the shop.
 * _____________________________________________________________________________
 */
#define _POSIX_C_SOURCE 200809L
#include <libgen.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#ifdef _WIN32
#   define WIN32_LEAN_AND_MEAN
#   include <windows.h>                      /* GetModuleFileNameA */
#endif

static char TMP[PATH_MAX + 8], STOCK_PATH[PATH_MAX + 32], JOURNAL_PATH[PATH_MAX + 32], LOG_PATH[PATH_MAX + 32];

enum { OPENING_N = 3 };
static const struct { const char* item; int qty; } OPENING_DB[OPENING_N] = {
    { "apple", 10 }, { "pear", 5 }, { "plum", 5 }
};
static const char* const SHOP_TEST_SET[] = { "delivery.json", "shop.c", NULL };

static void
paths_init(void)
/* RETURN: nothing; TMP is 'TMP/' beside this executable (the test
 *         directory's), STOCK_PATH, JOURNAL_PATH, LOG_PATH the shop's files
 *         in it.                                                           */
{
    char    path[PATH_MAX];
#ifdef _WIN32
    long    n = (long)GetModuleFileNameA(NULL, path, sizeof(path) - 1);
    if( n <= 0 ) n = (long)strlen(strcpy(path, "./x"));
#else
    ssize_t n = readlink("/proc/self/exe", path, sizeof(path) - 1);
    if( n < 0 ) n = (ssize_t)strlen(strcpy(path, "./x"));
#endif
    path[n] = '\0';
    snprintf(TMP,      sizeof(TMP),      "%s/TMP",       dirname(path));
    snprintf(STOCK_PATH,   sizeof(STOCK_PATH),   "%s/stock.txt",   TMP);
    snprintf(JOURNAL_PATH, sizeof(JOURNAL_PATH), "%s/journal.txt", TMP);
    snprintf(LOG_PATH,     sizeof(LOG_PATH),     "%s/frame.log",   TMP);
}

static int
open_shop(void)
/* RETURN: int, 0 -- the opening stock, an empty journal and an empty log
 *                   are written;
 *         1, one of them cannot be (said on stderr).                       */
{
    const char* const path[3] = { STOCK_PATH, JOURNAL_PATH, LOG_PATH };
    FILE*             fh;
    int               i, k;
#ifdef _WIN32
    mkdir(TMP);                              /* no mode on Windows */
#else
    mkdir(TMP, 0777);
#endif
    for(i = 0; i < 3; ++i) {
        if( ! (fh = fopen(path[i], "w")) ) { perror(path[i]); return 1; }
        for(k = 0; i == 0 && k < OPENING_N; ++k) fprintf(fh, "%s %d\n", OPENING_DB[k].item, OPENING_DB[k].qty);
        fclose(fh);
    }
    return 0;
}

static int
close_shop(void)
/* RETURN: int, 0 -- stock, journal and log removed (where they stood). */
{
    remove(STOCK_PATH); remove(JOURNAL_PATH); remove(LOG_PATH);
    return 0;
}

static int
adds_up(void)
/* RETURN: 1, if every item's stock is its opening quantity plus its
 *            journal's movements;
 *         0, else -- also where stock or journal cannot be read.           */
{
    int   expected[OPENING_N], got[OPENING_N], qty, k;
    char  item[32];
    FILE *stock = fopen(STOCK_PATH, "r"), *journal = fopen(JOURNAL_PATH, "r");
    if( ! stock || ! journal ) return 0;
    for(k = 0; k < OPENING_N; ++k) { expected[k] = OPENING_DB[k].qty; got[k] = INT_MIN; }
    while( fscanf(journal, "%31s %d %*s", item, &qty) == 2 )
        for(k = 0; k < OPENING_N; ++k) if( strcmp(OPENING_DB[k].item, item) == 0 ) expected[k] += qty;
    while( fscanf(stock, "%31s %d", item, &qty) == 2 )
        for(k = 0; k < OPENING_N; ++k) if( strcmp(OPENING_DB[k].item, item) == 0 ) got[k] = qty;
    fclose(journal); fclose(stock);
    return memcmp(expected, got, sizeof(got)) == 0;
}

static int
check(const char* when, const char* test, const char* choice)
/* RETURN: int, 0 -- one line appended to the log for a shop test run;
 *         nothing done for any other test.                                 */
{
    char  run[256];
    int   i;
    FILE* fh;
    for(i = 0; SHOP_TEST_SET[i] && strcmp(SHOP_TEST_SET[i], test) != 0; ++i);
    if( ! SHOP_TEST_SET[i] ) return 0;
    snprintf(run, sizeof(run), "%s%s%s", test, choice && *choice ? " " : "", choice && *choice ? choice : "");
    if( ! (fh = fopen(LOG_PATH, "a")) ) return 0;
    fprintf(fh, "%-6s %-15s %s\n", when, run, adds_up() ? "stock adds up" : "STOCK BROKEN");
    fclose(fh);
    return 0;
}

int
main(int argc, char** argv)
/* RETURN: int, 0 -- the command done; 1, the shop could not be opened;
 *         2, the command line cannot be read (the usage on stderr).        */
{
    const char* command = argc > 1 ? argv[1] : "";
    paths_init();
    if( strcmp(command, "open")  == 0 ) return open_shop();
    if( strcmp(command, "close") == 0 ) return close_shop();
    if( strcmp(command, "check") == 0 && argc >= 4 ) return check(argv[2], argv[3], argc > 4 ? argv[4] : "");
    fprintf(stderr, "usage: fixture.exe open | close | check before|after <app> <choice>\n");
    return 2;
}
