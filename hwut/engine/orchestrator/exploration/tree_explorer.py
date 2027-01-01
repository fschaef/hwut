"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE TREE WALK -- the stage before 'explore()'. It walks down
         from a root, finds the TEST DIRECTORIES, and folds 'hwut.conf'
         down the tree as a CONFIGURATION TREE (R-69): a parent's
         values flow down, the child's own word wins -- the R-26 law
         lifted one level.

THE CHAIN IS CLIMBED BEFORE IT IS DESCENDED. From the directory the
caller names, the walk ASCENDS through the parents, collecting every
'hwut.conf' it passes, until it reaches a 'HWUT_ROOT/setup.conf'. The
collected confs are then applied OUTERMOST FIRST, so the innermost
word wins -- the same law as the descent, reached from the other end:

    path/HWUT_ROOT/setup.conf                        (4)  applied first
    path/to/hwut.conf                          (3)
    path/to/my/test/hwut.conf                  (2)
    path/to/my/test/directory/TEST/hwut.conf   (1)  applied last
                                                    then the headers

THE EFFECTIVE CONFIGURATION OF A TEST DIRECTORY IS A FACT ABOUT THE
TREE, not about where the person happened to stand. Running from the
project root and running from inside a test directory must agree, and
the suite says they do.

A TREE WITH NO 'HWUT_ROOT/setup.conf' ABOVE IT IS AN ERROR, not a default.
An author has to know that global configuration exists and that an
inheriting, shadowing chain is in force; discovering it by accident,
years later, from a value nobody can account for, is worse than being
stopped at the door.

A TEST DIRECTORY is one whose NAME equals the effective
'test_directory' key -- 'TEST' where nobody states it. The name that
applies to a directory is decided by its parent chain: a directory
cannot rename itself.

WHAT FLOWS DOWN -- the keys that configure tests in general:

    app_defaults       merged parameter by parameter, child's word wins
    language_setup    per language, the child's word wins whole
    ignore            ADDED: the child's globs join the inherited ones
    admit             ADDED, the same (ruled 2026-10-19, D-25: what the
                      parent ignores stays ignored below it; 'admit' is
                      the one way out)
    test_directory    the child's word wins
    script_caps       the child's word wins whole (B-17): the caps every
                      script of a directory runs under

WHAT DOES NOT: 'on_entry', 'on_exit', 'on_before_test', 'on_after_test',
'collision', 'dependency' and the
directory's own TARGETS name LOCAL files and actions; stated at a tree
level -- a directory that is not a test directory -- they draw a fault
and flow nowhere.

AND WHAT BELONGS TO THE ROOT ALONE ('ROOT_CONF_ONLY_REASON_DB') is
stated once, in 'HWUT_ROOT/setup.conf', and refused anywhere else.

The walk descends in sorted order, skips names beginning '.', and does
not descend INTO a test directory: what stands below one is that
directory's own.
______________________________________________________________________________
"""
import os
from dataclasses import dataclass, replace

from .          import finder
from .          import reader
from .explorer  import explore, governed, conf_fault_f
from .fault     import Fault, E_FaultKind
from .configuration_tree import DirectorySpec
from hwut.auxiliary.shown_path import shown_path
from hwut.auxiliary.repository_mark import repository_of
from ....auxiliary.no_entry import (TRANSIENT_DIRECTORY_NAME,
                                    below_no_entry_f, no_entry_f,
                                    own_ground_f, entered,
                                    OLD_ROOT_CONF_NAME)


FALLBACK_TEST_DIRECTORY = "TEST"

#  The keys that flow down the tree; everything else is local.
INHERITABLE_FIELD_TUPLE = ("app_defaults", "language_setup", "ignore",
                           "admit",
                           "test_directory",
                           "free_disk_min_mb",
                           "script_caps",
                           "requires_tuple", "feature_name_db")
LOCAL_FIELD_TUPLE       = ("on_entry", "on_exit", "on_before_test",
                           "on_after_test", "collision",
                           "dependency", "target_db", "skip_db")

#  THE ROOT CONF'S ALONE: field -> WHY it is the root's alone, for the
#  fault that names it. The keys ARE the list -- every check loops over
#  this table, so a field cannot be checked without a reason to give,
#  nor given a reason and left unchecked.
ROOT_CONF_ONLY_REASON_DB = {
    "language_setup": "the language table is read in ONE place (R-73): "
                      "a file's language, its interpreter and its "
                      "coverage tools must not depend on where in the "
                      "tree it stands",
    "free_disk_min_mb": "the floor is a property of the DISK, not of a "
                      "directory: every case on it shares one (D-24)",
    "feature_source": "a project's requirement ids stand in ONE file, named "
                      "by its root (spec/47 1.1)",
    "get_data":       "a run names ONE revision, the root's: every "
                      "record of the run carries it (intend/53 V-4)",
    "service":        "a service runs the whole project: what it is told of "
                      "it stands once (spec/88 section 6)",
    "sign":           "a record of verdicts is signed by the root's "
                      "command, one for the tree (intend/53 V-23)",
    "env":            "what a command line means -- its '${NAME}', the "
                      "path its program is searched on -- is ONE for "
                      "the tree (intend/59 N-5)",
}


def root_only_fault(name, conf_name, position):
    """
    RETURN: Fault, VOCABULARY: the root-conf-only field 'name' met in
            'conf_name', with the reason it is refused there.
    """
    return Fault(E_FaultKind.VOCABULARY, conf_name, position,
                 "'%s' outside '%s': %s"
                 % (KEY_OF_FIELD.get(name, name), ROOT_CONF_NAME,
                    ROOT_CONF_ONLY_REASON_DB[name]))

#  Field -> the KEY AN AUTHOR WRITES. A fault that names the record
#  field sends the reader looking for a word that is not in his file.
KEY_OF_FIELD = {"target_db":      "target",
                "language_setup": "language-setup",
                "requires_tuple": "tools",
                "feature_source": "requirements.source",
                "get_data":       "get_data",
                "service":        "service",
                "sign":           "sign",
                "env":            "env",
                "skip_db":        "skip"}

#  THE BOUNDARY OF THE ASCENT, and the most dominant configuration
#  there is. It plays BOTH ROLES: it is READ like any other conf --
#  and may be empty, which says only 'the tree ends here' -- and it
#  STOPS the climb, so nothing above a project can reach into it.
#  The NAME is the finder's, which also keeps it out of the source
#  file candidates: one definition, not two.
ROOT_CONF_NAME = finder.ROOT_CONF_NAME


@dataclass(frozen=True, slots=True)
class CTreeExploration:
    """What one TREE yields: the test directories in walk order, each
    with its ExplorationResult, and the faults of the walk itself.
    A directory is named RELATIVE to the root, '/'-separated."""
    root:         str
    result_tuple: tuple      # of (directory, ExplorationResult)
    fault_tuple:  tuple
    #  THE INNER ROOTS THE WALK STOPPED AT (RQ-1): one NOTE each, a
    #  finding that decides nothing.
    note_tuple:   tuple = ()

    def __iter__(self):
        """YIELD: [0] str                one directory, walk order.
                  [1] ExplorationResult  what it offers."""
        yield from self.result_tuple


#  A 'HWUT_ROOT/setup.conf' CLOSES A BUBBLE (RQ-9, services E-200, amending
#  E-174): from inside there is no way out -- every climb ends at the
#  NEAREST root; from outside a walk that SELECTS OR RUNS enters every
#  bubble it meets, the configuration RESET from that bubble's file, so a
#  case gets one verdict wherever hwut is called -- unless the wish says
#  '--no-bubbles' ('Wish.no_bubbles_f', E-202), which the selecting
#  walks hand in as 'boundary_f'. Walks that MAINTAIN a root's own files
#  (feature registry, sanitize, renovate) stay inside their bubble:
#  they keep the default, 'boundary_f' True.


def inner_root_note(relative):
    """
    RETURN: str, the NOTE a walk that MAINTAINS a root's own files says
            where it stops at an inner 'HWUT_ROOT/setup.conf' (RQ-1, RQ-9):
            which directory, and where to do it for that bubble. Walks
            that select or run enter, unless the wish says
            '--no-bubbles' -- then they say this NOTE too.
    """
    return "NOTE  %s/: a project of its own (HWUT_ROOT/setup.conf) => run " \
           "hwut inside it" % relative


def inner_root_f(path):
    """
    RETURN: bool, True where the directory 'path' holds a
            'HWUT_ROOT/setup.conf' of its own -- a project of its own, which a
            walk from above does not enter (RQ-1).
    """
    return os.path.isfile(os.path.join(path, ROOT_CONF_NAME))


def inner_root_tuple(directory):
    """
    RETURN: tuple[str], the ABSOLUTE directories below 'directory' that
            hold a 'HWUT_ROOT/setup.conf' of their own -- the bubbles a walk
            from 'directory' enters (RQ-9) -- walk order, nested ones
            included; empty where there is none.
    """
    found = []
    for here, name_list, _file_list in os.walk(os.path.abspath(directory)):
        name_list[:] = entered(here, name_list, boundary_f=False)
        for name in name_list:
            path = os.path.join(here, name)
            if inner_root_f(path): found.append(path)
    return tuple(found)


def inner_root_note_tuple(directory):
    """
    RETURN: tuple[str], one NOTE per OUTERMOST inner 'HWUT_ROOT/setup.conf'
            below 'directory' -- 'NOTE  editor/: own root, not walked =>
            do it inside it', the path from 'directory' -- what a face
            that MAINTAINS a root's own files says of the bubbles it does
            not enter (E-200); empty where there is none.

    MEASURED before (book D-76): 'hwut.features.register' and
    'hwut.sanitize.propose' passed an inner project in silence.
    """
    top = os.path.abspath(directory)
    found = []
    for path in inner_root_tuple(top):
        if any(path.startswith(outer + os.sep) for outer in found): continue
        found.append(path)
    return tuple(inner_root_note(os.path.relpath(path, top).replace(os.sep, "/"))
                 for path in found)


#  ONE PROJECT, ONE FOREST (intend/45 R-1, R-3; amends spec 43 T-m): a
#  'HWUT_ROOT/setup.conf' below the root is another project with features of its
#  own, or none -- never part of the forest above. The walks that read the
#  features stop at it, with its NOTE.


def forest_owner_f(path):
    """
    RETURN: bool, True where the directory 'path' holds a 'HWUT_ROOT/setup.conf'
            -- another project, where a walk of the features from above
            stops (intend/45 R-3).
    """
    return inner_root_f(path)


def forest_gate_of(root):
    """
    RETURN: function, the bubble gate of a walk of the features from
            'root': the bubble 'root' stands in, GATE_RUN; an inner bubble,
            GATE_HANDED -- not walked here -- where it holds a forest of
            its own, GATE_RUN, entered, else.

    Raises RootConfMissing where no 'HWUT_ROOT/setup.conf' bounds 'root'.
    """
    own = os.path.normpath(root_conf_directory(root))
    return lambda path: GATE_RUN \
           if os.path.normpath(path) == own or not forest_owner_f(path) \
           else GATE_HANDED


#  WHAT A BUBBLE GATE ANSWERS for a bubble's root directory (spec/42
#  section 3; 'plan/bubble.py' decides): explored here, not run here --
#  its inner bubbles still sought (ruling 19) -- or handed to a platform,
#  its whole subtree left to it (ruling 3).
GATE_RUN, GATE_NOT_RUN, GATE_HANDED = "run", "not-run", "handed"


def explore_tree_stream(root, fault_list=None,
                        note_list=None, boundary_f=True, bubble_gate=None,
                        wanted_f=None, entry_gate=None):
    """
    YIELD: [0] str                one test directory, RELATIVE to
                                  'root', in walk order.
           [1] ExplorationResult  what it offers.

    THE SAME WALK AS 'explore_tree', ONE DIRECTORY AT A TIME. A
    directory is yielded the moment its exploration finishes, so a
    face can SHOW it while the rest of the tree is still being asked.
    On a large tree the eager form spends a long while with nothing on
    the screen.

    'fault_list' is the caller's accumulator, appended to as the walk
    goes. It is COMPLETE ONLY WHEN THE GENERATOR IS EXHAUSTED: a fault
    below a directory cannot be known before the walk reaches it. A
    face that must report faults reads the list after the loop; a face
    that streams and shows no trailing block need not read it at all.

    WALK ORDER IS PRESERVED. The recursion is the same, sorted the
    same; only the accumulator became a yield.

    AN INNER 'HWUT_ROOT/setup.conf' IS A BOUNDARY (RQ-1): a project of its own
    starts there, and the walk does not enter it -- 'note_list', the
    caller's accumulator, receives one NOTE per inner root. With
    'boundary_f' False (a selecting walk) the walk enters, and at the
    inner root the configuration is RESET from that file alone: nothing
    above it reaches below it, root-only keys included.

    'bubble_gate' takes a bubble's root directory (absolute) and answers
    GATE_RUN, GATE_NOT_RUN or GATE_HANDED; None runs every bubble. A
    bubble not run is walked for its inner bubbles and nothing of it is
    explored -- no application interviewed, no book opened (ruling 21);
    a bubble handed is not entered at all.

    'wanted_f' takes a test directory RELATIVE to 'root' and answers
    whether the WISH asked about it ('task_list_query.dir_wanted_f');
    None asks about every one. A directory it refuses is NOT EXPLORED
    and NOT YIELDED -- the walk descends past it (a wanted directory may
    lie below) and nothing of it is interviewed, read or reported
    (2026-11-04). MEASURED before: '--dir' filtered the CASES alone, so
    a run narrowed to one directory still interviewed all 129 and said
    'the selection is empty' of 128 of them.

    'entry_gate' takes a directory (absolute) and the tools it requires
    ('DirectorySpec.requires_tuple', o-57) and answers None -- the
    platform it runs on announces them all -- or the NOTE that it is not
    entered; such a directory is passed over as a bubble not run is
    (its inner bubbles still sought), the NOTE given to 'note_list'.
    None enters every one.
    """
    if fault_list is None: fault_list = []
    if note_list  is None: note_list  = []
    inherited, ascent_fault_list = ascended_spec(root)
    #  A BUBBLE NOT RUN COUNTS NOTHING, its confs' faults neither (ruling
    #  21): they are read -- the walk seeks its inner bubbles -- and kept
    #  out of the walk's faults.
    state = GATE_RUN if bubble_gate is None \
            else bubble_gate(root_conf_directory(root))
    if state == GATE_RUN: fault_list.extend(ascent_fault_list)
    #  ASKED INSIDE A DIRECTORY NO WALK ENTERS -- a coverage output, a
    #  marked directory, 'TMP', 'OUT': nothing there is a test (R-85).
    if below_no_entry_f(root, lambda here: os.path.isfile(
                                  os.path.join(here, ROOT_CONF_NAME))):
        return
    #  WHAT GOVERNS FROM ABOVE (ND7): the faults of the files the climb
    #  read -- the root's 'HWUT_ROOT/setup.conf' and every 'hwut.conf' on the
    #  way down to here.
    above_tuple = tuple(f for f in ascent_fault_list if conf_fault_f(f))
    if state == GATE_HANDED: return
    if state == GATE_RUN and entry_gate is not None \
       and test_directory_f(root, inherited):
        #  A TEST DIRECTORY ASKED ITSELF: its own conf joins the climb's.
        text = _entry_refused(entry_gate, root, inherited,
                              own_requires(root))
        if text: note_list.append(text)
        if text is not None: state = GATE_NOT_RUN
    if test_directory_f(root, inherited):
        if state == GATE_RUN and (wanted_f is None or wanted_f(".")):
            yield (".", governed(explore(root, inherited=inherited),
                                 above_tuple))
    else:
        yield from _walk_stream(root, ".", inherited,
                                fault_list, note_list, boundary_f,
                                above_tuple=above_tuple,
                                explore_f=(state == GATE_RUN),
                                bubble_gate=bubble_gate,
                                wanted_f=wanted_f,
                                entry_gate=entry_gate)


def test_directory_name_tuple(bubble_path):
    """
    RETURN: tuple of str, every test directory of the bubble at
            'bubble_path' and of its inner bubbles, relative to it, walk
            order -- found by the walk alone (names, 'test_directory' of
            the confs): nothing explored, nothing interviewed, no file
            written (spec/42 section 5: the near 'tree-begun' of a bubble
            handed to a platform).
    """
    inherited, _ = ascended_spec(bubble_path)
    if test_directory_f(bubble_path, inherited): return (".",)
    passed_list = []
    for _ in _walk_stream(bubble_path, ".", inherited, [], [],
                          boundary_f=False, folded_f=True,
                          explore_f=False,
                          bubble_gate=lambda path: GATE_NOT_RUN,
                          passed_list=passed_list):
        pass
    return tuple(passed_list)


def test_directory_f(directory, inherited):
    """
    RETURN: True,  'directory' is itself a test directory: its name is
                   the name the configuration ABOVE it gives to test
                   directories -- 'inherited.test_directory', 'TEST'
                   where nobody states one;
            False, else.

    THE SAME QUESTION THE WALK ASKS ON ITS WAY DOWN, asked of the place
    a face stands in -- so a directory is a test directory from inside
    exactly where it is one from above. MEASURED: asked with the fixed
    name 'TEST', a 'test_directory: "checks"' tree ran from the root
    and said '(no directory ran)' from inside 'checks'.
    """
    marker = inherited.test_directory or FALLBACK_TEST_DIRECTORY
    return os.path.basename(os.path.abspath(directory)) == marker


def explore_tree(root, boundary_f=True,
                 bubble_gate=None, wanted_f=None, entry_gate=None):
    """
    RETURN: CTreeExploration -- every test directory below 'root',
            explored under the configuration tree, in walk order.

    A tree-level 'hwut.conf' that cannot be read, or that states a
    LOCAL key, contributes a fault; its inheritable keys still flow
    where they were read.

    THE SNAPSHOT FORM of 'explore_tree_stream': the same walk, run to
    the end, so 'fault_tuple' is whole. A face that wants to show a
    directory as it is found asks the generator instead. 'wanted_f' is
    the generator's -- a test directory the wish never asked about is
    neither explored nor listed.
    """
    fault_list  = []
    note_list   = []
    result_list = list(explore_tree_stream(root,
                                           fault_list, note_list,
                                           boundary_f, bubble_gate,
                                           wanted_f=wanted_f,
                                           entry_gate=entry_gate))
    return CTreeExploration(root         = root,
                            result_tuple = tuple(result_list),
                            fault_tuple  = tuple(fault_list),
                            note_tuple   = tuple(note_list))


def _walk_stream(root, relative, effective, fault_list,
                 note_list=None, boundary_f=True, folded_f=False,
                 above_tuple=(), explore_f=True, bubble_gate=None,
                 passed_list=None, wanted_f=None, entry_gate=None):
    """
    YIELD: [0] str                one test directory, relative to root.
           [1] ExplorationResult  what it offers.

    '_walk' with the accumulator replaced by a yield: fold this
    directory's 'hwut.conf' onto 'effective', then descend into the
    sub-directories in sorted order, exploring those whose name is the
    effective test directory name. 'above_tuple' holds the faults of the
    configuration files above this level; this level's own join them
    for everything below (ND7). 'explore_f' False: this level lies in a
    bubble not run -- its test directories are passed over, its inner
    bubbles still sought and asked of 'bubble_gate'; each test directory
    passed over is appended to 'passed_list', where one is given.
    'wanted_f' ('explore_tree_stream') keeps a test directory the wish
    never asked about out of the walk: not explored, not yielded, and
    not counted among those passed over. 'entry_gate'
    ('explore_tree_stream') turns 'explore_f' off below a directory whose
    platform does not hold what it requires.
    """
    directory = os.path.normpath(os.path.join(root, relative))
    #  'folded_f': the level's own confs are in 'effective' already --
    #  an inner root entered, whose reset read them.
    if not folded_f:
        level_fault_list = fault_list if explore_f else []
        before_n  = len(level_fault_list)
        effective = _folded(directory, relative, effective, level_fault_list)
        above_tuple = tuple(above_tuple) \
                      + tuple(f for f in level_fault_list[before_n:]
                              if conf_fault_f(f))
    marker    = effective.test_directory or FALLBACK_TEST_DIRECTORY
    if note_list is None: note_list = []
    if entry_gate is not None:
        #  EACH DIRECTORY IS DECIDED ON ITS OWN (intend/45 R-4): not the
        #  level above, but what this one requires, says whether it is
        #  explored here -- a far run enters a directory below one it
        #  passes by. '' passes it by in silence.
        text = _entry_refused(entry_gate, directory, effective, ())
        if text: note_list.append(text)
        explore_f = text is None

    for name in sorted(os.listdir(directory)):
        if name.startswith("."):                          continue
        path = os.path.join(directory, name)
        if not os.path.isdir(path):                       continue
        if no_entry_f(path):                              continue
        child_relative = _joined(relative, name)
        child_effective, child_folded_f = effective, False
        child_explore_f = explore_f
        if inner_root_f(path):
            #  A PROJECT OF ITS OWN (intend/45 R-3, 2026-11-15): never
            #  entered from above, by any walk, and said. ONE PROJECT, ONE
            #  ROOT (R-1); what a subtree shares is a non-TEST hwut.conf.
            note_list.append(inner_root_note(child_relative))
            continue
        child_above = above_tuple
        if name == (child_effective.test_directory
                    or FALLBACK_TEST_DIRECTORY) \
           and (child_folded_f or name == marker):
            if entry_gate is not None:
                text = _entry_refused(entry_gate, path, child_effective,
                                      own_requires(path))
                if text: note_list.append(text)
                child_explore_f = text is None
            if not child_explore_f:
                if passed_list is not None: passed_list.append(child_relative)
                continue
            if wanted_f is not None and not wanted_f(child_relative):
                continue
            yield (child_relative,
                   governed(explore(path, inherited=child_effective),
                            child_above))
        else:
            yield from _walk_stream(root, child_relative, child_effective,
                                    fault_list,
                                    note_list, boundary_f,
                                    folded_f=child_folded_f,
                                    above_tuple=child_above,
                                    explore_f=child_explore_f,
                                    bubble_gate=bubble_gate,
                                    passed_list=passed_list,
                                    wanted_f=wanted_f,
                                    entry_gate=entry_gate)


def own_requires(directory):
    """
    RETURN: tuple of str, the tools a TEST directory's own 'hwut.conf'
            requires -- read by the explorer, not by the walk's fold;
            empty where it states none or does not read.
    """
    text = finder.conf_text(directory)
    if text is None: return ()
    spec, _app_db, _fault_list = reader.read_conf(text, finder.CONF_NAME,
                                               directory)
    return tuple(spec.requires_tuple or ()) if spec is not None else ()


def _entry_refused(entry_gate, directory, effective, own):
    """
    RETURN: str, the NOTE that 'directory' is not entered here, '' where
            it is passed by in silence, or None where it is entered --
            'entry_gate' answers for what it requires, inherited and
            'own', nothing included (intend/45 R-4: over there, a
            directory requiring nothing is the near run's).
    """
    required = tuple(dict.fromkeys(tuple(effective.requires_tuple or ())
                                   + tuple(own)))
    return entry_gate(os.path.abspath(directory), required)


def anchored_spec(spec, base):
    """
    RETURN: DirectorySpec, 'spec' with its 'ignore' and 'admit' globs
            anchored at 'base', the directory its configuration speaks
            for (R-103): a name stays a name, a path becomes a path below
            'base' -- so a glob means what it says where it is written,
            however far down it is inherited. 'spec' itself where it is
            None.
    """
    if spec is None: return spec
    return replace(spec,
        ignore=tuple(finder.anchored_glob(g, base) for g in spec.ignore or ()),
        admit=tuple(finder.anchored_glob(g, base) for g in spec.admit or ()))


def inherited_spec(parent, child):
    """
    RETURN: DirectorySpec, the spec that GOVERNS where 'child' stands:
            the inheritable fields of 'parent', each overwritten where
            'child' states its own word; 'app_defaults' merged parameter
            by parameter (R-26); 'ignore' and 'admit' added up (D-25);
            the local fields are the child's alone.
    """
    field_db = {}
    for name in INHERITABLE_FIELD_TUPLE:
        mine, theirs = getattr(parent, name), getattr(child, name)
        if name == "app_defaults" and mine is not None \
           and theirs is not None:
            field_db[name] = mine.merged_with(theirs)
        elif name == "requires_tuple":
            #  TOOLS ADD UP down the hwut.conf files (intend/26 o-57); an
            #  inner root replaces them -- its reset reads it alone (o-54).
            joined = tuple(dict.fromkeys(tuple(mine or ())
                                         + tuple(theirs or ())))
            field_db[name] = joined or None
        elif name == "feature_name_db":
            #  NAMES HOLD DOWNWARD, A DEEPER CONF SETS ONE ANEW (spec/46 4.2).
            joined = dict(mine or {}, **(theirs or {}))
            field_db[name] = joined or None
        elif name in ("ignore", "admit"):
            #  GLOBS ADD UP (D-25): the parent's first, each once.
            field_db[name] = tuple(dict.fromkeys(tuple(mine or ())
                                                 + tuple(theirs or ())))
        else:
            field_db[name] = theirs if theirs else mine
    #  THE PLACES GO WITH THE VALUES: leaf by leaf, the child's where it
    #  spoke, the parent's where it did not -- else a root value, merged
    #  under a child's 'app_defaults', loses the line it stands on.
    for name in ("app_defaults_position_db", "app_defaults_file_db"):
        field_db[name] = dict(getattr(parent, name) or {},
                              **(getattr(child, name) or {}))
    return replace(child, **field_db)


#  THE WAY OUT, SAID WITH THE REFUSAL (services E-25, amended 2026-10-08;
#  intend/59, ruled 2026-12-31): THE ONE LINE TO TYPE, with the directory,
#  on a line of its own under whatever the face says.
ROOT_CONF_HINT_STR = "         => hwut.sanitize.root %s"


def boundary_directory(start):
    """
    RETURN: str, the directory that 'hwut.sanitize.root' is to be given for
            the tree 'start' stands in, as it is typed from where hwut was
            called ('/' everywhere): the nearest REPOSITORY ROOT at or above
            'start' (services E-25: where a project is under version
            control, its root is where a boundary belongs); without one,
            the directory above the OUTERMOST 'TEST' on the way up; without
            that, 'start' itself. Absolute, where that directory stands
            neither at, below nor above the place hwut was called from.

    A test directory is no place for a boundary: 'HWUT_ROOT' beside the
    tests would bound them alone. THE SEARCH ENDS WHERE THE CLIMB ENDS: what
    stands above a transient ground 'TMP/' is another tree's (E-24).
    """
    here = top = os.path.abspath(os.path.normpath(start))
    while True:
        parent = os.path.dirname(here)
        if transient_ground_f(here): break
        if repository_of(here) is not None:
            top = here
            break
        if os.path.basename(here) == FALLBACK_TEST_DIRECTORY: top = parent
        if parent == here: break
        here = parent
    cwd = os.path.abspath(os.getcwd())
    if not (_within_f(top, cwd) or _within_f(cwd, top)):
        #  'start' ITSELF, AS IT WAS GIVEN: the refusal's line names it so
        #  ('/tmp' is 'D:/tmp' once made absolute on Windows; measured).
        whole = os.path.abspath(os.path.normpath(start))
        return shown_path(start if top == whole else top)
    return shown_path(os.path.relpath(top, cwd))


def _within_f(path, directory):
    """RETURN: bool, True where 'path' is 'directory' or stands below it
    (both absolute); False also where they stand on two drives."""
    try:               return os.path.commonpath([path, directory]) == directory
    except ValueError: return False


class RootConfMissing(Exception):
    """No 'HWUT_ROOT/setup.conf' stands above the named directory. Its text is
    the refusal's line and, under it, the line to type ('ROOT_CONF_HINT_STR')
    -- so every face that writes the one writes the other."""

    def __init__(self, text, start="."):
        """RETURN: None. 'text' is the refusal; the line to type for the
        tree of 'start' is appended."""
        super().__init__("%s\n%s" % (text, ROOT_CONF_HINT_STR
                                             % boundary_directory(start)))


class OldRootConf(RootConfMissing):
    """A root in the OLD LAYOUT stands on the climb (services E-235): a
    'HWUT_ROOT/setup.conf' and no 'HWUT_ROOT/setup.conf' beside it. Its text is
    the refusal with the remedy, 'hwut.renovate'; 'directory' is where the
    old file stands, so 'hwut.renovate' can move it."""

    def __init__(self, directory):
        """RETURN: None. 'directory' holds the old 'HWUT_ROOT/setup.conf'."""
        self.directory = directory
        #  SHOWN FROM WHERE HWUT WAS CALLED, as every refusal names a path.
        shown = shown_path(os.path.relpath(os.path.join(directory, OLD_ROOT_CONF_NAME)))
        Exception.__init__(self,
            "'%s' is the old place of '%s' => hwut.renovate"
            % (shown.replace(os.sep, "/"), ROOT_CONF_NAME))


def refuse_old_root(here):
    """RETURN: None. Raises OldRootConf where 'here' holds the old
    'HWUT_ROOT/setup.conf' and no 'HWUT_ROOT/setup.conf' (E-235): read as no root
    at all, a tree of before would climb past its own boundary."""
    if os.path.isfile(os.path.join(here, OLD_ROOT_CONF_NAME)) \
       and not os.path.isfile(os.path.join(here, ROOT_CONF_NAME)):
        raise OldRootConf(here)


TRANSIENT_ROOT_NAME = TRANSIENT_DIRECTORY_NAME


def transient_ground_f(path):
    """
    RETURN: bool, True where 'path' is a test directory's transient
            root 'TEST/TMP' -- named 'TMP' and standing beside a
            'GOOD/' (E-24) -- so that the climb ENDS there: what a run
            makes under 'TMP/' stands outside every tree, and a
            fixture built there must not read the enclosing project's
            root conf as its own.
    """
    return own_ground_f(path, (TRANSIENT_ROOT_NAME,))


def path_from_root_conf(directory):
    """
    RETURN: str, 'directory' as its path from the directory that holds
            the tree's 'HWUT_ROOT/setup.conf', '/' between -- 'router/TEST'
            None, 'directory' IS that directory, or no root conf stands
            above it
    """
    try:
        boundary = root_conf_directory(directory)
    except RootConfMissing:
        return None
    relative = os.path.relpath(os.path.abspath(directory), boundary)
    return None if relative == "." else relative.replace(os.sep, "/")


def root_conf_directory(start):
    """
    RETURN: str, the ABSOLUTE directory holding the 'HWUT_ROOT/setup.conf'
            that bounds the tree 'start' stands in -- the same
            boundary 'ascended_spec' climbs to, found the same way.

    Raises RootConfMissing where no such file stands above 'start'.
    The boundary is a FACT ABOUT THE TREE and everything anchored
    there -- 'HWUT_ROOT/labels.txt' among it (disc-8) -- must anchor at
    the same place the configuration climb ends, or two climbs could
    name two trees.
    """
    here = os.path.abspath(os.path.normpath(start))
    while True:
        if os.path.isfile(os.path.join(here, ROOT_CONF_NAME)):
            return here
        refuse_old_root(here)
        parent = os.path.dirname(here)
        if parent == here or transient_ground_f(here):
            raise RootConfMissing(
                "no '%s' stands in or above '%s' -- the tree has no "
                "boundary%s" % (ROOT_CONF_NAME, shown_path(start),
                                "" if parent == here else
                                " (the climb ends at the transient "
                                "ground 'TMP/', E-24)"), start)
        here = parent


def outermost_root_directory(start):
    """
    RETURN: str, the ABSOLUTE directory of the OUTERMOST 'HWUT_ROOT/setup.conf'
            at or above 'start' -- the climb goes past every inner root,
            up to the file system's root or the transient ground 'TMP/'
            (intend/26 o-51: the platforms are defined there alone).

    Raises RootConfMissing where no 'HWUT_ROOT/setup.conf' stands above 'start'.
    """
    found = root_conf_directory(start)
    here  = found
    while not transient_ground_f(here):
        parent = os.path.dirname(here)
        if parent == here: break
        here = parent
        if os.path.isfile(os.path.join(here, ROOT_CONF_NAME)): found = here
    return found


def _climbed(start, root_shown):
    """
    RETURN: list of (str, str, bool), the configuration files of the climb
            from 'start' up to its boundary, INNERMOST FIRST: the path, how
            it is shown, and whether it is the 'HWUT_ROOT/setup.conf' that
            ends the climb (the last entry, shown as 'root_shown'). A plain
            'hwut.conf' is taken only ABOVE 'start'.

    Raises RootConfMissing where the climb reaches the file system's own
    root, or the transient ground 'TMP/', without meeting a boundary; and
    OldRootConf where a root in the old layout stands on the way.
    """
    here     = os.path.abspath(os.path.normpath(start))
    at_start = True
    climbed  = []
    while True:
        root_path = os.path.join(here, ROOT_CONF_NAME)
        if os.path.isfile(root_path):
            climbed.append((root_path, root_shown, True))
            return climbed
        refuse_old_root(here)
        if not at_start:
            conf_path = os.path.join(here, finder.CONF_NAME)
            if os.path.isfile(conf_path):
                climbed.append((conf_path, conf_path, False))
        at_start = False
        parent = os.path.dirname(here)
        if parent == here or transient_ground_f(here):
            raise RootConfMissing(
                "no '%s' stands above '%s' -- a tree states its own "
                "boundary, and the global configuration that applies "
                "to it, in that file%s"
                % (ROOT_CONF_NAME, start,
                   "" if parent == here else
                   " (the climb ends at the transient ground 'TMP/', "
                   "E-24)"), start)
        here = parent


def ascended_spec(start, root_shown=ROOT_CONF_NAME):
    """
    RETURN: [0] DirectorySpec, every 'hwut.conf' ABOVE 'start' folded
                in OUTERMOST FIRST, so the innermost word wins; the
                'HWUT_ROOT/setup.conf' that ended the climb folded first of
                all.
            [1] list[Fault], what the climbed confs got wrong --
                the root conf named 'root_shown': 'inner/HWUT_ROOT/setup.conf'
                where a walk from outside reset at a bubble (RQ-9), so
                the reader at the start opens the right file.

    Raises RootConfMissing where the climb reaches the file system's
    own root without meeting a 'HWUT_ROOT/setup.conf'. A tree with no root
    conf is an ERROR, not a default (see this module's PURPOSE).

    THE CLIMB LOOKS FOR ITS BOUNDARY IN 'start' ITSELF, and for a
    plain 'hwut.conf' only ABOVE it: 'start''s own conf is read by the
    walk that follows, or by 'explore()' where 'start' is a test
    directory, and reading it twice would fold it onto itself. A
    'HWUT_ROOT/setup.conf' is a different file and no such double arises --
    which matters, because the ordinary way to run is to stand AT the
    project root, where that file lies.

    A LOCAL KEY MET ON THE WAY UP draws a fault, exactly as one met on
    the way down: 'on_entry', 'on_exit', 'collision', 'dependency' and
    the directory's own TARGETS name local matters, and an ancestor
    has no business naming them.
    """
    climbed    = _climbed(start, root_shown)      # innermost first
    fault_list = []

    effective = DirectorySpec(language_setup={}, dependency={})
    for path, shown, root_f in reversed(climbed):  # OUTERMOST FIRST
        try:
            with open(path, "r", encoding="utf-8") as handle:
                text = handle.read()
        except OSError:
            continue
        #  Beside a 'hwut.conf', or at the root 'HWUT_ROOT/setup.conf' marks.
        base = os.path.dirname(path)
        if root_f: base = os.path.dirname(base)
        spec, app_db, conf_fault_list = reader.read_conf(
                                          text, shown, base, setup_f=root_f)
        fault_list.extend(conf_fault_list)
        #  A GLOB MEANS WHAT IT SAYS WHERE IT IS WRITTEN (R-103).
        spec = anchored_spec(spec, base)
        #  'apps' NAMES THE FILES OF ONE DIRECTORY, and a conf met on the
        #  climb is no test directory's own: nothing would ever read the
        #  entries. Refused, not dropped.
        if app_db:
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, shown,
                spec.position if spec is not None else None,
                "'apps' in '%s': it names the files of one directory and "
                "belongs in that directory's own '%s'"
                % (os.path.basename(shown), finder.CONF_NAME)))
        if spec is None: continue
        for name in LOCAL_FIELD_TUPLE:
            if getattr(spec, name):
                fault_list.append(Fault(
                    E_FaultKind.VOCABULARY, shown, spec.position,
                    "'%s' above a test directory: it names local "
                    "matters and belongs in a test directory's own "
                    "'hwut.conf'" % KEY_OF_FIELD.get(name, name)))
        if not root_f:
            for name in ROOT_CONF_ONLY_REASON_DB:
                if getattr(spec, name):
                    fault_list.append(root_only_fault(name, shown,
                                                      spec.position))
        effective = inherited_spec(effective, spec)
    return effective, fault_list


def _folded(directory, relative, effective, fault_list):
    """
    RETURN: DirectorySpec, 'effective' with this tree level's own
            'hwut.conf' folded in -- 'effective' untouched where the
            level carries none.

    A LOCAL key stated here draws a fault: this directory is not a
    test directory, and 'on_entry', 'on_exit', 'collision' and
    'dependency' name local matters.
    """
    text = finder.conf_text(directory)
    if text is None: return effective

    conf_name = _joined(relative, finder.CONF_NAME)
    spec, _app_db, conf_fault_list = reader.read_conf(text, conf_name,
                                                     directory)
    fault_list.extend(conf_fault_list)
    if spec is None: return effective
    spec = anchored_spec(spec, directory)                          # R-103

    for name in LOCAL_FIELD_TUPLE:
        if getattr(spec, name):
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, conf_name, spec.position,
                "'%s' at a tree level: it names local matters and "
                "belongs in a test directory's own 'hwut.conf'"
                % KEY_OF_FIELD.get(name, name)))
    for name in ROOT_CONF_ONLY_REASON_DB:
        if getattr(spec, name):
            fault_list.append(root_only_fault(name, conf_name,
                                              spec.position))
    return inherited_spec(effective, spec)


def _joined(relative, name):
    """
    RETURN: str, the '/'-joined relative path; 'name' alone where
            'relative' is '.'.
    """
    if relative == ".": return name
    return "%s/%s" % (relative, name)
