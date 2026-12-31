#! /usr/bin/env python3
#
# @hwut {
#     title:   "No shell page uses a form of GNU sed that the sed of macOS and BSD reads otherwise"
#     requirements: ["adm.shell_pages_portable_sed"]
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE CENSUS RUNS ON LINUX, with GNU sed. A page that uses one of its
         own forms is red on macOS and BSD for a reason that is the page's.
         MEASURED 2026-12-31 on 'macos-latest' (intend/59): 75 red cases by
         the forms below.

    in place     'sed -i <script> <file>': BSD sed takes the next word as
                 the suffix of a backup. Both take 'sed -i.bak <script>
                 <file> && rm -f <file>.bak'.
    branch       't', 'b' or 'T' followed by ';': BSD sed reads the rest of
                 the script as the label ("undefined label"); 'T' is GNU's
                 alone. Both take the branch as the end of a '-e'.
    one line     '1i <text>', 'a <text>', 'c <text>' in one line: BSD sed
                 wants '\\' and the text on the next line.
    escape       '\\n', '\\r', '\\t' in a replacement of 'sed -i': BSD sed
                 writes the letter. Both take a real line end after a
                 backslash, and '$(printf ...)'.

HOW:     every '*.sh' in a 'TEST' directory of the tree is read line by
         line. What is found is shown with its file and line.
______________________________________________________________________________
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
HWUT = os.path.abspath(os.path.join(HERE, "..", ".."))

PRUNED_SET = {"TMP", "OUT", "GOOD", "BOOK", ".git", "node_modules",
              "__pycache__", "WORK"}

RULE_LIST = [
    ("in place", re.compile(r"\bsed\s+(-[a-zA-Z]+\s+)*-i(\s|$)")),
    ("branch",   re.compile(r"\bsed\b[^|#]*[;{ ]\s*[tbT]\s*;")),
    ("one line", re.compile(r"\bsed\s+(-\S+\s+)*['\"](\d+|\$)?[iac] \S")),
    ("escape",   re.compile(r"\bsed\s+-i\S*\s[^|#]*/[^/]*\\[nrt][^/]*/'")),
]


def found_list():
    """RETURN: list of (str, int, str), sorted: file (relative to the tree),
    line number and the rule's name, for every line of a shell page that a
    rule of RULE_LIST finds."""
    result = []
    for home, name_list, file_list in os.walk(HWUT):
        name_list[:] = sorted(set(name_list) - PRUNED_SET)
        if os.path.basename(home) != "TEST": continue
        for name in sorted(file_list):
            if not name.endswith(".sh"): continue
            path = os.path.join(home, name)
            with open(path, encoding="utf-8", errors="replace") as fh:
                for n, line in enumerate(fh, start=1):
                    if line.lstrip().startswith("#"): continue
                    for rule, rule_re in RULE_LIST:
                        if rule_re.search(line):
                            result.append((os.path.relpath(path, HWUT)
                                           .replace("\\", "/"), n, rule))
    return sorted(result)


if __name__ == "__main__":
    found = found_list()
    print("lines of shell pages in a form of GNU sed alone: %s"
          % (len(found) or "none"))
    for path, n, rule in found:
        print("    %s:%i: %s" % (path, n, rule))
    print("<hwut-end>")
