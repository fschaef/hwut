#! /usr/bin/env python3
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: MOVES A TREE FROM 'requires' AND 'platform' TO 'tools' AND
         'toolbox' (spec/63 section 7), in 'hwut.conf' files and in the heads
         of test files:

    requires: [ "java" ]              ->  tools: [ "java" ]
    caps { platform { linux {} } }    ->  caps { toolbox { linux {} } }

USAGE:   python3 move_to_toolboxes.py [--check] <directory>...

Only what stands in a 'hwut.conf' and in a '@hwut { }' head is touched, up to
the brace that closes it; the rest of a file never is. 'platform: [ ... ]' of a
'setup.conf' and 'tools.rst' are not moved by it: hwut names the new form
where it refuses them. Run again, it changes nothing.
______________________________________________________________________________
"""
import os
import re
import sys

_WORD_TUPLE = (
    (re.compile(r"(?<![\w.\"'-])requires(\s*[:=]\s*\[)"), r"tools\1"),
    #  In a 'caps { }' alone: a choice may be named 'platform'.
    (re.compile(r"(caps\s*[:=]?\s*\{(?:[^{}]|\{[^{}]*\})*?)"
                r"(?<![\w.\"'-])platform(\s*[:=]?\s*\{)"), r"\1toolbox\2"),
)
_HEAD_RE        = re.compile(r"@hwut\s*\{")
_SKIP_NAME_TUPLE = ("GOOD", "OUT", "TMP", "BOOK", ".git")


def main(argv):
    """RETURN: int, 0; with '--check' 1, where a file is still to be moved."""
    check_f = "--check" in argv
    found   = [path for top in argv if top != "--check"
               for path in file_iterable(top) if moved_file_f(path, check_f)]
    for path in found: print(path)
    return 1 if check_f and found else 0


def file_iterable(top):
    """YIELD: [0] str, the path of each file below 'top' that may say how a
                  test is run."""
    for here, directory_list, name_list in os.walk(top):
        directory_list[:] = sorted(name for name in directory_list
                                   if name not in _SKIP_NAME_TUPLE)
        for name in sorted(name_list): yield os.path.join(here, name)


def moved_file_f(path, check_f):
    """RETURN: bool, True where the file 'path' said an old word; it is
    written anew, unless 'check_f'."""
    if os.path.islink(path): return False
    try:
        with open(path, encoding="utf-8", newline="") as handle:
            text = handle.read()
    except (UnicodeDecodeError, OSError):
        return False
    begin, end = extent_of(os.path.basename(path), text)
    new = text[:begin] + moved_text(text[begin:end]) + text[end:]
    if new == text: return False
    if not check_f:
        with open(path, "w", encoding="utf-8", newline="") as handle:
            handle.write(new)
    return True


def extent_of(name, text):
    """RETURN: (int, int), where in 'text' hwut reads: all of a 'hwut.conf';
    the '@hwut { ... }' of another file; (0, 0) where there is none."""
    if name == "hwut.conf": return 0, len(text)
    head = _HEAD_RE.search(text)
    if head is None: return 0, 0
    depth = 0
    for i in range(head.end() - 1, len(text)):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0: return head.start(), i + 1
    return 0, 0


def moved_text(text):
    """RETURN: str, 'text' with every old word exchanged."""
    for pattern, new in _WORD_TUPLE: text = pattern.sub(new, text)
    return text


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
