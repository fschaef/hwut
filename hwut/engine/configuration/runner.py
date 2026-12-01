"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE CONFIGURATION OF THE RUNNER -- every parameter, its default, and
         what it means (exploration R-38..R-41, ruled 2026-12-01: one file
         per module in 'engine/configuration/'). Owner: 'engine/orchestrator/run'.
______________________________________________________________________________
"""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ConfigRunner:
    """HOW A TEST APPLICATION IS CALLED, and what its streams mean.

    interactive_f     the application serves a SESSION: choices driven
                      over stdin, several per call, no restart per choice
                      (R-46); False: one call per choice.
    stderr_ignored_f  the test writes to stderr on purpose ('tolerance {
                      stderr_ignored = true }', services E-136); False: a
                      word there is an error.
    output            WHAT THE TEST PRODUCES (todo-1): the subjects in
                      order. '<stdout>' names the one channel; every other
                      entry is a FILE, read after the run has ended and
                      then removed. stderr is NEVER here (E-5).
    execute           the call itself, stated verbatim (R-68); None: the
                      interpreter-derived call. '$file', '$choice' and
                      '$filestem' expand at the call; '$choice' expands
                      empty for the choice-less call."""
    interactive_f:    bool = False
    stderr_ignored_f: bool = False
    output:           tuple = ("<stdout>",)
    execute:          str | None = None
