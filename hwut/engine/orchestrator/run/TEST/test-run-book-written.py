#! /usr/bin/env python3
#
# @hwut {
#     title:        "A run that only reads reports writes the book of a directory once, when its last case is in"
#     choices {
#         same      { requirements: ["engine.orchestrator.run.reports_booked_at_once"] }
#         when      { requirements: ["engine.orchestrator.run.reports_booked_at_once"] }
#         locked    { requirements: ["engine.orchestrator.run.reports_booked_at_once"] }
#         read      { requirements: ["engine.bookkeeper.read_while_the_same"] }
#         elsewhere { requirements: ["engine.bookkeeper.traces_of_this_machine"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'run_book.CRunBook' over true Bookkeepers (spec/88 3.15). The records
         are 'platform.record's, as a report holds them; the project stands on
         a clean revision.

         MEASURED before, 2027-01-02, 2972 records of 19 hosts: 62 s, and 10 s
         since; the books the same, line by line.

CHOICES: same, when, locked, read, elsewhere;

same      BOOKED ONE BY ONE AND GATHERED GIVE THE SAME FILES, twice over: a
          first run, and one on top of it -- red after green on the same
          revision (the stain 'repeat'), green after red, a word on stderr, an
          extra file, a case that the register does not know. The files are
          shown.
when      The files of a directory, looked at after each record: as before
          until the last one is in, then all of it. A directory of which the
          run runs a case ITSELF: each record at once. A run that is broken
          off: what is in hand is written.
locked    While records are gathered another hwut is refused the directory, and
          has it after. Another hwut holds it: the records are not booked, each
          is said as a fault; those of another directory are.
read      THE FILES ARE READ AGAIN WHEN THEY ARE OTHERS, and not before: how
          often, for a question asked five times; after another writer. Who
          changes what he was given changes nothing for the next one.
elsewhere What another host ran leaves no trace of this machine's class; what
          ran here does.
______________________________________________________________________________
"""
import os
import re
import subprocess
import sys
import tempfile
from types import SimpleNamespace

import config                                                # noqa: F401

import hwut.engine.orchestrator.run.run_book as run_book
from hwut.auxiliary.remove_tree               import remove_tree
from hwut.engine.bookkeeper                   import revision_record, traces
from hwut.engine.bookkeeper.bookkeeper        import Bookkeeper
from hwut.engine.operations.report            import E_TestRunResult
from hwut.engine.orchestrator.run.report_fold import CReportFold
from hwut.engine.orchestrator.run.run_book    import CRunBook

OK, NEQ, LOUD = (E_TestRunResult.OK.value,
                 E_TestRunResult.NOT_EQUIVALENT_WITH_NOMINAL.value,
                 E_TestRunResult.UNEXPECTED_STDERR.value)
SETUP = r"""hwut {
    get_data { revision:             "$( python3 -c \"print('r1')\" )"
               local_changes_detect: ""
               local_changes_hint:   "commit" }
}
"""
#  HOLDS A DIRECTORY until its stdin ends, or says that it cannot.
HOLDER = """import sys
sys.path[:0] = %r
from hwut.engine.bookkeeper.bookkeeper import Bookkeeper
from hwut.engine.bookkeeper.api        import DirectoryBusy
try:
    with Bookkeeper(sys.argv[1]).held():
        print("held", flush=True)
        sys.stdin.read()
except DirectoryBusy:
    print("refused", flush=True)
"""

run_book.bookkeeper_of = lambda path, entry: Bookkeeper(path)


class Plan(list):
    """What 'CRunBook' asks of a tree plan."""
    def __init__(self, root, fold):
        super().__init__(SimpleNamespace(directory=name)
                         for name in ("one/TEST", "two/TEST"))
        self.root, self.report_fold = root, fold


def project():
    """RETURN: str, the root of a project with two test directories."""
    root = tempfile.mkdtemp(prefix="hwut_written_")
    for name in ("HWUT_ROOT", "one/TEST", "two/TEST"):
        os.makedirs(os.path.join(root, name))
    with open(os.path.join(root, "HWUT_ROOT", "setup.conf"), "w") as handle:
        handle.write(SETUP)
    return root


def record(name, comparison=OK, directory="one", host="github-1", file_db=()):
    """RETURN: dict, the 'platform.record' of the case 'name', 'test-a.sh x',
    that the host 'host' has run."""
    test, _, choice = name.partition(" ")
    loud_f = comparison == LOUD
    return {"kind": "platform.record", "directory": directory + "/TEST",
            "test": test, "choice": choice or None,
            "provision": LOUD if loud_f else OK,
            "comparison": None if loud_f else comparison,
            "subjects": None if loud_f
                        else {"stdout": comparison == OK, **dict(file_db)},
            "findings": [], "recorded": [], "stderr_ignored": False,
            "env": "local,%s" % host,
            "cost": {"wall_clock_sec": 1.5, "cpu_time_sec": 0.1,
                     "peak_pids": 1, "peak_memory_mb": 1.5,
                     "peak_disk_mb": None, "created": []}}


def book_of(root, record_list, own=()):
    """RETURN: CRunBook of a run in 'root' that read a report with the records
    'record_list' and runs the cases 'own', (directory, task), itself."""
    fold = CReportFold(["github-1"])
    for said in record_list: fold.heard("github-1", said, True)
    fold.own_set = frozenset(own)
    def emit(kind, text="", **_):
        """RETURN: None. A fault is printed, without what is this machine's;
        that a case was registered is known."""
        if kind == "report": return
        print("    %s: %s" % (kind, re.sub(r"directory '.*", "directory ...",
                                           text)))
    return CRunBook(Plan(root, fold), emit)


def files_of(root, name="one"):
    """RETURN: list of str, the lines of the register and of the verdict file
    of a directory, without what differs from run to run."""
    found = []
    for file in ("book.csv", "hwut-verdicts.csv"):
        path = os.path.join(root, name, "TEST", "BOOK", file)
        found.append("%s:%s" % (file, "" if os.path.exists(path)
                                else " does not stand"))
        if not os.path.exists(path): continue
        with open(path) as handle: text = handle.read()
        text = text.replace(revision_record.hwut_text(), "<hwut>")
        found += ["  " + re.sub(r";[0-9TZ:-]{20};[A-Za-z0-9_-]{6}$",
                                ";<time>;<check>", line)
                  for line in text.splitlines()]
    return found


def test_same():
    """RETURN: None. See the head of this file."""
    runs = ((record("test-a.sh x"), record("test-a.sh y", NEQ),
             record("test-b.sh"), record("test-c.sh f", file_db={"r.json": True}),
             record("test-d.sh", LOUD)),
            (record("test-a.sh x", NEQ), record("test-a.sh y"),
             record("test-b.sh"), record("test-new.sh"),
             record("test-c.sh f", NEQ, file_db={"r.json": False}),
             record("test-d.sh")))
    roots = project(), project()
    for number, record_list in enumerate(runs, 1):
        print("-- run %i, one by one" % number)
        #  A DIRECTORY OF WHICH THE RUN RUNS A CASE ITSELF gathers nothing.
        one = book_of(roots[0], record_list, own=[("one/TEST", "another")])
        for said in record_list: one.heard("github-1", "one/TEST", said)
        one.closed()
        print("-- run %i, gathered" % number)
        all_ = book_of(roots[1], record_list)
        for said in record_list: all_.heard("github-1", "one/TEST", said)
        all_.closed()
        print("the same files: %s" % (files_of(roots[0]) == files_of(roots[1])))
        for line in files_of(roots[1]): print("    " + line)
    for root in roots: remove_tree(root)


def verdict_n(root, name):
    """RETURN: int, how many verdicts stand in the file of the directory
    'name'."""
    return max(0, sum(";true;" in line or ";false;" in line
                      for line in files_of(root, name)))


def test_when():
    """RETURN: None. See the head of this file."""
    record_list = [record("test-%s.sh" % c, directory=name)
                   for c in "abc" for name in ("one", "two")]
    for title, own, last_n in (
            ("only reports", (), 6),
            ("the run has a case of its own in 'two'",
             [("two/TEST", "test-own.sh")], 6),
            ("broken off after four", (), 4)):
        root = project()
        book = book_of(root, record_list, own)
        print("== %s" % title)
        for said in record_list[:last_n]:
            book.heard("github-1", said["directory"], said)
            print("    after %-18s one: %i  two: %i"
                  % (said["directory"][:4] + said["test"],
                     verdict_n(root, "one"), verdict_n(root, "two")))
        book.written()
        print("    at the end               one: %i  two: %i"
              % (verdict_n(root, "one"), verdict_n(root, "two")))
        remove_tree(root)


def holder(root, name):
    """RETURN: (Popen, str), another hwut that takes the directory 'name', and
    what it says."""
    made = subprocess.Popen([sys.executable, "-c", HOLDER % sys.path,
                             os.path.join(root, name, "TEST")],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            text=True)
    return made, made.stdout.readline().strip()


def ended(made):
    """RETURN: None. The process 'made' has ended."""
    made.stdin.close()
    made.wait()
    made.stdout.close()


def test_locked():
    """RETURN: None. See the head of this file."""
    record_list = [record("test-%s.sh" % c, directory=name)
                   for name in ("one", "two") for c in "ab"]
    root = project()
    book = book_of(root, record_list)
    book.heard("github-1", "one/TEST", record_list[0])
    for title in ("while it gathers", "after the last one"):
        made, said = holder(root, "one")
        ended(made)
        print("another hwut, %s: %s" % (title, said))
        book.heard("github-1", "one/TEST", record_list[1])
    remove_tree(root)
    root = project()
    made, said = holder(root, "one")
    print("another hwut: %s" % said)
    book = book_of(root, record_list)
    for said in record_list: book.heard("github-1", said["directory"], said)
    book.closed()
    print("    one: %i  two: %i" % (verdict_n(root, "one"),
                                    verdict_n(root, "two")))
    ended(made)
    remove_tree(root)


def test_read():
    """RETURN: None. See the head of this file."""
    root  = project()
    first = book_of(root, [record("test-a.sh")])
    first.heard("github-1", "one/TEST", record("test-a.sh"))
    first.closed()
    read_list, read = [], revision_record.read

    def counted(path, dir_name):
        """RETURN: as 'revision_record.read', which is called."""
        read_list.append(path)
        return read(path, dir_name)
    revision_record.read = counted
    book = Bookkeeper(os.path.join(root, "one", "TEST"))
    for _ in range(5): book.book()
    print("asked 5 times, read: %i" % len(read_list))
    given = book.book()
    given["test-a.sh"]["choices"].clear()
    given["test-of-nobody.sh"] = {"choices": {}}
    print("what was given is changed; the next one gets: %s"
          % {test: len(said["choices"]) for test, said in book.book().items()})
    print("read: %i" % len(read_list))
    other = book_of(root, [record("test-b.sh")])
    other.heard("github-1", "one/TEST", record("test-b.sh"))
    other.closed()
    del read_list[:]
    print("another one has written: %s, read: %i"
          % (sorted(book.book()), len(read_list)))
    remove_tree(root)


def test_elsewhere():
    """RETURN: None. See the head of this file."""
    root = project()
    for host in ("github-1", "local"):
        said = record("test-on-%s.sh" % host, host=host)
        book = book_of(root, [said])
        book.heard("github-1", "one/TEST", said)
        book.closed()
    place = os.path.join(root, "one", "TEST")
    print("booked: %i" % verdict_n(root, "one"))
    print("traces: %s" % sorted({key[1] for key
                                 in traces.TraceDb(place).read()}))
    remove_tree(root)


{"same": test_same, "when": test_when, "locked": test_locked,
 "read": test_read, "elsewhere": test_elsewhere}[sys.argv[1]]()
print("<hwut-end>")
