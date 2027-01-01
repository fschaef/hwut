#! /usr/bin/env python3
#
# @hwut {
#     title:   "What every service has in common: the token, and a service that does not answer"
#     choices {
#         token  { requirements: ["engine.platforms.service_token_kept"] }
#         silent { requirements: ["engine.platforms.service_fault_is_a_value"] }
#         kept   { requirements: ["engine.platforms.service_token_kept"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'engine/platforms/service.py' (spec/88 section 5, L-13), through its two
         dialects.

CHOICES: token, silent, kept;

token   THE VARIABLE OF THE DIALECT: set; not set; empty; with a line break in
        it; for Jenkins without the user's name.
silent  NOBODY LISTENS; a service that breaks off; 'not now' in the forms that
        each has (502, 503, GitHub's 403 to one who asked too often); an answer
        that is no JSON. Every question answers a fault; none raises.
kept    A SERVICE THAT SAYS THE TOKEN BACK, as it was set and as it travels: it
        stands in no fault, and in no line for a person.
______________________________________________________________________________
"""
import sys

import config                                              # noqa: F401

from hwut.engine.platforms.service         import CServiceRun
from hwut.engine.platforms.service_github  import ServiceGithub
from hwut.engine.platforms.service_jenkins import ServiceJenkins

from stand_in import StandIn, said

GITHUB, JENKINS = "ghp_secret", "desk:11secret"
PACKED          = "ZGVzazoxMXNlY3JldA=="
RUN             = CServiceRun(7, "", 5)


def dialects(url):
    """RETURN: tuple of Service, one of each dialect, at 'url'."""
    return (ServiceGithub("me/shop", GITHUB, url),
            ServiceJenkins(url, "shop", JENKINS))


def question_db(service):
    """RETURN: dict, name -> callable, every question of 'service'."""
    return {"ref_of": lambda: service.ref_of("c" * 40),
            "start":  lambda: service.start("main", {}),
            "state":  lambda: service.state(RUN),
            "cancel": lambda: service.cancel(RUN),
            "fetch":  lambda: service.fetch(RUN, "/nowhere/whole.report")}


def test_token():
    """RETURN: None. See the head of this file."""
    for dialect in (ServiceGithub, ServiceJenkins):
        name = dialect.TOKEN_VARIABLE
        for value in (None, "", "abc", "desk:abc", "desk:", "ab\ncd"):
            token, fault = dialect.token_of({} if value is None
                                            else {name: value})
            print("%s = %-10r %s" % (name, value, token if fault is None
                                     else "%s: %s" % (fault.kind.name,
                                                      fault.text)))


def test_silent():
    """RETURN: None. See the head of this file."""
    with StandIn() as service: url = service.url    # closed: nobody listens
    for dialect in dialects(url):
        for name, question in question_db(dialect).items():
            _, fault = question()
            print("nobody listens: %s.%s: %s"
                  % (dialect.KIND, name,
                     None if fault is None else
                     "%s: %s" % (fault.kind.name,
                                 service.masked(fault.text)
                                        .partition(" answer: ")[0])))
    with StandIn(GITHUB, PACKED) as service:
        github, jenkins = dialects(service.url)
        path = "/repos/me/shop/actions/runs/7"
        for title, answer in (
                ("502", (502, b"<html>")), ("503", (503, b"")),
                ("asked too often",
                 (403, {"message": "rate limit"},
                  {"X-RateLimit-Remaining": "0"})),
                ("may not", (403, {"message": "no right"})),
                ("no JSON", (200, b"<html>")),
                ("no object", (200, [1]))):
            service.lay("GET", path, answer)
            said(service, title, github.state(RUN))
        for title, answer in (("no JSON", (200, b"<html>")),
                              ("breaks off",
                               (200, b"{", {"Content-Length": "9"}))):
            service.lay("GET", "/job/shop/7/api/json?tree=number,url,"
                        "building,inProgress,result,"
                        "actions[lastBuiltRevision[SHA1]]", answer)
            said(service, title, jenkins.state(RUN))


def test_kept():
    """RETURN: None. See the head of this file."""
    with StandIn(GITHUB, PACKED) as service:
        for dialect, secret_tuple in zip(dialects(service.url), (
                (GITHUB,), (JENKINS, PACKED, "11secret"))):
            base = "/repos/me/shop/actions/workflows/hwut.yml/dispatches" \
                   if dialect.KIND == "github" \
                   else "/job/shop/buildWithParameters?delay=0sec"
            for secret in secret_tuple:
                service.lay("POST", base,
                            (400, {"message": "bad '%s'" % secret}))
                said(service, "%s, said back" % dialect.KIND,
                     dialect.start("main", {}))
            print("by hand: %s" % service.masked(dialect.cancel_line(RUN)))


{"token": test_token, "silent": test_silent, "kept": test_kept}[sys.argv[1]]()
print("<hwut-end>")
