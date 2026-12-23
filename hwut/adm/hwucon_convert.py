"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwucon/convert.py' FOR HWUT'S OWN FILES: it rewrites HWUCON texts
         written before the rulings of 2026-12-19, and finds them also in
         the '@hwut' headers of tests, as the exploration finds them.

    python3 adm/hwucon_convert.py [--check] <file or directory> ...

What is rewritten, and when a file is left alone: 'hwucon/convert.py'.

THE ONE MODULE BESIDE 'auxiliary/hwucon_facade.py' THAT TAKES FROM THE
PARSER: 'convert.py' puts its edits back by 'SourceLine's (Frank-Rene,
2026-12-23).

A HELPER OF THE MIGRATION, with no life beyond it: once no text of the old
spelling is left, this file goes.
______________________________________________________________________________
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
                   os.path.abspath(__file__)))))
from hwut.hwucon                          import convert           # noqa: E402
from hwut.hwucon.parser                   import SourceLine        # noqa: E402
from hwut.auxiliary.hwucon_facade import extract_hwucon_code         # noqa: E402


def header_lines(text):
    """
    RETURN: list[SourceLine], the lines of the '@hwut' header of 'text', as
            hwut reads them.
            None, the text holds no such header.
    """
    if "@hwut" not in text: return None
    extract = extract_hwucon_code(text)
    if extract is None:     return None
    return [SourceLine(*line) for line in extract.line_list()]


if __name__ == "__main__":
    sys.exit(convert.main(sys.argv[1:], embedded_lines=header_lines))
