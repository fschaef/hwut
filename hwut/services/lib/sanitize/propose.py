# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
"""
hwut.sanitize.propose -- what a tree accumulates, as commands to read,
edit and hand back.

    hwut.sanitize.propose [-o <file>] [<aspect>...] [--target <name>]
                          [--directory=<path>] [<wish>]

IT ACTS ON NOTHING AND RUNS NOTHING. It walks the tree -- below
'--directory', the current one where none is given -- and writes what it
finds as COMMANDS (services E-125), to '<file>' with '-o', else to
standard output, so '> <file>' writes the same file:

    # SESSION WRECKAGE: a 'TMP/session/' outlived its run; nothing reads
    # it between runs, and the next run makes its own.
    # 'remove' deletes the directory.
    remove engine/display/TEST/TMP/session
    remove services/TEST/TMP/session

    # BOOK BEHIND: a nominal stands in GOOD/, and the book has no entry
    # for its test (E-41).
    # 'book' enters the standing nominal as accepted; nothing runs,
    # nothing in GOOD/ moves.
    book services/TEST/test-x.py basic

ONE LINE, ONE COMMAND: '<command> <concerned entity>', the entity
relative to the CURRENT directory. A line may end in '  # <note>',
which no reader of commands reads. Issues of one kind stand in adjacent
lines; an empty line separates the kinds; a comment heads each block --
the problem, and what its command heals. Put '#' before a line, or
delete it, and it is not done; then

    hwut.sanitize.apply <file>

does what is left. Every line is also a command line of its own:
'hwut.sanitize.<command> <concerned entity>' does just that one.

-------------------------------------------------------------------
WHAT IT LOOKS FOR -- each aspect by its own flag; NONE STATED MEANS ALL
OF THEM but '--transient' and '--wallflowers', because a wish that states nothing wants
everything, and a bare call asks about rubbish, not about the
candidates.
-------------------------------------------------------------------
    --session   'TMP/session/' directories, the wreckage of a session
                that did not finish. Healed by 'remove'.
    --lock      'TMP/lock/' directories WHOSE HOLDER IS GONE, or which
                cannot name one. A LIVE LOCK IS NEVER PROPOSED: breaking
                it is how two runs come to write one store; where the
                platform cannot tell, the lock stays. Healed by 'remove'.
    --out       'OUT/' directories holding files: the application's
                scratch between runs. A directory a live run holds is
                not proposed, and said on stderr. Healed by 'remove'.
    --directories
                A TEST DIRECTORY THE ROSTER RECORDS THAT DOES NOT STAND
                ('HWUT_ROOT/directories.txt', CR-3). Healed by 'move <old>
                <new>' where exactly one is missing and exactly one
                directory holding a book is not on the roster -- the roster
                entry replaced, the labels' targets carried -- and by
                'forget <old>' else: the entry and the labels' targets
                below it dropped. A wish that asks of cases leaves it
                unjudged, said on stderr.
    --orphans   RECORDS THAT NAME NOTHING: nominals, candidates and book
                entries of a (test, choice) the configuration no longer
                offers. Healed by 'forget', through 'hwut.remove' -- or,
                where the application stands in ONE other directory with
                nothing recorded of it there, by 'move': its records are
                carried after it (E-131). Where it is recorded there
                already, or stands in several places, the 'forget' line
                says so in a note.
                AN APPLICATION THAT STANDS AND CANNOT BE EXPLORED is
                UNREACHABLE, not orphaned, and never proposed: the
                mending is in its configuration. A directory whose
                exploration faulted is not judged at all, and neither is
                one where the wish hides cases -- the hidden ones would
                look orphaned. Both are said on stderr.
    --books     THE TWO RECORDS OF ACCEPTANCE DISAGREE (E-41): a nominal
                whose test the book lacks; a book entry the book calls
                ASPIRANT while a nominal stands (B-14). Healed by 'book':
                the standing nominal is entered as accepted, nothing
                runs.
                A test in the book with no nominal is an ASPIRANT, not a
                disagreement.
    --constraints
                A NOMINAL THAT CONTRADICTS ITS OWN CONSTRAINTS (E-123).
                Healed by 'remark', which writes each finding into the
                nominal where it was made and stains the book
                'constraint'; nothing is removed. A finding already
                written is not proposed again.
    --links     A '.link' IN A GOOD/ THAT IS INSANE (bookkeeper B-32): it
                names nothing it may -- its text gone, another link, a
                file beyond its root -- or the case's own '.txt' stands
                beside it. Healed by 'unlink_good': the link goes, the text
                it named is never touched.
    --relations THE LINKS THAT NAME NO REQUIREMENT ID of 'HWUT_ROOT/
                requirement_db.csv' (spec/47 2.5). Proposed: 'rename <old>
                <new>' where the old-to-new table knows the old spelling;
                SIMILAR ids as commented 'rename' lines, with the
                'unlink_requirement <dir>/<test> [<choice>] <link>' beside
                them commented too, so an unedited proposal applies only
                sure pairs -- keep one; 'unlink_requirement' alone where no
                id is near. A faulty file of ids, a link to a definition
                and a '$<name>' nobody names are said on stderr as NOTEs:
                nothing is proposed for them.
    --caps      CAPS FOR ANOTHER PLATFORM (run O-58): a test's header or a
                'hwut.conf' whose 'caps' name a platform its tests do not
                run on -- the run refuses them. Healed by 'move_caps
                <dir>/<file> <platform>': every such block made one of the
                platform the tests run on, by the definitions alone. A
                'hwut.conf' whose tests run on several platforms is said
                on stderr, left to the author. 'script_caps' is never
                moved: a directory's scripts run on 'local'.
    --get_data  A ROOT THAT CANNOT SAY ITS REVISION (intend/53 V-19): its
                'HWUT_ROOT/setup.conf' has no 'get_data { }', so 'hwut.run'
                refuses. Healed by 'root <dir>': the block of the
                repository found at or above the root entered; where
                none hwut can ask stands, a revision named by hand, 'LUCA'.
    (no option) A TREE WITHOUT A BOUNDARY (E-25): where no
                'HWUT_ROOT/setup.conf' stands in or above the directory, the
                proposal is 'root <dir>' and nothing else -- nothing
                else can be judged without one. The repository's root
                stands uncommented, the current directory as a
                commented alternative. Healed by 'root', which writes
                the file; 'hwut.sanitize.root' alone asks instead.
    --wallflowers
                THE WALLFLOWERS (R-103): one 'ignore <dir>/<file>' line
                per file no test speaks for, backups included. Asked for
                by name only. Delete the lines to keep; 'apply' writes
                the rest into each directory's own 'hwut.conf'.
    --transient THE TWO TRANSIENT ROOTS WHOLE, 'OUT/' and 'TMP/' (E-24),
                candidates included. Asked for by name only; it takes
                '--session', '--lock' and '--out' with it. A directory
                a live run holds is not proposed, and said on stderr.
    --target <name>
                THE PROJECT'S OWN VERB (E-7), e.g. 'clean': one 'run'
                line for the tree. A target no directory binds is
                REFUSED BY NAME. Several may stand.

THE WISH NARROWS THE WALK, so '--glob "engine/*"' asks about part of a
tree: a directory is asked about where the wish selects anything in it.

WHAT GOES WHERE. The proposal goes to the file or to stdout and holds
only commands and comments; what CANNOT be proposed -- a directory
refused, a case not judged -- goes to STDERR as 'NOTE:', so a pipe
stays a proposal.

EXIT: OK where something was proposed, EMPTY where nothing is insane,
REFUSED where the command line cannot be read or names a target no
directory binds.
"""
from hwut.auxiliary.shown_path import shown_path
from hwut.engine.orchestrator.exploration.tree_explorer import inner_root_note_tuple
from ..face import write_refusal
import os
import sys

from ... import sanitize
from ..._exit import E_ExitCode
from ..cmdline import (face_parser, usage_of,
                                                      parse_or_refuse)
from ....engine.bookkeeper.api import Bookkeeper
from ....engine.orchestrator.exploration.task_list import SelectionError
from hwut.engine.orchestrator.exploration.task_list_query \
                                              import CTestTaskListQuery
from hwut.engine.orchestrator.exploration.tree_explorer \
                                              import (explore_tree,
                                                      RootConfMissing)
from ....engine.orchestrator.plan.wish import (HELP as WISH_HELP,
                                                      PLATFORM_HELP,
                                                      PLATFORM_USAGE_TOKEN_TUPLE,
                                                      WishError, parse_wish)

#  THE STANDARD READER (E-84).
PARSER = face_parser("hwut.sanitize.propose",
                     "Write -- and never do -- the commands that would "
                     "sanitize a tree.",
                     shared_token_tuple=PLATFORM_USAGE_TOKEN_TUPLE)
PARSER.add_argument("-o", "--output", default=None, metavar="file")
PARSER.add_argument("--target", action="append", default=[], metavar="name")
for _aspect in sanitize.ASPECT_TUPLE + sanitize.EXPLICIT_ASPECT_TUPLE:
    PARSER.add_argument("--" + _aspect, action="store_true")
PARSER.add_argument("--directory", default=None)
ARG_DB = {"--directory": True, "--output": True}
USAGE  = usage_of(PARSER, ARG_DB)

HELP = __doc__.strip() + "\n\n" + WISH_HELP + "\n\n" + PLATFORM_HELP \
       + "\n" + USAGE


def proposal_text(issue_list, base, head_list):
    """
    RETURN: str, the proposal: the head, then one BLOCK per kind of
            issue found, in the order of 'sanitize.ISSUE_KIND_TUPLE' --
            its comment, then its commands, one per line -- the blocks
            separated by an empty line.

    'base' is where the entities are read from: the directory apply and
    the one-command face will be called in.
    """
    line_list = list(head_list)
    for kind in sanitize.ISSUE_KIND_TUPLE:
        of_kind = [issue for issue in issue_list if issue.kind == kind.name]
        if not of_kind: continue
        line_list.append("")
        line_list.extend("# %s" % text for text in kind.comment_list)
        line_list.extend(issue.line(base) for issue in of_kind)
    if not issue_list:
        line_list.append("")
        line_list.append("# nothing to sanitize")
    return "\n".join(line_list) + "\n"


def head_list_of(directory, aspect_set):
    """RETURN: list[str], the proposal's head: what was asked, and how
               the file is used."""
    return ["# hwut.sanitize.propose -- in '%s': %s"
            % (directory, ", ".join(a for a in sanitize.ASPECT_TUPLE
                                            + sanitize.EXPLICIT_ASPECT_TUPLE
                                            + ("target", "root")
                                    if a in aspect_set)),
            "#",
            "# One command per line, '<command> <concerned entity>', the entity",
            "# relative to the directory this was written in. Put '#' before a",
            "# line, or delete it, to leave it undone; then",
            "#",
            "#     hwut.sanitize.apply <this file>",
            "#",
            "# Every command judges again before it acts."]


def _stderr_line(line):
    """RETURN: None. 'line' written to stderr, terminated."""
    print(line, file=sys.stderr)


def main(argv=None, write=None, err=None):
    """
    RETURN: E_ExitCode, the exit status (see the module purpose).
    """
    if argv is None:  argv  = sys.argv[1:]
    if write is None: write = sys.stdout.write
    if err is None:   err   = _stderr_line
    if "--help" in argv:
        from ..._core import man_page
        print(man_page("hwut.sanitize.propose", HELP))
        return E_ExitCode.OK

    try:
        #  IT NAMES EVERY PLATFORM AND RUNS NOTHING (intend/42 ruling 12).
        wish, rest_list = parse_wish(argv, platform_f=True)
    except WishError as error:
        write_refusal(err, "REFUSED: %s" % error, USAGE)
        return E_ExitCode.REFUSED
    if rest_list and rest_list[-1] in ("--target", "-o", "--output"):
        err("REFUSED: '%s' stands without a name" % rest_list[-1])
        err(USAGE)
        return E_ExitCode.REFUSED
    arguments, completion_f = parse_or_refuse(PARSER, rest_list, err, ARG_DB)
    if completion_f:      return E_ExitCode.OK
    if arguments is None:
        err(USAGE)
        return E_ExitCode.REFUSED
    directory  = arguments.directory or "."
    aspect_set = {aspect for aspect in sanitize.ASPECT_TUPLE
                                       + sanitize.EXPLICIT_ASPECT_TUPLE
                  if getattr(arguments, aspect)}
    if not os.path.isdir(directory):
        err("REFUSED: the directory '%s' does not exist" % shown_path(directory))
        err(USAGE)
        return E_ExitCode.REFUSED
    if not aspect_set: aspect_set = set(sanitize.ASPECT_TUPLE)
    if "transient" in aspect_set:
        aspect_set -= {"session", "lock", "out"}

    root = os.path.abspath(directory)
    try:
        exploration = explore_tree(root)
    except RootConfMissing:
        #  THE ONE STATE THIS FACE MUST ENTER (E-25, amended 2026-10-08):
        #  a tree without a boundary. It proposes the boundary and
        #  nothing else -- nothing else can be judged without one.
        text = proposal_text(sanitize.root_issue_list(root), os.getcwd(),
                             head_list_of(directory, {"root"}))
        return _delivered(text, arguments.output, write, err, E_ExitCode.OK)

    issue_list, note_list = [], []
    bound_set = set()
    exploration = list(exploration)
    #  WHERE ELSE AN APPLICATION OF THAT NAME STANDS (E-130): asked of
    #  an orphan whose application is gone -- it may have MOVED.
    home_db = {}
    for where, result in exploration:
        for name in result.app_set.app_db:
            home_db.setdefault(name, []).append(
                os.path.normpath(os.path.join(root, where)))
    for where, result in exploration:
        whole = os.path.normpath(os.path.join(root, where))
        bound_set.update(result.app_set.directory_spec.target_db or {})
        try:
            query = CTestTaskListQuery(wish, Bookkeeper(whole),
                                       directory=where, root=root)
            #  A WISH THAT STATES NOTHING WANTS EVERY DIRECTORY (CR-5):
            #  one whose last test left offers no case, and that is not
            #  a wish hiding cases.
            wanted_f = wish.states_nothing_f() \
                       or bool(query.get_test_cases(result.app_set))
        except SelectionError as error:
            #  A WISH THAT NAMES WHAT THE TREE DOES NOT HOLD IS REFUSED
            #  BY NAME (E-19, R-75), here as at every face: read as
            #  'not wanted' it would propose over a selection nobody
            #  could have meant.
            err("REFUSED: %s" % error)
            return E_ExitCode.REFUSED
        found, noted = sanitize.directory_issue_list(root, whole, result,
                                                     aspect_set, wanted_f)
        for issue in found:
            if issue.kind == "orphan-test":
                #  A MOVE IS AN ADD PLUS A REMOVE (E-131): what is
                #  proposed depends on what the other side holds.
                issue = sanitize.moved_issue_of(
                            issue,
                            sorted(d for d in home_db.get(issue.word_tuple[0], ())
                                   if d != whole),
                            root)
            issue_list.append(issue)
        note_list.extend(noted)

    if "directories" in aspect_set:
        #  THE ROSTER AGAINST THE DISK (CR-3): a recorded TEST directory
        #  that does not stand below the walk.
        found, noted = sanitize.directory_issue_tuple(root, exploration,
                                                      wish)
        issue_list.extend(found)
        note_list.extend(noted)

    if "get_data" in aspect_set:
        #  A ROOT THAT CANNOT SAY ITS REVISION (intend/53 V-19).
        from ... import _boundary
        if _boundary.get_data_lacking_f(root):
            issue_list.append(sanitize.CIssue(
                "get-data", root, (),
                note=_boundary.repository_above(root)
                     or "no repository found"))

    if "relations" in aspect_set:
        #  THE CENTRAL FILE IS JUDGED BY THE ONE DETECTOR (R-96).
        found, noted = sanitize.registry_issue_list(root)
        issue_list.extend(found)
        note_list.extend(noted)

    unbound_list = [name for name in arguments.target if name not in bound_set]
    for name in unbound_list:
        err("REFUSED: no directory binds a target '%s'" % name)
    if unbound_list: return E_ExitCode.REFUSED
    issue_list.extend(sanitize.CIssue("target", root, (name,))
                      for name in dict.fromkeys(arguments.target))
    if arguments.target: aspect_set.add("target")

    for note in note_list: err("NOTE: %s" % note)
    #  A BUBBLE BELOW IS PROPOSED FOR INSIDE IT (E-200): named, not passed
    #  in silence (book D-76).
    for note in inner_root_note_tuple(root): err(note)

    text = proposal_text(issue_list, os.getcwd(),
                         head_list_of(directory, aspect_set))
    return _delivered(text, arguments.output, write, err,
                      E_ExitCode.OK if issue_list else E_ExitCode.EMPTY)


def _delivered(text, output, write, err, status):
    """
    RETURN: E_ExitCode, 'status' where the proposal reached its sink --
                        stdout, or the file '-o' names
            E_ExitCode.REFUSED, where that file cannot be written
    """
    if output is None:
        write(text)
        return status
    try:
        with open(output, "w", encoding="utf-8") as fh:
            fh.write(text)
    except OSError as error:
        err("REFUSED: cannot write '%s': %s" % (output, error))
        return E_ExitCode.REFUSED
    return status


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded("hwut.sanitize.propose", main))
