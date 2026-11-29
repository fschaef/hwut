"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHAT A HAND EDIT OF THE FEATURE TREE LEFT BEHIND, as proposals
         (spec/46-feature-tree-stage-2, section 5): 'hwut.sanitize.propose'
         writes them, 'hwut.sanitize.apply' does what the author kept.

    proposal_list(top)   -> (list of CProposal, list of str)
    link_removed(text, link)  -> str     a source without one header link

A PROPOSAL, by verb:

    feature <id>             a link names no feature, and the id is new
                             below a feature that stands: the file to
                             write
    rename <old> <new>       an id vanished and one appeared -- PAIRED
                             where the file name is the same or the
                             content identical (git's last text of the
                             old file), and one candidate stands: the
                             links, the rows of MATRIX.csv and the lines
                             of PUBLISHED.csv follow; the file has moved
                             already
    retire <id>:<label>      a link names a detail that is gone: its
    unlink <run> <link>      label into RETIRED_FEATURES/, or the link out
                             of the header -- the author keeps one
    matrix-forget <id>       a row of MATRIX.csv naming no feature
    published-follow <old> <new>  a line of PUBLISHED.csv whose left side
                             vanished, paired as 'rename' is

Where pairing fails, SIMILAR candidates by Levenshtein -- a distance of
at most a third of the longer name, three at most -- stand as COMMENTED
proposals, so an unedited proposal applies only sure pairs. The faults of
the tree are named as notes; nothing is proposed for them.
______________________________________________________________________________
"""
import os
import re
import subprocess
from   dataclasses import dataclass

from .feature_tree     import (read_tree, TreeFault, FEATURES_NAME,
                               PUBLISHED_NAME, DETAIL)
from .feature_attribute import MATRIX_NAME


@dataclass(frozen=True)
class CProposal:
    """One proposal: its verb, its words, whether it stands commented (an
    alternative, not done unless uncommented), and a note for its line."""
    verb:        str
    word_tuple:  tuple
    commented_f: bool = False
    note:        str = ""


def _distance(a, b):
    """RETURN: int, the Levenshtein distance of 'a' and 'b'."""
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        current = [i]
        for j, y in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1,
                               previous[j - 1] + (x != y)))
        previous = current
    return previous[-1]


def similar_tuple(word, candidate_list):
    """RETURN: tuple of (candidate, distance), at most three, nearest
    first: those within a third of the longer name."""
    scored = []
    for each in candidate_list:
        gap = _distance(word, each)
        if gap <= max(len(word), len(each)) // 3:
            scored.append((gap, each))
    return tuple((each, gap) for gap, each in sorted(scored)[:3])


def _old_text(top, record, feature_id):
    """RETURN: str, the last text git holds of the file of 'feature_id'
    ('<id>.txt' or '<id>/this.txt'); None where git holds none."""
    base = os.path.join(record, FEATURES_NAME, feature_id.replace(".", "/"))
    for path in (base + ".txt", base + "/this.txt"):
        relative = os.path.relpath(path, top).replace(os.sep, "/")
        try:
            done = subprocess.run(["git", "-C", top, "show",
                                   "HEAD:" + relative],
                                  capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.SubprocessError):
            return None
        if done.returncode == 0: return done.stdout
    return None


def _paired(top, tree, old, candidate_list):
    """RETURN: str, the one candidate 'old' pairs with: the same last step
    (file name), else the same text; None where none or several do."""
    if ":" in old:
        #  A DETAIL pairs as its feature does, its label kept.
        base, _, label = old.partition(":")
        partner = _paired(top, tree, base, sorted(
            each for each in tree.entry_db if ":" not in each))
        found = None if partner is None else partner + ":" + label
        return found if found in tree.entry_db else None
    step = old.rpartition(".")[2]
    same = [each for each in candidate_list
            if ":" not in each and each.rpartition(".")[2] == step]
    if len(same) == 1: return same[0]
    if same: return None
    text = _old_text(top, tree.top, old)
    if text is None: return None
    same = [each for each in candidate_list
            if ":" not in each and tree.entry_db[each].kind != DETAIL
            and tree.entry_db[each].file
            and _file_text(tree, each) == text]
    return same[0] if len(same) == 1 else None


def _file_text(tree, feature_id):
    """RETURN: str, the text of the file 'feature_id' is written in."""
    try:
        with open(os.path.join(tree.top, tree.entry_db[feature_id].file),
                  encoding="utf-8") as handle:
            return handle.read()
    except OSError:
        return ""


def proposal_list(top):
    """
    RETURN: [0] list of CProposal, what the tree at 'top' (the directory
                holding 'HWUT_ROOT/') and the links below it need, in the
                order of section 5
            [1] list of str, notes: the faults of the tree, a dangling
                published id that pairs with nothing
            Both empty where no FEATURES/ stands.
    """
    from .feature_relation import relation_of_tree
    from .feature_view     import outside_of, OUTSIDE_UNKNOWN
    from hwut.auxiliary.no_entry import RECORD_DIRECTORY_NAME
    record   = os.path.join(top, RECORD_DIRECTORY_NAME)
    dangling = []
    try:
        tree = read_tree(record, dangling)
    except TreeFault as fault:
        return [], ["features: the tree states faults -- nothing is "
                    "proposed for them:\n%s" % fault]
    if tree is None: return [], []
    relation = relation_of_tree(top)
    linked   = set(relation.run_db())
    free     = sorted(each for each in tree.entry_db if each not in linked)
    result, note_list, seen = [], [], set()
    feature_list, rename_list, detail_list = [], [], []
    for path, test, choice, link, why in outside_of(tree, relation):
        if not why.startswith(OUTSIDE_UNKNOWN): continue
        run = "%s/%s" % (path, test) if path != "." else test
        run_word = (run,) if choice is None else (run, choice)
        base, colon, label = link.partition(":")
        if colon and base in tree.entry_db:
            detail_list.append(CProposal("retire", (link,)))
            detail_list.append(CProposal("unlink", run_word + (link,)))
            continue
        if link in seen: continue
        seen.add(link)
        #  A DETAIL OF A FEATURE THAT VANISHED follows its feature.
        if colon and base in seen: continue
        partner = _paired(top, tree, link, free)
        if partner is not None:
            rename_list.append(CProposal("rename", (link, partner)))
            continue
        #  NEW, not vanished: git holds no text of it.
        above = base.rpartition(".")[0]
        if not colon and above in tree.entry_db \
           and _old_text(top, tree.top, link) is None:
            feature_list.append(CProposal("feature", (link,)))
        for each, gap in similar_tuple(link, free):
            rename_list.append(CProposal("rename", (link, each), True,
                                         "similar, d=%i" % gap))
    matrix_list, published_list = [], []
    for name, feature_id in dangling:
        if name == MATRIX_NAME:
            partner = _paired(top, tree, feature_id, sorted(tree.entry_db))
            if partner is not None and (feature_id, partner) not in [
                    p.word_tuple for p in rename_list]:
                rename_list.append(CProposal("rename", (feature_id,
                                                        partner)))
            elif partner is None:
                matrix_list.append(CProposal("matrix-forget",
                                             (feature_id,)))
        elif name == PUBLISHED_NAME:
            partner = _paired(top, tree, feature_id, sorted(tree.entry_db))
            followed = any(each.verb == "rename" and not each.commented_f
                           and (feature_id == each.word_tuple[0]
                                or feature_id.startswith(
                                    (each.word_tuple[0] + ".",
                                     each.word_tuple[0] + ":")))
                           for each in rename_list)
            if partner is not None and followed:
                continue
            if partner is not None:
                published_list.append(CProposal("published-follow",
                                                (feature_id, partner)))
            else:
                note_list.append("features: %s names '%s', which stands "
                                 "nowhere, and no feature pairs with it => "
                                 "edit FEATURES/%s by hand"
                                 % (PUBLISHED_NAME, feature_id,
                                    PUBLISHED_NAME))
    result = feature_list + rename_list + detail_list + matrix_list \
             + published_list
    return result, note_list


_LINK_LIST_RE = re.compile(r"\bfeatures\s*=\s*\[[^\]]*\]", re.DOTALL)


def link_removed(text, link):
    """RETURN: str, the source 'text' with the quoted 'link' taken out of
    every 'features = [...]' of its header, the comma with it; 'text'
    itself where it names none."""
    from . import amend
    container = amend.header_container(text)
    if container is None: return text
    quoted = re.escape('"%s"' % link)

    def without(match):
        found = re.sub(r'\s*%s\s*,\s*' % quoted, " ", match.group(0))
        found = re.sub(r'\s*,\s*%s' % quoted, "", found)
        found = re.sub(r'\[\s*%s\s*\]' % quoted, "[]", found)
        return found.replace("[ ", "[")

    head = text[container.i_open:container.i_close]
    head = _LINK_LIST_RE.sub(without, head)
    return text[:container.i_open] + head + text[container.i_close:]
