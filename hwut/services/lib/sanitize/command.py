# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
"""
______________________________________________________________________________
PURPOSE: THE SANITIZE COMMANDS (services E-125) -- one line of a proposal,
         read, judged again, and done.

    line_of_text(text)        one line of a proposal file, read
    line_of_words(word_list)  the same, from a command line's words
    CContext(base).execute(command)
                              judge again, then act; the outcome as data
    CContext.touch()          the re-run trigger, for every directory
                              that was acted on

THE FILE SAYS WHAT; THE TREE SAYS WHETHER. A proposal may be hours old
and edited by hand. So no command trusts it: each asks the aspect that
proposes it -- the same function, 'services/sanitize.py' -- whether the
entity is still insane, and acts only where the answer is yes. Where the
entity no longer stands at all, there is NOTHING TO DO; where it stands
and the judgement disagrees, the command is REFUSED with the reason.

THE ACTING IS SPLIT FROM THE SAYING (E-103): 'execute' answers a CDone
and prints nothing; the faces turn it into lines.
______________________________________________________________________________
"""
from hwut.auxiliary.shown_path import shown_path
import re
import os
from hwut.auxiliary.remove_tree import remove_tree
from   dataclasses import dataclass, field

from ....auxiliary.directory_mutex import LOCK_DIRECTORY_NAME
from ....engine.bookkeeper.api import (Bookkeeper,
                                               GOOD_OWNED_FILE_TUPLE,
                                               STAIN_CONSTRAINT_WORD,
                                               carries_unaccepted_f,
                                               nominal_stands_f)
from   hwut.engine.operations.run.multi_execute \
                                       import SESSION_DIRECTORY_NAME
from   hwut.engine.orchestrator.exploration.tree_explorer \
                                       import (test_directory_f, ascended_spec,
                                               RootConfMissing,
                                               explore_tree_stream,
                                               root_conf_directory)
from ... import sanitize
from ..cmdline import did_you_mean


class E_Done:
    """WHAT BECAME OF ONE COMMAND -- plain words, so a CDone is a plain
    record (E-103): what a report prints between the brackets."""
    DONE    = "DONE"       # judged insane, and healed
    NOTHING = "NOTHING"    # nothing stands to heal: gone, or agrees
    REFUSED = "REFUSED"    # stands, and the judgement says: not insane
    FAULT   = "ERROR"      # judged insane, and the act failed


@dataclass(frozen=True)
class CCommand:
    """One command: its verb and the words of its entity."""
    verb:       str
    word_tuple: tuple

    def text(self):
        """RETURN: str, the command as a line spells it."""
        return " ".join((self.verb,) + self.word_tuple)


@dataclass(frozen=True)
class CDone:
    """WHAT BECAME OF ONE COMMAND, as data: the outcome, the reason in
    one line (empty where it was done), and what an act SAID on its way
    -- a target's own output."""
    outcome:   str                 # an E_Done word
    reason:    str   = ""
    said_list: tuple = field(default=())

    def good_f(self):
        """RETURN: bool, True where it was done or had nothing to do."""
        return self.outcome in (E_Done.DONE, E_Done.NOTHING)


#  verb -> (the least, the most words its entity takes, how they read)
ARITY_DB = {
    "remove": (1, 1, "<dir>/TMP/session | <dir>/TMP/lock | <dir>/OUT | "
                     "<dir>/TMP"),
    "forget": (1, 2, "<dir>/<test> [<choice>] | <dir>/TEST"),
    "move":   (2, 2, "<dir>/<test> <new-dir> | <old-dir> <new-dir>"),
    "book":   (1, 2, "<dir>/<test> [<choice>]"),
    "remark": (1, 2, "<dir>/<test> [<choice>]"),
    "unlink_good": (1, 1, "<dir>/GOOD/<case>.link"),
    "unlink_requirement": (2, 3, "<dir>/<test> [<choice>] <requirement link>"),
    "rename": (2, 2, "<old id> <new id>"),
    "ignore": (1, 1, "<dir>/<file>"),
    "run":    (2, 2, "<dir> <target>"),
    "root":   (1, 1, "<dir>"),
    "move_caps": (2, 2, "<dir>/<file> <toolbox>"),
}
assert set(ARITY_DB) == set(sanitize.VERB_TUPLE)

#  WHAT 'remove' TAKES, by the path's tail -- and nothing else.
REMOVE_TAIL_TUPLE = (SESSION_DIRECTORY_NAME, LOCK_DIRECTORY_NAME,
                     sanitize.OUT_DIRECTORY_NAME,
                     sanitize.TRANSIENT_DIRECTORY_NAME)


#  THE NOTE BEHIND A COMMAND (E-130): a blank, '#', a blank, and
#  whatever follows. An entity never holds ' # '.
NOTE_RE = re.compile(r"\s+#\s.*$")


def line_of_words(word_list):
    """
    RETURN: CCommand, the command the words spell.
            str,      why they spell none -- an unknown verb (with a
                      suggestion), or an entity of the wrong length.
    """
    if not word_list:
        return "no command -- one of %s" % ", ".join(sanitize.VERB_TUPLE)
    verb, entity = word_list[0], tuple(word_list[1:])
    if verb in sanitize.RETIRED_VERB_DB:
        return sanitize.RETIRED_VERB_DB[verb]
    if verb not in ARITY_DB:
        return "unknown command '%s'%s" \
               % (verb, did_you_mean(verb, sanitize.VERB_TUPLE))
    least_n, most_n, form = ARITY_DB[verb]
    if not least_n <= len(entity) <= most_n:
        return "'%s' takes %s" % (verb, form)
    return CCommand(verb, entity)


def line_of_text(text):
    """
    RETURN: CCommand, the command one line of a proposal holds.
            None,     the line is a comment or blank -- THE VETO: a
                      line that starts '#' is not done.
            str,      why the line spells no command.

    A NOTE AFTER THE COMMAND IS NOT READ (E-130): from a '#' that stands
    after a blank to the line's end -- "  # possibly moved to ...".
    """
    stripped = text.strip()
    if not stripped or stripped.startswith("#"): return None
    stripped = NOTE_RE.sub("", stripped)
    #  AN ID WITH A BLANK IS QUOTED: rename "SR 4711" SR-4711.
    from hwut.engine.orchestrator.exploration.link_rename import words_of
    return line_of_words(words_of(stripped))


class CContext:
    """
    ONE SITTING OF COMMANDS against one tree: where the entities are read
    from ('base'), what exploration found (asked once per directory),
    and the directories acted on (for the re-run trigger).
    """

    def __init__(self, base):
        """RETURN: CContext, entities read relative to 'base'."""
        self.base         = os.path.abspath(base)
        self._result_db   = {}
        self._touch_set   = set()     # directories whose apps are touched
        self._below_set   = set()     # ... and every test directory below

    # -- exploration, asked once ------------------------------------------
    def result_of(self, directory):
        """
        RETURN: ExplorationResult, what the test directory offers.
                None, where it is no test directory hwut explores.
        """
        directory = os.path.normpath(directory)
        if directory in self._result_db: return self._result_db[directory]
        found = None
        try:
            if test_directory_f(directory, ascended_spec(directory)[0]):
                found = next((r for w, r in explore_tree_stream(directory)
                              if w == "."), None)
            else:
                root  = root_conf_directory(directory)
                found = next((r for w, r in explore_tree_stream(root)
                              if os.path.normpath(os.path.join(root, w))
                                 == directory), None)
        except (RootConfMissing, OSError):
            found = None
        self._result_db[directory] = found
        return found

    # -- the entity ---------------------------------------------------------
    def path_of(self, word):
        """RETURN: str, 'word' as an absolute, normalised path."""
        return os.path.normpath(os.path.join(self.base, word))

    def case_of(self, word_tuple):
        """RETURN: (directory, test, choice) of '<dir>/<test> [<choice>]'
                   -- 'choice' None where none is written."""
        where, _, test = word_tuple[0].rpartition("/")
        choice = word_tuple[1] if len(word_tuple) > 1 else None
        return self.path_of(where or "."), test, choice

    # -- the commands -------------------------------------------------------
    def execute(self, command):
        """
        RETURN: CDone, what became of 'command' -- judged again, and
                done only where the judgement still finds it insane.
        """
        try:
            return getattr(self, "_do_" + command.verb.replace("-", "_"))(
                command.word_tuple)
        except Exception as error:                         # noqa: BLE001
            return CDone(E_Done.FAULT, "%s: %s" % (type(error).__name__,
                                                   error))

    def _do_root(self, word_tuple):
        """RETURN: CDone -- 'HWUT_ROOT/setup.conf' written into the directory
                   named; NOTHING where a boundary already stands in or
                   above it, REFUSED where it is no directory or cannot
                   be written in."""
        from ... import _boundary
        directory = self.path_of(word_tuple[0])
        if not os.path.isdir(directory):
            return CDone(E_Done.REFUSED, "no such directory")
        try:
            standing = root_conf_directory(directory)
        except RootConfMissing:
            standing = None
        if standing is not None:
            where = shown_path(os.path.join(sanitize.shown(self.base, standing),
                                            _boundary.ROOT_CONF_NAME))
            if os.path.normpath(standing) == directory:
                #  A ROOT WITHOUT 'get_data' IS COMPLETED (intend/53 V-19):
                #  the block of the repository found, nothing else moved.
                if _boundary.get_data_lacking_f(directory):
                    return self._get_data_written(directory)
                return CDone(E_Done.NOTHING, "a root stands: '%s'" % where)
            #  BELOW A ROOT (RQ-1; intend/45 R-3; D-89, 2026-11-22): an
            #  inner root cuts a project out of the tree -- never written.
            return CDone(E_Done.REFUSED,
                         "a root stands above: '%s' => none below it: a "
                         "root below a root is a project of its own, never "
                         "run from above" % where)
        return self._root_written(directory)

    def _get_data_written(self, directory):
        """RETURN: CDone, DONE where the 'get_data' block of the repository
                   found was entered into the standing root conf of
                   'directory'; REFUSED where it cannot be written, FAULT
                   where writing failed."""
        from ... import _boundary
        if not _boundary.writeable_f(os.path.join(directory, "HWUT_ROOT")):
            return CDone(E_Done.REFUSED, "no write access")
        try:
            _boundary.get_data_entered(directory)
        except (OSError, ValueError) as error:
            return CDone(E_Done.FAULT, str(error))
        return CDone(E_Done.DONE)

    def _root_written(self, directory):
        """RETURN: CDone, DONE where the template 'HWUT_ROOT/setup.conf' was
                   written into 'directory'; REFUSED where it cannot be
                   written in, FAULT where writing failed."""
        from ... import _boundary
        if not _boundary.writeable_f(directory):
            return CDone(E_Done.REFUSED, "no write access")
        try:
            _boundary.written(directory)
        except OSError as error:
            return CDone(E_Done.FAULT, str(error))
        return CDone(E_Done.DONE)

    def _do_remove(self, word_tuple):
        """RETURN: CDone -- a session, a dead lock, 'OUT/' or 'TMP/' gone."""
        path = self.path_of(word_tuple[0])
        tail = next((t for t in REMOVE_TAIL_TUPLE
                     if path.endswith(os.sep + t.replace("/", os.sep))),
                    None)
        if tail is None:
            return CDone(E_Done.REFUSED,
                         "'remove' takes %s -- nothing else"
                         % ARITY_DB["remove"][2])
        directory = path[:-len(tail) - 1]
        try:
            root_conf_directory(directory)
        except RootConfMissing:
            return CDone(E_Done.REFUSED, "no 'HWUT_ROOT/setup.conf' stands in or "
                                         "above it: not a tree of hwut's")
        if not os.path.isdir(path):
            return CDone(E_Done.NOTHING, "nothing stands there")
        try:
            if tail == SESSION_DIRECTORY_NAME:
                found_f = bool(sanitize.session_issue_list(directory))
            elif tail == LOCK_DIRECTORY_NAME:
                found_f = bool(sanitize.lock_issue_list(directory))
                if not found_f:
                    holder = sanitize.live_holder_of(directory) or {}
                    return CDone(E_Done.REFUSED,
                                 "the holder (pid %s) lives, or cannot be "
                                 "told" % holder.get("pid", "?"))
            else:
                #  'OUT/' AND 'TMP/' ARE READ BY A LIVE RUN: refused whole.
                sanitize.refuse_live(self.base, directory)
                found_f = True
        except sanitize.DirectoryLive as error:
            return CDone(E_Done.REFUSED, str(error).partition(": ")[2])
        if not found_f:
            return CDone(E_Done.NOTHING, "nothing stands there")
        try:
            remove_tree(path)
        except OSError as error:
            return CDone(E_Done.FAULT, str(error))
        self._touch_set.add(directory)
        return CDone(E_Done.DONE)

    def _explored(self, directory):
        """RETURN: [0] ExplorationResult, or None;
                   [1] CDone, the refusal where it cannot be judged."""
        result = self.result_of(directory)
        if result is None:
            return None, CDone(E_Done.REFUSED,
                               "not a test directory hwut explores")
        if result.fault_list:
            return None, CDone(E_Done.REFUSED,
                               "exploration reported %d fault(s): a "
                               "directory that cannot be read cannot be "
                               "judged" % len(result.fault_list))
        return result, None

    def _roster_entry_of(self, word):
        """
        RETURN: (str, str), the tree's root and the roster entry 'word'
                names -- where 'word' names a TEST directory the roster
                records (CR-3)
                None, else: the word names a case
        """
        from ....engine.bookkeeper import roster
        path = self.path_of(word)
        tree_root = roster.root_of(path if os.path.isdir(path)
                                   else os.path.dirname(path))
        if tree_root is None: return None
        entry = roster.entry_of(tree_root, path)
        if entry not in roster.entry_tuple(tree_root): return None
        return tree_root, entry

    def _do_forget_directory(self, tree_root, entry):
        """RETURN: CDone -- a gone TEST directory's roster entry dropped,
                   and the labels' targets below it (CR-3)."""
        from ....engine.bookkeeper import roster
        directory = roster.directory_of(tree_root, entry)
        if os.path.isdir(directory):
            return CDone(E_Done.REFUSED, "the directory stands: not gone")
        sanitize.labels_carried(tree_root, directory, None)
        roster.forgotten(tree_root, entry)
        return CDone(E_Done.DONE)

    def _do_move_directory(self, tree_root, entry, word):
        """RETURN: CDone -- a gone TEST directory's roster entry replaced
                   by the directory it stands as now, and the labels'
                   targets carried after it (CR-3)."""
        from ....engine.bookkeeper import roster
        directory = roster.directory_of(tree_root, entry)
        target    = self.path_of(word)
        if os.path.isdir(directory):
            return CDone(E_Done.REFUSED, "the directory stands: nothing moved")
        from ....engine.bookkeeper.api import standing_book_path
        if standing_book_path(target) is None:
            return CDone(E_Done.REFUSED,
                         "no book stands in the directory named")
        if roster.root_of(target) != tree_root:
            return CDone(E_Done.REFUSED,
                         "the directory named is in another tree")
        sanitize.labels_carried(tree_root, directory, target)
        roster.moved(tree_root, entry, roster.entry_of(tree_root, target))
        self._touch_set.add(target)
        return CDone(E_Done.DONE)

    def _do_forget(self, word_tuple):
        """RETURN: CDone -- an orphan's every record gone, through
                   'hwut.remove'; or, where the word names a TEST
                   directory the roster records, its entry (CR-3)."""
        from ... import remove
        found = self._roster_entry_of(word_tuple[0]) \
                if len(word_tuple) == 1 else None
        if found is not None: return self._do_forget_directory(*found)
        directory, test, choice = self.case_of(word_tuple)
        result, refusal = self._explored(directory)
        if refusal is not None: return refusal
        issue_list, _ = sanitize.orphan_issue_list(directory, result.app_set)
        word_set = set(issue.word_tuple for issue in issue_list)
        #  A TEST THAT IS GONE is an orphan in every choice.
        if (test,) not in word_set and (test, choice) not in word_set:
            offered = sanitize.offered_key_set(result.app_set)
            if (test, choice) in offered \
               or (choice is None and any(t == test for t, _ in offered)):
                return CDone(E_Done.REFUSED, "the case is offered: not an orphan")
            if os.path.exists(os.path.join(directory, test)):
                return CDone(E_Done.REFUSED,
                             "the application stands and exploration "
                             "cannot see it: unreachable, not orphaned")
            return CDone(E_Done.NOTHING, "nothing is recorded of it")
        said = []
        argv = ["--directory=%s" % directory, "--dont-ask", test] \
               + ([] if choice is None else [choice])
        code = remove.main(argv, write=said.append)
        if code.name not in ("OK", "EMPTY"):
            return CDone(E_Done.FAULT,
                         next((line.strip() for line in said
                               if line.startswith(("REFUSED", "FAULT"))),
                              "not forgotten"))
        self._touch_set.add(directory)
        return CDone(E_Done.DONE)

    def _do_move(self, word_tuple):
        """RETURN: CDone -- an orphan's every record carried after its
                   application into the directory it stands in now,
                   through 'hwut.move' (E-131)."""
        from ... import move
        found = self._roster_entry_of(word_tuple[0])
        if found is not None:
            return self._do_move_directory(*found, word_tuple[1])
        directory, test, _ = self.case_of(word_tuple[:1])
        target = self.path_of(word_tuple[1])
        result, refusal = self._explored(directory)
        if refusal is not None: return refusal
        issue_list, _ = sanitize.orphan_issue_list(directory, result.app_set)
        if (test,) not in set(issue.word_tuple for issue in issue_list):
            if os.path.exists(os.path.join(directory, test)):
                return CDone(E_Done.REFUSED,
                             "the application stands here: nothing moved")
            return CDone(E_Done.NOTHING, "nothing is recorded of it")
        if not os.path.exists(os.path.join(target, test)):
            return CDone(E_Done.REFUSED,
                         "the application does not stand in the directory "
                         "named")
        if sanitize.recorded_f(target, test):
            return CDone(E_Done.REFUSED,
                         "it is recorded there already: 'forget' the "
                         "records here instead")
        said = []
        code = move.main([os.path.join(directory, test), target,
                          "--dont-ask"], write=said.append)
        if code.name != "OK":
            return CDone(E_Done.FAULT,
                         next((line.strip() for line in said
                               if line.startswith(("REFUSED", "FAULT"))),
                              "not moved"))
        self._touch_set.add(directory)
        self._touch_set.add(target)
        return CDone(E_Done.DONE)

    def _do_book(self, word_tuple):
        """RETURN: CDone -- the standing nominal entered as accepted."""
        directory, test, choice = self.case_of(word_tuple)
        if not nominal_stands_f(directory, test, choice):
            return CDone(E_Done.REFUSED,
                         "no nominal stands: nothing to book "
                         "('hwut.accept' makes one)")
        result, refusal = self._explored(directory)
        if refusal is not None: return refusal
        issue_list, refused = sanitize.books_issue_list(directory,
                                                        result.app_set)
        if refused:
            return CDone(E_Done.REFUSED, refused[0].partition(": ")[2])
        words = (test,) if choice is None else (test, choice)
        if words not in set(issue.word_tuple for issue in issue_list):
            return CDone(E_Done.NOTHING, "the book agrees with GOOD/")
        #  AN INCOMPLETE ACCEPTANCE IS BOOKED AS ONE (B-16): a nominal
        #  carrying '##! unaccepted' makes the case an ASPIRANT.
        aspirant_f = any(carries_unaccepted_f(path)
                         for path in nominal_path_list(directory, test,
                                                       choice))
        Bookkeeper(directory).note_accept(test, choice,
                                          aspirant_f=aspirant_f)
        self._touch_set.add(directory)
        return CDone(E_Done.DONE)

    def _do_ignore(self, word_tuple):
        """RETURN: CDone -- the file's name written under 'ignore' in its
                   directory's 'hwut.conf' (exploration R-102), by
                   'hwut.config.ignore''s own writer; NOTHING where the
                   name stands there already; REFUSED where no such file
                   stands, or where it is a test, which is never a
                   wallflower."""
        from ..config import ignore as config_ignore
        from ....engine.orchestrator.exploration.explorer import explore
        path = self.path_of(word_tuple[0])
        if not os.path.isfile(path):
            return CDone(E_Done.REFUSED, "no such file stands")
        directory, name = os.path.split(path)
        try:
            result = explore(directory)
        except Exception as error:             # judged again, or not at all
            return CDone(E_Done.REFUSED, "its directory cannot be read: %s"
                                         % error)
        if name in {test for test, _ in sanitize.offered_key_set(result.app_set)}:
            return CDone(E_Done.REFUSED, "a test, not a wallflower")
        said = []
        status = config_ignore.do([os.path.relpath(path)], ask_f=False,
                                  write=said.append)
        if status != 0:
            return CDone(E_Done.FAULT, " ".join(said) or "not written")
        if any(line.startswith("Nothing to do") for line in said):
            return CDone(E_Done.NOTHING)
        return CDone(E_Done.DONE)

    # -- the links to requirement ids (spec/47 2.5) ------------------------------
    def _do_rename(self, word_tuple):
        """RETURN: CDone -- every link and 'names' entry of the project
                   that names the old id names the new one
                   ('hwut.requirements.rename'); REFUSED where the new id is
                   no row of 'requirement_db.csv'; NOTHING where nothing names
                   the old one."""
        from hwut.engine.orchestrator.exploration.link_rename \
            import rename_plan, plan_written, RenameRefused
        try:
            plan = rename_plan(self.base, [tuple(word_tuple)])
        except (RenameRefused, RootConfMissing) as error:
            return CDone(E_Done.REFUSED, str(error).replace("\n", " "))
        if not plan.write_db:
            return CDone(E_Done.NOTHING, "no link names '%s'"
                                         % word_tuple[0])
        plan_written(plan)
        for path in plan.write_db:
            self._touch_set.add(os.path.dirname(os.path.join(plan.top,
                                                             path)))
        return CDone(E_Done.DONE)

    def _do_unlink_requirement(self, word_tuple):
        """RETURN: CDone -- the requirement link taken out of the test's
                   header ('<dir>/<test> [<choice>] <link>'); REFUSED
                   where the link names a row of 'requirement_db.csv' now."""
        from hwut.engine.orchestrator.exploration.link_rename \
            import link_removed
        from hwut.engine.orchestrator.exploration.feature_db \
            import feature_db_of, FeatureDbFault
        path = self.path_of(word_tuple[0])
        link = word_tuple[-1]
        #  JUDGED AGAIN BEFORE IT ACTS: a link that names a requirement now is
        #  no longer sanitize's.
        try:
            db = feature_db_of(os.path.dirname(path))
        except (FeatureDbFault, RootConfMissing):
            db = None
        if db is not None and db.known_f(link):
            return CDone(E_Done.REFUSED, "'%s' names a requirement of '%s'"
                         % (link, os.path.basename(db.path)))
        try:
            with open(path, encoding="utf-8") as handle:
                before = handle.read()
        except OSError as error:
            return CDone(E_Done.REFUSED, str(error))
        after = link_removed(before, link)
        if after == before:
            return CDone(E_Done.NOTHING, "the header names no '%s'" % link)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(after)
        self._touch_set.add(os.path.dirname(path))
        return CDone(E_Done.DONE)

    def _do_unlink_good(self, word_tuple):
        """RETURN: CDone -- the '.link' gone (bookkeeper B-32); the text it
                   named is never touched."""
        path = self.path_of(word_tuple[0])
        if not path.endswith(".link") \
           or os.path.basename(os.path.dirname(path)) != "GOOD":
            return CDone(E_Done.REFUSED, "'unlink_good' takes %s -- nothing "
                                         "else; a requirement link: "
                                         "'unlink_requirement'"
                                         % ARITY_DB["unlink_good"][2])
        if not os.path.isfile(path):
            return CDone(E_Done.NOTHING, "nothing stands there")
        #  JUDGED AGAIN BEFORE IT ACTS: a sound link alone in its case is
        #  the case's GOOD, and is not sanitize's to take.
        directory  = os.path.dirname(os.path.dirname(path))
        insane_set = set(issue.word_tuple[0] for issue
                         in sanitize.link_issue_list(directory))
        if "GOOD/%s" % os.path.basename(path) not in insane_set:
            return CDone(E_Done.REFUSED, "the link is sound and the case's "
                                         "only GOOD => 'hwut.good.isolate' "
                                         "gives the case its own file")
        try:
            os.unlink(path)
        except OSError as error:
            return CDone(E_Done.FAULT, str(error))
        self._touch_set.add(directory)
        return CDone(E_Done.DONE)

    def _do_remark(self, word_tuple):
        """RETURN: CDone -- the constraint findings written into the
                   nominal, the book stained."""
        directory, test, choice = self.case_of(word_tuple)
        result, refusal = self._explored(directory)
        if refusal is not None: return refusal
        words = (test,) if choice is None else (test, choice)
        issue = next((i for i in sanitize.constraint_issue_list(directory,
                                                                result)
                      if i.word_tuple == words), None)
        if issue is None:
            return CDone(E_Done.NOTHING, "no finding stands unwritten")
        bookkeeper = Bookkeeper(directory)
        bookkeeper.note_stain_keyword(test, choice, STAIN_CONSTRAINT_WORD,
                                      True)
        #  WHERE IT WAS FOUND: after the line, a variable never bound at
        #  the head -- as a run writes it.
        bookkeeper.note_nominal_remark(test, choice, "stdout",
                                       list(issue.payload))
        self._touch_set.add(directory)
        return CDone(E_Done.DONE)

    def _do_move_caps(self, word_tuple):
        """RETURN: CDone -- every caps block of the carrier naming a
                   toolbox that nobody defines made one of 'toolbox' (run
                   O-58); NOTHING where none stands; REFUSED where another
                   toolbox serves the tests, or several do."""
        from ...renovate import caps_platform_moved
        from ....engine.orchestrator.exploration import finder
        path     = self.path_of(word_tuple[0])
        toolbox = word_tuple[1]
        directory, file = os.path.split(path)
        if not os.path.isfile(path):
            return CDone(E_Done.NOTHING, "no such file stands")
        result, refusal = self._explored(directory)
        if refusal is not None: return refusal
        found, refused = sanitize.caps_issue_list(directory, result)
        issue = next((i for i in found if i.word_tuple[0] == file), None)
        if issue is None:
            return CDone(E_Done.NOTHING if not refused else E_Done.REFUSED,
                         "its caps name no toolbox that nobody defines"
                         if not refused
                         else refused[0].replace(shown_path(self.base) + "/",
                                                 ""))
        if issue.word_tuple[1] != toolbox:
            return CDone(E_Done.REFUSED, "its tests take their tools from "
                                         "'%s', not '%s'"
                                         % (issue.word_tuple[1], toolbox))
        from ...renovate import caps_platform_name_set
        conf_f = (file == finder.CONF_NAME)
        with open(path, encoding="utf-8") as fh: text = fh.read()
        for named in sorted(caps_platform_name_set(text, conf_f)
                            - sanitize.defined_toolbox_set(directory)):
            text = caps_platform_moved(text, conf_f, named, toolbox)
        with open(path, "w", encoding="utf-8") as fh: fh.write(text)
        self._touch_set.add(directory)
        return CDone(E_Done.DONE)

    def _do_run(self, word_tuple):
        """RETURN: CDone -- the project's target run, through
                   'hwut.execute', in the directory and below."""
        from ... import execute
        directory, target = self.path_of(word_tuple[0]), word_tuple[1]
        if not os.path.isdir(directory):
            return CDone(E_Done.REFUSED, "no such directory")
        said = []
        code = execute.main(["--directory=%s" % directory, target],
                            write=lambda line: said.append(str(line)))
        if code.name == "EMPTY":
            return CDone(E_Done.REFUSED,
                         "no directory binds a target '%s'" % target,
                         tuple(said))
        self._below_set.add(directory)
        if code.name != "OK":
            return CDone(E_Done.FAULT, "the target failed", tuple(said))
        return CDone(E_Done.DONE, "", tuple(said))

    # -- the re-run trigger -------------------------------------------------
    def touch(self):
        """
        RETURN: list[str], what the re-run trigger says -- nothing where
                nothing was acted on.

        THE RE-RUN TRIGGER (ruled 2026-09-05). A command that ACTED has
        changed what its directory's recordings rest on; every recording
        there is suspect, and the channel's freshness is a comparison of
        modification times. So every test application there is TOUCHED:
        younger than every recording, every refreshing face runs it next
        time it is asked.
        """
        path_set = set()
        for directory in self._touch_set:
            result = self.result_of(directory)
            if result is None: continue
            path_set.update(os.path.join(directory, app.source_file)
                            for app in result.app_set)
        for directory in self._below_set:
            try:
                for where, result in explore_tree_stream(directory):
                    whole = os.path.join(directory, where)
                    path_set.update(os.path.join(whole, app.source_file)
                                    for app in result.app_set)
            except (RootConfMissing, OSError):
                continue
        if not path_set: return []
        line_list = ["TOUCHED (the re-run trigger): %d test application(s)"
                     % len(path_set)]
        for path in sorted(path_set):
            try:
                os.utime(path, None)
            except OSError as error:
                line_list.append("    could not touch %s: %s"
                                 % (sanitize.shown(self.base, path), error))
        return line_list


def nominal_path_list(directory, test, choice):
    """RETURN: list[str], every nominal in GOOD/ that stands for (test,
               choice) -- its own, and the choice-less one it shares."""
    good_dir = os.path.join(directory, "GOOD")
    if not os.path.isdir(good_dir): return []
    wanted = {(test, choice), (test, None)}
    return [os.path.join(good_dir, name)
            for name in sorted(os.listdir(good_dir))
            if name not in GOOD_OWNED_FILE_TUPLE
            and sanitize.record_key_of(name) in wanted]


def done_line_list(command, done):
    """
    RETURN: list[str], what the one-command face says of 'done':

                done: remove suite/TEST/TMP/session
                nothing to do: book suite/TEST/test-a.sh -- the book agrees
                REFUSED: remove suite/TEST/TMP/lock -- the holder lives
                ERROR: forget suite/TEST/test-x.sh -- <why>

            then whatever the act said, indented.
    """
    head = {E_Done.DONE:    "done: %s",
            E_Done.NOTHING: "nothing to do: %s",
            E_Done.REFUSED: "REFUSED: %s",
            E_Done.FAULT:   "ERROR: %s"}[done.outcome] % command.text()
    if done.reason: head += " -- %s" % done.reason
    return [head] + ["    %s" % line for line in done.said_list]
