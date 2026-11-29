"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.features.find' COMMAND LINE -- the features a query
         finds, one implementation id per line, sorted: what a script
         reads.

    hwut.features.find <query>... [--count] [--directory=<path>]

    <query>   step ( '.' step )* [ ':' label ] -- a step a name, '*' any
              child, '**' any depth, '+G' a feature deriving from G,
              'name+G'; behind a step, filters in '[...]':
                  implemented open retired ok fail untested
                  key==<key>              '#<key>' in its text or above
                  <axis> <op> <value>     an axis of ATTRIBUTES.conf;
                                          op: == != < > <= >=
              joined by AND, OR, NOT and brackets, as '--label' joins.
              Several queries: every feature one of them finds.
    --count   the number of hits per top-level feature instead

A query beginning with a name is anchored at the top of FEATURES/, one
beginning with '+G' or '**' matches at any depth. On an aggregate a state
word asks its FOLDED state. A query that finds nothing prints nothing and
succeeds; a plain id that names nothing is refused, with the nearest id.
QUOTE A QUERY on the command line: '**[open]' is a glob to the shell.

EXAMPLE
    hwut.features.find 'demo.**[open]'
    hwut.features.find '**[review==approved AND NOT implemented]'
    hwut.features.find '+cover.compare.exact_comparison' --count

EXIT STATUS (E-1, services/_exit.py):
    0  OK       the hits printed (none, maybe)
    2  REFUSED  no root, no readable FEATURES/, a query that cannot be
                meant or does not fit the tree, the command line
______________________________________________________________________________
"""
import sys

from ..._core  import usage_line
from ..._exit  import E_ExitCode
from .         import _common
from ._query   import hits_of, QUOTE_HINT

NAME  = "hwut.features.find"
USAGE = usage_line("usage: %s" % NAME, ("<query>...", "[--count]",
                                        "[--directory=<path>]"))
HELP  = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip() \
        + "\n" + USAGE


def counted_line_list(tree, hit_list):
    """RETURN: list of str, '<top-level feature>  <n>' per top-level
    feature with hits below it, in tree order, the ids padded."""
    count_db = {}
    for each in hit_list:
        top = each.split(":")[0].split(".")[0]
        count_db[top] = count_db.get(top, 0) + 1
    if not count_db: return []
    width = max(len(each) for each in count_db)
    return ["%-*s  %i" % (width, top, count_db[top])
            for top in tree.root_tuple if top in count_db] \
           + ["%-*s  %i" % (width, top, n) for top, n in
              sorted(count_db.items()) if top not in tree.root_tuple]


def main(argv=None, write=None):
    """
    RETURN: E_ExitCode, the exit status (see the module purpose).
    """
    try:
        write, directory, rest = _common.opened(NAME, argv, write, HELP)
        option_set = set(each for each in rest if each.startswith("--"))
        word_list  = [each for each in rest if not each.startswith("--")]
        unknown    = sorted(option_set - {"--count"})
        if unknown or not word_list:
            write("REFUSED: '%s' %s" % (NAME, "does not take: %s"
                                        % ", ".join(unknown) if unknown
                                        else "takes a query -- "
                                        + QUOTE_HINT))
            write(USAGE)
            return E_ExitCode.REFUSED
        root = _common.root_of(directory, write)
        tree, hit_list, _ = hits_of(root, word_list, write)
    except _common.Refused as refusal:
        return refusal.exit_code
    line_list = counted_line_list(tree, hit_list) \
                if "--count" in option_set else sorted(hit_list)
    for line in line_list:
        write(line)
    return E_ExitCode.OK


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded(NAME, main))
