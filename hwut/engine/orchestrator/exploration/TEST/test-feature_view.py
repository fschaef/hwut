#! /usr/bin/env python3
#
# @hwut {
#     title      = "The view of the features: the tree joined with the links"
#     choices {
#         states  { features = ["engine.orchestrator.exploration.view_states_fold"] }
#         cut     { features = ["engine.orchestrator.exploration.view_cut_by_id"] }
#         label   { features = ["engine.orchestrator.exploration.feature_label_runs"] }
#         refused { features = ["engine.orchestrator.exploration.view_refused_named"] }
#         removal { features = ["engine.orchestrator.exploration.removal_names_unproven"] }
#         generic { features = ["engine.orchestrator.exploration.view_states_fold", "engine.orchestrator.exploration.feature_label_runs"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'feature_view': 'HWUT_ROOT/FEATURES/' joined with the links of the
         tree's test runs (spec/46 sections 4, 5).

CHOICES: states, cut, label, refused, removal, generic;

states   every feature folds its own runs and its children's: a feature
         with runs and children, one with children only, one with neither
         (OPEN untested), the worst verdict; the counts of the childless;
         the retired; the links outside (no implementation id, with 'did
         you mean'; a definition; an unknown '$name') -- a retired link is
         none of them; the published ids; asked below the top, the same
         view, its paths written from there.

cut      the view kept to the subtree of an id, the ids above it as
         headers, folded and counted anew; two ids a union.

label    'f/<id>': the runs of the feature and of every feature below it;
         a retired id refused; an unknown one refused with 'did you mean',
         with the new id where the migration's table knows the old one,
         or -- not strict -- no run; a definition refused; no tree,
         refused.

refused  no FEATURES/ ('=> hwut.features.init'); a forest of before;
         a fault of the tree stops the view, named.

removal  what a removal leaves unproven: a feature linked by what goes and
         by no other run of the tree; one linked from another directory
         too is not; an id that stands nowhere is not; one choice of a test.

generic  two ports derive from '+show': the members stand in the view and
         fold their runs like any feature, details included; '$p' through
         the ports' 'hwut.conf'; a retired member retired in every port.
         'f/' takes a glob anywhere -- 'f/*.greet', 'f/port_?', 'f/*' --
         and refuses one that matches nothing; not strict, what matches
         no feature selects nothing.
______________________________________________________________________________
"""
import os
import sys

import config                                                    # noqa F401
from   config import HwutRunner                                  # noqa F401,E402

import _feature_tree as ft                                       # noqa E402
from hwut.engine.orchestrator.exploration.feature_view \
    import (view_of, view_kept, feature_label_case_set, ViewRefused,
            forget_views, unproven_by_removal)                    # noqa E402
from hwut.engine.orchestrator.exploration.task_list \
    import SelectionError                                          # noqa E402
from hwut.services.lib.features.report \
    import view_state_text                                         # noqa E402


def _printed(view):
    """RETURN: None. Every feature of 'view', indented, with its state,
    its own runs, its counts where it has children, its published id;
    then the retired, the outside."""
    def walk(node, depth):
        print("%s%-28s %-22s runs=%i%s%s" % (
            "  " * depth, node.id, view_state_text(node.state),
            len(node.run_tuple),
            "  counts=%s" % ",".join("%s:%i" % pair for pair
                                     in sorted(node.count_db.items()))
            if node.child_tuple else "",
            "  published=%s" % node.published if node.published else ""))
        for child in node.child_tuple: walk(child, depth + 1)

    for each in view.root_tuple: walk(each, 0)
    for each in view.retired_tuple:
        print("retired   %s" % each)
    for path, test, choice, link, why in view.outside_tuple:
        print("outside   %s/%s %s '%s': %s" % (path, test, choice, link,
                                               why))
    print("count     %s" % ",".join("%s:%i" % pair for pair
                                    in sorted(view.count_db().items())))


def states():
    """RETURN: None. The view of the gateway tree, at the top and below."""
    root = ft.gateway("gateway ; GW-1\ngateway.forwarding.keeporder ; "
                      "REQ-4711\n")
    _printed(view_of(root))
    print("--- asked in bus/TEST: the same features, paths from there")
    view = view_of(os.path.join(root, "bus/TEST"))
    print(" ".join("%s/%s" % (view.run_path(run), run.test)
                   for run in view.node_of("gateway.buses.decode").run_tuple))
    print("whole view: %s" % (len(view.node_list())
                              == len(view_of(root).node_list())))


def cut():
    """RETURN: None. The view cut by ids."""
    root = ft.gateway()
    view = view_of(root)
    for id_set in ({"gateway.forwarding"},
                   {"gateway.forwarding.fwd", "gateway.buses.decode"},
                   {"lonely"}, {"gateway"}):
        print("--- %s" % ", ".join(sorted(id_set)))
        _printed(view_kept(view, id_set))


def _shown(root, name, strict_f=True):
    """RETURN: None. Prints the runs of the label 'name', or its refusal."""
    try:
        found = feature_label_case_set(root, name, strict_f)
        print("%-28s %s" % (name, " ".join(sorted(
            "%s [%s]" % (os.path.relpath(path, root), choice)
            for path, choice in found)) or "(none)"))
    except SelectionError as error:
        print("%-28s REFUSED: %s" % (name, ft.masked(str(error))))


def label():
    """RETURN: None. The runs of 'f/<id>'."""
    root = ft.gateway()
    ft.write(root, "HWUT_ROOT/feature-old-to-new.csv",
             "keep-order ; gateway.forwarding.keeporder\n")
    for name in ("f/gateway.forwarding.fwd", "f/gateway.forwarding",
                 "f/gateway", "f/gateway.buses", "f/gateway.buses.encode",
                 "f/lonely", "f/old", "f/gateway.buses.decod",
                 "f/keep-order", "f/+show"):
        _shown(root, name)
    _shown(root, "f/gateway.buses.decod", strict_f=False)
    forget_views()
    empty = ft.tree()
    try:
        feature_label_case_set(empty, "f/fwd")
    except SelectionError as error:
        print("no tree        REFUSED: %s" % ft.masked(str(error)))


def refused():
    """RETURN: None. A view that cannot be had."""
    for label, file_db in (
            ("no tree", {}),
            ("of before", {"FEATURES/a.txt": "A.\n",
                           "feature-forest.csv": "a : b\n"}),
            ("faults", {"FEATURES/a/this.txt": "A.\n",
                        "FEATURES/a/this-is-nope.txt": "\n",
                        "FEATURES/a/b-c.txt": "\n"})):
        try:
            view_of(ft.tree(file_db))
            print("%-9s viewed" % label)
        except ViewRefused as error:
            print("%-9s %s" % (label, ft.masked(str(error))))


def removal():
    """RETURN: None. The features a removal leaves without a run."""
    root = ft.gateway()
    ft.test(root, "bus/TEST/test-also.sh",
            ['features = ["gateway.forwarding.keeporder"]'])
    for directory, test, choice in (("gw/TEST", "test-fwd.sh", None),
                                    ("gw/TEST", "test-fwd.sh", "one"),
                                    ("gw/TEST", "test-order.sh", None),
                                    ("bus/TEST", "test-bus.sh", None),
                                    ("bus/TEST", "test-typo.sh", None),
                                    ("gw/TEST", "test-plain.sh", None)):
        print("%s %s %s -> %s" % (directory, test, choice, unproven_by_removal(
            os.path.join(root, directory), test, choice)))


GENERIC_DB = {
    "FEATURES/GENERIC_FEATURES/show/this.txt":   "What every port shows.\n",
    "FEATURES/GENERIC_FEATURES/show/greet.txt":  "It greets.\n[loud] loudly\n",
    "FEATURES/GENERIC_FEATURES/show/talk/this-is-talk.txt": "It talks.\n",
    "FEATURES/GENERIC_FEATURES/talk/this.txt":   "A talk.\n",
    "FEATURES/GENERIC_FEATURES/talk/ask.txt":    "It asks.\n",
    "FEATURES/port_a/this-is-show.txt":          "Port a.\n",
    "FEATURES/port_a/own.txt":                   "Port a's own.\n",
    "FEATURES/port_b/this-is-show.txt":          "Port b.\n",
    "RETIRED_FEATURES/GENERIC_FEATURES/show/bye.txt": "Once it said "
                                                      "goodbye.\n",
}

GENERIC_TEST_DB = {
    "a/TEST/test-a.sh": ['features = ["$p.greet", "$p.greet:loud", '
                         '"$p.talk.ask"]'],
    "b/TEST/test-b.sh": ['features = ["$p.greet", "+show.greet"]'],
    "b/TEST/test-c.sh": ['features = ["$p.bye"]'],
}


def generic():
    """RETURN: None. A generic feature two ports derive from: the view,
    the outside, and the labels with globs."""
    root = ft.tree(GENERIC_DB, GENERIC_TEST_DB,
                   {("a/TEST", "test-a.sh", None): True,
                    ("b/TEST", "test-b.sh", None): False})
    for port in ("a", "b"):
        ft.write(root, "%s/hwut.conf" % port,
                 'hwut {\n    features { names = { p = "port_%s" } }\n}\n'
                 % port)
    _printed(view_of(root))
    for name in ("f/port_a.greet", "f/*.greet", "f/port_?", "f/port_a.*",
                 "f/*", "f/*.nothing", "f/port_b.bye"):
        _shown(root, name)
    _shown(root, "f/*.nothing", strict_f=False)
    forget_views()


if __name__ == "__main__":
    try:
        HwutRunner(
            argv       = sys.argv,
            title      = "The view of the features: the tree joined "
                         "with the links",
            choice_map = {"states": states, "cut": cut, "label": label,
                          "refused": refused,
                          "removal": removal,
                          "generic": generic},
        ).run()
    finally:
        ft.removed()
