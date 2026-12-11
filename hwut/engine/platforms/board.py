"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE BOARD -- hardware in the loop (spec/50 section 8; LISTS 3.1;
         plan/50 PF-7). hwut is not on the line between a test and its
         board: the test application runs HERE and talks to the board
         itself, through its hub; the flash is a DEPLOY task, here.

    platform = [ { name = "de10", kind = "board", check = "jtagconfig",
                   tools = ["quartus"] } ]

    step        what                                    fails as
    check       the entry's 'check' command, exit 0     NOT AVAILABLE
    setup       the entry's 'setup' command, if any;    NOT PROVIDED
                the board's tools are this machine's,
                probed here (D-12)
    launch      the entry's 'launch' command, if any    NOT LAUNCHABLE
    shutdown    the entry's 'shutdown' command, if any  NOT TERMINABLE
    teardown    the entry's 'teardown' command, if any  NOT REMOVABLE

The commands are the scripts every kind takes ('platform.py'); a board
has no step of its own, and must state 'check'.

ONE BOARD, ONE JOB ('job_n'): while it is flashed or a test talks to it,
nothing else of that board runs. A test of the board holds the board's
job AND one job of 'local' -- the communication (U-57).

NOT FUNCTIONAL cannot be seen: hwut has no wire to the board; a test that
no longer reaches it fails by itself (exit 77, EXECUTION FAILED).

A command runs through this machine's shell, in the project's root; its
output goes to 'TMP/platform-<name>.log' where it fails, its last line
the remedy.
______________________________________________________________________________
"""
from .platform import Platform, STEP_KEY_TUPLE

KEY_TUPLE = STEP_KEY_TUPLE


class Board(Platform):
    """A board: one job; its steps the commands its entry states."""
    KIND      = "board"
    KEY_TUPLE = KEY_TUPLE

    @classmethod
    def entry_faults(cls, name, spec):
        """
        RETURN: tuple of (str, str), one (key, text) per fault of a 'board'
                entry's own keys: a key not in 'KEY_TUPLE', a value that is
                no string or is empty, 'check' missing -- a board must say
                how hwut sees that it is there (D-2). Empty, where the entry
                reads.
        """
        fault_list = [(key, "platform '%s': key '%s' is not a 'board' key "
                            "-- %s" % (name, key, ", ".join(KEY_TUPLE)))
                      for key in spec
                      if key not in ("name", "kind") and key not in KEY_TUPLE]
        fault_list += cls.script_faults(name, spec)
        if "check" not in spec:
            fault_list.append(("kind", "platform '%s': key 'check' missing -- "
                                       "a 'board' says by a command whether "
                                       "it is there (e.g. 'jtagconfig')"
                                       % name))
        return tuple(fault_list)

    def job_n(self):
        """RETURN: int, 1 -- one board, one job."""
        return 1
