"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.plan' COMMAND LINE -- what the framework INTENDS. It
         asks the ORCHESTRATOR for the plan 'hwut.run' would run on the
         tree below the directory, under the wish, and DRAWS it as a
         tree (ruled 2026-12-10, plan/50 P-3: "let 'hwut.plan' draw what
         the orchestrator produces in a pretty tree like manner"):

             RUN PLAN: 5 task(s) in 2 directory(ies); strategy ...
                 tool hwut-dev  check -> setup -> launch 1 -> shutdown 1
                 a/TEST
                 +--- on_entry
                 +--- build[make test-a]
                 |    +--- test-a one
                 |    '--- test-a two
                 '--- test-b.sh  (one process)
                      +--- x
                      '--- y

         Each directory in the order the run would start its first
         task, its tasks in the order the run would start them; a task
         stands under the build or deploy that supports it; the choices
         of a living application stand under it, one process.

    hwut.plan                   the plan of everything the tree below
                                the directory offers
    <hosts file>                the plan over the hosts that the file
                                states, as 'hwut.run <hosts file>' takes it
    --runners=<name>:<n>        the plan over n hosts that no file names, all
                                alike, '<name>-1' to '<name>-n' (spec/88
                                3.1)
    --json=<file>               THE PLAN FILE, written and nothing drawn
                                (spec/88 3.6): for every host what it has to
                                do ('lib/plan_file.py'). Nothing is started.
    --durations=<file>          with '--json': the whole report of an earlier
                                run; the cut weighs by what its cases took
                                (spec/88 3.11). More than once: the first that
                                knows a case says it (3.14)
    --tree, --tree=json         the tree, drawn or as data; without either
                                it is drawn
    <the wish>                  which cases are wanted; the keywords
                                and their meaning stand in
                                'plan/wish.py', spliced into --help
    --directory=<path>          where to read; the current one else
    --deterministic             the order of '--strategy=linear', the
                                tree's alone (as 'hwut.run' takes it)
    --help                      this text

A <point> is a span ('90s', '2h', '7d') or an anchor ('today',
'yesterday', 'last-week', 'last-month', a weekday, a month), reckoned
in UTC. Keywords of different kinds are AND'ed.

Faults print first; the plan of what stands follows all the same, since
a directory with one broken header still has a plan for the rest. The
Bookkeeper is made here and handed down, and only where the wish asks
the base.
______________________________________________________________________________
"""
import json
import os
import sys
from hwut.auxiliary.terminal import is_terminal

from .lib      import hosts_word, plan_file
from .lib.face import write_refusal
from ..engine.orchestrator.exploration.hosts_conf import HostsRefused
from ..engine.orchestrator.exploration.task_list import SelectionError
from .lib.labels import view_at
from .lib.labels._file import LabelFileError
from   hwut.engine.orchestrator.exploration.tree_explorer \
                                                    import (RootConfMissing,
                                                  path_from_root_conf)
from ..engine.orchestrator.plan.wish import (HELP as WISH_HELP,
                                                               WishError,
                                                               parse_wish,
                                                               with_targets)
from   ._exit                                          import E_ExitCode
from   ._target                                        import entered
from .lib.cmdline import (face_parser, usage_of,
                                        parse_or_refuse)
from .lib.face import Refused, Fault, answered
from ..engine.orchestrator.plan.wish import LOCAL_PLATFORM, Wish
from ..engine.orchestrator.plan.form import E_LinkKind, E_Provenance
from   dataclasses import dataclass, field, replace


#  THE STANDARD READER (E-84).
PARSER = face_parser("hwut.plan",
                     "Print the plan the wish determines, never run it.",
                     word_help="a test, a test and a choice, a file glob "
                               "and a choice glob",
                     word_metavar="[<file-glob> [choice-glob]...]")
PARSER.add_argument("--directory", default=None,
                    help="the directory to read; the current one else")
PARSER.add_argument("--deterministic", action="store_true",
                    help="the order of '--strategy=linear'")
PARSER.add_argument("--runners", default=None, metavar="name>:<n",
                    help="the hosts of the run, where no hosts file names "
                         "them")
PARSER.add_argument("--json", default=None, metavar="file",
                    help="write the plan of every host into this file; draw "
                         "nothing")
PARSER.add_argument("--durations", default=None, metavar="file",
                    action="append",
                    help="the whole report of an earlier run: the cut "
                         "weighs by what its cases took")
#  '--tree[=json]': its value stands behind '=' alone and is read before the
#  parser ('_tree_word_of'); here it is named, for usage and completion.
PARSER.add_argument("--tree", nargs="?", const=None, default=None,
                    metavar="json",
                    help="the tree of the plan: drawn, or as data")
ARG_DB = {"--directory": True, "--deterministic": False, "--json": True,
          "--durations": True}
USAGE  = usage_of(PARSER, ARG_DB)

HELP = """hwut.plan -- the RUN PLAN 'hwut.run' would run, drawn as a tree

    hwut.plan           the plan of everything the tree below the
                        directory offers: per directory its tasks in the
                        order the run would start them, each under the
                        build or deploy that supports it, a living
                        application's choices under it (one process);
                        the steps of a launched tool on one line; the exclusion
                        sets
    --deterministic     the order of '--strategy=linear': the tree's
    hwut.plan <hosts file>
                        the same over the hosts that the file states: what
                        another host runs is outside this plan
    hwut.plan --tree    the same: it draws; '--tree=json' gives the tree as
                        data
    hwut.plan <hosts file> --json=<file>
                        THE PLAN FILE: every case that another host runs
                        goes to one host that provides its tools -- a test
                        application with all that 'dependency' ties to it
                        stays together; the largest first, to the host with
                        the fewest. In <file>:
                            "hosts"     under the name of each host that has
                                        a case, THE PLAN OF ITS SHARE: its
                                        cases, their order, what ties them,
                                        and the toolboxes they need. A
                                        workflow loops over these names
                            "here"      the share of this host, where the
                                        hosts file gives it one
                            "no_place"  the cases that no host may take,
                                        each with its reason
                            "refused"   the cases that run nowhere, each
                                        with its reason: no GOOD file stands
                        A host operates what stands under its name and
                        selects nothing ('hwut.run.remote_agent --plan');
                        'hwut.run --plan' books what they report. Nothing is
                        started and nothing is drawn. Put <file> OUTSIDE THE
                        TREE: written into it, it is a change of the tree,
                        and no report is booked on that
    hwut.plan --runners=<name>:<n> --json=<file>
                        the same without a hosts file: n hosts, all alike,
                        '<name>-1' to '<name>-<n>', each with every tool of
                        'HWUT_ROOT/toolbox.conf'. EVERY case goes to one of
                        them, one that needs no tool too
    ... --durations=<file>
                        beside '--json': THE CUT WEIGHS BY TIME. <file> is the
                        whole report of an earlier run ('hwut.run
                        --whole-report'): a case weighs what it took there,
                        one that was not measured the mean of the others, and
                        a build weighs on every host that makes it. A test
                        heavier than an even share is divided among its
                        choices, where nothing ties them ('dependency',
                        'interactive'). Without it, and where the file
                        does not stand or does not read, which a NOTE says,
                        the number of cases decides. No verdict hangs on it.
                        NAMED MORE THAN ONCE: of a case that several files
                        know, the first one says what it took. What
                        'hwut.run.indirect' sends along is read as well

""" + WISH_HELP + """

    Keywords of different kinds are AND'ed. '--fail' beside '--pass'
    is refused. A wish matching nothing yields an empty plan and a
    report; the exit status is 3.

A <point> is a SPAN back from now -- a number and one of 's', 'm',
'h', 'd', as in '90s', '2h', '7d' -- or an ANCHOR, reckoned in UTC:
    today, yesterday            that day, 00:00
    last-week                   Monday of the week before, 00:00
    last-month                  the 1st of the month before, 00:00
    monday .. sunday            the most recent such day, 00:00
    january .. december         the 1st of the most recent such month

OTHER
    --directory=<path>  the directory to read; the current one else
    --deterministic     the order of '--strategy=linear' 
    --help              this text

The plan is printed, never read back: to replay is to re-determine,
and determination is deterministic. Cases required by a selected case
enter by implication, marked '<= required by <target>'. A case whose
dependencies cannot be met carries '[MISDEP]': it is selected,
reported as failure, and does not run. A link that stands inside a
dependency cycle is listed and carries '[CYCLE]': it orders nothing.
A test for which a tool is launched says 'on <tool>'.
On a terminal both tags stand on the failure's red.

The configuration the framework READ is the service 'hwut.config.show'.

EXIT STATUS (the face's own, intend/55 o-6)
    0    the plan was drawn -- whatever faults and refusals it shows; the
         plan file was written
    2    the command line cannot be read, or the wish names what the
         directory does not offer; '--json' without a hosts file or
         '--runners', or over a file that is no plan file
    3    the command line reads, and asks for nothing: the wish
         selects no test case; no case is another host's
    4    '--json': written, and a case has no place ("no_place")"""


@dataclass(frozen=True)
class Row:
    """One line of the drawn plan (E-101): its directory, the glyphs
    before it, the task's name and kind, and its tags."""
    directory:   str
    prefix:      str
    name:        str
    kind:        str
    misdep_f:    bool = False
    implied_by:  str | None = None
    platform:    str | None = None
    note:        str = ""
    after_tuple: tuple = ()     # the tasks it waits for (a dependency)


@dataclass(frozen=True)
class Link:
    """One link: its two ends and the arrow between them."""
    source: str
    arrow:  str
    target: str
    cycle_f: bool = False       # stands inside a dependency cycle


@dataclass(frozen=True)
class Request:
    """WHAT WAS ASKED of 'hwut.plan' (E-101): where to look, and the
    wish that narrows it -- ONE nested record, not its keywords spelled
    out again. 'Wish' is frozen and holds nothing but plain fields, so a
    record made of it stays plain ('record_check' walks into it)."""
    directory: str  = "."
    wish:      Wish = field(default_factory=Wish)
    deterministic_f: bool = False
    json:      str | None = None    # where the plan file is written; None:
                                    # the tree is shown


@dataclass(frozen=True)
class Result:
    """WHAT HAPPENED: the wish as it reads, what was reported, what was
    refused, and the plan -- drawn rows, platform steps, cycle links,
    exclusion sets."""
    wish_text:      str = ""
    strategy:       str = ""
    report_tuple:   tuple = ()
    refused_tuple:  tuple = ()      # (name, reason)
    fault_tuple:    tuple = ()      # the faults, as text
    warning_tuple:  tuple = ()      # E-21: a glob the silence swallowed
    note_tuple:     tuple = ()      # a directory not run here, said
    step_tuple:     tuple = ()      # (platform, 'check -> setup ...')
    row_tuple:      tuple = ()      # of Row
    task_n:         int = 0
    directory_n:    int = 0
    cycle_tuple:    tuple = ()      # of Link
    exclusion_tuple:tuple = ()      # of (directory, tuple[str])
    test_n:         int = 0
    fault_f:        bool = False


@dataclass(frozen=True)
class Cut:
    """THE CUT OF A RUN AMONG ITS HOSTS (spec/63 D-42, D-43; spec/88 3.6):
    'path', the plan file it is written to; 'share_tuple', per host a
    CShareText: the toolboxes it has to provide, THE PLAN OF ITS SHARE, what a
    wire would bring it beside that; 'no_place_tuple' and 'refused_tuple',
    the cases that no host may take and those that run nowhere, each
    ((test, choice), reason), the test from the directory asked about;
    'here_n', the cases that this host runs without having a share of
    them; 'weight', where the cut went by durations, a CWeight; 'directory',
    where it was asked for, below the top of the project, None: the top."""
    path:           str
    directory:      str | None = None
    share_tuple:    tuple = ()
    no_place_tuple: tuple = ()
    refused_tuple:  tuple = ()
    here_n:         int   = 0
    weight:         object | None = None
    fault_tuple:    tuple = ()
    warning_tuple:  tuple = ()


@dataclass(frozen=True)
class CWeight:
    """What the cut by durations expects, in milliseconds: 'host_db', per host
    the sum of its share; 'known_n', how many of the 'case_n' cases were
    measured; 'heavy_tuple', the test applications that take longer than the
    hosts do on average, each (its path, what it takes, among how many
    hosts it is divided, or why it is not)."""
    host_db:     dict
    known_n:     int
    case_n:      int
    heavy_tuple: tuple


def request_of(wish, directory, deterministic_f=False, json=None):
    """RETURN: Request, a Wish, a directory, the order and where the plan file
    is written, as asked."""
    return Request(directory=directory, wish=wish,
                   deterministic_f=deterministic_f, json=json)


def wish_of(request):
    """RETURN: Wish, the one the request carries."""
    return request.wish


def do(request):
    """
    RETURN: Result, the run plan the ORCHESTRATOR makes of the request --
            what 'hwut.run' would run on the tree below the directory --
            as rows of a tree; the wish as it reads, what was reported,
            refused and found faulty.

    RAISES: Refused, where no root conf stands above the directory, the
            wish names what the tree does not hold, or the run would be
            refused before it begins (a platform missing, a tool no
            platform offers); Fault, where a label file cannot be read.

    IT NEVER PRINTS (E-101), and it RUNS NOTHING: the platforms are
    checked, as 'hwut.run' checks them before its run, never set up.
    """
    from ..engine.orchestrator.plan.form import E_TaskKind
    from ..engine.orchestrator.run.orchestrate import (orchestrate,
                                                       plan_made_of)
    from ..engine.orchestrator.run.strategy import (DEFAULT_STRATEGY,
                                                    E_RunStrategy)
    directory = request.directory or "."
    wish      = wish_of(request)
    try:
        label_view = view_at(directory)
    except LabelFileError as error:
        raise Fault("FAULT: %s" % error) from error
    except RootConfMissing as error:
        raise Refused("REFUSED: %s" % error) from error
    try:
        tree_plan = orchestrate(directory, wish, label_view=label_view)
    except (RootConfMissing, SelectionError) as error:
        raise Refused("REFUSED: %s" % error) from error
    strategy = E_RunStrategy.LINEAR if request.deterministic_f \
               else DEFAULT_STRATEGY
    plan = plan_made_of(tree_plan, strategy)
    rank_of = {node.key(): node.rank for node in plan}
    #  THE PLATFORMS' STEPS, one line each, in the order they rank.
    step_db = {}
    for node in sorted((n for n in plan if n.directory is None
                        and n.kind is not E_TaskKind.PHONY),
                       key=lambda n: n.rank):
        word = node.kind.name.lower()
        if node.instance is not None: word += " %i" % node.instance
        step_db.setdefault(node.platform, []).append(word)
    #  THE DIRECTORIES, in the order their first task would start.
    node_db = {}
    for node in plan:
        if node.directory is not None:
            node_db.setdefault(node.directory, []).append(node)
    parent_db = {}
    for link in plan.link_tuple:
        if link.kind is not E_LinkKind.SUPPORTS: continue
        source, target = link.source, link.target
        if not isinstance(source, tuple) or not isinstance(target, tuple):
            continue
        if source[0] != target[0]: continue
        known = parent_db.get(target)
        if known is None or rank_of.get(source, 0) < rank_of.get(known, 0):
            parent_db[target] = source
    #  A DEPENDENCY OF THE DIRECTORY'S OWN (its plan's ORDERING links, not
    #  the strategy's): the test says what it waits for.
    after_db = {}
    for entry in tree_plan:
        for link in entry.plan.link_tuple:
            if link.kind is E_LinkKind.ORDERING:
                after_db.setdefault((entry.directory, str(link.target)),
                                    []).append(str(link.source))
    row_list, test_n = [], 0
    for name in sorted(node_db, key=lambda d: min(n.rank
                                                  for n in node_db[d])):
        node_list = sorted(node_db[name], key=lambda n: n.rank)
        test_n   += sum(1 for n in node_list if n.kind is E_TaskKind.TEST)
        row_list.append(Row(name, "", "", "DIRECTORY"))
        child_db = {}
        for node in node_list:
            child_db.setdefault(parent_db.get(node.key()), []).append(node)
        row_list.extend(_drawn(child_db, None, "", name, after_db))
    cycle_list, exclusion_list = [], []
    for entry in tree_plan:
        for link in getattr(entry.plan, "cycle_link_tuple", ()):
            cycle_list.append(Link(_where(entry.directory, link.source),
                                   "->", str(link.target), cycle_f=True))
        for exclusion in entry.plan.exclusion_tuple:
            exclusion_list.append((entry.directory,
                                   tuple(exclusion.member_tuple)))
    return Result(
        wish_text      = str(wish),
        strategy       = strategy.value,
        report_tuple   = tuple(_where(entry.directory, r)
                               for entry in tree_plan
                               for r in entry.report_tuple),
        refused_tuple  = tuple((_where(entry.directory, n), str(r))
                               for entry in tree_plan
                               for n, r in entry.refused_tuple),
        fault_tuple    = tuple(str(f) for f in tree_plan.fault_tuple)
                         + tuple(str(f) for entry in tree_plan
                                 for f in entry.fault_tuple),
        warning_tuple  = tuple(tree_plan.warning_tuple),
        note_tuple     = tuple(d.text for d in tree_plan.not_run_tuple),
        step_tuple     = tuple((name, " -> ".join(word_list))
                               for name, word_list in step_db.items()),
        row_tuple      = tuple(row_list),
        task_n         = sum(len(v) for v in node_db.values()),
        directory_n    = len(node_db),
        cycle_tuple    = tuple(cycle_list),
        exclusion_tuple= tuple(exclusion_list),
        test_n         = test_n,
        fault_f        = bool(tree_plan.fault_tuple)
                         or any(entry.fault_tuple for entry in tree_plan))


def do_cut(request):
    """
    RETURN: Cut, the one that the ORCHESTRATOR makes of the request: what
            'hwut.run' with these hosts hands to each of them
            ('plan/share.py').

    RAISES: Refused and Fault, as 'do'. IT NEVER PRINTS AND WRITES NO FILE.
    """
    from ..engine.orchestrator.plan           import plan_data
    from ..engine.orchestrator.plan.form      import E_TaskKind
    from ..engine.orchestrator.plan.place     import CNoPlaceText
    from ..engine.orchestrator.run.orchestrate import (orchestrate,
                                                       plan_made_of)
    from ..engine.orchestrator.run.strategy   import (DEFAULT_STRATEGY,
                                                      E_RunStrategy)
    directory = request.directory or "."
    wish      = wish_of(request)
    strategy  = E_RunStrategy.LINEAR if request.deterministic_f \
                else DEFAULT_STRATEGY
    try:
        tree_plan = orchestrate(directory, wish,
                                label_view=view_at(directory))
    except LabelFileError as error:
        raise Fault("FAULT: %s" % error) from error
    except (RootConfMissing, SelectionError) as error:
        raise Refused("REFUSED: %s" % error) from error

    durations = None if wish.hosts is None else wish.hosts.durations

    def share_text_of(share):
        """RETURN: CShareText, 'share' with its plan, made here for its
        host."""
        plan_text = None if not share.case_tuple else json.dumps(
            plan_data.data_of(plan_made_of(
                tree_plan.host_plan_of(share.host, share.case_tuple),
                strategy, durations)), sort_keys=True)
        return plan_file.CShareText(share.host, share.toolbox_tuple,
                                    len(share.case_tuple), plan_text,
                                    share.handed_db)

    def refused_tuple(no_place_f):
        """RETURN: tuple of ((test, choice), str), the cases without a place
        ('no_place_f'), or those refused for another reason."""
        return tuple((_case_of(entry.directory, str(name)), str(reason))
                     for entry in tree_plan
                     for name, reason in entry.refused_tuple
                     if isinstance(reason, CNoPlaceText) == no_place_f)

    return Cut(
        path           = request.json,
        directory      = path_from_root_conf(directory),
        share_tuple    = tuple(map(share_text_of, tree_plan.share_tuple)),
        no_place_tuple = refused_tuple(True),
        refused_tuple  = refused_tuple(False),
        #  WHAT IS THIS HOST'S WITHOUT A CUT: its plan holds its share too,
        #  where it stands behind another host of a list (spec/63 E-132).
        here_n         = sum(1 for entry in tree_plan for node in entry.plan
                             if node.kind is E_TaskKind.TEST)
                         - sum(len(share.case_tuple)
                               for share in tree_plan.share_tuple
                               if share.host == LOCAL_PLATFORM),
        weight         = _weight_of(tree_plan.share_tuple, durations),
        fault_tuple    = tuple(str(f) for f in tree_plan.fault_tuple)
                         + tuple(str(f) for entry in tree_plan
                                 for f in entry.fault_tuple),
        warning_tuple  = tuple(tree_plan.warning_tuple))


def _weight_of(share_tuple, durations):
    """RETURN: CWeight, what the cut 'share_tuple' expects by 'durations';
    None, where it knew none, or none of its cases."""
    case_list = [case for share in share_tuple for case in share.case_tuple]
    known_n   = 0 if durations is None \
                else sum(case in durations.case_db for case in case_list)
    if not known_n: return None
    weights, test_db = durations.weights(case_list), {}
    for case in case_list: test_db.setdefault(case[0], []).append(case)
    host_db = {share.host: weights.of(share.case_tuple)
               for share in share_tuple}
    mean    = sum(host_db.values()) / len(host_db)
    return CWeight(host_db, known_n, len(case_list), tuple(
        (test, weights.of(own_list), _division_said(
             sum(any(case[0] == test for case in share.case_tuple)
                 for share in share_tuple),
             len(own_list), weights.of_cases(own_list) > mean))
        for test, own_list in sorted(test_db.items())
        if weights.of(own_list) > mean))


def _division_said(host_n, case_n, cases_heavy_f):
    """RETURN: str, among how many hosts, 'host_n', a test of 'case_n' cases is
    divided; where it is one, why: 'cases_heavy_f', its cases alone are more
    than a share."""
    if host_n > 1: return "divided among %i hosts" % host_n
    return "on one host: %s" % ("one case" if case_n == 1 else
                                "its choices are tied" if cases_heavy_f else
                                "its build is what weighs")


def _case_of(directory, name):
    """RETURN: (str, str), the case that the directory 'directory' calls
    'name', "<test> <choice>" or "<test>": the test from the directory asked
    about, and its choice or None."""
    test, _, choice = name.partition(" ")
    return (os.path.normpath(os.path.join(directory, test)).replace(os.sep,
                                                                    "/"),
            choice or None)


def cut_written(cut, write):
    """
    RETURN: E_ExitCode. The 'cut' stands in its plan file; 'write' was told
            how many cases each host has.
            INCOMPLETE where a case has no place, EMPTY where no host has a
            case, FAULT where the file cannot be written, OK else.
    """
    for text in cut.fault_tuple + cut.warning_tuple: write(text)
    host_list = [share for share in cut.share_tuple
                 if share.case_n and share.host != LOCAL_PLATFORM]
    here      = next((share for share in cut.share_tuple
                      if share.case_n and share.host == LOCAL_PLATFORM), None)
    try:
        os.makedirs(os.path.dirname(os.path.abspath(cut.path)), exist_ok=True)
        with open(cut.path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(plan_file.text_of(host_list, here,
                                           cut.no_place_tuple,
                                           cut.refused_tuple,
                                           cut.directory))
    except OSError as error:
        write("FAULT: '%s' cannot be written: %s" % (cut.path,
                                                     error.strerror))
        return E_ExitCode.FAULT
    case_n = sum(share.case_n for share in cut.share_tuple)
    write("PLAN: %i case(s) for %i host(s) => %s"
          % (case_n, len(host_list) + (here is not None), cut.path))
    for share in cut.share_tuple:
        write("    %-12s %s"
              % (share.host, "no case" if not share.case_n else
                 ", ".join(("%i case(s)" % share.case_n,)
                           + _seconds_said(cut.weight, share.host)
                           + share.toolbox_tuple)))
    if cut.here_n:
        write("    %-12s %i case(s), in no share: this host runs them"
              % (LOCAL_PLATFORM, cut.here_n))
    for text, case_tuple in (("run nowhere, the run that books says them",
                              cut.refused_tuple),
                             ("have no place", cut.no_place_tuple)):
        if not case_tuple: continue
        (test, choice), reason = case_tuple[0]
        write("NOTE: %i case(s) %s: '%s'%s -- %s"
              % (len(case_tuple), text,
                 test if choice is None else "%s %s" % (test, choice),
                 ", ..." if len(case_tuple) > 1 else "", reason))
    if cut.weight is not None: write(_weight_said(cut.weight))
    if cut.no_place_tuple: return E_ExitCode.INCOMPLETE
    return E_ExitCode.OK if case_n else E_ExitCode.EMPTY


def _seconds_said(weight, host):
    """RETURN: tuple of str, what the share of 'host' takes by the CWeight
    'weight', "61 s of work"; empty, where the cut knew no duration."""
    return () if weight is None \
           else ("%.0f s of work" % (weight.host_db[host] / 1000.0),)


def _weight_said(weight):
    """RETURN: str, the NOTE of a cut by durations: how many cases were
    measured, and the tests that take longer than the shares do on average:
    among how many hosts each is divided, or that nothing divides it."""
    said = "NOTE: cut by the durations of %i of %i case(s)" \
           % (weight.known_n, weight.case_n)
    if not weight.heavy_tuple or len(weight.host_db) < 2: return said
    return "%s, a share %.0f s on average; %s" \
           % (said, sum(weight.host_db.values()) / len(weight.host_db)
                    / 1000.0,
              "; ".join("'%s', %.0f s, %s"
                        % (test, took / 1000.0, division)
                        for test, took, division in weight.heavy_tuple))


def _where(directory, text):
    """RETURN: str, 'text' -- a name, a report -- with its directory
    before it, '<directory>: <text>', unless the directory is the one
    asked about ('.')."""
    return str(text) if directory in (".", "") \
           else "%s: %s" % (directory, text)


def _drawn(child_db, parent, prefix, directory, after_db):
    """
    RETURN: list of Row, the tasks under 'parent' (None: the directory's
            top) and below them, each with the glyphs before it --
            '+--- ' for one with a sibling after it, "'--- " for the last,
            '|    ' or five blanks carried down. The choices of a LIVING
            application (one process, spec/49 W-4) stand under one row of
            their file.
    """
    from ..engine.orchestrator.plan.form import E_TaskKind
    item_list = []                      # (row name, kind, node or None, kids)
    for node in child_db.get(parent, ()):
        if node.kind is E_TaskKind.TEST and node.living_f \
           and node.choice is not None:
            if item_list and item_list[-1][2] is None \
               and item_list[-1][0] == node.file:
                item_list[-1][3].append(node)
                continue
            item_list.append((node.file, "TEST", None, [node]))
            continue
        item_list.append((node.name(), node.kind.name, node, None))
    row_list = []
    for index, (name, kind, node, member_list) in enumerate(item_list):
        last_f = index == len(item_list) - 1
        glyph  = "'--- " if last_f else "+--- "
        below  = prefix + ("     " if last_f else "|    ")
        if node is None:                            # one process
            platform = member_list[0].platform
            row_list.append(Row(directory, prefix + glyph, name, kind,
                                platform=platform
                                if platform not in (None, "local") else None,
                                note="one process"))
            for at, member in enumerate(member_list):
                end_f = at == len(member_list) - 1
                row_list.append(_row(member, directory, below
                                     + ("'--- " if end_f else "+--- "),
                                     member.choice, after_db))
            continue
        row_list.append(_row(node, directory, prefix + glyph, name,
                             after_db))
        row_list.extend(_drawn(child_db, node.key(), below, directory,
                               after_db))
    return row_list


def _row(node, directory, prefix, name, after_db):
    """RETURN: Row, the task 'node' drawn as 'name' after 'prefix', with
    the tasks of its directory it waits for ('after_db')."""
    platform = getattr(node, "platform", None)
    return Row(directory, prefix, name, node.kind.name,
               misdep_f   = bool(node.misdep_f),
               implied_by = node.implied_by
                            if node.provenance is E_Provenance.IMPLIED
                            else None,
               platform   = platform
                            if platform not in (None, "local") else None,
               after_tuple= tuple(after_db.get((directory, node.name()),
                                               ())))


def printed(result, write, ink=None):
    """RETURN: E_ExitCode. The page of 'hwut.plan', out of the record: the
               faults, the wish, the reports, the refusals, the notes,
               then the RUN PLAN drawn as a tree.

    'ink' paints the two failure tags, '[MISDEP]' and '[CYCLE]', as the
    run paints a failure's tag; None writes them plain.
    """
    tag = (lambda text: text) if ink is None else ink.tag_fail   # noqa: E731
    for text in result.fault_tuple:  write(text)
    for text in result.warning_tuple: write(text)
    write("WISH: %s" % result.wish_text)
    for report in result.report_tuple: write("REPORT: %s" % report)
    #  A CAP NOBODY CAN WATCH HERE FAILS THE CASE, not run (services
    #  E-159): the plan says so in the run's word.
    from ..engine.orchestrator.plan.confinement import uncapped_refusal_f
    for name, reason in result.refused_tuple:
        write("%s: %s -- %s" % ("UNCAPPED [FAIL]"
                                if uncapped_refusal_f(reason) else "REFUSED",
                                name, reason))
    for text in result.note_tuple: write("NOTE  %s" % text)
    write("RUN PLAN: %d task(s) in %d director%s; strategy %s"
          % (result.task_n, result.directory_n,
             "y" if result.directory_n == 1 else "ies", result.strategy))
    if not result.row_tuple and not result.step_tuple:
        write("    (none)")
    for platform, text in result.step_tuple:
        write("    tool %s   %s" % (platform, text))
    for row in result.row_tuple:
        if row.kind == "DIRECTORY":
            write("    %s" % row.directory)
            continue
        text = "%s%s" % (row.prefix, row.name)
        if row.note:                  text += "  (%s)" % row.note
        if row.platform:              text += "  on %s" % row.platform
        if row.after_tuple:
            text += "  after %s" % ", ".join(row.after_tuple)
        if row.misdep_f:              text += "  " + tag("[MISDEP]")
        if row.implied_by is not None:
            text += "  <= required by %s" % row.implied_by
        write("    %s" % text)
    for link in result.cycle_tuple:
        #  A LINK INSIDE A CYCLE IS SHOWN AND MARKED (ruled 2026-10-09):
        #  it orders nothing, and the reader must see why its ends are
        #  [MISDEP].
        write("    %s %s %s  %s" % (link.source, link.arrow, link.target,
                                    tag("[CYCLE]")))
    for directory, member_tuple in result.exclusion_tuple:
        write("    %s" % _where(directory, "exclusive { %s }"
                                           % ", ".join(member_tuple)))
    return _exit_of(result)


def _exit_of(result):
    """RETURN: E_ExitCode, the plan's own (intend/55 o-6): EMPTY where
    the wish selects no case, OK where it answered -- a fault or a
    refusal it found is in its answer, not in its exit."""
    if not result.test_n and not result.fault_f \
       and not result.refused_tuple:
        return E_ExitCode.EMPTY
    return E_ExitCode.OK


def printed_json(result, write):
    """RETURN: E_ExitCode, as 'printed'. The TREE as one structure
    ('--tree=json'; the envelope of intend/55 o-2): the record 'printed' draws from, field for field."""
    from dataclasses import asdict
    from .lib.machine import envelope, dumped
    from ..engine.orchestrator.plan.confinement import uncapped_refusal_f
    body = asdict(result)
    body["refused_tuple"] = [{"name": name, "reason": reason,
                              "uncapped": uncapped_refusal_f(reason)}
                             for name, reason in result.refused_tuple]
    write(dumped(envelope("hwut.plan", body)))
    return _exit_of(result)


def main(argv=None, write=None):
    """
    RETURN: E_ExitCode, the exit status (E-1): OK where the plan was
            drawn, its faults and refusals in it (intend/55 o-6),
            REFUSED where the command line cannot be read or the wish
            is refused, EMPTY where the wish selects no test case.

    'write' takes one line at a time; 'print' where none is given, so
    a test may capture the face without a process.
    """
    if write is None: write = print

    if argv is None: argv = sys.argv[1:]
    if "--help" in argv:
        from ._core import man_page
        write(man_page("hwut.plan", HELP, usage=USAGE))
        return E_ExitCode.OK

    refusal = _gone_word_refusal(argv)
    tree_word, argv = _tree_word_of(argv)
    if refusal is None and tree_word is None:
        refusal = "REFUSED: '--tree' draws the tree, '--tree=json' gives it " \
                  "as data; it takes no other word"
    if refusal is not None:
        write_refusal(write, refusal, USAGE)
        return E_ExitCode.REFUSED

    try:
        wish, rest_list = parse_wish(argv, cut_f=True)
    except WishError as error:
        write_refusal(write, "REFUSED: %s" % error, USAGE)
        return E_ExitCode.REFUSED

    arguments, completion_f = parse_or_refuse(PARSER, rest_list, write,
                                              ARG_DB)
    if completion_f:      return E_ExitCode.OK
    if arguments is None:
        write(USAGE)
        return E_ExitCode.REFUSED
    if tree_word and arguments.json is not None:
        write("REFUSED: '--tree' shows the plan, '--json=<file>' writes it "
              "for its hosts => one of the two")
        return E_ExitCode.REFUSED
    request = _request_said(arguments, wish, write)
    if request is None: return E_ExitCode.REFUSED
    if request.json is not None:
        return answered(do_cut, request, write, cut_written)
    #  THE COLOUR IS DECIDED ONCE, AT THE DOOR, by the gates every face
    #  asks ('word.colour_decision'): a terminal, and nothing against it.
    from ..engine.display.word import CInk, colour_decision
    ink = CInk(colour_decision(os.environ, write is print
                                           and is_terminal(sys.stdout)))
    return answered(do, request, write,
                    printed_json if tree_word == "json"
                    else lambda result, out: printed(result, out, ink))


def _gone_word_refusal(argv):
    """RETURN: str, why the command line 'argv' is refused, where it holds a
    word that 'hwut.plan' took once, with the line that takes its place;
    None, else."""
    for word in argv:
        name = word.partition("=")[0]
        if name == "--shares":
            return "REFUSED: '--shares' is gone: the cut stands in one file " \
                   "for all hosts => hwut.plan <hosts file> --json=<file>"
        if name == "--format":
            return "REFUSED: 'hwut.plan' takes no '--format' => " \
                   "--tree=json, the tree as data"
    return None


def _tree_word_of(argv):
    """RETURN: (str, list), what '--tree' asks for -- "" where it does not
    stand, "drawn", "json"; None where it asks for something else -- and
    'argv' without it."""
    word_list = [word for word in argv
                 if word.partition("=")[0] == "--tree"]
    rest_list = [word for word in argv if word not in word_list]
    if not word_list: return "", rest_list
    return {"--tree": "drawn", "--tree=json": "json"}.get(word_list[-1]), \
           rest_list


def _hosts_refusal(arguments, hosts_file):
    """RETURN: str, why the words that say the hosts of the run and where its
    plan file is written do not fit, before anything is read; None, where
    they do."""
    if hosts_file is not None and arguments.runners is not None:
        return "REFUSED: a hosts file and '--runners' both say the hosts of " \
               "the run => one of the two"
    if arguments.json is None and arguments.durations is not None:
        return "REFUSED: '--durations' stands with '--json': it weighs a " \
               "cut among hosts => --json=<file>"
    if arguments.json is None:
        return None if arguments.runners is None else \
               "REFUSED: '--runners' stands with '--json': all that runs is " \
               "on the runners => hwut.plan --runners=%s --json=<file>" \
               % arguments.runners
    if hosts_file is None and arguments.runners is None:
        return "REFUSED: '--json' writes the plans of the hosts of a run => " \
               "hwut.plan <hosts file> --json=%s, or hwut.plan " \
               "--runners=<name>:<n> --json=%s; '--tree=json' gives the " \
               "tree as data" % (arguments.json, arguments.json)
    if os.path.lexists(arguments.json) \
       and not plan_file.plan_file_f(arguments.json):
        return "REFUSED: '--json=%s': it stands and is no plan file => " \
               "another name" % arguments.json
    return None


def _request_said(arguments, wish, write):
    """RETURN: Request, what the parsed 'arguments' and the 'wish' ask for:
    the directory, the tests named by path entered, the hosts of a hosts
    file read; None, once 'write' was told why it is refused."""
    try:
        hosts_file, word_list = hosts_word.split(arguments.word)
        refusal = _hosts_refusal(arguments, hosts_file)
        if refusal is not None:
            write(refusal)
            return None
        #  A TEST NAMED BY PATH IS ENTERED ('services/_target.py', E-47).
        found = entered(word_list, arguments.directory or ".", write, USAGE)
        if found is None: return None
        directory, word_list = found
        wish = with_targets(wish, word_list)
        if hosts_file is not None:
            wish = replace(wish, hosts=hosts_word.read(hosts_file, directory))
        if arguments.runners is not None:
            wish = replace(wish, hosts=hosts_word.runners_said(
                                           arguments.runners, directory))
        if arguments.durations is not None:
            durations, note_tuple = hosts_word.durations_read(
                                        arguments.durations)
            for note in note_tuple: write(note)
            wish = replace(wish, hosts=replace(wish.hosts,
                                               durations=durations))
    except (HostsRefused, RootConfMissing) as refusal:
        write("REFUSED: %s" % refusal)
        return None
    return request_of(wish, directory, bool(arguments.deterministic),
                      arguments.json)


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ._exit import guarded
    sys.exit(guarded("hwut.plan", main, sys.argv[1:]))
