#! /usr/bin/env python3
#
# @hwut {
#     title:      "Tier 1, the plain console report, over scripted streams"
#     choices {
#         allgreen { requirements: ["engine.display.flow_line", "engine.display.directories_roll_call"] }
#         badge    { requirements: ["engine.display.parallel_badge", "engine.display.two_modes"] }
#         empty    { requirements: ["engine.display.empty_selection_noted"] }
#         far-red  { requirements: ["engine.display.directories_roll_call"] }
#         fault    { requirements: ["engine.display.faults_shown"] }
#         frames   { requirements: ["engine.display.tiers"] }
#         mixed    { requirements: ["engine.display.flow_line", "engine.display.flow_elision", "engine.display.two_modes", "engine.display.reason_word", "engine.display.directories_roll_call", "engine.display.hints_by_category"] }
#         tiers    { requirements: ["engine.display.tiers"] }
#         untested { requirements: ["engine.display.results_ok_fail_untested"] }
#         unknown  { requirements: ["engine.display.stream_stability"] }
#         width    { requirements: ["engine.display.report_width"] }
#         words    { requirements: ["engine.display.phrase_table", "engine.display.reason_word", "engine.display.no_good_file_fails", "engine.display.stream_stability"] }
#     }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE TIER-1 RENDERER over SCRIPTED event streams -- lists of
         dicts through the receiver and the fold; no process runs. The
         'when' instants are SCRIPTED ISO instants, so the clock
         column is byte-exact and no wall clock enters a GOOD.

CHOICES: allgreen, mixed, words, fault, empty, unknown, tiers, width,
         frames, far-red, untested;

DESCRIPTION:

allgreen  a small tree, everything ok: the flow, the roll-call, no
          FAILURES block.

mixed     two directories, the end-to-end fixture's whole verdict set:
          [SKIP ] for the never-begun (missing dependency, not
          supported), the parallel count rising and falling over
          interleaved runs, phrases inline on the failing lines, the
          cause named, the closing blocks.

words     every report word the operations know, one failing line
          each -- the phrase table read end to end; a word the table
          does not know prints with its hyphens opened.

fault     faults at the tree and in a directory: never swallowed, in
          the flow and counted.

far-red   a directory that ended well on this host, and one of its four
          cases shown again, red, as a far host reported it (spec/63
          E-58): the roll-call tags the directory '[FAIL] 3/4'. A
          DIRECTORY IS '[OK]' ONLY WHERE EVERY CASE COUNTED FOR IT IS OK
          (D-50). MEASURED before: '[OK] 3/4' under 'RESULTS: 3 ok, 1
          fail'.

untested  NO RESULT HAS ONE MARK, THE WHY BEFORE IT (D-53): a case whose
          tool is not to be had, one that was told to stop, and a case
          refused; a directory none of whose cases came to a result.
          MEASURED before (main c6ba62bb): 'no-tool [SKIP]', '[SKIP]',
          '[REFUSED]', '[SKIP] 0/2'.

empty     a wish that selects nothing: the note, a directory of zero
          nodes, the roll-call of zeros.

unknown   the stability promise: an UNKNOWN KIND is ignored, an
          UNKNOWN VERDICT reads not-ok, a MISFIT event becomes a
          fault line and the stream walks on.

tiers     one failing stream under VERBOSE, QUIET and SILENT: what
          each adds or drops; SILENT writes nothing to stdout and the
          faults to stderr, prefixed and nicknamed.

frames    the frame scripts that did not end well (worded 2026-12-05):
          one line per script in the frame's order, 'all N runs' or 'k
          of N runs', '$ <command>' once; a stderr line all share said
          once, one a script's runs share under it, differing ones per
          run; past RUN_SHOWN_N, '... (+k)'. MEASURED before: one line
          per script run in completion order, the stderr line repeated
          on each (the vhdl demo: 58 lines).
______________________________________________________________________________
"""
import sys
from config import HwutRunner                                # noqa: F401

from hwut.engine.display.plain import E_Tier, render
from hwut.engine.operations.result import E_TestRunResult
from hwut.engine.protocol.vocabulary import event


WIDTH = 78


def banner(label):
    """RETURN: None. Section heading."""
    print()
    print("--- %s ---" % label)


def when(second):
    """
    RETURN: str, a scripted ISO-8601 instant, 'second' seconds into
            the stream -- deterministic, so the clock column is too.
    """
    return "2026-08-19T10:%02d:%02d+00:00" % divmod(second, 60)


def show(stream, tier=E_Tier.PLAIN):
    """
    RETURN: None. The stream rendered at width 78, transparent ink;
            stdout lines verbatim, stderr lines marked; the fold's
            closing word after.
    """
    out_list, error_list = [], []
    summary = render(stream, out_list.append, error_list.append,
                     width=WIDTH, colour_f=False, tier=tier)
    for line in out_list:   print(line)
    for line in error_list: print("stderr> %s" % line)
    print("[fold: good_f=%s fail_n=%s verdict_n=%d fault_n=%d]"
          % (summary.good_f, summary.fail_n, len(summary.verdict_db),
             len(summary.fault_tuple)))


def test_allgreen():
    """RETURN: None. Everything ok; no FAILURES block."""
    d = "suite/TEST"
    stream = [
        event("tree-begun", when(0), directory_list=[d]),
        event("dir-begun",  when(0), directory=d, task_n=2),
        event("frame",      when(0), directory=d, role="on_entry",
              good=True),
        event("run-begun",  when(2), directory=d, task="test-app.sh a",
              task_kind="TEST"),
        event("run-ended",  when(4), directory=d, task="test-app.sh a",
              task_kind="TEST", good=True, verdict="ok"),
        event("run-begun",  when(4), directory=d, task="test-ok.sh",
              task_kind="TEST"),
        event("run-ended",  when(5), directory=d, task="test-ok.sh",
              task_kind="TEST", good=True, verdict="ok"),
        event("frame",      when(5), directory=d, role="on_exit",
              good=True),
        event("dir-done",   when(5), directory=d, good=True,
              fail_db={}),
        event("tree-done",  when(5), good=True, fail_n=0),
        None,
    ]
    banner("all green")
    show(stream)


def _mixed_stream():
    """
    RETURN: list, the end-to-end fixture's verdict set as a scripted
            stream, a second directory after it -- interleaved starts,
            every failure flavour, the walk order of the wire.
    """
    d1, d2 = "time-stamping-pio-tests/TEST", "compare/TEST"
    return [
        event("tree-begun", when(0), directory_list=[d1, d2]),
        event("fault",      when(0), directory=d1,
              text="hwut.conf:1:7: DIRECTORY: 'dependency' names "
                   "'required.dat', which this directory does not "
                   "offer"),
        event("dir-begun",  when(0), directory=d1, task_n=16),
        event("run-ended",  when(1), directory=d1, task="test-m.sh",
              task_kind="TEST", good=False, verdict="misdep"),
        event("frame",      when(1), directory=d1, role="on_entry",
              good=True),
        event("run-begun",  when(1), directory=d1,
              task="build[make test-built.c]", task_kind="BUILD"),
        event("run-ended",  when(3), directory=d1,
              task="build[make test-built.c]", task_kind="BUILD",
              good=False, verdict="build-failed",
              report="build-failed"),
        event("run-ended",  when(3), directory=d1, task="test-built.c",
              task_kind="TEST", good=False, verdict="unsupported",
              cause="build[make test-built.c]"),
        event("run-begun",  when(3), directory=d1, task="test-app.sh a",
              task_kind="TEST"),
        event("run-begun",  when(4), directory=d1, task="test-app.sh b",
              task_kind="TEST"),
        event("run-ended",  when(5), directory=d1, task="test-app.sh a",
              task_kind="TEST", good=True, verdict="ok"),
        event("run-begun",  when(5), directory=d1, task="test-cut.sh",
              task_kind="TEST"),
        event("run-ended",  when(6), directory=d1, task="test-app.sh b",
              task_kind="TEST", good=True, verdict="ok"),
        event("run-ended",  when(7), directory=d1, task="test-cut.sh",
              task_kind="TEST", good=False, verdict="test-failed",
              report="terminated-without-hwut-end"),
        event("run-begun",  when(7), directory=d1, task="test-dead.sh x",
              task_kind="TEST"),
        event("run-ended",  when(8), directory=d1, task="test-dead.sh x",
              task_kind="TEST", good=False, verdict="test-failed",
              report="test-app-contained"),
        event("run-begun",  when(8), directory=d1, task="test-diff.sh",
              task_kind="TEST"),
        event("run-ended",  when(9), directory=d1, task="test-diff.sh",
              task_kind="TEST", good=False, verdict="test-failed",
              report="not-equivalent-with-nominal"),
        event("run-begun",  when(9), directory=d1, task="test-ok.sh",
              task_kind="TEST"),
        event("run-ended",  when(10), directory=d1, task="test-ok.sh",
              task_kind="TEST", good=True, verdict="ok"),
        event("frame",      when(10), directory=d1, role="on_exit",
              good=True),
        #  'by_case', as the orchestrator says it: 'test-built.c' is red
        #  for the failed build, which is counted by it (D-141).
        event("dir-done",   when(10), directory=d1, good=False,
              fail_db={"test-m.sh": "MISDEP"},
              by_case=["build[make test-built.c]"]),
        event("dir-begun",  when(10), directory=d2, task_n=1),
        event("frame",      when(10), directory=d2, role="on_entry",
              good=True),
        event("run-begun",  when(11), directory=d2,
              task="test-region.py nested", task_kind="TEST"),
        event("run-ended",  when(12), directory=d2,
              task="test-region.py nested", task_kind="TEST",
              good=True, verdict="ok"),
        event("frame",      when(12), directory=d2, role="on_exit",
              good=True),
        event("dir-done",   when(12), directory=d2, good=True,
              fail_db={}),
        event("tree-done",  when(12), good=False, fail_n=6),
        None,
    ]


def test_mixed():
    """RETURN: None. The whole verdict set, two directories."""
    banner("the mixed tree")
    show(_mixed_stream())


def test_words():
    """RETURN: None. Every report word, one failing line each; one
    word nobody taught, hyphens opened."""
    d = "suite/TEST"
    stream = [event("tree-begun", when(0), directory_list=[d]),
              event("dir-begun",  when(0), directory=d, task_n=1)]
    second = 0
    word_list = [member.value for member in E_TestRunResult
                 if member is not E_TestRunResult.OK]
    word_list.append("a-token-nobody-taught")
    for index, word in enumerate(word_list):
        node    = "test-%02d.sh" % index
        second += 1
        stream.append(event("run-begun", when(second), directory=d,
                            task=node, task_kind="TEST"))
        stream.append(event("run-ended", when(second), directory=d,
                            task=node, task_kind="TEST", good=False,
                            verdict="test-failed", report=word))
    stream.append(event("dir-done",  when(second), directory=d,
                        good=False, fail_db={}))
    stream.append(event("tree-done", when(second), good=False,
                        fail_n=len(word_list)))
    stream.append(None)
    banner("every report word")
    show(stream)


def test_fault():
    """RETURN: None. Faults at the tree and in a directory."""
    d = "suite/TEST"
    stream = [
        event("tree-begun", when(0), directory_list=[d]),
        event("fault",      when(0), directory=".",
              text="the task file names 'gone/', which is not there"),
        event("dir-begun",  when(0), directory=d, task_n=1),
        event("run-begun",  when(1), directory=d, task="test-ok.sh",
              task_kind="TEST"),
        event("run-ended",  when(2), directory=d, task="test-ok.sh",
              task_kind="TEST", good=True, verdict="ok"),
        event("fault",      when(2), directory=d,
              text="OSError: the directory vanished mid-walk"),
        event("dir-done",   when(2), directory=d, good=False,
              fail_db={}),
        event("tree-done",  when(2), good=False, fail_n=0),
        None,
    ]
    banner("faults, never swallowed")
    show(stream)


def test_far_red():
    """RETURN: None. Four cases end ok and the directory ends well; then
    one of them is shown again, failed, as a far host reported it."""
    d = "one/TEST"
    name_list = ["test-a.sh", "test-b.sh", "test-c.sh", "test-d.sh"]
    stream = [event("tree-begun", when(0), directory_list=[d]),
              event("dir-begun",  when(0), directory=d, task_n=4)]
    for i, name in enumerate(name_list):
        stream += [event("run-begun", when(i), directory=d, task=name,
                         task_kind="TEST"),
                   event("run-ended", when(i + 1), directory=d, task=name,
                         task_kind="TEST", good=True, verdict="ok")]
    stream += [
        event("dir-done",  when(5), directory=d, good=True, fail_db={}),
        event("run-begun", when(6), directory=d, task="test-c.sh",
              task_kind="TEST"),
        event("run-ended", when(6), directory=d, task="test-c.sh",
              task_kind="TEST", good=False, verdict="test-failed",
              report="not-equivalent-with-nominal"),
        event("tree-done", when(6), good=False, fail_n=1),
        None,
    ]
    banner("a case of a directory that ended well, shown again red")
    show(stream)


def test_untested():
    """RETURN: None. Two cases end without a result, with and without a
    word; a third, of another directory, is refused."""
    d, e = "one/TEST", "two/TEST"
    stream = [event("tree-begun", when(0), directory_list=[d, e]),
              event("dir-begun",  when(0), directory=d, task_n=2)]
    for name, field_db in (("test-a.sh", {"report": "tool-not-provided"}),
                           ("test-b.sh", {})):
        stream += [event("run-begun", when(1), directory=d, task=name,
                         task_kind="TEST"),
                   event("run-ended", when(2), directory=d, task=name,
                         task_kind="TEST", good=False, verdict="skipped",
                         skipped=True, **field_db)]
    stream += [
        event("dir-done",   when(3), directory=d, good=True, fail_db={}),
        event("dir-begun",  when(3), directory=e, task_n=1),
        event("refused",    when(3), directory=e, task="test-c.sh x",
              text="nothing promises 'rig' => name it in 'toolbox.conf'"),
        event("run-begun",  when(3), directory=e, task="test-d.sh",
              task_kind="TEST"),
        event("run-ended",  when(4), directory=e, task="test-d.sh",
              task_kind="TEST", good=True, verdict="ok"),
        event("dir-done",   when(4), directory=e, good=True, fail_db={}),
        event("tree-done",  when(4), good=True, fail_n=0, untested_n=2),
        None,
    ]
    banner("no result: one mark, the why before it")
    show(stream)


def test_empty():
    """RETURN: None. A wish that selects nothing."""
    d = "suite/TEST"
    stream = [
        event("tree-begun", when(0), directory_list=[d]),
        event("report",     when(0), directory=d,
              text="the selection is empty: no test case answers "
                   "the wish"),
        event("dir-begun",  when(0), directory=d, task_n=0),
        event("dir-done",   when(0), directory=d, good=True,
              fail_db={}),
        event("tree-done",  when(0), good=True, fail_n=0),
        None,
    ]
    banner("an empty selection")
    show(stream)


def test_unknown():
    """RETURN: None. The stability promise on display."""
    d = "suite/TEST"
    stream = [
        event("tree-begun", when(0), directory_list=[d]),
        event("dir-begun",  when(0), directory=d, task_n=2),
        {"format": 99, "kind": "telemetry", "when": when(1),
         "payload": "an event kind of a NEWER wire"},
        event("run-begun",  when(1), directory=d, task="test-q.sh",
              task_kind="TEST"),
        event("run-ended",  when(2), directory=d, task="test-q.sh",
              task_kind="TEST", good=False, verdict="quarantined"),
        {"format": 1, "kind": "run-ended", "when": when(2),
         "directory": d, "task": "test-r.sh", "task_kind": "TEST",
         "good": True},
        event("dir-done",   when(2), directory=d, good=False,
              fail_db={}),
        event("tree-done",  when(2), good=False, fail_n=1),
        None,
    ]
    banner("unknown kind ignored; unknown verdict reads not-ok; "
           "a misfit is a fault")
    show(stream)


def test_tiers():
    """RETURN: None. VERBOSE adds the swallowed; QUIET drops the flow;
    SILENT drops stdout and keeps the fault on stderr."""
    d = "suite/TEST"
    stream = [
        event("tree-begun", when(0), directory_list=[d]),
        event("fault",      when(0), directory=d,
              text="hwut.conf:2:3: DIRECTORY: a broken statement"),
        event("dir-begun",  when(0), directory=d, task_n=2),
        event("frame",      when(0), directory=d, role="on_entry",
              good=True),
        event("run-begun",  when(1), directory=d, task="test-a.sh",
              task_kind="TEST"),
        event("run-ended",  when(2), directory=d, task="test-a.sh",
              task_kind="TEST", good=True, verdict="ok"),
        event("run-begun",  when(2), directory=d, task="test-b.sh",
              task_kind="TEST"),
        event("run-ended",  when(3), directory=d, task="test-b.sh",
              task_kind="TEST", good=False, verdict="test-failed",
              report="test-app-stalled"),
        event("frame",      when(3), directory=d, role="on_exit",
              good=False),
        event("dir-done",   when(3), directory=d, good=False,
              fail_db={}),
        event("tree-done",  when(3), good=False, fail_n=2),
        None,
    ]
    banner("VERBOSE")
    show(list(stream), tier=E_Tier.VERBOSE)
    banner("QUIET")
    show(list(stream), tier=E_Tier.QUIET)
    banner("SILENT")
    show(list(stream), tier=E_Tier.SILENT)


def test_width():
    """RETURN: None. THE WIDTH THE FILL AIMS AT (D-19). A captured or
               piped report is 78 wide whatever the screen says, which
               is what a nominal needs (O-30). Where a terminal
               listens, its OWN width is asked -- 'COLUMNS' first,
               where the user states one, then the device -- held
               between 40 and 120: a line drawn across 200 columns
               stops joining the name to the verdict.
    """
    import os
    from hwut.engine.display.console import console_width
    size_of = lambda n: (lambda: os.terminal_size((n, 50)))
    case_list = [("piped, screen says 200",  {"COLUMNS": "200"}, False, size_of(200)),
                 ("terminal, COLUMNS 100",   {"COLUMNS": "100"}, True,  size_of(200)),
                 ("terminal, COLUMNS 9999",  {"COLUMNS": "9999"}, True, size_of(80)),
                 ("terminal, COLUMNS 10",    {"COLUMNS": "10"},  True,  size_of(80)),
                 ("terminal asked, 90",      {},                 True,  size_of(90)),
                 ("terminal asked, 200",     {},                 True,  size_of(200)),
                 ("terminal answers 0",      {},                 True,  size_of(0)),
                 ("no device to ask",        {},                 True,
                  lambda: (_ for _ in ()).throw(OSError()))]
    for label, environ, tty_f, size in case_list:
        print("    %-24s %3d" % (label, console_width(environ, tty_f, size)))


def test_badge():
    """RETURN: None. The parallelism rides on EVERY flow line, after
               the verdict column, as '||n' -- and the badge says which
               MODE the reader is in (D-15).

               NORMAL: 'START' at every launch, 'END  ' at every
               termination, '||n' counted UPON PRINT. A START counts
               ITSELF -- it has just opened; a closing line does NOT
               (D-18), so 'END' says what stands open after this run
               closed, down to '||0' on the last line. The ladder
               rises and falls, and a reader can count the open
               STARTs above and get the number.

               --brief: no launch announced, one 'DONE ' per run, and
               '||n' from the LAUNCHER -- there is no screen count to
               take when nothing is announced."""
    from hwut.engine.display.plain import CPlainFlow
    from hwut.engine.display.word import CInk

    def flow(brief_f):
        out = []
        f = CPlainFlow(write=out.append, width=WIDTH, ink=CInk(False),
                       brief_f=brief_f)
        f.on_tree_begun(when(0), ["suite/TEST"])
        for i, name in enumerate("abcd"):
            f.on_run_begun(when(1 + i), "suite/TEST",
                           "test-%s.sh" % name, "RUN")
        for name, good_f in (("b", True), ("a", False), ("c", True),
                             ("d", True)):
            f.on_run_ended(when(6), "suite/TEST", "test-%s.sh" % name,
                           "RUN", good_f, "ok" if good_f else "fail")
        #  A RUN ALONE, so that '||1' is seen to be meaningful and
        #  '||0' is seen to be impossible.
        f.on_run_begun(when(10), "suite/TEST", "test-e.sh", "RUN")
        f.on_run_ended(when(11), "suite/TEST", "test-e.sh", "RUN",
                       True, "ok")
        for line in out: print(line)

    banner("NORMAL: every launch a START, every end an END")
    flow(False)
    banner("--brief: one DONE per run, the launcher's count")
    flow(True)


def test_frames():
    """RETURN: None. The frame note's lines, three directories."""
    from hwut.engine.display.plain import frame_note_line_list
    gone = 'exited 1 -- cannot load entity "fixture"'
    banner("every script fails alike: the vhdl demo's case")
    note_list = [("on_exit", gone, "./fixture.exe close"),
                 ("on_entry", gone, "make -s fixture.exe && ./fixture.exe open")]
    for i in range(28):
        note_list += [("on_after_test of t-%02i.vhd" % i, gone,
                       "./fixture.exe check after $HWUT_TEST"),
                      ("on_before_test of t-%02i.vhd" % i, gone,
                       "./fixture.exe check before $HWUT_TEST")]
    for line in frame_note_line_list(note_list, 28): print(line)
    banner("some runs, a stderr line the script's runs share")
    note_list = [("on_after_test of t-%02i.vhd" % i, "exited 1 -- locked",
                  "./fixture.exe check after") for i in (9, 3, 11, 0, 1, 2,
                                                         4, 5, 6, 7)]
    note_list += [("on_entry", "exited 2", "false")]
    for line in frame_note_line_list(note_list, 28): print(line)
    banner("differing stderr lines, a capped script, no command")
    note_list = [("on_before_test of b.sh y", "exited 1 -- no y", "chk"),
                 ("on_before_test of a.sh x", "exited 1 -- no x", "chk"),
                 ("on_entry", "ended: wall clock exceeded", "sleep 5"),
                 ("on_exit", "failed", "")]
    for line in frame_note_line_list(note_list, 4): print(line)


if __name__ == "__main__":
    HwutRunner(sys.argv,
               "Tier 1, the plain console report, over scripted "
               "streams;", {
        "allgreen": test_allgreen,
        "mixed":    test_mixed,
        "words":    test_words,
        "fault":    test_fault,
        "empty":    test_empty,
        "far-red":  test_far_red,
        "untested": test_untested,
        "unknown":  test_unknown,
        "tiers":    test_tiers,
        "badge":    test_badge,
        "width":    test_width,
        "frames":   test_frames,
    }).run()
