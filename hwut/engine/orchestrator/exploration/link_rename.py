"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: REQUIREMENT IDS RENAMED IN THE LINKS (spec/47 2.4, intend/47 o-9) --
         what 'hwut.requirements.rename' and sanitize's 'rename' do. hwut
         rewrites the links of the test headers, the links of an 'apps'
         entry of a 'hwut.conf', and the values of 'requirements { names }';
         nothing else -- not 'requirement_db.csv', which whoever writes it
         has written first.

    pair_list_of(text, shown)       -> list of (old, new)  a '--list' file
    link_removed(text, link)        -> str   a source without one link
    rename_plan(root, pair_list)    -> CLinkPlan
    plan_written(plan)              -> list of str

ALL PAIRS AT ONCE: every link is mapped through the whole list in one
pass, never pair after pair -- a swap (a->b, b->a) and a circle need no
temporary id. The mapping is EXACT: an id renamed renames that id; what
stands below it is renamed by its own pair. A link through '$<name>'
keeps its '$<name>' where the new id still begins with what the name
stands for after the rename.

A LINK NAMES ITS ROW BY TEXT -- the ReqIF id or the requirement id: a pair
renames the text it names. '~' before a link stays where the new text
is a requirement id.

ERRORS, AND THEN NO ACTION AT ALL: one OLD twice in the list; a NEW that
names no row of 'requirement_db.csv'; no file of ids. An OLD that no link and
no 'names' uses is a NOTE. Two OLDs onto one NEW are a merge; a header
then naming one id twice keeps it once.
______________________________________________________________________________
"""
import os
import re
from   dataclasses import dataclass, field

from .feature_db       import feature_db_of, root_of, FeatureDbFault, \
                              source_of, shown_of, FEATURE_MARK

_LINK_LIST_RE = re.compile(r"\brequirements\s*:\s*\[[^\]]*\]", re.DOTALL)
_QUOTED_RE    = re.compile(r'"([^"]*)"')
_NAMES_RE     = re.compile(r"\bnames\s*:?\s*\{[^}]*\}", re.DOTALL)
_NAME_RE      = re.compile(r"\$([A-Za-z_][A-Za-z0-9_]*)")

#  A LINE OF A '--list' FILE: the word, then the old and the new id. An id
#  holding a blank is quoted: rename "SR 4711" SR-4711.
RENAME_WORD = "rename"
_WORD_RE    = re.compile(r'"[^"]*"|\S+')


def words_of(text):
    """RETURN: list of str, the words of a line: split at blanks, a word
    in double quotes one word, the quotes taken away."""
    return [each[1:-1] if len(each) >= 2 and each[0] == each[-1] == '"'
            else each for each in _WORD_RE.findall(text)]


def word_text(word):
    """RETURN: str, 'word' as a line writes it: quoted where it holds a
    blank."""
    return '"%s"' % word if any(each.isspace() for each in word) else word


class RenameRefused(Exception):
    """The rename cannot be done as asked; nothing was touched. The text
    says why and what to do."""


@dataclass
class CLinkPlan:
    """A planned rename: 'top' the project's root directory; 'write_db'
    path (relative to it, '/' between) -> the new text; 'change_list'
    every file and line it changes; 'note_list' what is said besides."""
    top:          str
    write_db:     dict = field(default_factory=dict)
    change_list:  list = field(default_factory=list)
    note_list:    list = field(default_factory=list)


def pair_list_of(text, shown):
    """
    RETURN: list of (old, new), the pairs of a '--list' file, in its
            order: lines 'rename OLD NEW', an id with a blank quoted;
            '#' comments (at a line's start, or after a blank) and empty
            lines dropped -- the form of sanitize's 'rename' line, so a
            proposal and a list are one format.

    Raises RenameRefused naming file and line where a line is not of
    that form.
    """
    result = []
    for number, line in enumerate(text.splitlines(), 1):
        body = re.sub(r'\s+#\s.*$|^#.*$', "", line.strip())
        if not body: continue
        word_list = words_of(body)
        if len(word_list) != 3 or word_list[0] != RENAME_WORD:
            raise RenameRefused("%s:%i: '%s' -- a line is '%s <old id> "
                                "<new id>'" % (shown, number, body,
                                               RENAME_WORD))
        result.append((word_list[1], word_list[2]))
    return result


def _changed_lines(path, before, after):
    """RETURN: list of str, '<path>:<n>: <old>  ->  <new>' per changed
    line."""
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


def _read(path):
    """RETURN: str, the text of 'path'; None where it cannot be read."""
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError):
        return None


def _write_planned(plan, full, after):
    """RETURN: None. The file 'full' to be written with 'after', where that
    changes it; its changed lines noted."""
    path   = os.path.relpath(full, plan.top).replace(os.sep, "/")
    before = plan.write_db.get(path)
    if before is None: before = _read(full)
    if before is None or after == before: return
    plan.write_db[path] = after
    original = _read(full) or ""
    plan.change_list = [each for each in plan.change_list
                        if not each.startswith(path + ":")] \
                       + _changed_lines(path, original, after)


def _deduplicated(list_text):
    """RETURN: str, a 'requirements: [...]' text with an id quoted twice kept
    once (the first), the commas with it."""
    seen = set()

    def kept(match):
        if match.group(1) in seen: return ""
        seen.add(match.group(1))
        return match.group(0)

    found = _QUOTED_RE.sub(kept, list_text)
    found = re.sub(r",\s*(?=,|\])", "", found)
    found = re.sub(r"\[\s*,\s*", "[", found)
    return found


def rename_plan(root, pair_list):
    """
    RETURN: CLinkPlan, every file of the project of 'root' whose links or
            'names' name an OLD of 'pair_list', planned -- if success;
            raises RenameRefused, else, and nothing is planned: no file of
            ids (or a faulty one), no pair, an OLD twice, a NEW that is no
            row.
    """
    from .tree_explorer    import explore_tree_stream, forest_gate_of
    from .feature_relation import link_resolved
    from .                 import amend
    try:
        db = feature_db_of(root)
    except FeatureDbFault as fault:
        raise RenameRefused(str(fault)) from fault
    if db is None:
        raise RenameRefused("no requirement source: '%s' does not stand -- "
                            "a NEW is a row of it => write it first"
                            % shown_of(source_of(root)))
    if not pair_list:
        raise RenameRefused("no pair to rename")
    mapping, error_list = {}, []
    pair_list = [(old.lstrip(FEATURE_MARK), new) for old, new in pair_list]
    for old, new in pair_list:
        if old in mapping:
            error_list.append("'%s' is renamed twice: '%s' and '%s'"
                              % (old, mapping[old], new))
            continue
        mapping[old] = new
        if not db.known_f(new):
            error_list.append("'%s' is no row of '%s' => the file of ids "
                              "names the new id first (hwurq.rename writes "
                              "it)" % (new, shown_of(db.path)))
    if error_list:
        raise RenameRefused("nothing is renamed:\n%s"
                            % "\n".join("    " + each for each in error_list))

    top  = root_of(root)
    plan = CLinkPlan(top)
    used = set()
    conf_name_db = {}            # absolute conf path -> {name: value}
    for relative, result in explore_tree_stream(
            top, boundary_f=False, bubble_gate=forest_gate_of(top)):
        directory = os.path.normpath(os.path.join(top, relative))
        name_db   = getattr(result.app_set.directory_spec,
                            "feature_name_db", None) or {}
        after_name_db = {name: mapping.get(value, value)
                         for name, value in name_db.items()}
        used |= {value for value in name_db.values() if value in mapping}

        def link_of(raw, name_db=name_db, after_name_db=after_name_db):
            #  '~' MARKS THE FEATURE COLUMN: it stays where the new text
            #  is a requirement id, and goes where it is a ReqIF id.
            if raw.startswith(FEATURE_MARK):
                found = link_of(raw[1:])
                if found is None: return None
                moved = link_resolved(found, after_name_db) or found
                feature_f = db.row_of(FEATURE_MARK + moved) is not None
                return FEATURE_MARK + found if feature_f else found
            resolved = link_resolved(raw, name_db)
            if resolved is None: return None
            found = _NAME_RE.match(raw)
            if resolved not in mapping:
                #  ITS NAME RENAMED, THE LINK NOT: it keeps the id it names,
                #  written out -- the name now stands for another prefix.
                if found and after_name_db.get(found.group(1)) \
                             != name_db.get(found.group(1)):
                    return resolved
                return None
            used.add(resolved)
            moved = mapping[resolved]
            if found:
                value = after_name_db.get(found.group(1))
                if value is not None and (moved == value
                                          or moved.startswith(value + ".")
                                          or moved.startswith(value + ":")):
                    return found.group(0) + moved[len(value):]
            return moved

        def quoted(match):
            found = link_of(match.group(1))
            return match.group(0) if found is None else '"%s"' % found

        def list_mapped(match):
            return _deduplicated(_QUOTED_RE.sub(quoted, match.group(0)))

        conf = os.path.join(directory, "hwut.conf")
        before = _read(conf) if os.path.isfile(conf) else None
        if before is not None:
            _write_planned(plan, conf, _LINK_LIST_RE.sub(list_mapped, before))
        for app in sorted(result.app_set, key=lambda a: a.source_file):
            source = os.path.join(directory, app.source_file)
            before = _read(source)
            if before is None: continue
            container = amend.header_container(before)
            if container is None: continue
            head  = before[container.i_open:container.i_close]
            head  = _LINK_LIST_RE.sub(list_mapped, head)
            _write_planned(plan, source, before[:container.i_open] + head
                                         + before[container.i_close:])
        #  THE CONFS ABOVE, whose 'names' the links resolve through.
        here = directory
        while True:
            conf = os.path.join(here, "hwut.conf")
            if conf not in conf_name_db and os.path.isfile(conf):
                conf_name_db[conf] = True
            if os.path.normpath(here) == os.path.normpath(top) \
               or os.path.dirname(here) == here:
                break
            here = os.path.dirname(here)

    for conf in sorted(conf_name_db):
        relative = os.path.relpath(conf, top).replace(os.sep, "/")
        before = plan.write_db.get(relative) or _read(conf)
        if before is None: continue

        def value(match):
            if match.group(1) in mapping: used.add(match.group(1))
            return '"%s"' % mapping.get(match.group(1), match.group(1))

        after = _NAMES_RE.sub(lambda m: _QUOTED_RE.sub(value, m.group(0)),
                              before)
        _write_planned(plan, conf, after)

    for old, _new in pair_list:
        if old not in used:
            plan.note_list.append("NOTE  '%s': no link and no 'names' uses "
                                  "it" % old)
    return plan


def plan_written(plan):
    """RETURN: list of str, 'written <path>' per file; each written whole,
    its mode kept."""
    line_list = []
    for path in sorted(plan.write_db):
        full = os.path.join(plan.top, path)
        mode = os.stat(full).st_mode if os.path.exists(full) else None
        temporary = full + ".tmp-%d" % os.getpid()
        with open(temporary, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(plan.write_db[path])
        os.replace(temporary, full)
        if mode is not None: os.chmod(full, mode)
        line_list.append("written %s" % path)
    return line_list


def link_removed(text, link):
    """RETURN: str, the source 'text' with the quoted 'link' taken out of
    every 'requirements: [...]' of its header, the comma with it; 'text'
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
