#! /usr/bin/env python3
#
# @hwut {
#     title:      "Strategy: the words of '--strategy', the criteria of a rank"
#     choices {
#         together  { requirements: ["engine.orchestrator.run.choices_together", "engine.orchestrator.run.unmeasured_last"] }
#         words     { requirements: ["engine.orchestrator.run.strategy_words", "engine.orchestrator.run.strategy_defaults"] }
#     }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE STRATEGY (spec/49 section 4; U-56, U-67, U-78) -- the
         vocabulary of '--strategy=' and the criteria a rank is sorted
         by. What a strategy does to the run plan (ranks, the links of
         'linear') is shown by plan/TEST/test-run_plan.py.

CHOICES: words, together;

DESCRIPTION:

words      'linear' and 'big-chunk-first', long or short; the same
           strategy named twice stands, two different ones are refused;
           an empty word, an unknown word and every RETIRED word
           (U-67) are refused, the vocabulary named.
           MEASURED before (07afff0): the option answered two questions
           -- 'p,lf' read PARALLEL + LONGEST_FIRST, 'b' read BUNDLED.
           'b' is 'big-chunk-first' now.

together   AN APPLICATION'S CHOICES GO TOGETHER (O-32): the slowest
           application first, weighed as the sum of its choices, then
           its own slowest choice; what nobody measured goes last.
           Shown against the node key alone, which scatters 'a.py'
           round 'b.py' and defeats the display's ':' elision. The
           second list is the rank the run plan gives
           ('run_plan.rank_db_of').
______________________________________________________________________________
"""
import sys
from dataclasses import replace
from config import HwutRunner                                # noqa: F401

from hwut.engine.orchestrator.plan.form     import CTask
from hwut.engine.orchestrator.plan.run_plan import rank_db_of
from hwut.engine.orchestrator.run.strategy import (
         DEFAULT_STRATEGY, RETIRED_WORD_TUPLE, sort_key_of, words_of,
         E_SchedulerTestRun_SelectionOrder as E_Order)


def test_together():
    """RETURN: None. The node key alone against the rank of the run
    plan, over one directory's choices."""
    name_list = ("a.py one", "a.py two", "a.py three",
                 "b.py one", "b.py two", "c.py only", "d.py fresh")
    node_list = [replace(CTask.test(*name.split(" ")), directory="d")
                 for name in name_list]
    duration_db = {("d", "a.py one"): 50, ("d", "a.py two"): 900,
                   ("d", "a.py three"): 40,
                   ("d", "b.py one"): 800, ("d", "b.py two"): 700,
                   ("d", "c.py only"): 1500}         # d.py: never measured

    def show(order):
        for key in order:
            print("    %-10s %s" % (key[1], duration_db.get(key, "-")))

    print("--- longest-first, node key alone ---")
    key_of = sort_key_of(E_Order.LONGEST_FIRST, duration_db.get)
    show(key for _, key in sorted(enumerate(node.key()
                                            for node in node_list),
                                  key=key_of))
    print("--- longest-first, application first ---")
    rank_db = rank_db_of(node_list, E_Order.LONGEST_FIRST, duration_db)
    show(sorted(rank_db, key=rank_db.__getitem__))


def test_words():
    """RETURN: None. What '--strategy=' reads, and what it refuses."""
    print("the default: %s" % DEFAULT_STRATEGY.name)
    print()
    for spec in ("linear", "l", "big-chunk-first", "b", "l,linear",
                 " b , big-chunk-first ", "l,b", "bogus", "l,,b", ""):
        strategy, refusal = words_of(spec)
        if refusal is not None: print("%-24r REFUSED: %s" % (spec, refusal))
        else:                   print("%-24r %s" % (spec, strategy.name))
    print()
    print("--- every retired word, alone and beside a word that stands ---")
    for word in RETIRED_WORD_TUPLE:
        for spec in (word, "l," + word):
            _, refusal = words_of(spec)
            print("%-24r %s" % (spec, "REFUSED: %s" % refusal
                                      if refusal is not None
                                      else "NOT REFUSED"))


if __name__ == "__main__":
    HwutRunner(sys.argv,
               "Strategy: the words of '--strategy', the criteria of a "
               "rank;", {
        "together": test_together,
        "words":    test_words,
    }).run()
