#! /usr/bin/env python3
#
# @hwut {
#     title      = "The query of the feature tree: steps, filters, anchoring"
#     choices {
#         steps    { features = ["engine.orchestrator.exploration.query_steps"] }
#         filters  { features = ["engine.orchestrator.exploration.query_filters"] }
#         details  { features = ["engine.orchestrator.exploration.query_details"] }
#         errors   { features = ["engine.orchestrator.exploration.query_errors"] }
#         label    { features = ["engine.orchestrator.exploration.query_label"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: The query of the feature tree (spec/46-feature-tree-stage-2,
         section 2): the hits of every step and filter on singletons, on
         instances of generic features and on details.

CHOICES: steps, filters, details, errors, label;

steps     a name, '*', '**' (the empty chain included), '+G', 'name+G',
          '**+G', a glob inside a name; anchored at the top where the
          query begins with a name, at any depth where it begins with
          '+G' or '**'.
filters   the state words on leaves and aggregates (the folded state),
          'key==' with a key above, comparisons on the three types, AND,
          OR, NOT and brackets, two filters on one step, a quoted value,
          blanks around an operator; a retired feature a hit only where
          'retired' is asked.
details   ':label', ':*', details reached by '**', a detail's own row.
errors    each refusal by name: '=' for '==', an unknown axis, an unknown
          generic feature, an order on an enumeration, no number, a plain
          id that names nothing (the nearest id); an empty answer is no
          refusal.
label     the label grammar takes 'f/<query>' as one token, filters with
          blanks and brackets included; 'f/+G' alone refused.
______________________________________________________________________________
"""
import os
import shutil
import sys
import tempfile

import config                                                    # noqa F401
from   config import HwutRunner                                  # noqa F401,E402

from hwut.engine.orchestrator.exploration.feature_tree \
    import read_tree                                               # noqa E402
from hwut.engine.orchestrator.exploration.feature_query \
    import parse_query, hit_tuple, QueryError                      # noqa E402
from hwut.engine.orchestrator.exploration.feature_view \
    import CState, IMPLEMENTED, OPEN, OK, FAIL, UNTESTED           # noqa E402

_ROOT_LIST = []
F = "FEATURES/"
G = "FEATURES/GENERIC_FEATURES/"

FILE_DB = {
    G + "compare/this.txt":                "Comparison.\n",
    G + "compare/exact.txt":               "Exact.\n\n[x] Bytes.\n",
    G + "cover/this.txt":                  "Cover.\n",
    G + "cover/compare/this-is-compare.txt": "",
    G + "cover/run.txt":                   "Runs.\n",
    F + "demo/this.txt":                   "Demo. #ports\n",
    F + "demo/rust/this-is-cover.txt":     "Rust.\n",
    F + "demo/rust/run-in-this.txt":       "Rust runs.\n",
    F + "demo/py/this-is-cover.txt":       "Python.\n",
    F + "demo/py/bench.txt":               "Bench. #slow\n",
    F + "game/this.txt":                   "The game.\n",
    F + "game/lives.txt":                  "Lives.\n",
    F + "game/physics/this.txt":           "Physics.\n",
    F + "game/physics/thrust.txt":         "Thrust.\n\n[timestep] Scales.\n"
                                           "[cap] Capped.\n",
    F + "ATTRIBUTES.conf":
        'feature_attributes {\n'
        '    review   { values = ["open", "reviewed", "approved"]'
        '  default = "open" }\n'
        '    progress { number = { start = 0  end = 100 }  default = 0 }\n'
        '    approver { pattern = "[a-z ]*"  default = "" }\n'
        '}\n',
    F + "MATRIX.csv":
        "feature ; review ; progress ; approver\n"
        "demo.rust.compare.exact ; approved ; 100 ; fr\n"
        "demo.py.compare.exact ; reviewed ; 60 ;\n"
        "game.physics.thrust ; approved ; 70 ; anna\n"
        "game.physics.thrust:cap ; reviewed ; ;\n"
        "game.lives ; ; 20 ;\n",
    "RETIRED_FEATURES/game/old.txt":       "Once.\n",
}

#  THE STATES the runs would give: leaves linked, the rest folded by hand
#  as feature_view folds them.
_LEAF_DB = {
    "demo.rust.compare.exact": (IMPLEMENTED, OK),
    "demo.rust.compare.exact:x": (IMPLEMENTED, OK),
    "demo.rust.run":           (IMPLEMENTED, FAIL),
    "demo.py.compare.exact":   (IMPLEMENTED, OK),
    "demo.py.compare.exact:x": (OPEN, UNTESTED),
    "demo.py.run":             (IMPLEMENTED, OK),
    "demo.py.bench":           (OPEN, UNTESTED),
    "game.lives":              (IMPLEMENTED, OK),
    "game.physics.thrust:timestep": (IMPLEMENTED, OK),
    "game.physics.thrust:cap": (IMPLEMENTED, OK),
}


def tree():
    """RETURN: CTree, the tree of FILE_DB, read."""
    root = tempfile.mkdtemp(prefix="hwut-feature-query-")
    _ROOT_LIST.append(root)
    for path, text in sorted(FILE_DB.items()):
        full = os.path.join(root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as handle:
            handle.write(text)
    return read_tree(root)


def state_db_of(found):
    """RETURN: dict, id -> CState: the leaves of _LEAF_DB, every other
    feature folded from below."""
    from hwut.engine.orchestrator.exploration.feature_view \
        import feature_state
    result = {}

    def state(feature_id):
        child_list = [state(each) for each in found.children_of(feature_id)]
        if feature_id in _LEAF_DB:
            result[feature_id] = CState(*_LEAF_DB[feature_id])
        else:
            result[feature_id] = feature_state((), tuple(child_list))
        return result[feature_id]

    for each in found.root_tuple: state(each)
    return result


def ask(found, text_list, state_db=None):
    """RETURN: None. Prints each query with its hits, or its refusal."""
    for text in text_list:
        try:
            hit = hit_tuple(parse_query(text), found,
                            state_db.get if state_db else None)
            print("%-44s %s" % (text, " ".join(hit) if hit else "(none)"))
        except QueryError as error:
            print("%-44s REFUSED: %s" % (text, error))


def steps():
    """RETURN: None. Steps and anchoring."""
    found = tree()
    ask(found, ["game", "game.*", "game.**", "*", "game.physics.thrust",
                "demo.*.run", "+cover", "**+cover", "demo.rust+cover",
                "demo.py+compare", "**.compare+compare",
                "+cover.compare.exact", "+compare", "lives", "**.lives",
                "game.l*", "demo.?y", "demo.**.exact"])


def filters():
    """RETURN: None. Filters, on leaves and on aggregates."""
    found = tree()
    state_db = state_db_of(found)
    ask(found, ["**[implemented]", "**[open]", "**[fail]", "**[untested]",
                "demo.*[ok]", "demo.*[open]", "**[key==ports]",
                "**[key==slow]", "**[review==approved]",
                "**[review!=open]", "**[progress>60]",
                "**[progress >= 60 AND NOT review==approved]",
                "**[review==approved OR progress<=20]",
                "**[(review==reviewed OR review==approved) AND ok]",
                "**[review==approved][implemented]",
                "**[approver==f*]", "**[approver < 'b']",
                "**[approver==\"\"]",
                "game.*[retired]", "game.*[NOT retired]", "**[retired]"],
        state_db)


def details():
    """RETURN: None. Details are features of the first grade."""
    found = tree()
    ask(found, ["game.physics.thrust:timestep", "game.physics.thrust:*",
                "**:x", "**:*", "+cover.compare.exact:x",
                "game.**[review==reviewed]", "game.physics.thrust:none"])


def errors():
    """RETURN: None. The refusals, each by name."""
    found = tree()
    ask(found, ["**[review=approved]", "**[size==1]", "+cvoer",
                "**[review<approved]", "**[review==done]",
                "**[progress>abc]", "**[progress==6*]", "**[opne]",
                "game.lifes", "game.lifes.**", "game.**[review==approved",
                "game..x", "game.ph-ysics", "**[implemented]"])


def label():
    """RETURN: None. 'f/<query>' in the label grammar."""
    from hwut.engine.orchestrator.plan.label import (parse_expression,
                                                     LabelExprError)
    for text in ("f/game.**",
                 "f/**[review==approved AND NOT implemented] OR nightly",
                 "f/demo.*[progress >= 60] AND (meta, f/+cover.run)",
                 "f/+cover", "f/**+cover", "f/game[review=approved]",
                 "f/"):
        try:
            print("%-55s %s" % (text, parse_expression(text)))
        except LabelExprError as error:
            print("%-55s REFUSED: %s" % (text, error))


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
        title      = "The query of the feature tree: steps, filters, "
                     "anchoring",
        choice_map = {each.__name__: _cleaned(each)
                      for each in (steps, filters, details, errors, label)},
    ).run()
