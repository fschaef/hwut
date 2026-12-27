"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHAT HWUCON OFFERS A PROGRAM. The names below are the contract;
         whoever uses HWUCON takes them from here, the package, and from no
         module inside it. A name that is not listed may change without a
         word.

         hwut takes twelve of them, through its one door
         'hwut/auxiliary/hwucon_facade.py'. The page 'TEST/test-contract.py'
         holds the list and holds hwut to it: a name hwut needs cannot go
         unnoticed, and hwut cannot reach past the list.

    reading     parse, source_lines, read_text, SourceLine
    the tree    ObjectNode, Entry, ScalarNode, ListNode, Position
    its keys    key_text, key_place, path_written
    givens      givens, symbol_table
    a value     as_unsigned64
______________________________________________________________________________
"""
from .parser import (parse, source_lines, read_text, SourceLine,
                     ObjectNode, Entry, ScalarNode, ListNode, Position,
                     key_text, key_place, path_written,
                     givens, symbol_table,
                     as_unsigned64)

__all__ = ["parse", "source_lines", "read_text", "SourceLine",
           "ObjectNode", "Entry", "ScalarNode", "ListNode", "Position",
           "key_text", "key_place", "path_written",
           "givens", "symbol_table",
           "as_unsigned64"]
