"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: The PLAIN TREE -- typed, slotted, frozen records. The vocabulary is
         stated here, once; the validator checks against it and everything
         downstream reads fields, never string keys.

A field the author did not state is 'None'. Absence is data: the record says
what was CHOSEN; the default table (relation.py) says what happens when
nothing was.

'KEY_TO_FIELD' ties each HOCON key to its record field; keys carry hyphens
where fields carry underscores.
______________________________________________________________________________
"""
import os
from dataclasses import dataclass, replace
from enum        import Enum, auto

from .fault      import Position


class E_Origin(Enum):
    HEADER    = auto()   # the specification stands in the file's header
    CONF      = auto()   # the specification stands under 'apps'


#  HOCON key -> TestParameters field.
KEY_TO_FIELD = {
    "build":       "build",
    "deploy":      "deploy",
    "requires":    "requires",
    "caps":        "caps",
    "pype":        "pype",
    "tolerance":   "tolerance",
    "diff_display_parameters": "diff_display_parameters",
    "same":        "same",
    "interactive": "interactive",
    "execute":     "execute",
    "output":      "output",
    "requirements": "features",          # intend/64 T-1: the field stays
    "exit":        "exit",
}

#  Stated at the ROOT only. None is a statement a single choice can
#  make: 'same' is about the SET of choices, 'interactive' about the
#  file's front end, 'build' and 'deploy' prepare the application (R-112).
ROOT_ONLY_KEY_SET = ("build", "deploy", "same", "interactive")


def _merged(mine, theirs):
    """
    RETURN: the value that stands after 'theirs' overwrites 'mine':
            'mine' where 'theirs' states nothing, 'theirs' where it does,
            and -- for a SCOPE -- the two merged field by field.

    A scope is transparent to the root default at every level: stating one
    field of a scope in a choice leaves its siblings at the root's value.
    """
    if theirs is None:                       return mine
    if mine is None:                         return theirs
    if type(mine) is not type(theirs):       return theirs
    if not hasattr(mine, "merged_with"):     return theirs
    return mine.merged_with(theirs)


class _Scope:
    """Mixin: per-field merging for the frozen scope records."""

    def merged_with(self, other):
        """
        RETURN: a record of this type, every field 'other' states taking
                other's value, scopes merged one level further down.
        """
        return replace(self, **{
            name: _merged(getattr(self, name), getattr(other, name))
            for name in self.__dataclass_fields__
        })


class _NoLimit:
    """A CAP WRITTEN 'none' (plan/50 PF-5b, ruled 2026-12-09): NO LIMIT.
    A value like any other -- it overrides and is inherited; the run
    reads it as procsitter's None; the printer writes it 'none'."""
    __slots__ = ()
    def __repr__(self): return "none"


NO_LIMIT = _NoLimit()


@dataclass(frozen=True, slots=True)
class Caps(_Scope):
    """What a process may spend and may reach: procsitter's parameters.
    Procsitter owns every default here; this record holds only what the
    author stated.

    A cap procsitter cannot enforce refuses the test (R-48), unless the
    run tolerates it: '--ignore=<cap>'."""
    timeout_sec:          float | None = None
    cpu_sec:              int   | None = None   # RLIMIT_CPU: whole seconds
    memory_mb:            int   | None = None
    file_size_mb:         int   | None = None
    child_process_max_n:  int   | None = None
    disk_mb:              int   | None = None   # what the case holds on disk
    file_handle_max_n:    int   | None = None
    network:              bool  | None = None
    write_directory_list: tuple | None = None
    #  THE CAPS PER PLATFORM (plan/50 PF-5, ruled 2026-12-09): platform
    #  name -> Caps, a region of FREE NAMES only ('caps { platform {
    #  board { timeout_sec = 900 } } }'). Merged name by name, field by
    #  field, as every scope; read through 'for_platform'.
    platform_db:          dict  | None = None
    #  WHERE EACH PLATFORM'S BLOCK STANDS: name -> (file, Position), for
    #  the refusals that name a line (plan/50 PF-5c). Merged as the
    #  blocks are; dropped by 'for_platform'.
    platform_position_db: dict  | None = None

    def merged_with(self, other):
        """
        RETURN: Caps, every field 'other' states taking other's value;
                'platform_db' merged NAME BY NAME, each platform's caps
                field by field -- 'caps.platform.board.timeout_sec' is a
                key of its own.
        """
        bare = dict(platform_db=None, platform_position_db=None)
        merged = _Scope.merged_with(replace(self, **bare),
                                    replace(other, **bare))
        mine, theirs = self.platform_db or {}, other.platform_db or {}
        if not mine and not theirs: return merged
        platform_db = dict(mine)
        for name, caps in theirs.items():
            platform_db[name] = _merged(platform_db.get(name), caps)
        position_db = dict(self.platform_position_db or {})
        position_db.update(other.platform_position_db or {})
        return replace(merged, platform_db=platform_db,
                       platform_position_db=position_db or None)

    def for_platform(self, name):
        """
        RETURN: Caps, what a case on platform 'name' runs under: the
                platform's block over the general part, field by field
                -- a field the block does not state is the general's
                ("si le wall n'est pas spécifié dans une plateforme, ça
                prend celui du cadre général"); no 'platform_db' left.
        """
        bare    = dict(platform_db=None, platform_position_db=None)
        general = replace(self, **bare)
        block   = (self.platform_db or {}).get(name)
        if block is None: return general
        return _Scope.merged_with(general, replace(block, **bare))

    def general_key_tuple(self):
        """
        RETURN: tuple[str], the caps this record states for EVERY
                platform -- its general part; () where it states none.
        """
        return tuple(name for name in self.__dataclass_fields__
                     if name not in ("platform_db", "platform_position_db")
                     and getattr(self, name) is not None)


def stem_expanded(text, source_file):
    """
    RETURN: str, 'text' with every '%' replaced by the STEM of
            'source_file' -- 'test-parse.c' gives 'test-parse' -- and
            '%%' by one literal '%' (R-74).

    hwut'S ONE VARIABLE, put in when the tree is evaluated, never by
    HWUCON; it holds in 'build.framework', 'build.target', 'execute' and
    'coverage_target' (intend/66).
    """
    stem = os.path.splitext(os.path.basename(source_file))[0]
    return text.replace("%%", "\0").replace("%", stem).replace("\0", "%")


#  THE FRAMEWORKS A RUN CAN DRIVE -- the one list; the run's adapter maps
#  each to its build system, and a header naming another is a fault at
#  the header (the book's D-23), never an assertion at the run.
BUILD_FRAMEWORK_TUPLE = ("make",)


@dataclass(frozen=True, slots=True)
class Build(_Scope):
    """How the test application comes into being. 'framework' and
    'target' are both stated (intend/66); a scope that states one of them
    completes, or varies, what another states.

    'caps' here caps the BUILD process; the caps at choice level cap the
    RUN. One noun, one meaning, two places.

    'target' is what the build makes and the test runs (unless 'execute'
    states the call); 'executable' was its name before 2026-11-07 (o-48).
    '%' in 'framework' and 'target' is the SOURCE FILE'S STEM (R-74).
    The coverage target is NOT here: it is the language's word,
    'language-setup.<lang>.coverage_target' (R-73)."""
    framework:  str  | None = None
    target:     str  | None = None
    caps:       Caps | None = None


@dataclass(frozen=True, slots=True)
class Deploy(_Scope):
    """How the built image comes where the test reaches it (intend/26
    o-40, o-41). 'deploy: "$( <command> )"' is this record with 'flash' alone;
    the scope form states the rest. The vocabulary is closed and grows:
    'flash' is its first key.

    'flash' is a COMMAND, run directly (never through make) where the
    build ran. 'caps' caps the deploy process."""
    flash:      str  | None = None
    caps:       Caps | None = None


@dataclass(frozen=True, slots=True)
class Tolerance(_Scope):
    """HOW FAR THE SUBJECT MAY DIFFER AND STILL PASS, per lexical kind
    (R-77). Compare owns every default; this record holds only what the
    author stated.

    'numeric_ratio' the relative ratio two numbers may differ by, in
                    [0..1]; 0 is exact
    'whitespace'    runs of blanks are one blank
    'regions'       region framing is READ ('##! <handler>' ... '####');
                    false: those lines are ordinary content (C-4) --
                    what a text that TALKS ABOUT framing needs
    'eq_pattern'    lines matching any of these are equivalent whatever
                    they hold -- a clock, a path, a run id
    'nothing'       lines matching any of these are VISIBLE NOTHING:
                    present, and weighing nothing in the comparison
    'analogy'       the marker PAIR bracketing an analogy, '("((", "))")';
                    the empty tuple is the stated OFF
    'constraints'   the expressions every binding must satisfy; the
                    empty tuple is the stated OFF
    'constraint_module' the Python file whose public names the
                    constraints may use beside the fixed ones, as
                    written -- read from the test directory
                    ('compare/engine/constraint_namespace.py')
    'comment'       the marker PAIR of an ignored line, '("##", "##")';
                    the empty tuple is the stated OFF
    'stderr_ignored' true: this test writes to stderr ON PURPOSE, and a
                    word there is no error (services E-110, E-136).
                    Unstated or false: a word on stderr fails the run
                    and refuses the acceptance. The one leaf that is
                    the RUNNER'S, not compare's.

    EVERY LEAF SPELLS ITSELF WITH UNDERSCORES (E-42): one scope, one
    convention, and both walks that read it -- the validator and
    'hwut.config.show's printer -- stay generic over the record.
    """
    numeric_ratio: float | None = None
    whitespace:    bool  | None = None
    regions:       bool  | None = None
    eq_pattern:    tuple | None = None
    nothing:       tuple | None = None
    analogy:       tuple | None = None
    constraints:   tuple | None = None
    constraint_module: str | None = None
    comment:       tuple | None = None
    stderr_ignored: bool | None = None


@dataclass(frozen=True, slots=True)
class DiffDisplayParameters(_Scope):
    """How the line level aligns what differs (compare C-16): compare's
    'Configuration.diff_display_parameters', stated. Compare owns every default; this
    record holds only what the author stated.

    'search_budget' expansions a section's search may spend before phase
                    two takes it; 'margin' how far a pair's runner-up
                    must stand above it; 'lowest_n' the cheapest pairs
                    anchored where none is clearly closest; 'context_k'
                    lines either side averaged into a pair's cost.
    """
    search_budget: int   | None = None
    margin:        float | None = None
    lowest_n:      int   | None = None
    context_k:     int   | None = None


@dataclass(frozen=True, slots=True)
class TestParameters(_Scope):
    """One choice's test parameters, as stated. 'None' throughout means:
    nothing stated -- the default table answers at the point of use.

    'analogy' and 'constraints' distinguish absence from OFF: 'None' is
    absence and takes the owner's default; the empty tuple is off, stated.

    'same' and 'interactive' stand at the root only and reach every choice
    through the resolution; a choice never states them itself.
    """
    build:       Build | None = None
    deploy:      Deploy | None = None
    requires:    tuple | None = None   # tools the case needs (o-59)
    caps:        Caps  | None = None
    pype:        str   | None = None
    tolerance:   Tolerance | None = None
    diff_display_parameters: DiffDisplayParameters | None = None
    same:        bool  | None = None
    interactive: bool  | None = None
    execute:     str   | None = None
    #  WHAT THE TEST PRODUCES (todo-1). None: '<stdout>' alone.
    #  A stated tuple names the subjects in order; '<stdout>' is the
    #  ONE special name marking the channel, every other entry a FILE
    #  read AFTER the run has ended. '<stderr>' is refused at
    #  validation: STDERR IS NEVER SUBJECT TO TESTING (E-5).
    output:      tuple | None = None
    #  THE FEATURES THIS TEST RUN PROVES, by their requirement ids (spec 43).
    #  None: it links to no requirement. Stated in a choice, the tuple
    #  REPLACES the root's.
    features:    tuple | None = None
    #  THE EXIT STATUS THE TEST MEANS (F-11, ruled 2026-12-13): None, 0;
    #  an int, that status; 'any', whatever it is. Another status fails
    #  the case 'exit-status'.
    exit:        object = None

    def overwritten_by(self, other):
        """
        RETURN: TestParameters, self with every field 'other' states
                taking other's value -- the root-default resolution.
                Scopes merge field by field, at every depth (R-26).
        """
        return self.merged_with(other)


@dataclass(frozen=True, slots=True)
class TestAppSpec:
    """One test application as ONE CARRIER states it: unresolved -- the
    root parameters stand beside the per-choice ones.

    'position_db' and 'choice_position_db' hold the place of every key
    the author wrote, so a value's PROVENANCE can name a line."""
    source_file:        str
    title:              str | None
    language:           str | None
    root_parameters:    TestParameters
    choice_db:          dict              # name | None -> TestParameters
    origin:             E_Origin
    position:           Position
    position_db:        dict = None       # key -> Position (root)
    choice_position_db: dict = None       # choice -> {key: Position}
    doc:                str | None = None # what the test is about (R-90)
    #  R-110: an 'apps' entry's word that the file is started AS IT
    #  STANDS -- no interpreter. A header cannot say it.
    executable_f:       bool = False


@dataclass(frozen=True, slots=True)
class LanguageSetup:
    """EVERYTHING HWUT DOES WITH ONE LANGUAGE, as 'HWUT_ROOT/setup.conf' states
    it (R-73). The entry's NAME is the language, and a file's 'language'
    word selects it by that name.

    'extensions'       the file extensions that select this entry where
                       a header states no 'language'; each with its dot
    'interpreter'      the call for an INTERPRETED test, argv prefix;
                       the language's own name where unstated (R-10)
    'coverage'         the ONE coverage tool, one hwut drives; None
                       where the language names none (coverage D-46)
    'coverage_format'  the conf's 'format': what that tool is asked to
                       write, one it offers (coverage D-49); None for
                       the tool's default
    'coverage_target'  the COVERAGE-CAPABLE build target, '%' the source
                       file's stem (R-74); under 'hwut.cov.run' it is built
                       and run in place of 'build.target'. Unstated
                       for a COMPILED test: noted 'NO_COVERAGE_TARGET'
                       on the book entry, the run continues with the
                       target (coverage D-19)"""
    extensions:      tuple      = ()
    interpreter:     str | None = None
    coverage:        str | None = None
    coverage_format: str | None = None
    coverage_target: str | None = None


@dataclass(frozen=True, slots=True)
class Target:
    """One test application, or one of its choices: the CALL itself.
    'choice' is 'None' where the target names the file alone, and then
    the target means EVERY choice of that file."""
    file:   str
    choice: str | None = None

    def __str__(self):
        """RETURN: str, the target as an author writes it."""
        if self.choice is None: return self.file
        return "%s %s" % (self.file, self.choice)


@dataclass(frozen=True, slots=True)
class Variant:
    """ONE ALTERNATIVE of a variant group: a scope of test parameters
    stated ASIDE, merged over the base when the alternative is named.

    'group' is the dimension it belongs to. The alternatives of one
    group configure THE SAME parameters -- that is what makes them
    alternatives -- and stating the same fields inside one group is
    required, not a conflict (RATIONALE E-9).
    """
    name:       str
    group:      str
    parameters: object                   # TestParameters
    position:   object     = None


@dataclass(frozen=True, slots=True)
class DirectorySpec:
    """The directory's own keys of 'hwut.conf'.

    'collision' names the applications that cannot run AT THE SAME TIME;
    'dependency' names, per target, what must have RUN FIRST -- an
    ordering relation, and no verdict enters it.

    'app_defaults' carries test parameters every application of the
    directory receives. It does not overwrite: what an application states
    itself stands.

    'target_db' binds the USER-DEFINED TARGETS of 'hwut.execute' (E-7):
    an open-ended namespace of the directory's own, local, never
    inherited. 'on_entry'/'on_exit' are standard targets with their own
    keys and are refused inside it by name.

    'variant_db' holds the VARIANT GROUPS of 'variant_group { }': the
    alternative's name -> Variant. ONE NAMESPACE for every alternative
    of every group, so '--variant=gcov' needs no qualification and two
    groups may not share an alternative name. Two alternatives of ONE
    group named together are refused: they configure one subspace.

    'platform_tuple' holds the PLATFORMS DEFINED, 'platform: [ ... ]'
    as read: one (name, spec) pair per entry, 'spec' the entry's keys,
    its 'tools' a tuple (intend/26 o-50 .. o-53). Only the OUTERMOST
    'HWUT_ROOT/setup.conf' may state it ('plan/bubble.py' refuses it in an
    inner one).

    'requires_tuple' names the TOOLS the subtree needs (o-51, o-57): a
    'hwut.conf' adds to what it inherits; an inner 'HWUT_ROOT/setup.conf'
    replaces it, nothing being inherited into a root (o-54). None where
    nothing above says one.

    'skip_db' holds what a directory does NOT RUN ON THIS SYSTEM
    (intend/59 N-26): file name (a glob) -> None, the whole file, or a
    tuple of its choices. Read from '@OS.<SYSTEM> { skip { } }' alone; the
    directory's own, never inherited. None where nothing is skipped.

    'feature_name_db' holds the FEATURE NAMES of 'requirements { names {
    p: "demo.rust" } }' (spec/46 4.2): '$p' at a link's beginning stands
    for the id. Names hold downward; a deeper 'hwut.conf' sets one anew.
    None where nothing above names one.

    'feature_source' is 'requirements { source: "requirement_db.csv" }' of a
    'HWUT_ROOT/setup.conf' (spec/47 1.1): the file of requirement ids the
    links are checked against, relative to 'HWUT_ROOT/'. The root's
    alone; None where it states none (the default name holds)."""
    title:           str | None = None   # the directory's own (X-INFO-DAT)
    #  THE HANDLERS: a chain each, its '$( )' calls as written (intend/65)
    on_entry:        tuple | None = None
    on_exit:         tuple | None = None
    on_before_test:  tuple | None = None   # before each test run (B-17)
    on_after_test:   tuple | None = None   # after each test run
    script_caps:     object     = None   # Caps over every script (B-17)
    test_directory:  str | None = None
    ignore:          tuple      = ()
    admit:           tuple      = ()     # globs taken out of 'ignore'
    collision:       tuple      = ()     # of Target
    dependency:      dict       = None   # Target -> tuple of Target
    target_db:       dict       = None   # target name -> script (E-7)
    app_defaults:     object     = None   # TestParameters, or None
    app_defaults_position_db: dict = None # key -> Position
    app_defaults_file_db:     dict = None # key -> the conf that stated it
    variant_db:      dict       = None   # alternative name -> Variant
    language_setup:  dict       = None
    free_disk_min_mb: int       = None   # every disk's free-space floor
    platform_tuple:  tuple      = None   # of (name, spec): intend/26 o-53
    requires_tuple:  tuple      = None   # tool names: intend/26 o-57
    feature_name_db: dict       = None   # '$<name>' -> id: spec/46 4.2
    feature_source:  str | None = None   # 'requirements.source': spec/47 1.1
    get_data:        object     = None   # CGetData: intend/53 V-4, V-19
    sign:            dict       = None   # 'record', 'verify': intend/53 V-23
    env:             dict       = None   # 'path', variables: intend/59 N-5
    skip_db:         dict       = None   # name -> None | choices: N-26
    position:        Position   = None


@dataclass(frozen=True, slots=True)
class CGetData:
    """'get_data { }' of the root's 'HWUT_ROOT/setup.conf' (intend/53 V-4):
    how the project's configuration management is ASKED -- hwut knows no
    CM system. 'revision' and 'local_changes_detect' are each either a
    fixed value or '$( <command line> )', started without a shell where
    the 'HWUT_ROOT/' directory stands; 'local_changes_hint' is prose, the CM's
    own words, never run."""
    revision:             str
    local_changes_detect: str
    local_changes_hint:   str


@dataclass(frozen=True, slots=True)
class CTestApp:
    """One test application, RESOLVED: every choice's parameters carry the
    application's own defaults and the directory's folded in. What exists,
    per file.

    'origin_db' maps choice -> {parameter name -> provenance}: where each
    value came from, where that is not the choice's own word. The names
    are the relation table's, so a scope leaf reads 'caps.timeout_sec'."""
    source_file: str
    title:       str | None
    language:    str | None
    choice_db:   dict                     # name | None -> TestParameters
    origin:      E_Origin
    position:    Position
    origin_db:   dict = None              # choice -> {name: str}
    doc:         str | None = None        # what the test is about (R-90)
    #  THE APPLICATION'S OWN WORD, RESOLVED (O-21): the directory's
    #  'app_defaults' folded, then the header's root -- what every
    #  choice inherits BEFORE its own statement. The caps a multi
    #  session or a build run under are these, never one choice's.
    root:        object = None            # TestParameters
    #  R-73: True where 'language' was DERIVED from the file's extension
    #  through 'language-setup', not stated by the header. Never silent.
    language_derived_f: bool = False
    #  R-110: started as it stands, no interpreter; an 'apps' entry's
    #  word only.
    executable_f: bool = False
    #  THE PLATFORMS ITS OWN CARRIER NAMES IN 'caps.platform' (plan/50
    #  PF-5c): name -> (file, Position), from every 'caps' of the header
    #  (or of its 'apps' entry) -- the root's, each choice's, 'build's,
    #  'deploy's. Each must be the platform it runs on.
    carrier_caps_platform_db: dict = None


def caps_platform_position_db(parameters_iterable):
    """
    RETURN: dict, platform name -> (file, Position), every name the
            'caps.platform' regions of 'parameters_iterable' state --
            in 'caps', 'build.caps' and 'deploy.caps'; {} where none.
    """
    result = {}
    for parameters in parameters_iterable:
        if parameters is None: continue
        for caps in (parameters.caps,
                     getattr(parameters.build, "caps", None),
                     getattr(parameters.deploy, "caps", None)):
            if caps is not None and caps.platform_position_db:
                for name, place in caps.platform_position_db.items():
                    result.setdefault(name, place)
    return result


@dataclass(frozen=True, slots=True)
class CTestAppSet:
    """What EXISTS in one TEST directory. No selection, no order.

    'misdep_set' holds the cases whose dependencies CANNOT BE MET: those
    in a dependency cycle, those depending on such a case, and those
    naming a target the directory does not offer. Satisfiability is a
    property of the graph alone and is settled here, before anything
    runs."""
    directory:      str
    app_db:         dict                  # source_file -> CTestApp
    directory_spec: DirectorySpec
    misdep_set:     frozenset = frozenset()   # of (source_file, choice)
    #  THE SILENT ONES (X-SILENT): candidates that carry no 'hwut { }'
    #  and stand under no 'apps' -- no fault, no application, and not
    #  ignored either, so the run says so ONCE at its end.
    silent_tuple:   tuple     = ()            # of source_file, sorted

    def __iter__(self):
        """YIELD: [0] CTestApp  one application, files in sorted order."""
        for name in sorted(self.app_db):
            yield self.app_db[name]


@dataclass(frozen=True, slots=True)
class CTestCase:
    """One (file, choice) pair -- what RUNS. 'choice' is 'None' for the
    choice-less test application; absence is data.

    'misdep_f' says the dependencies cannot be met: the case is selected,
    is reported, and does not run."""
    source_file: str
    choice:      str | None
    parameters:  TestParameters
    origin:      E_Origin
    position:    Position
    misdep_f:    bool = False

    def target(self):
        """RETURN: Target, this case named as an author writes it."""
        return Target(self.source_file, self.choice)

    def token(self):
        """RETURN: str, '[MISDEP]' where the dependencies cannot be met,
        '' else."""
        return "[MISDEP]" if self.misdep_f else ""


@dataclass(frozen=True, slots=True)
class CTestCaseSequence:
    """A flat, ordered sequence of test cases. Run, diff, merge and accept
    each act on one element and read nothing else."""
    case_list: tuple

    def __iter__(self):
        """YIELD: [0] CTestCase  one case, in sequence order."""
        yield from self.case_list

    def __len__(self):
        """RETURN: int, the number of cases."""
        return len(self.case_list)
