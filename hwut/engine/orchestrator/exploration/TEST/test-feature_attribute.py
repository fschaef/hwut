#! /usr/bin/env python3
#
# @hwut {
#     title      = "Declared state: ATTRIBUTES.conf, MATRIX.csv, comparisons"
#     choices {
#         axes     { features = ["engine.orchestrator.exploration.attribute_axes"] }
#         faults   { features = ["engine.orchestrator.exploration.attribute_faults"] }
#         matrix   { features = ["engine.orchestrator.exploration.attribute_matrix"] }
#         compare  { features = ["engine.orchestrator.exploration.attribute_compare"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: The declared state of the features (spec/46-feature-tree-stage-2,
         sections 1 and 2.5, F-13 .. F-15).

CHOICES: axes, faults, matrix, compare;

axes      the three types -- an enumeration, a string with a pattern, a
          number with start, end and step -- each value accepted, refused,
          the default; a number without step is floating point; a string
          axis with a comparator script; no ATTRIBUTES.conf, no axes.
faults    F-13 (no type, two types, a refused default, a pattern that does
          not compile, start > end, step 0, a comparator not there or
          without 'less', an axis named like a state word), F-14 (a column
          for no axis, a first column not 'feature', an id twice, a row
          naming no feature, a refused value), F-15 (MATRIX.csv alone) --
          all of one reading named together.
matrix    the rows read; written back sorted by id, glued comments with
          their row, a row of defaults only dropped; a detail's row.
compare   every operator on every type; the errors by name (an order on
          an enumeration, a value no enumeration holds, a glob or no
          number on a number axis); Unicode order on a string; the
          comparator's 'less' and the three orders derived from it.
______________________________________________________________________________
"""
import os
import shutil
import sys
import tempfile

import config                                                    # noqa F401
from   config import HwutRunner                                  # noqa F401,E402

from hwut.engine.orchestrator.exploration.feature_tree \
    import read_tree, TreeFault                                    # noqa E402
from hwut.engine.orchestrator.exploration.feature_attribute \
    import (matrix_text, compared_f, CompareError, value_of)       # noqa E402

_ROOT_LIST = []
F = "FEATURES/"

AXES = ('feature_attributes {\n'
        '    review   { values  = ["open", "reviewed", "approved"]\n'
        '               default = "open" }\n'
        '    approver { pattern = "[a-z][a-z .]*"   default = "" }\n'
        '    progress { number  = { start = 0  end = 100  step = 10 }\n'
        '               default = 0 }\n'
        '    weight   { number  = { start = 0 }  default = 0.5 }\n'
        '    date     { pattern = "[0-9]{4}-[0-9]{2}-[0-9]{2}"\n'
        '               comparator = "date_order.py"  default = "" }\n'
        '}\n')

#  A COMPARATOR THAT ORDERS NEWEST FIRST: the reverse of Unicode, so
#  that its use is seen.
LESS = "def less(a, b):\n    return a > b\n"

GAME = {F + "game/this.txt":           "The game.\n",
        F + "game/lives.txt":          "Lives.\n",
        F + "game/physics/this.txt":   "Physics.\n",
        F + "game/physics/thrust.txt": "Thrust.\n\n[timestep] It scales.\n",
        F + "ATTRIBUTES.conf":         AXES,
        F + "date_order.py":           LESS}


def tree(file_db):
    """RETURN: str, a new 'HWUT_ROOT' directory holding 'file_db' (path ->
    text)."""
    root = tempfile.mkdtemp(prefix="hwut-feature-attribute-")
    _ROOT_LIST.append(root)
    for path, text in sorted(file_db.items()):
        full = os.path.join(root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as handle:
            handle.write(text)
    return root


def read(file_db):
    """RETURN: CTree, the tree of 'file_db'; None where it states faults
    (printed)."""
    try:
        return read_tree(tree(file_db))
    except TreeFault as fault:
        print(fault)
        return None


def axes():
    """RETURN: None. The three types, their values and defaults."""
    found = read(GAME)
    for axis in found.axis_db.values():
        print("%-9s %-12s default %-5r %s" % (axis.name, axis.kind,
                                              axis.default,
                                              axis.definition_text()))
    for name, value_list in (
            ("review",   ["open", "approved", "done", ""]),
            ("approver", ["fr", "fr schaefer", "FR", "fr1"]),
            ("progress", ["60", "65", "110", "-10", "abc", "60.0"]),
            ("weight",   ["0.25", "1e3", "-1", "nan"]),
            ("date",     ["2026-11-28", "28.11.2026"])):
        axis = found.axis_db[name]
        for value in value_list:
            print("    %-9s %-14r %s" % (name, value,
                                         axis.refusal(value) or "taken"))
    print("-- no ATTRIBUTES.conf: no axes")
    plain = read({F + "game/this.txt": "The game.\n"})
    print(plain.axis_db, plain.matrix)
    print("-- os.listdir(FEATURES/) after the comparator was loaded:")
    print(sorted(os.listdir(os.path.join(_ROOT_LIST[0], "FEATURES"))))


def faults():
    """RETURN: None. F-13, F-14, F-15."""
    print("-- F-13")
    read({F + "game/this.txt": "The game.\n",
          F + "ATTRIBUTES.conf": (
              'feature_attributes {\n'
              '    none   { default = 1 }\n'
              '    two    { values = ["a"]  pattern = "x"  default = "a" }\n'
              '    bad    { values = ["a", "b"]  default = "c" }\n'
              '    regex  { pattern = "[a-"  default = "" }\n'
              '    range  { number = { start = 10  end = 0 }  default = 5 }\n'
              '    step   { number = { step = 0 }  default = 0 }\n'
              '    gone   { pattern = "x"  comparator = "nowhere.py" }\n'
              '    noless { pattern = "x"  comparator = "noless.py" }\n'
              '    open   { values = ["a"]  default = "a" }\n'
              '    nodef  { values = ["a"] }\n'
              '}\n'),
          F + "noless.py": "def greater(a, b):\n    return a > b\n"})
    print("-- F-14")
    read(dict(GAME, **{F + "MATRIX.csv": (
        "feature ; review ; size\n"
        "game.lives ; approved ;\n"
        "game.lives ; reviewed ;\n"
        "game.gone ; open ;\n"
        "game ; done ;\n")}))
    read(dict(GAME, **{F + "MATRIX.csv": "id ; review\n"}))
    print("-- F-15")
    read({F + "game/this.txt": "The game.\n",
          F + "MATRIX.csv": "feature ; review\ngame ; approved\n"})


def matrix():
    """RETURN: None. Read, and written back."""
    found = read(dict(GAME, **{F + "MATRIX.csv": (
        "# The matrix of the game.\n"
        "\n"
        "feature;review;progress;approver\n"
        "# thrust was reviewed in the sprint review\n"
        "game.physics.thrust          ; approved ; 60 ; fr\n"
        "game.lives ; open ; 0 ;\n"
        "  game.physics.thrust:timestep ; reviewed ;  ;  \n"
        "game ;  ; 100\n"
        "\n"
        "# a loose comment\n")}))
    for feature_id in sorted(found.matrix.row_db):
        print("%-30s %s" % (feature_id, found.matrix.row_db[feature_id]))
    for feature_id in ("game", "game.lives", "game.physics.thrust:timestep"):
        print("%-30s %s" % (feature_id, ", ".join(
            "%s=%s" % (axis.name, value_of(found, feature_id, axis))
            for axis in found.axis_db.values())))
    print("-- written back")
    print(matrix_text(found.matrix, found.axis_db), end="")


def compare():
    """RETURN: None. Every operator on every type."""
    axis_db = read(GAME).axis_db
    for name, value, right_list in (
            ("review",   "reviewed", ["reviewed", "open", "done"]),
            ("progress", "60",       ["60", "6e1", "9", "100", "abc", "6*"]),
            ("weight",   "0.5",      ["0.25", "1"]),
            ("approver", "fr",       ["fr*", "f?", "g", "FR", "fr"]),
            ("date",     "2026-11-28", ["2026-11-27", "2026-11-28",
                                        "2026-12-01"])):
        axis = axis_db[name]
        for right in right_list:
            row, said = [], []
            for op in ("==", "!=", "<", ">", "<=", ">="):
                try:
                    row.append("%s%s" % (op, "T" if compared_f(
                        axis, op, value, right) else "F"))
                except CompareError as error:
                    row.append("%s!" % op)
                    text = str(error).split(": ", 1)[1]
                    if text not in said: said.append(text)
            print("%-8s %-10s %-11s %s" % (name, value, right,
                                           " ".join(row)))
            for text in said:
                print("    %s" % text)
    print("-- '9' against '60' on a string axis: code points")
    print(compared_f(axis_db["approver"], "<", "9", "60"))
    print("-- a comparator that raises")
    broken = read(dict(GAME, **{F + "date_order.py":
                                "def less(a, b):\n    return 1 / 0\n"}))
    try:
        compared_f(broken.axis_db["date"], "<", "a", "b")
    except CompareError as error:
        print(error)


def _cleaned(function):
    """RETURN: function, 'function' followed by the removal of every
    scratch tree it made."""
    def run():
        try:
            function()
        finally:
            for each in _ROOT_LIST:
                shutil.rmtree(each, ignore_errors=True)
    return run


if __name__ == "__main__":
    HwutRunner(
        argv       = sys.argv,
        title      = "Declared state: ATTRIBUTES.conf, MATRIX.csv, "
                     "comparisons",
        choice_map = {each.__name__: _cleaned(each)
                      for each in (axes, faults, matrix, compare)},
    ).run()
