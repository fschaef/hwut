"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE STRATEGY OF A RUN (spec/49 section 4; U-56, U-67, U-68,
         U-78) -- its vocabulary, and the CRITERIA a rank is sorted by.

A strategy acts on the ONE run plan BEFORE the scheduler starts
('plan/run_plan.py'): it fixes every task's rank and, under 'linear',
injects ordering links. The scheduler asks no strategy; it starts the
admissible task of lowest rank.

    E_RunStrategy.BIG_CHUNK_FIRST   the default. No link injected; ranks
                                    by the LONGEST_FIRST criteria
                                    record: the application weighing
                                    most first, its choices together,
                                    the unmeasured last.
    E_RunStrategy.LINEAR            '--deterministic'. Ranks by name and
                                    plan; links injected until ONE flow
                                    remains. Reads no trace: the order
                                    is a fact about the tree and nothing
                                    else (O-30).

ONE OPTION: '--strategy=linear' or '--strategy=big-chunk-first'
('l', 'b'). RETIRED (U-67): 'successor', 'parallel', 'bundled' and the
selection orders as words of their own -- a strategy IS its order now.
A retired word is refused with the remedy ('words_of').
______________________________________________________________________________
"""
from enum import Enum


class E_RunStrategy(Enum):
    """THE STRATEGIES OF THE ONE RUN PLAN: which ordering links the
    orchestrator injects, and by which criteria record it ranks the
    tasks.

        LINEAR           '--deterministic' (U-78): links until one flow
                         remains, directory by directory in name order,
                         name order inside; reads no trace.
        BIG_CHUNK_FIRST  the default: no link injected; the longest
                         expected duration first."""
    LINEAR          = "linear"
    BIG_CHUNK_FIRST = "big-chunk-first"


class E_SchedulerTestRun_SelectionOrder(Enum):
    """THE CRITERIA RECORD a rank is sorted by. Not a word of the
    command line any more: a strategy names its own
    (RUN_STRATEGY_ORDER_DB)."""
    LONGEST_FIRST  = "longest-first"
    PLAN_ORDER     = "plan-order"
    NAME_SORTED    = "name-sorted"


class E_Criterion(Enum):
    """ONE COMPONENT of a lexicographic sort key. A selection order IS
    an ordered tuple of these, and adding a criterion is adding a
    member here plus one line in '_component_of' -- not editing the
    scheduler."""
    UNMEASURED_LAST  = "unmeasured-last"
    DURATION_DESC    = "duration-desc"
    NAME_ASC         = "name-asc"
    PLAN_ORDER       = "plan-order"
    #  THE APPLICATION LEVEL (O-32): an application weighs the sum of
    #  its choices and its choices go TOGETHER. These three stand in
    #  front of the node criteria, so the slowest application comes
    #  first and, inside it, its slowest choice.
    APP_UNMEASURED_LAST = "app-unmeasured-last"
    APP_DURATION_DESC   = "app-duration-desc"
    APP_TOGETHER        = "app-together"


#  A SELECTION ORDER IS A TUPLE OF CRITERIA, applied lexicographically.
#  PLAN_ORDER ENDS EVERY ONE OF THEM, so the choice is DETERMINISTIC:
#  two candidates of equal weight go in the order the plan states them,
#  and a run is never at the mercy of a dict.
#  UNMEASURED LAST (ruled, O-30). A node nobody has measured goes
#  AFTER every measured one under either duration order. The reason is
#  the VIEWER: the flow must visibly honour its priority from the first
#  line, so the reader sees the slowest known test first and is never
#  left asking why an unknown jumped the queue. That a late unknown may
#  become the tail is a cost paid once, on the first run, and never
#  again -- after it, the node is measured.
#
#  NAME_SORTED READS NO TRACE. Its key is the name and the plan, both
#  of which the tree states; so its order holds on every machine and
#  on every day, which is what '--deterministic' promises.
CRITERIA_DB = {
    E_SchedulerTestRun_SelectionOrder.LONGEST_FIRST:
        (E_Criterion.APP_UNMEASURED_LAST, E_Criterion.APP_DURATION_DESC,
         E_Criterion.APP_TOGETHER,
         E_Criterion.UNMEASURED_LAST, E_Criterion.DURATION_DESC,
         E_Criterion.PLAN_ORDER),
    E_SchedulerTestRun_SelectionOrder.NAME_SORTED:
        (E_Criterion.NAME_ASC, E_Criterion.PLAN_ORDER),
    E_SchedulerTestRun_SelectionOrder.PLAN_ORDER:
        (E_Criterion.PLAN_ORDER,)}


def _component_of(criterion, index, name, weight, app):
    """
    RETURN: a comparable, THIS CRITERION'S contribution to the sort
            key of a candidate standing at 'index' in plan order and
            weighing 'weight' milliseconds -- None where nothing has
            measured it. 'app' is the candidate's APPLICATION as
            (weight, first index): the sum of its choices, or None
            where none is measured, and where the application first
            stands in the plan.

    SMALLER WINS, always: the selection takes the minimum key, so
    every criterion states itself as 'less is earlier' and no caller
    has to remember which way round a particular one runs.
    """
    if criterion is E_Criterion.PLAN_ORDER:       return index
    if criterion is E_Criterion.NAME_ASC:         return name
    if criterion is E_Criterion.UNMEASURED_LAST:  return weight is None
    if criterion is E_Criterion.APP_TOGETHER:     return app[1]
    if criterion is E_Criterion.APP_UNMEASURED_LAST:
        return app[0] is None
    if criterion is E_Criterion.APP_DURATION_DESC:
        return 0 if app[0] is None else -app[0]
    return 0 if weight is None else -weight          # DURATION_DESC


def sort_key_of(selection_order, weight_of, app_of=None):
    """
    RETURN: callable, (index, name) -> tuple, the lexicographic sort
            key of one candidate under this selection order. The
            caller takes the MINIMUM, or sorts ascending; both say the
            same thing.

    'name' is whatever names the candidate: a task's key in the run
    plan ('plan/run_plan.py' ranks by it).

    'weight_of'  name -> milliseconds last measured, or None where
                 nothing measured it.
    'app_of'     (index, name) -> (weight, first index) of the
                 candidate's APPLICATION (O-32): the sum of its
                 measured choices, or None where none is, and where it
                 first stands in the plan. None where a candidate is
                 its own application and the level collapses onto the
                 candidate itself.
    """
    criteria = CRITERIA_DB.get(
                   selection_order,
                   CRITERIA_DB[
                       E_SchedulerTestRun_SelectionOrder.PLAN_ORDER])
    def key_of(pair):
        index, name = pair
        weight      = weight_of(name)
        app         = (weight, index) if app_of is None else app_of(pair)
        return tuple(_component_of(criterion, index, name, weight, app)
                     for criterion in criteria)
    return key_of


DEFAULT_STRATEGY = E_RunStrategy.BIG_CHUNK_FIRST

#  THE CRITERIA RECORD OF EACH RUN STRATEGY (spec/49 section 4).
RUN_STRATEGY_ORDER_DB = {
    E_RunStrategy.LINEAR:
        E_SchedulerTestRun_SelectionOrder.NAME_SORTED,
    E_RunStrategy.BIG_CHUNK_FIRST:
        E_SchedulerTestRun_SelectionOrder.LONGEST_FIRST}

SHORTHAND_DB = {"l": E_RunStrategy.LINEAR,
                "b": E_RunStrategy.BIG_CHUNK_FIRST}

WORD_DB = dict(SHORTHAND_DB)
WORD_DB.update({member.value: member for member in E_RunStrategy})

#  '--deterministic' IS '--strategy=linear' (U-78): two spellings, one
#  thing. RULED (O-30): content in GOOD must be deterministic and depend
#  SOLELY on the behaviour under investigation; a test that records
#  hwut's own flow says '--deterministic'.
DETERMINISTIC_SPEC = E_RunStrategy.LINEAR.value

#  THE WORDS THAT WENT (U-67), each still recognised so that the
#  refusal can name the remedy instead of calling the word unknown.
RETIRED_WORD_TUPLE = ("successor", "parallel", "bundled",
                      "longest-first", "shortest-first", "name-sorted",
                      "plan-order",
                      "s", "p", "lf", "sf", "ns", "po")


def words_of(spec):
    """
    RETURN: [0] E_RunStrategy, what '--strategy=' named;
                DEFAULT_STRATEGY where it is refused.
            [1] None, where the word read.
                str, the REFUSAL otherwise: an empty word, a retired
                word with its remedy, an unknown word with the
                vocabulary, or two different strategies. The caller
                writes it and stops.

    A STRATEGY NAMED TWICE IS REFUSED, not last-wins:
    '--strategy=linear,big-chunk-first' is a contradiction the user can
    only have written by mistake, and a silent winner hides it.
    """
    chosen = None
    for token in (word.strip() for word in spec.split(",")):
        if not token:
            return DEFAULT_STRATEGY, \
                   "'--strategy=%s': an empty word stands between the " \
                   "commas" % spec
        if token in RETIRED_WORD_TUPLE:
            return DEFAULT_STRATEGY, \
                   "'--strategy=%s': '%s' is retired; the strategies " \
                   "are %s" % (spec, token, _vocabulary())
        member = WORD_DB.get(token)
        if member is None:
            return DEFAULT_STRATEGY, \
                   "'--strategy=%s': '%s' names no strategy -- one of " \
                   "%s" % (spec, token, _vocabulary())
        if chosen is not None and chosen is not member:
            return DEFAULT_STRATEGY, \
                   "'--strategy=%s': '%s' and '%s' cannot both stand" \
                   % (spec, chosen.value, member.value)
        chosen = member
    return chosen, None


def _vocabulary():
    """
    RETURN: str, the strategies and their shorthands, as a refusal
            names them. The set is two words long; listing it beats
            guessing at it.
    """
    return "%s (short: %s)" \
           % (", ".join("'%s'" % member.value for member in E_RunStrategy),
              ", ".join("'%s'" % word for word in sorted(SHORTHAND_DB)))
