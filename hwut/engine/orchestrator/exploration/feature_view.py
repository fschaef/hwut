"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE FEATURES OF A TREE, joined with the test runs that prove them
         -- what 'hwut.features.report', the feature document, the faces
         of the features and the label 'f/<id>' read.

    features_of(directory)   -> CTree   'HWUT_ROOT/FEATURES/', expanded
    view_of(directory)       -> CView   the tree joined with the links
    view_kept(view, id_set)  -> CView   cut to some features' subtrees
    feature_label_case_set(root, name)  the runs of 'f/<query>'

THE TREE is 'feature_tree.read_tree' of the 'HWUT_ROOT/' that begins the
features of the tree ('tree_explorer.forest_top'): the IMPLEMENTATION ids
of spec/46 section 3, generic features expanded. THE LINKS are the
relation's ('feature_relation', the test headers' 'features = [...]',
'$<name>' resolved), read over the whole tree below the top, whichever
directory is asked; the paths are written from the caller's directory.

A LINK STANDS OUTSIDE THE RELATION (spec/46 4.3) where it names no
implementation id -- the nearest id named, and the new id where the
migration's old->new table knows the old one -- where it names a
definition ('+g.m'), and where its '$<name>' is named by no 'hwut.conf'
above. A link to a RETIRED feature is no error and counts as no link.

THE STATES (spec/46 section 5): a leaf -- a feature without children and
details, or a detail -- is IMPLEMENTED when a run links it. A feature
with children or details folds ITS OWN RUNS AND ITS CHILDREN'S:
IMPLEMENTED where no child is OPEN; OPEN else. Its verdict is the worst
below it: fail, then untested, then ok. RETIRED has no verdict. The
COUNTS are those of the features with no children.
______________________________________________________________________________
"""
import os
import re
from   dataclasses import dataclass

from .feature_tree     import (read_tree, TreeFault, FEATURES_NAME,
                               OLD_TABLE_NAME)
from .feature_relation import (relation_of_tree, PASS, NO_VERDICT)
from hwut.auxiliary.no_entry import (FOREST_FILE_NAME, DOC_FILE_NAME,
                                     EXTERNAL_FILE_NAME,
                                     RECORD_DIRECTORY_NAME)
from .suggestion       import did_you_mean
from .feature_query    import state_needed_f
from .tree_explorer    import forest_top

#  THE IMPLEMENTATION AXIS and the verdict beside it.
IMPLEMENTED = "IMPLEMENTED"
OPEN        = "OPEN"
RETIRED     = "RETIRED"
OK          = "ok"
FAIL        = "fail"
UNTESTED    = "untested"          # no verdict measured (ruled 2026-10-17)

#  WHY A LINK STANDS OUTSIDE THE RELATION, as the page says it (spec/46
#  4.3). A link to a RETIRED feature is none of these: no error, no link.
OUTSIDE_UNKNOWN    = "names no feature"
OUTSIDE_DEFINITION = "a definition -- links name implementations"
OUTSIDE_NAME       = "no 'hwut.conf' above names '$%s'"



class ViewRefused(Exception):
    """No features: no 'HWUT_ROOT/FEATURES/' stands at the top, or the tree
    states faults. The text says which, and what to do."""


@dataclass(frozen=True)
class CState:
    """A claim's state on the two axes. 'implementation' is IMPLEMENTED,
    OPEN or RETIRED; 'verdict' is OK, FAIL or UNTESTED, None where
    RETIRED. THE AXES ARE INDEPENDENT (ruled 2026-10-17): an open claim
    has no measured verdict -- it is UNTESTED, not FAIL."""
    implementation: str
    verdict:        str | None


def _verdict_folded(verdict_list):
    """RETURN: str, the worst of 'verdict_list': FAIL where one fails,
    else UNTESTED where one is untested, else OK."""
    if FAIL in verdict_list:     return FAIL
    if UNTESTED in verdict_list: return UNTESTED
    return OK


def feature_state(run_verdict_tuple, child_state_tuple):
    """RETURN: CState, the state of a feature whose own linked runs have
    the verdicts 'run_verdict_tuple' (PASS, FAIL, NO_VERDICT, ...) and
    whose children stand in 'child_state_tuple': neither -- OPEN
    untested; else OPEN where a child is OPEN, IMPLEMENTED otherwise; the
    verdict the worst of the runs' and the children's."""
    if not run_verdict_tuple and not child_state_tuple:
        return CState(OPEN, UNTESTED)
    verdict_list = [OK if each == PASS else UNTESTED if each == NO_VERDICT
                    else FAIL for each in run_verdict_tuple] \
                   + [each.verdict for each in child_state_tuple]
    implementation = OPEN if any(each.implementation == OPEN
                                 for each in child_state_tuple) \
                     else IMPLEMENTED
    return CState(implementation, _verdict_folded(verdict_list))


def retired_state():
    """RETURN: CState, the state of a retired claim: RETIRED, no verdict."""
    return CState(RETIRED, None)


def features_of(directory):
    """
    RETURN: CTree, 'HWUT_ROOT/FEATURES/' of the tree 'directory' stands in,
            read and expanded ('feature_tree.read_tree').

    RAISES: RootConfMissing, where no root bounds the tree; ViewRefused,
            where no FEATURES/ stands at the top, where a file of the
            forest of before stands there, or where the tree states
            faults -- the text names each with its remedy.
    """
    top    = forest_top(os.path.abspath(directory))
    record = os.path.join(top, RECORD_DIRECTORY_NAME)
    for old in (FOREST_FILE_NAME, DOC_FILE_NAME, EXTERNAL_FILE_NAME):
        if os.path.isfile(os.path.join(top, old)):
            raise ViewRefused(
                "'%s' at '%s' belongs to the feature forest of before: the "
                "features stand in '%s/%s/' now => move its "
                "blocks there, one file per feature"
                % (old, top, RECORD_DIRECTORY_NAME, FEATURES_NAME))
    try:
        tree = read_tree(record)
    except TreeFault as fault:
        raise ViewRefused(str(fault)) from fault
    if tree is None:
        raise ViewRefused("no '%s/%s/' stands at '%s' => hwut.features.init"
                          % (RECORD_DIRECTORY_NAME, FEATURES_NAME, top))
    return tree


def old_table_of(tree):
    """RETURN: dict, old id -> new id, what the migration's table beside
    the tree holds ('HWUT_ROOT/feature-old-to-new.csv'); empty where none
    stands."""
    path = os.path.join(tree.top, OLD_TABLE_NAME)
    result = {}
    try:
        with open(path, encoding="utf-8") as handle:
            line_list = handle.read().splitlines()
    except OSError:
        return result
    for line in line_list:
        if not line.strip() or line.lstrip().startswith("#"): continue
        old, _, new = line.partition(";")
        if new.strip(): result[old.strip()] = new.strip()
    return result


def nearest_text(tree, word):
    """
    RETURN: str, ' -- did you mean ...?' for the implementation ids
            nearest 'word': THE SIBLINGS FIRST (book D-91) -- where the
            feature above it stands and has children (a detail: details),
            those near it by the last step, else the three nearest of them
            (a feature renamed, not misspelt); at the top, the ids near it
            among every id; '' where none is near.
    """
    from .suggestion import distance_of, _listed
    base, colon, label = word.partition(":")
    if colon:
        parent, step = base, label
        sibling_list = [each for each in tree.children_of(base)
                        if each.startswith(base + ":")] \
                       if base in tree.entry_db else []
    else:
        parent, _, step = base.rpartition(".")
        sibling_list = [each for each in (tree.children_of(parent)
                                          if parent else tree.root_tuple)
                        if ":" not in each[len(parent):]] \
                       if not parent or parent in tree.entry_db else []
    if sibling_list and (parent or colon):
        from .suggestion import nearest_tuple
        cut = ":" if colon else "."
        step_db = {each.rpartition(cut)[2]: each for each in sibling_list}
        near = nearest_tuple(step, sorted(step_db))
        if near:
            return " -- did you mean %s?" % _listed(tuple(step_db[each]
                                                          for each in near))
        #  NONE NEAR: a feature renamed, not misspelt -- the siblings, the
        #  nearest first, before any ancestor (book D-91).
        ranked = sorted(sibling_list, key=lambda each: (
            distance_of(step, each.rpartition(cut)[2]), each))
        return " -- did you mean %s?" % _listed(tuple(ranked[:3]))
    return did_you_mean(word, sorted(tree.entry_db))


def outside_why(tree, link, old_db=None):
    """
    RETURN: str, why 'link' (resolved) stands outside the relation: a
            definition, or no implementation id -- the nearest id and
            the migration's new id named
            None, it names an implementation id or a retired one.
    """
    if link in tree.entry_db or link in tree.retired_set: return None
    if link.startswith("+"): return OUTSIDE_DEFINITION
    why = OUTSIDE_UNKNOWN
    new = (old_db or {}).get(link)
    if new is not None:
        why += " -- renamed '%s'" % new
    else:
        why += nearest_text(tree, link)
    return why


@dataclass(frozen=True)
class CNode:
    """One feature of the view: its id, its CEntry, its own linked runs,
    its children in tree order, its state, the counts of the childless
    features at and below it, and its published id ('' none)."""
    id:             str
    entry:          object               # feature_tree.CEntry
    run_tuple:      tuple                # of CRun, its own
    child_tuple:    tuple                # of CNode
    state:          CState
    count_db:       dict
    published:      str = ""

    @property
    def tree_path(self):
        """RETURN: str, the id with '/' between its steps."""
        return self.id.replace(".", "/")


@dataclass(frozen=True)
class CView:
    """The view of one tree: its roots (name order), the retired ids, the
    links outside the relation, the relation joined, the tree, where the
    top stands and where the view was asked."""
    relation:        object              # CRelation
    features:        object              # feature_tree.CTree
    root_tuple:      tuple               # of CNode
    retired_tuple:   tuple               # of str, sorted
    outside_tuple:   tuple               # of (path, test, choice, link, why)
    top:             str
    asked:           str
    ground:          str = ""            # the caller's directory

    def node_list(self):
        """RETURN: list of CNode, every feature of the view, the parent
        before its children."""
        result = []

        def walk(node_tuple):
            for each in node_tuple:
                result.append(each)
                walk(each.child_tuple)

        walk(self.root_tuple)
        return result

    def node_of(self, feature_id):
        """
        RETURN: CNode, the feature 'feature_id' of the view
                None, the view holds none
        """
        for each in self.node_list():
            if each.id == feature_id: return each
        return None

    def count_db(self):
        """RETURN: dict, IMPLEMENTED, OPEN, OK, FAIL, UNTESTED -> how many
        childless features of the view stand so."""
        return _count_of([each for each in self.node_list()
                          if not each.child_tuple])

    def run_path(self, run):
        """RETURN: str, the TEST directory of 'run', addressed FROM THE
        CALLER'S DIRECTORY (ruled 2026-11-29: one rule for every face
        that prints paths of runs), '/' between, '.' itself."""
        return os.path.relpath(os.path.join(self.top, run.path),
                               self.ground or self.asked) \
                 .replace(os.sep, "/")


def _count_of(node_list):
    """RETURN: dict, IMPLEMENTED, OPEN, OK, FAIL, UNTESTED -> how many of
    the nodes stand so."""
    count_db = dict.fromkeys((IMPLEMENTED, OPEN, OK, FAIL, UNTESTED), 0)
    for each in node_list:
        count_db[each.state.implementation] += 1
        count_db[each.state.verdict] += 1
    return count_db


def view_of(directory, ground=None):
    """
    RETURN: CView, the features of the tree 'directory' stands in, joined
            with every link below their top; paths written from 'ground'
            -- a face passes the caller's directory (one rule for every
            face that prints paths of runs, 2026-11-29) -- else from
            'directory'.

    RAISES: RootConfMissing, where no root bounds the tree; ViewRefused,
            as 'features_of' says.
    """
    asked    = os.path.abspath(directory)
    tree     = features_of(asked)
    relation = relation_of_tree(os.path.dirname(tree.top))
    return _view_joined(tree, relation, asked,
                        os.path.abspath(ground) if ground else asked)


def outside_of(tree, relation):
    """RETURN: list of (path, test, choice, link, why), every link of
    'relation' outside it (spec/46 4.3), directories sorted."""
    old_db, result = old_table_of(tree), []
    for path in sorted(relation.test_directory_db):
        each = relation.test_directory_db[path]
        for test, choice, link in each.link_tuple:
            why = outside_why(tree, link, old_db)
            if why is not None:
                result.append((path, test, choice, link, why))
        for test, choice, link in getattr(each, "name_fault_tuple", ()):
            result.append((path, test, choice, link,
                           OUTSIDE_NAME % link[1:].split(".")[0]))
    return result


def _view_joined(tree, relation, asked, ground):
    """RETURN: CView, 'tree' joined with 'relation' (asked at the top), as
    asked from 'asked'."""
    run_db = relation.run_db()

    def node(feature_id):
        child_list = [node(each) for each in tree.children_of(feature_id)]
        run_tuple  = run_db.get(feature_id, ())
        state      = feature_state(tuple(run.verdict for run in run_tuple),
                                   tuple(each.state for each in child_list))
        leaf_list  = []
        for each in child_list:
            leaf_list += _childless(each)
        count_db = _count_of(leaf_list) if child_list else _count_of(
            [CNode(feature_id, None, (), (), state, {})])
        return CNode(feature_id, tree.entry_db[feature_id], run_tuple,
                     tuple(child_list), state, count_db,
                     tree.published_db.get(feature_id, ""))

    root_tuple = tuple(node(each) for each in tree.root_tuple)
    return CView(relation, tree, root_tuple, tuple(sorted(tree.retired_set)),
                 tuple(outside_of(tree, relation)),
                 os.path.dirname(tree.top), asked, ground)


def _childless(node):
    """RETURN: list of CNode, the childless features at and below
    'node'."""
    if not node.child_tuple: return [node]
    result = []
    for each in node.child_tuple:
        result += _childless(each)
    return result


def view_kept(view, id_set):
    """
    RETURN: CView, 'view' cut to the subtrees of the ids 'id_set': each
            kept with everything below it, the features above it as
            headers -- folded and counted over what is kept -- several a
            union; no outside.
    """
    def kept(node_tuple):
        result = []
        for each in node_tuple:
            if each.id in id_set:
                result.append(each)
                continue
            child_list = kept(each.child_tuple)
            if not child_list: continue
            leaf_list = []
            for child in child_list: leaf_list += _childless(child)
            result.append(CNode(
                each.id, each.entry, (), tuple(child_list),
                feature_state((), tuple(c.state for c in child_list)),
                _count_of(leaf_list), each.published))
        return result

    return CView(view.relation, view.features, tuple(kept(view.root_tuple)),
                 (), (), view.top, view.asked, view.ground)


# -- the label 'f/<id>' ------------------------------------------------------

_feature_label_db = {}


def forget_views():
    """RETURN: None. Drops every feature label answered so far -- for a
    test that rebuilds a tree under one path."""
    _feature_label_db.clear()


def feature_label_case_set(root, name, strict_f=True):
    """
    RETURN: frozenset of (absolute test file, choice), the runs linked to
            the feature the label 'name' ('f/<id>', plan/label) names, or
            to any feature below it -- if success;
            raises SelectionError, else: no readable tree, a definition
            ('+g.m'), a RETIRED feature, or ('strict_f') an id that is
            not known. Not strict, an unknown feature holds no run: a
            derived label of 'HWUT_ROOT/labels.txt' naming it must not
            refuse every selection that never asks for it.
    """
    from .task_list     import SelectionError
    from .tree_explorer import RootConfMissing
    root = os.path.abspath(root)
    mark = (root, name, strict_f)
    if mark in _feature_label_db: return _feature_label_db[mark]
    from .feature_query import parse_query, hit_tuple, QueryError
    text = name[len("f/"):]
    if re.fullmatch(r"\+[A-Za-z0-9_]+", text):
        raise SelectionError("'%s' names a definition: 'f/**%s' is every "
                             "place it holds => hwut.features.tree --list"
                             % (name, text))
    try:
        query = parse_query(text)
    except QueryError as error:
        try:
            new = old_table_of(features_of(root)).get(text)
        except (ViewRefused, RootConfMissing):
            new = None
        if new is not None:
            raise SelectionError("'%s' names no feature -- renamed 'f/%s' "
                                 "=> hwut.features.tree --list"
                                 % (name, new)) from error
        raise SelectionError("'%s': %s" % (name, error)) from error
    try:
        tree = features_of(root)
    except (ViewRefused, RootConfMissing) as refusal:
        if not strict_f:
            _feature_label_db[mark] = frozenset()
            return frozenset()
        raise SelectionError("'%s' asks for a feature: %s"
                             % (name, refusal)) from refusal
    if query.plain_f() and tree.retired_f(query.plain_id()):
        raise SelectionError("'%s' names a RETIRED feature: no longer "
                             "claimed, no run proves it any more" % name)
    try:
        state_of = None
        if state_needed_f(query):
            state_of = {each.id: each.state
                        for each in view_of(root).node_list()}.get
        wanted_id = hit_tuple(query, tree, state_of)
    except QueryError as error:
        if not strict_f:
            _feature_label_db[mark] = frozenset()
            return frozenset()
        new = old_table_of(tree).get(query.plain_id()) \
              if query.plain_f() else None
        raise SelectionError(
            "'%s': %s => hwut.features.tree --list"
            % (name, "'%s' names no feature -- renamed 'f/%s'"
               % (query.plain_id(), new) if new else error)) from error
    top      = os.path.dirname(tree.top)
    relation = relation_of_tree(top)
    wanted   = set()
    for each in wanted_id:
        wanted |= set(tree.subtree_tuple(each))
    case_set = frozenset(
        (os.path.normpath(os.path.join(top, path, test)), choice)
        for path, each in relation.test_directory_db.items()
        for test, choice, linked in each.link_tuple if linked in wanted)
    _feature_label_db[mark] = case_set
    return case_set


def outside_link_list(directory):
    """
    RETURN: list of (path, test, choice, link, why), every link of a test
            run at or below 'directory' -- the path its TEST directory,
            relative to 'directory' -- outside the relation (spec/46 4.3);
            [] where no FEATURES/ governs the tree. Only the runs below
            are read: cheap enough for the end of every 'hwut.run'.

    Raises RootConfMissing where no root bounds the tree, ViewRefused
    where the tree states faults.
    """
    try:
        tree = features_of(directory)
    except ViewRefused as refusal:
        if "=> hwut.features.init" in str(refusal): return []
        raise
    return outside_of(tree, relation_of_tree(os.path.abspath(directory)))


def unproven_by_removal(directory, test, choice=None):
    """
    RETURN: tuple of str, the features left without a linked run where
            'test' of the TEST directory 'directory' -- one 'choice' of
            it where one is named, every choice else -- is removed:
            linked by what goes, by no other run below the tree's top.
            Sorted; empty where no tree stands or the test links none.
    """
    from .tree_explorer import RootConfMissing
    try:
        tree = features_of(directory)
    except (ViewRefused, RootConfMissing):
        return ()
    top  = os.path.dirname(tree.top)
    here = os.path.normpath(os.path.abspath(directory))
    going, staying = set(), set()
    for path, each in relation_of_tree(top).test_directory_db.items():
        same = os.path.normpath(os.path.join(top, path)) == here
        for app, app_choice, feature_id in each.link_tuple:
            if same and app == test \
               and (choice is None or app_choice == choice):
                going.add(feature_id)
            else:
                staying.add(feature_id)
    return tuple(sorted(each for each in going - staying
                        if each in tree.entry_db))
