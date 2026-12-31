#! /usr/bin/env python3
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE HWUCON PARSER OF ONE LANGUAGE, OUT OF THE PACKAGE 'hwucon', FOR
         THE DEMONSTRATIONS OF THIS TREE ('support/demo/<language>').

    python3 adm/hwucon_port.py <language>

writes it into 'support/hwucon/<language>' -- and, where it stands on the C
port, that one beside it. 'on_entry' of each demonstration calls it; git
ignores the directory. What stands there with the same bytes is left alone:
a second call makes no build stale, and two directories entered at once do
not cut each other's file short.

A COPY THAT 'hwut.support' WRITES NEEDS THIS NOT: it holds the parser already,
at '<dir>/hwucon/<language>', the same place seen from its TEST directory.

EXIT:    0  written, or there already
         1  the package 'hwucon' has no parser in that language, or is absent
______________________________________________________________________________
"""
import filecmp
import os
import sys
import tempfile

HWUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(HWUT))
from hwut.services.lib.support.hwucon_port import file_list, port_written  # noqa: E402

PLACE = os.path.join(HWUT, "support", "hwucon")


def main(language):
    """
    RETURN: int, the exit status the module's head lists.
    """
    os.makedirs(PLACE, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=PLACE, prefix=".new-") as work:
        fresh = os.path.join(work, "hwucon")
        fault = port_written(language, fresh)
        if fault is not None:
            sys.stderr.write("%s\n" % fault)
            return 1
        for path in file_list(fresh):
            source, target = os.path.join(fresh, path), os.path.join(PLACE, path)
            if os.path.isfile(target) and filecmp.cmp(source, target, False): continue
            os.makedirs(os.path.dirname(target), exist_ok=True)
            os.replace(source, target)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
