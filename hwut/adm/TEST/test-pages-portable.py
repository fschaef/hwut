#! /usr/bin/env python3
#
# @hwut {
#     title:   "No shell page uses a form that the tools of GNU take and those of macOS and BSD do not"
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

    basic        '\\|', '\\+', '\\?' in a basic expression of sed: GNU's
                 own. BSD sed takes them as the letters (6 places, 14 red
                 cases). Both take 'sed -E' with '|', '+', '?'.
    word edge    '\\b' in an expression of sed: GNU's. Both take the edge
                 written out, '(^|[^0-9a-f])...([^0-9a-f]|$)'.
    scratch      'mktemp -d' without a template: on macOS it makes the
                 directory in the user's own temporary directory, not in
                 TMPDIR -- outside the scratch hwut gives a case, behind a
                 link ('/var' -> '/private/var'). 9 red cases by that.
                 Both take 'mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX"'.
    timeout      the program 'timeout' of coreutils: macOS has none. A
                 case has its own time limit.
    head         'head -<n>' with a variable: 'head -0' is refused by the
                 head of macOS and BSD. 'awk -v n=<n> "NR <= n"' is taken
                 by both.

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
    ("scratch",  re.compile(r"\bmktemp(\s+-d)?\s*\)")),
    ("timeout",  re.compile(r"(^|[\s|;(\"])timeout\s+[0-9]")),
    ("head",     re.compile(r"\bhead\s+-(n\s*)?\$")),
]


#  '\\b' IN AN EXPRESSION OF sed: GNU's word edge; BSD sed takes a 'b'.
WORD_EDGE_RE = re.compile(r"\bsed\s[^#]*\\b")


def basic_f(line):
    """RETURN: bool, True where a 'sed' of 'line' that is not called with
    '-E' (or '-r') holds '\\|', '\\+' or '\\?' in its script: GNU's own
    in a basic expression. The line is read command by command (' | ')."""
    for command in re.split(r"\s\|\s", line):
        match = re.search(r"\bsed\s+(.*)", command)
        if match is None: continue
        if re.match(r"(-\S+\s+)*-\S*[Er]", match.group(1)): continue
        if re.search(r"\\[|+?]", match.group(1)): return True
    return False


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
                    rule_list = [rule for rule, rule_re in RULE_LIST
                                 if rule_re.search(line)]
                    if basic_f(line): rule_list.append("basic")
                    if any(WORD_EDGE_RE.search(command)
                           for command in re.split(r"\s\|\s", line)):
                        rule_list.append("word edge")
                    result += [(os.path.relpath(path, HWUT).replace("\\", "/"),
                                n, rule) for rule in rule_list]
    return sorted(result)


if __name__ == "__main__":
    found = found_list()
    print("lines of shell pages in a form that GNU's tools alone take: %s"
          % (len(found) or "none"))
    for path, n, rule in found:
        print("    %s:%i: %s" % (path, n, rule))
    print("<hwut-end>")
