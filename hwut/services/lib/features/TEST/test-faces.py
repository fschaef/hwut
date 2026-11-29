#! /usr/bin/env python3
#
# @hwut {
#     title      = "hwut.features.init, tree, find, set, rename, retire on scratch trees"
#     choices {
#         init     { features = ["services.lib.features.init_writes"] }
#         tree     { features = ["services.lib.features.tree_prints"] }
#         bubbles  { features = ["services.lib.features.forest_spans_bubbles"] }
#         generic  { features = ["services.lib.features.tree_prints"] }
#         find     { features = ["services.lib.features.find_prints", "services.lib.features.shorthand_calls"] }
#         edit     { features = ["services.lib.features.set_writes", "services.lib.features.rename_rewrites", "services.lib.features.retire_withdraws"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE FEATURE FACES that begin, print, ask and edit the tree, each
         called as a person calls it, on a scratch tree.

CHOICES: init, tree, bubbles, generic, find, edit;

init      FEATURES/, GENERIC_FEATURES/, RETIRED_FEATURES/ and the two files
          written, each file with its comment; refused where FEATURES/
          stands, where no 'HWUT_ROOT/setup.conf' stands, and for a word it
          does not take.

tree      the tree with titles, sorted by name, children indented, details
          as '<id>:<label>'; '--doc' with the texts; '--list' one id per
          line, sorted; a subtree; an id that stands nowhere, refused with
          'did you mean', and with the new id where the migration's table
          knows the old one; a word it does not take; a tree with faults,
          FAULT, every fault named.

bubbles   a 'HWUT_ROOT/setup.conf' below the root is another project
          (intend/45 R-1, R-3): inside one without FEATURES/ the face
          refuses, naming 'hwut.features.init'; one with its own tree
          answers for itself.

generic   collapsed by default: a deriving feature one line, '(+)', its
          generic behind, its overrides and own features below; '--expand'
          every member; a query that reaches inside a generic feature
          expands that far, '<id>.**' expands; '--doc' with the promise of
          an override; '--generic' the generic features with their bases
          and members; '--list' the implementation ids.

find      'hwut.features.find': hits sorted, '--count' per top-level
          feature, several queries a union, an empty answer exit 0, a
          plain id that names nothing refused, no query refused with the
          word on quoting; 'hwut.features.tree <query>'; the shorthand
          faces: '--help' prints their one call, a missing word refused.
edit      'hwut.features.set' with '--dry-run', then written; a refused
          value; 'hwut.features.rename --dry-run' naming every file and
          line, then done -- the header link, the application's link in
          'hwut.conf', PUBLISHED.csv following; 'hwut.features.retire
          --because=...' of a detail and of a feature.
______________________________________________________________________________
"""
import os
import sys

import config                                                    # noqa F401
from   config import HwutRunner                                  # noqa F401,E402

import _fixture as fx                                            # noqa E402
from hwut.services.lib.features import (init, tree, rename, retire, find,
                                        set as set_face, compare, proof,
                                        open as open_face)          # noqa E402


def run_init():
    """RETURN: None. 'hwut.features.init'."""
    root = fx.tree()
    fx.call("hwut.features.init", init, [], root)
    for here, dir_list, file_list in sorted(os.walk(
            os.path.join(root, "HWUT_ROOT"))):
        dir_list.sort()
        relative = os.path.relpath(here, root)
        print("    %s/" % relative)
        for name in sorted(file_list):
            if name == "setup.conf": continue
            fx.shown(root, os.path.join(relative, name))
    fx.call("again: FEATURES/ stands", init, [], root)
    fx.call("a word it does not take", init, ["gw"], root)
    fx.call("no HWUT_ROOT/setup.conf", init, [], "/")


def run_tree():
    """RETURN: None. 'hwut.features.tree'."""
    root = fx.gateway()
    fx.write(root, "HWUT_ROOT/feature-old-to-new.csv",
             "keep-order ; gateway.forwarding.keep_order\n")
    fx.call("hwut.features.tree", tree, [], root)
    fx.call("--doc", tree, ["--doc"], root)
    fx.call("--list", tree, ["--list"], root)
    fx.call("a subtree", tree, ["gateway.forwarding"], root)
    fx.call("a subtree, --list", tree, ["gateway.forwarding", "--list"],
            root)
    fx.call("an id that stands nowhere", tree, ["gateway.forwardng"], root)
    fx.call("an old id", tree, ["keep-order"], root)
    fx.call("a word it does not take", tree, ["-b"], root)
    fx.write(root, "HWUT_ROOT/FEATURES/gateway/bad-name.txt", "\n")
    fx.write(root, "HWUT_ROOT/FEATURES/PUBLISHED.csv", "nobody ; X\n")
    fx.call("a tree with faults", tree, [], root)


def run_bubbles():
    """RETURN: None. The tree and the bubbles below its root."""
    root = fx.gateway()
    fx.write(root, "inner/HWUT_ROOT/setup.conf", "hwut {\n}\n")
    fx.write(root, "own/HWUT_ROOT/setup.conf", "hwut {\n}\n")
    fx.write(root, "own/HWUT_ROOT/FEATURES/show/this.txt", "The showcase.\n")
    fx.write(root, "own/HWUT_ROOT/FEATURES/show/case.txt", "A case.\n")
    fx.call("from the top", tree, [], root)
    fx.call("inside the bubble without a tree", tree, [],
            os.path.join(root, "inner"))
    fx.call("inside the bubble with one", tree, [],
            os.path.join(root, "own"))


GENERIC_DB = {
    "HWUT_ROOT/FEATURES/GENERIC_FEATURES/port/this.txt":
        "What every port does.\n",
    "HWUT_ROOT/FEATURES/GENERIC_FEATURES/port/receive.txt":
        "A frame is received.\n[slot] in its slot\n",
    "HWUT_ROOT/FEATURES/GENERIC_FEATURES/port/send.txt": "A frame is sent.\n",
    "HWUT_ROOT/FEATURES/GENERIC_FEATURES/port/errors/this-is-errors.txt":
        "Its errors.\n",
    "HWUT_ROOT/FEATURES/GENERIC_FEATURES/errors/this.txt": "Bus errors.\n",
    "HWUT_ROOT/FEATURES/GENERIC_FEATURES/errors/bus_off.txt": "Bus off.\n",
    "HWUT_ROOT/FEATURES/GENERIC_FEATURES/errors/overrun.txt": "Overrun.\n",
    "HWUT_ROOT/FEATURES/GENERIC_FEATURES/fast/this.txt": "A fast port.\n",
    "HWUT_ROOT/FEATURES/GENERIC_FEATURES/fast/this-is-port.txt": "\n",
    "HWUT_ROOT/FEATURES/GENERIC_FEATURES/fast/burst.txt": "Bursts.\n",
    "HWUT_ROOT/FEATURES/gateway/this.txt": "The gateway.\n",
    "HWUT_ROOT/FEATURES/gateway/port/this-is-port.txt": "The CAN port, 'port' by the name rule.\n",
    "HWUT_ROOT/FEATURES/gateway/most/this-is-fast.txt": "The MOST port.\n",
    "HWUT_ROOT/FEATURES/gateway/most/receive-in-this.txt":
        "A MOST frame is received.\n[slot] in its MOST slot\n",
    "HWUT_ROOT/FEATURES/gateway/most/ring.txt": "The ring closes.\n",
}


def run_generic():
    """RETURN: None. Two ports deriving from one generic feature."""
    root = fx.tree(GENERIC_DB)
    fx.call("hwut.features.tree", tree, [], root)
    fx.call("--expand", tree, ["--expand"], root)
    fx.call("a member reached: expanded that far", tree,
            ["gateway.most.receive"], root)
    fx.call("'.**': expanded", tree, ["gateway.port.**"], root)
    fx.call("--doc, an override with its promise", tree,
            ["gateway.most.receive", "--doc"], root)
    fx.call("--generic", tree, ["--generic"], root)
    fx.call("--list", tree, ["--list"], root)


AXES = ('feature_attributes {\n'
        '    review { values = ["open", "reviewed", "approved"]'
        '  default = "open" }\n'
        '}\n')


def run_find():
    """RETURN: None. 'hwut.features.find', a query to the tree, the
    shorthand faces."""
    root = fx.gateway()
    fx.write(root, "HWUT_ROOT/FEATURES/ATTRIBUTES.conf", AXES)
    fx.write(root, "HWUT_ROOT/FEATURES/MATRIX.csv",
             "feature ; review\ngateway.forwarding.fwd ; approved\n")
    fx.call("gateway.**", find, ["gateway.**"], root)
    fx.call("--count", find, ["**", "--count"], root)
    fx.call("two queries, a union", find,
            ["**[review==approved]", "**:*"], root)
    fx.call("a query that finds none", find, ["gateway.*[review==reviewed]"],
            root)
    fx.call("a plain id that names nothing", find, ["gateway.forwardng"],
            root)
    fx.call("no query", find, [], root)
    fx.call("a filter that does not fit", find, ["**[review>open]"], root)
    fx.call("hwut.features.tree <query>", tree, ["**[review==approved]"],
            root)
    fx.call("hwut.features.compare --help", compare, ["--help"], root)
    fx.call("hwut.features.proof, no word", proof, [], root)
    fx.call("hwut.features.open gateway", open_face, ["gateway"], root)


def run_edit():
    """RETURN: None. 'set', 'rename', 'retire' as a person calls them."""
    root = fx.gateway()
    fx.write(root, "HWUT_ROOT/FEATURES/ATTRIBUTES.conf", AXES)
    fx.call("set --dry-run", set_face,
            ["gateway.forwarding.*", "review=reviewed", "--dry-run"], root)
    fx.shown(root, "HWUT_ROOT/FEATURES/MATRIX.csv")
    fx.call("set", set_face, ["gateway.forwarding.*", "review=reviewed"],
            root)
    fx.shown(root, "HWUT_ROOT/FEATURES/MATRIX.csv")
    fx.call("set, a refused value", set_face,
            ["gateway", "review=done"], root)
    fx.call("set, no assignment", set_face, ["gateway"], root)
    fx.call("rename --dry-run", rename,
            ["gateway.forwarding.keep_order", "gateway.forwarding.order",
             "--dry-run"], root)
    fx.call("rename", rename,
            ["gateway.forwarding.keep_order", "gateway.forwarding.order"],
            root)
    fx.shown(root, "gw/TEST/hwut.conf")
    with open(os.path.join(root, "gw/TEST/test-fwd.sh")) as handle:
        print("    [gw/TEST/test-fwd.sh]")
        print("".join("    | " + line for line in handle if "features" in line),
              end="")
    fx.shown(root, "HWUT_ROOT/FEATURES/PUBLISHED.csv")
    fx.call("rename, the new id stands", rename,
            ["gateway.forwarding.fwd", "gateway"], root)
    fx.call("retire a detail", retire,
            ["gateway.forwarding.order:bus", "--because=one bus only"], root)
    fx.call("retire a feature", retire, ["gateway.forwarding.fwd"], root)
    fx.shown(root, "HWUT_ROOT/RETIRED_FEATURES/gateway/forwarding/fwd.txt")
    fx.shown(root, "HWUT_ROOT/FEATURES/MATRIX.csv")
    fx.call("retire, no id", retire, [], root)


if __name__ == "__main__":
    try:
        HwutRunner(
            argv       = sys.argv,
            title      = "hwut.features.init, tree, find, set, rename, "
                         "retire on scratch trees",
            choice_map = {"init": run_init, "tree": run_tree,
                          "bubbles": run_bubbles, "generic": run_generic,
                          "find": run_find, "edit": run_edit},
        ).run()
    finally:
        fx.removed()
