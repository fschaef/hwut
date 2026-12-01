"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE CONFIGURATION OF THE PLAN (bubble decision) -- every parameter, its default, and
         what it means (exploration R-38..R-41, ruled 2026-12-01: one file
         per module in 'engine/configuration/'). Owner: 'engine/orchestrator/plan/bubble.py' ('case_refusal').
______________________________________________________________________________
"""
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class ConfigRequires:
    """WHAT ONE TEST NEEDS beyond its directory (intend/26 o-59). Each
    field's explanation is its 'doc' metadata."""
    tool_tuple: tuple | None = field(default=None, metadata={"doc":
        "the tools the case requires of its platform; None: none -- the "
        "case runs where its bubble runs"})
