"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE CONFIGURATION OF THE DEPLOY -- every parameter, its default, and
         what it means (exploration R-38..R-41, ruled 2026-12-01: one file
         per module in 'engine/configuration/'). Owner: 'engine/operations/deploy_action.py'.
______________________________________________________________________________
"""
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class ConfigDeploy:
    """THE DEPLOY onto the platform a test reaches (intend/26 o-40, o-41).
    Each field's explanation is its 'doc' metadata."""
    flash: str | None = field(default=None, metadata={"doc":
        "the call that puts the built application where it runs; None: "
        "nothing is deployed -- the test reaches what it tests without"})
