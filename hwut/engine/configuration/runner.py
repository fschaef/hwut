"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE CONFIGURATION OF THE RUNNER -- every parameter, its default, and
         what it means (exploration R-38..R-41, ruled 2026-12-01: one file
         per module in 'engine/configuration/'). Owner: 'engine/orchestrator/run'.
______________________________________________________________________________
"""
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class ConfigRunner:
    """HOW A TEST APPLICATION IS CALLED, and what its streams mean. Each
    field's explanation is its 'doc' metadata."""
    interactive_f:    bool = field(default=False, metadata={"doc":
        "the application serves a SESSION: choices driven over stdin, "
        "several per call, no restart per choice (R-46); False: one "
        "call per choice"})
    stderr_ignored_f: bool = field(default=False, metadata={"doc":
        "the test writes to stderr on purpose ('tolerance { "
        "stderr_ignored: true }', services E-136); False: a word there "
        "is an error"})
    output:           tuple = field(default=("<stdout>",), metadata={"doc":
        "WHAT THE TEST PRODUCES, the subjects in order (todo-1): "
        "'<stdout>' names the one channel, every other entry is a FILE "
        "read after the run and then removed; stderr is never here "
        "(E-5)"})
    exit_status:      object = field(default=0, metadata={"doc":
        "the exit status the test means (F-11): another one fails the "
        "case 'exit-status'; \"any\" accepts every status; none is "
        "reserved"})
    execute:          str | None = field(default=None, metadata={"doc":
        "the call itself, stated verbatim (R-68); None: the "
        "interpreter-derived call, the choice's name appended. Nothing "
        "is appended to a stated call; '%' in it is the source file's "
        "stem (intend/66)"})
