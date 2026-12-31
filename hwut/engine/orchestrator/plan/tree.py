"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE TREE PLAN -- one CTestPlan per test directory, in walk
         order (P-17). Directories run SERIALLY, each under its own
         frame ('on_entry'/'on_exit', P-10) and its own Bookkeeper;
         the tree level adds ORDER over directories and nothing else.

An entry names its directory RELATIVE to the root; the root itself
stands on the CTreePlan, so no entry carries a machine-chosen path.
______________________________________________________________________________
"""
from ..exploration.task_list_query import CTestTaskListQuery
from .determine                    import determine
from .                             import confinement
from ...bookkeeper.test_run_info   import of_case, E_MemberState
from .label     import swallowed_warning_tuple
from .printer   import print_plan

import os
from  dataclasses import dataclass

#  AN ASPIRANT'S REFUSAL SAYS WHAT IS TRUE OF IT (B-15): an acceptance
#  stands and is incomplete. It is not 'never accepted', and the two
#  must not read as one.
UNACCEPTED_REASON   = ("the nominal carries lines nobody has accepted: "
                       "an aspirant, finish it with 'hwut.accept'")
NOT_ACCEPTED_REASON = "no nominal stands in GOOD/: not accepted, not run"


def admit_of(directory, app_set=None, tolerated=()):
    """
    RETURN: callable, 'admit(test, choice)': None where the case may be
            RUN, a refusal reason else. THE GATE, in one place, for the
            plan face and the run alike, judged per CASE: a test with
            one accepted choice and one new one runs the first.

    TWO REFUSALS, AND THEY ARE DIFFERENT THINGS (B-15):

        NOT_ACCEPTED    nothing was ever accepted -- UNKNOWN. A
                        verdict needs something to compare against
                        (E-41).
        UNACCEPTED      an acceptance stands but is INCOMPLETE -- the
                        nominal carries '##! unaccepted'. ASPIRANT.
                        There is something to compare against and
                        nobody has judged it, which is not the same
                        news and must not read as one.

    THE ASPIRANT IS REFUSED HERE, at the door. It used to be selected,
    run, and refused inside the comparison, which spent a process on a
    case no verdict could be formed about and then booked it FAIL.

    A THIRD, WHERE 'app_set' IS GIVEN (exploration R-48, R-80): a case
    that could run but states a cap the procsitter cannot enforce on
    this platform, not tolerated by '--ignore=<cap>' ('tolerated') --
    'confinement'.
    """
    confined = None if app_set is None \
               else confinement.admit_of(app_set, tolerated=tolerated)

    def admit(test, choice):
        refusal = nominal_refusal_of(directory, test, choice)
        if refusal is not None or confined is None: return refusal
        return confined(test, choice)
    return admit


def nominal_refusal_of(directory, test, choice):
    """
    RETURN: str, why the case may not be run for its NOMINAL: none was ever
                 accepted (NOT_ACCEPTED_REASON), or its acceptance is
                 incomplete (UNACCEPTED_REASON);
            None, where its nominal lets it run.
    """
    info = of_case(directory, test, choice)
    if info.is_runnable(): return None
    if info.member_state.state is E_MemberState.ASPIRANT:
        return UNACCEPTED_REASON
    return NOT_ACCEPTED_REASON


def _joined_admit(first, second):
    """
    RETURN: callable, 'admit(test, choice)': the refusal of 'first',
            where it refuses (or passes the case by in silence: ''),
            else that of 'second'.
    """
    def admit(test, choice):
        reason = first(test, choice)
        return second(test, choice) if reason is None else reason
    return admit


@dataclass(frozen=True, slots=True)
class CTreePlanEntry:
    """One test directory's share of the tree plan: the plan itself,
    the frame the scheduler puts around it, the reports determination
    made, and the faults exploration met there."""
    directory:    str            # relative to the tree plan's root
    plan:         object         # CTestPlan
    app_set:      object         # the CTestAppSet it was determined from
    on_entry:      tuple | None              # a chain of '$( )' (intend/65)
    on_exit:       str | None
    report_tuple:  tuple
    fault_tuple:   tuple
    meta_hidden_n: int = 0       # cases 'meta' hid from a label-less wish
    wish_skipped_n: int = 0      # cases the wish did not want
    system_skipped_n: int = 0    # of those: '@OS.<SYSTEM> { skip }' (N-26)
    refused_tuple: tuple = ()   # (name, reason): not run, and said so
    conf_fault_tuple: tuple = () # the unreadable configuration governing it
    #  THE FILES WHOSE HEADER DOES NOT READ AND THAT THE WISH LEAVES OUT
    #  ('--exclude <file>'): not asked for, so their faults are not in
    #  'fault_tuple' -- no error, no result, no count (D-136).
    excluded_file_tuple: tuple = ()
    #  WHERE THE CASES RUN (spec/63 section 3): 'place_of(file, choice)' ->
    #  CPlace, choice None: of the application, its build;
    #  'handler_place_of(role)' -> CPlace of a handler; 'unit_db', the tools
    #  launched for the run, name -> Platform. None: everything runs here.
    place_of:         object = None
    handler_place_of: object = None
    unit_db:          dict | None = None


@dataclass(frozen=True, slots=True)
class CTreePlan:
    """The plans of a tree, in walk order."""
    root:          str
    entry_tuple:   tuple
    fault_tuple:   tuple         # the WALK's own faults
    warning_tuple: tuple = ()    # findings that decide nothing
    #  THE DIRECTORIES NOT RUN (spec/42 section 3; intend/45 R-4): a
    #  CBubbleDecision at the outermost of each, one 'not-run' event each,
    #  before the first run; 'not_run_n' their test directories, counted
    #  at the end (R-6).
    not_run_tuple: tuple = ()
    not_run_n:     int   = 0
    #  THE PLATFORMS OF THE RUN other than 'local' (plan/50 PF-C): each a
    #  Platform, PREPARED by 'orchestrate', ACTIVE while the run runs.
    platform_tuple: tuple = ()
    #  THE DIRECTORIES THE ROSTER RECORDS AND THE DISK DOES NOT HOLD
    #  (CR-2), root-relative as the walk names its own: each one FAILING
    #  case, 'in roster, no such directory'.
    gone_tuple:    tuple = ()
    #  THE PARTS HANDED TO REMOTE HOSTS (spec/50 s.9): (platform name,
    #  its entry, the test applications bound to it) -- outside this
    #  plan, run by each host's daemon, booked here.
    host_part_tuple: tuple = ()
    #  THE SAME CASES, CUT AMONG ALL THE HOSTS THAT MAY TAKE THEM
    #  ('share.py', spec/63 D-43): a CShare per host -- what 'hwut.plan --json' writes,
    #  and the cases of every part of 'host_part_tuple' (S-5d).
    share_tuple:     tuple = ()
    #  WHAT A CUT IS MADE FROM, kept for the FALLBACK (spec/63 S-6): case ->
    #  CNeed, directory -> its 'dependency', and the hosts file of
    #  the run (a CHosts; None: none); and 'part_of(name, case_tuple)' ->
    #  the part of a host for cases that it takes over.
    cut_tuple:       tuple = ({}, {}, None, None)
    part_of:         object = None
    #  WHAT THE REPORTS OF THE HOSTS SAY, BY CASE ('run/report_fold.py'), read
    #  before the run starts; None: the run reads no reports.
    report_fold:     object = None
    #  THE HOST WHOSE TREE PLAN THIS IS: 'local', the orchestrator's own;
    #  the name of another host, where its daemon made it for its part.
    here:            str    = "local"
    #  THE TREE PLAN OF ANOTHER HOST'S PART, MADE HERE (intend/82 H-2; one
    #  plan per host): 'host_plan_of(name)' -> CTreePlan of the host 'name'
    #  of 'host_part_tuple', as that host decides it;
    #  'host_plan_of(name, case_tuple)' of those cases, a share of the cut.
    #  Made when it is asked. None: no hosts file, or the plan of another
    #  host itself.
    host_plan_of:    object = None

    def __iter__(self):
        """YIELD: [0] CTreePlanEntry  one directory's entry, walk
                                      order."""
        yield from self.entry_tuple

    @property
    def meta_hidden_n(self):
        """RETURN: int, cases the standard label 'meta' hid across the
                   whole tree -- excluded, and said so at the end."""
        return sum(entry.meta_hidden_n for entry in self.entry_tuple)

    @property
    def wish_skipped_n(self):
        """RETURN: int, cases the wish did not want, tree-wide -- the
                   SKIPPED of the run's last line."""
        return sum(entry.wish_skipped_n for entry in self.entry_tuple)


def determine_tree(tree_exploration, wish, bookkeeper_factory=None,
                   label_view=None,
                   build_interview=None, case_gate=None,
                   case_place=None):
    """
    RETURN: CTreePlan, one plan per test directory of
            'tree_exploration', each determined for 'wish'.

    'bookkeeper_factory' takes a directory path and answers ITS
    Bookkeeper -- made above, handed down. Required where the wish
    asks the base ('--fail', '--pass', '--since=', '--until=').

    'case_gate' takes a test directory (absolute) and its app set and
    answers a callable 'admit(test, choice)' -- None where the case may
    run where its bubble runs, the refusal else (a tool its header
    requires and its platform does not announce, intend/26 o-59); None
    admits every case.

    'case_place' takes the same two and answers a callable
    'place_of(test, choice)' -> CPlace (spec/63 section 3): its TEST nodes
    carry what must be launched for them; None leaves them without.

    Raises AssertionError where the wish asks the base and no factory
    was handed down -- refused at the door, not answered by guessing.
    """
    assert bookkeeper_factory is not None or not wish.asks_base_f(), \
           "the wish asks the base (%s) and no Bookkeeper factory " \
           "was handed down" % wish

    entry_list  = []
    met_set     = set()
    visible_set = set()
    for directory, result in tree_exploration:
        bookkeeper = None
        if wish.asks_base_f():
            bookkeeper = bookkeeper_factory(directory)
        #  THE WALK'S 'directory' IS ALREADY RELATIVE to the root,
        #  which is exactly what a path-bearing glob is matched
        #  against ('messaging/*/test-queue.py').
        task_list          = CTestTaskListQuery(
                                 wish, bookkeeper,
                                 directory=directory,
                                 root=tree_exploration.root,
                                 label_view=label_view)
        #  THE GATE (E-41): a test with no nominal in GOOD/ is not
        #  run -- a verdict needs something to compare against -- and
        #  the refusal is named, once per test, in the run's closing
        #  REFUSED block -- or, for want of a GOOD file, fails by name
        #  (display D-32). Exploration's own refusals (backup-shaped
        #  names, finder.py) stand in the block.
        if result.conf_fault_tuple:
            #  A CONFIGURATION THAT CANNOT BE READ GOVERNS HERE (ND7,
            #  services E-190): nothing runs; what 'BOOK/book.csv' holds
            #  of the directory is untested ('orchestrate.unstood_tuple').
            plan, _, _ = determine(result.app_set, task_list,
                                   admit=lambda *_: "conf")
            report_list, refused_list = [], []
        else:
            here  = os.path.join(tree_exploration.root, directory)
            place_of = None if case_place is None else \
                       case_place(os.path.abspath(here), result.app_set)
            admit = admit_of(here, result.app_set, wish.ignored_cap_tuple)
            if case_gate is not None:
                admit = _joined_admit(case_gate(os.path.abspath(here),
                                                result.app_set), admit)
            plan, report_list, refused_list = determine(
                result.app_set, task_list, admit=admit,
                place_of=place_of)
        refused_list = list(result.refused_tuple) + refused_list
        if label_view is not None and wish.glob_tuple:
            met, visible = task_list.glob_reach(result.app_set)
            met_set.update(met)
            visible_set.update(visible)
        spec               = result.app_set.directory_spec
        #  A FILE LEFT OUT IS NOT ASKED FOR (D-136): its header's fault is
        #  not the run's.
        excluded_file_tuple = tuple(sorted(
            {fault.file for fault in result.fault_list
             if getattr(fault, "file", None)
             and task_list.file_excluded_f(fault.file)}))
        entry_list.append(CTreePlanEntry(
            directory    = directory,
            plan         = plan,
            meta_hidden_n = task_list.meta_hidden_n,
            wish_skipped_n = task_list.wish_skipped_n,
            system_skipped_n = getattr(task_list, "system_skipped_n", 0),
            app_set      = result.app_set,
            on_entry     = spec.on_entry,
            on_exit      = spec.on_exit,
            report_tuple = tuple(report_list),
            fault_tuple  = tuple(fault for fault in result.fault_list
                                 if getattr(fault, "file", None)
                                    not in excluded_file_tuple),
            refused_tuple = tuple(refused_list),
            conf_fault_tuple = tuple(result.conf_fault_tuple),
            excluded_file_tuple = excluded_file_tuple))
    return CTreePlan(
        root          = tree_exploration.root,
        entry_tuple   = tuple(entry_list),
        fault_tuple   = tuple(tree_exploration.fault_tuple),
        #  THE INNER ROOTS THE WALK STOPPED AT (RQ-1): one NOTE each.
        warning_tuple = tuple(getattr(tree_exploration, "note_tuple", ()))
                        + swallowed_warning_tuple(met_set, visible_set))


def print_tree_plan(tree_plan, write=None):
    """
    RETURN: None. Writes the canonical text of every entry: the
            directory's name as a heading, its faults and reports,
            then its plan -- one blank line between entries.
    """
    if write is None: write = print
    for fault in tree_plan.fault_tuple:
        write(str(fault))
    first_f = True
    for entry in tree_plan:
        if not first_f: write("")
        first_f = False
        write("[ %s ]" % entry.directory)
        for fault in entry.fault_tuple:
            write(str(fault))
        for report in entry.report_tuple:
            write("REPORT: %s" % report)
        for name, reason in entry.refused_tuple:
            write("REFUSED: %s -- %s" % (name, reason))
        print_plan(entry.plan, write)
