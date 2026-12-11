"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE SEAM BETWEEN SCHEDULER AND WORLD -- the dispatcher's
         interface, the record a piece of work comes back as, and what
         one execution of a plan came to. The scheduler itself is
         'workflow.py' (CWorkflowScheduler); it runs no process: running
         is operations' (P-1).

THE DISPATCHER (I_Dispatcher; spec/49 section 6, U-52, U-69) carries out
a CHUNK and answers one CRecord per task as each finishes. A chunk is
ONE task -- or the admissible choices of one LIVING application, one
after another (U-54). It is made per chunk by the scheduler's
'dispatcher_of' and gone after it. It takes no lock, writes no book,
decides no order.

    run(chunk)          -> async iterator of CRecord
    abort(key)          -> None     the task's work is to stop

THE DOORS (CDoorDispatcher): a dispatcher written as one coroutine per
kind of work -- the form a test's double and the real dispatcher are
written in. 'run(chunk)' is made from the doors.

    run_script(role, text)  -> bool     'on_entry' / 'on_exit'
    run_build(node)         -> bool     the build stood
    run_deploy(node)        -> bool     the deploy stood
    run_test(node)          -> bool     the verdict
    open_session(node)      -> bool     a living application stands for
                                        the chunk that begins with 'node'
    close_session(node)     -> None     and is let go of after it
______________________________________________________________________________
"""
from abc         import ABC, abstractmethod
from dataclasses import dataclass, replace

from ..plan.form  import E_TaskKind
from .state       import FAILURE_SET


class I_Dispatcher(ABC):
    """WHERE A CHUNK GOES. A failure is a VALUE (a record whose 'good_f'
    is False), never an exception."""

    @abstractmethod
    def run(self, chunk):
        """
        RETURN: async iterator of CRecord, one per task of 'chunk' (a
                sequence of plan nodes) as each finishes, in the order
                they finish.
        """

    async def abort(self, key):
        """
        RETURN: None. The work of the task of that key is to stop; its
                record, where it still comes, says how it ended. Nothing
                to stop here: a dispatcher that can, overrides.
        """
        return None

class CDoorDispatcher(I_Dispatcher):
    """A DISPATCHER WRITTEN AS DOORS: one coroutine per kind of work,
    each answering a bool. 'run(chunk)' walks the chunk and makes each
    task's record from its door's answer and from what the implementer
    says beside it, where it says anything:

        record_of(name)   the record the door itself made (a test run's,
                          with its booking); the door's answer else
        report_of(name)   the operation's own word for a failure
        detail_of(name)   the report's numbers
        label_of(name)    a TEST's label (the coverage run's)
        frame_exit_db     role -> how a frame script ended
    """

    async def run(self, chunk):
        """
        YIELD: [0] CRecord, of each task of 'chunk', in the chunk's
                   order: one task after another.

        A CHUNK OF A LIVING APPLICATION (its first task states a chunk
        key): the application is opened once, serves the chunk's
        choices one after another and is let go of -- whatever the
        choices came to. Where it cannot be opened, every choice of the
        chunk failed: 'session_refused', where the implementer has one,
        is told of each so that the record can say why.
        """
        if chunk and chunk[0].chunk_key() is not None:
            opened_f = bool(await self.open_session(chunk[0]))
            try:
                for node in chunk:
                    if opened_f:
                        good_f = await self.run_test(node)
                    else:
                        good_f  = False
                        refused = getattr(self, "session_refused", None)
                        if refused is not None: refused(chunk[0], node)
                    yield self.record_made(node, bool(good_f))
            finally:
                if opened_f: await self.close_session(chunk[0])
            return
        for node in chunk:
            if   node.kind is E_TaskKind.FRAME:
                good_f = await self.run_script(node.role, node.command)
            elif node.kind is E_TaskKind.BUILD:
                good_f = await self.run_build(node)
            elif node.kind is E_TaskKind.DEPLOY:
                good_f = await self.run_deploy(node)
            else:
                good_f = await self.run_test(node)
            yield self.record_made(node, bool(good_f))

    def record_made(self, node, good_f):
        """
        RETURN: CRecord, what the task of 'node' came to: the door's
                own record where it made one, the bare verdict else;
                report, detail, label and a frame's exit added where
                the implementer states them.
        """
        name   = node.name()
        record = getattr(self, "record_of", lambda name: None)(name)
        if record is None: record = CRecord(name=name, good_f=good_f)
        said = {}
        for field_name, reader_name in (("report", "report_of"),
                                        ("detail", "detail_of")):
            reader = getattr(self, reader_name, None)
            if reader is not None and getattr(record, field_name) is None:
                said[field_name] = reader(name)
        if node.kind is E_TaskKind.TEST:
            reader = getattr(self, "label_of", None)
            if reader is not None: said["label"] = reader(name)
        if node.kind is E_TaskKind.FRAME:
            said["exit"] = getattr(self, "frame_exit_db", {}).get(node.role)
        return replace(record, **said) if said else record

    @abstractmethod
    async def run_script(self, role, command):
        """
        RETURN: bool, True where the frame script stood.

        'role' is 'on_entry' or 'on_exit'; 'command' the directory's
        own string.
        """

    @abstractmethod
    async def run_build(self, node):
        """RETURN: bool, True where the build action stood."""

    async def run_deploy(self, node):
        """
        RETURN: bool, True where the application's deploy stood.
                False here: a dispatcher that knows no deploy cannot
                stand one, and the deploy's tests FAIL with it.
        """
        return False

    @abstractmethod
    async def open_session(self, node):
        """
        RETURN: bool, True where the living application of the TEST
                node 'node' stands for the chunk that begins with it.
        """

    async def close_session(self, node):
        """
        RETURN: None. The living application opened for the chunk that
                began with 'node' is let go of. Nothing to let go of
                here: a dispatcher that holds one, overrides.
        """
        return None

    @abstractmethod
    async def run_test(self, node):
        """RETURN: bool, the verdict of the test run -- True where the
        test stood."""


@dataclass(frozen=True, slots=True)
class CRecord:
    """WHAT ONE TASK CAME TO, as the dispatcher hands it back (spec/49
    section 6; U-37, U-69): one per task of a chunk. A BUILD, a DEPLOY
    and a FRAME task say 'good_f' and what stands beside it; a
    TEST carries what the book is owed. The dispatcher writes no book;
    the orchestrator's bookkeeper records from this.

        name      the node's name
        good_f    the work stood: the verdict, the build, the launch,
                  the script
        report    the operation's own word for a failure; None else
        detail    the report's numbers or the constraints' findings;
                  None where it carries none
        out_db    subject name -> path of the candidate the run wrote
                  into OUT/ (the OUT file travels with the record);
                  None where nothing was recorded
        test      the application's key in the book
        choice    the choice; None where the application has none
        booking   'booking(bookkeeper) -> str | None' writes what the
                  book has still to be told -- verdict, report, notes --
                  through the bookkeeper of whoever keeps the book, and
                  answers a NOTE where it has one to say; opaque here.
                  None where nothing is owed to the book.
        label     a TEST's label beside its verdict (the coverage run's:
                  the book's verdict token or None, and whether it
                  deviates); None where the run has none
        exit      how a FRAME script ended where it did not end well:
                  'exited <n>' or 'ended: <how>'; None else
        log       a platform's step: the file holding its raw output,
                  where it failed and wrote one; None else
        outcome   a test run: the Outcome its booking writes -- what a
                  remote host's daemon sends home to be booked there
                  (spec/50 s.9); None else"""
    name:     str
    good_f:   bool
    report:   str | None    = None
    detail:   str | None    = None
    out_db:   object        = None
    test:     str | None    = None
    choice:   str | None    = None
    booking:  object        = None
    label:    object        = None
    exit:     str | None    = None
    log:      str | None    = None
    outcome:  object        = None


@dataclass(frozen=True, slots=True)
class CRunReport:
    """WHAT ONE EXECUTION OF ONE PLAN CAME TO.

    'dispatched' is what the scheduler actually started, in start
    order, by key; the state of every node stands in 'state_db', the
    FRAME nodes' among them. 'entry_f' and 'exit_f' are 'None': the
    frame is tasks of the plan now (spec/49), and the fields stay for
    whoever still reads them."""
    entry_f:    bool | None
    exit_f:     bool | None
    state_db:   dict
    dispatched: tuple = ()

    def failure_db(self):
        """
        RETURN: dict, name -> E_TaskState, every node that failed:
                ENDED_BAD, UNSUPPORTED or MISDEP.
        """
        return {name: state for name, state in self.state_db.items()
                if state in FAILURE_SET}

    def good_f(self):
        """
        RETURN: bool, True where no node failed. The frame scripts'
                outcomes ('entry_f', 'exit_f') are said, never judged
                (ruled 2026-10-17).
        """
        return not self.failure_db()
