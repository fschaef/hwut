#! /usr/bin/env python3
#
# @hwut {
#     title:    "The verdict file: its lines, their check, which of them count"
#     choices {
#         lines   { requirements: ["engine.bookkeeper.verdicts_by_revision"] }
#         check   { requirements: ["engine.bookkeeper.checksum"] }
#         counts  { requirements: ["engine.bookkeeper.verdicts_by_revision",
#                                  "engine.bookkeeper.verdict_names_variant"] }
#         twice   { requirements: ["engine.bookkeeper.verdict_twice"] }
#         former  { requirements: ["engine.bookkeeper.verdict_names_its_run"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE FORMAT OF 'BOOK/hwut-verdicts.csv' BY ITSELF (intend/75,
         spec/75 S-1, S-2), below every face: 'revision_record.py'.

CHOICES:

lines    lines written and read back: the head, ten cells, sorted by
         test, then choice, then the file of an O-64 row, then the
         variant. A run is named by its test and its choice, never by a
         number (intend/79). A line of another hwut is read like any
         other.
check    what does not sum is no verdict: a cell changed, a cell
         missing, the same line read in another directory; a first line
         that is not hwut's makes the whole file none.
counts   which lines count for a reader: the revision and the variant
         asked for, nothing else -- '+changes' is another revision.
twice    two lines of one run and variant (a file held in a revision
         system and merged): the failing one stands, else the upper one.
former   a file of the form before intend/79, its lines naming a run by
         the register's id: not read -- no line of it counts, none is
         called broken --, and the next write puts the file anew.
______________________________________________________________________________
"""
import os
import re
import sys
import tempfile

import config                                            # noqa: F401

from hwut.auxiliary.remove_tree import remove_tree       # noqa E402
from hwut.engine.bookkeeper import revision_record as record  # noqa E402

HERE = "component/TEST"


def masked(text):
    """RETURN: str, 'text' with what is the installation's or the
    machine's cut: the hwut a line names, and its check."""
    text = text.replace(record.hwut_text(), "<hwut>")
    return re.sub(r";[A-Za-z0-9_-]{6}$", ";<check>", text, flags=re.M)


def line(test, choice="", verdict="true", revision="r1", variant="",
         report="ok"):
    """RETURN: CLine, the verdict of the run '(test, choice)', made as hwut
    makes it, at a fixed time."""
    return record.line_made(HERE, (test, choice), variant, verdict,
                            revision, "linux,local", report,
                            "2026-12-24T10:00:00Z")


def shown(found):
    """RETURN: None. A CRecord, printed."""
    print("    head_f=%s broken_n=%i former_f=%s"
          % (found.head_f, found.broken_n, found.former_f))
    for item in found.line_list:
        print("    | " + masked(item.text()))


def main(choice):
    directory = tempfile.mkdtemp(prefix="hwut_verdict_file_")
    path = record.path_of(directory)
    try:
        if choice == "lines":
            foreign = record.CLine("test-z.sh", "", "", "true", "r1",
                                   "1.9.9-AAAAAA", "local,local", "ok",
                                   "2025-01-01T00:00:00Z")
            foreign = record.CLine(*foreign.cell_list(),
                                   record.check_of(HERE,
                                                   foreign.cell_list()))
            given = [line("test-c.sh"), line("test-b.sh", "y"),
                     line("test-b.sh", "x"), line("test-b.sh", "x//b.csv"),
                     line("test-b.sh", "x", variant="OPT.O3"),
                     line("test-b.sh", "x//a.csv"),
                     line("test-c.sh", "//r.json"), line("test-a.sh"),
                     foreign]
            record.write(path, record.line_db_of(given))
            print("## the file")
            for text in open(path).read().splitlines():
                print("    | " + masked(text))
            print("## read back")
            shown(record.read(path, HERE))
            print("## nothing to hold: the file goes")
            record.write(path, {})
            print("    stands: %s" % os.path.exists(path))
            shown(record.read(path, HERE))
        elif choice == "check":
            record.write(path, record.line_db_of([line("test-1.sh"),
                                                  line("test-2.sh"),
                                                  line("test-3.sh")]))
            text = open(path).read()
            print("## as written")
            shown(record.read(path, HERE))
            print("## a cell of test-2.sh changed")
            open(path, "w").write(text.replace("test-2.sh;;;true;",
                                               "test-2.sh;;;false;"))
            shown(record.read(path, HERE))
            print("## a cell of test-3.sh gone")
            open(path, "w").write(text.replace("test-3.sh;;;true;r1;",
                                               "test-3.sh;;;true;"))
            shown(record.read(path, HERE))
            print("## the same file, read in another directory")
            open(path, "w").write(text)
            shown(record.read(path, "other/TEST"))
            print("## a first line that is not hwut's")
            open(path, "w").write("# something else\n" + text)
            shown(record.read(path, HERE))
        elif choice == "counts":
            given = [line("test-1.sh"),
                     line("test-2.sh", revision="r1+changes"),
                     line("test-3.sh", "x", revision="r0"),
                     line("test-4.sh", "x", variant="OPT.O3"),
                     line("test-4.sh", "x", verdict="false",
                          report="deviation")]
            for revision, variant in (("r1", ""), ("r1+changes", ""),
                                      ("r1", "OPT.O3"), ("r2", "")):
                found = record.countable_db(given, revision, variant)
                print("## revision=%s variant=%r" % (revision, variant))
                for run in sorted(found):
                    print("    %s %s %s" % (run[0], run[1] or "-",
                                            found[run].verdict))
                if not found: print("    (none)")
        elif choice == "twice":
            given = [line("test-1.sh"),
                     line("test-1.sh", verdict="false", report="deviation"),
                     line("test-2.sh", "x", report="upper"),
                     line("test-2.sh", "x", report="lower"),
                     line("test-3.sh")]
            print("## runs that stand twice: %i" % record.twice_n(given))
            line_db = record.line_db_of(given)
            for key in sorted(line_db):
                print("    %s %s %s %s" % (key[0][0], key[0][1] or "-",
                                           line_db[key].verdict,
                                           line_db[key].report))
        elif choice == "former":
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as fh:
                fh.write(record.FORMER_HEAD_LINE + "\n"
                         "0;;true;r1;2.0.0a3-AAAAAA;local,local;ok;"
                         "2026-12-24T10:00:00Z;AAAAAA\n"
                         "0.1;;false;r1;2.0.0a3-AAAAAA;local,local;"
                         "deviation;2026-12-24T10:00:00Z;AAAAAA\n")
            print("## a file of the form before: a run by its id")
            found = record.read(path, HERE)
            shown(found)
            print("    counting for r1: %i"
                  % len(record.countable_db(found.line_list, "r1", "")))
            print("## the next write puts it anew")
            record.write(path, record.line_db_of([line("test-1.sh")]))
            for text in open(path).read().splitlines():
                print("    | " + masked(text))
    finally:
        remove_tree(directory)
    print("<hwut-end>")


if __name__ == "__main__":
    main(sys.argv[1])
