"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE MACHINE CONTRACT (intend/55): what every face that answers
         as structure shares -- the switch, the envelope, the closed
         word sets, and where a time goes.

    --format json      the one switch (o-2); 'text' is the default
    "format": 1        in every structure (o-3); an added field is free,
                       a renamed or removed one is version 2
    "face", "hwut"     who answered, which installation
    "category"         a word of CATEGORY_WORD_TUPLE; its prose is "text"
    "reason"           a word of REASON_WORD_TUPLE
    "volatile"         every time and duration of an object, under one
                       key (o-4): a reader comparing two answers drops it

THE STRUCTURE CARRIES WHAT THE TEXT CARRIES (R5): no field exists only
here, no verdict only in the text. Talk never enters it -- that is
stderr's (o-1).
______________________________________________________________________________
"""
import json

FORMAT_VERSION    = 1
FORMAT_WORD_TUPLE = ("text", "json")


def format_word_of(argv, write=None):
    """
    RETURN: tuple (str, list), the format asked -- 'text' where none is
            -- and 'argv' without the switch, if success;
            (None, argv), where the switch names no format of
            FORMAT_WORD_TUPLE -- refused through 'write' where given.

    Reads '--format json' and '--format=json' alike.
    """
    rest, word, i = [], "text", 0
    while i < len(argv):
        token = argv[i]
        if token == "--format" and i + 1 < len(argv):
            word = argv[i + 1]
            i += 2
            continue
        if token.startswith("--format="):
            word = token[len("--format="):]
            i += 1
            continue
        rest.append(token)
        i += 1
    if word not in FORMAT_WORD_TUPLE:
        if write is not None:
            write("REFUSED: '--format %s' -- the formats are: %s"
                  % (word, ", ".join(FORMAT_WORD_TUPLE)))
        return None, argv
    return word, rest


def category_word(token):
    """RETURN: str, the category of the failure 'token' names, as a word
    of CATEGORY_WORD_TUPLE ('deviation', 'nominal', ...)."""
    from hwut.engine.display.failure import category_of
    return category_of(token).name.lower()


def category_text(token):
    """RETURN: str, the prose of the category of 'token' -- what HINTS
    heads it with ("DEVIATION -- output differs from GOOD")."""
    from hwut.engine.display.failure import (category_of,
                                             CATEGORY_HEADING_DB)
    return CATEGORY_HEADING_DB[category_of(token)]


def category_word_tuple():
    """RETURN: tuple of str, every category word, in the table's order."""
    from hwut.engine.display.failure import E_FailureCategory
    return tuple(c.name.lower() for c in E_FailureCategory)


def reason_word_tuple():
    """RETURN: tuple of str, every reason word a failure can carry, in
    the table's order."""
    from hwut.engine.display.failure import failure_db
    return tuple(str(key.value) if hasattr(key, "value") else str(key)
                 for key in failure_db)


def envelope(face, body_db):
    """
    RETURN: dict, 'body_db' under the contract's head -- "format",
            "face", "hwut" -- the body's own keys beside them.
    """
    from hwut.adm import version
    document = {"format": FORMAT_VERSION, "face": face,
                "hwut": version.string}
    document.update(body_db)
    return document


def dumped(document):
    """RETURN: str, 'document' as JSON: keys sorted, indented -- the same
    state gives the same bytes (R13)."""
    return json.dumps(document, indent=2, sort_keys=True,
                      ensure_ascii=False)


#  THE FACES THAT ANSWER AS STRUCTURE (intend/55 o-2, ruled (a)): every
#  face that answers a question. A page asks each with '--format json'.
#  'hwut.plan' has a word of its own, '--tree=json', in the same envelope:
#  its '--json=<file>' is the plan that hosts operate (spec/88 3.9).
STRUCTURED_FACE_TUPLE = ("hwut.run", "hwut.diff", "hwut.report",
                         "hwut.report.details", "hwut.report.list",
                         "hwut.affected",
                         "hwut.accept.propose", "hwut.requirements.report",
                         "hwut.about", "hwut.gate")

#  WHAT EACH EXIT MEANS (services/_exit.py, E-1), in words.
EXIT_MEANING_DB = {
    "OK":         "done -- for a query: it answered, whatever it reports",
    "FAULT":      "the subject failed (run, accept), the gate says "
                  "no-go, or the face could not do its own work",
    "REFUSED":    "the caller's fault: the command line cannot be read, "
                  "or the face would ask and no terminal answers",
    "EMPTY":      "the command line reads and asks for nothing",
    "INCOMPLETE": "the environment's fault: a platform failed; the "
                  "result says less than was asked -- for 'hwut.gate': "
                  "no-go, a case is untested on the revision",
    "SIGPIPE":    "the reader hung up",
    "SIGINT":     "Ctrl-C",
    "SIGTERM":    "asked to stop",
}


def self_description():
    """
    RETURN: dict, the machine contract of this installation (intend/55
            o-5), read from the tables the faces use: the faces, which
            answer as structure, which would ask and their way without;
            the exit table; the reason, category and talk words; the
            streams.
    """
    from hwut.services._exit    import E_ExitCode
    from hwut.services._launch  import face_module_db
    from hwut.services._streams import ASKING_FACE_DB, TALK_WORD_TUPLE
    face_list = [{"name": name,
                  "format_json": name in STRUCTURED_FACE_TUPLE,
                  "asks": ASKING_FACE_DB.get(name)}
                 for name in sorted(face_module_db())]
    return envelope("hwut.about", {
        "faces":      face_list,
        "exits":      [{"status": int(code), "name": code.name,
                        "meaning": EXIT_MEANING_DB.get(code.name)}
                       for code in E_ExitCode],
        "reasons":    list(reason_word_tuple()),
        "categories": list(category_word_tuple()),
        "talk_words": list(TALK_WORD_TUPLE),
        "streams":    {"answer": "stdout", "talk": "stderr"}})


def failure_field_db(token):
    """
    RETURN: dict, what every structure says of a failure named by
            'token', read from the ONE table ('display/failure', D-34):
            "reason"   the word -- the one before '[FAIL]' on the page,
                       the token itself where the page writes none
            "category" the category's word (o-3)
            "text"     the category's prose
            "message"  the phrase HINTS gives
    """
    from hwut.engine.display.failure import failure_of
    from hwut.engine.display.word    import reason_word, phrase
    failure = failure_of(token)
    word = reason_word(token) or (failure.comment_before_FAIL_str
                                  if failure is not None else None) \
           or token
    return {"reason": word, "category": category_word(token),
            "text": category_text(token), "message": phrase(token)}


class RunCollector:
    """
    The events of a run, folded into the structure 'hwut.run --format
    json' answers with (intend/55 o-2): one object per case, the file
    rows beside it, the faults, the refusals, the counts. Fed as an
    event sink; it passes each event on to 'next_sink'.
    """
    def __init__(self, next_sink=None):
        self.next_sink  = next_sink
        self.case_list  = []
        self.fault_list = []
        self.refused_list = []
        self.not_run_list = []
        self.tree       = {}
        self._file_db   = {}        # (directory, task) -> [file row]

    def __call__(self, item):
        """RETURN: None. 'item' folded where it is an event of the run."""
        if isinstance(item, dict) and "kind" in item:
            self._fold(item)
        if self.next_sink is not None: self.next_sink(item)

    def _fold(self, event):
        kind = event["kind"]
        if kind == "run-ended" and event.get("task_kind") == "TEST":
            directory, task = event["directory"], event["task"]
            test, _, choice = task.partition(" ")
            case = {"directory": directory, "name": task, "file": test,
                    "choice": choice or None,
                    "verdict": "untested" if event.get("skipped")
                               else ("pass" if event["good"] else "fail"),
                    "reason": None, "category": None, "text": None,
                    "message": None,
                    "files": self._file_db.setdefault((directory, task),
                                                      [])}
            if not event["good"] and not event.get("skipped"):
                case.update(failure_field_db(event.get("report")
                                             or event.get("verdict")))
                if event.get("detail"): case["detail"] = event["detail"]
            elif event.get("skipped") and event.get("report"):
                #  UNTESTED, AND WHY: the token of what did not provide
                #  for the case or does not read (2026-12-28).
                case.update(failure_field_db(event["report"]))
            self.case_list.append(case)
        elif kind == "file-ended":
            self._file_db.setdefault((event["directory"], event["task"]),
                                     []).append(
                {"file": event["file"], "comparator": event["comparator"],
                 "verdict": "pass" if event["good"] else "fail"})
        elif kind == "fault":
            self.fault_list.append({"directory": event["directory"],
                                    "text": event["text"]})
        elif kind == "refused":
            self.refused_list.append({"directory": event["directory"],
                                      "name": event["task"],
                                      "text": event["text"]})
        elif kind == "not-run":
            self.not_run_list.append({key: event[key] for key in
                                      ("directory", "platform", "reason",
                                       "text")})
        elif kind == "tree-done":
            self.tree = {key: event.get(key) for key in
                         ("good", "fail_n", "untested_n", "skip_n",
                          "not_run_n", "unrun_n", "aborted_n",
                          "unread_n")}

    def document(self, exit_code, revision_name=None, root="."):
        """RETURN: dict, the run as the contract's structure. A plain
        difference is said in the report's word -- grew, shrank,
        diverged -- read from the files under 'root' (B-5, E-31), so
        both faces name one failure alike (R10)."""
        import os
        for case in self.case_list:
            if case["reason"] != "not-equivalent-with-nominal": continue
            try:
                from .report.details import bookkeeper_of
                keeper = bookkeeper_of(os.path.join(root,
                                                    case["directory"]))
                token = keeper.shape_of(case["file"], case["choice"],
                                        "stdout")
            except Exception:                           # noqa: BLE001
                continue                # the run's own word stands
            detail = case.get("detail")
            case.update(failure_field_db(token))
            if detail: case["detail"] = detail
        case_list = sorted(self.case_list,
                           key=lambda c: (c["directory"], c["name"]))
        return envelope("hwut.run", {
            "exit":       int(exit_code),
            "revision":   revision_name,
            "case_list":  case_list,
            "faults":     self.fault_list,
            "refused":    self.refused_list,
            "not_run":    self.not_run_list,
            "case_n":     len(case_list),
            "pass_n":     sum(1 for c in case_list if c["verdict"] == "pass"),
            "fail_n":     sum(1 for c in case_list if c["verdict"] == "fail"),
            #  THE RUN'S OWN NUMBER, the one its closing line says (R5: the
            #  structure carries what the text carries). A case that never
            #  began has no row in 'case_list' and is untested all the same.
            "untested_n": int(self.tree.get("untested_n") or 0),
            #  TEST FILES WHOSE HEADER DOES NOT READ: the NOTE's number.
            "unread_n":   int(self.tree.get("unread_n") or 0)})
