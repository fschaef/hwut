# Design: one plan, one workflow scheduler, platforms as work of the plan

Consolidated 2026-12-06, after rulings U-37 .. U-77. NOT BUILT. Base:
`668b396`, branch `26y11m14d-error-fixes-for-first-release-of-hwut-2.0`.
Supersedes `claude/STATE-design-2026-12-06.md` (the morning snapshot).

One law, one place: every rule below cites its ruling in
`claude/RULINGS-platform-and-workflow-2026-12-05.txt`. The two intends
(`adm/WORK/intend/49-workflow-scheduler.txt`, `.../50-platform.txt`) hold
the measured tree and the cuts. This page is the design in one piece.

## 1 Five answerers

| Question | Answerer | Owns |
|---|---|---|
| what is tested | DIRECTORY (U-44) | its configuration, its frame, its book |
| what is to be done, in which dependency | ORCHESTRATOR (U-46) | the plan, the lock per directory (U-42), the bookkeeper (U-37), the report |
| when, with how many jobs | WORKFLOW SCHEDULER (U-47) | the job budget; knows no directory, no frame, no book |
| how | DISPATCHER (U-52) | one chunk; decides nothing |
| where | PLATFORM (U-1, U-3) | its stages, its check, its dispatcher factory |

```
wish ─> ORCHESTRATOR ─plan─> WORKFLOW SCHEDULER ─chunk─> DISPATCHER ─> platform
            ^                       |   started/ended           |
            └───────────────────────┘ <── record per test run ──┘
            └─> BOOKKEEPER: GOOD/book.csv, OUT
```

## 2 The plan

- ONE plan per run, a dependency graph (U-46, U-56). Its unit is the TASK
  (U-71): a test run (one application, one choice, U-52), a build, a
  deploy, a frame script, a platform step, the phony START TESTS.
- Two links (R-33): ORDERING `A -> B`, "A terminates before B runs", no
  verdict passes; SUPPORTS `A ==> B`, A broken makes B fail.
- Every task names who carries it out (U-52): an application's platform
  factory, or a ready-made dispatcher (frame scripts, platform steps).
- A test application is tied to ONE platform (U-72).
- The SESSION node is gone: a living application is the scheduler's
  business (U-54).
- Every task carries a RANK; the scheduler starts the admissible task of
  highest rank. The orchestrator fills it ("big chunk first"); a later
  "tetris layer" may rewrite ranks or add a soft "preferred after" as a
  pre-processor of the plan, without touching the scheduler (U-68).

## 3 The frame

| Where the tests run | `on_entry`, `on_exit` run (U-45, U-63, U-65) |
|---|---|
| `local`, a container as a toolbox, a board | here |
| a remote host (or a container as one) | there |
| both here and on a remote host | on each side, around that side's tests |

`on_entry` before every task of its directory on that side, `on_exit` after
all of them; ordering links: the frame carries no verdict.

## 4 Strategies (U-56, U-67, U-68)

- `linear` = `--deterministic` (two spellings, one thing, U-78): the orchestrator injects ordering links
  until one flow remains, directory by directory, name order inside; one
  job; readable and slow.
- default, "big chunk first": the longest expected duration first
  (`hwut-traces.csv`), no link ever broken for it.
- `successor`, `parallel`, `bundled` and the other selection orders are
  retired. Larger and parallel chunks come later, each measured.

## 5 The workflow scheduler

- Budget in JOBS (U-70), the word of `--jobs`; every task holds one.
  A test run on a board holds the board's job and one job of `local`
  (U-57); on a remote host, the host's jobs only (U-59).
- Admit (all predecessors terminal, exclusion sets) → cut chunks → place.
- CHUNK (U-53): SEQUENTIAL, order binding, one job; PARALLEL, no
  dependency among members, n members hold n jobs until the chunk is done
  — the scheduler's risk. Now: chunks of one test run; a living
  application's choices one sequential chunk (U-68).
- Law (U-53): a result does not depend on the chunk it travelled in.
- NEW: a supporter can break AFTER it stood, taking its running and
  waiting dependants with it (U-73).

## 6 The dispatcher

Made per chunk by whom the task names; carries out build, deploy, execute,
canonicalise, compare (U-40); returns a RECORD per test run as each
finishes, to the bookkeeper (U-69); a coverage dispatcher (later) returns
coverage files. Never takes the lock, writes the book or decides order.
The remote host's dispatcher is more independent: it may be handed a whole
part of the plan and carry it out on the host (U-62).

## 7 The platform

```
          check (loop, U-75)   setup            launch (per instance, U-74)
UNPREPARED ───────────────> PREPARED ───────────────> ACTIVE
           <───────────────          <───────────────
                teardown                 shutdown
```

- Its steps are TASKS (U-48): check ==> START TESTS ==> setup ==> launch
  ==> its tests -> shutdown -> teardown.
- START TESTS (U-50) waits for EVERY platform's check, so a refused run
  starts nothing; each platform's tests start when THAT platform is active.
- Check script = the platform's anchor (U-49): local always passes;
  container: engine here and image or recipe found; board: its command.

| Fails at | Name (U-39) | Kind (U-51) | Effect |
|---|---|---|---|
| check | NOT AVAILABLE | configuration error | run refused, nothing runs |
| setup | NOT PROVIDED | provisioning error | its tests red, others run on |
| launch | NOT LAUNCHABLE | provisioning error | same |
| while active | NOT FUNCTIONAL | provisioning error | waiting tests red, running ones aborted (U-73) |
| shutdown | NOT TERMINABLE | note | tests ran |
| teardown | NOT REMOVABLE | note | tests ran |

- Under `--lenient=platform`: "not executed: platform", book row kept (U-25).
- Any test not executed: exit 4, `E_ExitCode.INCOMPLETE` (U-76).
- Platform problems: ONE note after RESULTS — per platform its name, the
  state it stopped in, a remedy, and `TMP/platform-<name>.log`, written
  only then (U-77).

## 8 The kinds

Two lists each in `claude/LISTS-platform-special-cases-2026-12-04.txt`:

- **local**: check passes; jobs = `--jobs`.
- **container as a toolbox** (U-60): its tools inside, canonicalise and
  compare here (U-43); image versioned by its provider (U-41).
- **board**: one job; the test application runs here and talks to it
  (U-57); no wire, so NOT FUNCTIONAL cannot be seen.
- **remote host** (second step): ssh, a packed daemon that is a real hwut
  without display (U-64), a self-reliant orchestrator (U-62); the code
  arrives once at setup (U-58); canonicalise and compare there by
  certified modules, else NOT LAUNCHABLE (U-59, U-61).

## 9 What is left

Open, all details, in intend/50: o-1 (wire fields), o-2 (probe names per
system), o-3 (vocabulary F-20, F-21), o-5 (the check key in the entry),
o-6 (names of a test run's failures), o-9 (the strict/lenient table),
o-13 (how the near scheduler hands a part to a remote host). Intend/49:
none.

Readings marked (r) in the rulings await a strike or a nod; the ones that
shape code: U-56 (injected links are ordering), U-62 (what is handed to a
remote host), U-65 (no frame here for a directory tested only remotely),
U-68 (the rank in the plan), U-69 (OUT travels with the record), U-72 (a
choice requiring a foreign tool is refused), U-73 (aborted = NOT
FUNCTIONAL; shutdown still runs).

## 10 Order of building

Behaviour before formatting; each cut green on a census of a clean
extraction.

1. W-1 one plan, one scheduler, frame tasks, `linear` by injection — every
   GOOD unchanged.
2. W-2 book and lock leave the dispatcher. W-3 a dispatcher per chunk.
   W-4 the session leaves the plan.
3. PF-1 `Platform` base class (local, container). PF-2 platform per
   application. PF-3 platform steps and START TESTS as tasks, the check,
   the six names. PF-4 strict/lenient, exit 4, the note.
4. PF-5 procsitter caps per platform. PF-6 container executor and wire.
   PF-7 board. PF-8 clean-up.
5. The `task` rename (U-71), a formatting cut.
6. Second step: the remote host. Later: the tetris layer, larger chunks.
