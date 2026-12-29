"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwut.dev.podman.pull' -- the development container's image, had
         without a build: what a run calls ('HWUT_ROOT/toolbox.conf').

    hwut.dev.podman.pull [--as=<name>:<run>] [--limit=<min>]
                         [--directory=<path>]
                                the image of this tree's recipe,
                                'ghcr.io/fschaef/hwut-dev:<checksum of the
                                Containerfile>': where it stands on this
                                machine, no network is asked; else it is
                                fetched, that one version. It is never
                                built. '--as' gives it one more name, for
                                one run; '--limit' ends the fetching after
                                so many minutes; '--directory' is where the
                                search for the tree's root begins.
    hwut.dev.podman.pull --help
                                this text

WHAT CANNOT BE FETCHED IS A FAULT: a run then skips what needs the
container. The remedy is 'hwut.dev.podman.build', once, by hand.

WHAT A KILLED RUN LEFT BEHIND is removed by the next '--as': its name of the
image, and its container '<name>-<run>'. '<run>' begins with the number of the
process that runs; where no such process lives they go. The image itself stays
('hwut.dev.podman.clean').
______________________________________________________________________________
"""
import re
import sys

from ...._exit import E_ExitCode
from ._common  import (answer, hand_over, image_of, image_stands, options_of,
                       place_of_tree, ran, said, why_of)

NAME  = "hwut.dev.podman.pull"
USAGE = "usage: %s [--as=<name>:<run>] [--limit=<min>] " \
        "[--directory=<path>] | --help" % NAME
HELP  = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip()

#  THE WORD '%{run}' ('engine/platforms/launched_tool.py run_word').
RUN_RE = re.compile(r"(\d+)-[0-9a-f]{8}")


def main(argv=None, write=None, run=None, ask=None, lives_f=None):
    """
    RETURN: E_ExitCode (E-1): OK where the image of this recipe stands on
            this machine now, under the name of '--as' too; FAULT where it
            does not stand and could not be fetched, or no engine or no root
            stands; REFUSED where the command line cannot be read.

    'write' takes one line of text; 'run' (argv -> status), 'ask' (argv ->
    output) and 'lives_f' (process number -> bool) replace the engine and
    the machine for a test.
    """
    if write is None: write = said
    if argv is None:  argv = sys.argv[1:]
    if "--help" in argv or "-h" in argv:
        from ...._core import man_page
        write(man_page(NAME, HELP, usage=USAGE))
        return E_ExitCode.OK
    option_db = {"--as": None, "--limit": None, "--directory": None}
    refused = options_of(argv, option_db, NAME, USAGE, write)
    if refused is not None: return refused
    tool, root = place_of_tree(option_db["--directory"], write)
    if tool is None: return E_ExitCode.FAULT
    image, limit = image_of(root), option_db["--limit"]
    if image_stands(tool, image, run):
        write("image '%s' stands" % image)
    else:
        #  THE FIRST LINE is what a run says that waits for it ('SETUP:').
        write("fetching image '%s'" % image)
        status = hand_over([tool, "pull", image], write,
                           run or (lambda argv: ran(argv, limit)))
        if status != 0:
            write("FAULT: no image '%s' on this machine, its pull failed (%s) "
                  "=> network and registry; or 'hwut.dev.podman.build'"
                  % (image, why_of(status, limit)))
            return E_ExitCode.FAULT
    if option_db["--as"] is None: return E_ExitCode.OK
    return _named(tool, image, option_db["--as"], write, run or ran,
                  ask or answer, lives_f or _lives_f)


def _named(tool, image, name, write, run, ask, lives_f):
    """RETURN: E_ExitCode, OK where 'image' has the name 'name' too; FAULT,
    else. What runs that live no more left under the same name is removed, a
    container before the name that it was started from."""
    repository = name.rpartition(":")[0]
    for left in container_left_list(ask([tool, "ps", "-a", "--format",
                                         "{{.Names}}"]), repository, lives_f):
        hand_over([tool, "rm", "-f", left], write, run)
    for left in left_list(ask([tool, "image", "ls", "--format",
                               "{{.Repository}}:{{.Tag}}"]),
                          repository, lives_f):
        hand_over([tool, "rmi", left], write, run)
    status = hand_over([tool, "tag", image, name], write, run)
    if status == 0: return E_ExitCode.OK
    write("FAULT: image '%s' could not be named '%s' (%s)"
          % (image, name, why_of(status, None)))
    return E_ExitCode.FAULT


def left_list(text, name, lives_f):
    """RETURN: list[str], out of 'text' -- '<repository>:<tag>', one a line --
    those of the repository 'name' on this machine whose tag is the word of a
    run that lives no more; no other name is ever among them."""
    result = []
    for line in text.split():
        repository, _, tag = line.rpartition(":")
        run = RUN_RE.fullmatch(tag)
        if run and repository in (name, "localhost/" + name) \
           and not lives_f(int(run.group(1))): result.append(line)
    return result


def container_left_list(text, name, lives_f):
    """RETURN: list[str], out of 'text' -- the names of containers, one a line
    -- those that are '<name>-<word of a run>' of a run that lives no more."""
    result = []
    for line in text.split():
        if not line.startswith(name + "-"): continue
        run = RUN_RE.fullmatch(line[len(name) + 1:])
        if run and not lives_f(int(run.group(1))): result.append(line)
    return result


def _lives_f(pid):
    """RETURN: bool, True where a process of the number 'pid' lives."""
    import psutil
    return psutil.pid_exists(pid)


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ...._exit import guarded
    sys.exit(guarded(NAME, main, sys.argv[1:]))
