"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE SANITIZE COMMANDS AS FACES -- one face per command,
         'hwut.sanitize.<command> <concerned entity>' (ruled 2026-11-29,
         replacing E-125's 'hwut.sanitize <command> ...'); and the
         judgement of every aspect, which propose, apply and the faces
         share.

    hwut.sanitize.<command> <concerned entity> [--directory=<path>]

THE COMMANDS ARE THE LINES OF A PROPOSAL (services E-125). What
'hwut.sanitize.propose' writes, line by line, each face does one at a
time, and 'hwut.sanitize.apply <file>' does for every line a file
still holds. A command's word in the file and its face's last name are
one word. The verb names the ACT; the entity names what it acts on,
relative to '--directory' (the current directory where none is given):

    remove <dir>/TMP/session     a session's wreckage
    remove <dir>/TMP/lock        a lock whose holder is gone
    remove <dir>/OUT             the application's product space
    remove <dir>/TMP             the transient root whole (E-24)
    forget <dir>/<test> [<choice>]
                                 an ORPHAN: every record of a case the
                                 configuration no longer offers --
                                 nominals, candidates, book entry,
                                 register id -- through 'hwut.remove'
    move   <dir>/<test> <new-dir>
                                 an orphan whose application stands in
                                 <new-dir> now, with nothing recorded of
                                 it there: its records carried after it,
                                 through 'hwut.move' (E-131)
    unlink_good <dir>/GOOD/<case>.link
                                 a link of a GOOD case that is broken or
                                 doubled: the '.link' file goes, the
                                 text it named stays
    unlink_requirement <dir>/<test> [<choice>] <requirement link>
                                 a link that names no requirement id: the
                                 link leaves the test header's 'requirements'
                                 list
    rename <old id> <new id>     a link in an old spelling, or a slip of
                                 a row of 'requirement_db.csv': the links and
                                 'names' follow, through
                                 'hwut.requirements.rename' (spec/47 2.4)
    ignore <dir>/<file>          a file the tree should not judge: named
                                 in the directory's ignore list
    book   <dir>/<test> [<choice>]
                                 a nominal stands and the book
                                 disagrees: the standing nominal is
                                 entered as accepted; nothing runs,
                                 nothing in GOOD/ moves
    remark <dir>/<test> [<choice>]
                                 a nominal breaks its own constraints
                                 (E-123): the findings are written into
                                 it where they were made, and the book
                                 is stained 'constraint'
    run    <dir> <target>        the project's own verb (E-7), through
                                 'hwut.execute', in <dir> and below
    root   [<dir>]               no 'HWUT_ROOT/setup.conf' stands in or above
                                 <dir>: the file is written there, with
                                 its 'language-setup' table (E-25).
                                 WITH NO <dir> IT ASKS: a menu of the
                                 repository roots at or above (git,
                                 mercurial, svn, jujutsu, bazaar, darcs,
                                 pijul, fossil), the current directory,
                                 and 'q' to quit
                                 BELOW A ROOT IT REFUSES: a root below a
                                 root is a project of its own, never run
                                 from above (intend/45 R-3). Nothing
                                 writes one; 'sub-root' is retired
                                 (2026-11-22, D-89)

EVERY COMMAND JUDGES AGAIN BEFORE IT ACTS. The entity says WHAT; the
tree at this moment says WHETHER. A command whose entity sanitize would
not propose now is REFUSED, by name and reason: a lock whose holder
lives, a record whose case is offered, an application that stands and
cannot be explored (UNREACHABLE, not orphaned), a directory whose
exploration faults, a disagreement that is no longer one. A thing that
no longer stands at all is NOTHING TO DO, not a fault. What 'remove'
takes is decided by the path: a path that is none of the four is
refused -- this face is not 'rm'.

THE RE-RUN TRIGGER (ruled 2026-09-05). A command that ACTED has changed
what the recordings of its directory rest on, so every test application
there is TOUCHED: younger than every recording, every refreshing face
runs it next time it is asked. 'run' touches every directory below its
own.

'hwut.sanitize' ALONE does nothing: it refuses and names the faces.

EXIT STATUS (E-1, services/_exit.py):
    0  done, or nothing to do
    1  the command was refused by the tree, or failed while acting
    2  the command line cannot be read
______________________________________________________________________________
"""
import os
from hwut.auxiliary.terminal import is_terminal
from hwut.auxiliary.requirement_spelling import refusal_text, OLD_UNLINK_VERB
import sys
from   dataclasses import dataclass, field

from .lib.face import write_refusal
from ..auxiliary.directory_mutex import (MkdirMutex,
                                                             LOCK_DIRECTORY_NAME)
from ..engine.bookkeeper.api import (Bookkeeper, STORE_DIRECTORY_NAME, standing_book_path,
                                                             GOOD_OWNED_FILE_TUPLE,
                                                             TestIdFault,
                                                             key_parts_of,
                                                             nominal_stands_f, file_row_split)
from ..engine.operations.run.multi_execute import SESSION_DIRECTORY_NAME
from   ._exit import E_ExitCode
from ..engine.orchestrator.exploration.selection import naming_of

#  A record's TEST PART ends in one of these: it is the source file
#  whole. The set is the languages a test application is written in;
#  a language absent here is one whose records this face passes over,
#  which is the safe way to be wrong.
SOURCE_EXTENSION_SET   = frozenset((
    "py", "sh", "bash", "lua", "pl", "rb", "c", "cpp", "cc", "bas",
    "exe", "bat", "ps1", "js", "ts", "vhd", "v", "sv"))

#  THE TWO GROUNDS' NAMES ARE 'auxiliary/no_entry.py's, referred to.
from hwut.auxiliary.shown_path import shown_path
from ..auxiliary.no_entry import (OUT_DIRECTORY_NAME,       # noqa: E402,F401
                                      TRANSIENT_DIRECTORY_NAME,
                                      OWN_GROUND_NAME_TUPLE)
TRANSIENT_ROOT_TUPLE   = OWN_GROUND_NAME_TUPLE    # services E-24

#  What a bare proposal asks about. Not the targets: running somebody's
#  script is never implied.
ASPECT_TUPLE = ("session", "lock", "out", "directories", "orphans", "books",
                "constraints", "links", "relations", "caps", "get_data")
#  Asked for by name only; a bare proposal never takes the candidates.
EXPLICIT_ASPECT_TUPLE = ("transient", "wallflowers")


@dataclass(frozen=True)
class CIssueKind:
    """ONE KIND OF INSANITY: its name, the command that heals it, and
    the comment a proposal writes above its block -- the problem, then
    what the command heals."""
    name:         str
    verb:         str
    comment_list: tuple


#  THE KINDS, IN THE ORDER A PROPOSAL WRITES THEIR BLOCKS. One kind, one
#  block, one comment (E-125): issues of a kind stand in adjacent lines.
#  BY CONSEQUENCE (CR-8, 2026-11-20): what loses or keeps an acceptance
#  first, the rubbish a run makes again after it.
ISSUE_KIND_TUPLE = (
    CIssueKind("directory-moved", "move", (
        "DIRECTORY MOVED: 'HWUT_ROOT/directories.txt' records a TEST directory",
        "that does not stand, and ONE directory holding a book stands that",
        "the roster does not know (CR-3) -- moved, and nothing run since.",
        "'move' replaces the roster entry and carries the labels' targets",
        "after it; the books moved with the directory. To drop it instead,",
        "write 'forget <dir>'.")),
    CIssueKind("directory-gone", "forget", (
        "DIRECTORY GONE: 'HWUT_ROOT/directories.txt' records a TEST directory",
        "that does not stand; the run fails it (CR-2).",
        "'forget' drops the roster entry and the labels' targets below it.",
        "WAS IT MOVED? Then 'move <old> <new>' carries the labels instead;",
        "a likely new place is noted.")),
    CIssueKind("orphan-moved", "move", (
        "ORPHAN, APPLICATION MOVED: records name a test application that",
        "stands in ANOTHER directory now, where nothing is recorded of it.",
        "'move' carries every record after it -- nominals, candidates, book",
        "entry -- through 'hwut.move'; nothing is lost. To drop the records",
        "instead, write 'forget <dir>/<test>'.")),
    CIssueKind("orphan-test", "forget", (
        "ORPHAN, APPLICATION GONE: records name a test application that no",
        "longer stands in its directory. Where it stands elsewhere and is",
        "RECORDED there already, or stands in several places, the line",
        "says so.",
        "'forget' drops every record of the test: nominals, candidates,",
        "book entry, register id. WAS IT RENAMED? Then 'hwut.rename <old>",
        "-to <new>' carries the records instead; a likely pair is noted.")),
    CIssueKind("orphan-choice", "forget", (
        "ORPHAN, CHOICE NOT OFFERED: the application stands and is",
        "understood, and does not name that choice.",
        "'forget' drops every record of the choice: nominals, candidates,",
        "book entry, register id. WAS IT RENAMED? Then 'hwut.rename <test>",
        "<old> -to <new>' carries the records instead; a likely pair is",
        "noted.")),
    CIssueKind("book-lacks", "book", (
        "BOOK BEHIND: a nominal stands in GOOD/, and the book has no entry",
        "for the case (E-41).",
        "'book' enters the standing nominal as accepted; nothing runs,",
        "nothing in GOOD/ moves.")),
    CIssueKind("constraint", "remark", (
        "CONSTRAINT BROKEN: a nominal held against itself breaks its",
        "constraints, or never binds a variable they name (E-123).",
        "'remark' writes each finding into the nominal after the line that",
        "caused it -- a variable never bound at the head -- and stains the",
        "book 'constraint'. Nothing is removed; mend the nominal.")),
    CIssueKind("caps-elsewhere", "move_caps", (
        "CAPS FOR A TOOLBOX NOBODY DEFINES: a header's or a 'hwut.conf''s",
        "caps name it -- the run refuses them before it begins, not run in",
        "an unspecified manner (run O-47, O-58).",
        "'move_caps <dir>/<file> <toolbox>' makes every such block one of",
        "the toolbox that promises what its tests need; a block",
        "standing for that toolbox keeps its own words. A 'hwut.conf'",
        "whose tests need several toolboxes is left to you, said.")),
    CIssueKind("link-broken", "unlink_good", (
        "LINK NAMES NOTHING: a '.link' stands in place of a case's GOOD and",
        "cannot be followed -- its text is gone, it names another link,",
        "or it reaches beyond its root (bookkeeper B-32).",
        "'unlink' removes the link; the case then has no GOOD, and is",
        "accepted anew or linked anew ('hwut.good.link').")),
    CIssueKind("link-twice", "unlink_good", (
        "TWO NOMINALS FOR ONE CASE: a '.txt' and a '.link' stand for it;",
        "the '.txt' is what is read (bookkeeper B-32).",
        "'unlink' removes the link; the case keeps its own '.txt'.")),
    CIssueKind("link-renamed", "rename", (
        "LINK TO AN OLD ID: a link names no row of 'requirement_db.csv' -- an",
        "old spelling the old-to-new table knows, or a slip near a row.",
        "'rename <old> <new>' makes every link and 'names' entry that names",
        "the old id name the new one ('hwut.requirements.rename'). A commented",
        "line is only NEAR -- an id the run's LINK ERROR names: uncomment",
        "it where it is the one meant.")),
    CIssueKind("link-unknown", "unlink_requirement", (
        "LINK TO NO REQUIREMENT: a link names no row of 'requirement_db.csv' -- a",
        "requirement retired, or never written down.",
        "'unlink_requirement <run> <link>' takes the link out of the test's",
        "header; the other links stay. Commented where a 'rename' above",
        "may be what was meant: keep one.")),
    CIssueKind("session", "remove", (
        "SESSION WRECKAGE: a 'TMP/session/' outlived its run; nothing reads",
        "it between runs, and the next run makes its own.",
        "'remove' deletes the directory.")),
    CIssueKind("lock", "remove", (
        "DEAD LOCK: a 'TMP/lock/' whose holder is gone, or which cannot",
        "name its holder; honoured, it blocks the directory for ever.",
        "'remove' deletes it. A holder alive by then is refused.")),
    CIssueKind("out", "remove", (
        "PRODUCT SPACE: 'OUT/' is the application's scratch, rewritten by",
        "the next run that uses it.",
        "'remove' deletes it. A directory a live run holds is refused.")),
    CIssueKind("transient", "remove", (
        "TRANSIENT ROOT: 'OUT/' or 'TMP/' whole, the candidates with them",
        "-- all of it a run can make again (E-24).",
        "'remove' deletes it. A directory a live run holds is refused.")),
    CIssueKind("wallflower", "ignore", (
        "WALLFLOWER: a file in a test directory no carrier speaks for -- no",
        "test, not ignored (exploration R-102, R-103). 'ignore' writes its",
        "name into its directory's 'hwut.conf'. A line deleted leaves it a",
        "wallflower: give it a '@hwut' block, an 'apps' entry, or remove it.",
        "Asked for by '--wallflowers' alone.")),
    CIssueKind("target", "run", (
        "TARGET: the project's own verb, asked for by '--target' (E-7).",
        "'run' calls it through 'hwut.execute' in the directory and every",
        "directory below that binds it.")),
    CIssueKind("get-data", "root", (
        "NO 'get_data': the root's 'HWUT_ROOT/setup.conf' does not say how",
        "the configuration management is asked, and 'hwut.run' refuses",
        "(intend/53 V-19). 'root' enters the block of the repository found",
        "at or above the root -- a revision named by hand, 'LUCA', where none",
        "hwut can ask stands.")),
    CIssueKind("root", "root", (
        "NO BOUNDARY: no 'HWUT_ROOT/setup.conf' stands in or above this directory.",
        "A tree needs one: it is the root every path is relative to, and",
        "the place 'HWUT_ROOT/labels.txt' stands (E-25).",
        "'root' writes the file, with its 'language-setup' table, into the",
        "directory named. ONE line stands; to place it elsewhere, comment",
        "that line and uncomment another -- or name any directory.")),
)
ISSUE_KIND_DB = {kind.name: kind for kind in ISSUE_KIND_TUPLE}
FEATURE_KIND_SET = frozenset(("link-renamed", "link-unknown"))

#  The verbs, each once, in the order their first kind stands.
#  (The verbs keep their order of before CR-8: the help names them.)
#  'sub-root' is retired (ruled 2026-11-22, D-89): a project of its own
#  inside a tree is not written by hwut ('RETIRED_VERB_DB').
VERB_TUPLE = ("remove",) \
             + tuple(v for v in dict.fromkeys(kind.verb
                                               for kind in ISSUE_KIND_TUPLE)
                     if v != "remove")
RETIRED_VERB_DB = {
    #  'unlink' SPLIT IN TWO (2026-11-29): a GOOD case's link and a test
    #  header's requirement link are fundamentally different acts.
    "unlink": "'unlink' is two commands now => 'unlink_good "
              "<dir>/GOOD/<case>.link' (a GOOD file changes), "
              "'unlink_requirement <dir>/<test> [<choice>] <requirement link>' (a "
              "test header loses one link)",
    #  THE FEATURE TREE'S COMMANDS LEFT WITH IT (spec/47 3.4): hwurq's.
    "feature": "'feature' writes a file of the requirement tree: hwurq's => "
               "hwurq.sanitize.requirement",
    "retire": "'retire' retires a feature of the tree: hwurq's => "
              "hwurq.sanitize.retire",
    "matrix_forget": "'matrix_forget' edits the tree's MATRIX.csv: hwurq's "
                     "=> hwurq.sanitize.matrix_forget",
    "matrix-forget": "'matrix-forget' edits the tree's MATRIX.csv: hwurq's "
                     "=> hwurq.sanitize.matrix_forget",
    "published-follow": "'published-follow' is retired: PUBLISHED.csv goes "
                        "(intend/47) => 'rename <old> <new>' renames a "
                        "link",
    "sub-root": "'sub-root' is retired: a root below a root is a project of "
                "its own, never run from above => keep the tree one project, "
                "or move the directory out of it",
}
#  THE OLD SPELLING OF 'unlink_requirement' (intend/64 T-2): refused,
#  naming the new one.
RETIRED_VERB_DB[OLD_UNLINK_VERB] = refusal_text(OLD_UNLINK_VERB)


@dataclass(frozen=True)
class CIssue:
    """
    ONE INSANITY FOUND: its kind, the directory it stands in (absolute),
    and the words that name it there -- ('TMP/session',) for a path,
    (test,) or (test, choice) for a case, (target,) for a target.
    'payload' is what the healing needs and the naming does not -- the
    placed remarks of a 'constraint' -- and takes no part in equality.
    'note' is what a reader of the proposal should know about this ONE
    line -- "possibly moved to ..." -- written after it as '# <note>'
    and ignored by every reader of commands (E-130).
    """
    kind:      str
    directory: str
    word_tuple: tuple
    payload:   object = field(default=None, compare=False)
    note:      object = field(default=None, compare=False)
    #  AN ALTERNATIVE, NOT THE PROPOSAL: written with '#' before it, so
    #  it is not done unless the reader uncomments it (the 'root'
    #  candidates).
    commented_f: bool = field(default=False, compare=False)

    def verb(self):
        """RETURN: str, the command that heals this issue."""
        return ISSUE_KIND_DB[self.kind].verb

    def entity(self, base):
        """
        RETURN: str, the concerned entity as a command line spells it,
                relative to 'base':
                    remove  <dir>/TMP/session
                    forget  <dir>/<test> [<choice>]
                    move    <dir>/<test> <new-dir>
                    run     <dir> <target>
                    root    <dir>
        """
        where = shown(base, self.directory).replace(os.sep, "/")
        if self.kind in FEATURE_KIND_SET:
            from ..engine.orchestrator.exploration.link_rename \
                import word_text
            if self.kind == "link-unknown":
                return " ".join((shown(base, os.path.join(
                    self.directory, self.word_tuple[0])).replace(os.sep, "/"),)
                    + tuple(word_text(each) for each in self.word_tuple[1:]))
            return " ".join(word_text(each) for each in self.word_tuple)
        if self.verb() == "root" or self.kind == "directory-gone":
            return where
        if self.kind == "directory-moved":
            return "%s %s" % (where, shown(base, self.word_tuple[0])
                                     .replace(os.sep, "/"))
        if self.verb() == "run":
            return "%s %s" % (where, self.word_tuple[0])
        if self.verb() == "move":
            head = self.word_tuple[0] if where == "." \
                   else "%s/%s" % (where, self.word_tuple[0])
            return "%s %s" % (head, shown(base, self.word_tuple[1])
                                    .replace(os.sep, "/"))
        head = self.word_tuple[0] if where == "." \
               else "%s/%s" % (where, self.word_tuple[0])
        return " ".join((head,) + tuple(self.word_tuple[1:]))

    def line(self, base):
        """RETURN: str, the proposal's line: '<command> <entity>', and
                   '  # <note>' after it where the issue carries one."""
        entity = self.entity(base)
        text   = "%s %s" % (self.verb(), entity)
        #  A NOTE MAY SPELL A COMMAND (CR-6): then it is made from the
        #  entity as this line spells it, so it runs where the line does.
        note   = self.note(entity) if callable(self.note) else self.note
        if note: text += "  # %s" % note
        if self.commented_f: text = "# " + text
        return text


def root_issue_list(directory):
    """
    RETURN: list[CIssue], one 'root' issue per place a boundary is
            offered at ('_boundary.candidate_list'): the repository
            roots at or above 'directory', then 'directory' itself.
            THE FIRST THAT CAN BE WRITTEN IN is the proposal; the
            others are COMMENTED alternatives, and one that cannot be
            written in says so.
    """
    from ._boundary import candidate_list, writeable_f
    candidate = candidate_list(directory)
    chosen    = next((path for path, _ in candidate if writeable_f(path)),
                     None)
    return [CIssue("root", path, (),
                   note=what if writeable_f(path)
                        else "%s; no write access" % what,
                   commented_f=(path != chosen))
            for path, what in candidate]


def root_asked(directory, write, ask):
    """
    RETURN: str, the directory the person chose for the boundary, as
                 the command 'root <dir>' takes it -- relative to
                 'directory'
            None, where they quit: nothing is to be written

    THE MENU OF 'hwut.sanitize.root' WITH NO DIRECTORY (ruled
    2026-10-08): the repository roots at or above, the current
    directory, and 'q'. It speaks the checklist's idiom: a number in
    brackets picks, the prompt is '> ', an answer that picks nothing is
    said and asked again. 'ask' reads one answer after a prompt and
    raises EOFError where nobody can answer -- which quits.
    """
    from ._boundary import (candidate_list, writeable_f,
                                        ROOT_CONF_NAME)
    candidate = candidate_list(directory)
    write("no '%s' stands in or above '%s'. Where shall it go?"
          % (ROOT_CONF_NAME, directory))
    width = max(len(shown(directory, path)) for path, _ in candidate)
    for n, (path, what) in enumerate(candidate, 1):
        write("  [%d]  %-*s  %s%s"
              % (n, width, shown(directory, path), what,
                 "" if writeable_f(path) else " -- no write access"))
    write("  [q]  quit -- nothing is written")
    allowed = [str(n) for n in range(1, len(candidate) + 1)] + ["q"]
    while True:
        try:
            answer = ask("> ").strip()
        except (EOFError, KeyboardInterrupt):
            write("")
            return None
        if answer in allowed: break
        write("  (not one of %s: '%s')"
              % (", ".join("[%s]" % a for a in allowed), answer))
    if answer == "q": return None
    return shown(directory, candidate[int(answer) - 1][0])


class DirectoryLive(Exception):
    """A directory whose lock names a live holder: refused whole."""
    pass


def shown(root, path):
    """RETURN: str, the path as it reads from the run's root."""
    try:               return shown_path(os.path.relpath(path, root))
    except ValueError: return path


def live_holder_of(directory):
    """
    RETURN: dict, the holder 'TMP/lock/' names, where it is STILL ALIVE
                  or its liveness cannot be told -- unknown is not dead.
            None, where no lock stands or its holder is gone.

    The liveness is asked through the mutex's OWN predicate -- the same
    one 'acquire' uses to decide it may break a lock -- so this face and
    the runner cannot disagree about who is alive.
    """
    if not os.path.isdir(os.path.join(directory, LOCK_DIRECTORY_NAME)):
        return None
    mutex  = MkdirMutex(directory)
    holder = mutex.holder()
    if mutex._holder_is_gone(holder): return None
    return holder or {}


def refuse_live(root, directory):
    """RETURN: None. Raises DirectoryLive where a live run holds
               'directory': nothing there is touched."""
    holder = live_holder_of(directory)
    if holder is None: return
    raise DirectoryLive("%s: 'TMP/lock' names a live holder (pid %s); "
                        "nothing here is touched"
                        % (shown(root, directory), holder.get("pid", "?")))


def file_n_of(path):
    """RETURN: int, the files below 'path'."""
    return sum(len(f) for _, _, f in os.walk(path))


# -- THE JUDGEMENT: one function per aspect --------------------------------
def session_issue_list(directory):
    """
    RETURN: list[CIssue], the 'TMP/session/' that survived its run -- or
            none.

    A session's sinks are read on 'done' and deleted; the directory
    leaves with the session. One that stands between runs is the
    wreckage of a session that did not finish, and NOTHING READS IT --
    the next run makes its own.
    """
    if not os.path.isdir(os.path.join(directory, SESSION_DIRECTORY_NAME)):
        return []
    return [CIssue("session", directory, (SESSION_DIRECTORY_NAME,))]


def lock_issue_list(directory):
    """
    RETURN: list[CIssue], a 'TMP/lock/' WHOSE HOLDER IS GONE -- or none.

    A LIVE LOCK IS NEVER NAMED. It is a running test's claim on its
    directory, and breaking it is how two runs come to write one
    store. WHERE THE PLATFORM CANNOT ANSWER, THE LOCK STAYS: unknown is
    not dead, and a face that removes on 'I could not tell' is worse
    than one that leaves rubbish. A claim that cannot name its claimant
    at all is gone: honoured, it would block the directory for ever.
    """
    if not os.path.isdir(os.path.join(directory, LOCK_DIRECTORY_NAME)):
        return []
    if live_holder_of(directory) is not None: return []
    return [CIssue("lock", directory, (LOCK_DIRECTORY_NAME,))]


def out_issue_list(root, directory):
    """
    RETURN: list[CIssue], an 'OUT/' that holds files -- or none.

    Raises DirectoryLive where a live run holds the directory: it reads
    'OUT/' as its subjects DURING the run. Between runs it is scratch.
    """
    path = os.path.join(directory, OUT_DIRECTORY_NAME)
    if not os.path.isdir(path) or file_n_of(path) == 0: return []
    refuse_live(root, directory)
    return [CIssue("out", directory, (OUT_DIRECTORY_NAME,))]


def transient_issue_list(root, directory):
    """
    RETURN: list[CIssue], each transient root of the directory, 'OUT/'
            and 'TMP/', whole (E-24).

    Raises DirectoryLive where 'TMP/lock/' names a holder that is STILL
    ALIVE, or whose liveness cannot be told: the directory is refused
    entire -- 'OUT/' included, since the live run reads it.
    """
    refuse_live(root, directory)
    return [CIssue("transient", directory, (name,))
            for name in TRANSIENT_ROOT_TUPLE
            if os.path.isdir(os.path.join(directory, name))]


def offered_key_set(app_set):
    """
    RETURN: set[(str, str|None)], every (test, choice) the directory's
            configuration OFFERS -- the test keyed as a record is
            (configuration.key_name: the source file WHOLE).

    This is the measure an orphan is judged against, so it is taken
    from EXPLORATION and never from the file system: what the
    framework would run is what the framework should keep.
    """
    result = set()
    for app in app_set:
        for choice in app.choice_db:
            result.add((app.source_file, choice))
    return result


def record_key_of(name):
    """
    RETURN: (test, choice), the case a record file NAMES --
                'test-x.py--basic.txt'          -> ('test-x.py', 'basic')
                'test-x.py.stdout'              -> ('test-x.py', None)
                'test-x.py--basic.stdout.when'  -> ('test-x.py', 'basic')
            None, where the name is not a record's.

    THE GATE IS THAT THE TEST PART CARRIES A SOURCE EXTENSION. A record
    is keyed by the source file WHOLE (configuration.key_name), so
    'test-x.py' and 'regression-1.py' both qualify and 'notes.md' and
    'book.csv' do not. A PREFIX WOULD BE THE WRONG GATE: this
    tree holds applications named 'regression-1.py' and
    'verify_signature.sh', and a face that judged only 'test-*' would
    pass over their records in silence.

    A FILE IT CANNOT NAME IS SOMEBODY'S -- a note, a fixture, a
    checked-in artefact -- and is never offered for removal.
    """
    #  THE NAMING IS THE BOOKKEEPER'S: it wrote the key, it reads it
    #  back. This face adds only the gate it alone knows -- which
    #  extensions name a source file in this tree.
    parts = key_parts_of(name)
    if parts is None:                    return None   # no subject part
    test, choice, _subject = parts
    _, dot, extension = test.rpartition(".")
    if not dot or extension not in SOURCE_EXTENSION_SET:
        return None
    return test, choice


def orphan_issue_list(directory, app_set):
    """
    RETURN: [0] list[CIssue], every case recorded here -- by a nominal
                under 'GOOD/', a candidate under 'TMP/store/', or an
                entry in the book -- that the configuration no longer
                offers: 'orphan-test' (test,) where the application is
                gone, once per test; 'orphan-choice' (test, choice)
                where the application stands and names no such choice.
            [1] list[str], the cases found and NOT proposed, with why.

    A RECORD IS NEVER AN ORPHAN WHERE EXPLORATION DOES NOT OFFER THE
    APPLICATION AND THE FILE STILL STANDS. Only the case where the
    framework cannot see an application AT ALL is spared: it is
    UNREACHABLE, which is a fault in the configuration and not rubbish
    on the disk. Where exploration DOES offer the application and has
    no such CHOICE, the record is a reliable orphan -- the configuration
    was read, it was understood, and it does not name that choice.

    A CHOICE-LESS RECORD OF A TEST THAT STANDS cannot be named: 'forget
    <test>' is the whole test, and would take the offered choices with
    it. It is said, not proposed.

    The caller refuses this aspect outright for a directory whose
    exploration raised a fault: a tree that cannot be read cannot be
    judged.
    """
    offered = offered_key_set(app_set)
    #  A DIRECTORY THAT OFFERS NOTHING IS STILL JUDGED (CR-5, 2026-11-20):
    #  its last test moved out or was deleted, and its records are the
    #  very orphans this aspect exists for. The UNREACHABLE case -- a file
    #  that stands and is not offered -- is spared below, record by
    #  record, exactly as where something is offered.
    known_test_set = set(t for t, _ in offered)

    case_set = set()
    for holder in ("GOOD", STORE_DIRECTORY_NAME):
        base = os.path.join(directory, holder)
        if not os.path.isdir(base): continue
        for name in sorted(os.listdir(base)):
            if name in GOOD_OWNED_FILE_TUPLE: continue    # the book's
            if not os.path.isfile(os.path.join(base, name)): continue
            key = record_key_of(name)
            if key is not None: case_set.add(key)
    bookkeeper = Bookkeeper(directory)
    #  THROUGH THE DOOR: what is recorded is 'tests()' and 'choices()';
    #  the book's own shape stays behind it.
    #  A ROW OF AN EXTRA OUTPUT FILE ('a//r.json') IS NO CHOICE: it is a
    #  subject of its choice, and stands or goes with it (services E-268).
    for test in bookkeeper.tests():
        for choice in bookkeeper.choices(test):
            if choice is not None and file_row_split(choice) is not None:
                continue
            case_set.add((test, choice))

    shared_set = naming_of(app_set).same_nominal_set
    issue_db  = {}
    note_list = []
    for test, choice in sorted(case_set, key=lambda k: (k[0], k[1] or "")):
        if (test, choice) in offered: continue
        #  A DECLARED OUTPUT FILE'S NOMINAL, 'test--report.stock.csv', reads
        #  back as choice 'report.stock' (the key cannot tell where the
        #  choice ends): its offered choice keeps it. Never deleted, so the
        #  doubt goes to keeping.
        if choice is not None and "." in choice \
           and (test, choice.partition(".")[0]) in offered: continue
        #  A SHARED NOMINAL ('same', B-30) is spelt without its choice.
        if choice is None and test in shared_set: continue
        if test not in known_test_set:
            #  THE APPLICATION STILL STANDS AND EXPLORATION DOES NOT
            #  OFFER IT: unreachable. Deleting its records would destroy
            #  an acceptance to tidy a directory.
            if os.path.exists(os.path.join(directory, test)): continue
            issue_db.setdefault((test,), CIssue("orphan-test", directory,
                                                (test,)))
        elif choice is None:
            note_list.append("%s: the choice-less records of '%s' name no "
                             "offered case; forgetting '%s' alone would "
                             "take the whole test -- not proposed"
                             % (shown_path(directory), test, test))
        else:
            issue_db[(test, choice)] = CIssue("orphan-choice", directory,
                                              (test, choice))
    _note_renames(issue_db, case_set, offered, directory)
    return [issue_db[k] for k in sorted(issue_db)], note_list


class CCommandNote:
    """A note that spells a command (E-234 CR-6): 'pattern' takes the
    entity as its line spells it and 'word', the new name or place -- so
    the command runs where the line does."""

    def __init__(self, pattern, word):
        """RETURN: None."""
        self.pattern, self.word = pattern, word

    def __call__(self, entity):
        """RETURN: str, the note for the line spelling 'entity'."""
        return self.pattern % (entity, self.word)


def _note_renames(issue_db, case_set, offered, directory):
    """
    RETURN: None. Every orphan in 'issue_db' that has ONE likely new name
            in its directory carries the note 'renamed? hwut.rename <old>
            -to <new>' (CR-6, 2026-11-20):

                orphan-test    exactly one offered application has
                               nothing recorded and offers the very
                               choices recorded of the orphan
                orphan-choice  exactly one choice of that application is
                               orphaned, and exactly one offered choice
                               of it has nothing recorded

    A RENAME FORGOTTEN IS NOT A DELETION: 'forget' drops the accepted
    output, 'hwut.rename' carries it. The note only points; the line
    stays 'forget', since a guess must never act.
    """
    recorded_test_set = set(t for t, _ in case_set)
    offered_db = {}
    for test, choice in offered:
        offered_db.setdefault(test, set()).add(choice)
    fresh_list = [t for t in sorted(offered_db)
                  if t not in recorded_test_set
                  and not recorded_f(directory, t)]
    for key, issue in list(issue_db.items()):
        if issue.kind == "orphan-test":
            old    = key[0]
            wanted = set(c for t, c in case_set if t == old and c is not None)
            pair   = [t for t in fresh_list if offered_db[t] == wanted]
            if len(pair) != 1: continue
            note = CCommandNote("renamed? hwut.rename %s -to %s", pair[0])
        else:
            test, old = key
            orphan_list = [k for k in issue_db
                           if issue_db[k].kind == "orphan-choice"
                           and k[0] == test]
            fresh_choice = sorted(c for c in offered_db.get(test, ())
                                  if (test, c) not in case_set)
            if len(orphan_list) != 1 or len(fresh_choice) != 1: continue
            note = CCommandNote("renamed? hwut.rename %s -to %s",
                                fresh_choice[0])
        issue_db[key] = CIssue(issue.kind, issue.directory, issue.word_tuple,
                               payload=issue.payload, note=note)


def directory_issue_tuple(start, exploration, wish=None):
    """
    RETURN: [0] list[CIssue], one per TEST directory the roster records
                that does not stand below 'start' (CR-3):
                    'directory-moved' (new,)  where exactly ONE such entry
                                     is missing and exactly ONE explored
                                     directory holds a book the roster
                                     does not know -- it moved, and
                                     nothing ran since
                    'directory-gone'  ()      else, noted 'moved? ...'
                                     where exactly one explored directory
                                     holding a book bears the same name
            [1] list[str], what could not be judged, with why.

    'exploration' is the walk below 'start': (relative, result) pairs.
    THE ROSTER STORES NO NAMES, by design: a directory moved and RUN since
    is on the roster already, and nothing pairs it with the one that went
    -- the note names a likely place, and a guess never acts.
    """
    from ..engine.bookkeeper import roster
    tree_root = roster.root_of(start)
    if tree_root is None: return [], []
    if wish is not None and not wish.states_no_case_rule_f():
        return [], ["directories not judged -- the wish asks of cases, and "
                    "a directory that does not stand offers none"]
    entry_set = set(roster.entry_tuple(tree_root))
    gone_list = [roster.directory_of(tree_root, entry)
                 for entry in roster.gone_tuple(tree_root, start)]
    if not gone_list: return [], []
    booked_list = [os.path.normpath(os.path.join(start, where))
                   for where, _ in exploration
                   if standing_book_path(os.path.join(start, where))
                      is not None]
    fresh_list = [d for d in booked_list
                  if roster.entry_of(tree_root, d) not in entry_set]
    if len(gone_list) == 1 and len(fresh_list) == 1:
        return [CIssue("directory-moved", gone_list[0], (fresh_list[0],))], []
    issue_list = []
    for gone in gone_list:
        name = os.path.basename(os.path.dirname(gone))
        pair = [d for d in booked_list
                if os.path.basename(os.path.dirname(d)) == name]
        note = None
        if len(pair) == 1:
            note = CCommandNote("moved? hwut.sanitize.move %s %s",
                                shown(os.getcwd(), pair[0])
                                .replace(os.sep, "/"))
        issue_list.append(CIssue("directory-gone", gone, (), note=note))
    return issue_list, []


def labels_carried(tree_root, old, new):
    """
    RETURN: int, how many label targets below the TEST directory 'old'
            (absolute) were carried below 'new' (absolute) -- or dropped,
            where 'new' is None (CR-3). The labels file is rewritten only
            where a target changed.
    """
    from .lib.labels._file import read_entry_db, write_entry_db
    entry_db = read_entry_db(tree_root)
    head = os.path.relpath(old, tree_root).replace(os.sep, "/") + "/"
    fresh = None if new is None \
            else os.path.relpath(new, tree_root).replace(os.sep, "/") + "/"
    result, changed = {}, 0
    for (file, choice), label_set in entry_db.items():
        if not file.startswith(head):
            result[(file, choice)] = label_set; continue
        changed += 1
        if fresh is not None:
            result[(fresh + file[len(head):], choice)] = label_set
    if changed: write_entry_db(tree_root, result)
    return changed


def recorded_f(directory, test):
    """
    RETURN: bool, whether anything is recorded of 'test' in that test
            directory -- a nominal of any choice in GOOD/, or a row in
            'BOOK/book.csv'.
    """
    good = os.path.join(directory, "GOOD")
    if os.path.isdir(good) and any(
            record_key_of(name) is not None
            and record_key_of(name)[0] == test
            for name in os.listdir(good)
            if name not in GOOD_OWNED_FILE_TUPLE):
        return True
    try:
        return test in Bookkeeper(directory).book()
    except TestIdFault:
        return True


def moved_issue_of(issue, home_list, root):
    """
    RETURN: CIssue, what to propose for an orphan whose application is
            gone from its directory, given 'home_list' -- the OTHER test
            directories (absolute) an application of that name stands
            in, named in a note as they read from 'root':

                none                     the issue as it is: 'forget'
                ONE, nothing recorded    'orphan-moved': 'move' the
                there                    records after the application
                ONE or more, recorded    'forget', noted 'recorded anew
                there                    in <dir>': the move was an add
                                         and a remove, and the add is done
                several, else            'forget', noted 'possibly moved
                                         to <dir>, ...': which, nobody
                                         can know

    A MOVE IS AN ADD PLUS A REMOVE (E-131): where the other side already
    holds its own records, only the remove is left.
    """
    if not home_list: return issue
    test = issue.word_tuple[0]
    recorded_list = [d for d in home_list if recorded_f(d, test)]
    if len(home_list) == 1 and not recorded_list:
        return CIssue("orphan-moved", issue.directory, (test, home_list[0]))
    if recorded_list:
        note = "recorded anew in %s" % ", ".join(
                   shown(root, d).replace(os.sep, "/") for d in recorded_list)
    else:
        note = "possibly moved to %s" % ", ".join(
                   shown(root, d).replace(os.sep, "/") for d in home_list)
    return CIssue(issue.kind, issue.directory, issue.word_tuple,
                  payload=issue.payload, note=note)


def registry_issue_list(root):
    """
    RETURN: [0] list[CIssue], the links of the project at 'root' that
                name no row of 'requirement_db.csv' (spec/47 2.5), each with
                what heals it: 'rename <old> <new>' where the old-to-new
                table knows the old spelling; the NEAREST rows, those the
                run's LINK ERROR names (D-97), as commented
                'rename' lines and a commented 'unlink_requirement', so an
                unedited proposal applies only sure pairs; an active
                'unlink_requirement' where nothing is near
            [1] list[str], what is noted besides, nothing proposed: a
                faulty file of ids; a link to a definition or through a
                '$<name>' nobody names; where 'root' is not the root of
                its project, only that. Nothing where no file of ids
                stands.
    """
    from ..engine.orchestrator.exploration.feature_db import (
        feature_db_of, root_of, old_table_of, FeatureDbFault,
        OUTSIDE_UNKNOWN, nearest_id_tuple)
    from ..engine.orchestrator.exploration.feature_link import outside_of
    from ..engine.orchestrator.exploration.feature_relation \
        import relation_of_tree
    top = root_of(root)
    if os.path.normpath(top) != os.path.normpath(os.path.abspath(root)):
        return [], ["requirements: the root at '%s' governs here "
                    "=> sanitize there"
                    % shown_path(os.path.relpath(top, os.path.abspath(root)))]
    try:
        db = feature_db_of(top)
    except FeatureDbFault as fault:
        return [], ["requirements: %s" % fault]
    if db is None: return [], []
    old_db = old_table_of(top)
    issue_list, note_list, renamed = [], [], {}
    for path, test, choice, link, why in outside_of(
            db, relation_of_tree(top), old_db):
        run  = "%s/%s" % (path, test) if path != "." else test
        word = (run,) if choice is None else (run, choice)
        if not why.startswith(OUTSIDE_UNKNOWN):
            note_list.append("requirements: %s%s: '%s' %s"
                             % (run, "" if choice is None
                                else " [%s]" % choice, link, why))
            continue
        new = old_db.get(link)
        if new is not None and db.known_f(new):
            if link not in renamed:
                renamed[link] = ()
                issue_list.append(CIssue("link-renamed", top, (link, new)))
            continue
        if link not in renamed:
            #  THE RUN'S NEAREST (D-97): the LINK ERROR named these.
            #  A '~' ON A ReqIF ID: the id itself, the mark dropped.
            bare = link.lstrip("~")
            if bare != link and db.known_f(bare):
                renamed[link], note = (bare,), "a ReqIF id: no '~'"
            else:
                renamed[link] = nearest_id_tuple(db, link)
                note          = "nearest, as the run names it"
            issue_list += [CIssue("link-renamed", top, (link, each),
                                  note=note, commented_f=True)
                           for each in renamed[link]]
        issue_list.append(CIssue("link-unknown", top, word + (link,),
                                 commented_f=bool(renamed[link])))
    return issue_list, note_list


def books_issue_list(directory, app_set):
    """
    RETURN: [0] list[CIssue], every OFFERED case where the two records of
                acceptance disagree -- GOOD/ (the nominals) and the book
                (which is also the register, B-13) -- each healed by
                'book':
                    'book-lacks'     a nominal stands; the book has no
                                     entry for the case
            [1] list[str], what could not be judged: a register that
                cannot be read.

    THE TWO MUST AGREE (E-41). A nominal in GOOD/ is THE evidence of
    acceptance; the book's row is written at accept. A case in
    the book with NO nominal is not a disagreement: it is an ASPIRANT
    (B-14), known and not yet accepted. THE BOOK NO LONGER SAYS ASPIRANT
    (intend/53 V-14, bookkeeper B-35): the GOOD file says it, so a book
    that "says aspirant beside a nominal" cannot be -- a registered case
    with a nominal is accepted, its verdict the revision's to measure.

    ONLY WHAT THE CONFIGURATION OFFERS IS JUDGED. The nominal of a case
    no longer offered is an orphan's ('forget'), and booking it would
    heal the record of a test that does not exist.
    """
    if not os.path.isdir(os.path.join(directory, "GOOD")): return [], []
    try:
        bookkeeper = Bookkeeper(directory)
        bookkeeper.roster()
    except TestIdFault as error:
        return [], ["%s: the register cannot be read -- %s"
                    % (shown_path(directory), error)]
    result = []
    for test, choice in sorted(offered_key_set(app_set),
                               key=lambda k: (k[0], k[1] or "")):
        if not nominal_stands_f(directory, test, choice): continue
        words = (test,) if choice is None else (test, choice)
        entry = bookkeeper.result(test, choice)
        if entry is None and not bookkeeper.registered_f(test, choice):
            result.append(CIssue("book-lacks", directory, words))
    return result, []


def constraint_issue_list(directory, result):
    """
    RETURN: list[CIssue], one per standing stdout nominal that, held
            against itself under its choice's constraints (E-123),
            breaks them -- 'payload' the (line_n, remark) of every
            finding NOT yet written into it. Found, never run.

    A finding already written into the nominal where it was found is not
    named again; a nominal whose findings are all written is not named.
    """
    from ..engine.orchestrator.run.adapter import test_configuration_of
    from .lib.accept.constraint import own_finding_list
    language_setup = result.app_set.directory_spec.language_setup
    bookkeeper     = Bookkeeper(directory)
    issue_list     = []
    for name in sorted(result.app_set.app_db):
        app = result.app_set.app_db[name]
        try:
            configuration = test_configuration_of(app, directory,
                                                  language_setup=language_setup)
        except Exception:                                  # noqa: BLE001
            continue
        for choice in sorted(app.choice_db, key=lambda c: c or ""):
            try:
                setup = configuration.choice_configuration(choice).compare
            except (KeyError, AttributeError):
                continue
            if setup is None or not setup.constraint_db: continue
            path = bookkeeper.nominal_path(name, choice, "stdout")
            #  A '.link' in its place is read through (bookkeeper B-32).
            from ..engine.bookkeeper.api import LinkFault, nominal_resolved
            try:               path = nominal_resolved(path)
            except LinkFault:  continue
            if not path.exists(): continue
            try:
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            present     = set(line.strip() for line in text.splitlines())
            placed_list = []
            for finding in own_finding_list(setup, text):
                if isinstance(finding, str): continue  # does not compile
                #  ALREADY WRITTEN where it was found: nothing to sanitize.
                if "## %s" % finding.remark() in present: continue
                placed_list.append((finding.line_n, finding.remark()))
            if not placed_list: continue
            issue_list.append(CIssue("constraint", directory,
                                     (name,) if choice is None
                                     else (name, choice),
                                     payload=tuple(placed_list)))
    return issue_list


def defined_toolbox_set(directory):
    """RETURN: set of str, the toolboxes a caps block may name in
    'directory': those its root defines, and 'local'."""
    from ..engine.orchestrator.exploration.tree_explorer \
         import root_conf_directory
    from ..engine.orchestrator.plan.toolbox import defined_of
    return {"local"} | {name for name, _ in
                        defined_of(root_conf_directory(directory))}


def caps_issue_list(directory, result):
    """
    RETURN: [0] list[CIssue], one 'caps-elsewhere' per carrier of the
                directory -- a test's header, its 'hwut.conf' -- whose
                caps name a toolbox that nobody defines, and whose tests
                are served by ONE by the definitions
                ('declared_platform_of'): word_tuple (file, toolbox),
                'note' the unknown names.
            [1] list[str], the carriers whose tests need several
                toolboxes: left to the author, said.

    A block for a toolbox that is defined and does not serve the tests here
    may serve them on another machine (ruled 2026-12-24, D-114 (a)).
    """
    from .renovate import caps_platform_name_set
    from ..engine.orchestrator.plan.bubble import declared_platform_of
    from ..engine.orchestrator.exploration import finder
    issue_list, note_list = [], []
    known_set = defined_toolbox_set(directory)
    bound_db = {}
    for name in sorted(result.app_set.app_db):
        bound_db[name] = declared_platform_of(directory, result.app_set,
                                              name)
    def judged(file, conf_f, bound_set):
        path = os.path.join(directory, file)
        try:
            with open(path, encoding="utf-8") as fh: text = fh.read()
        except (OSError, UnicodeDecodeError):
            return
        foreign = sorted(caps_platform_name_set(text, conf_f) - known_set)
        if not foreign or None in bound_set: return
        if len(bound_set) != 1:
            note_list.append("%s: caps name %s, which nobody defines; its "
                             "tests need %s -- "
                             "write the blocks per toolbox yourself"
                             % (shown_path(os.path.join(directory, file)),
                                ", ".join("'%s'" % n for n in foreign),
                                ", ".join("'%s'" % n
                                          for n in sorted(bound_set))))
            return
        issue_list.append(CIssue("caps-elsewhere", directory,
                                 (file, next(iter(bound_set))),
                                 note="names %s" % ", ".join(
                                     "'%s'" % n for n in foreign)))
    for name, bound in bound_db.items():
        judged(name, False, {bound})
    if bound_db and os.path.isfile(os.path.join(directory, finder.CONF_NAME)):
        judged(finder.CONF_NAME, True, set(bound_db.values()))
    return issue_list, note_list


def link_issue_list(directory):
    """
    RETURN: list[CIssue], every '.link' in the directory's GOOD/ that is
            insane (bookkeeper B-32): 'link-twice' where the case's own
            '.txt' stands beside it, 'link-broken' where it cannot be
            followed -- the reason as the line's note.
    """
    from ..engine.bookkeeper.api import LinkFault, link_target, text_path_of
    good = os.path.join(directory, "GOOD")
    if not os.path.isdir(good): return []
    issue_list = []
    for name in sorted(os.listdir(good)):
        if not name.endswith(".link"): continue
        link = os.path.join(good, name)
        word = "GOOD/%s" % name
        if text_path_of(link).exists():
            issue_list.append(CIssue("link-twice", directory, (word,)))
            continue
        try:
            link_target(link)
        except LinkFault as fault:
            issue_list.append(CIssue("link-broken", directory, (word,),
                                     note=str(fault)))
    return issue_list


def directory_issue_list(root, directory, result, aspect_set, wanted_f):
    """
    RETURN: [0] list[CIssue], everything the asked-for aspects found in
                that directory.
            [1] list[str], the reasons an aspect was REFUSED here, or a
                case was found and not proposed -- an aspect refused is
                not an aspect that found nothing.

    'wanted_f' is False where the wish selects nothing in this
    directory: the session, lock and OUT aspects are still asked --
    they are the DIRECTORY'S rubbish, not a case's -- but ORPHANS are
    not, because an orphan is judged against the cases, and a wish
    that hid half of them would call the other half orphaned.
    """
    issue_list = []
    note_list  = []
    where      = shown(root, directory)

    if "session" in aspect_set:
        issue_list.extend(session_issue_list(directory))
    if "lock" in aspect_set:
        issue_list.extend(lock_issue_list(directory))
    for aspect, judge in (("out", out_issue_list),
                          ("transient", transient_issue_list)):
        if aspect not in aspect_set: continue
        try:
            issue_list.extend(judge(root, directory))
        except DirectoryLive as error:
            note_list.append(str(error))

    if "books" in aspect_set and not result.fault_list:
        found, refused = books_issue_list(directory, result.app_set)
        issue_list.extend(found)
        note_list.extend(r.replace(shown_path(directory), shown_path(where), 1)
                         for r in refused)
    if "constraints" in aspect_set and not result.fault_list:
        issue_list.extend(constraint_issue_list(directory, result))
    if "links" in aspect_set:
        issue_list.extend(link_issue_list(directory))
    if "caps" in aspect_set and not result.fault_list:
        found, refused = caps_issue_list(directory, result)
        issue_list.extend(found)
        note_list.extend(r.replace(shown_path(directory), shown_path(where), 1)
                         for r in refused)

    if "wallflowers" in aspect_set:
        #  ONE LINE PER FILE NOBODY SPOKE FOR (R-102): the list the run
        #  writes, line by line, for the author to cut.
        issue_list.extend(CIssue("wallflower", directory, (name,))
                          for name in result.app_set.silent_tuple)
    if "orphans" in aspect_set:
        if result.fault_list:
            #  A TREE THAT CANNOT BE READ CANNOT BE JUDGED. A header
            #  that stopped parsing makes its own records look
            #  orphaned, and they are not: they are UNREACHABLE, and
            #  the test is what wants mending.
            note_list.append(
                "%s: orphans not judged -- exploration reported %d "
                "fault(s), and a directory that cannot be read cannot "
                "say what it offers" % (where, len(result.fault_list)))
        elif not wanted_f:
            note_list.append(
                "%s: orphans not judged -- the wish hides cases here, "
                "and the hidden ones would look orphaned" % where)
        else:
            found, refused = orphan_issue_list(directory, result.app_set)
            issue_list.extend(found)
            note_list.extend(r.replace(shown_path(directory), shown_path(where), 1)
                         for r in refused)

    return issue_list, note_list


# -- THE FACES: one per command -------------------------------------------
HELP  = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip()


def face_name(verb):
    """RETURN: str, the face of the command 'verb': 'hwut.sanitize.<verb>'."""
    return "hwut.sanitize." + verb


def _usage():
    """RETURN: str, the usage block of 'hwut.sanitize' alone: the form of a
    command, then the faces -- wrapped as every usage block (D-96)."""
    from ._core import usage_line
    word_tuple = tuple("%s," % face_name(v) for v in VERB_TUPLE[:-1]) \
                 + ("%s;" % face_name(VERB_TUPLE[-1]), "a", "whole",
                    "proposal:", "'hwut.sanitize.propose',",
                    "'hwut.sanitize.apply'")
    return "%s\n%s" % (
        usage_line("usage:", ("hwut.sanitize.<command>",
                              "<concerned entity>", "[--directory=<path>]")),
        usage_line("       faces:", word_tuple))


USAGE = _usage()


def main(argv=None, write=None, ask=None):
    """
    RETURN: E_ExitCode, REFUSED -- 'hwut.sanitize' alone does nothing: it
            names the faces, and the face a former spelling
            ('hwut.sanitize forget ...') meant; OK for '--help'.
    """
    if write is None: write = print
    if argv is None:  argv  = sys.argv[1:]
    if "--help" in argv:
        from ._core import man_page
        write(man_page("hwut.sanitize", HELP, usage=USAGE.split("\n")[0]))
        return E_ExitCode.OK
    word_list = [each for each in argv if not each.startswith("-")]
    verb = word_list[0] if word_list else None
    #  A REFUSAL THAT NAMES THE WAY OUT stands alone: the usage block
    #  after it would be noise (D-96).
    if verb in RETIRED_VERB_DB:
        write("REFUSED: %s" % RETIRED_VERB_DB[verb])
        return E_ExitCode.REFUSED
    elif verb in VERB_TUPLE:
        write("REFUSED: one face per command => %s %s"
              % (face_name(verb), " ".join(argv[argv.index(verb) + 1:])))
        return E_ExitCode.REFUSED
    else:
        from .lib.cmdline import did_you_mean
        near = did_you_mean(verb, VERB_TUPLE) if verb else ""
        write("REFUSED: 'hwut.sanitize' does nothing alone%s => one of %s"
              % (" -- '%s' is no command%s" % (verb, near) if verb else "",
                 ", ".join(face_name(v) for v in VERB_TUPLE)))
    write(USAGE)
    return E_ExitCode.REFUSED


def command_main(verb, argv=None, write=None, ask=None, help_text=""):
    """
    RETURN: E_ExitCode, the exit status (E-1) of the face of 'verb': OK
            where the command was done or had nothing to do, FAULT where
            the tree refused it or acting failed, REFUSED where the
            command line cannot be read.

    'ask' reads one answer after a prompt -- only 'root' with no
    directory asks; 'input' where none is given, and NOT CALLED where
    the input is no terminal: a question nobody can hear is a hang.

    THE FACE IS A SPELLING of one line of a proposal: the words are
    read by the same reader 'hwut.sanitize.apply' reads a file with,
    and done by the same command.
    """
    from .lib.sanitize.command import (CContext, line_of_words,
                                                   done_line_list, ARITY_DB)
    name  = face_name(verb)
    usage = "usage: %s %s [--directory=<path>]" % (name, ARITY_DB[verb][2])
    if write is None: write = print
    if argv is None:  argv  = sys.argv[1:]
    if "--help" in argv:
        from ._core import man_page
        write(man_page(name, help_text, usage=usage))
        return E_ExitCode.OK

    base, word_list = ".", [verb]
    for argument in argv:
        if argument.startswith("--directory="):
            base = argument[len("--directory="):]
        elif argument.startswith("-"):
            write("REFUSED: '%s' does not take: %s" % (name, argument))
            write(usage)
            return E_ExitCode.REFUSED
        else:
            word_list.append(argument)
    if not os.path.isdir(base):
        write("REFUSED: the directory '%s' does not exist" % shown_path(base))
        write(usage)
        return E_ExitCode.REFUSED
    if word_list == ["root"]:
        #  'root' ALONE ASKS WHERE (ruled 2026-10-08). A boundary that
        #  stands is said before anything is asked.
        from ._boundary import ROOT_CONF_NAME
        from hwut.engine.orchestrator.exploration.tree_explorer \
                               import RootConfMissing, root_conf_directory
        try:
            standing = root_conf_directory(base)
        except RootConfMissing:
            standing = None
        if standing is not None:
            if os.path.abspath(standing) == os.path.abspath(base):
                write("nothing to do: a root stands: '%s'"
                      % shown_path(os.path.join(shown(base, standing),
                                                ROOT_CONF_NAME)))
                return E_ExitCode.OK
            #  BELOW A ROOT, 'root' WOULD CUT A PROJECT OUT OF A TREE
            #  (RQ-1, intend/45 R-3): refused (D-89, 2026-11-22).
            write("REFUSED: root -- a root stands above: '%s' => none "
                  "below it: a root below a root is a project of its own, "
                  "never run from above"
                  % shown_path(os.path.join(shown(base, standing),
                                            ROOT_CONF_NAME)))
            return E_ExitCode.REFUSED
        if ask is None:
            if not is_terminal(sys.stdin):
                write("REFUSED: 'root' with no directory asks where, and "
                      "nobody can answer -- name it: 'hwut.sanitize.root "
                      "<dir>'")
                return E_ExitCode.REFUSED
            ask = input
        chosen = root_asked(base, write, ask)
        if chosen is None:
            write("nothing written.")
            return E_ExitCode.OK
        word_list = ["root", chosen]
    command = line_of_words(word_list)
    if isinstance(command, str):
        write_refusal(write, "REFUSED: %s" % command, usage)
        return E_ExitCode.REFUSED

    context = CContext(base)
    done    = context.execute(command)
    for line in done_line_list(command, done):
        write(line)
    for line in context.touch():
        write(line)
    return E_ExitCode.OK if done.good_f() else E_ExitCode.FAULT


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ._exit import guarded
    sys.exit(guarded("hwut.sanitize", main))
