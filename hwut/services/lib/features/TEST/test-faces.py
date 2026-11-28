#! /usr/bin/env python3
#
# @hwut {
#     title      = "hwut.features.init, tree, rename and retire on scratch trees"
#     choices {
#         init     { features = ["services.lib.features.init_writes"] }
#         tree     { features = ["services.lib.features.tree_prints"] }
#         bubbles  { features = ["services.lib.features.forest_spans_bubbles"] }
#         generic  { features = ["services.lib.features.tree_prints"] }
#         stage    { features = ["services.lib.features.stage_refused"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE FEATURE FACES that begin and print the tree, and those stage 2
         brings back (spec/46 7.1, 7.2, 7.4), each called as a person calls
         it, on a scratch tree.

CHOICES: init, tree, bubbles, generic, stage;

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

stage     'hwut.features.rename' and 'hwut.features.retire' refused until
          stage 2, each naming the way by hand: the move, then
          'hwut.features.report'; retiring is a move into
          RETIRED_FEATURES/, a link to a retired feature no error.
______________________________________________________________________________
"""
import os
import sys

import config                                                    # noqa F401
from   config import HwutRunner                                  # noqa F401,E402

import _fixture as fx                                            # noqa E402
from hwut.services.lib.features import init, tree, rename, retire  # noqa E402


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


def run_stage():
    """RETURN: None. The faces stage 2 brings back."""
    root = fx.gateway()
    fx.call("hwut.features.rename", rename,
            ["gateway.forwarding.fwd", "gateway.forwarding.forward"], root)
    fx.call("hwut.features.retire", retire, ["gateway.forwarding.fwd"], root)
    fx.call("hwut.features.retire, no id", retire, [], root)


if __name__ == "__main__":
    try:
        HwutRunner(
            argv       = sys.argv,
            title      = "hwut.features.init, tree, rename and retire on "
                         "scratch trees",
            choice_map = {"init": run_init, "tree": run_tree,
                          "bubbles": run_bubbles, "generic": run_generic,
                          "stage": run_stage},
        ).run()
    finally:
        fx.removed()
