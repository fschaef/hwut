"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE CONFIGURATION ADAPTER (O-7) -- exploration's resolved
         CTestApp becomes operations' TestConfiguration, the shape the
         per-test ceremony consumes.

One direction, no memory: exploration owns WHAT WAS STATED; operations
owns WHAT A RUN NEEDS; this file owns the mapping and nothing else.
What the mapping does not cover yet (compare tolerances) is refused
here rather than guessed: an unmapped statement must not silently
vanish into a default.

THE LANGUAGE TABLE IS THE ROOT CONF'S (exploration R-73). 'language_setup'
is the resolved 'language-setup' dict of the tree; this module carries
NO table of its own. The interpreter is the entry's word, else the
language's own name (R-10).
______________________________________________________________________________
"""
import shlex
from dataclasses import replace

from ...bookkeeper.api  import StoreConfig
from ..exploration.selection import naming_of           # noqa: F401
from ..exploration.configuration_tree import BUILD_FRAMEWORK_TUPLE, NO_LIMIT
from ...operations.build_action  import BuildConfig, E_BuildSystem
from ...operations.configuration import (E_SourceKind,
                                         TestChoiceConfiguration,
                                         TestConfiguration)
from ...procsitter.api    import ProcsitterConfig
from ...operations.run.core import support_env
from ....auxiliary.command import filled_word_list, word_list
from ....auxiliary.hwucon_facade import (CValues, argument_tuple, started_line,
                                         tool_path_of)

from ...bookkeeper.api    import CAPS_FIELD_DB as _CAPS_FIELD_DB

#  ONE PER FRAMEWORK THE HEADER ADMITS ('BUILD_FRAMEWORK_TUPLE').
_BUILD_SYSTEM_DB = {framework: E_BuildSystem(framework)
                    for framework in BUILD_FRAMEWORK_TUPLE}



def interpreter_of(language, language_setup, values=CValues()):
    """
    RETURN: list[str], the argv prefix that runs a test of 'language':
            the 'language-setup' entry's 'interpreter' -- the line
            inside its '$( )' (intend/65), in the words of C-1; the
            language's own name where the entry states none, or where
            no entry stands (R-10 NOTE). A tool that names its arguments
            gives its words as they stand: '_started_by_tool' puts the
            arguments in.
    """
    setup = (language_setup or {}).get(language)
    if setup is None or not setup.interpreter: return [language]
    named = _naming_word_tuple(setup.interpreter, values)
    return list(named) if named is not None \
           else filled_word_list(setup.interpreter, values)


def _naming_word_tuple(line, values):
    """RETURN: tuple of str, the words of the tool that the command line
    'line' calls, where that tool names its arguments; None, else."""
    path = tool_path_of(line)
    word_tuple = None if path is None else values.word_tuple("toolbox." + path)
    return word_tuple if word_tuple and argument_tuple(" ".join(word_tuple)) \
           else None


def _started_by_tool(app, language_setup, values):
    """
    RETURN: tuple of str, the call of the case of 'app' whose variables are
                          'values', where the interpreter of its language is a
                          tool that names its arguments: the file and the
                          choice at their places (spec/85 3.1d);
            None, where there is no such tool: file and choice go behind the
                  interpreter ('operations/run/core.application_argv').
    """
    setup = (language_setup or {}).get(app.language)
    line  = None if setup is None else setup.interpreter
    if not line or _naming_word_tuple(line, values) is None: return None
    return tuple(filled_word_list(
                     started_line(line, app.source_file,
                                  values.choice is not None), values))


def test_configuration_of(app, directory, timing_f=False, language_setup=None,
                          free_disk_min_mb=None,
                          tool_word_db_of=None):
    """
    RETURN: TestConfiguration for 'app' as it stands in 'directory' --
            source kind and interpreter from the language, the build
            struct from the root choice's 'build', caps folded onto
            procsitter's defaults, a stated 'execute' as THE CALL
            itself (R-68) -- the root's for the application, a choice's
            own for that choice -- and one TestChoiceConfiguration per choice
            with its pype as the stdout canonicaliser and its stated
            tolerances as compare's Configuration.

    'language_setup' is the tree's resolved 'language-setup' dict
    (R-73); None reads as empty, and every language is then called by
    its own name.

    'free_disk_min_mb' is the root's floor of free space on every disk
    (D-24); None leaves procsitter's own.

    'tool_word_db_of(choice)' answers the words of the calls of the tools of a
    case, as 'tools_conf.call_word_db' does (choice None: the application's);
    told a directory, for calls made there. None: they are not known, a tool
    call stays as it is written -- for whoever shows a call and starts none.

    'timing_f' asks for the RUN'S CADENCE ('--timing'): the per-line
    delta times are kept beside the candidate. It is the ONLY thing
    that raises a StoreConfig here -- WHERE and HOW MUCH is kept is the
    store's word, and until something asks for more than the candidate
    there is nothing for it to say.
    """
    root = _root_of(app)

    def values_of(choice):
        """RETURN: CValues of the case 'choice'."""
        return CValues.of_source(app.source_file, choice=choice,
                                 call_db=None if tool_word_db_of is None
                                         else tool_word_db_of(choice))

    build = _build_of(root, app.source_file)
    #  THE APPLICATION'S CAPS COME FROM ITS RESOLVED ROOT (O-20, O-21):
    #  'app.root' -- the directory's default folded with the header's
    #  root, what every choice inherits before its own word. Never
    #  from '_root_of', which answers the FIRST CHOICE BY NAME and
    #  would make one choice's cap the baseline its siblings inherit;
    #  and not from 'choice_db.get(None)' either, which exists only
    #  where the header names no choice at all.
    base  = ProcsitterConfig() if free_disk_min_mb is None \
            else ProcsitterConfig(min_free_disk_mb=free_disk_min_mb)
    caps  = _caps_of(app.root, base) if app.root is not None \
            else base
    interpreter = None
    if build is not None:
        source_kind = E_SourceKind.COMPILED
    elif app.language is None:
        source_kind = E_SourceKind.EXECUTABLE
    else:
        source_kind = E_SourceKind.INTERPRETED
        interpreter = interpreter_of(app.language, language_setup,
                                     values_of(None))

    #  EVERY CHOICE CARRIES ITS OWN CAPS, COMPLETE (O-20): the record
    #  resolves no default, so the fold happens HERE, once, and the
    #  consumers read what they are handed.
    #  AND ITS OWN CALL (intend/66): MEASURED before, 'execute' came
    #  from '_root_of', and every choice ran the first one's call.
    choice_db = {choice: replace(_choice_of(parameters,
                                            _caps_of(parameters, caps),
                                            directory),
                                 execute=_choice_execute_of(parameters,
                                                            values_of(choice),
                                                            choice)
                                         or interpreter
                                         and _started_by_tool(
                                                 app, language_setup,
                                                 values_of(choice)) or None,
                                 interpreter=None if interpreter is None
                                     else interpreter_of(app.language,
                                                         language_setup,
                                                         values_of(choice)))
                 for choice, parameters in app.choice_db.items()}

    return _with_build_call(TestConfiguration(
        source_file    = app.source_file,
        source_kind    = source_kind,
        test_directory = directory,
        caps           = caps,
        choice_db      = choice_db,
        interpreter    = interpreter,
        build          = build,
        #  'build { caps { ... } }' CAPS THE BUILD (configuration_tree.Build:
        #  "the caps at choice level cap the RUN"), folded onto the
        #  application's.
        build_caps     = (_caps_of(root.build, caps)
                          if build is not None and root.build is not None
                             and root.build.caps is not None else None),
        #  'deploy: "$( <command> )"' IS 'deploy { flash: "$( ... )" }'
        #  (intend/26 o-41): the line inside its '$( )' in the words of
        #  C-1 (intend/65), run directly; its caps folded onto the
        #  application's.
        deploy         = (tuple(word_list(root.deploy.flash))
                          if root.deploy is not None
                             and root.deploy.flash else None),
        deploy_caps    = (_caps_of(root.deploy, caps)
                          if root.deploy is not None
                             and root.deploy.caps is not None else None),
        interactive    = any(p.interactive for p in
                             app.choice_db.values()),
        execute        = (None if app.root is None
                          else _execute_of(app.root, values_of(None))),
        store          = (StoreConfig(directory=directory,
                                      record_timing=True)
                          if timing_f else None)), tool_word_db_of)


def _execute_of(parameters, values):
    """
    RETURN: tuple[str], the words of the call 'execute' states in
                        'parameters', its variables put in ('values').
            None, where they state none.
    """
    if parameters.execute is None: return None
    return tuple(filled_word_list(parameters.execute.raw, values))


def _choice_execute_of(parameters, values, choice):
    """
    RETURN: tuple[str], the words of the call that starts the ONE choice
                        'choice' by the 'execute' that 'parameters' state;
            None, where they state none.

    THE CALL OF A SESSION NAMES NO CHOICE ('interactive' beside an 'execute'
    through a tool, spec/63 section 6: "the same for every choice"): a run
    appends '--interactive' and hands the choices over the session's port.
    Started for ONE choice -- 'hwut.play', a case run outside a session --
    it is handed the choice as the runner is: appended. MEASURED before
    (main 5fe2b6ce; 'haskell/TEST/test-space-iterator.hs product'): the
    program started without it, 'a choice is required', nothing recorded.
    Any other stated call is whole (intend/66): nothing is appended.
    """
    word_tuple = _execute_of(parameters, values)
    if word_tuple is None or choice is None or not parameters.interactive:
        return word_tuple
    return word_tuple + (str(choice),)


def _with_build_call(configuration, tool_word_db_of):
    """
    RETURN: TestConfiguration, 'configuration' whose build is started by the
            call of the tool of its framework's name, made where the build
            runs (spec/63 section 6) -- not always in the test directory
            ('TestConfiguration.build_directory');
            'configuration' itself, where it builds nothing or no such call
            is known.
    """
    build = configuration.build
    if build is None or tool_word_db_of is None: return configuration
    call_db = tool_word_db_of(None, configuration.build_directory)
    words = (call_db or {}).get(build.build_system.value)
    if words is None: return configuration
    return replace(configuration, build=replace(build,
                                                call_word_tuple=words))


def _build_of(parameters, source_file):
    """
    RETURN: BuildConfig from the stated 'build' key, 'None' where none
            stands. The framework word must be known; 'target' is the
            one target. '%' in either is the source file's stem (R-74).
            That a target stands beside a framework, exploration sees to
            ('explorer._target_refused').
    """
    stated = parameters.build
    if stated is None or stated.framework is None: return None
    values    = CValues.of_source(source_file)
    framework = stated.framework.filled(values)
    #  A NAME THE HEADER DID NOT ADMIT reaches here only through '%'
    #  (the validator judges every literal one): said by name.
    if framework not in _BUILD_SYSTEM_DB:
        raise ValueError("unknown build framework '%s' (from '%s'); "
                         "known: %s" % (framework, stated.framework.raw,
                                        ", ".join(BUILD_FRAMEWORK_TUPLE)))
    target = stated.target.filled(values)
    return BuildConfig(_BUILD_SYSTEM_DB[framework], [target])


def _caps_of(parameters, inherited=None):
    """
    RETURN: ProcsitterConfig, the stated caps folded onto 'inherited', or
            onto procsitter's own defaults where none is given.

    CAPS TRAVEL BY INHERITANCE (O-20): the application's word stands
    over procsitter's, and a choice's word stands over both. A cap the
    choice does not state is the application's, exactly as every other
    parameter of a choice behaves.
    """
    base = inherited if inherited is not None else ProcsitterConfig()
    field_db = _field_db_of(parameters.caps)
    return replace(base, **field_db) if field_db else base


def _field_db_of(caps):
    """RETURN: dict, procsitter's name of a cap -> its value, those that the
    Caps 'caps' state; empty where it is None. 'none' IS NO LIMIT (plan/50
    PF-5b): procsitter's None."""
    if caps is None: return {}
    return {target: None if getattr(caps, source) is NO_LIMIT
                         else getattr(caps, source)
            for source, target in _CAPS_FIELD_DB.items()
            if getattr(caps, source) is not None}


#  WHAT A DIRECTORY'S SCRIPT RUNS UNDER WHERE 'script_caps' STATES
#  NOTHING: the frame's minute of wall clock, procsitter's own else.
SCRIPT_CAPS = ProcsitterConfig(max_wall_clock_sec=60.0)


def script_config_of(directory_spec, env=None):
    """
    RETURN: ProcsitterConfig, the caps a script of the directory runs
            under -- 'on_entry', 'on_exit', 'on_before_test',
            'on_after_test' and the targets of 'hwut.execute' (B-17):
            'SCRIPT_CAPS' with the directory's 'script_caps' folded on,
            the root's 'free_disk_min_mb' as the floor, 'env' as the
            environment overlay, 'PYTHONPATH' led by hwut's own package
            ('support_env').
    """
    base = SCRIPT_CAPS
    floor = getattr(directory_spec, "free_disk_min_mb", None)
    if floor is not None: base = replace(base, min_free_disk_mb=floor)
    field_db = _field_db_of(getattr(directory_spec, "script_caps", None))
    field_db["env"] = support_env(env)
    return replace(base, **field_db)


def _choice_of(parameters, caps, directory=None):
    """
    RETURN: TestChoiceConfiguration of one choice: the stated 'pype'
            as the stdout canonicaliser (the D of the equivalence),
            every stated TOLERANCE as compare's own Configuration (the
            T) -- 'None' where the author stated no tolerance at all,
            which is compare's default throughout -- and the choice's
            CAPS, already folded onto the application's (O-20).
    """
    canonicalisers = {}
    if parameters.pype is not None:
        canonicalisers["stdout"] = tuple(shlex.split(parameters.pype))
    #  'output' (todo-1): the spec's '<stdout>' becomes the plain
    #  subject name; file entries pass verbatim. None stays None --
    #  the default, ('stdout',), is resolved at the point of use.
    output = None
    if parameters.output is not None:
        output = tuple("stdout" if name == "<stdout>" else name
                       for name in parameters.output)
    return TestChoiceConfiguration(canonicalisers = canonicalisers,
                                   compare        = _compare_of(parameters,
                                                                directory),
                                   output         = output,
                                   caps           = caps,
                                   stderr_ignored_f = bool(
                                       parameters.tolerance is not None
                                       and parameters.tolerance
                                                     .stderr_ignored),
                                   exit_status    = 0 if parameters.exit
                                                   is None
                                                   else parameters.exit)


def _compare_of(parameters, directory=None):
    """
    RETURN: compare's Configuration carrying every TOLERANCE the author
            stated; 'None' where none was stated -- an unstated
            tolerance is compare's own default, and a Configuration
            built here would only restate it.

    THE MAPPING, stated parameter -> compare's pattern finder:

        tolerance.numeric_ratio -> numeric_tolerance_ratio   (R-77)
        tolerance.whitespace    -> whitespace_f
        tolerance.regions       -> regions_f                  (C-4)
        tolerance.eq_pattern    -> equivalent_pattern_list
        tolerance.nothing       -> visible_nothing_pattern_list
        tolerance.analogy       -> analogy_begin/end_marker      (PAIR)
        tolerance.comment       -> ignored_line_begin/end_marker (PAIR)
        tolerance.constraints   -> constraint expressions
        tolerance.constraint_module -> constraint_module, read from
                                   'directory' (the test directory)

    EVERY ONE IS A LEAF OF 'tolerance' (E-42): one scope, one walk.

    'analogy' and 'comment' are MARKER PAIRS: the empty tuple is the
    stated OFF (exploration's law -- 'None' is absence, '()' is off),
    and off is expressed to compare by the flag beside the markers.
    """
    #  THE TOLERANCE SCOPE flattens onto one table: absent scope,
    #  absent leaves.
    tolerance = parameters.tolerance
    stated    = {}
    for leaf in TOLERANCE_LEAF_TUPLE:
        stated["tolerance.%s" % leaf] = \
            getattr(tolerance, leaf) if tolerance is not None else None
    #  THE LINE LEVEL'S NUMBERS (compare C-16) travel the same way.
    matching = getattr(parameters, "diff_display_parameters", None)
    for leaf in ("search_budget", "margin", "lowest_n", "context_k"):
        stated["diff_display_parameters.%s" % leaf] = \
            getattr(matching, leaf) if matching is not None else None
    if all(value is None for value in stated.values()): return None

    from ...compare.api import Configuration
    options = Configuration()
    display = {leaf: stated["diff_display_parameters.%s" % leaf]
               for leaf in ("search_budget", "margin", "lowest_n", "context_k")
               if stated["diff_display_parameters.%s" % leaf] is not None}
    if display:
        options = options.changed(diff_display_parameters=replace(
                                      options.diff_display_parameters,
                                      **display))
    return tolerance_applied(options, tolerance, directory)


TOLERANCE_LEAF_TUPLE = ("numeric_ratio", "whitespace", "regions",
                        "eq_pattern", "nothing", "analogy", "constraints",
                        "constraint_module", "comment")


def tolerance_applied(options, tolerance, directory=None):
    """
    RETURN: Configuration, 'options' (compare's Configuration) with every
            leaf 'tolerance' STATES written -- through the relation table
            onto compare's face ('ConfigurationFace', R-56) and from there
            by compare's own 'face_applied'; an absent leaf leaves
            compare's value as it stands. A 'constraint_module' is read
            from 'directory' (the test directory; None: where the face
            stands). 'options' itself stands unchanged (frozen).

    ONE MAPPING, TWO USERS: the run's own configuration, and the merge
    screen's tolerance pane (intend 21), which applies the author's text
    onto the configuration the session holds.

    'constraints: []' IS THE DEFAULT, not an off: it leaves compare as
    it stands, so the printed default reads back as one. THE EXPRESSIONS
    ARE COMPILED, NOT ONLY STORED (O-34): 'face_applied' derives
    'constraint_db', which compare checks.
    """
    from ...configuration.compare import face_applied
    from ..exploration.relation   import RELATION
    member_db = {}
    for leaf in TOLERANCE_LEAF_TUPLE:
        value = getattr(tolerance, leaf) if tolerance is not None else None
        if value is None: continue
        if leaf == "constraints" and not value: continue
        if leaf in ("analogy", "comment") and len(value) not in (0, 2):
            #  OUR WORD in the refusal: the author wrote 'tolerance.<leaf>'.
            raise AssertionError("'tolerance.%s' is a marker PAIR; %d stated"
                                 % (leaf, len(value)))
        if leaf == "constraint_module":
            from ...compare.engine.constraint_namespace import module_path_of
            value = module_path_of(value, directory)
        member_db[RELATION["tolerance.%s" % leaf][1]] = value
    return face_applied(options, member_db)


def _root_of(app):
    """
    RETURN: TestParameters of the application's ROOT choice -- where
            the root-only words ('same', 'interactive') stand; the
            first choice by name where an application states no root.
    """
    return app.choice_db.get(None) or \
           app.choice_db[sorted(app.choice_db, key=lambda c: c or "")[0]]
