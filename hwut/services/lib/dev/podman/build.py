"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwut.dev.podman.build' -- the development container's image,
         built from 'hwut/adm/container/Containerfile'.

    hwut.dev.podman.build [--rebuild] [--push] [--limit=<min>]
                          [--directory=<path>]
                                builds the image of this tree's recipe,
                                'ghcr.io/fschaef/hwut-dev:<checksum of the
                                Containerfile>', where it does not stand on
                                this machine; '--rebuild' in any case. A run
                                then finds it without a registry. '--push'
                                puts it into the registry ('podman login
                                ghcr.io' before); '--limit' ends the build
                                after so many minutes. The build runs at the
                                tree's root -- the directory holding 'hwut/',
                                found by ascending from the working
                                directory or '--directory'.
    hwut.dev.podman.build --help
                                this text

A RUN NEVER BUILDS: it takes the image that stands, or fetches it
('hwut.dev.podman.pull'). The registry is filled by
'.github/workflows/image.yml' where the recipe on 'main' changes.

The engine is 'podman', or 'docker' where podman does not stand; neither
is a FAULT by name. The engine's call is printed before it runs; one that
fails is a FAULT.
______________________________________________________________________________
"""
import os
import sys

from ...._exit import E_ExitCode
from ._common  import (CONTAINERFILE, hand_over, image_of, image_stands,
                       options_of, place_of_tree, ran, recipe_sum, said,
                       why_of)

NAME  = "hwut.dev.podman.build"
USAGE = "usage: %s [--rebuild] [--push] [--limit=<min>] " \
        "[--directory=<path>] | --help" % NAME
HELP  = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip()

#  WHAT AN IMAGE SAYS OF ITSELF: its recipe; and the repository, by which
#  GitHub's registry knows whose package it is.
LABEL  = "hwut.recipe"
SOURCE = "org.opencontainers.image.source=https://github.com/fschaef/hwut"


def main(argv=None, write=None, run=None):
    """
    RETURN: E_ExitCode (E-1): OK where the image of this recipe stands (built
            now, or already) and, under '--push', was put into the registry;
            FAULT where no engine or no root stands, or a call of the engine
            failed; REFUSED where the command line cannot be read.

    'write' takes one line of text; 'run' replaces the engine for a test
    (takes argv, answers the status).
    """
    if write is None: write = said
    if argv is None:  argv = sys.argv[1:]
    if "--help" in argv or "-h" in argv:
        from ...._core import man_page
        write(man_page(NAME, HELP, usage=USAGE))
        return E_ExitCode.OK
    option_db = {"--rebuild": False, "--push": False, "--limit": None,
                 "--directory": None}
    refused = options_of(argv, option_db, NAME, USAGE, write)
    if refused is not None: return refused
    tool, root = place_of_tree(option_db["--directory"], write)
    if tool is None: return E_ExitCode.FAULT
    image, limit = image_of(root), option_db["--limit"]
    if image_stands(tool, image, run) and not option_db["--rebuild"]:
        write("image '%s' stands; '--rebuild' builds it anew" % image)
    else:
        os.chdir(root)
        status = hand_over([tool, "build", "-t", image,
                            "--label", "%s=%s" % (LABEL, recipe_sum(root)),
                            "--label", SOURCE, "-f", CONTAINERFILE, "."],
                           write, run or (lambda argv: ran(argv, limit)))
        if status != 0:
            write("FAULT: the build of image '%s' failed (%s)"
                  % (image, why_of(status, limit)))
            return E_ExitCode.FAULT
    if not option_db["--push"]: return E_ExitCode.OK
    status = hand_over([tool, "push", image], write, run or ran)
    if status == 0: return E_ExitCode.OK
    write("FAULT: the push of image '%s' failed (%s)"
          % (image, why_of(status, None)))
    return E_ExitCode.FAULT


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ...._exit import guarded
    sys.exit(guarded(NAME, main, sys.argv[1:]))
