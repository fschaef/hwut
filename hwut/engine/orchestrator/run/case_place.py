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
where these have them (intend/63 H-41).
______________________________________________________________________________
"""
import os

from hwut.auxiliary.shown_path   import shown_path

from ..exploration.tools_conf    import TOOLS_CONF_NAME, tool_db_of
from ..plan.bubble               import (CONFIGURATION_OPENER,
                                         case_required_tuple,
                                         outside_wish_text, owner_of,
                                         platform_of, undefined_tuple)
from ..plan.determine            import OUTSIDE_WISH
from ..plan.place                import (CNoPlaceText, handler_place_of,
                                         place_of, with_units_of)
from ..plan.toolbox              import lacking_of, source_list_of
from ...                         import platforms


class CCasePlaces:
    """Where the cases of a run below 'root' run. 'outermost' is the
    project's root, 'defined' and 'specified' its toolboxes and those taken,
    'decision_db' the directories entered; 'host_self' is the name of this
    host where it serves the part of another run, None else."""

    def __init__(self, root, outermost, defined, specified, decision_db,
                 host_self=None):
        self.root         = os.path.abspath(root)
        self.outermost    = outermost
        self.defined      = tuple(defined)
        self.specified    = specified
        self.decision_db  = decision_db
        self.host_self    = host_self
        self.host_part_db = {}         # remote host -> set of its tests
        self._host_set    = {name for name, spec in self.defined
                             if platforms.host_f(spec)}
        self._place_db    = {}         # (directory, test, choice, what is
                                       # silent) -> CPlace
        self._unit_list   = []         # what was made to be launched

    def _silent_set(self):
        """RETURN: frozenset of (tool, source), what did not answer in a tool
        that was launched for these places; empty before the launch."""
        return frozenset((tool, unit.name) for unit in self._unit_list
                         for tool in getattr(unit, "lacking_db", None) or ())

    def place(self, directory, app_set, test, choice):
        """
        RETURN: CPlace of the case 'test' 'choice' of the absolute
                'directory'; choice None: of the application itself. Asked
                again once its tools are launched: WHAT DOES NOT ANSWER IS NO
                SOURCE (intend/63 H-42), the case goes to the next one that
                has the tool, where nothing more must be launched for it; its
                place of before, else -- 'place_after' says what is missing.
        """
        def found(silent_set):
            """RETURN: CPlace, where 'silent_set' is no source."""
            key = (directory, test, choice, silent_set)
            if key not in self._place_db:
                self._place_db[key] = place_of(
                    owner_of(self.decision_db, directory), app_set, test,
                    choice, silent_set)
            return self._place_db[key]

        before, silent_set = found(frozenset()), self._silent_set()
        if not silent_set: return before
        after = found(silent_set)
        return after if after.reason is None \
                        and set(after.unit_tuple) <= set(before.unit_tuple) \
               else before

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
                                 for test, choice in case_list],
                                self._silent_set())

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
            #  THE CASES OF A REMOTE HOST ARE ITS PART (spec/50 s.9, U-62):
            #  outside the near side's plan, handed over as one; on the far
            #  side every other case is the near side's.
            name = os.path.relpath(os.path.join(directory, test), self.root)
            if self.host_self is None and place.name in self._host_set:
                self.host_part_db.setdefault(place.name, set()).add(name)
                return OUTSIDE_WISH
            if self.host_self is not None and place.name != self.host_self:
                return OUTSIDE_WISH
            own       = case_required_tuple(app_set, test, choice)
            undefined = undefined_tuple(self.outermost, own)
            if undefined:
                return "%s %s needs the tool %s; %s does not define it" \
                       % (CONFIGURATION_OPENER, shown_path(name),
                          ", ".join("'%s'" % t for t in undefined),
                          TOOLS_CONF_NAME)
            if self.outside_wish_text(directory, app_set, test, choice):
                return OUTSIDE_WISH
            return caps_toolbox_refusal(app_set.app_db.get(test), name,
                                        self.defined) \
                   or CNoPlaceText.of(place)
        return admit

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
                run asks of it; the platform of a board.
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
            if name in tool_db else
            platform_of(self.defined, name, self.outermost)
            for name in asked_db)
        self._unit_list += unit_tuple
        return unit_tuple


def unit_of(name, tool_db, asked_iterable, root, toolbox=None):
    """RETURN: LaunchedTool, the tool 'name' of 'tool_db', of which the held
    tools 'asked_iterable' are asked; 'root' the project's, 'toolbox' the one
    it is taken from."""
    return platforms.LaunchedTool(tool_db[name], root,
                                  lacking_of=lambda: lacking_of(name, root),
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
