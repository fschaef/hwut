#! /usr/bin/env python3
#
# @hwut {
#     title:   "The file by which a service runs hwut: made of a template and the configuration, and brought to its place"
#     choices {
#         github  { requirements: ["engine.platforms.service_file", "engine.platforms.service_file_github"] }
#         jenkins { requirements: ["engine.platforms.service_file", "engine.platforms.service_file_jenkins"] }
#         least   { requirements: ["engine.platforms.service_file"] }
#         hostile { requirements: ["engine.platforms.service_file"] }
#         brought { requirements: ["engine.platforms.service_file_not_ours"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'engine/platforms/service_file.py' and 'template/' (spec/88 section 6).
         That GitHub and a Jenkins run what is made here was measured once on
         both (2027-01-01); here stands what is made.

CHOICES: github, jenkins, least, hostile, brought;

github, jenkins
        The whole file for a configuration that states every key.
least   What the gaps hold where the configuration states as little as it can:
        the lines in which the file differs from its template.
hostile A command with quotes and a backslash, a branch and a directory with
        odd letters: each stands in the file as text of its language, and does
        not end the string that it stands in.
brought THE PLACE, in a repository whose top is above the project, and without
        a repository. Written; standing already, also with the line ends of
        Windows; another one of hwut's, written over; SOMEBODY'S OWN, left as
        it is, also where it is no text.
______________________________________________________________________________
"""
import difflib
import os
import sys
import tempfile

import config                                              # noqa: F401

from hwut.auxiliary.remove_tree                        import remove_tree
from hwut.engine.orchestrator.exploration.service_conf import (CGithubConf,
                                                               CJenkinsConf,
                                                               CServiceConf,
                                                               CServiceStart)
from hwut.engine.platforms                             import service_file
from hwut.engine.platforms.identity                    import identity
from hwut.services.lib                                 import requirements

FULL = CServiceConf(
    install_tuple = ("python3 -m pip install -r hwut/adm/requirements.lock",),
    faces         = "hwut/bin",
    prepare_db    = {"linux": ("sudo apt-get update",
                               "sudo apt-get install -y zsh"),
                     "macos": ("brew install zsh",)},
    github        = CGithubConf("me/shop", start=CServiceStart(
                        8, ("main", "rel/*"), "0 3 * * *")),
    jenkins       = CJenkinsConf("https://ci.example.org", "shop",
                                 "linux && big", "trunk",
                                 CServiceStart(4, (), "H 3 * * 1-5")))


def differing(dialect, service, directory):
    """RETURN: None. The lines are printed in which the file differs from its
    template."""
    with open(os.path.join(os.path.dirname(service_file.__file__), "template",
                           service_file.TEMPLATE_DB[dialect])) as handle:
        template = handle.read()
    print("--- %s" % dialect)
    for line in difflib.unified_diff(
                    template.splitlines(),
                    service_file.text_of(dialect, service,
                                         directory).splitlines(),
                    lineterm="", n=0):
        if line[:3] in ("---", "+++"): continue
        print("    %s" % ("" if line.startswith("@@") else line).replace(
                             "hwut==" + identity()["version"],
                             "hwut==<version>"))


def test_whole(dialect):
    """RETURN: None. See the head of this file."""
    print(service_file.text_of(dialect, FULL, "hwut"), end="")


def test_least():
    """RETURN: None. See the head of this file."""
    differing("github", CServiceConf(github=CGithubConf("me/shop")), ".")
    differing("jenkins", CServiceConf(jenkins=CJenkinsConf(
                             "https://ci.example.org", "shop")), ".")
    print("the Python that it names is hwut's oldest: %s"
          % (requirements.python_least() == service_file.PYTHON_LEAST))


def test_hostile():
    """RETURN: None. See the head of this file."""
    service = CServiceConf(
        install_tuple = ("get 'a b' \"c\" \\d ''' $E",),
        github  = CGithubConf("me/shop", start=CServiceStart(
                      1, ("it's", 'a"b', "x]"))),
        jenkins = CJenkinsConf("https://ci.example.org", "shop", "it's",
                               "b'r\\"))
    for dialect in ("github", "jenkins"):
        differing(dialect, service, "a \"b\" $c 'd'")


def test_brought():
    """RETURN: None. See the head of this file."""
    top = os.path.realpath(tempfile.mkdtemp(prefix="hwut_service_file_"))
    try:
        project = os.path.join(top, "code", "shop")
        os.makedirs(project)
        #  hwut gives a case its temporary directory INSIDE its own repository:
        #  for a place without one, no mark of a repository is known.
        mark_tuple = service_file.REPOSITORY_MARK_TUPLE
        service_file.REPOSITORY_MARK_TUPLE = (".no-repository",)
        for title in ("without a repository", "in a repository"):
            for dialect in ("github", "jenkins"):
                place = service_file.place_of(dialect, project)
                print("%s: %s, '%s', the project in '%s'"
                      % (title, place.path.replace(top, "<top>")
                                          .replace(os.sep, "/"),
                         place.shown, place.directory))
            os.makedirs(os.path.join(top, ".git"), exist_ok=True)
            service_file.REPOSITORY_MARK_TUPLE = mark_tuple
        mark = "# %s\n" % service_file.MARK
        for title, stands in (
                ("nothing", None),
                ("the same", (mark + "new\n").encode()),
                ("the same, from Windows",
                 (mark + "new\n").replace("\n", "\r\n").encode()),
                ("an older one of hwut's", (mark + "old\n").encode()),
                ("somebody's own", b"on: push\n"),
                ("the mark far below", b"\n" * 9 + mark.encode()),
                ("no text", b"\xff\xfe\x00")):
            if os.path.exists(place.path): os.remove(place.path)
            if stands is not None:
                with open(place.path, "wb") as handle: handle.write(stands)
            state = service_file.brought(place.path, mark + "new\n")
            with open(place.path, "rb") as handle: found = handle.read()
            print("%-24s %-8s holds what was made: %-5s as it was: %s"
                  % (title, state.name, found == (mark + "new\n").encode(),
                     found == stands))
    finally:
        remove_tree(top)


{"github":  lambda: test_whole("github"),
 "jenkins": lambda: test_whole("jenkins"),
 "least": test_least, "hostile": test_hostile,
 "brought": test_brought}[sys.argv[1]]()
print("<hwut-end>")
