#! /usr/bin/env python3
#
# @hwut {
#     title:      "The Bookkeeper: the naming, the base, the verdicts"
#     choices {
#         damage      { requirements: ["engine.bookkeeper.protected_base"] }
#         divergence  { requirements: ["engine.bookkeeper.divergence_on_call"] }
#         naming      { requirements: ["engine.bookkeeper.record_naming"] }
#         overwrite   { requirements: ["engine.bookkeeper.one_row_per_choice"] }
#         protection  { requirements: ["engine.bookkeeper.protected_base"] }
#         record      { requirements: ["engine.bookkeeper.decision_only_book"] }
#         reproduce   { requirements: ["engine.bookkeeper.decision_only_book", "engine.bookkeeper.one_row_per_choice"] }
#         setup_delta { requirements: [] }
#         one_act     { requirements: ["engine.bookkeeper.one_locked_act", "engine.bookkeeper.healed_through_the_door"] }
#         stain       { requirements: ["engine.bookkeeper.stain_cell"] }
#         platform    { requirements: ["engine.bookkeeper.platform_cell"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*",
#                              "'( and no __dict__ for setting new attributes)?$"] }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

THE BOOKKEEPER: THE NAMING, THE BASE, AND THE DIVERGENCE VERDICTS.

    UNIT     'Bookkeeper' -- one test directory's book, behind one
             adapter.

    CAUSAL CONTRACT
             a key names a record's file; an entry is DERIVED from the
             result, the configuration and the goal; one entry per
             (test, choice, operation), overwritten; the attribution
             record becomes durable; divergence is answered ON CALL and
             never edits the book.

    CONSISTENCY CONTRACT
             the base is write-protected after every write; a damaged
             base is refused (B-44); a missing one reads as empty and a
             later write recovers it; a
             declared name never recorded raises no complaint.

    Each choice prints the whole picture, so wrongness is visible.
______________________________________________________________________________
"""
import asyncio
import json
import os
import stat
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__),
                                "..", "..", "..", "..", ".."))

from   config import HwutRunner                                  # noqa F401,E402

from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.engine.bookkeeper.observation import ObservationDb   # noqa E402
from hwut.engine.bookkeeper.configuration import E_TestVerdict   # noqa E402
from hwut.engine.bookkeeper.bookkeeper import (    # noqa E402
                                           Bookkeeper,
                                           compare_setup_delta,
                                           BOOK_FILE_NAME, unstable_f,
                                           RegisterFault)
from hwut.engine.operations.configuration import (TestConfiguration,  # noqa E402
                                           TestChoiceConfiguration,
                                           E_SourceKind)
from hwut.engine.operations.report import (TestResult,     # noqa E402
                                           Comparison)
from hwut.engine.operations.result import E_TestRunResult  # noqa F401,E402
from hwut.engine.operations.run.core import Run             # noqa E402
from hwut.engine.operations.session import E_Goal           # noqa E402
from hwut.engine.procsitter.api import ProcsitterConfig # noqa E402
from hwut.auxiliary.shown_path import marked_path, shown_path  # noqa E402


def _check(pair_list):
    """
    RETURN: True,  every claim held.
            False, at least one did not.

    Prints one line per claim, so the reader sees which.
    """
    all_f = True
    for verdict, claim in pair_list:
        print("  %s: %s" % ("OK  " if verdict else "FAIL", claim))
        all_f = all_f and verdict
    return all_f


def _verdict(ok, message):
    """RETURN: None. The choice's last line: SUCCESS, or the failure."""
    print(("SUCCESS: %s" if ok else "FAILURE: %s") % message)


def _place(content):
    """
    RETURN: str, a test directory holding 'demo.py' with 'content'.
    """
    directory = tempfile.mkdtemp(prefix="hwut_book_")
    with open(os.path.join(directory, "demo.py"), "w") as fh:
        fh.write(content)
    return directory


def _born(directory, choice_db=None):
    """
    RETURN: None. Every choice of 'demo' holds its register id -- as the
            first accept issues it (README 4): a verdict's row in the
            revision's record is keyed by it (intend/53 V-8, B-35).
    """
    bookkeeper = Bookkeeper(directory)
    for choice in (choice_db or {None: None}):
        bookkeeper.run_id_of("demo", choice, allocate_f=True)


def _configured(directory, choice_db=None):
    """
    RETURN: TestConfiguration, INTERPRETED 'demo.py' in 'directory', each
            choice holding its id ('_born').
    """
    _born(directory, choice_db)
    return TestConfiguration(
        source_file    = "demo.py",
        source_kind    = E_SourceKind.INTERPRETED,
        test_directory = directory,
        caps           = ProcsitterConfig(max_wall_clock_sec=20.0),
        interpreter    = ["python3", "-u"],
        choice_db      = choice_db
                         or {None: TestChoiceConfiguration()})


def _ran(configuration, choice_name=None):
    """
    RETURN: TestResult, of one REAL run of the configuration -- real
            provision, real attribution record, a verdict of True with
            report OK stated by a matching comparison.
    """
    provided = asyncio.run(Run(configuration, choice_name).provide())
    return TestResult(name       = configuration.stem,
                      provision  = provided.provision,
                      comparison = Comparison({"stdout": True}))


def test_naming():
    """The naming turns (test, choice, subject) into the file that
    carries it: nominal under GOOD/, candidate under 'TMP/store/'
    (the store's OWN ground, apart from the test's 'OUT/'), the raw and
    cadence sidecars beside the candidate."""
    book = Bookkeeper("/place")
    with_choice = book.nominal_path("parse", "basic", "stdout")
    without     = book.nominal_path("parse", None, "stdout")
    candidate   = book.candidate_path("parse", "basic", "stdout")
    raw         = book.raw_path("parse", "basic", "stdout")
    cadence     = book.timing_path("parse", "basic", "stdout")

    print("INSPECT: with choice = %s" % marked_path(os.path.relpath(with_choice, "/place")))
    print("         no choice   = %s" % marked_path(os.path.relpath(without, "/place")))
    print("         candidate   = %s" % marked_path(os.path.relpath(candidate, "/place")))
    print("         raw         = %s" % marked_path(os.path.relpath(raw, "/place")))
    print("         cadence     = %s" % marked_path(os.path.relpath(cadence, "/place")))
    ok = _check([
        (shown_path(with_choice).endswith("GOOD/parse--basic.txt"),
         "the choice is part of the key, so choices never collide"),
        (shown_path(without).endswith("GOOD/parse.txt"),
         "a test without choices carries no choice part"),
        (shown_path(candidate).endswith("OUT/parse--basic.txt"),
         "nominals and candidates live in SEPARATE key spaces: "
         "'GOOD/' and 'OUT/', one name, two grounds"),
        (str(raw).endswith(".stdout.raw")
         and str(cadence).endswith(".stdout.times"),
         "the sidecars ride beside the candidate, named after it"),
    ])
    _verdict(ok, "one key per (test, choice, subject); the Bookkeeper "
                 "names its file.")


def test_record_derives():
    """An entry is DERIVED from the result, the configuration and the
    goal -- and the ATTRIBUTION becomes durable: a fresh Bookkeeper over
    the same directory reads the record of the process that produced
    the result."""
    directory = _place("print('to stdout')\n")
    entry_cfg = TestChoiceConfiguration(
                    canonicalisers={"stdout": ["cat"]})
    configuration = _configured(directory,
                                choice_db={"basic": entry_cfg})
    book  = Bookkeeper(directory)
    entry = book.record(_ran(configuration, "basic"), configuration,
                        E_Goal.VERDICT, "basic")

    fresh    = Bookkeeper(directory)
    read     = fresh.result("demo", "basic")
    observed = ObservationDb(directory).get("demo", "basic", "Run")

    print("INSPECT: entry keys = %s" % sorted(entry))
    print("         verdict %s, report %s"
          % (read["verdict"], read["report"]))
    print("         observed: host %s, duration %s"
          % (observed.host is not None,
             observed.duration_ms is not None))
    ok = _check([
        (sorted(entry) == ["report", "verdict"],
         "THE BASE HOLDS DECISIONS: the verdict and the report -- "
         "nothing a run can make again, and NO CONFIGURATION (B-6)"),
        (read["verdict"] is E_TestVerdict.PASS and read["report"] == "ok",
         "the verdict and the report come from the result"),
        ("canonicaliser" not in read and "compare" not in read,
         "the canonicaliser and the compare setup are the header's "
         "and hwut.conf's, versioned by git beside the book (B-6)"),
        ("records" not in entry and "when" not in entry
         and "host" not in entry,
         "the attribution, the instant and the host are OBSERVATIONS "
         "and are not in the book"),
        (observed is not None and observed.host is not None,
         "they are in the LOCAL database instead, under (test, "
         "choice, operation) -- added here, not by the caller"),
    ])
    remove_tree(directory, ignore_errors=True)
    _verdict(ok, "an entry is derived; decisions to the book, "
                 "observations to the local database.")


def test_overwrite():
    """One entry per (test, choice, operation), OVERWRITTEN -- state
    now, never a log; every other entry untouched."""
    directory     = _place("print('x')\n")
    configuration = _configured(directory)
    book          = Bookkeeper(directory)
    result        = _ran(configuration)

    book.record(result, configuration, E_Goal.VERDICT)
    book.record(result, configuration, E_Goal.NOMINAL)
    first    = book.result("demo", None)["report"]
    accepted = sorted(book.result("demo", None))

    failed = TestResult(name       = "demo",
                        provision  = result.provision,
                        comparison = Comparison({"stdout": False}))
    book.record(failed, configuration, E_Goal.VERDICT)
    second = book.result("demo", None)

    with open(book.book_path, encoding="utf-8") as fh:
        book_text = fh.read()
        row_n = len([line for line in book_text.splitlines()
                     if not line.startswith("#")]) - 1
    print("INSPECT: report was '%s', now '%s'" % (first, second["report"]))
    print("         rows for the choice = %d" % row_n)
    ok = _check([
        (second["report"] == "not-equivalent-with-nominal",
         "the second write REPLACED the first"),
        (row_n == 1,
         "ONE ROW PER CHOICE (B-7): an operation is not a dimension"),
        (accepted == ["report", "time", "verdict"]
         and "T" not in book_text.split("\n", 1)[1],
         "an acceptance writes no instant into the book: git dates it, "
         "with the book versioned beside the nominal (B-25); the "
         "revision's record dates the MEASUREMENT (intend/53 V-8)"),
    ])
    remove_tree(directory, ignore_errors=True)
    _verdict(ok, "state now, never a log -- and no entry disturbs "
                 "another.")


def test_protection():
    """The base is WRITE-PROTECTED after every write -- a guard against
    careless hands, as every other file in GOOD. The adapter unprotects,
    writes beside, replaces, re-protects; no temporary remains."""
    directory     = _place("print('x')\n")
    configuration = _configured(directory)
    book          = Bookkeeper(directory)
    result        = _ran(configuration)

    book.record(result, configuration, E_Goal.VERDICT)
    mode_first = stat.S_IMODE(os.stat(book.book_path).st_mode)
    book.record(result, configuration, E_Goal.NOMINAL)
    mode_again = stat.S_IMODE(os.stat(book.book_path).st_mode)
    leftovers  = [name for name in os.listdir(book.book_path.parent)
                  if name.endswith(".tmp")]

    print("INSPECT: %s" % BOOK_FILE_NAME)
    print("         mode after first write  = %s" % oct(mode_first))
    print("         mode after second write = %s" % oct(mode_again))
    print("         temporaries left behind = %s" % leftovers)
    ok = _check([
        (mode_first == 0o444,
         "the base is left read-only"),
        (mode_again == 0o444,
         "a second write meets the protection and restores it"),
        (leftovers == [],
         "the write is by replacement; no temporary remains"),
    ])
    remove_tree(directory, ignore_errors=True)
    _verdict(ok, "protected against careless hands, writable only "
                 "through the adapter.")


def test_damage():
    """The register is tracked. One that holds what is no line of a
    register is REFUSED (B-44): reading raises, naming file and line, and
    no write goes over it. One that is MISSING reads as empty, and a
    later write recovers it."""
    directory     = _place("print('x')\n")
    configuration = _configured(directory)
    book          = Bookkeeper(directory)
    result        = _ran(configuration)

    book.record(result, configuration, E_Goal.VERDICT)
    os.chmod(book.book_path, 0o644)
    with open(book.book_path, "w") as fh:
        fh.write("{ this is not json")

    def fault_of(act):
        """RETURN: str, what the RegisterFault raised by 'act' says, the
                   directory cut off;
                   None, if 'act' raised none."""
        try:                          act()
        except RegisterFault as fault: return "%s:%i: %s" % (
            os.path.basename(fault.path), fault.line_n, fault.why)
        return None

    read_fault  = fault_of(book.book)
    write_fault = fault_of(lambda: book.record(result, configuration,
                                               E_Goal.VERDICT))
    with open(book.book_path) as fh: stands = fh.read()

    #  THE REGISTER IS GONE: its ids are issued again, as 'hwut.sanitize'
    #  would (E-41) -- a row is keyed by one (B-35).
    os.remove(book.book_path)
    missing = Bookkeeper(directory).book()
    _born(directory)
    book.record(result, configuration, E_Goal.VERDICT)
    after   = book.result("demo", None)

    print("INSPECT: reading a damaged base: %s" % read_fault)
    print("         writing over it:        %s" % write_fault)
    print("         a missing base reads as %r" % missing)
    print("         a later write recovers: verdict = %s"
          % after["verdict"])
    ok = _check([
        (read_fault is not None,
         "a damaged base is refused, by file and line"),
        (write_fault is not None and stands == "{ this is not json",
         "no write goes over it"),
        (missing == {},
         "a missing base reads as empty, it does not raise"),
        (after is not None and after["verdict"] is E_TestVerdict.PASS,
         "writing recovers the base"),
    ])
    remove_tree(directory, ignore_errors=True)
    _verdict(ok, "trash is refused; a lost base never fails a run.")


def test_reproduce():
    """THE BOOK HOLDS NO CONFIGURATION (B-6). What a test was configured
    to do is the same commit's header and 'hwut.conf', which git
    versions beside the book; a copy here was read by nobody and
    churned with every moved default. The table carries the decision
    and nothing else."""
    import hwut.engine.configuration.compare as compare_configuration
    loose = compare_configuration.Configuration()
    loose = loose.finder_changed(numeric_tolerance_ratio=0.01)

    directory = _place("print('value 100.4')\n")
    entry_cfg = TestChoiceConfiguration(
                    canonicalisers={"stdout": ["cat"]},
                    compare=loose)
    configuration = _configured(directory,
                                choice_db={"basic": entry_cfg})
    Bookkeeper(directory).record(_ran(configuration, "basic"),
                                 configuration, E_Goal.VERDICT, "basic")

    fresh = Bookkeeper(directory)
    read  = fresh.result("demo", "basic")
    with open(fresh.book_path, encoding="utf-8") as fh:
        #  THE REGISTER'S OWN LINE ('# vut-register ...') is no row.
        table = "\n".join(line for line in fh.read().splitlines()
                          if not line.startswith("#"))

    print("INSPECT: entry           = %s" % sorted(read))
    print("         table header    = %s" % table.splitlines()[0])
    print("         rows            = %d" % (len(table.splitlines()) - 1))
    print("         any 'caps' word = %s" % ("caps" in table))
    ok = _check([
        (sorted(read) == ["report", "time", "verdict"],
         "the entry is the decision and the instant it was measured "
         "(intend/53 V-8), nothing else"),
        (table.splitlines()[0]
         == "test;choice;stain;test_id;choice_id",
         "THE BOOK IS A TABLE (B-7): one row per choice, ';' between, "
         "every column a decision -- and since B-13 the REGISTER'S two "
         "id columns, last; no platform (P-4); the verdict and report "
         "stand in the revision's record (B-35). "
         "The MARKS are not columns: a row can be removed, and a mark "
         "that went with it would let the scope reissue an id (B-2)"),
        ("caps" not in table and "canonicaliser" not in table
         and "numeric" not in table,
         "no configuration word reaches the oracle directory"),
        (not hasattr(fresh, "test_configuration")
         and not hasattr(fresh, "choice_configuration"),
         "the accessors that read the copy back are gone with it"),
    ])
    remove_tree(directory, ignore_errors=True)
    _verdict(ok, "the book holds what was DECIDED; what was CONFIGURED "
                 "is git's, beside it.")


def test_divergence():
    """Divergence is answered ON CALL: the caller hands in what is
    DECLARED; the book answers what is recorded but declared no longer.
    A declared name never recorded raises no complaint -- it is new."""
    directory     = _place("print('x')\n")
    choice_db     = {"basic": TestChoiceConfiguration(),
                     "old":   TestChoiceConfiguration()}
    configuration = _configured(directory, choice_db=choice_db)
    book          = Bookkeeper(directory)
    book.record(_ran(configuration, "basic"), configuration,
                E_Goal.VERDICT, "basic")
    book.record(_ran(configuration, "old"), configuration,
                E_Goal.VERDICT, "old")

    agreeing = book.divergence({"demo": ["basic", "old"]})
    renamed  = book.divergence({"demo": ["basic", "fancy"]})
    dropped  = book.divergence({"other": [None]})
    before   = json.dumps(book.book(), sort_keys=True, default=str)
    after    = json.dumps(Bookkeeper(directory).book(), sort_keys=True, default=str)

    print("INSPECT: declared as recorded    -> %s" % agreeing)
    print("         'old' renamed to 'fancy'-> %s" % renamed)
    print("         'demo' not declared     -> %s" % dropped)
    ok = _check([
        (agreeing == {"deleted": [], "non-responsive": {}},
         "book and declaration agreeing raise nothing"),
        (renamed == {"deleted": [],
                     "non-responsive": {"demo": ["old"]}},
         "a recorded choice no longer declared is NON-RESPONSIVE"),
        (renamed["non-responsive"]["demo"] == ["old"]
         and "fancy" not in str(renamed),
         "the never-recorded 'fancy' raises no complaint -- it is new"),
        (dropped["deleted"] == ["demo"],
         "a recorded test no longer declared is DELETED"),
        (before == after,
         "the answer never edits the book"),
    ])
    remove_tree(directory, ignore_errors=True)
    _verdict(ok, "the caller declares; the book answers; healing is a "
                 "service.")


def test_setup_delta():
    """ONLY the differences reach the book: a default compare setup adds
    nothing, and an option compare has not invented yet is recorded the
    day it is used."""
    import dataclasses
    import hwut.engine.configuration.compare as compare_configuration

    plain = compare_setup_delta(compare_configuration.Configuration())
    loose = compare_configuration.Configuration()
    loose = loose.finder_changed(numeric_tolerance_ratio=0.01)
    chosen = compare_setup_delta(loose)

    #  AN OPTION COMPARE HAS NOT INVENTED YET. Compare invents one by
    #  DECLARING it, and the walk is over whatever it declares at the
    #  moment of the call -- so the option is recorded the day it exists,
    #  with nothing here naming it. The declaration is stood in for and
    #  put back; a test that leaves a component changed is a trap for the
    #  next one.
    original_finder = compare_configuration.ConfigurationPatternFinder
    original_config = compare_configuration.Configuration

    field_list = [(f.name, f.type, f)
                  for f in dataclasses.fields(original_finder)]
    FutureFinder = dataclasses.make_dataclass(
        "ConfigurationPatternFinder",
        [(name, type_, field) for name, type_, field in field_list]
        + [("rounding_digits", int, dataclasses.field(default=0))],
        slots=True)

    FutureConfiguration = dataclasses.make_dataclass(
        "Configuration",
        [(f.name,
          FutureFinder if f.name == "pattern_finder" else f.type,
          dataclasses.field(default_factory=FutureFinder)
          if f.name == "pattern_finder" else f)
         for f in dataclasses.fields(original_config)],
        slots=True)

    #  THE DOOR IS WHAT THE BOOK READS (E-37), so the future compare
    #  must stand behind the door as well: patching the module the
    #  door imports FROM would leave the door holding yesterday's
    #  class, and this test would prove nothing.
    from hwut.engine.compare import api as compare_api
    original_api_config = compare_api.Configuration
    compare_configuration.ConfigurationPatternFinder = FutureFinder
    compare_configuration.Configuration              = FutureConfiguration
    compare_api.Configuration                        = FutureConfiguration
    try:
        future = FutureConfiguration()
        future = dataclasses.replace(future,
                     pattern_finder=dataclasses.replace(future.pattern_finder,
                                                        rounding_digits=3))
        invented = compare_setup_delta(future)
    finally:
        compare_configuration.ConfigurationPatternFinder = original_finder
        compare_configuration.Configuration              = original_config
        compare_api.Configuration                        = original_api_config

    #  AND AN OPTION THAT DOES NOT EXIST cannot be set at all: the
    #  configuration is frozen (R-56), so a misspelt tolerance is refused
    #  where it is written instead of being carried silently into the
    #  book. THE TYPE ALONE: the message's wording is the interpreter's.
    try:
        compare_configuration.Configuration().finder_changed(
                                            numeric_tolerence_ratio=0.01)
        refused = ""
    except TypeError as error:
        refused = "%s: numeric_tolerence_ratio" % type(error).__name__

    print("INSPECT: default setup -> %s" % plain)
    print("         chosen setup  -> %s" % chosen)
    print("         an option compare has not invented yet -> %s"
          % invented)
    print("         a misspelt one -> %s" % refused)
    ok = _check([
        (plain == {},
         "a DEFAULT setup adds nothing"),
        (chosen == {"numeric_tolerance_ratio": 0.01},
         "a chosen one is recorded, and only what was chosen"),
        (invented == {"rounding_digits": 3},
         "a tolerance compare invents later is recorded the day it "
         "is used"),
        (bool(refused),
         "a tolerance that does not exist is refused where it is "
         "written"),
    ])
    _verdict(ok, "what somebody CHOSE is what the book keeps.")


def test_one_act():
    """THE BOOKKEEPER IS THE LOCKING PROXY (B-9): the register is written
    in the book's own act -- an accept issues an id, a removal retires
    it, a rename re-keys it -- and every act runs under the directory's
    lock, which a holder above takes once through 'held()' and the
    acts inside see as held."""
    from hwut.engine.bookkeeper.api import DirectoryLock, DirectoryBusy
    from hwut.auxiliary.directory_mutex import DirectoryDeadlock
    directory = _place("print('x')\n")
    book      = Bookkeeper(directory)
    sibling   = Bookkeeper(directory)          # a run builds one per app

    book.note_accept("app.py", "one")
    issued   = book.run_id_of("app.py", "one")
    book.rename_choice("app.py", "one", "first")
    renamed  = book.run_id_of("app.py", "first")
    book.rename_test("app.py", "fresh.py")
    rekeyed  = book.run_id_of("fresh.py", "first")
    gone     = book.remove_test("fresh.py")
    retired  = book.run_id_of("fresh.py", "first")
    book.note_accept("later.py", None)
    later    = book.run_id_of("later.py")

    #  INSIDE 'held()' every act goes through without a second take --
    #  through the sibling too, since what is held is the DIRECTORY --
    #  while a stranger's lock on the directory is refused.
    inside_ok = stranger = nested_ok = None
    with book.held():
        sibling.note_accept("held.py", None)
        inside_ok = sibling.run_id_of("held.py") is not None
        #  A HELD() INSIDE A HELD() holds nothing of its own and runs
        #  inside the one above -- the mutex says so, and the act
        #  believes it rather than a table of its own.
        with sibling.held() as inner:
            nested_ok = inner is None
        try:
            with DirectoryLock(directory): stranger = "taken"
        except (DirectoryBusy, DirectoryDeadlock) as error:
            stranger = type(error).__name__
    after = sibling.run_id_of("held.py")

    print("INSPECT: issued %s, renamed %s, re-keyed %s, retired -> %s, "
          "later %s" % (issued, renamed, rekeyed, retired, later))
    print("         inside held(): sibling wrote %s; a second lock: %s; "
          "after: %s" % (inside_ok, stranger, after))
    ok = _check([
        (issued is not None and str(issued) == "0.0",
         "an accept issues the id in its own act"),
        (renamed == issued and rekeyed == issued,
         "a rename re-keys the register; the id stands"),
        (gone is not None and retired is None,
         "a removal retires the id in the book's act"),
        (later is not None and str(later) == "1",
         "a retired id is never reissued (B-2)"),
        (inside_ok and after is not None,
         "under held(), a sibling bookkeeper writes without deadlock"),
        (stranger == "DirectoryDeadlock",
         "a bare second lock on the held directory is refused by name"),
        (nested_ok,
         "a nested held() yields None: it holds nothing of its own"),
    ])
    remove_tree(directory, ignore_errors=True)
    return ok


def test_stain():
    """RETURN: None. The stain cell: keywords, '|'-separated (B-18)."""
    directory = _place("print('x')\n")
    book      = Bookkeeper(directory)

    def cell():
        """RETURN: str, the 'stain' cell of the one row; '' where none."""
        if not os.path.exists(book.book_path): return ""
        with open(book.book_path, encoding="utf-8") as fh:
            line_list = [l for l in fh.read().splitlines()
                         if not l.startswith("#")]
        head = line_list[0].split(";")
        if len(line_list) < 2: return ""
        row = line_list[1].split(";")        # a row ends with its last fact
        return row[head.index("stain")] if len(row) > head.index("stain") \
               else ""

    step_list = []
    book.note_stain("demo.py", "one", 7, ())
    step_list.append(("repetition instability over 7", cell()))
    book.note_stain_keyword("demo.py", "one", "constraint", True)
    step_list.append(("the GOOD contradicts a constraint", cell()))
    before = os.stat(book.book_path).st_mtime_ns
    book.note_stain_keyword("demo.py", "one", "constraint", True)
    unchanged_f = os.stat(book.book_path).st_mtime_ns == before
    step_list.append(("said again", cell()))
    stain = book.stain("demo.py", "one")
    book.clear_stain("demo.py", "one")
    step_list.append(("stability proven", cell()))
    unstable_after = unstable_f(book.stain("demo.py", "one"))
    book.note_stain_keyword("demo.py", "one", "constraint", False)
    step_list.append(("the GOOD is fixed", cell()))
    clean = book.stain("demo.py", "one")
    for label, text in step_list:
        print("INSPECT: %-34s stain = '%s'" % (label, text))
    ok = _check([
        (step_list[0][1] == "7 repeat",
         "'N repeat' is the repetition instability"),
        (step_list[1][1] == "7 repeat|constraint",
         "a keyword joins the cell, '|'-separated"),
        (unchanged_f and step_list[2][1] == "7 repeat|constraint",
         "a keyword said again is not written again"),
        (stain == {"repeat_n": 7, "keyword_list": ["constraint"]}
         and unstable_f(stain),
         "read back: the count and the keywords; unstable"),
        (step_list[3][1] == "constraint" and not unstable_after,
         "stability clears the count alone -- no longer unstable"),
        (step_list[4][1] == "" and clean is None,
         "the last keyword gone, the choice is clean"),
    ])
    remove_tree(directory, ignore_errors=True)
    _verdict(ok, "the stain is one cell of keywords.")


def test_platform():
    """RETURN: None. PLATFORMS DO NOT ENTER THE BOOK (ruled 2026-12-10,
    plan/50 P-4): no platform column; an older book's 'platform' column is
    read as an unknown one and gone at its next write."""
    directory = _place("print('value 100.4')\n")
    configuration = _configured(directory,
                                choice_db={"basic": TestChoiceConfiguration()})

    def row_line():
        """RETURN: str, the book's header and its one row."""
        with open(Bookkeeper(directory).book_path, encoding="utf-8") as fh:
            line_list = [l for l in fh.read().splitlines()
                         if not l.startswith("#")]
        return " | ".join(line_list)

    Bookkeeper(directory).record(
        _ran(configuration, "basic"), configuration, E_Goal.VERDICT, "basic")
    here = row_line()
    #  AN OLDER BOOK, written while the column stood (spec/42 section 6,
    #  struck): its header names 'platform', its row 'linux'.
    book = Bookkeeper(directory)
    with open(book.book_path, encoding="utf-8") as fh: text = fh.read()
    os.chmod(book.book_path, 0o644)
    head, row = text.rstrip("\n").rsplit("\n", 1)
    cell_list = row.split(";")
    cell_list += [""] * (7 - len(cell_list)) + ["linux"]
    with open(book.book_path, "w", encoding="utf-8") as fh:
        fh.write(head.replace(";choice_id", ";choice_id;platform", 1)
                 + "\n" + ";".join(cell_list) + "\n")
    older = row_line()
    older_result = Bookkeeper(directory).result("demo", "basic")
    Bookkeeper(directory).note_accept("demo", "basic")
    rewritten = row_line()
    remove_tree(directory)

    for title, line in (("recorded", here), ("an older book", older),
                        ("rewritten", rewritten)):
        print("%-26s %s" % (title, line))
    #  THE MEASURED INSTANT IS THE MACHINE'S: named, never printed.
    print("result of the older book   %s"
          % sorted((key, "<time>" if key == "time" else value)
                   for key, value in older_result.items()))
    ok = _check([
        ("platform" not in here,
         "a record writes no platform"),
        (older.endswith(";linux") and "platform" not in older_result,
         "an older book's platform is read as an unknown column"),
        ("platform" not in rewritten and "linux" not in rewritten,
         "its next write drops the column"),
    ])
    print("%s: platforms do not enter the book." % ("SUCCESS" if ok
                                                     else "FAILURE"))


if __name__ == "__main__":
    HwutRunner(
        argv       = sys.argv,
        title      = "The Bookkeeper: the naming, the base, the verdicts",
        choice_map = {
            "naming":      test_naming,
            "record":      test_record_derives,
            "overwrite":   test_overwrite,
            "protection":  test_protection,
            "damage":      test_damage,
            "reproduce":   test_reproduce,
            "divergence":  test_divergence,
            "setup_delta": test_setup_delta,
            "one_act":     test_one_act,
            "stain":       test_stain,
            "platform":    test_platform,
        },
        happy      = "SUCCESS.*",
    ).run()
