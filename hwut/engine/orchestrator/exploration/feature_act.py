"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHAT THE FEATURE FACES WRITE: the begun tree (init); the matrix,
         the moves and the retirements are 'feature_edit'.

    init(top)  -> list of str     the tree begun at 'top', one line per entry

A feature is WRITTEN as a file (S-z); what a plain file operation cannot
do in one step -- setting values for every hit of a query, a rename
with its links, a retirement with its rows -- is 'feature_edit'.
______________________________________________________________________________
"""
import os

from .feature_tree import (FEATURES_NAME, GENERIC_NAME, RETIRED_NAME,
                           DOCUMENTS_NAME, PUBLISHED_NAME, ATTRIBUTES_NAME)
from hwut.auxiliary.no_entry import RECORD_DIRECTORY_NAME


class ActRefused(Exception):
    """The act cannot be done; the text says why and what to do."""


DOCUMENTS_HEAD = (
    "#  '@<name>' in a feature's text names an external document; each name\n"
    "#  stands here:\n"
    "#      documents {\n"
    "#          iso26262 { title = \"ISO 26262-6:2018\"  where = \"https://...\" }\n"
    "#      }\n"
    "documents {\n"
    "}\n")

PUBLISHED_HEAD = (
    "#  '<implementation id> ; <published id>', one line per feature published\n"
    "#  outside; '#' begins a comment line.\n")


ATTRIBUTES_HEAD = (
    "#  THE AXES OF THE DECLARED STATE: every feature has each of them; the\n"
    "#  values that deviate from the defaults stand in MATRIX.csv, written\n"
    "#  by 'hwut.features.set'. Three types:\n"
    "#\n"
    "#      review   { values  = [\"open\", \"reviewed\", \"approved\"]\n"
    "#                 default = \"open\" }\n"
    "#      approver { pattern = \"[a-z][a-z .]*\"   default = \"\" }\n"
    "#      progress { number  = { start = 0  end = 100  step = 10 }\n"
    "#                 default = 0 }\n"
    "#\n"
    "#  An enumeration compares by '==' and '!='; a string by a glob, and\n"
    "#  orders by Unicode -- or by 'comparator = \"<name>.py\"', a script\n"
    "#  beside this file defining 'less(a, b)'; a number as a number.\n"
    "feature_attributes {\n"
    "}\n")


def init(top):
    """
    RETURN: list of str, one line per entry written below 'top/HWUT_ROOT/':
            FEATURES/, FEATURES/GENERIC_FEATURES/, RETIRED_FEATURES/,
            FEATURES/DOCUMENTS.conf, FEATURES/PUBLISHED.csv and
            FEATURES/ATTRIBUTES.conf, each with a comment saying what
            stands there -- if success;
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
                       (PUBLISHED_NAME, PUBLISHED_HEAD),
                       (ATTRIBUTES_NAME, ATTRIBUTES_HEAD)):
        path = os.path.join(features, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(head)
        line_list.append("'%s' written"
                         % os.path.relpath(path, top).replace(os.sep, "/"))
    return line_list
