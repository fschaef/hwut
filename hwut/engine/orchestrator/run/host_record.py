"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE RECORD OF A CASE THAT A HOST RAN, AS DATA (spec/63 section 15;
         R-1, 2026-12-26: "An outcome is written as data ... Nothing that is
         read may execute."). A host runs a case and says what happened; the
         run that handed the case out books it. What travels is one JSON
         object per case, the 'platform.record':

    key             holds                                  of the Outcome
    --------------  -------------------------------------  ------------------
    directory,      the run, by its names
    test, choice
    provision       the report of what was provided, its   result.provision
                    token: 'ok', 'build-failed', ...       .report
    comparison      the report of the comparison; None     result.comparison
                    where nothing was compared             .report
    subjects        subject -> it matched; None as above   .subject_verdict_db
    findings        what the constraints found: subject,   .finding_db
                    side, line, and the REMARK as it is
                    written into the text
    recorded        the subjects whose output was          recorded_db, its
                    recorded THERE                         names
    stderr_ignored  the case tolerates stderr              pending[3]
    env             '<toolbox>,<host>'                     env
    cost            the process of the case: seconds,      the last of
                    megabytes, the files that stayed;      provision.records
                    None where none ran

WHAT DOES NOT TRAVEL: the test's configuration (the book reads its name and
no more), the goal (a host runs: 'verdict'), the recorded text of a case that
is green, how the call was resolved.

WHAT A RED CASE PRINTED COMES HOME BEFORE ITS RECORD (spec/88 4.2), a
'case.output' for each subject that was recorded and does not match, and one
for 'stderr', where it spoke -- a case that broke down has no other word:

    directory, test, choice   the run, as in its record
    subject                   the file: 'stdout', a further one, 'stderr'
    text                      what stands in 'OUT/' of it there

VERDICT AND REPORT ARE NOT SENT. They are derived HERE, by 'TestResult', from
the two reports and the subjects, as for a case that ran here: a line cannot
say 'true' beside a subject that did not match.

'outcome_of' LAYS A RECORD INTO AN 'Outcome' BY hwut's OWN CONSTRUCTORS, key
by key. No name of a class is read from a line, and nothing of a line is run.
What is no record -- a key missing, one too many, a value of another type, a
token that is none of this hwut's -- raises ValueError with what is wrong:
data coming back is untrusted (U-32).

THE FORM HAS A NUMBER, 'platforms/identity.RECORD_FORM': a daemon says it
when it is launched, and one of another form is not talked to (spec/63 D-59).
______________________________________________________________________________
"""
import os
from dataclasses import dataclass

from ...bookkeeper.bookkeeper import error_witness_name
from ...operations.report  import Comparison, Provision, TestResult
from ...operations.result  import E_TestRunResult
from ...operations.session import E_Goal, Outcome
from ...platforms.report   import OUTPUT_KIND
from ...protocol.data_form import fault_of_keys
from ....auxiliary.no_entry import OUT_DIRECTORY_NAME

KIND       = "platform.record"
SIDE_TUPLE = ("OUTPUT", "GOOD")

_ABSENT = type(None)
_NUMBER = (int, float)
#  THE KEYS OF A RECORD, each with the types its value may have.
_FORM_DB = {"kind":           (str,),
            "directory":      (str,),
            "test":           (str,),
            "choice":         (str, _ABSENT),
            "provision":      (str,),
            "comparison":     (str, _ABSENT),
            "subjects":       (dict, _ABSENT),
            "findings":       (list,),
            "recorded":       (list,),
            "stderr_ignored": (bool,),
            "env":            (str, _ABSENT),
            "cost":           (dict, _ABSENT)}
#  ... AND OF A 'case.output'.
_OUTPUT_DB = {"kind":      (str,),
              "directory": (str,),
              "test":      (str,),
              "choice":    (str, _ABSENT),
              "subject":   (str,),
              "text":      (str,)}
_FINDING_DB = {"subject": (str,), "side": (str,), "line": (int, _ABSENT),
               "remark":  (str,)}
_COST_DB = {"wall_clock_sec": _NUMBER + (_ABSENT,),
            "cpu_time_sec":   _NUMBER + (_ABSENT,),
            "peak_memory_mb": _NUMBER + (_ABSENT,),
            "peak_pids":      (int, _ABSENT),
            "peak_disk_mb":   _NUMBER + (_ABSENT,),
            "created":        (list,)}
_TOKEN_SET = frozenset(report.value for report in E_TestRunResult)


@dataclass(frozen=True)
class CTestNamed:
    """What 'booked()' reads of a test's configuration: its name."""
    key_name: str


@dataclass(frozen=True)
class CFinding:
    """A finding of a constraint as a host said it: 'side' -- "OUTPUT" or
    "GOOD" --, 'line_n' -- None where it has no line: a variable never bound
    --, and 'text', the remark as it was made there."""
    side:   str
    line_n: object
    text:   str

    def remark(self):
        """RETURN: str, what is written into the text where the finding was
        made."""
        return self.text


@dataclass(frozen=True)
class CCost:
    """What the process of a case cost on its host; None where the host did
    not measure it. 'created_tuple': the files that appeared and stayed."""
    wall_clock_sec: object
    cpu_time_sec:   object
    peak_memory_mb: object
    peak_pids:      object
    peak_disk_mb:   object
    created_tuple:  tuple = ()


def record_of(directory, record):
    """
    RETURN: dict, the 'platform.record' of the test run 'record' -- a CRecord
            with its Outcome -- of the directory 'directory': data alone,
            str, number, bool, None, list and dict.
    """
    outcome    = record.outcome
    result     = outcome.result
    comparison = result.comparison
    record_tuple = tuple(result.provision.records or ())
    return {"kind":           KIND,
            "directory":      directory,
            "test":           record.test,
            "choice":         record.choice,
            "provision":      result.provision.report.value,
            "comparison":     None if comparison is None
                              else comparison.report.value,
            "subjects":       None if comparison is None
                              else {name: bool(good_f) for name, good_f
                                    in comparison.subject_verdict_db.items()},
            "findings":       [] if comparison is None
                              else _finding_list(comparison.finding_db),
            "recorded":       sorted(outcome.recorded_db or ()),
            "stderr_ignored": bool(outcome.pending[3]),
            "env":            outcome.env,
            "cost":           _cost_db(record_tuple[-1]) if record_tuple
                              else None}


def output_tuple_of(directory, record, place):
    """
    RETURN: tuple of dict, a 'case.output' for each subject of the test run
            'record' -- a CRecord with its Outcome, of the directory
            'directory', which stands at the path 'place' -- that was
            recorded and does not match, in the order of their names; then
            one for 'stderr', where it spoke;
            empty, where the case is green.
    """
    outcome = record.outcome
    if outcome.result.verdict: return ()
    comparison = outcome.result.comparison
    good_db    = {} if comparison is None else comparison.subject_verdict_db
    text_db    = {subject: text for subject, text
                  in sorted((outcome.recorded_db or {}).items())
                  if isinstance(text, str) and not good_db.get(subject)}
    witness = os.path.join(place, OUT_DIRECTORY_NAME,
                           error_witness_name(record.test, record.choice))
    if os.path.isfile(witness):
        with open(witness, encoding="utf-8", errors="replace",
                  newline="") as handle:
            text_db["stderr"] = handle.read()
    return tuple({"kind": OUTPUT_KIND, "directory": directory,
                  "test": record.test, "choice": record.choice,
                  "subject": subject, "text": text}
                 for subject, text in text_db.items())


def fault_of_output(message):
    """RETURN: None, where 'message' is a 'case.output' of this form; str,
    else: what is wrong with it, one line."""
    if not isinstance(message, dict): return "it is no object"
    fault = fault_of_keys(message, _OUTPUT_DB, "an output")
    if fault is not None: return fault
    return None if message["kind"] == OUTPUT_KIND \
           else "its kind is not '%s'" % OUTPUT_KIND


def _finding_list(finding_db):
    """RETURN: list of dict, every finding of 'finding_db' -- subject -> its
    findings -- as data: where it was made, and its remark."""
    return [{"subject": subject, "side": finding.side,
             "line": finding.line_n, "remark": finding.remark()}
            for subject, finding_tuple in finding_db.items()
            for finding in finding_tuple]


def _cost_db(process):
    """RETURN: dict, what the process record 'process' measured, as data."""
    cost_db = {key: getattr(process, key, None) for key in _COST_DB
               if key != "created"}
    cost_db["created"] = list(getattr(process, "created_tuple", ()) or ())
    return cost_db


def outcome_of(message):
    """
    RETURN: Outcome, what the 'platform.record' 'message' says, as 'booked()'
            takes it: not booked yet, its goal a verdict.
            Raises ValueError where 'message' is no record, with what is
            wrong, one line.
    """
    fault = fault_of(message)
    if fault is not None: raise ValueError(fault)
    comparison = None
    if message["comparison"] is not None:
        finding_db = {}
        for finding in message["findings"]:
            finding_db.setdefault(finding["subject"], []).append(
                CFinding(finding["side"], finding["line"], finding["remark"]))
        comparison = Comparison(
            subject_verdict_db = dict(message["subjects"]),
            report             = E_TestRunResult(message["comparison"]),
            finding_db         = {subject: tuple(finding_list) for
                                  subject, finding_list in finding_db.items()})
    cost = message["cost"]
    result = TestResult(
        name       = message["test"],
        provision  = Provision(
            report  = E_TestRunResult(message["provision"]),
            records = () if cost is None else (CCost(
                          created_tuple=tuple(cost["created"]),
                          **{key: cost[key] for key in _COST_DB
                             if key != "created"}),)),
        comparison = comparison)
    return Outcome(result      = result,
                   recorded_db = dict.fromkeys(message["recorded"]),
                   pending     = (CTestNamed(message["test"]), E_Goal.VERDICT,
                                  message["choice"],
                                  message["stderr_ignored"]),
                   env         = message["env"])


def fault_of(message):
    """
    RETURN: None, where 'message' is a record of this form;
            str,  else: what is wrong with it, one line.
    """
    if not isinstance(message, dict): return "it is no object"
    fault = fault_of_keys(message, _FORM_DB, "a record")
    if fault is not None: return fault
    if message["kind"] != KIND: return "its kind is not '%s'" % KIND
    for key in ("provision", "comparison"):
        if message[key] is not None and message[key] not in _TOKEN_SET:
            return "'%s': '%s' is no report of this hwut" % (key, message[key])
    return _fault_of_subjects(message) or _fault_of_list(message) \
           or _fault_of_cost(message["cost"])


def _fault_of_subjects(message):
    """RETURN: None, where 'subjects' and 'findings' fit 'comparison'; str,
    else: what is wrong."""
    subject_db = message["subjects"]
    if (message["comparison"] is None) != (subject_db is None):
        return "'comparison' and 'subjects' stand together or not at all"
    if subject_db is None:
        return "findings without a comparison" if message["findings"] else None
    if not all(isinstance(good_f, bool) for good_f in subject_db.values()):
        return "'subjects' holds what is no bool"
    return None


def _fault_of_list(message):
    """RETURN: None, where every finding and every recorded subject of
    'message' is of its form; str, else: what is wrong."""
    for finding in message["findings"]:
        if not isinstance(finding, dict): return "a finding is no object"
        fault = fault_of_keys(finding, _FINDING_DB, "a finding")
        if fault is not None: return fault
        if finding["side"] not in SIDE_TUPLE:
            return "a finding's side is '%s'" % finding["side"]
    if not all(isinstance(name, str) for name in message["recorded"]):
        return "'recorded' holds what is no name"
    return None


def _fault_of_cost(cost):
    """RETURN: None, where 'cost' is None or of its form; str, else: what is
    wrong."""
    if cost is None: return None
    fault = fault_of_keys(cost, _COST_DB, "'cost'")
    if fault is not None: return fault
    if not all(isinstance(name, str) for name in cost["created"]):
        return "'created' of 'cost' holds what is no name"
    return None
