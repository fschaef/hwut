"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: TIER 1, THE PLAIN CONSOLE REPORT (D-1) -- the flow as the
         body, the DIRECTORIES roll-call after it, FAILURES last.

One line per event as it arrives:

    hh:mm:ss | NNN | [EVENT] base [choice] ...

'hh:mm:ss' is the event's own 'when' relative to the stream's first --
the display NEVER reads a clock of its own; a 'when' that is not an
ISO instant prints verbatim, right-aligned. 'NNN' is the count of
parallel executions AFTER the event. NO ABBREVIATION IS GENERATED for
a directory: it is named IN FULL, once, on its own banner line ('DIR')
when the run enters it -- every line beneath speaks of what ran, not
of where, until the next banner says otherwise. '[SKIP ]' marks a
'run-ended' that never had a 'run-begun' -- a node that never ran must
not claim it did.

PENDING RATIONALE: this supersedes D-1's 'NICK:base' column, E-30's
repeat mark and E-33's badge-arrow and single-directory elision, on
Frank-Rene's direct instruction (2026-08-31); the RATIONALE entries
themselves are not yet rewritten -- see the component's DISCUSSIONS.

Every token on a line is English through 'word.phrase()' -- one
vocabulary, one reading (D-6). An unknown event kind is ignored; an
unknown verdict reads not-ok (the stability promise).

THE TIERS (D-5), each a strict subset of the one above:

    VERBOSE   every event as it arrives, the swallowed ones included
    PLAIN     the flow, the roll-call, FAILURES
    QUIET     no flow; the roll-call, FAULTS met, FAILURES
    SILENT    nothing on stdout; faults go to 'write_error', prefixed
              and nicknamed exactly as in the flow

LAYERING LAW: this component imports the orchestrator's vocabulary,
receiver and summary; NOTHING imports display back. The queue is the
only door.
______________________________________________________________________________
"""
import os
import time

from datetime import datetime
from enum     import Enum

from ..protocol.receiver import CRunReportReceiver
from hwut.auxiliary.shown_path import shown_path
from ..protocol.summary  import fold
from ..protocol.vocabulary import NOT_RENEWED
from .word                       import CInk
from .vocabulary                 import RUN_VOCABULARY


#  THE FRAME'S ORDER, and how many runs a frame note names one by one.
FRAME_ROLE_ORDER = ("on_entry", "on_before_test", "on_after_test", "on_exit")
RUN_SHOWN_N      = 8


def frame_note_line_list(note_list, run_n):
    """
    RETURN: list of str, the lines of ONE directory's frame note (see
            'CPlainDisplay._write_frame_notes'), from 'note_list' --
            (role, exit, command), the role 'on_after_test of <run>'
            around a test run -- and 'run_n', the test runs the
            directory ran.
    """
    entry_list = []                 # (role, run, code, stderr, command)
    for role, exit, command in note_list:
        base, _of, run = role.partition(" of ")
        code, _sep, said = exit.partition(" -- ")
        entry_list.append((base, run, code, said, command))
    said_set = {e[3] for e in entry_list}
    shared   = said_set.pop() if len(said_set) == 1 \
                                    and len(entry_list) > 1 else None

    def rank(base):
        """RETURN: int, the place of 'base' in the frame's order."""
        return FRAME_ROLE_ORDER.index(base) \
               if base in FRAME_ROLE_ORDER else len(FRAME_ROLE_ORDER)

    group_db = {}                   # (base, code, command) -> [(run, said)]
    for base, run, code, said, command in entry_list:
        group_db.setdefault((base, code, command), []).append((run, said))
    role_w = max(len(base) for base, *_ in group_db)
    code_w = max(len(code) for _b, code, _c in group_db)
    def counted(run_list):
        """RETURN: (list, bool, str), the runs named, sorted; whether
        they are all the directory ran; 'all N runs', 'k of N runs', or
        '' for a frame script."""
        named   = sorted(run for run, _said in run_list if run)
        whole_f = bool(named) and bool(run_n) and len(set(named)) >= run_n
        if not named: return named, whole_f, ""
        if whole_f:   return named, whole_f, "all %i runs" % len(named)
        return named, whole_f, "%i of %i runs" % (len(named),
                                                  max(run_n, len(named)))

    count_w = max(len(counted(r)[2]) for r in group_db.values())
    line_list = []
    for (base, code, command), run_list in sorted(
            group_db.items(), key=lambda kv: (rank(kv[0][0]), kv[0][1])):
        named, whole_f, count = counted(run_list)
        cell_list = [base.ljust(role_w), code.ljust(code_w)] \
                    + ([count.ljust(count_w)] if count_w else []) \
                    + (["$ %s" % command] if command else [])
        line_list.append("  ".join(cell_list).rstrip())
        if not named:
            if shared is None and run_list[0][1]:
                line_list.append("    -- %s" % run_list[0][1])
            continue
        #  A STDERR LINE THE GROUP SHARES stands once under its head.
        group_said = {said for _run, said in run_list}
        uniform = group_said.pop() if shared is None \
                                      and len(group_said) == 1 else None
        if uniform: line_list.append("    -- %s" % uniform)
        if whole_f and (shared is not None or uniform is not None): continue
        each_f = shared is None and uniform is None
        run_w  = max(len(run) for run in named[:RUN_SHOWN_N])
        for run, said in sorted(run_list)[:RUN_SHOWN_N]:
            line_list.append("    %s" % ("%s  -- %s" % (run.ljust(run_w), said)
                                         if each_f and said else run))
        if len(named) > RUN_SHOWN_N:
            line_list.append("    ... (+%i)" % (len(named) - RUN_SHOWN_N))
    if shared:
        line_list.append("stderr (all): %s" % shared)
    return line_list


class E_Tier(Enum):
    VERBOSE = "verbose"
    PLAIN   = "plain"
    QUIET   = "quiet"
    SILENT  = "silent"


def _split_node(node):
    """
    RETURN: [0] str, the node's base name -- the file, or the whole
                'build[...]' / 'session[...]' spelling.
            [1] str, the choice, where the node carries one; None
                else.
    """
    if node.startswith(("build[", "session[")): return node, None
    base, _, choice = node.partition(" ")
    return base, (choice if choice else None)


def _instant(when):
    """
    RETURN: float, the instant as seconds since the epoch, where
            'when' parses as ISO-8601.
            None, where it does not -- a stream whose instants cannot
            be read holds nothing back, which is the safe way to be
            wrong about a clock.
    """
    try:
        return datetime.fromisoformat(str(when)).timestamp()
    except (ValueError, TypeError):
        return None


def _display_name(node):
    """
    RETURN: str, the node as the eye reads it: 'base choice' where a
            choice stands, the base alone else.

    NO BRACES ROUND THE CHOICE. The flow gives the choice a column of
    its own, and a column needs no bracket to say where it begins --
    the brackets were doing what alignment now does, and doing it
    with punctuation the eye must step over.
    """
    base, choice = _split_node(node)
    if choice is None: return base
    return "%s %s" % (base, choice)


#  THE BLANK BETWEEN AN APPLICATION'S NAME AND ITS FIRST CHOICE. The
#  choice column itself is not fixed tree-wide: each application sets
#  its own from its own name, and the ':' lines beneath it hold that
#  width ('_run_body'). A new application opens a new column.
#
#  TWO BLANKS, NOT A FIELD. The choice belongs to the name beside it,
#  and a wide gap reads as two columns that have nothing to do with
#  each other.
CHOICE_GAP = 2

#  The blank before a HINTS briefing, which IS a column of its own and
#  wants to be seen as one.
BRIEF_GAP = 3

#  A REFUSAL THAT KNOWS ITS REMEDY carries it behind this mark, on its
#  one line: '<what is refused> => <what lifts it>' (D-42).
REMEDY_MARK = " => "

#  THE DIRECTORIES TREE. Indented off the left margin so the block
#  reads as a figure rather than as more lines of report; the tag
#  right-aligned in its own width, the count beyond it in its own.
TREE_INDENT = "   "
#  EVERY '[...]' ENDS IN ONE COLUMN: the tag is padded to this width, and
#  '[UNTESTED]', one wider, takes its column from the dots before it ('fill'
#  is what the right side leaves). The flow's tags right-align by
#  construction (the dotted fill is measured to 'width').
TAG_WIDTH   = 9
COUNT_WIDTH = 9


def _dot_space_fill(width):
    """
    RETURN: str, '. . . .' of exactly 'width' characters -- a rule
            light enough to stand beside the tree's own connectors
            without reading as another one of them.
    """
    return (". " * (width // 2 + 1))[:width]


#  NO RESULT (ruled 2026-12-28: a result is OK, FAIL or UNTESTED, everything
#  else is the why, and it stands before the mark; D-53): a case that came to
#  none, a directory none of whose cases came to one (D-106), and what was
#  refused.
TAG_UNTESTED = "[UNTESTED]"

#  The why of what was refused; its reason stands in the block 'REFUSED'.
WORD_REFUSED = "refused"


def _connector(junction_f, branch_f, last_f):
    """RETURN: str, what joins a node of the final tree to the bar above it:
    a JUNCTION ('junction_f') ends in a dot, a LEAF in one blank, a place
    that also branches ('branch_f') in two; the last of its level
    ('last_f') hangs on a corner."""
    if junction_f:  end = ". "
    elif branch_f:  end = "  "
    else:           end = " "
    return ("'---%s" if last_f else "+---%s") % end


def _tag_and_count(tag, counts, good, ink, tag_width=TAG_WIDTH):
    """
    RETURN: [0] str, the right side UNPAINTED -- the tag and the count
                in their fixed columns. Its LENGTH is what the fill is
                measured against, so it must carry no escape.
            [1] str, the same right side PAINTED, the tag alone
                inked and the count left plain.

    THE TAG IS RIGHT-ALIGNED so '[OK]' and '[FAIL]' end in one column
    though they differ in width; the count hangs beyond it, itself
    right-aligned. MEASURED UNPAINTED, PAINTED AFTER: an escape
    sequence has length and no width, and a fill measured over one
    would pull every dot rule out of true.
    """
    tag_field   = "%*s" % (tag_width, tag)
    count_field = "%*s" % (COUNT_WIDTH, counts)
    tag_ink     = ink.tag_ok(tag) if good else ink.tag_fail(tag)
    return ("%s%s" % (tag_field, count_field),
            "%s%s%s" % (" " * (tag_width - len(tag)), tag_ink,
                        count_field))

#  TWO MODES, AND THE BADGE SAYS WHICH ONE YOU ARE IN (D-15).
#
#      NORMAL   every launch writes 'START', every termination writes
#               'END  '. Two lines per run, and the pair brackets the
#               time the run stood.
#      --brief  no launch is announced. One line per run, at its
#               termination, 'DONE '.
#
#  A HELD START IS GONE. The delay decided BY TIMING whether a run got
#  a pair or a single line, so whether a LINE EXISTED depended on the
#  speed of the machine -- the one thing a GOOD file may never hold,
#  and every suite that recorded a flow had to pin the delay to 0 to
#  escape it. The MODE decides it now, which is a thing the caller
#  states rather than a thing the morning decides.

#  THE COUNT BADGE (E-97): a START line -- a run that is slow -- ends
#  in 'running |n|', the runs standing at that instant, this one included,
#  whenever n is two or more. One run alone says nothing; the badge
#  appears exactly where parallelism does. The DONE line carries the
#  tag and nothing more. Lanes drawn at the right edge were built and
#  replaced by this: a person saw none, since they needed a wide,
#  inked console and overlapping slow runs at once.

#  THE BADGES OF THE FLOW, which come in runs and therefore elide, and
#  the mark that stands under a repeat: PLAIN WHITESPACE, as wide as a
#  badge, so the body column does not move and a repeated badge says
#  nothing the position does not already say.
#  END CLOSES A START; DONE STANDS ALONE. A run fast enough that its
#  START was never released is reported 'DONE '; one slow enough to
#  have been announced is closed with 'END  ', so the eye can pair
#  the two and a reader never hunts for a START that was never
#  written.
FLOW_BADGE_TUPLE = ("START", "DONE ", "END  ", "SKIP ", "BUILD", "BUILT")
#  THE BADGES THAT CLOSE A RUN: their '||n' excludes the line's own
#  run, so it says what stands open after it (D-18).
CLOSING_BADGE_TUPLE = ("DONE ", "END  ")
BADGE_REPEAT     = "     "

#  'DONE ' is now the per-RUN completion badge (was 'END  '). The
#  per-DIRECTORY roll-up line, VERBOSE tier only, is renamed 'ROLL '
#  so the two are never the same word about two different things.


class CPlainFlow(CRunReportReceiver):
    """The tier-1 renderer: derive of the receiver, one flow line per
    event, the closing blocks from its own accounting."""

    def __init__(self, write, write_error=None, width=78, ink=None,
                 tier=E_Tier.PLAIN, timing_f=False, jobs_f=False,
                 detail_f=False, failure_summary_f=True,
                 brief_f=False, write_log=None, write_wallflowers=None,
                 root=None, progress_write=None, started_at=None,
                 vocabulary=RUN_VOCABULARY, here_name=None):
        """
        RETURN: CPlainFlow writing flow lines through 'write', faults
                and notes through 'write_log', and -- in the SILENT
                tier -- faults through 'write_error'.

        'width'  the line width the dotted fill aims at -- a
                 CONSTRUCTOR argument, never sniffed from a terminal,
                 so a suite pins it.
        'ink'    the CInk of word.py; a transparent one where None.
        'write_log'
                 where the flow goes A SECOND TIME, plain ('--log
                 <file>', O-24): START, DONE, ERROR, NOTE, the
                 run-time markers, in order, without ink. None means
                 no log stands, and nothing is written anywhere but
                 the flow. A FAULT and a NOTE stand IN THE FLOW at
                 the moment they happen (O-24); they are not
                 marginalia and go to 'write_error' only under
                 SILENT, which has no flow.

        THE COLUMNS ARE ASKED FOR, never assumed. 'timing_f' puts a
        seconds column before the line, 'jobs_f' a '|<n>|' one; absent
        both, the flow carries the badge and the name alone -- what a
        person reads is what ran, not when it ran or how many stood
        beside it. 'detail_f' ('--show-details') shows nothing more
        today: what it showed, the SESSION, left the plan (plan/49 W-4);
        a BUILD speaks anyway. 'failure_summary_f'
        keeps the closing HINTS block, which stands by default.

        'brief_f' IS NOT A TIER. A tier says HOW MUCH is shown --
        details, provision nodes, faults. 'brief_f' says HOW A RUN IS
        ANNOUNCED: one line at its end instead of a pair bracketing
        it. The two are orthogonal and a VERBOSE brief run is a
        meaningful thing to ask for.

        'write_wallflowers'
                 where the SILENT files go (X-SILENT): called once, with
                 {directory: [name, ...]} for EVERY explored directory,
                 an empty list where none was silent; RETURNS where the
                 lists stand -- or None where one could not be written.
                 The note then names that place instead of every path.
                 None means no such sink stands, and the note lists the
                 paths itself.
        'started_at'
                 'time.monotonic()' when the FACE began -- what the
                 progress head counts from and what the closing line's
                 TOTAL measures. None: neither is shown (a view fed
                 events by a test, whose clock is not the wall's).
        'progress_write'
                 where THE PROGRESS LINE goes: raw text, no newline --
                 the terminal's own stream. None: no progress line, as
                 every pipe, log and test page has it.
        'root'   the directory the run was asked of, as the CALLER
                 spelt it; the stream's directories are relative to it.
                 None means the call directory itself.
        """
        self.write       = write
        self.write_error = write_error if write_error is not None \
                           else write
        self.write_log   = write_log
        self.write_wallflowers = write_wallflowers
        #  THE PROGRESS LINE (terminal only): what the plan holds, what
        #  has ended, how it ended, and since when.
        self.progress_write  = progress_write
        self.started_at      = started_at
        if progress_write is not None:
            #  EVERY LINE THE FLOW WRITES LIFTS THE BAR FIRST -- inside an
            #  event or not, to stdout or to stderr -- so no line ever
            #  lands on the row the bar stands on.
            self.write       = self._lifted(self.write)
            self.write_error = self._lifted(self.write_error)
        self.progress_total  = 0
        self.progress_ok_n   = 0
        self.progress_fail_n = 0
        self.progress_t0     = None
        self.progress_shown_f = False
        self.root        = root
        #  THE NAME OF '.', where the run is asked INSIDE a test
        #  directory: its path from the tree's root conf (D-47). None
        #  leaves '.' as it is.
        self.here_name   = here_name
        self.width       = width
        self.ink         = ink if ink is not None else CInk(False)
        self.label       = (None, None)   # the case's label, one line
        self.tier        = tier
        self.timing_f    = timing_f
        self.jobs_f      = jobs_f
        self.detail_f    = detail_f
        self.failure_summary_f = failure_summary_f
        #  WHAT THIS FLOW SAYS (D-40): the badges, the counting words
        #  and the reasons -- the test run's where none is handed in.
        self.vocabulary = vocabulary
        self.brief_f     = brief_f
        self.last_key    = None      # (directory, file) of the last
                                     # flow line that named a run
        self.choice_column = 0       # where the CURRENT application's
                                     # choices stand; reset by each
                                     # new application (_run_body)

        self.t0          = None      # first parseable 'when'
        self.when_first  = None      # first 'when', raw
        self.when_last   = None      # last 'when', raw
        self.parallel_n  = 0         # PROCESSES alive: ++ at birth,
                                     # -- at death. The '|n|' column's
                                     # number, and nothing else's.
        self.screen_n    = 0         # ANNOUNCEMENTS OPEN ON THIS
                                     # SCREEN: ++ when a START is
                                     # written, -- when its END closes
                                     # it. The '||n' tail's number in
                                     # NORMAL mode.
        self.began_set   = set()     # (directory, node) with run-begun
        self.announced_set = set()   # (directory, node) whose START
                                     # was actually WRITTEN, and which
                                     # therefore has an 'END  ' owed
                                     # to it. Empty for ever under
                                     # '--brief'.

        self.last_dir_shown = None   # the directory the last DIR band
                                     # named; a repeat prints nothing
        self.last_badge  = None      # the badge last written, for the
                                     # run of repeats beneath it
        self.dir_order   = []        # walk order ('tree-begun'), else
                                     # first-seen
        self.verdict_db  = {}        # directory -> { node -> verdict }
        self.report_db   = {}        # (directory, node) -> report word
        self.cause_db    = {}
        self.detail_db  = {}        # (directory, node) -> the report's numbers (O-19)        # (directory, node) -> cause node
        self.frame_note_list = []    # (directory, role, exit, command)
        self.by_case_db  = {}        # directory -> names of failed builds and deploys a case is red for
        self.skipped_db  = {}        # directory -> number of its cases skipped
        self.case_run_db = {}        # directory -> {test run node}: the
        #                              N of a frame note's 'all N runs' 
        self.fault_list  = []        # (directory, rendered fault line),
        self.refused_db  = {}        # directory -> [(node, reason), ...]
        self.silent_db   = {}        # directory -> [node, ...]
        self.no_test_db  = {}        # directory -> hint (no test there)
        self.platform_failure_list = []   # (name, step, failure, text, log,
                                          #  whether 'name' is a host)
        self.untested_n  = 0         # cases of the run without a result
        self.not_run_n   = 0         # test directories no platform took
                                     # in arrival order
        self.dir_good_db = {}        # directory -> dir-done's 'good'
        self.not_run_db  = {}        # bubble -> (marker, reason): a
                                     # bubble not run here (spec/42)
        self.platform_db = {}        # directory -> the platform that
                                     # measured it; absent: 'local'
        self.good_f      = None
        self.fail_n      = None
        self.event_f     = False

    # -- the mechanics ---------------------------------------------------
    def dispatch(self, item):
        """
        RETURN: None. One raw event through the receiver's validation
                and onto this renderer; the closing 'None' is a no-op.
        """
        if item is None: return
        self._dispatch(item)

    def _ink_dir(self, directory):
        """RETURN: str, 'directory' as it is SAID ('_named': '.' by its
        path from the root conf, as the DIR line says it -- the book's
        D-17), in the directory's own colour."""
        return self.ink.directory(str(self._named(directory)))

    def _clock(self, when):
        """
        RETURN: str, the flow line's timing column: SECONDS since the
                stream's first instant, one decimal, right-aligned;
                'when' verbatim, right-aligned, where it does not
                parse as ISO-8601.

        SECONDS, NOT 'hh:mm:ss': a test suite is read in seconds, and
        a column of zeroed hours says nothing anyone needed.
        """
        try:
            t = datetime.fromisoformat(str(when))
        except (ValueError, TypeError):
            return "%8s" % str(when)
        if self.t0 is None: self.t0 = t
        return "%7.1fs" % (t - self.t0).total_seconds()

    def _elapsed(self):
        """
        RETURN: str, the whole stream's span, first 'when' to last --
                'hh:mm:ss' where both parse; the last 'when' verbatim
                else; '-' where no event arrived.
        """
        if self.when_last is None: return "-"
        try:
            t0 = datetime.fromisoformat(str(self.when_first))
            t1 = datetime.fromisoformat(str(self.when_last))
        except (ValueError, TypeError):
            return str(self.when_last)
        seconds = int((t1 - t0).total_seconds())
        return "%02d:%02d:%02d" % (seconds // 3600,
                                   seconds // 60 % 60, seconds % 60)

    def _prefix(self, when):
        """
        RETURN: [0] str, the line prefix, plain: the seconds column
                where '--show-timing' asked for it, the '|<n>|' job
                column where '--show-jobs' did, and NOTHING where
                neither did -- which is the default.
                [1] str, the same, painted dim.

        The job column carries no blank inside its bars: '|3|' is one
        token and reads as one.
        """
        part_list = []
        if self.timing_f: part_list.append(self._clock(when))
        if self.jobs_f:   part_list.append("|%d|" % self.parallel_n)
        if not part_list: return "", ""
        text = " ".join(part_list) + " "
        return text, self.ink.dim(text)

    def _run_body(self, directory, node):
        """
        RETURN: [0] str, the run's name column: the application's
                    file, or ':' where it repeats the line above it
                    (the same mark a sorted wishlist uses, disc-8) --
                    then its choice, where it carries one.
                [1] str, the same (no colour differs here; a run's
                    body carries none of its own).

        THE APPLICATION SETS ITS OWN CHOICE COLUMN. The choices of one
        application stand under one another, at the width THAT NAME
        asks for -- not at a width every application in the tree
        shares. A NEW APPLICATION IS A NEW COLUMN:

            test-x.py    one
            :            two
            test-longer-name.py    alpha
            :                      beta

        A single fixed column would be as wide as the longest name
        anywhere in the run, and every short name would trail a field
        of blanks to reach it.

        NO DIRECTORY COLUMN. The DIR band already named the directory
        once, in full, when the run entered it; a line here says only
        what ran. ':' compares '(directory, file)', so two directories
        sharing an application's name are never confused for a repeat.

        ':' STANDS ONLY WHERE A CHOICE IDENTIFIES THE LINE. A
        CHOICELESS run elided to ':' names NOTHING AT ALL -- the mark
        says 'the same application', and with no choice beside it
        nothing tells one line from the next. The digest filter
        'test-run.pype' has stated this law since it was written; the
        display did not, and D-15 made the gap universal: every END
        follows its own START, so in a suite of choiceless runs EVERY
        verdict line read ':'. MEASURED, it broke a reader --
        'services test-base-questions.py' collects what a wish
        selected by looking for a name beside a verdict, and found
        none.
        """
        name          = _display_name(node)
        #  A 'build[...]' OR 'session[...]' NODE IS ONE NAME, spaces and
        #  all: split at its first blank it read as an application
        #  'build[make' with a choice 'test-b.sh]' -- and its END, a
        #  repeat of that, as ':'.
        file, choice  = _split_node(name)
        choice        = (choice or "").strip()
        key           = (directory, file)
        repeat_f      = (self.last_key == key)
        if not repeat_f:
            #  THE COLUMN IS SET BY THE NAME THAT OPENS THE GROUP and
            #  held for every ':' beneath it.
            self.choice_column = len(file) + CHOICE_GAP
        self.last_key = key
        shown         = ":" if (repeat_f and choice) else file
        if not choice: return shown, shown
        body = "%-*s%s" % (self.choice_column, shown, choice)
        return body, body

    def _line(self, when, badge, badge_ink, body, body_ink,
              right="", right_ink="", tail=""):
        """
        RETURN: None. One flow line written: prefix, badge, body,
                then -- where a right part stands -- a dotted fill
                aiming at 'width', the right part, and 'tail' WITHIN
                that width (D-20): the line the terminal is asked for
                is the line that is drawn.

        A BADGE THAT REPEATS BECOMES AN ARROW (E-33). The first of a
        run of 'START's says 'START'; those under it say '---->', so
        the eye reads one block and the word marks where the block
        begins. Only the flow badges elide -- 'DIR', 'TREE' and the
        rest announce something and are never a run.
        """
        own_badge = badge
        right, right_ink = self._labelled(right, right_ink)
        if badge in FLOW_BADGE_TUPLE:
            if badge == self.last_badge:
                badge, badge_ink = BADGE_REPEAT, self.ink.dim(BADGE_REPEAT)
            else:
                self.last_badge = badge
        else:
            self.last_badge = None
        prefix, prefix_ink = self._prefix(when)
        #  THE PARALLELISM RIDES ALONG (E-97): after the verdict column
        #  on every flow line -- and INSIDE the width (D-20), so a line
        #  drawn on an 80-column terminal is 80 columns, not 85.
        if badge in FLOW_BADGE_TUPLE or badge == BADGE_REPEAT:
            tail += self._count_tail(own_badge)
        if not right:
            #  THE COUNT STANDS IN ONE COLUMN (E-97): a line with a
            #  verdict ends at 'width', so a line without one is padded
            #  to it before the count -- otherwise a START's '||n' sat
            #  where its name happened to end.
            head, head_ink = "%s%s %s" % (prefix, badge, body), \
                             "%s%s %s" % (prefix_ink, badge_ink, body_ink)
            if tail:
                pad   = " " * max(self.width - len(head) - len(tail), 0)
                head += pad
                head_ink += pad
            self._flow(head + tail, head_ink + tail)
            return
        fill = self.width - len(prefix) - len(badge) - 1 - len(body) \
               - len(right) - 2 - len(tail)
        dots = "." * max(fill, 1)
        self._flow("%s%s %s %s %s%s"
                   % (prefix, badge, body, dots, right, tail),
                   "%s%s %s %s %s%s"
                   % (prefix_ink, badge_ink, body_ink,
                      self.ink.dim(dots), right_ink, tail))

    # -- the handlers ----------------------------------------------------
    def on_any(self, kind, **fields):
        """RETURN: None. Bookkeeping every event shares: the first and
        the last 'when'."""
        self.event_f = True
        #  WHERE A DIRECTORY WAS MEASURED rides on its events, never on a
        #  handler's parameter (spec/42 section 6); a 'not-run' names the
        #  platform a bubble did NOT run on.
        if kind != "not-run" and fields.get("platform") \
           and fields.get("directory") is not None:
            self.platform_db[fields["directory"]] = fields["platform"]
        when = fields.get("when")
        if when is None: return
        if self.when_first is None: self.when_first = when
        self.when_last = when

    def on_tree_begun(self, when, directory_list, task_n=None):
        """RETURN: None. The roll-call's order registered in walk
        order; a line in the VERBOSE tier alone. 'task_n', the whole
        plan's size, is what the progress line divides by."""
        self.progress_total = task_n or 0
        for directory in directory_list:
            if directory not in self.dir_order:
                self.dir_order.append(directory)
        if self.tier is not E_Tier.VERBOSE: return
        self._line(when, "TREE ", self.ink.bold("TREE "),
                   "%d directory(ies)" % len(directory_list),
                   "%d directory(ies)" % len(directory_list))

    def _band(self, when, directory):
        """
        RETURN: None. THE DIR BAND, printed exactly where the directory
                the flow speaks of CHANGES -- a full-width band naming
                it in full, on an orange ground -- and nowhere else.

        THE RULING IS 'WHEN THE DIRECTORY CHANGES', NOT 'WHEN IT
        BEGINS'. With one directory at a time the two coincide. With
        directories running in parallel ('--jobs', 'successor',
        'parallel') their lines INTERLEAVE, and a band printed only at
        each beginning leaves every later line under whichever band
        came last -- unreadable for a person, unattributable for a
        digest. So every flow line asks: is this the directory the
        last band named? If not, the band comes first. A line carries
        no directory column of its own (the ruling), and so the band
        is the ONE place the directory is ever said.
        """
        if self.tier in (E_Tier.QUIET, E_Tier.SILENT): return
        if directory == self.last_dir_shown: return
        self.last_dir_shown = directory
        self.last_badge     = None   # a band ends any badge run above it
        self.last_key       = None   # and any ':' elision: the application
                                     # above is another directory's
        prefix, _ = self._prefix(when)
        text = "%sDIR  %s" % (prefix, self._named(directory))
        pad  = " " * max(self.width - len(text), 0)
        self.write(self.ink.dir_band(text + pad))

    def on_dir_begun(self, when, directory, task_n):
        """RETURN: None. The directory registered for the roll-call;
        its band is printed by '_band' the moment its first line
        needs it, not here -- see '_band' for why."""
        if directory not in self.dir_order:
            self.dir_order.append(directory)

    def on_frame(self, when, directory, role, good, command=None,
                 exit=None):
        """RETURN: None. A frame script is the author's helper, NO
        VERDICT (ruled 2026-10-17): one that did not end well is said in
        the flow by how it ended and noted at the end with its command;
        a good one speaks in the VERBOSE tier alone."""
        if not good:
            self.frame_note_list.append((directory, role,
                                         exit or "failed", command or ""))
        if self.tier in (E_Tier.QUIET, E_Tier.SILENT): return
        self._band(when, directory)
        if good and self.tier is not E_Tier.VERBOSE:   return
        body = "%s:%s" % (self._named(directory), role)
        body_ink = "%s:%s" % (self._ink_dir(directory), role)
        if good:
            self._line(when, "FRAME", "FRAME", body, body_ink,
                       self.vocabulary.tag_good,
                       self.ink.tag_ok(self.vocabulary.tag_good))
        else:
            said = exit or "failed"
            self._line(when, "FRAME", "FRAME", body, body_ink, said, said)

    def on_run_begun(self, when, directory, task, task_kind):
        """
        RETURN: None. A 'START' line, written AT THE LAUNCH -- in
                NORMAL mode, where the tier speaks at all, and where
                the task is not a silent provision one.
                None and NO LINE under '--brief', which announces no
                launch at all; and none where the tier is QUIET or
                SILENT, which have no flow.

        THE LAUNCHER'S COUNT RISES EITHER WAY. 'parallel_n' is the
        process table's number and is kept whether or not anything is
        printed, because '--brief' has no screen count to fall back
        on and reports this one.
        """
        self.parallel_n += 1
        self.began_set.add((directory, task))
        if self.brief_f:                               return
        if self.tier in (E_Tier.QUIET, E_Tier.SILENT): return
        self._band(when, directory)
        body, body_ink = self._run_body(directory, task)
        #  THE SCREEN GAINS AN ANNOUNCEMENT, and the line that opens it
        #  counts itself. AN 'END  ' IS NOW OWED to this run, and
        #  'announced_set' is the record of that debt -- the badge of
        #  its closing line is decided by nothing else.
        self.screen_n += 1
        self.announced_set.add((directory, task))
        if task_kind == "BUILD":
            self._line(when, "BUILD", self.ink.build("BUILD"), body, body_ink)
        else:
            self._line(when, "START", self.ink.start("START"), body, body_ink)

    def _count_tail(self, badge="START"):
        """
        RETURN: str, '  ||3' -- HOW MANY ANNOUNCEMENTS STAND OPEN ON
                THIS SCREEN at the moment this line is written, THIS
                LINE'S OWN INCLUDED, after the verdict column and
                beyond the width math.
                '', only where the line announces no run at all -- a
                band, a fault, a frame; those never reach here.

        THE COUNT IS TAKEN UPON PRINT (E-97, superseded). It used to
        be taken at the EVENT, from 'parallel_n', which counts
        PROCESSES: a run living less than START_DELAY_SECONDS is born,
        counted and dies having never appeared as a START, so 'peak 9'
        stood against a screen showing two open STARTs. The number
        described 'ps'; the reader is looking at a screen.

        SO: ++ when a START is actually WRITTEN, -- when its END closes
        it, and a DONE -- which opens and closes on its own line --
        counts itself for the length of that line and no longer. The
        tail is therefore DERIVABLE FROM THE PRINTED TRACE ALONE: the
        reader can count the open STARTs above and get this number.
        '||1' is meaningful, '||0' impossible, and START, END and '||n'
        stand on ONE clock.

        NOTHING IS SUPPRESSED. The old '< 2 -> ""' is why the last two
        lines of every directory printed no tail at all.

        UNDER '--brief' THE NUMBER COMES FROM THE LAUNCHER, because
        there is no screen count to take: nothing is announced, so
        counting announcements would say '1' on every line. The
        process table is then the only witness, and it stands in the
        same column at the end of the same line (D-15).

        A CLOSING LINE DOES NOT COUNT ITSELF (ruled, D-18). 'END' and
        'DONE' say what stands open AFTER this run closed, so the
        number the reader sees beside a closing line is the work that
        outlives it: '||0' on the last line of a serial run, and never
        below zero. START still counts itself -- it has just opened.
        The elision to ':' is decided after this, so a closed line
        that lost its badge to the line above is still counted as the
        closing line it is.
        """
        count = self.parallel_n if self.brief_f else self.screen_n
        if badge in CLOSING_BADGE_TUPLE: count = max(count - 1, 0)
        return "  ||%d" % count

    def on_tick(self, when):
        """
        RETURN: None. Nothing is held any more, so a tick releases no
                line (D-15); it REDRAWS THE PROGRESS LINE, whose
                remaining time moves while nothing ends.
        """
        self._progress_draw()

    # -- the progress line ---------------------------------------------
    def _dispatch(self, item):
        """
        RETURN: None. One event handled, the progress line lifted off
                the terminal before any line is written and put back
                after -- so the flow scrolls above it and it stays at
                the bottom, as 'apt' keeps its own.
        """
        self._progress_clear()
        super()._dispatch(item)
        self._progress_draw()

    def _lifted(self, write):
        """RETURN: callable, 'write' with the progress line lifted off
        the terminal before each line it writes."""
        def lifted(line):
            """RETURN: None. The bar lifted, then 'line' written."""
            self._progress_clear()
            write(line)
        return lifted

    def _progress_clear(self):
        """RETURN: None. The progress line erased, where one is shown."""
        if self.progress_shown_f:
            self.progress_write("\r\x1b[K")
            self.progress_shown_f = False

    def _progress_draw(self):
        """
        RETURN: None. THE PROGRESS LINE, redrawn in place -- where a
                terminal takes it, the plan's size is known, and the
                run has not closed:

            [42% 17sec] <green>|<red>|<blue>|

        The head, white on blue, is the share of runs ended and the
        seconds since the face began.

        A green region for the runs that ended well, red for those that
        did not, blue for those still open, each IN PROPORTION over the
        width, a '|' closing each. It is drawn only where the colours
        are on: the colours ARE the bar.
        """
        if self.progress_write is None or not self.progress_total: return
        if self.progress_t0 is None: self.progress_t0 = time.monotonic()
        #  ONE BAR ON ONE ROW: a redraw -- a tick between two events --
        #  lifts the bar it replaces, or the two stand side by side.
        self._progress_clear()
        done  = self.progress_ok_n + self.progress_fail_n
        total = max(self.progress_total, done)
        open_n = total - done
        since = self.started_at if self.started_at is not None \
                else self.progress_t0
        text  = "[%d%% %dsec]" % (100 * done // total,
                                  round(time.monotonic() - since))
        head  = text + " "
        #  NEVER THE FULL WIDTH: a line that fills the last column wraps
        #  on many terminals, and the next '\r' then lifts only the part
        #  that wrapped -- the rest of the bar stays on screen for good.
        count_db = {"ok": self.progress_ok_n, "fail": self.progress_fail_n,
                    "open": open_n}
        #  THE ROW: the head, then each region that has runs, each closed
        #  by its '|' -- all within 'width - 1'.
        shown = [key for key in ("ok", "fail", "open") if count_db[key]]
        room  = max(self.width - 1 - len(head) - len(shown), len(shown))
        width_db = {key: (count_db[key] * room // total if key in shown else 0)
                    for key in count_db}
        #  A REGION THAT HAS RUNS SHOWS, one column at least; what the
        #  division leaves goes to the largest -- never to a region that
        #  has nothing in it.
        for key in shown: width_db[key] = max(width_db[key], 1)
        if shown:
            largest = max(shown, key=lambda key: count_db[key])
            width_db[largest] += room - sum(width_db.values())
        def region(width, paint):
            """RETURN: str, 'width' columns and the '|' that closes them,
            painted in the region's colour -- the marker wears the ground
            of the field to its left; empty where the region is."""
            return paint(" " * width + "|") if width > 0 else ""
        #  GREEN | RED | BLUE |: the colour carries the meaning, a '|'
        #  closes each region that stands, in that region's ground.
        bar = region(width_db["ok"],   self.ink.ground_ok)   \
            + region(width_db["fail"], self.ink.ground_fail) \
            + region(width_db["open"], self.ink.ground_open)
        self.progress_write(self.ink.progress(text) + " " + bar)
        self.progress_shown_f = True

    def on_run_ended(self, when, directory, task, task_kind, good,
                     verdict, cause=None, report=None, detail=None,
                     book=None, deviates=None, skipped=None):
        """
        RETURN: None. ONE LINE, and its badge is decided by ONE
                QUESTION -- is a 'START' owed a closing?

                    'END  '  an announced run: its START stands above
                    'DONE '  a run that was never announced, which
                             under '--brief' is every run, and under
                             NORMAL only a provision task that failed
                             where its kind is otherwise silent
                    'SKIP '  a task that never ran at all

        THE FLOW SAYS [OK] OR [FAIL], AND ONE WORD BEFORE [FAIL] WHERE
        THE FAILURE IS NOT ABOUT EQUIVALENCE (display D-31): 'spec',
        'no-app', 'killed'. The phrase and the numbers belong to the
        reader who has stopped to ask why, and that reader is reading
        HINTS; the word is for the eye that scans the flow while a run
        is still going, which would otherwise read a lie by omission
        (O-25).

        THE LAUNCHER'S COUNT FALLS LAST, after the line is written,
        so that a '--brief' 'DONE ' counts its own run -- the run was
        still working when its line was made. NORMAL's screen count
        falls by the same rule and in the same place.
        """
        key      = (directory, task)
        if skipped:
            self.skipped_db[directory] = self.skipped_db.get(directory, 0) + 1
            self._skipped_line(when, directory, task, report, key)
            return
        if task_kind not in ("BUILD", "DEPLOY"):
            self.case_run_db.setdefault(directory, set()).add(task)
        began_f  = key in self.began_set
        if good: self.progress_ok_n   += 1
        else:    self.progress_fail_n += 1
        try:
            self.label = (book, deviates)
            self._run_ended_line(when, directory, task, task_kind,
                                 good, verdict, cause, report, detail,
                                 began_f, key)
            self.label = (None, None)
        finally:
            if began_f:
                self.began_set.discard(key)
                self.parallel_n = max(self.parallel_n - 1, 0)
            if key in self.announced_set:
                self.announced_set.discard(key)
                self.screen_n = max(self.screen_n - 1, 0)

    def _verdict_kept(self, key, task_kind, good, verdict):
        """
        RETURN: None. The verdict of the run 'key' (directory, task) is
                kept for the counts.

        A PASSING PROVISION TASK IS NO CASE. BUILD and DEPLOY wrap cases;
        counted, they would make this run's numbers disagree with the
        cases it prints and with 'hwut.report', which counts cases. A
        FAILING one is recorded -- a failed precondition is a test result
        -- whatever the tier shows; it is counted unless a case is red
        for it ('_counted_db', D-141).
        """
        if good and task_kind in ("BUILD", "DEPLOY"): return
        self.verdict_db.setdefault(key[0], {})[key[1]] = verdict

    def _run_ended_line(self, when, directory, task, task_kind, good,
                        verdict, cause, report, detail, began_f, key):
        """
        RETURN: None. The one line 'on_run_ended' owes, written -- or
                nothing, where the tier has no flow.

        SPLIT OUT SO THE COUNTS FALL EXACTLY ONCE. Every early return
        here is a path on which no line is written, and the caller's
        'finally' still lowers what the launch raised.
        """
        self._verdict_kept(key, task_kind, good, verdict)
        if report is not None: self.report_db[key] = report
        if cause  is not None: self.cause_db[key]  = cause
        if detail is not None: self.detail_db[key] = detail
        if directory not in self.dir_order:
            self.dir_order.append(directory)

        if self.tier in (E_Tier.QUIET, E_Tier.SILENT): return
        self._band(when, directory)
        #  'announced_set' ANSWERS WHETHER A START STANDS ABOVE. It is
        #  the only question the badge asks, and under '--brief' the
        #  answer is always no.
        announced_f = key in self.announced_set
        body, body_ink = self._run_body(directory, task)

        if not began_f:
            #  A NODE THAT NEVER RAN STILL CARRIES ITS VERDICT. An
            #  application that would not launch, would not parse or
            #  would not build never reaches a 'run-begun', and it is
            #  a FAILING TEST all the same -- reading '[FAIL]' like
            #  every other. 'SKIP ' says it never ran; the tag says
            #  how it came out; HINTS says which of the three it was.
            if good:
                self._line(when, "SKIP ", self.ink.warn("SKIP "),
                           body, body_ink,
                           self.vocabulary.tag_good,
                           self.ink.tag_ok(self.vocabulary.tag_good))
            else:
                right, right_ink = self._fail_right(report or verdict)
                self._line(when, "SKIP ", self.ink.warn("SKIP "),
                           body, body_ink, right, right_ink)
            return
        #  'END  ' CLOSES THE 'START' THIS NODE OPENED; a task whose
        #  START was never released is 'DONE ' -- it finished before
        #  it was worth announcing.
        badge = "END  " if announced_f else "DONE "
        #  A BUILD THAT STANDS CLOSES WITH 'BUILT'; one that failed keeps
        #  the closing every failure has -- 'BUILT' beside '[FAIL]' would
        #  contradict itself.
        built_f = task_kind == "BUILD" and good and announced_f
        if built_f: badge = "BUILT"
        #  '||n' UPON PRINT. An 'END  ' closes an announcement that is
        #  still open while its own line is written, so it prints the
        #  count and falls afterwards (the caller's 'finally'). A
        #  'DONE ' opened none, so it opens one for the length of its
        #  own line -- except under '--brief', where the tail reads
        #  the launcher's count and the screen count is never used.
        if not announced_f and not self.brief_f:
            self.screen_n += 1
            self.announced_set.add(key)
        if good:
            self._line(when, badge,
                       self.ink.built(badge) if built_f else badge,
                       body, body_ink, self.vocabulary.tag_good,
                       self.ink.tag_ok(self.vocabulary.tag_good))
        else:
            #  EVERY NOMINAL-RELATED FAILURE IS A '[FAIL]' with its word
            #  before it (O-25): 'unaccepted [FAIL]' as 'no GOOD file
            #  [FAIL]'.
            right, right_ink = self._fail_right(report or verdict)
            self._line(when, badge, badge, body, body_ink,
                       right, right_ink)

    def _labelled(self, right, right_ink):
        """
        RETURN: (str, str), the right part with the coverage run's LABEL
                slot after it, in one column (coverage D-48), where the
                line closes a case that carries one: '[ ]' no deviation, '[DEV]' the
                run under the tool contradicts the book. Colour only
                paints: green brackets where the book says ok, red where
                it says fail, '[DEV]' on red. Unchanged else.
        """
        book, deviates = self.label
        self.label = (None, None)
        if not right or deviates is None: return right, right_ink
        if deviates:
            slot, slot_ink = "[DEV]", self.ink.tag_fail("[DEV]")
        else:
            slot = "[ ]  "
            if   book == "true":  slot_ink = self.ink.ok("[ ]") + "  "
            elif book == "false": slot_ink = self.ink.fail("[ ]") + "  "
            else:                 slot_ink = slot
        return "%s %s" % (right, slot), "%s %s" % (right_ink, slot_ink)

    def _skipped_line(self, when, directory, node, report, key):
        """
        RETURN: None. The START of a case its platform left (run O-43)
                closed: 'END' with the reason word, where one is
                given, and '[UNTESTED]' -- no verdict, no count of ok or
                fail; the platform's NOTE after RESULTS counts it.
        """
        began_f = key in self.began_set
        try:
            if self.tier in (E_Tier.QUIET, E_Tier.SILENT) or not began_f:
                return
            self._band(when, directory)
            announced_f = key in self.announced_set
            if not announced_f: return
            body, body_ink = self._run_body(directory, node)
            word = self.vocabulary.reason_word(report) if report else None
            tag  = TAG_UNTESTED
            self._line(when, "END  ", "END  ", body, body_ink,
                       tag if word is None else "%s %s" % (word, tag),
                       self.ink.warn(tag) if word is None
                       else "%s %s" % (word, self.ink.warn(tag)))
        finally:
            if began_f:
                self.began_set.discard(key)
                self.parallel_n = max(self.parallel_n - 1, 0)
            if key in self.announced_set:
                self.announced_set.discard(key)
                self.screen_n = max(self.screen_n - 1, 0)

    def _fail_right(self, token):
        """
        RETURN: (str, str), the right part of a failing flow line, plain
                and inked: '[FAIL]' alone where the failure is about
                equivalence, else the reason word before it --
                'no-app [FAIL]' (display D-31) -- the badge alone
                painted. The same word 'hwut.report' prints.
        """
        tag  = self.vocabulary.tag_bad
        word = self.vocabulary.reason_word(token)
        if word is None: return tag, self.ink.tag_fail(tag)
        return ("%s %s" % (word, tag),
                "%s %s" % (word, self.ink.tag_fail(tag)))

    def on_fault(self, when, directory, text):
        """
        RETURN: None. A fault stands IN THE FLOW, where START and DONE
                stand (O-24): 'ERROR' as a block on red, then the text,
                at the moment it happens. The directory is the band's
                to say, not the line's (see '_band').

        IT IS NOT HELD. A message kept for the end is lost to a
        signal and read out of sequence; one written in place
        survives a kill and reads beside the node it belongs to.
        QUIET keeps it for the tail's FAULTS block as well; SILENT
        has no flow, so it goes to 'write_error'.
        """
        #  THE BAND FIRST, and NO DIRECTORY COLUMN: a line whose
        #  directory the last band did not name is unattributable, and
        #  the band is the one place a directory is ever said ('_band').
        self._band(when, directory)
        prefix, prefix_ink = self._prefix(when)
        plain = "%sERROR %s" % (prefix, text)
        line  = "%s%s %s" % (prefix_ink, self.ink.block_error("ERROR"), text)
        self.fault_list.append((directory, plain))
        if self.tier is E_Tier.SILENT: self.write_error(line)
        else:                          self._flow(plain, line)

    def _flow(self, plain_line, ink_line):
        """RETURN: None. One line into the flow -- inked for the
        terminal -- and the SAME line, plain, into the log where one
        stands ('--log <file>', O-24). The log is the flow without
        the colour: START, DONE, ERROR, the run-time markers, in
        order, as they happened."""
        self.write(ink_line)
        if self.write_log is not None: self.write_log(plain_line)

    def on_report(self, when, directory, text):
        """RETURN: None. Determination's note, e.g. an empty selection
        -- a NOTE line in the flow, beside the run it concerns
        (O-24)."""
        if self.tier in (E_Tier.QUIET, E_Tier.SILENT): return
        self._band(when, directory)
        prefix, prefix_ink = self._prefix(when)
        self._flow("%sNOTE  %s" % (prefix, text),
                   "%sNOTE  %s" % (prefix_ink, text))

    def on_file_ended(self, when, directory, task, file, comparator, good):
        """
        RETURN: None. ONE LINE PER EXTRA FILE (run O-64), right under its
                case's line, no badge -- it counts no case, the case's
                line carries the AND:

                    END   test-w.sh  a .......................... [OK]
                          :          a//result.json (comparator: json) [OK]
        """
        if self.tier in (E_Tier.QUIET, E_Tier.SILENT) or self.brief_f:
            return
        base, choice = _split_node(task)
        name = "%s//%s (comparator: %s)" % (choice or "", file, comparator)
        body, body_ink = self._run_body(directory, "%s %s" % (base, name))
        if good:
            self._line(when, "     ", "     ", body, body_ink,
                       self.vocabulary.tag_good,
                       self.ink.tag_ok(self.vocabulary.tag_good))
        else:
            right, right_ink = self._fail_right("not-equivalent-with-nominal")
            self._line(when, "     ", "     ", body, body_ink,
                       right, right_ink)

    def on_warning(self, when, text):
        """RETURN: None. A finding about the WISH that decides nothing
        -- a glob that met only silenced runs -- verbatim, in every
        tier but SILENT, before any run: it stands where it always
        stood on the page, ahead of the flow (O-26). The text carries
        its own 'WARNING:' -- determination's word, the same line
        'hwut.report.list' prints -- and this renderer adds nothing."""
        if self.tier is E_Tier.SILENT: return
        self._flow(text, text)

    def on_platform_failed(self, when, name, step, failure, text, log=None,
                           host=False, taken_over=False):
        """RETURN: None. A platform's step that failed: held for the NOTE
        after RESULTS (spec/50 section 6; U-77), one per platform."""
        self.platform_failure_list.append((name, step, failure, text, log,
                                           host))

    def on_not_run(self, when, directory, platform, reason, text):
        """RETURN: None. A bubble not run here (spec/42): its NOTE,
        verbatim, in every tier but SILENT, before any run -- where a
        warning stands -- and its marker line in the final tree."""
        self.not_run_db[directory] = _not_run_marker(directory, platform,
                                                     reason, text)
        if self.tier is E_Tier.SILENT: return
        self._flow("NOTE  %s" % text, "NOTE  %s" % text)

    def on_refused(self, when, directory, task, text):
        """RETURN: None. Not run, by name and reason: a line IN THE FLOW
        where it happened, 'refused [UNTESTED]', and the closing REFUSED
        block which names the reason. Both stand in every tier but SILENT -- a refusal is
        never marginalia, and a flow that showed nothing where a case
        was passed over read as though the case had never been asked
        for (B-17). An aspirant is no refusal: it FAILS 'unaccepted'
        (O-25)."""
        self.refused_db.setdefault(directory, []).append((task, text))
        if self.tier is E_Tier.SILENT: return
        #  UNDER ITS OWN DIRECTORY'S BAND: a refusal arrives before the
        #  directory's first run does, and without the band it stood
        #  under the directory above.
        self._band(when, directory)
        ink_tag        = self.ink.tag_refused(TAG_UNTESTED)
        body, body_ink = self._run_body(directory, task)
        self._line(when, "DONE ", "DONE ", body, body_ink,
                   "%s %s" % (WORD_REFUSED, TAG_UNTESTED),
                   "%s %s" % (WORD_REFUSED, ink_tag))

    def on_silent(self, when, directory, task):
        """RETURN: None. A candidate no carrier speaks for: held for the
        closing SILENT note (X-SILENT). Not a refusal, not a fault --
        one note, at the end, in every tier but SILENT."""
        self.silent_db.setdefault(directory, []).append(task)

    def on_no_test(self, when, directory, text):
        """RETURN: None. A TEST directory holding no test: its hint, held
        for the closing block -- in every tier but SILENT (D-81)."""
        self.no_test_db[directory] = text

    def _skipped(self, directory, n):
        """RETURN: None. 'n' more cases of 'directory' ended without a
        line."""
        self.skipped_db[directory] = self.skipped_db.get(directory, 0) + n

    def on_dir_left(self, when, directory, skipped_n):
        """RETURN: None. 'skipped_n' cases of 'directory' were another
        host's, and none brought them: skipped as well (D-146)."""
        self._skipped(directory, skipped_n)

    def on_dir_done(self, when, directory, good, fail_db, by_case=None,
                    skipped_n=None):
        """RETURN: None. Accounted for the roll-call; a line in the
        VERBOSE tier alone -- badge 'ROLL ', distinct from a single
        run's own 'DONE ' (they used to share the word). 'by_case': the
        failed builds and deploys that a case is red for ('_counted_db')."""
        self.by_case_db[directory] = frozenset(by_case or ())
        #  THE CASES THAT ENDED WITHOUT A LINE -- their toolbox not to be
        #  had -- are skipped as well (D-106).
        if skipped_n: self._skipped(directory, skipped_n)
        if directory not in self.dir_order:
            self.dir_order.append(directory)
        self.dir_good_db[directory] = good
        if self.tier is not E_Tier.VERBOSE: return
        ok_n, total_n = self._count(directory)
        tag    = self.vocabulary.directory_tag(good, ok_n, total_n)
        right  = "%d of %d %s  %s" % (ok_n, total_n,
                                      self.vocabulary.count_good, tag)
        right_ink = "%d of %d %s  %s" \
                    % (ok_n, total_n, self.vocabulary.count_good,
                       self.ink.tag_ok(tag) if good else self.ink.tag_fail(tag))
        self._line(when, "ROLL ", "ROLL ", directory,
                   self._ink_dir(directory), right, right_ink)

    def _fault_lines(self):
        """
        RETURN: list[str], the held fault lines, GROUPED BY DIRECTORY
                in the roll-call's order -- faults of no listed
                directory (the walk's own, '.') first -- and in arrival
                order within one directory.
        """
        rank = {d: i for i, d in enumerate(self.dir_order)}
        return [line for _, (_, line)
                in sorted(enumerate(self.fault_list),
                          key=lambda p: (rank.get(p[1][0], -1), p[0]))]

    def on_tree_done(self, when, good, fail_n, meta_n=0, skip_n=0,
                     not_run_n=0, unrun_n=0, aborted_n=None, untested_n=0,
                     unread_n=0):
        """RETURN: None. The stream's own closing word, held for the
        tail; a line in the VERBOSE tier alone. 'untested_n' is what the
        run came to no result of -- the third closing number. 'skip_n',
        what the wish did not want, and 'meta_n', what the standard label
        hid, are no results and are not shown (ruled 2026-12-28)."""
        self.good_f = good
        self.fail_n = fail_n
        #  An absent optional arrives as None (receiver.py); zero is
        #  what it means.
        self.untested_n = untested_n or 0
        #  WHAT NO PLATFORM TOOK (intend/45 R-6): its test directories.
        self.not_run_n = not_run_n or 0
        #  NOT EXECUTED UNDER '--lenient' (spec/50 D-9): said in a NOTE.
        self.unrun_n = unrun_n or 0
        self.unread_n = unread_n or 0
        #  THE RUN ENDED AT ITS FIRST FAILURE (run O-70): None where it
        #  did not; else the cases stopped or never started.
        self.aborted_n = aborted_n
        if self.tier is not E_Tier.VERBOSE: return
        self._line(when, "TREE ", self.ink.bold("TREE "),
                   "done, %d failure(s)" % fail_n,
                   "done, %d failure(s)" % fail_n)

    def on_misfit(self, kind, **fields):
        """RETURN: None. A known kind whose structure does not fit: a
        fault, and so the log's; the stream walks on."""
        directory = fields.get("directory", ".")
        when      = fields.get("when", "")
        prefix, prefix_ink = self._prefix(when)
        text = "event of kind '%s' does not fit the vocabulary" % kind
        self._band(when, directory)
        line = "%s%s %s" % (prefix_ink, self.ink.block_error("ERROR"), text)
        plain = "%sERROR %s" % (prefix, text)
        self.fault_list.append((directory, plain))
        if self.tier is E_Tier.SILENT: self.write_error(line)
        else:                          self._flow(plain, line)

    # -- the closing blocks ------------------------------------------------
    def _verdict_of(self, key):
        """
        RETURN: str, the verdict recorded under the (directory, node)
                'key' -- the tuple form every other database here is
                keyed by, read out of the nested store.

        KeyError, where no run stands under that key.
        """
        return self.verdict_db[key[0]][key[1]]

    def _count(self, directory):
        """
        RETURN: [0] int, how many of the directory's runs ended 'ok'.
                [1] int, how many runs the directory saw at all.
        """
        node_db = self._counted_db(directory)
        return (sum(1 for verdict in node_db.values() if verdict == "ok"),
                len(node_db))

    def _counted_db(self, directory):
        """
        RETURN: dict, task -> verdict: what of 'directory' is COUNTED, in
                its line of the roll-call and in RESULTS.

        THE RUN COUNTS WHAT EVERY LATER FACE CAN NAME (the list of errors,
        D-141): cases. A BUILD or DEPLOY that failed is counted by the
        cases that are red FOR IT -- the directory's end names such a
        node ('by_case') --, and by itself where there is none: under
        '--lenient' its cases are untested, and a red case of another
        matter beside it does not take it out of the count (ruled
        2026-12-30, 23:02). MEASURED before (main 62441451): '3 ok, 2
        fail' for one failed build and its one case; 'hwut.report.list
        --fail' named one, the gate counted one.
        """
        by_case = self.by_case_db.get(directory, ())
        return {task: verdict
                for task, verdict in self.verdict_db.get(directory,
                                                         {}).items()
                if task not in by_case}

    def _directory_good_f(self, directory):
        """
        RETURN: bool, True where the directory is good in the roll-call:
                it ended well as a whole AND every case counted for it
                ended 'ok'.
                False, else -- also where its end was never told.

        A DIRECTORY IS '[OK]' ONLY WHERE EVERY CASE COUNTED FOR IT IS OK
        (D-50). Its end is told once, by this host; a case of it may be
        shown again afterwards, red, as a far host reported it (spec/63
        E-58). The tag follows the count it stands beside.
        """
        ok_n, total_n = self._count(directory)
        return bool(self.dir_good_db.get(directory)) and ok_n == total_n

    def _tag_of(self, directory):
        """
        RETURN: (bool, str, str), of 'directory' in the roll-call: whether
                it is good, its badge, and its count '<ok>/<total>'.

        A DIRECTORY WHOSE CASES WERE ALL SKIPPED IS NOT GREEN (the list of
        errors, D-106): where no case of it came to a result and cases of
        it were skipped -- a tool that is not to be had --, the badge is
        TAG_UNTESTED and the count '0/<skipped>'. MEASURED before (main
        62441451): '[OK] 0/0' beside the NOTE '1 case(s) skipped' and
        exit 4.
        """
        ok_n, total_n = self._count(directory)
        skipped_n     = self.skipped_db.get(directory, 0)
        if total_n == 0 and skipped_n:
            return False, TAG_UNTESTED, "0/%d" % skipped_n
        good = self._directory_good_f(directory)
        return (good, self.vocabulary.directory_tag(good, ok_n, total_n),
                "%d/%d" % (ok_n, total_n))

    def _failure_key_list(self, directory):
        """
        RETURN: list, the (directory, node) keys of the directory's
                not-ok runs, node-sorted -- an unknown verdict reads
                not-ok.
        """
        return sorted((directory, node)
                      for node, verdict
                      in self.verdict_db.get(directory, {}).items()
                      if verdict != "ok")

    def _shown_directory_list(self):
        """
        RETURN: list of str, the directories of 'self.dir_order' the
                final tree names -- all, but one that lies in a bubble
                NOT RUN and saw nothing: a bubble whose hand-over failed
                at its start leaves its directories announced and unrun,
                and its marker line says why (spec/42 section 6).
        """
        def unrun_bubble_f(directory):
            return any(bubble == "." or directory == bubble
                       or str(directory).startswith(bubble + "/")
                       for bubble in self.not_run_db)
        #  A RUN ENDED AT ITS FIRST FAILURE (run O-70) leaves directories
        #  announced and never begun: its NOTE counts their cases.
        aborted_f = getattr(self, "aborted_n", None) is not None
        return [directory for directory in self.dir_order
                if directory in self.verdict_db
                or directory in self.dir_good_db
                or not (aborted_f or unrun_bubble_f(directory))]

    def _directory_tree(self):
        """
        RETURN: dict, the root of a tree built from every path in
                '_shown_directory_list()' and every bubble not run, one
                node per '/'-separated segment. A node that is itself
                one of the run's directories carries 'directory' (the
                full path); a bubble not run carries 'not_run' (its
                marker and reason); a node that is only a path segment
                on the way to one carries neither.

        '.' (the walk's own root) becomes a single node named '.'; a
        path never splits into zero segments.
        """
        root = {"children": {}, "order": [], "directory": None,
                "not_run": None}

        def node_of(path):
            part_list = [p for p in str(path).split("/") if p] or ["."]
            node = root
            for part in part_list:
                if part not in node["children"]:
                    node["children"][part] = {"children": {}, "order": [],
                                              "directory": None,
                                              "not_run": None}
                    node["order"].append(part)
                node = node["children"][part]
            return node

        shown_set = set(self._shown_directory_list())
        for path in self._tree_path_list():
            node = node_of(path)
            if path in self.not_run_db: node["not_run"] = self.not_run_db[path]
            if path in shown_set:       node["directory"] = path
        return root

    def _tree_path_list(self):
        """
        RETURN: list of str, what the final tree names, in the order it
                is met: the shown directories in walk order, each bubble
                not run placed before the first of them it precedes in
                path order -- where none follows, last.
        """
        #  A BUBBLE NOT RUN STANDS WHERE THE WALK WOULD HAVE MET IT:
        #  before the first directory that sorts after it, component by
        #  component, as the walk descends.
        result = list(self._shown_directory_list())
        for bubble in sorted(self.not_run_db,
                             key=lambda path: str(path).split("/")):
            key = str(bubble).split("/")
            at  = next((i for i, path in enumerate(result)
                        if str(path).split("/") > key), len(result))
            result.insert(at, bubble)
        return result

    def _named(self, directory):
        """RETURN: str, the directory as it is SAID: '.' by its path
        from the tree's root conf where the face handed one, every
        other directory as it is."""
        if directory == "." and self.here_name: return self.here_name
        return directory

    def _write_directory_tree(self, write, w):
        """
        RETURN: None. The tree written depth-first.

        THE CONNECTOR SAYS WHETHER ANYTHING FOLLOWS AT ITS OWN LEVEL:
        "+--- " where a sibling stands below it, "'--- " where none
        does -- so the last of a group closes it visibly.

        AND WHETHER THE NODE IS A PLACE OR A WAY TO ONE. A LEAF ends
        in one blank: "'--- suite/TEST". A JUNCTION -- no run of its
        own, sub-branches below it -- ends in a DOT: "'---. suite".
        The dot is a way, not a destination, and the eye can tell the
        two apart without reading the name.

        A JUNCTION IS SIX COLUMNS WIDE because the indent below it is
        four per level and must not step sideways; a leaf hangs
        nothing below it, so it may be five. A place that also
        branches keeps six.

        THE INK, where the ink is on: everything that is TREE -- the
        bars, the connectors, a junction's name -- is the directory's
        ORANGE, the one colour a directory has wherever it is named.
        A leaf's name is two things: the ROAD to it, green, with the
        '/' that ends the road; and the PLACE, the TEST directory
        itself, red.

        A NODE THAT ONLY LEADS SOMEWHERE IS NOT A LEVEL. A segment
        with exactly one child and no run of its own is joined to that
        child by '/' rather than given a line: 'adm/TEST' is one
        place, and drawing it as two says there was a choice at 'adm'
        that was never there. Where sub-branches DO exist the segment
        is named alone, because there the choice is real.

        The right side is '[OK]'/'[FAIL]' RIGHT-ALIGNED -- the two
        differ in width and their ends must still stand in one column
        -- with the '<ok>/<total>' count beyond it, right-aligned to
        'w'. The fill is DOT-SPACE: the tree already draws lines of
        its own, and a solid rule beside them reads as a second set
        of them.
        """
        def collapse(part, node):
            """
            RETURN: [0] str, the label -- the segment, joined by '/'
                        to each single onward child that carries no
                        run of its own.
                    [1] dict, the node the label ends at.
            """
            while node["directory"] is None and node["not_run"] is None \
                  and len(node["order"]) == 1:
                only = node["order"][0]
                part = "%s/%s" % (part, only)
                node = node["children"][only]
            return part, node

        def leaf_label(label):
            """
            RETURN: str, the leaf's name PAINTED: the way to it green,
                    the '/' included, and the last part -- the TEST
                    directory itself -- red. 'TEST' is the place; what
                    precedes it is the road, and the two are read
                    differently.
            """
            head, sep, tail = label.rpartition("/")
            return "%s%s" % (self.ink.ok(head + sep) if sep else "",
                             self.ink.fail(tail))

        def recurse(node, indent):
            child_n = len(node["order"])
            for i, part in enumerate(node["order"]):
                label, child = collapse(part, node["children"][part])
                last_f    = (i == child_n - 1)
                directory = child["directory"]
                not_run   = child["not_run"]
                branch_f  = bool(child["order"])
                #  THE CONNECTOR: a JUNCTION ends in a dot; a LEAF ends
                #  in one blank; a place that ALSO branches keeps two,
                #  so that the indent of what hangs below it -- four
                #  per level -- is unmoved. A leaf hangs nothing, so
                #  its width need not match.
                connector = _connector(directory is None and not_run is None,
                                       branch_f, last_f)
                left      = "%s%s%s%s" % (TREE_INDENT, indent,
                                          connector, label)
                #  THE INK: everything that is TREE -- the indent's
                #  bars, the connector, a junction's name -- is the
                #  directory's orange; a leaf's name is road and
                #  place, green and red.
                tree_ink  = self.ink.directory("%s%s%s" % (TREE_INDENT,
                                                            indent,
                                                            connector))
                label_ink = leaf_label(label) if directory is not None \
                            else self.ink.directory(label)
                if directory is not None and directory in self.platform_db:
                    label     += self._where(directory)
                    label_ink += self.ink.dim(self._where(directory))
                    left       = "%s%s" % (left, self._where(directory))
                left_ink  = "%s%s" % (tree_ink, label_ink)
                if not_run is not None:
                    #  A BUBBLE NOT RUN: its marker, the reason beside it;
                    #  a directory of its own that ran below it keeps
                    #  its line, here and in the branch beneath.
                    write(self._marker_line(
                        "%s%s" % (tree_ink, self.ink.directory(label + "/")),
                        not_run))
                if directory is not None:
                    good, tag, counts = self._tag_of(directory)
                    right, right_ink = _tag_and_count(
                        tag, counts, good, self.ink,
                        self.vocabulary.tag_width(TAG_WIDTH))
                    fill = max(w - len(left) - len(right) - 2, 1)
                    dots = _dot_space_fill(fill)
                    write("%s %s %s" % (left_ink, self.ink.dim(dots),
                                        right_ink))
                elif not_run is None:
                    write(left_ink)
                recurse(child, indent + ("    " if last_f else "|   "))
        #  ONE DIRECTORY IS NOT A TREE. A connector says "this branches
        #  from something"; with nothing to branch from, the name
        #  stands alone at the indent, and the right side as usual.
        path_list = self._tree_path_list()
        if len(path_list) == 1 and path_list[0] in self.not_run_db:
            write(self._marker_line(
                "%s%s" % (TREE_INDENT,
                          self.ink.directory(self._named(path_list[0]) + "/")),
                self.not_run_db[path_list[0]]))
            return
        if len(path_list) == 1:
            self._write_lone_directory(write, w, path_list[0])
            return
        recurse(self._directory_tree(), "")

    def _write_lone_directory(self, write, w, directory):
        """RETURN: None. The line of the run's one directory went out by
        'write', 'w' columns wide: its name at the indent, no connector, and
        the right side as in the tree."""
        good, tag, counts = self._tag_of(directory)
        where     = self._where(directory)
        left      = "%s%s%s" % (TREE_INDENT, self._named(directory), where)
        right, right_ink = _tag_and_count(
            tag, counts, good, self.ink,
            self.vocabulary.tag_width(TAG_WIDTH))
        fill = max(w - len(left) - len(right) - 2, 1)
        write("%s%s %s %s" % (left[:len(left) - len(where)],
                              self.ink.dim(where),
                              self.ink.dim(_dot_space_fill(fill)),
                              right_ink))

    def _where(self, directory):
        """
        RETURN: str, ' (<platform>)' -- the platform that measured
                'directory', said once per directory (spec/42 section 6).
                '', where this machine measured it.
        """
        platform = self.platform_db.get(directory)
        return " (%s)" % platform if platform else ""

    def _marker_line(self, left_ink, not_run):
        """
        RETURN: str, a bubble NOT RUN in the final tree: 'left_ink' -- the
                tree's part and the bubble's name, painted -- then its
                marker, '[PLATFORM not reachable]', and the NOTE's reason
                beside it. No count:
                the fold counts nothing of it (ruling 21).
        """
        marker, reason = not_run
        return "%s  %s  %s" % (left_ink, self.ink.bold(marker),
                               self.ink.dim(reason))

    def _hint_key_list(self, directory):
        """
        RETURN: list, the directory's not-ok (directory, node) keys
                whose failure is NOT a DEVIATION -- a plain compare
                mismatch is the ordinary business a test suite exists
                to catch, not a hint. What earns a line here is
                why a test never got as far as a comparison at all:
                killed by the supervisor, a broken pipe, a missing
                pype script, an interpreter not found, and the like.
        """
        return [key for key in self._failure_key_list(directory)
                if self.vocabulary.quiet_category is None
                or self.vocabulary.category_of(
                       self.report_db.get(key, self._verdict_of(key)))
                   is not self.vocabulary.quiet_category]

    def tail(self):
        """RETURN: None. See '_tail'; the progress line is lifted for
        good before the closing blocks are written."""
        self._progress_clear()
        self.progress_write = None
        self._tail()

    def _tail(self):
        """
        RETURN: None. The DIRECTORIES roll-call, the FAULTS met (QUIET
        tier), and the HINTS block, last -- nothing in the SILENT
        tier.
        """
        #  THE LISTS ARE THE TREE'S, NOT THE SCREEN'S: a silent run still
        #  leaves them as they stand, and only says nothing about them.
        if self.tier is E_Tier.SILENT:
            self._wallflowers_refreshed(); return
        write, ink, w = self.write, self.ink, self.width
        ok_total   = sum(1 for node_db in self.verdict_db.values()
                         for verdict in node_db.values()
                         if verdict == "ok")
        fail_total = sum(len(node_db)
                         for node_db in self.verdict_db.values()) - ok_total

        write("")
        write("=" * w)
        head_right = "%d %s, %d %s, %s" % (ok_total,
                                           self.vocabulary.count_good,
                                           fail_total,
                                           self.vocabulary.count_bad,
                                           self._elapsed())
        write("DIRECTORIES%*s" % (w - len("DIRECTORIES"), head_right))
        write("-" * w)
        if not self._tree_path_list():
            write("    (no directory ran)")
        else:
            self._write_directory_tree(write, w)
        if self.event_f and self.good_f is None:
            write("    the stream ended without 'tree-done'")

        if self.tier is E_Tier.QUIET and self.fault_list:
            write("")
            write("=" * w)
            write("FAULTS")
            write("-" * w)
            for line in self._fault_lines():
                write(line)

        fail_dir_list = [d for d in self.dir_order
                         if self._hint_key_list(d)]
        if not self.failure_summary_f: fail_dir_list = []
        if not fail_dir_list:
            self._write_refused(write, w)
            self._write_frame_notes(write, w)
            self._write_no_test(write, w)
            self._write_silent(write, w)
            write("=" * w)
            self._write_final_bar(write, w)
            self._write_platform_notes(write)
            return
        write("")
        write("=" * w)
        write("HINTS")
        write("-" * w)
        #  'HINTS' was 'FAILURES'. A plain 'differs from GOOD' is left
        #  out (see '_hint_key_list') and never carries a shape
        #  (GREW/SHRANK/DIVERGED, E-29): E-31 rules the RUN never
        #  takes one, since its compare aborts on the first mismatch
        #  and has read neither text whole. That stays 'hwut.report's
        #  question, unchanged.
        #
        #  EVERY PHRASE HERE COMES THROUGH 'word.phrase()' AND FROM
        #  NOWHERE ELSE -- one table to review, and one table to
        #  translate (D-6). A phrase written inline at a call site is
        #  a word no reviewer of the table would ever see.
        #
        #  GROUPED, AND NOTHING SAID TWICE (D-35): the CATEGORY first,
        #  under its heading; the DIRECTORY once within it; the
        #  APPLICATION once within that, ':' beneath where its choices
        #  repeat it -- the flow's own columns ('_run_body'). A failed
        #  frame is ENVIRONMENT's, under its directory. The shape is
        #  'hint_line_list', shared with 'hwut.report'.
        item_list = []
        for directory in fail_dir_list:
            for key in self._hint_key_list(directory):
                token = self.report_db.get(key, self._verdict_of(key))
                file, _, rest = _display_name(key[1]).partition(" ")
                item_list.append((self.vocabulary.category_of(token),
                                  directory, file, rest.strip() or None,
                                  token, self.detail_db.get(key),
                                  self.cause_db.get(key)))
        for line in hint_line_list(item_list, self.vocabulary,
                                   ink.fail, self._ink_dir):
            write(line)
        #  THE POINTER TO 'hwut.help' (D-34): once, where any failure is
        #  more than a plain deviation from GOOD.
        subtle_f = self.vocabulary.subtle_f
        if self.vocabulary.help_hint is not None \
           and any(any(subtle_f(self.report_db.get(key,
                                                   self._verdict_of(key)))
                       for key in self._hint_key_list(d))
                   for d in fail_dir_list):
            write("")
            write(self.vocabulary.help_hint)
        self._write_refused(write, w)
        self._write_frame_notes(write, w)
        self._write_no_test(write, w)
        self._write_silent(write, w)
        write("=" * w)
        self._write_final_bar(write, w)
        self._write_platform_notes(write)

    def _write_platform_notes(self, write):
        """
        RETURN: None. AFTER RESULTS, one NOTE per toolbox whose step
                failed (spec/50 section 6; U-77) -- what it stopped at,
                the failure's name, what went wrong, the way past; the
                log of the step's raw output beneath, where one was
                written. Nothing where every platform did its work.
        """
        if getattr(self, "unrun_n", 0):
            write("NOTE: %i case(s) not executed, not booked: their build "
                  "or deploy failed ('--lenient')." % self.unrun_n)
        if getattr(self, "aborted_n", None) is not None:
            write("NOTE: the run ended at its first failure "
                  "('--abort-on-first-fail'): %i case(s) not run, not "
                  "booked." % self.aborted_n)
        if getattr(self, "unread_n", 0):
            #  "NOT TAKEN AS A TEST", not "header not read": a header may
            #  read and the file still be no test -- no language names
            #  its extension (the list of errors, D-133).
            write("NOTE: %i test file(s) not taken as a test (ERROR above): "
                  "untested, not booked -- its cases in 'BOOK/book.csv'; "
                  "one run without a choice where that holds none. => set "
                  "it right ('hwut.config.show <file>' reads it back)"
                  % self.unread_n)
        said = set()
        for name, step, failure, text, log, host_f \
            in self.platform_failure_list:
            #  What is not to be had: one NOTE per cause.
            key = (name, step, failure, text if step == "provide" else None,
                   host_f)
            if key in said: continue
            said.add(key)
            write("NOTE: %s." % _toolbox_note(name, step, failure, text,
                                              host_f))
            if log: write("      See %s" % shown_path(log))

    def _write_no_test(self, write, w):
        """
        RETURN: None. The TEST directories that hold no test (2026-12-01,
                r-10j, D-81; worded 2026-12-05): those where no file is
                configured as a test gathered under ONE HINT, a list; a
                conf that does not read one HINT per directory, its fault
                beside it. Nothing where every directory holds one.
        """
        if not self.no_test_db: return
        empty_list = sorted(d for d, text in self.no_test_db.items()
                            if text == "no test")
        write("")
        if empty_list:
            write("HINT  TEST directories without a test (an @hwut header "
                  "missing?):")
            for directory in empty_list:
                write("          %s" % self._named(directory))
        for directory in sorted(set(self.no_test_db) - set(empty_list)):
            write("HINT  %s: %s" % (self._named(directory),
                                    self.no_test_db[directory]))

    def _write_final_bar(self, write, w):
        """
        RETURN: None. THE LAST TWO LINES OF A RUN, as 'results_line_list'
                draws them, from the counts this flow kept. Nothing where
                nothing was counted.

        AN UNACCEPTED NOMINAL IS A FAILURE, counted as one (O-25).
        THE LINE ALWAYS STANDS (2026-12-01, D-81): a script reading the
        last lines finds one, '0 ok, 0 fail' included.
        """
        count_list = [self._count(directory)
                      for directory in self.verdict_db]
        ok_n   = sum(ok for ok, _ in count_list)
        run_n  = sum(total for _, total in count_list)
        line_list = results_line_list(
                        ok_n, run_n - ok_n, w, self.ink,
                        untested_n=self.untested_n,
                        not_run_n=self.not_run_n,
                        seconds=self._elapsed_seconds(),
                        total=None if self.started_at is None
                              else "%.2f" % (time.monotonic() - self.started_at),
                        vocabulary=self.vocabulary, always_f=True)
        if not line_list: return
        write("")
        for line in line_list: write(line)

    def _elapsed_seconds(self):
        """
        RETURN: str, the whole stream's span in seconds, two decimals
                ('58.23'); '-' where no event arrived or a 'when' does
                not parse.
        """
        if self.when_last is None: return "-"
        try:
            t0 = datetime.fromisoformat(str(self.when_first))
            t1 = datetime.fromisoformat(str(self.when_last))
            return "%.2f" % (t1 - t0).total_seconds()
        except (TypeError, ValueError):
            return "-"

    def _write_frame_notes(self, write, w):
        """
        RETURN: None. The frame scripts that did not end well (ruled
                2026-10-17; worded 2026-12-05) under ONE NOTE, per
                directory as the DIR line names it:

                - ONE LINE PER SCRIPT and exit, in the order of the frame
                  (on_entry, on_before_test, on_after_test, on_exit): the
                  role, how it exited, for a script around the test runs
                  'all N runs' or 'k of N runs', then '$ <its command>' as
                  written;
                - under it the last stderr line, once, where the script's
                  runs share it; under 'k of N' the runs, sorted, at most
                  RUN_SHOWN_N, each with its stderr line where they differ;
                - a last stderr line every script of the directory shares
                  (two or more) said ONCE, 'stderr (all):'.

                Nothing where every frame ended well.
        """
        if not self.frame_note_list: return
        write("")
        write("NOTE  frame scripts that did not end well (helpers, no "
              "verdict):")
        for directory in dict.fromkeys(d for d, *_ in self.frame_note_list):
            write("          %s" % self._named(directory))
            for line in frame_note_line_list(
                    [(r, e, c) for d, r, e, c in self.frame_note_list
                     if d == directory],
                    len(self.case_run_db.get(directory, ()))):
                write("              %s" % line)

    def _write_silent(self, write, w):
        """
        RETURN: None. THE WALLFLOWERS (X-SILENT), once at the end: the lists
                refreshed, and ONE NOTE line naming where they are. Where no
                sink stands or a list could not be written, the note lists
                the paths itself. Nothing is printed where nothing was
                silent.
        """
        path_list, where = self._wallflowers_refreshed()
        if not path_list: return
        write("")
        for line in wallflower_note_list(path_list, where):
            write(line)

    def _wallflowers_refreshed(self):
        """
        RETURN: (list[str], str|None) -- every wallflower's path as seen
                from the call directory, and where the lists stand (None:
                no sink, or a list could not be written). Every EXPLORED
                directory goes to 'write_wallflowers', none included, so a
                stale list goes.
        """
        def reachable(directory):
            """RETURN: str, 'directory' as seen from the call directory."""
            return shown_path(os.path.relpath(os.path.join(self.root or "", directory)))

        directory_db = {reachable(directory): sorted(self.silent_db.get(
                                                         directory, []))
                        for directory in self.dir_order}
        for directory in self.silent_db:
            directory_db.setdefault(reachable(directory),
                                    sorted(self.silent_db[directory]))
        path_list = sorted(os.path.normpath(os.path.join(directory, name))
                           for directory, name_list in directory_db.items()
                           for name in name_list)
        where = self.write_wallflowers(directory_db) \
                if self.write_wallflowers is not None else None
        return path_list, where

    def _write_refused(self, write, w):
        """
        RETURN: None. The REFUSED block (E-41): everything not run --
                one block at the end. Nothing where nothing was
                refused.

        GROUPED AS HINTS IS, AND NOTHING SAID TWICE (D-42): the REASON
        first, as the heading; the DIRECTORY once within it; the
        APPLICATION once within that, ':' beneath where its choices
        repeat it. A reason carrying ' => ' names its remedy, which
        stands on a line of its own under the heading.
        """
        if not self.refused_db: return
        write("")
        write("=" * w)
        write("REFUSED -- not run")
        write("-" * w)
        group_db = {}                     # reason -> directory -> [node]
        for directory in self.dir_order:
            for node, reason in self.refused_db.get(directory, ()):
                group_db.setdefault(reason, {}) \
                        .setdefault(directory, []).append(node)
        first_f = True
        for reason, directory_db in group_db.items():
            if not first_f: write("")
            first_f = False
            head, arrow, remedy = reason.partition(REMEDY_MARK)
            write(head)
            if arrow: write("%s%s" % (REMEDY_MARK.lstrip(), remedy))
            for directory, node_list in directory_db.items():
                write("    " + self._ink_dir(directory))
                last_file     = None
                choice_column = 0
                for node in node_list:
                    file, _, rest = _display_name(node).partition(" ")
                    choice   = rest.strip() or None
                    repeat_f = (last_file == file)
                    if not repeat_f: choice_column = len(file) + CHOICE_GAP
                    last_file = file
                    shown     = ":" if repeat_f else file
                    write("        " + ("%-*s%s" % (choice_column, shown,
                                                    choice)
                                        if choice else shown))
        #  THE POINTER TO 'hwut.help' (D-34, D-46): once, where a
        #  refusal names a remedy -- there is then something to explain.
        if self.vocabulary.help_hint is not None \
           and any(REMEDY_MARK in reason for reason in group_db):
            write("")
            write(self.vocabulary.help_hint)


def _not_run_marker(directory, platform, reason, text):
    """
    RETURN: (str, str), a bubble not run as the final tree says it: the
            marker '[PLATFORM not reachable]' and the reason beside it:
            the NOTE's 'text' without what the line already says, the
            bubble's '<directory>/: ' and "platform '<platform>' not
            reachable: ".

    ONE MARKER: a bubble whose platforms none is specified is outside the
    wish and is not said at all (platforms P-6, ruled 2026-12-01); the
    marker '[PLATFORM not available]' went with it (plan/50 PF-8).
    """
    marker = "[PLATFORM not reachable]"
    for prefix in ("%s/: " % directory,
                   "platform '%s' not reachable: " % platform):
        if text.startswith(prefix): text = text[len(prefix):]
    return marker, text


def hint_line_list(item_list, vocabulary, fail_ink=str, directory_ink=str):
    """
    RETURN: list of str, the body of a HINTS block -- category heading,
                 each directory once beneath it, each application once
                 beneath that with ':' where its choices repeat it, and
                 the phrase in one column, ':' where it repeats the one
                 above (D-35).
            [], where 'item_list' is empty.

    ONE SHAPE, TWO FACES: 'hwut.run' (CPlainFlow) and 'hwut.report'
    draw HINTS through here, so the two pages cannot drift apart.

    'item_list' holds (category, directory, file, choice, token, detail,
    cause) in walk order; 'choice', 'detail' and 'cause' are None where
    none stands. Categories print in 'vocabulary.category_tuple' order,
    directories in the order they first appear. 'fail_ink' paints the
    phrase, 'directory_ink' the directory.
    """
    group_db       = {}                  # category -> directory -> [item]
    directory_list = []
    for category, directory, file, choice, token, detail, cause \
        in item_list:
        if directory not in directory_list: directory_list.append(directory)
        group_db.setdefault(category, {}).setdefault(directory, []) \
                .append((file, choice, token, detail, cause))
    #  THE BRIEFING FOLLOWS THE WIDEST OF THEM, so the reasons stand in
    #  one column down the whole block: the reason is what this block
    #  exists to be read for, and a reason that moves is one the eye
    #  must hunt for on every line.
    brief_column = 0
    for _, _, file, choice, _, _, _ in item_list:
        width = len(file)
        if choice: width += CHOICE_GAP + len(choice)
        brief_column = max(brief_column, width + BRIEF_GAP)
    line_list = []
    for category in vocabulary.category_tuple:
        directory_db = group_db.get(category)
        if not directory_db: continue
        if line_list: line_list.append("")
        line_list.append(vocabulary.heading_db[category])
        for directory in directory_list:
            entry_list = directory_db.get(directory)
            if not entry_list: continue
            #  THE DIRECTORY, ONCE, and in the directory's colour.
            line_list.append("    " + directory_ink(directory))
            last_file     = None
            last_phrase   = None
            last_detail   = None
            choice_column = 0
            for file, choice, token, detail, cause in entry_list:
                repeat_f = (last_file == file)
                if not repeat_f: choice_column = len(file) + CHOICE_GAP
                last_file = file
                shown     = ":" if repeat_f else file
                left      = "%-*s%s" % (choice_column, shown, choice) \
                            if choice else shown
                #  THE SAME PHRASE IS NOT SAID TWICE (D-35): ':' under
                #  the one above, as the application's name.
                said        = vocabulary.phrase(token)
                right       = ":" if said == last_phrase else said
                last_phrase = said
                line = "        %-*s%s" % (brief_column, left,
                                           fail_ink(right))
                #  THE NUMBERS BESIDE THE WORD (O-19): which cap, the
                #  cap, the peak -- what a reader of a kill asks first.
                #  Said once: beneath the same phrase and the same
                #  detail, nothing more (D-35).
                if detail is not None \
                   and not (right == ":" and detail == last_detail):
                    line += "  (%s)" % detail
                last_detail = detail
                if cause  is not None: line += "  <- %s" % cause
                line_list.append(line)
    return line_list


def _toolbox_note(name, step, failure, text, host_f=False):
    """
    RETURN: str, what a run says of the toolbox 'name' whose 'step' ended
            with 'failure', 'text' the reason; the reason alone, where no
            toolbox is concerned ('name' is ''). 'host_f': 'name' is a host.

    THE WAY PAST IS NAMED ONLY WHERE IT TAKES OUT WHAT IS NOT TO BE HAD (book
    D-116): a toolbox, or a host, that did not come up. One that lacks a tool
    serves its other cases. 'local' IS A HOST, NO TOOLBOX (intend/85 law 32):
    this machine, without which no case runs that needs no tool.
    """
    if not name: return text
    if host_f or name == "local":
        note = "host '%s' %s (%s): %s" % (name, failure, step, text)
        return note if name == "local" \
                       or step in ("shutdown", "teardown", "provide") else \
               "%s; take it out: '--exclude-host %s'" % (note, name)
    note = "toolbox '%s' %s (%s): %s" % (name, failure, step, text)
    if step == "provide" or failure == NOT_RENEWED: return note
    return "%s; take it out: '--exclude-toolbox %s'" % (note, name)


def results_line_list(ok_n, fail_n, w, ink, untested_n=0,
                      seconds=None, total=None,
                      vocabulary=RUN_VOCABULARY, not_run_n=0,
                      always_f=False):
    """
    RETURN: list[str], THE CLOSING TWO LINES: one line of numbers under
            the prefix 'RESULTS:', then one bordered bar of width 'w'
            whose regions are the ok, untested and failed counts IN
            PROPORTION -- the shape of the run, read before its numbers
            are. Empty where nothing was counted -- unless 'always_f' (the
            run's own flow, D-81); the numbers alone where nothing was
            drawn.

            RESULTS: <ok> ok, <fail> fail, [<untested> untested,]
                     [<s.ss> [sec]]
            |    ok    |untested|   fail   |

    Spoken alike by every face that closes on counts: 'hwut.run' from
    its flow, 'hwut.report' from its rows -- which ran no run and so
    passes no 'seconds'.

    A RESULT IS OK, FAIL OR UNTESTED (ruled 2026-12-28, Frank-Rene: "OK,
    and FAIL are a result and UNTESTED documents the absence of a result.
    That is the space of results. Anything else, we report along the axis
    of 'why'."). UNTESTED is a case that was asked for and came to no
    result -- on a run: a tool, a toolbox or a host did not provide for
    it, or the run ended before it; in a report: no verdict on the
    revision (intend/53 V-16). Its why stands in a NOTE or beside its
    row, not here. It is said where it is not zero.

    NO NUMBER HERE FOR WHAT WAS NOT ASKED FOR: a case that the wish did not
    want and a case that a label hid are no results ('skip_n' and 'meta_n'
    of 'tree-done' say them to who asks). MEASURED before: "70 ok, 0 fail,
    512 skip" of a share that named eight pages of a directory.

    NOR FOR WHAT WAS REFUSED: a refusal is said of a file, in the flow
    ('refused [UNTESTED]') and in the closing block that names its reason.

    THE PREFIX IS THE ANCHOR. A test whose subject is the FLOW and not
    its arithmetic tolerates this line with one eq-pattern,
    'RESULTS: .*'; a test whose subject IS the line must not.

    Each region opens with '|' and carries its word CENTRED -- or its
    first letter where the word does not fit, or nothing where only the
    border fits. A NON-EMPTY REGION IS NEVER NARROWER THAN ITS BORDER:
    one failure among a thousand passes still shows, which proportion
    alone would round away.

    UNACCEPTED is drawn with the failures.
    """
    run_n = ok_n + fail_n
    if run_n == 0 and not not_run_n \
       and not untested_n and not always_f:
        return []

    #  THE COUNTING WORDS ARE THE FLOW'S (D-40): 'ok' and 'fail' for a
    #  test run, what the vocabulary handed in says for another.
    good_word, bad_word = vocabulary.count_good, vocabulary.count_bad
    part_list = ["%d %s" % (ok_n, good_word), "%d %s" % (fail_n, bad_word)]
    #  NOT MEASURED ON THE REVISION ASKED (intend/53 V-16): neither ok
    #  nor fail -- a region of its own.
    if untested_n:  part_list.append("%d untested" % untested_n)
    #  WHAT NO PLATFORM TOOK (intend/45 R-6): a green run that measured
    #  less says so on its last line.
    if not_run_n:   part_list.append("%d %s not run"
                                     % (not_run_n, "directory"
                                        if not_run_n == 1
                                        else "directories"))
    if seconds is not None: part_list.append("%s [sec]" % seconds)
    #  THE WHOLE RUN, not only its tests: 'seconds' spans the event
    #  stream, from the first run to the last; 'total' is the wall time
    #  since the face began -- exploring, planning and closing included.
    if total is not None:   part_list.append("%s [sec] total" % total)
    line_list = ["RESULTS: %s" % ", ".join(part_list)]

    total = run_n + untested_n
    if total == 0: return line_list
    span_db  = {"ok": ok_n, "untested": untested_n, "fail": fail_n}
    #  A NON-EMPTY REGION IS AT LEAST ITS BORDER. Reserve one column
    #  each, share the rest by proportion, and give the remainder to the
    #  largest. ONE COLUMN IS HELD BACK for the CLOSING MARKER: the bar
    #  is bounded on both sides, so its right edge is as plain as its
    #  left and a region that runs to the end does not look cut off.
    floor_db = {k: (1 if n else 0) for k, n in span_db.items()}
    free     = w - 1 - sum(floor_db.values())
    width_db = {k: floor_db[k] + (n * free) // total
                for k, n in span_db.items()}
    rest     = w - 1 - sum(width_db.values())
    width_db[max(span_db, key=lambda k: span_db[k])] += rest

    def region(word, width):
        """RETURN: str, '|' then 'word' centred in what is left; the
        first letter where the word does not fit; the border alone where
        nothing else does; nothing where the region is empty."""
        if width <= 0: return ""
        room = width - 1
        text = word if len(word) + 2 <= room \
               else word[0] if room >= 1 else ""
        left = (room - len(text)) // 2
        return "|" + " " * left + text + " " * (room - left - len(text))

    #  THE CLOSING MARKER wears the ground of the LAST non-empty region,
    #  so the bar's colour runs to its own edge.
    last = "fail" if fail_n else "untested" if untested_n else "ok"
    paint_db = {"ok": ink.ground_ok,
                "untested": ink.ground_untested, "fail": ink.ground_fail}
    line_list.append(ink.ground_ok  (region(good_word, width_db["ok"]))
                     + ink.ground_untested(region("untested",
                                                  width_db["untested"]))
                     + ink.ground_fail(region(bad_word, width_db["fail"]))
                     + paint_db[last]("|"))
    return line_list


def wallflower_note_list(path_list, where):
    """
    RETURN: list[str], the NOTE on the files no carrier speaks for
            (X-SILENT): one line with their count and 'where' the lists
            stand -- or, where 'where' is None (no list could be written),
            the count followed by every path of 'path_list' -- then TWO
            TELEGRAPHIC LINES (ruled 2026-11-22, R-103): how to list them
            line by line, how to ignore a selection of them.
            Spoken alike by every face that finds them.
    """
    head = "NOTE: %d wallflower file(s) in TEST directories" % len(path_list)
    hint = ["      list:   hwut.sanitize.propose --wallflowers -o <file>",
            "      ignore: hwut.sanitize.apply <file>"]
    if where is not None:
        return ['%s => "%s"' % (head, where)] + hint
    return [head + ":"] \
           + ["          %s" % path for path in path_list] + hint


def render(event_iterable, write, write_error=None, width=78,
           colour_f=False, tier=E_Tier.PLAIN):
    """
    RETURN: CRunSummary, the events folded -- after every event went
            through one CPlainFlow (flow lines, then the closing
            blocks) under the given width, ink and tier. The
            convenience for a suite or a caller holding the whole
            stream; a face wanting LIVE lines drives CPlainFlow
            itself.
    """
    flow = CPlainFlow(write, write_error, width=width,
                      ink=CInk(colour_f), tier=tier)
    event_list = []
    for item in event_iterable:
        if item is None: break
        event_list.append(item)
        flow.dispatch(item)
    flow.tail()
    return fold(event_list)
