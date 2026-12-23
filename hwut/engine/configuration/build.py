"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE CONFIGURATION OF THE BUILD -- every parameter, its default, and
         what it means (exploration R-38..R-41, ruled 2026-12-01: one file
         per module in 'engine/configuration/'). Read through 'exploration/relation.py'.
______________________________________________________________________________
"""
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class ConfigBuild:
    """THE BUILD of a test application. Each field's explanation is its
    'doc' metadata."""
    framework: str | None = field(default=None, metadata={"doc":
        "the build system's call ('make', 'cmake', ...); None: nothing "
        "is built -- the source file is the test application"})
    target:    str | None = field(default=None, metadata={"doc":
        "what the build makes and the run calls, '%' the source file's "
        "stem (R-74); stated wherever 'framework' is (intend/66)"})
