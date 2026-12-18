"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE
       THE TELL SERVICE -- 'hwut.report.details': ONE test, packed whole.

DESCRIPTION
       Everything a conversation about one test needs, in one dump on
       stdout: the METADATA, the SOURCE of the test application, the
       accepted GOOD, the produced OUT -- and the CADENCE, when the
       store recorded it. Made for handing a test to another pair of
       eyes, human or AI, without them asking for file after file.

           hwut.report.details [<wish>] [TEST-APP [CHOICE]]
                                                the pack of every case
                                                the wish selects (E-52);
                                                when a cadence
                                                sidecar exists, each
                                                line of its stream is
                                                prefixed '<delta-t>:'
           hwut.report.details TEST-APP [CHOICE] -r     the files VERBATIM
                                                ('--raw'): no cadence
                                                prefixes, raw sidecars
                                                and timing sections
                                                included
           hwut.report.details TEST-APP [CHOICE] --cov-dir <directory>
                                                READ COVERAGE from that
                                                output directory of
                                                'hwut.cov.run' (coverage
                                                D-42). Without it the
                                                nearest 'hwut.coverage/'
                                                from the test directory
                                                upward is read; where
                                                none stands, no coverage
                                                is shown
           hwut.report.details TEST-APP [CHOICE] --no-coverage
                                                LEAVE OUT the coverage
                                                section. It stands BY
                                                DEFAULT where a coverage
                                                directory names the
                                                test run: a report
                                                says WHAT broke, and
                                                coverage says WHICH
                                                LINES the run actually
                                                executed -- together
                                                they narrow a search
                                                from a repository to a
                                                few hundred lines
                                                (coverage D-24)

       THE BOOKKEEPER OWNS THE NAMING. This face resolves NOTHING by
       hand: 'nominal_path', 'candidate_path', 'raw_path' and
       'timing_path' answer where every record of a key lives, and the
       key is (test, choice, subject) with 'test' the source file's
       STEM -- what RECORDING uses ('operations/session.py':
       configuration.stem). A second spelling of that law here would
       be a second law; there is one.

       Whatever exists is packed; what does not is SAID in the
       metadata -- absence reported, never guessed (the house law).

       THE HEAD IS A FORMAL INPUT. It names WHERE the test stands --
       the directory relative to 'HWUT_ROOT/setup.conf', the one ground
       every reader shares -- WHAT ran, and BOTH readings, which are
       two questions and get two fields:

           verdict:        what the COMPARISON found, or that none
                           could be made
           status report:  what the RECORDS say -- which of OUT and
                           GOOD stand

       ONE FIELD ANSWERING BOTH is how a test that never ran comes to
       be read as a test that failed. A missing provision is a RESULT,
       and it is stated as one.

       MACHINE-FREE: relative names and byte counts only -- no absolute
       paths, no dates -- so a pack can be compared, stored, or pasted
       without freezing one machine into it.

       THE WORDS ARE EVERY STORE-READING FACE'S ('services/_cases.py'):
       a test, a test and a choice, a path that enters its directory
       (E-47), '--glob', '--label', '--fail', '--directory' for one
       directory, the tree below the cwd otherwise. Several cases:
       several packs, one after the other, walk order.

       Rendering goes to STDOUT; exit 0 with a pack, 3 where nothing is
       selected, 2 on an unusable request.
______________________________________________________________________________
"""
import io
import os
import sys
import json
import argparse
from pathlib import Path


#  THE IMPORT CALL -- see 'services/_config.py': it does the walk-up;
#  the face adopts its package (PEP 366). Dead under '-m', which is
#  how the launcher runs it. A DOTTED FACE LIVES TWO LEVELS DOWN
#  ('services/lib/report/'), so the package it adopts says so.
if __package__ in (None, ""):
    import _config
    __package__ = _config.PACKAGE + ".lib.report"
from ..._exit import E_ExitCode  # delayed past _config adoption
from hwut.auxiliary.shown_path import shown_path


def bookkeeper_of(directory):
    """
    RETURN: Bookkeeper, the one that owns naming in that directory.

    Imported here, not at module scope: the face runs by path as well
    as by module, and the import must follow the '_config' adoption.
    """
    from ....engine.bookkeeper.api import Bookkeeper
    #  TOLD WHICH TESTS SHARE A NOMINAL (bookkeeper B-30), from the
    #  directory's own applications; untold where it cannot be read.
    try:
        from ....engine.orchestrator.exploration import selection
        from ....engine.orchestrator.exploration.explorer import explore
        from ....engine.orchestrator.exploration.tree_explorer import \
                                                             ascended_spec
        inherited, _ = ascended_spec(directory)
        return Bookkeeper(directory, selection.naming_of(
                   explore(directory, inherited=inherited).app_set))
    except Exception:                                      # noqa: BLE001
        return Bookkeeper(directory)


def _differing_tuple(directory, bookkeeper, test, choice, shared_tuple,
                     good_db, out_db):
    """
    RETURN: tuple of str, the subjects that differ, sorted -- each extra
            file as the book's row says (run O-64), stdout judged here
            by compare's engine under the test's own configuration;
            None, where stdout cannot be judged here (the reading fails):
            then nobody is named who might not differ.
    """
    differing = [key.partition("//")[2]
                 for key, run in bookkeeper.file_result_tuple(test, choice)
                 if run.get("verdict") is not None
                 and not run["verdict"].passed_f]
    if "stdout" in shared_tuple:
        equivalent_f = _stdout_equivalent_f(directory, test, choice,
                                            good_db["stdout"],
                                            out_db["stdout"])
        if equivalent_f is None: return None
        if not equivalent_f: differing.append("stdout")
    return tuple(sorted(name for name in differing if name in shared_tuple))


def _stdout_equivalent_f(directory, test, choice, good_path, out_path):
    """
    RETURN: True,  the stdout OUT is equivalent to its GOOD under the
                   test's configuration, as the run judged it;
            False, it is not;
            None,  it cannot be judged here.
    """
    import asyncio
    from ....engine.compare.api import Configuration, is_equivalent
    from ....engine.orchestrator.exploration.explorer import explore
    from ....engine.orchestrator.exploration.tree_explorer import \
                                                         ascended_spec
    from ....engine.orchestrator.run.adapter import test_configuration_of
    try:
        inherited, _ = ascended_spec(directory)
        app_set = explore(directory, inherited=inherited).app_set
        app = app_set.app_db.get(test)
        setup = None
        if app is not None:
            configuration = test_configuration_of(
                app, directory,
                language_setup=app_set.directory_spec.language_setup)
            setup = configuration.choice_configuration(choice).compare
        if setup is None: setup = Configuration()
        texts = []
        for path in (out_path, good_path):
            with io.open(os.path.join(directory, path), "r",
                         encoding="utf-8") as handle:
                texts.append(handle.read())
        return bool(asyncio.run(is_equivalent(setup, io.StringIO(texts[0]),
                                              io.StringIO(texts[1]))))
    except Exception:                                      # noqa: BLE001
        return None


def judgement_text(bookkeeper, test, choice, subject_tuple,
                   differing_tuple=None):
    """
    RETURN: str, the run's JUDGEMENT of the case, as the book records it:
                 'OUT equivalent to GOOD: <subjects>' where it passed,
                 'OUT not equivalent to GOOD (<the reason's phrase>):
                 <subjects>' where it failed, 'not judged -- <why>' where
                 the book holds no verdict or one that is neither.

    EQUIVALENT OR NOT, NOTHING ELSE (ruled 2026-10-21, the book's D-33):
    byte identity is no judgement -- a special case of equivalence that
    happens by factors nobody controls. The bytes are never compared
    here; the comparison is the run's, and the book holds what it found.
    """
    from ....engine.display.word import phrase, QUIET_REASON_SET
    entry   = bookkeeper.result(test, choice)
    verdict = None if entry is None else entry.get("verdict")
    shown   = ", ".join(subject_tuple)
    #  ONLY WHAT DIFFERS IS NAMED where the run failed (the book writers,
    #  2026-12-13): every subject was named, one of four differing.
    if verdict is not None and verdict.failed_f and differing_tuple:
        shown = ", ".join(differing_tuple)
    if verdict is None:
        return "not judged -- the book holds no verdict; 'hwut.run' judges"
    if verdict.passed_f:
        return "OUT equivalent to GOOD: %s" % shown
    if verdict.failed_f:
        report = entry.get("report") or ""
        if differing_tuple == () and report \
           and report not in QUIET_REASON_SET:
            #  EVERY SUBJECT AGREES and the case failed all the same --
            #  an exit status, a stderr: the reason alone is the verdict.
            return "failed (%s); OUT equivalent to GOOD: %s" \
                   % (phrase(report), ", ".join(subject_tuple))
        #  A PLAIN DIFFERENCE SAYS NOTHING MORE (its phrase would only
        #  repeat it); any other reason is named.
        return "OUT not equivalent to GOOD%s: %s" % (
            " (%s)" % phrase(report)
            if report and report not in QUIET_REASON_SET else "", shown)
    return "not judged -- the book says '%s'" % verdict.name


def subject_tuple_of(bookkeeper, test, choice):
    """
    RETURN: tuple, the subjects recorded for that key, sorted -- the
            names under the candidate's stem with the sidecars
            ('.raw', '.times', '.when') left out; empty where the run
            recorded nothing.
    """
    from ....engine.bookkeeper.api import SUBJECT_BY_SUFFIX_DB
    probe     = bookkeeper.candidate_path(test, choice, "s")
    base      = probe.parent
    stem      = probe.name[:-1]
    if not base.is_dir(): return ()
    name_list = []
    for path in base.iterdir():
        name = path.name
        if not name.startswith(stem):                          continue
        #  '.cover' is the coverage record, BINARY (coverage D-20): it
        #  is not a subject, and its presentation is the COVERAGE
        #  section. Packing the bytes would put a blob in a pack meant
        #  to be read.
        if name.endswith((".raw", ".times", ".when", ".cover")): continue
        #  THE FILE WEARS A SUFFIX; THE SUBJECT HAS A NAME. 'x--c.txt'
        #  is the STDOUT subject, not a 'txt' one -- the bookkeeper
        #  holds the table, and it is read here in reverse.
        suffix = name[len(stem):]
        name_list.append(SUBJECT_BY_SUFFIX_DB.get(suffix, suffix))
    return tuple(sorted(name_list))


def find_records(directory, application, choice):
    """
    RETURN: dict, section name -> path RELATIVE to 'directory', for
            every record of this test/choice that EXISTS -- nominal,
            candidate, and the '.raw'/'.times' sidecars beside it.

    Every path comes from the BOOKKEEPER; this function spells no key
    itself. 'application' is the source file as the user typed it
    ('demo.py'); the key uses its STEM, which is what recording used.
    """
    bookkeeper = bookkeeper_of(directory)
    test       = os.path.basename(application)
    root       = Path(directory)
    found      = {}

    def take(section, path):
        """RETURN: None. Keeps the first hit of a section, and packs no
        path twice under two names."""
        if section in found:                    return
        if not path.is_file():                  return
        try:    relative = shown_path(path.relative_to(root))
        except ValueError:
            relative = shown_path(path)
        if relative in found.values():          return
        found[section] = relative

    for subject in subject_tuple_of(bookkeeper, test, choice):
        take("good %s" % subject,
             bookkeeper.nominal_path(test, choice, subject))
        take("out %s" % subject,
             bookkeeper.candidate_path(test, choice, subject))
        take("out raw %s" % subject,
             bookkeeper.raw_path(test, choice, subject))
        take("out timing %s" % subject,
             bookkeeper.timing_path(test, choice, subject))

    #  A nominal may stand where no candidate does -- an accepted test
    #  that has not been run here. Ask for the usual subjects too.
    for subject in ("stdout",):
        take("good %s" % subject,
             bookkeeper.nominal_path(test, choice, subject))
    #  A '.link' IN THE NOMINAL'S PLACE (bookkeeper B-32): the link is the
    #  case's own file, and the text it names is shown beside it.
    from ....engine.bookkeeper.api import LinkFault, link_path_of, link_target
    link = link_path_of(bookkeeper.nominal_path(test, choice, "stdout"))
    if link is not None:
        take("good link", link)
        try:               take("good stdout",
                                Path(shown_path(os.path.relpath(str(link_target(link))))))
        except LinkFault:  pass

    #  THE ERROR WITNESS. 'OUT/' witnesses the LAST RUN, and where that
    #  run wrote to stderr it left '<key>.err' there -- cleared before
    #  every execution, written only on occurrence, so its PRESENCE is
    #  the statement. Never a subject (E-5): not compared, not a
    #  nominal, not named in 'output'. Asked for by name, because
    #  nothing discovers it.
    take("err", bookkeeper.error_witness_path(os.path.splitext(test)[0],
                                              choice))
    return found


def annotate(text, delta_list):
    """
    RETURN: str, 'text' with each line prefixed '<delta-t>:' from
            'delta_list' -- the cadence written INTO the stream. Lines
            beyond the recorded deltas carry '-:' (said, not guessed).
    """
    line_list = text.splitlines()
    out_list  = []
    for i, line in enumerate(line_list):
        delta = ("%.6f" % delta_list[i]) if i < len(delta_list) else "-"
        out_list.append("%s:%s" % (delta, line))
    return "\n".join(out_list) + ("\n" if text.endswith("\n") else "")


def load_timing(path):
    """
    RETURN: list, the delta list of a '.times' sidecar (store.py
            'write_timing' wrote it); [] when unreadable.
    """
    try:
        with io.open(path, "r", encoding="utf-8") as file_handle:
            return list(json.load(file_handle).get("delta_list", []))
    except (OSError, ValueError):
        return []


def coverage_directory_of(directory, stated=None):
    """
    RETURN: str, the coverage output directory this report reads
            (coverage D-42): the one 'stated' ('--cov-dir'); else the
            nearest 'hwut.coverage/' found from 'directory' upward.
            None, where none is stated and none is found.
    """
    from ....engine.coverage.api import DEFAULT_DIRECTORY_NAME
    if stated: return os.path.abspath(stated)
    here = os.path.abspath(directory)
    while True:
        candidate = os.path.join(here, DEFAULT_DIRECTORY_NAME)
        if os.path.isdir(candidate): return candidate
        above = os.path.dirname(here)
        if above == here: return None
        here = above


def coverage_section_text(directory, application, choice, cov_dir=None):
    """
    RETURN: str, the coverage of that test run, read from the coverage
            output directory (coverage D-42): its test run id, then per
            source file it reached what it did NOT execute -- what a
            failing run did not reach is what a reader is looking for
            -- and what it executed.
            None, where no coverage directory is stated or found, or
            the one found names no such test run: absence is not
            reported as an empty measurement.

    'cov_dir' is '--cov-dir'; None searches 'hwut.coverage/' from the
    test directory upward.
    """
    from ....engine.coverage.api import Output, OutputRefused, root_of

    output_directory = coverage_directory_of(directory, cov_dir)
    if output_directory is None: return None
    root = root_of(output_directory)
    if root is None: return None
    relative = os.path.relpath(os.path.abspath(directory), root) \
                 .replace(os.sep, "/")
    try:
        output = Output(output_directory)
        found  = output.of_run(relative, application, choice)
    except OutputRefused as refusal:
        return "test run: <unread>\n%s" % refusal
    if found is None: return None

    def spans(range_tuple):
        """RETURN: str, the ranges as 'first..last', ',' between."""
        return ", ".join("%i..%i" % (b, e - 1) if e - b > 1 else "%i" % b
                         for b, e in range_tuple) or "-"

    run_id    = output.run_db[(relative, application, choice or None)]
    line_list = ["test run: %s" % run_id, ""]
    if not found:
        line_list.append("this run executed no line of any gathered "
                         "source")
        return "\n".join(line_list)
    line_list.append("NOT EXECUTED by this run:")
    for source, _, not_executed in found:
        line_list.append("  %-44s %s" % (source, spans(not_executed)))
    line_list.append("")
    line_list.append("EXECUTED by this run:")
    for source, reached, _ in found:
        line_list.append("  %-44s %s" % (source, spans(reached)))
    return "\n".join(line_list)


def _subject_db(record_db, prefix):
    """
    RETURN: dict, SUBJECT NAME -> relative path, for every record of
            this kind that is a stream in its own right -- the raw
            sidecars and the timing sections are not, AND STDERR IS
            NOT (E-5: never a nominal, never compared). stderr is
            SHOWN by 'find_records' and must not reach the verdict or
            the status line, which speak about SUBJECTS.

    The section names read '<kind> <subject>', so the subject is what
    stands after the kind: 'good stdout' -> 'stdout'.
    """
    return {key[len(prefix):]: path
            for key, path in record_db.items()
            if key.startswith(prefix)
            and " raw " not in key and " timing " not in key
            and key != "err" and key != "good link"}


def _both_text(good_db, out_db):
    """
    RETURN: str, which subjects stand on both sides and which on one
            -- a pack states what it has, and a subject recorded but
            never accepted is a fact a bug hunter wants at the head,
            not left to be inferred from the file list.
    """
    shared = sorted(set(good_db) & set(out_db))
    lonely = sorted(set(good_db) ^ set(out_db))
    text   = ", ".join(shared) if shared else "no shared subject"
    if lonely: text += "; one side only: %s" % ", ".join(lonely)
    return text


def _place(directory):
    """
    RETURN: str, where this test stands, RELATIVE TO THE TREE'S
            BOUNDARY -- the directory holding 'HWUT_ROOT/setup.conf', which
            is the one place every reader of a pack shares. '.' where
            the test sits at the boundary itself.
            "<no 'HWUT_ROOT/setup.conf' above>" where the directory stands
            in no tree: said, never guessed at, and never an absolute
            path -- a pack is MACHINE-FREE.
    """
    import os.path as _p
    from hwut.engine.orchestrator.exploration.tree_explorer \
        import RootConfMissing, root_conf_directory
    try:
        boundary = root_conf_directory(directory)
    except RootConfMissing:
        return "<no 'HWUT_ROOT/setup.conf' above>"
    relative = _p.relpath(_p.abspath(directory), boundary)
    return relative.replace(os.sep, "/")


def refresh(directory, application, choice):
    """
    RETURN: str, one line for the pack's header saying how the
            recording stands against its source -- 'stale (A.1) ...
            -- 'hwut.play' records afresh' where the source is younger,
            'current (A.2) ...' where it is not; None where the channel
            could not be asked (no tree, no such test), and the pack
            shows what stands, as it always did.

    IT RUNS NOTHING (services E-165): only 'hwut.run' and 'hwut.play'
    make a recording. The channel is asked for its DECISION alone
    ('provider_of(refresh=True)'), and the decision is said. MEASURED
    2026-10-22 before (E-40): where the recording was stale, this face
    ran the test and replaced the recording a later 'hwut.accept' would
    bless -- unseen.
    """
    from ....engine.orchestrator.exploration import selection
    from ....engine.orchestrator.exploration.task_list import SelectionError
    from ....engine.orchestrator.plan.wish import (parse_wish,
                                                                with_targets,
                                                                WishError)
    from ....engine.operations import subject_provision
    from ....engine.orchestrator.run.adapter import test_configuration_of
    from ....engine.bookkeeper.api import Store
    try:
        wish, _ = parse_wish([])
        wish    = with_targets(wish, [application] if choice is None
                                     else [application, choice])
        found   = selection.of_directory(directory, wish, None, base_f=True)
    except (SelectionError, WishError, OSError):
        return None
    result     = found.result_db.get(".")
    bookkeeper = found.bookkeeper_db.get(".")
    if result is None or bookkeeper is None: return None
    if application not in result.app_set.app_db: return None
    store          = Store(bookkeeper)
    language_setup = result.app_set.directory_spec.language_setup
    configuration  = test_configuration_of(result.app_set.app_db[application],
                                           directory,
                                           language_setup=language_setup)
    said = []
    for entry in found.case_list:
        case = entry.case
        if case.source_file != application: continue
        if choice is not None and case.choice != choice: continue
        _, decision = subject_provision.provider_of(configuration, store,
                                                    case.choice, refresh=True)
        #  A PACK IS MACHINE-FREE: the decision names the file it
        #  compared by its anchored path; the pack says it relative
        #  to the test directory.
        because = decision.because.replace(
                      os.path.abspath(directory) + os.sep, "")
        word = decision.what
        #  AN UNENFORCEABLE CAP REFUSES THE RUN (exploration R-80).
        from ....engine.orchestrator.plan import confinement
        reason = confinement.refusal_of(result.app_set, application,
                                        case.choice)
        if word is subject_provision.E_Decision.PROVIDE \
           and reason is not None:
            said.append("not run -- %s" % reason.split(" => ")[0])
        elif word is subject_provision.E_Decision.PROVIDE:
            said.append("stale %s -- 'hwut.play' records afresh" % because)
        else:
            said.append("current %s" % because)
    return "; ".join(said) if said else None


def _byte_line(directory, subject, good_path, out_path):
    """
    RETURN: str, where the bytes of a file subject that is not UTF-8
                 first differ from its GOOD;
            None, where both are UTF-8, or the bytes are equal, or a
                 file cannot be read.
    """
    if subject == "stdout": return None
    from ....engine.operations.run.stage_execute import bytes_subject_f
    from ....engine.operations.consume.equivalence_check \
         import byte_difference_of
    text_list = []
    for path in (out_path, good_path):
        try:
            with io.open(os.path.join(directory, path), "rb") as handle:
                text_list.append(handle.read().decode("utf-8",
                                                      "surrogateescape"))
        except OSError:
            return None
    out, good = text_list
    if bytes_subject_f(subject, out, good):
        if out == good: return None
        return byte_difference_of(subject, out, good)
    #  A FILE OF THE BANK OF FORMATS (run O-64): its own sentence -- with
    #  the exact numbers, the tolerance being the test's, not this page's.
    from ....engine.operations.run.stage_execute import text_name_f
    if text_name_f(subject): return None
    from ....engine.compare.formats import compare
    ok, said = compare(subject, out, good)
    return None if ok else said


def _after(line_list, head):
    """RETURN: str, what follows 'head' on the first line of 'line_list'
    that starts with it."""
    return next(line for line in line_list
                if line.startswith(head))[len(head):]


def build_pack(directory, application, choice, raw_f,
               coverage_f=True, provision_line=None, cov_dir=None,
               as_db_f=False):
    """
    RETURN: str, the whole pack: metadata first, then one delimited
            section per file -- source, GOOD, OUT (cadence-prefixed
            when a '.times' sidecar pairs with a stream and '-raw' was
            not asked), raw and timing sections verbatim under '-raw'.
            dict, where 'as_db_f': the same pack as the structure of
            '--format json' (intend/55 o-2) -- the same fields, the
            same sections, nothing that the text does not carry.
    """
    record_db   = find_records(directory, application, choice)
    source_path = os.path.join(directory, application)

    def read(relative_path):
        """RETURN: str, the file's text, a byte that is not UTF-8 and a
        control character marked where they stand ('((\\xff))', run
        O-61; '((\\x1b))', B-53)."""
        from ....engine.operations.run.core import marked_line, shown
        with io.open(os.path.join(directory, relative_path), "rb") \
             as file_handle:
            return shown(marked_line(file_handle.read()))

    #  -- metadata ------------------------------------------------------
    #  THE HEAD NAMES THE PLACE, THE SUBJECT AND BOTH READINGS. A pack
    #  is a FORMAL INPUT: a bug hunter reading it must be able to say
    #  WHERE this ran, WHAT ran, and -- separately -- what the
    #  comparison found and what the records say. The two are not one
    #  question, and one field answering both is how a test that never
    #  ran gets read as a test that failed.
    good_db = _subject_db(record_db, "good ")
    out_db  = _subject_db(record_db, "out ")

    #  THE VERDICT is what a COMPARISON found -- and a comparison is
    #  BETWEEN ONE SUBJECT AND ITS OWN NOMINAL. Pairing whichever
    #  'out' key came first against whichever 'good' key came first
    #  compares stderr against stdout and calls two identical streams
    #  different. Where no subject stands on both sides, no comparison
    #  was possible, and the verdict says so rather than borrowing the
    #  status report's words.
    shared_tuple = tuple(sorted(set(good_db) & set(out_db)))
    if not shared_tuple:
        verdict = "none -- no comparison was possible"
    else:
        bookkeeper = bookkeeper_of(directory)
        verdict = judgement_text(bookkeeper, application, choice,
                                 shared_tuple,
                                 _differing_tuple(directory, bookkeeper,
                                                  application, choice,
                                                  shared_tuple, good_db,
                                                  out_db))

    #  THE STATUS REPORT is what the RECORDS say: which streams stand.
    #  A missing provision is a RESULT, stated as one.
    if good_db and out_db:
        status = "run and accepted -- both records stand (%s)" \
                 % _both_text(good_db, out_db)
    elif out_db:
        status = "never accepted -- the OUT stands, no GOOD (%s)" \
                 % ", ".join(sorted(out_db))
    elif good_db:
        status = "not run here -- the GOOD stands, no OUT (%s)" \
                 % ", ".join(sorted(good_db))
    else:
        status = "nothing recorded -- neither OUT nor GOOD"

    #  A FILE SUBJECT THAT IS NOT UTF-8 IS COMPARED BYTE FOR BYTE (run
    #  O-61): where its bytes differ, the first difference is said.
    byte_list = []
    for subject in shared_tuple:
        line = _byte_line(directory, subject, good_db[subject],
                          out_db[subject])
        if line is not None: byte_list.append(line)

    line_list = ["==[ HWUT TEST REPORT ]%s" % ("=" * 56),
                 "directory:     %s" % _place(directory),
                 "test:          %s" % application,
                 "choice:        %s"
                 % (choice if choice is not None else "<none>"),
                 "verdict:       %s" % verdict] \
              + ["differs:       %s" % line for line in byte_list] \
              + [
                 "status report: %s" % status]
    if provision_line is not None:
        line_list.append("provision:     %s" % provision_line)
    line_list.append("files:")
    file_list = []
    if os.path.isfile(source_path):
        file_list.append({"path": application, "role": "source",
                          "bytes": os.path.getsize(source_path)})
    else:
        file_list.append({"path": application, "role": "source",
                          "bytes": None})
    if os.path.isfile(source_path):
        line_list.append("  %-40s %6i bytes  (source)"
                         % (application,
                            os.path.getsize(source_path)))
    else:
        line_list.append("  %-40s MISSING       (source)" % application)
    for section in sorted(record_db):
        relative_path = record_db[section]
        file_list.append({"path": relative_path, "role": section,
                          "bytes": os.path.getsize(
                              os.path.join(directory, relative_path))})
        line_list.append("  %-40s %6i bytes  (%s)"
                         % (relative_path,
                            os.path.getsize(os.path.join(directory,
                                                         relative_path)),
                            section))
    timing_db = {k: record_db[k] for k in record_db if " timing " in k}
    coverage_text = coverage_section_text(directory, application, choice,
                                          cov_dir) \
                    if coverage_f else None
    line_list.append("coverage: %s"
                     % ("left out ('--no-coverage')" if not coverage_f
                        else coverage_text.splitlines()[0].replace(": ", " ", 1)
                             if coverage_text else "none recorded"))
    line_list.append("cadence: %s"
                     % ("as '<delta-t>:<line>' prefixes"
                        if timing_db and not raw_f else
                        "sections verbatim" if timing_db else
                        "none recorded"))

    #  -- sections ------------------------------------------------------
    section_list = []

    def section(title, text):
        """RETURN: None. Appends one delimited section."""
        section_list.append({"title": title, "text": text.rstrip("\n")})
        line_list.append("")
        line_list.append("==[ %s ]%s" % (title,
                                         "=" * max(1, 74 - len(title))))
        line_list.append(text.rstrip("\n"))

    if coverage_text is not None:
        section("COVERAGE", coverage_text)

    if os.path.isfile(source_path):
        section("SOURCE: %s" % application, read(application))

    for key in sorted(record_db):
        relative_path = record_db[key]
        if " timing " in key:
            if raw_f: section("TIMING (verbatim): %s" % relative_path,
                              read(relative_path))
            continue
        if " raw " in key and not raw_f:
            continue                    # raw rides only under '-raw'
        text = read(relative_path)
        #  The cadence belongs to the RAW stream (store.py: one delta
        #  per raw line); annotate the stream its sidecar names.
        if not raw_f:
            base_key    = key.replace(" raw ", " ")
            timing_key  = ("%s timing %s"
                           % tuple(base_key.split(" ", 1))
                           if " " in base_key else None)
            delta_list  = load_timing(os.path.join(
                              directory, timing_db[timing_key])) \
                          if timing_key in timing_db else []
            if delta_list:
                text = annotate(text, delta_list)
        #  THE ERROR WITNESS CARRIES NO PATH IN ITS TITLE, as COVERAGE
        #  does not: the file listing above states every path once, and
        #  once is where a path belongs.
        section("ERR" if key == "err"
                else "%s: %s" % (key.upper(), relative_path), text)

    if as_db_f:
        return {"directory": _place(directory), "test": application,
                "choice": choice, "verdict": verdict,
                "differs": byte_list, "status": status,
                "provision": provision_line, "files": file_list,
                "coverage": _after(line_list, "coverage: "),
                "cadence":  _after(line_list, "cadence: "),
                "sections": section_list}
    return "\n".join(line_list) + "\n"


def main(argv=None):
    """
    RETURN: int, the exit code -- 0 a pack was written; 141 the reader
            left early; 2 unusable request.

    The pack goes to stdout ('hwut.report.details x.py c > pack.txt' or straight
    into a clipboard); the pipe is the design, so a reader that leaves
    early is an ordinary ending.
    """
    try:
        return _main(argv)
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return E_ExitCode.SIGPIPE


def _main(argv):
    """
    RETURN: int, the exit code -- 'main' without the pipe guard: OK
            with at least one pack, EMPTY where the wish selects no
            case, REFUSED where the words cannot be read.

    THE WISH (E-52): the words are every store-reading face's --
    'hwut.report.details demo.py basic', 'hwut.report.details a/TEST/demo.py' (entered,
    E-47), '--glob', '--label', '--fail', '--directory' -- and every
    selected case is packed in turn, walk order, each pack whole.
    """
    from ....engine.orchestrator.plan.wish import parse_wish, WishError
    from ..._cases                        import select
    if argv is None: argv = sys.argv[1:]
    err = lambda t: sys.stderr.write(t + "\n")
    try:
        wish, rest_list = parse_wish(list(argv))
    except WishError as error:
        err("REFUSED: %s" % error)
        return E_ExitCode.REFUSED
    parser = argparse.ArgumentParser(
        prog="hwut.report.details",
        description="Pack a test whole -- metadata, source, GOOD, OUT "
                    "and cadence -- for handing to another pair of "
                    "eyes, human or AI. Every case the wish selects, "
                    "one pack each.")
    parser.add_argument("word", nargs="*",
                        help="a test application, a test and a choice, "
                             "any wish word; a path enters its directory")
    parser.add_argument("--directory", default=None,
                        help="ONE test directory (default: the tree "
                             "below the cwd)")
    parser.add_argument("-r", "--raw", action="store_true",
                        help="files verbatim: no cadence prefixes, raw "
                             "sidecars and timing sections included")
    parser.add_argument("--no-coverage", action="store_true",
                        help="leave out the coverage section; it stands "
                             "by default where a coverage directory "
                             "names the test run")
    parser.add_argument("--cov-dir", default=None, metavar="directory",
                        help="the coverage output directory of "
                             "'hwut.cov.run' (default: the nearest "
                             "'hwut.coverage/' from the test directory "
                             "upward)")
    parser.add_argument("--format", default="text", choices=("text", "json"),
                        help="'json': the packs as one structure "
                             "(intend/55 o-2)")
    if "--help" in argv or "-h" in argv:
        from ..._core import man_page
        print(man_page(parser.prog, parser.format_help(), usage=USAGE))
        return E_ExitCode.OK
    arguments = parser.parse_args(rest_list)
    json_f = arguments.format == "json"
    pack_list = []

    selected, code = select(wish, arguments.word,
                            arguments.directory or ".",
                            arguments.directory is not None, err, USAGE)
    if selected is None: return code
    if not selected.where_list:
        err("EMPTY: the wish selects no case")
        return E_ExitCode.EMPTY
    for where in selected.where_list:
        whole = selected.whole(where)
        for case in selected.case_db[where]:
            application = case.source_file
            provision_line = refresh(whole, application, case.choice)
            pack = build_pack(whole, application, case.choice,
                              arguments.raw, not arguments.no_coverage,
                              provision_line=provision_line,
                              cov_dir=arguments.cov_dir, as_db_f=json_f)
            if json_f: pack_list.append(pack)
            else:      sys.stdout.write(pack)
    if json_f:
        from ..machine import envelope, dumped
        sys.stdout.write(dumped(envelope("hwut.report.details",
                                         {"pack_list": pack_list})) + "\n")
    return E_ExitCode.OK


USAGE = ("usage: hwut.report.details [<wish>] [<test> [<choice>]] [--directory=<path>] "
         "[-r|--raw] [--no-coverage] [--cov-dir <directory>] "
         "[--format=text|json]")


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded("hwut.report.details", main))
