"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHAT THE FEATURE FACES WRITE (spec/46 7.1): the begun tree.

    init(top)  -> list of str     the tree begun at 'top', one line per entry

Everything else a feature needs is a plain file operation (S-z): a feature
is written as a file, moved by moving it, retired by moving it into
'HWUT_ROOT/RETIRED_FEATURES/'. 'hwut.features.report' names the links a
move leaves behind.
______________________________________________________________________________
"""
import os

from .feature_tree import (FEATURES_NAME, GENERIC_NAME, RETIRED_NAME,
                           DOCUMENTS_NAME, PUBLISHED_NAME)
from hwut.auxiliary.no_entry import RECORD_DIRECTORY_NAME


class ActRefused(Exception):
    """The act cannot be done; the text says why and what to do."""


DOCUMENTS_HEAD = (
    "#  '@<name>' in a feature's text names an external document; each name\n"
    "#  stands here (spec/46 2.3):\n"
    "#      documents {\n"
    "#          iso26262 { title = \"ISO 26262-6:2018\"  where = \"https://...\" }\n"
    "#      }\n"
    "documents {\n"
    "}\n")

PUBLISHED_HEAD = (
    "#  '<implementation id> ; <published id>', one line per feature published\n"
    "#  outside (spec/46 2.4); '#' begins a comment line.\n")


def init(top):
    """
    RETURN: list of str, one line per entry written below 'top/HWUT_ROOT/':
            FEATURES/, FEATURES/GENERIC_FEATURES/, RETIRED_FEATURES/,
            FEATURES/DOCUMENTS.conf and FEATURES/PUBLISHED.csv, the two
            files with a comment saying what stands there -- if success;
            raises ActRefused, else: FEATURES/ stands already.
    """
    record   = os.path.join(top, RECORD_DIRECTORY_NAME)
    features = os.path.join(record, FEATURES_NAME)
    if os.path.exists(features):
        raise ActRefused("'%s/%s/' stands already at '%s'"
                         % (RECORD_DIRECTORY_NAME, FEATURES_NAME, top))
    line_list = []
    for path in (features, os.path.join(features, GENERIC_NAME),
                 os.path.join(record, RETIRED_NAME)):
        os.makedirs(path, exist_ok=True)
        line_list.append("'%s/' written"
                         % os.path.relpath(path, top).replace(os.sep, "/"))
    for name, head in ((DOCUMENTS_NAME, DOCUMENTS_HEAD),
                       (PUBLISHED_NAME, PUBLISHED_HEAD)):
        path = os.path.join(features, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(head)
        line_list.append("'%s' written"
                         % os.path.relpath(path, top).replace(os.sep, "/"))
    return line_list
