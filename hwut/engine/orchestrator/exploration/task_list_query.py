"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: SELECT BY QUERY -- a task list that answers a wish of fixed
         keywords out of what the directory offers and what the
         Bookkeeper recorded.

'CTestTaskListQuery' is an ordinary 'CTestTaskList': 'get_test_cases'
is the whole interface, so nothing downstream learns a second door
(P-8).

THE DOMAIN IS WHAT THE DIRECTORY OFFERS. The base answers questions
about those cases and nothing else, so a base entry naming a case the
directory no longer offers cannot enter a selection at all.

A case the base has never recorded has no last run: it neither
failed nor passed nor ran since any point -- but it IS older than
every point, so '--until=' wants it. The stale wish reaches what was
never touched.

THE ORDER is the order of 'CTestTaskListAll': files sorted, choices
sorted within a file.

An empty selection is legal and is the caller's to report (P-9).
______________________________________________________________________________
"""
import fnmatch
from   ....auxiliary.path_glob import path_glob_f
import os
from ...bookkeeper.test_run_info import of_case, E_MemberState
from ....auxiliary import clock
from datetime import datetime, timezone

from ..plan.wish    import cutoff_instant
from ..plan.label   import (exclusive_set, feature_label_f,
                            label_name_tuple, literal_target_f,
                            parse_expression, selects_f)
from .configuration_tree import CTestCaseSequence
from .task_list     import (CTestTaskList, CTestTaskListAll,
                            SelectionError)


#  THE OPERATION NAMES AN OBSERVATION, NEVER A DECISION (E-36): the
#  local database records what THIS MACHINE SAW, per operation, and
#  'observation_of_case' is the only thing that may be handed it. The
#  Bookkeeper's 'result()' answers what the software IS -- a verdict
#  for a (test, choice) -- and knows no operation at all.
RUN_OPERATION = "Run"


def directory_hit_f(where, glob_text):
    """
    RETURN: bool, True where 'glob_text' names the directory 'where'
            (relative, '/'-separated) or an ancestor of it.

    ONE RULE WHEREVER A DIRECTORY IS NAMED (disc-10): a glob carrying '/'
    is matched against the path and every ancestor, LEVEL BY LEVEL ('*'
    inside one level, '**' any number -- 'auxiliary/path_glob', E-206); a
    BARE NAME against every path COMPONENT -- so everything below what it
    names goes too.

    A TRAILING '/' IS PUNCTUATION, NOT A LEVEL (2026-11-04): the shell's
    completion writes '--dir a/TEST/', and the empty level behind the
    slash matched no directory -- the whole selection came back empty.
    'a/TEST/' is 'a/TEST', and 'TEST/' is the bare name 'TEST'.
    """
    where = where.replace(os.sep, "/").strip("/")
    glob_text = glob_text.strip()
    if glob_text.startswith("./"): glob_text = glob_text[2:]
    glob_text = glob_text.rstrip("/")
    if not glob_text: return False
    if "/" in glob_text:
        part_list = where.split("/")
        return any(path_glob_f(glob_text, "/".join(part_list[:end]))
                   for end in range(1, len(part_list) + 1))
    return any(fnmatch.fnmatchcase(part, glob_text)
               for part in where.split("/"))


def dir_ruled_out_f(where, rule_tuple):
    """
    RETURN: bool, True where the directory rules -- ('+', glob) for
            '--dir', ('-', glob) for '--exclude-dir', in command-line
            order -- leave the directory 'where' out.

    GREP'S RULE (services E-15): the LAST rule matching decides; where
    none matches, the directory is out only where the FIRST rule is a
    '--dir'.
    """
    if not rule_tuple: return False
    last = None
    for kind, text in rule_tuple:
        if directory_hit_f(where, text.strip()): last = kind
    if last is not None: return last == "-"
    return rule_tuple[0][0] == "+"


def rooted_dir_glob(glob_text, root):
    """
    RETURN: str, 'glob_text' as a path relative to the run's 'root', '/'
            between -- where a wishlist made it ABSOLUTE by its './'
            (E-202); a glob naming nothing below the root becomes one no
            directory matches ('/\0'). Any other glob as it stands, and
            any glob where 'root' is None.
    """
    if not os.path.isabs(glob_text) or root is None:
        return glob_text
    root = os.path.abspath(root).replace(os.sep, "/").rstrip("/")
    if glob_text == root:          return "*"     # the whole tree
    if glob_text.startswith(root + "/"):
        return glob_text[len(root) + 1:]
    return "/\0"                  # outside the tree: matches nothing


def dir_rule_tuple_of(wish):
    """
    RETURN: tuple of (str, str), the wish's directory rules in
            command-line order -- ('+', glob) for '--dir', ('-', glob)
            for '--exclude-dir'. Its own ordered rules where it carries
            them, else every include before every exclude (so an
            exclusion still wins). Empty where the wish names no
            directory.
    """
    return wish.dir_rule_tuple \
           or tuple(("+", text) for text in wish.dir_tuple) \
            + tuple(("-", text) for text in wish.exclude_dir_tuple)


def dir_wanted_f(wish, root):
    """
    RETURN: callable, taking a directory RELATIVE to 'root' and
            answering whether the wish's directory rules want it -- to
            be handed to the walk, which then neither explores nor
            yields what the wish never asked about (2026-11-04).
            None, where the wish names no directory: every directory is
            wanted, and the walk needs no predicate at all.
    """
    rule_tuple = dir_rule_tuple_of(wish)
    if not rule_tuple: return None
    rooted = tuple((sign, rooted_dir_glob(glob_text, root))
                   for sign, glob_text in rule_tuple)
    return lambda relative: not dir_ruled_out_f(relative, rooted)


class _CFileOnly:
    """A file of a directory by its name alone: what an '--exclude' is
    matched against where the file's header did not read."""
    __slots__ = ("source_file", "choice")

    def __init__(self, source_file):
        """RETURN: _CFileOnly, the file 'source_file'."""
        self.source_file, self.choice = source_file, None


class CTestTaskListQuery(CTestTaskList):
    """The cases of the directory that answer every question the wish
    asks. Several globs hold ONE question, OR'ed; questions of
    different kinds are AND'ed."""

    def __init__(self, wish, bookkeeper=None, now=None, directory=None,
                 root=None, label_view=None):
        """
        RETURN: CTestTaskListQuery over 'wish'.

        'bookkeeper'  the ONE authority on what was recorded, made
                      above and handed down. Required where the wish
                      asks a base question ('--fail', '--pass',
                      '--since=', '--until='); 'None' where it asks
                      none.
        'now'         the instant the points are reckoned from, a
                      datetime; the current UTC instant where none is
                      given. It is a parameter so that a test may
                      state the clock.
        'directory'   WHERE THIS QUERY STANDS, relative to the run's
                      root ('suite/TEST'). A glob may carry a PATH
                      MEMBER and a query without a directory cannot
                      answer one -- so a path-bearing glob simply
                      matches nothing here, rather than guessing. The
                      TARGET FORM of 'collision' and 'dependency'
                      (R-34) is untouched: those name NEIGHBOURS
                      within one directory and admit no path.
        'root'        the run's root, ABSOLUTE. A wishlist resolves
                      its './' against ITS OWN directory and so states
                      absolute targets; only the root can bring those
                      and this query's relative 'directory' to a
                      common form. 'None' where no absolute target can
                      arise.

        'label_view'  what 'HWUT_ROOT/labels.txt' assigns (CLabelView,
                      plan/label.py), built by the file's reader and
                      handed down. Required where the wish asks a
                      LABEL question; where handed at all, the query
                      SILENCES the exclusive labels: a wish that asks no
                      label does not want what an 'x/<name>' labels.
                      'None' means NO LABEL KNOWLEDGE REACHES HERE --
                      no silence, and a '--label' wish is REFUSED
                      rather than answered by guessing.

        Raises AssertionError where a base question stands without a
        Bookkeeper -- refused at the door, not answered by guessing.
        """
        assert bookkeeper is not None or not wish.asks_base_f(), \
               "the wish asks the base (%s) and no Bookkeeper was " \
               "handed down" % wish
        assert label_view is None \
               or (directory is not None and root is not None), \
               "a label view is handed to a query that does not " \
               "know its place (directory and root)"
        self.wish       = wish
        self.bookkeeper = bookkeeper
        self.now        = now
        self.directory  = directory
        self.root       = root
        self.label_view = label_view
        self.wish_skipped_n = 0      # cases the wish did not want
        #  NOT RUN ON THIS SYSTEM (intend/59 N-26): the directory's own
        #  '@OS.<SYSTEM> { skip }' -- counted in 'wish_skipped_n' as well,
        #  and said apart once per directory.
        self.system_skipped_n = 0
        self.label_tree = None
        self.label_settled_f = False
        self.language_db     = {}       # source_file -> language | None
        #  THE FEATURE LABELS (intend/three-worlds): 'rq/<id>' -> the
        #  runs linked to it, for every one the wish or a derived label
        #  of the view names. Settled with the label question.
        self.feature_label_db = {}

    def get_test_cases(self, app_set):
        """
        RETURN: CTestCaseSequence, the cases of 'app_set' that answer
                every question the wish asks -- empty where none does.
        """
        self._settle_label()
        self._settle_language(app_set)
        self._settle_place(app_set)
        every = self._system_kept(app_set,
                                  CTestTaskListAll().get_test_cases(app_set))
        #  A wish stating nothing takes ALL AVAILABLE -- unless an
        #  exclusive label stands somewhere, for then 'available' is
        #  itself the question. An empty or silence-free view is NO
        #  VIEW for this purpose, so a tree that labels nothing walks
        #  the very path it walked before labels existed.
        if self.wish.states_nothing_f() \
           and (self.label_view is None
                or not self.label_view.silences_f()):
            return every
        return CTestCaseSequence(tuple(case for case in every
                                       if self._wanted_f(case)))

    def _system_kept(self, app_set, every):
        """
        RETURN: CTestCaseSequence, the cases of 'every' this system runs:
                those its directory's '@OS.<SYSTEM> { skip }' names are
                taken out and counted -- 'system_skipped_n', and in
                'wish_skipped_n' the SKIPPED of the run's last line.
                Asked by name, such a case is still not run.

        Raises SelectionError where 'skip' names a file the directory
        does not hold, or a choice its file does not declare: a skip
        that names nothing hides that the page changed.
        """
        spec    = getattr(app_set, "directory_spec", None)
        skip_db = getattr(spec, "skip_db", None)
        if not skip_db: return every
        choice_db = {}
        for case in every:
            choice_db.setdefault(case.source_file, set()).add(case.choice)
        refused = []
        for glob, choice_tuple in skip_db.items():
            hit_list = [name for name in choice_db
                        if fnmatch.fnmatchcase(name, glob)]
            if not hit_list:
                refused.append("'%s' names no test application here"
                               % glob)
                continue
            for choice in choice_tuple or ():
                if not any(choice in choice_db[name] for name in hit_list):
                    refused.append("'%s' declares no choice '%s'"
                                   % (glob, choice))
        if refused:
            raise SelectionError(
                "'skip' in %s: %s -- write what stands, or take the "
                "entry out" % (self._conf_shown(), "; ".join(refused)))

        def skipped_f(case):
            for glob, choice_tuple in skip_db.items():
                if not fnmatch.fnmatchcase(case.source_file, glob): continue
                if choice_tuple is None or case.choice in choice_tuple:
                    return True
            return False

        kept = tuple(case for case in every if not skipped_f(case))
        skipped_n = len(every) - len(kept)
        self.system_skipped_n += skipped_n
        self.wish_skipped_n   += skipped_n
        return CTestCaseSequence(kept)

    def _conf_shown(self):
        """RETURN: str, the directory's 'hwut.conf' as the run names it."""
        return "'%s'" % "/".join(part for part in (self.directory,
                                                   "hwut.conf") if part)

    def _wanted_f(self, case):
        """
        RETURN: bool, True where the case answers every question the
                wish asks.

        COUNTED, NOT FORGOTTEN. A case the wish does not want is
        SKIPPED -- 'wish_skipped_n', the 'skip_n' of 'tree-done' --, one
        that an exclusive label hides among them (intend/70 o-5). It is
        no result and stands in no closing number.
        """
        wanted = not self._label_hidden_f(case) \
                 and self._wanted_by_wish_f(case)
        if not wanted: self.wish_skipped_n += 1
        return wanted

    def _wanted_by_wish_f(self, case):
        """
        RETURN: bool, True where the case answers every question the
                wish asks, the labels apart.
        """
        if self._dir_ruled_out_f():                         return False
        if self._outside_language_f(case):                  return False
        if self._outside_place_f(case):                     return False
        if self._excluded_f(case):                          return False
        if self.wish.asks_glob_f() and not self._glob_hit_f(case):
            return False
        if not self.wish.asks_history_f():
            return True

        #  '--unaccepted' (E-58): NO NOMINAL STANDS. A fact of the
        #  store, not of the book -- a nominal can be blessed and the
        #  book know nothing of it (accepted outside the book, E-41).
        if self.wish.unaccepted_f:
            if self._nominal_stands_f(case): return False
            if not (self.wish.fail_f or self.wish.pass_f
                    or self.wish.since_spec or self.wish.until_spec
                    or self.wish.faster_than_ms is not None):
                return True
        entry = self.bookkeeper.result(case.source_file, case.choice)
        observed = self._observation(case)
        #  '--untested' (intend/53 V-17): KNOWN, and the revision read
        #  holds no verdict for it. Beside '--fail' the two are OR'ed --
        #  what is not proven on the revision.
        if self.wish.untested_f:
            untested_f = entry is None and \
                         self.bookkeeper.registered_f(case.source_file,
                                                      case.choice)
            failed_f   = entry is not None \
                         and entry.get("verdict") is not None \
                         and entry["verdict"].failed_f
            if not (untested_f or (self.wish.fail_f and failed_f)):
                return False
            if untested_f: return True
        if entry is None:
            #  NEVER RUN. It has no last verdict and lies since no
            #  point -- but it is older than every point: '--until='
            #  alone among the base questions wants it.
            return self.wish.until_spec is not None \
                   and not self.wish.fail_f and not self.wish.pass_f \
                   and self.wish.since_spec is None

        #  AN ASPIRANT IS NEITHER (B-14): what never ran cannot have
        #  failed, and '--fail' iterates FAIL and nothing else.
        verdict = entry.get("verdict")
        if self.wish.fail_f and not (verdict is not None and verdict.failed_f):
            return False
        if self.wish.pass_f and not (verdict is not None and verdict.passed_f):
            return False

        #  THE INSTANT AND THE DURATION ARE OBSERVATIONS, and live in
        #  THIS MACHINE'S local database, never in the book (E-22).
        #  SILENCE IS NOT SELECTED: a case this machine has not
        #  observed answers no observation question, and a fresh
        #  checkout selects nothing here -- the correct answer, not a
        #  defect.
        if self.wish.faster_than_ms is not None:
            if observed is None or observed.duration_ms is None:
                return False
            if observed.duration_ms >= self.wish.faster_than_ms:
                return False
        instant = None if observed is None \
                  else self._instant_of_epoch(observed.when)
        if self.wish.since_spec is not None:
            cutoff = cutoff_instant(self.wish.since_spec, self._now())
            if instant is None or instant < cutoff:         return False
        if self.wish.until_spec is not None:
            cutoff = cutoff_instant(self.wish.until_spec, self._now())
            if instant is None or instant >= cutoff:        return False
        return True

    def _test_run_info(self, case):
        """
        RETURN: CTestRunInfo, the case's live entry -- its MEMBER STATE
                read from the files, its other fields from the book
                (B-15). None where no bookkeeper is at hand, or where
                the store cannot be read.

        THE ONE DOOR. This query no longer asks whether a nominal
        stands and decides for itself what that means: it asks the
        entry, and the entry answers 'is_runnable()'.
        """
        if self.bookkeeper is None: return None
        try:
            return of_case(self.bookkeeper.directory, case.source_file,
                           case.choice, self.bookkeeper)
        except Exception:
            return None

    def _nominal_stands_f(self, case):
        """RETURN: bool, True where something was accepted for the case
        -- the entry is not UNKNOWN. False where nothing was, or where
        no bookkeeper is at hand."""
        info = self._test_run_info(case)
        if info is None: return False
        return info.member_state.state is not E_MemberState.UNKNOWN


    def _observation(self, case):
        """
        RETURN: Observation | None -- what THIS MACHINE last saw the
                'Run' of that case do; None where it has seen none, or
                where the local file cannot be read (a corrupt local
                file selects nothing rather than refusing a whole run).
        """
        from .observation_access import observation_of_case
        return observation_of_case(self.bookkeeper, case, RUN_OPERATION)

    @staticmethod
    def _instant_of_epoch(when):
        """
        RETURN: datetime | None, the epoch second as an aware UTC
                instant -- the shape the window compares against.
        """
        if when is None: return None
        from datetime import datetime, timezone
        return datetime.fromtimestamp(int(when), tz=timezone.utc)

    def _settle_language(self, app_set):
        """
        RETURN: None. Settles the wish's language question for THIS
                app set: every name '--language' gives must stand as an
                entry of 'language-setup' (R-75), and each test
                application's resolved language is noted for the
                predicate.

        Raises SelectionError, naming the name and the declared
        entries, where a name no entry declares is asked for: a
        misspelt language silently selecting nothing is how an author
        comes to believe a set is empty.
        """
        if not self.wish.language_tuple: return
        setup_db = getattr(app_set.directory_spec, "language_setup", None) \
                   or {}
        for name in self.wish.language_tuple:
            if name not in setup_db:
                raise SelectionError(
                    "'--language=%s' names no entry of 'language-setup' "
                    "in 'HWUT_ROOT/setup.conf'; declared: %s"
                    % (name, ", ".join(sorted(setup_db)) or "(none)"))
        self.language_db = {app.source_file: app.language
                            for app in app_set}

    def _outside_language_f(self, case):
        """
        RETURN: bool, True where the wish names languages and the
                case's test application is of none of them.
        """
        if not self.wish.language_tuple: return False
        return self.language_db.get(case.source_file) \
               not in self.wish.language_tuple

    def _settle_place(self, app_set):
        """
        RETURN: None. Settles, for THIS app set, what its cases require,
                where the wish asks it ('--toolbox', '--exclude-toolbox';
                intend/85 law 35).

        Raises SelectionError where a word names what the project has not
        ('plan/required.refusal_text').
        """
        if not self.wish.asks_toolbox_f(): return
        from ..plan.required import CRequired, refusal_text
        from .tree_explorer  import root_conf_directory
        here = os.path.abspath(os.path.join(self.root or "",
                                            self.directory or ""))
        text = refusal_text(self.wish, root_conf_directory(here))
        if text is not None: raise SelectionError(text)
        self.required = CRequired(here, app_set)

    def _outside_place_f(self, case):
        """
        RETURN: bool, True where the case does not require what '--toolbox'
                names, or requires what '--exclude-toolbox' names; or, in a
                face that runs nothing, where its last verdict was not made
                on a host that '--host' names, or on one that
                '--exclude-host' names -- one without a verdict was made
                nowhere. In a run the cut says whose a case is
                ('run/orchestrate.py').
        """
        if self.wish.asks_toolbox_f() \
           and not self.required.wanted_f(self.wish, case.source_file,
                                          case.choice):
            return True
        if self.wish.cut_f or not self.wish.asks_host_f(): return False
        made_set = set(self.bookkeeper.host_tuple(case.source_file,
                                                  case.choice))
        return bool(self.wish.host_tuple
                    and not made_set & set(self.wish.host_tuple)) \
               or bool(made_set & set(self.wish.excluded_host_tuple))

    def _settle_label(self):
        """
        RETURN: None. Settles the wish's label question, once, at the
                first selection -- inside 'get_test_cases', which is
                the one door every face already guards.

        Raises SelectionError where the wish asks a label question and
        no label view was handed down -- refused, not silently
        answered with everything -- or where it names a label that
        does not stand, BY NAME: a misspelt label silently naming
        nothing is how an author comes to believe a set is empty.
        """
        if self.label_settled_f: return
        self.label_settled_f = True
        if self.label_view is not None: self._settle_feature_label()
        if not self.wish.asks_label_f(): return
        if self.label_view is None:
            raise SelectionError(
                "'--label %s' asks 'HWUT_ROOT/labels.txt', and no label "
                "view reaches this selection" % self.wish.label_spec)
        self.label_tree = parse_expression(self.wish.label_spec)
        unknown = [name for name in label_name_tuple(self.label_tree)
                   if name not in self.label_view.defined
                   and not feature_label_f(name)]
        if unknown:
            raise SelectionError(
                "no label '%s' stands in 'HWUT_ROOT/labels.txt'"
                % "', '".join(unknown))

    def _settle_feature_label(self):
        """
        RETURN: None. Fills 'feature_label_db' with the runs of every
                requirement label ('rq/<id>') the wish names -- strictly:
                an id no 'requirement_db.csv' row holds is refused by name -- or
                a derived label of the view names, leniently: there an
                unknown feature holds no run.

        Raises SelectionError as 'feature_link.feature_label_case_set'
        does.
        """
        from .feature_link import feature_label_case_set
        wanted = set()
        if self.wish.label_spec is not None:
            wanted = {name for name in label_name_tuple(
                          parse_expression(self.wish.label_spec))
                      if feature_label_f(name)}
        for name in sorted(wanted):
            if name not in self.feature_label_db:
                self.feature_label_db[name] = \
                    feature_label_case_set(self.root, name)
        view_list = [self.label_view]
        while view_list:
            view = view_list.pop()
            view_list.extend(view.inner_tuple)
            for _, tree in view.derived:
                for name in label_name_tuple(tree):
                    if feature_label_f(name) \
                       and name not in self.feature_label_db:
                        self.feature_label_db[name] = \
                            feature_label_case_set(self.root, name,
                                                   strict_f=False)

    def _label_hidden_f(self, case):
        """
        RETURN: bool, True where the labels hide the case: the wish's
                label expression does not select it ('label.selects_f')
                -- or, where the wish asks NO label, the case carries an
                exclusive one.
                False where no label view reaches this query: no
                knowledge, no silence.

        THE SILENCE IS THE WISH'S, not one face's: a wish that asks no
        label does not want what 'x/<name>' labels, and every face that
        selects through a wish is silent alike -- else 'hwut.report.list'
        and 'hwut.run --wishlist' would select different sets and the
        disc-5 round trip would no longer close.
        """
        if self.label_view is None: return False
        label_set = self._label_set_of(case)
        if self.label_tree is not None:
            return not selects_f(self.label_tree, label_set)
        if not exclusive_set(label_set):         return False
        #  AN EXPLICIT TARGET DOMINATES THE SILENCE (disc-8): the
        #  silence is what a wish carries when it asks NOTHING, and a
        #  named run is not nothing. A face that names a run and then
        #  passes it by is the silent failure this whole feature
        #  exists to prevent, arriving from the other side.
        return not self._named_literally_f(case)

    def _label_set_of(self, case):
        """
        RETURN: frozenset[str], the labels the case carries: assigned,
                derived, and the requirement labels asked for.
        """
        where = os.path.normpath(os.path.join(
                    self.root, self.directory, case.source_file))
        extra = frozenset(name for name, case_set
                          in self.feature_label_db.items()
                          if (where, case.choice) in case_set)
        return self.label_view.label_set_of(where, case.choice, extra)

    def _now(self):
        """
        RETURN: datetime, the stated clock, or the current UTC instant
                where none was stated.
        """
        now = self.now or clock.now()
        if now.tzinfo is None: now = now.replace(tzinfo=timezone.utc)
        return now

    def _dir_ruled_out_f(self):
        """
        RETURN: bool, True where the wish's directory rules -- '--dir'
                and '--exclude-dir' -- leave this query's directory out.

        GREP'S RULE, as GNU grep settles '--include' against
        '--exclude': the rules are read IN COMMAND-LINE ORDER and the
        LAST ONE MATCHING decides. Where none matches, the directory is
        out only where the FIRST rule is a '--dir' -- naming a
        directory asks for it and nothing else, and several are a union
        among themselves (disc-10), NARROWING the rest of the wish:
        '--dir a --fail' is 'the failing runs under a'.

        A wish built without its ordered rules states includes before
        excludes, so an exclusion still wins there.

        THE MATCHING IS ONE RULE: a glob carrying '/' is matched
        against the whole relative path and every ancestor, a BARE NAME
        against every path COMPONENT -- so an '--exclude-dir' takes
        everything below what it names.
        """
        rule_tuple = dir_rule_tuple_of(self.wish)
        if not rule_tuple or self.directory is None: return False
        return dir_ruled_out_f(self.directory,
                               tuple((sign, self._rooted(glob_text))
                                     for sign, glob_text in rule_tuple))

    def _rooted(self, glob_text):
        """
        RETURN: str, 'glob_text' as a path relative to the run's root, '/'
                between -- where a wishlist made it ABSOLUTE by its './'
                (E-202); a glob naming nothing below the root becomes one
                no directory matches. Any other glob as it stands.
        """
        return rooted_dir_glob(glob_text, self.root)

    def _excluded_f(self, case):
        """
        RETURN: bool, True where an '--exclude' of the wish names the
                case -- and such an exclusion OUTRANKS every include: a
                case it names is not wanted, whatever else selected it.
                Directories are the directory rules' ('_dir_ruled_out_f').
        """
        for text in self.wish.exclude_tuple:
            file_glob, _, choice_glob = text.partition(" ")
            if not self._file_hit_f(case, file_glob.strip()): continue
            choice_glob = choice_glob.strip()
            if not choice_glob:                            return True
            choice = "" if case.choice is None else case.choice
            if fnmatch.fnmatchcase(choice, choice_glob):   return True
        return False

    def file_excluded_f(self, file_name):
        """
        RETURN: bool, True where an '--exclude' of the wish names the file
                'file_name' of this query's directory WHOLE, no choice
                beside it: the file is not asked for, whatever it holds --
                also where its header does not read and it is no case at
                all (the list of errors, D-136).
        """
        case = _CFileOnly(file_name)
        return any(not text.partition(" ")[2].strip()
                   and self._file_hit_f(case, text.partition(" ")[0].strip())
                   for text in self.wish.exclude_tuple)

    def _named_literally_f(self, case):
        """
        RETURN: bool, True where a LITERAL target of the wish names
                the case -- the file alone, which names every choice
                of it, or file and choice together.

        A glob does not count ('literal_target_f'): where it meets
        only silenced runs it draws a WARNING instead
        ('glob_reach'), so nothing is ever quietly passed by.
        """
        for text in self.wish.glob_tuple:
            if not literal_target_f(text):        continue
            if self._target_hit_f(case, text):    return True
        return False

    def glob_reach(self, app_set):
        """
        RETURN: [0] frozenset[str], every glob of the wish that met at
                    least one case here, the labels disregarded.
                [1] frozenset[str], those of them that met at least
                    one case the labels leave VISIBLE.
                [2] frozenset[(str, str)], '(glob, label)' per exclusive
                    label of a case that the glob met and the labels hide.

        A caller unions both over the whole walk before it judges: a
        glob silenced in one directory may stand plainly in the next,
        and a warning about it there would be a lie.
        """
        met     = set()
        visible = set()
        hiding  = set()
        for case in CTestTaskListAll().get_test_cases(app_set):
            for text in self.wish.glob_tuple:
                if not self._target_hit_f(case, text): continue
                met.add(text)
                if not self._label_hidden_f(case):
                    visible.add(text)
                else:
                    hiding.update((text, label) for label
                                  in exclusive_set(self._label_set_of(case)))
        return frozenset(met), frozenset(visible), frozenset(hiding)

    def _target_hit_f(self, case, text):
        """
        RETURN: bool, True where the one target 'text' names the case.
        """
        choice = "" if case.choice is None else case.choice
        file_glob, _, choice_glob = text.partition(" ")
        if not self._file_hit_f(case, file_glob.strip()): return False
        choice_glob = choice_glob.strip()
        if not choice_glob:                               return True
        return fnmatch.fnmatchcase(choice, choice_glob)

    def _glob_hit_f(self, case):
        """
        RETURN: bool, True where any glob of the wish names the case.

        A glob of one member names the file and means every choice of
        it; a glob of two members names file and choice, one blank
        between (R-34).

        THE FILE MEMBER MAY CARRY A PATH -- 'messaging/*/test-queue.py'
        -- which is matched against this query's directory joined with
        the file name. A path SELECTS ACROSS A TREE, which is what a
        wishlist does; it is illegal where a target NAMES A NEIGHBOUR
        ('collision', 'dependency'), and those read the bare form.

        A path-bearing glob against a query that does not know its
        directory matches NOTHING: the question cannot be answered
        here, and answering it by ignoring the path would select the
        right file in the wrong place.
        """
        return any(self._target_hit_f(case, text)
                   for text in self.wish.glob_tuple)

    def _file_hit_f(self, case, file_glob):
        """
        RETURN: bool, True where 'file_glob' names the case's file --
                by the bare name where the glob carries no path, by
                '<directory>/<file>' where it does.

        A glob of './x' is the same as one of 'x': the leading dot is
        how a wishlist writes 'here' and carries no path of its own.

        AN ABSOLUTE GLOB is what a wishlist leaves behind, having
        resolved its './' against its own directory; it is matched
        against the case's absolute path, which only the root can
        build.
        """
        if file_glob.startswith("./"): file_glob = file_glob[2:]
        if "/" not in file_glob:
            return fnmatch.fnmatchcase(case.source_file, file_glob)
        if self.directory is None: return False
        where = "%s/%s" % (self.directory.replace(os.sep, "/").strip("/"),
                           case.source_file)
        #  A PATH GLOB IS MATCHED LEVEL BY LEVEL (E-206): '*' stays inside
        #  one level, '**' spans any number.
        if not os.path.isabs(file_glob):
            return path_glob_f(file_glob, where)
        if self.root is None: return False
        whole = os.path.normpath(os.path.join(self.root, where))
        return path_glob_f(file_glob, whole.replace(os.sep, "/"))

    def _instant(self, when_text):
        """
        RETURN: datetime, the recorded instant, UTC / None, where the
                entry carries no readable instant.
        """
        if not when_text: return None
        try:
            when = datetime.fromisoformat(when_text)
        except ValueError:
            return None
        if when.tzinfo is None: when = when.replace(tzinfo=timezone.utc)
        return when
