#! /usr/bin/env python3
#
# @hwut {
#     title:   "A file that hwut writes ends its lines alike on every system: every writer of text says how"
#     requirements: ["adm.written_text_names_its_line_end"]
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHAT hwut WRITES IS ONE TEXT ON EVERY SYSTEM -- '/' in a path
         ('test-one-separator.py'), and a line feed at a line's end. A file
         opened for text without a word about the line end gets the
         system's: on Windows '\\r\\n'.

         MEASURED 2027-01-02 on windows-latest: the 'setup.conf' that
         'hwut.support' wrote differed from the template that
         'hwut.config.show --root-conf-template' printed -- in nothing but
         the line ends ('test-book-defects-3.sh demo-root'). A 'hwut.conf',
         a list, a report written there and committed differs from the one
         written on Linux in every line.

THE RULE: every place of hwut's own code that opens a file to write text
          -- 'open(..., "w" | "a" | "x")', '.write_text(' -- names the
          line end: 'newline=' stands in the call. Binary writers are not
          concerned.

          Pages ('TEST/') and the demonstrations are not hwut's own code.
______________________________________________________________________________
"""
import os
import re

HWUT        = os.path.abspath(os.path.join(os.path.dirname(
                  os.path.abspath(__file__)), "..", ".."))
GROUND_LIST = ["auxiliary", "engine", "services", "support"]
PRUNED_SET  = {"TEST", "TMP", "__pycache__", "demo"}
WRITER_RE   = re.compile(r"""\bopen\((?:[^()]|\([^()]*\))*?["'](?:w|a|x)\+?["']"""
                         r"""|\.write_text\(""")


def call_of(line_list, i):
    """RETURN: str, the call that begins in line 'i' of 'line_list', to the
    line that closes its brackets (counted; at most six lines)."""
    text = line_list[i]
    for following in line_list[i + 1:i + 6]:
        if sum(text.count(c) for c in "([{") \
           <= sum(text.count(c) for c in ")]}"): break
        text += " " + following
    return text


def found_list():
    """RETURN: list of (str, int), sorted: file (relative to the tree, with
    '/') and line number of every place of hwut's own code that opens a
    file to write text and does not name the line end."""
    result = []
    for ground in GROUND_LIST:
        for home, name_list, file_list in os.walk(os.path.join(HWUT, ground)):
            name_list[:] = sorted(set(name_list) - PRUNED_SET)
            for name in sorted(file_list):
                if not name.endswith(".py"): continue
                path = os.path.join(home, name)
                with open(path, encoding="utf-8", errors="replace") as fh:
                    line_list = fh.read().split("\n")
                for i, line in enumerate(line_list):
                    if line.lstrip().startswith("#"): continue
                    if not WRITER_RE.search(line): continue
                    if "os.open(" in line or "os.fdopen(" in line: continue
                    if "newline=" in call_of(line_list, i): continue
                    result.append((os.path.relpath(path, HWUT)
                                          .replace(os.sep, "/"), i + 1))
    return sorted(result)


if __name__ == "__main__":
    found = found_list()
    print("places that write text and do not say how a line ends: %s"
          % (len(found) or "none"))
    for path, n in found:
        print("    %s:%i" % (path, n))
    print("<hwut-end>")
