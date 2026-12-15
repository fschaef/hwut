"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE HOCON PARSER OF THE PYTHON PORT -- hwut's own, offered to test
         authors (ruled 2026-12-14).

The parser stands in 'hwut/auxiliary/hwut_hocon.py', where hwut reads its
own configuration with it. This module IS that module: it is reached by
the PACKAGE NAME, not by a path, so a moved directory cannot silently
bind another copy -- a wrong installation fails loudly at the import.

    from hwut.support.test_writing.python import hwut_hocon
    document, fault_list = hwut_hocon.parse(line_list, "x.conf")

The one module object stands under both names: a 'ScalarNode' made by one
is a 'ScalarNode' to the other.
______________________________________________________________________________
"""
import sys

from hwut.auxiliary import hwut_hocon as _parser

sys.modules[__name__] = _parser
