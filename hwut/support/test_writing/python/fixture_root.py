"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A FIXTURE'S 'HWUT_ROOT/setup.conf', written in ONE place
         (intend/53 V-20).

A test that builds a tree of its own writes its root conf through here.
The conf is the page's -- every word of it -- and this module adds the
one block every root must carry, 'get_data' (V-19), with CONSTANT
values: a fixture has no configuration management, and a revision read
from the machine would be a machine fact in a GOOD file (the
determinism law, O-30).

    from hwut.support.test_writing.python import fixture_root
    fixture_root.write("tree/HWUT_ROOT/setup.conf", "hwut {\\n}\\n")

    printf 'hwut {\\n}\\n' \\
        | python3 -m hwut.support.test_writing.python.fixture_root \\
                  tree/HWUT_ROOT/setup.conf

The block goes LAST into the FIRST 'hwut {' block of the text, and with
it, where the page states none, a 'language-setup' naming '.sh' (bash)
and '.py' (python3): hwut reads no '#!' line (exploration R-110). A text without one
is written as it stands: a page that writes a broken or an empty root
conf means it.
______________________________________________________________________________
"""
import os
import re
import sys

#  WHAT A FIXTURE'S CONFIGURATION MANAGEMENT SAYS: one revision, no
#  local changes, ever.
FIXTURE_REVISION = "fixture"
GET_DATA_TEXT = ("    get_data { revision:             \"%s\"\n"
                 "               local_changes_detect: \"\"\n"
                 "               local_changes_hint:   \"commit\" }\n"
                 % FIXTURE_REVISION)

#  HOW A FIXTURE'S TESTS START (exploration R-110): hwut reads no '#!'
#  line, so a root names its languages. A page that states its own
#  'language-setup' keeps it; every other fixture gets this one.
LANGUAGE_TEXT = ("    language-setup { bash   { extensions: [\".sh\"] }\n"
                 "                     python { extensions:  [\".py\"]\n"
                 "                              interpreter: \"$( python3 )\" } }\n")

_LANGUAGE_SETUP_RE = re.compile(r"^\s*language-setup\b", re.MULTILINE)

_HWUT_BLOCK_RE = re.compile(r"^(\s*hwut\s*\{)[ \t]*\n?", re.MULTILINE)


def _without_get_data(text):
    """
    RETURN: str, 'text' without its first 'get_data { ... }' block (braces
                 balanced), if it states one -- a copy of a real root
                 conf asks a CM system the fixture does not have;
            str, 'text' unchanged, else.
    """
    match = re.search(r"^[ \t]*get_data\s*\{", text, re.MULTILINE)
    if match is None: return text
    depth, i = 0, match.end() - 1
    while i < len(text):
        if   text[i] == "{": depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0: break
        i += 1
    end = text.find("\n", i)
    end = len(text) if end == -1 else end + 1
    return text[:match.start()] + text[end:]


def text_of(text):
    """
    RETURN: str, 'text' with the fixture's 'get_data' block as the LAST
                 entry of its first 'hwut {' block -- any 'get_data' it
                 states replaced -- and, where it states no
                 'language-setup', LANGUAGE_TEXT after it, if it has a
                 'hwut {' block;
            str, 'text' unchanged, else.

    LAST, so that every line the page wrote keeps its number: a fault a
    page shows names its position.
    """
    text  = _without_get_data(text)
    match = _HWUT_BLOCK_RE.search(text)
    if match is None: return text
    depth, i = 0, text.index("{", match.start())
    while i < len(text):
        if   text[i] == "{": depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0: break
        i += 1
    if i >= len(text): return text
    head = text[:i].rstrip(" \t")
    if not head.endswith("\n"): head += "\n"
    language = "" if _LANGUAGE_SETUP_RE.search(text) else LANGUAGE_TEXT
    return head + GET_DATA_TEXT + language + text[i:]


def write(path, text="hwut {\n}\n"):
    """
    RETURN: str, 'path', the root conf written -- 'text' with the
                 fixture's 'get_data' (text_of) -- its directory made
            raises OSError, where it cannot be written.
    """
    directory = os.path.dirname(path)
    if directory: os.makedirs(directory, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text_of(text))
    return path


class opened:
    """A FILE TO WRITE A ROOT CONF INTO, for a page that writes it piece by
    piece: 'with fixture_root.opened(path) as fh: fh.write(...)'. What was
    written is written to 'path' through 'text_of' when the block ends."""

    def __init__(self, path):
        self.path, self.part_list = path, []

    def write(self, text):
        """RETURN: int, the length of 'text', kept for the close."""
        self.part_list.append(text)
        return len(text)

    def __enter__(self):
        return self

    def __exit__(self, *_exception):
        write(self.path, "".join(self.part_list))
        return False


def main(argv=None):
    """
    RETURN: int, 0 where the root conf named by the one argument was
                 written from standard input;
            int, 2, else -- the usage said on standard error.
    """
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        sys.stderr.write("usage: python3 -m hwut.support.test_writing."
                         "python.fixture_root <path>/HWUT_ROOT/setup.conf"
                         "  < conf text\n")
        return 2
    write(argv[0], sys.stdin.read())
    return 0


if __name__ == "__main__":
    sys.exit(main())
