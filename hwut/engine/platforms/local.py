"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'local' -- the machine this hwut runs on (ruling 16). A platform
         like every other (ruled 2026-12-10, run O-57): no step of its own,
         always there; its entry may state the step scripts every kind
         takes ('platform.py') -- run here, in the project's root. Empty,
         as by default, every step passes and nothing is planned for it.

    platform = [ { name = "local", setup = "make -C tools",
                   tools = ["gcc"] } ]
______________________________________________________________________________
"""
from .platform import Platform, STEP_KEY_TUPLE


class Local(Platform):
    """The reserved platform: no kind, its steps its entry's scripts."""
    KIND      = None
    KEY_TUPLE = STEP_KEY_TUPLE

    @classmethod
    def entry_faults(cls, name, spec):
        """
        RETURN: tuple of (str, str), one (key, text) per fault of the
                'local' entry's own keys: a key that is no step script
                ('kind' included: 'local' is no kind), a script that is no
                non-empty string. Empty, where the entry reads.
        """
        return tuple([(key, "platform 'local': key '%s' is not a 'local' "
                            "key -- %s" % (key, ", ".join(STEP_KEY_TUPLE)))
                      for key in spec
                      if key != "name" and key not in STEP_KEY_TUPLE]
                     + cls.script_faults(name, spec))

    def is_ready(self):
        """RETURN: (True, ""), always: the local machine is where we are."""
        return (True, "")
