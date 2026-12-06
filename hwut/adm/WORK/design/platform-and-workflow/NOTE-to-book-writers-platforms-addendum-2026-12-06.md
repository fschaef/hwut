# Note to the HWUT book's writers: platforms, second addendum (2026-12-06)

Follows `NOTE-to-book-writers-platforms-unified-2026-12-03.md` and the
addendum of 2026-12-04. Everything below is RULED by Frank-René on
2026-12-05/06 and NOT BUILT. Do not show it as output of hwut yet; measure
when the cuts land. The rulings stand in
`claude/RULINGS-platform-and-workflow-2026-12-05.txt` (U-44 .. U-78).

## A. What a directory is (U-44)

> A directory is a unit of test design. It holds the tests of one subject:
> what is tested. It does not say where they execute (the platform), how
> (the dispatcher) or when (the scheduler). What belongs to the subject is
> the directory's: its configuration, its frame (`on_entry`, `on_exit`), its
> book.

Consequences for Ch. 12:

- One directory may hold tests of several platforms. `com_fpga/TEST` may have
  a message generator tested locally and a link tested on a board. A test
  application itself is tied to one platform (U-72).
- `on_entry` and `on_exit` run on `local`, where hwut is called -- except
  on a remote host, where they run there (U-45, U-63; see the table in
  section E).

## B. Six names for what can go wrong with a platform (U-39, U-49)

| Step | Name | Kind |
|---|---|---|
| check | NOT AVAILABLE | error |
| setup | NOT PROVIDED | error |
| launch | NOT LAUNCHABLE | error |
| while active | NOT FUNCTIONAL | error |
| shutdown | NOT TERMINABLE | note |
| teardown | NOT REMOVABLE | note |

New against the addendum of 2026-12-04: the CHECK, a cheap step before
setup, and NOT AVAILABLE as its failure. Each platform defines its own
check: it says what "there" means for that platform. For a container: the
engine is installed, and the image is found or a recipe to build it is
found. For a board: the check command of its entry.

## C. Configuration error against provisioning error (U-50, U-51)

- A failed check is a configuration error. The run is refused before it
  begins and nothing runs. The way past is the wish (exclude the platform or
  the directory).
- A platform that passed its check and then cannot be set up, launched, or
  kept running is a provisioning error: "a platform that is supposed to run
  and does not do its job". Its tests are red; the other platforms' tests run
  to the end. Under `--lenient=platform` they are "not executed: platform".
- A platform that fails while its tests run (U-73): the tests still waiting
  are red at once, and the ones running are aborted at once.

This narrows what the note of 2026-12-03 said ("setup or launch failing
stops the run before it begins"): only the check stops the run.

A consequence the reader will see: tests on `local` start while a container's
image is still being built.

## D. Words the book will need

- **workflow scheduler**: one for the whole run. It decides when a piece of
  work starts and how many jobs run at once. It is no longer one per directory.
- **task**: one piece of work it places. A test run (one application, one
  choice) is a task; so are a build, a deploy, a directory's `on_entry` and
  `on_exit`, and each step of a platform.
- **job**: the unit the scheduler counts, the word of `--jobs`. Every task
  holds one job while it runs. The book no longer says core or slot.
- **chunk**: the test runs one dispatcher is given at once. A chunk is
  SEQUENTIAL (the order is binding; one job) or PARALLEL (no dependency
  among its members; n choices occupy n jobs until the chunk is done).
- **living test application**: an application that can serve several choices
  without being started again. What the book calls a session becomes
  something the scheduler arranges, not something the plan states.

The result of a test run does not depend on the chunk it travels in. Where a
choice depends on another, the author states the dependency.

## E. Two uses of a container (U-60), and the remote host (U-58, U-59, U-61)

A container can be used in two ways, and the book should say which it shows:

- **As a toolbox.** hwut uses the tools inside it (a compiler, an
  interpreter) and does the rest here: canonicalise, compare, the book. The
  container's work runs on this machine's jobs.
- **As a remote host.** A daemon inside does all the work, compare included,
  and sends back only verdicts. The same holds for a real remote host
  reached over ssh.

For a remote host:

- The code to test arrives once, when the platform is started. If it cannot
  be brought there, the platform is NOT PROVIDED, before any test there runs.
- Canonicalise and compare run on the remote host, with hwut's own certified
  modules in the same version. hwut never talks to a remote host without
  them: such a host is NOT LAUNCHABLE.
- A test run there uses the host's jobs only, none of this machine's. A
  test run on a board is different: the test application runs here and
  talks to the board, so it uses one job here as well (U-57).
- On a remote host a real hwut runs, only without the display (U-64). It
  is handed its part of the work and does it all there.

**Where the frame scripts run (U-45, U-63). Frank-René asks that this be
clearly understood and reported properly:**

| Platform | `on_entry`, `on_exit` and the other frame scripts run |
|---|---|
| `local` | here |
| a container used as a toolbox | here: only its tools run inside the container; everything else uses this machine |
| a board | here |
| a remote host (or a container used as one) | there: they may prepare things on that host |

A directory whose tests run both here and on a remote host runs its frame
on each side: once here around the local tests, once on the host around
the tests there (U-65). A frame script used so must work on both systems.

## F. Strategies (U-67, U-68)

Two remain: `linear` for a pretty display (deterministic, directory by
directory, one job, slow), and the default, "big chunk first": the
longest work starts first, the small work late, and no dependency is ever
broken for it. `successor`, `parallel` and `bundled` are gone.
`--deterministic` stays and means exactly `--strategy=linear` (U-78). A smarter packing may come later, as a layer above the scheduler.

## G. Exit status 4 (U-76)

A run in which any test was not executed exits **4**
(`E_ExitCode.INCOMPLETE`), even when other tests failed: it tells a script
the result is incomplete.

## H. The platform note (U-77)

When platforms had problems, one small note at the end of the run names
each of them, its failure name, the state it stopped in and how to fix it,
and points to `TMP/platform-<name>.log`, which holds the raw output of the
failing step. That log is written only when the platform had a problem.

## I. Still open, do not write yet

Details only; see the OPEN section of `adm/WORK/intend/50-platform.txt`.
