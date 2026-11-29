"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: "TEXT CHANGED SINCE" (spec/46-feature-tree-stage-2, 1.4; intend
         o-12 (b)): the features whose text changed after their row of
         MATRIX.csv did, by version control's dates. Nothing is stored.

    text_changed_of(tree)  -> (frozenset of ids, note or None)

GIT IS NOT ASSUMED: hwut tries git; where the tree is not under git the
note says, once, that this cannot be provided. A row's date is the commit
'git blame' gives its line, a text's the last commit that touched its
file; a line or a file changed and not committed is dated now. The text
of an instance of a generic member is the override's file where one
stands, else the generic's: the file its entry names.
______________________________________________________________________________
"""
import os
import subprocess
import time

from .feature_attribute import MATRIX_NAME

NOT_UNDER_GIT = ("NOTE: the feature tree is not under git: 'text changed "
                 "since' cannot be provided")


def _git(top, argument_list):
    """RETURN: str, what 'git -C top <arguments>' prints; None where git
    cannot be run or fails."""
    try:
        done = subprocess.run(["git", "-C", top] + argument_list,
                              capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout if done.returncode == 0 else None


def text_changed_of(tree):
    """
    RETURN: [0] frozenset of str, the ids with a row in MATRIX.csv whose
                text file changed after that row
            [1] str, NOT_UNDER_GIT where git cannot tell; None else
    """
    matrix = tree.matrix
    if matrix is None or not matrix.row_db: return frozenset(), None
    record = os.path.normpath(tree.top)
    top    = _git(record, ["rev-parse", "--show-toplevel"])
    if top is None: return frozenset(), NOT_UNDER_GIT
    top    = top.strip()
    now    = int(time.time()) + 1
    matrix_path = os.path.relpath(os.path.join(record, "FEATURES",
                                               MATRIX_NAME), top)
    blame = _git(top, ["blame", "--line-porcelain", "--", matrix_path])
    if blame is None: return frozenset(), NOT_UNDER_GIT
    row_time_db, commit_time = {}, now
    for line in blame.splitlines():
        if line.startswith("committer-time "):
            commit_time = int(line.split()[1])
        elif line.startswith("\t"):
            key = line[1:].partition(";")[0].strip()
            if key in matrix.row_db: row_time_db[key] = commit_time
        elif len(line) >= 40 and line[:40] == "0" * 40:
            commit_time = now
    #  THE LAST COMMIT OF EVERY FILE BELOW FEATURES/, newest first.
    features = os.path.relpath(os.path.join(record, "FEATURES"), top)
    log = _git(top, ["log", "--format=@%ct", "--name-only", "--",
                     features]) or ""
    file_time_db, stamp = {}, 0
    for line in log.splitlines():
        if line.startswith("@"): stamp = int(line[1:])
        elif line.strip():       file_time_db.setdefault(line.strip(), stamp)
    dirty = _git(top, ["status", "--porcelain", "--", features]) or ""
    for line in dirty.splitlines():
        file_time_db[line[3:].strip().split(" -> ")[-1]] = now
    result = set()
    for feature_id in matrix.row_db:
        entry = tree.entry_db.get(feature_id)
        if entry is None or not entry.file: continue
        path = os.path.relpath(os.path.join(record, entry.file), top)
        if file_time_db.get(path, 0) > row_time_db.get(feature_id, now):
            result.add(feature_id)
    return frozenset(result), None
