"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.run' COMMAND LINE -- the tree run made visible. It
         explores below the root, determines what the wish states,
         runs it through the real dispatcher, and renders the report
         stream live in the tier-1 plain console form (display/).

    hwut.run                    everything the tree offers
    --fail --pass --since=<point> --until=<point> --glob <target>
                                the selection wish, as in 'hwut.plan'
    --directory=<path>          the root to run below; the current
                                directory else
    --no-store                  the store knob: no subject recorded
    --timing                    keep the RUN'S CADENCE beside each
                                candidate: the delta time per line, in
                                seconds. An analyst aid, and what
                                'hwut.run.stability' reads
    --variant=<NS>.<NAME>[,...] the VARIANTS every configuration is
                                read for: '--variant=OPT.O3' applies
                                the sections '@OPT.O3 { ... }'. The
                                project declares them in
                                'HWUT_ROOT/setup.conf': 'variants
                                [ @OPT [ O0, O3 ] ]'. One name per
                                namespace; a name not declared is
                                refused
    --jobs=<n>                  the host-global bound on work standing
                                at once, across every directory; the
                                number of CPUs else
    --strategy=<word>           how the run's one plan is ordered:
                                big-chunk-first|b (the default): the
                                longest work this machine last measured
                                starts first, across every directory;
                                linear|l: one task at a time, directory
                                by directory in name order -- the order
                                depends on the tree alone
    --deterministic             '--strategy=linear'. FOR TESTS THAT
                                RECORD HWUT'S OWN OUTPUT
    --lenient=build[,deploy]    a broken build or deploy leaves its
                                cases NOT EXECUTED (unbooked, skipped,
                                exit 4) instead of booked failed
    --abort-on-first-fail       the first '[FAIL]' ends the run: what
                                runs is stopped, what waits is not
                                started, neither booked; exit 1
    --plan=<file>               the plan file of the run ('hwut.plan
                                --json=<file>'): the cut among its hosts
                                is read, not made again. Without a hosts
                                file it says the runners and the cases
    --reports=<directory>       with a '--plan' of runners: where they
                                left their reports. These are read and
                                booked here
    --whole-report=<file>       the whole run as one file beside the book:
                                its events, its records as they were
                                booked, what a red case printed, its
                                exit. Put it OUTSIDE THE TREE
    -v --verbose                every event as it arrives
    --plain                     the default rendering, statable
    --quiet                     the closing blocks alone
    --silent                    nothing on stdout; faults on stderr
    --colour / --no-colour      enforcement over the colour gates
    --help                      this text

EXIT STATUS (E-1, services/_exit.py):
    0  every test green, no fault met
    1  a test failed, or a fault was met
    2  the command line cannot be read
    3  the command line reads, and asks for nothing
    4  a platform failed and its cases were skipped, unbooked: the run
       is incomplete (wins over 1)

THE CLOSING NOTE names the revision the verdicts were recorded for:
'NOTE: verdicts for revision=<R>', '+changes' where the files differ from
it (intend/53 V-6). Under the first revision named by hand, 'LUCA' -- a
root no repository stands beside, as 'hwut.support' writes one -- it is
left out (intend/59 N-15); the verdicts are recorded under 'LUCA' all the
same.
______________________________________________________________________________
"""
import sys
#  A TAB IS ANSWERED BEFORE ANYTHING IS IMPORTED (services E-151): the
#  completer imports 'os' and 're' alone; the setup may import anything.
if __name__ == "__main__" and sys.argv[1:2] == ["--command-line-complete"]:
    from . import _complete
    sys.exit(_complete.main(sys.argv[2:]))
if __name__ == "__main__" and sys.argv[1:2] == ["--command-line-setup"]:
    from . import _complete_setup
    sys.exit(_complete_setup.main(sys.argv[2:]))

import argparse
import asyncio
import os
import sys
import time
from   contextlib import contextmanager
from   datetime import datetime, timezone
from   dataclasses import dataclass, field, replace
from hwut.auxiliary.shown_path import shown_path

from .lib.face import write_refusal
from .lib import preferences
from ..engine.display.console import (HELP as RENDERING_HELP,
                                                             RenderingError,
                                                             console_view,
                                                             parse_rendering)
from ..engine.display.console import USAGE_TOKEN_TUPLE \
                                                             as RENDERING_TOKEN_TUPLE
from ..engine.display.plain import E_Tier
from ..engine.orchestrator.exploration.task_list import SelectionError
from   hwut.engine.orchestrator.exploration.tree_explorer \
                                                    import (RootConfMissing,
                                                            path_from_root_conf,
                                                            root_conf_directory)
from   hwut.auxiliary import revision
from .lib.labels import view_at
from .lib.labels._file import LabelFileError
from ..engine.orchestrator.plan.bubble import configuration_refusal_f
from ..engine.orchestrator.plan.wish import (HELP as WISH_HELP,
                                                             PLATFORM_HELP,
                                                             PLATFORM_USAGE_TOKEN_TUPLE,
                                                             WishError,
                                                             parse_wish,
                                                             with_targets,
                                                             Wish)
from ..engine.orchestrator.run.dispatcher import test_run_dispatcher_factory
from ..auxiliary.command import (variants_selected, variants_idle_note,
                                 VariantRefused)
from ..engine.orchestrator.run.orchestrate import orchestrator
from ..engine.orchestrator.run.strategy import (
           DEFAULT_STRATEGY, E_RunStrategy, words_of, DETERMINISTIC_SPEC)
from ..engine.protocol.summary import fold
from ..engine.protocol.vocabulary import NOT_RENEWED
from   ._exit                                        import E_ExitCode
from   ._target                                      import entered
from .lib.face import Refused, Fault, FaceError
from .lib.wallflowers import wallflowers_writer
from .lib import hosts_word
from ..engine.orchestrator.exploration.hosts_conf import HostsRefused
from .lib.cmdline import (face_parser, usage_of,
                                                             parse_or_refuse)


#  THE STANDARD READER (E-84): the wish, then the rendering words, then
#  this parser. The VALUES of '--jobs' and '--strategy' are checked
#  below, in this face's own words.
PARSER = face_parser("hwut.run", "The tree run, rendered live.",
                     word_help="a test, a test and a choice, a file glob "
                               "and a choice glob",
                     word_metavar="[<file-glob> [choice-glob]...]",
                     shared_token_tuple=RENDERING_TOKEN_TUPLE
                                        + PLATFORM_USAGE_TOKEN_TUPLE)
PARSER.add_argument("--no-store", action="store_true")
PARSER.add_argument("--timing", action="store_true")
PARSER.add_argument("--jobs", default=None, metavar="n")
PARSER.add_argument("--strategy", default=None, metavar="name")
PARSER.add_argument("--deterministic", action="store_true")
PARSER.add_argument("--lenient", default=None, metavar="stage[,stage]")
PARSER.add_argument("--abort-on-first-fail", action="store_true")
PARSER.add_argument("--reports", default=None, metavar="directory")
PARSER.add_argument("--plan", default=None, metavar="file")
PARSER.add_argument("--whole-report", default=None, metavar="file")
PARSER.add_argument("--directory", default=None)
#  TAKEN, NOT ADVERTISED: what the usage line never named.
PARSER.add_argument("--force-run", action="store_true", help=argparse.SUPPRESS)
PARSER.add_argument("--variant", default="", help=argparse.SUPPRESS)
#  A WORD FOR A HWUT THAT READS ANOTHER (spec/42 section 5): the stream's
#  events, one line each ('engine/protocol/line.py'), not for a person.
PARSER.add_argument("--events", default=None, metavar="file",
                    help=argparse.SUPPRESS)
#  '--format text|json' (intend/55 o-2): read before the parser, named
#  in the usage.
PARSER.add_argument("--format", default="text", metavar="text|json")
ARG_DB = {"--directory": True, "--reports": True, "--plan": True,
          "--whole-report": True, "--format": ("text", "json")}
USAGE  = usage_of(PARSER, ARG_DB)

HELP = """hwut.run -- the tree run, rendered live

    hwut.run            runs everything the tree below the root
                        offers: per directory its frame, its builds,
                        its sessions, its tests
    hwut.run <hosts file> ...
                        the same, over the hosts that the file states: a
                        word that names a file with 'hosts { }' at its top.
                        A host says what it 'provides', paths of
                        'toolbox.conf': "dev.gcc" is that tool, "dev" every
                        tool in it. A case runs on a host that provides every
                        tool it needs; what no host provides does not run; a
                        case that needs none runs here. 'caps' at a host are
                        what a case gets there if it does not ask for more:
                        the larger counts. The book is written
                        here. A host holds the revision of this run, or
                        nothing runs there
    hwut.run --plan=<file> --reports=<directory>
                        A RUN CUT AMONG RUNNERS, for a plan of 'hwut.plan
                        --runners=<name>:<n> --json=<file>'. No runner is
                        started from here: each ran its share by
                        'hwut.run.remote_agent' and left
                        '<directory>/<runner>.report'. The plan says the
                        runners and THE CASES OF THE RUN: no selection
                        stands beside it, and no case runs here. This run
                        reads every report and BOOKS what they say. A report
                        of another hwut or another revision is not taken; a
                        runner that left none is said, its cases skipped,
                        exit 4. A case that several report is one line:
                        false beats true, and 'env' names them all.
                        The plan file and the reports stand OUTSIDE THE TREE:
                        in it they are a change of the tree, and nothing is
                        booked on that
    hwut.run <hosts file> --plan=<file>
                        the cut that 'hwut.plan <hosts file> --json=<file>'
                        made among these hosts is read, and not made again

""" + WISH_HELP + """

""" + PLATFORM_HELP + """

EXECUTION
    --directory=<path>  the root to run below; the current one else
    --no-store          the store knob: no subject is recorded under
                        'TMP/store/'. The verdict still enters THE
                        BOOK ('BOOK/book.csv'): what the
                        software IS is recorded whether or not what
                        it printed is kept
    --timing            keep the run's cadence beside each candidate
    --jobs=<n>          the host-global bound on work standing at
                        once, across every directory; the number of
                        CPUs where absent
    --format json       the run silent, then ONE structure on stdout
                        (intend/55 o-2): every case with its verdict,
                        reason, category, files; faults, refusals, the
                        counts and the exit -- 'hwut.about --format
                        json' lists the words
    --events <file>     ALSO write the report stream to that file, one
                        line per event, '<t>:<kind>:<content>' (the
                        event line, engine/protocol/line.py) -- what a
                        hwut that hands a directory to a platform reads
                        back (spec/42); not for a person
    --strategy=<word>   how the ONE plan of the run is ordered. Every
                        directory's work stands in that plan; a job
                        that comes free takes the admissible task of
                        lowest rank, whatever directory it belongs to.

                            big-chunk-first  b  the default. The
                                                application weighing
                                                most on this machine's
                                                last measurement first,
                                                its choices together;
                                                what nobody measured
                                                goes last. Directories
                                                interleave.
                            linear           l  ONE task at a time,
                                                whatever '--jobs' says:
                                                directory by directory
                                                in name order, name
                                                order inside. Reads no
                                                trace.

                        The words 'successor', 'parallel', 'bundled',
                        'longest-first', 'shortest-first',
                        'name-sorted', 'plan-order' and their
                        shorthands are retired and refused.

    --deterministic     exactly '--strategy=linear'. THE ORDER THEN
                        DEPENDS ON THE TREE ALONE -- not on
                        'hwut-traces.csv', not on the machine, not on
                        the day. Any test whose GOOD holds hwut's own
                        flow says this, or pipes the flow through a
                        '.pype' that sorts it; otherwise the nominal
                        records last week's timings (O-30).
    --lenient=build[,deploy]
                        a broken build or deploy leaves its cases NOT
                        EXECUTED: no line, no book row, counted as
                        'untested', one NOTE after RESULTS, exit 4.
                        Without it they are red and booked failed
                        ('build-failed', 'deploy-failed'), so that
                        '--fail' finds them. A platform's failure skips
                        its cases either way (spec/50 D-9).
    --abort-on-first-fail
                        FOR THE ONE WHO WANTS EVERYTHING GREEN: the
                        first task that ends '[FAIL]' -- a case, a
                        build, a deploy -- ends the run. hwut says so
                        where it happens and tries to stop every task
                        still running, with its processes; each closes
                        'END ... [UNTESTED]'. What waited is not started.
                        Neither is booked: they are counted as
                        'untested', one NOTE after RESULTS, exit 1. A
                        platform that was set up is still shut down. The
                        cases of a remote host run on to their end.

""" + RENDERING_HELP + """

EXIT STATUS
    0   every test green, no fault met
    1   a test failed, or a fault was met; the report still printed
    2   the command line cannot be read: unknown option, malformed
        wish, a directory that does not exist
    3   the command line reads, and asks for nothing: a wish that
        selects no test, a tree holding no test directory
    4   a platform failed -- its setup, its launch, or while the run
        ran -- and its cases were skipped, not booked: the run is
        incomplete; this wins over 1 (the NOTE after RESULTS names it)

OTHER
    --help              this text"""


#  How often the consumer wakes to offer the flow the clock. Short
#  enough that a held START appears promptly, long enough to cost
#  nothing.
TICK_SECONDS = 0.25


@dataclass(frozen=True)
class Execution:
    """WHAT GOVERNS THE RUN (E-101.b): record, concurrency, strategy,
    timing, and stability bypasses."""
    record:          bool | None = None
    worker_max_n:    int | None  = None
    strategy:        E_RunStrategy = DEFAULT_STRATEGY
    timing_f:        bool        = False
    despite_stain_f: bool        = False
    force_run_f:     bool        = False
    #  THE STAGES WHOSE FAILURE LEAVES ITS CASES NOT EXECUTED instead of
    #  booked FAILED (spec/50 D-9; plan/50 PF-4d): 'build', 'deploy'.
    lenient_tuple:   tuple       = ()
    #  THE FIRST FAILURE ENDS THE RUN ('--abort-on-first-fail', run O-70).
    abort_on_fail_f: bool        = False


@dataclass(frozen=True)
class Request:
    """WHAT WAS ASKED of 'hwut.run' (E-101): where to walk, the wish
    that narrows it, and the Execution that governs it -- TWO nested
    records, each the one definition of what it names. Both are frozen
    and hold nothing but plain fields, so the Request stays plain
    ('record_check' walks into them).

    A wish is a thing a Request MAY hold, not a thing every Request IS:
    'hwut.rename' and 'hwut.renovate' have none, and say so."""
    directory: str       = "."
    wish:      Wish      = field(default_factory=Wish)
    execution: Execution = field(default_factory=Execution)
    #  THE VARIANTS every configuration is read for ('--variant'), as said.
    variant:   str       = ""
    #  THE HOST THAT RUNS: 'local'; the name of another host, where it
    #  operates the plan that it was handed (D-12; 'handed_request_of') --
    #  its tools are probed there.
    here:      str       = "local"


@dataclass(frozen=True)
class Tally:
    """WHAT THE RUN CAME TO (E-102): the fold of its own event stream."""
    case_n:      int = 0
    fail_n:      int = 0
    fault_tuple: tuple = ()
    good_f:      bool | None = None
    empty_f:     bool = False
    #  REFUSED, NOT RUN (B-17): how many cases the run was asked for
    #  and said no to. A run that refused and ran nothing is REFUSED,
    #  never EMPTY -- 'nothing answered the wish' and 'what answered it
    #  may not run' are different news.
    refused_n:   int = 0
    #  AN ERROR OF THE CONFIGURATION (intend/80 o-9, ruled 2026-12-27): a
    #  refusal that says so, and a test file whose header does not read
    #  ('tree-done', 'unread_n'). The run went on and ends REFUSED all the
    #  same.
    configuration_n: int = 0
    #  A PLATFORM FAILED AND ITS CASES WERE SKIPPED (spec/50 D-9): the run
    #  is INCOMPLETE whatever else passed.
    incomplete_f: bool = False
    #  A DIRECTORY SAID THAT NO CASE OF IT ANSWERS THE WISH: the run does
    #  not say 'EMPTY' a second time (D-140).
    empty_said_f: bool = False
    #  OF THOSE, FOR WANT OF AN ENFORCEABLE CAP (exploration R-80): the
    #  run is REFUSED whatever else passed -- a suite may not read green
    #  while tests the author confined did not run.


class _NoFlow:
    """The renderer of a run nobody watches: every event accepted, none
    drawn. 'do' runs with this unless a face hands in its display."""

    def dispatch(self, item): pass
    def tail(self):           pass


def _label_hint(directory, wish, word_list):
    """
    RETURN: str,  the line to say where a run selected NOTHING and its
                  first bare word names a LABEL that stands -- what
                  the person probably meant, and how to say it.
            None, otherwise.

    A LABEL IS ASKED FOR BY NAME, never resolved out of a bare word
    (E-112): the hint SAYS so, it does not act. It costs the label
    file alone -- no walk, and nothing is re-run.
    """
    if not word_list or wish.label_spec is not None:
        return None
    word = word_list[0]
    if "/" in word or any(c in word for c in ("*", "?", "[")):
        return None
    try:
        view = view_at(directory)
    except (RootConfMissing, LabelFileError):
        return None
    if word not in view.defined:
        return None
    return ("NOTE: no test application answers '%s', but a LABEL of "
            "that name stands -- 'hwut.run -l %s'" % (word, word))


def _abort(write, message: str) -> E_ExitCode:
    """Writes a refusal and usage, returning the REFUSED state."""
    write_refusal(write, "REFUSED: %s" % message, USAGE)
    return E_ExitCode.REFUSED


@contextmanager
def optional_event_writer(event_path, event_sink, write_error):
    """
    RETURN: (context manager) callable or None -- 'event_sink' where no
            '--events' file is named; else a sink that writes each event
            as its line into that file, flushed at once, the time
            counted from the stream's 'tree-begun', and passes it on to
            'event_sink' where one stands. A file that cannot be opened
            is a FAULT said once; the run goes on without it.
    """
    if not event_path:
        yield event_sink
        return
    from ..engine.protocol.line import line_of
    try:
        handle = open(event_path, "w", encoding="utf-8", newline="\n")
    except OSError as error:
        write_error("FAULT: the event file '%s' cannot be written (%s); "
                    "the run goes on without it" % (event_path, error))
        yield event_sink
        return
    origin = {}

    def sink(item):
        """RETURN: None. 'item' written as one line, then passed on."""
        if isinstance(item, dict) and "kind" in item:
            if item["kind"] == "tree-begun": origin["when"] = item["when"]
            print(line_of(item, origin.get("when", item.get("when"))),
                  file=handle, flush=True)
        if event_sink is not None: event_sink(item)

    try:
        yield sink
    finally:
        handle.close()


@contextmanager
def optional_log_writer(log_path: str, write_error):
    """THE LOG IS THE FACE'S FILE (O-24), opened and closed reliably.
    A log that cannot be opened is a fault about the log, not a reason
    to lose the run: the flow goes on without it."""
    if not log_path:
        yield None
        return
    try:
        with open(log_path, "w", encoding="utf-8", newline="\n") as log_file:
            yield lambda line: print(line, file=log_file)
    except OSError as error:
        write_error("FAULT: the log '%s' cannot be written (%s); "
                    "the run goes on without it" % (log_path, error))
        yield None


def far_db_of(request):
    """
    RETURN: dict, what another host is told with its plan (intend/82 H-2):
            under 'run', what governs the run as 'request' has it -- plain
            data, as JSON holds it -- without what holds on this host alone
            (its jobs, its strategy: the plan carries the order) and without
            anything of the selection: the plan carries the cases.
            'handed_request_of' reads it back.
    """
    execution, wish = request.execution, request.wish
    return {"run": {
        "variant":             request.variant,
        "record":              execution.record,
        "timing":              execution.timing_f,
        "despite_stain":       execution.despite_stain_f,
        "force_run":           execution.force_run_f,
        "lenient":             list(execution.lenient_tuple),
        "abort_on_first_fail": execution.abort_on_fail_f,
        #  WHERE, NOT WHAT (the wish's words that state nothing of what
        #  is wanted): the host places its cases as they were placed here.
        "no_bubbles":          wish.no_bubbles_f,
        "ignored_caps":        list(wish.ignored_cap_tuple)}}


def handed_request_of(order, here):
    """
    RETURN: Request, what the host 'here' is asked with the order 'plan.run'
            'order' (a dict, as it came over the wire or out of a share
            file): no selection -- its plan says the cases --, the hosts as
            it was handed them, and what governs the run ('far_db_of').
            The run walks from the working directory.
    """
    from ..engine.orchestrator.exploration.hosts_conf import handed
    from ..engine.orchestrator.exploration.configuration_tree import Caps
    run = order.get("run") or {}
    #  THE WISH THAT WISHES NOTHING, from its one reader: the plan says the
    #  cases.
    wish, _rest = parse_wish([], platform_f=True)
    wish = replace(wish,
                   no_bubbles_f      = bool(run.get("no_bubbles")),
                   ignored_cap_tuple = tuple(run.get("ignored_caps") or ()),
                   hosts = handed(here, order.get("provides") or (),
                                  Caps.of_data(order.get("caps") or {}),
                                  bool(order.get("toolless"))))
    return Request(
        directory = ".",
        wish      = wish,
        execution = Execution(
            record          = run.get("record"),
            worker_max_n    = run.get("jobs") or os.cpu_count() or 1,
            timing_f        = bool(run.get("timing")),
            despite_stain_f = bool(run.get("despite_stain")),
            force_run_f     = bool(run.get("force_run")),
            lenient_tuple   = tuple(run.get("lenient") or ()),
            abort_on_fail_f = bool(run.get("abort_on_first_fail"))),
        variant   = run.get("variant") or "",
        here      = here)


async def _drive(root, request: Request, flow, event_sink=None,
                 label_view=None, write=None, plan=None, record_sink=None,
                 booked_sink=None):
    """
    RETURN: list[dict], the whole report stream, rendered LIVE through
            'flow' as each event arrived; the closing 'None' consumed,
            not kept.

    Raises what determination raises -- 'orchestrator()' refuses
    BEFORE the first event.
    """
    exec_conf = request.execution
    queue = orchestrator(root, request.wish,
                         test_run_dispatcher_factory(
                             record          = exec_conf.record,
                             timing_f        = exec_conf.timing_f,
                             despite_stain_f = exec_conf.despite_stain_f,
                             force_run_f     = exec_conf.force_run_f),
                         worker_max_n = exec_conf.worker_max_n,
                         strategy        = exec_conf.strategy,
                         label_view      = label_view,
                         lenient_set     = frozenset(exec_conf.lenient_tuple),
                         abort_on_fail_f = exec_conf.abort_on_fail_f,
                         far_db          = far_db_of(request),
                         here            = request.here,
                         plan            = plan,
                         record_sink     = record_sink,
                         booked_sink     = booked_sink)
    event_list = []
    #  THE WAKE: a run that merely takes long emits no event, so a
    #  flow holding its START line back would never release it. The
    #  loop therefore wakes on its own and offers the flow the
    #  current instant; a flow that holds nothing does nothing with
    #  it.
    tick = getattr(flow, "on_tick", None)
    while True:
        if tick is None:
            item = await queue.get()
        else:
            try:
                item = await asyncio.wait_for(queue.get(),
                                              timeout=TICK_SECONDS)
            except asyncio.TimeoutError:
                tick(datetime.now(timezone.utc).isoformat())
                continue
        if item is None: return event_list
        event_list.append(item)
        if event_sink is not None: event_sink(item)
        flow.dispatch(item)


def do(request: Request, sink=None, flow=None, write=None, plan=None,
       record_sink=None, booked_sink=None):
    """
    RETURN: Tally, the fold of the run's own event stream (O-4).

    'plan' IS THE PLAN THAT THIS HOST WAS HANDED (a CTestPlan; intend/82
    H-2): it is operated, and nothing of 'request' selects. None: the run
    determines by the request's wish and makes its own.

    'record_sink', a callable '(directory, record)', TAKES THE RECORD OF
    EVERY CASE INSTEAD OF THE BOOK: the daemon of a remote host hands one in
    that sends it home, and this run books nothing. None: the run books.

    'booked_sink', a callable (dict), IS TOLD WHAT WAS BOOKED, as data
    ('run_book.py'): 'platform.record', 'case.output'.

    EVERY EVENT REACHES 'sink' AS IT HAPPENS (E-102) -- plain dicts, as
    'engine/protocol' writes them. 'flow' is a RENDERER a face hands in
    ('hwut.run' its console view); without one the run is silent, which
    is what a library caller wants.

    RAISES: Refused, where no root conf stands above the directory or
            the wish names what the tree does not hold; Fault, where a
            label file cannot be read.

    IT NEVER PRINTS. 'write' reaches the machinery that must say a word
    of its own (a build's own output); 'print' is never called here.
    """
    directory = request.directory or "."
    if not os.path.isdir(directory):
        raise Refused("REFUSED: the directory '%s' does not exist" % shown_path(directory))
    directory = os.path.abspath(directory)

    try:
        label_view = view_at(directory)
        #  THE REVISION, ONCE, BEFORE ANY TEST (intend/53 V-4, V-19): a
        #  root that cannot say it is refused, not run.
        revision.obtain(root_conf_directory(directory))
    except RootConfMissing as error:
        raise Refused("REFUSED: %s" % error) from error
    except revision.RevisionRefused as error:
        raise Refused(str(error)) from error
    except LabelFileError as error:
        raise Fault("FAULT: %s" % error) from error
    since = _now_text()
    try:
        event_list = asyncio.run(
            _drive(directory, request, 
                   flow if flow is not None else _NoFlow(), 
                   event_sink=sink, 
                   label_view=label_view, 
                   write=write if write is not None else (lambda line: None),
                   plan=plan, record_sink=record_sink,
                   booked_sink=booked_sink))
    except RootConfMissing as error:
        raise Refused("REFUSED: %s" % error) from error
    except SelectionError as error:
        raise Refused("REFUSED: %s" % error) from error
        
    if record_sink is None: _moved_within_marked(directory, since)
    return tally_of(event_list)


def tally_of(event_list):
    """RETURN: Tally, what the run came to whose whole stream is
    'event_list', events as dicts: the fold of it (O-4)."""
    summary = fold(event_list)
    fail_n  = summary.fail_n if summary.fail_n is not None else 0
    return Tally(case_n      = len(summary.verdict_db),
                 fail_n      = fail_n,
                 fault_tuple = tuple(str(f) for f in summary.fault_tuple),
                 good_f      = summary.good_f,
                 empty_f     = not summary.verdict_db,
                 refused_n   = len(summary.refused_db),
                 configuration_n = sum(
                     1 for text in summary.refused_db.values()
                     if configuration_refusal_f(text))
                     + sum(item.get("unread_n") or 0 for item in event_list
                           if isinstance(item, dict)
                           and item.get("kind") == "tree-done"),
                 empty_said_f = any(
                     isinstance(item, dict) and item.get("kind") == "report"
                     and "selection is empty" in str(item.get("text"))
                     for item in event_list),
                 incomplete_f = any(
                     (item.get("kind") == "platform-failed"
                      and item.get("step") != "shutdown"
                      and not item.get("taken_over")
                      and item.get("failure") != NOT_RENEWED)
                     or (item.get("kind") == "tree-done"
                         and item.get("unrun_n"))
                     for item in event_list))


def _now_text():
    """RETURN: str, this instant as a verdict's line says it."""
    from ..engine.bookkeeper.revision_record import now_text
    return now_text()


def _moved_within_marked(directory, since):
    """
    RETURN: int, the number of verdict lines given since 'since' in the tree
            of 'directory' that name '<revision>+changes' now, because the
            tree left its revision while the run went on: files differ, or
            the revision is another (intend/76 FS-2; the list of errors,
            D-123); 0 where it stands as the run found it. The closing
            NOTE says it ('revision.note_line_list').
    """
    from ..engine.bookkeeper import revision_record, roster
    root  = root_conf_directory(directory)
    found = revision.moved_within(root)
    if found is None: return 0
    return sum(revision_record.marked_changed(
                   test_directory,
                   revision_record.dir_name_of(test_directory, root),
                   found.revision, since)
               for test_directory in (roster.directory_of(root, entry)
                                      for entry in roster.entry_tuple(root)))


def exit_code_of(tally):
    """RETURN: E_ExitCode, what a run that came to 'tally' exits with
               (E-1) -- the one place the rule stands."""
    #  THE CONFIGURATION'S EXIT BEFORE ALL (intend/80 o-9, ruled
    #  2026-12-27, 08:04: "the run goes on and ends with the
    #  configuration's exit"): what the files say wrong is to be set right
    #  before anything of the run is read.
    if tally.configuration_n: return E_ExitCode.REFUSED
    #  INCOMPLETE FIRST (F-5): cases a failed platform left unrun outweigh
    #  every verdict of those that ran.
    if tally.incomplete_f: return E_ExitCode.INCOMPLETE
    if tally.fault_tuple or tally.good_f is False or tally.fail_n > 0 \
       or (tally.case_n and tally.good_f is None):
        return E_ExitCode.FAULT
    #  REFUSED BEFORE EMPTY (B-17, E-1): a run that ran nothing because
    #  every case it selected may not run was ASKED for something and
    #  said no. 'EMPTY' is for a wish nothing answered at all.
    if tally.empty_f and tally.refused_n: return E_ExitCode.REFUSED
    #  AN UNENFORCEABLE CAP is a failing case (E-159): FAULT, above.
    if tally.empty_f: return E_ExitCode.EMPTY
    return E_ExitCode.OK


def main(argv=None, write=None, write_error=None, event_sink=None,
         despite_stain_f=False, force_run_f=False):
    """
    RETURN: E_ExitCode, the exit status of the run (E-1): OK where
            every test stood and no fault was met, FAULT where one
            failed or one was met, REFUSED where the command line
            cannot be read, EMPTY where it reads and asks for nothing,
            SIGPIPE where the reader hung up.

    'write' takes one line at a time; 'print' where none is given, so
    a suite captures the face without a process -- a captured face is
    never a terminal, so its colour gate is shut unless '--colour'
    enforces. 'write_error' likewise, for the SILENT tier's faults;
    stderr where none is given.

    'despite_stain_f' runs a STAINED choice anyway -- 'hwut.run.stability'
    proving what it disqualified. No command line reaches it: a stain
    is answered by proof or by removal, never by asking again.

    'event_sink' takes each report event as it arrives, beside the
    rendering. THE STREAM IS THE RUN'S TRUTH (O-4) and whoever wants
    the whole folds it; this is the seam a FACE ABOVE THIS ONE folds
    at -- 'hwut.run.stability' does. None: nobody is listening.
    """
    captured_f = write is not None
    if write is None:
        #  A LINE IS OUT WHEN IT IS WRITTEN (intend/59 N-31): a reader of
        #  the stream -- a pipe, a file another process watches -- sees
        #  'START' as the case starts. MEASURED (windows-latest): stdout
        #  to a file held every line until the run ended; a second run
        #  waited for a 'START' that never came, and never met the lock.
        def write(line):
            print(line, flush=True)
    if write_error is None:
        def write_error(line):
            print(line, file=sys.stderr)
    try:
        return _main(argv, write, write_error, captured_f, event_sink,
                     despite_stain_f, force_run_f)
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return E_ExitCode.SIGPIPE


@dataclass(frozen=True)
class CPlaceSaid:
    """Where a run walks, and over which hosts, as the command line says."""
    directory:  str
    word_list:  list                   # the other bare words: tests, choices
    hosts_file: str | None = None      # the word that is a hosts file
    hosts:      object     = None      # CHosts, read; None: every toolbox here


def _place_said(arguments, write):
    """RETURN: CPlaceSaid of the parsed 'arguments'; None, once 'write' was
    told why they are refused."""
    try:
        hosts_file, word_list = hosts_word.split(arguments.word)
        #  A TEST NAMED BY PATH IS ENTERED ('services/_target.py', E-47).
        found = entered(word_list, arguments.directory or ".", write, USAGE)
        if found is None: return None
        directory, word_list = found
        if not os.path.isdir(directory):
            _abort(write, "the directory '%s' does not exist"
                          % shown_path(directory))
            return None
        hosts = None if hosts_file is None \
                else hosts_word.read(hosts_file, directory)
        hosts = hosts_word.with_plan(hosts, arguments.plan)
        #  THE PLAN SAYS WHERE IT WAS ASKED FOR: its cases are counted from
        #  there.
        directory = hosts_word.directory_of(arguments.plan, directory)
        return CPlaceSaid(directory, word_list, hosts_file,
                          hosts_word.with_reports(hosts, hosts_file,
                                                  arguments.reports))
    except (HostsRefused, RootConfMissing) as refusal:
        write("REFUSED: %s" % refusal)
        return None


def _main(argv, write, write_error, captured_f, event_sink=None,
          despite_stain_f=False, force_run_f=False):
    """
    RETURN: E_ExitCode -- 'main' without the pipe guard.
    """
    started_at = time.monotonic()   # the TOTAL counts from here
    if argv is None:
        argv = sys.argv[1:]
    if "--help" in argv:
        from ._core import man_page
        write(man_page("hwut.run", HELP, usage=USAGE))
        return E_ExitCode.OK

    if any(word.partition("=")[0] == "--shares" for word in argv):
        return _abort(write, "'--shares' is gone: the cut stands in one file "
                             "for all hosts => --plan=<file>, the file that "
                             "'hwut.plan <hosts file> --json=<file>' wrote")

    #  '--format json' (intend/55 o-2): the run silent, its events folded
    #  into one structure written at the end -- the answer on stdout.
    from .lib.machine import format_word_of, RunCollector, dumped
    format_word, argv = format_word_of(list(argv))
    if format_word is None:
        return _abort(write, "'--format' takes text or json")
    collector = None
    if format_word == "json":
        argv = list(argv) + ["--silent"]
        collector = RunCollector(event_sink)
        event_sink = collector

    parsed = _parsed(argv, write)
    if not isinstance(parsed, tuple): return parsed
    wish, rendering_wish, arguments = parsed
    asked = _request_said(arguments, wish, write, despite_stain_f,
                          force_run_f)
    if not isinstance(asked, tuple): return asked
    request, place = asked
    ran = _run_said(request, rendering_wish, arguments, write, write_error,
                    captured_f, event_sink, started_at)
    if not isinstance(ran, tuple): return ran
    tally, tier = ran
    directory = place.directory
    if tier is not E_Tier.SILENT:
        _said_after(tally, directory, wish, place.word_list, arguments, write)

    if collector is not None:
        revision_name = None
        if not tally.empty_f and arguments.no_store is not True:
            try:               revision_name = revision.read_name()
            except Exception:  revision_name = None   # noqa: BLE001
        write(dumped(collector.document(exit_code_of(tally),
                                        revision_name, directory)))
    return exit_code_of(tally)


def _parsed(argv, write):
    """
    RETURN: (Wish, the rendering wish, the parsed arguments) of the command
            line 'argv';
            E_ExitCode, where it ends here: REFUSED, once 'write' was told
            why, or OK after a completion.
    """
    try:
        wish, rest_list = parse_wish(argv, platform_f=True)
    except WishError as error:
        return _abort(write, str(error))

    try:
        rendering_wish, rest_list = parse_rendering(rest_list)
    except RenderingError as error:
        return _abort(write, str(error))

    arguments, completion_f = parse_or_refuse(PARSER, rest_list, write, ARG_DB)
    if completion_f:
        return E_ExitCode.OK
    if arguments is None:
        write(USAGE)
        return E_ExitCode.REFUSED
    return wish, rendering_wish, arguments


def _lenient_said(arguments, write):
    """
    RETURN: tuple of str, the stages that '--lenient=' names; none, where
            it does not stand;
            E_ExitCode.REFUSED, once 'write' was told what it takes.

    '--lenient=build,deploy' (spec/50 D-9; ruled 2026-12-08 (a)): a
    platform's failure skips by default; these two stages may.
    """
    if arguments.lenient is None: return ()
    lenient_tuple = tuple(word.strip()
                          for word in arguments.lenient.split(","))
    alien = [word for word in lenient_tuple
             if word not in ("build", "deploy")]
    if alien or not lenient_tuple:
        return _abort(write, "'--lenient=' takes 'build', 'deploy' or "
                      "'build,deploy', not '%s'" % arguments.lenient)
    return lenient_tuple


def _jobs_said(arguments, write):
    """
    RETURN: int, the jobs of the run: what '--jobs' says, the cores of this
            machine where it does not stand;
            E_ExitCode.REFUSED, once 'write' was told what it takes.
    """
    if arguments.jobs is None: return os.cpu_count() or 1
    if not arguments.jobs.isdigit() or int(arguments.jobs) < 1:
        return _abort(write, "'--jobs' takes a positive integer, not '%s'" % arguments.jobs)
    return int(arguments.jobs)


def _execution_said(arguments, write, despite_stain_f, force_run_f):
    """
    RETURN: Execution, what governs the run as 'arguments' say it;
            E_ExitCode.REFUSED, once 'write' was told which word is refused.

    '--deterministic' IS '--strategy=linear' (U-78); '--dbd', a third
    spelling, is gone (ruled 2026-12-10, plan/49 P-1). '--deterministic'
    beside '--strategy=' is refused: the one says 'I choose', the other
    'choose nothing that the tree does not state'.
    """
    strategy = DEFAULT_STRATEGY
    if arguments.deterministic and arguments.strategy is not None:
        return _abort(write, "'--deterministic' and '--strategy=' cannot "
                      "both stand: the first IS '--strategy=%s'"
                      % DETERMINISTIC_SPEC)
    if arguments.deterministic: arguments.strategy = DETERMINISTIC_SPEC
    lenient_tuple = _lenient_said(arguments, write)
    if isinstance(lenient_tuple, E_ExitCode): return lenient_tuple
    if arguments.strategy is not None:
        strategy, refusal = words_of(arguments.strategy)
        if refusal is not None: return _abort(write, refusal)
    worker_max_n = _jobs_said(arguments, write)
    if isinstance(worker_max_n, E_ExitCode): return worker_max_n
    return Execution(
        record          = False if arguments.no_store else None,
        worker_max_n    = worker_max_n,
        strategy        = strategy,
        timing_f        = arguments.timing,
        despite_stain_f = despite_stain_f,
        force_run_f     = force_run_f or arguments.force_run,
        lenient_tuple   = lenient_tuple,
        abort_on_fail_f = arguments.abort_on_first_fail)


def _request_said(arguments, wish, write, despite_stain_f, force_run_f):
    """
    RETURN: (Request, CPlaceSaid), what is asked of the run and where it
            walks, as 'arguments' and 'wish' say;
            E_ExitCode.REFUSED, once 'write' was told why.
    """
    execution = _execution_said(arguments, write, despite_stain_f,
                                force_run_f)
    if isinstance(execution, E_ExitCode): return execution

    place = _place_said(arguments, write)
    if place is None: return E_ExitCode.REFUSED

    #  THE VARIANTS FIRST: every reading from here on is made for them
    #  (intend/68) -- none, where none is named.
    try:
        variants_selected(arguments.variant, place.directory)
    except VariantRefused as refusal:
        return _abort(write, str(refusal))

    wish = with_targets(wish, place.word_list)
    #  THE PLAN SAYS THE CASES, where it says the hosts (spec/88 3.3): which
    #  hosts are wanted may be said beside it, which cases not.
    if place.hosts is not None and place.hosts.case_set is not None \
       and not replace(wish, host_tuple=(),
                       excluded_host_tuple=()).states_nothing_f():
        return _abort(write, "the plan file says the cases of the run: no "
                             "selection stands beside it => 'hwut.plan' "
                             "with that selection cuts another run")

    return Request(
        directory = place.directory,
        wish      = replace(wish, hosts=place.hosts),
        execution = execution,
        variant   = arguments.variant or ""
    ), place


def _run_said(request, rendering_wish, arguments, write, write_error,
              captured_f, event_sink, started_at):
    """
    RETURN: (the tally of the run, E_Tier of what it showed), 'request'
            run and shown as it went;
            the exit status of a face's error, where one ended it: said
            by 'write'. No tuple.
    """
    directory = request.directory
    whole = None if arguments.whole_report is None \
            else _whole_report(arguments.whole_report, directory, write)
    if isinstance(whole, E_ExitCode): return whole
    event_sink = _whole_told(whole, event_sink)

    with optional_log_writer(rendering_wish.log_path, write_error) as write_log, \
         optional_event_writer(arguments.events, event_sink,
                               write_error) as event_sink:
        flow = flow_of(rendering_wish, write, write_error, captured_f,
                       write_log, directory, started_at)
        try:
            tally = do(request, sink=event_sink, flow=flow, write=write,
                       booked_sink=None if whole is None else whole.booked)
        except FaceError as error:
            if whole is not None: whole.dropped()
            write(error.said)
            return error.code
        flow.tail()
    if whole is not None: whole.ended(exit_code_of(tally))
    return tally, flow.tier


def flow_of(rendering_wish, write, write_error, captured_f, write_log,
            directory, started_at):
    """RETURN: CPlainFlow, the display of a run of 'directory', as
    'rendering_wish' asks for it; 'captured_f': 'write' is no terminal.
    'hwut.run.indirect' shows by it too."""
    #  The face knows its own sink; display knows what a terminal is
    #  worth. Tier, ink and width are decided there, once.
    from hwut.auxiliary.terminal import is_terminal, ansi_enabled
    tty_f = (not captured_f) and is_terminal(sys.stdout)
    #  THE PROGRESS LINE ERASES WITH AN ESCAPE ('\x1b[K'), colour or
    #  none: a Windows console draws it once its virtual-terminal
    #  processing is on (intend/59 N-36).
    if tty_f: ansi_enabled()
    return console_view(rendering_wish, write, write_error, os.environ,
                        tty_f, write_log=write_log,
                        color_of=preferences.load().color,
                        write_wallflowers=wallflowers_writer(write_error),
                        root=directory, started_at=started_at,
                        here_name=path_from_root_conf(directory))


def _whole_report(path, directory, write):
    """RETURN: CWholeReport, the file 'path' open for the run of 'directory';
    E_ExitCode.REFUSED, once 'write' was told why it may not be written or the
    revision cannot be read."""
    from .lib.run import whole_report
    refusal = whole_report.refusal_of(path)
    if refusal is not None:
        write("REFUSED: %s" % refusal)
        return E_ExitCode.REFUSED
    try:
        found = revision.obtain(root_conf_directory(directory)).name()
    except (RootConfMissing, revision.RevisionRefused) as error:
        os.remove(path)
        write("REFUSED: %s" % str(error).removeprefix("REFUSED: "))
        return E_ExitCode.REFUSED
    return whole_report.CWholeReport(path, found)


def _whole_told(whole, event_sink):
    """RETURN: callable (dict) or None: 'event_sink', and the CWholeReport
    'whole' told every event before it, where there is one."""
    if whole is None: return event_sink

    def sink(item):
        """RETURN: None. 'item' is in the file, then passed on."""
        whole.event(item)
        if event_sink is not None: event_sink(item)
    return sink


def _said_after(tally, directory, wish, word_list, arguments, write):
    """RETURN: None. What a run that is not silent says after RESULTS: the
    hint of a label, the links that name no requirement, a variant that
    applied nowhere, where the verdicts went."""
    #  A SILENT RUN'S STDOUT CARRIES EVENTS AND NOTHING ELSE (D-5,
    #  2026-11-04): a HINT is no fault, and under '--silent' it is not
    #  written at all. MEASURED before: the far 'hwut.run --silent
    #  --events /dev/stdout' of a handed bubble wrote the registry hint
    #  onto the event channel, and the near run read it as 'platform
    #  said: 2 requirement(s) not registered' -- a fault of the platform's
    #  (engine/platforms RATIONALE PL-3).
    if tally.empty_f:
        hint = _label_hint(directory, wish, word_list)
        if hint is not None: write(hint)
        #  A WISH THAT LEFT NOTHING IS SAID, as 'hwut.report' says it (the
        #  list of errors, D-140). MEASURED before: '--toolbox <path>' that
        #  no test needs -- '(no directory ran)', '0 ok, 0 fail', exit 3,
        #  and no word why. Without a wish there is none to name; where
        #  a directory said it already, it is not said twice.
        if not wish.states_nothing_f() and not tally.refused_n \
           and not tally.configuration_n and not tally.empty_said_f:
            write("EMPTY: the wish selects no case in '%s'"
                  % shown_path(os.path.relpath(directory)))
    for line in link_error_line_list(directory):
        write(line)
    note = variants_idle_note()
    if note is not None: write(note)
    #  WHERE THE VERDICTS WENT (intend/53 V-6): after the RESULTS.
    if not tally.empty_f and arguments.no_store is not True:
        for line in revision.note_line_list():
            write(line)


def link_error_line_list(directory):
    """
    RETURN: list of str, one line per link of a test run below
            'directory' that names no requirement id (spec/47 2.1) -- the run,
            the link, why and the remedy:
                LINK ERROR  <path>/<test> [<choice>]: '<link>' <why>
            then, where a link error stands and a 'HWUT_ROOT/REQUIREMENTS/'
            does, ONE hint that the file of ids may be stale ('hwurq.sync').
            The faults of a faulty file of ids, said once, in place of
            the links (none is checked). Empty where every link names a
            feature, where no file of ids stands, and where anything at
            all goes wrong: a link never costs a run its result.
    The exit status is not touched: a link is talk (intend/55 o-1), and
    no face fails on one (o-6).
    """
    from ..engine.orchestrator.exploration import feature_db
    try:
        from ..engine.orchestrator.exploration.feature_link \
                                         import outside_link_list
        found = outside_link_list(directory)
    except feature_db.FeatureDbFault as fault:
        return str(fault).splitlines()
    except Exception:                                   # noqa: BLE001
        return []
    line_list = ["LINK ERROR  %s%s: '%s' %s"
                 % (test if path == "." else "%s/%s" % (path, test),
                    "" if choice is None else " [%s]" % choice, link, why)
                 for path, test, choice, link, why in found]
    if line_list and feature_db.features_directory_f(directory):
        line_list.append(feature_db.STALE_HINT % feature_db.shown_of(
            feature_db.source_of(directory)))
    return line_list


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ._exit import guarded
    sys.exit(guarded("hwut.run", main))

