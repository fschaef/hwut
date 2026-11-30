"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE FEATURE IDS A PROJECT'S LINKS ARE CHECKED AGAINST --
         'HWUT_ROOT/feature_db.csv' (spec/47 section 1), the contract
         between hwut, which reads it, and whatever writes it: hwuf from
         its tree, or a requirements tool's export.

    source_of(directory)       -> str          the file, absolute
    feature_db_of(directory)   -> CFeatureDb   read, or None (no file)

WHERE (1.1): the NEAREST 'HWUT_ROOT/setup.conf' bounds the project
(intend/45 R-2); its 'features { source = "<file>" }' names the file,
relative to 'HWUT_ROOT/', "feature_db.csv" where it names none. A root
above the nearest one is beyond the radar.

THE FORMAT (1.2): a projection onto feature ids; nobody edits it by hand.

    feature ; reqif_id
    demo.rust.compare.exact_comparison ;
    game.physics.thrust:timestep       ;

    - the header is exactly 'feature ; reqif_id'; the second column is
      never read: it is a ReqIF export's
    - ';' separates, blanks around a cell are trimmed
    - '#' at the start of a line is a comment, an empty line nothing
    - an id is FREE: any character but ';', a line break and '"'; not
      empty; unique; ids differing by case only are a FAULT (file systems
      that ignore case); a definition ('+G...') is no row -- a link
      names implementations
    - full ids in every row (intend/48); sorted by code point -- a row
      out of order is a NOTE, never a refusal

A FAULTY FILE IS NOT USED (1.3): its faults, each with file and line,
are said once, and no link is checked -- as without a file (2.7).
______________________________________________________________________________
"""
import os
import fnmatch
from   dataclasses import dataclass

from hwut.auxiliary.no_entry import RECORD_DIRECTORY_NAME, ROOT_CONF_NAME
from .suggestion             import did_you_mean

#  THE DEFAULT NAME of the file and its header (spec/47 1.1, 1.2).
FEATURE_DB_NAME   = "feature_db.csv"
HEADER_TUPLE      = ("feature", "reqif_id")
HEADER_TEXT       = "feature ; reqif_id"

#  THE OLD SPELLINGS (spec/47 2.6): a link judged in an old spelling is
#  refused with its new id. hwut's, beside the root conf.
OLD_TABLE_NAME    = "feature-old-to-new.csv"

#  THE WAYS OUT, as a refusal or a hint names them (spec/47 2.1).
STALE_HINT = "HINT  %s may be stale -- 'hwuf.sync' writes it anew"

#  WHY A LINK NAMES NO FEATURE, as the page says it.
OUTSIDE_UNKNOWN    = "names no feature"
OUTSIDE_DEFINITION = "a definition -- links name implementations"
OUTSIDE_NAME       = "no 'hwut.conf' above names '$%s'"


class FeatureDbFault(Exception):
    """The file stands and is faulty: the text names every fault, each
    with file and line, and says that no link is checked."""


@dataclass(frozen=True)
class CFeatureDb:
    """The ids of one 'feature_db.csv': where it stands (absolute), the
    ids sorted, the NOTEs its reading raised (rows out of order)."""
    path:       str
    id_tuple:   tuple                    # of str, sorted
    note_tuple: tuple = ()               # of str

    @property
    def id_set(self):
        """RETURN: frozenset of str, the ids."""
        return frozenset(self.id_tuple)

    def known_f(self, feature_id):
        """RETURN: True, 'feature_id' is a row of the file; False else."""
        return feature_id in self.id_set

    def glob_tuple(self, pattern):
        """
        RETURN: tuple of str, the ids 'pattern' selects, sorted: '*' and
                '?' as fnmatch -- '*' crosses '.' and ':' -- and '[' a
                letter like any other (spec/47 2.2).
        """
        if not any(each in pattern for each in "*?"):
            return (pattern,) if pattern in self.id_set else ()
        literal = pattern.replace("[", "[[]")
        return tuple(each for each in self.id_tuple
                     if fnmatch.fnmatchcase(each, literal))


def root_of(directory):
    """
    RETURN: str, the ABSOLUTE directory of the nearest 'HWUT_ROOT/setup.conf'
            above (or at) 'directory' -- the project whose feature ids
            govern it.

    Raises RootConfMissing where no root bounds 'directory'.
    """
    from .tree_explorer import root_conf_directory
    return root_conf_directory(os.path.abspath(directory))


def source_of(directory):
    """
    RETURN: str, the ABSOLUTE path of the file of feature ids governing
            'directory': 'features.source' of the nearest root conf,
            relative to 'HWUT_ROOT/', "feature_db.csv" where it names none
            or cannot be read (its faults are the exploration's to say).

    Raises RootConfMissing where no root bounds 'directory'.
    """
    from . import reader
    root = root_of(directory)
    name = None
    try:
        with open(os.path.join(root, ROOT_CONF_NAME), encoding="utf-8") \
             as handle:
            text = handle.read()
        spec, _app_db, _fault_list = reader.read_conf(text, ROOT_CONF_NAME)
        name = getattr(spec, "feature_source", None) if spec else None
    except OSError:
        pass
    return os.path.normpath(os.path.join(root, RECORD_DIRECTORY_NAME,
                                         name or FEATURE_DB_NAME))


def shown_of(path):
    """RETURN: str, the file of ids 'path' as a message names it: FROM THE
    ROOT of its project ('HWUT_ROOT/feature_db.csv'), '/' between -- the
    same words wherever the face is called."""
    here = os.path.dirname(os.path.abspath(path))
    while True:
        if os.path.isfile(os.path.join(here, ROOT_CONF_NAME)):
            return os.path.relpath(path, here).replace(os.sep, "/")
        parent = os.path.dirname(here)
        if parent == here: return path
        here = parent


def read_feature_db(path, shown=None):
    """
    RETURN: CFeatureDb, the ids 'path' holds -- its messages naming it
            'shown' ('path' as it stands where None) -- if success;
            None, no file stands at 'path';
            raises FeatureDbFault, else -- every fault named with file and
            line: a header that is not 'feature ; reqif_id', a row without
            ';', an empty id, an id with '"', an id twice, two ids that
            differ by case only, a definition ('+...').
    """
    try:
        with open(path, encoding="utf-8") as handle:
            line_list = handle.read().splitlines()
    except FileNotFoundError:
        return None
    except OSError as error:
        raise FeatureDbFault("FAULT: '%s' cannot be read -- %s => no link "
                             "is checked" % (shown or path, error)) \
              from None

    shown        = shown or path
    fault_list   = []
    note_list    = []
    id_list      = []
    line_of      = {}
    folded_db    = {}
    header_f     = False
    for number, line in enumerate(line_list, 1):
        if not line.strip() or line.lstrip().startswith("#"): continue
        where = "%s:%i" % (shown, number)
        if ";" not in line:
            fault_list.append("%s: no ';' -- a row is 'feature ; reqif_id'"
                              % where)
            continue
        cell_tuple = tuple(each.strip() for each in line.split(";"))
        if not header_f:
            header_f = True
            if cell_tuple != HEADER_TUPLE:
                fault_list.append("%s: the header is '%s', not '%s'"
                                  % (where, line.strip(), HEADER_TEXT))
            continue
        feature_id = cell_tuple[0]
        if not feature_id:
            fault_list.append("%s: an empty id" % where)
        elif '"' in feature_id:
            fault_list.append("%s: '%s' holds '\"' -- an id holds any "
                              "letter but ';', '\"' and a line break"
                              % (where, feature_id))
        elif feature_id.startswith("+"):
            fault_list.append("%s: '%s' is a definition -- a row names an "
                              "implementation, as a link does"
                              % (where, feature_id))
        elif feature_id in line_of:
            fault_list.append("%s: '%s' twice -- first at line %i"
                              % (where, feature_id, line_of[feature_id]))
        elif feature_id.casefold() in folded_db:
            other = folded_db[feature_id.casefold()]
            fault_list.append("%s: '%s' and '%s' (line %i) differ by case "
                              "only -- one file on a file system that "
                              "ignores case" % (where, feature_id, other,
                                                line_of[other]))
        else:
            if id_list and feature_id < id_list[-1]:
                note_list.append("NOTE  %s: '%s' stands after '%s' -- the "
                                 "rows are sorted by id"
                                 % (where, feature_id, id_list[-1]))
            id_list.append(feature_id)
            line_of[feature_id] = number
            folded_db[feature_id.casefold()] = feature_id
    if not header_f:
        fault_list.append("%s: no header -- the first row is '%s'"
                          % (shown, HEADER_TEXT))
    if fault_list:
        raise FeatureDbFault("FAULT: '%s' is not used, no link is checked "
                             "{\n%s\n}" % (shown, "\n".join(
                                 "    " + each for each in fault_list)))
    return CFeatureDb(os.path.abspath(path), tuple(sorted(id_list)),
                      tuple(note_list))


_db_cache = {}


def feature_db_of(directory):
    """
    RETURN: CFeatureDb, the ids governing 'directory', if success;
            None, no file of feature ids stands (no link is checked);
            raises FeatureDbFault, the file is faulty;
            raises RootConfMissing, no root bounds 'directory'.

    Read once per file and state (size, time): a face asks again freely.
    """
    path = source_of(directory)
    try:
        stat = os.stat(path)
        mark = (path, stat.st_size, stat.st_mtime_ns)
    except OSError:
        mark = (path, None, None)
    if mark not in _db_cache:
        try:
            _db_cache[mark] = (read_feature_db(path, shown_of(path)), None)
        except FeatureDbFault as fault:
            _db_cache[mark] = (None, fault)
    found, fault = _db_cache[mark]
    if fault is not None: raise fault
    return found


def features_directory_f(directory):
    """RETURN: True, a 'HWUT_ROOT/FEATURES/' stands at the root of
    'directory' -- hwuf's, never read here (spec/47 2.1: the HINT looks
    only whether it exists); False else, or where no root bounds it."""
    from .tree_explorer import RootConfMissing
    try:
        root = root_of(directory)
    except RootConfMissing:
        return False
    return os.path.isdir(os.path.join(root, RECORD_DIRECTORY_NAME,
                                      "FEATURES"))


def old_table_of(directory):
    """RETURN: dict, old id -> new id, what 'HWUT_ROOT/feature-old-to-new.csv'
    of the root of 'directory' holds (spec/47 2.6); empty where none
    stands or no root bounds it."""
    from .tree_explorer import RootConfMissing
    try:
        path = os.path.join(root_of(directory), RECORD_DIRECTORY_NAME,
                            OLD_TABLE_NAME)
    except RootConfMissing:
        return {}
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


def _parent_and_step(word):
    """RETURN: [0] str, the id above 'word' ('' at the top), [1] str, its
    last step, [2] str, the letter between them ('.' or ':')."""
    base, colon, label = word.partition(":")
    if colon: return base, label, ":"
    parent, _, step = base.rpartition(".")
    return parent, step, "."


def nearest_text(db, word):
    """
    RETURN: str, ' -- did you mean ...?' for the ids nearest 'word': THE
            SIBLINGS FIRST (book D-91) -- the ids beside it under the same
            id above (a detail: the details), those near it by the last
            step, else the three nearest of them (an id renamed, not
            misspelt); without siblings, the ids near it among every id;
            '' where none is near.
    """
    from .suggestion import distance_of, nearest_tuple, _listed
    parent, step, cut = _parent_and_step(word)
    sibling_list = []
    if parent:
        for each in db.id_tuple:
            each_parent, _each_step, each_cut = _parent_and_step(each)
            if each_parent == parent and each_cut == cut:
                sibling_list.append(each)
    if sibling_list:
        step_db = {_parent_and_step(each)[1]: each for each in sibling_list}
        near = nearest_tuple(step, sorted(step_db))
        if near:
            return " -- did you mean %s?" % _listed(tuple(step_db[each]
                                                          for each in near))
        ranked = sorted(sibling_list, key=lambda each: (
            distance_of(step, _parent_and_step(each)[1]), each))
        return " -- did you mean %s?" % _listed(tuple(ranked[:3]))
    return did_you_mean(word, list(db.id_tuple))


def outside_why(db, link, old_db=None):
    """
    RETURN: str, why the link 'link' (resolved) names no feature: a
            definition, or no row of 'db' -- the new id where the old
            spellings know the old one, else the nearest ids
            None, it names a row of 'db'.
    """
    if db.known_f(link):     return None
    if link.startswith("+"): return OUTSIDE_DEFINITION
    new = (old_db or {}).get(link)
    if new is not None:
        return OUTSIDE_UNKNOWN + " -- renamed '%s'" % new
    return OUTSIDE_UNKNOWN + nearest_text(db, link)
