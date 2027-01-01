#! /usr/bin/env python3
#
# @hwut {
#     title:        "One hwut has one digest of its 'compare' on every system"
#     requirements: ["engine.platforms.identity_on_every_system"]
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'engine/platforms/identity.digest_of', over a directory that stands
         the same on every system: THE DIGEST ITSELF STANDS IN THE GOOD FILE,
         and a run of this page on Windows holds it there.

Other line ends, a file below 'TEST/', one that is no '.py': the same digest.
Another text, another name, another place: another one.
______________________________________________________________________________
"""
import os
import tempfile

import config                                              # noqa: F401

from hwut.engine.platforms.identity import digest_of

FILE_DB = {"a.py": b"one\ntwo\n", "z.py": b"", "in/b.py": b"b\n",
           "in/deep/c.py": b"c\n", "in_d.py": b"d\n"}


def shown(title, **change_db):
    """RETURN: None. The digest of FILE_DB with 'change_db' (name -> bytes,
    None: not there) is printed."""
    with tempfile.TemporaryDirectory() as top:
        for name, content in {**FILE_DB, **change_db}.items():
            if content is None: continue
            path = os.path.join(top, *name.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as handle: handle.write(content)
        print("%-24s %s" % (title, digest_of(top)))


shown("as it stands")
shown("other line ends",      **{"a.py": b"one\r\ntwo\r\n"})
shown("a test, a text",       **{"in/TEST/t.py": b"t\n", "b.txt": b"x"})
shown("another text",         **{"a.py": b"one\n"})
shown("another name",         **{"z.py": None, "y.py": b""})
shown("another place",        **{"z.py": None, "in/z.py": b""})
print("<hwut-end>")
