"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE TEST PLAN -- the formal data structure that determination
         emits and the scheduler obeys. Nouns only; no policy.

A plan states CONSTRAINTS and ADMISSIONS, never a total order:

    nodes            the work: TEST, BUILD, DEPLOY, FRAME
    ordering links   'x -> y': x runs to completion before y starts;
                     no verdict enters (R-33)
    supports links   'w ==> t': w broken, t FAILS -- the verdict-carrying
                     link (build ==> test, build ==> deploy,
                     deploy ==> test)
    exclusion sets   members may not stand at once; a member names an
                     application or one choice (target form, R-34)

The scheduler decides at run time what to dispatch out of the remaining
satisfied work. A [MISDEP] node is never dispatched and is reported as
FAILURE. Every construction law below is enforced at the door; a plan
that violates one never comes into being.

TWO PLANS, ONE FORM (spec/49). A DIRECTORY'S plan, as determination
emits it: no node carries a directory, a node's key is its name. THE
RUN PLAN, joined from them ('run_plan.run_plan_of'): every node carries
its directory and a rank, a node's key is (directory, name), and the
FRAME nodes of a directory's 'on_entry' and 'on_exit' stand in it (U-45).
______________________________________________________________________________
"""
from dataclasses import dataclass, field
from enum        import Enum, auto


class E_TaskKind(Enum):
    TEST    = auto()   # one (file, choice) call
    BUILD   = auto()   # one build action, from the build interview
    DEPLOY  = auto()   # one application's deploy (intend/26 o-47)
    FRAME   = auto()   # one directory's 'on_entry' or 'on_exit' (U-45)
    #  THE STEPS OF A PLATFORM (spec/50 section 4; U-48, U-50): each
    #  carries its platform, LAUNCH and SHUTDOWN their instance; no
    #  directory -- a platform serves the tree.
    CHECK    = auto()  # can the platform be had (U-49)
    SETUP    = auto()  # what it needs is made (an image built)
    LAUNCH   = auto()  # one instance started
    SHUTDOWN = auto()  # one instance ended
    TEARDOWN = auto()  # what setup made is removed (U-8)
    PHONY    = auto()  # no work: a gate other tasks hang on (START TESTS)


#  THE KINDS THAT SERVE THE TREE, not a directory (spec/50 section 4):
#  their dispatcher is ready-made and calls the platform's own method.
PLATFORM_STEP_KIND_SET = frozenset((E_TaskKind.CHECK, E_TaskKind.SETUP,
                                    E_TaskKind.LAUNCH, E_TaskKind.SHUTDOWN,
                                    E_TaskKind.TEARDOWN, E_TaskKind.PHONY))
#  THE ONE PHONY TASK of a run: every task hangs on it, it on every check.
START_TESTS = "start-tests"


class E_ProvisionStage(Enum):
    """THE PROVISION LADDER (P-18): the stages by which a test's output
    comes to exist. A stage rises to the PLAN where its work is shared
    or constrained; it stays inside the per-case call where private
    (pype, compare). ACQUIRE is the empty rung, named now so it lands
    someday as one more rung, not a redesign."""
    ACQUIRE = auto()   # dependencies come to exist (future rung)
    BUILD   = auto()   # sources -> the application
    DEPLOY  = auto()   # the image -> where the test reaches it (o-47)
    EXECUTE = auto()   # application -> the subject


class E_Provenance(Enum):
    NAMED   = auto()   # the wish named it
    IMPLIED = auto()   # implication closure over 'dependency' added it


class E_LinkKind(Enum):
    ORDERING = auto()  # test -> test: run-to-completion order, no verdict
    SUPPORTS = auto()  # work ==> work: supporter broken, supported FAILS


@dataclass(frozen=True, slots=True)
class CTask:
    """One node of the plan. 'kind' says which fields carry meaning:

        TEST     file, choice ('None' for the choice-less application),
                 misdep_f, provenance, implied_by, living_f,
                 platform
        BUILD    action -- the build action's name
        DEPLOY   file -- the application whose image it deploys
        FRAME    role ('on_entry', 'on_exit'), command -- the
                 directory's own command string; directory
        CHECK, SETUP, TEARDOWN    platform
        LAUNCH, SHUTDOWN          platform, instance
        PHONY    action -- its name ('start-tests')

    'directory' is root-relative, as 'CTreePlanEntry.directory' spells
    it, and 'rank' the node's position in the one sort of the run plan
    (the scheduler starts the admissible node of LOWEST rank); both are
    'None' in a directory's plan and set in the run plan.

    'payload' is the constructor's own object (a CTestCase, a build
    action record); the form never reads it and the printer never
    prints it. Construction goes through 'test()', 'build()',
    'deploy()' and 'frame()' alone.
    """
    kind:       E_TaskKind
    file:       str | None   = None
    choice:     str | None   = None
    action:     str | None   = None
    misdep_f:   bool         = False
    provenance: E_Provenance = E_Provenance.NAMED
    implied_by: str | None   = None
    payload:    object       = field(default=None, compare=False)
    living_f:   bool         = False
    directory:  str | None   = None
    role:       str | None   = None
    command:    str | None   = None
    rank:       int | None   = None
    platform:   str | None   = None
    instance:   int | None   = None
    #  THE TOOLS TO BE LAUNCHED before it (spec/63 section 5): of a TEST and
    #  a FRAME node, the names of the steps it waits for.
    unit_tuple: tuple        = ()

    @classmethod
    def test(cls, file, choice, misdep_f=False,
             provenance=E_Provenance.NAMED, implied_by=None, payload=None,
             living_f=False, platform=None, unit_tuple=()):
        """
        RETURN: CTask, a TEST node for the call (file, choice) --
                'choice' is 'None' for the choice-less application.

        'living_f'  the application is INTERACTIVE (R-46): one living
                    process serves its choices one after another. The
                    plan holds no node for that process (spec/49 W-4,
                    U-54): the scheduler hands the application's
                    admissible choices to ONE dispatcher as one
                    sequential chunk ('chunk_key').
        'platform'  the name of the platform the APPLICATION runs on
                    (spec/50 section 3; U-72): decided from the tools
                    its directory and the application require. 'None'
                    where nobody decided.
        'unit_tuple' the names of the tools that must be launched for it.

        Raises AssertionError where 'implied_by' contradicts
        'provenance': an IMPLIED node names who required it; a NAMED
        node names nobody.
        """
        assert (provenance is E_Provenance.IMPLIED) == (implied_by is not None), \
               "TEST node '%s': provenance %s with implied_by %r" \
               % (file, provenance.name, implied_by)
        return cls(kind=E_TaskKind.TEST, file=file, choice=choice,
                   misdep_f=misdep_f, provenance=provenance,
                   implied_by=implied_by, payload=payload,
                   living_f=living_f, platform=platform,
                   unit_tuple=tuple(unit_tuple))

    @classmethod
    def build(cls, action, payload=None):
        """
        RETURN: CTask, a BUILD node for the named build action.
        """
        return cls(kind=E_TaskKind.BUILD, action=action, payload=payload)

    @classmethod
    def deploy(cls, file, payload=None):
        """
        RETURN: CTask, a DEPLOY node for the application 'file' --
                one per application stating 'deploy' (intend/26 o-47).
        """
        return cls(kind=E_TaskKind.DEPLOY, file=file, payload=payload)

    @classmethod
    def frame(cls, directory, role, command, unit_tuple=()):
        """
        RETURN: CTask, a FRAME node: the 'on_entry' or 'on_exit'
                script of 'directory' (U-45); 'unit_tuple' as in 'test'.

        Raises AssertionError where 'role' is neither of the two.
        """
        assert role in FRAME_ROLE_TUPLE, \
               "FRAME node of '%s': role %r is neither of %s" \
               % (directory, role, ", ".join(FRAME_ROLE_TUPLE))
        return cls(kind=E_TaskKind.FRAME, directory=directory, role=role,
                   command=command, unit_tuple=tuple(unit_tuple))

    @classmethod
    def step(cls, kind, platform, instance=None):
        """
        RETURN: CTask, the step 'kind' (CHECK .. TEARDOWN) of the
                platform 'platform' -- 'instance' for LAUNCH and SHUTDOWN.

        Raises AssertionError where 'kind' is no platform step, or
        'instance' is given exactly where it is not wanted.
        """
        assert kind in PLATFORM_STEP_KIND_SET and kind is not E_TaskKind.PHONY, \
               "%s is no platform step" % kind.name
        assert (instance is not None) == (kind in (E_TaskKind.LAUNCH,
                                                   E_TaskKind.SHUTDOWN)), \
               "%s of '%s': instance %r" % (kind.name, platform, instance)
        return cls(kind=kind, platform=platform, instance=instance)

    @classmethod
    def phony(cls, name=START_TESTS):
        """RETURN: CTask, a PHONY node named 'name': no work, a gate."""
        return cls(kind=E_TaskKind.PHONY, action=name)

    def provision_stage(self):
        """
        RETURN: E_ProvisionStage, the rung of the provision ladder this
                node's work stands on -- DERIVED from the kind, stored
                nowhere (P-18): a TEST is the case itself on the
                EXECUTE rung.
                None, for a FRAME node or a platform's step: neither
                provides a test's output, neither stands on a rung.
        """
        return {E_TaskKind.BUILD:   E_ProvisionStage.BUILD,
                E_TaskKind.DEPLOY:  E_ProvisionStage.DEPLOY,
                E_TaskKind.TEST:    E_ProvisionStage.EXECUTE}.get(self.kind)

    def chunk_key(self):
        """
        RETURN: tuple, (directory, file) -- what the choices of one
                      LIVING application share: tasks of one chunk key
                      that are admissible together travel as ONE
                      sequential chunk to one dispatcher (spec/49 W-4).
                None, for every other node: a chunk of its own.
        """
        if self.kind is E_TaskKind.TEST and self.living_f:
            return (self.directory, self.file)
        return None

    def key(self):
        """
        RETURN: tuple, (directory, name()) -- the node's identity in
                     the run plan, where two directories may hold nodes
                     of one name.
                str, name() alone where the node carries no directory:
                     a directory's own plan.
        """
        if self.directory is None: return self.name()
        return (self.directory, self.name())

    def name(self):
        """
        RETURN: str, the node's name, unique per directory:

            TEST     'file' or 'file choice' -- the target form (R-34)
            BUILD    'build[action]'
            DEPLOY   'deploy[file]'
            FRAME    its role: 'on_entry' or 'on_exit'
            CHECK .. TEARDOWN   'setup[linux]', 'launch[linux 1]'
            PHONY    its name: 'start-tests'
        """
        if self.kind is E_TaskKind.TEST:
            if self.choice is None: return self.file
            return "%s %s" % (self.file, self.choice)
        elif self.kind is E_TaskKind.BUILD:
            return "build[%s]" % self.action
        elif self.kind is E_TaskKind.DEPLOY:
            return "deploy[%s]" % self.file
        elif self.kind is E_TaskKind.FRAME:
            return self.role
        elif self.kind is E_TaskKind.PHONY:
            return self.action
        word = self.kind.name.lower()
        if self.instance is None: return "%s[%s]" % (word, self.platform)
        return "%s[%s %i]" % (word, self.platform, self.instance)


@dataclass(frozen=True, slots=True)
class CPlanLink:
    """One link, source and target naming nodes of the plan by their
    keys ('CTask.key()').

    ORDERING: 'source' runs to completion before 'target' starts; the
    verdict of 'source' does not enter (R-33). SUPPORTS: 'source' is
    the BUILD or DEPLOY node whose failure FAILS 'target' -- a
    TEST node, or the DEPLOY node a BUILD feeds."""
    kind:   E_LinkKind
    source: str
    target: str


@dataclass(frozen=True, slots=True)
class CExclusionSet:
    """Members that may not stand at once. A member is a target (R-34):
    'file' -- every choice of the file -- or 'file choice'.

    'directory' is 'None' in a directory's own plan. In the run plan it
    names the directory the set was stated in, and the set covers nodes
    of THAT directory alone: a member names a file, and two directories
    may hold files of one name."""
    member_tuple: tuple
    directory:    str | None = None

    def covers(self, node):
        """
        RETURN: bool, True where 'node' is a TEST node named by one of
                the members -- by its call, or by its file alone -- or
                the DEPLOY node of a file a member names: a deploy
                touches what its tests touch (spec/26 section 16).
        """
        if self.directory is not None \
           and node.directory != self.directory: return False
        return any(_member_covers(member, node)
                   for member in self.member_tuple)


class CTestPlan:
    """The plan: nodes, links, exclusion sets -- read-only after
    construction. Iteration yields nodes in construction order, which
    is the printer's order.

    Derived at construction, one tuple per key, deterministic:

        before_db     key -> keys that run to completion first
        supports_db   BUILD/DEPLOY/step key -> keys it supports
        supporter_db  TEST/DEPLOY key -> keys supporting it
    """

    def __init__(self, node_list, link_list=(), exclusion_list=()):
        """
        RETURN: CTestPlan over the given nodes, links and exclusion
                sets.

        Raises AssertionError, naming the offender, where a law is
        violated: (i) node keys collide; (ii) a link endpoint names no
        node; (iii) -- WIDENED (spec/49): an ORDERING link may join any
        two nodes, a FRAME node and the injected links of 'linear' need
        it; nothing is asserted;
        (iv) a SUPPORTS link's source is not BUILD or DEPLOY, or
        its target is not TEST -- save a BUILD supporting a DEPLOY, and
        save a platform's step or the PHONY gate, which may support any
        task (spec/50 section 4); (v) a
        DEPLOY supports a choice of another file; (vi) the ORDERING links carry a cycle -- resolved before
        the plan exists (R-35), asserted here; (vii) an ORDERING link
        leaves a [MISDEP] node for a non-[MISDEP] node -- the R-35
        closure violated; (viii) an exclusion member covers no TEST
        node of the plan; (ix) some nodes carry a rank and others none,
        or two ranks are equal -- the run plan ranks every node, a
        directory's plan none; (x) a SUPPORTS link crosses directories --
        NARROWED (spec/50 section 4): a platform's step serves the tree.
        """
        self.node_tuple      = tuple(node_list)
        self.link_tuple      = tuple(link_list)
        self.exclusion_tuple = tuple(exclusion_list)
        #  NOT OF THE PLAN, BESIDE IT: the ordering links a dependency
        #  cycle held, which 'determine' takes out before the laws below
        #  are asked. Shown by 'hwut.plan', dispatched by nobody.
        self.cycle_link_tuple = ()

        self.node_db = {}
        for node in self.node_tuple:
            key = node.key()
            assert key not in self.node_db, \
                   "two nodes named '%s'" % _spelt(key)
            self.node_db[key] = node

        rank_list = [node.rank for node in self.node_tuple
                     if node.rank is not None]
        assert not rank_list or len(rank_list) == len(self.node_tuple), \
               "%i of %i nodes carry a rank: a plan ranks every node " \
               "or none" % (len(rank_list), len(self.node_tuple))
        assert len(set(rank_list)) == len(rank_list), \
               "two nodes of rank %s" \
               % next(rank for rank in rank_list
                      if rank_list.count(rank) > 1)

        before_db    = {}
        supports_db  = {}
        supporter_db = {}
        for link in self.link_tuple:
            source = self.node_db.get(link.source)
            target = self.node_db.get(link.target)
            assert source is not None, \
                   "link source '%s' names no node" % _spelt(link.source)
            assert target is not None, \
                   "link target '%s' names no node" % _spelt(link.target)
            if link.kind is E_LinkKind.ORDERING:
                #  THE R-35 CLOSURE IS A LAW AMONG TESTS: what a [MISDEP]
                #  test is ordered before is [MISDEP] too. A FRAME node
                #  is nobody's dependant in that sense.
                assert (not source.misdep_f) or target.misdep_f \
                       or target.kind is not E_TaskKind.TEST, \
                       "'%s' [MISDEP] -> '%s' without [MISDEP]: the " \
                       "R-35 closure is violated" \
                       % (_spelt(link.source), _spelt(link.target))
                before_db.setdefault(link.target, []).append(link.source)
            elif source.kind in PLATFORM_STEP_KIND_SET:
                #  A PLATFORM'S STEP SUPPORTS ANY TASK, of any directory.
                supports_db.setdefault(link.source, []).append(link.target)
                supporter_db.setdefault(link.target, []).append(link.source)
            else:
                assert source.kind in (E_TaskKind.BUILD,
                                       E_TaskKind.DEPLOY), \
                       "supports link '%s ==> %s': source must be a " \
                       "BUILD or DEPLOY node" \
                       % (_spelt(link.source), _spelt(link.target))
                assert target.kind is E_TaskKind.TEST \
                       or (target.kind is E_TaskKind.DEPLOY
                           and source.kind is E_TaskKind.BUILD), \
                       "supports link '%s ==> %s': target must be a " \
                       "TEST node, or a DEPLOY node a BUILD feeds" \
                       % (_spelt(link.source), _spelt(link.target))
                assert source.kind is not E_TaskKind.DEPLOY \
                       or source.file == target.file, \
                       "'%s' supports '%s': a deploy serves " \
                       "the choices of its own file alone" \
                       % (_spelt(link.source), _spelt(link.target))
                assert source.directory == target.directory, \
                       "supports link '%s ==> %s' crosses directories" \
                       % (_spelt(link.source), _spelt(link.target))
                supports_db.setdefault(link.source, []).append(link.target)
                supporter_db.setdefault(link.target, []).append(link.source)

        self.before_db    = {k: tuple(v) for k, v in before_db.items()}
        self.supports_db  = {k: tuple(v) for k, v in supports_db.items()}
        self.supporter_db = {k: tuple(v) for k, v in supporter_db.items()}

        cycle = _find_ordering_cycle(self.node_db, self.before_db)
        assert cycle is None, \
               "ordering links carry a cycle: %s -- resolved before " \
               "the plan exists (R-35)" \
               % " -> ".join(_spelt(key) for key in cycle)

        for exclusion in self.exclusion_tuple:
            for member in exclusion.member_tuple:
                assert any(node.kind is E_TaskKind.TEST
                           and exclusion.covers(node)
                           and _member_covers(member, node)
                           for node in self.node_tuple), \
                       "exclusion member '%s' covers no TEST node of " \
                       "the plan" % member

    def __iter__(self):
        """YIELD: [0] CTask  one node, in construction order."""
        yield from self.node_tuple

    def __len__(self):
        """RETURN: int, the number of nodes."""
        return len(self.node_tuple)

    def node(self, name):
        """
        RETURN: CTask, the node of that key ('CTask.key()': the
                name in a directory's plan) if present /
                None, else.
        """
        return self.node_db.get(name)

    def exclusion_sets_of(self, name):
        """
        RETURN: tuple of CExclusionSet, every exclusion set covering
                the node of that name -- empty where none does or the
                name names no node.
        """
        node = self.node_db.get(name)
        if node is None: return ()
        return tuple(x for x in self.exclusion_tuple if x.covers(node))


def _spelt(key):
    """
    RETURN: str, a node's key as a message spells it: the name, or
            'directory: name' in the run plan.
    """
    if isinstance(key, tuple): return "%s: %s" % key
    return key


FRAME_ROLE_TUPLE = ("on_entry", "on_exit")


def _member_covers(member, node):
    """
    RETURN: bool, True where the target 'member' names the TEST node
            'node' -- by its call ('file choice'), or by its file alone
            (every choice of the file, R-34) -- or where 'node' is the
            DEPLOY node of the file 'member' names, by itself or by one
            of its choices.
    """
    if node.kind is E_TaskKind.DEPLOY:
        return member == node.file \
               or member.startswith(node.file + " ")
    if node.kind is not E_TaskKind.TEST: return False
    return member == node.name() or member == node.file


def _find_ordering_cycle(node_db, before_db):
    """
    RETURN: list of str, the names of one cycle -- first name repeated
            last, in LINK direction ('x -> y': x before y) -- if the
            ordering links carry one / None, else.

    Iterative depth-first walk over 'before' edges; three colours; the
    found cycle is reversed into link direction.
    """
    WHITE, GREY, BLACK = 0, 1, 2
    colour = {name: WHITE for name in node_db}
    for start in node_db:
        if colour[start] != WHITE: continue
        stack = [(start, iter(before_db.get(start, ())))]
        colour[start] = GREY
        path = [start]
        while stack:
            name, edge_iter = stack[-1]
            advanced = False
            for source in edge_iter:
                if colour[source] == GREY:
                    cycle = path[path.index(source):] + [source]
                    cycle.reverse()
                    return cycle
                if colour[source] == WHITE:
                    colour[source] = GREY
                    stack.append((source,
                                  iter(before_db.get(source, ()))))
                    path.append(source)
                    advanced = True
                    break
            if not advanced:
                colour[name] = BLACK
                stack.pop()
                path.pop()
    return None
