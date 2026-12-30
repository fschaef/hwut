#! /usr/bin/env python3
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHAT IS RED IN THE REPORT OF A HOST, SAID INTO THE LOG OF ITS JOB
         ('.github/workflows/census-hosts.yml'). A host writes no verdict
         and ends with 0 also where a case of its share is red; the run that
         collects says the name of such a case and no more. What the case
         PRINTED stands on the host alone, and the log of a job is all that
         can be fetched afterwards.

    python3 adm/gh/red-of-report.py <host>.report      from 'hwut/'

Per record of the report with a subject that does not agree with its
nominal: the case, and 'hwut.diff' of it, run in its directory.

MEASURED 2026-12-29, 'census-hosts' of 94b140e9: 'support/demo/vhdl/TEST
demo.vhd clusters' red once and ok on the same revision again; what it had
printed could not be read by anybody.

EXIT: 0 said, also where nothing is red; 2 the command line cannot be read,
      or the report.
______________________________________________________________________________
"""
import json
import os
import subprocess
import sys


def red_tuple_of(path):
    """RETURN: tuple of (str, str, str or None), per record of the report
    'path' with a subject that is not ok: its directory below the root, its
    test and its choice -- None, where it has none --, in the order of the
    report."""
    found = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            message = json.loads(line)
            if message.get("kind") != "platform.record": continue
            if all((message.get("subjects") or {}).values()): continue
            found.append((message["directory"], message["test"],
                          message.get("choice")))
    return tuple(found)


def main(argv):
    """RETURN: int, the exit status: see EXIT at the head of this file."""
    if len(argv) != 1:
        print("usage: python3 adm/gh/red-of-report.py <host>.report",
              file=sys.stderr)
        return 2
    try:
        red_tuple = red_tuple_of(argv[0])
    except (OSError, ValueError) as error:
        print("STOP: the report '%s' cannot be read: %s" % (argv[0], error),
              file=sys.stderr)
        return 2
    print("RED IN THIS REPORT: %i" % len(red_tuple))
    diff = os.path.join(os.getcwd(), "bin", "hwut.diff")
    for directory, test, choice in red_tuple:
        word_list = [test] + ([] if choice is None else [choice])
        print("=== %s: %s" % (directory, " ".join(word_list)))
        sys.stdout.flush()
        subprocess.run([diff] + word_list, cwd=directory, check=False)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
