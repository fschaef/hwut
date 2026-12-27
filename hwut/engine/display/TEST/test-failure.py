#! /usr/bin/env python3
#
# @hwut {
#     title:      "The failure table: one entry per reason a case fails"
#     choices {
#         brief   { requirements: ["engine.display.failure_table"] }
#         explain { requirements: ["engine.display.failure_table"] }
#         total   { requirements: ["engine.display.failure_table"] }
#         classes { requirements: ["engine.display.failure_table",
#                                  "engine.protocol.failure_classes"] }
#     }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

THE FAILURE TABLE (display D-34), 'engine/display/failure.py'.

    brief      the one screen: every failure, its category and the word
               before '[FAIL]', as '_brief_failure_db' states them --
               and the word 'reason_word()' prints for each token is
               that word.
    explain    the paragraphs 'hwut.help' prints for a failure: what it
               means, how it is healed (one fixed opening), and how
               sanitize heals it where it does.
    total      the table covers every report token the operations can
               write ('E_TestRunResult' but 'ok'); every member of
               'E_Failure' has its brief line and its Failure; the
               table is frozen.
    classes    WHOSE FAILURE IT IS (D-49, intend/80): every token has one
               class -- the test's, the host's ('provision'), the
               configuration's --, shown whole. The tokens of the class
               'provision' are exactly the ones the run never books
               ('PROVISION_SET' of 'orchestrator/run/orchestrate.py'), those
               of the class 'configuration' the ones it refuses
               ('CONFIGURATION_SET').
               THE RUN READS THE TABLE since 2026-12-27 (spec/63 D-69): it
               stands in 'engine/protocol/failure_class.py', where the run
               and the display may both import it, and the run's two sets
               are made from it. What a page still has to hold: the table
               names tokens only; the run has the words of its NOTE for
               every token of 'provision', and knows what to do with each
               of 'configuration'. Before: two lists, one in 'display', one
               in the run, held to one another here.
               MOVED 2026-12-27 (intend/80 F-2, spec/63 D-68): 'test-app-
               disk-low' is the host's (o-6); 'conf-broken' and
               'spec-broken' are the configuration's (o-9). Before: test
               60, provision 3, configuration 0.
______________________________________________________________________________
"""
import sys
from config import HwutRunner                                # noqa: F401

from hwut.engine.display.failure import (E_Failure, E_FailureCategory,
                                           E_FailureClass, HEAL_OPENER_STR,
                                           class_of, token_set_of,
                                           failure_db, failure_of)
from hwut.engine.display.failure import _brief_failure_db
from hwut.engine.display.word import reason_word, phrase
from hwut.engine.operations.result import E_TestRunResult


def _check(pair_list):
    """RETURN: True, every claim held; False, at least one did not."""
    ok = True
    for holds, claim in pair_list:
        print("  %s: %s" % ("OK  " if holds else "FAIL", claim))
        if not holds: ok = False
    return ok


def _verdict(ok, sentence):
    """RETURN: None. Prints the one closing line HWUT greps for."""
    print("%s: %s" % ("SUCCESS" if ok else "FAILURE", sentence))


def test_brief():
    for failure_id in sorted(E_Failure, key=lambda f: f.value):
        category, word = _brief_failure_db[failure_id]
        print("%-30s %-12s %s" % (failure_id.value, category.value,
                                  word if word is not None else "-"))
    ok = _check([
        (all(reason_word(f.value) == _brief_failure_db[f][1]
             for f in E_Failure),
         "the word before '[FAIL]' is the brief's, for every failure"),
        (all(phrase(f.value) == failure_db[f].description
             for f in E_Failure),
         "the phrase is the Failure's description, for every failure"),
        (reason_word("a-token-nobody-taught") == "failed",
         "a token the table does not carry still reads 'failed'"),
    ])
    _verdict(ok, "the brief is what the run says.")


def test_explain():
    for token in ("nominal-without-hwut-end", "test-choice-vanished"):
        failure = failure_of(token)
        print("-- %s" % token)
        for paragraph in failure.paragraph_list():
            print("   | %s" % paragraph)
    ok = _check([
        (all(f.paragraph_list()[1].startswith(HEAL_OPENER_STR)
             for f in failure_db.values()),
         "every failure's second paragraph opens '%s'"
         % HEAL_OPENER_STR.strip()),
        (all(len(f.paragraph_list()) == (3 if f.sanitize else 2)
             for f in failure_db.values()),
         "a third paragraph stands exactly where sanitize heals it"),
        (failure_of("ok") is None, "success is no failure"),
        (failure_of("a-token-nobody-taught") is None,
         "an unknown token is no failure of the table"),
    ])
    _verdict(ok, "what it means, how to heal it, what sanitize does.")


def test_total():
    report_set  = {r.value for r in E_TestRunResult} - {"ok"}
    failure_set = {f.value for f in E_Failure}
    missing = sorted(report_set - failure_set)
    print("INSPECT: failures            = %i" % len(E_Failure))
    print("         report tokens absent = %s" % (missing or "none"))
    frozen = False
    try:
        failure_db[E_Failure.UNSTABLE] = None
    except TypeError:
        frozen = True
    ok = _check([
        (not missing, "every report token is a failure of the table"),
        (set(_brief_failure_db) == set(E_Failure),
         "every failure has its brief line"),
        (set(failure_db) == set(E_Failure),
         "every failure has its Failure"),
        (all(failure_db[f].failure_id is f for f in E_Failure),
         "each Failure knows its own id"),
        (all((failure_db[f].comment_before_FAIL_str is None)
             == (failure_db[f].category is E_FailureCategory.DEVIATION)
             for f in E_Failure),
         "exactly the deviations carry no word"),
        (frozen, "the table is frozen"),
    ])
    _verdict(ok, "one entry per reason, and none missing.")


def test_classes():
    from hwut.engine.orchestrator.run                import orchestrate
    from hwut.engine.orchestrator.run.orchestrate    import (PROVISION_SET,
                                                             CONFIGURATION_SET)
    from hwut.engine.protocol                         import failure_class as table
    for failure_class in E_FailureClass:
        token_list = sorted(token_set_of(failure_class))
        print("%s: %i" % (failure_class.value, len(token_list)))
        #  The test's are every other token: 'brief' lists them all.
        if failure_class is not E_FailureClass.TEST:
            for token in token_list:
                print("    %-26s %s" % (token, failure_of(token).category.value))
    classed_n = sum(len(token_set_of(c)) for c in E_FailureClass)
    ok = _check([
        (classed_n == len(E_Failure),
         "every failure has exactly one class"),
        (token_set_of(E_FailureClass.PROVISION) == set(PROVISION_SET),
         "the class 'provision' is what the run never books"),
        (token_set_of(E_FailureClass.CONFIGURATION) == set(CONFIGURATION_SET),
         "the class 'configuration' is what the run refuses"),
        (set(table.NOT_THE_TESTS_DB) <= {f.value for f in E_Failure},
         "the table names no token that is no failure"),
        (set(orchestrate._PROVISION_WORDS_DB) == set(PROVISION_SET),
         "the run has its words for every token of the class 'provision', "
         "and for no other"),
        ({orchestrate.CONF_BROKEN, orchestrate.SPEC_BROKEN}
         == set(CONFIGURATION_SET),
         "the run knows what to do with every token of the class "
         "'configuration'"),
        (class_of("ok") is None and class_of(None) is None,
         "no failure, no class"),
        (class_of("a-token-of-tomorrow") is E_FailureClass.TEST,
         "a token nobody classed is the test's: booked, never dropped"),
    ])
    _verdict(ok, "one table says whose failure it is.")


if __name__ == "__main__":
    HwutRunner(sys.argv,
               "The failure table: one entry per reason a case fails;", {
        "brief":   test_brief,
        "explain": test_explain,
        "total":   test_total,
        "classes": test_classes,
    }).run()
