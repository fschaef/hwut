"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: DETERMINATION -- the policy that turns a wish and what the
         directory offers into a CTestPlan. The form is next door and
         holds no policy (P-1).

    determine(app_set, task_list, ...) -> CTestPlan, reports, refusals

THE STEPS, in order:

    1  SELECT through the one door: 'task_list.get_test_cases(app_set)'.
    2  IMPLICATION CLOSURE over the directory's 'dependency' relation:
       a case required by a selected case enters the plan, marked
       IMPLIED with the target that required it (P-7). The closure runs
       to a fixed point; a case's own declarations give its parameters.
    3  BUILD ACTIONS: the build interview answers which actions the
       selected cases need and which cases each action supports. The
       actions become BUILD nodes, supports-linked (P-5).
    3b DEPLOYS: per application stating 'deploy', one DEPLOY node,
       supported by the BUILD nodes building it and supporting the
       file's TEST nodes (intend/26 o-47; provision_deploy.py).
    4  LIVING APPLICATIONS: the TEST nodes of an interactive file say
       'living_f'. The plan holds NO node for the application's process
       (spec/49 W-4, U-54): the scheduler hands its admissible choices
       to one dispatcher as one sequential chunk.
    5  ORDERING LINKS out of 'dependency', restricted to targets that
       stand in the plan and never leaving a [MISDEP] node for a node
       that is not one (the R-35 closure the form asserts).
    6  EXCLUSION SETS out of 'collision', each PRUNED to the members
       covering a TEST node of the plan; a set left with fewer than two
       members constrains nothing and is dropped.

NODE ORDER: BUILD nodes, then DEPLOY nodes, then TEST nodes in
selection order. Determination is deterministic -- the same wish on the
same directory yields the same plan, and the print may be blessed
byte-exact (P-4).

THE PROVISION LADDER (P-18) is the organising figure: this module
walks the selection and raises the TEST nodes; each HOISTED rung has
its own file, 'provision_<stage>.py' -- build actions
(provision_build.py), the deploy (provision_deploy.py) -- and
acquisition lands someday as one more rung, not a redesign. The scheduler stays STAGE-BLIND: stage meaning
enters only through node kind, read by the dispatcher alone.
______________________________________________________________________________
"""
from ..exploration.configuration_tree import Target
from .provision_build   import (SpecificationBuildInterview,
                                build_nodes)
from .provision_deploy  import deploy_nodes
from .form import (CExclusionSet, CPlanLink, CTask, CTestPlan,
                   E_LinkKind, E_Provenance)



#  THE SELECTION SELECTED NOTHING -- said once, by this string, and taken
#  back by the run where the book's discrepancies answer the wish
#  ('orchestrate', the book's reviewers 2026-10-19).
EMPTY_SELECTION_STR = "the selection is empty: no test case answers the wish"

#  'admit' answering '' -- the case is OUTSIDE THE WISH (platforms P-6,
#  ruled 2026-12-01): no specified platform takes it; it is not run, not
#  refused, not counted.
OUTSIDE_WISH = ""


def determine(app_set, task_list, build_interview=None, admit=None,
              place_of=None):
    """
    RETURN: [0] CTestPlan, what the wish comes to on this directory.
            [1] list[str], the reports met -- an empty selection says
                so here (P-9), naming no machine-chosen path; empty
                where there is nothing to report.
            [2] list[(str, str)], (name, reason) for every selected
                case 'admit' REFUSED -- 'test' or 'test choice', as a
                node is named: it does not enter the plan, and the
                refusal is named once. Empty where nothing was
                refused, or no 'admit' given.

    'build_interview' answers which build actions the selected cases
    need; the specification's own answer where none is handed down.
    'admit(source_file, choice)' answers None where the case may run
    and a one-line reason where it may not (E-41: no nominal stands),
    OUTSIDE_WISH ('') where no specified platform takes it (P-6);
    None admits everything.
    'place_of(source_file, choice)' answers the CPlace of a case (spec/63
    section 3); its TEST node carries the tools to be launched for it, and
    as its platform the first of them, else the toolbox. None: the nodes
    carry neither.

    Raises SelectionError out of the task list, unchanged: a wish
    naming what does not exist is refused at the door, by name.
    """
    if build_interview is None:
        build_interview = SpecificationBuildInterview()

    case_list    = list(task_list.get_test_cases(app_set))
    report_list  = []
    refused_list = []
    if admit is not None:
        admitted_list, outside_n = [], 0
        for case in case_list:
            reason = admit(case.source_file, case.choice)
            if reason is None:
                admitted_list.append(case)
                continue
            if reason == OUTSIDE_WISH:
                outside_n += 1          # P-6: not run, not said, not counted
                continue
            name = case.source_file if case.choice is None \
                   else "%s %s" % (case.source_file, case.choice)
            refused_list.append((name, reason))
        case_list = admitted_list
    if not case_list and not refused_list and not (admit and outside_n):
        report_list.append(EMPTY_SELECTION_STR)

    case_list, implied_db = _closed(case_list, app_set)

    def steps_of(case):
        """RETURN: dict, 'platform' and 'unit_tuple' of the case's node."""
        if place_of is None: return {}
        place = place_of(case.source_file, case.choice)
        return {"platform":   (place.unit_tuple or (place.name,))[0],
                "unit_tuple": place.unit_tuple + place.frame_unit_tuple}

    test_node_list = [
        CTask.test(file       = case.source_file,
                       choice     = case.choice,
                       misdep_f   = case.misdep_f,
                       provenance = (E_Provenance.IMPLIED
                                     if (case.source_file, case.choice)
                                        in implied_db
                                     else E_Provenance.NAMED),
                       implied_by = implied_db.get((case.source_file,
                                                    case.choice)),
                       payload    = case,
                       living_f   = bool(case.parameters.interactive),
                       **steps_of(case))
        for case in case_list]

    name_of = {(node.file, node.choice): node.name()
               for node in test_node_list}

    build_node_list, build_link_list = \
        build_nodes(build_interview, case_list, name_of)
    deploy_node_list, deploy_link_list = \
        deploy_nodes(case_list, name_of, build_link_list)
    ordering_link_list, cycle_link_list = \
        _ordering_links(app_set, name_of, case_list)
    exclusion_list     = _exclusion_sets(app_set, test_node_list) \
                         + _output_exclusion_sets(test_node_list)

    plan = CTestPlan(build_node_list + deploy_node_list + test_node_list,
                     ordering_link_list + build_link_list
                                        + deploy_link_list,
                     exclusion_list)
    #  THE LINKS OF A CYCLE order nothing and the form refuses them
    #  (R-35): they ride BESIDE the plan, for the page that shows it.
    plan.cycle_link_tuple = tuple(cycle_link_list)
    return plan, report_list, refused_list


def _closed(case_list, app_set):
    """
    RETURN: [0] list[CTestCase], the selected cases and, after them,
                every case the 'dependency' relation requires, to a
                fixed point.
            [1] dict, (file, choice) -> str, the target that required
                an implied case -- the FIRST that required it, so the
                account does not depend on the order of a set.

    A required target the directory does not offer adds nothing: the
    case naming it already carries '[MISDEP]' (R-35).
    """
    dependency_db = app_set.directory_spec.dependency or {}
    present_set   = {(case.source_file, case.choice) for case in case_list}
    result_list   = list(case_list)
    implied_db    = {}

    index = 0
    while index < len(result_list):
        case  = result_list[index]
        index += 1
        for target in _needed_targets(dependency_db, case):
            for pair in _pairs_of_target(target, app_set):
                if pair in present_set: continue
                required = _case_of_pair(pair, app_set)
                if required is None:    continue
                present_set.add(pair)
                implied_db[pair] = str(Target(case.source_file,
                                              case.choice))
                result_list.append(required)
    return result_list, implied_db


def _needed_targets(dependency_db, case):
    """
    YIELD: [0] Target  one target the case depends on -- those stated
                       for the call itself and those stated for its
                       file as a whole.
    """
    for key in (Target(case.source_file, case.choice),
                Target(case.source_file, None)):
        for target in dependency_db.get(key, ()):
            yield target


def _pairs_of_target(target, app_set):
    """
    YIELD: [0] tuple  one (file, choice) the target names -- every
                      choice of the file where it names no choice
                      (R-34); nothing where the directory does not
                      offer the file.
    """
    app = app_set.app_db.get(target.file)
    if app is None: return
    if target.choice is not None:
        if target.choice in app.choice_db:
            yield (target.file, target.choice)
        return
    for choice in _sorted_choices(app):
        yield (target.file, choice)


def _case_of_pair(pair, app_set):
    """
    RETURN: CTestCase, the case of that (file, choice) with its own
            declarations and its '[MISDEP]' marking / None, where the
            directory does not offer it.
    """
    from ..exploration.task_list import _case
    file, choice = pair
    app = app_set.app_db.get(file)
    if app is None or choice not in app.choice_db: return None
    return _case(app, choice, app_set)


def _sorted_choices(app):
    """RETURN: list, the app's choice names sorted; '[None]' for the
    choice-less application."""
    if None in app.choice_db: return [None]
    return sorted(app.choice_db)


def _ordering_links(app_set, name_of, case_list):
    """
    RETURN: [0] list[CPlanLink], one ORDERING link per (required,
                requiring) pair standing in the plan, in plan order.
            [1] list[CPlanLink], the links left out of [0] because they
                stand inside a dependency cycle.

    A link out of a [MISDEP] node stands only towards another: the
    dependant of an unsatisfiable case is itself unsatisfiable (R-35),
    and a link that would leave the closure is dropped rather than
    offered to a form that refuses it.
    """
    dependency_db = app_set.directory_spec.dependency or {}
    misdep_set    = {(case.source_file, case.choice)
                     for case in case_list if case.misdep_f}
    link_list     = []
    for case in case_list:
        target_name = name_of[(case.source_file, case.choice)]
        for target in _needed_targets(dependency_db, case):
            for pair in _pairs_of_target(target, app_set):
                source_name = name_of.get(pair)
                if source_name is None:                     continue
                if source_name == target_name:              continue
                if pair in misdep_set \
                   and (case.source_file, case.choice) not in misdep_set:
                    continue
                link = CPlanLink(E_LinkKind.ORDERING,
                                 source_name, target_name)
                if link not in link_list: link_list.append(link)
    kept_list = _without_cycle_links(link_list)
    return kept_list, [link for link in link_list if link not in kept_list]


def _without_cycle_links(link_list):
    """
    RETURN: list[CPlanLink], 'link_list' without the links that stand
            INSIDE a cycle -- both ends reach each other -- in the
            order given
            the list itself, where no cycle stands

    A CYCLE IS RESOLVED BEFORE THE PLAN EXISTS (R-35, R-33): its members
    are [MISDEP], none of them is ever dispatched (P-6), and a link
    between two of them orders nothing -- while the form refuses a plan
    that carries the cycle. The directory's failure names the cycle;
    the plan carries its members, marked, and what hangs on them.
    """
    after_db = {}
    for link in link_list:
        after_db.setdefault(link.source, set()).add(link.target)

    def reached_set(name):
        """RETURN: set[str], every node an ordering path leads to from 'name'."""
        seen, todo = set(), [name]
        while todo:
            for follower in after_db.get(todo.pop(), ()):
                if follower not in seen:
                    seen.add(follower)
                    todo.append(follower)
        return seen

    reach_db = {name: reached_set(name) for name in after_db}
    return [link for link in link_list
            if link.source not in reach_db.get(link.target, ())]


def _exclusion_sets(app_set, test_node_list):
    """
    RETURN: list[CExclusionSet], the directory's collision group,
            pruned to the members covering a TEST node of the plan --
            an empty list where fewer than two members remain, since a
            group of one constrains nothing.

    'DirectorySpec.collision' is ONE group of targets; the plan's form
    carries several, and a directory stating several is exploration's
    affair, not determination's.
    """
    member_list = [str(member)
                   for member in (app_set.directory_spec.collision or ())]
    kept = [member for member in member_list
            if any(_covers_f(member, node) for node in test_node_list)]
    if len(kept) < 2: return []
    return [CExclusionSet(tuple(kept))]


#  The subjects that are no file of the directory ('output').
_STREAM_NAME_SET = frozenset(("<stdout>", "stdout", "<stderr>", "stderr"))


def _output_exclusion_sets(test_node_list):
    """
    RETURN: list[CExclusionSet], one set per EXTRA OUTPUT FILE that two or
            more TEST nodes of the directory write ('output: [ ...,
            "result.json" ]'), its members those nodes by their calls, the
            sets in the order of the files' names; empty where every file
            has one writer.

    TWO CASES THAT WRITE ONE FILE MAY NOT RUN AT ONCE: each would read
    back what the other wrote, or nothing. MEASURED before (main 62441451;
    the list of errors, D-128): two choices of one test with 'output:
    ["<stdout>", "result.json"]' under '--jobs=2' -- one of them
    'no-output [FAIL]', a different one from run to run; '--jobs=1' both
    ok. hwut knows the name from the header, so it keeps them apart; the
    author states nothing.
    """
    writer_db = {}
    for node in test_node_list:
        parameters = getattr(node.payload, "parameters", None)
        for name in getattr(parameters, "output", None) or ():
            if name in _STREAM_NAME_SET: continue
            writer_db.setdefault(name, []).append(node.name())
    return [CExclusionSet(tuple(name_list))
            for _, name_list in sorted(writer_db.items())
            if len(name_list) >= 2]


def _covers_f(member, node):
    """
    RETURN: bool, True where the target text 'member' names the TEST
            node -- by its call, or by its file alone.
    """
    return member == node.name() or member == node.file
