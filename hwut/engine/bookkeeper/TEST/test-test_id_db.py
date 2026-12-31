#
# @hwut {
#     title:      "The test register: ids that survive renames"
#     choices {
#         allocation  { requirements: ["engine.bookkeeper.register_allocation"] }
#         book_format { requirements: ["engine.bookkeeper.register_in_the_book"] }
#         face        { requirements: ["engine.bookkeeper.register_shown"] }
#         faults      { requirements: ["engine.bookkeeper.register_in_the_book"] }
#         healing     { requirements: ["engine.bookkeeper.id_survives_rename"] }
#         merged      { requirements: ["engine.bookkeeper.mark_not_below_an_id"] }
#         retire      { requirements: ["engine.bookkeeper.id_retired", "engine.bookkeeper.aborted_accept_gives_back"] }
#         tables      { requirements: ["engine.bookkeeper.register_in_the_book"] }
#         vanished    { requirements: ["engine.bookkeeper.vanished_named"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*"] }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer

PURPOSE: THE TEST REGISTER -- ids for applications and choices that
         survive a rename, are retired on removal and never re-issued,
         and live in one write-protected file.

CHOICES: allocation, healing, retire, tables, faults, vanished, face.

allocation   an id is born on demand, counting from 0, one above the
             highest its scope ever issued; asking without allocating
             answers None.
healing      rename keeps the id and touches ONE entry; collisions and
             unknown ids are refused by name.
retire       removal deletes the entry; the id is never issued again,
             across a reload too; the ceiling refuses by name.
give_back    an ABORTED accept hands its id back: the mark steps back
             where that id was the last issued, and stands where it
             was not.
tables       the file round-trips, marks included; a rename in between
             survives it.
faults       every unreadable register, refused by name -- versions 1,
             2 and 3 among them, and every mark a register could lack.
merged       a block whose mark lies BELOW an id that stands in the rows
             -- the head line of one branch over the rows of two -- is
             read with the mark lifted above that id: the next
             application does not get an id that stands.
vanished     a registered application whose file is absent is named --
             the test that left without 'hwut.remove'.
face         'hwut.config.show --show-ids' prints the register.
"""
import os
import sys
import tempfile

import config                                                    # noqa F401
from   config import HwutRunner                                  # noqa F401,E402

from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.engine.bookkeeper.test_id_db import (    # noqa E402
                                           TestIdDb, TestRunId,
                                           TestIdFault, FILE_NAME,
                                           ID_LIMIT, FORMAT_VERSION)
from hwut.services.lib.config import show   # noqa E402
from hwut.engine.bookkeeper.bookkeeper import (   # noqa E402
                                           Bookkeeper, BOOK_FILE_NAME)


def _persist(directory, db):
    """
    RETURN: None. 'db' laid into the book, as the Bookkeeper does in
            the same act as every mutation (B-13).

    THE TYPE DOES NOT WRITE (B-14): it is a snapshot with a counter.
    Persistence is the Bookkeeper's, so a claim about a reload is a
    claim about the book, and this test -- inside the component --
    reaches the bookkeeper's own write for it.
    """
    Bookkeeper(directory)._register_write(db)


def _reload(directory):
    """RETURN: TestIdDb, what the book gives back -- the register as
    the next Bookkeeper would see it."""
    return Bookkeeper(directory)._register()


def _check(pair_list):
    """
    RETURN: True,  every claim held.
            False, at least one did not.
    """
    all_f = True
    for verdict, claim in pair_list:
        print("  %s: %s" % ("OK  " if verdict else "FAIL", verdict and claim
                            or claim))
        all_f = all_f and verdict
    return all_f


def _verdict(ok, message):
    """RETURN: None. The choice's last line: SUCCESS, or the failure."""
    print(("SUCCESS: %s" if ok else "FAILURE: %s") % message)


def _raised(work):
    """RETURN: str, the exception type's name; 'nothing' where none."""
    try:               work()
    except Exception as fault: return type(fault).__name__
    return "nothing"


def _place(*file_name_tuple):
    """RETURN: str, a directory holding empty files of those names."""
    directory = tempfile.mkdtemp(prefix="hwut_ids_")
    for name in file_name_tuple:
        with open(os.path.join(directory, name), "w") as fh:
            fh.write("# stand-in\n")
    return directory


def _filled(directory):
    """RETURN: TestIdDb over 'directory', registering two apps and two
    choices of the first."""
    db = TestIdDb(directory)
    db.run_id_of("test-parse.py", "basic", allocate_f=True)
    db.run_id_of("test-parse.py", "deep",  allocate_f=True)
    db.run_id_of("test-other.py", None,    allocate_f=True)
    _persist(directory, db)
    return db


def test_allocation():
    """Counting from 0, per scope; asking is not allocating."""
    directory = _place("test-parse.py", "test-other.py")
    db = _filled(directory)

    print("--- what the fill allocated ---")
    for app_id, name, choice_tuple in db.app_iterable():
        print("INSPECT: [%i] %s" % (app_id, name))
        for choice_id, choice in choice_tuple:
            print("         [%i.%i] %s" % (app_id, choice_id, choice))

    print("--- asking without allocating ---")
    unknown = db.run_id_of("test-ghost.py")
    print("         test-ghost.py -> %s" % unknown)
    standing = db.run_id_of("test-parse.py", "deep")
    print("         test-parse.py deep -> %s" % standing)

    ok = _check([
        (str(db.run_id_of("test-parse.py", "basic")) == "0.0",
         "the first app's first choice is 0.0 -- both scopes count "
         "from 0"),
        (str(db.run_id_of("test-parse.py", "deep")) == "0.1",
         "its second choice is 0.1 -- choice ids are scoped per app"),
        (str(db.run_id_of("test-other.py")) == "1",
         "the choice-less run spells the app id alone"),
        (unknown is None,
         "an unknown run answers None where allocation was not asked"),
        (db.run_id_of("test-parse.py", "basic", allocate_f=True)
         == TestRunId(0, 0),
         "allocating a standing run returns the standing id"),
        (os.path.isfile(os.path.join(directory, "BOOK", BOOK_FILE_NAME))
         and any(l.startswith("# vut-register") for l in
                 open(os.path.join(directory, "BOOK", BOOK_FILE_NAME))),
         "the register is in the book the moment the first id is born"),
    ])
    remove_tree(directory)
    _verdict(ok, "an id is born at first sight, one above its scope's "
                 "mark, from 0.")


def test_healing():
    """Rename keeps the id; collisions and unknowns are refused."""
    directory = _place("test-parse.py", "test-other.py")
    db = _filled(directory)

    print("--- rename the application ---")
    old = db.rename_app(0, "test-parser.py")
    now = db.name_of(TestRunId(0, None))[0]
    print("INSPECT: [0] '%s' -> '%s'" % (old, now))
    print("         one entry moved; the choices still answer:")
    print("         [0.1] -> %s" % str(db.name_of(TestRunId(0, 1))))

    print("--- rename the choice ---")
    db.rename_choice(0, 0, "quick")
    print("INSPECT: [0.0] -> %s" % str(db.name_of(TestRunId(0, 0))))

    print("--- refusals, by name ---")
    for label, work in (
            ("app rename onto a live name",
             lambda: db.rename_app(0, "test-other.py")),
            ("choice rename onto a live sibling",
             lambda: db.rename_choice(0, 0, "deep")),
            ("renaming an app never registered",
             lambda: db.rename_app(9, "x")),
            ("renaming a choice never registered",
             lambda: db.rename_choice(0, 9, "x"))):
        print("         %-38s -> %s" % (label, _raised(work)))

    ok = _check([
        (db.run_id_of("test-parser.py", "quick") == TestRunId(0, 0),
         "the id survives both renames -- THE POINT of the register"),
        (db.run_id_of("test-parse.py") is None,
         "the old application name resolves no more"),
        (_raised(lambda: db.rename_app(0, "test-other.py"))
         == "TestIdFault",
         "two live apps under one name is refused"),
        (len(db) == 2, "no rename ever allocated"),
    ])
    remove_tree(directory)
    _verdict(ok, "a rename touches one entry; every id stands.")


def test_retire():
    """Removal retires the id; nothing is ever issued twice."""
    directory = _place("test-parse.py", "test-other.py")
    db = _filled(directory)

    print("--- remove the first application ---")
    gone = db.remove_app(0)
    print("INSPECT: removed '%s'; register now:" % gone)
    for app_id, name, _ in db.app_iterable():
        print("         [%i] %s" % (app_id, name))
    freed_answer = db.name_of(TestRunId(0, None))
    print("         asking for the retired id: %s" % (freed_answer,))

    print("--- the next registration, before and after a reload ---")
    fresh = db.run_id_of("test-fresh.py", allocate_f=True)
    print("INSPECT: test-fresh.py -> [%s]" % fresh)
    _persist(directory, db)
    reloaded = _reload(directory)
    later    = reloaded.run_id_of("test-later.py", allocate_f=True)
    print("INSPECT: after reload, test-later.py -> [%s]" % later)

    print("--- remove one choice; its sibling keeps its id ---")
    both = TestIdDb(_place())      # scratch register in one line
    both.run_id_of("a.py", "x", allocate_f=True)
    both.run_id_of("a.py", "y", allocate_f=True)
    both.remove_choice(0, 0)
    next_id = both.run_id_of("a.py", "z", allocate_f=True)
    print("INSPECT: removed 0.0; 'y' still [%s]; 'z' got [%s]"
          % (both.run_id_of("a.py", "y"), next_id))

    print("--- an aborted accept hands its id back ---")
    aborting = TestIdDb(_place())
    first    = aborting.run_id_of("a.py", "x", allocate_f=True)
    last     = aborting.run_id_of("a.py", "y", allocate_f=True)
    stepped  = aborting.give_back(last)
    after    = aborting.run_id_of("a.py", "z", allocate_f=True)
    print("INSPECT: gave back %s (the last issued) -> mark stepped back: %s"
          % (last, stepped))
    print("         the next accept receives [%s]" % after)
    held       = aborting.give_back(first)
    held_after = aborting.run_id_of("a.py", "w", allocate_f=True)
    print("INSPECT: gave back %s (NOT the last) -> mark stepped back: %s"
          % (first, held))
    print("         the next accept receives [%s]" % held_after)

    print("--- the ceiling ---")
    full = TestIdDb(_place())
    full._app_scope.next = ID_LIMIT
    ceiling = _raised(lambda: full.run_id_of("q.py", allocate_f=True))
    print("INSPECT: a scope at ID_LIMIT asked to issue -> %s" % ceiling)

    ok = _check([
        (freed_answer is None,
         "a removed entry is GONE -- no flag, no tombstone; only the "
         "mark remembers"),
        (str(fresh) == "2",
         "the retired id is not handed out again"),
        (str(later) == "3",
         "the mark is persisted: a reload does not lower it"),
        (str(both.run_id_of("a.py", "y")) == "0.1",
         "a sibling's id never moves when a choice is removed"),
        (str(next_id) == "0.2",
         "the retired choice id is not re-issued in its scope"),
        (ceiling == "TestIdFault",
         "the 2**32nd id of a scope is refused by name"),
        (stepped is True and str(after) == "0.1",
         "an aborted accept giving back the LAST id steps the mark "
         "back: nothing persisted ever carried that number"),
        (held is False and str(held_after) == "0.2",
         "giving back an id that is NOT the last leaves the mark: "
         "lowering it would hand the later id out twice"),
        (_raised(lambda: db.remove_app(9)) == "TestIdFault",
         "removing what was never registered is refused"),
    ])
    remove_tree(directory)
    _verdict(ok, "removal deletes the name; the number is retired.")


def test_tables():
    """The file round-trips, healing included."""
    directory = _place("test-parse.py", "test-other.py")
    _filled(directory)
    #  A RENAME IS THE ROW'S OWN (B-13): the id rides on the book's row,
    #  so renaming the row renames the register entry. The type's own
    #  'rename_app' heals a snapshot; the book is renamed through the
    #  bookkeeper, and the register reads back renamed.
    Bookkeeper(directory).rename_test("test-parse.py", "test-parser.py")
    db = _reload(directory)

    print("--- the register, as the book holds it ---")
    text = db.format()
    for line in text.splitlines():
        print("         | %s" % line)

    back     = _reload(directory)
    stable_f = back.format() == text
    print("--- read back ---")
    print("INSPECT: byte-identical after a round trip: %s" % stable_f)
    print("         [0.1] decodes to %s" % str(back.name_of(TestRunId(0, 1))))

    ok = _check([
        (stable_f, "format(parse(format())) is the identity"),
        (back.run_id_of("test-parser.py", "deep") == TestRunId(0, 1),
         "the rename survived the disk"),
        (back.name_of(TestRunId(9, None)) is None,
         "a number this directory never issued answers None"),
    ])
    remove_tree(directory)
    _verdict(ok, "one file, atomically replaced, write-protected.")


def test_faults():
    """Every unreadable register, refused by name."""
    directory = _place("test-parse.py", "test-other.py")
    good = _filled(directory).format()
    remove_tree(directory)

    H = "##VUT-TEST-IDS 5\n"

    def wrote(text):
        scratch = _place()
        os.makedirs(os.path.join(scratch, "GOOD"), exist_ok=True)
        with open(os.path.join(scratch, "GOOD", FILE_NAME), "w") as fh:
            fh.write(text)
        try:               TestIdDb(scratch)
        except Exception as fault: return type(fault).__name__
        finally:           remove_tree(scratch)
        return "nothing"

    case_list = [
        ("no version line",       good.replace("##VUT-TEST-IDS 5\n", "")),
        ("version 1, pair-interned",
         "##VUT-TEST-IDS 1\nT:1 . -|a|-\n"),
        ("version 2, pair-interned",
         "##VUT-TEST-IDS 2\nT:1 . a|-\n"),
        ("version 3, re-using, no mark",
         "##VUT-TEST-IDS 3\nA:1 a.py\n"),
        ("version 4, no generation",
         "##VUT-TEST-IDS 4\nN:1\nA:0 a.py\nN:0.0\n"),
        ("an app id that spells no number",
         H + "N:1\nA:x demo.py\nN:x.0\n"),
        ("an app id standing twice",
         H + "N:2\nA:1 a.py\nN:1.0\nA:1 b.py\n"),
        ("an app name standing twice",
         H + "N:3\nA:1 a.py\nN:1.0\nA:2 a.py\nN:2.0\n"),
        ("a choice under no registered app",
         H + "N:0\nC:1.1 basic\n"),
        ("a run id standing twice",
         H + "N:2\nA:1 a.py\nN:1.2\nC:1.1 x\nC:1.1 y\n"),
        ("a choice name standing twice",
         H + "N:2\nA:1 a.py\nN:1.3\nC:1.1 x\nC:1.2 x\n"),
        ("a line that names nothing",
         H + "N:2\nA:1\n"),
        ("a line that is no entry",
         H + "N:0\nZ:1 a.py\n"),
        ("no app mark at all",
         H + "A:0 a.py\nN:0.0\n"),
        ("an app mark standing twice",
         H + "N:1\nN:1\nA:0 a.py\nN:0.0\n"),
        ("an app without its choice mark",
         H + "N:1\nA:0 a.py\n"),
        ("a choice mark under no registered app",
         H + "N:1\nA:0 a.py\nN:0.0\nN:5.0\n"),
        ("an app id at its mark (would re-issue)",
         H + "N:0\nA:0 a.py\nN:0.0\n"),
        ("a run id at its mark (would re-issue)",
         H + "N:1\nA:0 a.py\nN:0.1\nC:0.1 x\n"),
        ("a mark that spells no number",
         H + "N:many\nA:0 a.py\nN:0.0\n"),
        ("a mark beyond the ceiling",
         H + "N:%i\n" % (ID_LIMIT + 1)),
        ("a generation that spells no number",
         H + "G:many\nN:1\nA:0 a.py\nN:0.0\n"),
    ]
    result_list = []
    for label, text in case_list:
        name = wrote(text)
        print("         %-38s -> %s" % (label, name))
        result_list.append((name == "TestIdFault", "refused: %s" % label))

    print("--- and the two honest absences ---")
    scratch = _place()
    empty   = TestIdDb(scratch)
    print("         no file at all -> %i apps (a fresh directory)"
          % len(empty))
    result_list.append((len(empty) == 0,
                        "a MISSING register reads empty; only a "
                        "DAMAGED one refuses"))
    remove_tree(scratch)

    ok = _check(result_list)
    _verdict(ok, "damage refuses by name; absence is a fresh start.")


def test_vanished():
    """A registered application whose file left without a service."""
    directory = _place("test-parse.py", "test-other.py")
    db = _filled(directory)

    print("--- both files stand ---")
    print("INSPECT: vanished: %s" % (db.vanished(),))

    os.remove(os.path.join(directory, "test-other.py"))
    print("--- 'test-other.py' deleted around the framework ---")
    gone = db.vanished()
    for app_id, name in gone:
        print("INSPECT: [%i] %s VANISHED" % (app_id, name))

    ok = _check([
        (gone == ((1, "test-other.py"),),
         "the register names the id and the name that left"),
        (db.run_id_of("test-other.py") == TestRunId(1, None),
         "the entry STANDS -- healing is a service, never a guess"),
    ])
    remove_tree(directory)
    _verdict(ok, "an unofficial disappearance is detected, not healed.")


def test_face():
    """'hwut.config.show --show-ids' prints the register."""
    directory = _place("test-parse.py", "test-other.py")
    _filled(directory)
    os.remove(os.path.join(directory, "test-other.py"))

    line_list = []
    code = show.main(["--show-ids", "--directory=%s" % directory],
                     write=line_list.append)
    for line in line_list:
        print(line)
    print("(exit: %s)" % code.name)

    scratch = _place()
    empty_list = []
    show.main(["--show-ids", "--directory=%s" % scratch],
              write=empty_list.append)
    print("--- a fresh directory ---")
    for line in empty_list:
        print(line)

    ok = _check([
        (any("[0.1] deep" in line for line in line_list),
         "choices print beneath their application"),
        (any("VANISHED" in line for line in line_list),
         "the unofficial disappearance is said where ids are shown"),
        (any("first accept" in line for line in empty_list),
         "an empty register says how an id is born"),
    ])
    remove_tree(directory)
    remove_tree(scratch)
    _verdict(ok, "the register has a face, and it names what left.")


def test_merged():
    """RETURN: None. A block that a merge left below its rows."""
    print("A MARK BELOW AN ID THAT STANDS: the head line of one branch,")
    print("the rows of two. MEASURED 2026-12-31 on hwut's own")
    print("'adm/TEST/BOOK/book.csv' (main af2ff65b): 'apps:11' over rows")
    print("of test id 11. The next test registered got 11 as well, and")
    print("every face then refused the directory: 'id 11 stands for ...'.")
    directory = tempfile.mkdtemp()
    head = ["# vut-register %s generation:69 apps:2 marks:0=1,1=1,2=1"
            % FORMAT_VERSION]
    row_list = [{"test": "test-a.sh", "choice": "x", "test_id": "0",
                 "choice_id": "0"},
                {"test": "test-b.sh", "choice": "y", "test_id": "1",
                 "choice_id": "0"},
                {"test": "test-c.sh", "choice": "p", "test_id": "2",
                 "choice_id": "0"},
                {"test": "test-c.sh", "choice": "q", "test_id": "2",
                 "choice_id": "1"}]
    print("\n-- the block says 'apps:2'; the rows hold test ids 0, 1, 2")
    register = TestIdDb.register_of_book(head, row_list, directory)
    print("     the next application's id: %s"
          % register.run_id_of("test-new.sh", None, allocate_f=True).app_id)
    print("\n-- the block says '2=1' for test-c.sh; its rows hold choice")
    print("   ids 0 and 1")
    print("     the next choice's id:      %s"
          % register.run_id_of("test-c.sh", "r", allocate_f=True).choice_id)
    print("\n-- written back, the block bounds what stands")
    for line in register.book_header_line_list(): print("     %s" % line)
    print("\n-- a mark ABOVE what stands is a retired id's: it is kept")
    head = ["# vut-register %s generation:3 apps:7 marks:0=5" % FORMAT_VERSION]
    register = TestIdDb.register_of_book(head, row_list[:1], directory)
    print("     the next application's id: %s; the next choice's: %s"
          % (register.run_id_of("test-new.sh", None,
                                allocate_f=True).app_id,
             register.run_id_of("test-a.sh", "z", allocate_f=True).choice_id))


def test_book_format():
    """RETURN: None. The register through the book's shape and back."""
    print("THE REGISTER IN THE BOOK: a '#' block and two columns")
    directory = tempfile.mkdtemp()
    register  = TestIdDb(directory)
    for app, choice_list in (("test-a.sh", ["x", "y", "z"]),
                             ("test-b.py", [None]),
                             ("test-c.sh", ["q"])):
        for choice in choice_list:
            register.run_id_of(app, choice, allocate_f=True)

    print("\n-- the '#' block: the scope-wide facts, and nothing else")
    for line in register.book_header_line_list(): print("     %s" % line)

    print("\n-- the rows: an id each, and nothing else")
    row_list = []
    for (app, choice), (app_id, choice_id) \
            in sorted(register.book_row_db().items()):
        print("     %-11s %-5s test_id=%s choice_id=%s"
              % (app, choice, app_id, choice_id))
        row_list.append({"test": app, "choice": choice or "",
                         "test_id": str(app_id),
                         "choice_id": "" if choice_id is None else str(choice_id)})

    print("\n-- N+1 MARKS, ALL IN THE BLOCK: the application scope's, and")
    print("   one per application. MEASURED, and the reason they are not")
    print("   on the application's own row: removing the choice whose row")
    print("   carried the mark takes the MARK with it, and the scope then")
    print("   issues an id it has issued before -- which B-2 forbids above")
    print("   every other rule. A mark bounds a SCOPE; a row can be gone.")

    back = TestIdDb.register_of_book(register.book_header_line_list(),
                                     row_list, directory)
    print("\n-- round trip, byte for byte:", back.format() == register.format())

    print("\n-- a book from BEFORE the register moved in reads as empty,")
    print("   and that is not a fault")
    print("     applications:", len(TestIdDb.register_of_book([], [], directory)))

    print("\n-- ids in the rows with no block REFUSES BY NAME: a book that")
    print("   names ids it cannot bound would issue one twice (B-2)")
    try:
        TestIdDb.register_of_book([], row_list, directory)
        print("     NOT REFUSED -- wrong")
    except TestIdFault as fault:
        print("     %s" % fault)


if __name__ == "__main__":
    HwutRunner(
        argv       = sys.argv,
        title      = "The test register: ids that survive renames",
        choice_map = {
            "allocation":  test_allocation,
            "book_format": test_book_format,
            "healing":    test_healing,
            "merged":     test_merged,
            "retire":     test_retire,
            "tables":     test_tables,
            "faults":     test_faults,
            "vanished":   test_vanished,
            "face":       test_face,
        },
        happy      = "SUCCESS.*",
    ).run()

