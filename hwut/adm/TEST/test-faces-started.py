#! /usr/bin/env python3
#
# @hwut {
#     title:   "No page starts a face by its shim in 'bin/': 'face_argv' starts it on every system"
#     requirements: ["adm.pages_start_faces_by_face_argv"]
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A SHIM OF 'bin/' IS A sh SCRIPT. Windows starts no script by its
         '#!' line (intend/59 N-16), so a page that runs
         'subprocess.run([".../bin/hwut.run", ...])' is red there for a
         reason that is the page's. N-17: a page starts a face by
         'hwut.services._launch.face_argv(<face>)' -- the interpreter named,
         no shim -- with 'face_env()'.
         MEASURED 2026-12-31 on 'windows-latest': 36 red cases of five pages
         ('test-launched-tool.py' 13, 'test-reports.py' 12, 'test-tools.py'
         8, 'test-tool-calls.py' 2, 'test-census-hosts.py workflow').

HOW:     every 'test-*.py' of the tree is read for a path that ends in
         'bin' and a face's name: 'os.path.join(..., "bin", "hwut...")',
         also with a variable for the name, and '.../bin/hwut.<face>' in a
         string. A page that NAMES a shim for another purpose stands in
         ALLOWED_DB, with the reason; a line there that no page answers any
         more is said as well.
______________________________________________________________________________
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
HWUT = os.path.abspath(os.path.join(HERE, "..", ".."))

PRUNED_SET = {"TMP", "OUT", "GOOD", "BOOK", ".git", "node_modules",
              "__pycache__", "WORK"}

#  A SHIM NAMED IN A PATH: '"bin", "hwut...' or '"bin", <a name>' as the
#  last words of a join (the line may break between them), and
#  'bin/hwut[.<face>]' inside a string.
SHIM_RE = re.compile(r'"bin",\s*("hwut|[a-z_]+\s*[\)\]])|[\w/}]bin/hwut\b')

#  THE PAGES THAT NAME A SHIM AND START NONE BY IT, each with its reason.
ALLOWED_DB = {
    "adm/packaging/TEST/test-one-list.py":
        "reads the shims: they are the list of the faces",
    "adm/TEST/test-census-hosts.py":
        "writes a 'bin/hwut.diff' into a tree of its own, as a file of a "
        "clone",
    "adm/TEST/test-faces-started.py":
        "this page",
    "services/TEST/test-complete.py":
        "the completion: 'bin/' on PATH and a path typed at a prompt are "
        "its subject",
    "services/lib/pype/TEST/test-pype.py":
        "a '#!' line names the launcher: the choices that run it are "
        "skipped where no '#!' is read",
}


def naming_list():
    """RETURN: list of (str, int), sorted: every 'test-*.py' of the tree,
    relative to it, that names a shim of 'bin/', and how many of its lines
    do."""
    result = []
    for home, name_list, file_list in os.walk(HWUT):
        name_list[:] = sorted(set(name_list) - PRUNED_SET)
        if os.path.basename(home) != "TEST": continue
        for name in sorted(file_list):
            if not (name.startswith("test-") and name.endswith(".py")): continue
            with open(os.path.join(home, name), encoding="utf-8",
                      errors="replace") as fh:
                n = len(SHIM_RE.findall(fh.read()))
            if n:
                result.append((os.path.relpath(os.path.join(home, name), HWUT)
                               .replace("\\", "/"), n))
    return sorted(result)


if __name__ == "__main__":
    found_db = dict(naming_list())
    started  = sorted(set(found_db) - set(ALLOWED_DB))
    print("pages that start a face by its shim in 'bin/': %s"
          % (len(started) or "none"))
    for path in started:
        print("    %s: %i place(s) => face_argv(<face>), face_env()"
              % (path, found_db[path]))
    print("pages that name a shim and start none by it:")
    for path in sorted(ALLOWED_DB):
        print("    %-44s %s" % (path, ALLOWED_DB[path]
                                if path in found_db
                                else "NAMES NONE ANY MORE: strike the line"))
    print("<hwut-end>")
