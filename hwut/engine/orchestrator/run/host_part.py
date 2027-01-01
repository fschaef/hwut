"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE PART OF ANOTHER HOST (spec/63 section 14; spec/50 section 9): the
         cases of a run whose toolbox is there. The host is walked through its
         steps ('platforms/host.py'); its daemon runs the part; every case
         event comes back into this run's stream as it happens, every record
         is booked here.
         A RUNNER, WHICH ANSWERS BY A REPORT (spec/63 section 15, D-55), is walked
         through the same steps, asked of its report
         ('platforms/reported_host.py'): nothing of it is started.

    host_part_tuple(places, wish)       the parts of a run, before it starts
    CHostPart(part, ...).run(told_db)   one of them, carried out: its host
                                        is handed ITS PLAN (intend/82 H-2)

WHO GETS WHICH CASES: THE CUT ('plan/share.py') -- every host of the list of
a toolbox has its share, with a wire or without (S-5d; until then the first
host with a wire had them all, D-31). For runners, what
'hwut.plan --json' wrote for them is what this run expects of them; one of
them without a case and without a report is no part.

WHERE THE RUN READS REPORTS, A CASE THAT SEVERAL SAY SOMETHING OF IS BOOKED
ONCE, as their fold ('report_fold.py'), by the bookkeeper's side of the run
('run_book.py'): a part hands every record there and books nothing itself.
______________________________________________________________________________
"""
import asyncio
import os

from ...                import platforms
from ...platforms.report import OUTPUT_KIND, task_of
from ...protocol.failure_class import E_FailureClass, class_of
from ....auxiliary      import revision
from ..plan.wish        import LOCAL_PLATFORM
from .host_record       import fault_of_output

#  WHAT THE RUN OF ANOTHER HOST SENDS ON INTO THIS ONE'S STREAM: the cases
#  and their frame; its tree and directory frames are its own.
HOST_FORWARD_KIND_SET = frozenset(("run-begun", "run-ended", "file-ended",
                                   "frame",
                                   "fault", "refused", "platform-failed"))
#  THOSE OF THEM THAT ARE OF ONE CASE.
CASE_KIND_SET         = frozenset(("run-begun", "run-ended", "file-ended"))


def handed_db_of(hosts, name):
    """RETURN: dict, what the host 'name' of the CHosts 'hosts' must know to
    place the cases of its plan as they were placed here: 'provides', the
    tools that the hosts file says it has; 'caps', the limits that it states
    (empty: none); 'toolless', whether the cases that need no tool are its
    own. A WIRE BRINGS IT, AND THE FILE OF A SHARE HOLDS IT: one maker."""
    caps = hosts.caps_of(name)
    return {"provides": list(hosts.tools_of(name)),
            "caps":     {} if caps is None else caps.data(),
            "toolless": name in hosts.toolless_tuple}


def host_part_tuple(places, wish, share_tuple):
    """
    RETURN: tuple of (str, Host, tuple, dict), per other host of the hosts
            file that has cases of the run ('places', a CCasePlaces): its
            name; the host, UNPREPARED; its cases, (test, choice) -- ITS
            SHARE OF THE CUT 'share_tuple' ('plan/share.py'), with a wire or
            without (spec/63 S-5d) --; what its daemon must know to place
            the cases of its plan as they were placed here: the tools
            that it provides.
    """
    hosts = wish.hosts
    if hosts is None or not (places.host_part_db or hosts.reports): return ()
    asked     = revision_asked(places.outermost)
    directory = os.path.dirname(os.path.abspath(hosts.file))
    share_db  = {share.host: tuple(sorted(share.case_tuple, key=str))
                 for share in share_tuple}

    def part_of(name, host):
        """RETURN: tuple, the part of the host 'name', reached as 'host'."""
        return (name, host, share_db.get(name, ()),
                handed_db_of(hosts, name))

    wired = tuple(
        part_of(name, platforms.Host(hosts.host(name), places.outermost,
                                     asked, directory))
        for name in sorted(share_db)
        if name != LOCAL_PLATFORM and hosts.live_f(name) and share_db[name])
    return wired + _reported_part_tuple(places, hosts, asked, part_of,
                                        wish.host_out_f)


def _reported_part_tuple(places, hosts, asked, part_of, out_f):
    """RETURN: tuple, as 'host_part_tuple' answers it: the parts of the hosts
    that answer by a report -- each with its share of the cut; one without
    a case, where its report stands all the same. A host of which 'out_f'
    says True -- '--exclude-host' takes it out, '--host' names others -- is
    no part: its report is not read."""
    if hosts.reports is None: return ()
    part_list = []
    for name in hosts.reported_tuple():
        if out_f(name): continue
        part = part_of(name, platforms.ReportedHost(
                                 hosts.host(name), places.outermost, asked,
                                 hosts.reports))
        if part[2] or os.path.isfile(part[1].path): part_list.append(part)
    return tuple(part_list)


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
    another host sent; 'book' is the bookkeeper's side of the run, to which
    the host's records are handed ('run_book.CRunBook')."""

    def __init__(self, part, tree_plan, emit, put, book, others_f=False):
        self.name, self.host, self.case_tuple, self.order = part
        #  THE FALLBACK (spec/63 S-6): 'others_f' -- another host could
        #  take over what this one leaves; then the run says where the
        #  cases went, and this part counts none as skipped. 'lost_f': a
        #  step of the host failed; the cases with a record.
        self._others_f    = others_f
        self.lost_f       = False
        self._record_set  = set()
        #  (directory, task) of the cases that the host left untested by
        #  what it did not PROVIDE -- a tool, a toolbox --: not shown, not
        #  counted here; another host is asked.
        self._handed_on_set = set()
        self._tree_plan   = tree_plan
        self._emit        = emit
        self._put         = put
        self._book        = book
        self._loop        = asyncio.get_running_loop()
        self._record_n    = 0          # 'platform.record's heard
        #  A RECORD IS BOOKED WHEN THE 'run-ended' OF ITS CASE HAS PASSED:
        #  (directory, task) -> the record that came before that event; the
        #  cases whose event came before their record.
        self._waiting_db  = {}
        self._ended_set   = set()
        #  (directory, task) -> the 'case.output's of a red case: they come
        #  before its record and are handed on with it.
        self._output_db   = {}
        self._good_f      = True
        self._fail_n      = 0
        self._skip_n      = 0
        #  WHERE THE HOST ANSWERS BY A REPORT: the fold says which of its
        #  cases this run shows; the failed ones it does not show are not
        #  counted twice.
        self._fold        = tree_plan.report_fold \
                            if hasattr(self.host, "record_tuple") else None
        self._hidden_fail_n = 0

    async def run(self, told_db):
        """
        RETURN: (bool, int, int), good, the failed cases, and those WITHOUT
        A RESULT (untested): what the host did not run of its plan.
        'told_db' is what the host is told with its part: its plan, as
        data, and what governs the run ('CTreeRun._order_of').

        A STEP THAT FAILS IS THE HOST'S: the NOTE after RESULTS, exit 4, its
        cases not run, not booked. A failure on the way back is said, and
        skips nothing.
        """
        for step in ("check", "setup"):
            if not await self._stepped(step): return self._result()
        if await self._stepped("launch"):
            try:
                await self._stepped("active", self._part_run, told_db)
            finally:
                await self._stepped("shutdown", skipped_f=False)
                await self._stepped("teardown", skipped_f=False)
                #  A RECORD WHOSE 'run-ended' NEVER CAME is owed to the book
                #  all the same.
                await asyncio.sleep(0)
                for message in self._waiting_db.values(): self._kept(message)
                self._waiting_db = {}
        else:
            await self._stepped("teardown", skipped_f=False)
        await asyncio.sleep(0)                 # the last forwards land
        return self._result()

    def _result(self):
        """RETURN: (bool, int, int), what 'run' answers."""
        return self._good_f, self._fail_n, self._skip_n

    def order_of(self, told_db):
        """RETURN: dict, the order 'plan.run' as the host gets it: 'told_db'
        -- its plan and what governs the run --, where the toolboxes are,
        and the 'jobs' of the host, where its entry states them."""
        run_db = dict(told_db.get("run") or {})
        if self.host.job_n() is not None: run_db["jobs"] = self.host.job_n()
        return dict(self.order, **dict(told_db, run=run_db))

    def _part_run(self, told_db):
        """RETURN: CStepResult, what the daemon came to with its part, the
        order 'order_of(told_db)'."""
        return self.host.run_part(self.order_of(told_db),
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
        left_n = self._left_n()
        if skipped_f: self.lost_f = True
        if skipped_f and not self._others_f: self._skip_n += left_n
        said = "" if not skipped_f or not left_n \
               else "; %i case(s) without a result there" % left_n \
               if self._others_f \
               else "; %i case(s) skipped, not booked" % left_n
        self._emit("platform-failed", name=self.name, step=step, host=True,
                   failure=result.failure.value,
                   text="%s%s" % (result.remedy, said),
                   **({"taken_over": True}
                      if skipped_f and self._others_f else {}))
        return False

    def _handed_on_f(self, event):
        """RETURN: bool, True where 'event' ends a case WITHOUT A RESULT BY
        WHAT THE HOST DID NOT PROVIDE ('failure_class' PROVISION) and
        another host could take it: the case is asked elsewhere, and this
        end of it is not said."""
        return self._others_f and event.get("kind") == "run-ended" \
               and bool(event.get("skipped")) \
               and class_of(event.get("report")) is E_FailureClass.PROVISION

    def left_case_tuple(self):
        """RETURN: tuple, the cases of the part for another host to take
        over -- (test below the root, choice) --: those without a record,
        where the host failed; those that it left untested by what it did
        not provide, else. Empty where no other host could."""
        if not self._others_f: return ()
        if self.lost_f:
            return tuple(case for case in self.case_tuple
                         if case not in self._record_set)
        return tuple(
            (test, choice) for test, choice in self.case_tuple
            if (os.path.dirname(test), task_of(os.path.basename(test),
                                               choice)) in self._handed_on_set)

    def _left_n(self):
        """RETURN: int, the cases of the part that nothing was said of: by
        the host, or -- where the run reads reports -- by any host."""
        if self._fold is None:
            return len(self.case_tuple) - self._record_n
        return sum(1 for test, choice in self.case_tuple
                   if not self._fold.held_f(
                              {"directory": os.path.dirname(test),
                               "test":      os.path.basename(test),
                               "choice":    choice}))

    def _heard(self, message):
        """RETURN: None. A message of the daemon, in its part."""
        if message.get("kind") == "platform.record":
            self._record_heard(message)
        if message.get("kind") == OUTPUT_KIND:
            self._output_heard(message)
        if message.get("kind") != "run.event": return
        event = dict(message.get("event") or {})
        if event.get("kind") == "tree-done":
            self._fail_n += int(event.get("fail_n") or 0) \
                            - self._hidden_fail_n
            #  WHAT THE HOST LEFT WITHOUT A RESULT. It wishes nothing, so
            #  its 'skip_n' is none of today's; a host of the build before
            #  2026-12-28 said its untested cases under that key.
            self._skip_n += int(event.get("untested_n") or 0) \
                            + int(event.get("skip_n") or 0) \
                            - len(self._handed_on_set)
            self._good_f &= bool(event.get("good"))
        elif event.get("kind") not in HOST_FORWARD_KIND_SET:
            return
        elif self._handed_on_f(event):
            self._handed_on_set.add((event.get("directory"),
                                     event.get("task")))
        else:
            #  WHAT THE DAEMON CALLS 'local' IS ITS HOST, not this one.
            if event.get("kind") == "platform-failed" \
               and event.get("name") == LOCAL_PLATFORM:
                event.update(name=self.name, host=True)
            if event.get("kind") == "platform-failed" and self._others_f:
                #  WHAT THE HOST DID NOT PROVIDE IS ASKED ELSEWHERE: the
                #  run is not incomplete by it; where nobody is left, the
                #  run says so itself.
                event["taken_over"] = True
                event["text"] = str(event.get("text", "")).replace(
                    "skipped, not booked", "without a result there")
            if self._shown_f(event):
                self._loop.call_soon_threadsafe(self._put, event)
            if event.get("kind") == "run-ended": self._ended_heard(event)

    def _record_heard(self, message):
        """
        RETURN: None. The record 'message' of a case is on its way to the
                book: handed on now, where the 'run-ended' of its case has
                passed; kept until then, else.

        BOOKED AS IT IS HEARD, AFTER ITS CASE IS SAID (intend/82 H-4, ruled
        2026-12-28 "(b)": "the bookkeeper books when the event arrives").
        A daemon sends the record of a case BEFORE the event of its end --
        its events wait in its own stream --, so the two are matched here.
        It was "booked when the part has ended" (O-48 amended).
        """
        self._record_n += 1
        #  The case's NAME, as a plan's part names it: with '/'.
        self._record_set.add((os.path.normpath(os.path.join(
                                  str(message.get("directory")),
                                  str(message.get("test"))))
                                     .replace(os.sep, "/"),
                              message.get("choice")))
        key = (message.get("directory"),
               task_of(message.get("test"), message.get("choice")))
        if key in self._ended_set:
            self._loop.call_soon_threadsafe(self._kept, message)
        else:
            self._waiting_db[key] = message

    def _output_heard(self, message):
        """RETURN: None. The 'case.output' 'message' is kept for the record of
        its case; what is none of that form is said as the host's failure."""
        fault = fault_of_output(message)
        if fault is not None:
            self._loop.call_soon_threadsafe(self._book.output_refused,
                                            self.name, fault)
            return
        self._output_db.setdefault(
            (message["directory"], task_of(message["test"],
                                           message["choice"])),
            []).append(message)

    def _ended_heard(self, event):
        """RETURN: None. The 'run-ended' 'event' of the host has passed: the
        record of its case, where it came before, is handed on behind it."""
        key = (event.get("directory"), event.get("task"))
        self._ended_set.add(key)
        message = self._waiting_db.pop(key, None)
        if message is not None:
            self._loop.call_soon_threadsafe(self._kept, message)

    def _shown_f(self, event):
        """RETURN: bool, True where the event 'event' of the host's run is
        handed on. Of a case that several hosts report, the run shows the
        events of one ('report_fold.py'); a failed case of this host that it
        does not show is counted here, and by who shows it or by the bookkeeper
        of the run ('run_book.py') -- not twice."""
        if self._fold is None or event.get("kind") not in CASE_KIND_SET \
           or self._fold.shown_f(self.name, event): return True
        if event.get("kind") == "run-ended" and event.get("good") is False:
            self._hidden_fail_n += 1
        return False

    def _kept(self, message):
        """RETURN: None. The record 'message' is handed to the bookkeeper's
        side of the run, which books it -- alone, or as one of those of its
        case where the run reads reports ('run_book.CRunBook') --, with what
        the case printed, where it is red."""
        key = (message.get("directory"),
               task_of(message.get("test"), message.get("choice")))
        self._book.heard(self.name, message.get("directory"), message,
                         output_tuple=tuple(self._output_db.pop(key, ())))
