"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE TOOLS OF THE TARGETS OF ONE 'hwut.execute' (intend/85 S-1): what
         '%{call.<tool>}' in a target stands for, by the same modules as in a
         case ('plan/place.py', 'exploration/tools_conf.py'), and what must be
         launched for it -- once for all directories, shut down at the end.

    places = CTargetPlaces(wish, write)
    try:
        places.settled(directory, chain)     (values, None) | (None, why not)
        places.down_text(directory)          None: it stands; launched here
    finally:
        places.shut()

A TARGET STATES NO 'tools:'. The tools that its calls name are what it needs,
beside those of its directory; ONE TOOLBOX serves them all, as it serves a
case. A target that names no tool needs nothing: no root is asked for.

'settled' starts nothing. It belongs to phase one of 'hwut.execute', where a
refusal costs no execution.
______________________________________________________________________________
"""
import os

from ....auxiliary.hwucon_facade                    import (CValues, call_text,
                                                            tool_path_of)
from ....engine.orchestrator.exploration            import variables
from ....engine.orchestrator.exploration.task_list  import SelectionError
from ....engine.orchestrator.exploration.tools_conf import (call_word_db,
                                                            tool_db_of)
from ....engine.orchestrator.exploration.tree_explorer import RootConfMissing
from ....engine.orchestrator.plan.bubble            import governing_decision
from ....engine.orchestrator.plan.need              import line_text_of
from ....engine.orchestrator.plan.place             import place_of_tools
from ....engine.orchestrator.run.case_place         import unit_of
from ....engine.platforms                           import run_word


class CTargetPlaces:
    """The places of the targets of one 'hwut.execute', whose command line
    was read as 'wish'. 'write' takes a line: what a setup says while it takes
    long, a shutdown that failed."""

    def __init__(self, wish, write):
        self.wish      = wish
        self.write     = write
        self._place_db = {}            # directory -> (project's root, CPlace)
        self._unit_db  = {}            # tool -> (Platform, why it is down)

    def settled(self, directory, chain):
        """
        RETURN: (CValues, None), what the names in the calls 'chain' of a
                target of 'directory' stand for; (None, None), where the calls
                name none;
                (None, str), why they cannot be made whole, else.
        """
        call_list = [line_text_of(call) for call in chain]
        name_list = [name for call in call_list
                     for name, _ in call.name_tuple()]
        if not name_list: return None, None
        shown      = [call_text(call.raw) for call in call_list
                      if tool_path_of(call.raw) is not None]
        directory  = os.path.abspath(directory)
        tool_tuple = tuple(dict.fromkeys(
                         variables.called(name) or name.partition(".")[2]
                         for name in name_list))
        try:
            decision = governing_decision(directory, self.wish)
        except RootConfMissing:
            return None, "'%s': no 'HWUT_ROOT/setup.conf' stands at or " \
                         "above the directory" \
                         % (shown[0] if shown else "%%{%s}" % name_list[0])
        except SelectionError as refusal:
            return None, " ".join(str(refusal).split())
        tool_db = tool_db_of(decision.root)[0]
        for call in call_list:
            said = variables.case_fault_text(call, False, set(tool_tuple),
                                             tool_db)
            if said is not None: return None, said
        place = place_of_tools(decision, tool_tuple)
        if place.reason is not None: return None, place.text
        self._place_db[directory] = decision.root, place
        call_db, probe_db = call_word_db(
            tool_db, place.source_tuple,
            CValues(root=decision.root, directory=directory, run=run_word()))
        return CValues(call_db=call_db, probe_db=probe_db), None

    def down_text(self, directory):
        """
        RETURN: None, everything that the settled target of 'directory' needs
                      launched stands -- launched by this call, where it was
                      not yet;
                str,  the tool that did not start, and why, else.
        """
        root, place = self._place_db.get(os.path.abspath(directory),
                                         (None, None))
        if place is None: return None
        for name in place.unit_tuple:
            if name not in self._unit_db:
                self._unit_db[name] = self._launched(name, root, place)
            down = self._unit_db[name][1]
            if down is not None: return "'%s' did not start: %s" % (name, down)
        return None

    def _launched(self, name, root, place):
        """RETURN: (Platform, str), the tool 'name' set up and launched, and
        why it does not stand; None, where it does."""
        unit    = unit_of(name, tool_db_of(root)[0],
                          [tool for tool, source in place.source_tuple
                           if source == name], root, place.name)
        started = unit.provided(self.write)
        if started.good_f: started = unit.launch()
        return unit, None if started.good_f else started.remedy

    def shut(self):
        """RETURN: None. What was launched is shut down; a failure is said as
        a NOTE."""
        #  A PLACE INSIDE ANOTHER goes before the one it stands on.
        for name, (unit, down) in reversed(self._unit_db.items()):
            if down is not None: continue
            ended = unit.ended()
            if not ended.good_f:
                self.write("NOTE  tool '%s': %s -- %s"
                           % (name, ended.failure.value, ended.remedy))
        self._unit_db = {}
