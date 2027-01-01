#! /usr/bin/env python3
#
# @hwut {
#     title:   "hwut says a path with '/' on every system: no relative path is made without it"
#     requirements: ["adm.relative_path_said_with_slash"]
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: hwut WRITES '/' EVERYWHERE (ruled 2027-01-01). A path that hwut
         says, writes into a plan, a report or a book, or takes as the name
         of a case is the same text on every system. 'os.path.relpath'
         answers in the system's spelling: on Windows 'one\\TEST\\test-a.sh'.

         MEASURED 2027-01-01 on windows-latest: the name of a case in a
         plan's part read 'one\\TEST\\test-a.sh' and matched no line of a
         report written elsewhere -- four cases untested where two were,
         durations not taken, a case that runs nowhere not said; a report
         was named 'reports\\r-2.report'; the digest of one and the same
         installation differed from Linux's.

THE RULE: every 'os.path.relpath(' in hwut's own code stands in a statement
          that turns the separator -- 'shown_path(...)', or
          '.replace(os.sep, "/")' --, or gives it a name that is turned
          within the next lines, or under a comment that holds the
          words  THE SYSTEM'S SPELLING  and says why: the path is handed to
          the system (opened, joined, compared with what the system
          answered), never said.

          Pages ('TEST/') and the demonstrations are not hwut's own code.
______________________________________________________________________________
"""
import os
import re

HWUT        = os.path.abspath(os.path.join(os.path.dirname(
                  os.path.abspath(__file__)), "..", ".."))
GROUND_LIST = ["auxiliary", "engine", "services"]
PRUNED_SET  = {"TEST", "TMP", "__pycache__", "demo"}
TURNED_RE   = re.compile(r"shown_path\(|\.replace\(\s*os\.sep\s*,\s*\"/\"\s*\)"
                         r"|\.replace\(\s*\"\\\\\\\\\"\s*,\s*\"/\"\s*\)")
MARK        = "THE SYSTEM'S SPELLING"


def statement_of(line_list, i):
    """RETURN: str, the statement that holds line 'i' of 'line_list': from
    the line back to the one that opens it and on to the one that closes
    its brackets (counted, strings not read: enough for code that is
    written one statement to a few lines)."""
    begin = i
    while begin > 0 and _depth_of(" ".join(line_list[begin:i])) < 0:
        begin -= 1
    while begin > 0 and line_list[begin - 1].rstrip().endswith(("(", ",", "\\",
                                                                "%", "+")):
        begin -= 1
    end = i
    while end + 1 < len(line_list) \
          and (_depth_of(" ".join(line_list[begin:end + 1])) > 0
               or line_list[end].rstrip().endswith("\\")):
        end += 1
    #  A TURN THAT STANDS ON THE NEXT LINE of a chain: '.replace(...)'.
    if end + 1 < len(line_list) and line_list[end + 1].lstrip().startswith("."):
        end += 1
    return " ".join(line_list[begin:end + 1])


def _depth_of(text):
    """RETURN: int, opened brackets minus closed ones in 'text'."""
    return sum(text.count(c) for c in "([{") - sum(text.count(c) for c in ")]}")


def turned_after_f(line_list, i):
    """RETURN: True, the path is given a name in line 'i' ('x = ...relpath(')
    and that name is turned within the four lines that follow; False,
    else."""
    match = re.match(r"\s*(?:try:\s*)?(\w+)\s*=[^=]", line_list[i])
    if match is None: return False
    name = match.group(1)
    return any(re.search(r"\b%s\b" % name, line) and TURNED_RE.search(line)
               for line in line_list[i + 1:i + 5])


def marked_f(line_list, i):
    """RETURN: True, a comment within the six lines above line 'i' holds
    the mark; False, none does."""
    return any(MARK in line for line in line_list[max(0, i - 6):i + 1]
               if "#" in line)


def found_list():
    """RETURN: list of (str, int), sorted: file (relative to the tree, with
    '/') and line number of every 'os.path.relpath(' of hwut's own code
    that neither turns the separator in its statement nor is marked."""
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
                    if "relpath(" not in line: continue
                    if line.lstrip().startswith("#"): continue
                    if TURNED_RE.search(statement_of(line_list, i)): continue
                    if turned_after_f(line_list, i): continue
                    if marked_f(line_list, i): continue
                    result.append((os.path.relpath(path, HWUT)
                                          .replace(os.sep, "/"), i + 1))
    return sorted(result)


if __name__ == "__main__":
    found = found_list()
    print("relative paths that hwut makes and does not say with '/': %s"
          % (len(found) or "none"))
    for path, n in found:
        print("    %s:%i" % (path, n))
    print("<hwut-end>")
