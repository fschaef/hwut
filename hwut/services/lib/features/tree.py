"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.features.tree' COMMAND LINE -- the feature tree as it is
         written, no runs, no states (spec/46 7.2).

    hwut.features.tree [<query>] [--expand] [--doc] [--generic]
                       [--list] [--directory=<path>]

prints 'HWUT_ROOT/FEATURES/' sorted by name, each feature's children
indented below it, each with its title. COLLAPSED BY DEFAULT: a feature
deriving from a generic feature is one line, marked '(+)', its generic
behind,

    (+) demo.rust     +cover

and below it only what it says itself: its overrides ('override') and its
own features ('own'). A detail is shown as '<id>:<label>'.

    <query>     the subtree of each feature it finds ('hwut.features.find
                --help' says the query); '<id>.**' expanded
    --expand    the expanded tree: every member of every generic feature
    --doc       each feature's text below its line (the title on the line
                itself), indented; for an inherited member the generic's
                text; for an override its promise too
    --generic   GENERIC_FEATURES/: each generic feature, its bases and its
                members, with their definition ids
    --list      the implementation ids, one per line, sorted: what a link
                and 'f/<id>' may name

EXIT STATUS (E-1, services/_exit.py):
    0  OK       printed
    1  FAULT    the tree states faults; each is named with its remedy
    2  REFUSED  no 'HWUT_ROOT/setup.conf', no FEATURES/, a query that
                cannot be meant or a plain id the tree does not hold, or
                the command line cannot be read
    3  EMPTY    nothing to print: no feature stands, or the query finds
                none
______________________________________________________________________________
"""
import os
import sys

from hwut.engine.orchestrator.exploration.feature_tree \
    import (read_tree, TreeFault, FEATURES_NAME, WRITTEN, OVERRIDE,
            INHERITED, DETAIL)
from ._query                             import hits_of
from hwut.auxiliary.no_entry             import RECORD_DIRECTORY_NAME
from ..._core                            import usage_line
from ..._exit                            import E_ExitCode
from .                                   import _common

NAME  = "hwut.features.tree"
USAGE = usage_line("usage: %s" % NAME,
                   ("[<id> | <id>.**]", "[--expand]", "[--doc]",
                    "[--generic]", "[--list]", "[--directory=<path>]"))
HELP  = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip() \
        + "\n" + USAGE

_INDENT = "    "
_OPTION_SET = ("--expand", "--doc", "--generic", "--list")


def _text_line_list(text, depth):
    """RETURN: list of str, 'text' indented below a line at 'depth'."""
    return [(_INDENT * (depth + 1) + line).rstrip()
            for line in text.strip("\n").splitlines()]


def _line_list(tree, feature_id, depth, expand_f, doc_f, mark=""):
    """RETURN: list of str, the feature 'feature_id' and what is shown
    below it: collapsed, a deriving feature's overrides and own features
    only; expanded, everything."""
    entry   = tree.entry_db[feature_id]
    title   = entry.title()
    generic = "  " + ", ".join("+" + g for g in entry.generic_tuple) \
              if entry.generic_tuple else ""
    collapsed_f = bool(entry.generic_tuple) and not expand_f
    head = "%s%s%s%s%s%s" % (_INDENT * depth, mark,
                             "(+) " if collapsed_f else "", feature_id,
                             " -- " + title if title else "", generic)
    line_list = [head]
    if doc_f:
        line_list += _text_line_list(entry.body(), depth)
        if entry.kind == OVERRIDE:
            line_list.append("%spromise" % (_INDENT * (depth + 1)))
            line_list += _text_line_list(entry.promise, depth + 1)
    for child in tree.children_of(feature_id):
        kind = tree.entry_db[child].kind
        if not collapsed_f:
            line_list += _line_list(tree, child, depth + 1, expand_f, doc_f)
        elif kind == OVERRIDE:
            line_list += _line_list(tree, child, depth + 1, False, doc_f,
                                    "override ")
        elif kind == WRITTEN:
            line_list += _line_list(tree, child, depth + 1, False, doc_f,
                                    "own ")
    return line_list


def _generic_line_list(tree, doc_f):
    """RETURN: list of str, every generic feature: '+<G>', its bases, and
    each member's definition id with its title."""
    line_list = []
    for name in sorted(tree.generic_db):
        generic = tree.generic_db[name]
        title   = generic.text.strip().splitlines()[0] \
                  if generic.text.strip() else ""
        line_list.append("+%s%s%s" % (name, " -- " + title if title else "",
                                      "  is " + ", ".join(
                                          "+" + b for b in generic.base_tuple)
                                      if generic.base_tuple else ""))
        if doc_f: line_list += _text_line_list(generic.text, 0)
        for member in generic.member_tuple:
            text = tree.definition_db.get(member, ("", ""))[0]
            first = text.strip().splitlines()[0] if text.strip() else ""
            line_list.append("%s%s%s" % (_INDENT, member,
                                         " -- " + first if first else ""))
            if doc_f: line_list += _text_line_list(text, 1)
    return line_list


def main(argv=None, write=None):
    """
    RETURN: E_ExitCode, the exit status (see the module purpose).
    """
    try:
        write, directory, rest = _common.opened(NAME, argv, write, HELP)
        option_set = set(each for each in rest if each.startswith("-"))
        word_list  = [each for each in rest if not each.startswith("-")]
        unknown    = sorted(option_set - set(_OPTION_SET))
        if unknown or len(word_list) > 1:
            write("REFUSED: '%s' %s" % (NAME,
                  "does not take: %s" % ", ".join(unknown) if unknown
                  else "takes one query at most: %s" % ", ".join(word_list)))
            write(USAGE)
            return E_ExitCode.REFUSED
        root = _common.root_of(directory, write)
    except _common.Refused as refusal:
        return refusal.exit_code
    record = os.path.join(root, RECORD_DIRECTORY_NAME)
    try:
        tree = read_tree(record)
    except TreeFault as fault:
        write(str(fault))
        return E_ExitCode.FAULT
    if tree is None:
        write("REFUSED: no '%s/%s/' stands at '%s' => hwut.features.init"
              % (RECORD_DIRECTORY_NAME, FEATURES_NAME, root))
        return E_ExitCode.REFUSED
    expand_f = "--expand" in option_set
    doc_f    = "--doc" in option_set
    if "--generic" in option_set:
        line_list = _generic_line_list(tree, doc_f)
    else:
        root_tuple = tree.root_tuple
        if word_list:
            text = word_list[0]
            if text.endswith(".**") and "[" not in text:
                expand_f = True
            try:
                _, hit_list, _ = hits_of(root, [text], write, tree)
            except _common.Refused as refusal:
                return refusal.exit_code
            #  A QUERY THAT REACHES INSIDE A GENERIC FEATURE EXPANDS THAT
            #  FAR; a hit below another hit is shown under it.
            if any(tree.entry_db[each].kind in (INHERITED, OVERRIDE, DETAIL)
                   for each in hit_list):
                expand_f = True
            hit_set = set(hit_list)
            root_tuple = tuple(each for each in hit_list
                               if not hit_set & set(tree.ancestor_tuple(each)))
        if "--list" in option_set:
            line_list = sorted(each for top in root_tuple
                               for each in tree.subtree_tuple(top))
        else:
            line_list = []
            for each in root_tuple:
                line_list += _line_list(tree, each, 0, expand_f, doc_f)
    if not line_list:
        write("EMPTY: %s" % ("'%s' finds no feature" % word_list[0]
                             if word_list else "no feature stands in "
                             "'%s/%s/'" % (RECORD_DIRECTORY_NAME,
                                          FEATURES_NAME)))
        return E_ExitCode.EMPTY
    for line in line_list:
        write(line)
    return E_ExitCode.OK


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded(NAME, main))
