#! /usr/bin/env python3
#
# @hwut {
#     title      = "The feature tree: FEATURES/, generic features, overrides, faults"
#     choices {
#         read      { features = ["engine.orchestrator.exploration.tree_read"] }
#         generic   { features = ["engine.orchestrator.exploration.tree_generic"] }
#         override  { features = ["engine.orchestrator.exploration.tree_override"] }
#         faults    { features = ["engine.orchestrator.exploration.tree_faults"] }
#         details   { features = ["engine.orchestrator.exploration.tree_details"] }
#         marks     { features = ["engine.orchestrator.exploration.tree_marks"] }
#         retired   { features = ["engine.orchestrator.exploration.tree_retired"] }
#         published { features = ["engine.orchestrator.exploration.tree_published"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'HWUT_ROOT/FEATURES/', read and expanded (spec/46-feature-tree-
         stage-1, sections 1-3 and 6; intend/46).

CHOICES: read, generic, override, faults, details, marks, retired,
         published;

read      a singleton tree, nested; the ids are paths; the order is the
          names', not the order of creation; no FEATURES/, None; a
          directory without description is a NOTE.
generic   derivation: members inherited with their definition ids;
          several bases in name order, their members without a step of
          their own (S-g); a nested generic feature; twin members of one
          generic ('sync', 'async'); the name rule kept.
override  '<m>-in-this.txt' for a file member and a directory member; an
          inherited member beside an overridden one; an override's
          details carry the definition's labels, its own text where it
          gives one.
faults    one case per F-1 .. F-12, all of one reading reported together.
details   list form, prose form after the list, a gap left by a removed
          label, a Markdown link at a line's start is no detail.
marks     '#key', '@name', '[[ref]]'; quoted and backticked marks are
          literal; a heading '# x' and an e-mail address are no marks.
retired   a retired feature, a retired detail in a carrier file, a retired
          member of a generic feature in every instance.
published PUBLISHED.csv: comments, blanks around cells; the map.
______________________________________________________________________________
"""
import os
import shutil
import sys
import tempfile

import config                                                    # noqa F401
from   config import HwutRunner                                  # noqa F401,E402

from hwut.engine.orchestrator.exploration.feature_tree \
    import read_tree, TreeFault, text_of, marks_of                 # noqa E402

_ROOT_LIST = []


def tree(file_db):
    """RETURN: str, a new 'HWUT_ROOT' directory holding 'file_db' (path ->
    text; a path ending in '/' an empty directory), written in reverse
    name order so that nothing depends on the order of creation."""
    root = tempfile.mkdtemp(prefix="hwut-feature-tree-")
    _ROOT_LIST.append(root)
    for path in sorted(file_db, reverse=True):
        full = os.path.join(root, path)
        if path.endswith("/"):
            os.makedirs(full, exist_ok=True)
            continue
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as handle:
            handle.write(file_db[path])
    return root


def show(root):
    """RETURN: None. Prints every implementation id with its kind and
    definition id, the notes, or the faults."""
    try:
        result = read_tree(root)
    except TreeFault as fault:
        print(fault)
        return None
    if result is None:
        print("None")
        return None
    for entry in result.entry_db.values():
        print("%-36s %-9s %s" % (entry.id, entry.kind, entry.definition))
    for each in result.note_tuple:
        print(each)
    return result


F = "FEATURES/"
G = "FEATURES/GENERIC_FEATURES/"


def read():
    """RETURN: None. Singleton trees."""
    show(tree({F + "game/this.txt":            "The game.\n",
               F + "game/lives.txt":           "Lives.\n",
               F + "game/physics/this.txt":    "Physics.\n",
               F + "game/physics/thrust.txt":  "Thrust.\n",
               F + "alpha.txt":                "First by name.\n",
               F + "game/bare/":               "",
               F + "game/bare/gravity.txt":    "Gravity.\n"}))
    print("-- no FEATURES/")
    show(tree({"setup.conf": ""}))


def generic():
    """RETURN: None. Derivation, bases, nesting, twins."""
    result = show(tree({
        G + "compare/this.txt":                  "Comparison.\n",
        G + "compare/exact.txt":                 "Exact.\n",
        G + "binding/this.txt":                  "A binding.\n",
        G + "binding/call.txt":                  "A call.\n",
        G + "basic/this.txt":                    "Basic.\n",
        G + "basic/run.txt":                     "Runs.\n",
        G + "port/this.txt":                     "A port.\n",
        G + "port/this-is-basic.txt":            "Port is basic.\n",
        G + "port/this-is-binding.txt":          "Port is a binding.\n",
        G + "port/compare/this-is-compare.txt":  "Member compare.\n",
        G + "port/sync/this-is-binding.txt":     "Synchronous.\n",
        G + "port/async/this-is-binding.txt":    "Asynchronous.\n",
        F + "demo/this.txt":                     "Demo.\n",
        F + "demo/rust/this-is-port.txt":        "Rust.\n",
        F + "demo/rust/bench.txt":               "Rust only.\n"}))
    print("-- generic features")
    for name, each in result.generic_db.items():
        print("%-8s bases %-20s members %s"
              % (name, each.base_tuple, ", ".join(each.member_tuple)))
    print("deriving from +binding:", result.deriving_tuple("binding"))


def override():
    """RETURN: None. Overrides of a file member and a directory member."""
    result = show(tree({
        G + "utilities/this.txt":                "Utilities.\n",
        G + "utilities/fsm.txt":                 "An FSM.\n[a] first\n"
                                                 "[b] second\n",
        G + "utilities/hocon.txt":               "HOCON.\n",
        G + "utilities/cli/this.txt":            "A CLI.\n",
        G + "utilities/cli/flags.txt":           "Flags.\n",
        F + "rust/this.txt":                     "Rust.\n",
        F + "rust/utilities/this-is-utilities.txt": "Rust's utilities.\n",
        F + "rust/utilities/fsm-in-this.txt":    "Rust's FSM.\n[a] rust's "
                                                 "first\n",
        F + "rust/utilities/cli-in-this.txt":    "Rust's CLI.\n"}))
    for each in ("rust.utilities.fsm", "rust.utilities.fsm:a",
                 "rust.utilities.fsm:b", "rust.utilities.hocon",
                 "rust.utilities.cli", "rust.utilities.cli.flags"):
        entry = result.entry_db[each]
        print("%-26s %-9s text %-22r promise %-12r file %s"
              % (each, entry.kind, entry.text, entry.promise, entry.file))


def faults():
    """RETURN: None. Every fault of one reading at once."""
    show(tree({
        G + "g/this.txt": "G.\n", G + "g/m.txt": "M.\n",
        G + "h/this.txt": "H.\n", G + "h/this-is-g.txt": "H is G.\n",
        G + "h/m.txt": "M again.\n",
        G + "c1/this.txt": "C1.\n", G + "c1/this-is-c2.txt": "\n",
        G + "c2/this.txt": "C2.\n", G + "c2/this-is-c1.txt": "\n",
        G + "loose.txt": "A file.\n",
        F + "NOTES.txt": "Reserved.\n",
        F + "a/this.txt": "A.\n", F + "a/my-thing.txt": "Dash.\n",
        F + "a/README": "Foreign.\n",
        F + "a/Foo.txt": "\n", F + "a/foo.txt": "\n",
        F + "a/con/this.txt": "\n",
        F + "a/old.txt": "\n",
        F + "a/lab.txt": "L.\n[l] one\n[l] two\n",
        F + "a/marks.txt": "See @nodoc and [[a.nothing]].\n",
        F + "b/this.txt": "\n", F + "b/this-is-g.txt": "\n",
        F + "d/this-is-nope.txt": "\n",
        F + "e/this.txt": "\n", F + "e/q-in-this.txt": "\n",
        F + "f/this-is-g.txt": "\n", F + "f/mm-in-this.txt": "\n",
        F + "f/m.txt": "\n",
        F + "f2/this-is-g.txt": "\n", F + "f2/m-in-this.txt": "[zz] new\n",
        F + "k/this.txt": "\n", F + "k/other/this-is-g.txt": "\n",
        F + "PUBLISHED.csv": "a.zzz ; P1\na.old ; P2\na.lab ; P2\n",
        "RETIRED_FEATURES/a/old.txt": "Retired twice.\n"}))


def details():
    """RETURN: None. How a text is cut into prose and details."""
    for label, text in (
            ("list",     "Thrust.\n[1] first\n[2] second\n  continued\n"),
            ("prose after", "Head.\n[a] one\n\nProse goes on.\n"),
            ("gap",      "[1] one\n[3] three\n"),
            ("blank before label", " [x] indented by one\n"),
            ("markdown", "[link](http://x) opens a paragraph\n"),
            ("two blanks", "  [y] two blanks is prose\n"),
            ("twice",    "[t] a\n[t] b\n")):
        cut, twice = text_of(text)
        print("%-18s prose %-30r details %s twice %s"
              % (label, cut.prose, [(d.label, d.text)
                                    for d in cut.detail_tuple], twice))


def marks():
    """RETURN: None. The marks of texts."""
    for text in ("#fast and #safe_1, @iso26262, see [[game.thrust:dt]]",
                 "'#quoted' \"@quoted\" `[[quoted]]` stay literal",
                 "it's #kept, the apostrophe opens nothing",
                 "# A heading, no key",
                 "mail me at a@b.org; C#x is no key",
                 "[[+cover.compare]] names a definition, #fast twice #fast"):
        found = marks_of(text)
        print("%-58s keys %s documents %s references %s"
              % (text, found.key_tuple, found.document_tuple,
                 found.reference_tuple))


def retired():
    """RETURN: None. Retired features, details, generic members."""
    result = show(tree({
        G + "compare/this.txt":                  "Comparison.\n",
        G + "compare/exact.txt":                 "Exact.\n",
        F + "demo/this.txt":                     "Demo.\n",
        F + "demo/rust/compare/this-is-compare.txt": "Rust compares.\n",
        F + "demo/go/compare/this-is-compare.txt": "Go compares.\n",
        F + "game/this.txt":                     "Game.\n",
        F + "game/thrust.txt":                   "Thrust.\n[dt] step\n",
        "RETIRED_FEATURES/game/old.txt":         "Withdrawn: no customer.\n",
        "RETIRED_FEATURES/game/thrust.txt":      "[jerk] withdrawn\n",
        "RETIRED_FEATURES/GENERIC_FEATURES/compare/loose.txt": "Withdrawn.\n"}))
    print("retired:", sorted(result.retired_set))


def published():
    """RETURN: None. The published ids."""
    result = read_tree(tree({
        F + "game/this.txt":   "Game.\n",
        F + "game/lives.txt":  "Lives.\n",
        F + "PUBLISHED.csv":   "# internal ; published\n\n"
                               "  game.lives ;  REQ-0017  \n"
                               "game ; SYS.1\n"}))
    print(result.published_db)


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
        title      = "The feature tree: FEATURES/, generic features, "
                     "overrides, faults",
        choice_map = {each.__name__: _cleaned(each)
                      for each in (read, generic, override, faults, details,
                                   marks, retired, published)},
    ).run()
