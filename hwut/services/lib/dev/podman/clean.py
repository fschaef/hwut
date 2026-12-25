"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwut.dev.podman.clean' -- the images of the development container
         that belong to an older recipe, removed from this machine.

    hwut.dev.podman.clean [--dry-run] [--directory=<path>]
                                removes every image
                                'ghcr.io/fschaef/hwut-dev:<checksum>' but the
                                one of this tree's recipe, and names each;
                                '--dry-run' only names them; '--directory' is
                                where the search for the tree's root begins.
    hwut.dev.podman.clean --help
                                this text

ANOTHER TREE on this machine may stand on another recipe: its image goes too,
and its next run fetches it again. An image that a container uses stays, said
as a FAULT. No run calls this.
______________________________________________________________________________
"""
import re
import sys

from ...._exit import E_ExitCode
from ._common  import (REGISTRY, answer, hand_over, image_of, options_of,
                       place_of_tree, ran, said)

NAME  = "hwut.dev.podman.clean"
USAGE = "usage: %s [--dry-run] [--directory=<path>] | --help" % NAME
HELP  = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip()

#  AN IMAGE OF A RECIPE, by its checksum ('_common.image_of').
IMAGE_RE = re.compile(re.escape(REGISTRY) + ":[0-9a-f]{16}")


def main(argv=None, write=None, run=None, ask=None):
    """
    RETURN: E_ExitCode (E-1): OK where no image of an older recipe stands on
            this machine now, or '--dry-run' named them; FAULT where one could
            not be removed, or no engine or no root stands; REFUSED where the
            command line cannot be read.

    'write' takes one line of text; 'run' (argv -> status) and 'ask' (argv ->
    output) replace the engine for a test.
    """
    if write is None: write = said
    if argv is None:  argv = sys.argv[1:]
    if "--help" in argv or "-h" in argv:
        from ...._core import man_page
        write(man_page(NAME, HELP, usage=USAGE))
        return E_ExitCode.OK
    option_db = {"--dry-run": False, "--directory": None}
    refused = options_of(argv, option_db, NAME, USAGE, write)
    if refused is not None: return refused
    tool, root = place_of_tree(option_db["--directory"], write)
    if tool is None: return E_ExitCode.FAULT
    text      = (ask or answer)([tool, "image", "ls", "--format",
                                 "{{.Repository}}:{{.Tag}}"])
    kept      = image_of(root)
    old_tuple = tuple(name for name in dict.fromkeys(text.split())
                      if IMAGE_RE.fullmatch(name) and name != kept)
    if not old_tuple: write("no image of an older recipe stands")
    if option_db["--dry-run"]:
        for name in old_tuple: write("older: %s" % name)
        return E_ExitCode.OK
    left_n = sum(hand_over([tool, "rmi", name], write, run or ran) != 0
                 for name in old_tuple)
    if left_n == 0: return E_ExitCode.OK
    write("FAULT: %i of %i images could not be removed"
          % (left_n, len(old_tuple)))
    return E_ExitCode.FAULT


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ...._exit import guarded
    sys.exit(guarded(NAME, main, sys.argv[1:]))
