"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE CHECKSUM OF A RECORD (intend/58 C-2) -- a record
         'BOOK/<R>.csv' ends its first line with 'sign=<16 hex digits>':

    sign = sha256( the file's path relative to the root, '/'-separated,
                   a newline, then the file's text without the 'sign='
                   word, every CR LF read as LF ) -- the first 16 hex digits

WHAT IT PROVES: since hwut wrote the record, nobody changed it, nor moved it
-- BY ACCIDENT. Not that hwut wrote it: the formula is public, and anyone
recomputes it (intend/58 K-1). Proof against intent is signed outside
hwut (K-2).

CR LF IS LF (o-2): a checkout that turns LF into CR LF changes no sum.
______________________________________________________________________________
"""
import hashlib
import os

SIGN_PREFIX = "sign="
DIGIT_N     = 16

#  WHAT A FILE OF THE BOOK IS, AS SEEN BY ITS SUM.
OK        = "ok"
CHANGED   = "changed"
NO_SUM    = "no sum"


def _relative(root, path):
    """RETURN: str, 'path' relative to 'root', '/'-separated, both read
    through their links."""
    return os.path.relpath(os.path.realpath(path),
                           os.path.realpath(root)).replace(os.sep, "/")


def _split(text):
    """
    RETURN: [0] str, the first line of 'text' (CR LF read as LF) without
                its 'sign=' word
            [1] str, everything after the first line
            [2] str, the value of the 'sign=' word; None where it has none.
    """
    text = text.replace("\r\n", "\n")
    first, newline, rest = text.partition("\n")
    word_list, value = [], None
    for word in first.split(" "):
        if word.startswith(SIGN_PREFIX): value = word[len(SIGN_PREFIX):]
        else:                            word_list.append(word)
    return " ".join(word_list) + newline, rest, value


def sum_of(root, path, text):
    """
    RETURN: str, the 16 hex digits of the sum of 'text', the content of
            the file 'path' under 'root' -- its 'sign=' word left out.
    """
    first, rest, _ = _split(text)
    content = _relative(root, path) + "\n" + first + rest
    return hashlib.sha256(content.encode("utf-8")).hexdigest()[:DIGIT_N]


def sealed(root, path, text):
    """
    RETURN: str, 'text' with its first line ending on 'sign=<sum>', the
            sum of the file 'path' under 'root' -- any 'sign=' word it
            carried replaced. 'text' unchanged where 'root' is None: a
            file under no root has no path to bind.
    """
    if root is None: return text
    first, rest, _ = _split(text)
    line, newline, _ = first.partition("\n")
    return "%s %s%s%s%s" % (line, SIGN_PREFIX, sum_of(root, path, text),
                            newline or "\n", rest)


def state_of(root, path, text):
    """
    RETURN: [0] str, OK where the 'sign=' word of 'text', the content of
                'path' under 'root', is its sum; CHANGED where it is
                another; NO_SUM where the first line carries none
            [1] str, why, where not OK; empty else.
    """
    _, _, value = _split(text)
    if value is None:
        return NO_SUM, "no 'sign=' on its first line"
    expected = sum_of(root, path, text)
    if value != expected:
        return CHANGED, "sign=%s, the file sums to %s" % (value, expected)
    return OK, ""
