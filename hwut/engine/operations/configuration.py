"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE
       THE CONFIGURATION OF ONE TEST APPLICATION -- what the test IS.

DESCRIPTION
       Three worlds are kept apart (README 2.7): this CONFIGURATION is
       the test's design; the STORE holds the artifacts; products travel
       step to step and are never persisted. The configuration is written
       once and only read thereafter.

       AGGREGATION, NOT RESTATEMENT. Every sub-component's own struct is
       held VERBATIM -- procsitter's caps are a 'ProcsitterConfig', not
       ten numbers copied out and translated back. A field is declared by
       the component that ENFORCES it, once.

       HANDED IN COMPLETE. Nothing here reads a configuration file or
       resolves shorthand. What builds a 'TestConfiguration' is OUTSIDE;
       this module states the shape it must produce, and checks it.

       THE UNIT IS THE TEST APPLICATION, identified by its source file.
       There is no configuration per run and none per choice: one serves
       every run of that application, and the choice database lives
       inside it.
______________________________________________________________________________
"""
from   dataclasses import dataclass, field, replace
from   enum        import Enum
from   pathlib     import Path
from   typing      import Mapping, Optional, Sequence

from   ..procsitter.api import ProcsitterConfig
from ...auxiliary.no_entry import OUT_DIRECTORY_NAME


class E_SourceKind(Enum):
    """How the test application becomes a command line."""
    EXECUTABLE  = "executable"    # run directly
    INTERPRETED = "interpreted"   # an interpreter argv prefix runs it
    COMPILED    = "compiled"      # built first, then the artifact runs

    def __str__(self):
        """
        RETURN: str, the lowercase source-kind token ('executable',
                     'interpreted', 'compiled').
        """
        return self.value


@dataclass(frozen=True)
class TestChoiceConfiguration:
    """ONE SCENARIO of the application: how its output is FREED of
    channel distortion, in the two ways there are.

    'canonicalisers' carry UNDERSTANDING -- a pype argv per subject that
    rewrites a stream into its canonical form, after which comparison is
    byte-exact. A subject absent from the map is compared RAW, raw being
    canonical for it.

    'compare' carries TOLERANCE -- compare's own Configuration, held
    verbatim, ONE per choice: the compare setup of this scenario.

    COMPLETE AS HANDED IN. An author who states one canonicaliser for the
    whole test states it once; whatever builds the configuration puts it
    into every entry. Nothing here resolves a default.
    """
    canonicalisers: Mapping[str, Sequence[str]] = field(default_factory=dict)
    compare:        object                      = None
    #  WHAT THE TEST PRODUCES, as DECLARED ('output', todo-1): subject
    #  names in order. 'stdout' marks the channel; every other name is
    #  a FILE in the test directory, read AFTER the run has ended --
    #  no interleaving to observe, hence no race. A declared file that
    #  is absent is the verdict 'output-file-not-found'. None: the
    #  default, ('stdout',). stderr is NEVER here (E-5).
    output:         Sequence[str] | None       = None
    #  THE CAPS THIS CHOICE RUNS UNDER, COMPLETE (O-20): the author's
    #  word for the choice folded onto the application's, folded onto
    #  procsitter's. None where whoever built the configuration stated
    #  none -- then the application's ('TestConfiguration.caps') is
    #  the answer, and 'caps_of()' is the one place that says so.
    caps:           object                     = None
    #  THE TEST WRITES TO STDERR ON PURPOSE ('tolerance { stderr_ignored
    #  = true }', services E-136). False: a word there fails the run
    #  ('unexpected-stderr') and refuses an acceptance.
    stderr_ignored_f: bool                     = False
    #  THE EXIT STATUS THE TEST MEANS ('exit', F-11): 0 unless stated;
    #  'any' accepts every status.
    exit_status:    object                     = 0
    #  THE CALL OF THIS CHOICE, STATED ('execute', R-68). None where
    #  none is stated for it -- then the application's
    #  ('TestConfiguration.execute') is the answer, and 'execute_of()'
    #  is the one place that says so.
    execute:        Optional[Sequence[str]]    = None


def exit_detail_of(choice, exit_code):
    """RETURN: str, why the status 'exit_code' fails the case -- the
    status, what the test means, the remedy; None where it is meant."""
    expected = 0 if choice is None else choice.exit_status
    if expected == "any" or exit_code == expected: return None
    return "exit %s where %s is meant; a status the test means is " \
           "stated: 'exit: %s', or 'exit: \"any\"'" \
           % (exit_code, expected, exit_code)


def caps_of(configuration, choice_name):
    """
    RETURN: ProcsitterConfig, the caps THIS CASE runs under -- the
            choice's where it has them, the application's else.

    ONE PLACE ANSWERS IT. A consumer that knows its choice asks here;
    one that does not (the build, the coverage harvest -- both the
    application's business, not a case's) reads 'configuration.caps'
    directly, and says so where it does.
    """
    choice = configuration.choice_db.get(choice_name)
    if choice is None or choice.caps is None: return configuration.caps
    return choice.caps


def execute_of(configuration, choice_name):
    """
    RETURN: Sequence[str], the words of the STATED call ('execute',
                           R-68) that starts choice 'choice_name' --
                           its own where it has one, the application's
                           else; the call is whole, nothing is appended.
            None, where neither states one: the source kind decides.
    """
    choice = configuration.choice_db.get(choice_name)
    if choice is None or choice.execute is None: return configuration.execute
    return choice.execute


def configuration_with_env(configuration, overlay):
    """
    RETURN: TestConfiguration, 'configuration' whose every call -- the
            build, the deploy, the application, each choice with caps of
            its own -- has 'overlay' laid over its environment: the
            toolbox of the application's platform (plan/50 PF-C).
            'configuration' itself, where 'overlay' is empty.
    """
    if not overlay: return configuration

    def laid(caps):
        """RETURN: ProcsitterConfig, 'caps' with 'overlay' over its env;
        None where 'caps' is None."""
        if caps is None: return None
        return replace(caps, env={**(caps.env or {}), **overlay})

    choice_db = {name: choice if choice.caps is None
                       else replace(choice, caps=laid(choice.caps))
                 for name, choice in configuration.choice_db.items()}
    return replace(configuration, caps=laid(configuration.caps),
                   build_caps=laid(configuration.build_caps),
                   deploy_caps=laid(configuration.deploy_caps),
                   choice_db=choice_db)


#  THE FILE A BUILD SYSTEM READS where it is called with no other word --
#  in its own search order (make: 'GNUmakefile', 'makefile', 'Makefile').
_BUILD_FILE_DB = {"make":  ("GNUmakefile", "makefile", "Makefile"),
                  "ninja": ("build.ninja",),
                  "scons": ("SConstruct", "Sconstruct", "sconstruct")}


def _build_system_word(build):
    """RETURN: str, the build system's token ('make', 'ninja', ...) of the
               build configuration 'build'; '' where there is none."""
    system = getattr(build, "build_system", None)
    return "" if system is None else str(getattr(system, "value", system))


def _placed_by_arguments_f(build):
    """RETURN: bool, True where the build's own arguments name its build
               file or directory ('-f', '-C', '--file', '--directory') --
               the author placed it, and hwut does not."""
    for argument in getattr(build, "argument_list", ()) or ():
        if str(argument).startswith(("-f", "-C", "--file", "--directory",
                                     "--makefile")):
            return True
    return False


@dataclass(frozen=True)
class TestConfiguration:
    """THE TEST APPLICATION, and every run of it."""
    source_file:    str
    source_kind:    E_SourceKind
    test_directory: str
    caps:           ProcsitterConfig
    choice_db:      Mapping[Optional[str], TestChoiceConfiguration]
    interpreter:    Optional[Sequence[str]] = None   # INTERPRETED only
    build:          object                  = None   # COMPILED only
    build_caps:     Optional[ProcsitterConfig] = None  # 'build { caps }'
                                            # folded onto 'caps'; None:
                                            # the build runs under 'caps'
    deploy:         Optional[Sequence[str]] = None   # THE DEPLOY'S ARGV
                                            # ('deploy { flash }', intend/26
                                            # o-41), run directly where
                                            # the build ran; None: nothing
                                            # to deploy
    deploy_caps:    Optional[ProcsitterConfig] = None  # 'deploy { caps }'
                                            # folded onto 'caps'; None:
                                            # the deploy runs under 'caps'
    store:          object                  = None   # None: do not record
    execute:        Optional[Sequence[str]] = None   # THE CALL, STATED
                                            # VERBATIM (R-68): where an
                                            # author states how the
                                            # application is called, that
                                            # argv stands and the source
                                            # kind decides nothing. It
                                            # holds for the choices that
                                            # state none of their own
                                            # ('execute_of()'). The
                                            # choice name is appended as
                                            # ever -- it selects the
                                            # scenario, it is not part of
                                            # the call.
    interactive:    bool                    = False  # the app accepts
                                            # '--interactive': many choices
                                            # through ONE call, driven over
                                            # stdin (hwut_runner). Only a
                                            # registered capability admits a
                                            # session -- it is never probed.

    @property
    def stem(self):
        """
        RETURN: str, the source file's stem -- 'parse' for 'parse.c'.

        IT KEYS NOTHING. A stem is not unique among the tests of a
        directory -- 'x.lua' and 'x.py' share one -- so neither a
        record nor a build directory may be named by it; both take
        'key_name', the file whole. What is left here is the stem as a
        WORD, for a message or a derived name that has no ground to
        collide on.
        """
        return Path(self.source_file).stem

    @property
    def key_name(self):
        """
        RETURN: str, THE NAME A RECORD IS KEYED BY -- the source file
                WHOLE, extension and all: 'parse.c', not 'parse'.

        THE EXTENSION CARRIES MEANING. 'test-implementation.lua' and
        'test-implementation.py' are two tests of two implementations
        of one thing, and they share a directory precisely because
        they belong together. Keyed by the stem they would share every
        record -- one nominal, one candidate, one book entry, one
        coverage measurement -- and each would silently overwrite the
        other. Keyed WHOLE they cannot collide, because a directory
        cannot hold two files of one name.

        This is also hwut 1.0's naming, which is what the accepted
        files of an existing tree already carry.
        """
        return self.source_file

    @property
    def build_directory(self):
        """
        RETURN: Path, where THIS test's build runs: 'BUILD/<file>'
                under the test directory -- the source file WHOLE, as
                a record is keyed ('key_name').

        One build directory per test is what lets different tests run
        concurrently without a lock -- and the stem does not give one
        per test. 'test-implementation.lua' and
        'test-implementation.py' share a stem and would share a build
        directory: two builds, one ground, running at once, each
        deleting the other's objects. Keyed WHOLE they cannot collide,
        because a directory cannot hold two files of one name.

        THE BUILD RUNS WHERE ITS BUILD FILE STANDS (book D-80, services
        E-210). A build file the author placed in 'BUILD/<file>' keeps the
        build there. Where none stands there but the TEST DIRECTORY holds
        the build system's own file -- 'GNUmakefile', 'makefile' or
        'Makefile' for make, 'build.ninja', 'SConstruct' -- the build runs
        in the test directory, as the author runs it by hand, and its
        targets are found and launched there. MEASURED before: 'make'
        called in an empty 'BUILD/test-thrust.c/' said "No rule to make
        target", and no compiled test with the author's Makefile could
        run. A build whose arguments name its own file or directory
        ('-f', '-C') is the author's to place, and stays in 'BUILD/'.
        """
        own = Path(self.test_directory) / "BUILD" / self.key_name
        name_tuple = _BUILD_FILE_DB.get(_build_system_word(self.build), ())
        if not name_tuple or _placed_by_arguments_f(self.build):
            return own
        if any((own / name).is_file() for name in name_tuple):
            return own
        if any((Path(self.test_directory) / name).is_file()
               for name in name_tuple):
            return Path(self.test_directory)
        return own

    @property
    def output_directory(self):
        """
        RETURN: Path, 'OUT/' under the test directory -- where the
                application's output files land.
        """
        return Path(self.test_directory) / OUT_DIRECTORY_NAME

    @property
    def has_choices(self):
        """
        RETURN: True,  the application is called once per named choice.
                False, it is called ONCE with no choice argument.

        Answered by the single 'None' key: a test that mentions no
        choices has '{None: ...}' and nothing else.
        """
        return None not in self.choice_db

    def choice_configuration(self, choice_name):
        """
        RETURN: TestChoiceConfiguration, the entry of 'choice_name'.

        Raises KeyError if the choice is not in the database. 'None' is
        the key of a test without choices.
        """
        return self.choice_db[choice_name]


class ConfigurationError(ValueError):
    """A configuration that cannot serve any goal -- raised where it is
    HANDED IN, before a single step runs, never at step seven."""
    pass


def verify(configuration):
    """
    RETURN: None, the configuration is servable.

    Raises ConfigurationError naming the ONE first fault. Checks only
    what this object can see -- one test application. TWO TESTS CANNOT
    COLLIDE IN 'BUILD/' any more: it is keyed by the file WHOLE, and a
    directory cannot hold two files of one name.
    """
    c = configuration

    if not c.choice_db:
        raise ConfigurationError("choice_db is empty: no call is described. "
                                 "A test without choices has the single key "
                                 "'None'.")
    if None in c.choice_db and len(c.choice_db) != 1:
        named = sorted(str(x) for x in c.choice_db if x is not None)
        raise ConfigurationError(
            "choice_db mixes the 'None' choice with named choices %s. "
            "'None' means NO choice argument is passed, so it cannot "
            "stand beside choices that are." % (named,))

    if c.source_kind is E_SourceKind.INTERPRETED and not c.interpreter:
        raise ConfigurationError("source_kind is INTERPRETED but no "
                                 "interpreter argv prefix is given.")
    if c.source_kind is not E_SourceKind.INTERPRETED and c.interpreter:
        raise ConfigurationError("an interpreter argv prefix is given, but "
                                 "source_kind is %s -- it is read only for "
                                 "INTERPRETED." % c.source_kind)
    if c.source_kind is E_SourceKind.COMPILED and c.build is None:
        raise ConfigurationError("source_kind is COMPILED but no build "
                                 "configuration is given.")
    if c.source_kind is not E_SourceKind.COMPILED and c.build is not None:
        raise ConfigurationError("a build configuration is given, but "
                                 "source_kind is %s -- a build happens only "
                                 "for COMPILED." % c.source_kind)

    for name, entry in c.choice_db.items():
        if isinstance(entry, TestChoiceConfiguration): continue
        raise ConfigurationError("choice %r maps to %s, not a "
                                 "TestChoiceConfiguration."
                                 % (name, type(entry).__name__))
