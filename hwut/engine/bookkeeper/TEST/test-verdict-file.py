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
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE FORMAT OF 'TMP/hwut-verdicts.csv' BY ITSELF (intend/75,
         spec/75 S-1, S-2), below every face: 'revision_record.py'.

CHOICES:

lines    lines written and read back: the head, nine cells, sorted by
         run id, then the file of an O-64 row, then the variant. A line
         of another hwut is read like any other.
check    what does not sum is no verdict: a cell changed, a cell
         missing, the same line read in another directory; a first line
         that is not hwut's makes the whole file none.
counts   which lines count for a reader: the revision and the variant
         asked for, nothing else -- '+changes' is another revision.
twice    two lines of one run and variant (a file held in a revision
         system and merged): the failing one stands, else the upper one.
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


def line(run, verdict="true", revision="r1", variant="", report="ok"):
    """RETURN: CLine, made as hwut makes it, at a fixed time."""
    return record.line_made(HERE, run, variant, verdict, revision,
                            "linux,local", report, "2026-12-24T10:00:00Z")


def shown(found):
    """RETURN: None. A CRecord, printed."""
    print("    head_f=%s broken_n=%i" % (found.head_f, found.broken_n))
    for item in found.line_list:
        print("    | " + masked(item.text()))


def main(choice):
    directory = tempfile.mkdtemp(prefix="hwut_verdict_file_")
    path = os.path.join(directory, "TMP", record.VERDICT_FILE_NAME)
    try:
        if choice == "lines":
            foreign = record.CLine("7", "", "true", "r1", "1.9.9-AAAAAA",
                                   "local,local", "ok",
                                   "2025-01-01T00:00:00Z")
            foreign = record.CLine(*foreign.cell_list(),
                                   record.check_of(HERE,
                                                   foreign.cell_list()))
            given = [line("10"), line("2.1"), line("2"), line("2//b.csv"),
                     line("2", variant="OPT.O3"), line("2//a.csv"), foreign]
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
            record.write(path, record.line_db_of([line("1"), line("2"),
                                                  line("3")]))
            text = open(path).read()
            print("## as written")
            shown(record.read(path, HERE))
            print("## a cell of run 2 changed")
            open(path, "w").write(text.replace("2;;true;", "2;;false;"))
            shown(record.read(path, HERE))
            print("## a cell of run 3 gone")
            open(path, "w").write(text.replace("3;;true;r1;", "3;;true;"))
            shown(record.read(path, HERE))
            print("## the same file, read in another directory")
            open(path, "w").write(text)
            shown(record.read(path, "other/TEST"))
            print("## a first line that is not hwut's")
            open(path, "w").write("# something else\n" + text)
            shown(record.read(path, HERE))
        elif choice == "counts":
            given = [line("1"), line("2", revision="r1+changes"),
                     line("3", revision="r0"), line("4", variant="OPT.O3"),
                     line("4", verdict="false", report="deviation")]
            for revision, variant in (("r1", ""), ("r1+changes", ""),
                                      ("r1", "OPT.O3"), ("r2", "")):
                found = record.countable_db(given, revision, variant)
                print("## revision=%s variant=%r" % (revision, variant))
                for run in sorted(found):
                    print("    %s %s" % (run, found[run].verdict))
                if not found: print("    (none)")
        elif choice == "twice":
            given = [line("1"), line("1", verdict="false", report="deviation"),
                     line("2", report="upper"), line("2", report="lower"),
                     line("3")]
            print("## runs that stand twice: %i" % record.twice_n(given))
            line_db = record.line_db_of(given)
            for key in sorted(line_db):
                print("    %s %s %s" % (key[0], line_db[key].verdict,
                                        line_db[key].report))
    finally:
        remove_tree(directory)
    print("<hwut-end>")


if __name__ == "__main__":
    main(sys.argv[1])
