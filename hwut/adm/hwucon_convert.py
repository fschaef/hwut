"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwucon/convert.py' FOR HWUT'S OWN FILES: it rewrites HWUCON texts
         written before the rulings of 2026-12-19, and finds them also in
         the '@hwut' headers of tests, as the exploration finds them.

    python3 adm/hwucon_convert.py [--check] <file or directory> ...

What is rewritten, and when a file is left alone: 'hwucon/convert.py'.

A HELPER OF THE MIGRATION, with no life beyond it: once no text of the old
spelling is left, this file goes.
______________________________________________________________________________
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
                   os.path.abspath(__file__)))))
from hwut.hwucon                          import convert           # noqa: E402
from hwut.engine.orchestrator.exploration import source_file_detector, \
                                                 unwrapper         # noqa: E402


def header_lines(text):
    """
    RETURN: list[SourceLine], the lines of the '@hwut' header of 'text', as
            hwut reads them.
            None, the text holds no such header.
    """
    if "@hwut" not in text: return None
    region = source_file_detector.detect(text)
    if region is None:      return None
    return unwrapper.unwrap(text, region)


if __name__ == "__main__":
    sys.exit(convert.main(sys.argv[1:], embedded_lines=header_lines))
