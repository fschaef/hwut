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
#  names the node whose breaking failed this one. The verdict words
#  are OPEN under the add-only promise.
VERDICT_TUPLE = ("ok", "test-failed", "build-failed", "launch-failed",
                 "unsupported", "misdep", "unaccepted", "no-good-file",
                 "uncapped", "deploy-failed", "tool-not-provided")

#  kind -> (required {field: type}, optional {field: type}).
#  'when' is on EVERY event and stated once below the table.
KIND_DB = {
    "tree-begun": ({"directory_list": list}, {"node_n": int}),
    "dir-begun":  ({"directory": str, "node_n": int}, {}),
    "frame":      ({"directory": str, "role": str, "good": bool},
                   {"command": str, "exit": str}),
    "run-begun":  ({"directory": str, "node": str,
                    "node_kind": str}, {}),
    "run-ended":  ({"directory": str, "node": str, "node_kind": str,
                    "good": bool, "verdict": str}, {"cause": str,
                                                    "report": str,
                                                    "detail": str,
                                                    "book": str,
                                                    "deviates": bool}),
    "fault":      ({"directory": str, "text": str}, {}),
    "warning":    ({"text": str}, {}),
    "report":     ({"directory": str, "text": str}, {}),
    "refused":    ({"directory": str, "node": str, "text": str}, {}),
    #  X-SILENT: a candidate no carrier speaks for. No text -- there is
    #  one reason and the note says it once, at the end.
    "silent":     ({"directory": str, "node": str}, {}),
    #  A TEST DIRECTORY WITHOUT A SINGLE TEST (2026-12-01, r-10j, D-81):
    #  the hint that says why -- the unreadable conf, or the dubiousity.
    "untested":   ({"directory": str, "text": str}, {}),
    "dir-done":   ({"directory": str, "good": bool,
                    "fail_db": dict}, {}),
    "tree-done":  ({"good": bool, "fail_n": int}, {"meta_n": int,
                                                     "skip_n": int,
                                                     "not_run_n": int}),
    #  A BUBBLE NOT RUN HERE (spec/42 section 6, rulings 13, 21): no
    #  platform both specified and required ('available'), or the one
    #  that is cannot be reached ('reachable'). Nothing of it is counted.
    "not-run":    ({"directory": str, "platform": str, "reason": str,
                    "text": str}, {}),
}

#  WHERE A VERDICT WAS MEASURED (spec/42 section 6): every kind may
#  carry 'platform', absent for 'local'. It is the LAST optional field of
#  each kind, so a line codec writes it last and only where it stands --
#  a local event's line is the line it always was.
PLATFORM_FIELD = "platform"
for _required_db, _optional_db in KIND_DB.values():
    if PLATFORM_FIELD not in _required_db: _optional_db[PLATFORM_FIELD] = str

_FIELD_TEXT_DB = {
    "when":           "ISO-8601 UTC instant of the event",
    "directory":      "the test directory, RELATIVE to the root, "
                      "'/'-separated",
    "directory_list": "every test directory of the tree, walk order",
    "node_n":         "how many nodes the directory's plan holds -- on "
                      "'tree-begun', the whole tree's",
    "role":           "'on_entry' or 'on_exit'",
    "command":        "the frame script's command as written -- where it "
                      "did not end well",
    "exit":           "how the frame script ended where it did not end "
                      "well: 'exited <n>', 'ended: <how>'",
    "good":           "true where the thing stood",
    "node":           "the plan node's name, e.g. 'test-a.py one', "
                      "'build[make test-a.py]'",
    "node_kind":      "'TEST', 'BUILD', 'DEPLOY' or 'SESSION'",
    "verdict":        "WHY it ended so: " + ", ".join(VERDICT_TUPLE)
                      + ", ... (open; unknown reads not-ok)",
    "cause":          "the node whose breaking failed this one; "
                      "absent else",
    "detail":         "the report's numbers, where it has them: which "
                      "cap, the cap, the peak (O-19); absent else",
    "book":           "coverage run: the book's last verdict of the "
                      "case, 'true', 'false', '' where it has none",
    "deviates":       "coverage run: its verdict contradicts the book "
                      "(coverage D-48); never booked",
    "report":         "the operation's own word for WHY (open list, "
                      "e.g. 'pype-failed', 'test-app-stalled'); "
                      "absent where nothing finer than the verdict "
                      "is known",
    "text":           "one line, verbatim; on 'refused': WHY the node "
                      "named was not run (E-41); on 'warning': a "
                      "finding about the wish that decides nothing; on "
                      "'not-run': the NOTE that says why",
    "fail_db":        "node name -> terminal state, the failures "
                      "alone",
    "fail_n":         "how many nodes failed, tree-wide",
    "skip_n":         "how many cases the wish did not want -- present in "
                      "the tree, not selected, not run; the SKIPPED of the "
                      "closing bar",
    "not_run_n":      "how many test directories no platform took -- "
                      "not run, said once in the closing numbers "
                      "(intend/45 R-6)",
    "meta_n":         "how many cases the standard label 'meta' hid from "
                      "a wish that named no label -- excluded, not run, "
                      "not refused; stated once in the closing numbers",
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
        "may arrive WITHOUT a 'run-begun': a node that never",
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
