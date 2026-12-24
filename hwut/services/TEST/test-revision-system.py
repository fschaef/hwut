#! /usr/bin/env python3
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:    "The table of revision systems: every section as printed, and the rules every entry keeps"
#     choices {
#         table    { requirements: ["services.sanitize.revision_system"] }
#         sections { requirements: ["services.sanitize.revision_system"] }
#         face     { requirements: ["services.sanitize.revision_system"] }
#         rule     { requirements: ["services.sanitize.revision_system"] }
#     }
# }
#
# PURPOSE: 'hwut.sanitize.revision_system' (intend/74 R-1, R-4, R-8 ...
# R-11). MEASURED BEFORE (8822bdc6): four systems, three texts each, in
# 'services/_boundary.py'; both perforce texts hold shell syntax, which
# hwut refuses when it runs them; no command gave the changed PATHS.
#
# CHOICES: table, sections, face, rule;
#
# table     the systems, one line each: proved or not, the mark, the keys
#           left out.
# sections  the section of every system, as the face prints it.
# face      the face asked for one system, for one it does not know, with
#           an option it does not take.
# rule      what holds for every entry: no command with shell syntax; a
#           key is answered or its absence explained, never both, never
#           neither; the one entry proved "by the test page" is the one
#           'auxiliary/TEST/test-revision_system.py' runs against a
#           repository.
import sys

import config                                            # noqa: F401

from hwut.auxiliary import command as command_line
from hwut.auxiliary import hwucon_facade as hwucon
from hwut.services.lib.sanitize import revision_system

#  THE SYSTEMS 'auxiliary/TEST/test-revision_system.py' RUNS AT EVERY CENSUS.
_PROVED_BY_PAGE = ("git",)


def table():
    for line in revision_system.table_line_list(): print(line)


def sections():
    for system in revision_system.SYSTEM_TUPLE:
        for line in revision_system.section_line_list(system): print(line)
        print()


def face():
    for argv in (["git"], ["sccs"], ["--all"], ["git", "svn"]):
        print("## %s %s" % (revision_system.NAME, " ".join(argv)))
        status = revision_system.main(argv, lambda line: print("    " + line))
        print("    exit %i" % status)


def _fault_list(system):
    """
    RETURN: list[str], what in the entry 'system' breaks a rule of the
            table; empty where nothing does.
    """
    fault_list = []
    for key in revision_system.KEY_TUPLE:
        here_n = (key in system.command_db) + (key in system.absent_db)
        if here_n != 1:
            fault_list.append("'%s': answered and explained absent %i times"
                              % (key, here_n))
    for key, value in sorted(system.command_db.items()):
        for text in (value if isinstance(value, tuple) else (value,)):
            line = hwucon.call_line(text)
            if line is None: continue
            try:
                command_line.argv(line, ".")
            except command_line.CommandRefused as refusal:
                if "shell syntax" in str(refusal):
                    fault_list.append("'%s': shell syntax" % key)
    if (system.proof == "proved by the test page") \
       != (system.name in _PROVED_BY_PAGE):
        fault_list.append("its proof reads '%s'" % system.proof)
    return fault_list


def rule():
    for system in revision_system.SYSTEM_TUPLE:
        fault_list = _fault_list(system)
        print("%-10s %s" % (system.name, "; ".join(fault_list) or "holds"))


if __name__ == "__main__":
    {"table": table, "sections": sections, "face": face,
     "rule": rule}[sys.argv[1]]()
    print("<hwut-end>")
