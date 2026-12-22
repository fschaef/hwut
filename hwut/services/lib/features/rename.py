"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.requirements.rename' COMMAND LINE -- requirement ids renamed in
         the links of the test runs (spec/47 2.4).

    hwut.requirements.rename <old id> <new id> [--dry-run] [--directory=<path>]
    hwut.requirements.rename --list <file>     [--dry-run] [--directory=<path>]

rewrites, below the root that bounds the tree:

    every link of a test header, written out or through '$name', and of
        an 'apps' entry of a 'hwut.conf'
    a value of 'requirements { names }' in a 'hwut.conf', where it is an old
        id -- a link through that name and not renamed itself is then
        written out, so it keeps the id it named

and nothing else: not 'HWUT_ROOT/requirement_db.csv'. Whoever writes that
file renames there first -- 'hwurq.rename' renames its tree, writes the
file, and then calls this face.

--list <file>: MANY PAIRS, one line each, 'rename <old id> <new id>'; '#'
comments. The form of sanitize's 'rename' line: a proposal of
'hwut.sanitize.propose' is a list.

ALL PAIRS AT ONCE: every link is mapped through the whole list in one
pass -- a swap (a->b, b->a) needs no temporary id. Two old ids onto one
new are a merge; a header then naming one id twice keeps it once.

NO ACTION AT ALL IN CASE OF AN ERROR: refused where an old id stands
twice in the list, where a new id is no row of 'requirement_db.csv', where no
file of ids stands. An old id no link and no 'names' uses is a NOTE.

    --dry-run   print every file and line it would change, write nothing

EXIT STATUS (E-1, services/_exit.py):
    0  OK       renamed (or, '--dry-run', printed)
    2  REFUSED  no root, no file of ids, a list that cannot be read, an
                error above, the command line
______________________________________________________________________________
"""
import sys

from ..._core  import usage_line
from ..._exit  import E_ExitCode
from .         import _common

NAME  = "hwut.requirements.rename"
USAGE = usage_line("usage: %s" % NAME, ("<old id> <new id> | --list <file>",
                                        "[--dry-run]",
                                        "[--directory=<path>]"))
HELP  = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip() \
        + "\n" + USAGE


def renamed(root, pair_list, write, dry_run_f):
    """
    RETURN: E_ExitCode, OK where the pairs were renamed in the links of
            the project of 'root' (or, 'dry_run_f', every change printed);
            REFUSED where the rename is refused -- the reason printed,
            nothing touched.
    """
    from hwut.engine.orchestrator.exploration.link_rename \
        import rename_plan, plan_written, RenameRefused
    try:
        plan = rename_plan(root, pair_list)
    except RenameRefused as error:
        write("REFUSED: %s" % error)
        return E_ExitCode.REFUSED
    for line in plan.note_list:
        write(line)
    if dry_run_f:
        for line in plan.change_list:
            write("    " + line)
        write("dry run: nothing written")
        return E_ExitCode.OK
    for line in plan_written(plan):
        write("    " + line)
    return E_ExitCode.OK


def main(argv=None, write=None):
    """
    RETURN: E_ExitCode, the exit status (see the module purpose).
    """
    from hwut.engine.orchestrator.exploration.link_rename \
        import pair_list_of, RenameRefused
    try:
        write, directory, rest = _common.opened(NAME, argv, write, HELP)
        list_path = None
        if "--list" in rest:
            i = rest.index("--list")
            if i + 1 >= len(rest):
                write("REFUSED: '--list' takes a file behind it")
                write(USAGE)
                return E_ExitCode.REFUSED
            list_path = rest[i + 1]
            rest = rest[:i] + rest[i + 2:]
        option_set = set(each for each in rest if each.startswith("--"))
        word_list  = [each for each in rest if not each.startswith("--")]
        unknown    = sorted(option_set - {"--dry-run"})
        if unknown or (list_path is None and len(word_list) != 2) \
           or (list_path is not None and word_list):
            write("REFUSED: '%s' %s" % (NAME,
                  "does not take: %s" % ", ".join(unknown) if unknown
                  else "takes two ids, the old and the new, or '--list "
                  "<file>': %s" % (", ".join(word_list) or "none given")))
            write(USAGE)
            return E_ExitCode.REFUSED
        root = _common.root_of(directory, write)
        if list_path is None:
            pair_list = [tuple(word_list)]
        else:
            try:
                with open(list_path, encoding="utf-8") as handle:
                    text = handle.read()
            except OSError as error:
                write("REFUSED: the list '%s' cannot be read -- %s"
                      % (list_path, error.strerror))
                return E_ExitCode.REFUSED
            try:
                pair_list = pair_list_of(text, list_path)
            except RenameRefused as error:
                write("REFUSED: %s" % error)
                return E_ExitCode.REFUSED
    except _common.Refused as refusal:
        return refusal.exit_code
    return renamed(root, pair_list, write, "--dry-run" in option_set)


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded(NAME, main))
