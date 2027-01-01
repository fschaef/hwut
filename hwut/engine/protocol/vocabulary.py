"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE EVENT VOCABULARY -- the shape of what the report queue
         carries (O-2, O-3). One flat JSON-able dict per event; the
         table below IS the format, and 'format_text()' prints it for
         the outside world.

THE STABILITY PROMISE: fields are only ever ADDED; a kind is never
removed and its stated fields never change meaning. A consumer must
ignore an unknown kind and unknown fields, and must treat an unknown
'verdict' as not-ok. 'FORMAT' rises only where that promise cannot
hold.

Kinds are plain ASCII strings, at most 9 bytes, unique -- a consumer
MAY zero-pad one into an integer and switch on it; the wire stays
legible.
______________________________________________________________________________
"""

FORMAT = 1

#  Everything that leads to the executability of a test IS the test
#  (O-3): 'run-ended' therefore names WHY in 'verdict', and 'cause'
#  names the task whose breaking failed this one. The verdict words
#  are OPEN under the add-only promise.
VERDICT_TUPLE = ("ok", "test-failed", "build-failed", "launch-failed",
                 "unsupported", "misdep", "unaccepted", "no-good-file",
                 "uncapped", "deploy-failed", "tool-not-provided")

#  kind -> (required {field: type}, optional {field: type}).
#  'when' is on EVERY event and stated once below the table.
KIND_DB = {
    "tree-begun": ({"directory_list": list}, {"task_n": int}),
    "dir-begun":  ({"directory": str, "task_n": int}, {}),
    "frame":      ({"directory": str, "role": str, "good": bool},
                   {"command": str, "exit": str}),
    "run-begun":  ({"directory": str, "task": str,
                    "task_kind": str}, {}),
    "run-ended":  ({"directory": str, "task": str, "task_kind": str,
                    "good": bool, "verdict": str}, {"cause": str,
                                                    "report": str,
                                                    "detail": str,
                                                    "book": str,
                                                    "deviates": bool,
                                                    #  begun, then left
                                                    #  by the platform
                                                    #  (run O-43): closed,
                                                    #  never a verdict
                                                    "skipped": bool}),
    #  ONE LINE PER EXTRA FILE of a case (run O-64): its comparator and
    #  its verdict; the case's own 'run-ended' carries the AND.
    "file-ended": ({"directory": str, "task": str, "file": str,
                    "comparator": str, "good": bool}, {}),
    "fault":      ({"directory": str, "text": str}, {}),
    "warning":    ({"text": str}, {}),
    "report":     ({"directory": str, "text": str}, {}),
    "refused":    ({"directory": str, "task": str, "text": str}, {}),
    #  X-SILENT: a candidate no carrier speaks for. No text -- there is
    #  one reason and the note says it once, at the end.
    "silent":     ({"directory": str, "task": str}, {}),
    #  A TEST DIRECTORY WITHOUT A SINGLE TEST (2026-12-01, r-10j, D-81):
    #  the hint that says why -- the unreadable conf, or the dubiousity.
    #  ITS KIND IS 'no-test' (2026-12-28; it was 'untested'): UNTESTED is a
    #  RESULT -- a case without one -- and no word for a directory.
    "no-test":    ({"directory": str, "text": str}, {}),
    "dir-done":   ({"directory": str, "good": bool,
                    "fail_db": dict}, {"by_case": list,
                                       "skipped_n": int}),
    #  CASES OF THE DIRECTORY THAT NO HOST BROUGHT (the list of errors D-146):
    #  its 'dir-done' is this host's word and knows its own cases alone.
    #  Said when every host has ended; absent where there are none.
    "dir-left":   ({"directory": str, "skipped_n": int}, {}),
    "tree-done":  ({"good": bool, "fail_n": int}, {"meta_n": int,
                                                     "skip_n": int,
                                                     "untested_n": int,
                                                     "not_run_n": int,
                                                     #  cases NOT EXECUTED:
                                                     #  build or deploy
                                                     #  broke, '--lenient'
                                                     #  (spec/50 D-9)
                                                     "unrun_n": int,
                                                     #  the run ended at
                                                     #  its first failure
                                                     #  ('--abort-on-first-
                                                     #  fail', run O-70):
                                                     #  cases stopped or
                                                     #  never started
                                                     "aborted_n": int,
                                                     #  test files whose
                                                     #  header does not
                                                     #  read (2026-12-28)
                                                     "unread_n": int}),
    #  A BUBBLE NOT RUN HERE (spec/42 section 6, rulings 13, 21): no
    #  platform both specified and required ('available'), or the one
    #  that is cannot be reached ('reachable'). Nothing of it is counted.
    "not-run":    ({"directory": str, "platform": str, "reason": str,
                    "text": str}, {}),
    #  A PLATFORM'S STEP THAT FAILED (spec/50 section 6; U-77): 'name' the
    #  platform, 'step' the step ('setup', 'launch', 'shutdown'),
    #  'failure' its name ('NOT PROVIDED'), 'text' what went wrong; 'log'
    #  the file holding the step's raw output, where one was written; 'host'
    #  true, where 'name' is a host of the hosts file (spec/63 section 14).
    "platform-failed": ({"name": str, "step": str, "failure": str,
                         "text": str}, {"log": str, "host": bool,
                                        #  its cases went to other hosts
                                        #  (spec/63 S-6): the run is not
                                        #  incomplete by this failure
                                        "taken_over": bool}),
}

#  THE ONE 'failure' OF 'platform-failed' AFTER WHICH THE CASES RUN: a setup
#  did its work, but with what stood before.
NOT_RENEWED = "NOT RENEWED"

#  WHERE A VERDICT WAS MEASURED (spec/42 section 6): every kind may
#  carry 'platform', absent for 'local'. It is the LAST optional field of
#  each kind, so a line codec writes it last and only where it stands --
#  a local event's line is the line it always was.
PLATFORM_FIELD = "platform"
for _required_db, _optional_db in KIND_DB.values():
    if PLATFORM_FIELD not in _required_db: _optional_db[PLATFORM_FIELD] = str

_FIELD_TEXT_DB = {
    "name":           "on 'platform-failed': the name of the toolbox, or of "
                      "the host; 'local' is this machine",
    "host":           "on 'platform-failed': true where 'name' is a host of "
                      "the hosts file; absent else, for 'local' too",
    "taken_over":     "on 'platform-failed': true where every case that the "
                      "failure left without a result may still get one from "
                      "another host (the fallback): the run is not "
                      "incomplete by this failure",
    "step":           "on 'platform-failed': the step it stopped at -- "
                      "'check', 'setup', 'launch', 'shutdown', 'teardown'",
    "failure":        "on 'platform-failed': the failure's name -- 'NOT "
                      "PROVIDED', 'NOT LAUNCHABLE', 'NOT TERMINABLE', ...",
    "log":            "on 'platform-failed': the file holding the step's "
                      "raw output, relative to the project's root; absent "
                      "where none was written",
    "when":           "ISO-8601 UTC instant of the event",
    "directory":      "the test directory, RELATIVE to the root, "
                      "'/'-separated",
    "directory_list": "every test directory of the tree, walk order",
    "task_n":         "how many tasks the directory's plan holds -- on "
                      "'tree-begun', the whole tree's",
    "role":           "'on_entry' or 'on_exit'",
    "command":        "the frame script's command as written -- where it "
                      "did not end well",
    "exit":           "how the frame script ended where it did not end "
                      "well: 'exited <n>', 'ended: <how>'",
    "good":           "true where the thing stood",
    "file":           "on 'file-ended': the extra file's name, as 'output' "
                      "names it (run O-64)",
    "comparator":     "on 'file-ended': how the file was compared -- "
                      "'text', 'json', 'csv', 'ini', 'xml', 'program', "
                      "'bytes'",
    "task":           "the task's name, e.g. 'test-a.py one', "
                      "'build[make test-a.py]'",
    "task_kind":      "'TEST', 'BUILD' or 'DEPLOY'",
    "verdict":        "WHY it ended so: " + ", ".join(VERDICT_TUPLE)
                      + ", ... (open; unknown reads not-ok)",
    "cause":          "the task whose breaking failed this one; "
                      "absent else",
    "detail":         "the report's numbers, where it has them: which "
                      "cap, the cap, the peak (O-19); absent else",
    "book":           "coverage run: the book's last verdict of the "
                      "case, 'true', 'false', '' where it has none",
    "skipped":        "a case begun, then left by its platform -- a "
                      "program not to be called, no room on the disk, "
                      "the platform gone when asked (run O-43, O-69): "
                      "its START closed, no verdict, no booking",
    "deviates":       "coverage run: its verdict contradicts the book "
                      "(coverage D-48); never booked",
    "report":         "the operation's own word for WHY (open list, "
                      "e.g. 'pype-failed', 'test-app-stalled'); "
                      "absent where nothing finer than the verdict "
                      "is known",
    "text":           "one line, verbatim; on 'refused': WHY the task "
                      "named was not run (E-41); on 'warning': a "
                      "finding about the wish that decides nothing; on "
                      "'not-run': the NOTE that says why; on "
                      "'platform-failed': what went wrong",
    "fail_db":        "task name -> terminal state, the failures "
                      "alone",
    "skipped_n":      "how many cases of the directory ended without a "
                      "line: their toolbox not to be had, or the run over; "
                      "on 'dir-left': those of other hosts",
    "by_case":        "the failed builds and deploys of 'fail_db' that a "
                      "case is red for: counted by that case, not beside it",
    "fail_n":         "how many cases failed, tree-wide; a build or deploy "
                      "that failed counts only where no case is red for it",
    "skip_n":         "how many cases the wish did not want -- present in "
                      "the tree, not selected, not run. NOT ASKED FOR IS NO "
                      "RESULT: it stands in no closing number (ruled "
                      "2026-12-28)",
    "untested_n":     "how many cases of the run have NO RESULT: a tool, a "
                      "toolbox or a host did not provide for them, their "
                      "build or deploy broke under '--lenient', the run "
                      "ended before them -- unbooked; the UNTESTED of the "
                      "closing numbers (ruled 2026-12-28: a result is ok, "
                      "fail or untested; the why stands in a NOTE)",
    "unrun_n":        "how many cases were NOT EXECUTED because their "
                      "build or deploy broke and '--lenient' names that "
                      "stage -- unbooked, among 'untested_n' (spec/50 D-9)",
    "aborted_n":      "the run ended at its first failure ('--abort-on-"
                      "first-fail'): how many cases were stopped or never "
                      "started -- unbooked, among 'untested_n' (run O-70)",
    "unread_n":       "how many test files have a header that does not "
                      "read -- no test application, an error of the "
                      "configuration: the run ends 2; the cases that "
                      "'BOOK/book.csv' holds of them are among "
                      "'untested_n' (ruled 2026-12-28)",
    "not_run_n":      "how many test directories no platform took -- "
                      "not run, said once in the closing numbers "
                      "(intend/45 R-6)",
    "meta_n":         "how many cases the standard label 'meta' hid from "
                      "a wish that named no label -- excluded, not run, "
                      "not refused; no result, and in no closing number "
                      "(ruled 2026-12-28)",
    "platform":       "the platform that measured it (spec/42); absent "
                      "for 'local'; on 'not-run': the platform both "
                      "specified and required, '' where none is",
    "reason":         "why a bubble is not run: 'available' -- no "
                      "platform both specified and required; "
                      "'reachable' -- the one that is cannot be reached",
}


def format_text():
    """
    RETURN: str, the format description -- the promise, then every
            kind with its fields, required first, optional marked.
    """
    line_list = [
        "REPORT STREAM, format %d" % FORMAT,
        "",
        "One JSON object per event. Every event carries 'format' "
        "(int),",
        "'kind' (str) and 'when' (%s)." % _FIELD_TEXT_DB["when"],
        "After 'tree-done' one null closes the stream. A 'run-ended'",
        "may arrive WITHOUT a 'run-begun': a task that never",
        "dispatched -- [MISDEP], or failed by its supporter -- ends",
        "without starting.",
        "",
        "THE PROMISE: fields are only ever added; a kind is never",
        "removed. Ignore unknown kinds and fields; an unknown",
        "'verdict' reads not-ok. Kinds are ASCII, <= 9 bytes, unique:",
        "a consumer may zero-pad one into an integer.",
        "",
    ]
    for kind in KIND_DB:
        required_db, optional_db = KIND_DB[kind]
        line_list.append(kind)
        for name, field_type in required_db.items():
            line_list.append("    %-16s %-6s %s"
                             % (name, field_type.__name__,
                                _FIELD_TEXT_DB[name]))
        for name, field_type in optional_db.items():
            line_list.append("    %-16s %-6s (optional) %s"
                             % (name, field_type.__name__,
                                _FIELD_TEXT_DB[name]))
        line_list.append("")
    return "\n".join(line_list).rstrip() + "\n"


def event(kind, when, **field_db):
    """
    RETURN: dict, one event of the vocabulary: 'format', 'kind' and
            'when' beside the given fields.

    Raises AssertionError for a kind the table does not carry, a
    required field missing or badly typed, or a field the kind does
    not know -- the EMITTER is ours and a wrong event is a defect,
    named here, not a riddle at a consumer.
    """
    assert kind in KIND_DB, "unknown event kind '%s'" % kind
    required_db, optional_db = KIND_DB[kind]
    for name, field_type in required_db.items():
        assert name in field_db, \
               "'%s' misses its field '%s'" % (kind, name)
        assert isinstance(field_db[name], field_type), \
               "'%s': field '%s' is %s, not %s" \
               % (kind, name, type(field_db[name]).__name__,
                  field_type.__name__)
    for name in field_db:
        assert name in required_db or name in optional_db, \
               "'%s' does not know a field '%s'" % (kind, name)
    return dict(format=FORMAT, kind=kind, when=when, **field_db)
