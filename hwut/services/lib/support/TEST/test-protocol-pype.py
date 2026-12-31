#! /usr/bin/env python3
#
# @hwut {
#     title: "A copied demonstration finds the pype where the face is 'hwut.pype.exe'"
#     requirements: ["services.lib.support.pype_found_by_either_name"]
#     choices: ["exe", "plain"]
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'protocol.sh' of every demonstration pipes its lines into the
         pype, the face 'hwut.pype' on PATH. ON WINDOWS THE FACE IS THE
         FILE 'hwut.pype.exe', and the bash that runs the script does not
         find it by the name 'hwut.pype'. MEASURED 2026-12-31 on GitHub's
         'windows-latest' with PyPI's 2.0.0a3: the script fell back to
         'python3 -m hwut.services.pype', 'python3' was the runner's own
         Python -- "No module named 'hwut'" --, three cases red in every
         demonstration, and 'slow' waited 60 s for a reader that never
         came up: 25 cases took 91 s.

HOW:     'protocol.sh' and 'protocol.pype' of every language, copied to a
         place of their own as 'hwut.support' does, run for 'broken' (its
         producer is the shell's) with a PATH that holds the pype under
         ONE name and no hwut to import:

exe       the name 'hwut.pype.exe' alone
plain     the name 'hwut.pype' alone

         The stand-in is a sh script: this page is not run on Windows,
         where the walk of the first ten minutes shows the real face.
______________________________________________________________________________
"""
import os
import shutil
import subprocess
import sys
import tempfile

import config

DEMO = os.path.join(config.HWUT_DIRECTORY, "support", "demo")
NAME_DB = {"exe": "hwut.pype.exe", "plain": "hwut.pype"}


def language_list():
    """RETURN: list of str, the demonstrations that have a 'protocol.sh',
    sorted."""
    return sorted(name for name in os.listdir(DEMO)
                  if os.path.isfile(os.path.join(DEMO, name, "TEST",
                                                 "protocol.sh")))


def stand_in_made(home, name):
    """RETURN: None. The pype of this tree stands in 'home' under 'name':
    a sh script that knows where the tree is, so that nothing but its
    name leads to it."""
    path = os.path.join(home, name)
    with open(path, "w", newline="\n") as fh:
        fh.write('#! /bin/sh\nPYTHONPATH="%s" exec "%s" -m hwut.services.pype'
                 ' "$@"\n' % (os.path.dirname(config.HWUT_DIRECTORY),
                              sys.executable))
    os.chmod(path, 0o755)


def said(language, tool_dir):
    """RETURN: str, what 'protocol.sh broken' of 'language' came to in a
    copy of its own, the pype reachable through 'tool_dir' alone: the
    law's verdict, or the first line of what went wrong."""
    with tempfile.TemporaryDirectory() as copy:
        for name in ("protocol.sh", "protocol.pype"):
            shutil.copy(os.path.join(DEMO, language, "TEST", name), copy)
        env = {"PATH": os.pathsep.join([tool_dir, "/usr/bin", "/bin"]),
               "HOME": copy}
        done = subprocess.run(["bash", "protocol.sh", "broken"], cwd=copy,
                              env=env, capture_output=True, text=True,
                              timeout=120)   # a wall clock, wide
    for line in done.stdout.split("\n"):
        if line.startswith("law:"): return line.strip()
    error_list = [line for line in done.stderr.split("\n") if line.strip()]
    return "NO VERDICT: %s" % (error_list[-1] if error_list else "silent")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tool_dir:
        stand_in_made(tool_dir, NAME_DB[sys.argv[1]])
        for language in language_list():
            print("%-22s %s" % (language, said(language, tool_dir)))
    print("<hwut-end>")
