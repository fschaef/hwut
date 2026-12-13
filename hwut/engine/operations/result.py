"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE
       THE BRIEF REPORT of a run: 'ok', or the reason of failure --
       one token, printable, greppable.

DESCRIPTION
       'E_TestRunResult' condenses a supervised run into one
       classification. The detailed evidence stays available (the
       attribution records, the per-subject verdicts, the stderr
       tails); this enum is the HEADLINE.

       The enum is meant to be EXPANDED as further run kinds join --
       the BUILD_* / TARGET_* members (sandbox_build.py) are the
       first such growth beyond the judged test application run.
       Values are dashed report tokens; 'str(result)' prints them.
______________________________________________________________________________
"""
from enum import Enum


def region_fault_of(error):
    """RETURN: E_TestRunResult, the verdict of a broken region framing:
               OUTPUT_REGION_SYNTAX_ERROR, where the test's output is at
               fault ('error.side' is "subject");
               REGION_SYNTAX_ERROR, else -- the GOOD file."""
    if getattr(error, "side", None) == "subject":
        return E_TestRunResult.OUTPUT_REGION_SYNTAX_ERROR
    return E_TestRunResult.REGION_SYNTAX_ERROR


#  THE ONE EXIT STATUS THAT IS NOT BEHAVIOUR (intend/26 o-36, o-49;
#  measured free 2026-11-05): 77 says "the device this test talks to is not
#  reachable". Every other status is behaviour, compared like any output.
DEVICE_EXIT_CODE = 77


def last_line_of(text):
    """
    RETURN: str, the last non-empty line of 'text', stripped, if there is
            one;
            None, else.
    """
    for line in reversed((text or "").splitlines()):
        if line.strip(): return line.strip()
    return None


class E_TestRunResult(Enum):
    OK                          = "ok"

    # THE SOURCE: nothing could even be attempted.
    SOURCE_NOT_FOUND            = "source-not-found"
    INTERPRETER_NOT_FOUND       = "interpreter-not-found"

    # THE JUDGEMENT: everything ran; the subject does not match. The
    # THREE SHAPES OF A DIFFERENCE say WHERE TO LOOK, never who is
    # wrong: all three are FAIL, and which side is at fault -- a GOOD
    # blessed under an older framework, a filter that stopped
    # filtering, a change in the code -- is the reader's to decide.
    #   GREW      every recorded line still stands, in order; lines
    #             stand between or around them
    #   SHRANK    every line that stands was recorded, in order; lines
    #             the GOOD holds are gone
    #   DIVERGED  neither: a recorded line changed or moved
    #  THE NOMINAL CARRIES LINES NOBODY DECIDED ('##! unaccepted', compare
    #  C-9): the comparison cannot pass, and it is not a regression.
    UNACCEPTED                  = "unaccepted"
    NOT_EQUIVALENT_WITH_NOMINAL = "not-equivalent-with-nominal"
    NOT_EQUIVALENT_GREW         = "not-equivalent-grew"
    NOT_EQUIVALENT_SHRANK       = "not-equivalent-shrank"
    NOT_EQUIVALENT_DIVERGED     = "not-equivalent-diverged"

    # THE TESTIMONY: nothing ran, and nothing will, until it is cleared.
    # A choice that came out 'ok' in one repeat and not in another bore
    # FALSE WITNESS about the unit beneath it. It is not asked again --
    # there is nothing to learn from asking a liar -- until
    # 'hwut.run.stability' repeats at least as often as convicted it and
    # finds every verdict alike, or the test is removed and re-accepted.
    UNSTABLE                    = "unstable"

    # THE DISK (D-24): the case's disk has no room for it, and nothing
    # running there will make any -- it is not started.
    DISK_SHORT                  = "disk-short"

    # THE TEST APPLICATION:
    TEST_APP_LAUNCH_FAILED      = "test-app-launch-failed"
    #  THE DEVICE A TEST TALKS TO IS NOT REACHABLE (support/remote
    #  RATIONALE; intend/26 o-49): the application exited 77 -- the board,
    #  the simulator it drives is missing or did not come up. A failure of
    #  the test, like a build that fails; its output is NOT compared, half
    #  a picture would only read as a difference. The last line of its
    #  stderr is the detail.
    DEVICE_UNREACHABLE          = "device-unreachable"
    TEST_APP_CONTAINED          = "test-app-contained"
    #  THE MULTI ROAD (O-21): the one process serving every choice
    #  died -- of a cap, named on the choice that was running -- and
    #  THIS choice was never served. Not killed: never begun.
    TEST_APP_SESSION_GONE       = "test-app-session-gone"
    #  ONE TOKEN PER CAP (O-19): which cap was hit is the verdict's word.
    TEST_APP_WALL_CLOCK_EXCEEDED = "test-app-wall-clock-exceeded"
    TEST_APP_CPU_TIME_EXCEEDED   = "test-app-cpu-time-exceeded"
    TEST_APP_MEMORY_EXCEEDED     = "test-app-memory-exceeded"
    TEST_APP_FILE_SIZE_EXCEEDED  = "test-app-file-size-exceeded"
    TEST_APP_PIDS_EXCEEDED       = "test-app-pids-exceeded"
    TEST_APP_DISK_EXCEEDED       = "test-app-disk-exceeded"
    #  THE DISK'S FLOOR (D-24): free space below 'free_disk_min_mb' --
    #  not spawned, or ended, so the operating system stays operable.
    TEST_APP_DISK_LOW            = "test-app-disk-low"
    TEST_APP_NO_OUTPUT          = "test-app-no-output"
    TEST_APP_STALLED            = "test-app-stalled"

    # REPLAY: no usable recording to provision from.
    RECORDING_MISSING           = "recording-missing"

    # THE SUBJECTS AND NOMINALS:
    OUTPUT_FILE_NOT_FOUND       = "output-file-not-found"
    #  A STATUS THE TEST DOES NOT MEAN (F-11, ruled 2026-12-13): the
    #  output complete, '<hwut-end>' said, and the process ends 1 -- a
    #  sanitizer, an 'atexit' handler, a destructor at shutdown speaks
    #  there. The case fails; the status and the remedy are named.
    EXIT_STATUS                 = "exit-status"
    #  STDOUT IS UTF-8 BY RULE (B-12, ruled 2026-12-08 "also verbieten
    #  und markieren"): a byte that is not UTF-8 is never recorded, never
    #  compared; the case fails, the bytes named (run O-60).
    NOT_UTF8                    = "not-utf8"
    NOMINAL_FILE_NOT_FOUND      = "nominal-file-not-found"
    TERMINATED_WITHOUT_END      = "terminated-without-hwut-end"
    #  THE NOMINAL is the incomplete record (R-70, o-8): it does not end
    #  in '<hwut-end>', so it cannot say what a complete stream is.
    NOMINAL_WITHOUT_END         = "nominal-without-hwut-end"
    #  THE STDOUT NOMINAL IS NOT UTF-8 (B-20): stdout is UTF-8 by rule
    #  (run O-60), so a GOOD of it that is not was written by hand.
    NOMINAL_NOT_UTF8            = "nominal-not-utf8"
    UNEXPECTED_STDERR           = "unexpected-stderr"
    #  The REGION FRAMING of a compared text is broken -- an unknown
    #  handler, a bad parameter, a nested or unclosed region. The text
    #  arrived; it cannot be READ. That is a verdict with a reason,
    #  not an exception: raised through, it dies in the scheduler as
    #  'Task exception was never retrieved' and the run loses the one
    #  thing it is for.
    REGION_SYNTAX_ERROR         = "region-syntax-error"
    #  THE SAME DEFECT IN THE OUTPUT. The GOOD file reads; what the test
    #  printed does not. The side at fault decides who mends: the test's
    #  author here, the GOOD file's keeper above.
    OUTPUT_REGION_SYNTAX_ERROR  = "output-region-syntax-error"
    #  THE COMPARISON ITSELF FAILED (the book's D-58): an exception the
    #  reading of the two texts raised -- a missing module, a defect of
    #  hwut. A comparison that did not happen is never an agreement: the
    #  case FAILS, the exception named (services E-169: every error is
    #  the test's failure).
    COMPARE_ERROR               = "compare-error"
    #  THE CONSTRAINTS found something (compare C-20, services E-123): a
    #  binding broke its law, or a variable a constraint names was never
    #  bound -- on the OUTPUT's side or on the GOOD's. The sentence naming
    #  side, law and variable is the run's detail.
    CONSTRAINT                  = "constraint"
    #  THE OUTPUT BROKE A CONSTRAINT and the GOOD did not (the book's
    #  D-30): the behaviour failed the stated requirement -- the output's
    #  fault, not the nominal's.
    OUTPUT_CONSTRAINT           = "output-constraint"
    STDERR_UNDECIDED            = "stderr-undecided"

    # THE PYPE STAGE (deterministicalization):
    PYPE_INTERPRETER_NOT_FOUND  = "pype-interpreter-not-found"
    PYPE_FILE_NOT_FOUND         = "pype-file-not-found"
    PYPE_FILE_SYNTAX_ERROR      = "pype-file-syntax-error"
    PYPE_CONTAINED              = "pype-contained"
    PYPE_FAILED                 = "pype-failed"

    # THE BUILD (sandbox_build.py):
    BUILD_TOOL_NOT_FOUND        = "build-tool-not-found"
    BUILD_CONTAINED             = "build-contained"
    BUILD_FAILED                = "build-failed"
    TARGET_NOT_BUILT            = "target-not-built"

    # THE DEPLOY (deploy_action.py; intend/26 o-40, o-47): the image put
    # where the test reaches it. Exit 77 there is DEVICE_UNREACHABLE.
    DEPLOY_TOOL_NOT_FOUND       = "deploy-tool-not-found"
    DEPLOY_CONTAINED            = "deploy-contained"
    DEPLOY_FAILED               = "deploy-failed"

    # THE ACQUISITION: a dependency the world outside would not deliver.
    ACQUISITION_FAILED          = "acquisition-failed"

    # THE DISPLAY -- which cannot make a test wrong:
    DISPLAY_TARGET_UNREACHABLE  = "display-target-unreachable"

    def __str__(self):
        """
        RETURN: str, the brief report token (e.g. 'ok',
                     'pype-file-syntax-error', 'target-not-built').
        """
        return self.value
