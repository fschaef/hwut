"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE LINKS OF THE TEST RUNS, JUDGED AGAINST THE REQUIREMENT IDS of
         'HWUT_ROOT/requirement_db.csv' (spec/47 section 2) -- what 'hwut.run',
         'hwut.help', 'hwut.remove', the label 'rq/<id|glob>' and the flat
         'hwut.requirements.report' read. hwut knows the ids, nothing of how
         they are structured: no tree, no folding, no attributes.

    link_view_of(directory, ground)     -> CLinkView   the flat report's
    outside_link_list(directory)        the LINK ERRORs below a directory
    unproven_by_removal(dir, test, ...) the ids a removal leaves open
    feature_label_case_set(root, name)  the runs of 'rq/<id|glob>'

THE LINKS are the relation's ('feature_relation': the headers'
'requirements: [...]', '$<name>' resolved through 'names'), read over the
project below its root. A link names a FEATURE where it names a row of
the file; else it is a LINK ERROR -- the nearest ids named, the new id
where the old spellings ('requirement-old-to-new.csv') know it -- the
verdict of its run untouched.

A ROW is named by its ReqIF id or its requirement id ('~<requirement id>' the
requirement column alone); the runs of both are the row's.

THE STATE of a row: IMPLEMENTED where a run links it, OPEN else. Its
verdict, the worst of its runs': fail, then untested, then ok; an open
row is untested.

WITHOUT A FILE no link is checked, 'rq/' is refused naming the file, and
the report says there is no requirement source (spec/47 2.7).
______________________________________________________________________________
"""
import os
from   dataclasses import dataclass

from .feature_db       import (feature_db_of, root_of, source_of, shown_of,
                               old_table_of, outside_why, nearest_text,
                               FeatureDbFault, OUTSIDE_NAME)
from .feature_relation import relation_of_tree, PASS, NO_VERDICT

#  THE STATE AND THE VERDICT of an id, as the report spells them.
IMPLEMENTED = "implemented"
OPEN        = "open"
OK          = "ok"
FAIL        = "fail"
UNTESTED    = "untested"


class LinkRefused(Exception):
    """No requirement ids to judge by: no file stands, or it is faulty. The
    text says which, and what to do."""


@dataclass(frozen=True)
class CFeature:
    """One row of the file: its ReqIF id, its requirement id ('' where none),
    its state, its verdict, its linking runs (feature_relation.CRun),
    walk order -- by either id."""
    id:        str
    name:      str
    state:     str
    verdict:   str
    run_tuple: tuple


@dataclass(frozen=True)
class CLinkView:
    """The ids of one project joined with its links: the file's ids in
    its order, the links that name no id, the runs of a linking TEST
    directory that link none, the relation, where the root stands, and
    the directory the paths are written from."""
    db:            object                # feature_db.CFeatureDb
    feature_tuple: tuple                 # of CFeature, id order
    outside_tuple: tuple                 # of (path, test, choice, link, why)
    unlinked_tuple: tuple                # of (path, test, choice)
    relation:      object                # feature_relation.CRelation
    top:           str
    ground:        str

    def run_path(self, path):
        """RETURN: str, the TEST directory 'path' (as the relation
        addresses it) FROM THE CALLER'S DIRECTORY, '/' between."""
        return os.path.relpath(os.path.join(self.top, path), self.ground) \
                 .replace(os.sep, "/")

    def count_db(self):
        """RETURN: dict, IMPLEMENTED, OPEN, OK, FAIL, UNTESTED -> how many
        ids stand so."""
        count_db = dict.fromkeys((IMPLEMENTED, OPEN, OK, FAIL, UNTESTED), 0)
        for each in self.feature_tuple:
            count_db[each.state]   += 1
            count_db[each.verdict] += 1
        return count_db


def verdict_of(run_tuple):
    """RETURN: str, the verdict of an id linked by 'run_tuple': FAIL where
    a run fails, else UNTESTED where one has no verdict or none links it,
    else OK."""
    verdict_list = [OK if each.verdict == PASS else
                    UNTESTED if each.verdict == NO_VERDICT else FAIL
                    for each in run_tuple]
    if not verdict_list:         return UNTESTED
    if FAIL in verdict_list:     return FAIL
    if UNTESTED in verdict_list: return UNTESTED
    return OK


def db_or_refused(directory):
    """
    RETURN: CFeatureDb, the ids governing 'directory', if success;
            raises LinkRefused, else: no file stands (its name and the
            way out said), or it is faulty (its faults said).

    Raises RootConfMissing where no root bounds 'directory'.
    """
    try:
        db = feature_db_of(directory)
    except FeatureDbFault as fault:
        raise LinkRefused(str(fault)) from fault
    if db is None:
        raise LinkRefused("no requirement source: '%s' does not stand => "
                          "'requirements { source: \"<file>\" }' in "
                          "'HWUT_ROOT/setup.conf', or 'hwurq.sync'"
                          % shown_of(source_of(directory)))
    return db


def outside_of(db, relation, old_db):
    """RETURN: list of (path, test, choice, link, why), every link of
    'relation' that names no id of 'db', directories sorted."""
    result = []
    for path in sorted(relation.test_directory_db):
        each = relation.test_directory_db[path]
        for test, choice, link in each.link_tuple:
            why = outside_why(db, link, old_db)
            if why is not None:
                result.append((path, test, choice, link, why))
        for test, choice, link in getattr(each, "name_fault_tuple", ()):
            result.append((path, test, choice, link,
                           OUTSIDE_NAME % link[1:].split(".")[0]))
    return result


def link_view_of(directory, ground=None):
    """
    RETURN: CLinkView, the ids governing 'directory' joined with every
            link of the project's runs; paths written from 'ground' -- a
            face passes its caller's directory -- else from 'directory'.

    RAISES: RootConfMissing, where no root bounds the tree; LinkRefused,
            as 'db_or_refused' says.
    """
    asked    = os.path.abspath(directory)
    db       = db_or_refused(asked)
    top      = root_of(asked)
    relation = relation_of_tree(top)
    run_db   = {}                # ReqIF id -> runs, by either id
    for link, run_tuple in relation.run_db().items():
        row = db.row_of(link)
        if row is None: continue
        known = run_db.setdefault(row, [])
        known += [run for run in run_tuple if run not in known]
    feature_tuple = tuple(
        CFeature(each, db.feature_of(each),
                 IMPLEMENTED if run_db.get(each) else OPEN,
                 verdict_of(run_db.get(each, ())),
                 tuple(run_db.get(each, ())))
        for each in db.id_tuple)
    unlinked = tuple((path, test, choice)
                     for path in sorted(relation.test_directory_db)
                     if relation.test_directory_db[path].linking_f()
                     for test, choice
                     in relation.test_directory_db[path].unlinked_tuple)
    return CLinkView(db, feature_tuple,
                     tuple(outside_of(db, relation, old_table_of(top))),
                     unlinked, relation, top,
                     os.path.abspath(ground) if ground else asked)


def outside_link_list(directory):
    """
    RETURN: list of (path, test, choice, link, why), every link of a test
            run at or below 'directory' -- the path its TEST directory,
            relative to 'directory' -- that names no requirement id; [] where
            no file of requirement ids stands. Only the runs below are read:
            cheap enough for the end of every 'hwut.run'.

    Raises RootConfMissing where no root bounds the tree, FeatureDbFault
    where the file is faulty.
    """
    db = feature_db_of(directory)
    if db is None: return []
    return outside_of(db, relation_of_tree(os.path.abspath(directory)),
                      old_table_of(directory))


def unproven_by_removal(directory, test, choice=None):
    """
    RETURN: tuple of str, the requirement ids left without a linked run where
            'test' of the TEST directory 'directory' -- one 'choice' of
            it where one is named, every choice else -- is removed:
            linked by what goes, by no other run of the project. Sorted;
            empty where no file of ids stands, it is faulty, or the test
            links none.
    """
    from .tree_explorer import RootConfMissing
    try:
        db = feature_db_of(directory)
        if db is None: return ()
        top = root_of(directory)
    except (FeatureDbFault, RootConfMissing):
        return ()
    here = os.path.normpath(os.path.abspath(directory))
    going, staying = set(), set()
    for path, each in relation_of_tree(top).test_directory_db.items():
        same = os.path.normpath(os.path.join(top, path)) == here
        for app, app_choice, link in each.link_tuple:
            row = db.row_of(link)
            if row is None: continue
            if same and app == test \
               and (choice is None or app_choice == choice):
                going.add(row)
            else:
                staying.add(row)
    return tuple(db.shown(each) for each in sorted(going - staying))


# -- the label 'rq/<id|glob>' -------------------------------------------------

_feature_label_db = {}


def forget_labels():
    """RETURN: None. Drops every requirement label answered so far -- for a
    test that rewrites a file of ids under one path."""
    _feature_label_db.clear()


def label_pattern(name):
    """
    RETURN: [0] str, what the label 'name' ('rq/<id>', 'rq/<glob>',
                'rq/"<id>"') asks for, quotes taken away
            [1] bool, True where it is a glob ('*' or '?' unquoted)
    """
    text = name[len("rq/"):]
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        return text[1:-1], False
    return text, any(each in text for each in "*?")


def feature_label_case_set(root, name, strict_f=True):
    """
    RETURN: frozenset of (absolute test file, choice), the runs linked to
            the ids the label 'name' selects (spec/47 2.2): one id, or
            every id a glob matches -- if success;
            raises SelectionError, else: no file of ids, a faulty one, an
            old spelling (its new id named), or ('strict_f') an id or a
            glob that selects no row (the nearest ids named). Not strict,
            what selects nothing holds no run: a derived label of
            'HWUT_ROOT/labels.txt' naming it must not refuse every
            selection that never asks for it.
    """
    from .task_list     import SelectionError
    from .tree_explorer import RootConfMissing
    root = os.path.abspath(root)
    mark = (root, name, strict_f)
    if mark in _feature_label_db: return _feature_label_db[mark]
    pattern, glob_f = label_pattern(name)
    try:
        db = db_or_refused(root)
    except (LinkRefused, RootConfMissing) as refusal:
        if not strict_f:
            _feature_label_db[mark] = frozenset()
            return frozenset()
        raise SelectionError("'%s' asks for a requirement: %s"
                             % (name, refusal)) from refusal
    found  = db.row_of(pattern)
    wanted = set(db.glob_tuple(pattern)) if glob_f \
             else ({found} if found is not None else set())
    if not wanted:
        if not strict_f:
            _feature_label_db[mark] = frozenset()
            return frozenset()
        new = None if glob_f else old_table_of(root).get(pattern)
        if new is not None:
            raise SelectionError("'%s' names no requirement -- renamed 'rq/%s'"
                                 % (name, new))
        raise SelectionError("'%s' %s%s" % (
            name, "selects no requirement" if glob_f else "names no requirement",
            "" if glob_f else nearest_text(db, pattern)))
    top      = root_of(root)
    relation = relation_of_tree(top)
    case_set = frozenset(
        (os.path.normpath(os.path.join(top, path, test)), choice)
        for path, each in relation.test_directory_db.items()
        for test, choice, linked in each.link_tuple
        if db.row_of(linked) in wanted)
    _feature_label_db[mark] = case_set
    return case_set
