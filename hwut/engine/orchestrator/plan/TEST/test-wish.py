#! /usr/bin/env python3
#
# @hwut {
#     title:      "Wish: keywords read, cases selected"
#     choices {
#         anchors { requirements: ["engine.orchestrator.plan.time_anchors"] }
#         base    { requirements: ["engine.orchestrator.plan.cases_by_base", "engine.orchestrator.plan.base_needs_bookkeeper"] }
#         globs   { requirements: ["engine.orchestrator.plan.cases_by_glob"] }
#         parsing { requirements: ["engine.orchestrator.plan.wish_keywords"] }
#         refused { requirements: ["engine.orchestrator.plan.wish_refused"] }
#         take    { requirements: ["engine.orchestrator.plan.wish_taken_by_face"] }
#         one-reader { requirements: ["engine.orchestrator.plan.wish_one_reader"] }
#         place    { requirements: ["engine.orchestrator.plan.wish_place_words"] }
#     }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE WISH -- the selection keywords read off a command line, and
         the cases they select out of a directory.

CHOICES: parsing, anchors, refused, globs, base, take, one-reader,
         place;      (far: retired with the far run, plan/50 PF-C)

DESCRIPTION:

parsing  every keyword read, alone and together, and how the wish
         writes itself back; arguments that are none of them are handed
         back untouched. A requirement label 'rq/<id>' is read as a label,
         the implementation id's steps joined by '.' (spec/46 3.3), a
         glob character in any step (intend/44 P-g).

anchors  the instant every anchor names, reckoned in UTC off a stated
         clock: a Thursday in May.

refused  a point that cannot be read, a keyword standing without its
         value, '--fail' beside '--pass', an empty window: refused at
         the door, by name. And the three worlds (intend/three-worlds):
         '-l' beside any wishlist argument -- a word, a bare target --,
         '-F', '-e' and '-k', gone from every face (spec 43, T-t), a
         requirement label that is no implementation id -- a '-', nothing,
         a definition ('rq/+net', spec/46 4.3) --, a wishlist's 'label:'
         line. A glob in 'rq/' is read (P-g).

globs    globs over both members of the target form; several globs hold
         one question and are OR'ed; an empty match is legal.

take     a face says which wish words it takes ('take_tuple'): the
         others are not read and come back as typed, in order, for the
         face's own reader to refuse; a short spelling taken by its long
         one; 'operand_ends_f' -- the first bare word ends the reading,
         and the words after it are not read, wish words included.

one-reader
         EVERY 'Wish(...)' A FACE BUILDS, listed (services/, read with
         'ast'): a face reads its command line through 'parse_wish', so
         a face that builds its own wish again moves this list. Standing
         2026-11-03: one, the comparison of 'hwut.report.features'.

place    '--toolbox <path>', '--exclude-toolbox <path>', '--host <name>' and
         '--exclude-host <name>' (intend/85 laws 34, 35): read by every face
         that takes a wish, spelt back, each name once, in order; whose
         share is out of a RUN, over the hosts 'local', 'r1', 'r2' -- in a
         face that runs nothing the word is asked of the last verdict, and
         takes no share out; a word without a name, a word whose opposite
         takes the same out again, the words of before; a face taking only
         these words ('hwut.play'), one that takes others.
         MEASURED before S-14: the names were toolboxes that a run took,
         'local' one of them, and the words were for the faces that run.

base     the base questions answered out of a book: '--fail', '--pass',
         '--since=' shunning the never-run, '--until=' wanting them --
         the stale wish -- and the questions AND'ed. Asking the base
         without a Bookkeeper is refused.
______________________________________________________________________________
"""
import ast
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from config import HwutRunner                                # noqa: F401

from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.engine.bookkeeper.api import E_TestVerdict
from hwut.engine.orchestrator.exploration.explorer import explore
from hwut.engine.orchestrator.exploration.task_list_query import \
                                                         CTestTaskListQuery
from hwut.engine.orchestrator.plan.wish import (Wish, WishError,
                                               cutoff_instant, parse_wish,
                                               with_targets,
                                               PLACE_WORD_TUPLE)


NOW = datetime(2026, 5, 14, 15, 30, 0, tzinfo=timezone.utc)   # a Thursday


class BookStub:
    """A book of stated entries: (file, choice) -> (verdict, age in
    seconds). It answers 'result' -- the BOOK'S half, a decision -- and
    names a directory whose LOCAL OBSERVATION DATABASE carries the
    other half, the instant and the duration (E-22): two questions,
    two sources, as the framework has them."""

    def __init__(self, entry_db, directory=None, duration_db=None):
        """RETURN: BookStub over 'entry_db'; where a 'directory' is
        given, the ages are written there as observations."""
        self.entry_db = entry_db
        self.directory = directory
        if directory is None: return
        from hwut.engine.bookkeeper.api import (ObservationDb,
                                                       Observation)
        db = ObservationDb(directory)
        for (test, choice), (_verdict, age_sec) in entry_db.items():
            when = NOW - timedelta(seconds=age_sec)
            db.note(test, choice, "Run",
                    Observation(when=int(when.timestamp()),
                                duration_ms=(duration_db or {})
                                            .get((test, choice))))

    def result(self, test, choice):
        """
        RETURN: dict, the entry for that case / None, where the book
                has none.

        THE SIGNATURE IS THE REAL BOOK'S (E-43): a verdict for a
        (test, choice), and no operation -- the operation names an
        observation, which the local database answers, never the
        book. A stub that takes what the real thing does not is a
        stub that hides the very call it should test.
        """
        entry = self.entry_db.get((test, choice))
        if entry is None: return None
        verdict, _age_sec = entry
        #  THE VALUE IS THE REAL BOOK'S TOO (B-14): an E_TestVerdict,
        #  never a bare bool, since '--fail' asks 'failed_f' of it.
        return {"verdict": E_TestVerdict.of_bool(verdict)}


def banner(label):
    """RETURN: None. Section heading."""
    print()
    print("--- %s ---" % label)


def build_directory():
    """
    RETURN: [0] CTestAppSet  four applications of mixed shape.
            [1] str          the directory, for the caller to remove.
    """
    directory = tempfile.mkdtemp(prefix="hwut_wish_")
    file_db = {
        "test-a.py":   '# @hwut { title: "A", choices: ["one", "two"] }\n',
        "test-b.py":   '# @hwut { title: "B" }\n',
        "test-net.py": '# @hwut { title: "Net" }\n',
        "quick-3.py":  '# @hwut { title: "Q", choices: ["one"] }\n',
    }
    for name, content in file_db.items():
        with open(os.path.join(directory, name), "w") as fh:
            fh.write(content)
    return explore(directory).app_set, directory


def show(sequence):
    """RETURN: None. The selected calls, one per line."""
    print("    %d case(s)" % len(sequence))
    for case in sequence:
        print("        %s %s" % (case.source_file,
                                 "-" if case.choice is None
                                     else case.choice))


def select(app_set, wish, book=None):
    """RETURN: None. Shows the wish and what it selects."""
    print("    WISH: %s" % wish)
    show(CTestTaskListQuery(wish, book, now=NOW).get_test_cases(app_set))


def test_parsing():
    """RETURN: None. Every keyword read off a command line."""
    for argv in ([],
                 ["--fail"],
                 ["--pass"],
                 ["--since=2h"],
                 ["--until=yesterday"],
                 ["--since=monday", "--until=last-week"],
                 ["--glob", "test-*.py"],
                 ["--glob=test-a.py one"],
                 ["--fail", "--since=7d", "--glob", "test-a.py *",
                  "--glob", "quick-[0-9].py"],
                 ["--fail", "--directory=x", "some-file.py"],
                 ["-l", "rq/display AND NOT slow"],
                 ["-l", "rq/demo.*.compare.* OR rq/gateway.port.receive:slot"]):
        wish, rest = parse_wish(argv)
        banner(" ".join(argv) or "(nothing)")
        print("    wish : %s" % wish)
        print("    rest : %s" % (", ".join(rest) or "-"))
        print("    asks nothing: %s" % wish.states_nothing_f())


def test_anchors():
    """RETURN: None. The instant every anchor names, off the stated
    clock: Thursday, 14 May 2026, 15:30 UTC."""
    banner("clock: %s (a Thursday)" % NOW.isoformat())
    for spec in ("2h", "today", "yesterday", "last-week", "last-month",
                 "monday", "thursday", "friday", "sunday",
                 "january", "may", "december"):
        print("    %-12s -> %s"
              % (spec, cutoff_instant(spec, NOW).isoformat()))


def test_refused():
    """RETURN: None. What the command line cannot mean."""
    for argv in (["--since=2"], ["--since=xh"], ["--since="],
                 ["--since"], ["--until"], ["--glob"], ["--since=-1h"],
                 ["--until=noon"], ["--fail", "--pass"],
                 ["--since=1h", "--until=2h"],
                 #  RETIRED (intend/45 R-3, services E-230): no walk enters
                 #  an inner root.
                 ["--no-bubbles"], ["--no-boundary"]):
        banner(" ".join(argv))
        try:
            parse_wish(argv)
            print("NOT REFUSED -- a law is broken")
        except WishError as error:
            print("REFUSED: %s" % error)
    #  THE THREE WORLDS (intend/three-worlds, ruled 2026-10-31).
    for argv in (["-l", "slow", "--fail"], ["--dir", "net", "-l", "slow"],
                 ["--since=2h", "--label=slow"], ["-l", "slow", "--glob", "x"],
                 ["-F", "scroll"], ["-e", "REQ-1"], ["--keys=gui"],
                 ["--feature=scroll"], ["-k", "gui"],
                 ["-l", "rq/+net"], ["-l", "rq/"], ["-l", "rq/a-b"]):
        banner(" ".join(argv))
        try:
            parse_wish(argv)
            print("NOT REFUSED -- a law is broken")
        except WishError as error:
            print("REFUSED: %s" % error)
    banner("-l slow test-route.sh   (a bare target)")
    try:
        with_targets(parse_wish(["-l", "slow"])[0], ["test-route.sh"])
        print("NOT REFUSED -- a law is broken")
    except WishError as error:
        print("REFUSED: %s" % error)
    banner("--wishlist l.txt   ('label: slow' on line 2)")
    import tempfile
    with tempfile.TemporaryDirectory() as work:
        path = os.path.join(work, "l.txt")
        with open(path, "w") as fh: fh.write("test-a.sh\nlabel: slow\n")
        try:
            parse_wish(["--wishlist", path])
            print("NOT REFUSED -- a law is broken")
        except WishError as error:
            print("REFUSED: %s" % str(error).replace(path, "l.txt"))


def test_globs():
    """RETURN: None. Globs over both members of the target form."""
    app_set, directory = build_directory()
    try:
        banner("everything the directory offers")
        select(app_set, Wish())

        banner("a file glob: every choice of every match")
        select(app_set, Wish(glob_tuple=("test-*.py",)))

        banner("a choice glob beside it")
        select(app_set, Wish(glob_tuple=("test-a.py *",)))

        banner("a set in the file member")
        select(app_set, Wish(glob_tuple=("quick-[0-3].py *",)))

        banner("two globs hold ONE question: OR")
        select(app_set, Wish(glob_tuple=("test-b.py", "test-a.py one")))

        banner("a glob matching nothing: legal, empty")
        select(app_set, Wish(glob_tuple=("test-*.pt",)))
    finally:
        remove_tree(directory, ignore_errors=True)


def test_base():
    """RETURN: None. The questions the book answers."""
    app_set, directory = build_directory()
    book = BookStub({
        ("test-a.py", "one"): (False,   600),    # failed, 10 minutes ago
        ("test-a.py", "two"): (True,    600),    # stood,  10 minutes ago
        ("test-b.py", None):  (False, 90000),    # failed, over a day ago
        ("test-net.py", None): (True, 90000),    # stood,  over a day ago
        #  'quick-3.py one' was never run.
    }, directory=directory,
       duration_db={("test-a.py", "one"):   120,   # 0.12 s
                    ("test-a.py", "two"):  4500,   # 4.5  s
                    ("test-b.py", None):    900})  # 0.9  s -- and
                                                   # 'test-net.py' was
                                                   # observed with NO
                                                   # duration at all
    try:
        banner("--fail")
        select(app_set, Wish(fail_f=True), book)

        banner("--pass")
        select(app_set, Wish(pass_f=True), book)

        banner("--since=2h : the never-run case is not wanted")
        select(app_set, Wish(since_spec="2h"), book)

        banner("--faster-than=1 : this machine's own observation; a "
               "case it never observed, and one it observed without a "
               "duration, are NOT selected")
        select(app_set, Wish(faster_than_ms=1000), book)

        banner("--until=2h : the stale wish -- the never-run counted")
        select(app_set, Wish(until_spec="2h"), book)

        banner("--until=yesterday : older anchors reach further back")
        select(app_set, Wish(until_spec="yesterday"), book)

        banner("--fail --since=2h : the questions are AND'ed")
        select(app_set, Wish(fail_f=True, since_spec="2h"), book)

        banner("--fail --until=2h : the never-run answers NO to --fail")
        select(app_set, Wish(fail_f=True, until_spec="2h"), book)

        banner("--fail --glob 'test-b.py' : keyword and glob, AND'ed")
        select(app_set, Wish(fail_f=True, glob_tuple=("test-b.py",)),
               book)

        banner("asking the base without a Bookkeeper: refused")
        try:
            CTestTaskListQuery(Wish(fail_f=True))
            print("NOT REFUSED -- a law is broken")
        except AssertionError as error:
            print("REFUSED: %s" % error)
    finally:
        remove_tree(directory, ignore_errors=True)


def test_take():
    """RETURN: None. A face's own share of the wish's words."""
    execute = ("--dir", "--exclude-dir", "--no-bubbles", "--no-boundary")
    for title, argv, take_tuple, operand_ends_f in (
        ("takes none (hwut.play)",
         ["--fail", "-l", "x", "--glob=y", "test-a.py", "one", "--raw"],
         (), False),
        ("takes '--label': both spellings",
         ["-l", "mine", "--fail"], ("--label",), False),
        ("takes '--label': both spellings, '=' forms",
         ["-l=mine", "--glob=z"], ("--label",), False),
        ("the walk's words, an operand ending (hwut.execute)",
         ["-i", "--dir", "a", "--exclude-dir=a/b",
          "build", "--dir", "z", "-q"], execute, True),
        ("an operand ending: a value is no operand",
         ["--dir", "build", "-c", "ls -l", "--dir", "a"], execute, True),
        ("an operand ending: '+x' is no operand",
         ["+x", "--dir", "a", "build"], execute, True)):
        wish, rest = parse_wish(argv, take_tuple=take_tuple,
                                operand_ends_f=operand_ends_f)
        banner("%s: %s" % (title, " ".join(argv)))
        print("    take : %s%s" % (", ".join(take_tuple) or "-",
                                   "   operand ends" if operand_ends_f
                                   else ""))
        print("    wish : %s%s" % (wish, "   --no-bubbles"
                                   if wish.no_bubbles_f
                                   and wish.states_nothing_f() else ""))
        print("    rest : %s" % (", ".join(rest) or "-"))
        #  THE FACE'S USAGE TOKENS, derived from the one table (2026-11-15).
        from hwut.engine.orchestrator.plan.wish import usage_token_tuple
        print("    usage: %s" % (" ".join(usage_token_tuple(take_tuple))
                                 or "-"))


def test_place():
    """RETURN: None. What a run requires, and whose it is: the words read,
    spelt back, refused."""
    run = {"platform_f": True}
    for title, argv, keyword_db in (
        ("a tool", ["--toolbox", "dev.gcc"], {}),
        ("several, each once, in order",
         ["--toolbox", "dev", "--toolbox=gcc", "--toolbox", "dev", "--fail"], {}),
        ("not wanted", ["--exclude-toolbox", "dev", "--exclude-toolbox=gcc"],
         {}),
        ("both", ["--toolbox", "dev", "--toolbox", "gcc", "--exclude-toolbox",
                  "gcc"], {}),
        ("both of the same", ["--toolbox", "dev", "--exclude-toolbox=dev"], {}),
        ("a host, in a face that runs", ["--host", "r1"], run),
        ("a host, in one that does not", ["--host", "r1"], {}),
        ("a host, in one that shows what a run would do", ["--host", "r1"],
         {"cut_f": True}),
        ("two hosts", ["--host", "r1", "--host=local"], run),
        ("a host not wanted", ["--exclude-host", "r2", "--exclude-host=r2"],
         run),
        ("both", ["--host", "r1", "--host", "r2", "--exclude-host", "r2"], run),
        ("both of the same", ["--host=r1", "--exclude-host=r1"], run),
        ("beside a label", ["-l", "slow", "--toolbox", "dev", "--host", "r1"],
         {}),
        ("a face taking these words alone (hwut.play)",
         ["--toolbox", "dev", "--fail", "test-a.py", "one"],
         {"platform_f": True, "take_tuple": PLACE_WORD_TUPLE}),
        ("a face taking some wish words, not these (hwut.execute)",
         ["--toolbox", "dev", "--dir", "a"], {"take_tuple": ("--dir",)}),
        ("no name", ["--exclude-toolbox"], {}),
        ("no name", ["--exclude-host"], run),
        ("no name", ["--toolbox"], {}),
        ("no name", ["--toolbox="], {}),
        ("no name", ["--host"], run),
        ("the word of before", ["-p", "linux"], run),
        ("the word of before", ["--exclude-platform=linux"], run),
        ("the word of before", ["--exclude-local"], run),
        ("the word of before", ["--requires=gcc"], {}),
        ("the word of before", ["--tools=gcc,vvp"], {})):
        banner("%s: %s" % (title, " ".join(argv)))
        try:
            wish, rest = parse_wish(argv, **keyword_db)
        except WishError as error:
            print("    REFUSED: %s" % error)
            continue
        print("    wish       : %s%s" % (wish, ", which asks the book"
                                         if wish.asks_base_f() else ""))
        print("    out of it  : %s" % (", ".join(
                       "the share of '%s'" % name
                       for name in ("local", "r1", "r2")
                       if wish.host_out_f(name)) or "-"))
        print("    rest       : %s" % (", ".join(rest) or "-"))


def wish_build_list(top):
    """
    RETURN: list of str, '<path>:<line>' for every call 'Wish(...)' in
            the Python modules below 'top' (test pages, 'TEST' and
            '__pycache__' left out), paths relative to 'top', sorted.
    """
    found = []
    for here, name_list, file_list in os.walk(top):
        name_list[:] = sorted(n for n in name_list
                              if n not in ("TEST", "__pycache__"))
        for name in sorted(file_list):
            if not name.endswith(".py") or name.startswith("test-"):
                continue
            path = os.path.join(here, name)
            with open(path, encoding="utf-8") as fh:
                tree = ast.parse(fh.read(), path)
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) \
                   and isinstance(node.func, ast.Name) \
                   and node.func.id == "Wish":
                    found.append("%s:%i" % (os.path.relpath(path, top),
                                            node.lineno))
    return sorted(found)


def test_one_reader():
    """RETURN: None. Every wish a face builds, listed."""
    import config
    top = os.path.join(config.HWUT_DIRECTORY, "services")
    banner("Wish(...) built in services/, not read by 'parse_wish'")
    for line in wish_build_list(top):
        print("    %s" % line.split(":")[0])
    planted_dir = tempfile.mkdtemp(prefix="hwut_wish_planted_")
    with open(os.path.join(planted_dir, "face.py"), "w") as fh:
        fh.write("from x import Wish\nwish = Wish()\n")
    banner("a planted face that builds its own: named")
    for line in wish_build_list(planted_dir):
        print("    %s" % line)
    remove_tree(planted_dir)


if __name__ == "__main__":
    HwutRunner(sys.argv,
               "Wish: keywords read, cases selected;", {
        "parsing": test_parsing,
        "anchors": test_anchors,
        "refused": test_refused,
        "globs":   test_globs,
        "base":    test_base,
        "take":    test_take,
        "one-reader": test_one_reader,
        "place": test_place,
    }).run()
