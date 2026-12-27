"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwut.run.remote_agent' -- a host runs its share of a run and REPORTS;
         it writes no verdict (spec/63 section 15; ruled 2026-12-26: "the
         runners only report, they do not write verdicts").

    hwut.run.remote_agent <host> <toolbox>[,<toolbox>]... --wishlist <file>
                          --reports=<directory> [--jobs=<n>]
                                runs the cases of the wishlist with the tools
                                of the toolboxes named, as the host <host>,
                                and writes '<directory>/<host>.report'
    hwut.run.remote_agent --help
                                this text

FOR A HOST THAT NO WIRE REACHES -- a job of a CI. 'hwut.plan <hosts file>
--shares=<directory>' cut the run and wrote the wishlist of each host; the run
that collects the reports books them, and it alone.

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
A case of the wishlist that is not this host's is not run, and is named in a
NOTE; where none is this host's, nothing is run.
NOTHING IS BOOKED HERE; no 'BOOK/' of this tree is touched.

EXIT STATUS   says whether the report is whole, not what the cases came to:
    0    the report is written -- red cases stand in it
    2    the command line cannot be read; a toolbox that the project does not
         define; a report of this host that stands already; a revision that
         cannot be read; a wishlist that names no case of this tree, or
         none of this host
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
USAGE = ("usage: %s <host> <toolbox>[,<toolbox>]... --wishlist <file> "
         "--reports=<directory> [--jobs=<n>] | --help" % NAME)
HELP  = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip()

#  A TOOLBOX THAT THIS HOST WAS NOT TOLD TO PROVIDE stands on this: no host,
#  and so not this one.
ELSEWHERE = "(another host)"


class CAsked:
    """What the command line asks: 'host', the name this host reports under;
    'toolbox_tuple', what it provides; 'wishlist', its cases; 'reports', the
    directory of its report; 'jobs', the cases at the same time -- None: as
    many as it has cores."""
    def __init__(self, host, toolbox_tuple, wishlist, reports, jobs):
        self.host, self.toolbox_tuple = host, toolbox_tuple
        self.wishlist, self.reports, self.jobs = wishlist, reports, jobs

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
        if name not in ("--wishlist", "--reports", "--jobs"):
            if word.startswith("-"): return "'%s' is no option" % word
            word_list.append(word)
            continue
        if not equal:
            if index == len(argv): return "'%s' stands without a value" % name
            value = argv[index]; index += 1
        option_db[name] = value
    for name in ("--wishlist", "--reports"):
        if not option_db.get(name): return "'%s' is not stated" % name
    if len(word_list) != 2:
        return "a host and its toolboxes are stated, %i word(s) are not" \
               % len(word_list)
    jobs = option_db.get("--jobs")
    if jobs is not None and (not jobs.isdigit() or int(jobs) < 1):
        return "'--jobs' takes a positive integer, not '%s'" % jobs
    return CAsked(word_list[0],
                  tuple(box for box in word_list[1].split(",") if box),
                  option_db["--wishlist"], option_db["--reports"], jobs)


def refusal_of(asked, root):
    """
    RETURN: None, where the host 'asked' may run its share of the project at
            'root'; str, else: why not, with the remedy.
    """
    from ....engine.orchestrator.plan.toolbox import defined_of
    from ....engine.orchestrator.plan.wish    import (LOCAL_PLATFORM,
                                                      WishError,
                                                      wishlist_target_tuple)
    known_tuple = tuple(name for name, _ in defined_of(root))
    for box in asked.toolbox_tuple:
        if box != LOCAL_PLATFORM and box not in known_tuple:
            return "toolbox '%s' is not defined => 'toolboxes { }' of " \
                   "'HWUT_ROOT/setup.conf': %s" \
                   % (box, ", ".join(known_tuple) or "none")
    if not asked.toolbox_tuple: return "the host provides no toolbox"
    try:
        if not wishlist_target_tuple(asked.wishlist):
            return "the wishlist '%s' names no case" % asked.wishlist
    except WishError as error:
        return str(error)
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


def order_of(asked, root):
    """RETURN: dict, the order 'plan.run' that a wire would have brought this
    host: its command line, and which toolbox is on which host -- those it
    provides on itself, every other of the project elsewhere."""
    from ....engine.orchestrator.plan.toolbox import defined_of
    from ....engine.orchestrator.plan.wish    import LOCAL_PLATFORM
    box_tuple = tuple(dict.fromkeys(tuple(name for name, _ in defined_of(root))
                                    + (LOCAL_PLATFORM,)))
    return {"argv": ["--wishlist", asked.wishlist]
                    + ([] if asked.jobs is None else ["--jobs=%s" % asked.jobs]),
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
    try:
        root    = root_conf_directory(".")
        refusal = refusal_of(asked, root)
        head    = None if refusal else head_of(asked, root)
    except (RootConfMissing, RevisionRefused) as error:
        refusal = str(error)
    if refusal: return _refused(write, refusal)
    return _reported(asked, head, order_of(asked, root), write)


def _refused(write, text, usage_f=False):
    """RETURN: E_ExitCode.REFUSED, once 'write' was told why, 'text'."""
    write(text if text.startswith("REFUSED") else "REFUSED: %s" % text)
    if usage_f: write(USAGE)
    return E_ExitCode.REFUSED


def _named(case_set, limit=3):
    """RETURN: str, the cases 'case_set', (test, choice), by name and in
    order, the first 'limit' of them and how many more."""
    name_list = sorted("%s%s" % (test.replace(os.sep, "/"),
                                 "" if choice is None else " %s" % choice)
                       for test, choice in case_set)
    more = len(name_list) - limit
    return ", ".join(name_list[:limit]) + (" (+%i)" % more if more > 0 else "")


def _reported(asked, head, order, write):
    """RETURN: E_ExitCode, as 'main': the part 'order' of the host 'asked' was
    run, and its report stands under the head line 'head'."""
    from .daemon import plan_run
    from ....engine.orchestrator.run import case_place
    os.makedirs(asked.reports, exist_ok=True)
    count_db, not_here_set = {}, set()
    with open(asked.report_path(), "x", encoding="utf-8") as handle:
        def send(message):
            """RETURN: None. One line of the report, whole, on the disk."""
            count_db[message["kind"]] = count_db.get(message["kind"], 0) + 1
            handle.write(json.dumps(message, default=str) + "\n")
            handle.flush()
        send(head)
        case_place.NOT_HERE_SINK = lambda test, choice: \
                                   not_here_set.add((test, choice))
        try:
            code = plan_run(order, asked.host, send)
        finally:
            case_place.NOT_HERE_SINK = None
        send({"kind": report.DONE_KIND, "exit": code})
    path = asked.report_path().replace(os.sep, "/")
    if code in (E_ExitCode.REFUSED, E_ExitCode.EMPTY):
        os.remove(asked.report_path())
        if not_here_set:
            return _refused(write, "no case of the wishlist '%s' is this "
                                   "host's: %s => the share of '%s', or the "
                                   "toolboxes it provides; no report is left"
                                   % (asked.wishlist, _named(not_here_set),
                                      asked.host))
        return _refused(write, "the run of the wishlist '%s' ended with exit "
                               "%i: it names no case of this tree, or what "
                               "the tree does not offer => 'hwut.run "
                               "--wishlist %s' says which; no report is left"
                               % (asked.wishlist, code, asked.wishlist))
    write("REPORT: host '%s', %i case(s) => %s"
          % (asked.host, count_db.get("platform.record", 0), path))
    if not_here_set:
        write("NOTE: %i case(s) of the wishlist are not this host's and "
              "were not run: %s" % (len(not_here_set), _named(not_here_set)))
    if code == E_ExitCode.INCOMPLETE:
        write("NOTE: a tool did not answer: its cases are in the report as "
              "skipped")
        return E_ExitCode.INCOMPLETE
    return E_ExitCode.OK


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded(NAME, main, sys.argv[1:]))
