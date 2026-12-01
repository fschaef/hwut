"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE CONFIGURATION OF THE RESULT STORE (bookkeeper) -- every parameter, its default, and
         what it means (exploration R-38..R-41, ruled 2026-12-01: one file
         per module in 'engine/configuration/'). Owner: 'engine/bookkeeper'.
______________________________________________________________________________
"""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ConfigStore:
    """HOW THE STORE KEEPS a test's nominals.

    same_nominal_f   all choices of one file share ONE nominal file: a
                     storage economy (R-45); False: one per choice."""
    same_nominal_f: bool = False
