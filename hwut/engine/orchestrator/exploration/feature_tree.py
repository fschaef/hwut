"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE FEATURE TREE, 'HWUT_ROOT/FEATURES/', read and expanded
         (spec/46-feature-tree-stage-1; intend/46). Replaces the forest
         file and the doc file.

    read_tree(record_directory)  -> CTree | None     (raises TreeFault)

    HWUT_ROOT/FEATURES/                    features
    HWUT_ROOT/FEATURES/GENERIC_FEATURES/   generic features, flat
    HWUT_ROOT/FEATURES/DOCUMENTS.conf      '@name' -> document
    HWUT_ROOT/FEATURES/PUBLISHED.csv       internal id ; published id
    HWUT_ROOT/RETIRED_FEATURES/            same structure, retired

AN ENTRY OF A DIRECTORY D (spec 1.2):
    this.txt              the description of D's feature
    this-is-<G>.txt       D's feature derives from generic feature G
    <m>-in-this.txt       D's own description of member <m> of its generic
    <name>.txt            a feature '<name>', child of D
    <name>/               a feature '<name>', child of D, with children
Anything else is a FAULT. Every listing is read sorted by name.

TWO SPACES (S-j). The DEFINITION ids name what is written: 'a.b' for
'FEATURES/a/b.txt', '+g.m' for 'GENERIC_FEATURES/g/m.txt'. The
IMPLEMENTATION ids name the EXPANDED tree (spec 3.3): where a directory
derives from G, every member of G stands below it, defined by the
member's definition id -- inherited, or overridden by '<m>-in-this.txt'.
A singleton's id is both. A detail '[x]' of a text is '<id>:x' in both.

ALL FAULTS of one reading are collected and raised together (spec 6): a
tree with a fault is not read.
______________________________________________________________________________
"""
import os
import re
import unicodedata
from   dataclasses import dataclass, field, replace

FEATURES_NAME         = "FEATURES"
RETIRED_NAME          = "RETIRED_FEATURES"
GENERIC_NAME          = "GENERIC_FEATURES"
DOCUMENTS_NAME        = "DOCUMENTS.conf"
PUBLISHED_NAME        = "PUBLISHED.csv"
OLD_TABLE_NAME        = "feature-old-to-new.csv"
ATTRIBUTES_NAME       = "ATTRIBUTES.conf"
MATRIX_NAME           = "MATRIX.csv"
RESERVED_SET          = frozenset((GENERIC_NAME, DOCUMENTS_NAME,
                                   PUBLISHED_NAME, ATTRIBUTES_NAME,
                                   MATRIX_NAME))

#  HOW AN IMPLEMENTATION ID CAME TO BE.
WRITTEN   = "written"      # a file or directory below FEATURES/
INHERITED = "inherited"    # a member of a generic feature, not written
OVERRIDE  = "override"     # a member described by '<m>-in-this.txt'
DETAIL    = "detail"       # '[label]' in a feature's text

NAME_RE      = re.compile(r"[A-Za-z0-9_]+\Z")
_THIS_IS_RE  = re.compile(r"this-is-([A-Za-z0-9_]+)\.txt\Z")
_IN_THIS_RE  = re.compile(r"([A-Za-z0-9_]+)-in-this\.txt\Z")
_FILE_RE     = re.compile(r"([A-Za-z0-9_]+)\.txt\Z")
_UPPER_RE    = re.compile(r"[A-Z][A-Z0-9_]*(\.[A-Za-z]+)?\Z")
DETAIL_RE    = re.compile(r"^ ?\[([A-Za-z0-9_]+)\](?: |$)")
_WINDOWS_SET = frozenset(["con", "prn", "aux", "nul"]
                         + ["com%i" % i for i in range(1, 10)]
                         + ["lpt%i" % i for i in range(1, 10)])
#  A MARK in a text (spec 2.2). A key and a document name follow the key
#  alphabet; a reference names an id, '+' for a definition, ':label'.
_KEY_RE      = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_REF_RE      = re.compile(r"\[\[(\+?[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*"
                          r"(?::[A-Za-z0-9_]+)?)\]\]")
PUBLISHED_RE = re.compile(r"[A-Za-z0-9_.:\-]+\Z")


class TreeFault(Exception):
    """The tree cannot be read. 'fault_tuple' holds every CFault found;
    the text lists them, one per line."""

    def __init__(self, fault_list):
        self.fault_tuple = tuple(sorted(fault_list,
                                        key=lambda f: (f.path, f.code)))
        super().__init__("\n".join(str(each) for each in self.fault_tuple))


@dataclass(frozen=True)
class CFault:
    """One fault: its code 'F-<n>' (spec 6), the path below 'HWUT_ROOT/'
    where it stands, what is wrong and what to do."""
    code:    str
    path:    str
    message: str
    remedy:  str = ""

    def __str__(self):
        """RETURN: str, 'FAULT <code>: <path>: <message> => <remedy>'."""
        return "FAULT %s: %s: %s%s" % (self.code, self.path, self.message,
                                      " => " + self.remedy if self.remedy
                                      else "")


@dataclass(frozen=True)
class CMarks:
    """The marks of a text (spec 2.2): keys '#k', documents '@d',
    references '[[r]]', each in order of appearance, without repetition."""
    key_tuple:       tuple = ()
    document_tuple:  tuple = ()
    reference_tuple: tuple = ()


@dataclass(frozen=True)
class CDetail:
    """One detail of a text: its label, its paragraph and its marks."""
    label: str
    text:  str
    marks: CMarks


@dataclass(frozen=True)
class CText:
    """A feature file's text cut into its prose (details removed), its
    details in order and the prose's marks."""
    prose:        str = ""
    detail_tuple: tuple = ()
    marks:        CMarks = CMarks()

    def detail_of(self, label):
        """RETURN: CDetail, the detail 'label'; None, the text holds none."""
        for each in self.detail_tuple:
            if each.label == label: return each
        return None


@dataclass(frozen=True)
class CEntry:
    """One feature of the implementation space.

    'id'             its implementation id
    'definition'     the id of the text that defines it ('+g.m' for a
                     member of a generic feature)
    'kind'           WRITTEN, INHERITED, OVERRIDE, DETAIL
    'text'           its description: the prose (a detail: its paragraph)
    'file'           the file 'text' stands in, below 'HWUT_ROOT/'
    'promise'        for an OVERRIDE, the generic member's text, else ''
    'generic_tuple'  the generic features its directory derives from
    'parent'         the id above it, None for a root
    'child_tuple'    the ids below it: members, own children, details
    'marks'          CMarks of 'text'
    """
    id:            str
    definition:    str
    kind:          str
    text:          str = ""
    file:          str = ""
    promise:       str = ""
    generic_tuple: tuple = ()
    parent:        str | None = None
    child_tuple:   tuple = ()
    marks:         CMarks = CMarks()

    def title(self):
        """RETURN: str, the first non-blank line of the text; '' none."""
        for line in self.text.splitlines():
            if line.strip(): return line.strip()
        return ""

    def body(self):
        """RETURN: str, the text below its title, outer blank lines
        stripped; '' where there is none."""
        line_list = self.text.splitlines()
        while line_list and not line_list[0].strip(): line_list.pop(0)
        return "\n".join(line_list[1:]).strip("\n")


@dataclass(frozen=True)
class CGeneric:
    """One generic feature: its name, its description, its bases in name
    order, its members' definition ids (in expansion order) and where its
    directory stands below 'HWUT_ROOT/'."""
    name:              str
    text:              str
    base_tuple:        tuple
    member_tuple:      tuple
    directory:         str


@dataclass(frozen=True)
class CDocument:
    """One external document of DOCUMENTS.conf: its title and where."""
    name:  str
    title: str = ""
    where: str = ""


@dataclass(frozen=True)
class CTree:
    """What 'HWUT_ROOT/FEATURES/' states, expanded.

    'entry_db'       implementation id -> CEntry, the parent before its
                     children, siblings in tree order
    'root_tuple'     the ids without parent, in name order
    'definition_db'  definition id -> (text, file) of every written text
    'generic_db'     name -> CGeneric
    'retired_set'    the retired implementation ids (spec 3.7)
    'published_db'   implementation id -> published id
    'document_db'    name -> CDocument
    'note_tuple'     what is no fault but worth saying (a directory
                     without description)
    """
    top:           str
    entry_db:      dict
    root_tuple:    tuple
    definition_db: dict = field(default_factory=dict)
    generic_db:    dict = field(default_factory=dict)
    retired_set:   frozenset = frozenset()
    published_db:  dict = field(default_factory=dict)
    document_db:   dict = field(default_factory=dict)
    note_tuple:    tuple = ()
    axis_db:       dict = field(default_factory=dict)
    matrix:        object = None          # feature_attribute.CMatrix

    @property
    def id_set(self):
        """RETURN: frozenset of str, every implementation id."""
        return frozenset(self.entry_db)

    def children_of(self, feature_id):
        """RETURN: tuple of str, the ids directly below 'feature_id'."""
        entry = self.entry_db.get(feature_id)
        return entry.child_tuple if entry else ()

    def subtree_tuple(self, feature_id):
        """RETURN: tuple of str, 'feature_id' and every id below it, the
        parent before its children; empty for an unknown id."""
        if feature_id not in self.entry_db: return ()
        result, stack = [], [feature_id]
        while stack:
            here = stack.pop()
            result.append(here)
            stack.extend(reversed(self.entry_db[here].child_tuple))
        return tuple(result)

    def ancestor_tuple(self, feature_id):
        """RETURN: tuple of str, the ids above 'feature_id', the root
        first; empty for a root or an unknown id."""
        result = []
        entry  = self.entry_db.get(feature_id)
        while entry is not None and entry.parent is not None:
            result.append(entry.parent)
            entry = self.entry_db.get(entry.parent)
        return tuple(reversed(result))

    def retired_f(self, feature_id):
        """RETURN: True, 'feature_id' names a retired feature; False else."""
        return feature_id in self.retired_set

    def deriving_tuple(self, generic):
        """RETURN: tuple of str, the ids of the features whose directory
        derives from 'generic' -- directly or through a generic feature
        derived from it -- in tree order."""
        return tuple(each.id for each in self.entry_db.values()
                     if generic in _closure(each.generic_tuple,
                                            self.generic_db))


# -- reading a text ----------------------------------------------------------

def _unquoted(line):
    """RETURN: str, 'line' with every quoted part ('...', "...") and every
    backticked part blanked: a mark there is literal (S-ah). A "'" after
    a letter or digit is an apostrophe and opens nothing."""
    result, quote = [], None
    for i, letter in enumerate(line):
        if quote is not None:
            result.append(" ")
            if letter == quote: quote = None
            continue
        if letter in "\"`" or (letter == "'" and (i == 0 or
                                                   not line[i-1].isalnum())):
            if line.find(letter, i + 1) != -1:
                quote = letter
                result.append(" ")
                continue
        result.append(letter)
    return "".join(result)


def marks_of(text):
    """RETURN: CMarks, the keys '#k', documents '@d' and references
    '[[r]]' that 'text' holds outside quotes and backticks. '#' before a
    blank (a heading) and '#' or '@' after a letter or digit (an e-mail
    address) make no mark."""
    key_list, document_list, reference_list = [], [], []
    for raw in text.splitlines():
        line = _unquoted(raw)
        for found in _REF_RE.finditer(line):
            if found.group(1) not in reference_list:
                reference_list.append(found.group(1))
        for i, letter in enumerate(line):
            if letter not in "#@": continue
            if i and (line[i-1].isalnum() or line[i-1] in "#@"): continue
            word = _KEY_RE.match(line, i + 1)
            if word is None: continue
            target = key_list if letter == "#" else document_list
            if word.group(0) not in target: target.append(word.group(0))
    return CMarks(tuple(key_list), tuple(document_list),
                  tuple(reference_list))


def text_of(text):
    """
    RETURN: [0] CText, 'text' cut into prose and details (spec 2.1): a
                line '[<label>]' followed by a blank or the line's end
                begins a detail; it ends before the next such line or at
                a blank line.
            [1] list of str, the labels standing twice, in order.
    """
    prose, detail_list, twice = [], [], []
    current = None                                 # [label, lines]
    for line in text.splitlines():
        found = DETAIL_RE.match(line)
        if found is not None:
            current = [found.group(1), [line]]
            if any(each[0] == current[0] for each in detail_list) \
               and current[0] not in twice:
                twice.append(current[0])
            detail_list.append(current)
            continue
        if current is not None and line.strip():
            current[1].append(line)
            continue
        current = None
        prose.append(line)
    while prose and not prose[-1].strip(): prose.pop()
    seen, detail_tuple = set(), []
    for label, line_list in detail_list:
        if label in seen: continue
        seen.add(label)
        first = DETAIL_RE.sub("", line_list[0], count=1)
        body  = "\n".join([first] + line_list[1:]).strip("\n")
        detail_tuple.append(CDetail(label, body, marks_of(body)))
    prose_text = "\n".join(prose).strip("\n")
    return CText(prose_text, tuple(detail_tuple), marks_of(prose_text)), \
           twice


# -- reading directories -----------------------------------------------------

@dataclass
class _CDir:
    """One directory as written: its path below 'HWUT_ROOT/', its
    description file, its 'this-is-' files (generic, file) in name order,
    its overrides (member -> file), its feature files and directories."""
    path:         str
    this_file:    str | None = None
    is_list:      list = field(default_factory=list)
    override_db:  dict = field(default_factory=dict)
    file_db:      dict = field(default_factory=dict)
    dir_db:       dict = field(default_factory=dict)

    def description_file(self):
        """RETURN: str, the file describing the directory's feature; None
        where neither 'this.txt' nor a 'this-is-' file stands."""
        if self.this_file is not None: return self.this_file
        return self.is_list[0][1] if self.is_list else None

    def generic_tuple(self):
        """RETURN: tuple of str, the generic features it derives from."""
        return tuple(name for name, _ in self.is_list)

    def addition_f(self):
        """RETURN: True, it holds a feature of its own (no override)."""
        return bool(self.file_db or self.dir_db)


class _Reader:
    """One reading of a tree: the faults and notes it collects, the texts
    it read."""

    def __init__(self, record_directory):
        self.base        = record_directory
        self.fault_list  = []
        self.note_list   = []
        self.text_db     = {}                     # file -> str

    def fault(self, code, path, message, remedy=""):
        """RETURN: None. Notes one fault."""
        self.fault_list.append(CFault(code, path, message, remedy))

    def read_text(self, path):
        """RETURN: str, the text of 'path' (below the record directory);
        '' where it is not UTF-8 -- a fault noted."""
        if path in self.text_db: return self.text_db[path]
        try:
            with open(os.path.join(self.base, path), encoding="utf-8") as h:
                text = h.read()
        except (OSError, UnicodeDecodeError) as error:
            self.fault("F-1", path, "cannot be read as UTF-8 (%s)" % error,
                       "store it in UTF-8")
            text = ""
        self.text_db[path] = text
        return text

    def name_checked(self, path, name):
        """RETURN: True, 'name' may name a feature (spec 1.1); False, a
        fault noted."""
        if name == "this":
            self.fault("F-8", path, "'this' names no feature",
                       "choose another name")
        elif name.lower() in _WINDOWS_SET:
            self.fault("F-8", path, "'%s' is a name Windows reserves" % name,
                       "choose another name")
        elif unicodedata.normalize("NFC", name) != name:
            self.fault("F-8", path, "'%s' is not in Unicode NFC" % name,
                       "rename it in NFC")
        else:
            return True
        return False

    def scan(self, path, top_f=False, generic_top_f=False):
        """RETURN: _CDir, the directory 'path' (below the record directory)
        as written, its subdirectories scanned; faults noted. 'top_f' for
        FEATURES/ itself (its upper-case entries are hwut's),
        'generic_top_f' for a generic feature's own directory (several
        'this-is-' files are its bases)."""
        result  = _CDir(path)
        lower_db = {}                              # lower name -> name
        for name in sorted(os.listdir(os.path.join(self.base, path))):
            here = path + "/" + name
            full = os.path.join(self.base, here)
            dir_f = os.path.isdir(full)
            if top_f and _UPPER_RE.match(name):
                if name not in RESERVED_SET:
                    self.fault("F-1", here, "upper-case names in %s/ are "
                               "reserved to hwut" % FEATURES_NAME,
                               "write the name in lower case")
                continue
            #  A COMPARATOR SCRIPT of ATTRIBUTES.conf (stage 2, 2.5)
            #  stands in FEATURES/ itself; it is no feature.
            if top_f and not dir_f and name.endswith(".py"):
                continue
            if dir_f:
                if not NAME_RE.match(name):
                    self.fault("F-1", here, "'%s' is no feature directory "
                               "-- a name is '[A-Za-z0-9_]+'" % name,
                               "rename it ('-' -> '_')")
                    continue
                if not self.name_checked(here, name): continue
                self._clash_checked(lower_db, here, name)
                result.dir_db[name] = self.scan(here)
                continue
            if name == "this.txt":
                if top_f:
                    self.fault("F-1", here, "%s/ itself is no feature"
                               % FEATURES_NAME, "move the text into a "
                               "feature's directory")
                    continue
                result.this_file = here
                continue
            found = _THIS_IS_RE.match(name)
            if found is not None:
                result.is_list.append((found.group(1), here))
                continue
            found = _IN_THIS_RE.match(name)
            if found is not None:
                result.override_db[found.group(1)] = here
                continue
            found = _FILE_RE.match(name)
            if found is not None and self.name_checked(here, found.group(1)):
                self._clash_checked(lower_db, here, found.group(1))
                result.file_db[found.group(1)] = here
                continue
            if found is None:
                self.fault("F-1", here, "no entry of a feature directory -- "
                           "'this.txt', 'this-is-<G>.txt', "
                           "'<m>-in-this.txt', '<name>.txt', '<name>/'",
                           "rename it ('-' -> '_') or move it out of "
                           "%s/" % FEATURES_NAME)
        #  ONE STRUCTURE PER FEATURE (S-o); a generic feature's bases apart.
        if not top_f and not generic_top_f:
            if result.this_file and result.is_list:
                self.fault("F-2", path, "'this.txt' beside '%s': two "
                           "descriptions of one feature"
                           % os.path.basename(result.is_list[0][1]),
                           "keep one")
            elif len(result.is_list) > 1:
                self.fault("F-2", path, "%s: one feature, one structure"
                           % ", ".join("'this-is-%s.txt'" % g
                                       for g, _ in result.is_list),
                           "derive one generic feature from both, or make "
                           "the second a member")
        if not top_f and result.description_file() is None:
            self.note_list.append("NOTE: %s: a feature without description "
                                  "-- write 'this.txt'" % path)
        return result

    def _clash_checked(self, lower_db, path, name):
        """RETURN: None. Notes F-8 where 'name' equals a sibling's name
        regardless of case."""
        other = lower_db.get(name.lower())
        if other is not None:
            self.fault("F-8", path, "'%s' and '%s' name one feature on a "
                       "file system that ignores case" % (other, name)
                       if other != name else
                       "'%s' stands as file and as directory" % name,
                       "keep one name")
        else:
            lower_db[name.lower()] = name


# -- the expansion -----------------------------------------------------------

@dataclass(frozen=True)
class _CNode:
    """One node of a feature's structure before ids are given: its name,
    its definition id, its text and file, the definition's text and file
    (differs from it for an override), how it came, the generic features
    it derives from and the nodes below it."""
    name:          str
    definition:    str
    text:          str
    file:          str
    definition_text: str
    kind:          str
    definition_file: str = ""
    generic_tuple: tuple = ()
    child_tuple:   tuple = ()


def _inherited(node):
    """RETURN: _CNode, 'node' and its subtree marked INHERITED."""
    return replace(node, kind=INHERITED,
                   child_tuple=tuple(_inherited(each)
                                     for each in node.child_tuple))


def _closure(generic_tuple, generic_db):
    """RETURN: set of str, 'generic_tuple' and every base below them."""
    result, stack = set(), list(generic_tuple)
    while stack:
        here = stack.pop()
        if here in result: continue
        result.add(here)
        generic = generic_db.get(here)
        if generic is not None: stack.extend(generic.base_tuple)
    return result


def _nearest(word, candidate_list):
    """RETURN: str, ' -- nearest: '<c>'' for the candidate closest to
    'word'; '' where there is none."""
    if not candidate_list: return ""
    from difflib import get_close_matches
    found = get_close_matches(word, candidate_list, n=1, cutoff=0.0)
    return " -- nearest: '%s'" % found[0] if found else ""


class _Expander:
    """The expansion of one tree's structures (spec 3.2-3.6)."""

    def __init__(self, reader, generic_dir_db):
        self.reader         = reader
        self.generic_dir_db = generic_dir_db       # name -> _CDir
        self.member_db      = {}                   # name -> tuple _CNode
        self.busy           = []                   # circle detection

    def members(self, generic):
        """RETURN: tuple of _CNode, members(generic) (spec 3.2); empty
        where it is unknown or closes a circle -- a fault noted."""
        if generic in self.member_db: return self.member_db[generic]
        cdir = self.generic_dir_db.get(generic)
        if cdir is None: return ()
        if generic in self.busy:
            circle = self.busy[self.busy.index(generic):] + [generic]
            self.reader.fault("F-7", cdir.path, "a circle of derivation or "
                              "membership: %s"
                              % " -> ".join("+" + g for g in circle),
                              "cut the circle")
            return ()
        self.busy.append(generic)
        result = self.expand(cdir, "+%s." % generic, cdir.generic_tuple(),
                             generic_f=True)
        self.busy.pop()
        self.member_db[generic] = result
        return result

    def expand(self, cdir, prefix, generic_tuple, generic_f=False):
        """RETURN: tuple of _CNode, the features directly below the
        directory 'cdir': the members of 'generic_tuple' (inherited or
        overridden), then its own children in name order. 'prefix' begins
        the definition ids of its own children. 'generic_f': 'cdir' is a
        generic feature's own directory."""
        reader = self.reader
        member_list, origin_db = [], {}
        for generic in generic_tuple:
            if generic not in self.generic_dir_db:
                reader.fault("F-3", cdir.path + "/this-is-%s.txt" % generic,
                             "'+%s' is no generic feature%s"
                             % (generic, _nearest(generic,
                                                  sorted(self.generic_dir_db))),
                             "write %s/%s/this.txt" % (GENERIC_NAME, generic))
                continue
            for node in self.members(generic):
                if node.name in origin_db:
                    reader.fault("F-7", cdir.path, "member '%s' comes from "
                                 "'+%s' and '+%s'" % (node.name,
                                                      origin_db[node.name],
                                                      generic),
                                 "cut the bases so that one holds it")
                    continue
                origin_db[node.name] = generic
                member_list.append(_inherited(node))
        index_db = {node.name: i for i, node in enumerate(member_list)}
        #  OVERRIDES (S-ag): beside the 'this-is-' file, direct members only.
        for name in sorted(cdir.override_db):
            path = cdir.override_db[name]
            if not cdir.is_list:
                reader.fault("F-4", path, "an override in a directory that "
                             "derives from no generic feature",
                             "write 'this-is-<G>.txt' beside it, or rename "
                             "it '%s.txt'" % name)
                continue
            if name not in index_db:
                reader.fault("F-4", path, "'+%s' has no direct member '%s'%s"
                             % (cdir.generic_tuple()[0], name,
                                _nearest(name, sorted(index_db))),
                             "name a member of the generic feature")
                continue
            node     = member_list[index_db[name]]
            own, _   = text_of(reader.read_text(path))
            promise, _ = text_of(node.definition_text)
            known    = set(each.label for each in promise.detail_tuple)
            for each in own.detail_tuple:
                if each.label not in known:
                    reader.fault("F-10", path, "'[%s]' is no detail of '%s'"
                                 % (each.label, node.definition),
                                 "write a new detail into an addition file")
            member_list[index_db[name]] = replace(
                node, text=reader.read_text(path), file=path, kind=OVERRIDE)
        #  OWN CHILDREN (spec 3.5): never named like a member.
        own_list, derive_db = [], {}
        for name in sorted(set(cdir.file_db) | set(cdir.dir_db)):
            path = cdir.file_db.get(name) or cdir.dir_db[name].path
            if name in index_db:
                if generic_f:
                    reader.fault("F-7", path, "member '%s' is named in '+%s' "
                                 "and in its base '+%s'"
                                 % (name, prefix[1:-1], origin_db[name]),
                                 "rename one")
                else:
                    reader.fault("F-5", path, "'%s' is named like a member "
                                 "of '+%s'" % (name, origin_db[name]),
                                 "write '%s-in-this.txt'" % name)
                continue
            if name in cdir.file_db:
                text = reader.read_text(path)
                own_list.append(_CNode(name, prefix + name, text, path, text,
                                       WRITTEN, path))
                continue
            sub   = cdir.dir_db[name]
            file  = sub.description_file()
            text  = reader.read_text(file) if file else ""
            child = self.expand(sub, prefix + name + ".", sub.generic_tuple())
            own_list.append(_CNode(name, prefix + name, text, file or "",
                                   text, WRITTEN, file or "",
                                   sub.generic_tuple(), child))
            if len(sub.is_list) == 1:
                derive_db.setdefault(sub.is_list[0][0], []).append(sub)
        #  THE NAME RULE (S-t, spec 3.6).
        for generic, sub_list in derive_db.items():
            if len(sub_list) != 1 or generic not in self.generic_dir_db:
                continue
            sub = sub_list[0]
            if sub.addition_f(): continue
            if os.path.basename(sub.path) != generic:
                reader.fault("F-6", sub.path, "it is exactly '+%s', adding "
                             "nothing, and has no twin" % generic,
                             "name it '%s'" % generic)
        return tuple(member_list + own_list)


# -- the whole tree ----------------------------------------------------------

def read_tree(record_directory, dangling_list=None):
    """
    RETURN: CTree, what 'record_directory/FEATURES/' states, expanded
            None, no 'FEATURES/' stands in 'record_directory'
    RAISES: TreeFault, listing every fault of the reading (spec 6).

    'dangling_list', where given, receives (file name, id) for every row
    of MATRIX.csv and line of PUBLISHED.csv that names no feature, in
    place of the fault: how sanitize reads a tree a move by hand left
    behind. The row or line is not read.
    """
    if not os.path.isdir(os.path.join(record_directory, FEATURES_NAME)):
        return None
    reader = _Reader(record_directory)
    top    = reader.scan(FEATURES_NAME, top_f=True)
    generic_dir_db = _generic_dirs(reader, FEATURES_NAME)
    expander = _Expander(reader, generic_dir_db)
    for name in sorted(generic_dir_db):
        expander.members(name)
    node_tuple = expander.expand(top, "", ())
    generic_db, definition_db = _generic_db(reader, expander,
                                            generic_dir_db)
    entry_db = {}
    for node in node_tuple:
        _entered(reader, node, None, None, entry_db, definition_db)
    root_tuple = tuple(node.name for node in node_tuple)
    _case_checked(reader, entry_db)
    document_db = _documents(reader)
    retired     = _retired(reader, entry_db, definition_db, generic_db)
    _file_checked(reader, entry_db, definition_db, document_db, retired)
    published   = _published(reader, entry_db, dangling_list)
    from .feature_attribute import read_axes, read_matrix
    fault_n     = len(reader.fault_list)
    axis_db     = read_axes(record_directory, reader.fault)
    #  A MATRIX IS READ AGAINST AXES THAT STAND: after a fault of
    #  ATTRIBUTES.conf its rows would only repeat it.
    matrix      = read_matrix(record_directory, axis_db, set(entry_db),
                              reader.fault, dangling_list) \
                  if axis_db or fault_n == len(reader.fault_list) else None
    if reader.fault_list: raise TreeFault(reader.fault_list)
    return CTree(record_directory, entry_db, root_tuple, definition_db,
                 generic_db, frozenset(retired), published, document_db,
                 tuple(sorted(set(reader.note_list))), axis_db, matrix)


def _generic_dirs(reader, features_path):
    """RETURN: dict, name -> _CDir of every directory in
    '<features_path>/GENERIC_FEATURES/'; a file there is a fault."""
    path = features_path + "/" + GENERIC_NAME
    result = {}
    if not os.path.isdir(os.path.join(reader.base, path)): return result
    for name in sorted(os.listdir(os.path.join(reader.base, path))):
        here = path + "/" + name
        if not os.path.isdir(os.path.join(reader.base, here)) \
           or not NAME_RE.match(name):
            reader.fault("F-1", here, "%s/ holds one directory per generic "
                         "feature, named '[A-Za-z0-9_]+'" % GENERIC_NAME,
                         "move or rename it")
            continue
        if reader.name_checked(here, name):
            result[name] = reader.scan(here, generic_top_f=True)
    lower_db = {}
    for name in result:
        reader._clash_checked(lower_db, path + "/" + name, name)
    return result


def _generic_db(reader, expander, generic_dir_db):
    """RETURN: [0] dict, name -> CGeneric; [1] dict, definition id ->
    (text, file) of every text the generic features hold, their details
    included."""
    generic_db, definition_db = {}, {}

    def defined(node):
        if node.kind == WRITTEN and node.definition not in definition_db:
            definition_db[node.definition] = (node.definition_text, node.file)
            _detail_definitions(node.definition, node.definition_text,
                                node.file, definition_db)
        for each in node.child_tuple: defined(each)

    for name, cdir in generic_dir_db.items():
        file = cdir.this_file
        text = reader.read_text(file) if file else ""
        definition_db["+" + name] = (text, file or "")
        _detail_definitions("+" + name, text, file or "", definition_db)
        member_list = []
        for node in expander.member_db.get(name, ()):
            defined(node)
            member_list.append(node.definition)
        generic_db[name] = CGeneric(name, text, cdir.generic_tuple(),
                                    tuple(member_list), cdir.path)
    return generic_db, definition_db


def _detail_definitions(definition, text, file, definition_db):
    """RETURN: None. Enters '<definition>:<label>' for every detail of
    'text'."""
    cut, _ = text_of(text)
    for each in cut.detail_tuple:
        definition_db.setdefault(definition + ":" + each.label,
                                 (each.text, file))


def _entered(reader, node, parent, parent_id, entry_db, definition_db):
    """RETURN: None. Enters 'node' below 'parent_id' and everything below
    it, its details included, into 'entry_db'."""
    feature_id = node.name if parent_id is None \
                 else parent_id + "." + node.name
    cut, _ = text_of(node.text)
    if node.kind == WRITTEN:
        definition_db.setdefault(node.definition, (node.text, node.file))
        _detail_definitions(node.definition, node.text, node.file,
                            definition_db)
    #  THE DETAILS of a member are its definition's; an override gives
    #  only their text (spec 3.4).
    promise, _ = text_of(node.definition_text)
    label_source = promise if node.kind == OVERRIDE else cut
    detail_list = []
    for each in label_source.detail_tuple:
        detail = cut.detail_of(each.label)
        file   = node.file if detail else node.definition_file
        detail = detail or each
        detail_list.append(CEntry(feature_id + ":" + each.label,
                                  node.definition + ":" + each.label,
                                  DETAIL, detail.text, file, "", (),
                                  feature_id, (), detail.marks))
    child_id_tuple = tuple(feature_id + "." + each.name
                           for each in node.child_tuple) \
                     + tuple(each.id for each in detail_list)
    entry_db[feature_id] = CEntry(
        feature_id, node.definition, node.kind, cut.prose, node.file,
        promise.prose if node.kind == OVERRIDE else "", node.generic_tuple,
        parent_id, child_id_tuple, cut.marks)
    for each in node.child_tuple:
        _entered(reader, each, node, feature_id, entry_db, definition_db)
    for each in detail_list:
        entry_db[each.id] = each


def _case_checked(reader, entry_db):
    """RETURN: None. Notes F-8 for two implementation ids that differ by
    case only -- a member against an own child, say."""
    seen = {}
    for feature_id, entry in entry_db.items():
        other = seen.setdefault(feature_id.lower(), feature_id)
        if other != feature_id \
           and (entry.kind, entry_db[other].kind) != (WRITTEN, WRITTEN):
            reader.fault("F-8", entry.file or feature_id, "'%s' and '%s' "
                         "differ by case only" % (other, feature_id),
                         "rename one")


def _documents(reader):
    """RETURN: dict, name -> CDocument, what 'FEATURES/DOCUMENTS.conf'
    states; empty where it does not stand. Faults noted (F-11)."""
    path = FEATURES_NAME + "/" + DOCUMENTS_NAME
    if not os.path.isfile(os.path.join(reader.base, path)): return {}
    from ....support.test_writing.python import hwut_hocon
    from .unwrapper import plain_lines
    document, fault_list = hwut_hocon.parse(
        plain_lines(reader.read_text(path)), path)
    for each in fault_list:
        reader.fault("F-11", path, "%s: %s" % (each.position, each.message))
    result = {}
    if fault_list: return result
    for entry in document.entry_list:
        if entry.key != "documents" \
           or not isinstance(entry.node, hwut_hocon.ObjectNode):
            reader.fault("F-11", path, "'%s': only 'documents { ... }' "
                         "stands here" % entry.key,
                         "documents { <name> { title = \"...\"  "
                         "where = \"...\" } }")
            continue
        for item in entry.node.entry_list:
            if not _KEY_RE.fullmatch(item.key) \
               or not isinstance(item.node, hwut_hocon.ObjectNode):
                reader.fault("F-11", path, "'%s' is no document entry"
                             % item.key, "<name> { title = \"...\"  "
                             "where = \"...\" }")
                continue
            value_db = {}
            for each in item.node.entry_list:
                if each.key not in ("title", "where") \
                   or not isinstance(each.node, hwut_hocon.ScalarNode):
                    reader.fault("F-11", path, "'%s.%s': a document has "
                                 "'title' and 'where'" % (item.key,
                                                          each.key))
                    continue
                value_db[each.key] = str(each.node.value)
            result[item.key] = CDocument(item.key, value_db.get("title", ""),
                                         value_db.get("where", ""))
    return result


def _retired(reader, entry_db, definition_db, generic_db):
    """RETURN: set of str, the retired implementation ids (spec 3.7):
    the ids of 'RETIRED_FEATURES/' by path; a file whose feature still
    stands carries retired details only; a retired member of a generic
    feature is retired in every instance. Faults noted (F-9)."""
    base = os.path.join(reader.base, RETIRED_NAME)
    result, definition_set = set(), set()
    if not os.path.isdir(base): return result
    for here, dir_list, file_list in os.walk(base):
        dir_list.sort()
        relative = os.path.relpath(here, reader.base).replace(os.sep, "/")
        for name in sorted(file_list):
            path = relative + "/" + name
            feature_id = _retired_id(path)
            if feature_id is None:
                reader.fault("F-1", path, "no entry of a feature directory",
                             "rename it or move it out of %s/" % RETIRED_NAME)
                continue
            generic_f = feature_id.startswith("+")
            live = feature_id in definition_db if generic_f \
                   else feature_id in entry_db
            cut, _ = text_of(reader.read_text(path))
            label_list = [each.label for each in cut.detail_tuple]
            if live and not label_list:
                reader.fault("F-9", path, "'%s' stands in %s/ and in %s/"
                             % (feature_id, FEATURES_NAME, RETIRED_NAME),
                             "keep one")
                continue
            found = [] if live else [feature_id]
            for label in label_list:
                detail = feature_id + ":" + label
                if (detail in definition_db if generic_f
                    else detail in entry_db):
                    reader.fault("F-9", path, "'%s' stands in %s/ and in "
                                 "%s/" % (detail, FEATURES_NAME,
                                          RETIRED_NAME), "keep one")
                    continue
                found.append(detail)
            (definition_set if generic_f else result).update(found)
    #  A RETIRED MEMBER OF A GENERIC FEATURE: in every instance.
    for definition in definition_set:
        generic, _, member = definition[1:].partition(".")
        if not member: continue
        for entry in entry_db.values():
            if entry.kind == DETAIL: continue
            if generic in _closure(entry.generic_tuple, generic_db):
                result.add(entry.id + "." + member)
    return result


def _retired_id(path):
    """RETURN: str, the id a file below 'RETIRED_FEATURES/' names by its
    path ('+g.m' below its GENERIC_FEATURES/); None, it names none."""
    part_list = path.split("/")[1:]
    generic_f = len(part_list) > 1 and part_list[0] == GENERIC_NAME
    if generic_f: part_list = part_list[1:]
    name = part_list.pop()
    if name == "this.txt" or _THIS_IS_RE.match(name):
        pass
    elif _IN_THIS_RE.match(name):
        part_list.append(_IN_THIS_RE.match(name).group(1))
    elif _FILE_RE.match(name):
        part_list.append(_FILE_RE.match(name).group(1))
    else:
        return None
    if not part_list or not all(NAME_RE.match(each) for each in part_list):
        return None
    return ("+" if generic_f else "") + ".".join(part_list)


def _file_checked(reader, entry_db, definition_db, document_db, retired):
    """RETURN: None. Checks every text read below 'FEATURES/', once per
    file: F-10 for a detail label standing twice; F-11 for an '@name'
    DOCUMENTS.conf does not hold and a '[[ref]]' naming no id."""
    for path in sorted(reader.text_db):
        if not path.startswith(FEATURES_NAME + "/") \
           or not path.endswith(".txt"): continue
        text = reader.text_db[path]
        _, twice = text_of(text)
        for label in twice:
            reader.fault("F-10", path, "the detail '[%s]' stands twice"
                         % label, "a label is unique in its file")
        marks = marks_of(text)
        for name in marks.document_tuple:
            if name not in document_db:
                reader.fault("F-11", path, "'@%s' stands in no %s%s"
                             % (name, DOCUMENTS_NAME,
                                _nearest(name, sorted(document_db))),
                             "enter it in %s/%s" % (FEATURES_NAME,
                                                    DOCUMENTS_NAME))
        for reference in marks.reference_tuple:
            if reference not in entry_db and reference not in definition_db \
               and reference not in retired:
                reader.fault("F-11", path, "'[[%s]]' names no feature%s"
                             % (reference, _nearest(reference,
                                                    sorted(entry_db))),
                             "name an implementation or definition id")


def _published(reader, entry_db, dangling_list=None):
    """RETURN: dict, implementation id -> published id, what
    'FEATURES/PUBLISHED.csv' states; empty where it does not stand.
    Faults noted (F-12)."""
    path = FEATURES_NAME + "/" + PUBLISHED_NAME
    if not os.path.isfile(os.path.join(reader.base, path)): return {}
    result, outside_db = {}, {}
    for line_n, line in enumerate(reader.read_text(path).splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"): continue
        where = "%s:%i" % (path, line_n)
        cell_list = [each.strip() for each in line.split(";")]
        if len(cell_list) != 2 or not all(cell_list):
            reader.fault("F-12", where, "'%s' is no line '<implementation "
                         "id> ; <published id>'" % line.strip())
            continue
        inside, outside = cell_list
        if inside not in entry_db and dangling_list is not None:
            dangling_list.append((PUBLISHED_NAME, inside))
        elif inside not in entry_db:
            reader.fault("F-12", where, "'%s' names no feature%s"
                         % (inside, _nearest(inside, sorted(entry_db))),
                         "name an implementation id")
        elif not PUBLISHED_RE.match(outside):
            reader.fault("F-12", where, "'%s' is no published id -- "
                         "'[A-Za-z0-9_.:-]+'" % outside)
        elif inside in result:
            reader.fault("F-12", where, "'%s' is published twice" % inside,
                         "one line per feature")
        elif outside in outside_db:
            reader.fault("F-12", where, "'%s' is given to '%s' and '%s'"
                         % (outside, outside_db[outside], inside),
                         "one feature per published id")
        else:
            result[inside] = outside
            outside_db[outside] = inside
    return result
