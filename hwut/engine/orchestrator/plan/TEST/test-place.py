#! /usr/bin/env python3
#
# @hwut {
#     title:    "Where a case runs, or why nowhere"
#     choices {
#         before { requirements: ["engine.orchestrator.plan.place_of_a_case"] }
#         after  { requirements: ["engine.orchestrator.plan.place_of_a_case"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'plan/place.py' (spec/63 section 3, S-0b; intend/63 H-29, H-37).

CHOICES:

before     'place_of', nothing started: no root; nothing required; what the
           directory requires; what the header adds, on the directory's
           platform, on another one, on none; a platform excluded by the
           wish; a tool 'local' announces and does not have.
after      'place_after': the platform stands and holds all; a tool is
           missing inside, one the case requires, one it does not; the
           platform did not start.

Each place is printed with its tools, one by one, and who serves it.
______________________________________________________________________________
"""
import sys
from types import SimpleNamespace

import config                                                    # noqa: F401

from hwut.engine.orchestrator.plan      import bubble
from hwut.engine.orchestrator.plan.place import place_after, place_of
from hwut.engine.platforms.platform     import CStepResult, E_PlatformFailure

_DEFINED = (("local", {"tools": ["gcc", "vvp"]}),
            ("linux", {"tools": ["gcc", "ghdl"]}),
            ("lab",   {"tools": ["gcc", "de10"]}))


def _decision(required, specified, absent=()):
    """RETURN: CBubbleDecision of a directory requiring 'required', as the
    walk decides it, the platforms 'specified' taken."""
    return bubble._decided("/p/d", "d", tuple(required), _DEFINED,
                           set(specified), ", ".join(specified), "/p",
                           tuple(absent))


def _app_set(own):
    """RETURN: an app set of the one application 'test-a.c', its header
    requiring 'own'."""
    root = SimpleNamespace(requires=tuple(own) or None)
    return SimpleNamespace(app_db={"test-a.c": SimpleNamespace(root=root)})


def _print(title, place):
    """RETURN: None. 'place' printed below 'title'."""
    print("## %s" % title)
    print("    runs on: %s" % (place.name if place.reason is None
                               else "nowhere (bound to %s)" % place.name))
    print("    tools:   %s"
          % (", ".join("%s from %s" % (tool, source or "nobody")
                       for tool, source in place.source_tuple) or "none"))
    if place.reason is None: return
    print("    reason:  %s" % place.reason.name)
    print("    %s" % place.text.replace("\n", "\n    "))


def before():
    all_tuple = ("local", "linux", "lab")
    for title, decision, own in (
        ("no root",                       None,                       ()),
        ("nothing required",              _decision((), all_tuple),   ()),
        ("the directory: gcc",            _decision(["gcc"], all_tuple), ()),
        ("the directory: ghdl",           _decision(["ghdl"], all_tuple), ()),
        ("the directory: gcc; the header: gcc, vvp",
         _decision(["gcc"], all_tuple), ("gcc", "vvp")),
        ("the directory: gcc; the header: ghdl",
         _decision(["gcc"], all_tuple), ("ghdl",)),
        ("the same, linux excluded",
         _decision(["gcc"], ("local", "lab")), ("ghdl",)),
        ("the header: ghdl, de10 -- no platform has both",
         _decision((), all_tuple), ("ghdl", "de10")),
        ("the directory: vvp, announced by local and not on PATH",
         _decision(["vvp"], all_tuple, [("vvp", ("vvp",))]), ()),
        ("the directory: gcc -- vvp's absence is not its affair",
         _decision(["gcc"], all_tuple, [("vvp", ("vvp",))]), ())):
        _print(title, place_of(decision, _app_set(own), "test-a.c"))


def after():
    place = place_of(_decision(["gcc"], ("local", "linux")),
                     _app_set(["ghdl"]), "test-a.c")
    _print("as found", place)
    good = CStepResult.passed()
    for title, lacking_db, started in (
        ("linux stands, all there",     {},                     good),
        ("de10 missing inside",         {"de10": ("jtag",)},    good),
        ("ghdl missing inside",         {"ghdl": ("ghdl",)},    good),
        ("ghdl and gcc missing inside",
         {"ghdl": ("ghdl", "ghw or gtk"), "gcc": ("gcc",)},     good),
        ("linux did not start",         {},
         CStepResult.failed(E_PlatformFailure.NOT_AVAILABLE,
                            "no container engine"))):
        platform = SimpleNamespace(name="linux", lacking_db=lacking_db)
        _print(title, place_after(place, platform, started))
    _print("a platform that probes nothing",
           place_after(place, SimpleNamespace(name="linux")))


if __name__ == "__main__":
    {"before": before, "after": after}[sys.argv[1]]()
    print("<hwut-end>")
