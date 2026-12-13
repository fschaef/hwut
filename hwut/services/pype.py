"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.pype' COMMAND LINE -- the pype line-matching filter,
         as a face over 'services/lib/pype'.

    hwut.pype [--trace|--trace-plain] [--pype-dir DIR ...] SCRIPT [INPUT ...]
    hwut.pype --example SCRIPT
    hwut.pype --dry-run SCRIPT
    hwut.pype --unit-types
    hwut.pype --units [<type>]

'--unit-types' and '--units' list what '<name = quantity(X)>' admits
(the book's RQ-7): the unit types (dimensions) with their reference
unit, and the units -- of one type, or of one unit's type, where named.

The interpreter owns the language: its parser, its scopes, its trace, its
usage line. This face owns the DOOR -- what the shell reads as the whole
verdict -- and nothing else. It reads no option the interpreter reads;
it decides only whether a script was named, and what the interpreter's
answer means in the exit status law.

A '#! /usr/bin/env hwut.pype' she-bang line reaches this face by PATH:
the kernel passes the script path as the first argument, the piped data
arrives on stdin. 'sys.exit(n)' inside a python block of the script
leaves through the interpreter untouched.

EXIT STATUS (E-1, services/_exit.py):
    0  OK       the script ran to completion; '--help' answered
    1  FAULT    the script does not parse, an input file cannot be
               read, or the interpreter reports a fault
    2  REFUSED  no argument names a script that exists, or '--pype-dir'
               stands last with no directory after it
______________________________________________________________________________
"""
import os
import sys

from ._exit import E_ExitCode
from .lib.pype.pype import USAGE
from .lib.pype.pype import main \
                                                     as interpreter_main

PROGRAM_NAME = "hwut.pype"


def main(argv, write=print):
    """RETURN: E_ExitCode, OK if the script ran to completion, or '--help'
                           was answered through 'write'.
                           FAULT if the script does not parse, or an input
                           file cannot be read, or the interpreter reports a
                           fault through its own exit.
                           REFUSED if no argument names an existing file
                           (nothing to run), or '--pype-dir' stands last
                           with no directory after it.

    'argv' is the command line without the program's own name. Everything
    but '--help', the presence of a script and a dangling '--pype-dir' is
    handed to the interpreter unchanged, so the interpreter's reading of
    its own options stays the one reading there is; what it refuses at
    the door is a FAULT here, since this face does not read it twice.
    """
    if any(arg in ("-h", "--help") for arg in argv):
        from ._core import man_page
        #  THE INTERPRETER'S OWN TEXT: its three 'usage' lines are the
        #  USAGE, what follows them the DESCRIPTION.
        line_list = USAGE.split("\n")
        usage_n   = sum(1 for each in line_list if "hwut.pype" in each)
        text = "run a pype SCRIPT over its input\n\n" \
               + "\n".join(each.strip() if each.lstrip().startswith("--")
                                         or each.lstrip().startswith("SCRIPT")
                           else "    " + each.strip()
                           for each in line_list[usage_n:])
        for line in man_page(PROGRAM_NAME, text,
                             usage="\n".join(line_list[:usage_n])).split("\n"):
            write(line)
        return E_ExitCode.OK

    if argv and argv[0] in ("--unit-types", "--units"):
        return _units_listed(argv, write)

    if not any(os.path.isfile(arg) for arg in argv):
        #  THE SCRIPT NAMED AND ABSENT IS SAID BY NAME (B-27), before the
        #  usage: 'nope.pype' would else read as a misuse of the command.
        word_list = [arg for arg in argv if not arg.startswith("-")]
        if word_list:
            print("REFUSED: no script '%s' -- the file does not stand"
                  % word_list[-1], file=sys.stderr)
        print(USAGE, file=sys.stderr)
        return E_ExitCode.REFUSED

    if argv[-1] == "--pype-dir":
        print("pype: --pype-dir requires a directory", file=sys.stderr)
        return E_ExitCode.REFUSED

    status = interpreter_main([PROGRAM_NAME] + list(argv))
    if status == 0: return E_ExitCode.OK
    else:           return E_ExitCode.FAULT


def _units_listed(argv, write):
    """
    RETURN: E_ExitCode, OK where the list was written; REFUSED where the
            command line holds more than '--units [<type>]' or a type no
            unit belongs to; FAULT where pint is absent.

    '--unit-types': one line per type, its reference unit beside it.
    '--units [<type>]': one line per unit, its type beside it; a unit
    may stand for the type ('--units ms' lists every unit of time).
    """
    try:
        from ..auxiliary import units
    except ModuleNotFoundError as error:                # pragma: no cover
        write("FAULT: %s -- 'hwut.help' says how to install it" % error)
        return E_ExitCode.FAULT
    if argv[0] == "--unit-types":
        if len(argv) != 1:
            write("REFUSED: '--unit-types' takes no word")
            return E_ExitCode.REFUSED
        try:
            row_list = units.unit_type_tuple()
        except ModuleNotFoundError as error:
            write("FAULT: %s -- 'hwut.help' says how to install it" % error)
            return E_ExitCode.FAULT
        width = max(len(name) for name, _ in row_list)
        for name, reference in row_list:
            write("%-*s  %s" % (width, name, reference))
        return E_ExitCode.OK
    if len(argv) > 2:
        write("REFUSED: '--units' takes at most one word, a unit type "
              "or a unit")
        return E_ExitCode.REFUSED
    try:
        row_list = units.unit_tuple(argv[1] if len(argv) == 2 else None)
    except ModuleNotFoundError as error:
        write("FAULT: %s -- 'hwut.help' says how to install it" % error)
        return E_ExitCode.FAULT
    except ValueError as error:
        write("REFUSED: %s" % error)
        return E_ExitCode.REFUSED
    if not row_list:
        #  A UNIT OF NO TYPE (ND11): 'cM' is pint's centimolar, a
        #  dimension no unit type of hwut names -- nothing to list.
        write("REFUSED: '%s' is a unit of no unit type hwut names "
              "('hwut.pype --unit-types' lists them)" % argv[1])
        return E_ExitCode.REFUSED
    width = max(len(unit) for unit, _ in row_list)
    for unit, type_name in row_list:
        write("%-*s  %s" % (width, unit, type_name))
    return E_ExitCode.OK


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ._exit import guarded
    sys.exit(guarded("hwut.pype", main, sys.argv[1:]))
