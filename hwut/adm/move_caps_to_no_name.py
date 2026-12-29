#! /usr/bin/env python3
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A TEST STATES ITS LIMITS WITHOUT A NAME IN THEM (intend/85 law 33;
         spec/85 S-12), in 'hwut.conf' files and in the heads of test files:

    caps { toolbox { linux { memory_mb: 2048 } } }  ->  caps { memory_mb: 2048 }
    script_caps { toolbox { local { ... } } }       ->  script_caps { ... }

USAGE:   python3 move_caps_to_no_name.py [--check] <directory>...

Several toolboxes that say the same become one. Where two say different things,
or limits stand beside 'toolbox', the block is left and named: that is the
author's to decide. Only what 'move_to_toolboxes.py' touches is touched. Run
again, it changes nothing.

EXIT: 0; 1 where a block is left, or, with '--check', is still to be moved.
______________________________________________________________________________
"""
import os
import re
import sys

from move_to_toolboxes import extent_of, file_iterable

#  In quotes it is a text about limits, a title.
_BLOCK_RE = re.compile(r"(?<![\w'\"])(?:script_)?caps(\s*[:=]?\s*\{)")
#  A comment sign at the head of a continued line of a header.
_LINE_HEAD_RE = re.compile(r"\n[ \t]*(?:#|//|--|\*|%|;|!)*[ \t]*")


def main(argv):
    """RETURN: int, the exit status, as the head of this file says."""
    check_f, status = "--check" in argv, 0
    for top in argv:
        if top == "--check": continue
        for path in file_iterable(top):
            if os.path.islink(path): continue
            try:
                with open(path, encoding="utf-8", newline="") as handle:
                    text = handle.read()
            except (UnicodeDecodeError, OSError):
                continue
            begin, end      = extent_of(os.path.basename(path), text)
            inside, left_n  = moved_text(text[begin:end])
            new             = text[:begin] + inside + text[end:]
            if left_n:
                print("LEFT: %s: %i block(s), for the author" % (path, left_n))
                status = 1
            if new == text: continue
            print(path)
            if check_f: status = 1
            else:
                with open(path, "w", encoding="utf-8", newline="") as handle:
                    handle.write(new)
    return status


def moved_text(text):
    """RETURN: [0] str, 'text' with every block of limits that names toolboxes
                    written without them, where they say one thing.
               [1] int, the number of blocks that name one and are left."""
    i, left_n = 0, 0
    while True:
        match = _BLOCK_RE.search(text, i)
        if match is None: return text, left_n
        i     = match.end()
        end   = _closed(text, i - 1)
        if end is None: return text, left_n
        found = _said_of(text[i:end - 1])
        if found is None: continue
        if len(found) != 1:
            left_n += 1
            continue
        text = text[:i] + " %s " % found.pop() + text[end - 1:]


def _said_of(body):
    """RETURN: set of str, what the toolboxes named in the 'body' of a block
    say, each once -- '' beside them where limits stand outside 'toolbox';
    None, where the body names none."""
    body  = " ".join(_LINE_HEAD_RE.sub(" ", body).split())
    match = re.search(r"\btoolbox\s*[:=]?\s*\{", body)
    if match is None: return None
    end   = _closed(body, match.end() - 1)
    said  = set()
    if (body[:match.start()] + body[end:]).strip(" ,"): said.add("")
    rest  = body[match.end():end - 1]
    while "{" in rest:
        begin = rest.index("{")
        stop  = _closed(rest, begin)
        said.add(rest[begin + 1:stop - 1].strip())
        rest  = rest[stop:]
    return said or {""}


def _closed(text, begin):
    """RETURN: int, the place behind the '}' that closes the '{' at 'begin';
    None, where nothing does."""
    depth = 0
    for i in range(begin, len(text)):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0: return i + 1
    return None


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
