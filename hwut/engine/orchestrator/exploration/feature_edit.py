"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHAT A PLAIN FILE OPERATION CANNOT DO IN ONE STEP (S-z), planned
         whole and then done whole (spec/46-feature-tree-stage-2, 3.1 -
         3.3):

    set_planned(tree, id_tuple, assignment_list)   -> CPlan   matrix rows
    rename_planned(tree, old, new)                 -> CPlan
    retire_planned(tree, feature_id, because="")   -> CPlan
    plan_done(plan)                                -> list of str

A PLAN changes nothing. It holds the moves of files and directories, the
texts of the files to write -- each whole -- and the lines a person reads
before anything is done. A plan for a rename or a retirement is CHECKED
before it is returned: its moves and texts applied to a copy of
'HWUT_ROOT/FEATURES/' and 'RETIRED_FEATURES/', and that copy read. Where
anything is wrong, EditRefused is raised and no file is touched.

WHAT A RENAME FOLLOWS: the file or directory (git's 'mv' where git keeps
it); every link of a test header, written out or through '$name', and a
'names' entry of a 'hwut.conf' where the prefix it names moves; the keys
of MATRIX.csv; the left side of PUBLISHED.csv (the published id stays);
'[[id]]' in the texts; 'f/<query>' in the '[derived]' section of
'HWUT_ROOT/labels.txt' where the query begins with the moved id. A
detail is renamed by its label, inside its file. A generic feature
'+G' takes its directory, every 'this-is-G.txt' and every member named
after it; a member '+G.m' its file and every 'm-in-this.txt'.

WHAT A RETIREMENT DOES: the file or directory moves into
'RETIRED_FEATURES/' at the same path; a detail moves with its label into
the file of the same path there. Links stay. The rows of MATRIX.csv and
the lines of PUBLISHED.csv of the feature and of everything below it go;
the published ids are appended to the retired text ('published as
<id>'), and '--because' as 'retired: <text>'. A member of a generic
feature is retired in the generic: one call, every instance.
______________________________________________________________________________
"""
import os
import re
import shutil
import subprocess
import tempfile
from   dataclasses import dataclass, field, replace

from .feature_tree      import (read_tree, TreeFault, FEATURES_NAME,
                                RETIRED_NAME, GENERIC_NAME, PUBLISHED_NAME,
                                MATRIX_NAME, DETAIL, INHERITED,
                                OVERRIDE, NAME_RE, text_of)
from .feature_attribute import CMatrix, matrix_text


class EditRefused(Exception):
    """The edit cannot be done as asked; nothing was touched. The text
    says why and what to do."""


@dataclass
class CPlan:
    """A planned edit. 'top' the directory that holds 'HWUT_ROOT/'; the
    paths of 'move_list' ((from, to)) and of 'write_db' (path -> text)
    are relative to it, '/' between; 'line_list' what is said before it
    is done; 'change_list' every file and line it changes, for
    '--dry-run'."""
    top:          str
    move_list:    list = field(default_factory=list)
    write_db:     dict = field(default_factory=dict)
    remove_list:  list = field(default_factory=list)
    line_list:    list = field(default_factory=list)
    change_list:  list = field(default_factory=list)


def _record_name(tree):
    """RETURN: str, the name of the record directory ('HWUT_ROOT')."""
    return os.path.basename(os.path.normpath(tree.top))


def _read(top, path):
    """RETURN: str, the text of 'top/path'; '' where it does not stand."""
    try:
        with open(os.path.join(top, path), encoding="utf-8") as handle:
            return handle.read()
    except OSError:
        return ""


def _changed_lines(path, before, after):
    """RETURN: list of str, '<path>:<n>: <old>  ->  <new>' per changed
    line ('-' and '+' alone for a line gone or come)."""
    import difflib
    old, new = before.splitlines(), after.splitlines()
    result = []
    for tag, i0, i1, j0, j1 in difflib.SequenceMatcher(
            None, old, new, autojunk=False).get_opcodes():
        if tag == "equal": continue
        for k in range(max(i1 - i0, j1 - j0)):
            a = old[i0 + k] if i0 + k < i1 else None
            b = new[j0 + k] if j0 + k < j1 else None
            line_n = i0 + k + 1 if a is not None else j0 + k + 1
            if a is None:   result.append("%s:%i: + %s" % (path, line_n, b))
            elif b is None: result.append("%s:%i: - %s" % (path, line_n, a))
            else: result.append("%s:%i: %s  ->  %s" % (path, line_n,
                                                        a.strip(), b.strip()))
    return result


def moved_path(plan, path):
    """RETURN: str, where 'path' stands once the plan's moves are done --
    a file moved, or below a directory moved -- in their order."""
    for source, target in plan.move_list:
        if path == source:
            path = target
        elif path.startswith(source + "/"):
            path = target + path[len(source):]
    return path


def _write_planned(plan, path, after):
    """RETURN: None. 'path' (relative to the plan's top) to be written
    with 'after', where that changes it; its changed lines noted."""
    before = plan.write_db.get(path)
    if before is None: before = _read(plan.top, path)
    if after == before: return
    plan.write_db[path] = after
    #  A FILE WRITTEN TWICE is said once, against what stands.
    plan.change_list = [each for each in plan.change_list
                        if not each.startswith(path + ":")] \
                       + _changed_lines(path, _read(plan.top, path), after)


# -- MATRIX.csv ------------------------------------------------------------------

def _matrix_planned(plan, tree, matrix):
    """RETURN: None. MATRIX.csv to be written as 'matrix' states it."""
    path = "%s/%s/%s" % (_record_name(tree), FEATURES_NAME, MATRIX_NAME)
    _write_planned(plan, path, matrix_text(matrix, tree.axis_db))


def set_planned(tree, id_tuple, assignment_list):
    """
    RETURN: CPlan, MATRIX.csv with the values of 'assignment_list'
            ((axis, value); '' the default) in the row of every id of
            'id_tuple' -- the rows sorted, a row of defaults only dropped;
            its 'line_list' says, per axis and change, '<n> feature(s):
            <axis> <old> -> <new>' and the ids below it

    RAISES: EditRefused, where no axis is defined, an axis is unknown or
            refuses its value: then nothing at all is written.
    """
    from .suggestion        import did_you_mean
    from .feature_attribute import value_of
    if not tree.axis_db:
        raise EditRefused("no axis is defined => FEATURES/ATTRIBUTES.conf: "
                          "feature_attributes { <axis> { ... } }")
    for axis_name, value in assignment_list:
        axis = tree.axis_db.get(axis_name)
        if axis is None:
            raise EditRefused("'%s' is no axis -- axes: %s%s"
                              % (axis_name, ", ".join(tree.axis_db),
                                 did_you_mean(axis_name,
                                              list(tree.axis_db))))
        why = axis.refusal(value)
        if why is not None:
            raise EditRefused("%s: %s => %s" % (axis_name, why,
                                                axis.definition_text()))
    matrix  = tree.matrix or CMatrix((), {})
    row_db  = {key: dict(value) for key, value in matrix.row_db.items()}
    plan    = CPlan(os.path.dirname(os.path.normpath(tree.top)))
    for axis_name, value in assignment_list:
        axis  = tree.axis_db[axis_name]
        group = {}
        for feature_id in id_tuple:
            old = value_of(tree, feature_id, axis) \
                  if feature_id not in row_db \
                  else row_db[feature_id].get(axis_name, "") or axis.default
            new = value or axis.default
            if old == new: continue
            group.setdefault((old, new), []).append(feature_id)
            row = row_db.setdefault(feature_id, {})
            if value: row[axis_name] = value
            else:     row.pop(axis_name, None)
        unchanged = len(id_tuple) - sum(len(each) for each in group.values())
        for (old, new), id_list in sorted(group.items()):
            plan.line_list.append("%i feature(s): %s %s -> %s"
                                  % (len(id_list), axis_name, old or "''",
                                     new or "''"))
            plan.line_list += ["    %s" % each for each in id_list]
        if unchanged:
            plan.line_list.append("%i feature(s): %s unchanged"
                                  % (unchanged, axis_name))
    _matrix_planned(plan, tree, replace(matrix, row_db=row_db))
    return plan


# -- the mapping of a rename --------------------------------------------------

class _Mapping:
    """Old implementation id -> new: whole subtrees moved ('move_db', old
    id -> new id), nodes renamed in place ('step_db', old id -> new last
    step), details relabelled ('label_db', old detail id -> new label)."""

    def __init__(self):
        self.move_db, self.step_db, self.label_db = {}, {}, {}
        self.memo = {}

    def __call__(self, feature_id):
        """RETURN: str, the id 'feature_id' has after the rename."""
        if feature_id in self.memo: return self.memo[feature_id]
        if ":" in feature_id:
            base, _, label = feature_id.partition(":")
            result = self(base) + ":" + self.label_db.get(feature_id, label)
        elif feature_id in self.move_db:
            result = self.move_db[feature_id]
        else:
            parent, _, name = feature_id.rpartition(".")
            name   = self.step_db.get(feature_id, name)
            result = (self(parent) + "." + name) if parent else name
        self.memo[feature_id] = result
        return result

    def definition(self, definition):
        """RETURN: str, a definition id ('+g.m', '+g') after the rename;
        set by 'definition_db' for generic renames."""
        return self.definition_db.get(definition, definition) \
               if hasattr(self, "definition_db") else definition


def _path_of(tree, feature_id):
    """RETURN: str, where the WRITTEN feature 'feature_id' stands below
    the plan's top: 'HWUT_ROOT/FEATURES/a/b' (a directory) or
    '.../a/b.txt'; None where it is not written."""
    base = "%s/%s/%s" % (_record_name(tree), FEATURES_NAME,
                         feature_id.replace(".", "/"))
    top  = os.path.dirname(os.path.normpath(tree.top))
    if os.path.isdir(os.path.join(top, base)):      return base
    if os.path.isfile(os.path.join(top, base + ".txt")): return base + ".txt"
    return None


def _refused_unwritten(tree, feature_id, verb):
    """RETURN: None. RAISES EditRefused where 'feature_id' is a member of
    a generic feature an instance inherits or overrides: it is renamed or
    retired in the generic."""
    entry = tree.entry_db[feature_id]
    if entry.kind in (INHERITED, OVERRIDE):
        raise EditRefused("'%s' is a member of a generic feature, defined "
                          "by '%s' => hwut.features.%s %s ...: one call, "
                          "every instance" % (feature_id, entry.definition,
                                              verb, entry.definition))


def rename_planned(tree, old, new, relation_root=None):
    """
    RETURN: CPlan, the rename of 'old' to 'new' with everything that
            follows it (see the module), checked

    RAISES: EditRefused, where 'old' names nothing that may be renamed,
            'new' is no id or stands already (in FEATURES/ or
            RETIRED_FEATURES/), or the tree after it would not be read;
            nothing is touched.
    """
    from .feature_view import nearest_text
    top     = os.path.dirname(os.path.normpath(tree.top))
    record  = _record_name(tree)
    plan    = CPlan(top)
    mapping = _Mapping()
    mapping.definition_db = {}
    if old == new:
        raise EditRefused("'%s' and '%s' are one id" % (old, new))
    if old.startswith("+"):
        _generic_rename(tree, plan, mapping, old, new)
    elif ":" in old:
        base, _, label = old.partition(":")
        new_base, _, new_label = new.partition(":")
        if old not in tree.entry_db:
            raise EditRefused("'%s' names no detail%s" % (
                old, nearest_text(tree, old)))
        if new_base != base or not NAME_RE.match(new_label or "-"):
            raise EditRefused("a detail is renamed by its label: '%s:"
                              "<label>' => move its paragraph by hand to "
                              "give it to another feature" % base)
        entry = tree.entry_db[old]
        if not entry.file.startswith(FEATURES_NAME + "/") \
           or tree.entry_db[base].kind == INHERITED:
            raise EditRefused("the detail '%s' is written in '%s' => "
                              "hwut.features.rename %s:%s %s:%s"
                              % (old, entry.file, entry.definition
                                 .partition(":")[0], label,
                                 entry.definition.partition(":")[0],
                                 new_label))
        _label_planned(plan, record + "/" + entry.file, label, new_label)
        mapping.label_db[old] = new_label
    else:
        if old not in tree.entry_db:
            if old in tree.retired_set:
                raise EditRefused("'%s' is RETIRED => move it back from "
                                  "%s/ by hand first" % (old, RETIRED_NAME))
            raise EditRefused("'%s' names no feature%s"
                              % (old, nearest_text(tree, old)))
        _refused_unwritten(tree, old, "rename")
        if not all(NAME_RE.match(each) and not each.startswith("this")
                   for each in new.split(".")):
            raise EditRefused("'%s' is no implementation id -- steps "
                              "'[A-Za-z0-9_]+' joined by '.'" % new)
        if new.startswith(old + "."):
            raise EditRefused("'%s' lies below '%s' itself" % (new, old))
        source = _path_of(tree, old)
        if source is None:
            raise EditRefused("'%s' stands in no file of its own" % old)
        target = "%s/%s/%s" % (record, FEATURES_NAME, new.replace(".", "/")) \
                 + (".txt" if source.endswith(".txt") else "")
        plan.move_list.append((source, target))
        mapping.move_db[old] = new
    target_set = {mapping(each) for each in tree.entry_db}
    for each in tree.entry_db:
        moved = mapping(each)
        if moved != each and (moved in tree.entry_db
                              and mapping(moved) == moved
                              or moved in tree.retired_set):
            raise EditRefused("'%s' stands already%s" % (
                moved, " in %s/" % RETIRED_NAME
                if moved in tree.retired_set else ""))
    if len(target_set) != len(tree.entry_db):
        raise EditRefused("the rename would give two features one id")
    _followers_planned(tree, plan, mapping, relation_root or top)
    plan.line_list.insert(0, "rename %s -> %s" % (old, new))
    _checked(tree, plan, {mapping(each) for each in tree.entry_db})
    return plan


def _label_planned(plan, path, label, new_label):
    """RETURN: None. The detail '[label]' of the text 'path' to be
    labelled '[new_label]'."""
    text = plan.write_db.get(path) or _read(plan.top, path)
    cut, _ = text_of(text)
    if cut.detail_of(new_label) is not None:
        raise EditRefused("'[%s]' stands already in '%s'" % (new_label, path))
    after = re.sub(r"(?m)^( ?)\[%s\](?= |$)" % re.escape(label),
                   r"\1[%s]" % new_label, text, count=1)
    _write_planned(plan, path, after)


def _generic_rename(tree, plan, mapping, old, new):
    """RETURN: None. A generic feature '+G' -> '+H', or a member '+G.m' ->
    '+G.n', planned into 'plan' and 'mapping'."""
    record = _record_name(tree)
    if not new.startswith("+"):
        raise EditRefused("'%s' is a definition: its new name is one too, "
                          "'+...'" % old)
    generic, _, member = old[1:].partition(".")
    new_generic, _, new_member = new[1:].partition(".")
    if generic not in tree.generic_db:
        from .suggestion import did_you_mean
        raise EditRefused("'+%s' is no generic feature%s"
                          % (generic, did_you_mean(generic,
                                                   sorted(tree.generic_db))))
    walk_list = []
    for base in (FEATURES_NAME, RETIRED_NAME):
        for here, dir_list, file_list in os.walk(
                os.path.join(plan.top, record, base)):
            dir_list.sort()
            walk_list.append((os.path.relpath(here, plan.top).replace(
                os.sep, "/"), sorted(dir_list), sorted(file_list)))
    if not member:
        if new_member or not NAME_RE.match(new_generic):
            raise EditRefused("'%s' is no generic feature's name -- "
                              "'+[A-Za-z0-9_]+'" % new)
        if new_generic in tree.generic_db:
            raise EditRefused("'+%s' stands already" % new_generic)
        directory_list = []
        for here, dir_list, file_list in walk_list:
            for name in file_list:
                if name == "this-is-%s.txt" % generic:
                    plan.move_list.append((here + "/" + name,
                                           here + "/this-is-%s.txt"
                                           % new_generic))
                    if os.path.basename(here) == generic:
                        directory_list.append(here)
        #  DEEPEST FIRST, so that every path above stays valid; the
        #  generic's own directory last.
        for here in sorted(directory_list, key=lambda p: -p.count("/")):
            plan.move_list.append((here, here.rpartition("/")[0] + "/"
                                   + new_generic))
        plan.move_list.append(("%s/%s/%s/%s" % (record, FEATURES_NAME,
                                                GENERIC_NAME, generic),
                               "%s/%s/%s/%s" % (record, FEATURES_NAME,
                                                GENERIC_NAME, new_generic)))
        for feature_id, entry in tree.entry_db.items():
            if entry.kind != DETAIL and feature_id.rpartition(".")[2] \
               == generic and entry.generic_tuple == (generic,) \
               and entry.parent is not None:
                mapping.step_db[feature_id] = new_generic
        for definition in tree.definition_db:
            if definition == "+" + generic \
               or definition.startswith(("+%s." % generic,
                                         "+%s:" % generic)):
                mapping.definition_db[definition] = \
                    "+" + new_generic + definition[len(generic) + 1:]
        return
    if new_generic != generic or not new_member \
       or not NAME_RE.match(new_member) or "." in member \
       or "." in new_member:
        raise EditRefused("a member of a generic feature is renamed in its "
                          "generic: '+%s.<member>' -> '+%s.<name>'"
                          % (generic, generic))
    source = "%s/%s/%s/%s/%s" % (record, FEATURES_NAME, GENERIC_NAME,
                                 generic, member)
    if os.path.isfile(os.path.join(plan.top, source + ".txt")):
        source_f = True
    elif os.path.isdir(os.path.join(plan.top, source)):
        source_f = False
    else:
        raise EditRefused("'%s' names no direct member of '+%s'"
                          % (old, generic))
    plan.move_list.append((source + (".txt" if source_f else ""),
                           source.rpartition("/")[0] + "/" + new_member
                           + (".txt" if source_f else "")))
    for here, _, file_list in walk_list:
        if "%s-in-this.txt" % member in file_list:
            plan.move_list.append((here + "/%s-in-this.txt" % member,
                                   here + "/%s-in-this.txt" % new_member))
    for feature_id, entry in tree.entry_db.items():
        if entry.definition == old:
            mapping.step_db[feature_id] = new_member
    for definition in tree.definition_db:
        if definition == old or definition.startswith((old + ".",
                                                       old + ":")):
            mapping.definition_db[definition] = new + definition[len(old):]


# -- what follows a rename --------------------------------------------------------

_LINK_LIST_RE = re.compile(r"\bfeatures\s*=\s*\[[^\]]*\]", re.DOTALL)
_QUOTED_RE    = re.compile(r'"([^"]*)"')
_NAMES_RE     = re.compile(r"\bnames\s*=\s*\{[^}]*\}", re.DOTALL)
_REF_RE       = re.compile(r"\[\[(\+?[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*"
                           r"(?::[A-Za-z0-9_]+)?)\]\]")


def _followers_planned(tree, plan, mapping, relation_root):
    """RETURN: None. Everything that names a moved id, planned: links,
    'names', MATRIX.csv, PUBLISHED.csv, '[[id]]', stored queries."""
    record = _record_name(tree)
    _links_planned(tree, plan, mapping, relation_root)
    if tree.matrix is not None \
       and any(mapping(k) != k for k in tree.matrix.row_db):
        matrix = tree.matrix
        _matrix_planned(plan, tree, replace(
            matrix,
            row_db={mapping(k): v for k, v in matrix.row_db.items()},
            comment_db={mapping(k): v for k, v in matrix.comment_db.items()}))
    path = "%s/%s/%s" % (record, FEATURES_NAME, PUBLISHED_NAME)
    text = _read(plan.top, path)
    if text:
        line_list = []
        for line in text.split("\n"):
            inside, mark, outside = line.partition(";")
            if mark and inside.strip() and not inside.lstrip() \
               .startswith("#"):
                moved = mapping(inside.strip())
                line = inside.replace(inside.strip(), moved) + mark + outside
            line_list.append(line)
        _write_planned(plan, path, "\n".join(line_list))

    def reference(match):
        found = match.group(1)
        moved = mapping.definition(found) if found.startswith("+") \
                else mapping(found) if found in tree.entry_db else found
        return "[[%s]]" % moved

    for each in sorted(set(e.file for e in tree.entry_db.values() if e.file)
                       | {f for _, f in tree.definition_db.values() if f}):
        if not each.endswith(".txt"): continue
        path = record + "/" + each
        text = plan.write_db.get(path) or _read(plan.top, path)
        _write_planned(plan, path, _REF_RE.sub(reference, text))
    path = record + "/labels.txt"
    text = _read(plan.top, path)
    if text and "[derived]" in text:
        head, mark, derived = text.partition("[derived]")
        derived = re.sub(r"\bf/([A-Za-z0-9_.]+)",
                         lambda m: "f/" + _prefix_mapped(m.group(1), tree,
                                                         mapping),
                         derived)
        _write_planned(plan, path, head + mark + derived)


def _prefix_mapped(text, tree, mapping):
    """RETURN: str, the plain steps 'text' of a stored query with the
    longest prefix that names a feature mapped."""
    step_list = text.split(".")
    for n in range(len(step_list), 0, -1):
        prefix = ".".join(step_list[:n])
        if prefix in tree.entry_db:
            return ".".join([mapping(prefix)] + step_list[n:])
    return text


def _links_planned(tree, plan, mapping, relation_root):
    """RETURN: None. Every test header whose links name a moved id, and
    every 'hwut.conf' whose 'names' name one, planned."""
    from .tree_explorer     import explore_tree_stream
    from .feature_relation  import link_resolved
    from .                  import amend
    conf_set = set()
    for relative, result in explore_tree_stream(relation_root,
                                                boundary_f=False):
        directory = os.path.normpath(os.path.join(relation_root, relative))
        name_db   = getattr(result.app_set.directory_spec,
                            "feature_name_db", None) or {}
        moved_name_db = {name: mapping(value) for name, value
                         in name_db.items() if value in tree.entry_db
                         and mapping(value) != value}
        if moved_name_db:
            conf_set.add(directory)

        def link_of(raw):
            resolved = link_resolved(raw, name_db)
            if resolved is None or resolved not in tree.entry_db \
               or mapping(resolved) == resolved:
                return None
            moved = mapping(resolved)
            found = re.match(r"\$([A-Za-z_][A-Za-z0-9_]*)", raw)
            if found:
                value = moved_name_db.get(found.group(1),
                                          name_db.get(found.group(1)))
                if moved == value or moved.startswith(value + ".") \
                   or moved.startswith(value + ":"):
                    after = found.group(0) + moved[len(value):]
                    return None if after == raw else after
            return moved

        def quoted(match):
            found = link_of(match.group(1))
            return match.group(0) if found is None else '"%s"' % found

        #  AN APPLICATION'S LINKS IN THE DIRECTORY'S 'hwut.conf'
        #  ('apps { <file> { features = [...] } }').
        conf = os.path.join(directory, "hwut.conf")
        if os.path.isfile(conf):
            with open(conf, encoding="utf-8") as handle:
                before = handle.read()
            _write_planned(plan, os.path.relpath(conf, plan.top)
                           .replace(os.sep, "/"), _LINK_LIST_RE.sub(
                lambda m: _QUOTED_RE.sub(quoted, m.group(0)), before))
        for app in sorted(result.app_set, key=lambda a: a.source_file):
            source = os.path.join(directory, app.source_file)
            try:
                with open(source, encoding="utf-8") as handle:
                    before = handle.read()
            except (OSError, UnicodeDecodeError):
                continue
            container = amend.header_container(before)
            if container is None: continue
            head  = before[container.i_open:container.i_close]
            head  = _LINK_LIST_RE.sub(
                lambda m: _QUOTED_RE.sub(quoted, m.group(0)), head)
            after = before[:container.i_open] + head \
                    + before[container.i_close:]
            _write_planned(plan, os.path.relpath(source, plan.top)
                           .replace(os.sep, "/"), after)
    #  A 'names' ENTRY whose prefix moved: every 'hwut.conf' above the
    #  directories found, rewritten where its value names a moved id.
    seen = set()
    for directory in sorted(conf_set):
        here = directory
        while True:
            conf = os.path.join(here, "hwut.conf")
            if conf not in seen and os.path.isfile(conf):
                seen.add(conf)
                relative = os.path.relpath(conf, plan.top).replace(os.sep,
                                                                   "/")
                before = plan.write_db.get(relative) \
                         or _read(plan.top, relative)

                def value(match):
                    moved = mapping(match.group(1)) \
                            if match.group(1) in tree.entry_db \
                            else match.group(1)
                    return '"%s"' % moved

                after = _NAMES_RE.sub(lambda m: _QUOTED_RE.sub(
                    value, m.group(0)), before)
                _write_planned(plan, relative, after)
            if os.path.normpath(here) == os.path.normpath(plan.top) \
               or os.path.dirname(here) == here:
                break
            here = os.path.dirname(here)


# -- retire -----------------------------------------------------------------------

def retire_planned(tree, feature_id, because=""):
    """
    RETURN: CPlan, the retirement of 'feature_id' (see the module),
            checked

    RAISES: EditRefused, where it names nothing that may be retired, or
            the tree after it would not be read; nothing is touched.
    """
    from .feature_view import nearest_text
    top    = os.path.dirname(os.path.normpath(tree.top))
    record = _record_name(tree)
    plan   = CPlan(top)
    gone   = set()
    tail   = []
    if because: tail.append("retired: %s" % because)
    if feature_id.startswith("+"):
        generic, _, member = feature_id[1:].partition(".")
        if generic not in tree.generic_db or not member or "." in member \
           or ":" in member:
            raise EditRefused("'%s': a generic feature's DIRECT member "
                              "'+G.m' is retired, in every instance" %
                              feature_id)
        source = "%s/%s/%s/%s/%s" % (record, FEATURES_NAME, GENERIC_NAME,
                                     generic, member)
        source += ".txt" if os.path.isfile(os.path.join(top, source + ".txt")) \
                  else ""
        if not os.path.exists(os.path.join(top, source)):
            raise EditRefused("'%s' names no member of '+%s'"
                              % (feature_id, generic))
        for each, entry in tree.entry_db.items():
            if entry.definition == feature_id \
               or entry.definition.startswith((feature_id + ".",
                                               feature_id + ":")):
                gone.add(each)
        _moved_into_retired(plan, record, source, tail)
        for here, _, file_list in os.walk(os.path.join(top, record,
                                                       FEATURES_NAME)):
            if "%s-in-this.txt" % member in file_list:
                path = os.path.relpath(os.path.join(here, "%s-in-this.txt"
                                                    % member), top)
                _moved_into_retired(plan, record, path.replace(os.sep, "/"),
                                    [])
    elif ":" in feature_id:
        base, _, label = feature_id.partition(":")
        entry = tree.entry_db.get(feature_id)
        if entry is None:
            raise EditRefused("'%s' names no detail%s"
                              % (feature_id, nearest_text(tree, feature_id)))
        if tree.entry_db[base].kind in (INHERITED,) \
           or not entry.file.startswith(FEATURES_NAME + "/"):
            raise EditRefused("the detail '%s' is written in '%s' => "
                              "hwut.features.retire %s"
                              % (feature_id, entry.file, entry.definition))
        path = record + "/" + entry.file
        text = _read(top, path)
        kept, paragraph = _detail_cut(text, label)
        _write_planned(plan, path, kept)
        retired = path.replace("%s/%s/" % (record, FEATURES_NAME),
                               "%s/%s/" % (record, RETIRED_NAME), 1)
        before  = _read(top, retired)
        published = [tree.published_db[feature_id]] \
                    if feature_id in tree.published_db else []
        added = paragraph.rstrip("\n") + "\n" + "".join(
            "published as %s\n" % each for each in published) \
            + "".join(each + "\n" for each in tail)
        _write_planned(plan, retired, (before.rstrip("\n") + "\n\n"
                                       if before.strip() else "") + added)
        gone.add(feature_id)
    else:
        if feature_id not in tree.entry_db:
            raise EditRefused("'%s' names no feature%s%s"
                              % (feature_id, nearest_text(tree, feature_id),
                                 " -- it is RETIRED already"
                                 if feature_id in tree.retired_set else ""))
        _refused_unwritten(tree, feature_id, "retire")
        source = _path_of(tree, feature_id)
        if source is None:
            raise EditRefused("'%s' stands in no file of its own"
                              % feature_id)
        gone |= set(tree.subtree_tuple(feature_id))
        _moved_into_retired(plan, record, source,
                            ["published as %s" % tree.published_db[each]
                             for each in sorted(gone)
                             if each in tree.published_db] + tail)
    published = [tree.published_db[each] for each in sorted(gone)
                 if each in tree.published_db]
    if feature_id.startswith("+") and published:
        plan.line_list.append("published ids withdrawn: %s"
                              % ", ".join(published))
    if tree.matrix is not None and gone & set(tree.matrix.row_db):
        _matrix_planned(plan, tree, replace(
            tree.matrix,
            row_db={k: v for k, v in tree.matrix.row_db.items()
                    if k not in gone},
            comment_db={k: v for k, v in tree.matrix.comment_db.items()
                        if k not in gone}))
    path = "%s/%s/%s" % (record, FEATURES_NAME, PUBLISHED_NAME)
    text = _read(top, path)
    if text:
        _write_planned(plan, path, "\n".join(
            line for line in text.split("\n")
            if line.partition(";")[0].strip() not in gone
            or not line.partition(";")[1]))
    plan.line_list.insert(0, "retire %s -- %i feature(s)" % (feature_id,
                                                             len(gone)))
    _checked(tree, plan, set(tree.entry_db) - gone)
    return plan


def _moved_into_retired(plan, record, source, tail):
    """RETURN: None. 'source' (a file or directory below FEATURES/) to be
    moved to the same path below RETIRED_FEATURES/, 'tail' lines appended
    to its text (a directory's description file)."""
    target = source.replace("%s/%s/" % (record, FEATURES_NAME),
                            "%s/%s/" % (record, RETIRED_NAME), 1)
    if os.path.isfile(os.path.join(plan.top, target)) \
       and source.endswith(".txt"):
        #  THE RETIRED FILE HOLDS RETIRED DETAILS ALREADY: the text
        #  joins it, the file below FEATURES/ goes.
        before = _read(plan.top, target)
        plan.write_db[target] = _read(plan.top, source).rstrip("\n") \
            + "\n\n" + before.rstrip("\n") + "\n" \
            + "".join(each + "\n" for each in tail)
        plan.remove_list.append(source)
        plan.change_list.append("%s: joined by %s" % (target, source))
        return
    if os.path.exists(os.path.join(plan.top, target)):
        raise EditRefused("'%s' stands already => join the two by hand"
                          % target)
    plan.move_list.append((source, target))
    if not tail: return
    if source.endswith(".txt"):
        text_path = target
        before    = _read(plan.top, source)
    else:
        name_list = sorted(os.listdir(os.path.join(plan.top, source)))
        text_name = "this.txt" if "this.txt" in name_list else next(
            (n for n in name_list if n.startswith("this-is-")), "this.txt")
        text_path = target + "/" + text_name
        before    = _read(plan.top, source + "/" + text_name)
    plan.write_db[text_path] = before.rstrip("\n") + "\n\n" \
                               + "".join(each + "\n" for each in tail)
    plan.change_list += ["%s: + %s" % (text_path, each) for each in tail]


def _detail_cut(text, label):
    """RETURN: [0] str, 'text' without the paragraph of '[label]'; [1]
    str, that paragraph."""
    line_list = text.split("\n")
    begin = next(i for i, line in enumerate(line_list)
                 if re.match(r"^ ?\[%s\](?: |$)" % re.escape(label), line))
    end = begin + 1
    while end < len(line_list) and line_list[end].strip() \
          and not re.match(r"^ ?\[[A-Za-z0-9_]+\](?: |$)", line_list[end]):
        end += 1
    paragraph = "\n".join(line_list[begin:end]) + "\n"
    kept = line_list[:begin] + line_list[end:]
    return "\n".join(kept), paragraph


# -- checking and doing ---------------------------------------------------------

def _checked(tree, plan, expected_set):
    """RETURN: None. RAISES EditRefused where 'plan', applied to a copy of
    FEATURES/ and RETIRED_FEATURES/, leaves a tree that is not read, or
    one whose ids are not 'expected_set'."""
    record = _record_name(tree)
    scratch = tempfile.mkdtemp(prefix="hwut-feature-edit-")
    try:
        for name in (FEATURES_NAME, RETIRED_NAME):
            source = os.path.join(plan.top, record, name)
            if os.path.isdir(source):
                shutil.copytree(source, os.path.join(scratch, record, name))
        inside = (record + "/" + FEATURES_NAME + "/",
                  record + "/" + RETIRED_NAME + "/")
        for source, target in plan.move_list:
            if not source.startswith(inside): continue
            full = os.path.join(scratch, target)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            if os.path.exists(full):
                raise EditRefused("'%s' stands already" % target)
            os.rename(os.path.join(scratch, source), full)
        for path in plan.remove_list:
            if path.startswith(inside):
                os.remove(os.path.join(scratch, path))
        for path, text in plan.write_db.items():
            path = moved_path(plan, path)
            if not path.startswith(inside): continue
            full = os.path.join(scratch, path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w", encoding="utf-8") as handle:
                handle.write(text)
        try:
            #  A ROW A MOVE BY HAND LEFT BEHIND is sanitize's to name,
            #  not this check's: it is read past.
            after = read_tree(os.path.join(scratch, record), [])
        except TreeFault as fault:
            raise EditRefused("the tree would not be read afterwards:\n%s"
                              % str(fault).replace(scratch + "/", "")) \
                from fault
        found = set(after.entry_db) if after else set()
        if found != expected_set:
            extra   = sorted(found - expected_set)[:3]
            missing = sorted(expected_set - found)[:3]
            raise EditRefused("the tree afterwards would not hold what was "
                              "planned (%s%s) => do it by hand and run "
                              "hwut.features.report"
                              % ("new: %s" % ", ".join(extra) if extra
                                 else "", "; missing: %s"
                                 % ", ".join(missing) if missing else ""))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def _git_f(top, path):
    """RETURN: True, git keeps 'top/path' (a file, or files below a
    directory)."""
    try:
        found = subprocess.run(["git", "-C", top, "ls-files", "--", path],
                               capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return False
    return found.returncode == 0 and bool(found.stdout.strip())


def plan_done(plan):
    """RETURN: list of str, one line per file moved or written; the plan
    done -- moves first ('git mv' where git keeps the file), then the
    texts, each written whole."""
    line_list = []
    for source, target in plan.move_list:
        full = os.path.join(plan.top, target)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        if _git_f(plan.top, source):
            done = subprocess.run(["git", "-C", plan.top, "mv", source,
                                   target], capture_output=True, text=True)
            if done.returncode != 0:
                os.rename(os.path.join(plan.top, source), full)
        else:
            os.rename(os.path.join(plan.top, source), full)
        line_list.append("moved   %s -> %s" % (source, target))
        _empty_parents_removed(plan.top, source)
    for path in plan.remove_list:
        if _git_f(plan.top, path):
            subprocess.run(["git", "-C", plan.top, "rm", "-q", path],
                           capture_output=True)
        if os.path.exists(os.path.join(plan.top, path)):
            os.remove(os.path.join(plan.top, path))
        line_list.append("removed %s" % path)
        _empty_parents_removed(plan.top, path)
    for written in sorted(plan.write_db):
        path = moved_path(plan, written)
        full = os.path.join(plan.top, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        mode = os.stat(full).st_mode if os.path.exists(full) else None
        temporary = full + ".tmp-%d" % os.getpid()
        with open(temporary, "w", encoding="utf-8") as handle:
            handle.write(plan.write_db[written])
        os.replace(temporary, full)
        if mode is not None: os.chmod(full, mode)
        line_list.append("written %s" % path)
    return line_list


def _empty_parents_removed(top, source):
    """RETURN: None. The directories above 'source' (a path moved away)
    removed where nothing stands in them any more -- below FEATURES/ or
    RETIRED_FEATURES/ only."""
    here = os.path.dirname(os.path.join(top, source))
    while os.path.basename(here) not in (FEATURES_NAME, RETIRED_NAME) \
          and os.path.isdir(here) and not os.listdir(here):
        os.rmdir(here)
        here = os.path.dirname(here)


# -- what sanitize applies --------------------------------------------------------

def _first_cell_rewritten(plan, path, map_f):
    """RETURN: None. The file 'path' (MATRIX.csv, PUBLISHED.csv) to be
    written with each data line's first cell replaced by 'map_f(cell)'
    -- None drops the line; comments and the column row untouched."""
    text = _read(plan.top, path)
    if not text: return
    line_list = []
    for line in text.split("\n"):
        first, mark, rest = line.partition(";")
        cell = first.strip()
        if not mark or not cell or cell.startswith("#") \
           or cell == "feature":
            line_list.append(line)
            continue
        found = map_f(cell)
        if found is None: continue
        line_list.append(first.replace(cell, found, 1) + mark + rest)
    _write_planned(plan, path, "\n".join(line_list))


def follow_planned(tree, old, new, relation_root=None, matrix_f=True,
                   published_f=True, link_f=True):
    """
    RETURN: CPlan, what names 'old' -- a feature moved by hand to 'new'
            already -- made to name 'new': the links ('link_f'), the keys
            of MATRIX.csv ('matrix_f') and the left side of PUBLISHED.csv
            ('published_f'), for 'old' and every id below it

    RAISES: EditRefused, where 'old' still stands or 'new' does not.
    """
    if old in tree.entry_db:
        raise EditRefused("'%s' stands => hwut.features.rename %s %s"
                          % (old, old, new))
    if new not in tree.entry_db:
        raise EditRefused("'%s' names no feature" % new)
    top    = os.path.dirname(os.path.normpath(tree.top))
    record = _record_name(tree)
    plan   = CPlan(top)

    def mapped(feature_id):
        if feature_id == old or feature_id.startswith((old + ".",
                                                       old + ":")):
            return new + feature_id[len(old):]
        return feature_id

    if link_f:
        mapping = _Mapping()
        mapping.memo = _Follow(mapped)
        _links_planned(_Known(tree, old), plan, mapping,
                       relation_root or top)
    if matrix_f:
        _first_cell_rewritten(plan, "%s/%s/%s" % (record, FEATURES_NAME,
                                                  MATRIX_NAME), mapped)
    if published_f:
        _first_cell_rewritten(plan, "%s/%s/%s" % (record, FEATURES_NAME,
                                                  PUBLISHED_NAME), mapped)
    plan.line_list.append("follow %s -> %s" % (old, new))
    return plan


class _Follow(dict):
    """A memo that answers every id through 'mapped': the '_Mapping' of
    a follow is the prefix map alone."""

    def __init__(self, mapped):
        dict.__init__(self)
        self.mapped = mapped

    def __contains__(self, key):
        return True

    def __getitem__(self, key):
        return self.mapped(key)


class _Known:
    """The tree as '_links_planned' asks it in a follow: every id that
    the old name begins is known, so the links naming it are rewritten."""

    def __init__(self, tree, old):
        self.tree, self.old = tree, old
        self.entry_db = _KnownSet(tree.entry_db, old)

    def __getattr__(self, name):
        return getattr(self.tree, name)


class _KnownSet(dict):
    """'entry_db' of '_Known': the tree's ids and every id below 'old'."""

    def __init__(self, entry_db, old):
        dict.__init__(self, entry_db)
        self.old = old

    def __contains__(self, key):
        return dict.__contains__(self, key) or key == self.old \
               or str(key).startswith((self.old + ".", self.old + ":"))


def matrix_forget_planned(tree, feature_id):
    """RETURN: CPlan, the row of 'feature_id' gone from MATRIX.csv."""
    plan = CPlan(os.path.dirname(os.path.normpath(tree.top)))
    _first_cell_rewritten(plan, "%s/%s/%s" % (_record_name(tree),
                                              FEATURES_NAME, MATRIX_NAME),
                          lambda cell: None if cell == feature_id else cell)
    plan.line_list.append("matrix_forget %s" % feature_id)
    return plan


def gone_detail_retired_planned(tree, detail):
    """
    RETURN: CPlan, the label of the detail 'detail' ('<id>:<label>'),
            deleted from its text by hand, written into the file of the
            same path below RETIRED_FEATURES/ -- links to it then count
            as none
    RAISES: EditRefused, where the detail still stands or its feature
            does not.
    """
    base, _, label = detail.partition(":")
    if detail in tree.entry_db:
        raise EditRefused("'%s' stands => hwut.features.retire %s"
                          % (detail, detail))
    if base not in tree.entry_db or not tree.entry_db[base].file:
        raise EditRefused("'%s' names no feature with a file" % base)
    record = _record_name(tree)
    plan   = CPlan(os.path.dirname(os.path.normpath(tree.top)))
    source = tree.entry_db[base].file
    target = record + "/" + source.replace(FEATURES_NAME + "/",
                                           RETIRED_NAME + "/", 1)
    before = _read(plan.top, target)
    _write_planned(plan, target, (before.rstrip("\n") + "\n\n"
                                  if before.strip() else "")
                   + "[%s] (deleted from '%s' by hand)\n" % (label, source))
    plan.line_list.append("retire %s" % detail)
    _checked(tree, plan, set(tree.entry_db))
    return plan
