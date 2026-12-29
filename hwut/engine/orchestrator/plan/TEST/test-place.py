#! /usr/bin/env python3
#
# @hwut {
#     title:    "Where a case runs and takes its tools from, or why nowhere"
#     choices {
#         before  { requirements: ["engine.orchestrator.plan.place_of_a_case"] }
#         cast    { requirements: ["engine.orchestrator.plan.one_cast"] }
#         call    { requirements: ["engine.orchestrator.plan.call_not_used"] }
#         handler { requirements: ["engine.orchestrator.plan.one_cast"] }
#         after   { requirements: ["engine.orchestrator.plan.place_of_a_case"] }
#         one     { requirements: ["engine.orchestrator.plan.one_toolbox_per_case"] }
#         started { requirements: ["engine.orchestrator.plan.call_not_used"] }
#         started-handler { requirements: ["engine.orchestrator.plan.call_not_used"] }
#         named   { requirements: ["engine.orchestrator.plan.one_toolbox_per_case"] }
#         here    { requirements: ["engine.orchestrator.plan.place_of_a_case"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'plan/place.py' and 'plan/toolbox.py' (spec/63 sections 3 and 5;
         intend/63 H-29, H-37, H-38, H-41, H-42).

The toolboxes of every choice but 'cast', 'rig' a tool that holds others:

    local  gcc, vvp                    this host
    linux  rig { gcc, ghdl, make }     through 'rig'
    lab    gcc, de10                   this host; 'de10' has a 'launch'

In 'after', 'vvp' stands in 'linux' beside the rig and not in 'local': one
toolbox, two sources.

CHOICES:

before     'place_of', nothing started: no root; no tool needed; what the
           directory needs; what the header adds, from the same source, from
           another; a toolbox taken out by the wish; a tool that a toolbox
           promises and that does not answer; one that nobody promises.
cast       AS MUCH AS POSSIBLE OUT OF ONE CAST: the examples of spec/63
           section 5 and the ends of the rule -- all in one, though not in the
           first; the most, then the rest; equal counts: the first; a tool
           nobody has. By the sources alone ('toolbox.taken_from').
call       a tool held by another is of use only through its call: a case that
           names it, one that does not, one that names the call of a tool
           beside it, one whose interpreter does, one that is built; a held
           tool without a call.
handler    a handler takes its tools from where the cases of its directory
           take theirs, before the order of the toolboxes counts.
after      'place_after': what is launched stands and all answer; a held tool
           is silent, one the case takes from there, one it takes elsewhere;
           it did not start.
one        ONE TOOLBOX SERVES A CASE (intend/80 F-3; ruled 2026-12-26: "a
           test case must be ... servable by a single toolbox"): the toolbox
           that promises all its tools, though another has the first of them;
           of two that promise all, the first that has them; one that
           promises all and lacks one -- the tool is not taken from
           elsewhere; tools that no toolbox promises together, of two and of
           three toolboxes; a tool that nobody promises among them. And
           which of these is a fault of the configuration, refused before
           anything runs. MEASURED before: "gcc, de10" took gcc from 'local'
           and de10 from 'lab'; "vvp, ghdl" ran with tools of two toolboxes.
started    BUILT THERE, STARTED THERE (intend/85 laws 1, 2, 7): the rig holds
           the start word 'execute'. A case that is built in it and started
           bare: without an 'execute', with choices, with choices told over
           stdin, with an 'execute' of its own, by a program of the host; one
           that states the start word already and one that does not; the same
           started through the rig: by the start word, by another call of it,
           by a word that hands the call on. What is not asked: the
           application of choices, a build with a tool of this host. MEASURED
           before (main 1061a727): each ran, the program on the host; 91 of
           GitHub's 97 reds were such cases. Then two holders WITHOUT the
           start word: 'old', and 'odd', whose call of 'make' does not end with
           that word -- the line to write is the entry in 'tools.conf'; and 'old' entered
           by another call. MEASURED before (main f3b2b711): such a holder was
           not asked.
started-handler  the same for a handler: a file started bare; the second call
           of a chain; through the start word; a program of the host, by name
           and by its whole path; a handler whose tools are this host's.
named      '%{toolbox.<box>.<tool>}' (intend/85 laws 7, 11): the toolbox is
           named, nothing is searched. gcc of 'lab', though 'local' has it
           before; the same tool without a toolbox; two toolboxes in one call,
           and in two choices; one that nobody defines; one that does not
           promise the tool, or another tool that the directory needs; one
           that is not taken; one named in the interpreter, of a case that is
           built and does not use it; a bare start beside a named toolbox: the
           line to write names it. Then handlers: the toolbox named, two of
           them, one without the tool.
here       THE HOST THAT DECIDES IS SAID BY WHO ASKS (spec/63 D-74; intend/82
           H-2): a hosts file puts the toolbox 'lab' on the host r1. One
           case, placed as 'local' decides it and as r1 does, side by side in
           one process: the toolbox and the host are the same; what must be
           launched for it is launched where it runs -- nothing on 'local',
           'de10' on r1. And a case of 'local', seen from both.
           MEASURED before (main dbec2757): who decides was the module
           variable 'bubble.PROBE_HERE'; two hosts in one process took
           setting it between two calls.

Each place is printed with its tools, one by one, and who serves it, and with
what must be launched for it.
______________________________________________________________________________
"""
import os
import sys
import tempfile
from types import SimpleNamespace

import config                                                    # noqa: F401

from hwut.auxiliary.hwucon_facade       import CText
from hwut.auxiliary.remove_tree         import remove_tree
from hwut.engine.orchestrator.exploration.configuration_tree import (
    CHandler, DirectorySpec, LanguageSetup)
from hwut.engine.orchestrator.exploration.hosts_conf import CHost, CHosts
from hwut.engine.orchestrator.plan       import bubble
from hwut.engine.orchestrator.plan.place import (handler_place_of,
                                                 place_after, place_of)
from hwut.engine.orchestrator.plan.toolbox import (CSource, defined_of,
                                                   taken_from)
from hwut.engine.orchestrator.plan.place import configuration_f
from hwut.engine.platforms.platform      import (CStepResult,
                                                 E_PlatformFailure)
from hwut.support.test_writing.python    import fixture_root

_SETUP = """hwut {
    toolboxes { local: ["gcc", "vvp"], linux: ["rig"], lab: ["gcc", "de10"] }
}
"""
_TOOLS = """
swipl { probe: "swipl", doc: "in no toolbox" }
gcc  { probe: "gcc", call: "gcc", doc: "d" }
vvp  { probe: "vvp", call: "vvp", doc: "d" }
de10 { probe: "jtag", launch: "$( power on )", doc: "d" }
rig  { probe: "podman", launch: "$( podman run )", doc: "d"
       alive: "$( podman exec rig true )"
       tools { gcc  { probe: "$( in rig which gcc )",  call: "in rig gcc" }
               ghdl { probe: "$( in rig which ghdl )", call: "in rig ghdl" }
               make { probe: "$( in rig which make )", call: "in rig make" }
               lib  { probe: "$( in rig which lib )" } } }
"""
_SETUP_AFTER = """hwut {
    toolboxes { local: ["gcc"], linux: ["rig", "vvp"], lab: ["gcc", "de10"] }
}
"""
#  THE RIG WITH THE START WORD; 'old', a holder without it.
_SETUP_STARTED = """hwut {
    toolboxes { local: ["gcc"], linux: ["rig"], past: ["old"],
                strange: ["odd"] }
}
"""
_TOOLS_STARTED = _TOOLS.replace("tools { gcc", """tools {
               execute { probe: "$( in rig true )", call: "in rig" }
               gcc""") + """
old  { probe: "podman", doc: "d"
       tools { fpc  { probe: "$( in old which fpc )",  call: "in old fpc" }
               make { probe: "$( in old which make )", call: "in old make" } } }
odd  { probe: "podman", doc: "d"
       tools { adb  { probe: "$( in-odd which adb )",  call: "odd-adb" }
               make { probe: "$( in-odd which make )", call: "in-odd make -s" } } }
"""
_ALL_TUPLE = ("local", "linux", "lab")


def _decision(root, needed, specified=_ALL_TUPLE, absent=()):
    """RETURN: CBubbleDecision of a directory needing 'needed', as the walk
    decides it, the toolboxes 'specified' taken."""
    return bubble._decided("/p/d", "d", tuple(needed), defined_of(root),
                           set(specified), ", ".join(specified), root,
                           tuple(absent))


def _app_set(own, execute=None, interpreter=None, build=None):
    """RETURN: an app set of the one application 'test-a.x' without choices,
    its header needing 'own'."""
    parameters = SimpleNamespace(
        requires=tuple(own) or None, build=build,
        execute=None if execute is None else CText(execute))
    return SimpleNamespace(
        directory_spec=DirectorySpec(language_setup={
            "x": LanguageSetup(interpreter=interpreter)}),
        app_db={"test-a.x": SimpleNamespace(root=parameters, language="x",
                                            choice_db={None: parameters})})


def _print(title, place):
    """RETURN: None. 'place' printed below 'title'."""
    print("## %s" % title)
    print("    runs:    %s" % ("toolbox %s" % place.name
                               if place.reason is None else "nowhere"))
    print("    tools:   %s"
          % (", ".join("%s from %s" % (tool, source or "nobody")
                       for tool, source in place.source_tuple) or "none"))
    if place.unit_tuple: print("    launch:  %s" % ", ".join(place.unit_tuple))
    if place.reason is None: return
    print("    reason:  %s" % place.reason.name)
    print("    %s" % place.text)


BUILD = SimpleNamespace(framework=CText("make"), target=CText("%.exe"))


def before(root):
    """RETURN: None. See the head of this file."""
    for title, decision, own in (
        ("no root",                       None,                       ()),
        ("no tool needed",                _decision(root, ()),        ()),
        ("the directory: gcc",            _decision(root, ["gcc"]),   ()),
        ("the directory: ghdl",           _decision(root, ["ghdl"]),  ()),
        ("the directory: gcc; the header: gcc, vvp",
         _decision(root, ["gcc"]), ("gcc", "vvp")),
        ("the directory: gcc; the header: ghdl",
         _decision(root, ["gcc"]), ("ghdl",)),
        ("the header: de10 -- it is launched on this host",
         _decision(root, ()), ("de10",)),
        ("the directory: vvp, promised by local, its probe silent",
         _decision(root, ["vvp"], absent=[("vvp", ("vvp",))]), ()),
        ("the directory: gcc, its probe silent here: the rig has one",
         _decision(root, ["gcc"], absent=[("gcc", ("gcc",))]), ()),
        ("the directory: gcc -- vvp's absence is not its affair",
         _decision(root, ["gcc"], absent=[("vvp", ("vvp",))]), ()),
        ("the header: swipl, promised by nobody",
         _decision(root, ()), ("swipl",)),
        ("the header: nosuch, defined by nobody",
         _decision(root, ()), ("nosuch",))):
        _print(title, place_of(decision, _app_set(own, build=BUILD),
                               "test-a.x"))
    print("## the directory: ghdl, linux excluded")
    decision = _decision(root, ["ghdl"], ("local", "lab"))
    print("    %s: %s" % (decision.state, decision.text))


def cast(_root):
    """RETURN: None. See the head of this file."""
    def shown(needed, *source_tuple):
        source_list = [CSource(name, name, frozenset(text.split()))
                       for name, text in source_tuple]
        print("needs %-24s %s" % (", ".join(needed), "; ".join(
            "%s has %s" % pair for pair in source_tuple)))
        for tool, source in taken_from(needed, source_list):
            print("    %-8s from %s" % (tool, "nobody" if source is None
                                              else source.name))
    shown(("gcc", "ghdl"), ("host", "gcc"), ("rig", "gcc ghdl"))
    shown(("de10", "ghdl", "make"), ("host", "de10"), ("rig", "ghdl make"))
    shown(("a", "b", "c"), ("one", "a"), ("two", "b c"), ("three", "a b c"))
    shown(("a", "b"), ("one", "b"), ("two", "a"))
    shown(("a", "b", "c"), ("one", "a"), ("two", "a b"), ("three", "b c"))
    shown(("a", "b"), ("one", "a"))
    shown(("a",))


def call(root):
    """RETURN: None. See the head of this file."""
    decision = _decision(root, ())
    for title, app_set in (
        ("its 'execute' names the call",
         _app_set(["ghdl"], execute="%{call.ghdl} -r x")),
        ("its 'execute' names the program",
         _app_set(["ghdl"], execute="ghdl -r x")),
        ("it names the call of 'make', beside 'ghdl' in the rig",
         _app_set(["ghdl", "make"], execute="%{call.make} run")),
        ("no 'execute'; the interpreter names the call",
         _app_set(["ghdl"], interpreter="%{call.ghdl} -r")),
        ("no 'execute', no interpreter", _app_set(["ghdl"])),
        ("it is built", _app_set(["ghdl"], execute="./x.exe", build=BUILD)),
        ("a held tool without a call", _app_set(["lib"], execute="./x")),
        ("a tool of this host needs no call",
         _app_set(["gcc"], execute="gcc x.c"))):
        _print(title, place_of(decision, app_set, "test-a.x"))


def handler(root):
    """RETURN: None. See the head of this file."""
    from hwut.engine.orchestrator.exploration.fault import Position
    spec     = DirectorySpec(handler_db={
                   "on_entry": CHandler(("gcc",), Position(1, 1)),
                   "on_exit":  CHandler((), Position(1, 1)),
                   "on_before_test": CHandler(("swipl",), Position(1, 1))})
    decision = _decision(root, ())
    in_rig   = place_of(decision, _app_set(["ghdl"], build=BUILD), "test-a.x")
    on_host  = place_of(decision, _app_set(["vvp"]), "test-a.x")
    for title, role, place_list in (
        ("gcc; the cases take theirs from the rig", "on_entry", [in_rig]),
        ("gcc; the cases take theirs from this host", "on_entry", [on_host]),
        ("gcc; there is no case with a tool", "on_entry", []),
        ("no tool", "on_exit", [in_rig]),
        ("a tool promised by nobody", "on_before_test", [in_rig])):
        _print(title, handler_place_of(decision, spec, role, place_list))


def _started_app_set(own, execute, choice_tuple=(), interactive=False):
    """RETURN: an app set of the one application 'test-a.x', built by make, its
    header needing 'own', with the choices 'choice_tuple'."""
    app_set    = _app_set(own, execute=execute, build=BUILD)
    parameters = app_set.app_db["test-a.x"].root
    parameters.interactive = interactive
    app_set.app_db["test-a.x"].choice_db = {
        choice: parameters for choice in choice_tuple or (None,)}
    return app_set


def started(root):
    """RETURN: None. See the head of this file."""
    decision = _decision(root, (), ("local", "linux", "past", "strange"))
    rig      = ["ghdl", "make"]
    for title, own, execute, choice, interactive in (
        ("bare, no 'execute'",             rig, None, None, False),
        ("bare, a choice",                 rig, None, "one", False),
        ("bare, a choice told over stdin", rig, None, "one", True),
        ("bare, an 'execute' of its own",  rig, "./b.exe deliver", None, False),
        ("a program of the host",          rig, "bash ./a.sh", None, False),
        ("bare, the start word stated",    rig + ["execute"], "./%.exe", None,
         False),
        ("through the start word",         rig + ["execute"],
         "%{call.execute} ./%.exe", None, False),
        ("through another call of the rig", rig, "%{call.ghdl} -r x", None,
         False),
        ("through the start word, the toolbox named", rig + ["execute"],
         "%{toolbox.linux.execute} ./%.exe", None, False),
        ("the start word handed on",       rig + ["execute"],
         "bash ./a.sh %{call.execute}", None, False),
        ("built with this host's tools",   ["gcc"], None, None, False),
        ("a holder without the start word", ["fpc", "make"], None, None,
         False),
        ("the same, entered by another call", ["fpc", "make"],
         "%{call.fpc} -r x", None, False),
        ("one whose call does not say what enters it", ["adb", "make"], None,
         None, False)):
        app_set = _started_app_set(own, execute, choice and (choice,),
                                   interactive)
        place   = place_of(decision, app_set, "test-a.x", choice)
        _print(title, place)
        if place.reason is not None:
            print("    a fault of the configuration: %s"
                  % ("yes" if configuration_f(place) else "no"))
    _print("the application of choices: built, not started",
           place_of(decision, _started_app_set(rig, None, ("one", "two")),
                    "test-a.x"))


def started_handler(root):
    """RETURN: None. See the head of this file."""
    from hwut.engine.orchestrator.exploration.fault import Position
    decision = _decision(root, (), ("local", "linux", "past"))
    for title, tool_tuple, command in (
        ("a file, bare",                  ("ghdl",), ("$( ./f.exe close )",)),
        ("the second call of a chain",    ("ghdl", "make"),
         ("$( %{call.make} -s f.exe )", "$( ./f.exe open )")),
        ("through the start word",        ("make", "execute"),
         ("$( %{call.make} -s f.exe )", "$( %{call.execute} ./f.exe open )")),
        ("a program of the host",         ("ghdl",), ("$( bash f.sh )",)),
        ("the same, by its whole path",   ("ghdl",), ("$( /bin/sh f.sh )",)),
        ("the tools are this host's",     ("gcc",), ("$( ./f.exe close )",))):
        spec = DirectorySpec(on_exit=command, handler_db={
                   "on_exit": CHandler(tool_tuple, Position(1, 1))})
        _print(title, handler_place_of(decision, spec, "on_exit", ()))


def named(root):
    """RETURN: None. See the head of this file."""
    from hwut.engine.orchestrator.exploration.fault import Position
    plain, vvp = _decision(root, ()), _decision(root, ["vvp"])
    less       = _decision(root, (), ("local", "linux"))
    gcc, ghdl  = "%{toolbox.lab.gcc} x.c", "%{toolbox.linux.ghdl} -r"
    for title, decision, own, more in (
        ("gcc of 'lab'",           plain, ["gcc"], {"execute": gcc}),
        ("gcc, no toolbox named",  plain, ["gcc"],
         {"execute": "%{call.gcc} x.c"}),
        ("two toolboxes",          plain, ["gcc", "ghdl"],
         {"execute": gcc + " " + ghdl}),
        ("nobody defines it",      plain, ["gcc"],
         {"execute": "%{toolbox.moon.gcc} x.c"}),
        ("it does not promise the tool", plain, ["ghdl"],
         {"execute": "%{toolbox.lab.ghdl} -r"}),
        ("the directory needs vvp", vvp,  ["ghdl"], {"execute": ghdl}),
        ("'lab' is not taken",     less,  ["gcc"], {"execute": gcc}),
        ("in the interpreter",     plain, ["ghdl"], {"interpreter": ghdl}),
        ("in the interpreter, and it is built", plain, ["gcc"],
         {"interpreter": gcc, "build": BUILD})):
        _print(title, place_of(decision, _app_set(own, **more), "test-a.x"))
    app_set = _app_set(["gcc", "ghdl"])
    app_set.app_db["test-a.x"].choice_db = {
        choice: SimpleNamespace(requires=None, build=None,
                                execute=CText(execute))
        for choice, execute in (("one", gcc), ("two", ghdl))}
    _print("two choices, two toolboxes", place_of(plain, app_set, "test-a.x",
                                                  "one"))
    for title, tool_tuple, command in (
        ("a handler: gcc of 'lab'",     ("gcc",),
         ("$( %{toolbox.lab.gcc} x.c )",)),
        ("a handler: two toolboxes",    ("gcc", "ghdl"),
         ("$( %{toolbox.lab.gcc} x.c )", "$( %{toolbox.linux.ghdl} -r )")),
        ("a handler: 'lab' without make", ("make",),
         ("$( %{toolbox.lab.make} )",))):
        spec = DirectorySpec(on_exit=command, handler_db={
                   "on_exit": CHandler(tool_tuple, Position(1, 1))})
        _print(title, handler_place_of(plain, spec, "on_exit", ()))


def after(root):
    """RETURN: None. See the head of this file."""
    place = place_of(_decision(root, ["ghdl"]),
                     _app_set(["vvp"], build=BUILD), "test-a.x")
    _print("as found", place)
    good = CStepResult.passed()
    for title, lacking_db, started in (
        ("the rig stands, all answer",        {},                     good),
        ("make is silent in it",              {"make": ("which",)},   good),
        ("ghdl is silent in it",              {"ghdl": ("which",)},   good),
        ("vvp is silent in it -- it is taken from this host",
         {"vvp": ("which",)}, good),
        ("the rig did not start",             {},
         CStepResult.failed(E_PlatformFailure.NOT_AVAILABLE, "no podman"))):
        unit = SimpleNamespace(name="rig", lacking_db=lacking_db)
        _print(title, place_after(place, (unit,), started))
    _print("a tool that holds none",
           place_after(place, (SimpleNamespace(name="de10"),)))


def one(root):
    """RETURN: None. See the head of this file."""
    for title, decision, own in (
        ("gcc, de10: 'lab' promises both; 'local' has gcc before it",
         _decision(root, ()), ("gcc", "de10")),
        ("gcc, make: gcc's probe is silent here; the rig of 'linux' has both",
         _decision(root, (), absent=[("gcc", ("gcc",))]), ("gcc", "make")),
        ("gcc, vvp: 'local' alone promises both, and vvp's probe is silent",
         _decision(root, (), absent=[("vvp", ("vvp",))]), ("gcc", "vvp")),
        ("gcc, de10: 'lab' is not taken",
         _decision(root, (), ("local", "linux")), ("gcc", "de10")),
        ("vvp, ghdl: each is promised, by no toolbox both",
         _decision(root, ()), ("vvp", "ghdl")),
        ("the directory: vvp; the header: ghdl, de10 -- three toolboxes",
         _decision(root, ["vvp"]), ("ghdl", "de10")),
        ("vvp, ghdl, swipl: one of them promised by nobody",
         _decision(root, ()), ("vvp", "ghdl", "swipl"))):
        #  Each is started by a call of its own tools: where it is started is
        #  not asked here ('started').
        place = place_of(decision, _app_set(own, build=BUILD, execute=" ".join(
                             "%%{call.%s}" % tool for tool in own)),
                         "test-a.x")
        _print(title, place)
        print("    a fault of the configuration: %s"
              % ("yes" if configuration_f(place) else "no"))


def here(root):
    """RETURN: None. See the head of this file."""
    hosts   = CHosts("x.conf", (CHost("r1"),), (("lab", ("r1",)),))
    defined = defined_of(root, hosts)
    for own in (("de10",), ("vvp",)):
        for who in ("local", "r1"):
            decision = bubble._decided("/p/d", "d", (), defined,
                                       set(_ALL_TUPLE), ", ".join(_ALL_TUPLE),
                                       root, (), who)
            place = place_of(decision, _app_set(own), "test-a.x")
            _print("a case needing %s, decided on '%s'"
                   % (", ".join(own), who), place)
            print("    host:    %s" % place.host)


def main():
    """RETURN: None. The choice, in a tree of its own."""
    root = tempfile.mkdtemp(prefix="hwut_place_")
    try:
        os.makedirs(os.path.join(root, "HWUT_ROOT"))
        fixture_root.write(os.path.join(root, "HWUT_ROOT", "setup.conf"),
                           _SETUP_AFTER if sys.argv[1] == "after" else
                           _SETUP_STARTED if sys.argv[1].startswith("started")
                           else _SETUP)
        with open(os.path.join(root, "HWUT_ROOT", "tools.conf"), "w") as fh:
            fh.write(_TOOLS_STARTED if sys.argv[1].startswith("started")
                     else _TOOLS)
        {"before": before, "cast": cast, "call": call, "handler": handler,
         "after": after, "one": one, "named": named,
         "started": started,
         "started-handler": started_handler, "here": here}[sys.argv[1]](root)
    finally:
        remove_tree(root, ignore_errors=True)


if __name__ == "__main__":
    main()
    print("<hwut-end>")
