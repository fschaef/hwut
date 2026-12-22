#! /usr/bin/env python3
#
# @hwut {
#     title:      "End to end: the wire over real processes"
#     choices {
#         book    { requirements: ["engine.orchestrator.run.directory_lock"] }
#         chunk   { requirements: ["engine.orchestrator.run.real_processes"] }
#         frame   { requirements: ["engine.orchestrator.run.frame_per_directory"] }
#         nostore { requirements: ["engine.orchestrator.run.store_knob"] }
#         stream  { requirements: ["engine.orchestrator.run.report_stream", "engine.orchestrator.run.faults_in_stream", "engine.orchestrator.run.failures_as_verdicts", "engine.orchestrator.run.finer_report_word", "engine.orchestrator.run.summary_fold", "engine.orchestrator.run.parameters_reach_owners", "engine.orchestrator.run.real_processes"] }
#     }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: END TO END -- 'orchestrator(root, wish, ...)' over the REAL
         dispatcher: real bash processes under procsitter, a real make,
         a real pype filter; the report stream held against the
         vocabulary, byte for byte.

The FIXTURE TREE provokes every verdict the wire knows:

    test-ok.sh          matches its GOOD                -> ok
    test-diff.sh        differs from its GOOD           -> test-failed
                                                           + report
    test-built.c  make  Makefile target broken          -> build-failed
        + its test      never dispatched                -> unsupported,
                                                           cause named
    test-noise.sh       noisy stdout, pype strips it    -> ok IFF the
                        pype RAN (the verdict is the proof); the
                        FILTER emits '<hwut-end>' at its end -- the
                        pype owns the token (R-70 t-6)
    test-tol.sh         prints a number the GOOD states  -> ok IFF the
                        differently; header states           stated
                        'numeric: 0.01'                     tolerance
                                                             REACHED
                                                             compare
    test-same.sh        two choices, header 'same: true' -> ok IFF ONE
                        -- one blessed nominal for both      nominal
                                                             serves both
    test-mark.sh        emits '<hwut-end>' itself; GOOD  -> ok -- a
                        participates                       renovated
                                                           plain test
    test-cut.sh         GOOD participates, the app       -> test-failed,
                        exits without the token            report
                                                           terminated-
                                                           without-
                                                           hwut-end
    test-m.sh           depends on a file that is not   -> misdep
                        there
    test-app.sh         INTERACTIVE, choices a and b:      one SESSION
                        the standing process serves both   + ok per
                        over the stdin/stdout protocol     choice
    test-dead.sh        INTERACTIVE, dies before the    -> test-failed,
                        protocol; its choice never runs    report names
                                                           the fall

CHOICES: stream, frame, nostore, book, chunk;

DESCRIPTION:

stream   the whole fixture under one wish: the full event stream as
         JSON lines, then the fold. Deterministic: stated clock,
         worker bound 1, root-relative paths.

frame    'on_entry' fails: said as a FRAME event ('exited 1'), the
         cases run all the same, 'on_exit' runs (services E-158, D-19).

nostore  the store knob (n-1): record=False -- the same run, and the
         store holds NO candidate afterwards; record=None (default)
         stores every subject beside its freshness sidecar.

book     THE BOOK AND THE LOCK ARE THE ORCHESTRATOR'S (spec/49 W-2,
         U-37): a dispatcher handed the directory's bookkeeper takes
         no lock and leaves the book untouched after a run -- it
         answers a record, and booking that record writes the row and
         says the register's NOTE; a dispatcher made without one keeps
         lock and book, as before; and after the orchestrator's own
         run every case stands in the book and the directory can be
         held again.

chunk    A DISPATCHER PER CHUNK over the real machinery (spec/49 W-3):
         the directory's workshop answers a dispatcher of its own for
         each chunk -- the ready-made RunScriptDispatcher for a FRAME
         task, a CChunkDispatcher else -- and each answers its task as
         a CRecord: a frame script that fails says how it ended, a
         test says verdict and report.
______________________________________________________________________________
"""
import asyncio
import json
import re
import os
import sys
import tempfile
from config import HwutRunner                                # noqa: F401

from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.engine.orchestrator.plan.wish import Wish
from hwut.support.test_writing.python.script_runner import tree_boundary  # noqa: E402
from hwut.engine.orchestrator.run.orchestrate import (orchestrate,
                                                      orchestrator)
from hwut.engine.orchestrator.run.dispatcher import \
                                             test_run_dispatcher_factory
from hwut.engine.protocol.summary import fold


def banner(label):
    """RETURN: None. Section heading."""
    print()
    print("--- %s ---" % label)


def fixture(entry_command="true"):
    """
    RETURN: str, the root of the fixture tree described above, for the
            caller to remove. 'entry_command' is what 'on_entry' runs.
    """
    root = tempfile.mkdtemp(prefix="hwut_e2e_")
    #  THE TREE'S BOUNDARY: the climb stops here; a tree without
    #  a 'HWUT_ROOT/setup.conf' above it is refused.
    tree_boundary(root)
    test = os.path.join(root, "suite", "TEST")
    good = os.path.join(test, "GOOD")
    os.makedirs(good)

    def put(directory, name, content, executable=False):
        path = os.path.join(directory, name)
        with open(path, "w") as fh: fh.write(content)
        if executable: os.chmod(path, 0o755)

    put(test, "hwut.conf",
        'hwut {\n'
        '    ignore:   ["Makefile", "strip_noise.py"]\n'
        '    on_entry: "$(%s)"\n'
        '    on_exit:  "$(true)"\n'
        '    dependency { "test-m.sh": ["required.dat"] }\n'
        '}\n' % entry_command)
    put(test, "test-ok.sh",
        '#!/bin/bash\n'
        '# @hwut { title: "Ok" }\n'
        'echo "steady line"\n'
        'echo "<hwut-end>"\n', executable=True)
    put(good, "test-ok.sh.txt",    "steady line\n<hwut-end>\n")
    put(test, "test-diff.sh",
        '#!/bin/bash\n'
        '# @hwut { title: "Diff" }\n'
        'echo "what the run says"\n'
        'echo "<hwut-end>"\n', executable=True)
    put(good, "test-diff.sh.txt",  "what the GOOD expects\n<hwut-end>\n")
    put(test, "test-built.c",
        '/* @hwut { title: "Built"\n'
        '          build { framework: "make",'
        '                 target: "app" } } */\n')
    put(test, "Makefile",
        'app:\n\tfalse\n')
    #  ACCEPTED (E-41): the gate admits by the nominal; the built and
    #  the misdep tests need one to be RUN at all.
    put(good, "test-built.c.txt", "")
    put(good, "test-m.sh.txt",    "<hwut-end>\n")
    put(test, "test-noise.sh",
        '#!/bin/bash\n'
        '# @hwut { title: "Noise"\n'
        '#        pype:  "python3 strip_noise.py" }\n'
        'echo "NOISE-1234 kept line"\n', executable=True)
    put(test, "strip_noise.py",
        'import re, sys\n'
        'for line in sys.stdin:\n'
        '    sys.stdout.write(re.sub(r"NOISE-\\d+ ", "", line))\n'
        'print("<hwut-end>")   # the pype owns the token (R-70 t-6)\n')
    put(good, "test-noise.sh.txt", "kept line\n<hwut-end>\n")
    put(test, "test-app.sh",
        '#!/bin/bash\n'
        '# @hwut { title: "App", interactive: true\n'
        '#        choices: ["a", "b"] }\n'
        'while read cmd token out err; do\n'
        '    [ "$cmd" = run ] || continue\n'
        '    printf "choice %s served\\n<hwut-end>\\n" "$token" > "$out"\n'
        '    : > "$err"\n'
        '    echo "done $token 0"\n'
        'done\n'
        'echo bye\n', executable=True)
    put(good, "test-app.sh--a.txt", "choice a served\n<hwut-end>\n")
    put(good, "test-app.sh--b.txt", "choice b served\n<hwut-end>\n")
    put(test, "test-dead.sh",
        '#!/bin/bash\n'
        '# @hwut { title: "Dead", interactive: true\n'
        '#        choices: ["x"] }\n'
        'exit 7\n', executable=True)
    put(good, "test-dead.sh--x.txt", "never\n<hwut-end>\n")
    put(test, "test-m.sh",
        '#!/bin/bash\n'
        '# @hwut { title: "Misdep" }\n'
        'echo never\n'
        'echo "<hwut-end>"\n', executable=True)
    put(test, "test-tol.sh",
        '#!/bin/bash\n'
        '# @hwut { title:   "Tolerance"\n'
        '#        tolerance { numeric_ratio: 0.01 } }\n'
        'echo "value 100.4"\n'
        'echo "<hwut-end>"\n', executable=True)
    put(good, "test-tol.sh.txt", "value 100.0\n<hwut-end>\n")
    put(test, "test-same.sh",
        '#!/bin/bash\n'
        '# @hwut { title:   "Same"\n'
        '#        same:    true\n'
        '#        choices: ["a", "b"] }\n'
        'echo "one behaviour for every choice"\n'
        'echo "<hwut-end>"\n', executable=True)
    put(good, "test-same.sh.txt",
        "one behaviour for every choice\n<hwut-end>\n")
    put(test, "test-mark.sh",
        '#!/bin/bash\n'
        '# @hwut { title: "Mark" }\n'
        'echo "renovated line"\n'
        'echo "<hwut-end>"\n', executable=True)
    put(good, "test-mark.sh.txt", "renovated line\n<hwut-end>\n")
    put(test, "test-cut.sh",
        '#!/bin/bash\n'
        '# @hwut { title: "Cut" }\n'
        'echo "renovated line"\n', executable=True)
    put(good, "test-cut.sh.txt",  "renovated line\n<hwut-end>\n")
    return root


def run(root, record=None):
    """
    RETURN: list[dict|None], the whole stream of one run over the REAL
            dispatcher, the closing 'None' included.
    """
    count = [0]
    def clock():
        count[0] += 1
        return "T%02d" % count[0]

    async def main():
        queue = orchestrator(root, Wish(),
                             test_run_dispatcher_factory(record=record),
                             worker_max_n=1, clock=clock)
        event_list = []
        while True:
            item = await queue.get()
            event_list.append(item)
            if item is None: return event_list
    return asyncio.run(main())


def show(event_list):
    """RETURN: None. Every event as one sorted JSON line -- a build's
    'detail' with its line masked: the words are make's, which differ
    between versions; that a detail names the log is hwut's (operations
    O-38)."""
    for item in event_list:
        if item is None:
            print("    None")
            continue
        if "detail" in item and str(item["detail"]).endswith(".log)"):
            item = dict(item, detail=re.sub(r"^.* \((TMP/[^)]*)\)$",
                                            r"<the build's line> (\1)",
                                            item["detail"]))
        print("    %s" % json.dumps(item, sort_keys=True))


def test_stream():
    """RETURN: None. The whole wire over real processes."""
    root = fixture()
    try:
        event_list = run(root)
        banner("the stream")
        show(event_list)
        summary = fold(event_list)
        banner("folded")
        print("    good_f=%s fail_n=%s" % (summary.good_f,
                                           summary.fail_n))
        for key in sorted(summary.failure_db()):
            cause = summary.cause_db.get(key)
            text = "    FAILED %-28s %s" % ("%s %s" % key,
                                            summary.failure_db()[key])
            if cause: text += "  <= %s" % cause
            print(text)
    finally:
        remove_tree(root, ignore_errors=True)


def test_frame():
    """RETURN: None. A broken 'on_entry': said, and the cases run (E-158)."""
    root = fixture(entry_command="false")
    try:
        event_list = run(root)
        banner("the stream")
        show(event_list)
    finally:
        remove_tree(root, ignore_errors=True)


def test_nostore():
    """RETURN: None. The store knob, both positions."""
    def candidate_count(root):
        store_dir = os.path.join(root, "suite", "TEST")
        count = 0
        for base, _dirs, files in os.walk(store_dir):
            #  A CANDIDATE STANDS IN 'OUT/' AS '<key>.txt' -- the
            #  nominal's own spelling; only the directory tells them
            #  apart, so count under 'OUT/' and nowhere else.
            count += sum(1 for name in files
                         if base == os.path.join(store_dir, "OUT")
                         and name.endswith((".txt",)))
        return count

    banner("record=False: the store stays empty")
    root = fixture()
    try:
        run(root, record=False)
        print("    candidates after the run: %d" % candidate_count(root))
    finally:
        remove_tree(root, ignore_errors=True)

    banner("record default: every subject stored, sidecar beside it")
    root = fixture()
    try:
        run(root)
        n_candidate = candidate_count(root)
        n_sidecar   = 0
        for base, _dirs, files in os.walk(os.path.join(root, "suite")):
            n_sidecar += sum(1 for name in files
                             if name.endswith(".when"))
        print("    candidates: %d   freshness sidecars: %d"
              % (n_candidate, n_sidecar))
    finally:
        remove_tree(root, ignore_errors=True)


def test_book():
    """RETURN: None. THE BOOK AND THE LOCK ARE THE ORCHESTRATOR'S
    (spec/49 cut W-2; U-37): the dispatcher handed a bookkeeper takes no
    lock and writes no book -- it answers a record, and whoever keeps
    the book books from it.
    MEASURED before (07afff0 + W-1): the dispatcher took the directory
    lock at construction and 'run_test' wrote the book's row itself;
    'record_of' did not exist."""
    from hwut.engine.bookkeeper.api import DirectoryBusy

    root = fixture()
    try:
        factory   = test_run_dispatcher_factory()
        tree_plan = orchestrate(root, Wish())
        entry     = [entry for entry in tree_plan
                     if entry.directory == "suite/TEST"][0]
        path      = os.path.join(root, "suite", "TEST")
        node_db   = {node.name(): node for node in entry.plan}

        def row(bookkeeper, name):
            found = bookkeeper.result(name, None)
            if found is None: return "none"
            return "%s, %s" % (found["verdict"].value, found["report"])

        banner("the factory offers the directory's bookkeeper")
        print("    bookkeeper_of: %s" % hasattr(factory, "bookkeeper_of"))
        bookkeeper = factory.bookkeeper_of(path, entry)

        banner("a dispatcher HANDED the bookkeeper: no lock, no book")
        dispatcher = factory(path, entry, bookkeeper=bookkeeper)
        print("    holds a lock:          %s" % (dispatcher.lock is not None))

        async def one(name):
            verdict = await dispatcher.run_test(node_db[name])
            await dispatcher.close()
            return verdict

        for name in ("test-ok.sh", "test-diff.sh"):
            dispatcher = factory(path, entry, bookkeeper=bookkeeper)
            verdict = asyncio.run(one(name))
            record  = dispatcher.record_of(name)
            print("    %s" % name)
            print("        verdict %s; the book's row after the run: %s"
                  % (verdict, row(bookkeeper, name)))
            print("        record: good_f=%s report=%s test=%s choice=%s "
                  "subjects=%s"
                  % (record.good_f, record.report, record.test,
                     record.choice, sorted(record.out_db or ())))
            notice = record.booking(bookkeeper)
            print("        booked by the holder: row %s; note: %s"
                  % (row(bookkeeper, name),
                     None if notice is None else notice.split(":")[0]))

        banner("a dispatcher made WITHOUT a bookkeeper keeps both, as before")
        dispatcher = factory(path, entry)
        print("    holds a lock:          %s" % (dispatcher.lock is not None))
        verdict = asyncio.run(one("test-mark.sh"))
        print("    test-mark.sh: verdict %s; the book's row after the run: %s; "
              "a record to book: %s"
              % (verdict, row(bookkeeper, "test-mark.sh"),
                 dispatcher.record_of("test-mark.sh") is not None))

        banner("the orchestrator's run: every case booked, the lock let go")
        event_list = run(root)
        print("    events: %d, faults: %d"
              % (len(event_list) - 1,
                 sum(1 for item in event_list
                     if item and item["kind"] == "fault")))
        for name in ("test-ok.sh", "test-diff.sh", "test-cut.sh",
                     "test-tol.sh"):
            print("    %-14s %s" % (name, row(bookkeeper, name)))
        try:
            lock = bookkeeper.held()
            lock.__enter__()
            lock.__exit__(None, None, None)
            print("    the directory can be held again: True")
        except DirectoryBusy as error:
            print("    STILL HELD: %s" % error)
    finally:
        remove_tree(root, ignore_errors=True)


def test_chunk():
    """RETURN: None. The dispatchers the workshop makes per chunk, and
    the records they answer."""
    from hwut.engine.orchestrator.plan.form import CTask

    root = fixture()
    try:
        factory   = test_run_dispatcher_factory()
        tree_plan = orchestrate(root, Wish())
        entry     = [entry for entry in tree_plan
                     if entry.directory == "suite/TEST"][0]
        path      = os.path.join(root, "suite", "TEST")
        node_db   = {node.name(): node for node in entry.plan}
        workshop  = factory(path, entry,
                            bookkeeper=factory.bookkeeper_of(path, entry))

        async def one(node):
            dispatcher = workshop.for_chunk((node,))
            record_list = [record async for record
                           in dispatcher.run((node,))]
            return dispatcher, record_list

        async def all_of():
            answer = []
            for node in (CTask.frame("suite/TEST", "on_entry", "$(true)"),
                         CTask.frame("suite/TEST", "on_exit",
                                         "$(sh -c 'exit 3')"),
                         node_db["test-ok.sh"],
                         node_db["test-diff.sh"]):
                answer.append((node,) + await one(node))
            await workshop.close()
            return answer

        banner("one dispatcher per chunk, one record per task")
        seen = []
        for node, dispatcher, record_list in asyncio.run(all_of()):
            seen.append(dispatcher)
            print("    %-6s %-13s by %s"
                  % (node.kind.name, node.name(),
                     type(dispatcher).__name__))
            for record in record_list:
                print("        record: name=%s good_f=%s report=%s "
                      "exit=%s booking=%s"
                      % (record.name, record.good_f, record.report,
                         record.exit, record.booking is not None))
        print("    all distinct: %s"
              % (len(set(map(id, seen))) == len(seen)))
    finally:
        remove_tree(root, ignore_errors=True)


if __name__ == "__main__":
    HwutRunner(sys.argv,
               "End to end: the wire over real processes;", {
        "stream":  test_stream,
        "frame":   test_frame,
        "nostore": test_nostore,
        "book":    test_book,
        "chunk":   test_chunk,
    }).run()
