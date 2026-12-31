"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE MARK THAT A REPOSITORY LEAVES AT ITS ROOT.

Where a project is under version control, its root is where a boundary
belongs (ruled 2026-10-08, services E-25). Two ask for it:
'hwut.sanitize.root', which offers the roots at or above a directory, and the refusal for a tree
without a boundary, which names the line to type (intend/59, ruled
2026-12-31).
______________________________________________________________________________
"""
import os

#  THE MARKER OF A REPOSITORY'S ROOT, and the system's name. OPEN-SOURCE
#  TOOLS ONLY (ruled 2026-10-08), each known by a directory or file it
#  leaves at the root -- nothing is run to find one.
REPOSITORY_MARK_TUPLE = ((".git",      "git"),
                         (".hg",       "mercurial"),
                         (".svn",      "svn"),
                         (".jj",       "jujutsu"),
                         (".bzr",      "bazaar"),
                         ("_darcs",    "darcs"),
                         (".pijul",    "pijul"),
                         (".fslckout", "fossil"),
                         ("_FOSSIL_",  "fossil"))


def repository_of(path):
    """
    RETURN: str, the version control system whose repository ROOT 'path'
                 is -- 'git', 'mercurial', 'svn', ... as its marker
                 says
            None, where it is the root of none

    Subversion before 1.7 kept a '.svn' in EVERY directory: the root is
    the one whose parent holds none.
    """
    for mark, name in REPOSITORY_MARK_TUPLE:
        if not os.path.exists(os.path.join(path, mark)): continue
        if mark == ".svn" and os.path.exists(
               os.path.join(os.path.dirname(path), mark)): continue
        return name
    return None
