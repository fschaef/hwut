#! /usr/bin/env python3
#
# @hwut {
#     title:    "Where a case runs and takes its tools from, or why nowhere"
#     choices {
#         before  { requirements: ["engine.orchestrator.plan.place_of_a_case"] }
#         hosts   { requirements: ["engine.orchestrator.plan.host_of_a_case"] }
#         call    { requirements: ["engine.orchestrator.plan.call_not_used"] }
#         handler { requirements: ["engine.orchestrator.plan.host_of_a_case"] }
#         after   { requirements: ["engine.orchestrator.plan.place_of_a_case"] }
#         one     { requirements: ["engine.orchestrator.plan.one_toolbox_per_case"] }
#         started { requirements: ["engine.orchestrator.plan.call_not_used"] }
#         started-handler { requirements: ["engine.orchestrator.plan.call_not_used"] }
#         named   { requirements: ["engine.orchestrator.plan.one_toolbox_per_case"] }
#         here    { requirements: ["engine.orchestrator.plan.place_of_a_case"] }
#         toolless { requirements: ["engine.orchestrator.plan.toolless_case"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'plan/place.py' and 'plan/toolbox.py' (spec/63 sections 3 and 5;
         intend/63 H-29, H-37, H-38, H-41, H-42).

The toolbox of every choice but 'named':

    gcc, vvp, de10                     this host; 'de10' has a 'launch'
    rig { gcc, ghdl, make, lib,        a place with a life; 'execute' is the
          execute }                    start word

CHOICES:

before     'place_of', nothing started: no root; no tool needed; what the
           directory needs; what the header adds, of the same place, of
           another; a place taken out by the wish; a tool of this host that
           does not answer: that of the rig is not taken for it; one that
           nobody defines.
hosts      WHO MAY TAKE A CASE (intend/85 laws 24, 26): the hosts that provide
           EVERY tool it needs, in the order of the file, without those taken
           out; what a namespace gives and what single tools give; no tool:
           this host. Then the place of a case: its host is the first of them;
           a handler that prepares it asks too; a tool that no host provides;
           two tools that no one host has.
call       a tool held by another is of use only through its call: a case that
           names it, one that does not, one that names the call of a tool
           beside it, one whose interpreter does, one that is built; a held
           tool without a call.
handler    a handler takes its tools from the place that their paths say: the
           rig, this host, none; one that nobody defines.
after      'place_after': what is launched stands and all answer; a held tool
           is silent, one the case needs, one it does not;
           it did not start.
one        ONE PLACE SERVES A CASE (intend/80 F-3; ruled 2026-12-26: "a test
           case must be ... servable by a single toolbox"; intend/85 law 7):
           all of one; one of them silent; tools of two places; a tool that
           nobody defines among them. And which of these is a fault of the
           configuration, refused before anything runs. MEASURED before:
           "vvp, ghdl" ran with tools of two toolboxes.
started    BUILT THERE, STARTED THERE (intend/85 laws 1, 2, 7): the rig holds
           the start word 'execute'. A case that is built in it and started
           bare: without an 'execute', with choices, with choices told over
           stdin, with an 'execute' of its own, by a program of the host; one
           that states the start word already and one that does not; the same
           started through the rig: by the start word, by another call of it,
           What is not asked: the
           application of choices, a build with a tool of this host. MEASURED
           before (main 1061a727): each ran, the program on the host; 91 of
           GitHub's 97 reds were such cases. Then two holders WITHOUT the
           start word: 'old', and 'odd', whose call of 'make' does not end with
           that word -- the line to write is the entry in 'toolbox.conf'; and 'old' entered
           by another call. MEASURED before (main f3b2b711): such a holder was
           not asked.
started-handler  the same for a handler: a file started bare; the second call
           of a chain; through the start word; a program of the host, by name
           and by its whole path; a handler whose tools are this host's.
named      A TOOL CALL NAMES A PATH, AND THE PATH SAYS THE PLACE (intend/85
           laws 6, 7, 20; spec/85 3.3 to 3.6), over a 'toolbox.conf': the need
           is stated by the call alone; a grouping is at the place around it;
           a place inside another, both to be launched; what is asked for
           and not called; two places: in one case, in two choices, between a
           call and 'tools:'; the tool to take instead, where there is one.
           THE BUILD FOLLOWS: by the 'make' of the place, by the outer one, by
           the bare word where neither is; a place without one. Built there
           and started bare, in a place with the start word and in one
           without. Then handlers. MEASURED
           before (main 2d6c835a): '%{toolbox.<box>.<tool>}', of two parts
           and no more.
here       THE HOST THAT DECIDES IS SAID BY WHO ASKS (spec/63 D-74; intend/82
           H-2): a hosts file puts the place 'rig' on the host r1. One
           case, placed as 'local' decides it and as r1 does, side by side in
           one process: the toolbox and the host are the same; what must be
           launched for it is launched where it runs -- nothing on 'local',
           'rig' on r1. And a case of 'local', seen from both.
           MEASURED before (main dbec2757): who decides was the module
           variable 'bubble.PROBE_HERE'; two hosts in one process took
           setting it between two calls.
toolless   A CASE THAT NEEDS NO TOOL (spec/88 3.2): who may take it, and its
           place -- without hosts, with a hosts file, among runners that no
           file names, on a host that is handed its part; with hosts taken
           out by the wish.

Each place is printed with its tools, one by one, and who serves it, and with
what must be launched for it.
______________________________________________________________________________
"""
import os
import sys
import tempfile
from dataclasses import replace
from types import SimpleNamespace

import config                                                    # noqa: F401

from hwut.auxiliary.hwucon_facade       import CText, call_line
from hwut.auxiliary.remove_tree         import remove_tree
from hwut.engine.orchestrator.exploration.configuration_tree import (
    CHandler, DirectorySpec, LanguageSetup)
from hwut.engine.orchestrator.exploration.hosts_conf import (CHost, CHosts,
                                                             handed, runners_of)
from hwut.engine.orchestrator.exploration.tools_conf import tool_db_of
from hwut.engine.orchestrator.plan       import bubble
from hwut.engine.orchestrator.plan.place import (handler_place_of,
                                                 place_after, place_of)
from hwut.engine.orchestrator.plan.toolbox import (box_tuple_of, defined_of,
                                                   host_tuple_of, taken_out_f)
from hwut.engine.orchestrator.plan.place import configuration_f
from hwut.engine.platforms.platform      import (CStepResult,
                                                 E_PlatformFailure)
from hwut.support.test_writing.python    import fixture_root

_TOOLS = """toolbox {
gcc  { probe: "gcc", call: "gcc", doc: "d" }
vvp  { probe: "vvp", call: "vvp", doc: "d" }
de10 { probe: "jtag", launch: "$( power on )", doc: "d" }
rig  { probe: "podman", launch: "$( podman run )", doc: "d"
       alive: "$( podman exec rig true )"
       toolbox { execute { probe: "$( in rig true )", call: "in rig" }
                 gcc  { probe: "$( in rig which gcc )",  call: "in rig gcc" }
                 ghdl { probe: "$( in rig which ghdl )", call: "in rig ghdl" }
                 make { probe: "$( in rig which make )", call: "in rig make" }
                 lib  { probe: "$( in rig which lib )" } } }
#  TWO PLACES WITHOUT THE START WORD: a life makes them places.
old  { probe: "podman", launch: "$( up )", alive: "$( true )", doc: "d"
       toolbox { fpc  { probe: "$( in old which fpc )",  call: "in old fpc" }
                 make { probe: "$( in old which make )", call: "in old make" } } }
odd  { probe: "podman", launch: "$( up )", alive: "$( true )", doc: "d"
       toolbox { adb  { probe: "$( in-odd which adb )",  call: "odd-adb" }
                 make { probe: "$( in-odd which make )", call: "in-odd make -s" } } }
}
"""
#  A TREE: 'dev' has a life and the start word, in it the grouping 'old' and
#  the place 'deep'; 'far' a start word and no life, no 'make'; 'bare' a life
#  and no start word; 'text' is a name and no more.
_TOOLBOX = """toolbox {
    make { doc: "d", probe: "make", call: "make" }
    gcc  { doc: "d", probe: "gcc", call: "gcc" }
    text { doc: "d", toolbox { awk { probe: "awk", call: "awk" } } }
    dev  {
        doc: "d", probe: "podman", launch: "$( podman run )"
        alive: "$( podman exec dev true )"
        toolbox {
            gcc     { probe: "$( in dev which gcc )",  call: "in dev gcc" }
            make    { probe: "$( in dev which make )", call: "in dev make" }
            lib     { probe: "$( in dev which lib )" }
            execute { probe: "$( in dev true )",       call: "in dev" }
            old { toolbox { gcc { probe: "gcc-3", call: "in dev gcc-3" } } }
            deep { probe: "mount", launch: "$( in dev mount )"
                   alive: "$( in dev test -d /deep )"
                   toolbox { gcc { probe: "gcc", call: "in dev deep gcc" } } }
        }
    }
    far  { doc: "d", toolbox { execute { probe: "ssh", call: "ssh far" }
                               gcc { probe: "ssh", call: "ssh far gcc" } } }
    bare { doc: "d", probe: "podman", launch: "$( podman run )"
           alive: "$( podman exec bare true )"
           toolbox { make { probe: "$( in bare which make )"
                            call: "in bare make" } } }
}
"""
_TOOLBOX_WITHOUT_MAKE = "toolbox { gcc { doc: \"d\", probe: \"gcc\", " \
                        "call: \"gcc\" } }\n"
_RIG_TUPLE = ("rig.execute", "rig.gcc", "rig.ghdl", "rig.make", "rig.lib")


def _decision(root, needed, absent=()):
    """RETURN: CBubbleDecision of a directory needing 'needed', as the walk
    decides it."""
    return bubble._decided("/p/d", "d", tuple(needed), defined_of(root),
                           root, tuple(absent))


def _app_set(own, execute=None, interpreter=None, build=None):
    """RETURN: an app set of the one application 'test-a.x' without choices,
    its header needing 'own'. 'execute' is a call as an author writes it, or
    the line inside one."""
    if execute is not None: execute = call_line(execute) or execute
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
        ("the directory: rig.ghdl",       _decision(root, ["rig.ghdl"]), ()),
        ("the directory: gcc; the header: gcc, vvp",
         _decision(root, ["gcc"]), ("gcc", "vvp")),
        ("the directory: gcc; the header: rig.ghdl",
         _decision(root, ["gcc"]), ("rig.ghdl",)),
        ("the header: de10 -- it is launched on this host",
         _decision(root, ()), ("de10",)),
        ("the directory: vvp, its probe silent",
         _decision(root, ["vvp"], absent=[("vvp", ("vvp",))]), ()),
        ("the directory: gcc, its probe silent here: that of the rig is "
         "another", _decision(root, ["gcc"], absent=[("gcc", ("gcc",))]), ()),
        ("the directory: gcc -- vvp's absence is not its affair",
         _decision(root, ["gcc"], absent=[("vvp", ("vvp",))]), ()),
        ("the header: nosuch, defined by nobody",
         _decision(root, ()), ("nosuch",))):
        rig_f = "rig" in title.partition("probe")[0]
        _print(title, place_of(decision, _app_set(
                   own, build=BUILD,
                   execute="%( rig.execute ./%.exe )" if rig_f else None),
                               "test-a.x"))


def call(root):
    """RETURN: None. See the head of this file."""
    decision = _decision(root, ())
    for title, app_set in (
        ("its 'execute' names the call",
         _app_set(["rig.ghdl"], execute="%( rig.ghdl -r x )")),
        ("its 'execute' names the program",
         _app_set(["rig.ghdl"], execute="ghdl -r x")),
        ("it names the call of 'make', beside 'ghdl' in the rig",
         _app_set(["rig.ghdl", "rig.make"], execute="%( rig.make run )")),
        ("no 'execute'; the interpreter names the call",
         _app_set(["rig.ghdl"], interpreter=call_line("%( rig.ghdl -r )"))),
        ("no 'execute', no interpreter", _app_set(["rig.ghdl"])),
        ("it is built", _app_set(["rig.ghdl"], execute="%( rig.execute ./x.exe )", build=BUILD)),
        ("a held tool without a call", _app_set(["rig.lib"], execute="./x")),
        ("a tool of this host needs no call",
         _app_set(["gcc"], execute="gcc x.c"))):
        _print(title, place_of(decision, app_set, "test-a.x"))


def handler(root):
    """RETURN: None. See the head of this file."""
    from hwut.engine.orchestrator.exploration.fault import Position
    spec     = DirectorySpec(handler_db={
                   "on_entry": CHandler(("rig.gcc",), Position(1, 1)),
                   "on_exit":  CHandler((), Position(1, 1)),
                   "on_after_test":  CHandler(("gcc",), Position(1, 1)),
                   "on_before_test": CHandler(("nosuch",), Position(1, 1))})
    decision = _decision(root, ())
    for title, role in (("rig.gcc", "on_entry"),
                        ("gcc, of this host", "on_after_test"),
                        ("no tool", "on_exit"),
                        ("a tool defined by nobody", "on_before_test")):
        _print(title, handler_place_of(decision, spec, role))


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
    decision = _decision(root, ())
    rig      = ["rig.ghdl"]
    for title, own, execute, choice, interactive in (
        ("bare, no 'execute'",             rig, None, None, False),
        ("bare, a choice",                 rig, None, "one", False),
        ("bare, a choice told over stdin", rig, None, "one", True),
        ("bare, an 'execute' of its own",  rig, "./b.exe deliver", None, False),
        ("a program of the host",          rig, "bash ./a.sh", None, False),
        ("bare, the start word stated",    rig + ["rig.execute"], "./%.exe", None,
         False),
        ("through the start word",         [],
         "%( rig.execute ./%.exe )", None, False),
        ("through another call of the rig", rig, "%( rig.ghdl -r x )", None,
         False),
        ("built with this host's tools",   ["gcc"], None, None, False),
        ("a holder without the start word", ["old.fpc"], None, None,
         False),
        ("the same, entered by another call", ["old.fpc"],
         "%( old.fpc -r x )", None, False),
        ("one whose call does not say what enters it", ["odd.adb"], None,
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
    decision = _decision(root, ())
    for title, tool_tuple, command in (
        ("a file, bare",                  ("rig.ghdl",), ("$( ./f.exe close )",)),
        ("the second call of a chain",    ("rig.ghdl",),
         ("%( rig.make -s f.exe )", "$( ./f.exe open )")),
        ("through the start word",        (),
         ("%( rig.make -s f.exe )", "%( rig.execute ./f.exe open )")),
        ("a program of the host",         ("rig.ghdl",), ("$( bash f.sh )",)),
        ("the same, by its whole path",   ("rig.ghdl",), ("$( /bin/sh f.sh )",)),
        ("the tools are this host's",     ("gcc",), ("$( ./f.exe close )",))):
        spec = DirectorySpec(on_exit=command, handler_db={
                   "on_exit": CHandler(tool_tuple, Position(1, 1))})
        _print(title, handler_place_of(decision, spec, "on_exit"))


def named(root):
    """RETURN: None. See the head of this file."""
    from hwut.engine.orchestrator.exploration.fault import Position
    line   = lambda call: None if call is None else call_line(call)
    plain  = _decision(root, ())

    def shown(title, own, call=None, decision=plain, **more):
        app_set = _app_set(own, execute=call, **more)
        _print(title, place_of(decision, app_set, "test-a.x"))

    shown("the call alone",            (), "%( dev.gcc x.c )")
    shown("this machine's",            (), "%( gcc x.c )")
    shown("a grouping of this machine", (), "%( text.awk x )")
    shown("a grouping in a place",     (), "%( dev.old.gcc x.c )")
    shown("a place inside another",    (), "%( dev.deep.gcc x.c )")
    shown("a library beside a call",   ("dev.lib",), "%( dev.gcc x.c )")
    shown("a library, and no call",    ("dev.lib",), "$( ./x )")
    shown("asked for, not called",     ("dev.gcc",), "$( gcc x.c )")
    shown("a call, and another place stated", ("gcc",), "%( dev.gcc x.c )")
    shown("the directory's place is another", (), "%( gcc x.c )",
          _decision(root, ("dev.lib",)))
    shown("a place, and one inside it", ("dev.gcc",), "%( dev.deep.gcc x.c )")
    shown("in the interpreter",        (), None,
          interpreter=line("%( far.gcc )"))
    app_set = _app_set(())
    app_set.app_db["test-a.x"].choice_db = {
        choice: SimpleNamespace(requires=None, build=None,
                                execute=CText(line(call)))
        for choice, call in (("one", "%( gcc x.c )"),
                             ("two", "%( far.gcc x.c )"),
                             ("three", "$( ./x )"))}
    for choice in ("one", "three"):
        _print("choice '%s'; two choices, two places" % choice,
               place_of(plain, app_set, "test-a.x", choice))
    shown("built, started there",      (), "%( dev.execute ./%.exe )",
          build=BUILD)
    shown("built, the compiler stated, started bare", ("dev.gcc",), None,
          build=BUILD)
    shown("built where there is no make", (), "%( far.execute ./%.exe )",
          build=BUILD)
    shown("built where there is no start word", ("bare.make",), None,
          build=BUILD)
    shown("built here",                (), "$( ./%.exe )", build=BUILD)
    for title, tool_tuple, command in (
        ("a handler: the call alone", (), ("%( dev.make -s f.exe )",
                                           "%( dev.execute ./f.exe open )")),
        ("a handler: the second call bare", (), ("%( dev.make -s f.exe )",
                                                 "$( ./f.exe open )")),
        ("a handler: two places",     ("gcc",), ("%( dev.make -s f.exe )",))):
        spec = DirectorySpec(on_exit=command, handler_db={
                   "on_exit": CHandler(tool_tuple, Position(1, 1))})
        _print(title, handler_place_of(plain, spec, "on_exit"))
    with open(os.path.join(root, "HWUT_ROOT", "toolbox.conf"), "w") as fh:
        fh.write(_TOOLBOX_WITHOUT_MAKE)
    shown("built here, and no make in the outer toolbox", (), "$( ./%.exe )",
          _decision(root, ()), build=BUILD)


def after(root):
    """RETURN: None. See the head of this file."""
    place = place_of(_decision(root, ["rig.ghdl"]),
                     _app_set((), build=BUILD,
                              execute="%( rig.execute ./%.exe )"), "test-a.x")
    _print("as found", place)
    good = CStepResult.passed()
    for title, lacking_db, started in (
        ("the rig stands, all answer",        {},                     good),
        ("make is silent in it",              {"rig.make": ("which",)},   good),
        ("ghdl is silent in it",              {"rig.ghdl": ("which",)},   good),
        ("lib is silent in it -- the case does not need it",
         {"rig.lib": ("which",)}, good),
        ("the rig did not start",             {},
         CStepResult.failed(E_PlatformFailure.NOT_AVAILABLE, "no podman"))):
        unit = SimpleNamespace(name="rig", lacking_db=lacking_db)
        _print(title, place_after(place, (unit,), started))
    _print("a tool that holds none",
           place_after(place, (SimpleNamespace(name="de10"),)))


def one(root):
    """RETURN: None. See the head of this file."""
    for title, decision, own in (
        ("gcc, vvp: this host has both", _decision(root, ()), ("gcc", "vvp")),
        ("gcc, vvp: vvp's probe is silent",
         _decision(root, (), absent=[("vvp", ("vvp",))]), ("gcc", "vvp")),
        ("vvp, rig.ghdl: two places",
         _decision(root, ()), ("vvp", "rig.ghdl")),
        ("the directory: vvp; the header: rig.ghdl, old.fpc -- three places",
         _decision(root, ["vvp"]), ("rig.ghdl", "old.fpc")),
        ("vvp, nosuch: one of them defined by nobody",
         _decision(root, ()), ("vvp", "nosuch"))):
        place = place_of(decision, _app_set(own, execute="%%( %s x )"
                                                         % own[-1]), "test-a.x")
        _print(title, place)
        print("    a fault of the configuration: %s"
              % ("yes" if configuration_f(place) else "no"))


def here(root):
    """RETURN: None. See the head of this file."""
    #  AS THE FILE SAYS IT: r1 provides 'rig', this host 'gcc' and 'vvp' --
    #  what no host provides, no host has (intend/85, law 26).
    hosts   = CHosts("x.conf", (CHost("r1"),),
                     (("r1", _RIG_TUPLE), ("local", ("gcc", "vvp"))))
    defined = defined_of(root, hosts)
    for own in (("rig.ghdl",), ("vvp",)):
        for who in ("local", "r1"):
            decision = bubble._decided("/p/d", "d", (), defined,
                                       root, (), who)
            place = place_of(decision, _app_set(own, execute="%%( %s x )"
                                                             % own[0]),
                             "test-a.x")
            _print("a case needing %s, decided on '%s'"
                   % (", ".join(own), who), place)
            print("    host:    %s" % place.host)


def hosts(root):
    """RETURN: None. See the head of this file."""
    file = CHosts("x.conf", (CHost("r1"), CHost("r2"), CHost("r3")),
                  (("r1", ("rig.gcc", "rig.execute")),
                   ("r2", _RIG_TUPLE),
                   ("local", ("gcc", "rig.gcc", "rig.execute")),
                   ("r3", ("vvp", "rig.lib", "rig.execute"))))
    for out in ((), ("r2",), ("local",)):
        print("## taken out: %s" % (", ".join(out) or "none"))
        defined = defined_of(root, file, frozenset(out))
        for needed in ((), ("gcc",), ("gcc", "vvp"), ("rig.gcc",),
                       ("rig.gcc", "rig.ghdl"), ("rig.ghdl", "rig.lib"),
                       ("vvp", "rig.lib"), ("de10",)):
            print("    %-20s %-13s %s%s"
                  % (", ".join(needed) or "no tool",
                     "+".join(box_tuple_of(needed, defined)) or "-",
                     ", ".join(host_tuple_of(needed, defined)) or "nobody",
                     "; outside the wish" if taken_out_f(needed, defined)
                     else ""))
    print("## why nowhere, and where")
    for title, needed, own, handler in (
            ("rig.gcc: r1 is the first in the file", (), ("rig.gcc",), None),
            ("rig.gcc, rig.ghdl: r2 has both", ("rig.ghdl",), ("rig.gcc",),
             None),
            ("rig.gcc; its 'on_entry' takes rig.ghdl: r2 has both", (),
             ("rig.gcc",), "%( rig.ghdl x )"),
            ("no tool; its 'on_entry' takes rig.gcc", (), (),
             "%( rig.gcc x )"),
            ("de10: no host", (), ("de10",), None),
            ("gcc, vvp: two hosts, none has both", (), ("gcc", "vvp"), None)):
        app_set  = _app_set(own, execute="%%( %s x )" % own[0] if own else "x")
        if handler is not None:
            app_set.directory_spec = replace(
                app_set.directory_spec, on_entry=(handler,))
        decision = bubble._decided("/p/d", "d", needed,
                                   defined_of(root, file), root)
        place = place_of(decision, app_set, "test-a.x")
        _print(title, place)
        print("    host:    %s" % place.host)


def toolless(root):
    """RETURN: None. See the head of this file."""
    file = CHosts("x.conf", (CHost("r1"),), (("r1", ("rig.gcc",)),))
    for title, of_run, out in (
            ("no hosts",                        None, ()),
            ("a hosts file",                    file, ()),
            ("a hosts file, 'local' taken out", file, ("local",)),
            ("three runners", runners_of("github", 3, tool_db_of(root)[0]),
             ()),
            ("three runners, the first taken out",
             runners_of("github", 3, tool_db_of(root)[0]), ("github-1",)),
            ("one runner, taken out",
             runners_of("github", 1, tool_db_of(root)[0]), ("github-1",)),
            ("handed to github-2, told so",
             handed("github-2", (), toolless_f=True), ()),
            ("handed to r1, not told",          handed("r1", ()), ())):
        defined = defined_of(root, of_run, frozenset(out))
        place   = place_of(bubble._decided("/p/d", "d", (), defined, root),
                           _app_set(()), "test-a.x")
        print("%-36s %-28s %s"
              % (title, ", ".join(host_tuple_of((), defined)) or "nobody",
                 "outside the wish" if taken_out_f((), defined)
                 else "its place: toolbox %s, host %s"
                      % (place.name, place.host)))


def main():
    """RETURN: None. The choice, in a tree of its own."""
    root = tempfile.mkdtemp(prefix="hwut_place_")
    try:
        os.makedirs(os.path.join(root, "HWUT_ROOT"))
        fixture_root.write(os.path.join(root, "HWUT_ROOT", "setup.conf"),
                           "hwut { }\n")
        with open(os.path.join(root, "HWUT_ROOT", "toolbox.conf"), "w") as fh:
            fh.write(_TOOLBOX if sys.argv[1] == "named" else _TOOLS)
        {"before": before, "hosts": hosts, "call": call, "handler": handler,
         "after": after, "one": one, "named": named,
         "started": started,
         "started-handler": started_handler, "here": here,
         "toolless": toolless}[sys.argv[1]](root)
    finally:
        remove_tree(root, ignore_errors=True)


if __name__ == "__main__":
    main()
    print("<hwut-end>")
