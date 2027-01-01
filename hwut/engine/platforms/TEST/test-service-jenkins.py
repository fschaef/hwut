#! /usr/bin/env python3
#
# @hwut {
#     title:   "The dialect of Jenkins, asked against a service that stands in for it"
#     choices {
#         start  { requirements: ["engine.platforms.service_jenkins"] }
#         state  { requirements: ["engine.platforms.service_jenkins"] }
#         cancel { requirements: ["engine.platforms.service_jenkins"] }
#         fetch  { requirements: ["engine.platforms.service_jenkins"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'engine/platforms/service_jenkins.py' (spec/88 section 5). The server
         is 'stand_in.py'; it answers as a Jenkins did when it was measured
         (2026-12-31, step S-7).

CHOICES: start, state, cancel, fetch;

start   A commit needs no branch. The run begins as a place in the queue. Two
        equal starts carry two words. A place that stands at another address
        is asked at this one: the token goes along. A job in a folder; a job
        that is not there; a user who may not.
state   In the queue, out of it, running with one of two hosts done, stopped
        but still in progress, green, red, aborted; cancelled in the queue.
cancel  In the queue (204). Just out of it: 500, and the build is stopped. Out
        of it and not yet a build: again. A build.
fetch   The archived file; none.
______________________________________________________________________________
"""
import os
import sys
import tempfile

import config                                              # noqa: F401

from hwut.engine.platforms.service         import CServiceRun
from hwut.engine.platforms.service_jenkins import ServiceJenkins

from stand_in import StandIn, said

TOKEN  = "desk:11secret"
PACKED = "ZGVzazoxMXNlY3JldA=="
COMMIT = "c" * 40
PLACE  = "/queue/item/5/api/json"
BUILD  = "/job/shop/12/api/json?tree=number,url,building,inProgress,result," \
         "actions[lastBuiltRevision[SHA1]]"
WAITS  = {"why": "In the quiet period", "cancelled": False}
GONE   = {"executable": {"number": 12}}


def queued(service):
    """RETURN: CServiceRun, a run in the queue."""
    return CServiceRun(None, service.url + "/job/shop/", 5)


def built(service):
    """RETURN: CServiceRun, a run that is a build."""
    return CServiceRun(12, service.url + "/job/shop/12/", 5)


def test_start(service, jenkins):
    """RETURN: None. See the head of this file."""
    path = "/job/shop/buildWithParameters?delay=0sec"
    said(service, "the commit itself", jenkins.ref_of(COMMIT))
    service.lay("POST", path,
                (201, b"", {"Location": service.url + "/queue/item/5/"}))
    body_list = []
    for _ in range(2):
        jenkins.start(COMMIT, {})
        body_list.append(service._asked_list.pop())
    print("two equal starts differ: %s" % (body_list[0] != body_list[1]))
    said(service, "started",
         jenkins.start(COMMIT, {"NUMBER_OF_HOSTS": "2",
                                "SELECTION": "a b\n$(rm)\n"}))
    service.lay("POST", path, (201, b"", {"Location":
                               "http://elsewhere.example.org/queue/item/5/"}))
    service.lay("GET", PLACE, (200, WAITS))
    run = said(service, "a place at another address",
               jenkins.start(COMMIT, {}))
    said(service, "it is asked here", jenkins.state(run))
    service.lay("POST", path, (201, b"", {"Location": service.url + "/"}))
    said(service, "no place", jenkins.start(COMMIT, {}))
    for status in (401, 403, 404):
        service.lay("POST", path, (status, b"<html>"))
        said(service, "answers %i" % status, jenkins.start(COMMIT, {}))
    said(service, "a job in a folder",
         ServiceJenkins(service.url + "/", "team a/shop", TOKEN)
         .start(COMMIT, {}))


def test_state(service, jenkins):
    """RETURN: None. See the head of this file."""
    service.lay("GET", PLACE, (200, WAITS), (200, GONE))
    service.lay("GET", "/job/shop/12/consoleText",
                (200, b"HWUT HOST DONE: jenkins-1\n"
                      b"12:00:00 [jenkins-1] HWUT HOST DONE: jenkins-1\n"))

    def laid(building, progress, result, *action_tuple):
        """RETURN: None. The build answers so."""
        service.lay("GET", BUILD,
                    (200, {"building": building, "inProgress": progress,
                           "result": result, "actions": list(action_tuple)}))
    said(service, "in the queue", jenkins.state(queued(service)))
    laid(True, True, None, {}, {"_class": "x"})
    said(service, "out of it", jenkins.state(queued(service)))
    revision = {"lastBuiltRevision": {"SHA1": COMMIT[:7]}}
    for title, word_tuple in (
            ("one of two",              (True,  True,  None)),
            ("stopped, still at work",  (False, True,  "ABORTED")),
            ("green",                   (False, False, "SUCCESS")),
            ("red",                     (False, False, "FAILURE")),
            ("aborted",                 (False, False, "ABORTED"))):
        laid(*word_tuple, {}, revision)
        said(service, title, jenkins.state(built(service)))
    service.lay("GET", PLACE, (200, {"cancelled": True}))
    said(service, "cancelled in the queue", jenkins.state(queued(service)))


def test_cancel(service, jenkins):
    """RETURN: None. See the head of this file."""
    ask, stop = "/queue/cancelItem?id=5", "/job/shop/12/stop"
    service.lay("POST", ask, (204, b""))
    service.lay("GET", PLACE, (200, {"cancelled": True}))
    said(service, "in the queue", jenkins.cancel(queued(service)))
    service.lay("POST", ask, (500, b"<html>"))
    service.lay("GET", PLACE, (200, GONE))
    service.lay("POST", stop, (302, b"", {"Location": service.url}))
    said(service, "just out of it", jenkins.cancel(queued(service)))
    service.lay("GET", PLACE, (200, WAITS))
    said(service, "neither", jenkins.cancel(queued(service)))
    said(service, "a build", jenkins.cancel(built(service)))
    service.lay("POST", stop, (403, b""))
    said(service, "a build of somebody else", jenkins.cancel(built(service)))
    for run in (queued(service), built(service)):
        print("by hand: %s" % service.masked(jenkins.cancel_line(run)))


def test_fetch(service, jenkins):
    """RETURN: None. See the head of this file."""
    path = "/job/shop/12/artifact/result.report"
    with tempfile.TemporaryDirectory() as directory:
        target = os.path.join(directory, "whole.report")
        for title, answer in (("fetched", (200, b"the lines\n")),
                              ("none",    (404, b"<html>"))):
            service.lay("GET", path, answer)
            value, fault = jenkins.fetch(built(service), target)
            said(service, title, (None if value is None else "a file", fault))
            for name in sorted(os.listdir(directory)):
                with open(os.path.join(directory, name)) as handle:
                    print("    %s: %r" % (name, handle.read()))
                os.remove(os.path.join(directory, name))


with StandIn(PACKED) as the_service:
    {"start": test_start, "state": test_state, "cancel": test_cancel,
     "fetch": test_fetch}[sys.argv[1]](
         the_service, ServiceJenkins(the_service.url, "shop", TOKEN))
print("<hwut-end>")
