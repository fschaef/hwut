#! /usr/bin/env python3
#
# @hwut {
#     title      = "Tolerance PatternFinder"
#     choices {
#         aggressive   { features = ["engine.compare.reading.lexing", "engine.compare.reading.overlapping_patterns"] }
#         do           { features = ["engine.compare.reading.lexing"] }
#         dot          { features = ["engine.compare.reading.number_dot"] }
#         dotted       { features = ["engine.compare.reading.number_dot"] }
#         setup        { features = ["engine.compare.reading.tolerance_table", "engine.compare.reading.pattern_order", "engine.compare.reading.slash_is_pattern"] }
#         tolerance_id { features = ["engine.compare.reading.tolerance_table"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
____________________________________________________________________________

PURPOSE:  PatternFinder -- identfiying tolerance pattern in text lines.

CHOICES:  setup, tolerance_id, do, aggressive, dot, dotted;

The 'PatternFinder' searches patterns in a line of text and produces
'LineElement'-s. Each line element corresponds to an identified pattern
and the *lexeme* that is matching.

                 PatternFinder.do(string)


setup:

   setup the tolerance table in the PatterFinder according to configuration
   settings.

tolerance_id:

   verify that each pattern is associated with the correct tolerance_id.

do:
    sample runs of 'PatterFinder.do()', i.e. running the complete pattern
    finding process.
______________________________________________________________________________
"""
from dataclasses import replace
import sys

from   config import HwutRunner # noqa F401

from hwut.engine.configuration.compare import ConfigurationPatternFinder
from hwut.engine.compare.reading.pattern_finder import PatternFinder
from hwut.engine.compare.reading.line_element import E_ToleranceId


if "--hwut-info" in sys.argv:
    print("Tolerance PatternFinder;")
    print("CHOICES: setup, tolerance_id, do, aggressive, dot, dotted;")
    sys.exit()


def empty_config():
    config = ConfigurationPatternFinder()
    config = replace(config, analogy_f=False)
    config = replace(config, whitespace_f=False)
    config = replace(config, numeric_tolerance_ratio=0)
    config = replace(config, equivalent_pattern_list=[])
    return config

def show(pattern_finder):
    print()
    print("size: %i;" % len(pattern_finder.table))
    for tolerance in pattern_finder.table:
        if tolerance.pattern is None: pattern = "None"
        else:                         pattern = tolerance.pattern.pattern
        print("%s -> %s" % (pattern, tolerance.id.name))

if "setup" in sys.argv:
    # Test whether the setting of configuration flags
    # triggers the correct tolerance setup.

    show(PatternFinder(empty_config()))

    config = empty_config()
    config = replace(config, analogy_f=True)
    show(PatternFinder(config))

    config = empty_config()
    config = replace(config, whitespace_f=True)
    show(PatternFinder(config))

    #  NO SLASH SWITCH (C-18): '/' and '\\' by an 'eq_pattern'.
    config = empty_config()
    config = replace(config, equivalent_pattern_list=[r"[\\/]+"])
    show(PatternFinder(config))

    config = empty_config()
    config = replace(config, numeric_tolerance_ratio=True)
    show(PatternFinder(config))

    config = empty_config()
    config = replace(config, equivalent_pattern_list=[ "hallo", "welt" ])
    show(PatternFinder(config))

    config = empty_config()
    config = replace(config, visible_nothing_pattern_list=[ "nothing", "error" ])
    show(PatternFinder(config))

if "tolerance_id" in sys.argv:
    config                         = empty_config()
    config = replace(config, analogy_f=True)
    config = replace(config, numeric_tolerance_ratio=0.1)
    config = replace(config, equivalent_pattern_list=["otto", "fritz"])
    pattern_finder                 = PatternFinder(config)
    show(pattern_finder)
    print()
    print("Map:")
    for i, tolerance in enumerate(pattern_finder.table):
        if tolerance.id == E_ToleranceId.EQUIVALENCE_PATTERN:
            print("  [%i] %s %s" % (i, tolerance.id.name, tolerance.pattern_index))
        else:
            print("  [%i] %s" % (i, tolerance.id.name))

if "do" in sys.argv:
    config                              = empty_config()
    config = replace(config, analogy_f=True)
    config = replace(config, numeric_tolerance_ratio=1.0)
    config = replace(config, whitespace_f=True)
    config = replace(config, equivalent_pattern_list=[ "hallo" ])
    config = replace(config, visible_nothing_pattern_list=[ "nothing" ])
    pattern_finder                      = PatternFinder(config)
    show(pattern_finder)

    def test(string):
        print("string: '%s'" % string)
        for match in pattern_finder.do(string):
            print("   %s" % match)

    test("hallo welt 4711")
    test("4711 hallo 4711 nothing")
    test("bonjour ((4711)) le monde")

if "aggressive" in sys.argv:
    print("\n--- Aggressive Scenarios: Overlaps and Gaps ---")
    config = empty_config()
    config = replace(config, analogy_f=True)
    config = replace(config, numeric_tolerance_ratio=0.01)
    # Overlapping equivalence patterns: 'funny' belongs to three groups
    config = replace(config, equivalent_pattern_list=[
        r"funny|happy", # ID 0
        r"funny|smart", # ID 1
        r"funny|glad",  # ID 2
        r"I|me"         # ID 3
    ])
    pf = PatternFinder(config)

    def test_agg(string):
        print(f"\nProcessing: '{string}'")
        elements = pf.do(string)
        for e in elements:
            # We use repr to see the pattern_index_set for Equivalence elements
            print(f"  {repr(e)}")

    # Case 1: The "Otto" check (Ensuring literal text survives when no patterns match)
    test_agg("otto vs fritz")

    # Case 2: The "Overlap" check (Ensuring 'funny' gets indices [0, 1, 2])
    test_agg("funny")

    # Case 3: Mixed bag (Patterns with literal gaps)
    # 'funny' (pattern) + ' and ' (literal) + 'smart' (pattern)
    test_agg("funny and smart")

    # Case 4: The "Analogy/Literal" sandwich
    test_agg("((A)) middle ((B))")

    # Case 5: Complex identity check
    # 'me' should only get ID [3], 'happy' only [0]
    test_agg("me is happy")

    # Case 6: Numeric next to literal
    test_agg("value: 100.5 units")

if "dot" in sys.argv:
    #  C-17: a dot belongs to a number only where digits or an exponent
    #  follow. Reported: 'A=1.' against 'A=1.01.' marked the last dot.
    config = empty_config()
    config = replace(config, numeric_tolerance_ratio=0.02)
    pf = PatternFinder(config)
    for string in ("A=1.", "A=1.01.", "3. and 4.", "1.e5", "1.x", "12.5.", "-.5"):
        print("string: '%s'" % string)
        for element in pf.do(string):
            print("   %s" % element)

if "dotted" in sys.argv:
    #  C-26 (B-54, 2026-12-11): a number does not begin right after a
    #  word character and a dot -- the boundary the end already had.
    #  MEASURED before (07afff0 + bundle 46): '10.0.1.10' read as text
    #  '10.0.' and the number '1.10', so it equalled '10.0.1.1'.
    pf = PatternFinder(empty_config())
    for string in ("ip 10.0.1.10", "ver v1.10.2", "192.168.1.10",
                   "1.234.567", "version 1.10", "a.5", "x .5", "1.5.",
                   "-3.25e2"):
        print("string: '%s'" % string)
        for element in pf.do(string):
            print("   %s" % element)

#  THE STREAM COMPLETED (R-70).
print("<hwut-end>")
