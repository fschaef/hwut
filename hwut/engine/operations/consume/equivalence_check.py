"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE
       EQUIVALENCE CHECK -- read, and say whether the test passed.

DESCRIPTION
       The FAST reader: it investigates correctness and nothing else. No
       display, no alignment kept, no explanation -- for those there is
       DifferenceDisplay, which reads the same subjects the same way.

       AN OPERATION IS A CLASS; ITS SUB-PROCESSES ACTIVATE UPON NEED
       (README 2.5). Provision runs because subjects are wanted and are
       not there; comparison runs because a verdict is wanted and
       provision delivered. Nothing branches on WHICH provision it got.

       IT JUDGES; IT DOES NOT PROVIDE. Every reader it compares comes
       from provision, and comparison itself is compare's business. What
       this class owns is the ARRANGEMENT: which subject is held against
       which nominal, in what order, and when to stop.

       A SUBJECT WITH NO NOMINAL IS NOT JUDGED. Absence from the map is
       how a caller says "do not hold this one against anything" -- but a
       nominal that IS named and cannot be read is a FAULT, not a pass.
______________________________________________________________________________
"""
from hwut.auxiliary.shown_path import shown_path
from   dataclasses import dataclass, field
from   typing      import Mapping, Optional

from   ..result                 import E_TestRunResult, region_fault_of
from   ...compare.api           import (Configuration, ConstraintSpecError,
                                        RegionSyntaxError,
                                        is_equivalent)
from   ..nominal                import NominalNotAvailable
from   .terminal                import (ends_in_terminal,
                                        bad_region_of)
from   ..observer               import notify
from   ..report                 import (Comparison, TestResult)


async def equivalent(options, name, subject_reader, nominal_reader,
                     finding_list=None):
    """
    RETURN: (True, None),  subject and nominal are equivalent;
            (True, ""),    a file subject compared byte for byte, or in
                           its format (run O-64), equals its GOOD;
            (False, str),  a file subject that is not UTF-8 differs from
                           its GOOD: the sentence naming the first byte
                           that differs (run O-61);
            (False, None), else.

    A FILE SUBJECT -- every one but stdout -- not named '.txt' (run
    O-62), or whose subject or GOOD holds bytes that are not UTF-8 (run
    O-61), is compared BYTE FOR BYTE: no tolerance applies. Everything
    else goes to compare's door as ever.
    """
    import io
    from ..run.stage_execute import bytes_subject_f, text_name_f
    from ...compare.formats  import compare
    if name not in (STDOUT_SUBJECT, "stderr"):
        subject, nominal = subject_reader.read(), nominal_reader.read()
        if bytes_subject_f(name, subject, nominal):
            if subject == nominal: return True, ""
            return False, byte_difference_of(name, subject, nominal)
        if not text_name_f(name):
            #  THE BANK OF FORMATS (run O-64): the parsed data compared,
            #  numbers by the test's tolerance.
            ok, said = compare(name, subject, nominal,
                               _ratio_of(options))
            return ok, ("" if ok else said)
        subject_reader = io.StringIO(subject)
        nominal_reader = io.StringIO(nominal)
    ok = await is_equivalent(options, subject_reader, nominal_reader,
                             finding_list)
    return bool(ok), None


def nominal_utf8_fault_of(nominal):
    """
    RETURN: str, where the GOOD of 'nominal' is not UTF-8 --
            "GOOD/test-e.sh--x.txt:1: not UTF-8 (byte 0xff at column 3)"
            (B-20);
            None, where it is UTF-8, or not a file, or not readable.
    """
    path = getattr(nominal, "path", None)
    if path is None: return None
    try:
        from ...bookkeeper.api import nominal_resolved
        with open(nominal_resolved(path), "rb") as handle:
            data = handle.read()
    except Exception:                                 # noqa: BLE001
        return None                 # absent or a broken link: said elsewhere
    try:
        data.decode("utf-8")
        return None
    except UnicodeDecodeError as error:
        line_n = data.count(b"\n", 0, error.start) + 1
        column = error.start - (data.rfind(b"\n", 0, error.start) + 1) + 1
        import os
        return "%s:%i: not UTF-8 (byte 0x%02x at column %i)" \
               % (shown_path(os.path.relpath(str(path))), line_n, data[error.start],
                  column)


def _ratio_of(options):
    """RETURN: float, the test's 'numeric_ratio' as compare holds it; 0.0
    where the options carry none."""
    finder = getattr(options, "pattern_finder", None)
    return getattr(finder, "numeric_tolerance_ratio", 0.0) or 0.0


def byte_difference_of(name, subject, nominal):
    """
    RETURN: str, where the bytes of 'subject' and 'nominal' (escaped
            surrogates for bytes that are not UTF-8) first differ:
            "'blob.bin' compared byte for byte -- 9 bytes against 9, the
            first difference at byte 3 (0x62 where the GOOD has 0x63)".
    """
    s = subject.encode("utf-8", "surrogateescape")
    n = nominal.encode("utf-8", "surrogateescape")
    i = next((i for i, (a, b) in enumerate(zip(s, n)) if a != b),
             min(len(s), len(n)))
    if i < len(s) and i < len(n):
        where = "(0x%02x where the GOOD has 0x%02x)" % (s[i], n[i])
    elif i < len(n):
        where = "(the output ends where the GOOD has 0x%02x)" % n[i]
    else:
        where = "(the GOOD ends where the output has 0x%02x)" % s[i]
    return "'%s' compared byte for byte -- %i byte(s) " \
           "against %i, the first difference at byte %i %s" \
           % (name, len(s), len(n), i, where)

#  THE STREAM SUBJECT (R-70): the one whose nominal must end in the
#  token -- spelt as the session names it ('session.py': subjects).
STDOUT_SUBJECT = "stdout"


@dataclass(frozen=True)
class EquivalenceCheckConfig:
    """What this operation is ASKED for, beside the test's own
    configuration: which groundwork provides, and what each subject is
    held against."""
    name:       str
    groundwork: object                                  # Run | Loaded
    subjects:   Mapping[str, object] = field(default_factory=dict)
    compare:    Optional[Configuration] = None
    fast_fail:  bool = True
    stderr_forbidden_f: bool = False  # the book says FORBIDDEN: a word
                                      # on stderr is an error


class EquivalenceCheck:
    """READ -> VERDICT."""

    def __init__(self, config, observer=None):
        self.config   = config
        self.observer = observer

    async def run(self, stop_event=None):
        """
        RETURN: TestResult, the derived result -- its verdict folded over
                the products, its report the first reason by precedence.

        Provision that failed ends it: 'comparison' stays None, which is
        an ABSENCE and not a half-filled type. A failed build therefore
        yields a FAILED TEST that names the build.
        """
        config = self.config
        notify(self.observer, "started", config.name,
               getattr(config.groundwork, "kind", "?"))

        provided = await config.groundwork.provide(stop_event=stop_event)
        if not provided.provision.delivered:
            result = TestResult(config.name, provided.provision)
            notify(self.observer, "finished", result)
            return result

        comparison = await self._compare(provided)
        result     = TestResult(config.name, provided.provision, comparison)
        notify(self.observer, "finished", result)
        return result

    async def _compare(self, provided):
        """
        RETURN: Comparison, one verdict per NAMED subject.

        Subjects are compared in NAME ORDER, so the first difference a
        run reports is the same one the next run reports -- a fast-fail
        that stopped somewhere else each time would be a nondeterministic
        report of a deterministic fault.
        """
        options   = self.config.compare \
                    if self.config.compare is not None else Configuration()
        verdict_db = {}
        report     = E_TestRunResult.OK
        finding_db = {}
        detail_list = []

        #  A FORBIDDEN STDERR (the book's note, S-1): a word on that
        #  stream is an ERROR, reported BY NAME -- never a line
        #  difference against a nominal that does not exist.
        if self.config.stderr_forbidden_f and "stderr" in provided:
            with provided["stderr"].open() as reader:
                noise = reader.read()
            if noise.strip():
                verdict_db["stderr"] = False
                report = E_TestRunResult.UNEXPECTED_STDERR
                notify(self.observer, "verdict", "stderr", False)

        #  EVERY EXTRA FILE HAS ITS LINE (run O-64): where the case holds
        #  one, no subject cuts the judging short -- each gets a verdict.
        fast_fail_f = self.config.fast_fail and \
                      all(n in (STDOUT_SUBJECT, "stderr")
                          for n in self.config.subjects)
        for name in sorted(self.config.subjects):
            nominal = self.config.subjects[name]
            if name not in provided:
                verdict_db[name] = False
                if report is E_TestRunResult.OK:
                    report = E_TestRunResult.OUTPUT_FILE_NOT_FOUND
                notify(self.observer, "verdict", name, False)
                if fast_fail_f: break
                continue

            try:
                nominal_reader = nominal.open()
            except NominalNotAvailable:
                verdict_db[name] = False
                if report is E_TestRunResult.OK:
                    report = E_TestRunResult.NOMINAL_FILE_NOT_FOUND
                notify(self.observer, "verdict", name, False)
                if fast_fail_f: break
                continue

            #  THE TERMINAL TOKEN (R-70): EVERY STDOUT NOMINAL ENDS IN
            #  IT. A stdout nominal without '<hwut-end>' is the
            #  INCOMPLETE RECORD and fails by that name, whatever the
            #  subject says -- equal is not complete. FILE SUBJECTS
            #  ARE EXEMPT: their completeness is the reading point.
            #  A subject whose nominal carries the token and which
            #  does not is cut short -- its own name, not a wall of
            #  line differences ending in one missing line. Peeked on
            #  FRESH readers; the working pair stays untouched.
            missing = None
            #  A STDOUT GOOD THAT IS NOT UTF-8 (B-20): stdout is UTF-8 by
            #  rule (run O-60), so its GOOD cannot be; said with the file,
            #  the line, the column and the byte -- the other cases run.
            fault = nominal_utf8_fault_of(nominal) \
                    if name == STDOUT_SUBJECT else None
            if fault is not None:
                missing = E_TestRunResult.NOMINAL_NOT_UTF8
                detail_list.append(fault)
            elif name == STDOUT_SUBJECT \
                 and not ends_in_terminal(nominal.open()):
                missing = E_TestRunResult.NOMINAL_WITHOUT_END
            elif ends_in_terminal(nominal.open()) \
                 and not ends_in_terminal(provided[name].open()):
                missing = E_TestRunResult.TERMINATED_WITHOUT_END
            if missing is not None:
                verdict_db[name] = False
                if report is E_TestRunResult.OK:
                    report = missing
                notify(self.observer, "verdict", name, False)
                close = getattr(nominal_reader, "close", None)
                if close is not None: close()
                if fast_fail_f: break
                continue

            #  A NOMINAL WITH AN UNACCEPTED REGION (C-9) fails BY
            #  NAME: the reason is 'unaccepted', never 'not
            #  equivalent' -- a partial acceptance is not a regression
            #  and must not read as one. Peeked on a fresh reader.
            #  A 'constraint-violation' REGION (C-21, E-123) fails by ITS
            #  name: a run found a constraint broken there.
            bad = bad_region_of(nominal.open())
            if bad is not None:
                verdict_db[name] = False
                if report is E_TestRunResult.OK:
                    report = E_TestRunResult.UNACCEPTED \
                             if bad == "unaccepted" \
                             else E_TestRunResult.CONSTRAINT
                notify(self.observer, "verdict", name, False)
                close = getattr(nominal_reader, "close", None)
                if close is not None: close()
                if fast_fail_f: break
                continue

            subject_reader = provided[name].open()
            finding_list   = []
            try:
                #  A FILE SUBJECT THAT IS NOT UTF-8 IS ITS BYTES (run
                #  O-61): compared byte for byte, the first difference
                #  said.
                ok, said = await equivalent(options, name, subject_reader,
                                            nominal_reader, finding_list)
                if said: detail_list.append(said)
            except ConstraintSpecError as error:
                #  A CONSTRAINT THAT DOES NOT COMPILE is this case's
                #  verdict with its reason -- never the end of the
                #  directory's run (E-123).
                ok     = False
                report = E_TestRunResult.CONSTRAINT
                detail_list.append(str(error))
            except RegionSyntaxError as error:
                #  THE TEXT ARRIVED AND CANNOT BE READ. A broken region
                #  framing is a VERDICT WITH A REASON, not an exception:
                #  raised through, it dies in the scheduler as 'Task
                #  exception was never retrieved' and the run loses the
                #  one thing it is for.
                ok     = False
                report = region_fault_of(error)
                #  THE READER'S SENTENCE IS THE REASON (the book's D-59a):
                #  'unknown name 'speed'' belongs in HINTS, not only in
                #  'hwut.diff'.
                detail_list.append(str(error))
                notify(self.observer, "diagnosis", name, str(error))
            except Exception as error:                # noqa: BLE001
                #  THE COMPARISON ITSELF FAILED (D-58): a verdict with its
                #  reason, never an agreement and never an escape into
                #  the scheduler.
                ok     = False
                report = E_TestRunResult.COMPARE_ERROR
                detail_list.append("%s: %s"
                                   % (type(error).__name__, error))
                notify(self.observer, "diagnosis", name, str(error))
            finally:
                for reader in (subject_reader, nominal_reader):
                    close = getattr(reader, "close", None)
                    if close is not None: close()

            #  WHAT THE CONSTRAINTS FOUND (C-20) is this subject's reason,
            #  said in full (E-123).
            finding_db[name] = tuple(finding_list)
            if finding_list:
                #  WHOSE FAULT (the book's D-30): a finding of the GOOD's
                #  is the nominal's; findings of the OUTPUT alone are the
                #  behaviour's.
                if report is E_TestRunResult.OK:
                    report = E_TestRunResult.OUTPUT_CONSTRAINT \
                             if all(getattr(f, "side", None) == "OUTPUT"
                                    for f in finding_list) \
                             else E_TestRunResult.CONSTRAINT
                detail_list.extend(f.text() for f in finding_list)
            verdict_db[name] = bool(ok)
            notify(self.observer, "verdict", name, bool(ok))
            if not ok and fast_fail_f: break

        return Comparison(subject_verdict_db=verdict_db, report=report,
                          finding_db=finding_db,
                          detail="; ".join(detail_list) or None)
