"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHOSE FAILURE IT IS -- the class of a report token, in ONE table
         (intend/80 D-1, D-2). The run derives from it what it books, what
         it skips with a NOTE and what it refuses; the display says it.

IT STANDS HERE, NOT IN 'display' (spec/63 D-69; Frank-Rene, 2026-12-27,
21:39, on "the table moves to where both may import it": "(a) is the
standard solution for these cases."): 'engine/orchestrator' may not import
'engine/display' ('adm/LAYERING.txt'), and both import this component.
Before, the run kept a copy of its own, and a page held the two together.

A token is a wire token of a case's report ('display/failure.py
E_Failure' holds them all, with their words). This module knows only the
ones that are NOT THE TEST'S; every other token -- one of tomorrow too --
is the test's: an error of a case is a failure of the test (ruled
2026-10-23) unless a ruling says otherwise.
______________________________________________________________________________
"""
from enum  import Enum
from types import MappingProxyType


class E_FailureClass(Enum):
    """WHOSE FAILURE IT IS (display D-49, intend/80): the answer to "does
    the outcome say something about the software at this revision?".

        TEST           yes: a verdict. Booked '[FAIL]'; the run ends 1.
        PROVISION      no: the host did not provide -- its toolbox, a
                       tool, room on its disk. The case is UNTESTED, NOT
                       booked, one NOTE says who owes what; the run ends 4.
        CONFIGURATION  no: the files contradict each other or themselves,
                       or do not read. What the book holds under such a
                       file is UNTESTED, not booked; the run ends 2.

    THE CLASS IS THE WHY, NOT THE RESULT (ruled 2026-12-28, Frank-Rene: "OK,
    and FAIL are a result and UNTESTED documents the absence of a result.
    That is the space of results. Anything else, we report along the axis
    of 'why'."). The result follows from it: 'untested_f'.

    A category ('display/failure.py E_FailureCategory') says WHERE the
    fault lies, for a reader; the class says WHO ANSWERS for it, for the
    book.
    """
    TEST          = "test"
    PROVISION     = "provision"
    CONFIGURATION = "configuration"


#  THE TOKENS THAT ARE NOT THE TEST'S, each with its ruling. A token that
#  does not stand here is the test's.
#
#      interpreter-not-found   ruled 2026-12-08 (run O-43)
#      disk-short              ruled 2026-12-09
#      tool-not-provided       ruled 2026-12-10 (run O-55)
#      test-app-disk-low       ruled 2026-12-27 (intend/80 o-6): the floor
#                              fell under a running case, "the reason may
#                              be anything"
#      conf-broken             ruled 2026-12-27 (intend/80 o-9, "a"): a
#                              'hwut.conf' or 'setup.conf' that does not
#                              read is refused before anything runs
#      spec-broken             ruled 2026-12-27 (intend/80 o-9): "a test app
#                              ... never accomplished, never built, not
#                              existing" -- an error of the configuration
NOT_THE_TESTS_DB = MappingProxyType({
    "interpreter-not-found": E_FailureClass.PROVISION,
    "disk-short":            E_FailureClass.PROVISION,
    "tool-not-provided":     E_FailureClass.PROVISION,
    "test-app-disk-low":     E_FailureClass.PROVISION,
    "conf-broken":           E_FailureClass.CONFIGURATION,
    "spec-broken":           E_FailureClass.CONFIGURATION,
})


def class_of(token):
    """
    RETURN: E_FailureClass, whose failure the wire token 'token' names:
            PROVISION or CONFIGURATION where 'NOT_THE_TESTS_DB' says so;
            TEST for every other token -- and so for one that nobody
            classed: it is booked, never dropped.
            None, where the token names no failure ('ok', empty, None).
    """
    if not token or token == "ok": return None
    return NOT_THE_TESTS_DB.get(token, E_FailureClass.TEST)


def untested_f(token):
    """
    RETURN: bool, True where the wire token 'token' names NO RESULT: what it
            says is the host's (PROVISION) or the files' (CONFIGURATION),
            and the case is UNTESTED -- never a failure, never booked.
            False for every other token -- a failure of the test -- and
            where it names none.
    """
    return class_of(token) in (E_FailureClass.PROVISION,
                               E_FailureClass.CONFIGURATION)


def token_set_of(failure_class):
    """
    RETURN: frozenset[str], the wire tokens that the table names for
            'failure_class', PROVISION or CONFIGURATION.

    Raises ValueError for TEST: the test's are all the others, and which
    those are 'display/failure.py token_set_of' says, that holds them all.
    """
    if failure_class is E_FailureClass.TEST:
        raise ValueError("the tokens of the class 'test' are every token "
                         "the table does not name")
    return frozenset(token for token, named in NOT_THE_TESTS_DB.items()
                     if named is failure_class)
