"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE PLACES OF ONE PLAY ('hwut.play'): where the cases of a directory
         and its handlers take their tools from, by the same modules as the
         run ('engine/orchestrator/run/case_place.py', 'plan/place.py'). What
         must be launched for them is launched once, for all the cases of the
         play, and shut down at its end.

    places = CPlayPlaces(directory, decision, app_set, write)
    try:
        places.launch([(file, choice), ...])
        places.no_place_line_list(file, choice)     empty: it plays
    finally:
        places.shut()
______________________________________________________________________________
"""
import os
import shlex

from hwut.auxiliary.shown_path import shown_path
from ....engine.operations.run.core                 import application_argv
from ....engine.orchestrator.exploration.tools_conf import HERE
from ....engine.orchestrator.plan.need              import built_f
from ....engine.orchestrator.plan.place             import (CPlace, configuration_f,
                                                           place_after)
from ....engine.orchestrator.run                    import directory_script
from ....engine.orchestrator.run.case_place         import CCasePlaces
from ....engine.orchestrator.run.tool_word          import CToolWords
from ....engine.platforms                           import LOCAL


class CPlayPlaces:
    """The places of the cases of 'directory', decided as 'decision' (None: no
    root bounds it, everything runs here). 'write' takes a line."""

    def __init__(self, directory, decision, app_set, write):
        self.directory = os.path.abspath(str(directory))
        self.app_set   = app_set
        self.write     = write
        self._unit_db  = {}            # name -> Platform, launched
        self._down_db  = {}            # name -> (Platform, CStepResult): not
        self._places   = None
        self._handler_place_of = None
        if decision is not None:
            self._places = CCasePlaces(
                self.directory, decision.root, decision.defined_tuple,
                decision.specified_set, {self.directory: decision},
                decision.here)
        self.words = CToolWords(self.directory, self.place,
                                self._place_of_handler)

    def place(self, test, choice):
        """RETURN: CPlace of the case 'test' 'choice' -- choice None: of the
        application -- by the definitions."""
        if self._places is None: return CPlace(LOCAL)
        return self._places.place(self.directory, self.app_set, test, choice)

    def _place_of_handler(self, role):
        """RETURN: CPlace of the directory's handler 'role'; None before
        'launch' and where no root bounds the directory."""
        return None if self._handler_place_of is None \
               else self._handler_place_of(role)

    def launch(self, case_iterable):
        """RETURN: None. What the cases 'case_iterable', of (test, choice),
        their builds and the handlers need launched is set up and launched. One
        that fails is remembered: 'no_place_line_list' says it."""
        if self._places is None: return
        case_list = list(case_iterable)
        of_case   = self._places.of_directory(self.directory, self.app_set)
        self._handler_place_of = self._places.of_handlers(
                                 self.directory, self.app_set, case_list)
        place_list = [of_case(test, choice) for test, choice in case_list] \
                     + [self.place(test, None) for test, _ in case_list
                        if self._built_f(test)] \
                     + [self._handler_place_of(role)
                        for role in directory_script.FRAME_ROLE_TUPLE
                                    + directory_script.HELPER_ROLE_TUPLE
                        if getattr(self.app_set.directory_spec, role, None)]
        for unit in self._places.unit_tuple_of(
                        place for place in place_list if place.reason is None):
            #  A PLACE INSIDE ONE THAT DOES NOT STAND is not asked: the outer
            #  one comes first in 'unit_tuple', and is what is said.
            if any(outer in self._down_db
                   for outer in unit.tool.outer_tuple): continue
            started = unit.provided(self.write)
            if started.good_f: started = unit.launch()
            if started.good_f:
                #  A PLAY ASKS BEFORE IT PLAYS: a few cases, a few calls,
                #  and "lacks the tool" beats an output that nobody can
                #  read. A run asks where a case ends red (spec/63 D-61).
                unit.asked()
                self._unit_db[unit.name] = unit
            else:
                self._down_db[unit.name] = (unit, started)

    def _built_f(self, test):
        """RETURN: bool, True where 'test' is built: then the place of its
        application counts, the build is there."""
        return built_f(self.app_set.app_db.get(test))

    def outside_wish_text(self, test, choice):
        """RETURN: str, why the case is outside the wish; None, where it is
        not."""
        return None if self._places is None else \
               self._places.outside_wish_text(self.directory, self.app_set,
                                              test, choice)

    def no_place_line_list(self, test, choice):
        """RETURN: list of str, why the case plays nowhere, for a reader;
        empty where it plays."""
        if self._places is None: return []
        name  = test if choice is None else "%s %s" % (test, choice)
        whole = self._places.of_directory(self.directory,
                                          self.app_set)(test, choice)
        for unit_name in whole.unit_tuple + whole.frame_unit_tuple:
            if unit_name not in self._down_db: continue
            unit, started = self._down_db[unit_name]
            text = place_after(whole, (unit,), started).text
            return ["ERROR: %s" % text] \
                   + (["       See %s" % shown_path(started.log_path)]
                      if started.log_path else [])
        for who, place in ((name, whole),) \
                + (((name, self.place(test, None)),)
                   if self._built_f(test) else ()) \
                + tuple(("hwut.conf %s" % role, place) for role, place
                        in self._places.preparing_tuple(self.directory,
                                                        self.app_set)):
            after = place_after(place, self._unit_db.values())
            if after.reason is None: continue
            head, _, remedy = after.text.partition(" => ")
            return ["%s: %s -- %s"
                    % ("REFUSED" if configuration_f(after)
                       else "ERROR", who, head)] \
                   + (["       => %s" % remedy] if remedy else [])
        fault = self._places.handler_fault_of(self.directory, self.app_set)
        if fault is None: return []
        head, _, remedy = fault[1].partition(" => ")
        return ["REFUSED: hwut.conf %s -- %s" % (fault[0], head),
                "       => %s" % remedy]

    def shown_line_list(self, configuration, test, choice):
        """RETURN: list of str, per tool of the case the source it is taken
        from, then the call as it runs (spec/63 H-39); empty where it needs no
        tool."""
        place = self.place(test, choice)
        if not place.source_tuple: return []
        width = max(len(tool) for tool, _ in place.source_tuple)
        return ["%-*s  from %s" % (width, tool,
                                   "this host" if source == HERE
                                   else "'%s'" % source)
                for tool, source in place.source_tuple] \
               + ["$ %s" % shlex.join(application_argv(configuration,
                                                       choice))]

    def shut(self):
        """RETURN: None. What was launched is shut down; a failure is said as
        a NOTE."""
        #  A PLACE INSIDE ANOTHER goes before the one it stands on.
        for unit in reversed(self._unit_db.values()):
            ended = unit.ended()
            if not ended.good_f:
                self.write("NOTE  tool '%s': %s -- %s"
                           % (unit.name, ended.failure.value, ended.remedy))
        self._unit_db = {}
