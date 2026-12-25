"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE PART OF ANOTHER HOST (spec/63 section 14; spec/50 section 9): the
         cases of a run whose toolbox is there. The host is walked through its
         steps ('platforms/host.py'); its daemon runs the part; every case
         event comes back into this run's stream as it happens, every record
         is booked here.

    host_part_tuple(places, wish)       the parts of a run, before it starts
    CHostPart(part, ...).run(argv)      one of them, carried out
______________________________________________________________________________
"""
import asyncio
import os

from ...                import platforms
from ....auxiliary      import revision
from ..plan.wish        import LOCAL_PLATFORM

#  WHAT THE RUN OF ANOTHER HOST SENDS ON INTO THIS ONE'S STREAM: the cases
#  and their frame; its tree and directory frames are its own.
HOST_FORWARD_KIND_SET = frozenset(("run-begun", "run-ended", "file-ended",
                                   "frame",
                                   "fault", "refused", "platform-failed"))


def host_part_tuple(places, wish):
    """
    RETURN: tuple of (str, Host, tuple, dict), per other host of the hosts
            file that has cases of the run ('places', a CCasePlaces): its
            name; the host, UNPREPARED; its cases, (test, choice); what its
            daemon must know to choose the same cases: which toolbox is on
            which host, and what 'local' lacks.
    """
    if not places.host_part_db: return ()
    hosts = wish.hosts
    order = {"toolbox_host": {name: hosts.host_of(name) for name in
                              dict.fromkeys([box for box, _ in places.defined]
                                            + [LOCAL_PLATFORM])},
             "local_absent": sorted({tool for decision
                                     in places.decision_db.values()
                                     for tool, _ in decision.absent_tuple})}
    asked = revision_asked(places.outermost)
    return tuple(
        (name, platforms.Host(hosts.host(name), places.outermost, asked,
                              os.path.dirname(os.path.abspath(hosts.file))),
         tuple(sorted(case_set, key=str)), order)
        for name, case_set in sorted(places.host_part_db.items()))


def revision_asked(root):
    """RETURN: CRevisionAsked, the revision of the project at 'root' and the
    calls that answered it; without calls, where it is named by hand."""
    found = revision.obtain(root)
    if revision.hand_named_f(root):
        return platforms.CRevisionAsked(found.revision)
    value_db = revision._get_data_db(root)
    return platforms.CRevisionAsked(
        found.revision, revision.command_of(value_db["revision"]),
        revision.command_of(value_db["local_changes_detect"]),
        found.changes_f())


class CHostPart:
    """One part, 'part' as 'host_part_tuple' answers it, of the run of
    'tree_plan'. 'emit' says an event of this run, 'put' hands on one that
    another host sent."""

    def __init__(self, part, tree_plan, emit, put):
        self.name, self.host, self.case_tuple, self.order = part
        self._tree_plan   = tree_plan
        self._emit        = emit
        self._put         = put
        self._loop        = asyncio.get_running_loop()
        self._record_list = []         # 'platform.record', as they come
        self._good_f      = True
        self._fail_n      = 0
        self._skip_n      = 0

    async def run(self, argv):
        """
        RETURN: (bool, int, int), good, the failed cases, the skipped ones.

        A STEP THAT FAILS IS THE HOST'S: the NOTE after RESULTS, exit 4, its
        cases not run, not booked. A failure on the way back is said, and
        skips nothing.
        """
        for step in ("check", "setup"):
            if not await self._stepped(step): return self._result()
        if await self._stepped("launch"):
            try:
                await self._stepped("active", self._part_run, argv)
            finally:
                await self._stepped("shutdown", skipped_f=False)
                await self._stepped("teardown", skipped_f=False)
                for message in self._record_list: self._booked(message)
        else:
            await self._stepped("teardown", skipped_f=False)
        await asyncio.sleep(0)                 # the last forwards land
        return self._result()

    def _result(self):
        """RETURN: (bool, int, int), what 'run' answers."""
        return self._good_f, self._fail_n, self._skip_n

    def _part_run(self, argv):
        """RETURN: CStepResult, what the daemon came to with its part; 'argv'
        the command line of this run, 'jobs' of the host added."""
        if self.host.job_n() is not None:
            argv = tuple(argv) + ("--jobs=%i" % self.host.job_n(),)
        return self.host.run_part(dict(self.order, argv=list(argv)),
                                  os.path.abspath(self._tree_plan.root),
                                  self._heard)

    async def _stepped(self, step, function=None, *word_tuple,
                       skipped_f=True):
        """RETURN: bool, True where the step 'step' of the host -- 'function'
        with 'word_tuple', where one is given -- did what it is for; else its
        NOTE is said, and what of the part did not run is skipped, where
        'skipped_f'."""
        result = await self._loop.run_in_executor(
                     None, function or getattr(self.host, step), *word_tuple)
        if result.good_f: return True
        left_n = len(self.case_tuple) - len(self._record_list)
        if skipped_f: self._skip_n += left_n
        self._emit("platform-failed", name=self.name, step=step, host=True,
                   failure=result.failure.value,
                   text="%s%s" % (result.remedy,
                                  "; %i case(s) skipped, not booked" % left_n
                                  if skipped_f else ""))
        return False

    def _heard(self, message):
        """RETURN: None. A message of the daemon, in its part."""
        if message.get("kind") == "platform.record":
            #  BOOKED WHEN THE PART HAS ENDED (O-48 amended): the far side
            #  holds the directory's lock while it runs there.
            self._record_list.append(message)
        if message.get("kind") != "run.event": return
        event = dict(message.get("event") or {})
        if event.get("kind") == "tree-done":
            self._fail_n += int(event.get("fail_n") or 0)
            self._skip_n += int(event.get("skip_n") or 0)
            self._good_f &= bool(event.get("good"))
        elif event.get("kind") in HOST_FORWARD_KIND_SET:
            self._loop.call_soon_threadsafe(self._put, event)

    def _booked(self, message):
        """RETURN: None. The record 'message' is in the book of its directory,
        with the very code that books one of this host."""
        from ....services.lib.run.daemon import outcome_of
        from .dispatcher import _booking, bookkeeper_of
        try:
            outcome = outcome_of(message)
        except Exception as error:                      # noqa: BLE001
            #  DATA COMING BACK IS UNTRUSTED (U-32): a record that may not be
            #  read is the host's failure -- never built here.
            self._emit("platform-failed", name=self.name, step="active",
                       host=True, failure="NOT FUNCTIONAL",
                       text="its record of '%s' may not be read (%s); not "
                            "booked" % (message.get("test"), error))
            return
        entry = next((entry for entry in self._tree_plan
                      if entry.directory == message.get("directory")), None)
        if outcome is None or entry is None: return
        path = os.path.normpath(os.path.join(self._tree_plan.root,
                                             entry.directory))
        try:
            _booking(bookkeeper_of(path, entry), outcome, message.get("test"),
                     message.get("choice"))
        except Exception as error:                      # noqa: BLE001
            self._emit("fault", directory=entry.directory,
                       text="the record of '%s' from host '%s' was not "
                            "booked: %s" % (message.get("test"), self.name,
                                            error))
