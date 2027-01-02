"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwut.gate' -- may the revision be released? (intend/55 o-8)

    hwut.gate [<directory>] [--revision=<R>] [--format=text|json]

THE ANSWER IS THE EXIT. Every other face that reads verdicts answers
"what happened" and exits by its own work (intend/55 o-6); this one
answers "go or no-go", so its exit is that answer. It reads what
'hwut.report' reads and what 'hwut.verify --revision' checks -- the
same functions, not a second reading -- of the revision of now, or of
the one '--revision=<R>' names:

    1. THE VERDICT FILES that hold a line of R ('BOOK/hwut-verdicts.csv')
       are genuine: every line sums to its check -- none 'changed' or
       'no header' (intend/58 C-4, intend/75).
    2. THE FILES ARE R: a line of '<R>+changes' is a verdict of files
       that are not R.
    3. EVERY CASE IS PASSED on R, by the report's own judgement:
       '[FAIL]' in every form the report knows (deviation, no GOOD file,
       not in book, misdep, uncapped, ...).
    4. EVERY CASE IS MEASURED on R: none '[UNTESTED]' (V-16).
    5. THE VERDICTS ARE OF ONE hwut: every line of R names the same
       (intend/75 R-8). A wheel and the tree it was built from are one.

WHILE A RUN IS AT WORK in one of the directories it is refused: a case that is
green in the book may just now turn red. So it is where the verdicts have
changed while they were read. The run is not disturbed; runs in other
directories do not matter.

On stdout, one line per case or record that blocks the release, then
the answer: 'GO: ...' or 'NO-GO: ...'. '--format json' writes the same
as one document (intend/55 o-2..o-4).

EXIT STATUS:

    0  go: every record genuine, every case passed on R
    1  no-go: a record not genuine, the files not R, a case failed, or
       the verdicts of more than one hwut
    2  refused: the command line, the root or its 'get_data'; a run is at
       work on what is to be judged
    3  the directory holds no case
    4  no-go: nothing failed, and a case is untested on R
______________________________________________________________________________
"""
from hwut.auxiliary.shown_path import shown_path
import os
import sys
from dataclasses import dataclass, field

from ._exit      import E_ExitCode
from .lib.at_work import CBookWatch
from .lib.face   import Empty, FaceError, Refused, write_refusal
from .lib        import machine
from .           import report as _report
from .           import verify as _verify
from hwut.auxiliary import revision
from hwut.engine.orchestrator.plan.wish import (parse_wish, WishError,
                                                REVISION_USAGE_TOKEN)
from hwut.engine.orchestrator.exploration.tree_explorer \
     import RootConfMissing, root_conf_directory

NAME  = "hwut.gate"
USAGE = ("usage: %s [<directory>] %s [--format=text|json] | --help"
         % (NAME, REVISION_USAGE_TOKEN))
HELP  = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip() \
        + "\n\n" + USAGE

#  WHAT BLOCKS, by kind -- the words of the JSON's "kind".
FAIL     = "fail"
UNTESTED = "untested"
RECORD   = "record"
CHANGES  = "changes"
HWUTS    = "hwuts"


@dataclass(frozen=True, slots=True)
class Request:
    """What was asked: the directory, and the revision named (None: the
    revision of now)."""
    directory: str = "."
    revision:  str = None


@dataclass(slots=True)
class CAnswer:
    """What the gate found: the revision read, how many cases, and every
    item blocking the release, in tree order -- records first."""
    revision_name: str
    case_n:        int  = 0
    blocking_list: list = field(default_factory=list)   # of dict

    def count(self, kind):
        """RETURN: int, the blocking items of 'kind'."""
        return sum(1 for item in self.blocking_list if item["kind"] == kind)

    def case_count(self, kind):
        """
        RETURN: int, the CASES of 'kind' (FAIL or UNTESTED) among the
                blocking items. A case is a test and a choice; its extra
                output files ('a//r.json') are subjects of it and no cases
                of their own. A case of which any subject failed is FAILED;
                one of which none failed and any is untested is UNTESTED.

        So 'failed' and 'untested' never exceed 'cases' (services E-268).
        """
        kind_db = {}
        for item in self.blocking_list:
            if item["kind"] not in (FAIL, UNTESTED): continue
            choice = item["choice"]
            if choice is not None and "//" in choice:
                choice = choice.partition("//")[0] or None
            key = (item["directory"], item["file"], choice)
            if kind_db.get(key) != FAIL: kind_db[key] = item["kind"]
        return sum(1 for each in kind_db.values() if each == kind)

    def exit_code(self):
        """
        RETURN: E_ExitCode, OK where nothing blocks; FAULT where a record,
                the files or a case failed; INCOMPLETE where only
                untested cases block.
        """
        if not self.blocking_list:                     return E_ExitCode.OK
        if self.count(UNTESTED) == len(self.blocking_list):
            return E_ExitCode.INCOMPLETE
        return E_ExitCode.FAULT


def _record_item_list(directory, revision_name):
    """
    RETURN: list of dict, one per verdict file below 'directory' that
            holds a line of 'revision_name' and is not genuine (step 1):
            not 'ok'.
    """
    try:
        finding_list = _verify.do(_verify.Request((directory,), (),
                                                  revision_name))
    except Empty:
        return []                  # no file: every case is untested (4)
    return [{"kind": RECORD, "path": finding.path,
             "finding": finding.kind, "text": finding.detail or None}
            for finding in finding_list
            if finding.kind != _verify.OK]


def _hwut_item_list(directory, revision_name):
    """
    RETURN: list of dict, ONE item where the verdict lines of
            'revision_name' below 'directory' name more than one hwut --
            each hwut with the number of its lines, the most lines first;
            [] where they name one, or there is no line.

    THE VERDICTS OF A REVISION ARE OF ONE hwut (intend/75 R-8; the list of
    errors, D-119): two hwuts may judge the same output differently, so
    their lines do not add up to one answer. A wheel and the tree it was
    built from are ONE hwut ('installation.source_digest', D-120).
    """
    from hwut.engine.bookkeeper import revision_record
    count_db = {}
    for path in sorted(set(os.path.realpath(path) for path
                           in _verify._record_path_list(directory))):
        test_directory = os.path.dirname(os.path.dirname(path))
        dir_name = revision_record.dir_name_of(
                       test_directory, root_conf_directory(test_directory))
        for line in revision_record.read(path, dir_name).line_list:
            if line.revision != revision_name: continue
            count_db[line.hwut] = count_db.get(line.hwut, 0) + 1
    if len(count_db) < 2: return []
    hwut_list = sorted(count_db.items(), key=lambda pair: (-pair[1], pair[0]))
    return [{"kind": HWUTS,
             "hwut_list": [{"hwut": name, "line_n": n}
                           for name, n in hwut_list],
             "text": "%s: the verdicts are of %i hwuts -- run with one"
                     % (", ".join("%s (%i line%s)"
                                  % (name, n, "" if n == 1 else "s")
                                  for name, n in hwut_list),
                        len(hwut_list))}]


def _case_item(row, kind):
    """RETURN: dict, one case blocking the release: where it is, and why,
    in the words of the one table (D-34) -- for a failure, and for an
    untested case whose why is the files' or the host's (ruled 2026-12-28:
    the why is said beside the result). A case that is only not measured
    on the revision (V-16) has no why."""
    item = {"kind": kind, "directory": row.directory,
            "file": row.source_file, "choice": row.choice}
    token = _report._token_of(row) if kind == FAIL \
            else _report.hint_token_of(row)
    if token is not None:
        field_db = machine.failure_field_db(token)
        item.update(reason=field_db["reason"],
                    category=field_db["category"], text=field_db["text"])
    return item


def do(request):
    """
    RETURN: CAnswer, the blocking items of the revision read
            raises Refused, where the directory, the root or its
                 'get_data' does not read, or a run is at work there; Empty, where the directory
                 holds no case.
    """
    wish, _ = parse_wish(["--revision=%s" % request.revision]
                         if request.revision else [],
                         take_tuple=("--revision",), revision_f=True)
    watch     = CBookWatch(request.directory)
    case_list = []
    def sink(block):
        """RETURN: None. A directory's rows, kept (step 3, 4)."""
        case_list.extend(_report._crow_of(row) for row in block.row_tuple)
    tally = _report.do(_report.request_of(wish, request.directory), sink)
    if tally.empty_f:
        raise Empty("EMPTY: no case below '%s'" % request.directory)
    name   = revision.read_name()
    answer = CAnswer(revision_name=name,
                     case_n=sum(1 for row in case_list
                                if not row.file_row_f))
    answer.blocking_list.extend(_record_item_list(request.directory, name))
    answer.blocking_list.extend(_hwut_item_list(request.directory, name))
    if name.endswith(revision.CHANGES_SUFFIX):
        answer.blocking_list.append(
            {"kind": CHANGES, "text": "the files differ from %s: the "
             "verdicts are not of a revision"
             % name[:-len(revision.CHANGES_SUFFIX)]})
    for row in case_list:
        if row.good_f: continue
        answer.blocking_list.append(
            _case_item(row, UNTESTED if _report._untested_f(row.verdict)
                       else FAIL))
    fault = watch.fault()
    if fault is not None: raise Refused("REFUSED: %s" % fault)
    return answer


def _text_line_list(answer):
    """RETURN: list of str, the blocking items, one per line, then the
    answer 'GO: ...' or 'NO-GO: ...'."""
    line_list = []
    for item in answer.blocking_list:
        if item["kind"] == RECORD:
            line_list.append("record    %s  %s%s"
                             % (item["path"], item["finding"],
                                (" -- %s" % item["text"]) if item["text"]
                                else ""))
        elif item["kind"] == CHANGES:
            line_list.append("files     %s" % item["text"])
        elif item["kind"] == HWUTS:
            line_list.append("hwuts     %s" % item["text"])
        else:
            case = os.path.join(item["directory"], item["file"]) \
                   .replace(os.sep, "/")
            if item["choice"]: case += " " + item["choice"]
            line_list.append("%-9s %s%s"
                             % (item["kind"], case,
                                ("  %s" % item["reason"])
                                if item.get("reason") else ""))
    count = "cases: %i, failed: %i, untested: %i, records not genuine: " \
            "%i%s" % (answer.case_n, answer.case_count(FAIL),
                      answer.case_count(UNTESTED), answer.count(RECORD),
                      ", files not the revision" if answer.count(CHANGES)
                      else "") \
            + (", more than one hwut" if answer.count(HWUTS) else "")
    line_list.append("%s: revision=%s -- %s"
                     % ("GO" if not answer.blocking_list else "NO-GO",
                        answer.revision_name, count))
    return line_list


def _document(answer):
    """RETURN: dict, the answer as one document (intend/55 o-2..o-4)."""
    return machine.envelope(NAME, {
        "revision":   answer.revision_name,
        "go":         not answer.blocking_list,
        "exit":       int(answer.exit_code()),
        "case_n":     answer.case_n,
        "fail_n":     answer.case_count(FAIL),
        "untested_n": answer.case_count(UNTESTED),
        "record_n":   answer.count(RECORD),
        "blocking":   answer.blocking_list})


def main(argv=None, write=None):
    """
    RETURN: E_ExitCode, the gate's answer (see EXIT STATUS); REFUSED
            where the command line, the root or its configuration does
            not read; EMPTY where the directory holds no case.
    """
    if write is None: write = print
    if argv is None:  argv  = sys.argv[1:]
    if "--help" in argv or "-h" in argv:
        from ._core import man_page
        write(man_page(NAME, HELP))
        return E_ExitCode.OK
    format_word, argument_list = machine.format_word_of(list(argv), write)
    if format_word is None:
        write(USAGE)
        return E_ExitCode.REFUSED
    directory, revision_name = None, None
    for word in argument_list:
        if word.startswith("--revision="):
            revision_name = word[len("--revision="):]
            if not revision_name:
                write_refusal(write, "REFUSED: '--revision=' names no "
                              "revision", USAGE)
                return E_ExitCode.REFUSED
        elif word.startswith("-") or directory is not None:
            write_refusal(write, "REFUSED: '%s' does not take: %s"
                          % (NAME, word), USAGE)
            return E_ExitCode.REFUSED
        else:
            directory = word
    directory = directory or "."
    if not os.path.isdir(directory):
        write_refusal(write, "REFUSED: the directory '%s' does not exist"
                      % shown_path(directory), USAGE)
        return E_ExitCode.REFUSED
    try:
        answer = do(Request(directory, revision_name))
    except WishError as error:
        write_refusal(write, "REFUSED: %s" % error, USAGE)
        return E_ExitCode.REFUSED
    except RootConfMissing as error:
        write("REFUSED: %s" % error)
        return E_ExitCode.REFUSED
    except revision.RevisionRefused as error:
        write(str(error))
        return E_ExitCode.REFUSED
    except FaceError as error:
        write(error.said)
        return error.code
    if format_word == "json":
        write(machine.dumped(_document(answer)))
    else:
        for line in _text_line_list(answer): write(line)
    return answer.exit_code()


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ._exit import guarded
    sys.exit(guarded(NAME, main, sys.argv[1:]))
