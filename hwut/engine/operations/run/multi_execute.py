"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE
       THE MULTI-EXECUTOR -- many choices through ONE application call.

DESCRIPTION
       'MultiExecute' is to the execute role what a multi-builder is to
       the build role: ONE supervised call of the test application
       serves MANY choices. It exists only for an application whose
       configuration REGISTERS the capability ('interactive', a
       configuration key -- never probed): the app is launched once
       with '--interactive' and driven over its control port
       (hwut_runner, README-hwut_runner.txt).

       THE SCHEME OF OPERATION.

            MultiExecute (holds THE SESSION)
                |
                |  launch ONCE, under procsitter:
                |      argv(configuration) + '--interactive'
                |      cwd = test_directory, caps enforced
                |
                |  DOWN (app stdin):   run <choice> <sink-out> <sink-err>
                |                      quit           . . . at close()
                |  UP   (app stdout):  done <choice> <status>
                |                      fail <choice> <reason>
                |                      bye
                |
                |          .-------------------------------------.
                +--------> | provider(choice) -> ChoiceExecute   |
                           |   an I_ExecuteProvider: PARKS on    |
                           |   the choice's ticket, triggers     |
                           |   when the session says 'done',     |
                           |   reads the sinks, delivers         |
                           '-------------------------------------'
                                            |
                              Supply((raw_db, None), report)
                              raw_db = {stdout, stderr}, the sinks
                              cadence None: sinks have no arrival

       THE TICKET. 'submit(choice)' registers one future per choice and
       writes ONE 'run' line; it is idempotent -- a choice runs once
       per session, however many ask. The session's reader resolves the
       ticket on the matching 'done'/'fail' -- by TOKEN, so the
       "process" scheme of the app (done in COMPLETION order) is served
       by the same mechanism as the sequential one. A provider's
       'supply()' submits when nobody has, then parks on the ticket:
       standalone use and an orchestrator running ahead are the same
       machinery.

       THE SINKS are the transport of the two channel subjects. They
       live under the test directory in a session sub directory
       ('TMP/session/'), named by THE SAME LAW AS A RECORD -- the
       source file whole, then the choice, then the channel:

           TMP/session/test-show.py--help.out
           TMP/session/test-show.py--help.err

       Named RELATIVE on the wire (the app's cwd is the test
       directory; no machine-chosen absolute path crosses it), read on
       'done' and deleted -- the sub directory leaves with the
       session.

       WHAT A STATUS MEANS follows the classic run: the application
       exiting non-zero is BEHAVIOR, not provision failure -- the
       streams are delivered and compared, report OK. A NEGATIVE status
       is a terminating signal: delivered, report 'test-app-contained'.
       'fail <choice> <reason>' delivers nothing: product None, report
       'test-app-launch-failed' -- the command did not execute. A
       session that ends before a ticket resolves fails that ticket the
       same way, with the session's own record beside it.

       THE ATTRIBUTION (ruled). The record of the process that
       produced a result is PART of that result, in every mode. So
       EVERY choice's Supply carries the session's ProcsitterResult in
       its 'record_list' -- the same record for each, since the same
       one process produced them all.

       That record exists only once the session closed, so the session
       PRODUCES FIRST and is read afterwards: 'run(choice_list)' runs
       every choice and closes; the sinks hold the products meanwhile,
       which is what a file transport is for. 'supply()' on a session
       that has not produced runs it for that one choice. The sinks
       outlive 'close()' and leave with the visit ('discard()',
       'async with').

       CURRENT LAW OF THE FILE SUBJECTS: a session delivers the two
       CHANNEL subjects only. Output-file subjects share one 'OUT/'
       across the session's choices and would cross-pollute; a test
       with file subjects takes the classic one-call run
       (DISCUSSIONS todo-23).

       THE WIRE IS BLANK-SEPARATED (one command per line), so a choice
       name containing whitespace cannot travel it: refused at
       'submit', by name.
______________________________________________________________________________
"""
import asyncio
import os
from   dataclasses import replace
import shutil
from   pathlib import Path

from   ..result                   import (E_TestRunResult,
                                          DEVICE_EXIT_CODE, last_line_of)
from   .stage_execute             import (read_declared_files,
                                          missing_detail_of,
                                          txt_utf8_detail_of,
                                          _terminated_f)
from   ..configuration            import exit_detail_of
from   ..consume.terminal         import pype_owned_f
from   ...procsitter.api   import Procsitter, E_Containment
from   .containment               import token_of, detail_of
from   ...procsitter.api import Link, chain
from   .core                      import (Supply, STDOUT, STDERR,
                                          scratch_dir_of, support_env,
                                          application_argv)
from   .provider                  import (I_ExecuteProvider,
                                          I_ProxyProvider,
                                          I_MultiProvider)
from ....auxiliary.no_entry import TRANSIENT_DIRECTORY_NAME


#  UNDER THE TRANSIENT ROOT 'TMP/' (services E-24).
SESSION_DIRECTORY_NAME = TRANSIENT_DIRECTORY_NAME + "/session"


class MultiExecute(I_MultiProvider):
    """ONE interactive session of ONE test application, serving its
    choices through per-choice execute providers.

    Use as an async context manager, or 'start()'/'close()' by hand;
    'provider(choice)' hands out the pluggable I_ExecuteProvider. The
    session launches lazily upon the first need.
    """

    def __init__(self, configuration):
        """
        RETURN: MultiExecute, not yet launched.

        Raises AssertionError when the configuration does not register
        the 'interactive' capability: without it, driving choices over
        the control port makes no sense -- refused at the door.
        """
        assert configuration.interactive, \
               "MultiExecute requires a configuration that registers " \
               "'interactive'; '%s' does not" % configuration.source_file
        self.configuration = configuration
        self.record        = None    # the session's ProcsitterResult,
                                     # present after close()
        self._down         = None    # Link into the app's stdin
        self._up           = None    # reader of the app's stdout
        self._stderr       = None    # Link off the app's stderr
        self._task_tuple   = None
        self._reader_task  = None
        self._ticket_db    = {}      # token -> asyncio.Future (in
                                     # SUBMISSION order: dicts keep it)
        self.died_during   = None    # the token in flight when the
                                     # session ended before 'bye'; the
                                     # cap, if any, is ITS (O-21)
        self._started      = False
        #  HELD BY AN ORCHESTRATOR (E-196): the session is opened, its
        #  process LAUNCHED AT THE FIRST CHOICE -- the wall clock starts
        #  when the test run starts, not while the choices wait their
        #  turn behind other tests.
        self.held_f        = False
        self._closed       = False

    # -- the session ---------------------------------------------------
    async def start(self):
        """
        RETURN: None. Launches the ONE application call, supervised,
                and starts the UP reader. Idempotent.
        """
        if self._started: return
        self._started = True
        configuration = self.configuration
        self._session_directory().mkdir(parents=True, exist_ok=True)
        #  THE TERMINAL TOKEN (R-70, t-6): where a pype owns any
        #  choice's stdout, the SESSION application must not emit
        #  '<hwut-end>' -- per-choice suppression cannot exist on one
        #  process, so any pype silences the app for the whole
        #  session; the pype's '<eof>' provides, and the nominal
        #  (recorded through the same road) decides consistently.
        pype_owned_f = any("stdout" in c.canonicalisers
                           for c in configuration.choice_db.values()
                           if c is not None)
        #  THE APPLICATION'S CAPS, deliberately (O-20): a MULTI run
        #  holds every choice in ONE process, so no single choice's
        #  cap can govern it. An author who needs a choice capped
        #  apart from its siblings must not state 'same'.
        caps = configuration.caps
        if pype_owned_f:
            caps = replace(caps, env={**(caps.env or {}),
                                      "HWUT_NO_TERMINAL": "1"})
        caps = replace(caps, scratch_dir=scratch_dir_of(configuration))
        caps = replace(caps, env=support_env(caps.env))
        procsitter = Procsitter(caps,
                                work_dir=str(configuration.test_directory))
        self._down   = Link()
        self._stderr = Link()
        argv = application_argv(configuration, None) + ["--interactive"]
        c = chain([(procsitter, argv,
                    {"stderr_handler": self._stderr.feed})],
                  stdin_reader=self._down.reader)
        self._up          = c.tail.reader
        self._task_tuple  = c.task_tuple
        self._reader_task = asyncio.ensure_future(self._read_up())

    async def _read_up(self):
        """
        RETURN: None; returns at the UP channel's end.

        Resolves tickets by TOKEN on 'done'/'fail' -- completion order,
        not submission order, so the app's "process" scheme is served
        by the same reading as the sequential one. Lines matching no UP
        message are skipped (output written before the session).
        """
        while True:
            raw = await self._up.readline()
            if not raw: break
            fields = raw.decode("utf-8", errors="replace").split()
            match fields:
                case ["done", token, status] if _is_int(status):
                    self._resolve(token, int(status))
                case ["fail", token, *_]:
                    self._resolve(token, "fail")
                case ["bye"]:
                    break
                case _:
                    pass                       # pre-session line: skipped
        #  THE RECORD BEFORE THE LEFTOVERS FAIL (O-21): a ticket that
        #  resolves 'session-ended' is read by a provider that asks
        #  at once WHY the session ended -- which cap, on which
        #  choice. That answer is the supervised call's record, so it
        #  is awaited HERE, at the wire's end, and not first in
        #  'close()' where it would come too late to be told.
        record_list = await asyncio.gather(*self._task_tuple)
        self.record = record_list[0]
        self._fail_leftovers()

    def _resolve(self, token, answer):
        """RETURN: None. Resolves the token's ticket; an unknown token
        is skipped -- the wire owes no answer it was never asked."""
        ticket = self._ticket_db.get(token)
        if ticket is not None and not ticket.done():
            ticket.set_result(answer)

    def _fail_leftovers(self):
        """RETURN: None. The session ended: every unresolved ticket is
        failed with 'session-ended'. THE FIRST UNRESOLVED IN SUBMISSION
        ORDER WAS IN FLIGHT -- the application serves 'run' lines in
        the order they arrive -- and is remembered as 'died_during':
        where the session died of a cap, that choice is the offender
        and the others were merely never served (O-21).
        failed -- an absent answer is REPORTED, never invented."""
        for token, ticket in self._ticket_db.items():
            if not ticket.done():
                if self.died_during is None: self.died_during = token
                ticket.set_result("session-ended")

    async def close(self):
        """
        RETURN: ProcsitterResult, the session's attribution -- ONE
                record for the ONE call; also kept as '.record'.
                None, the session never launched.

        Sends 'quit', lets the app drain and say 'bye', awaits the
        supervised call's end, fails leftover tickets, removes the
        session sub directory. Idempotent.
        """
        if self._closed:      return self.record
        self._closed = True
        if not self._started: return None
        await self._down.feed(b"quit\n")
        self._down.close()
        await self._reader_task                  # sets 'record' (O-21)
        self._stderr.close()
        return self.record

    def discard(self):
        """RETURN: None. Removes the sink directory. Separate from
        'close': the sinks must OUTLIVE the quit, since deliveries are
        read after the session's record exists (ruling C)."""
        shutil.rmtree(self._session_directory(), ignore_errors=True)

    async def run(self, choice_name_list):
        """
        RETURN: ProcsitterResult, the session's attribution -- the
                session ran every named choice AND CLOSED, so every
                delivery afterwards can carry the record of the process
                that produced it.

        THE PRODUCTION PHASE. The sinks hold the products meanwhile:
        that is what a file transport is for.
        """
        await self.start()
        ticket_list = [self.submit(c) for c in choice_name_list]
        if ticket_list: await asyncio.wait(ticket_list)
        return await self.close()

    async def __aexit__(self, *_):
        """RETURN: False, exceptions propagate. Closes, then discards
        the sinks -- the transport leaves with the VISIT, after the
        deliveries were read."""
        await self.close()
        self.discard()
        return False

    # -- the tickets ---------------------------------------------------
    def submit(self, choice_name):
        """
        RETURN: asyncio.Future, the choice's ticket: an int status, or
                'fail' / 'session-ended'. IDEMPOTENT -- a choice runs
                once per session, however many ask.

        Raises AssertionError for a choice name the blank-separated
        wire cannot carry.
        """
        token = self._token(choice_name)
        if token in self._ticket_db: return self._ticket_db[token]
        assert not self._closed, \
               "the session is closed: choice %r cannot be produced by " \
               "it" % choice_name
        assert not any(x.isspace() for x in token), \
               "the wire is blank-separated: choice %r cannot travel it" \
               % choice_name
        ticket = asyncio.get_event_loop().create_future()
        self._ticket_db[token] = ticket
        if self._reader_task is not None and self._reader_task.done():
            #  The session already ENDED: an absent answer is REPORTED,
            #  never awaited forever -- the leftover law, applied to a
            #  ticket that arrives after the wire fell silent.
            ticket.set_result("session-ended")
            return ticket
        out, err = self._sink_pair(token)
        asyncio.ensure_future(self._down.feed(
            ("run %s %s %s\n" % (wire_word(token), wire_word(out),
                                 wire_word(err))).encode()))
        return ticket

    def provider(self, choice_name):
        """RETURN: I_ExecuteProvider, this choice's proxy into the
        session -- pluggable wherever a local StageExecute is."""
        return ChoiceExecute(self, choice_name)

    # -- the places ----------------------------------------------------
    def _session_directory(self):
        """RETURN: Path, the session's sink directory, absolute."""
        return Path(self.configuration.test_directory) \
               / SESSION_DIRECTORY_NAME

    def _token(self, choice_name):
        """RETURN: str, the choice's token on the wire: its name, or
        '-' for the choice-less test."""
        return "-" if choice_name is None else str(choice_name)

    def _sink_pair(self, token):
        """
        RETURN: (str, str), the sink paths of that token, ABSOLUTE on the
                machine the session runs on -- '<test directory>/TMP/
                session/<file>--<choice>.out' and '.err'.

        ABSOLUTE (B-45, ruled 2026-12-13): a choice that changes the
        working directory must not lose the next choice's sinks. The
        session is always started by the hwut of the machine it runs on,
        in that machine's tree under its own HWUT_ROOT; so the path is
        that root's, never this caller's. A blank or a backslash in it
        travels escaped ('wire_word'), so a directory with a space is
        one field on the line.

        THE SAME KEY LAW AS A RECORD (configuration.key_name): the
        SOURCE FILE WHOLE, extension and all, then the choice. Named
        by the choice alone, 'test-implementation.lua' and
        'test-implementation.py' would write one another's sinks in
        one session directory -- and each would read the other's
        output as its own.
        """
        stem = self.configuration.key_name
        if token != "-": stem = "%s--%s" % (stem, token)
        base = os.path.join(os.path.abspath(
                   str(self.configuration.test_directory)),
                   SESSION_DIRECTORY_NAME, stem)
        return base + ".out", base + ".err"

    def _read_sinks(self, token):
        """
        RETURN: dict, {stdout, stderr} -- the sinks' texts; the files
                are deleted after reading, the transport leaves no
                residue.
        """
        out_rel, err_rel = self._sink_pair(token)
        directory = Path(self.configuration.test_directory)
        raw_db = {}
        for name, rel in ((STDOUT, out_rel), (STDERR, err_rel)):
            path = directory / rel
            #  STDOUT KEEPS EVERY BYTE THAT IS NOT UTF-8 DISTINCT (B-12):
            #  the verdict 'not-utf8' is read from it.
            raw_db[name] = path.read_text(
                encoding="utf-8",
                errors="surrogateescape" if name == STDOUT else "replace")
            path.unlink()
        return raw_db


def wire_word(text):
    """
    RETURN: str, 'text' as ONE field of a DOWN line: every backslash
            and every blank (space, TAB) preceded by a backslash -- 'odd
            dir' -> 'odd\\ dir'. A text without either travels as it is,
            so a runner that knows no escape reads what it always read.
    """
    return text.replace("\\", "\\\\").replace(" ", "\\ ") \
               .replace("\t", "\\\t")


class ChoiceExecute(I_ProxyProvider, I_ExecuteProvider):
    """ONE choice's proxy into the session: acts as if it executed,
    parks on the ticket, triggers when its multi says 'done'. Behind
    the interface, indistinguishable from a local StageExecute --
    which is the point."""

    def __init__(self, multi, choice_name):
        self._multi      = multi
        self.choice_name = choice_name

    @property
    def multi(self):
        """RETURN: MultiExecute, the session this proxy triggers on."""
        return self._multi

    async def supply(self, stop_event=None):
        """
        RETURN: Supply, product = (raw_db, None): the two channel
                subjects read from the sinks; the cadence is None --
                a sink has no arrival, and an unmeasured cadence is
                absent, never empty. Product None when the command did
                not execute or the session ended first; the report
                token speaks. A NON-ZERO status DELIVERS: the exit of
                the application is behavior, not provision failure --
                except 77, the device not reachable (DEVICE_UNREACHABLE).
        """
        session = self.multi
        if not session._started and not session.held_f:
            #  THE ONE-SHOT MODE: nobody holds the session -- run it
            #  for this one choice and spend it (the standalone law).
            await session.run([self.choice_name])
            ticket = session.submit(self.choice_name)
            answer = ticket.result()
        else:
            #  THE HELD MODE: an orchestrator opened the session and
            #  will close it; this choice submits its ticket and
            #  WAITS -- the session stays standing for its siblings.
            #  The first choice launches the process (E-196).
            await session.start()
            ticket = session.submit(self.choice_name)
            answer = await ticket
        record = (session.record,) if session.record is not None else ()
        match answer:
            case "fail":
                #  The application refused the choice, by name.
                return Supply(
                        product     = None,
                        report      = E_TestRunResult.TEST_APP_LAUNCH_FAILED,
                        record_list = record,
                        detail      = None)
            case "session-ended":
                #  THE WIRE FELL SILENT before this ticket was served.
                #  Which story is this choice's (O-21)?
                #    - the session died OF A CAP and THIS choice was in
                #      flight: the kill is its, named with its cap and
                #      its numbers, as the plain road names it;
                #    - the session died of a cap on ANOTHER choice, or
                #      simply ended: this one was never served -- not
                #      killed, never begun.
                report, detail = _session_gone_report(session, self.choice_name)
                self.detail = detail
                return Supply(
                        product     = None,
                        report      = report,
                        record_list = record,
                        detail      = detail)
            case _:
                #  THE SINKS MUST BE THERE. 'done' says the choice ran
                #  and its files are complete and closed; where one is
                #  absent the application said so and did not do it.
                #  THAT IS A REPORT, NOT AN EXCEPTION -- a missing file
                #  escaping here dies in the scheduler as a bare
                #  'Task exception was never retrieved', and the run
                #  loses the one thing it was for: a verdict with a
                #  reason.
                try:
                    raw_db = session._read_sinks(
                                     session._token(self.choice_name))
                except OSError:
                    return Supply(
                        product     = None,
                        report      = E_TestRunResult.TEST_APP_NO_OUTPUT,
                        record_list = record)
                #  THE CHOICE'S declared files, read NOW -- after this
                #  choice's 'done', which the token precedes; the
                #  process lives on for its siblings, so the process
                #  end can never be the reading point here
                #  (todo-1-judgement-timing). Read-and-remove PER
                #  CHOICE: B never reads A's leftover.
                missing_list = []
                missing = read_declared_files(session.configuration,
                                              self.choice_name, raw_db,
                                              missing_list)
                if answer == DEVICE_EXIT_CODE:
                    #  THE DEVICE IS NOT REACHABLE (intend/26 o-49), as on
                    #  the plain road: a failure, the output not compared.
                    self.detail = last_line_of(raw_db.get(STDERR))
                    return Supply(product     = None,
                                  report      = E_TestRunResult
                                                .DEVICE_UNREACHABLE,
                                  record_list = record,
                                  detail      = self.detail)
                #  A NEGATIVE STATUS IS A TERMINATING SIGNAL the app
                #  reported for one choice's command; where the
                #  session's own record names a cap, that is the
                #  reason, else the bare containment.
                if answer >= 0: report = E_TestRunResult.OK
                else:           report, self.detail = \
                                    _session_gone_report(session,
                                                         self.choice_name,
                                                         in_flight_f=True)
                if report is E_TestRunResult.OK and missing is not None:
                    #  Containment speaks first: a contained run
                    #  explains a missing file better than the file's
                    #  absence does. The file is named (B-35).
                    report = missing
                    self.detail = missing_detail_of(missing_list)
                #  STDOUT IS UTF-8 BY RULE (B-12), as on the plain road.
                from .core import utf8_fault_of
                utf8_fault = utf8_fault_of(raw_db.get(STDOUT) or "")
                if utf8_fault is not None:
                    raw_db[STDOUT] = raw_db[STDOUT].encode(
                        "utf-8", "surrogateescape").decode("utf-8",
                                                           "hwut-mark")
                    if report is E_TestRunResult.OK:
                        report = E_TestRunResult.NOT_UTF8
                        self.detail = "stdout is not UTF-8 -- %s; print " \
                                      "bytes as hex, or write them to a " \
                                      "file named in 'output'" % utf8_fault
                #  A '.txt' FILE IS UTF-8 BY RULE (run O-65), as stdout.
                txt_fault = txt_utf8_detail_of(raw_db)
                if txt_fault is not None and report is E_TestRunResult.OK:
                    report, self.detail = E_TestRunResult.NOT_UTF8, txt_fault
                #  A STATUS THE TEST DOES NOT MEAN (F-11), as on the
                #  plain road: judged where the stream is whole.
                if report is E_TestRunResult.OK and answer >= 0 \
                   and (pype_owned_f(session.configuration,
                                     self.choice_name)
                        or _terminated_f(raw_db.get(STDOUT))):
                    exit_detail = exit_detail_of(
                        session.configuration.choice_db.get(
                            self.choice_name), answer)
                    if exit_detail is not None:
                        report, self.detail = E_TestRunResult.EXIT_STATUS, \
                                              exit_detail
                return Supply(product     = (raw_db, None),
                              report      = report,
                              record_list = record,
                              detail      = getattr(self, "detail", None))


def _session_gone_report(session, choice_name, in_flight_f=None):
    """
    RETURN: [0] E_TestRunResult, what the session's end means for THIS
                choice: the cap's own token where the session died of
                a cap and this choice was the one in flight;
                'TEST_APP_SESSION_GONE' where another choice was, or
                the session ended without a cap before answering this
                one; 'TEST_APP_CONTAINED' for a terminating signal
                without a cap ('in_flight_f' True).
            [1] str, the cap and its numbers ('cap 4, peak 42') -- also
                for a choice never served where a cap ended the session;
                None where there is nothing to measure.

    'in_flight_f' None: decided from 'session.died_during'; True: the
    caller knows this choice's command was the one that ended.
    """
    record = session.record
    signalled_f = in_flight_f is True    # the caller saw a terminating signal
    if in_flight_f is None:
        token       = session._token(choice_name)
        in_flight_f = (session.died_during == token)
    containment = getattr(record, "containment", None)
    ended_by_cap_f = containment is not None \
                     and containment is not E_Containment.OK_COMPLETED \
                     and containment is not E_Containment.FAIL_COMPLETED
    if ended_by_cap_f and in_flight_f:
        return token_of(containment), detail_of(record, session.configuration.caps)
    #  A SIGNAL WITHOUT A CAP is a containment the table cannot name. An
    #  application that simply ENDED -- 'exit 7' before answering, its
    #  choice the one asked -- was not killed: it never served (E-196).
    if signalled_f:
        return E_TestRunResult.TEST_APP_CONTAINED, None
    #  A CAP ENDED THE SESSION ON ANOTHER CHOICE, OR WHILE NONE WAS ASKED
    #  (E-196): this one was never served, and the cap is said -- "process
    #  already dead" alone sent a reader looking for a crash.
    if ended_by_cap_f:
        return E_TestRunResult.TEST_APP_SESSION_GONE, \
               detail_of(record, session.configuration.caps)
    return E_TestRunResult.TEST_APP_SESSION_GONE, None


def _is_int(text):
    """RETURN: True, 'text' parses as an int (sign admitted)."""
    try:
        int(text)
        return True
    except ValueError:
        return False
