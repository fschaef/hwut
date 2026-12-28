"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwut.run.remote_agent' -- a host operates THE PLAN OF ITS SHARE of a
         run and REPORTS; it writes no verdict (spec/63 section 15; ruled
         2026-12-26: "the runners only report, they do not write verdicts";
         intend/82 H-2, 2026-12-27: "there everything operates as if the plan
         has been handed over by an orchestrator").

    hwut.run.remote_agent <host> <toolbox>[,<toolbox>]... --plan <file>
                          --reports=<directory> [--jobs=<n>]
                                operates the plan of the share <file> with
                                the tools of the toolboxes named, as the host
                                <host>, and writes '<directory>/<host>.report'
    hwut.run.remote_agent --help
                                this text

FOR A HOST THAT NO WIRE REACHES -- a job of a CI. 'hwut.plan <hosts file>
--shares=<directory>' cut the run and wrote the plan of each host's share,
'<host>.plan.json': what a wire would have brought it. The run that collects
the reports books them, and it alone.

THE HOST SELECTS NOTHING AND ORDERS NOTHING: the plan names its cases, their
order and what ties them. It builds its tree entries for those cases, places
them on its own tools, and runs.

THE REPORT is what the daemon of a host says over a wire, in a file: one JSON
object per line.

    report.head       who reports, and what it was measured on: the host, its
                      toolboxes, the revision of this tree ('+changes' where
                      files differ), the version of hwut, its compare, the
                      form of a record
    run.event         one per event of the run
    platform.record   one per case, as it ends: what the book is owed, as data
    plan.done         the last line. A report without it was cut.

A TOOLBOX THAT IS NOT NAMED IS NOT SET UP: its cases are not this host's.
A SHARE IS ONE HOST'S: the file says whose, and another host does not take
it. A plan that names what this tree does not hold is refused, by name.
NOTHING IS BOOKED HERE; no 'BOOK/' of this tree is touched.

EXIT STATUS   says whether the report is whole, not what the cases came to:
    0    the report is written -- red cases stand in it
    2    the command line cannot be read; a toolbox that the project does not
         define; a report of this host that stands already; a revision that
         cannot be read; a share that is no plan, that is another host's, or
         that names what this tree does not hold
    4    the report is written, and a tool did not answer: its cases are in
         the report as skipped
______________________________________________________________________________
"""
import json
import os
import sys

from ..._exit import E_ExitCode
from ....engine.platforms import report

NAME  = "hwut.run.remote_agent"
USAGE = ("usage: %s <host> <toolbox>[,<toolbox>]... --plan <file> "
         "--reports=<directory> [--jobs=<n>] | --help" % NAME)
HELP  = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip()

#  A TOOLBOX THAT THIS HOST WAS NOT TOLD TO PROVIDE stands on this: no host,
#  and so not this one.
ELSEWHERE = "(another host)"


class CAsked:
    """What the command line asks: 'host', the name this host reports under;
    'toolbox_tuple', what it provides; 'plan', the file of its share;
    'reports', the directory of its report; 'jobs', the cases at the same
    time -- None: as many as it has cores."""
    def __init__(self, host, toolbox_tuple, plan, reports, jobs):
        self.host, self.toolbox_tuple = host, toolbox_tuple
        self.plan, self.reports, self.jobs = plan, reports, jobs

    def report_path(self):
        """RETURN: str, where the report of this host stands."""
        return report.path_of(self.reports, self.host)


def asked_of(argv):
    """
    RETURN: CAsked, what 'argv' asks;
            str,    else: why it cannot be read, one line.
    """
    word_list, option_db, index = [], {}, 0
    while index < len(argv):
        word = argv[index]; index += 1
        name, equal, value = word.partition("=")
        if name not in ("--plan", "--reports", "--jobs"):
            if word.startswith("-"): return "'%s' is no option" % word
            word_list.append(word)
            continue
        if not equal:
            if index == len(argv): return "'%s' stands without a value" % name
            value = argv[index]; index += 1
        option_db[name] = value
    for name in ("--plan", "--reports"):
        if not option_db.get(name): return "'%s' is not stated" % name
    if len(word_list) != 2:
        return "a host and its toolboxes are stated, %i word(s) are not" \
               % len(word_list)
    jobs = option_db.get("--jobs")
    if jobs is not None and (not jobs.isdigit() or int(jobs) < 1):
        return "'--jobs' takes a positive integer, not '%s'" % jobs
    return CAsked(word_list[0],
                  tuple(box for box in word_list[1].split(",") if box),
                  option_db["--plan"], option_db["--reports"], jobs)


def refusal_of(asked, root):
    """
    RETURN: None, where the host 'asked' may run a share of the project at
            'root'; str, else: why not, with the remedy. The share itself is
            read by 'share_file.read'.
    """
    from ....engine.orchestrator.plan.toolbox import defined_of
    from ....engine.orchestrator.plan.wish    import LOCAL_PLATFORM
    known_tuple = tuple(name for name, _ in defined_of(root))
    for box in asked.toolbox_tuple:
        if box != LOCAL_PLATFORM and box not in known_tuple:
            return "toolbox '%s' is not defined => 'toolboxes { }' of " \
                   "'HWUT_ROOT/setup.conf': %s" \
                   % (box, ", ".join(known_tuple) or "none")
    if not asked.toolbox_tuple: return "the host provides no toolbox"
    if os.path.exists(asked.report_path()):
        return "'%s' stands already => another '--reports', or remove it" \
               % asked.report_path().replace(os.sep, "/")
    return None


def head_of(asked, root):
    """
    RETURN: dict, the head line of the report of 'asked': who reports and what
            it was measured on.
    Raises RevisionRefused, where the revision of the tree at 'root' cannot be
    read: nothing is reported of a revision that hwut cannot see.
    """
    from ....auxiliary                 import revision
    from ....engine.platforms.identity import RECORD_FORM, identity
    return dict({"kind":      report.HEAD_KIND,
                 "host":      asked.host,
                 "toolboxes": list(asked.toolbox_tuple),
                 "revision":  revision.obtain(root).name(),
                 "record":    RECORD_FORM}, **identity())


def order_of(asked, root, share):
    """RETURN: dict, the order 'plan.run' that a wire would have brought this
    host: THE PLAN OF ITS SHARE ('share', as 'share_file.read' answers it),
    what governs the run -- its jobs, where the command line states them --,
    and which toolbox is on which host: those it provides on itself, every
    other of the project elsewhere."""
    from ....engine.orchestrator.plan.toolbox import defined_of
    from ....engine.orchestrator.plan.wish    import LOCAL_PLATFORM
    box_tuple = tuple(dict.fromkeys(tuple(name for name, _ in defined_of(root))
                                    + (LOCAL_PLATFORM,)))
    return {"plan": share["plan"],
            "run":  {} if asked.jobs is None else {"jobs": int(asked.jobs)},
            "toolbox_host": {box: asked.host if box in asked.toolbox_tuple
                                  else ELSEWHERE for box in box_tuple},
            "local_absent": []}


def main(argv=None, write=None):
    """
    RETURN: E_ExitCode (E-1): OK where the report of this host is written,
            whatever its cases came to; INCOMPLETE where it is written and a
            tool did not answer; REFUSED where nothing was run -- see EXIT
            STATUS at the head of this file.

    'write' takes one line of text; 'print' where none is given.
    """
    if write is None: write = print
    if argv is None:  argv = sys.argv[1:]
    if "--help" in argv or "-h" in argv:
        from ..._core import man_page
        write(man_page(NAME, HELP, usage=USAGE))
        return E_ExitCode.OK
    asked = asked_of(list(argv))
    if isinstance(asked, str): return _refused(write, asked, usage_f=True)
    from ....auxiliary.revision import RevisionRefused
    from ....engine.orchestrator.exploration.tree_explorer import (
                                        RootConfMissing, root_conf_directory)
    from ..                     import share_file
    try:
        root    = root_conf_directory(".")
        refusal = refusal_of(asked, root)
        share   = None if refusal else share_file.read(asked.plan, asked.host)
        if isinstance(share, str): refusal = share
        head    = None if refusal else head_of(asked, root)
    except (RootConfMissing, RevisionRefused) as error:
        refusal = str(error)
    if refusal: return _refused(write, refusal)
    return _reported(asked, head, order_of(asked, root, share), write)


def _refused(write, text, usage_f=False):
    """RETURN: E_ExitCode.REFUSED, once 'write' was told why, 'text'."""
    write(text if text.startswith("REFUSED") else "REFUSED: %s" % text)
    if usage_f: write(USAGE)
    return E_ExitCode.REFUSED


def _reported(asked, head, order, write):
    """RETURN: E_ExitCode, as 'main': the plan of 'order' was operated as the
    host 'asked', and its report stands under the head line 'head'."""
    from .daemon import plan_run
    os.makedirs(asked.reports, exist_ok=True)
    count_db = {}
    with open(asked.report_path(), "x", encoding="utf-8") as handle:
        def send(message):
            """RETURN: None. One line of the report, whole, on the disk."""
            count_db[message["kind"]] = count_db.get(message["kind"], 0) + 1
            handle.write(json.dumps(message, default=str) + "\n")
            handle.flush()
        send(head)
        code, refused = plan_run(order, asked.host, send)
        send({"kind": report.DONE_KIND, "exit": code})
    path = asked.report_path().replace(os.sep, "/")
    if code in (E_ExitCode.REFUSED, E_ExitCode.EMPTY):
        #  NOTHING WAS RUN: no report is left of it, and why is said.
        os.remove(asked.report_path())
        return _refused(write, "%s => the share of '%s' of this revision; "
                               "no report is left"
                               % (refused if refused is not None else
                                  "the plan of the share '%s' ended with "
                                  "exit %i: it names no case that this "
                                  "tree offers" % (asked.plan, code),
                                  asked.host))
    write("REPORT: host '%s', %i case(s) => %s"
          % (asked.host, count_db.get("platform.record", 0), path))
    if code == E_ExitCode.INCOMPLETE:
        write("NOTE: a tool did not answer: its cases are in the report as "
              "skipped")
        return E_ExitCode.INCOMPLETE
    return E_ExitCode.OK


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded(NAME, main, sys.argv[1:]))
