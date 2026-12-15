"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwut.affected' -- THE SERVICE FACE: a change goes in, the test
         runs that executed it come out.

    hwut.affected [--cov-dir DIR | --records DIR] [--diff FILE|-]
                  [-p N] [-b|--bare]

       SHALLOW WIRING. The face itself is the coverage component's
       ('engine/coverage/affected.py', reached through its door); this
       module gives it the services' guard and the launcher a module to
       name ('bin/hwut.affected').
______________________________________________________________________________
"""
import sys

from ..engine.coverage.api import affected_main
from ._exit import guarded


HELP_STR = """\
hwut.affected -- a change goes in, the test runs that executed it come
out: read from the output of 'hwut.cov.run'.

usage: hwut.affected [--cov-dir DIR] [--diff FILE|-] [-p N] [-b|--bare]
                     [--format=text|json]

    --cov-dir DIR     the output directory of 'hwut.cov.run'; unstated,
                      './hwut.coverage'. ('--records DIR': a directory of
                      kept per-case records instead.)
    --diff FILE|-     the change, a unified diff made at the root the
                      coverage run walked; unstated or '-', stdin
    -p N              leading path components to strip, as 'patch -p';
                      1 where unstated ('git diff' writes 'a/', 'b/')
    -b, --bare        the runs alone, as wishlist lines; the note goes to
                      stderr:  hwut.affected -b > w.txt
                               hwut.run --wishlist w.txt
    --format json     the runs as one structure (intend/55 o-2): their
                      wishlist lines; the note goes to stderr

The runs named CERTAINLY executed the changed lines. A run absent may
still be affected. Exit: 0 runs named; 3 none; 2 refused.
"""


def main(argv=None):
    """
    RETURN: int, the exit code of 'hwut.affected': 0, runs are named;
            3, nothing executed the change; 2, the request cannot be
            answered -- no coverage output, an unreadable diff, an
            unknown word.
    """
    if argv is None: argv = sys.argv[1:]
    if "--help" in argv or "-h" in argv:
        from ._core import man_page
        print(man_page("hwut.affected", HELP_STR))
        return 0
    from .lib.machine import format_word_of, envelope, dumped
    format_word, argv = format_word_of(list(argv))
    if format_word is None:
        sys.stderr.write("REFUSED: '--format' takes text or json\n")
        return 2
    if format_word == "text":
        return affected_main(["hwut.affected"] + list(argv))
    #  THE BARE ANSWER, AS STRUCTURE: the runs; the note on stderr.
    piece_list = []
    code = affected_main(["hwut.affected"] + list(argv) + ["--bare"],
                         write=piece_list.append)
    if code in (0, 3):
        run_list = [line for line in "".join(piece_list).split("\n")
                    if line]
        sys.stdout.write(dumped(envelope("hwut.affected",
                                         {"runs": run_list})) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(guarded("hwut.affected", main))
