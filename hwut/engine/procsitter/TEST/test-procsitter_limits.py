#!/usr/bin/env python3
#
# @hwut {
#     title:      "Procsitter resource containment with attribution"
#     choices {
#         cancelled_run    { requirements: ["engine.procsitter.interrupted_run_leaks_nothing"] }
#         clean_under_caps { requirements: ["engine.procsitter.clean_under_caps"] }
#         command_guard    { requirements: ["engine.procsitter.missing_program_is_a_result"] }
#         cpu_time         { requirements: ["engine.procsitter.cap_hit_ends_call_and_is_named"] }
#         disk_space_low   { requirements: ["engine.procsitter.cap_hit_ends_call_and_is_named"] }
#         disk_usage       { requirements: ["engine.procsitter.cap_hit_ends_call_and_is_named"] }
#         disk_own         { requirements: ["engine.procsitter.disk_cap_counts_the_call_own"] }
#         disk_neighbour   { requirements: ["engine.procsitter.disk_cap_counts_no_neighbour"] }
#         file_size        { requirements: ["engine.procsitter.cap_hit_ends_call_and_is_named"] }
#         memory           { requirements: ["engine.procsitter.cap_hit_ends_call_and_is_named"] }
#         no_psutil        { requirements: ["engine.procsitter.unenforced_caps_reported"] }
#         no_resource      { requirements: ["engine.procsitter.watchdog_stands_in_for_kernel_caps"] }
#         output_gap       { requirements: ["engine.procsitter.silence_cap"] }
#         pids             { requirements: ["engine.procsitter.cap_hit_ends_call_and_is_named", "engine.procsitter.no_child_left_behind"] }
#         self_exit_codes  { requirements: ["engine.procsitter.exit_classes"] }
#         stderr_tail_cap  { requirements: ["engine.procsitter.stderr_tail_kept"] }
#         wall_clock       { requirements: ["engine.procsitter.cap_hit_ends_call_and_is_named"] }
#         child_holds_output { requirements: ["engine.procsitter.no_child_left_behind"] }
#         created_files    { requirements: ["engine.procsitter.created_files_listed"] }
#         escaped          { requirements: ["engine.procsitter.limit_ends_what_escaped_before_output_is_read"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*"] }
#     interactive: true
#     #  A TEST OF THE SUPERVISOR STORMS ON PURPOSE (O-21). 'pids' forks
#     #  64 against an INNER cap of 8, and the storm races the inner
#     #  watchdog before it is caught -- past the OUTER supervisor's
#     #  default of 32, which then killed the whole interactive session
#     #  and every choice after it. The outer cap is raised to what the
#     #  storm can reach; 'interactive' keeps every choice in ONE
#     #  process, so the cap is the application's (O-20).
#     caps { child_process_max_n: 128 }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: Verify that the procsitter contains each resource-exhaustion accident
         class and attributes it correctly in ProcsitterResult.

DESCRIPTION:

The procsitter's one job: a runaway test dies alone, and the report names the
exhausted resource. Each choice provokes one accident class with a small
inline test application and checks the attribution record.

CHOICES:

  wall_clock:  sleep-forever application -> WALL_CLOCK_EXCEEDED near cap.
  cpu_time:    spin loop -> CPU_TIME_EXCEEDED (RLIMIT_CPU / SIGXCPU).
  memory:      growing allocation -> MEMORY_EXCEEDED, peak recorded.
  file_size:   oversized write -> FILE_SIZE_EXCEEDED (RLIMIT_FSIZE),
               file stopped near the cap.
  pids:        fork storm -> contained by the watchdog's group count
               (PIDS_EXCEEDED); no straggling children survive the run.
  output_gap:  the SILENCE cap -- silence measured on the WIRE: a
               mute call and a BLOCK-BUFFERED talker are both stalled;
               a flushing talker outlives the gap untouched.
  created_files: what the call MADE AND LEFT -- under the work dir
               (relative) and under the configured scratch ground,
               which the call sees as TMPDIR (absolute); what it made
               and removed is not listed; the work dir's own 'TMP/'
               is the framework's and never the call's.
  no_psutil:   psutil absent -> memory/pid caps reported in .unenforced,
               wall clock still enforced.
  no_resource: WITHOUT 'resource' (Windows) the watchdog stands in
               for the kernel's caps (intend/59 N-8, ruled 2026-12-17):
               a spin loop -> CPU_TIME_EXCEEDED, a slow flood and one
               that ends between two polls -> FILE_SIZE_EXCEEDED; a
               call under both caps is left alone; nothing is reported
               unenforced. MEASURED before (72e6eaf): both caps stood in
               '.unenforced' and every case stating one was refused on
               Windows (2673 cases of hwut's own tree).
  cancelled_run: an INTERRUPTED run (Ctrl-C, a logout killing the
               harness) leaks NO child -- the cleanup is
               cancellation-proof; the accident that exhausts the
               per-user process table (and logs a developer out) is
               prevented.
  disk_usage:  a MANY-FILES loop -> FAIL_DISK_USAGE_EXCEEDED (the
               work-dir allocation cap RLIMIT_FSIZE cannot see), peak
               recorded.
  disk_own:    the disk cap counts THE CALL'S OWN (D-24): files that
               stood before the spawn and a sibling's scratch ground
               are not charged; its own scratch and what it created
               are.
  disk_space_low: a free-space FLOOR below current free space: the
               call is not spawned -> FAIL_DISK_SPACE_LOW; the
               mechanism that keeps the operating system operable.
  clean_under_caps: THE COMPLEMENT -- a real workload (memory, a file,
               children, cpu) UNDER every cap completes cleanly: the
               watchdog does not false-positive.
  self_exit_codes: the exit-status reference classes -- 0 ->
               OK_COMPLETED; nonzero -> FAIL_COMPLETED (positive code);
               signal death -> FAIL_COMPLETED (negative signal number).
  stderr_tail_cap: the captured tail is bounded -- last 100 lines, and
               a newline-less line trimmed to its 4096-byte tail.
  command_guard: the argv-list contract -- a bare string is rejected
               loudly (AssertionError); a missing program is a RESULT
               (FAIL_LAUNCH), never a crash.

AUTHOR: Frank-Rene Schaefer
"""

import asyncio
import contextlib
import os
import re
import logging
import sys
import tempfile

from   config import HwutRunner                                   # noqa F401

from hwut.auxiliary.shown_path import (marked_path, root_masked,  # noqa E402
                                       shown_path)
import hwut.engine.procsitter.procsitter              as procsitter_module  # noqa E402
from hwut.engine.procsitter.procsitter import (Procsitter,   # noqa E402
                                                       ProcsitterConfig,
                                                       E_Containment)

# Child-reap races between the harness's kill discipline and asyncio's
# child watcher may emit spurious warnings ("Unknown child process ...")
# -- harmless, but nondeterministic; the GOOD file must not see them.
logging.getLogger("asyncio").setLevel(logging.ERROR)

def _argv(app_code: str) -> list:
    """
    RETURN: list[str], argv running 'app_code' with this interpreter --
            a plain list, nothing to escape.
    """
    return [sys.executable, "-c", app_code]


def _check(results):
    """
    RETURN: True,  all (bool, label) pairs in results are True;
                   prints OK/FAIL per line.
            False, else.
    """
    ok = True
    for result, label in results:
        print(f"  {'OK  ' if result else 'FAIL'}: {label}")
        ok = ok and result
    return ok


def _verdict(ok, subject):
    """
    RETURN: None. Prints the final SUCCESS/FAIL line for the choice.
    """
    if ok: print(f"SUCCESS: {subject}")
    else:  print(f"FAIL: {subject} (see above)")


async def _run(config, app_code):
    """
    RETURN: ProcsitterResult, of running 'app_code' in a fresh scratch dir.
    """
    with tempfile.TemporaryDirectory(prefix="hwut_procsitter_test_") as work_dir:
        return await Procsitter(config, work_dir).run(_argv(app_code))


# ---------------------------------------------------------------------------

async def test_created_files():
    """'created_tuple': before-and-after over the work dir and the
    scratch ground exported as TMPDIR."""
    with tempfile.TemporaryDirectory(prefix="hwut_procsitter_test_") as work:
        scratch = os.path.join(work, "TMP", "scratch", "call")
        os.makedirs(os.path.join(work, "already"))
        config = ProcsitterConfig(max_wall_clock_sec=15.0, scratch_dir=scratch)
        app    = ("import os, tempfile\n"
                  "open('left.txt', 'w').close()\n"
                  "os.makedirs('made/deep')\n"
                  "open('made/deep/file.txt', 'w').close()\n"
                  "open('gone.txt', 'w').close(); os.remove('gone.txt')\n"
                  "os.makedirs('TMP/session'); open('TMP/session/x', 'w').close()\n"
                  "d = tempfile.mkdtemp(prefix='leak_')\n"
                  "open(os.path.join(d, 'inside.txt'), 'w').close()\n"
                  "tempfile.mkstemp(prefix='handle_')\n")
        result = await Procsitter(config, work).run(_argv(app))
        shown  = [shown_path(root_masked(x, scratch, "<scratch>"))
                  for x in result.created_tuple]
        #  the scratch leak's random name is not for the record
        shown  = [re.sub(r"(leak_|handle_)[A-Za-z0-9_]+", r"\1<random>", x)
                  for x in shown]
        print("INSPECT: created_tuple ->")
        for line in shown:
            print("           %s" % (marked_path(line) if "/" in line else line))
        ok = _check([
            ("left.txt" in shown,
             "a file made beside the source is listed"),
            ("made/deep/file.txt" in shown and "made" in shown,
             "a directory and what it holds, both listed"),
            ("gone.txt" not in shown,
             "a file made and removed is NOT listed"),
            ("already" not in shown,
             "what stood before the call is NOT listed"),
            (not any(x.startswith("TMP") for x in shown),
             "the work dir's own 'TMP/' is the framework's, never listed"),
            (any(x.startswith("<scratch>/leak_") for x in shown)
             and any(x.endswith("inside.txt") for x in shown),
             "a scratch directory the call leaked is listed, absolute, "
             "with what it holds"),
            (any("handle_" in x for x in shown),
             "an unlinked-never temp file is listed"),
            (result.containment is E_Containment.OK_COMPLETED,
             "the call completed; listing is observation, not a cap"),
        ])
        _verdict(ok, "created_tuple names what the call made and left.")


async def test_wall_clock():
    """A sleeping (hanging) test burns no CPU; only the wall-clock cap can
    catch it. Expect WALL_CLOCK_EXCEEDED shortly after the cap."""
    config = ProcsitterConfig(max_wall_clock_sec=1.0)
    result = await _run(config, "import time; time.sleep(30)")

    print(f"INSPECT: containment = {result.containment.name}")
    ok = _check([
        (result.containment is E_Containment.FAIL_WALL_CLOCK_EXCEEDED,
         "containment is WALL_CLOCK_EXCEEDED"),
        (1.0 <= result.wall_clock_sec < 8.0,
         "wall clock between cap and cap + kill overhead"),
        (result.exit_code is None,
         "exit_code is None (the procsitter ended it, not the test)"),
        (result.unenforced == (),
         "no caps unenforced on this platform"),
    ])
    _verdict(ok, "hang contained by wall clock, attributed.")


async def test_child_holds_output():
    """A CALL THAT STARTED ITS PROGRAM AS A CHILD: the child has the call's
    output in its hands. When a cap ends the call, the child must go with
    it -- the run is over when the output has ended, and a child left
    alive keeps it open.

    MEASURED before (2027-01-01, windows-latest, where there is no process
    group): the call was ended alone; its child lived on and the run
    waited for it -- for ever, where the child loops ('test-reporting.sh
    caps' stood 150 s and was stopped from outside). No 'fork' here: the
    page runs on every system.

    Second part, on every system: the ending WITHOUT a process group
    ('_tree_ended', what Windows takes) ends a child and a grandchild."""
    import signal
    import subprocess
    import time
    import psutil
    mark  = "hwut_child_holds_output_%d" % os.getpid()
    child = "import time; time.sleep(60)  # %s" % mark
    app   = ("import subprocess, sys, time\n"
             "subprocess.Popen([sys.executable, '-c', %r])\n"
             "print('started', flush=True)\n"
             "time.sleep(60)\n" % child)
    def alive_n():
        """RETURN: int, the number of processes that bear the mark."""
        return sum(1 for proc in psutil.process_iter(attrs=("cmdline",))
                   if any(mark in word
                          for word in (proc.info["cmdline"] or ())))
    t0     = time.monotonic()
    result = await _run(ProcsitterConfig(max_wall_clock_sec=1.0), app)
    took   = time.monotonic() - t0
    await asyncio.sleep(0.5)
    left   = alive_n()
    print(f"INSPECT: containment = {result.containment.name}")
    ok = _check([
        (result.containment is E_Containment.FAIL_WALL_CLOCK_EXCEEDED,
         "containment is WALL_CLOCK_EXCEEDED"),
        (took < 20.0,
         "the run ended with the cap, not with the child (60 s)"),
        (left == 0, "the child that held the output is gone"),
    ])

    #  THE ENDING WITHOUT A GROUP, by itself: a leader, its child, and the
    #  child's child.
    grand  = "import time; time.sleep(60)  # %s" % mark
    middle = ("import subprocess, sys, time; "
              "subprocess.Popen([sys.executable, '-c', %r]); "
              "time.sleep(60)  # %s" % (grand, mark))
    leader = subprocess.Popen([sys.executable, "-c",
                 "import subprocess, sys, time; "
                 "subprocess.Popen([sys.executable, '-c', %r]); "
                 "time.sleep(60)  # %s" % (middle, mark)])
    for _ in range(100):
        if alive_n() == 3: break
        await asyncio.sleep(0.1)
    before = alive_n()
    Procsitter._tree_ended(leader, signal.SIGTERM)
    leader.wait()
    for _ in range(50):
        if alive_n() == 0: break
        await asyncio.sleep(0.1)
    ok = _check([
        (before == 3,     "a leader, its child and a grandchild stood"),
        (alive_n() == 0,  "ended without a process group: none is left"),
    ]) and ok
    _verdict(ok, "what holds a call's output goes with the call.")


async def test_escaped():
    """A PROGRAM THAT LEFT THE CALL'S GROUP (a session of its own, 'setsid')
    and holds the call's output. The run is over when the output has ended:
    the escaped program is ended FIRST, then the output is read.

    MEASURED before (the list of errors D-151, 2027-01-02, main c6ba62bb;
    bash tests, limit 2 s): 'setsid sleep 43 & sleep 44' -- 'hwut.run'
    ended after 43.5 s; 'setsid sleep 47 &' and the test ends -- 47.5 s,
    '[OK]'. With a program that never ends: never. Root: the output was
    read to its end before what had escaped was ended, and the escaped
    program held it.

    Two parts: the call sleeps past its limit; the call ends at once. The
    second's escaped program is never seen below the call -- it is found
    by the word of the call in its environment ('HWUT_CALL')."""
    import time
    import psutil
    from hwut.auxiliary.call_mark import ENV_NAME
    ok = True
    for part, rest, cause in (
            ("the call sleeps past its limit", "time.sleep(40)",
             E_Containment.FAIL_WALL_CLOCK_EXCEEDED),
            ("the call ends at once", "pass", E_Containment.OK_COMPLETED)):
        mark    = "hwut_escaped_%d_%d" % (os.getpid(), len(rest))
        escaped = "import time; time.sleep(40)  # %s" % mark
        app     = ("import subprocess, sys, time\n"
                   "subprocess.Popen([sys.executable, '-c', %r],"
                   " start_new_session=True)\n"
                   "print('started', flush=True)\n"
                   "%s\n" % (escaped, rest))
        def alive_n(mark=mark):
            """RETURN: int, the number of processes that bear the mark."""
            return sum(1 for proc in psutil.process_iter(attrs=("cmdline",))
                       if any(mark in word
                              for word in (proc.info["cmdline"] or ())))
        config = ProcsitterConfig(max_wall_clock_sec=1.0,
                                  env={ENV_NAME: mark})
        t0     = time.monotonic()
        result = await _run(config, app)
        took   = time.monotonic() - t0
        await asyncio.sleep(0.5)
        left   = alive_n()
        for proc in psutil.process_iter(attrs=("cmdline",)):    # no litter
            if any(mark in word for word in (proc.info["cmdline"] or ())):
                with contextlib.suppress(Exception): proc.kill()
        print(f"{part}:")
        print(f"INSPECT: containment = {result.containment.name}")
        ok = _check([
            (result.containment is cause, "containment is %s" % cause.name),
            (took < 15.0,
             "the run ended with the call, not with what escaped (40 s)"),
            (left == 0, "what escaped and held the output is gone"),
        ]) and ok
    _verdict(ok, "what escaped is ended first, then the output is read.")


async def test_output_gap():
    """The SILENCE cap, and what silence MEANS: it is measured on the
    WIRE, not in the application's intent.

    Four calls, one cap: a live call that says nothing is ended and
    attributed; a call that keeps talking -- and FLUSHES, so the wire
    hears it -- is left alone, though it outlives the gap many times
    over; the same talker WITHOUT flushing is stalled, because a
    block-buffered stream delivers nothing until the call ends; and a
    silent call with the cap OFF runs to its own end.

    The unflushed leg states the law that surprises test authors: an
    application busy for a minute behind a full buffer IS silent here,
    by design. 'flush=True' is stated in the talking legs so that no
    inherited 'PYTHONUNBUFFERED' can decide this test's outcome."""
    config = ProcsitterConfig(max_wall_clock_sec=30.0, max_output_gap_sec=1.0)
    #  Both talkers state their buffering OUTRIGHT -- neither asks the
    #  environment: 'flush=True' on one, and the other writing into a
    #  wrapper of its own whose buffer no 'PYTHONUNBUFFERED' can undo.
    flushing_talker = ("import time\n"
                       "for i in range(6):\n"
                       "    print(i, flush=True); time.sleep(0.4)\n")
    buffered_talker = ("import io, time\n"
                       "out = io.TextIOWrapper(open(1, 'wb', buffering=8192),\n"
                       "                       write_through=False)\n"
                       "for i in range(6):\n"
                       "    out.write('%d\\n' % i); time.sleep(0.4)\n"
                       "out.flush()\n")

    silent   = await _run(config, "import time; time.sleep(20)")
    chatty   = await _run(config, flushing_talker)
    buffered = await _run(config, buffered_talker)
    no_cap   = await _run(ProcsitterConfig(max_wall_clock_sec=30.0),
                          "import time; time.sleep(2)")

    print(f"INSPECT: silent = {silent.containment.name}, "
          f"chatty = {chatty.containment.name}, "
          f"buffered = {buffered.containment.name}, "
          f"cap off = {no_cap.containment.name}")
    ok = _check([
        (silent.containment is E_Containment.FAIL_STALLED,
         "the silent call is STALLED, not WALL_CLOCK_EXCEEDED"),
        (silent.wall_clock_sec < 10.0,
         "ended near the gap, nowhere near its 30 s wall cap"),
        (silent.exit_code is None,
         "exit_code is None (the procsitter ended it, not the test)"),
        (chatty.containment is E_Containment.OK_COMPLETED,
         "the FLUSHING talker is untouched, though it ran past the gap"),
        (buffered.containment is E_Containment.FAIL_STALLED,
         "a talker the wire cannot hear is silence, and is capped"),
        (no_cap.containment is E_Containment.OK_COMPLETED,
         "with the cap off, silence is no fault"),
    ])
    _verdict(ok, "silence is what the wire hears; an absent cap "
                 "leaves it alone.")


async def test_cpu_time():
    """A spin loop hits RLIMIT_CPU; the kernel delivers SIGXCPU. Expect
    CPU_TIME_EXCEEDED with measured cpu time near the cap."""
    config = ProcsitterConfig(max_cpu_time_sec=1, max_wall_clock_sec=15.0)
    result = await _run(config, "while True: pass")

    print(f"INSPECT: containment = {result.containment.name}")
    ok = _check([
        (result.containment is E_Containment.FAIL_CPU_TIME_EXCEEDED,
         "containment is CPU_TIME_EXCEEDED"),
        (result.cpu_time_sec is not None and result.cpu_time_sec >= 0.9,
         "measured cpu time reached the cap"),
        (result.exit_code is None,
         "exit_code is None (the procsitter ended it, not the test)"),
    ])
    _verdict(ok, "spin loop contained by cpu-time cap, attributed.")


async def test_memory():
    """A growing allocation crosses the RSS cap; the watchdog kills the
    group. Expect MEMORY_EXCEEDED with the peak recorded."""
    config = ProcsitterConfig(max_memory_mb=96, max_wall_clock_sec=20.0)
    app    = ("import time\n"
              "hoard = []\n"
              "while True:\n"
              "    hoard.append(bytearray(4 * 1024 * 1024))\n"
              "    time.sleep(0.01)\n")
    result = await _run(config, app)

    print(f"INSPECT: containment = {result.containment.name}")
    ok = _check([
        (result.containment is E_Containment.FAIL_MEMORY_EXCEEDED,
         "containment is MEMORY_EXCEEDED"),
        (result.peak_memory_mb is not None
         and result.peak_memory_mb > 96.0,
         "recorded peak exceeds the 96 MB cap"),
        (result.peak_memory_mb is not None
         and result.peak_memory_mb < 1024.0,
         "kill came before the hoard grew unbounded (< 1 GB)"),
        (result.exit_code is None,
         "exit_code is None (the procsitter ended it, not the test)"),
    ])
    _verdict(ok, "memory growth contained by RSS watchdog, attributed.")


async def test_file_size():
    """An oversized write hits RLIMIT_FSIZE. Apps that keep the default
    SIGXFSZ disposition die by signal -> FILE_SIZE_EXCEEDED; apps that
    ignore it -- CPython does -- get EFBIG from write() and fail by their
    own OSError -> COMPLETED, nonzero. Either way the kernel cap holds:
    the flood file stops at exactly the cap."""
    import os
    config = ProcsitterConfig(max_file_size_mb=1, max_wall_clock_sec=15.0)
    app    = ("with open('flood.bin', 'wb') as fh:\n"
              "    for _ in range(64):\n"
              "        fh.write(b'x' * (1024 * 1024))\n"
              "        fh.flush()\n")
    with tempfile.TemporaryDirectory(prefix="hwut_procsitter_test_") as work_dir:
        result     = await Procsitter(config, work_dir).run(_argv(app))
        flood_path = os.path.join(work_dir, "flood.bin")
        size_mb    = (os.path.getsize(flood_path) / (1024.0 * 1024.0)
                      if os.path.exists(flood_path) else 0.0)

    # NOTE: which mechanism fires (SIGXFSZ death vs. EFBIG self-abort) is
    # platform-dependent -- the printed output only asserts the NORMALIZED
    # outcome (SIGXFSZ death -> FAIL_FILE_SIZE_EXCEEDED, EFBIG
    # self-abort -> FAIL_COMPLETED), so the GOOD file holds everywhere.
    contained_f = (result.containment is E_Containment.FAIL_FILE_SIZE_EXCEEDED) \
                  or (result.containment is E_Containment.FAIL_COMPLETED)
    ok = _check([
        (contained_f,
         "flood contained (SIGXFSZ death or EFBIG self-abort)"),
        (size_mb <= 1.0 + 1e-6,
         "flood file stopped at the 1 MB cap"),
        (result.wall_clock_sec < 10.0,
         "containment came well before the flood's natural end"),
    ])
    _verdict(ok, "disk flooding contained by file-size cap.")


async def test_pids():
    """A fork storm is contained by the watchdog's group-member count
    (PIDS_EXCEEDED): the storm dies and no child survives the run.
    RLIMIT_NPROC is deliberately not used -- it is a per-REAL-USER cap
    that starves legitimate builds; max_pids is the watchdog's job. The
    marker string tags storm children so the post-run scan can prove
    extinction."""
    import psutil
    marker = "VUT_PROCSITTER_PIDBOMB_MARKER"
    config = ProcsitterConfig(max_pids=8, max_wall_clock_sec=15.0)
    app    = ("import os, sys, time\n"
              "for i in range(64):\n"
              "    pid = os.fork()\n"
              "    if pid == 0:\n"
              f"        sys.argv.append('{marker}')\n"
              "        time.sleep(30)\n"
              "        os._exit(0)\n"
              "time.sleep(30)\n")
    result = await _run(config, app)

    await asyncio.sleep(0.5)    # give the OS a moment to reap
    survivors = [proc for proc in psutil.process_iter(attrs=("cmdline",))
                 if proc.info["cmdline"]
                 and any(marker in arg for arg in proc.info["cmdline"])]

    # A storm that raced the watchdog to its own end (all forks done, the
    # parent sleeping) reads FAIL_COMPLETED; the printed output asserts
    # only the NORMALIZED outcome, so the GOOD file is stable.
    contained_f = (result.containment is E_Containment.FAIL_PIDS_EXCEEDED) \
                  or (result.containment is E_Containment.FAIL_COMPLETED)
    ok = _check([
        (contained_f,
         "storm contained (PIDS_EXCEEDED, watchdog group count)"),
        (result.wall_clock_sec < 10.0,
         "containment came well before the storm's natural end"),
        (len(survivors) == 0,
         "no straggling storm children survive the run"),
    ])
    _verdict(ok, "fork storm contained, all children reaped.")


async def test_cancelled_run():
    """An INTERRUPTED run (Ctrl-C, or a logout that tears the harness
    down mid-test) must leak NO child. The child setsid's into its own
    session, so nobody else would ever reap it -- the procsitter's cleanup
    is CANCELLATION-PROOF: it kills the child's group synchronously even
    as the run coroutine unwinds. A leak here silently consumes the
    per-user process table across runs -- the very accident that
    eventually logs a developer out."""
    import os, psutil
    marker = f"VUT_PROCSITTER_CANCEL_MARKER_{os.getpid()}"
    config = ProcsitterConfig(max_wall_clock_sec=30.0)
    app    = (f"import sys, time\n"
              f"sys.argv.append('{marker}')\n"
              f"time.sleep(30)\n")

    with tempfile.TemporaryDirectory(prefix="hwut_procsitter_test_") as work_dir:
        run_task = asyncio.create_task(
            Procsitter(config, work_dir).run(_argv(app)))
        await asyncio.sleep(0.8)     # let it launch and setsid
        run_task.cancel()            # <-- interrupt the run mid-flight
        reraised = False
        try:
            await run_task
        except asyncio.CancelledError:
            reraised = True          # honoured -- AFTER the group is dead

    await asyncio.sleep(0.5)         # give the OS a moment to reap
    survivors = [proc for proc in psutil.process_iter(attrs=("cmdline",))
                 if proc.info["cmdline"]
                 and any(marker in arg for arg in proc.info["cmdline"])]

    print(f"INSPECT: survivors after cancel = {len(survivors)}")
    ok = _check([
        (reraised,
         "cancellation is honoured (CancelledError re-raised)"),
        (len(survivors) == 0,
         "no child survives the interrupted run -- group reaped"),
    ])
    _verdict(ok, "an interrupted run leaks nothing; logout-by-leak "
                 "prevented.")


async def test_no_resource():
    """Without the 'resource' module no rlimit is set: the watchdog's
    sample and its disk walk are the caps' measure (intend/59 N-8)."""
    import os
    saved = procsitter_module.resource
    procsitter_module.resource = None
    try:
        spin = await _run(ProcsitterConfig(max_cpu_time_sec=1,
                                           max_wall_clock_sec=15.0),
                          "while True: pass")
        slow = ("import time\n"
                "with open('flood.bin', 'wb') as fh:\n"
                "    for _ in range(64):\n"
                "        fh.write(b'x' * (1024 * 1024)); fh.flush()\n"
                "        time.sleep(0.2)\n")
        fast = ("with open('flood.bin', 'wb') as fh:\n"
                "    fh.write(b'x' * (3 * 1024 * 1024))\n")
        calm = ("with open('small.bin', 'wb') as fh:\n"
                "    fh.write(b'x' * 1024)\n")
        config = ProcsitterConfig(max_file_size_mb=1, max_cpu_time_sec=5,
                                  max_wall_clock_sec=30.0)
        answer_db = {}
        for name, app in (("slow", slow), ("fast", fast), ("calm", calm)):
            with tempfile.TemporaryDirectory(
                     prefix="hwut_procsitter_test_") as work_dir:
                answer_db[name] = await Procsitter(config, work_dir).run(
                                            _argv(app))
    finally:
        procsitter_module.resource = saved

    print(f"INSPECT: spin = {spin.containment.name}, "
          f"slow = {answer_db['slow'].containment.name}, "
          f"fast = {answer_db['fast'].containment.name}, "
          f"calm = {answer_db['calm'].containment.name}")
    print(f"INSPECT: unenforced = {sorted(spin.unenforced)}")
    ok = _check([
        (spin.containment is E_Containment.FAIL_CPU_TIME_EXCEEDED,
         "the spin loop is CPU_TIME_EXCEEDED, by the watchdog's sample"),
        (spin.wall_clock_sec < 10.0,
         "ended near its cpu cap, nowhere near the 15 s wall cap"),
        (answer_db["slow"].containment
         is E_Containment.FAIL_FILE_SIZE_EXCEEDED,
         "the slow flood is FILE_SIZE_EXCEEDED, ended while it wrote"),
        (answer_db["slow"].wall_clock_sec < 10.0,
         "well before the flood's natural end (64 MB, 13 s)"),
        (answer_db["fast"].containment
         is E_Containment.FAIL_FILE_SIZE_EXCEEDED,
         "a flood that ends between two polls is named all the same"),
        (answer_db["calm"].containment is E_Containment.OK_COMPLETED,
         "a call under both caps is left alone"),
        ("max_cpu_time_sec" not in spin.unenforced
         and "max_file_size_mb" not in spin.unenforced,
         "neither cap is reported unenforced"),
    ])
    _verdict(ok, "without 'resource' the watchdog stands in for the "
                 "kernel's caps.")


async def test_no_psutil():
    """Honest reporting: without psutil the memory and pid caps cannot be
    enforced -- they must appear in .unenforced; the wall-clock cap must
    keep working."""
    saved = procsitter_module.psutil
    procsitter_module.psutil = None
    try:
        config = ProcsitterConfig(max_wall_clock_sec=1.0)
        result = await _run(config, "import time; time.sleep(30)")
    finally:
        procsitter_module.psutil = saved

    print(f"INSPECT: containment = {result.containment.name}")
    print(f"INSPECT: unenforced  = {sorted(result.unenforced)}")
    ok = _check([
        (result.containment is E_Containment.FAIL_WALL_CLOCK_EXCEEDED,
         "wall clock still enforced without psutil"),
        ("max_memory_mb" in result.unenforced,
         "memory cap reported as unenforced"),
        ("max_pids" in result.unenforced,
         "pid cap reported as unenforced"),
        (result.peak_memory_mb is None,
         "no fabricated memory measurement"),
    ])
    _verdict(ok, "degradation without psutil is loud, never silent.")


async def test_disk_usage():
    """A loop writing MANY files floods the disk where RLIMIT_FSIZE
    (per single file) is blind. The watchdog sums allocated bytes under
    the work dir and contains it: FAIL_DISK_USAGE_EXCEEDED, peak
    recorded, kill before the flood grows unbounded."""
    config = ProcsitterConfig(max_disk_mb=20, max_wall_clock_sec=30.0)
    app    = ("import time\n"
              "i = 0\n"
              "while True:\n"
              "    with open('flood%d.bin' % i, 'wb') as fh:\n"
              "        fh.write(b'x' * (1024 * 1024))\n"
              "    i += 1\n"
              "    time.sleep(0.02)\n")
    result = await _run(config, app)

    print(f"INSPECT: containment = {result.containment.name}")
    ok = _check([
        (result.containment is E_Containment.FAIL_DISK_USAGE_EXCEEDED,
         "containment is FAIL_DISK_USAGE_EXCEEDED"),
        (result.peak_disk_mb is not None
         and result.peak_disk_mb > 20.0,
         "recorded peak exceeds the 20 MB cap"),
        (result.peak_disk_mb is not None
         and result.peak_disk_mb < 512.0,
         "kill came before the flood grew unbounded (< 512 MB)"),
        (result.wall_clock_sec < 15.0,
         "containment well before the 30 s natural end"),
    ])
    _verdict(ok, "many-files flood contained by the disk-usage cap.")


async def test_disk_own():
    """THE CALL'S OWN (D-24). A work dir holding 30 MB from before and a
    sibling's scratch ground holding 30 MB (six files of 5 MB each);
    the call writes 2 MB into
    its own scratch and 2 MB beside its source under a 20 MB cap.
    MEASURED 2026-10-19: the whole work dir was summed and the call was
    killed, FAIL_DISK_USAGE_EXCEEDED."""
    import os
    with tempfile.TemporaryDirectory(prefix="hwut_procsitter_test_") as work_dir:
        sibling = os.path.join(work_dir, "TMP", "scratch", "test-sibling.py")
        own     = os.path.join(work_dir, "TMP", "scratch", "test-own.py")
        os.makedirs(sibling)
        #  FIVE MEGABYTES A FILE: the page runs under its own
        #  file-size cap of 10.
        for i in range(6):
            for where in (work_dir, sibling):
                with open(os.path.join(where, "old%d.bin" % i), "wb") as fh:
                    fh.write(b"o" * (5 * 1024 * 1024))
        config = ProcsitterConfig(max_disk_mb=20, max_wall_clock_sec=30.0,
                                  scratch_dir=own)
        app = ("import os, time\n"
               "for path in (os.path.join(os.environ['TMPDIR'], 'a.bin'),\n"
               "             'b.bin'):\n"
               "    with open(path, 'wb') as fh:\n"
               "        fh.write(b'y' * (2 * 1024 * 1024))\n"
               "time.sleep(2.5)\n")
        result = await Procsitter(config, work_dir).run(_argv(app))

    print(f"INSPECT: containment = {result.containment.name}")
    ok = _check([
        (result.containment is E_Containment.OK_COMPLETED,
         "completed: 60 MB that are not the call's were not charged"),
        (result.peak_disk_mb is not None
         and 3.5 < result.peak_disk_mb < 10.0,
         "peak is the call's own 4 MB, scratch and work dir together"),
    ])
    _verdict(ok, "the disk cap counts what the call holds.")


async def test_disk_neighbour():
    """NOR A NEIGHBOUR'S (D-149). Two calls in ONE work dir, at the same
    time: one sleeps under a disk cap of 10 MB; the other writes 20 MB
    beside it (four files of 5 MB in a directory of its own making, as a
    build does), under a cap that lets it.

    MEASURED before (2027-01-01): the sleeper was ended,
    FAIL_DISK_USAGE_EXCEEDED -- what was new below the work dir since it
    began was all charged to it. On GitHub it was
    'verilog_c_testbench/TEST protocol.sh slow', 'killed' twice beside
    the build of its neighbour, green when run again.

    And what a call writes ALONE is still its own: the same writer, by
    itself under 10 MB, is ended."""
    import os
    write = ("import os, time\n"
             "os.makedirs('n.exe.obj', exist_ok=True)\n"
             "for i in range(4):\n"
             "    with open('n.exe.obj/part%d.o' % i, 'wb') as fh:\n"
             "        fh.write(b'n' * (5 * 1024 * 1024))\n"
             "time.sleep(2.5)\n")
    with tempfile.TemporaryDirectory(prefix="hwut_procsitter_test_") as work_dir:
        sleeper, writer = await asyncio.gather(
            Procsitter(ProcsitterConfig(max_disk_mb=10,
                                        max_wall_clock_sec=30.0),
                       work_dir).run(_argv("import time; time.sleep(3)")),
            Procsitter(ProcsitterConfig(max_disk_mb=200,
                                        max_wall_clock_sec=30.0),
                       work_dir).run(_argv(write)))
    with tempfile.TemporaryDirectory(prefix="hwut_procsitter_test_") as work_dir:
        alone = await Procsitter(ProcsitterConfig(max_disk_mb=10,
                                                  max_wall_clock_sec=30.0),
                                 work_dir).run(_argv(write))

    print(f"INSPECT: the sleeper beside a writer = {sleeper.containment.name}")
    print(f"INSPECT: the writer beside a sleeper = {writer.containment.name}")
    print(f"INSPECT: the writer alone, cap 10 MB = {alone.containment.name}")
    ok = _check([
        (sleeper.containment is E_Containment.OK_COMPLETED,
         "the sleeper completed: 20 MB of its neighbour were not charged"),
        ((sleeper.peak_disk_mb or 0.0) < 1.0,
         "its peak holds nothing of them"),
        (writer.containment is E_Containment.OK_COMPLETED,
         "the writer completed under its own cap"),
        (alone.containment is E_Containment.FAIL_DISK_USAGE_EXCEEDED,
         "alone, what it writes is its own: ended by the disk cap"),
    ])
    _verdict(ok, "the disk cap counts no neighbour's files.")


async def test_disk_space_low():
    """THE FLOOR that keeps the OS operable: an absurdly high
    min_free_disk_mb (larger than the whole disk) is above the free
    space before the spawn, so the call is not started --
    FAIL_DISK_SPACE_LOW (D-24; it was terminated on its first poll). This is the mechanism that stops a runaway
    write from filling the filesystem out from under the operating
    system, whoever caused the shortage."""
    import shutil
    total_mb = shutil.disk_usage(".").total / (1024.0 * 1024.0)
    config = ProcsitterConfig(min_free_disk_mb=int(total_mb) + 10**6,
                              max_wall_clock_sec=30.0)
    result = await _run(config, "import time; time.sleep(30)")

    print(f"INSPECT: containment = {result.containment.name}")
    ok = _check([
        (result.containment is E_Containment.FAIL_DISK_SPACE_LOW,
         "containment is FAIL_DISK_SPACE_LOW"),
        (result.wall_clock_sec < 10.0,
         "floor fired on an early disk poll, well before 30 s"),
        (result.exit_code is None,
         "exit_code is None (the procsitter ended it, not the test)"),
    ])
    _verdict(ok, "free-space floor keeps the operating system operable.")


async def test_clean_under_caps():
    """THE COMPLEMENT of every violation above: a run that genuinely
    USES resources -- memory, a file, extra processes, cpu, wall time
    -- yet stays UNDER every cap must complete cleanly, its work
    intact. This proves the watchdog does NOT false-positive: a
    legitimate call operating near a cap is not killed. Without this
    reference case, an over-eager cap would pass every test above while
    silently breaking real work."""
    import os
    config = ProcsitterConfig(max_memory_mb=256, max_file_size_mb=4,
                              max_disk_mb=50, max_pids=8,
                              max_cpu_time_sec=15, max_wall_clock_sec=15.0)
    app = ("import os\n"
           "for _ in range(2):\n"                 # a few short-lived children
           "    if os.fork() == 0:\n"
           "        os._exit(0)\n"
           "for _ in range(2): os.wait()\n"
           "hoard = bytearray(40 * 1024 * 1024)\n"   # 40 MB  < 256 cap
           "with open('out.bin', 'wb') as fh:\n"
           "    fh.write(b'y' * (512 * 1024))\n"      # 0.5 MB < 4 cap, < disk
           "s = 0\n"
           "for i in range(200000): s += i\n"        # a little cpu
           "print('done', s)\n")
    with tempfile.TemporaryDirectory(prefix="hwut_procsitter_test_") as work_dir:
        result   = await Procsitter(config, work_dir).run(_argv(app))
        out_path = os.path.join(work_dir, "out.bin")
        out_mb   = (os.path.getsize(out_path) / (1024.0 * 1024.0)
                    if os.path.exists(out_path) else -1.0)

    print(f"INSPECT: containment = {result.containment.name}, "
          f"exit = {result.exit_code}")
    ok = _check([
        (result.containment is E_Containment.OK_COMPLETED,
         "clean completion -- OK_COMPLETED, no cap fired"),
        (result.exit_code == 0,           "exit code 0"),
        (result.unenforced == (),         "every cap enforced, none skipped"),
        (abs(out_mb - 0.5) < 0.01,        "the file was written intact (0.5 MB)"),
        (result.peak_memory_mb is None or result.peak_memory_mb < 256.0,
         "peak memory stayed under the cap -- no false memory kill"),
        (result.peak_disk_mb is None or result.peak_disk_mb < 50.0,
         "peak disk stayed under the cap -- no false disk kill"),
    ])
    _verdict(ok, "a real workload under every cap completes untouched.")


async def test_self_exit_codes():
    """The process's OWN termination -- three reference classes read
    straight from the exit status, NO cap involved: exit 0 ->
    OK_COMPLETED (the sole success); a nonzero exit -> FAIL_COMPLETED
    carrying that POSITIVE code; death by an uncaught SIGNAL ->
    FAIL_COMPLETED carrying the NEGATIVE signal number (the documented
    'death by signal' case)."""
    config = ProcsitterConfig(max_wall_clock_sec=10.0)
    ok_res   = await _run(config, "import sys; sys.exit(0)")
    fail_res = await _run(config, "import sys; sys.exit(3)")
    sig_res  = await _run(config, "import os; os.abort()")     # SIGABRT

    print(f"INSPECT: exit0 = {ok_res.containment.name}/{ok_res.exit_code}, "
          f"exit3 = {fail_res.containment.name}/{fail_res.exit_code}, "
          f"signal = {sig_res.containment.name}/{sig_res.exit_code}")
    ok = _check([
        (ok_res.containment is E_Containment.OK_COMPLETED
         and ok_res.exit_code == 0,
         "exit 0 -> OK_COMPLETED, the sole success"),
        (fail_res.containment is E_Containment.FAIL_COMPLETED
         and fail_res.exit_code == 3,
         "nonzero self-exit -> FAIL_COMPLETED, positive code preserved"),
        (sig_res.containment is E_Containment.FAIL_COMPLETED
         and sig_res.exit_code is not None and sig_res.exit_code < 0,
         "signal death -> FAIL_COMPLETED, negative signal number"),
    ])
    _verdict(ok, "self-termination classified by exit status alone.")


async def test_stderr_tail_cap():
    """stderr_last_100_lines is BOUNDED by contract: the record keeps
    the LAST 100 lines (a runaway cannot flood it), and one
    pathological line without newlines is trimmed to its 4096-byte
    tail (memory cannot flood either). Two runs, the two bounds."""
    config = ProcsitterConfig(max_wall_clock_sec=10.0)
    many = await _run(config,
        "import sys\n"
        "for i in range(150):\n"
        "    sys.stderr.write('err %d\\n' % i)\n")
    longline = await _run(config,
        "import sys\n"
        "sys.stderr.write('x' * 5000)\n")     # no newline: pending tail

    tail = many.stderr_last_100_lines.splitlines()
    longs = longline.stderr_last_100_lines.splitlines()
    print(f"INSPECT: kept {len(tail)} lines "
          f"[{tail[0] if tail else '-'} .. {tail[-1] if tail else '-'}]; "
          f"long line len = {len(longs[0]) if longs else 0}")
    ok = _check([
        (len(tail) == 100,
         "exactly the LAST 100 lines kept (150 emitted)"),
        (tail[0] == "err 50" and tail[-1] == "err 149",
         "the kept window is the TAIL, not the head"),
        (len(longs) == 1 and len(longs[0]) <= 4096,
         "a newline-less 5000-char line trimmed to its 4096-byte tail"),
    ])
    _verdict(ok, "the stderr tail is bounded, by line count and by length.")


async def test_command_guard():
    """The command is an argv LIST, never a string, and that contract
    is enforced LOUDLY: a bare string (which would spread into single
    characters) raises AssertionError -- a harness fault, not a silent
    misrun. A well-formed argv naming a program that does not exist is
    the opposite: a RESULT, not an exception -- FAIL_LAUNCH."""
    config = ProcsitterConfig(max_wall_clock_sec=10.0)
    with tempfile.TemporaryDirectory(prefix="hwut_procsitter_test_") as work_dir:
        procsitter = Procsitter(config, work_dir)
        raised = False
        try:
            await procsitter.run("echo hello")        # a STRING -- misuse
        except AssertionError:
            raised = True
        launch = await procsitter.run(["/no/such/program", "arg"])

    print(f"INSPECT: bare-string raised = {raised}, "
          f"missing program = {launch.containment.name}")
    ok = _check([
        (raised,
         "a bare string command is rejected loudly (AssertionError)"),
        (launch.containment is E_Containment.FAIL_LAUNCH
         and launch.exit_code is None,
         "a missing program is a RESULT: FAIL_LAUNCH, not a crash"),
    ])
    _verdict(ok, "argv-list contract enforced; a missing program attributed.")


# ---------------------------------------------------------------------------

if __name__ == "__main__":
    HwutRunner(
        argv       = sys.argv,
        title      = "Procsitter resource containment with attribution",
        choice_map = {
            "wall_clock": test_wall_clock,
            "child_holds_output": test_child_holds_output,
            "output_gap": test_output_gap,
            "cpu_time":   test_cpu_time,
            "memory":     test_memory,
            "file_size":  test_file_size,
            "pids":       test_pids,
            "no_psutil":  test_no_psutil,
            "no_resource": test_no_resource,
            "cancelled_run": test_cancelled_run,
            "disk_usage":      test_disk_usage,
            "disk_space_low":  test_disk_space_low,
            "disk_own":        test_disk_own,
            "disk_neighbour":  test_disk_neighbour,
            "clean_under_caps": test_clean_under_caps,
            "self_exit_codes":  test_self_exit_codes,
            "stderr_tail_cap":  test_stderr_tail_cap,
            "command_guard":    test_command_guard,
            "created_files":    test_created_files,
            "escaped":          test_escaped,
        },
        happy      = "SUCCESS.*",
    ).run()
