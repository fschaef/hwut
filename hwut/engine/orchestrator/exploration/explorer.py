"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: The exploration step. Read 'hwut.conf' first -- its directory keys
         govern what follows -- then the headers of the directory's files.
         Interview what neither carrier speaks for. Cross-check the
         carriers, resolve the root defaults into each
         choice, settle which cases can be reached at all, and state what
         exists: a CTestAppSet.

Faults accumulate; exploration completes and reports every fault at once.
A file whose specification carried faults yields no CTestApp: a partially
understood specification is refused, not guessed at.
______________________________________________________________________________
"""
import os

from dataclasses    import dataclass

from .              import finder
from .              import reader
from .              import satisfiability
from .fault         import Fault, E_FaultKind
from .              import provenance
from .              import variables
from .configuration_tree import E_Origin
from .configuration_tree import (CTestApp, CTestAppSet, DirectorySpec,
                                 caps_platform_position_db,
                            TestParameters)
from .toolbox_tree  import CToolTree
from .tools_conf    import tool_db_of
from ....auxiliary.hwucon_facade import (CText, CValues, call_line, call_text,
                                         started_line)


def _execute_interactive_refused(app):
    """
    RETURN: list[Fault], one fault per choice of 'app' that states
            'execute' beside 'interactive' -- the session protocol
            assumes the runner, so the pair is refused (R-68); empty
            where the pair does not stand.

    ONE PAIR STANDS (spec/63 section 6): the application's own call that goes
    through a tool, '%( dev.execute ./%.exe )', the same for every choice. It
    says WHERE the runner is started, which its author can say nowhere else;
    hwut appends '--interactive' to it as to the runner.
    """
    if _session_call_f(app): return []
    fault_list = []
    for choice, parameters in sorted(app.choice_db.items(),
                                     key=lambda item: item[0] or ""):
        if parameters.execute is not None and parameters.interactive:
            fault_list.append(Fault(
                E_FaultKind.TYPE, app.source_file, app.position,
                "'execute' beside 'interactive': the session protocol "
                "assumes the runner; state one"))
    return fault_list


def _session_call_f(app):
    """RETURN: bool, True where the application 'app' is interactive and all
    its choices share its own call, which names a tool and no choice."""
    call = app.root.execute if app.root is not None else None
    if call is None or not app.root.interactive: return False
    name_list = [name for name, _ in call.name_tuple()]
    return any(variables.called(name) is not None for name in name_list) \
           and "choice" not in name_list \
           and all(p.execute == call for p in app.choice_db.values())


def _start_refused(app):
    """
    RETURN: list[Fault], one fault where 'app' names no way to be started
            -- no language (stated, or claimed by its extension in
            'language-setup'), no 'build', no 'execute' command, and not
            marked 'executable' under 'apps' (R-110); empty, else.

    hwut never reads a file's first line to find its interpreter: the
    configuration says how a test starts, on every system alike.
    """
    if app.language is not None or app.executable_f: return []
    for p in (app.root, *app.choice_db.values()):
        if p is None: continue
        if p.execute is not None: return []         # the command says it
        if p.build is not None and p.build.framework is not None:
            return []
    if app.origin is E_Origin.CONF:
        remedy = ("state 'language', name its extension in "
                  "'language-setup', state 'execute', or mark it "
                  "'executable: true' under 'apps'")
    else:
        remedy = ("state 'language' in its header, name its extension "
                  "in 'language-setup', or state 'execute'")
    carrier = finder.CONF_NAME if app.origin is E_Origin.CONF \
              else app.source_file
    return [Fault(E_FaultKind.TYPE, carrier, app.position,
                  "no interpreter for '%s': %s" % (app.source_file, remedy))]


def _target_refused(app, spec, directory_spec):
    """
    RETURN: list[Fault], one fault where 'app' states a build framework
            and neither it nor its directory's 'app_defaults' states the
            'target' (intend/66); empty, else.
    """
    build = app.root.build if app.root is not None else None
    if build is None or build.framework is None \
       or build.target is not None: return []
    file, position = _stated_at(spec, directory_spec, None, "build", app)
    return [Fault(E_FaultKind.TYPE, file, position,
                  "'build' states no target: build { framework: \"%s\", "
                  "target: \"<file>\" }" % build.framework.raw)]


def _same_call_refused(app, spec, directory_spec):
    """
    RETURN: list[Fault], one fault per call that two or more choices of
            'app' make, at the first choice that repeats it (intend/66);
            empty where every stated call is made by one choice.

    COPIED, AND NEVER LOOKED AT AGAIN: such a choice runs, is accepted
    and stays green, and tests what another one tests. Compared is the
    string with '%{choice}' put in and its whitespace shrunk. The call alone counts: choices
    apart in caps or tolerance alone are refused too. A choice without
    'execute' is not compared -- it gets its name.
    """
    if _session_call_f(app): return []     # one process serves them all
    choice_list_db = {}                    # shrunk call -> choices, as stated
    for choice, parameters in app.choice_db.items():
        if parameters.execute is None: continue
        call = CText(parameters.execute.raw).filled(CValues(choice=choice))
        choice_list_db.setdefault(" ".join(call.split()), []).append(choice)
    fault_list = []
    for call, choice_list in choice_list_db.items():
        if len(choice_list) < 2: continue
        first, *again  = choice_list
        file, position = _stated_at(spec, directory_spec, again[0],
                                    "execute", app)
        fault_list.append(Fault(
            E_FaultKind.TYPE, file, position,
            "%s %s the same call as '%s': \"%s\""
            % (", ".join("'%s'" % choice for choice in again),
               "makes" if len(again) == 1 else "make", first,
               call_text(CText(call).filled(
                   CValues.of_source(app.source_file))))))
    return fault_list


class _VariableCheck:
    """The calls of ONE directory whose variables name what is not there
    (spec/63 D-5). 'toolbox.conf' is read once, and only where a call names a
    tool of it."""

    def __init__(self, directory, directory_spec):
        self.directory  = directory
        self.spec       = directory_spec
        self._tool_db   = None

    def tool_db(self):
        """RETURN: CToolTree of the project's 'toolbox.conf'; an empty one
        where no root bounds the directory or nothing defines a tool."""
        if self._tool_db is None:
            from .tree_explorer import RootConfMissing, outermost_root_directory
            try:                    root = outermost_root_directory(self.directory)
            except RootConfMissing: root = None
            self._tool_db = CToolTree() if root is None \
                            else tool_db_of(root)[0]
        return self._tool_db

    def text(self, raw, choice_f):
        """RETURN: str, why the call 'raw' cannot be made whole; None, where
        it can."""
        call = CText(raw)
        if not call.name_tuple(): return None
        return variables.case_fault_text(call, choice_f, self.tool_db())

    def stated(self, path_iterable):
        """RETURN: str, why one of the tools 'path_iterable' that a 'tools:'
        states is none of 'HWUT_ROOT/toolbox.conf'; None, where each is
        one."""
        if not path_iterable: return None
        said = next(filter(None, map(self.tool_db().fault_text,
                                     path_iterable)), None)
        return None if said is None else "'tools': %s" % said

    def of_handlers(self):
        """RETURN: list[Fault], one per handler of the directory with a call
        that cannot be made whole."""
        fault_list = []
        for role, handler in (self.spec.handler_db or {}).items():
            said = next(filter(None, (self.text(call_line(call) or call,
                                                True)
                                      for call in getattr(self.spec, role)
                                                  or ())),
                        self.stated(handler.tools))
            if said is not None:
                fault_list.append(Fault(E_FaultKind.TYPE, finder.CONF_NAME,
                                        handler.position,
                                        "'%s': %s" % (role, said)))
        return fault_list

    def of_application(self, app, spec):
        """RETURN: list[Fault], the calls of 'app' that cannot be made
        whole: one per 'execute', and one for its language's interpreter."""
        setup = (self.spec.language_setup or {}).get(app.language)
        own   = (() if setup is None else setup.tools) \
                + tuple(app.root.requires or ())
        fault_list, said_set = [], set()
        said = self.stated(own + tuple(
            tool for parameters in app.choice_db.values()
            for tool in parameters.requires or ()))
        if said is not None:
            fault_list.append(Fault(E_FaultKind.TYPE, app.source_file,
                                    app.position, said))
        for choice, parameters in app.choice_db.items():
            if parameters.execute is None: continue
            said = self.text(parameters.execute.raw, choice is not None)
            if said is None or said in said_set: continue
            said_set.add(said)
            file, position = _stated_at(spec, self.spec, choice, "execute",
                                        app)
            fault_list.append(Fault(E_FaultKind.TYPE, file, position,
                                    "'execute': %s" % said))
        interpreter = None if setup is None else setup.interpreter
        #  WHAT hwut MAKES OF IT is asked: the file and the choice are
        #  arguments of the tool like any other (spec/85 3.1d).
        said = None if interpreter is None else next(filter(None, (
                   self.text(started_line(interpreter, app.source_file,
                                          choice_f), choice_f)
                   for choice_f in sorted({choice is not None
                                           for choice, parameters
                                           in app.choice_db.items()
                                           if parameters.execute is None}))),
                   None)
        if said is not None:
            fault_list.append(Fault(
                E_FaultKind.TYPE, app.source_file, app.position,
                "'interpreter' of the language '%s': %s"
                % (app.language, said)))
        return fault_list


def _stated_at(spec, directory_spec, choice, key, app):
    """
    RETURN: (str, Position), as '_written_at'; the file is the 'hwut.conf'
            where the application is specified under its 'apps'.
    """
    file, position = _written_at(spec, directory_spec, choice, key, app)
    if app.origin is E_Origin.CONF and file == app.source_file:
        file = finder.CONF_NAME
    return file, position


def _constraint_module_set(app_db, directory):
    """
    RETURN: set[str], the absolute path of every constraint module a choice
            of an application of 'app_db' names.
    """
    from ...compare.engine.constraint_namespace import module_path_of
    return {module_path_of(parameters.tolerance.constraint_module, directory)
            for app in app_db.values()
            for parameters in app.choice_db.values()
            if parameters.tolerance is not None
               and parameters.tolerance.constraint_module is not None}


def _pype_file_set(app_db, directory):
    """
    RETURN: set[str], the absolute path of every file the 'pype' value of
            a choice of an application of 'app_db' reads -- its scripts,
            systems and imports ('pype_reference.file_set').
    """
    from .pype_reference import file_set
    return {path
            for pype_value in {parameters.pype
                               for app in app_db.values()
                               for parameters in app.choice_db.values()
                               if parameters.pype is not None}
            for path in file_set(pype_value, directory)}


def _constraint_module_refused(app, directory, spec, directory_spec):
    """
    RETURN: list[Fault], one fault per choice of 'app' whose constraint
            module does not load, or one of whose constraints calls a
            name neither the fixed namespace nor that module holds -- at
            the place the module, or the list of laws, is written;
            empty where every choice's laws stand.

    THE DOOR OF ONE SCOPE cannot judge a call: the module may be stated in
    a 'hwut.conf' above (ruled 2026-11-18). Here both are folded, the
    test directory is known, and the fault is said before any line is
    read -- the application is refused, 'spec [FAIL]'. 'spec' and
    'directory_spec' are what 'app' was folded from: they say where a
    value was written.
    """
    from ...compare.api import constraint_fault_of
    from ...compare.engine.constraint_namespace import (
                                FIXED_NAMESPACE, ConstraintModuleError,
                                module_path_of, namespace_for)
    from .validator import CONSTRAINTS_VALUE_KEY
    fault_list, said_set = [], set()
    for choice, parameters in sorted(app.choice_db.items(),
                                     key=lambda item: item[0] or ""):
        tolerance = parameters.tolerance
        if tolerance is None: continue
        namespace = FIXED_NAMESPACE
        if tolerance.constraint_module is not None:
            path = module_path_of(tolerance.constraint_module, directory)
            try:
                namespace = namespace_for(path)
            except ConstraintModuleError as error:
                if str(error) not in said_set:
                    said_set.add(str(error))
                    file, position = _written_at(
                        spec, directory_spec, choice,
                        "tolerance.constraint_module", app)
                    fault_list.append(Fault(E_FaultKind.REFUSED, file,
                                            position, str(error)))
                continue
        for expression in tolerance.constraints or ():
            reason = constraint_fault_of(expression, namespace)
            if reason is None or reason in said_set: continue
            said_set.add(reason)
            file, position = _written_at(spec, directory_spec, choice,
                                         CONSTRAINTS_VALUE_KEY, app)
            fault_list.append(Fault(E_FaultKind.REFUSED, file, position,
                                    "constraint %s" % reason))
    return fault_list


def _written_at(spec, directory_spec, choice, key, app):
    """
    RETURN: (str, Position), the file and the place where 'key' stands for
            'choice' -- the choice's own word, else the application's
            root, else the directory's 'app_defaults' -- as provenance
            reads them; the application's own place where none records it.
    """
    choice_position_db = (spec.choice_position_db or {}).get(choice, {})
    for file, position_db in (
            (spec.source_file, choice_position_db),
            (spec.source_file, spec.position_db or {})):
        if key in position_db: return file, position_db[key]
    conf_position_db = getattr(directory_spec, "app_defaults_position_db",
                               None) or {}
    if key in conf_position_db:
        conf_file_db = getattr(directory_spec, "app_defaults_file_db",
                               None) or {}
        return conf_file_db.get(key, "hwut.conf"), conf_position_db[key]
    return app.source_file, app.position


@dataclass(frozen=True, slots=True)
class ExplorationResult:
    """What one TEST directory yields: the set of what exists, every
    fault met on the way, and every file REFUSED as a candidate by its
    name (E-41) -- (name, reason), reported and never silent."""
    app_set:       CTestAppSet
    fault_list:    tuple
    refused_tuple: tuple = ()
    #  THE CONFIGURATION THAT CANNOT BE READ (ND7, services E-190): every
    #  fault of a 'HWUT_ROOT/setup.conf' or 'hwut.conf' at this directory or
    #  above it. Where one stands, no case here runs: each fails by name.
    conf_fault_tuple: tuple = ()


def conf_fault_f(fault):
    """
    RETURN: bool, True if 'fault' says a configuration file --
            'hwut.conf' or 'HWUT_ROOT/setup.conf' -- does not READ as written:
            a syntax, a key refused or unknown, a value of the wrong
            shape;
            False, else: a test's header, a candidate, no file at all,
            or a DIRECTORY conflict -- keys that read, whose values
            disagree with what the directory offers ('dependency' naming
            a test that is not there), answered case by case (P-6).
    """
    from hwut.auxiliary.no_entry import root_conf_path_f
    path = getattr(fault, "file", None) or ""
    if os.path.basename(path) != finder.CONF_NAME \
       and not root_conf_path_f(path): return False
    return getattr(fault, "kind", None) is not E_FaultKind.DIRECTORY


def governed(result, above_tuple):
    """
    RETURN: ExplorationResult, 'result' carrying in 'conf_fault_tuple'
            the faults of the configuration that governs it -- those
            of the files above it ('above_tuple', as the walk met them)
            and of its own 'hwut.conf'.
    """
    from dataclasses import replace
    own_tuple = tuple(f for f in result.fault_list if conf_fault_f(f))
    return replace(result, conf_fault_tuple=tuple(above_tuple) + own_tuple)


def explore(directory, inherited=None):
    """
    RETURN: ExplorationResult -- the CTestAppSet of 'directory' and the
            accumulated faults.

    'inherited' is the DirectorySpec the CONFIGURATION TREE hands down
    (R-69): its inheritable fields govern where this directory states
    no word of its own; the directory's own 'hwut.conf' wins field by
    field, 'app_defaults' parameter by parameter.
    """
    fault_list = []
    #  HOW A TEST STARTS IS JUDGED WHERE THE ROOT SPEAKS (R-110): its
    #  'language-setup' stands there alone (R-73). A directory explored
    #  without the spec handed down from its root cannot know its
    #  languages, and judges no start.
    root_known_f = inherited is not None

    #  hwut.conf FIRST: its 'ignore' governs the walk, its 'apps' carries
    #  the header-less files.
    text = finder.conf_text(directory)
    if text is None:
        directory_spec, conf_app_db = DirectorySpec(language_setup={},
                                                    dependency={}), {}
    else:
        directory_spec, conf_app_db, conf_fault_list = \
                                      reader.read_conf(text, finder.CONF_NAME,
                                                       directory)
        fault_list.extend(conf_fault_list)
        from .tree_explorer import anchored_spec
        directory_spec = anchored_spec(directory_spec, directory)  # R-103
        #  SOME KEYS ARE THE ROOT'S ALONE (tree_explorer). A test
        #  directory's own conf is read HERE and not by the walk, so
        #  the refusal has to stand here too, or the one place the key
        #  is most tempting to write is the one place nobody checks.
        if directory_spec is not None:
            from .tree_explorer import (ROOT_CONF_ONLY_REASON_DB,
                                        root_only_fault)
            for name in ROOT_CONF_ONLY_REASON_DB:
                if getattr(directory_spec, name):
                    fault_list.append(root_only_fault(
                        name, finder.CONF_NAME, directory_spec.position))
        if directory_spec is None:
            directory_spec = DirectorySpec(language_setup={},
                                           dependency={})
    if inherited is not None:
        from .tree_explorer import inherited_spec
        directory_spec = inherited_spec(inherited, directory_spec)

    variable_check = _VariableCheck(directory, directory_spec)
    fault_list.extend(variable_check.of_handlers())

    #  THE WALK, then the headers.
    app_db = {}
    silent_list = []
    candidate_list = finder.candidate_list(directory, directory_spec.ignore,
                                           directory_spec.admit)
    refused_list   = []
    for name in candidate_list:
        #  A BACKUP-SHAPED NAME IS A WALLFLOWER, its header unread (R-103)
        #  -- unless the directory names it under 'apps'.
        if name not in conf_app_db \
           and finder.backup_shaped_f(directory, name, directory_spec.admit):
            silent_list.append(name)
            continue
        with open(os.path.join(directory, name), "r",
                  encoding="utf-8", errors="replace") as fh:
            content = fh.read()
        spec, file_fault_list = reader.read_header(content, name, directory)
        fault_list.extend(file_fault_list)
        if file_fault_list:              continue      # refused, not guessed
        if spec is None:
            #  NEITHER CARRIER SPEAKS, so this is NO TEST APPLICATION
            #  (X-SILENT). A file says it is one by carrying 'hwut { }',
            #  or its directory says so under 'apps'; nothing is guessed
            #  and nothing is asked. It is not a fault -- a helper, a log
            #  and a table are all ordinary -- but the run NAMES the
            #  silent files once at its end, so a test that stopped being
            #  seen does not vanish without a word.
            if name in conf_app_db:      continue
            silent_list.append(name)
            continue
        app = _resolve(spec, directory_spec, directory)
        pair_fault_list = _execute_interactive_refused(app) \
                          + (_start_refused(app) if root_known_f else []) \
                          + _target_refused(app, spec, directory_spec) \
                          + _same_call_refused(app, spec, directory_spec) \
                          + variable_check.of_application(app, spec) \
                          + _constraint_module_refused(app, directory, spec,
                                                       directory_spec)
        if pair_fault_list:
            fault_list.extend(pair_fault_list)
            continue                                 # refused, not guessed
        app_db[name] = app

    #  CROSS-CHECK -- only knowable once both carriers are read.
    for name, spec in conf_app_db.items():
        if name in app_db:
            fault_list.append(Fault(
                E_FaultKind.DIRECTORY, finder.CONF_NAME, spec.position,
                "'%s' carries a header AND is named under 'apps': one "
                "file, one carrier" % name))
            continue
        if not os.path.isfile(os.path.join(directory, name)):
            fault_list.append(Fault(
                E_FaultKind.DIRECTORY, finder.CONF_NAME, spec.position,
                "'apps' names '%s', which does not exist" % name))
            continue
        app = _resolve(spec, directory_spec, directory)
        pair_fault_list = _execute_interactive_refused(app) \
                          + (_start_refused(app) if root_known_f else []) \
                          + _target_refused(app, spec, directory_spec) \
                          + _same_call_refused(app, spec, directory_spec) \
                          + variable_check.of_application(app, spec) \
                          + _constraint_module_refused(app, directory, spec,
                                                       directory_spec)
        if pair_fault_list:
            fault_list.extend(pair_fault_list)
            continue                                 # refused, not guessed
        app_db[name] = app


    #  SATISFIABILITY -- the dependency graph is complete only now, and
    #  no verdict enters it: what cannot be reached is knowable here.
    misdep_set, graph_fault_list = satisfiability.check(
        app_db         = app_db,
        dependency_db  = directory_spec.dependency,
        collision_list = directory_spec.collision,
        conf_file      = finder.CONF_NAME,
        position       = directory_spec.position)
    fault_list.extend(graph_fault_list)

    #  A CONSTRAINT MODULE IS NO WALLFLOWER (ruled 2026-11-18), NOR IS A
    #  FILE A 'pype' VALUE READS (ruled 2026-11-22, R-104): each stands
    #  beside the tests that name it and is no test.
    named_set = _constraint_module_set(app_db, directory) \
                | _pype_file_set(app_db, directory)
    silent_list = [name for name in silent_list
                   if os.path.abspath(os.path.join(directory, name))
                      not in named_set]

    return ExplorationResult(
        app_set    = CTestAppSet(directory      = directory,
                                 app_db         = app_db,
                                 directory_spec = directory_spec,
                                 misdep_set     = misdep_set,
                                 silent_tuple   = tuple(sorted(silent_list))),
        fault_list    = tuple(fault_list),
        refused_tuple = tuple(refused_list))


def _language_of(spec, directory_spec):
    """
    RETURN: [0] str | None, the language of the test application: the
                header's 'language' word where stated, else the one
                whose 'language-setup' entry claims the file's
                extension, else None -- an EXECUTABLE, the she-bang
                decides (R-73).
            [1] bool, True where [0] was DERIVED from the extension
                rather than stated: never silent.
    """
    if spec.language is not None: return spec.language, False
    setup_db = getattr(directory_spec, "language_setup", None) or {}
    suffix   = os.path.splitext(spec.source_file)[1]
    if not suffix: return None, False
    for language, setup in setup_db.items():
        if suffix in setup.extensions: return language, True
    return None, False


def _resolve(spec, directory_spec=None, directory=None):
    """
    RETURN: CTestApp, 'spec' folded: the directory's 'app_defaults' is the
            outermost default, the application's own root the next, and a
            choice's own value stands over both.

    The provenance of every value is settled here, while the three
    sources still stand apart, and travels in 'origin_db'. 'directory'
    is the test directory: a conf above it is named from there.
    """
    app_defaults = getattr(directory_spec, "app_defaults", None) \
                  if directory_spec is not None else None

    base = TestParameters()
    if app_defaults is not None: base = base.overwritten_by(app_defaults)
    base = base.overwritten_by(spec.root_parameters)

    choice_db = {}
    origin_db = {}
    for name, parameters in spec.choice_db.items():
        choice_db[name] = base.overwritten_by(parameters)
        origin_db[name] = provenance.of_choice(spec, name, app_defaults,
                                               directory_spec, directory)

    language, derived_f = _language_of(spec, directory_spec)
    return CTestApp(source_file = spec.source_file,
                    title       = spec.title,
                    language    = language,
                    language_derived_f = derived_f,
                    choice_db   = choice_db,
                    root        = base,
                    origin      = spec.origin,
                    position    = spec.position,
                    origin_db   = origin_db,
                    doc         = getattr(spec, "doc", None),
                    executable_f = getattr(spec, "executable_f", False),
                    carrier_caps_platform_db = caps_platform_position_db(
                        [spec.root_parameters, *spec.choice_db.values()])
                    or None)
