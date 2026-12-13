"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE
       THE PRODUCTS of a test, and the ONE result derived from them.

DESCRIPTION
       Each sub-process returns its OWN product; none is merged into
       another (README 8):

           Provision    what was provided -- attribution records, and
                        whether provision succeeded
           Comparison   what was compared -- per subject verdicts.
                        ABSENT when provision never delivered.

       So "no comparison happened" is an ABSENCE, not a null field in a
       half-filled type, and a field's origin is readable from its type
       rather than by convention.

       'TestResult' is neither: it is DERIVED. The verdict is folded over
       whatever products exist, and the report is the FIRST reason by
       PRECEDENCE -- source and build reasons outrank run reasons, and
       run reasons outrank subject and nominal reasons.

       A FAILED BUILD IS A FAILED TEST. Not "the test could not run":
       failing to build is a shortcoming of the code under test, so the
       verdict is false and the report names the build. The comparison is
       absent, and the test still has its result.
______________________________________________________________________________
"""
from   dataclasses import dataclass, field
from   typing      import Mapping, Optional, Sequence

from   .result import E_TestRunResult


#  Reason precedence: the earlier a reason stands, the louder it speaks.
#  A run that failed to build says so; it does not report that its output
#  file was missing, though that is also true.
_PRECEDENCE = (
    # -- THE TESTIMONY: the loudest reason of all, and the earliest.
    #  A stained choice is not run, so no other reason can arise for
    #  it; standing first says that a stain outranks anything a run
    #  could have found, because there was no run.
    E_TestRunResult.UNSTABLE,
    #  The disk had no room: not started either (D-24).
    E_TestRunResult.DISK_SHORT,
    # -- the source and the build: nothing could even be attempted
    E_TestRunResult.SOURCE_NOT_FOUND,
    E_TestRunResult.INTERPRETER_NOT_FOUND,
    # -- the dependencies: the world outside would not deliver
    E_TestRunResult.ACQUISITION_FAILED,
    E_TestRunResult.BUILD_TOOL_NOT_FOUND,
    E_TestRunResult.BUILD_CONTAINED,
    E_TestRunResult.BUILD_FAILED,
    E_TestRunResult.TARGET_NOT_BUILT,
    # -- the deploy: the image would not go where the test reaches it
    E_TestRunResult.DEPLOY_TOOL_NOT_FOUND,
    E_TestRunResult.DEPLOY_CONTAINED,
    E_TestRunResult.DEPLOY_FAILED,
    # -- the run itself
    E_TestRunResult.TEST_APP_LAUNCH_FAILED,
    E_TestRunResult.DEVICE_UNREACHABLE,
    E_TestRunResult.TEST_APP_CONTAINED,
    E_TestRunResult.TEST_APP_SESSION_GONE,       # O-21: never served
    E_TestRunResult.TEST_APP_WALL_CLOCK_EXCEEDED,
    E_TestRunResult.TEST_APP_CPU_TIME_EXCEEDED,
    E_TestRunResult.TEST_APP_MEMORY_EXCEEDED,
    E_TestRunResult.TEST_APP_FILE_SIZE_EXCEEDED,
    E_TestRunResult.TEST_APP_PIDS_EXCEEDED,
    E_TestRunResult.TEST_APP_DISK_EXCEEDED,
    E_TestRunResult.TEST_APP_DISK_LOW,
    E_TestRunResult.TEST_APP_STALLED,
    E_TestRunResult.TEST_APP_NO_OUTPUT,
    E_TestRunResult.RECORDING_MISSING,
    # -- the canonicaliser
    E_TestRunResult.PYPE_INTERPRETER_NOT_FOUND,
    E_TestRunResult.PYPE_FILE_NOT_FOUND,
    E_TestRunResult.PYPE_FILE_SYNTAX_ERROR,
    E_TestRunResult.PYPE_CONTAINED,
    E_TestRunResult.PYPE_FAILED,
    # -- the subjects and nominals
    E_TestRunResult.NOT_UTF8,
    E_TestRunResult.OUTPUT_FILE_NOT_FOUND,
    E_TestRunResult.EXIT_STATUS,
    E_TestRunResult.NOMINAL_FILE_NOT_FOUND,
    #  -- READABILITY precedes completeness: a text whose region
    #     framing is broken cannot be read at all, so nothing that
    #     follows -- terminal, stderr, verdict -- has been established
    E_TestRunResult.REGION_SYNTAX_ERROR,
    E_TestRunResult.OUTPUT_REGION_SYNTAX_ERROR,
    #  -- a comparison that raised established nothing at all (D-58)
    E_TestRunResult.COMPARE_ERROR,
    # -- completeness precedes judgement: an incomplete stream must
    #    never masquerade as an ordinary mismatch (R-70) -- the
    #    nominal's first, since it is the pole the subject is held to
    E_TestRunResult.NOMINAL_NOT_UTF8,
    E_TestRunResult.NOMINAL_WITHOUT_END,
    E_TestRunResult.TERMINATED_WITHOUT_END,
    #  -- stderr: a stream nobody blessed, and a decision nobody took
    E_TestRunResult.STDERR_UNDECIDED,
    E_TestRunResult.UNEXPECTED_STDERR,
    #  -- undecided precedes judgement: a nominal with an unaccepted
    #     region cannot pass and says WHY before any line difference
    E_TestRunResult.UNACCEPTED,
    #  -- the constraints' findings name the law the text broke, which a
    #     plain 'not equivalent' would hide (E-123)
    E_TestRunResult.CONSTRAINT,
    E_TestRunResult.OUTPUT_CONSTRAINT,
    # -- the judgement: everything ran, the subject does not match
    E_TestRunResult.NOT_EQUIVALENT_WITH_NOMINAL,
    E_TestRunResult.NOT_EQUIVALENT_GREW,
    E_TestRunResult.NOT_EQUIVALENT_SHRANK,
    E_TestRunResult.NOT_EQUIVALENT_DIVERGED,
    # -- the display, which cannot make a test wrong
    E_TestRunResult.DISPLAY_TARGET_UNREACHABLE,
)

_RANK = {reason: i for i, reason in enumerate(_PRECEDENCE)}


def first_by_precedence(reason_list):
    """
    RETURN: E_TestRunResult, the reason that SPEAKS -- the first by
            precedence among those given.
            E_TestRunResult.OK, when none of them is a failure.

    Raises KeyError on a reason absent from the precedence table: a new
    token must be PLACED, never silently ranked last.
    """
    failure_list = [r for r in reason_list
                    if r is not None and r is not E_TestRunResult.OK]
    if not failure_list: return E_TestRunResult.OK
    return min(failure_list, key=lambda r: _RANK[r])


@dataclass(frozen=True)
class Provision:
    """WHAT WAS PROVIDED. One per attempt, always."""
    report:  E_TestRunResult      = E_TestRunResult.OK
    records: Sequence[object]     = field(default_factory=tuple)
    detail:  Optional[str]        = None   # the report's numbers (O-19);
                                           # spoken, never booked
    #  THE CALL'S RESOLUTION, CARRIED (operations todo-21): what PATH
    #  answered for the call's first word, hop by hop, AT THE TIME OF
    #  THE CALL -- so a diagnosis read later shows what was run, not
    #  what PATH says today. Empty where nothing was called.
    resolution: Sequence[str]     = field(default_factory=tuple)
    #  'records' is empty when provision was by stored data: nothing ran,
    #  so nothing was contained, and there is no attribution to make.

    @property
    def delivered(self):
        """
        RETURN: True,  subjects exist and a comparison may proceed.
                False, provision failed; there is nothing to compare.
        """
        return self.report is E_TestRunResult.OK


@dataclass(frozen=True)
class Comparison:
    """WHAT WAS COMPARED. Absent altogether when provision failed."""
    subject_verdict_db: Mapping[str, bool] = field(default_factory=dict)
    report:             E_TestRunResult    = E_TestRunResult.OK
    #  WHAT THE CONSTRAINTS FOUND (compare C-20), per subject: a tuple of
    #  'ConstraintFinding' -- empty where a subject was judged and nothing
    #  was found. 'detail' is the sentence a run speaks; never booked.
    finding_db:         Mapping[str, tuple] = field(default_factory=dict)
    detail:             Optional[str]      = None

    @property
    def verdict(self):
        """
        RETURN: True,  every compared subject matched its nominal.
                False, at least one did not, or comparison itself failed.

        An EMPTY comparison is False: nothing was held against anything,
        and reporting that as success would be a green light nobody
        earned.
        """
        if self.report is not E_TestRunResult.OK:     return False
        if not self.subject_verdict_db:               return False
        return all(self.subject_verdict_db.values())


@dataclass(frozen=True)
class TestResult:
    """THE TEST'S RESULT -- derived, never returned by a sub-process."""
    name:       str
    provision:  Provision
    comparison: Optional[Comparison] = None

    @property
    def verdict(self):
        """
        RETURN: True,  the test passed.
                False, it did not -- including when it never got as far
                       as comparing.
        """
        if not self.provision.delivered:  return False
        if self.comparison is None:       return False
        return self.comparison.verdict

    @property
    def report(self):
        """
        RETURN: E_TestRunResult, the ONE reason that speaks: the first by
                precedence among the products' reasons; OK when the test
                passed; NOT_EQUIVALENT_WITH_NOMINAL when everything ran
                and a subject simply did not match.
        """
        reason_list = [self.provision.report]
        if self.comparison is not None:
            reason_list.append(self.comparison.report)
        reason = first_by_precedence(reason_list)
        if reason is not E_TestRunResult.OK:  return reason
        if self.verdict:                      return E_TestRunResult.OK
        #  THE RUN SAYS 'differs', AND NO MORE. Comparison aborts at
        #  the first difference it can state (compare/main.py: "as soon
        #  as False can be stated it aborts, not consuming any further
        #  input"), so at this moment neither text has been read
        #  whole. GREW and SHRANK are claims ABOUT THE WHOLE TEXT and
        #  are not this stage's to make; 'hwut.report' reads whole
        #  files afterwards and says which shape it is (E-31).
        return E_TestRunResult.NOT_EQUIVALENT_WITH_NOMINAL
