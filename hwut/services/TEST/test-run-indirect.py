#! /usr/bin/env python3
#
# @hwut {
#     title:   "'hwut.run.indirect', against a service that stands in for GitHub or Jenkins"
#     choices {
#         github    { requirements: ["services.run.indirect"] }
#         jenkins   { requirements: ["services.run.indirect"] }
#         times     { requirements: ["services.run.indirect_durations"] }
#         selection { requirements: ["services.run.indirect_selection"] }
#         words     { requirements: ["services.run.indirect_selection", "services.run.indirect_refused"] }
#         before    { requirements: ["services.run.indirect_refused"] }
#         lost      { requirements: ["services.run.indirect_no_result"] }
#         once      { requirements: ["services.run.indirect_cancel"] }
#         twice     { requirements: ["services.run.indirect_cancel"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'services/lib/run/indirect.py' (spec/88 sections 1, 2, 4).

THE PROJECT   'red_project' of 'spread.py', twice: THERE it ran, 'hwut.run
              --whole-report'; HERE 'hwut.run.indirect' is called. The tools of
              its cases are THERE alone.
THE SERVICE   'engine/platforms/TEST/stand_in.py'; what it was asked is shown.

CHOICES: github, jenkins, times, selection, words, before, lost, once, twice;

github     Started, watched, fetched: what is shown equals what the run there
           showed, but for the times; the book equals the book there; what the
           red cases printed stands in 'OUT/'; the exit is that of the run. What
           is said while it runs goes another way than the result. '--silent'.
jenkins    The same: first in the queue, without a number. No system is handed
           on.
times      HOW LONG THE TESTS TOOK goes along, as the field DURATIONS, where it is
           known here. Nothing is known: no field. What this machine took itself;
           after a run there, what it took there, and this machine's word for the
           others; the newer one of two services; of a directory, its tests
           alone. Too long: a NOTE, and the run begins without.
selection  What a command line hands on: words as typed, one a line; the
           directory in which it is called; the text of wishlists, a line
           './...' said from where the run walks, also of a list outside the
           project.
words      Refused, nothing started: no service, no number, words that no
           machine there can answer, a hosts file, an unknown option, a word of
           two lines, a wishlist without a test.
before     Refused before the start, in this order: no section, no token, files
           that differ, the workflow's file not as it should be (written; the
           next call finds it), somebody's own, a commit that is not pushed, a
           workflow that the service does not know, a selection too long.
lost       Exit 4, nothing booked: no answer to the start; no answer while it
           runs, once for a while, then for good; a run of another commit;
           cancelled there; no result left. The report of a run that lost a
           runner: booked as far as it goes, exit 4.
once       Ctrl-C: cancelled, refused (409), again, until the run has ended;
           exit 130. Before the start has answered: the answer is waited for.
           Before the start: nothing is started.
           In the queue of a Jenkins.
twice      The second Ctrl-C leaves at once; the line that cancels the run is
           said; exit 130.
______________________________________________________________________________
"""
import datetime
import io
import json
import os
import re
import shutil
import signal
import sys
import threading
import types
import zipfile

import config                                                     # noqa F401

sys.path.insert(0, os.path.join(config.HWUT_DIRECTORY, "engine", "platforms",
                                "TEST"))

from hwut.auxiliary                import revision
from hwut.auxiliary.remove_tree    import remove_tree
from hwut.services.lib.face        import FaceError
from hwut.engine.bookkeeper        import roster, traces
from hwut.engine.orchestrator.plan.duration import unpacked
from hwut.services.lib.run         import indirect

from spread   import (book_of, out_shown, red_project, timeless, told,
                      written)
from stand_in import StandIn

SETUP   = "HWUT_ROOT/setup.conf"
COMMIT  = "fixture"
TOKEN   = "ghp_secret"
ENVIRON = {"GH_TOKEN": TOKEN, "JENKINS_TOKEN": "me:" + TOKEN}
REPO    = "/repos/me/shop"
RUN     = REPO + "/actions/runs/77"
START   = REPO + "/actions/workflows/hwut.yml/dispatches"
PAGE    = "https://github.com/me/shop/actions/runs/77"
HOST    = "JOB_RUN_HOST (github-%i)"


def project_here(service, root=None):
    """RETURN: str, the root of a project whose 'setup.conf' names both
    services at the address of 'service', their files written. 'root': it is
    made of that one."""
    root = root or red_project()
    #  THE TOP OF A REPOSITORY: hwut gives a case its temporary directory
    #  inside its own, and its workflow is not to be touched.
    os.makedirs(os.path.join(root, ".git"))
    with open(os.path.join(root, SETUP)) as handle: text = handle.read()
    written(root, SETUP, text.replace(
        "hwut {", 'hwut {\n    service {\n'
                  '        github  { repository: "me/shop", url: "%s" }\n'
                  '        jenkins { url: "%s", job: "shop" }\n    }'
                  % (service.url, service.url), 1))
    for dialect in ("github", "jenkins"): call(root, dialect, quiet_f=True)
    return root


def call(root, line, environ=ENVIRON, quiet_f=False, service=None,
         word_tuple=()):
    """RETURN: (int, list of str), the exit of 'hwut.run.indirect' with the
    words of 'line' and 'word_tuple' in 'root', and what it gave as result.
    That and what it said meanwhile is printed, not where 'quiet_f'."""
    out_list, talk_list = [], []
    before = os.getcwd()
    argv   = line.split() + list(word_tuple)
    if not any(word.startswith("--runners") for word in argv) \
       and argv[:1] in (["github"], ["jenkins"]):
        argv.insert(1, "--runners=2")
    os.chdir(root)
    try:
        code = indirect.main(argv, write=out_list.append,
                             write_error=talk_list.append, environ=environ)
    finally:
        os.chdir(before)
    revision._OBTAINED_DB.clear()
    if quiet_f: return code, out_list
    print("$ hwut.run.indirect %s   [exit %i]" % (line, code))
    for mark, line_list in (("meanwhile", talk_list), ("result", out_list)):
        for text in line_list:
            for part in str(text).splitlines():
                if part.startswith("usage:"): break
                print("    %-9s | %s" % (mark, shown(part, root, service)))
            else: continue
            break
    return code, out_list


def shown(text, root, service=None):
    """RETURN: str, 'text' without what differs from run to run."""
    text = text if service is None else service.masked(text)
    text = re.sub(r": \d+ characters, ", ": <n> characters, ", text)
    return timeless(text.replace(os.path.realpath(root), "<here>")
                        .replace(root, "<here>"))


def packed(path):
    """RETURN: bytes, the archive in which GitHub hands out the file
    'path'."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.write(path, "result.report")
    return buffer.getvalue()


def github_laid(service, *state_tuple, report=None):
    """RETURN: None. GitHub knows the commit and starts run 77, which goes
    through 'state_tuple': (status, conclusion, number of runners done). Its
    result is the file 'report'; None: it left none."""
    service.lay("GET", REPO + "/commits/%s/branches-where-head" % COMMIT,
                (200, [{"name": "trunk"}]))
    service.lay("POST", START, (200, {"workflow_run_id": 77,
                                      "html_url": PAGE}))
    service.lay("GET", RUN, *((200, {"status": status, "html_url": PAGE,
                                     "conclusion": conclusion,
                                     "head_sha": COMMIT})
                              for status, conclusion, _ in state_tuple))
    service.lay("GET", RUN + "/jobs?per_page=100&page=1",
                *((200, {"jobs": [{"name": HOST % (k + 1),
                                   "status": "completed" if k < done_n
                                             else "in_progress"}
                                  for k in range(2)]})
                  for _, _, done_n in state_tuple))
    artifact_list = []
    if report is not None:
        artifact_list = [{"id": 9, "name": "RESULT", "expired": False}]
        service.lay("GET", REPO + "/actions/artifacts/9/zip",
                    (302, b"", {"Location": service.url + "/blob/9"}))
        service.lay("GET", "/blob/9", (200, packed(report)))
    service.lay("GET", RUN + "/artifacts?per_page=100&page=1",
                (200, {"artifacts": artifact_list}))


def ran_there():
    """RETURN: (str, str, list of str), the root in which the project ran, its
    whole report, and what the run said."""
    there     = red_project()
    line_list = [timeless(line) for line
                 in told(there, "--whole-report=whole.report")]
    return there, os.path.join(there, "whole.report"), line_list


def test_github(service):
    """RETURN: None. See the head of this file."""
    there, report, ran = ran_there()
    here = project_here(service)
    github_laid(service, ("queued", None, 0), ("in_progress", None, 0),
                ("in_progress", None, 1), ("in_progress", None, 1),
                ("completed", "failure", 2), report=report)
    _code, out_list = call(here, "github --runners=2 --plain",
                           service=service)
    service.shown()
    came_home(there, here, ran, out_list)
    github_laid(service, ("completed", "failure", 2), report=report)
    call(here, "github --silent", service=service)
    remove_tree(there)
    remove_tree(here)


def came_home(there, here, ran, out_list):
    """RETURN: None. What the run there said, 'ran', is held against what was
    said here; the books; 'OUT/' is printed."""
    print("what is said here is what the run said: %s"
          % ([timeless(line) for line in out_list] == ran))
    print("the book is the book there: %s, %i lines"
          % (book_of(here) == book_of(there), len(book_of(here))))
    print("OUT here:")
    out_shown(here)


def jenkins_laid(service, *build_tuple, report=None):
    """RETURN: None. Jenkins puts a run into its queue, where it waits once,
    then is build 12, which goes through 'build_tuple': (at work, result,
    number of runners done)."""
    service.lay("POST", "/job/shop/buildWithParameters?delay=0sec",
                (201, b"", {"Location": service.url + "/queue/item/5/"}))
    service.lay("GET", "/queue/item/5/api/json", (200, {"why": "waits"}),
                (200, {"executable": {"number": 12}}))
    service.lay("GET", "/job/shop/12/api/json?tree=" + indirect_tree(),
                *((200, {"building": building, "inProgress": building,
                         "result": result,
                         "actions": [{"lastBuiltRevision":
                                      {"SHA1": COMMIT}}]})
                  for building, result, _ in build_tuple))
    service.lay("GET", "/job/shop/12/consoleText",
                *((200, b"".join(b"HWUT HOST DONE: jenkins-%i\n" % (k + 1)
                                 for k in range(done_n)))
                  for _, _, done_n in build_tuple))
    if report is not None:
        with open(report, "rb") as handle:
            service.lay("GET", "/job/shop/12/artifact/result.report",
                        (200, handle.read()))


def indirect_tree():
    """RETURN: str, what of a build Jenkins is asked for."""
    from hwut.engine.platforms.service_jenkins import BUILD_TREE
    return BUILD_TREE


def test_jenkins(service):
    """RETURN: None. See the head of this file."""
    there, report, ran = ran_there()
    here = project_here(service)
    jenkins_laid(service, (True, None, 1), (False, "FAILURE", 2),
                 report=report)
    _code, out_list = call(here, "jenkins --runners=2 --plain",
                           service=service)
    service.shown()
    came_home(there, here, ran, out_list)
    remove_tree(there)
    remove_tree(here)


def test_times(service):
    """RETURN: None. See the head of this file."""
    there, report, _ran = ran_there()
    here = project_here(service)
    done = ("completed", "failure", 2)

    def sent(title, line="github", **key_db):
        """RETURN: None. 'line' is called for; the times that went along are
        printed: the seconds where they were laid down here, of a case that
        ran only that it is known."""
        print("== %s" % title)
        github_laid(service, done, **key_db)
        _code, _out = call(here, line, quiet_f=True)
        for asked in service.taken():
            if "/dispatches" not in asked: continue
            field_db = json.loads(asked.split("\n", 1)[1])["inputs"]
            text     = field_db.get("DURATIONS")
            if text is None:
                print("    no field")
                continue
            for (test, choice), took in sorted(
                    unpacked(text).case_db.items(), key=str):
                print("    %-20s %-5s %s" % (test, choice, "%i s" % (took // 1000)
                                             if took in range(5000, 10000, 1000)
                                             else "known"))

    def noted(system, day, name, choice, took):
        """RETURN: None. In 'one' it is noted that 'name' 'choice' took 'took'
        milliseconds on 'system', on 'day'."""
        before, traces.date = traces.date, types.SimpleNamespace(
            today=lambda: datetime.date.fromisoformat(day))
        traces.TraceDb(os.path.join(here, "one", "TEST")).note_all(
            system, {(name, choice, "Run"): took})
        traces.date = before
    sent("nothing is known")
    #  A tree in which something ran has its directories in the roster.
    for place in ("one", "two"):
        roster.registered(os.path.join(here, place, "TEST"), True)
    mine = traces.system_key()
    noted(mine, "2027-01-01", "test-a.sh", "x", 5000)
    noted(mine, "2027-01-01", "test-only-here.sh", "", 6000)
    noted("another-machine", "2027-01-01", "test-a.sh", "y", 7000)
    sent("this machine has run two of them; another machine does not count",
         report=report)
    sent("after that run: what it took there, and here the one that did not run "
         "there")
    noted("service-jenkins-linux", "2099-01-01", "test-a.sh", "x", 8000)
    noted("service-github-windows", "2020-01-01", "test-a.sh", "x", 9000)
    sent("of several services the last day")
    sent("a directory alone", "github --directory=one")
    print("== no room")
    indirect.DURATIONS_MAX_DB = {"windows": 40}
    github_laid(service, done)
    call(here, "github --system=windows", service=service)
    print("    a field: %s" % any("DURATIONS" in asked
                                  for asked in service.taken()))
    remove_tree(there)
    remove_tree(here)


def test_selection(service):
    """RETURN: None. See the head of this file."""
    here = project_here(service)
    near = os.path.join(here, "two", "near.wish")
    far  = os.path.realpath(here) + "_far.wish"
    text = "# of today\n./TEST/test-c.sh p\n!./TEST/test-d.sh\n" \
           "one/TEST/test-a.sh\n:/test-b.sh\n./TEST/\n"
    written(here, "two/near.wish", text)
    written(here, far, "./two/TEST/test-c.sh p\n")
    written(here, "two/TEST/it is", "")

    def handed(place, *word_tuple):
        """RETURN: None. What 'word_tuple', called in 'place', hands on is
        printed."""
        before = os.getcwd()
        os.chdir(os.path.join(here, place))
        try:
            asked = indirect.asked_of(["github", "--runners=2", *word_tuple],
                                      print)
        finally:
            os.chdir(before)
        print("in '%s': %s" % (place, " ".join(word_tuple)
                                         .replace(far, "<outside>")
                                         .replace(near, "near.wish")))
        print("    run in    %s" % os.path.relpath(
                  asked.directory, here).replace(os.sep, "/"))
        for name, value in sorted(asked.field_db().items()):
            print("    %-15s %s" % (name, json.dumps(value)))
    handed(".")
    handed(".", "test-a.sh", "x")
    handed(".", "--glob", "github", "--system=macos", "--plain", "github")
    handed(".", "--dir=two/**", "$(rm it)")
    handed(".", "--label", "a AND b")
    handed(".", "two/TEST/test-c.sh", "p")
    handed("two", "test-c.sh")
    handed("two", "TEST/test-c.sh")
    handed(".", "--directory=two", "TEST/test-c.sh")
    handed(".", "--directory", "two", "--directory", "one")
    handed(".", "--wishlist", near)
    handed("two", "--wishlist=" + near, "--exclude", "test-d.sh")
    handed(".", "--wishlist", near, "--wishlist", far)
    handed("one", "--wishlist", near)
    os.remove(far)
    remove_tree(here)


def test_words(service):
    """RETURN: None. See the head of this file."""
    here = project_here(service)
    written(here, "ci.conf", 'hosts { box { ssh: "box" } }\n')
    written(here, "none.wish", "# nothing is red\n\n")
    for line in ("", "--plain", "gitlab --runners=2", "test-a.sh --runners=2",
                 "github --runners=0", "github --runners=257",
                 "github --runners=two", "github --fail", "github --pass",
                 "github --untested", "github --since=2h", "github --until=2h",
                 "github --faster-than=2", "github --host box",
                 "github --exclude-host box", "github ci.conf",
                 "github --jobs=3", "github --variant=x",
                 "github --system=beos", "jenkins --system=windows",
                 "github --plain --silent", "github --glob",
                 "github nosuch/test-a.sh", "github --directory=nosuch",
                 "github one/TEST/test-a.sh two/TEST/test-c.sh",
                 "github --wishlist nosuch", "github --wishlist none.wish"):
        call(here, line, service=service)
    print("no number:")
    print("    [exit %i]" % indirect.main(["github"], write=lambda line:
          line.startswith("REFUSED") and print("    " + line)))
    call(here, "github", word_tuple=("two\nlines",), service=service)
    print("the service was asked:")
    service.shown()
    remove_tree(here)


def test_before(service):
    """RETURN: None. See the head of this file."""
    here = red_project()
    call(here, "github", service=service)
    os.makedirs(os.path.join(here, "other"))
    remove_tree(here)
    here = project_here(service)
    flow = os.path.join(here, ".github", "workflows", "hwut.yml")
    with open(os.path.join(here, SETUP)) as handle: setup = handle.read()

    def changed(old, new):
        """RETURN: None. 'setup.conf' says 'new' where it said 'old'."""
        if old not in setup: raise AssertionError(old)
        written(here, SETUP, setup.replace(old, new))
    print("the token:")
    for environ in ({}, {"GH_TOKEN": "two words"}):
        call(here, "github", environ, service=service)
    call(here, "jenkins", {"JENKINS_TOKEN": "alone"}, service=service)
    print("files that differ:")
    changed('local_changes_detect: ""',
            'local_changes_detect: "M a.py\\nM b.py\\nM c.py\\nM d.py\\nM e.py"')
    call(here, "github", service=service)
    print("the file of the workflow:")
    changed("url: \"%s\" }" % service.url,
            "url: \"%s\", start { push: [\"main\"], runners: 3 } }"
            % service.url)
    call(here, "github", service=service)
    with open(flow) as handle:
        print("    it starts at a push: %s" % ('["main"]' in handle.read()))
    service.lay("GET", REPO + "/commits/%s/branches-where-head" % COMMIT,
                (422, {"message": "No commit found"}))
    print("again, and the commit is not pushed:")
    service.shown()
    call(here, "github", service=service)
    written(here, flow, "on: push\n")
    print("somebody's own:")
    call(here, "github", service=service)
    os.remove(flow)
    call(here, "github", quiet_f=True)
    print("a workflow that is not known:")
    github_laid(service)
    service.lay("POST", START, (404, {"message": "Not Found"}))
    call(here, "github", service=service)
    service.lay("POST", "/job/shop/buildWithParameters?delay=0sec",
                (404, b""))
    call(here, "jenkins", service=service)
    print("a selection too long:")
    written(here, "two.wish", "test-a.sh\n" * 7000)
    call(here, "github --wishlist two.wish", service=service)
    print("no run was watched:")
    service.shown()
    remove_tree(here)


def test_lost(service):
    """RETURN: None. See the head of this file."""
    there, report, _ran = ran_there()
    here  = project_here(service)
    done  = ("completed", "failure", 2)
    quiet = (503, b"")

    def watched(title):
        """RETURN: None. The run is called for; the book is printed."""
        print("== %s" % title)
        call(here, "github --plain", service=service)
        print("    booked: %i line(s)" % len(book_of(here)))
    github_laid(service, done, report=report)
    service.lay("POST", START, quiet)
    watched("no answer to the start")
    service.shown()
    github_laid(service, done, report=report)
    service.lay("GET", RUN, quiet)
    indirect.SILENCE_SEC = 0.2
    watched("no answer")
    indirect.SILENCE_SEC = 300
    github_laid(service, done, report=report)
    service.lay("GET", RUN, (401, {"message": "Bad credentials"}))
    watched("the token is taken no longer")
    github_laid(service, done)
    service.lay("GET", RUN,
                (200, {"status": "in_progress", "head_sha": "another"}),
                (200, {"status": "completed", "conclusion": "cancelled",
                       "head_sha": "another"}))
    service.lay("POST", RUN + "/cancel", (202, {}))
    watched("the branch has moved")
    github_laid(service, ("in_progress", None, 1),
                ("completed", "cancelled", 1), report=report)
    watched("cancelled there")
    github_laid(service, done)
    watched("no result")
    with open(report) as handle: line_list = handle.readlines()
    written(there, "cut.report", "".join(line_list[:-1]))
    github_laid(service, done, report=os.path.join(there, "cut.report"))
    watched("the report ends early")
    remove_tree(here)
    here = project_here(service)
    github_laid(service, done, report=report)
    service.lay("GET", RUN, quiet, quiet,
                (200, {"status": "completed", "conclusion": "failure",
                       "head_sha": COMMIT}))
    watched("no answer for a while")
    remove_tree(there)
    remove_tree(here)


def strike_at(service, *path_tuple):
    """RETURN: None. Ctrl-C is pressed each time the next path of 'path_tuple'
    is asked for, before the answer."""
    path_list, answer = list(path_tuple), service.answer

    def struck(method, path, header_db, body):
        """RETURN: as 'StandIn.answer'."""
        found = answer(method, path, header_db, body)
        if path_list and path == path_list[0]:
            path_list.pop(0)
            service._asked_list.append("Ctrl-C")
            signal.pthread_kill(threading.main_thread().ident, signal.SIGINT)
        return found
    service.answer = struck


def test_once(service):
    """RETURN: None. See the head of this file."""
    here  = project_here(service)
    jobs  = RUN + "/jobs?per_page=100&page=1"
    for title, path in (
            ("while it runs", jobs), ("before the answer", START),
            ("before the start",
             REPO + "/commits/%s/branches-where-head" % COMMIT)):
        print("== %s" % title)
        github_laid(service, ("in_progress", None, 1),
                    ("in_progress", None, 1), ("completed", "cancelled", 1))
        service.lay("POST", RUN + "/cancel", (409, {"message": "not yet"}),
                    (202, {}))
        strike_at(service, path)
        call(here, "github", service=service)
        service.shown()
    print("== in the queue")
    jenkins_laid(service, (False, "ABORTED", 0))
    service.lay("GET", "/queue/item/5/api/json", (200, {"why": "waits"}),
                (200, {"cancelled": True}))
    service.lay("POST", "/queue/cancelItem?id=5", (204, b""))
    strike_at(service, "/queue/item/5/api/json")
    call(here, "jenkins", service=service)
    service.shown()
    print("Ctrl-C is Python's again: %s"
          % (signal.getsignal(signal.SIGINT) is signal.default_int_handler))
    remove_tree(here)


def test_twice(service):
    """RETURN: None. See the head of this file."""
    here = project_here(service)
    jobs = RUN + "/jobs?per_page=100&page=1"
    for title, path_tuple, answer in (
            ("while it is cancelled", (jobs, RUN + "/cancel"), 409),
            ("no place to cancel yet", (jobs, jobs), 409),
            ("it ends, and takes its time", (jobs, jobs), 202)):
        print("== %s" % title)
        github_laid(service, ("in_progress", None, 1))
        service.lay("POST", RUN + "/cancel", (answer, {"message": "said"}))
        strike_at(service, *path_tuple)
        call(here, "github", service=service)
        service.shown()
    remove_tree(here)


#  NO PAGE WAITS FOR A SERVICE THAT ANSWERS AT ONCE.
import dataclasses
indirect.CANCEL_SEC = 0.01
indirect.DIALECT_DB = {name: dataclasses.replace(dialect, pause_sec=0.01)
                       for name, dialect in indirect.DIALECT_DB.items()}
signal.signal(signal.SIGINT, signal.default_int_handler)
import base64
with StandIn(TOKEN, base64.b64encode(("me:" + TOKEN).encode()).decode()) \
     as the_service:
    {"github": test_github, "jenkins": test_jenkins,
     "times": test_times,
     "selection": test_selection, "words": test_words, "before": test_before,
     "lost": test_lost, "once": test_once,
     "twice": test_twice}[sys.argv[1]](the_service)
print("<hwut-end>")
