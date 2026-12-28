#! /usr/bin/env python3
#
# @hwut {
#     title:      "The closing numbers: a result is ok, fail or untested"
#     choices {
#         numbers { requirements: ["engine.display.results_ok_fail_untested"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'plain.results_line_list' (spec/63 D-80). Frank-Rene, 2026-12-28,
         10:01: "OK, and FAIL are a result and UNTESTED documents the absence
         of a result. That is the space of results. Anything else, we report
         along the axis of 'why'."

CHOICES: numbers;

numbers  the line and the bar for runs of every shape, 60 columns wide: all
         ok; one failed; two without a result; nothing but cases without a
         result; one of each; one failure among a thousand. 'untested' is
         said where it is not zero, and its region stands between ok and
         fail. Nothing counted: no line -- unless the caller always closes
         (the run's own flow), then the numbers alone, no bar. And WHAT THE
         FUNCTION TAKES NO NUMBER FOR: what the wish did not ask for, what a
         label hid.
         MEASURED before (main 0c6bb8b7): 'RESULTS: 70 ok, 0 fail, 512 skip'
         for a run that was asked for 70 cases of a directory of 582; a bar
         with a region 'skip'; ', 3 meta'.
______________________________________________________________________________
"""
import inspect
import sys

import config                                                    # noqa: F401

from hwut.engine.display.plain import CInk, results_line_list


def shown(ok_n, fail_n, untested_n, **word_db):
    """RETURN: None. The closing lines for the three numbers."""
    print("--- %i ok, %i fail, %i untested%s"
          % (ok_n, fail_n, untested_n,
             "".join(", %s=%s" % pair for pair in word_db.items())))
    line_list = results_line_list(ok_n, fail_n, 60, CInk(False),
                                  untested_n=untested_n, **word_db)
    for line in line_list: print("    %s" % line)
    if not line_list: print("    (no line)")


def test_numbers():
    for triple in ((4, 0, 0), (2, 1, 0), (2, 0, 2), (0, 0, 3), (1, 1, 1),
                   (1000, 1, 0), (1000, 0, 1)):
        shown(*triple)
    shown(0, 0, 0)
    shown(0, 0, 0, always_f=True)
    print("--- it takes a number for: %s"
          % ", ".join(name for name in inspect.signature(
                          results_line_list).parameters if name.endswith("_n")))


if __name__ == "__main__":
    {"numbers": test_numbers}[sys.argv[1]]()
    print("<hwut-end>")
