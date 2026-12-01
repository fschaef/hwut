"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE CONFIGURATION OF THE CANONICALISATION (pype) -- every parameter, its default, and
         what it means (exploration R-38..R-41, ruled 2026-12-01: one file
         per module in 'engine/configuration/'). Owner: 'services/lib/pype'.
______________________________________________________________________________
"""
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class ConfigCanonicalise:
    """THE CANONICALISATION of a test's stream before it is compared.
    Each field's explanation is its 'doc' metadata."""
    pype: str | None = field(default=None, metadata={"doc":
        "the pype file the stream passes through; None: no "
        "canonicalisation -- the stream stands as it came"})
