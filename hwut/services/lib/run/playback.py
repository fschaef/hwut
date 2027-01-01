"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A RUN THAT RAN ELSEWHERE, SHOWN AND BOOKED HERE (spec/88 4.3 to 4.7),
         from its whole report ('whole_report.py') and nothing else: NO PLAN
         IS MADE HERE and no test runs.

    played(path, root, commit, flow, sink)   -> CPlayed

    'root'     where the run was started there, here: the root of the project,
               or the directory below it
    'commit'   the revision that was sent to run
    'flow'     the display of 'hwut.run' ('console_view')

WHAT SHOWS AND WHAT BOOKS IS THE CODE OF 'hwut.run': the events go to its
display, the records to its bookkeeper ('run_book.CRunBook'); both get them
from a file in the place of a queue.

HELD BEFORE ANYTHING IS BOOKED OR SHOWN (4.4, 4.7): the file is a report; its
head names 'commit', this version of hwut, this 'compare', this form of a
record; every record and every output reads; none names a place outside the
project. One of these not so: nothing is booked, exit 4, the reason said.
NOTHING OF IT IS EXECUTED, and no name in it becomes a path unasked.

BOOKED UNDER THE COMMIT OF THE RUN (4.5), also where the tree here has moved on.

WHAT A RED CASE PRINTED goes into 'TEST/OUT', where 'hwut.diff' reads it (4.6),
before the case is booked: a remark of a constraint is written into it. What
stood there of a case that is booked now is of a run before, and goes, as
where the case runs here.

WHERE THE TREE HAS MOVED ON -- another revision, or files differ --, what is of
now is not written over by what is of then:
    OUT        as it is; the output stands in a directory of its own, named
    GOOD       as it is: no remark is written into it
    a verdict  that was given for the tree as it stands now stays: the book
               holds ONE line for a case
    a case     that the tree no longer holds is not booked
each of the last two counted in a NOTE.

A REPORT THAT WAS CUT is played as far as it goes, as that of a host: exit 4.

'--variant' OF THE RUN is the caller's: a verdict is booked for the variants
selected in this process.
______________________________________________________________________________
"""
import os
import tempfile
from dataclasses import dataclass
from datetime    import datetime, timezone

from ..._exit import E_ExitCode
from ..face   import Refused
from ....auxiliary                                     import revision
from ....auxiliary.command                             import \
                                                     variant_selection_text
from ....auxiliary.no_entry                            import \
                                                     OUT_DIRECTORY_NAME
from ....auxiliary.shown_path                          import shown_path
from ....engine.bookkeeper                             import revision_record
from ....engine.bookkeeper.api                         import (Bookkeeper,
                                                               Store)
from ....engine.orchestrator.exploration.explorer      import explore
from ....engine.orchestrator.exploration.tree_explorer import (
                                                        RootConfMissing,
                                                        ascended_spec,
                                                        root_conf_directory)
from ....engine.orchestrator.run.host_record           import (fault_of,
                                                               fault_of_output)
from ....engine.orchestrator.run.run_book              import CRunBook
from ....engine.platforms                              import LOCAL, report
from ....engine.protocol.vocabulary                    import event

OUT_PREFIX = "hwut-out-"


@dataclass(frozen=True)
class CPlayed:
    """What a playback came to: 'tally', the Tally of the run, as 'hwut.run'
    folds it; 'code', its exit; 'note_tuple', what is said after RESULTS;
    'out_directory', where the output of its red cases stands, None: in
    'TEST/OUT', or there is none."""
    tally:         object
    code:          E_ExitCode
    note_tuple:    tuple
    out_directory: str | None


@dataclass(frozen=True)
class CPlayedEntry:
    """A directory of the run as the tree here has it: what 'CRunBook' asks
    of an entry of a tree plan; 'case_set', the (test, choice) it holds."""
    directory: str
    app_set:   object
    case_set:  frozenset


class CPlayedTree(tuple):
    """The CPlayedEntry of the directories that the records name; 'root' is
    what they are below."""
    root = None


def played(path, root, commit, flow, sink=None):
    """
    RETURN: CPlayed, the run whose whole report is the file 'path', shown by
            'flow' and booked below 'root' under the revision 'commit';
            'sink', a callable (dict), got every event too.

    Raises Refused, its exit 4, where nothing of it may be booked; its exit 2,
    where 'root' stands in no project or its revision cannot be read.
    """
    from ...run import exit_code_of, tally_of
    root  = os.path.abspath(root)
    found = report.report_read(path)
    fault = _fault_of(found, root, commit)
    if fault is not None:
        raise Refused("NOT BOOKED: the report '%s' %s"
                      % (shown_path(path), fault), E_ExitCode.INCOMPLETE)
    try:
        project = root_conf_directory(root)
        here    = revision.now_name(project)
    except RootConfMissing as error:
        raise Refused("REFUSED: %s" % error) from error
    except revision.RevisionRefused as error:
        raise Refused(str(error)) from error
    record_list = [message for message in found.message_tuple
                   if message.get("kind") == report.RECORD_KIND]
    with revision.given(project, commit):
        play = _CPlay(root, project, None if here == commit else here,
                      _tree_of(root, record_list), flow, sink,
                      _report_set(found))
        for message in found.message_tuple: play.message(message)
        if not found.whole_f:
            play.emit("platform-failed", name=LOCAL, step="active", host=True,
                      failure="NOT FUNCTIONAL",
                      text="the report of the run ends without 'plan.done'")
        flow.tail()
        tally = tally_of(play.event_list)
        return CPlayed(tally, exit_code_of(tally),
                       play.note_tuple() + tuple(revision.note_line_list()),
                       play.out_directory)


class _CPlay:
    """One playback under way. 'moved_to': the revision of the tree here,
    where it is not that of the run; None: it is."""

    def __init__(self, root, project, moved_to, tree, flow, sink, said_set):
        self._root, self._project = root, project
        self._moved_to     = moved_to
        self._flow         = flow
        self._sink         = sink
        self._said_set     = said_set
        self._book         = CRunBook(tree, self._emitted_of_book)
        self._entry_db     = {entry.directory: entry for entry in tree}
        self._output_list  = []        # the outputs before the next record
        self._gone_n       = 0         # cases that this tree does not hold
        self._newer_n      = 0         # ... judged on the tree of now
        self.event_list    = []
        self.out_directory = None

    def message(self, message):
        """RETURN: None. The line 'message' of the report is played: an event
        is shown, a record booked, an output laid where its record says."""
        kind = message.get("kind")
        if kind == report.EVENT_KIND:    self._shown(message["event"])
        elif kind == report.OUTPUT_KIND: self._output_list.append(message)
        elif kind == report.RECORD_KIND:
            output_list, self._output_list = self._output_list, []
            self._booked(message, output_list)

    def emit(self, kind, **field_db):
        """RETURN: None. An event of the playback itself is shown."""
        self._shown(event(kind, datetime.now(timezone.utc).isoformat(),
                          **field_db))

    def _emitted_of_book(self, kind, **field_db):
        """RETURN: None. What the booking has to say is shown, but for a
        report that the run there said in the same words."""
        if kind == "report" and (field_db.get("directory"),
                                 field_db.get("text")) in self._said_set:
            return
        self.emit(kind, **field_db)

    def _shown(self, item):
        """RETURN: None. The event 'item' is shown, kept and handed on."""
        self.event_list.append(item)
        if self._sink is not None: self._sink(item)
        self._flow.dispatch(item)

    def _booked(self, record, output_list):
        """RETURN: None. The 'platform.record' 'record' is in the book, what
        its case printed, 'output_list', beside it; not, where the tree has
        moved on and has no such case, or a verdict of now."""
        if self._moved_to is not None:
            self._laid_aside(output_list)
            entry = self._entry_db.get(record["directory"])
            if entry is None \
               or (record["test"], record["choice"]) not in entry.case_set:
                self._gone_n += 1
                return
            if self._judged_now_f(record):
                self._newer_n += 1
                return
            record = dict(record, findings=[])
        else:
            self._laid(record, output_list)
        self._book.heard(LOCAL, record["directory"], record)

    def _judged_now_f(self, record):
        """RETURN: bool, True where the book holds a verdict for the case of
        'record' that was given for the tree as it stands now."""
        place = os.path.join(self._root, record["directory"])
        line_list = revision_record.read(
                        revision_record.path_of(place),
                        revision_record.dir_name_of(place, self._project)
                    ).line_list
        return (record["test"], record["choice"] or "") \
               in revision_record.countable_db(line_list, self._moved_to,
                                               variant_selection_text())

    def _laid(self, record, output_list):
        """RETURN: None. 'OUT/' of the directory of 'record' holds of its case
        what 'output_list' says, and nothing else."""
        store = Store(Bookkeeper(os.path.join(self._root,
                                              record["directory"])))
        case  = record["test"], record["choice"]
        stale_list = [store.error_witness_path(*case)]
        for name in {"stdout", *(record["subjects"] or ())}:
            stale_list += [of(*case, name) for of in
                           (store.candidate_path, store.raw_path,
                            store.timing_path, store.freshness_path)]
        for stale in stale_list:
            if os.path.lexists(stale): os.remove(stale)
        for output in output_list:
            if not _of_case_f(output, record): continue
            if output["subject"] == "stderr": _written(self._root, output)
            else: store.write_candidate(*case, output["subject"],
                                        output["text"], by="hwut.run")

    def _laid_aside(self, output_list):
        """RETURN: None. What 'output_list' says stands below the directory of
        this playback, which is made for the first of them."""
        if not output_list: return
        if self.out_directory is None:
            self.out_directory = tempfile.mkdtemp(prefix=OUT_PREFIX)
        for message in output_list: _written(self.out_directory, message)

    def note_tuple(self):
        """RETURN: tuple of str, what is said after RESULTS: where the tree
        has moved on, and what that did to the book and to the output."""
        if self._moved_to is None: return ()
        line_list = ["NOTE: the files here are of revision=%s now"
                     % self._moved_to]
        if self._gone_n:
            line_list.append("      not booked: %i case(s) that are no longer "
                             "here" % self._gone_n)
        if self._newer_n:
            line_list.append("      not booked: %i case(s) with a verdict of "
                             "the files of now" % self._newer_n)
        if self.out_directory is not None:
            line_list.append("      the output of the red cases: %s"
                             % self.out_directory)
        return tuple(line_list)


def _fault_of(found, root, commit):
    """RETURN: None, where the CReport 'found' is the whole report of a run on
    'commit' that may be booked below 'root'; str, else: why not."""
    if found is None:           return "does not stand"
    if found.fault is not None: return found.fault
    if found.head["revision"] != commit:
        return "is of revision %s, the run was of %s" \
               % (found.head["revision"], commit)
    fault = report.hwut_fault_of(found.head)
    if fault is not None: return fault
    for message in found.message_tuple:
        fault = _fault_of_message(message, root)
        if fault is not None: return fault
    return None


def _fault_of_message(message, root):
    """RETURN: None, where the line 'message' of a report reads and names no
    place outside 'root'; str, else."""
    kind = message.get("kind")
    if kind == report.EVENT_KIND:
        return None if isinstance(message.get("event"), dict) \
               else "holds an event that is none"
    if kind == report.RECORD_KIND:   fault = fault_of(message)
    elif kind == report.OUTPUT_KIND: fault = fault_of_output(message)
    else:                            return "holds a line of kind '%s'" % kind
    if fault is not None:
        return "holds what may not be read: %s ('%s')" \
               % (fault, message.get("test"))
    name_iterable = [message["subject"]] if kind == report.OUTPUT_KIND \
                    else list(message["subjects"] or ()) + ["stdout"]
    for name in name_iterable:
        if not _inside_f(root, message, name):
            return "leads out of the project: directory %r, test %r, " \
                   "choice %r, file %r" \
                   % (message["directory"], message["test"],
                      message["choice"], name)
    return None


def _inside_f(root, message, subject):
    """RETURN: bool, True where the output 'subject' of the case that
    'message' names stands in the 'OUT/' of a directory below 'root', by its
    name and by where its links lead."""
    test = message["test"]
    if any("\0" in name for name in
           (message["directory"], test, message["choice"] or "", subject)):
        return False
    if os.path.basename(test) != test or test in ("", ".", ".."): return False
    place  = os.path.join(root, message["directory"])
    out    = os.path.join(place, OUT_DIRECTORY_NAME)
    target = _path_of(root, message, subject)
    try:
        return _below_f(place, root) and _below_f(target, out) \
               and _below_f(os.path.realpath(place), os.path.realpath(root)) \
               and _below_f(os.path.realpath(os.path.dirname(target)),
                            os.path.realpath(out))
    except ValueError:                 # another drive
        return False


def _below_f(path, top):
    """RETURN: bool, True where 'path' is 'top' or below it, as they are
    written."""
    path, top = os.path.normpath(path), os.path.normpath(top)
    return os.path.commonpath([path, top]) == top


def _path_of(root, message, subject):
    """RETURN: str, where the output 'subject' of the case that 'message'
    names stands below 'root'; "stderr": what it spoke there."""
    register = Bookkeeper(os.path.join(root, message["directory"]))
    return str(register.error_witness_path(message["test"], message["choice"])
               if subject == "stderr" else
               register.candidate_path(message["test"], message["choice"],
                                       subject))


def _of_case_f(output, record):
    """RETURN: bool, True where the 'case.output' 'output' is of the case of
    the 'platform.record' 'record'."""
    return all(output[key] == record[key]
               for key in ("directory", "test", "choice"))


def _written(root, output):
    """RETURN: None. The text of the 'case.output' 'output' stands in its file
    below 'root', byte for byte as the case gave it."""
    path = _path_of(root, output, output["subject"])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", errors="surrogateescape",
              newline="") as handle:
        handle.write(output["text"])


def _report_set(found):
    """RETURN: set of (directory or None, str), what the run there said in an
    event of the kind 'report'."""
    return {(message["event"].get("directory"), message["event"].get("text"))
            for message in found.message_tuple
            if message.get("kind") == report.EVENT_KIND
            and message["event"].get("kind") == "report"}


def _tree_of(root, record_list):
    """RETURN: CPlayedTree, the directories of 'record_list' that stand below
    'root', each with its tests as its configuration states them: the names
    of its GOOD files hang on them, and which cases there are."""
    entry_list = []
    for directory in sorted({record["directory"] for record in record_list}):
        place = os.path.join(root, directory)
        if not os.path.isdir(place): continue
        inherited, _ = ascended_spec(place)
        app_set      = explore(place, inherited=inherited).app_set
        entry_list.append(CPlayedEntry(
            directory, app_set,
            frozenset((app.source_file, choice) for app in app_set
                      for choice in app.choice_db)))
    tree      = CPlayedTree(entry_list)
    tree.root = root
    return tree
