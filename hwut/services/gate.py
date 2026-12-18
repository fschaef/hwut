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

    1. THE RECORDS of R ('BOOK/<R>.csv', E-249) are genuine: none
       'signature broken', 'context differs' or 'no header'; none
       'unsigned' where the root states 'sign { }'.
    2. THE FILES ARE R: a record of '<R>+changes' holds verdicts of files
       that are not R.
    3. EVERY CASE IS PASSED on R, by the report's own judgement:
       '[FAIL]' in every form the report knows (deviation, no GOOD file,
       not in book, misdep, uncapped, ...).
    4. EVERY CASE IS MEASURED on R: none '[UNTESTED]' (V-16).

On stdout, one line per case or record that blocks the release, then
the answer: 'GO: ...' or 'NO-GO: ...'. '--format json' writes the same
as one document (intend/55 o-2..o-4).

EXIT STATUS:

    0  go: every record genuine, every case passed on R
    1  no-go: a record not genuine, the files not R, or a case failed
    2  refused: the command line, the root, its 'get_data' or its 'sign'
    3  the directory holds no case
    4  no-go: nothing failed, and a case is untested on R
______________________________________________________________________________
"""
from hwut.auxiliary.shown_path import shown_path
import os
import sys
from dataclasses import dataclass, field

from ._exit      import E_ExitCode
from .lib.face   import Empty, FaceError, write_refusal
from .lib        import machine
from .           import report as _report
from .           import verify as _verify
from hwut.auxiliary import revision, signature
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
    RETURN: list of dict, one per record of 'revision_name' below
            'directory' that is not genuine (step 1) -- a record
            'unsigned' counts where the root states 'sign'.
            raises Refused, where the root's 'sign' does not read.
    """
    try:
        finding_list = _verify.do(_verify.Request((directory,), (),
                                                  revision_name))
    except Empty:
        return []                  # no record: every case is untested (4)
    root      = root_conf_directory(os.path.abspath(directory))
    signing_f = signature.stated(root) is not None
    blocking  = {_verify.BROKEN, _verify.DIFFERS, _verify.NO_HEADER}
    return [{"kind": RECORD, "path": finding.path,
             "finding": finding.kind, "text": finding.detail or None}
            for finding in finding_list
            if finding.kind in blocking
               or (finding.kind == _verify.UNSIGNED and signing_f)]


def _case_item(row, kind):
    """RETURN: dict, one case blocking the release: where it is, and --
    for a failure -- why, in the words of the one table (D-34)."""
    item = {"kind": kind, "directory": row.directory,
            "file": row.source_file, "choice": row.choice}
    if kind == FAIL:
        field_db = machine.failure_field_db(_report._token_of(row))
        item.update(reason=field_db["reason"],
                    category=field_db["category"], text=field_db["text"])
    return item


def do(request):
    """
    RETURN: CAnswer, the blocking items of the revision read
            raises Refused, where the directory, the root, its 'get_data'
                 or its 'sign' does not read; Empty, where the directory
                 holds no case.
    """
    wish, _ = parse_wish(["--revision=%s" % request.revision]
                         if request.revision else [],
                         take_tuple=("--revision",), revision_f=True)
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
        else:
            case = os.path.join(item["directory"], item["file"]) \
                   .replace(os.sep, "/")
            if item["choice"]: case += " " + item["choice"]
            line_list.append("%-9s %s%s"
                             % (item["kind"], case,
                                ("  %s" % item["reason"])
                                if item.get("reason") else ""))
    count = "cases: %i, failed: %i, untested: %i, records not genuine: " \
            "%i%s" % (answer.case_n, answer.count(FAIL),
                      answer.count(UNTESTED), answer.count(RECORD),
                      ", files not the revision" if answer.count(CHANGES)
                      else "")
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
        "fail_n":     answer.count(FAIL),
        "untested_n": answer.count(UNTESTED),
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
    except (revision.RevisionRefused, signature.SignRefused) as error:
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
