"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE CONFIGURATION OF THE FEATURE RELATION -- every parameter, its default, and
         what it means (exploration R-38..R-41, ruled 2026-12-01: one file
         per module in 'engine/configuration/'). Owner: 'engine/orchestrator/exploration/feature_relation.py'.
______________________________________________________________________________
"""
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class ConfigFeatures:
    """WHICH FEATURES A TEST RUN PROVES. Each field's explanation is its
    'doc' metadata."""
    feature_name_tuple: tuple | None = field(default=None, metadata={"doc":
        "the ids of 'HWUT_ROOT/requirement_db.csv' the run links (spec/47); "
        "None: the run links to no requirement"})
