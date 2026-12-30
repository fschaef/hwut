"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE REQUIREMENT IDS A PROJECT'S LINKS ARE CHECKED AGAINST --
         'HWUT_ROOT/requirement_db.csv' (spec/47 section 1), the contract
         between hwut, which reads it, and whatever writes it: hwurq from
         its tree, or a requirements tool's export.

    source_of(directory)       -> str          the file, absolute
    feature_db_of(directory)   -> CFeatureDb   read, or None (no file)

WHERE (1.1): the NEAREST 'HWUT_ROOT/setup.conf' bounds the project
(intend/45 R-2); its 'requirements { source: "<file>" }' names the file,
relative to 'HWUT_ROOT/', "requirement_db.csv" where it names none. A root
above the nearest one is beyond the radar.

THE FORMAT (1.2, ruled 2026-11-30 by voice): one row per requirement;
nobody edits it by hand.

    reqif_id ; (requirement)
    HWUT-0001 ; demo.rust.compare.exact_comparison
    HWUT-0002 ; game.physics.thrust:timestep
    SR-4711   ;

    - THE ReqIF ID IS OBLIGATORY: the interface to DOORS and its kin, and
      what hwurq's own ReqIF export carries; the REQUIREMENT ID, hwurq's
      readable name of it, is optional -- '(requirement)' says so
    - A LINK NAMES A ROW by either: 'SR-4711' or 'play.ship.coast';
      '~play.ship.coast' names the requirement column alone ('~', home: the
      name hwurq gives) -- optional, for the reader
    - one text is never a ReqIF id in one row and a requirement id in another
      (a link would be ambiguous): a FAULT
    - ';' separates, blanks around a cell are trimmed
    - '#' at the start of a line is a comment, an empty line nothing
    - an id is FREE: any character but ';', a line break, '"' and a
      leading '~'; unique in its column; two differing by case only are a
      FAULT (file systems that ignore case); a definition ('+G...') is no
      row -- a link names implementations
    - full ids in every row (intend/48); sorted by ReqIF id, code point
      -- a row out of order is a NOTE, never a refusal

A FAULTY FILE IS NOT USED (1.3): its faults, each with file and line,
are said once, and no link is checked -- as without a file (2.7).
______________________________________________________________________________
"""
import os
import fnmatch
from   dataclasses import dataclass

from hwut.auxiliary.no_entry import RECORD_DIRECTORY_NAME, ROOT_CONF_NAME
from hwut.auxiliary.requirement_spelling import (refusal_text, OLD_DB_NAME,
                                                  OLD_TABLE_NAME
                                                  as OLD_SPELLING_TABLE_NAME)

#  THE DEFAULT NAME of the file and its header (spec/47 1.1, 1.2).
FEATURE_DB_NAME   = "requirement_db.csv"
HEADER_TUPLE      = ("reqif_id", "(requirement)")
HEADER_TEXT       = "reqif_id ; (requirement)"

#  THE MARK OF THE FEATURE COLUMN in a link: '~play.ship.coast'.
FEATURE_MARK      = "~"

#  THE OLD SPELLINGS (spec/47 2.6): a link judged in an old spelling is
#  refused with its new id. hwut's, beside the root conf.
OLD_TABLE_NAME    = "requirement-old-to-new.csv"

#  THE WAYS OUT, as a refusal or a hint names them (spec/47 2.1).
#  BOTH CAUSES (the list of errors, D-98): after 'hwurq.retire' the file is
#  fresh, and it is the link that names what is gone.
STALE_HINT = ("HINT  %s may be stale ('hwurq.sync' writes it anew), or the "
              "requirement was retired ('hwut.sanitize.propose --relations' "
              "says what to do with its links)")

#  WHY A LINK NAMES NO FEATURE, as the page says it.
OUTSIDE_UNKNOWN    = "names no requirement"
OUTSIDE_DEFINITION = "a definition -- links name implementations"
OUTSIDE_NAME       = "no 'hwut.conf' above names '$%s'"


class FeatureDbFault(Exception):
    """The file stands and is faulty: the text names every fault, each
    with file and line, and says that no link is checked."""


@dataclass(frozen=True)
class CFeatureDb:
    """The rows of one 'requirement_db.csv': where it stands (absolute), the
    rows (reqif id, requirement id or '') sorted by ReqIF id, the NOTEs its
    reading raised (rows out of order)."""
    path:       str
    row_tuple:  tuple                    # of (reqif_id, feature)
    note_tuple: tuple = ()               # of str

    @property
    def id_tuple(self):
        """RETURN: tuple of str, the ReqIF ids -- one per row -- sorted."""
        return tuple(reqif for reqif, _ in self.row_tuple)

    @property
    def name_tuple(self):
        """RETURN: tuple of str, every text a link may write: the ReqIF ids
        and the requirement ids, sorted."""
        return tuple(sorted(set(self.id_tuple)
                            | {feature for _, feature in self.row_tuple
                               if feature}))

    def _db(self):
        """RETURN: [0] dict, ReqIF id -> requirement id; [1] dict, requirement id
        -> ReqIF id."""
        cached = self.__dict__.get("_db_cache")
        if cached is None:
            cached = (dict(self.row_tuple),
                      {feature: reqif for reqif, feature in self.row_tuple
                       if feature})
            object.__setattr__(self, "_db_cache", cached)
        return cached

    def row_of(self, link):
        """
        RETURN: str, the ReqIF id of the row the link text 'link' names --
                its ReqIF id or its requirement id; '~<requirement id>' the
                requirement column alone -- if success;
                None, else.
        """
        reqif_db, feature_db = self._db()
        if link.startswith(FEATURE_MARK):
            return feature_db.get(link[1:])
        if link in reqif_db: return link
        return feature_db.get(link)

    def known_f(self, link):
        """RETURN: True, 'link' names a row of the file; False else."""
        return self.row_of(link) is not None

    def feature_of(self, reqif):
        """RETURN: str, the requirement id of the row 'reqif'; '' where it
        has none."""
        return self._db()[0].get(reqif, "")

    def shown(self, reqif):
        """RETURN: str, a row as a page names it: 'SR-4711' or
        'HWUT-0001 (play.ship.coast)'."""
        feature = self.feature_of(reqif)
        return "%s (%s)" % (reqif, feature) if feature else reqif

    def glob_tuple(self, pattern):
        """
        RETURN: tuple of str, the ReqIF ids of the rows 'pattern' selects,
                sorted: by either column, '~' the requirement column alone;
                '*' and '?' as fnmatch -- '*' crosses '.' and ':' -- and
                '[' a letter like any other (spec/47 2.2).
        """
        feature_only_f = pattern.startswith(FEATURE_MARK)
        if feature_only_f: pattern = pattern[1:]
        if not any(each in pattern for each in "*?"):
            found = self.row_of(FEATURE_MARK + pattern if feature_only_f
                                else pattern)
            return (found,) if found is not None else ()
        literal = pattern.replace("[", "[[]")
        return tuple(reqif for reqif, feature in self.row_tuple
                     if (not feature_only_f
                         and fnmatch.fnmatchcase(reqif, literal))
                     or (feature and fnmatch.fnmatchcase(feature, literal)))


def root_of(directory):
    """
    RETURN: str, the ABSOLUTE directory of the nearest 'HWUT_ROOT/setup.conf'
            above (or at) 'directory' -- the project whose requirement ids
            govern it.

    Raises RootConfMissing where no root bounds 'directory'.
    """
    from .tree_explorer import root_conf_directory
    return root_conf_directory(os.path.abspath(directory))


def source_of(directory):
    """
    RETURN: str, the ABSOLUTE path of the file of requirement ids governing
            'directory': 'requirements.source' of the nearest root conf,
            relative to 'HWUT_ROOT/', "requirement_db.csv" where it names none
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
        spec, _app_db, _fault_list = reader.read_conf(text, ROOT_CONF_NAME,
                                                   root, setup_f=True)
        name = getattr(spec, "feature_source", None) if spec else None
    except OSError:
        pass
    return os.path.normpath(os.path.join(root, RECORD_DIRECTORY_NAME,
                                         name or FEATURE_DB_NAME))


def shown_of(path):
    """RETURN: str, the file of ids 'path' as a message names it: FROM THE
    ROOT of its project ('HWUT_ROOT/requirement_db.csv'), '/' between -- the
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
    RETURN: CFeatureDb, the rows 'path' holds -- its messages naming it
            'shown' ('path' as it stands where None) -- if success;
            None, no file stands at 'path';
            raises FeatureDbFault, else -- every fault named with file and
            line: a header that is not 'reqif_id ; (requirement)', a row
            without ';' or with another number of cells, no ReqIF id, an
            id with '"' or a leading '~', an id twice in its column, one
            text a ReqIF id in one row and a requirement id in another, two
            ids that differ by case only, a definition ('+...').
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
    row_list     = []
    line_of      = {}            # (column, text) -> line
    folded_db    = {}            # casefolded text -> (column, text)
    header_f     = False
    column_name  = ("ReqIF id", "requirement id")

    def text_fault(where, text, column):
        """RETURN: str, the fault of the id 'text' in 'column' (0, 1);
        None where it is sound -- and then it is recorded."""
        if '"' in text:
            return ("%s: '%s' holds '\"' -- an id holds any letter but "
                    "';', '\"' and a line break" % (where, text))
        if text.startswith(FEATURE_MARK):
            return ("%s: '%s' begins with '~' -- in a link it marks the "
                    "requirement column" % (where, text))
        if text.startswith("+"):
            return ("%s: '%s' is a definition -- a row names an "
                    "implementation, as a link does" % (where, text))
        for other in (0, 1):
            if (other, text) in line_of:
                if other == column:
                    return ("%s: '%s' twice -- first at line %i"
                            % (where, text, line_of[(other, text)]))
                return ("%s: '%s' is a %s here and a %s at line %i -- a "
                        "link naming it would be ambiguous"
                        % (where, text, column_name[column],
                           column_name[other], line_of[(other, text)]))
        folded = text.casefold()
        if folded in folded_db:
            other_column, other = folded_db[folded]
            return ("%s: '%s' and '%s' (line %i) differ by case only -- "
                    "one file on a file system that ignores case"
                    % (where, text, other, line_of[(other_column, other)]))
        return None

    for number, line in enumerate(line_list, 1):
        if not line.strip() or line.lstrip().startswith("#"): continue
        where = "%s:%i" % (shown, number)
        if ";" not in line:
            fault_list.append("%s: no ';' -- a row is 'reqif_id ; "
                              "(requirement)'" % where)
            continue
        cell_tuple = tuple(each.strip() for each in line.split(";"))
        if not header_f:
            header_f = True
            if cell_tuple != HEADER_TUPLE:
                fault_list.append("%s: the header is '%s', not '%s'"
                                  % (where, line.strip(), HEADER_TEXT))
            continue
        if len(cell_tuple) != 2:
            fault_list.append("%s: %i cells -- a row is 'reqif_id ; "
                              "(requirement)'" % (where, len(cell_tuple)))
            continue
        reqif, feature = cell_tuple
        if not reqif:
            fault_list.append("%s: no ReqIF id -- it is obligatory%s"
                              % (where, " ('%s' has none)" % feature
                                 if feature else ""))
            continue
        fault = text_fault(where, reqif, 0)
        if fault is None and feature and feature != reqif:
            fault = text_fault(where, feature, 1)
        if fault is not None:
            fault_list.append(fault)
            continue
        if row_list and reqif < row_list[-1][0]:
            note_list.append("NOTE  %s: '%s' stands after '%s' -- the rows "
                             "are sorted by ReqIF id"
                             % (where, reqif, row_list[-1][0]))
        row_list.append((reqif, feature))
        for column, text in ((0, reqif), (1, feature)):
            if not text: continue
            line_of[(column, text)] = number
            folded_db.setdefault(text.casefold(), (column, text))
    if not header_f:
        fault_list.append("%s: no header -- the first row is '%s'"
                          % (shown, HEADER_TEXT))
    if fault_list:
        raise FeatureDbFault("FAULT: '%s' is not used, no link is checked "
                             "{\n%s\n}" % (shown, "\n".join(
                                 "    " + each for each in fault_list)))
    return CFeatureDb(os.path.abspath(path), tuple(sorted(row_list)),
                      tuple(note_list))


_db_cache = {}


def feature_db_of(directory):
    """
    RETURN: CFeatureDb, the ids governing 'directory', if success;
            None, no file of requirement ids stands (no link is checked);
            raises FeatureDbFault, the file is faulty;
            raises RootConfMissing, no root bounds 'directory'.

    Read once per file and state (size, time): a face asks again freely.
    """
    path = source_of(directory)
    old_fault = _old_name_fault(path)
    if old_fault is not None: raise FeatureDbFault(old_fault)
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


def _old_name_fault(path):
    """
    RETURN: str, the refusal where a file of 'HWUT_ROOT/' stands under its
            old name and none under the new (intend/64 T-2): the requirement
            ids of 'path', or the old spellings, under the old name
            'auxiliary/requirement_spelling.py' holds -- named with its
            successor;
            None, else.
    """
    record = os.path.dirname(path)
    for new, old in ((path, os.path.join(record, OLD_DB_NAME)),
                     (os.path.join(record, OLD_TABLE_NAME),
                      os.path.join(record, OLD_SPELLING_TABLE_NAME))):
        if os.path.basename(new) not in (FEATURE_DB_NAME, OLD_TABLE_NAME):
            continue                     # a 'source' of its own naming
        if os.path.isfile(old) and not os.path.isfile(new):
            return ("FAULT: '%s' is not used, no link is checked -- %s"
                    % (shown_of(old), refusal_text(os.path.basename(old))))
    return None


def features_directory_f(directory):
    """RETURN: True, a 'HWUT_ROOT/REQUIREMENTS/' stands at the root of
    'directory' -- hwurq's, never read here (spec/47 2.1: the HINT looks
    only whether it exists); False else, or where no root bounds it."""
    from .tree_explorer import RootConfMissing
    try:
        root = root_of(directory)
    except RootConfMissing:
        return False
    return os.path.isdir(os.path.join(root, RECORD_DIRECTORY_NAME,
                                      "REQUIREMENTS"))


def old_table_of(directory):
    """RETURN: dict, old id -> new id, what 'HWUT_ROOT/requirement-old-to-new.csv'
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


def nearest_id_tuple(db, word):
    """
    RETURN: tuple of str, the ids of 'db' nearest 'word', at most three:
            THE SIBLINGS FIRST (book D-91) -- the ids beside it under the
            same id above (a detail: the details), those near it by the
            last step, else the three nearest of them (an id renamed, not
            misspelt); without siblings, the ids near it among every id;
            () where none is near.

    THE ONE LIST OF "NEAREST": the run's LINK ERROR and the proposal of
    'hwut.sanitize.propose --relations' name the same ids (book D-97).
    """
    from .suggestion import distance_of, nearest_tuple
    if word.startswith(FEATURE_MARK): word = word[1:]
    parent, step, cut = _parent_and_step(word)
    sibling_list = []
    if parent:
        for each in db.name_tuple:
            each_parent, _each_step, each_cut = _parent_and_step(each)
            if each_parent == parent and each_cut == cut:
                sibling_list.append(each)
    if sibling_list:
        step_db = {_parent_and_step(each)[1]: each for each in sibling_list}
        near = nearest_tuple(step, sorted(step_db))
        if near: return tuple(step_db[each] for each in near)
        ranked = sorted(sibling_list, key=lambda each: (
            distance_of(step, _parent_and_step(each)[1]), each))
        return tuple(ranked[:3])
    return tuple(nearest_tuple(word, list(db.name_tuple)))


def nearest_text(db, word):
    """
    RETURN: str, ' -- did you mean ...?' for the ids 'nearest_id_tuple'
            names; '' where none is near.
    """
    from .suggestion import _listed
    near = nearest_id_tuple(db, word)
    return " -- did you mean %s?" % _listed(near) if near else ""


def outside_why(db, link, old_db=None):
    """
    RETURN: str, why the link 'link' (resolved) names no requirement: a
            definition, or no row of 'db' -- the new id where the old
            spellings know the old one, else the nearest ids
            None, it names a row of 'db'.
    """
    if db.known_f(link):     return None
    if link.startswith("+"): return OUTSIDE_DEFINITION
    if link.startswith(FEATURE_MARK) and db.known_f(link[1:]):
        return OUTSIDE_UNKNOWN + " -- '%s' is a ReqIF id; '~' names the " \
               "requirement column" % link[1:]
    new = (old_db or {}).get(link)
    if new is not None:
        return OUTSIDE_UNKNOWN + " -- renamed '%s'" % new
    return OUTSIDE_UNKNOWN + nearest_text(db, link)
