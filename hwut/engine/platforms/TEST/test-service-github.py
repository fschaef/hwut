#! /usr/bin/env python3
#
# @hwut {
#     title:   "The dialect of GitHub Actions, asked against a service that stands in for it"
#     choices {
#         ref    { requirements: ["engine.platforms.service_github"] }
#         start  { requirements: ["engine.platforms.service_github"] }
#         state  { requirements: ["engine.platforms.service_github"] }
#         cancel { requirements: ["engine.platforms.service_github"] }
#         fetch  { requirements: ["engine.platforms.service_github", "engine.platforms.service_token_kept"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'engine/platforms/service_github.py' (spec/88 section 5). The server is
         'stand_in.py'; it answers as GitHub did when it was measured
         (2026-12-31, 2027-01-01).

CHOICES: ref, start, state, cancel, fetch;

ref     A branch whose head is the commit; a tag, where there is none, also on
        the second page of a hundred; neither; a commit that GitHub does not
        have (422).
start   The number comes with the answer. A workflow that GitHub does not know;
        a field that the file does not have; an answer without a number.
state   Queued, running with one of two hosts done, green, red, cancelled. The
        jobs beside the hosts do not count as hosts; the loop that has not
        begun is no host.
cancel  409 right after the start, then taken; 409 after the end.
fetch   The result is handed out by another machine, WHICH DOES NOT GET THE
        TOKEN. Of two results the newer. None left; one that is too old; an
        archive without the report; what is no archive.
______________________________________________________________________________
"""
import io
import os
import sys
import tempfile
import zipfile

import config                                              # noqa: F401

from hwut.engine.platforms.service        import CServiceRun
from hwut.engine.platforms.service_github import ServiceGithub

from stand_in import StandIn, said

TOKEN  = "ghp_secret"
BASE   = "/repos/me/shop"
COMMIT = "c" * 40
RUN    = CServiceRun(77, "https://github.com/me/shop/actions/runs/77")


def test_ref(service, github):
    """RETURN: None. See the head of this file."""
    where = "%s/commits/%s/branches-where-head" % (BASE, COMMIT)
    tags  = BASE + "/tags?per_page=100&page=%i"
    many  = [{"name": "t%i" % i, "commit": {"sha": "0"}} for i in range(100)]
    service.lay("GET", where, (200, [{"name": "trunk"}, {"name": "other"}]))
    said(service, "a branch", github.ref_of(COMMIT))
    service.lay("GET", where, (200, []))
    service.lay("GET", tags % 1, (200, many))
    service.lay("GET", tags % 2, (200, [{"name": "v1",
                                         "commit": {"sha": COMMIT}}]))
    said(service, "a tag", github.ref_of(COMMIT))
    service.lay("GET", tags % 2, (200, []))
    said(service, "neither", github.ref_of(COMMIT))
    service.lay("GET", where, (422, {"message": "No commit found"}))
    said(service, "not pushed", github.ref_of(COMMIT))


def test_start(service, github):
    """RETURN: None. See the head of this file."""
    path  = BASE + "/actions/workflows/hwut.yml/dispatches"
    field = {"NUMBER_OF_HOSTS": "3", "SELECTION": "a b\n$(rm)\n"}
    service.lay("POST", path, (200, {"workflow_run_id": 77,
                                     "html_url": RUN.address}))
    said(service, "started", github.start("refs/heads/trunk", field))
    for title, answer in (
            ("GitHub does not know the file", (404, {"message": "Not Found"})),
            ("a field it does not have",
             (422, {"message": "Unexpected inputs provided"})),
            ("no number", (204, b""))):
        service.lay("POST", path, answer)
        said(service, title, github.start("refs/heads/trunk", {}))


def test_state(service, github):
    """RETURN: None. See the head of this file."""
    def laid(status, conclusion, *job_tuple):
        """RETURN: None. The run answers so."""
        service.lay("GET", BASE + "/actions/runs/77",
                    (200, {"status": status, "conclusion": conclusion,
                           "head_sha": COMMIT[:7], "html_url": RUN.address}))
        service.lay("GET", BASE + "/actions/runs/77/jobs?per_page=100&page=1",
                    (200, {"jobs": [{"name": name, "status": said_by}
                                    for name, said_by in job_tuple]}))
    host = "JOB_RUN_HOST (github-%i)"
    done = (("JOB_MAKE_PLAN", "completed"), (host % 1, "completed"),
            (host % 2, "completed"), ("JOB_COLLECT_REPORTS", "completed"))
    for title, word_tuple in (
            ("queued", ("queued", None)),
            ("the plan is made", ("in_progress", None,
                                  ("JOB_MAKE_PLAN", "in_progress"),
                                  ("JOB_RUN_HOST", "completed"))),
            ("one of two", ("in_progress", None, done[0], done[1],
                            (host % 2, "in_progress"))),
            ("green",     ("completed", "success", *done)),
            ("red",       ("completed", "failure", *done)),
            ("cancelled", ("completed", "cancelled", *done[:2]))):
        laid(*word_tuple)
        said(service, title, github.state(RUN))
    service.lay("GET", BASE + "/actions/runs/77", (404, {}))
    said(service, "a run that is not there", github.state(RUN))


def test_cancel(service, github):
    """RETURN: None. See the head of this file."""
    early = "Cannot cancel a workflow run that has not been queued yet."
    late  = "Cannot cancel a workflow run that is completed."
    service.lay("POST", BASE + "/actions/runs/77/cancel",
                (409, {"message": early}), (202, {}), (409, {"message": late}))
    for title in ("right after the start", "again", "after the end"):
        said(service, title, github.cancel(RUN))
    print("by hand: %s" % service.masked(github.cancel_line(RUN)))


def test_fetch(service, github):
    """RETURN: None. See the head of this file."""
    def packed(**text_db):
        """RETURN: bytes, an archive of the files 'text_db'."""
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            for name, text in text_db.items():
                archive.writestr(name.replace("_", "."), text)
        return buffer.getvalue()

    def laid(*artifact_tuple):
        """RETURN: None. The run has these artifacts."""
        service.lay("GET",
                    BASE + "/actions/runs/77/artifacts?per_page=100&page=1",
                    (200, {"artifacts": [
                        dict(zip(("id", "name", "expired"), artifact))
                        for artifact in artifact_tuple]}))
    with StandIn(TOKEN) as other, tempfile.TemporaryDirectory() as directory:
        path = os.path.join(directory, "whole.report")

        def asked(title):
            """RETURN: None. The result is fetched, and what came is shown."""
            value, fault = github.fetch(RUN, path)
            said(service, title, (None if value is None else "a file", fault))
            print("    the other machine was asked:")
            other.shown()
            for name in sorted(os.listdir(directory)):
                with open(os.path.join(directory, name)) as handle:
                    print("    %s: %r" % (name, handle.read()))
                os.remove(os.path.join(directory, name))
        for number in (4, 9):
            service.lay("GET", BASE + "/actions/artifacts/%i/zip" % number,
                        (302, b"", {"Location": other.url + "/blob/%i"
                                                % number}))
        laid((4, "RESULT", False), (9, "RESULT", False), (11, "PLAN", False))
        other.lay("GET", "/blob/9", (200, packed(result_report="the lines\n",
                                                 more="x")))
        asked("fetched")
        other.lay("GET", "/blob/9", (200, packed(more="x")))
        asked("no report in it")
        other.lay("GET", "/blob/9", (200, b"no archive"))
        asked("no archive")
        laid((4, "RESULT", True))
        asked("too old")
        laid((11, "PLAN", False))
        asked("none left")


with StandIn(TOKEN) as the_service:
    {"ref": test_ref, "start": test_start, "state": test_state,
     "cancel": test_cancel, "fetch": test_fetch}[sys.argv[1]](
         the_service, ServiceGithub("me/shop", TOKEN, the_service.url))
print("<hwut-end>")
