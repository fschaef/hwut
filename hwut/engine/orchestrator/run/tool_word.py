"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHAT '%{call.<tool>}' AND '%{probe.<tool>}' STAND FOR IN ONE CASE.

    tools.conf  --->  CToolWords(directory)  --->  'test_configuration_of'
                      .of_application(test)        'directory_script.run'
                      .of_handler(role)

One per directory, for 'hwut.run' and 'hwut.play' alike. 'tools.conf' is read
once, and only where somebody asks.
______________________________________________________________________________
"""
import os

from ....auxiliary.hwucon_facade import CValues
from ...platforms               import run_word
from ..exploration.tools_conf    import HERE, call_word_db, tool_db_of
from ..exploration.tree_explorer import (RootConfMissing,
                                         outermost_root_directory)


class CToolWords:
    """The words of the tools for the cases and handlers of one directory."""

    def __init__(self, directory, place_of=None, handler_place_of=None):
        """
        RETURN: CToolWords of 'directory'. 'place_of(test, choice)' and
                'handler_place_of(role)' answer the CPlace of a case and of a
                handler ('case_place.py'); None: every tool is taken from the
                host itself.
        """
        self.directory         = os.path.abspath(str(directory))
        self._place_of         = place_of
        self._handler_place_of = handler_place_of
        self._found            = None         # (root, tool_db)

    def _definitions(self):
        """RETURN: (str, dict), the project's root and its tools; (None, {})
        where no root bounds the directory."""
        if self._found is None:
            try:                    root = outermost_root_directory(
                                                              self.directory)
            except RootConfMissing: root = None
            self._found = (root, {} if root is None else tool_db_of(root)[0])
        return self._found

    def of(self, source_tuple=None, directory=None):
        """
        RETURN: (dict, dict), as 'tools_conf.call_word_db': the words of the
                calls and of the probes of the tools of 'source_tuple', each
                (tool, source); None: every tool, from the host itself.
                'directory' is where the call is made; None: in the test
                directory.
        """
        root, tool_db = self._definitions()
        if source_tuple is None:
            source_tuple = tuple((name, HERE) for name in tool_db)
        return call_word_db(tool_db, source_tuple,
                            CValues(root=root,
                                    directory=str(directory
                                                  or self.directory),
                                    run=run_word()))

    def of_application(self, test):
        """
        RETURN: (callable, callable), what 'adapter.test_configuration_of'
                asks per choice of the application 'test', None for the
                application itself: the toolbox it takes its tools from; the
                words of its tools, as 'of', for a call made in the directory
                it is told, else in the test directory.
        """
        if self._place_of is None:
            return None, lambda _choice, directory=None: \
                                                self.of(directory=directory)
        return (lambda choice: self._place_of(test, choice).name,
                lambda choice, directory=None: self.of(
                                   self._place_of(test, choice).source_tuple,
                                   directory))

    def of_handler(self, role):
        """RETURN: (CValues, str), what the calls of the handler 'role' of the
        directory stand for; why it cannot run, None where it can."""
        place = None if self._handler_place_of is None \
                else self._handler_place_of(role)
        call_db, probe_db = self.of(None if place is None
                                    else place.source_tuple)
        return (CValues(call_db=call_db, probe_db=probe_db),
                None if place is None else place.text)
