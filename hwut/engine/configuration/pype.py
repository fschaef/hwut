"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE CONFIGURATION OF THE CANONICALISATION (pype) -- every parameter, its default, and
         what it means (exploration R-38..R-41, ruled 2026-12-01: one file
         per module in 'engine/configuration/'). Owner: 'services/lib/pype'.
______________________________________________________________________________
"""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ConfigCanonicalise:
    """THE CANONICALISATION of a test's stream before it is compared.

    pype        the pype file the stream passes through; None: no
                canonicalisation -- the stream stands as it came."""
    pype: str | None = None
