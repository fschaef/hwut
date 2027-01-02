"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.run.indirect' COMMAND LINE -- a run on the machines of a
         service, started here; shown and booked here as if it had run here.

    hwut.run.indirect github  --runners=19
    hwut.run.indirect jenkins --runners=8 --directory=engine/compare
    hwut.run.indirect github  --runners=6 --system=windows test-a.sh

The first word is the service, 'github' or 'jenkins': 'service { }' in
'HWUT_ROOT/setup.conf' says where it is and what its machines need. The run is
of THE COMMIT THAT STANDS HERE: everything committed, and pushed.

    --runners=<n>      on how many machines
    --system=<name>    linux, windows or macos; not said: linux. A Jenkins has
                       Linux alone

THE OTHER WORDS SELECT, as 'hwut.run' takes them; the text of a wishlist goes
along. Not taken: words that ask an earlier verdict or a duration ('--fail',
'--pass', '--untested', '--since', '--until', '--faster-than'), for the
machines there hold none. In their place:

    hwut.report.list --fail > /tmp/red.wish
    hwut.run.indirect github --runners=4 --wishlist /tmp/red.wish

THE TOKEN stands in the environment, GH_TOKEN for GitHub, JENKINS_TOKEN
('<user>:<token>') for a Jenkins. hwut writes it nowhere.

THE FILE BY WHICH THE SERVICE RUNS hwut, '.github/workflows/hwut.yml' or
'Jenkinsfile.hwut', is made of the configuration. Where it does not stand as it
should, it is written and the run is refused: commit it, push it.

HOW LONG THE TESTS TOOK goes along, where it is known here, and the cut among
the machines weighs by it: what a test took on a service, else what it took on this
machine ('TEST/TMP/hwut-traces.csv'). What is not known here, the last run there
says. It is a hint: no verdict hangs on it.

WHILE IT RUNS the number of the run, its address and how many runners are done
are said on stderr. At its end stands what 'hwut.run' shows. What a red case
printed stands in 'TEST/OUT': 'hwut.diff' works.

Ctrl-C CANCELS THE RUN THERE and waits until it has ended. A SECOND Ctrl-C
leaves at once; the run goes on there, and the line that cancels it is said.

EXIT STATUS (E-1, services/_exit.py): that of the run there, as if it had run
here; and
    2    refused: nothing was started
    4    the service gave no result: it does not answer for five minutes, the
         run was cancelled by somebody else, or it left none
    130  after Ctrl-C
______________________________________________________________________________
"""
import os
import re
import signal
import sys
import tempfile
import time
from contextlib  import contextmanager
from dataclasses import dataclass, replace

from .           import desk_durations
from .playback   import played
from ..          import hosts_word
from ..cmdline   import face_parser, parse_or_refuse, usage_of
from ..face      import Empty, FaceError, Refused, write_refusal
from ..._exit    import E_ExitCode
from ..._target  import TargetError, split_words
from ...run      import flow_of, link_error_line_list, optional_log_writer
from ....auxiliary            import revision
from ....auxiliary.shown_path import shown_path
from ....engine.display.console import (HELP as RENDERING_HELP,
                                        USAGE_TOKEN_TUPLE
                                            as RENDERING_TOKEN_TUPLE,
                                        RenderingError, parse_rendering)
from ....engine.display.plain   import E_Tier
from ....engine.orchestrator.exploration.hosts_conf    import HostsRefused
from ....engine.orchestrator.exploration.service_conf  import (RUNNER_MAX,
                                                               SYSTEM_TUPLE)
from ....engine.orchestrator.exploration.tree_explorer import (
                                                        RootConfMissing,
                                                        ascended_spec,
                                                        root_conf_directory)
from ....engine.orchestrator.plan.duration import durations_of, packed_of
from ....engine.orchestrator.plan.wish import (HELP as WISH_HELP,
                                               USAGE_TOKEN_TUPLE, WishError,
                                               parse_wish)
from ....engine.platforms.report          import report_read
from ....engine.platforms.service         import E_ServiceFault, E_ServiceStage
from ....engine.platforms.service_file    import (E_FileState, brought,
                                                  place_of, text_of)
from ....engine.platforms.service_github  import ServiceGithub, URL_DEFAULT
from ....engine.platforms.service_jenkins import ServiceJenkins

NAME            = "hwut.run.indirect"
SYSTEM_DEFAULT  = "linux"
SELECTION_MAX   = 65000        # characters; GitHub takes 65,535 of all inputs
#  A variable of the shell on Windows holds 32,767 characters.
DURATIONS_MAX_DB = {"windows": 32000}
SILENCE_SEC     = 300          # so long a service may give no answer
CANCEL_SEC      = 1            # between two looks at a run that is to end
REPORT_NAME     = "whole.report"


@dataclass(frozen=True)
class CDialect:
    """What this face knows of a service: 'name', for a person; 'service', its
    dialect; 'pause_sec', between two looks at a run; 'system_f', whether it
    has machines of several systems; 'section', an example for 'setup.conf';
    'made_of(conf, token)', its Service; 'unknown', the remedy where it does
    not know how to run hwut."""
    name:      str
    service:   type
    pause_sec: float
    system_f:  bool
    section:   str
    made_of:   object
    unknown:   str


DIALECT_DB = {
    "github": CDialect(
        "GitHub", ServiceGithub, 5, True,
        'github { repository: "<owner>/<name>" }',
        lambda conf, token: ServiceGithub(conf.repository, token,
                                          conf.url or URL_DEFAULT),
        "GitHub knows a workflow once it has stood on the default branch => "
        "bring '%s' there"),
    "jenkins": CDialect(
        "Jenkins", ServiceJenkins, 2, False,
        'jenkins { url: "https://<host>"  job: "<name>" }',
        lambda conf, token: ServiceJenkins(conf.url, conf.job, token),
        "=> make the job there, 'Pipeline script from SCM', script path '%s'")}

#  THE WORDS OF A WISH THAT NO MACHINE THERE CAN ANSWER (1.5), and what of a
#  wish remains for the usage line.
VERDICT_WORD_TUPLE    = ("--fail", "--pass", "--untested", "--since", "--until",
                         "--faster-than")
HOST_WORD_TUPLE       = ("--host", "--exclude-host")
SELECTION_TOKEN_TUPLE = tuple(
    token for token in USAGE_TOKEN_TUPLE
    if re.match(r"[\[]*([\w-]+)", token).group(1)
       not in VERDICT_WORD_TUPLE + HOST_WORD_TUPLE)

PARSER = face_parser(NAME,
                     "A run on the machines of a service, started here.",
                     word_help="the service, then the tests, as 'hwut.run' "
                               "takes them",
                     word_metavar="github|jenkins [<file-glob> "
                                  "[choice-glob]...]",
                     wish_f=False,
                     shared_token_tuple=SELECTION_TOKEN_TUPLE
                                        + RENDERING_TOKEN_TUPLE)
PARSER.add_argument("--runners",   default=None, metavar="n")
PARSER.add_argument("--system",    default=None, metavar="name")
PARSER.add_argument("--directory", default=None)
ARG_DB = {"--directory": True, "--system": SYSTEM_TUPLE}
USAGE  = usage_of(PARSER, ARG_DB)

#  The licence line and the rule are the FILE's, not the face's.
HELP = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip() \
       + "\n\n" + RENDERING_HELP + "\n" + WISH_HELP + "\n" + USAGE


@dataclass(frozen=True)
class CAsked:
    """What the command line asks. 'dialect', 'runner_n', 'system'; 'rendering',
    how the result is shown; 'directory', where the run walks; 'project', the
    one that it stands in; 'selection', the words that select, one a line, and
    'wishlist', the text of the wishlists: as the service hands them on;
    'durations', what the tests took, packed ('plan/duration.py'), "": not
    known."""
    dialect:   str
    runner_n:  int
    system:    str
    rendering: object
    directory: str
    project:   str
    selection: str
    wishlist:  str
    durations: str = ""

    def field_db(self):
        """RETURN: dict, str -> str, what the start of the run carries."""
        found = {"NUMBER_OF_HOSTS": str(self.runner_n),
                 "SELECTION":       self.selection,
                 "WISHLIST":        self.wishlist}
        if DIALECT_DB[self.dialect].system_f: found["SYSTEM"] = self.system
        if self.durations: found["DURATIONS"] = self.durations
        return found


class _Struck(BaseException):
    """The first Ctrl-C, where the work at hand may be left. Beside
    'Exception': nobody on the way up takes it for a fault."""


class _Left(BaseException):
    """The second Ctrl-C: out at once."""


class _Strikes:
    """Ctrl-C, counted, while 'held' goes on. WHAT IT DOES depends on what is
    done: a start and a cancel are brought to their end -- 'n' says later that
    somebody struck --; what 'left_f' says may be left is left."""

    def __init__(self):
        self.n       = 0
        self.left_f  = False       # a look, a pause: the first one leaves it
        self.known_f = False       # the run is known: the second one leaves

    @contextmanager
    def held(self):
        """RETURN: context; within it Ctrl-C, and a SIGTERM, which comes as one
        ('_exit.guarded'), comes here."""
        before = signal.signal(signal.SIGINT, self._struck)
        try:
            yield self
        finally:
            signal.signal(signal.SIGINT, before)

    @contextmanager
    def leavable(self):
        """RETURN: context that the first Ctrl-C leaves by '_Struck'."""
        if self.n: raise _Struck
        self.left_f = True
        try:
            yield
        finally:
            self.left_f = False

    def _struck(self, _signal_n, _frame):
        """RETURN: None, where the work at hand goes on; else it does not."""
        self.n += 1
        if self.n == 1 and self.left_f:  raise _Struck
        if self.n == 2 and self.known_f: raise _Left


class _Talk:
    """What is said of the run while it goes on, by 'write_error': lines, and
    one that is renewed where 'tty_f', else said when it changes. 'quiet_f':
    faults alone."""

    def __init__(self, write_error, tty_f, quiet_f):
        self._write, self._tty_f = write_error, tty_f
        self._quiet_f = quiet_f
        self._renewed = None

    def said(self, line):
        """RETURN: None. 'line' stands."""
        if not self._quiet_f: self.fault(line)

    def renewed(self, line):
        """RETURN: None. 'line' stands where the last renewed one stood."""
        if self._quiet_f or line == self._renewed: return
        self._renewed = line
        if self._tty_f:
            sys.stderr.write("\r\x1b[K" + line)
            sys.stderr.flush()
        else:
            self._write(line)

    def fault(self, line):
        """RETURN: None. 'line' stands, quiet or not."""
        self.ended()
        self._write(line)

    def ended(self):
        """RETURN: None. The renewed line is gone."""
        if self._tty_f and self._renewed is not None:
            sys.stderr.write("\r\x1b[K")
            sys.stderr.flush()
        self._renewed = None


def asked_of(argv, write):
    """
    RETURN: CAsked, what the command line 'argv' asks;
            E_ExitCode, where it ends here: REFUSED, once 'write' was told
            why, or OK after a completion.
    Raises Refused, Empty: the line reads, and asks for what cannot be.
    """
    #  EVERY WORD AN OBJECT OF ITS OWN: which of them select is known by the
    #  object, for the same word may stand twice and mean two things.
    argv = [_Word(word) for word in argv]
    try:
        wish, rest_list      = parse_wish(argv, platform_f=True)
        rendering, own_list  = parse_rendering(rest_list)
    except (WishError, RenderingError) as error:
        write_refusal(write, "REFUSED: %s" % error, USAGE)
        return E_ExitCode.REFUSED
    #  THE SERVICE STANDS FIRST, before its options, and the tests after them.
    head_list = own_list[:1] if own_list and own_list[0][:1] != "-" else []
    arguments, completion_f = parse_or_refuse(
                                  PARSER, own_list[len(head_list):], write,
                                  ARG_DB)
    if completion_f: return E_ExitCode.OK
    if arguments is not None: arguments.word = head_list + arguments.word
    fault = None if arguments is None else _fault_of(arguments, wish)
    if fault is not None: write("REFUSED: %s" % fault)
    if fault is not None or arguments is None:
        write(USAGE)
        return E_ExitCode.REFUSED

    dialect, *target_list = arguments.word
    rest_set  = set(map(id, rest_list))
    word_list, wishlist = _wishlist_out_of(
                              [word for word in argv
                               if id(word) not in rest_set])
    directory, project  = _place_of(arguments.directory, target_list)
    asked_from          = arguments.directory or "."
    below               = _below(project, asked_from)
    if below is None:
        raise Refused("REFUSED: '%s' does not stand in the project '%s', which "
                      "the tests enter => call it there"
                      % (shown_path(asked_from), shown_path(project)))
    if below != ".": word_list.insert(0, "--directory=%s" % below)
    return CAsked(dialect, int(arguments.runners),
                  arguments.system or SYSTEM_DEFAULT, rendering, directory,
                  project, _line_text(word_list + target_list),
                  _wishlist_text(wishlist, directory, asked_from, project))


class _Word(str):
    """A word of the command line."""
    __slots__ = ()


def _fault_of(arguments, wish):
    """RETURN: str, why the command line cannot be honoured: the service, the
    number, a word that no machine there can answer; None, where it can."""
    known = " or ".join("'%s'" % name for name in DIALECT_DB)
    if not arguments.word:
        return "no service is named => %s, before the tests" % known
    dialect = arguments.word[0]
    if dialect not in DIALECT_DB:
        return "'%s' is no service => %s, before the tests" % (dialect, known)
    runners = arguments.runners
    if runners is None:
        return "on how many machines is not said => --runners=<n>"
    if not (runners.isascii() and runners.isdigit()
            and 1 <= int(runners) <= RUNNER_MAX):
        return "'--runners' takes a number from 1 to %i, not '%s'" \
               % (RUNNER_MAX, runners)
    if arguments.system not in (None, *SYSTEM_TUPLE):
        return "'--system' takes %s, not '%s'" \
               % (", ".join(SYSTEM_TUPLE), arguments.system)
    if arguments.system not in (None, SYSTEM_DEFAULT) \
       and not DIALECT_DB[dialect].system_f:
        return "'--system=%s': %s runs hwut on Linux alone" \
               % (arguments.system, DIALECT_DB[dialect].name)
    for word, stated in zip(VERDICT_WORD_TUPLE,
                            (wish.fail_f, wish.pass_f, wish.untested_f,
                             wish.since_spec is not None,
                             wish.until_spec is not None,
                             wish.faster_than_ms is not None)):
        if stated:
            return "'%s': the machines there hold no verdict and no duration " \
                   "=> hwut.report.list %s > /tmp/some.wish; %s %s " \
                   "--runners=%s --wishlist /tmp/some.wish" \
                   % (word, word + ("" if stated is True and word in
                                    VERDICT_WORD_TUPLE[:3] else "=<...>"),
                      NAME, dialect, runners)
    if wish.host_tuple or wish.excluded_host_tuple:
        return "'--host', '--exclude-host': the machines are all alike, and " \
               "the service gives them their names => without it"
    try:
        hosts_file = hosts_word.split(arguments.word[1:])[0]
    except HostsRefused as error:
        return str(error)
    if hosts_file is not None:
        return "'%s' is a hosts file, and '--runners' says the hosts => " \
               "without it, or hwut.run %s" % ((shown_path(hosts_file),) * 2)
    return None


def _wishlist_out_of(word_list):
    """RETURN: (list, list), the words of the selection without '--wishlist',
    and the files that it names."""
    out_list, file_list = [], []
    word_iter = iter(word_list)
    for word in word_iter:
        if   word == "--wishlist":           file_list.append(next(word_iter))
        elif word.startswith("--wishlist="): file_list.append(
                                                 word[len("--wishlist="):])
        else:                                out_list.append(word)
    return out_list, file_list


def _place_of(directory, target_list):
    """RETURN: (str, str), the directory in which the run walks, with what the
    path of a test in 'target_list' enters; the project that it stands in.
    Raises Refused."""
    try:
        directory = split_words(target_list, directory or ".")[0]
    except TargetError as error:
        raise Refused("REFUSED: %s" % error) from error
    if not os.path.isdir(directory):
        raise Refused("REFUSED: the directory '%s' does not exist"
                      % shown_path(directory))
    try:
        return os.path.abspath(directory), root_conf_directory(directory)
    except RootConfMissing as error:
        raise Refused("REFUSED: %s" % error) from error


def _below(project, directory):
    """RETURN: str, 'directory' from 'project', '/' between; '.': itself;
    None, where it does not stand below it."""
    found = os.path.relpath(os.path.realpath(directory),
                            os.path.realpath(project)).replace(os.sep, "/")
    return None if found == ".." or found.startswith("../") \
                   or os.path.isabs(found) else found


def _line_text(word_list):
    """RETURN: str, 'word_list', one a line. Raises Refused for a word that is
    no line."""
    for word in word_list:
        if not word.strip() or len(word.splitlines()) != 1:
            raise Refused("REFUSED: the word %r is not one line of text: it "
                          "cannot be handed to a service" % str(word))
    return "\n".join(word_list)


def _wishlist_text(file_list, directory, asked_from, project):
    """
    RETURN: str, the lines of the files 'file_list', "": none is named.
    Raises Empty, where the files name nothing: without a wishlist the service
    would run all.

    './' AT THE HEAD OF A LINE is the directory of its file ('plan/wish.py');
    the text goes alone, and so it is said from 'directory', where the run
    walks. A file OUTSIDE 'project' has no directory that could be meant: it
    was written by 'hwut.report.list', whose './' is 'asked_from', the
    directory of the call. Inside it would be a change of the tree, and that is
    refused.
    """
    line_list = []
    for name in file_list:
        beside = os.path.dirname(os.path.realpath(name))
        if _below(project, beside) is None: beside = asked_from
        where  = os.path.relpath(os.path.realpath(beside),
                                 os.path.realpath(directory))
        where  = "" if where == "." else where.replace(os.sep, "/") + "/"
        with open(name, encoding="utf-8") as handle:
            line_list += [re.sub(r"^(!?\s*)\./", lambda found:
                                 found.group(1) + where, line.strip())
                          for line in handle.read().splitlines()]
    wanted = [line for line in line_list if line and not line.startswith("#")]
    if file_list and not wanted:
        raise Empty("EMPTY: the wishlist names no test => nothing is started")
    return "\n".join(wanted)


def service_of(asked, environ):
    """
    RETURN: (Service, CServiceConf), what 'setup.conf' says of the service that
            'asked' names, with the token that 'environ' holds.
    Raises Refused, with the lines that are missing.
    """
    dialect          = DIALECT_DB[asked.dialect]
    spec, fault_list = ascended_spec(asked.project)
    if fault_list:
        raise Refused("REFUSED: HWUT_ROOT/setup.conf: %s" % fault_list[0])
    service = spec.service
    conf    = None if service is None else getattr(service, asked.dialect)
    if conf is None:
        raise Refused("REFUSED: HWUT_ROOT/setup.conf does not say where %s "
                      "runs hwut => service { %s }"
                      % (dialect.name, dialect.section))
    token, fault = dialect.service.token_of(environ)
    if fault is not None: raise Refused("REFUSED: %s" % fault.text)
    return dialect.made_of(conf, token), service


def commit_of(project):
    """RETURN: str, the revision that the files of 'project' are. Raises
    Refused, where they are none: what is not committed cannot run there."""
    try:
        found = revision.obtain(project)
    except revision.RevisionRefused as error:
        raise Refused(str(error)) from error
    if not found.changes_f(): return found.revision
    shown = found.changed_tuple[:revision.CHANGED_SHOWN_N]
    raise Refused("REFUSED: files differ from the revision %s, and a service "
                  "runs what is committed => commit, push\n%s"
                  % (found.revision[:12],
                     "\n".join("    %s" % line.strip() for line in shown)
                     + ("\n    (+%i)" % (len(found.changed_tuple) - len(shown))
                        if len(found.changed_tuple) > len(shown) else "")))


def file_held(asked, service):
    """RETURN: str, the file by which the service runs hwut, as a person calls
    it; it stands as the CServiceConf 'service' wants it. Raises Refused, where
    it did not: once it is written, or because it is somebody's own."""
    place = place_of(asked.dialect, asked.project)
    state = brought(place.path, text_of(asked.dialect, service,
                                        place.directory))
    if state is E_FileState.FOREIGN:
        raise Refused("REFUSED: '%s' was not written by hwut, and is not "
                      "written over => give it another name" % place.shown)
    if state is E_FileState.WRITTEN:
        raise Refused("REFUSED: '%s' did not stand as HWUT_ROOT/setup.conf "
                      "wants it; now it does => commit it, push it"
                      % place.shown)
    return place.shown


def with_durations(asked, talk):
    """RETURN: CAsked, 'asked' with what its tests took, as far as this desk
    knows. Too long for a start beside the selection: without, and 'talk' is
    told."""
    durations = desk_durations.known(asked.project, asked.directory)
    if not durations.case_db: return asked
    text  = packed_of(durations)
    room  = min(SELECTION_MAX - len(asked.selection) - len(asked.wishlist),
                DURATIONS_MAX_DB.get(asked.system, SELECTION_MAX))
    if len(text) <= room: return replace(asked, durations=text)
    talk.said("NOTE: how long the tests took does not go along: %i "
              "characters, %i are free; the last run there says it, if there "
              "was one" % (len(text), room))
    return asked


def durations_kept(asked, path):
    """RETURN: None. What the tests took there, by the report 'path', is known
    to this desk."""
    report = report_read(path)
    if report is None or report.fault is not None: return
    desk_durations.kept(asked.directory, durations_of(report.message_tuple),
                        asked.dialect, asked.system)


def started(service, asked, commit, shown, strikes):
    """
    RETURN: CServiceRun, which has begun on 'commit'.
    Raises Refused: its exit 2, nothing was started; 4, it is not known;
    _Struck, at a Ctrl-C before anything was.
    """
    with strikes.leavable(): ref, fault = service.ref_of(commit)
    if fault is not None:
        raise Refused("REFUSED: %s" % fault.text,
                      E_ExitCode.INCOMPLETE
                      if fault.kind is E_ServiceFault.NO_ANSWER
                      else E_ExitCode.REFUSED)
    run, fault = service.start(ref, asked.field_db())
    if fault is None: return run
    if fault.kind is E_ServiceFault.NO_ANSWER:
        #  NEVER SENT AGAIN: two runs would go on.
        raise Refused("FAULT: %s\n    a run may have begun all the same => "
                      "look there before the next one" % fault.text,
                      E_ExitCode.INCOMPLETE)
    remedy = ""
    if fault.kind is E_ServiceFault.NOT_THERE:
        remedy = "\n    " + DIALECT_DB[asked.dialect].unknown % shown
    raise Refused("REFUSED: %s%s" % (fault.text, remedy))


class CWatched:
    """A run that was started on 'commit', watched until it has ended. 'run' is
    what is known of it now."""

    def __init__(self, service, run, asked, commit, strikes, talk):
        self.run       = run
        self._service  = service
        self._asked    = asked
        self._commit   = commit
        self._strikes  = strikes
        self._talk     = talk
        self._said     = None          # the address that was said last
        self.taken_f   = False         # the service took the word to cancel
        self._answer_t = time.monotonic()
        self._said_of_run()

    def _said_of_run(self):
        """RETURN: None. The number of the run and its address are said, once
        each: as long as it stands in a queue it has no number."""
        if self.run.address == self._said: return
        self._said = self.run.address
        self._talk.said("RUN %s: %s, %i runner(s)"
                        % ("(queued)" if self.run.number is None
                           else self.run.number, self.run.address,
                           self._asked.runner_n))

    def name(self):
        """RETURN: str, the run, for a person."""
        return "the run in the queue" if self.run.number is None \
               else "run %i" % self.run.number

    def _silent(self, fault):
        """RETURN: None, where the service may be asked again. Raises Refused,
        exit 4, where it will not answer: 'fault' says why, and is no silence,
        or has lasted SILENCE_SEC."""
        lasted = time.monotonic() - self._answer_t
        if fault.kind in (E_ServiceFault.NO_ANSWER, E_ServiceFault.ODD,
                          E_ServiceFault.NOT_THERE) \
           and lasted < SILENCE_SEC:
            self._talk.renewed("%s; asked again" % fault.text)
            return
        raise Refused("FAULT: %s\n    nothing is known of %s, %s\n"
                      "    it may go on; to cancel it: %s"
                      % (fault.text, self.name(), self.run.address,
                         self._service.cancel_line(self.run)),
                      E_ExitCode.INCOMPLETE)

    def _looked(self):
        """RETURN: CServiceState, the run now; None, where the service did not
        answer and may be asked again."""
        state, fault = self._service.state(self.run)
        if fault is not None:
            self._silent(fault)
            return None
        self._answer_t = time.monotonic()
        self.run       = state.run
        self._said_of_run()
        return state

    def until_ended(self):
        """
        RETURN: CServiceState, the run has ended, on its own commit.
        Raises Refused, exit 4, where it did not come to its end: no answer,
        another commit, cancelled by somebody else; _Struck at Ctrl-C.
        """
        while True:
            with self._strikes.leavable(): state = self._looked()
            if state is not None:
                if state.revision is not None \
                   and state.revision != self._commit:
                    self.cancelled()
                    raise Refused("FAULT: %s was of %s, not of %s: the branch "
                                  "has moved in between; it is cancelled => "
                                  "again"
                                  % (self.name(), state.revision[:12],
                                     self._commit[:12]), E_ExitCode.INCOMPLETE)
                if state.stage is E_ServiceStage.ENDED:
                    self._talk.ended()
                    if not state.cancel_f: return state
                    raise Refused("FAULT: %s was cancelled there, not from "
                                  "here; nothing is booked: %s"
                                  % (self.name(), self.run.address),
                                  E_ExitCode.INCOMPLETE)
                self._talk.renewed(
                    "waits for a machine"
                    if state.stage is E_ServiceStage.WAITING else
                    "%i of %i runners done" % (len(state.done_set),
                                               self._asked.runner_n))
            with self._strikes.leavable():
                time.sleep(DIALECT_DB[self._asked.dialect].pause_sec)

    def cancelled(self):
        """RETURN: CServiceState, the run has ended: the service was told to
        cancel it until it took the word, and asked until it had. Raises
        Refused, where it does not answer or does not let it be cancelled."""
        while True:
            if not self.taken_f:
                self.taken_f, fault = self._service.cancel(self.run)
                if fault is not None \
                   and fault.kind is not E_ServiceFault.NOT_NOW:
                    self._silent(fault)
            state = self._looked()
            if state is not None and state.stage is E_ServiceStage.ENDED:
                self._talk.ended()
                return state
            time.sleep(CANCEL_SEC)

    def fetched(self, path):
        """RETURN: None. The file 'path' holds the whole report of the run,
        which has ended. Raises Refused, exit 4, where it left none or the
        service does not answer."""
        self._answer_t = time.monotonic()
        while True:
            _path, fault = self._service.fetch(self.run, path)
            if fault is None: break
            if fault.kind is E_ServiceFault.NOT_THERE:
                raise Refused("FAULT: %s left no result; why is said there: %s"
                              % (self.name(), self.run.address),
                              E_ExitCode.INCOMPLETE)
            self._silent(fault)
            time.sleep(CANCEL_SEC)
        self._talk.ended()


def ran_there(asked, environ, path, talk):
    """
    RETURN: str,  the commit that ran there as 'asked'; 'path' holds the whole
                  report of it;
            None, where Ctrl-C ended it; what became of the run is said.
    Raises Refused.
    """
    if len(asked.selection) + len(asked.wishlist) > SELECTION_MAX:
        raise Refused("REFUSED: the selection has %i characters, a service "
                      "takes %i => fewer tests, by '--dir' or '--glob'"
                      % (len(asked.selection) + len(asked.wishlist),
                         SELECTION_MAX))
    service, conf = service_of(asked, environ)
    commit        = commit_of(asked.project)
    shown         = file_held(asked, conf)
    asked         = with_durations(asked, talk)
    with _Strikes().held() as strikes:
        watched = None
        try:
            run     = started(service, asked, commit, shown, strikes)
            watched = CWatched(service, run, asked, commit, strikes, talk)
            strikes.known_f = True
            if strikes.n > 1: raise _Left
            try:
                watched.until_ended()
            except _Struck:
                talk.fault("Ctrl-C: %s is being cancelled; a second Ctrl-C "
                           "leaves it" % watched.name())
                try:
                    state = watched.cancelled()
                except Refused as error:
                    talk.fault(error.said)
                    return None
                talk.fault("%s has ended%s: %s"
                           % (watched.name(),
                              ", cancelled" if state.cancel_f
                              else " before it could be cancelled",
                              watched.run.address))
                return None
        except _Struck:
            talk.fault("Ctrl-C: nothing was started")
            return None
        except _Left:
            talk.fault("%s %s: %s\n    to cancel it: %s"
                       % (watched.name(),
                          "is being cancelled there, its end was not waited "
                          "for" if watched.taken_f else "goes on there",
                          watched.run.address,
                          service.cancel_line(watched.run)))
            return None
    watched.fetched(path)
    return commit


def _indirect(asked, write, write_error, captured_f, environ):
    """RETURN: E_ExitCode, as 'main': the run of 'asked', there, then shown and
    booked here. Raises FaceError."""
    started_at = time.monotonic()
    from ....auxiliary.terminal import ansi_enabled, is_terminal
    tty_f = not captured_f and is_terminal(sys.stderr)
    if tty_f: ansi_enabled()
    talk = _Talk(write_error, tty_f, asked.rendering.tier is E_Tier.SILENT)
    with tempfile.TemporaryDirectory(prefix="hwut-indirect-") as place:
        path   = os.path.join(place, REPORT_NAME)
        try:
            commit = ran_there(asked, environ, path, talk)
        finally:
            talk.ended()
        if commit is None: return E_ExitCode.SIGINT
        with optional_log_writer(asked.rendering.log_path,
                                 write_error) as write_log:
            flow  = flow_of(asked.rendering, write, write_error, captured_f,
                            write_log, asked.directory, started_at)
            found = played(path, asked.directory, commit, flow)
        durations_kept(asked, path)
    if flow.tier is not E_Tier.SILENT:
        for line in link_error_line_list(asked.directory): write(line)
        for line in found.note_tuple:                      write(line)
    return found.code


def main(argv=None, write=None, write_error=None, environ=None):
    """
    RETURN: E_ExitCode, the exit status -- see EXIT STATUS at the head of this
            file.

    'write' takes one line at a time, 'write_error' what is said of the run
    while it goes on; stdout and stderr where none is given. 'environ' holds
    the token; None: that of this process.
    """
    captured_f = write is not None
    if write is None:
        def write(line): print(line, flush=True)
    if write_error is None:
        def write_error(line): print(line, file=sys.stderr, flush=True)
    if argv is None: argv = sys.argv[1:]
    if "--help" in argv or "-h" in argv:
        from ..._core import man_page
        write(man_page(NAME, HELP, usage=USAGE))
        return E_ExitCode.OK
    try:
        asked = asked_of(list(argv), write)
        if not isinstance(asked, CAsked): return asked
        return _indirect(asked, write, write_error, captured_f,
                         os.environ if environ is None else environ)
    except FaceError as error:
        write(error.said)
        return error.code


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded(NAME, main, sys.argv[1:]))
