#! /usr/bin/env python3
#
# @hwut {
#     title      = "Editing the feature tree: set, rename, retire, sanitize"
#     choices {
#         set       { features = ["engine.orchestrator.exploration.edit_set"] }
#         rename    { features = ["engine.orchestrator.exploration.edit_rename"] }
#         generic   { features = ["engine.orchestrator.exploration.edit_rename_generic"] }
#         retire    { features = ["engine.orchestrator.exploration.edit_retire"] }
#         refused   { features = ["engine.orchestrator.exploration.edit_refused"] }
#         sanitize  { features = ["engine.orchestrator.exploration.edit_sanitize"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: What a plain file operation cannot do in one step
         (spec/46-feature-tree-stage-2, 3.1 - 3.3, 5): planned whole,
         checked, then done.

CHOICES: set, rename, generic, retire, refused, sanitize;

set       a query of three hits; the rows sorted, a row of defaults only
          dropped, '<axis>=' the default back; a feature added afterwards
          has no row.
rename    a singleton, a prefix with a 'names' entry, a detail: the links
          (written out and through '$p'), MATRIX.csv, PUBLISHED.csv (the
          published id stays), '[[id]]', a stored query of labels.txt.
generic   a generic feature '+G' (its directory, 'this-is-G.txt', the
          members named after it) and a member '+G.m' (its file, every
          'm-in-this.txt'), MATRIX.csv following.
retire    a feature with its details, a detail, a member of a generic
          feature in every instance: the rows and the published lines go,
          the published id and the reason appended to the retired text.
refused   a refused value writes nothing; a new id that stands; a member
          renamed through an instance; a tree that would not be read: no
          file touched.
sanitize  a move by hand (paired by file name), a detail deleted, a row
          naming nothing, a new link below a feature that stands: the
          proposals, then each applied.
______________________________________________________________________________
"""
import os
import subprocess
import sys

import config                                                    # noqa F401
from   config import HwutRunner                                  # noqa F401,E402

import _feature_tree                                             # noqa E402
from hwut.engine.orchestrator.exploration.feature_tree \
    import read_tree                                               # noqa E402
from hwut.engine.orchestrator.exploration.feature_edit \
    import (set_planned, rename_planned, retire_planned, plan_done,
            follow_planned, matrix_forget_planned,
            gone_detail_retired_planned, EditRefused)              # noqa E402
from hwut.engine.orchestrator.exploration.feature_query \
    import parse_query, hit_tuple                                  # noqa E402

F = "FEATURES/"
G = "FEATURES/GENERIC_FEATURES/"

AXES = ('feature_attributes {\n'
        '    review   { values = ["open", "reviewed", "approved"]'
        '  default = "open" }\n'
        '    progress { number = { start = 0  end = 100  step = 10 }'
        '  default = 0 }\n'
        '}\n')

FILE_DB = dict(_feature_tree.FEATURE_DB, **{
    F + "ATTRIBUTES.conf": AXES,
    F + "MATRIX.csv": "feature ; review ; progress\n"
                      "# reviewed in the sprint review\n"
                      "gateway.forwarding.fwd ; reviewed ; 50\n"
                      "lonely ; approved ;\n",
    F + "PUBLISHED.csv": "gateway.forwarding.fwd ; GW-1\n"
                         "gateway.forwarding.fwd:first ; GW-1.1\n",
    F + "gateway/forwarding/fwd.txt": "A frame is forwarded, as "
                                      "[[gateway.buses.decode]] reads "
                                      "it.\n\n[first] First.\n"
                                      "[second] Second.\n",
    "labels.txt": "#___\n[derived]\n"
                  "fwd = f/gateway.forwarding.fwd OR f/gateway.forwarding.**\n"})

TEST_DB = dict(_feature_tree.TEST_DB, **{
    "gw/TEST/test-names.sh": ['features = ["$p.fwd", "$p.fwd:first", '
                              '"$p.keeporder"]']})

GENERIC_DB = {
    G + "compare/this.txt":                  "Comparison.\n",
    G + "compare/exact.txt":                 "Exact.\n\n[x] Bytes.\n",
    G + "cover/this.txt":                    "Cover.\n",
    G + "cover/compare/this-is-compare.txt": "",
    G + "cover/run.txt":                     "Runs.\n",
    F + "demo/this.txt":                     "Demo.\n",
    F + "demo/rust/this-is-cover.txt":       "Rust.\n",
    F + "demo/rust/run-in-this.txt":         "Rust runs. See [[+cover.run]].\n",
    F + "demo/py/this-is-cover.txt":         "Python.\n",
    F + "ATTRIBUTES.conf":                   AXES,
    F + "MATRIX.csv":                        "feature ; review\n"
                                             "demo.rust.compare.exact ; approved\n"
                                             "demo.py.run ; reviewed\n",
    F + "PUBLISHED.csv":                     "demo.py.run ; PY-RUN\n",
}


def gateway(file_db=None, test_db=None):
    """RETURN: str, the root of a gateway tree with 'names' below 'gw/'."""
    root = _feature_tree.tree(file_db or FILE_DB, test_db or TEST_DB,
                              _feature_tree.VERDICT_DB)
    _feature_tree.write(root, "gw/TEST/hwut.conf",
                        'hwut {\n    features { names = { p = '
                        '"gateway.forwarding" } }\n}\n')
    return root


def show_plan(plan, done_f=True):
    """RETURN: None. The plan's lines, its changes and moves; done where
    'done_f'."""
    for line in plan.line_list: print(line)
    for line in plan.change_list: print("    " + line)
    for source, target in plan.move_list:
        print("    move %s -> %s" % (source, target))
    if done_f:
        for line in plan_done(plan): print("    " + line)


def tree_of(root):
    """RETURN: CTree, the tree of 'root' read."""
    return read_tree(os.path.join(root, "HWUT_ROOT"))


def cat(root, *path_list):
    """RETURN: None. Prints the files, each headed by its path."""
    for path in path_list:
        print("--- %s" % path)
        try:
            with open(os.path.join(root, path), encoding="utf-8") as handle:
                print(handle.read().rstrip("\n"))
        except OSError:
            print("(does not stand)")


def listed(root, path):
    """RETURN: None. Prints every file below 'root/path', sorted."""
    base = os.path.join(root, path)
    for here, dir_list, file_list in sorted(os.walk(base)):
        dir_list.sort()
        for name in sorted(file_list):
            print("    " + os.path.relpath(os.path.join(here, name), root))


def set_():
    """RETURN: None. 'set' on a query of three hits."""
    root  = gateway()
    found = tree_of(root)
    hits  = hit_tuple(parse_query("gateway.forwarding.*[NOT key==none]"), found) + ("lonely",)
    print("hits:", " ".join(hits))
    show_plan(set_planned(found, hits, [("review", "approved"),
                                        ("progress", "")]))
    cat(root, "HWUT_ROOT/FEATURES/MATRIX.csv")
    print("-- a feature added afterwards has no row")
    _feature_tree.write(root, "HWUT_ROOT/FEATURES/gateway/forwarding/new.txt",
                        "New.\n")
    found = tree_of(root)
    print("new:", found.matrix.row_db.get("gateway.forwarding.new"))
    print("-- the default back drops a row of defaults only")
    show_plan(set_planned(found, ("lonely",), [("review", "")]))
    cat(root, "HWUT_ROOT/FEATURES/MATRIX.csv")


def rename():
    """RETURN: None. A singleton, a prefix with 'names', a detail."""
    root = gateway()
    print("== a singleton moved to another parent")
    show_plan(rename_planned(tree_of(root), "gateway.forwarding.fwd",
                             "gateway.buses.fwd"), done_f=False)
    print("== a prefix: the 'names' entry follows")
    show_plan(rename_planned(tree_of(root), "gateway.forwarding",
                             "gateway.relay"))
    cat(root, "gw/TEST/hwut.conf", "gw/TEST/test-names.sh",
        "gw/TEST/test-fwd.sh", "HWUT_ROOT/FEATURES/MATRIX.csv",
        "HWUT_ROOT/FEATURES/PUBLISHED.csv", "HWUT_ROOT/labels.txt")
    print("== a detail: its label, and the links naming it")
    show_plan(rename_planned(tree_of(root), "gateway.relay.fwd:first",
                             "gateway.relay.fwd:one"))
    cat(root, "HWUT_ROOT/FEATURES/gateway/relay/fwd.txt",
        "gw/TEST/test-names.sh", "HWUT_ROOT/FEATURES/PUBLISHED.csv")
    print("== the tree after it")
    print(" ".join(sorted(tree_of(root).entry_db)))


def generic():
    """RETURN: None. A generic feature, and a member of one."""
    test_db = {"d/TEST/test-a.sh": ['features = ["$p.compare.exact", '
                                    '"demo.py.run", "demo.py.compare.exact:x"]']}
    root = _feature_tree.tree(GENERIC_DB, test_db)
    _feature_tree.write(root, "d/TEST/hwut.conf",
                        'hwut {\n    features { names = { p = "demo.rust" } }\n}\n')
    print("== +compare -> +cmp")
    show_plan(rename_planned(tree_of(root), "+compare", "+cmp"))
    listed(root, "HWUT_ROOT/FEATURES")
    cat(root, "d/TEST/test-a.sh", "HWUT_ROOT/FEATURES/MATRIX.csv")
    print("== +cover.run -> +cover.go")
    show_plan(rename_planned(tree_of(root), "+cover.run", "+cover.go"))
    cat(root, "d/TEST/test-a.sh", "HWUT_ROOT/FEATURES/MATRIX.csv",
        "HWUT_ROOT/FEATURES/PUBLISHED.csv",
        "HWUT_ROOT/FEATURES/demo/rust/go-in-this.txt")
    print(" ".join(sorted(tree_of(root).entry_db)))


def retire():
    """RETURN: None. A feature, a detail, a member of a generic feature."""
    root = gateway()
    print("== a detail")
    show_plan(retire_planned(tree_of(root), "gateway.forwarding.fwd:second",
                             "merged into first"))
    cat(root, "HWUT_ROOT/FEATURES/gateway/forwarding/fwd.txt",
        "HWUT_ROOT/RETIRED_FEATURES/gateway/forwarding/fwd.txt")
    print("== a feature with its details")
    show_plan(retire_planned(tree_of(root), "gateway.forwarding.fwd",
                             "the bus forwards"))
    cat(root, "HWUT_ROOT/RETIRED_FEATURES/gateway/forwarding/fwd.txt",
        "HWUT_ROOT/FEATURES/MATRIX.csv", "HWUT_ROOT/FEATURES/PUBLISHED.csv")
    found = tree_of(root)
    print("retired:", " ".join(sorted(found.retired_set)))
    print("== a member of a generic feature: every instance")
    root = _feature_tree.tree(GENERIC_DB)
    show_plan(retire_planned(tree_of(root), "+cover.run"))
    found = tree_of(root)
    print("retired:", " ".join(sorted(found.retired_set)))
    listed(root, "HWUT_ROOT/RETIRED_FEATURES")


def refused():
    """RETURN: None. Refusals; nothing is touched."""
    root  = gateway()
    found = tree_of(root)
    before = _snapshot(root)
    for name, plan_of in (
        ("a value the axis refuses",
         lambda: set_planned(found, ("lonely", "gateway"),
                             [("review", "done")])),
        ("an unknown axis",
         lambda: set_planned(found, ("lonely",), [("reveiw", "open")])),
        ("a new id that stands",
         lambda: rename_planned(found, "lonely", "gateway")),
        ("a new id below the old",
         lambda: rename_planned(found, "gateway", "gateway.x")),
        ("an id that names nothing",
         lambda: rename_planned(found, "gateway.forwardng", "x")),
        ("a retired id",
         lambda: rename_planned(found, "old", "older")),
        ("a detail moved to another feature",
         lambda: rename_planned(found, "gateway.forwarding.fwd:first",
                                "lonely:first")),
        ("a label that stands",
         lambda: rename_planned(found, "gateway.forwarding.fwd:first",
                                "gateway.forwarding.fwd:second")),
        ("retired already",
         lambda: retire_planned(found, "old")),
        ("a name that is no id",
         lambda: rename_planned(found, "lonely", "lone-ly"))):
        try:
            plan_of()
            print("%-34s NOT REFUSED" % name)
        except EditRefused as error:
            print("%-34s REFUSED: %s" % (name, error))
    root2 = _feature_tree.tree(GENERIC_DB)
    for old, new in (("demo.rust.run", "demo.rust.go"),
                     ("+cover", "+compare"), ("+cover.run", "+other.run")):
        try:
            rename_planned(tree_of(root2), old, new)
        except EditRefused as error:
            print("%-34s REFUSED: %s" % (old, error))
    print("untouched:", before == _snapshot(root))


def _snapshot(root):
    """RETURN: dict, path -> text of every file below 'root'."""
    result = {}
    for here, _, file_list in os.walk(root):
        for name in file_list:
            path = os.path.join(here, name)
            with open(path, "rb") as handle:
                result[path] = handle.read()
    return result


def sanitize():
    """RETURN: None. What a hand edit leaves behind, proposed and
    applied."""
    from hwut.engine.orchestrator.exploration.feature_sanitize \
        import proposal_list
    root = gateway(test_db=dict(TEST_DB, **{
        "gw/TEST/test-new.sh": ['features = ["gateway.forwarding.reorder", '
                                '"gateway.forwarding.fwd:second"]']}))
    subprocess.run("cd %s && git init -q . && git add -A && git -c "
                   "user.email=h@w -c user.name=hwut commit -qm one" % root,
                   shell=True, check=True)
    base = os.path.join(root, "HWUT_ROOT", "FEATURES", "gateway")
    os.makedirs(os.path.join(base, "relay"))
    os.rename(os.path.join(base, "forwarding", "fwd.txt"),
              os.path.join(base, "relay", "fwd.txt"))
    _feature_tree.write(root, "HWUT_ROOT/FEATURES/gateway/relay/this.txt",
                        "Relay.\n")
    _feature_tree.write(root, "HWUT_ROOT/FEATURES/gateway/relay/fwd.txt",
                        "A frame is forwarded.\n\n[first] First.\n")
    _feature_tree.write(root, "HWUT_ROOT/FEATURES/MATRIX.csv",
                        "feature ; review\nlonely ; approved\n"
                        "gateway.gone ; reviewed\n"
                        "gateway.forwarding.fwd ; reviewed\n")
    found, note_list = proposal_list(root)
    for each in found:
        print("%s%s %s%s" % ("# " if each.commented_f else "", each.verb,
                             " ".join(each.word_tuple),
                             "  # " + each.note if each.note else ""))
    for each in note_list: print("NOTE:", each)
    print("== applied")
    tree = read_tree(os.path.join(root, "HWUT_ROOT"), [])
    show_plan(follow_planned(tree, "gateway.forwarding.fwd",
                             "gateway.relay.fwd"))
    tree = read_tree(os.path.join(root, "HWUT_ROOT"), [])
    show_plan(matrix_forget_planned(tree, "gateway.gone"))
    tree = read_tree(os.path.join(root, "HWUT_ROOT"), [])
    show_plan(gone_detail_retired_planned(tree, "gateway.relay.fwd:second"))
    cat(root, "gw/TEST/test-names.sh", "gw/TEST/test-new.sh",
        "HWUT_ROOT/FEATURES/MATRIX.csv", "HWUT_ROOT/FEATURES/PUBLISHED.csv",
        "HWUT_ROOT/RETIRED_FEATURES/gateway/relay/fwd.txt")
    found, note_list = proposal_list(root)
    print("== proposed afterwards")
    for each in found:
        print("%s%s %s" % ("# " if each.commented_f else "", each.verb,
                           " ".join(each.word_tuple)))


def _masked(function):
    """RETURN: function, 'function' with every scratch root written
    '<root>', the trees removed after it."""
    def run():
        import io
        from contextlib import redirect_stdout
        buffer = io.StringIO()
        try:
            with redirect_stdout(buffer):
                function()
        finally:
            print(_feature_tree.masked(buffer.getvalue()), end="")
            _feature_tree.removed()
    return run


if __name__ == "__main__":
    HwutRunner(
        argv       = sys.argv,
        title      = "Editing the feature tree: set, rename, retire, "
                     "sanitize",
        choice_map = {"set":      _masked(set_),
                      "rename":   _masked(rename),
                      "generic":  _masked(generic),
                      "retire":   _masked(retire),
                      "refused":  _masked(refused),
                      "sanitize": _masked(sanitize)},
    ).run()
