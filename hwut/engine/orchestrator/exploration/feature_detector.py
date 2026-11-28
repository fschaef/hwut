"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE ONE DETECTOR, for 'hwut.sanitize.propose --relations' and
         'hwut.features.report': what the feature tree and the test
         headers disagree about. It detects; it never writes.

    detect(view)                -> tuple of CNote   (the view's, complete)
    detect_of_tree(directory)   -> tuple of CNote   (raises as 'view_of')
    past_file_list(top)         -> list of str      the files of the past

KINDS, every one a NOTE -- none is a failure of the product:

    undescribed     a feature directory without 'this.txt' or 'this-is-'
                    (spec/46 1.3): a promise nobody explained
    outside         a test run's link outside the relation (spec/46 4.3):
                    no implementation id, a definition, an unknown '$name'
    generic         a generic feature no feature derives from
    project         a project of its own below the top, not walked: its
                    links are its own tree's (book D-76, E-200)
    past-file       a file of the past -- the forest, the doc file and the
                    map of before spec/46 in 'HWUT_ROOT/', a TEST
                    directory's 'hwut-features.conf' and its kin -- read by
                    nothing

A fault of the tree (spec/46 section 6) stops the view before any note.
______________________________________________________________________________
"""
import os
from   dataclasses import dataclass

from .finder        import PAST_FILE_TUPLE
from .tree_explorer import forest_owner_f, forest_note_tuple
from hwut.auxiliary.no_entry import (FOREST_FILE_NAME, DOC_FILE_NAME,
                                     EXTERNAL_FILE_NAME)

UNDESCRIBED   = "undescribed"
OUTSIDE       = "outside"
GENERIC       = "generic"
PROJECT       = "project"
PAST_FILE     = "past-file"
KIND_TUPLE    = (UNDESCRIBED, OUTSIDE, GENERIC, PROJECT, PAST_FILE)

#  What a walk does not enter: the volatile directories of a run and of a
#  checkout (the same the census strips), and every hidden one.
PRUNE_NAME_TUPLE = ("TMP", "OUT", "__pycache__", "htmlcov", "node_modules")


@dataclass(frozen=True)
class CNote:
    """One disagreement: its kind, the id or file it is about, and the
    note as it is printed -- 'NOTE  ...', the remedy after '=>'."""
    kind:    str
    subject: str
    text:    str


def detect(view):
    """RETURN: tuple of CNote, what the tree and the links of 'view'
    (feature_view.CView, asked anywhere) disagree about, in this order:
    the undescribed, the links outside, the generic features nobody
    derives from, the projects of their own below, the files of the
    past."""
    tree      = view.features
    note_list = []
    for each in tree.note_tuple:
        note_list.append(CNote(UNDESCRIBED, each, each))
    seen = set()
    for path, test, choice, link, why in view.outside_tuple:
        if link in seen: continue
        seen.add(link)
        where = test if path == "." else "%s/%s" % (path, test)
        note_list.append(CNote(OUTSIDE, link,
            "NOTE  '%s' is linked by %s%s: %s"
            % (link, where, "" if choice is None else " [%s]" % choice,
               why)))
    used = set()
    for entry in tree.entry_db.values():
        used.update(entry.generic_tuple)
    for generic in tree.generic_db.values():
        used.update(generic.base_tuple)
    for name in sorted(tree.generic_db):
        if name in used: continue
        note_list.append(CNote(GENERIC, "+" + name,
            "NOTE  no feature derives from '+%s' => write "
            "'this-is-%s.txt' into a feature's directory" % (name, name)))
    for each in forest_note_tuple(view.top):
        note_list.append(CNote(PROJECT, each, each))
    for each in past_file_list(view.top):
        note_list.append(CNote(PAST_FILE, each,
            "NOTE  '%s' is a file of the past, read by nothing => its "
            "content belongs in 'HWUT_ROOT/FEATURES/' (spec/46)" % each))
    return tuple(note_list)


def detect_of_tree(directory):
    """RETURN: tuple of CNote, 'detect' of the view of the tree
    'directory' stands in. Raises as 'feature_view.view_of'."""
    from .feature_view import view_of
    return detect(view_of(directory))


_PAST_ROOT_TUPLE = (FOREST_FILE_NAME, DOC_FILE_NAME, EXTERNAL_FILE_NAME)


def past_file_list(top):
    """RETURN: list of str, every file of the past below 'top', relative
    to it, sorted: the forest, doc file and map of before in 'top's
    'HWUT_ROOT/', every 'PAST_FILE_TUPLE' file below -- a bubble with a
    tree of its own not entered, the volatile and hidden directories
    pruned."""
    result = [each for each in _PAST_ROOT_TUPLE
              if os.path.isfile(os.path.join(top, each))]
    for here, directory_list, file_list in os.walk(top):
        directory_list[:] = sorted(
            each for each in directory_list
            if not each.startswith(".") and each not in PRUNE_NAME_TUPLE
            and not forest_owner_f(os.path.join(here, each)))
        for name in file_list:
            if name in PAST_FILE_TUPLE:
                result.append(os.path.relpath(os.path.join(here, name), top)
                              .replace(os.sep, "/"))
    return sorted(result)


def outside_count(directory):
    """
    RETURN: int, how many links below the tree's top of 'directory' stand
            outside the relation; 0 where no tree stands or anything goes
            wrong -- a hint must never cost a run its result.
    """
    try:
        from .feature_view import view_of
        return len(view_of(directory).outside_tuple)
    except Exception:                                   # noqa: BLE001
        return 0
