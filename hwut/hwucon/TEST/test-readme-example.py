#! /usr/bin/env python3
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:   "The README's own example, read: section 0 is measured, not asserted"
#     choices: ["glance"]
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE EXAMPLE OF 'hwucon/README.txt' SECTION 0 IS READ BY THE
         REFERENCE, and its tree printed -- for no variant and for each
         one the text declares.

         Section 0 shows the whole language in one text and states what it
         reads to. A reader meets the language there before any rule, so
         an example that has gone wrong is worse than none: he learns
         something the parser does not do. This page takes the text OUT OF
         THE README ITSELF -- not a copy of it -- so that a form which
         changes moves this GOOD, and the author sees it (T-20).

CHOICES: glance   the example, read for no variant and for each of the
                  four it declares; every reading's tree, and its faults.
                  THERE MUST BE NONE.

MEASURED when section 0 was written (2026-12-21): two faults stood in the
         example, both found by parsing it -- a comment behind '\"\"\"'
         became part of the text (H-16 takes it as written), and a rule
         number behind 'variants [ ... ]' without a '#' was a bare word.
______________________________________________________________________________
"""
import os
import sys

_cur = os.path.abspath(os.path.dirname(__file__))
while os.path.basename(_cur) != "hwut":
    _cur = os.path.dirname(_cur)
sys.path.insert(0, os.path.dirname(_cur))

from hwut.support.test_writing.python.hwut_runner import HwutRunner  # noqa: E402
from hwut.hwucon.parser import parse                           # noqa: E402
from hwut.hwucon import plain                                      # noqa: E402

README = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                      "README.txt")
#  WHERE THE EXAMPLE STANDS in the README: from its first line to the
#  sentence that follows it. Both are the section's own words; where they
#  move, this page says so rather than reading the wrong thing.
BEGIN = "    #  A comment runs to the line's end"
END   = "IT READS INTO ONE OBJECT (H-6)"
#  The example is indented by four in the README; a text is read without it.
INDENT = 4


def example_text():
    """
    RETURN: str, the text of the README's section 0, as a reader would
            save it: the block between BEGIN and END, each line without
            the README's own indentation.
            raises SystemExit, where the block does not stand there -- the
            section was reworded, and this page must follow it.
    """
    with open(README, encoding="utf-8") as handle:
        whole = handle.read()
    begin = whole.find(BEGIN)
    end   = whole.find(END)
    if begin < 0 or end < 0 or end < begin:
        raise SystemExit("REFUSED: hwucon/README.txt holds no example "
                         "between '%s ...' and '%s': section 0 was "
                         "reworded -- follow it here" % (BEGIN.strip(), END))
    line_list = whole[begin:end].rstrip("\n").split("\n")
    return "\n".join(line[INDENT:] if line.startswith(" " * INDENT) else line
                     for line in line_list) + "\n"


def declared_tuple(text):
    """
    RETURN: tuple of str, every variant the text declares, '<NAMESPACE>.
            <NAME>' each, in the order written -- from the parse's own
            declaration ('ObjectNode.variants', H-70), never from a second
            grammar of this page. A namespace alone carries no dot and is
            no variant to read for.
    """
    document, _ = parse(text, "README section 0")
    return tuple(name for name in (document.variants or ()) if "." in name)


def test_glance():
    """RETURN: None. The example read for no variant and for each one it
    declares: the tree, and the faults -- there must be none."""
    text = example_text()
    print("--- the example, as section 0 shows it ---")
    for line in text.rstrip("\n").split("\n"):
        print("    %s" % line if line else "")
    for name_set in ((),) + tuple((name,) for name in declared_tuple(text)):
        print("\n--- read for %s ---"
              % (", ".join(name_set) if name_set else "no variant"))
        triggered = set()
        document, fault_list = parse(text, "rig.conf",
                                     set(name_set), triggered=triggered)
        for key, value in plain._plain(document).items():
            print("    %-18s %r" % (key, value))
        print("    triggered: %s" % (", ".join(sorted(triggered)) or "none"))
        for fault in fault_list: print("    FAULT %s" % fault)
        print("    faults: %d" % len(fault_list))


HwutRunner(sys.argv,
           "The README's own example, read;", {
    "glance": test_glance,
}).run()
