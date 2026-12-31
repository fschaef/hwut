/* @hwut {
 *     title:    "Demo: a garage's space counter -- a space, a stream and races, generated"
 *     build    { framework: "make", target: "%.exe" }
 *     interactive: true
 *     execute: "%( dev.execute ./%.exe )"
 *     choices {
 *         space       { requirements: ["$p.conf.space_from_hwucon", "$p.conf.space_iterator", "$p.conf.hwut_runner"]
 *                       tolerance { constraints: ["mismatches == 0"] } }
 *         borders     { requirements: ["$p.conf.table_from_hwucon", "$p.conf.relation_from_hwucon", "$p.conf.hwut_runner"]
 *                       tolerance { constraints: ["mismatches == 0"] } }
 *         sizes       { requirements: ["$p.conf.variants_from_hwucon", "$p.conf.table_from_hwucon", "$p.conf.hwut_runner"]
 *                       tolerance { constraints: ["mismatches == 0"] } }
 *         random      { requirements: ["$p.pype.deterministic_stream", "$p.conf.relation_from_hwucon", "$p.conf.hwut_runner"]
 *                       tolerance { constraints: ["mismatches == 0"] } }
 *         race-naive  { requirements: ["$p.pype.deterministic_timeline", "$p.conf.space_iterator", "$p.conf.hwut_runner"]
 *                       tolerance { constraints: ["overbooked > 0"] } }
 *         race-atomic { requirements: ["$p.pype.deterministic_timeline", "$p.conf.space_iterator", "$p.conf.hwut_runner"]
 *                       tolerance { constraints: ["overbooked == 0"] } }
 *     }
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * SUBJECT  the counter of free spaces at a garage's gates: which cars it
 *          admits, which it refuses, and how many stand inside.
 * REQUIREMENT  The garage admits a car only while a space is free, lets a car
 *              out only while one stands inside, and never holds more cars
 *              than it has spaces -- also when two gates admit at once.
 *
 * No choice writes its cases out by hand. Each GENERATES them, with one of
 * hwut's helpers for writing tests, in C (hwut/support/test_writing/c):
 *
 * space        'garage-space.conf' states the tested space -- capacities,
 *              cars arriving, cars leaving -- in HWUCON, read by
 *              'hwucon' ('Hwucon_parse'). A reviewer edits the space
 *              without reading C. 'SpaceIterator' walks every combination:
 *              3 x 5 x 4 = 60 cases, yielded as indices into the dimensions'
 *              values. Each is printed as one cell of a matrix, and checked
 *              against the model: admitted = min(arriving, capacity), out =
 *              min(leaving, admitted).
 *
 * borders      'garage-cases.conf' holds CHOSEN cases as a folded table of
 *              HWUCON: a case a row, with what is expected of it. A row
 *              says what it means -- "one too many" is 'size + 1' cars, a
 *              relation, not a number that happens to fit.
 *
 * sizes        the same table, the text read once for '@GARAGE.SMALL' and
 *              once for '@GARAGE.LARGE': a variant sets 'size', and every
 *              row follows.
 *
 * random       'DeterministicStream' seeded 4711 draws 1000 cars arriving and
 *              leaving at a garage of 5. The draw is the same on every
 *              machine and in every language hwut supports -- the stream is a
 *              linear congruential generator, not libc's 'rand' -- so the
 *              GOOD is exact (the Python demo's), and a failing run can be
 *              replayed by its seed.
 *
 * race-naive   two gates, one free space. A gate CHECKS whether a space is
 *              free, and later ADMITS its car. 'deterministic_timeline' runs
 *              the two gates as Triggers on timelines drawn as strings --
 *              '1 1 ' fires at tick 0 and tick 2 -- so every interleaving is
 *              played exactly, not hoped for with sleeps. 'SpaceIterator'
 *              generates all six interleavings of two two-step gates in four
 *              ticks. Where both gates check before either admits, both
 *              admit: the garage is overbooked. The law is 'overbooked > 0':
 *              the GOOD is the accepted violation report.
 *
 * race-atomic  the same six interleavings, the gate checking and admitting
 *              in ONE step under the counter's lock. 'overbooked == 0'.
 *
 * THE FRONT END is hwut's HwutRunner: the choice list in 'main' is the whole
 * command line. The header says 'interactive =
 * true': hwut starts the application ONCE and asks for the choices one after
 * another in that one process -- an accelerator only: a choice's output
 * equals what it prints when run alone (the C runner runs each choice in a
 * child of its own).
 * _____________________________________________________________________________
 */
#define _POSIX_C_SOURCE 200809L
#include <libgen.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#ifdef _WIN32
#   define WIN32_LEAN_AND_MEAN
#   include <windows.h>                      /* GetModuleFileNameA */
#endif
#include "hwut_runner.h"
#include "hwucon.h"
#include "space_iterator.h"
#include "deterministic_random.h"
#include "deterministic_timeline.h"

/* The unit under test: a counter of the spaces a garage has. */
typedef struct { int capacity, occupied; } Garage;

static void
Garage_init(Garage* self, int capacity)
/* RETURN: nothing; an empty garage of 'capacity' spaces. */
{ self->capacity = capacity; self->occupied = 0; }

static int
Garage_free(const Garage* self)
/* RETURN: int, the number of spaces free now -- negative where the garage
 *         is overbooked.                                                    */
{ return self->capacity - self->occupied; }

static int
Garage_arrive(Garage* self)
/* RETURN: 1, a car was admitted, if a space was free;
 *         0, else (the car is refused).                                     */
{
    if( Garage_free(self) <= 0 ) return 0;
    self->occupied += 1;
    return 1;
}

static int
Garage_leave(Garage* self)
/* RETURN: 1, a car drove out, if one stood inside;
 *         0, else.                                                          */
{
    if( self->occupied == 0 ) return 0;
    self->occupied -= 1;
    return 1;
}

/* _____________________________________________________________________________
 * space -- the tested space from HWUCON, walked by SpaceIterator
 */
#define DIMENSION_MAX 3
#define VALUE_MAX     16

typedef struct {
    char      name[32];
    long long value[VALUE_MAX];
    size_t    value_n;
} Dimension;

static const char*
here(char* buffer, size_t size)
/* RETURN: const char*, 'buffer' holding the directory this executable stands
 *         in -- the test directory, where its data file stands too.        */
{
    char    path[PATH_MAX];
#ifdef _WIN32
    long    n = (long)GetModuleFileNameA(NULL, path, sizeof(path) - 1);
    if( n <= 0 ) { snprintf(buffer, size, "."); return buffer; }
#else
    ssize_t n = readlink("/proc/self/exe", path, sizeof(path) - 1);
    if( n < 0 ) { snprintf(buffer, size, "."); return buffer; }
#endif
    path[n] = '\0';
    snprintf(buffer, size, "%s", dirname(path));
    return buffer;
}

static size_t
read_space(const char* path, Dimension* dimension)
/* RETURN: size_t, the number of dimensions of the space in 'path', written
 *         into 'dimension' in the order written: name, values.
 *         Every fault the HWUCON reader found is printed with '!!' first.   */
{
    HwuconFaultList  fault;
    HwuconNode*     document;
    HwuconEntry*    space;
    FILE*           fh = fopen(path, "rb");
    size_t          i, k, dimension_n = 0;
    char            said[1024];
    HwuconFaultList_init(&fault);
    document = fh ? Hwucon_parse_stream(fh, "garage-space.conf", &fault, NULL)
                  : Hwucon_parse("", 0, "garage-space.conf", &fault, NULL);
    if( fh ) fclose(fh);
    for(i = 0; i < fault.n; ++i) printf("!! %s\n", HwuconFault_to_string(&fault.fault[i], said, sizeof(said)));
    space = HwuconNode_get(document, "space");
    for(i = 0; space && i < space->node->entry_n && dimension_n < DIMENSION_MAX; ++i, ++dimension_n) {
        const HwuconEntry* entry = &space->node->entry[i];
        snprintf(dimension[i].name, sizeof(dimension[i].name), "%s", entry->key);
        dimension[i].value_n = 0;
        for(k = 0; k < entry->node->item_n && k < VALUE_MAX; ++k)
            dimension[i].value[dimension[i].value_n++] = entry->node->item[k]->value.i;
    }
    HwuconNode_free(document);
    HwuconFaultList_free(&fault);
    return dimension_n;
}

static void
space(void)
/* RETURN: nothing. Prints every case of the space as a matrix cell. */
{
    Dimension     d[DIMENSION_MAX];
    char          path[PATH_MAX], cell[VALUE_MAX][VALUE_MAX][VALUE_MAX][16], line[1024];
    size_t        size[DIMENSION_MAX], at[DIMENSION_MAX], i, k, l, n;
    SpaceIterator it;
    int           mismatch_n = 0, capacity, arriving, leaving, refused, admitted, inside, refused_x;
    Garage        garage;
    here(path, sizeof(path));
    strncat(path, "/garage-space.conf", sizeof(path) - strlen(path) - 1);
    if( read_space(path, d) != 3 ) { printf("!! the space has no three dimensions\n"); return; }
    printf("space: ");
    for(i = 0; i < 3; ++i) {
        printf("%s%s [", i ? "  x  " : "", d[i].name);
        for(k = 0; k < d[i].value_n; ++k) printf("%s%lld", k ? ", " : "", d[i].value[k]);
        printf("]");
        size[i] = d[i].value_n;
    }
    printf("\ncell: cars inside / cars refused at the gate ('!!' differs from the model)\n");
    SpaceIterator_init(&it, size, 3);
    while( SpaceIterator_next(&it, at) ) {
        capacity = (int)d[0].value[at[0]]; arriving = (int)d[1].value[at[1]]; leaving = (int)d[2].value[at[2]];
        Garage_init(&garage, capacity);
        for(refused = 0, n = 0; n < (size_t)arriving; ++n) refused += ! Garage_arrive(&garage);
        for(n = 0; n < (size_t)leaving; ++n) Garage_leave(&garage);
        admitted  = arriving < capacity ? arriving : capacity;
        inside    = admitted - (leaving < admitted ? leaving : admitted);
        refused_x = arriving - admitted;
        mismatch_n += garage.occupied != inside || refused != refused_x;
        snprintf(cell[at[0]][at[1]][at[2]], sizeof(cell[0][0][0]), "%d/%d%s", garage.occupied, refused,
                 garage.occupied == inside && refused == refused_x ? "  " : "!!");
    }
    for(i = 0; i < size[0]; ++i) {
        n = (size_t)snprintf(line, sizeof(line), "capacity %lld   ", d[0].value[i]);
        for(l = 0; l < size[2]; ++l)
            n += (size_t)snprintf(line + n, sizeof(line) - n, "%sleave %-3lld", l ? "  " : "", d[2].value[l]);
        while( n && line[n - 1] == ' ' ) line[--n] = '\0';
        printf("%s\n", line);
        for(k = 0; k < size[1]; ++k) {
            n = (size_t)snprintf(line, sizeof(line), "  arrive %lld   ", d[1].value[k]);
            for(l = 0; l < size[2]; ++l)
                n += (size_t)snprintf(line + n, sizeof(line) - n, "%s%-9s", l ? "  " : "", cell[i][k][l]);
            while( n && line[n - 1] == ' ' ) line[--n] = '\0';
            printf("%s\n", line);
        }
    }
    printf("cases %d, differing from the model ((mismatches: %d))\n",
           (int)(size[0] * size[1] * size[2]), mismatch_n);
}

/* _____________________________________________________________________________
 * borders, sizes -- chosen cases from a table of HWUCON, read for a variant
 */
static HwuconNode*
read_cases(const char* variant)
/* RETURN: HwuconNode*, the document of 'garage-cases.conf', read for the
 *         variant 'variant' (NULL: the text as it stands); the caller frees
 *         it. Every fault the HWUCON reader found is printed with '!!' first. */
{
    HwuconFaultList fault;
    HwuconReading   reading = { 0 };
    HwuconNode*     document;
    char            path[PATH_MAX], said[1024];
    FILE*           fh;
    size_t          i;
    here(path, sizeof(path));
    strncat(path, "/garage-cases.conf", sizeof(path) - strlen(path) - 1);
    fh = fopen(path, "rb");
    reading.variant   = &variant;
    reading.variant_n = variant ? 1 : 0;
    HwuconFaultList_init(&fault);
    document = fh ? Hwucon_parse_stream(fh, "garage-cases.conf", &fault, &reading)
                  : Hwucon_parse("", 0, "garage-cases.conf", &fault, &reading);
    if( fh ) fclose(fh);
    for(i = 0; i < fault.n; ++i) printf("!! %s\n", HwuconFault_to_string(&fault.fault[i], said, sizeof(said)));
    HwuconFaultList_free(&fault);
    return document;
}

static int
number_of(HwuconNode* object, const char* key)
/* RETURN: int, the integer the entry 'key' of 'object' holds; 0 where there
 *         is no such entry.                                                 */
{
    HwuconEntry* entry = object ? HwuconNode_get(object, key) : NULL;
    return entry ? (int)entry->node->value.i : 0;
}

static int
border_cases(const char* variant)
/* RETURN: int, the number of rows of the table 'borders' that differ from
 *         what the garage did. Prints the garage's size as the text read for
 *         'variant' has it, and a line per row.                             */
{
    HwuconNode*  document = read_cases(variant);
    HwuconEntry* table    = HwuconNode_get(document, "borders");
    int          size     = number_of(document, "size"), mismatch_n = 0, i, got_refused;
    size_t       r;
    Garage       garage;
    printf("garage of %d\n", size);
    for(r = 0; table && r < table->node->entry_n; ++r) {
        const HwuconEntry* row      = &table->node->entry[r];
        int                arriving = number_of(row->node, "arriving"), leaving = number_of(row->node, "leaving");
        int                inside   = number_of(row->node, "inside"),   refused = number_of(row->node, "refused");
        Garage_init(&garage, size);
        got_refused = 0;
        for(i = 0; i < arriving; ++i) got_refused += ! Garage_arrive(&garage);
        for(i = 0; i < leaving; ++i)  Garage_leave(&garage);
        printf("  %-21s arrive %2d, leave %2d: inside %2d, refused %2d",
               row->key, arriving, leaving, garage.occupied, got_refused);
        if( garage.occupied != inside || got_refused != refused ) {
            mismatch_n += 1;
            printf("  !! expected %d, %d", inside, refused);
        }
        putchar('\n');
    }
    HwuconNode_free(document);
    return mismatch_n;
}

static void
borders(void)
/* RETURN: nothing. Prints every row of the table 'borders', the text read as it stands. */
{ printf("rows differing from the table ((mismatches: %d))\n", border_cases(NULL)); }

static void
sizes(void)
/* RETURN: nothing. Prints the table 'borders' for a small and for a large garage. */
{
    static const char* const variant[] = { "GARAGE.SMALL", "GARAGE.LARGE" };
    int mismatch_n = 0, i;
    for(i = 0; i < 2; ++i) {
        printf("read for %s\n", variant[i]);
        mismatch_n += border_cases(variant[i]);
    }
    printf("rows differing from the table ((mismatches: %d))\n", mismatch_n);
}

/* _____________________________________________________________________________
 * random -- a deterministic stream of arrivals and departures
 */
static void
random_stream(void)
/* RETURN: nothing. Prints the summary of the drawn cars, model-checked. Seed,
 *         capacity and the number of cars stand in 'garage-cases.conf'.      */
{
    HwuconNode*         document = read_cases(NULL);
    HwuconEntry*        setup    = HwuconNode_get(document, "random");
    int                 seed     = number_of(setup ? setup->node : NULL, "seed");
    int                 capacity = number_of(setup ? setup->node : NULL, "capacity");
    int                 car_n    = number_of(setup ? setup->node : NULL, "cars");
    DeterministicStream stream;
    Garage              garage;
    int                 model = 0, arrive_n = 0, refused_n = 0, leave_n = 0, empty_n = 0;
    int*                histogram = (int*)calloc((size_t)capacity + 1, sizeof(int));
    int                 mismatch_n = 0, i, n;
    char*               strip = (char*)malloc((size_t)car_n + 1);
    HwuconNode_free(document);
    DeterministicStream_init(&stream, (unsigned)seed);
    Garage_init(&garage, capacity);
    for(i = 0; i < car_n; ++i) {
        if( DeterministicStream_coin(&stream, 0.55) ) {
            arrive_n += 1;
            if( ! Garage_arrive(&garage) ) refused_n += 1;
            model = model + 1 < capacity ? model + 1 : capacity;
            strip[i] = '+';
        } else {
            leave_n += 1;
            if( ! Garage_leave(&garage) ) empty_n += 1;
            model = model - 1 > 0 ? model - 1 : 0;
            strip[i] = '-';
        }
        mismatch_n += garage.occupied != model;
        histogram[garage.occupied] += 1;
    }
    strip[car_n] = '\0';
    printf("seed %d, garage of %d, %d cars drawn: '+' arrives, '-' leaves\n", seed, capacity, car_n);
    printf("first 60: %.60s\n", strip);
    printf("arrivals %d, refused %d; departures %d, from an empty garage %d\n",
           arrive_n, refused_n, leave_n, empty_n);
    printf("cars inside after each event:\n");
    for(n = 0; n <= capacity; ++n) {
        printf("    %d  %4d  ", n, histogram[n]);
        for(i = 0; i < histogram[n] / 10; ++i) putchar('#');
        putchar('\n');
    }
    printf("steps differing from the model ((mismatches: %d))\n", mismatch_n);
    free(histogram);
    free(strip);
}

/* _____________________________________________________________________________
 * race -- two gates on drawn timelines
 */
typedef struct { char text[512]; } EventLog;

static void
EventLog_add(EventLog* self, const char* name, const char* what)
/* RETURN: nothing; '<name> <what>' is the log's last event. */
{
    size_t n = strlen(self->text);
    snprintf(self->text + n, sizeof(self->text) - n, "%s%s %s", n ? ", " : "", name, what);
}

/* A gate on a timeline: its first tick checks, its second admits. */
typedef struct {
    Trigger   base;
    Garage*   garage;
    int       atomic_f;
    EventLog* log;
    int       step;
    int       saw_free_f;
} Gate;

static int
Gate_fire(Trigger* trigger, int pseudo_time)
/* RETURN: int, TIMELINE_OK -- the gate's next step performed at
 *         'pseudo_time'.                                                    */
{
    Gate* self = (Gate*)trigger;
    char  what[32];
    if( self->step == 0 && self->atomic_f ) {
        self->saw_free_f = Garage_arrive(self->garage);
        EventLog_add(self->log, trigger->name, self->saw_free_f ? "checks+admits" : "refuses");
    } else if( self->step == 0 ) {
        self->saw_free_f = Garage_free(self->garage) > 0;
        snprintf(what, sizeof(what), "sees %d free", Garage_free(self->garage));
        EventLog_add(self->log, trigger->name, what);
    } else if( self->atomic_f ) {
        EventLog_add(self->log, trigger->name, self->saw_free_f ? "opens" : "stays shut");
    } else if( self->saw_free_f ) {
        self->garage->occupied += 1;                        /* the naive admit */
        EventLog_add(self->log, trigger->name, "admits");
    } else {
        EventLog_add(self->log, trigger->name, "refuses");
    }
    self->step += 1;
    return TIMELINE_OK;
}

static const Trigger_Vtable Gate_vtable = { Gate_fire, NULL };

static void
Gate_init(Gate* self, const char* name, const char* timeline, Garage* garage, int atomic_f, EventLog* log)
/* RETURN: nothing; a gate before its first step. */
{
    Trigger_init(&self->base, &Gate_vtable, timeline, name);
    self->garage = garage; self->atomic_f = atomic_f; self->log = log;
    self->step = 0; self->saw_free_f = 0;
}

typedef struct { char a[5], b[5]; } Interleaving;

static size_t
interleaving_list(Interleaving* result)
/* RETURN: size_t, the number of pairs of timelines written into 'result':
 *         every pair in four ticks in which each of two gates fires twice,
 *         never at the same tick -- gate A's and gate B's.                  */
{
    static const size_t size[4] = { 4, 4, 4, 4 };
    SpaceIterator it;
    size_t        t[4], n = 0, k;
    SpaceIterator_init(&it, size, 4);
    while( SpaceIterator_next(&it, t) ) {
        if( ! (t[0] < t[1] && t[2] < t[3]) ) continue;
        if( t[0] == t[2] || t[0] == t[3] || t[1] == t[2] || t[1] == t[3] ) continue;
        for(k = 0; k < 4; ++k) {
            result[n].a[k] = (k == t[0] || k == t[1]) ? '1' : ' ';
            result[n].b[k] = (k == t[2] || k == t[3]) ? '1' : ' ';
        }
        result[n].a[4] = result[n].b[4] = '\0';
        ++n;
    }
    return n;
}

static void
race(int atomic_f)
/* RETURN: nothing. Plays every interleaving of two gates at one space. */
{
    Interleaving      pair[256];
    size_t            pair_n = interleaving_list(pair), i, n;
    int               overbooked_n = 0, overbooked_f;
    Garage            garage;
    EventLog          log;
    Gate              gate[2];
    Trigger*          trigger_list[2];
    TriggerDispatcher dispatcher;
    char              line[1024];
    printf("one free space, two gates, one car at each; timelines: a digit fires\n");
    printf("    gate A  gate B  what happens                                    inside\n");
    for(i = 0; i < pair_n; ++i) {
        Garage_init(&garage, 1);
        log.text[0] = '\0';
        Gate_init(&gate[0], "A", pair[i].a, &garage, atomic_f, &log);
        Gate_init(&gate[1], "B", pair[i].b, &garage, atomic_f, &log);
        trigger_list[0] = &gate[0].base; trigger_list[1] = &gate[1].base;
        TriggerDispatcher_init(&dispatcher, trigger_list, 2);
        TriggerDispatcher_run(&dispatcher);
        TriggerDispatcher_free(&dispatcher);
        overbooked_f  = garage.occupied > garage.capacity;
        overbooked_n += overbooked_f;
        n = (size_t)snprintf(line, sizeof(line), "    \"%s\"  \"%s\"  %-46s  %d %s",
                             pair[i].a, pair[i].b, log.text, garage.occupied, overbooked_f ? "!!" : "  ");
        while( n && line[n - 1] == ' ' ) line[--n] = '\0';
        printf("%s\n", line);
    }
    printf("interleavings overbooking the garage ((overbooked: %d)) of %d\n", overbooked_n, (int)pair_n);
}

static void
race_naive(void)
/* RETURN: nothing. The gates check, then admit, in two steps. */
{ race(0); }

static void
race_atomic(void)
/* RETURN: nothing. The gates check and admit in one step. */
{ race(1); }

int
main(int argc, char** argv)
/* RETURN: int, the exit status HwutRunner gives: 0 where the choice (or the
 *         interactive session) ran; else what the runner says it refused.  */
{
    static const HwutRunner_Choice choice_list[] = {
        { "space",       space },
        { "borders",     borders },
        { "sizes",       sizes },
        { "random",      random_stream },
        { "race-naive",  race_naive },
        { "race-atomic", race_atomic },
        { NULL,          NULL }
    };
    HwutRunner runner;
    HwutRunner_init(&runner, argc, argv,
                    "Demo: a garage's space counter -- a space, a stream and races, generated;",
                    choice_list);
    return HwutRunner_run(&runner);
}
