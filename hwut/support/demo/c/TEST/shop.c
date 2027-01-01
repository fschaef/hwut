/* @hwut {
 *     title:     "Demo: a shop's stock -- what the directory's hwut.conf arranges"
 *     build     { framework: "make", target: "%.exe" }
 *     tolerance { stderr_ignored: true }
 *     choices {
 *         sell   { requirements: ["$p.region.unordered_table", "$p.compare.stderr_ignored", "$p.conf.collision"] }
 *         report { requirements: ["$p.conf.output_file", "$p.region.keyed_table_separator", "$p.conf.dependency",
 *                              "$p.conf.frame_scripts", "$p.conf.test_scripts", "$p.compare.stderr_ignored"]
 *                  output:   ["<stdout>", "stock.csv"] }
 *     }
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * SUBJECT  the stock of a small shop, kept in two text files in 'TMP/': a
 *          delivery comes in, three clerks sell at once, and the stock is
 *          reported.
 *              stock.txt     'item quantity', one line per item
 *              journal.txt   'item change source', one line per movement
 * REQUIREMENT  Every movement of the stock is journalled, so that the stock
 *              always ADDS UP: opening quantity plus the journal's movements.
 *
 * THE DIRECTORY ARRANGES WHAT NO SINGLE TEST CAN -- in 'hwut.conf' beside
 * this file, read it first. hwut, when it enters this directory:
 *
 *     on_entry        'make ... && ./fixture.exe open': the helpers built,
 *                     and a fresh stock and journal
 *     on_before_test  './fixture.exe check before $HWUT_TEST $HWUT_CHOICE',
 *     on_after_test   './fixture.exe check after ...': around every test
 *                     run, whether the stock adds up, into 'TMP/frame.log'
 *                     -- hwut sets the two variables for the run
 *     on_exit         './fixture.exe close'
 *     apps            'delivery.json' is a test, though it carries no
 *                     header: JSON has no comment to carry one. 'admit'
 *                     takes it out of the files hwut ignores by default
 *                     ('*.json'); 'execute' says how it is run --
 *                     './shop.exe deliver delivery.json'.
 *     collision       'delivery.json' and 'shop.c sell' both read the
 *                     stock, change it and write it back. Run at the same
 *                     time, one would overwrite what the other wrote. The
 *                     clerks' mutex holds within one process and does not
 *                     help here: NOTHING BUT 'collision' keeps the two
 *                     apart. hwut never runs them at once.
 *     dependency      'shop.c report' runs after both, whatever their
 *                     verdict: it reports what they left.
 *
 * STDERR  Every movement of the stock is logged on stderr, as a server would.
 * A word on stderr fails a run ('unexpected stderr') unless the header says
 * 'stderr_ignored: true': the words there are on purpose, and no error.
 *
 * CHOICES
 *
 * sell     three clerks sell at once, each in a thread of its own; a
 *          mutex lets one at a time at the stock. The sales are printed as '##! table
 *          unordered sep={;}': rows of 'item;qty', in any order -- and no
 *          column is a key, 'apple;1' stands four times.
 *
 * report   the stock, as '##! table key=0 sep={;}', and the same rows
 *          written to 'stock.csv': 'output' names the file, hwut reads it
 *          after the run and compares it with its own GOOD. Then the frame
 *          log of the shop's tests: what 'on_before_test' and 'on_after_test'
 *          found around the delivery and the sale ('##! potpourri': which
 *          ran first is free), and before this report.
 *
 * deliver  (no choice -- 'execute' of 'delivery.json' calls it) books a
 *          delivery note: every line on the stock and into the journal.
 *          The note is read by the small JSON reader below.
 * _____________________________________________________________________________
 */
#define _POSIX_C_SOURCE 200809L
#include <ctype.h>
#include <libgen.h>
#include <limits.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#ifdef _WIN32
#   define WIN32_LEAN_AND_MEAN
#   include <windows.h>                      /* GetModuleFileNameA */
#endif

static char HERE[PATH_MAX], STOCK_PATH[PATH_MAX + 20], JOURNAL_PATH[PATH_MAX + 20], LOG_PATH[PATH_MAX + 20];

/* What each clerk sells, one item per sale. */
static const struct { const char* name; const char* item[4]; } CLERK_DB[3] = {
    { "anna",  { "apple", "apple", "pear", NULL } },
    { "ben",   { "apple", "plum", NULL } },
    { "chloe", { "apple", NULL } },
};

static void
paths_init(void)
/* RETURN: nothing; HERE is the directory this executable stands in (the test
 *         directory); STOCK_PATH, JOURNAL_PATH, LOG_PATH the shop's files in its
 *         'TMP/'.                                                          */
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
    snprintf(HERE, sizeof(HERE), "%s", dirname(path));
    snprintf(STOCK_PATH,   sizeof(STOCK_PATH),   "%s/TMP/stock.txt",   HERE);
    snprintf(JOURNAL_PATH, sizeof(JOURNAL_PATH), "%s/TMP/journal.txt", HERE);
    snprintf(LOG_PATH,     sizeof(LOG_PATH),     "%s/TMP/frame.log",   HERE);
}

/* _____________________________________________________________________________
 * THE STOCK -- two text files
 */
enum { ITEM_MAX = 16 };

typedef struct { char item[32]; int qty; } Shelf;

static FILE*
opened(const char* path, const char* mode)
/* RETURN: FILE*, the shop's file 'path', opened in 'mode'.
 *         Exits 1 where it cannot be: 'on_entry' writes it.                */
{
    FILE* fh = fopen(path, mode);
    if( fh ) return fh;
    fprintf(stderr, "shop.exe: no %s -- 'on_entry' writes it; by hand: "
                    "'hwut.execute fixture open'\n", path);
    exit(1);
}

static int
stock_read(Shelf* shelf)
/* RETURN: int, the number of items in stock, at most ITEM_MAX; each stands
 *         in 'shelf' with its quantity, in the file's order.               */
{
    FILE* fh = opened(STOCK_PATH, "r");
    int   n  = 0;
    while( n < ITEM_MAX && fscanf(fh, "%31s %d", shelf[n].item, &shelf[n].qty) == 2 ) ++n;
    fclose(fh);
    return n;
}

static int
move(const char* item, int delta, const char* source)
/* RETURN: int, 1 -- the stock of 'item' is changed by 'delta', the movement
 *                   journalled as from 'source' and logged on stderr;
 *         0, the shop has no such item, and nothing is changed.
 *
 * READ, CHANGE, WRITE BACK: who calls it sees to it that nobody else does so
 * meanwhile -- the clerks by their mutex, two test runs by 'collision'.     */
{
    Shelf shelf[ITEM_MAX];
    int   n = stock_read(shelf), at = 0, i;
    FILE* fh;
    while( at < n && strcmp(shelf[at].item, item) != 0 ) ++at;
    if( at == n ) return 0;
    shelf[at].qty += delta;
    fh = opened(STOCK_PATH, "w");
    for(i = 0; i < n; ++i) fprintf(fh, "%s %d\n", shelf[i].item, shelf[i].qty);
    fclose(fh);
    fh = opened(JOURNAL_PATH, "a");
    fprintf(fh, "%s %+d %s\n", item, delta, source);
    fclose(fh);
    fprintf(stderr, "moved: %s %+d %s\n", item, delta, source);
    return 1;
}

/* _____________________________________________________________________________
 * THE DELIVERY NOTE -- JSON, read into a tree. Enough JSON for a note:
 * objects, arrays, strings (with the simple escapes), numbers, true, false,
 * null.
 */
typedef enum { JSON_NULL, JSON_BOOL, JSON_NUMBER, JSON_STRING, JSON_ARRAY, JSON_OBJECT } JsonKind;

typedef struct Json {
    JsonKind      kind;
    double        number;
    char*         string;                   /* JSON_STRING                  */
    struct Json** item;   size_t item_n;    /* JSON_ARRAY, JSON_OBJECT      */
    char**        key;                      /* JSON_OBJECT: one per item    */
} Json;

static void
skip(const char** at)
/* RETURN: nothing; '*at' stands past any white space. */
{ while( isspace((unsigned char)**at) ) ++*at; }

static Json* Json_parse(const char** at);

static char*
Json_string(const char** at)
/* RETURN: char*, the string that starts at '*at' (on its quote), allocated;
 *         NULL where none does. '*at' stands past its closing quote.       */
{
    size_t n = 0;
    char*  text;
    if( **at != '"' ) return NULL;
    text = malloc(strlen(*at) + 1);
    for(++*at; **at && **at != '"'; ++*at) {
        if( **at == '\\' && (*at)[1] ) {
            ++*at;
            text[n++] = **at == 'n' ? '\n' : **at == 't' ? '\t' : **at;
        } else text[n++] = **at;
    }
    if( **at == '"' ) ++*at;
    text[n] = '\0';
    return text;
}

static Json*
Json_parse(const char** at)
/* RETURN: Json*, the value that starts at '*at', allocated; NULL where the
 *         text is no JSON there. '*at' stands past the value.              */
{
    Json* self = calloc(1, sizeof(Json));
    skip(at);
    if( **at == '{' || **at == '[' ) {
        char closing = **at == '{' ? '}' : ']';
        self->kind = **at == '{' ? JSON_OBJECT : JSON_ARRAY;
        for(++*at, skip(at); **at && **at != closing; skip(at)) {
            self->item = realloc(self->item, (self->item_n + 1) * sizeof(Json*));
            if( self->kind == JSON_OBJECT ) {
                self->key = realloc(self->key, (self->item_n + 1) * sizeof(char*));
                self->key[self->item_n] = Json_string(at);
                skip(at);
                if( **at == ':' ) ++*at;
            }
            if( ! (self->item[self->item_n++] = Json_parse(at)) ) return NULL;
            skip(at);
            if( **at == ',' ) ++*at;
        }
        if( **at != closing ) return NULL;
        ++*at;
    }
    else if( **at == '"' )                 { self->kind = JSON_STRING; self->string = Json_string(at); }
    else if( strncmp(*at, "true", 4) == 0 ) { self->kind = JSON_BOOL;  self->number = 1; *at += 4; }
    else if( strncmp(*at, "false", 5) == 0 ){ self->kind = JSON_BOOL;  *at += 5; }
    else if( strncmp(*at, "null", 4) == 0 ) { self->kind = JSON_NULL;  *at += 4; }
    else {
        char* end;
        self->kind   = JSON_NUMBER;
        self->number = strtod(*at, &end);
        if( end == *at ) return NULL;
        *at = end;
    }
    return self;
}

static const Json*
Json_get(const Json* self, const char* key)
/* RETURN: const Json*, the member 'key' of the object 'self'; NULL where
 *         'self' is no object or has no such member.                       */
{
    size_t i;
    if( ! self || self->kind != JSON_OBJECT ) return NULL;
    for(i = 0; i < self->item_n; ++i) if( self->key[i] && strcmp(self->key[i], key) == 0 ) return self->item[i];
    return NULL;
}

static void
deliver(const char* path)
/* RETURN: nothing. Books the delivery note in 'path' and prints it; exits 1
 *         where the note cannot be read or booked.                         */
{
    FILE*       fh = fopen(path, "r");
    static char text[65536];
    const char* at = text;
    size_t      n, i;
    const Json *note, *line_list, *line;
    if( ! fh ) { fprintf(stderr, "shop.exe: cannot read %s\n", path); exit(1); }
    n = fread(text, 1, sizeof(text) - 1, fh); text[n] = '\0'; fclose(fh);
    note      = Json_parse(&at);
    line_list = Json_get(note, "lines");
    if( ! line_list || ! Json_get(note, "note") || ! Json_get(note, "supplier") ) {
        fprintf(stderr, "shop.exe: %s is no delivery note\n", path); exit(1);
    }
    for(i = 0; i < line_list->item_n; ++i) {
        line = line_list->item[i];
        if( move(Json_get(line, "item")->string, (int)Json_get(line, "qty")->number,
                 Json_get(note, "note")->string) ) continue;
        fprintf(stderr, "shop.exe: the shop has no '%s'\n", Json_get(line, "item")->string); exit(1);
    }
    printf("delivery note %s from %s:\n", Json_get(note, "note")->string, Json_get(note, "supplier")->string);
    for(i = 0; i < line_list->item_n; ++i)
        printf("    %-6s +%d\n", Json_get(line_list->item[i], "item")->string,
               (int)Json_get(line_list->item[i], "qty")->number);
}

/* _____________________________________________________________________________
 * sell -- three clerks at once
 */
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;     /* the stock, and: */
static const char*     sale_list[16];
static size_t          sale_n;

static void*
clerk(void* argument)
/* RETURN: NULL. The clerk number 'argument' of CLERK_DB sold her items, one
 *         at a time; each sale stands in 'sale_list'.
 *         Exits 1 where the shop has no such item.                         */
{
    size_t k = (size_t)argument, i;
    for(i = 0; CLERK_DB[k].item[i]; ++i) {
        pthread_mutex_lock(&lock);
        if( ! move(CLERK_DB[k].item[i], -1, CLERK_DB[k].name) ) {
            fprintf(stderr, "shop.exe: the shop has no '%s'\n", CLERK_DB[k].item[i]); exit(1);
        }
        sale_list[sale_n++] = CLERK_DB[k].item[i];
        pthread_mutex_unlock(&lock);
    }
    return NULL;
}

static void
sell(void)
/* RETURN: nothing. Three clerks sell at once; prints every sale.           */
{
    pthread_t thread[3];
    size_t    i;
    for(i = 0; i < 3; ++i) pthread_create(&thread[i], NULL, clerk, (void*)i);
    for(i = 0; i < 3; ++i) pthread_join(thread[i], NULL);
    printf("sales, item;qty -- in the order the clerks booked them:\n");
    printf("##! table unordered sep={;}\n");
    for(i = 0; i < sale_n; ++i) printf("%s;1\n", sale_list[i]);
    printf("####\n");
}

/* _____________________________________________________________________________
 * report -- the stock, 'stock.csv', and the frame log
 */
static int
by_item(const void* a, const void* b)
/* RETURN: int, < 0, 0, > 0 -- the item of Shelf 'a' is before, the same as,
 *         after that of 'b'.                                               */
{ return strcmp(((const Shelf*)a)->item, ((const Shelf*)b)->item); }

static int
by_quantity(const void* a, const void* b)
/* RETURN: int, < 0, 0, > 0 -- there is less, as much, more of 'a' than of
 *         'b'; where as much, as 'by_item'.                                */
{
    int difference = ((const Shelf*)a)->qty - ((const Shelf*)b)->qty;
    return difference ? difference : by_item(a, b);
}

static void
report(void)
/* RETURN: nothing. Prints the stock and the frame log; writes 'stock.csv'. */
{
    Shelf shelf[ITEM_MAX];
    int   n = stock_read(shelf), i;
    char  path[PATH_MAX + 16], line[256];
    FILE* fh;
    snprintf(path, sizeof(path), "%s/stock.csv", HERE);
    qsort(shelf, n, sizeof(Shelf), by_item);
    fh = fopen(path, "w");
    fprintf(fh, "item;qty\n");
    for(i = 0; i < n; ++i) fprintf(fh, "%s;%d\n", shelf[i].item, shelf[i].qty);
    fclose(fh);
    qsort(shelf, n, sizeof(Shelf), by_quantity);
    printf("stock, item;qty (also written to stock.csv):\n");
    printf("##! table key=0 sep={;}\n");
    for(i = 0; i < n; ++i) printf("%s;%d\n", shelf[i].item, shelf[i].qty);
    printf("####\n");
    printf("the frame, around the delivery and the sale:\n");
    printf("##! potpourri\n");
    if( (fh = fopen(LOG_PATH, "r")) ) {
        while( fgets(line, sizeof(line), fh) ) {
            line[strcspn(line, "\n")] = '\0';
            if( ! strstr(line, "shop.c report") ) printf("%s\n", line);
        }
        rewind(fh);
        printf("####\n");
        while( fgets(line, sizeof(line), fh) ) {
            line[strcspn(line, "\n")] = '\0';
            if( strstr(line, "shop.c report") ) printf("%s\n", line);
        }
        fclose(fh);
    } else printf("####\n");
}

int
main(int argc, char** argv)
/* RETURN: int, 0 -- the command ran and '<hwut-end>' closed its output;
 *         1, an unknown command (the choices are named), or a failure that
 *         was said on stderr.                                               */
{
    const char* command = argc > 1 ? argv[1] : "";
    paths_init();
    if     ( strcmp(command, "deliver") == 0 && argc > 2 ) deliver(argv[2]);
    else if( strcmp(command, "sell")    == 0 )             sell();
    else if( strcmp(command, "report")  == 0 )             report();
    else { printf("choices: sell, report\n"); return 1; }
    printf("<hwut-end>\n");
    return 0;
}
