"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE PLACES OF ALL CASES OF ONE RUN: each asked once
         ('plan/place.py'), and handed to everyone who needs it.

    the gate      which case is refused, skipped or outside the wish
    the plan      what is to be launched before a case, a build, a handler
    the launch    'unit_tuple_of': the tools launched for the run, each with
                  what the run asks of it
    the start     which words '%{call.<tool>}' stands for ('dispatcher.py')

A BUILD belongs to the application: it is made with the tools of the
application, those of its choices left out, and every case of it waits for
what the build needs.
A HANDLER takes its tools from where the cases of its directory take theirs,
where these have them (intend/63 H-41). One that starts outside what built it
refuses the run, as a case does (intend/85 law 2; spec/85 S-3b).
______________________________________________________________________________
"""
import os

from hwut.auxiliary.shown_path   import shown_path

from ..exploration.tools_conf    import TOOLS_CONF_NAME, tool_db_of
from ..plan.bubble               import (CONFIGURATION_OPENER,
                                         case_required_tuple,
                                         outside_wish_text, owner_of,
                                         undefined_tuple)
from ..plan.determine            import OUTSIDE_WISH
from ..plan                      import bubble
from ..plan.place                import (CNoPlaceText, E_NoPlace,
                                         configuration_f,
                                         handler_place_of, place_after,
                                         place_of, with_units_of)
from ..plan.toolbox              import source_list_of
from ...                         import platforms
from .directory_script           import FRAME_ROLE_TUPLE, HELPER_ROLE_TUPLE


#  WHETHER A CASE THAT NO TOOLBOX CAN SERVE REFUSES THE TREE (intend/80 F-3):
#  True for every face that plans or starts a run. False for a face that
#  starts nothing and is there to SHOW such cases ('hwut.tools.dependencies'):
#  to it they are cases without a place, as every other.
PLACE_FAULT_REFUSES_F = True
#  HOW MANY OF THEM A REFUSAL NAMES, line by line; the others are counted.
PLACE_FAULT_SHOWN_N   = 3


class CPlaceFault(str):
    """A line of a refusal: a case that no toolbox can serve."""


def place_faults_grouped(reason_list):
    """
    RETURN: list of str, 'reason_list' with the cases that no toolbox can
            serve (CPlaceFault) said by the first three of them; the third
            says how many more there are and where all are listed --

                CONFIGURATION: c/TEST/test-c.sh needs the tool 'lost'; no
                toolbox promises it => ...; and 4 more => every one in
                'hwut.tools.dependencies'

            Every other reason as it stands, in its place.
    """
    fault_list = [r for r in reason_list if isinstance(r, CPlaceFault)]
    if len(fault_list) <= PLACE_FAULT_SHOWN_N: return reason_list
    last = fault_list[PLACE_FAULT_SHOWN_N - 1]
    text = "%s; and %i more => every one in 'hwut.tools.dependencies'" \
           % (last, len(fault_list) - PLACE_FAULT_SHOWN_N)
    gone = {id(r) for r in fault_list[PLACE_FAULT_SHOWN_N:]}
    return [text if r is last else r for r in reason_list
            if id(r) not in gone]


class CCasePlaces:
    """Where the cases of a run below 'root' run. 'outermost' is the
    project's root, 'defined' and 'specified' its toolboxes and those taken,
    'decision_db' the directories entered, 'here' the host that decides:
    'local', or in the daemon of another host that host's name."""

    def __init__(self, root, outermost, defined, specified, decision_db,
                 here=bubble.LOCAL_PLATFORM):
        self.root         = os.path.abspath(root)
        self.here         = here
        self.outermost    = outermost
        self.defined      = tuple(defined)
        self.specified    = specified
        self.decision_db  = decision_db
        self.host_part_db = {}         # another host -> set of its cases,
                                       # (test below 'root', choice)
        self.host_box_db  = {}         # such a case -> the toolboxes that
                                       # its tools are taken from
        self.host_tie_db  = {}         # the directory of such a case, below
                                       # 'root' -> its 'dependency'
        self._place_db    = {}         # (directory, test, choice) -> CPlace
        self._handler_fault_db = {}    # directory -> 'handler_fault_of'
        self._unit_list   = []         # what was made to be launched

    def place(self, directory, app_set, test, choice):
        """
        RETURN: CPlace of the case 'test' 'choice' of the absolute
                'directory'; choice None: of the application itself.

        IT DOES NOT MOVE ONCE THE RUN GOES (spec/63 D-61): a tool that a
        launched tool turns out not to hold is not taken from the next
        source -- 'place_after' says what is missing, and the case is
        skipped with the NOTE. A 'tools.conf' that promises what its holder
        lacks is a fault to be read, not to be run around.
        """
        key = (directory, test, choice)
        if key not in self._place_db:
            self._place_db[key] = place_of(
                owner_of(self.decision_db, directory), app_set, test, choice)
        return self._place_db[key]

    def of_directory(self, directory, app_set):
        """RETURN: callable, 'place_of(test, choice)' -> CPlace of a case of
        'directory', what its build needs launched among its units."""
        def place_of_case(test, choice):
            return with_units_of(
                self.place(directory, app_set, test, choice),
                app_set.app_db.get(test),
                lambda: self.place(directory, app_set, test, None))
        return place_of_case

    def of_handlers(self, directory, app_set, case_iterable):
        """RETURN: callable, 'handler_place_of(role)' -> CPlace of a handler
        of 'directory', whose cases that run are 'case_iterable' of
        (test, choice)."""
        owner     = owner_of(self.decision_db, directory)
        case_list = list(case_iterable)
        return lambda role: handler_place_of(
                                owner, app_set.directory_spec, role,
                                [self.place(directory, app_set, test, choice)
                                 for test, choice in case_list])

    def handler_fault_of(self, directory, app_set):
        """
        RETURN: (str, str), a handler of the absolute 'directory' that no place
                            serves by a fault of the configuration
                            ('configuration_f'), and why: it starts outside
                            what built it (intend/85 law 2); the first;
                None, where there is none.
        """
        if directory not in self._handler_fault_db:
            of_handler = self.of_handlers(directory, app_set, ())
            self._handler_fault_db[directory] = next(
                ((role, place.text) for role in FRAME_ROLE_TUPLE
                                                + HELPER_ROLE_TUPLE
                 if getattr(app_set.directory_spec, role, None)
                 for place in [of_handler(role)] if configuration_f(place)),
                None)
        return self._handler_fault_db[directory]

    def _handler_refusal(self, directory, app_set):
        """RETURN: CPlaceFault, the refusal of a case that would run, for the
        handler of its 'directory' that cannot: a frame that stays out would
        leave a red case that says nothing of why; None, where they can."""
        fault = self.handler_fault_of(directory, app_set) \
                if PLACE_FAULT_REFUSES_F else None
        return None if fault is None else CPlaceFault("%s %s %s: %s" % (
            CONFIGURATION_OPENER,
            shown_path(os.path.relpath(os.path.join(directory, "hwut.conf"),
                                       self.root)), *fault))

    def outside_wish_text(self, directory, app_set, test, choice):
        """RETURN: str, why the case 'test' 'choice' of the absolute
        'directory' is outside the wish; None, where it is not: decided over
        all that it needs, its directory's tools and its own (spec/63
        H-29)."""
        owner = owner_of(self.decision_db, directory)
        return outside_wish_text(
                   tuple((owner.platform_tuple if owner else None) or ())
                   + case_required_tuple(app_set, test, choice),
                   self.defined, self.specified)

    def gate(self, directory, app_set):
        """RETURN: callable, 'admit(test, choice)' -> None, where the case
        runs; the reason, where it does not: a configuration error (a tool
        or a toolbox of its caps that nobody defines), OUTSIDE_WISH,
        or a CNoPlaceText."""
        def admit(test, choice):
            place = self.place(directory, app_set, test, choice)
            #  THE CASES OF ANOTHER HOST ARE ITS PART (spec/50 s.9, U-62):
            #  outside this plan, handed over as one; on the far side every
            #  other case is the near side's -- also one that has no place,
            #  unless it is this host that lacks the tool.
            name = os.path.relpath(os.path.join(directory, test), self.root)
            if self.here == bubble.LOCAL_PLATFORM:
                if place.host != self.here and place.reason is None:
                    self.host_part_db.setdefault(
                        place.host, set()).add((name, choice))
                    #  WHAT A CUT AMONG SEVERAL HOSTS ASKS ('plan/share.py').
                    self.host_box_db[(name, choice)] = (place.name,)
                    self.host_tie_db[os.path.dirname(name)] = getattr(
                        app_set.directory_spec, "dependency", None) or {}
                    return OUTSIDE_WISH
            elif place.host != self.here \
                 or place.reason not in (None, E_NoPlace.PROMISE_BROKEN):
                return OUTSIDE_WISH
            own       = case_required_tuple(app_set, test, choice)
            undefined = undefined_tuple(self.outermost, own)
            if undefined:
                return "%s %s needs the tool %s; %s does not define it" \
                       % (CONFIGURATION_OPENER, shown_path(name),
                          ", ".join("'%s'" % t for t in undefined),
                          TOOLS_CONF_NAME)
            #  A TOOL THAT NO TOOLBOX PROMISES, TOOLS THAT NO SINGLE TOOLBOX
            #  PROMISES TOGETHER (intend/80 F-3): the configuration's.
            if PLACE_FAULT_REFUSES_F and configuration_f(place):
                return CPlaceFault("%s %s %s" % (CONFIGURATION_OPENER,
                                                 shown_path(name),
                                                 place.text))
            if self.outside_wish_text(directory, app_set, test, choice):
                return OUTSIDE_WISH
            return caps_toolbox_refusal(app_set.app_db.get(test), name,
                                        self.defined) \
                   or CNoPlaceText.of(place) \
                   or self._handler_refusal(directory, app_set)
        return admit

    def part_gate(self, in_part_f):
        """RETURN: callable, as 'gate', for the PART of a host: a case --
        (test below the root, choice) -- of which 'in_part_f' says False is
        outside the wish; every other is asked of 'gate'."""
        def gate(directory, app_set):
            admit = self.gate(directory, app_set)

            def admit_of_part(test, choice):
                name = os.path.relpath(os.path.join(directory, test),
                                       self.root)
                if not in_part_f((name, choice)): return OUTSIDE_WISH
                return admit(test, choice)
            return admit_of_part
        return gate

    def _toolbox_of(self, name):
        """RETURN: str, the first toolbox taken that names the tool 'name', or
        that takes others from it; None, where none does."""
        return next((source.toolbox for source in
                     source_list_of(self.defined, self.specified)
                     if name == source.name or name in source.tool_set), None)

    def unit_tuple_of(self, place_iterable):
        """
        RETURN: tuple of Platform, one per tool that must be launched for the
                places 'place_iterable', in the order they are met, each at
                stage UNPREPARED: a LaunchedTool, told which of its tools the
                run asks of it.
        """
        tool_db, asked_db = tool_db_of(self.outermost)[0], {}
        for place in place_iterable:
            for name in place.unit_tuple:
                asked_db.setdefault(name, {})
            for tool, source in place.source_tuple:
                if source in asked_db: asked_db[source][tool] = True
        unit_tuple = tuple(
            unit_of(name, tool_db, asked_db[name], self.outermost,
                    self._toolbox_of(name))
            for name in asked_db)
        self._unit_list += unit_tuple
        return unit_tuple


def lacking_text(entry, file, choice):
    """
    RETURN: str, "'hwut-dev' lacks the tool 'iverilog' (podman exec ... which
            iverilog)" where a tool that the case 'file' 'choice' of the
            directory 'entry' (a CTreePlanEntry), or its build, takes from a
            launched tool is known not to answer in it;
            None, else.
    """
    place_of = getattr(entry, "place_of", None)
    if place_of is None: return None
    unit_iterable = (entry.unit_db or {}).values()
    place = place_after(place_of(file, choice), unit_iterable)
    if place.text is not None: return place.text
    #  WHAT ITS BUILD NEEDS is the application's.
    return place_after(place_of(file, None), unit_iterable).text


def needed_db_of(entry, file, choice):
    """RETURN: dict, launched tool -> tuple of the tools that the case 'file'
    'choice' of the directory 'entry', or its build, takes from it; empty
    where the directory states no places."""
    place_of = getattr(entry, "place_of", None)
    if place_of is None: return {}
    needed_db = {}
    for place in (place_of(file, choice), place_of(file, None)):
        for tool, source in place.source_tuple:
            if source is not None and tool not in needed_db.get(source, ()):
                needed_db[source] = needed_db.get(source, ()) + (tool,)
    return needed_db


def unit_of(name, tool_db, asked_iterable, root, toolbox=None):
    """RETURN: LaunchedTool, the tool 'name' of 'tool_db', of which the held
    tools 'asked_iterable' are asked; 'root' the project's, 'toolbox' the one
    it is taken from."""
    return platforms.LaunchedTool(tool_db[name], root,
                                  asked_tuple=tuple(asked_iterable),
                                  toolbox=toolbox)


def caps_toolbox_refusal(app, name, defined):
    """
    RETURN: str, the configuration error of the test application 'app'
                 ('name' its path) whose 'caps' name a toolbox that nobody
                 defines -- wherever they stand: its header, a 'hwut.conf',
                 'HWUT_ROOT/setup.conf' (plan/50 PF-5c);
            None, where they name none such.

    A BLOCK FOR A TOOLBOX THAT DOES NOT SERVE THE CASE DOES NOT APPLY (ruled
    2026-12-24, D-114 (a)): which one serves it is this machine's, and the
    author may write a block for each.
    """
    known_set = {platforms.LOCAL} | {n for n, _ in defined}
    root_caps = getattr(getattr(app, "root", None), "caps", None)
    place_list = [(named, name, position) for named, (_, position) in sorted(
                      (getattr(app, "carrier_caps_platform_db", None)
                       or {}).items())] \
               + [(named, file, position) for named, (file, position) in sorted(
                      (getattr(root_caps, "platform_position_db", None)
                       or {}).items())]
    for named, file, position in place_list:
        if named in known_set: continue
        return "%s %s:%s: 'caps' names toolbox '%s', which " \
               "nobody defines (known: %s)" \
               % (CONFIGURATION_OPENER, file, position, named,
                  ", ".join(sorted(known_set)))
    return None
