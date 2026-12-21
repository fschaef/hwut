"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A HOCON DOCUMENT -- the original language -- READ INTO THE PLAIN
         TREE: the reader behind 'hwucon.from.hocon' (README section 15).

    tree, refused_list = hocon_tree(text, "application.conf", option)

HOCON COOKS: it includes files, substitutes '${...}', appends with '+=',
and lets a later statement replace an earlier one. HWUCON states. So what
is the same in both is carried over -- keys, paths, objects, lists, values,
comments -- and each thing HOCON DOES is refused by name, with the command
line option that says what is to become of it:

    include "file"        --include=key | comment
    ${path}, ${?path}     --substitution=relation | value
    a key of no value
    in this text          --unresolved=string | omit
    key += item           --append=value
    a key stated again    --duplicate=last

and what HWUCON holds differently is written its way without a word: '='
reads ':', an unquoted string gets its quotes, values written side by side
are joined, '\\uXXXX' becomes its character, the braces around the whole
document go.

COMMENTS STAY: the lines before an entry and the comment behind it on its
line are carried with the entry, a blank line before it is kept as one.
Comments inside a list and the layout of the text are not carried.
______________________________________________________________________________
"""
import re
from   dataclasses import dataclass

from .plain import (Obj, Note, Relation, Refused, INT64_MIN, INT64_MAX,
                    RANGE_TEXT, value_of, string_text)

#  What HOCON's unquoted text does not admit.
_FORBIDDEN   = '$"{}[]:=,+#`^?!@*&\\'
_NUMBER_RE   = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][-+]?[0-9]+)?\Z")
_INCLUDE_RE  = re.compile(r'include[ \t]+(?="|(?:file|url|classpath|required)\()')
_REF_NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*\Z")
_MISSING     = object()
_OMITTED     = object()


class _Syntax(Exception):
    """The text is no HOCON at index 'i': 'message' says why."""
    def __init__(self, i, message):
        """RETURN: _Syntax at 'i'."""
        super().__init__(message)
        self.i, self.message = i, message


@dataclass
class _Lazy:
    """A value that is known only when the whole document is read: parts
    written side by side, one of them a substitution or an earlier value.
    A part is ('text', str) | ('ws', str) | ('value', object) |
    ('sub', path, optional_f, i, raw) | ('prev', value)."""
    part_list: list
    i:         int


@dataclass
class _Append:
    """'key += item': the list 'prev' (or _MISSING) with 'item' behind."""
    prev: object
    item: object
    i:    int


@dataclass(frozen=True)
class _Related(Relation):
    """A Relation with the keys it names, (path, i, raw) each, and its
    pieces in order: a str is text as the template holds it, an int the
    index of a key named there. 'kind' is '$' or '!'."""
    ref_tuple:   tuple = ()
    piece_tuple: tuple = ()
    kind:        str   = "$"

    def named(self, name_list):
        """RETURN: _Related, this relation naming its keys as 'name_list'
        says."""
        text = "".join(piece if isinstance(piece, str) else "{%s}" % name_list[piece]
                       for piece in self.piece_tuple)
        written = ("!{ %s }" % text) if self.kind == "!" \
                  else ('$"%s"' % text)
        return _Related(written, self.value, self.ref_tuple,
                        self.piece_tuple, self.kind)


class _Reader:
    """One reading of one HOCON text."""

    def __init__(self, text, file, option):
        """RETURN: _Reader at the beginning of 'text'."""
        self.text, self.file, self.option = text, file, option
        self.i            = 0
        self.refused_list = []
        self.include_n    = 0
        self.root         = None
        self.done_db      = {}      # id(_Lazy | _Append) -> its value
        self.busy_set     = set()

    #  -- places and refusals ------------------------------------------------
    def place(self, i):
        """RETURN: str, 'file:line:column' of index 'i'."""
        line = self.text.count("\n", 0, i) + 1
        return "%s:%i:%i" % (self.file, line, i - (self.text.rfind("\n", 0, i) + 1) + 1)

    def refuse(self, i, message, hint=None):
        """RETURN: None. Notes one refusal at index 'i'."""
        refused = Refused("%s: %s" % (self.place(i), message), hint)
        refused.i = i
        self.refused_list.append(refused)

    #  -- the cursor ---------------------------------------------------------
    def peek(self, ahead=0):
        """RETURN: str, the character 'ahead' of the cursor; '' at the end."""
        k = self.i + ahead
        return self.text[k] if k < len(self.text) else ""

    def comment_f(self):
        """RETURN: bool, a comment begins at the cursor."""
        return self.peek() == "#" or self.text.startswith("//", self.i)

    def blanks(self):
        """RETURN: str, the blanks and tabs at the cursor, which it passes."""
        begin = self.i
        while self.peek() and self.peek() in " \t\r": self.i += 1
        return self.text[begin:self.i]

    def line_rest(self):
        """RETURN: str, the text up to the line's end, which the cursor
        reaches; blanks at its end dropped."""
        end = self.text.find("\n", self.i)
        if end < 0: end = len(self.text)
        rest, self.i = self.text[self.i:end], end
        return rest.rstrip()

    def gap(self):
        """RETURN: [0] list[str], the comment lines between here and what
        comes next; [1] bool, a blank line stood there. Passes blanks,
        line ends, commas and comments."""
        lead_list, newline_n, blank_f = [], 0, False
        while True:
            self.blanks()
            if self.peek() == "\n":
                newline_n += 1
                if newline_n >= 2: blank_f = True
                self.i += 1
            elif self.peek() == ",":
                self.i += 1
            elif self.comment_f():
                lead_list.append(self.line_rest())
                newline_n = 0
            else:
                return lead_list, blank_f

    #  -- the grammar --------------------------------------------------------
    def document(self):
        """RETURN: Obj, the document read, substitutions still in it; None
        where its outermost value is a list and no '--root' names a key."""
        root = Obj()
        root.path, self.root = (), root
        lead_list, _ = self.gap()
        if self.peek() == "[":
            begin = self.i
            value = self.list_value(())
            if self.option.root is None:
                self.refuse(begin, "the document is a list, not an object: a "
                            "HWUCON text is a set of keys",
                            "'--root=<key>' writes it under that key")
                return None
            root[self.option.root] = value
            root.note_db[self.option.root] = Note(lead_list)
        elif self.peek() == "{":
            self.i += 1
            self.body(root, "}", lead_list)
        else:
            self.body(root, None, lead_list)
            return root
        root.tail_list.extend(self.gap()[0])
        if self.peek(): raise _Syntax(self.i, "text behind the document's end")
        return root

    def body(self, obj, terminator, carry_list=()):
        """RETURN: None. The entries up to 'terminator' ('}' or None for the
        text's end) put into 'obj'."""
        carry_list = list(carry_list)
        while True:
            lead_list, blank_f = self.gap()
            lead_list  = carry_list + lead_list
            carry_list = []
            if not self.peek():
                if terminator: raise _Syntax(self.i, "'}' missing")
                obj.tail_list.extend(lead_list)
                return
            if self.peek() == "}":
                if not terminator: raise _Syntax(self.i, "unmatched '}'")
                self.i += 1
                obj.tail_list.extend(lead_list)
                return
            carry_list = self.entry(obj, Note(lead_list, None, blank_f))

    def entry(self, obj, note):
        """RETURN: list[str], comment lines the entry leaves for the next
        one (an include kept as a comment, with what stood before it); else
        none. One 'key: value', 'key = value', 'key += value', 'key {...}'
        or 'include ...' read into 'obj'."""
        begin = self.i
        if _INCLUDE_RE.match(self.text, self.i):
            return self.include(obj, note)
        path = self.key()
        self.blanks()
        append_f = self.text.startswith("+=", self.i)
        if append_f:                self.i += 2
        elif self.peek() in (":", "="): self.i += 1
        elif self.peek() != "{":
            raise _Syntax(self.i, "expected ':', '=' or '{' after the key")
        while self.peek() and self.peek() in " \t\r\n": self.i += 1
        value = self.value(obj.path + path)
        self.blanks()
        if self.comment_f(): note.trail = self.line_rest()
        self.put(obj, path, value, append_f, begin, note)
        return []

    def include(self, obj, note):
        """RETURN: as 'entry', for 'include <what>' at the cursor."""
        begin = self.i
        self.i = _INCLUDE_RE.match(self.text, self.i).end()
        raw, depth = "", 0
        while self.peek() and self.peek() != "\n":
            if self.peek() == '"':
                at = self.i
                self.quoted()
                raw += self.text[at:self.i]
                if depth == 0: break
                continue
            if self.peek() == "(":   depth += 1
            elif self.peek() == ")": depth -= 1
            raw    += self.peek()
            self.i += 1
            if depth == 0 and raw.endswith(")"): break
        name = raw[1:-1] if raw.startswith('"') else raw
        if self.option.include == "comment":
            return note.lead_list + ["# include " + raw]
        self.include_n += 1
        key = "include_%i" % self.include_n
        if self.option.include == "key":
            self.blanks()
            if self.comment_f(): note.trail = self.line_rest()
            self.put(obj, (key,), _unescaped_include(name), False, begin, note)
            return []
        self.refuse(
            begin, "'include %s': HWUCON refers to nothing outside its text; "
            "who receives the values loads the file" % raw,
            "'--include=key' writes '%s: %s' in its place, "
            "'--include=comment' keeps the line as a comment"
            % (key, string_text(_unescaped_include(name))))
        return note.lead_list

    def key(self):
        """RETURN: tuple[str], the key at the cursor as a path: a dot
        outside quotes parts it."""
        element_list, current = [], None
        while True:
            c = self.peek()
            if c == '"':
                current = (current or "") + self.quoted()
            elif c == ".":
                if current is None: raise _Syntax(self.i, "a name is missing beside a dot")
                element_list.append(current)
                current = None
                self.i += 1
            elif c and c in " \t":
                at = self.i
                gap = self.blanks()
                if current is None or not self.peek() or self.peek() in ":={}\n" \
                   or self.text.startswith("+=", self.i):
                    self.i = at
                    break
                current += gap
            elif not c or c in ":={}\n" or self.text.startswith("+=", self.i):
                break
            elif c in _FORBIDDEN or self.comment_f():
                raise _Syntax(self.i, "'%s' cannot stand in an unquoted key" % c)
            else:
                current = (current or "") + self.unquoted(".")
        if current is None:
            raise _Syntax(self.i, "expected a key" if not element_list
                          else "a name is missing beside a dot")
        return tuple(element_list + [current])

    def unquoted(self, stop=""):
        """RETURN: str, the unquoted text at the cursor, which it passes: up
        to a blank, a line end, a comment, a character HOCON forbids there,
        or one of 'stop'."""
        begin = self.i
        while self.peek() and self.peek() not in " \t\r\n" + _FORBIDDEN + stop \
              and not self.text.startswith("//", self.i):
            self.i += 1
        return self.text[begin:self.i]

    def quoted(self):
        """RETURN: str, the content of the string in double quotes at the
        cursor, JSON's escapes resolved."""
        begin   = self.i
        self.i += 1
        result  = []
        while True:
            c = self.peek()
            if not c or c == "\n": raise _Syntax(begin, "the string is not closed")
            self.i += 1
            if c == '"': return "".join(result)
            if c != "\\":
                result.append(c)
                continue
            e = self.peek()
            self.i += 1
            if e == "u" and re.match(r"[0-9a-fA-F]{4}", self.text[self.i:self.i + 4]):
                result.append(chr(int(self.text[self.i:self.i + 4], 16)))
                self.i += 4
            elif e and e in '"\\/bfnrt':
                result.append('"\\/\b\f\n\r\t'['"\\/bfnrt'.index(e)])
            else:
                raise _Syntax(self.i - 2, "'\\%s' is no escape" % e)

    def substitution(self):
        """RETURN: tuple, the part ('sub', path, optional_f, i, raw) of
        '${path}' or '${?path}' at the cursor."""
        begin   = self.i
        self.i += 2
        optional_f = self.peek() == "?"
        if optional_f: self.i += 1
        self.blanks()
        path = self.key()
        self.blanks()
        if self.peek() != "}": raise _Syntax(begin, "'${' is not closed")
        self.i += 1
        return ("sub", path, optional_f, begin, self.text[begin:self.i])

    def list_value(self, owner_path):
        """RETURN: list, the items of the list at the cursor."""
        begin   = self.i
        self.i += 1
        result  = []
        while True:
            self.gap()
            if not self.peek(): raise _Syntax(begin, "']' missing")
            if self.peek() == "]":
                self.i += 1
                return result
            result.append(self.value(owner_path + (None,)))

    def value(self, owner_path):
        """RETURN: object, the value at the cursor: plain data, or a _Lazy
        where a substitution is part of it. 'owner_path' is the key it is
        bound to."""
        begin, part_list = self.i, []
        while True:
            c = self.peek()
            if not c or c in "\n,}]" or self.comment_f(): break
            if c in " \t\r":
                part_list.append(("ws", self.blanks()))
            elif self.text.startswith('"""', self.i):
                end = self.text.find('"""', self.i + 3)
                if end < 0: raise _Syntax(self.i, "'\"\"\"' is not closed")
                while self.text.startswith('"', end + 3): end += 1
                part_list.append(("text", self.text[self.i + 3:end]))
                self.i = end + 3
            elif c == '"':
                part_list.append(("text", self.quoted()))
            elif self.text.startswith("${", self.i):
                part_list.append(self.substitution())
            elif c == "{":
                self.i += 1
                obj = Obj()
                obj.path = owner_path
                self.body(obj, "}")
                part_list.append(("value", obj))
            elif c == "[":
                part_list.append(("value", self.list_value(owner_path)))
            elif c in _FORBIDDEN:
                raise _Syntax(self.i, "'%s' cannot stand in an unquoted value: "
                              "a string with it carries quotes" % c)
            else:
                at = self.i
                part_list.append(("bare", self.unquoted(), at))
        while part_list and part_list[-1][0] == "ws": part_list.pop()
        if not part_list: raise _Syntax(begin, "a value is missing")
        if len(part_list) == 1:
            part = part_list[0]
            if part[0] == "bare":  return self.scalar(part[1], part[2])
            if part[0] != "sub":   return part[1]
        part_list = [("text", p[1]) if p[0] == "bare" else p for p in part_list]
        if all(p[0] in ("text", "ws") for p in part_list):
            return "".join(p[1] for p in part_list)
        return _Lazy(part_list, begin)

    def scalar(self, raw, i):
        """RETURN: object, what the unquoted text 'raw' at 'i' states: true,
        false, null, a number HWUCON holds, else the string it is."""
        if raw in ("true", "false"): return raw == "true"
        if raw == "null":            return None
        match = _NUMBER_RE.match(raw)
        if match is None: return raw
        if match.group(2) is None and match.group(3) is None:
            value = int(raw)
            if INT64_MIN <= value <= INT64_MAX: return value
            if self.option.big_integer == "float":  return float(value)
            if self.option.big_integer == "string": return raw
            self.refuse(i, "'%s' lies beyond the 64-bit signed integers %s"
                        % (raw, RANGE_TEXT),
                        "'--big-integer=float' writes %r, '--big-integer="
                        "string' writes \"%s\"" % (float(value), raw))
            return None
        value = float(raw)
        if value in (float("inf"), float("-inf")):
            if self.option.non_finite == "string": return raw
            if self.option.non_finite != "null":
                self.refuse(i, "'%s' lies beyond the range of a float" % raw,
                            "'--non-finite=null' writes null, '--non-finite="
                            "string' writes \"%s\"" % raw)
            return None
        return value

    #  -- what a statement does to the tree ----------------------------------
    def put(self, obj, path, value, append_f, i, note):
        """RETURN: None. 'value' bound in 'obj' under 'path', as HOCON binds
        it: objects along the path made, an object joined with the object
        standing there; a statement that REPLACES or APPENDS refused unless
        an option says what becomes of it."""
        for name in path[:-1]:
            child = obj.get(name, _MISSING)
            if not isinstance(child, Obj):
                if child is not _MISSING and not self.replace_f(obj.path + (name,), i):
                    return
                child = Obj()
                child.path = obj.path + (name,)
                obj[name]  = child
            obj = child
        key      = path[-1]
        full     = obj.path + (key,)
        standing = obj.get(key, _MISSING)
        if append_f:
            if self.option.append != "value":
                self.refuse(i, "'%s +=' appends to what stands: HWUCON "
                            "states a list whole, once" % _path_shown(full),
                            "'--append=value' writes the list as it ends up, "
                            "where '%s' is first stated" % _path_shown(full))
            value = _Append(standing, value, i)
        elif isinstance(value, Obj) and isinstance(standing, Obj):
            #  FURTHER MEMBERS OF AN OBJECT THAT STANDS: the same in both
            #  languages, as long as no member is stated again.
            for member, member_value in value.items():
                self.put(standing, (member,), member_value, False, i,
                         value.note_db.get(member) or Note())
            standing.tail_list.extend(value.tail_list)
            self.noted(obj, key, note)
            return
        elif standing is not _MISSING:
            if isinstance(value, _Lazy) and _binds_self(value, full, standing):
                pass
            elif not self.replace_f(full, i):
                return
        if isinstance(value, Obj): value.path = full
        obj[key] = value
        self.noted(obj, key, note)

    def replace_f(self, path, i):
        """RETURN: bool, the statement at 'i' may replace what stands under
        'path': '--duplicate=last' says so; else it is refused."""
        if self.option.duplicate == "last": return True
        self.refuse(i, "'%s' is stated again: in HOCON the later statement "
                    "replaces the earlier, a HWUCON member stands once"
                    % _path_shown(path),
                    "'--duplicate=last' writes the last statement alone")
        return False

    @staticmethod
    def noted(obj, key, note):
        """RETURN: None. 'note' joined to what is noted for 'key'."""
        standing = obj.note_db.get(key)
        if standing is None:
            obj.note_db[key] = note
            return
        standing.lead_list.extend(note.lead_list)
        standing.trail = standing.trail or note.trail

    #  -- the cooking HOCON asks for -----------------------------------------
    def lookup(self, path):
        """RETURN: [0] object, the value the document's key 'path' ends up
        with (_MISSING: none); [1] (object, key), the object holding it."""
        obj = self.root
        for n, name in enumerate(path):
            if not isinstance(obj, Obj) or name not in obj: return _MISSING, None
            holder = (obj, name)
            value  = self.resolved(obj[name])
            if value is _OMITTED: return _MISSING, None
            if n < len(path) - 1: obj = value
        return value, holder

    def resolved(self, value):
        """RETURN: object, 'value' with what is lazy in it at its top
        worked out (members and items stay as they are); _OMITTED where it
        comes to nothing."""
        if not isinstance(value, (_Lazy, _Append)): return value
        if id(value) in self.done_db: return self.done_db[id(value)]
        if id(value) in self.busy_set:
            self.refuse(value.i, "the substitutions go in a circle")
            return None
        self.busy_set.add(id(value))
        result = self.appended(value) if isinstance(value, _Append) \
                 else self.joined(value)
        self.busy_set.discard(id(value))
        self.done_db[id(value)] = result
        return result

    def appended(self, value):
        """RETURN: list, what 'key += item' ends up with."""
        prev = self.resolved(value.prev)
        if prev is _MISSING or prev is _OMITTED: prev = []
        if not isinstance(prev, list):
            self.refuse(value.i, "'+=' appends to a list; what stands is none")
            prev = []
        return prev + [value.item]

    def joined(self, value):
        """RETURN: object, what the parts of the _Lazy 'value', written side
        by side, come to: one value, a string, a list or an object -- or a
        Relation under '--substitution=relation'; _OMITTED where an optional
        substitution of nothing is all there is."""
        mode      = self.option.substitution
        item_list = []          # ("s", text) | ("v", value) | ("r", value, part)
        for part in value.part_list:
            if   part[0] in ("text", "ws"): item_list.append(("s", part[1]))
            elif part[0] == "value":        item_list.append(("v", part[1]))
            elif part[0] == "prev":
                if mode != "value":
                    self.refuse(value.i, "the value takes what the key held "
                                "before: HWUCON states a value once",
                                "'--substitution=value' writes the value it "
                                "ends up with")
                item_list.append(("v", self.resolved(part[1])))
            else:
                _, path, optional_f, i, raw = part
                target, _ = self.lookup(path)
                if target is _MISSING:
                    choice = self.option.unresolved
                    if choice == "string": item_list.append(("s", raw))
                    elif choice == "omit" and optional_f: pass
                    else:
                        self.refuse(
                            i, "'%s' names no key of this text: HOCON would "
                            "ask the environment, which in HWUCON is the "
                            "receiver's to do" % raw,
                            "'--unresolved=string' writes \"%s\" for the "
                            "receiver to fill" % raw + (
                            "; '--unresolved=omit' leaves it out, as HOCON "
                            "does" if optional_f else ""))
                    continue
                if mode is None:
                    self.refuse(
                        i, "'%s' takes its value from another key: HWUCON "
                        "states values, and relates strings and integers to "
                        "keys above" % raw,
                        "'--substitution=relation' writes a template or an "
                        "expression naming '%s', '--substitution=value' "
                        "writes the value it has" % _path_shown(path))
                item_list.append(("r", target, part))
        while item_list and item_list[-1][0] == "s" and not item_list[-1][1].strip():
            item_list.pop()
        while item_list and item_list[0][0] == "s" and not item_list[0][1].strip():
            item_list.pop(0)
        if not item_list: return _OMITTED
        if mode == "relation" and any(item[0] == "r" for item in item_list):
            relation = self.related(item_list, value.i)
            if relation is not None: return relation
        solid_list = [item for item in item_list if item[0] != "s"]
        if len(item_list) == 1 and solid_list: return solid_list[0][1]
        plain_list = [value_of(item[1]) for item in solid_list]
        if solid_list and all(isinstance(v, list) for v in plain_list) \
           and not any(item[0] == "s" and item[1].strip() for item in item_list):
            return [x for item in solid_list for x in item[1]]
        if solid_list and all(isinstance(v, dict) for v in plain_list) \
           and not any(item[0] == "s" and item[1].strip() for item in item_list):
            result = Obj()
            result.path = solid_list[0][1].path if hasattr(solid_list[0][1], "path") else ()
            for item in solid_list:
                for key, member in item[1].items():
                    self.put(result, (key,), member, False, value.i, Note())
            return result
        if any(isinstance(v, (dict, list)) for v in plain_list):
            self.refuse(value.i, "an object or a list is written beside "
                        "something it cannot be joined with")
            return None
        return "".join(item[1] if item[0] == "s" else _shown(value_of(item[1]))
                       for item in item_list)

    def related(self, item_list, i):
        """RETURN: _Related, the template or expression that states the
        parts 'item_list' as a relation to the keys they name; None where
        HWUCON has no such relation (refused)."""
        ref_list  = [item for item in item_list if item[0] == "r"]
        ref_tuple = tuple((item[2][1], item[2][3], item[2][4]) for item in ref_list)
        name_list = [_ref_name(item[2][1]) for item in ref_list]
        cooked    = [value_of(item[1]) for item in ref_list]
        hint      = "'--substitution=value' writes the value it has"
        if None in name_list:
            self.refuse(i, "'%s' names a key no HWUCON name spells: a name is "
                        "a bare path or one key in quotes"
                        % ref_list[name_list.index(None)][2][4], hint)
            return None
        if len(item_list) == 1 and type(cooked[0]) is int:
            return _Related("", cooked[0], ref_tuple, (0,), "!").named(name_list)
        if any(item[0] == "v" for item in item_list) \
           or not all(isinstance(v, str) for v in cooked):
            n = next((k for k, v in enumerate(cooked) if not isinstance(v, str)), 0)
            self.refuse(ref_list[n][2][3],
                        "'%s' holds %s: a HWUCON template fills in strings, "
                        "an expression computes with one integer key alone"
                        % (ref_list[n][2][4], _kind(cooked[n])), hint)
            return None
        piece_list, plain = [], ""
        for item in item_list:
            if item[0] == "s":
                plain += item[1]
                piece_list.append(string_text(item[1].replace("{", "{{")
                                                     .replace("}", "}}"))[1:-1])
            else:
                plain += value_of(item[1])
                piece_list.append(sum(1 for p in piece_list if isinstance(p, int)))
        return _Related("", plain, ref_tuple, tuple(piece_list), "$").named(name_list)

    def finished(self, value):
        """RETURN: object, 'value' with everything lazy in it worked out,
        members and items too; an entry that comes to nothing left out."""
        value = self.resolved(value)
        if isinstance(value, Obj):
            for key in list(value):
                member = self.finished(value[key])
                if member is _OMITTED:
                    del value[key]
                    value.note_db.pop(key, None)
                else:
                    value[key] = member
        elif isinstance(value, list):
            value = [item for item in (self.finished(x) for x in value)
                     if item is not _OMITTED]
        return value

    def above_checked(self, tree, scope_list):
        """RETURN: None. Every relation in 'tree' given the names HWUCON
        finds its keys by -- among the keys ABOVE, from the innermost object
        outwards -- and refused where no name finds the key HOCON meant.
        'scope_list' holds (object, keys stated so far), outermost first."""
        if isinstance(tree, list):
            for n, item in enumerate(tree):
                if isinstance(item, _Related): tree[n] = self.above_one(item, scope_list)
                else: self.above_checked(item, scope_list)
            return
        if not isinstance(tree, dict): return
        seen_set   = set()
        scope_list = scope_list + [(tree, seen_set)]
        for key, value in tree.items():
            if isinstance(value, _Related): tree[key] = self.above_one(value, scope_list)
            else: self.above_checked(value, scope_list)
            seen_set.add(key)

    def above_one(self, relation, scope_list):
        """RETURN: _Related, 'relation' naming each key by the shortest name
        that finds it from here; as it was where a key has none (refused)."""
        name_list = []
        for path, i, raw in relation.ref_tuple:
            _, meant = self.lookup(path)
            name = None
            for obj, _ in reversed(scope_list):
                base = getattr(obj, "path", None)
                if base is None or path[:len(base)] != base or len(path) == len(base):
                    continue
                short = path[len(base):]
                found = _found(short, scope_list)
                if found is not None and meant is not None and _ref_name(short) \
                   and found[0] is meant[0] and found[1] == meant[1]:
                    name = _ref_name(short)
                    break
            if name is None:
                self.refuse(
                    i, "'%s' names a key that stands below, or that a nearer "
                    "key of the same name hides: a HWUCON relation names "
                    "keys stated above" % raw,
                    "'--substitution=value' writes the value it has")
                return relation
            name_list.append(name)
        return relation.named(name_list)


def _found(path, scope_list):
    """RETURN: (object, key), where HWUCON finds the name 'path': its first
    key among the keys stated so far, from the innermost object of
    'scope_list' outwards, the rest followed from there; None, nowhere."""
    for obj, seen_set in reversed(scope_list):
        if path[0] not in seen_set: continue
        holder = (obj, path[0])
        for name in path[1:]:
            obj = holder[0][holder[1]]
            if not isinstance(obj, dict) or name not in obj: return None
            holder = (obj, name)
        return holder
    return None


def _binds_self(lazy, path, standing):
    """RETURN: bool, the _Lazy names its own key 'path': each such
    substitution now stands for 'standing', what the key held before."""
    found_f = False
    for n, part in enumerate(lazy.part_list):
        if part[0] == "sub" and part[1] == path:
            lazy.part_list[n] = ("prev", standing)
            found_f = True
    return found_f


def _unescaped_include(name):
    """RETURN: str, an include's argument as a string's content."""
    return name.replace('\\"', '"').replace("\\\\", "\\")


def _path_shown(path):
    """RETURN: str, a path for a message: 'a.b'."""
    return ".".join("[]" if name is None else name for name in path)


def _ref_name(path):
    """RETURN: str, the path as a HWUCON name states it between braces: a
    bare path, or one key in quotes; None where neither spells it."""
    if all(_REF_NAME_RE.match(name) for name in path): return ".".join(path)
    if len(path) == 1 and path[0]: return string_text(path[0])
    return None


def _kind(value):
    """RETURN: str, what a cooked value is, for a message."""
    if isinstance(value, dict):  return "an object"
    if isinstance(value, list):  return "a list"
    if value is None:            return "nothing"
    if isinstance(value, bool):  return "a boolean"
    if isinstance(value, int):   return "an integer"
    if isinstance(value, float): return "a float"
    return "a string"


def _shown(value):
    """RETURN: str, a scalar as HOCON joins it into a string."""
    if value is None:  return "null"
    if value is True:  return "true"
    if value is False: return "false"
    return value if isinstance(value, str) else repr(value)


def hocon_tree(text, file, option):
    """
    RETURN: [0] Obj, the tree of the HOCON 'text' -- plain data, with a
                Relation where '--substitution=relation' wrote one, and
                the notes of its entries; None where something was refused.
            [1] list[Refused], everything refused.
    """
    reader = _Reader(text, file, option)
    try:
        tree = reader.document()
    except _Syntax as error:
        reader.refuse(error.i, "no HOCON: " + error.message)
        return None, reader.refused_list
    if tree is not None:
        tree = reader.finished(tree)
        if option.substitution == "relation" and not reader.refused_list:
            reader.above_checked(tree, [])
    reader.refused_list.sort(key=lambda refused: refused.i)
    return (None if reader.refused_list else tree), reader.refused_list
