"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwut.about' -- what this is, which version, and where it
         stands on this machine (services E-138).

    hwut.about              the page: the version, the licence, the
                            home; then THIS INSTALLATION -- where the
                            package stands, the Python that runs it,
                            the platform, and a checksum of its
                            source files, as a reference
    hwut.about --version    the version alone, one bare line, for a
                            script to read
    hwut.about --format json
                            THE MACHINE CONTRACT (intend/55 o-5): the
                            faces -- which answer as structure, which
                            would ask and their way without -- the exit
                            table, the reason, category and talk words,
                            the streams; read from the tables the faces
                            use, so it cannot go stale
    hwut.about --help       this text

IT NEEDS NO TREE: it is asked before a tree exists, and in a bug report
from a directory that is in none.

THE VERSION STANDS IN ONE PLACE, 'adm/version.py'; this face reads it
and states none of its own.
______________________________________________________________________________
"""
import os
import platform
import sys

import hwut.adm.version         as     version
from ._exit import E_ExitCode
from hwut.auxiliary.shown_path import shown_path

NAME    = "hwut.about"
USAGE   = "usage: %s [--version] [--format=text|json] | --help" % NAME
HELP    = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip() \
          + "\n\n" + USAGE
TITLE   = "tolerant golden-master testing"
LICENCE = "MIT"
AUTHOR  = "(C) Frank-Rene Schaefer"
HOME    = "https://github.com/fschaef/hwut"


def package_directory():
    """
    RETURN: str, the absolute directory of the 'hwut' package this face
                 was loaded from -- the installation a person is asking
                 about, symbolic links resolved.
    """
    return os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


def about_line_list():
    """
    RETURN: list[str], the page, line by line: what hwut is and its
            version, licence, author and home; then the facts of THIS
            installation.

    A MACHINE'S WORD STANDS ON A LINE OF ITS OWN, last on it: the path,
    the interpreter and the platform differ by machine, and nothing to
    their right or below them moves with their length.
    """
    return ["HWUT %s -- %s" % (version.string, TITLE),
            "",
            "    version    %s" % version.string,
            "    licence    %s" % LICENCE,
            "    author     %s" % AUTHOR,
            "    home       %s" % HOME,
            "",
            "THIS INSTALLATION",
            "",
            "    package    %s" % shown_path(package_directory()),
            "    python     %s" % platform.python_version(),
            "    run by     %s" % sys.executable,
            "    platform   %s" % sys.platform,
            "    sources    %s" % source_checksum()] \
           + dependency_line_list()


def dependency_line_list():
    """
    RETURN: list[str], the block 'DEPENDENCIES': each Python package the
            lock pins (intend/54 P-2) with the version THIS interpreter
            loads -- 'absent' where none -- then one line 'lock', 'equal'
            or each difference to 'adm/requirements.lock'. Two
            installations whose 'sources' and dependencies agree compare
            with the same code.
    """
    from .lib import requirements
    line_list = ["", "DEPENDENCIES", ""]
    for name in requirements.locked_names():
        line_list.append("    %-14s %s"
                         % (name, requirements.installed_version(name)
                            or "absent"))
    difference_list = requirements.lock_difference_list()
    if difference_list is None:
        line_list.append("    lock           none: '%s' cannot be read"
                         % "adm/requirements.lock")
    elif not difference_list:
        line_list.append("    lock           equal")
    else:
        line_list.append("    lock           %i differ: %s"
                         % (len(difference_list), "; ".join(difference_list)))
    return line_list


def source_checksum():
    """RETURN: str, '<n> files, sha256 <16 hex digits>' -- the reference
               of THIS installation's source (auxiliary/installation.py):
               every '*.py' of the package and every launcher in 'bin/',
               test directories left out. Two installations that print
               the same line run the same source; every record of a
               verdict names it ('sources=', intend/53 V-24).
    """
    from ..auxiliary.installation import source_digest
    return "%d files, sha256 %s" % source_digest()


def main(argv=None, write=None):
    """
    RETURN: E_ExitCode (E-1): OK with the page or the bare version
            written
            REFUSED, where a word stands that the face does not take

    'write' takes one line of text; 'print' where none is given.
    """
    if write is None: write = print
    if argv is None:  argv = sys.argv[1:]
    if "--help" in argv or "-h" in argv:
        from ._core import man_page
        write(man_page(NAME, HELP))
        return E_ExitCode.OK
    if argv == ["--version"]:
        write(version.string)
        return E_ExitCode.OK
    from .lib.machine import format_word_of, self_description, dumped
    format_word, argv = format_word_of(list(argv), write)
    if format_word is None:
        write(USAGE)
        return E_ExitCode.REFUSED
    if argv:
        write("REFUSED: '%s' does not take: %s" % (NAME, " ".join(argv)))
        write(USAGE)
        return E_ExitCode.REFUSED
    if format_word == "json":
        #  THE CONTRACT, AS STRUCTURE (intend/55 o-5).
        write(dumped(self_description()))
        return E_ExitCode.OK
    for line in about_line_list(): write(line)
    return E_ExitCode.OK


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ._exit import guarded
    sys.exit(guarded(NAME, main, sys.argv[1:]))
