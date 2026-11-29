"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE QUERY OF THE FEATURE TREE (spec/46-feature-tree-stage-2,
         section 2) -- what 'hwut.features.find', '.tree', '.report',
         '.set' and the label 'f/<query>' take.

    parse_query(text)                       -> CQuery   (raises QueryError)
    hit_tuple(query, tree, state_of=None)   -> tuple of implementation ids
    state_needed_f(query)                   -> bool

    query  := step ( '.' step )* [ ':' label ]
    step   := ( name | '*' | '**' | '+' G | name '+' G ) filter*
    filter := '[' expr ']'
    expr   := expr 'OR' expr | expr 'AND' expr | 'NOT' expr
            | '(' expr ')' | atom
    atom   := word | 'key==' key | axis op value
    op     := '==' | '!=' | '<' | '>' | '<=' | '>='

STEPS walk the EXPANDED tree, generic members children as any other:
'name' the child of that name ('*' and '?' inside a name are a glob of
the one step); '*' any one child; '**' any chain of children, the empty
one included, details reached as leaves; '+G' a child deriving from G; 'name+G' the child 'name'
where it derives from G. ':label' a detail of every hit, ':*' each one.

ANCHORING as '.gitignore': a query beginning with a name or '*' starts at
the top of FEATURES/; one beginning with '+G' or '**' at any depth.

FILTERS keep the hits of their step: several in a row mean AND. The
logic is the one of '--label' (plan/label.parse_logic). The words
'implemented', 'open', 'retired', 'ok', 'fail', 'untested' ask the
state -- on an aggregate the FOLDED state, the strict reading;
'key==<k>' holds where the text of the feature, or of one above it,
carries '#<k>'; 'axis op value' compares the feature's value of an axis
of ATTRIBUTES.conf (its row of MATRIX.csv, else the default) as the
axis's type says (feature_attribute.compared_f). A value may be quoted.
A retired feature is a hit only where a filter asks 'retired'.

A HIT IS A NODE. An empty answer is an answer; a PLAIN id -- no glob,
no '**', no '+', no filter -- that names nothing is refused, with the
nearest id: that is a misspelling.
______________________________________________________________________________
"""
import fnmatch
import re
from   dataclasses import dataclass

from .feature_attribute import (CompareError, compared_f, value_of,
                                STATE_WORD_SET, OPERATOR_TUPLE)

NAME     = "name"         # a child of that name (a glob of the step)
ANY      = "any"          # '*'
DEEP     = "deep"         # '**'
GENERIC  = "generic"      # '+G'

_NAME_RE  = re.compile(r"[A-Za-z0-9_*?]+\Z")
_WORD_RE  = re.compile(r"[A-Za-z0-9_]+\Z")
_ATOM_RE  = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*(==|!=|<=|>=|<|>)\s*"
                       r"(.*)\Z", re.S)
_OP_CHARS = "=!<>"


class QueryError(Exception):
    """A query that cannot be meant, or that does not fit the tree: the
    text names the place and, where one is near, the right word."""


@dataclass(frozen=True)
class CStep:
    """One step: its kind, the name (a glob for NAME) and the generic
    feature it must derive from ('' none), its filters as logic trees."""
    kind:         str
    name:         str = ""
    generic:      str = ""
    filter_tuple: tuple = ()


@dataclass(frozen=True)
class CQuery:
    """A query as written and as read: its steps, the label behind ':'
    (None none, '*' every detail)."""
    text:       str
    step_tuple: tuple
    label:      str | None = None

    def plain_f(self):
        """RETURN: True, the query is a plain implementation id: names
        only, no glob, no filter, no '+'."""
        return all(each.kind == NAME and not each.generic
                   and not each.filter_tuple and _WORD_RE.match(each.name)
                   for each in self.step_tuple) \
               and (self.label is None or _WORD_RE.match(self.label))

    def plain_id(self):
        """RETURN: str, the id a plain query writes."""
        return ".".join(each.name for each in self.step_tuple) \
               + ("" if self.label is None else ":" + self.label)


# -- parsing -------------------------------------------------------------------

def parse_query(text):
    """
    RETURN: CQuery, 'text' read

    RAISES: QueryError, naming the place: an empty step, a bracket not
            closed, a word that is no step, a filter that cannot be
            meant. Whether its axes exist is the tree's to say
            ('hit_tuple').
    """
    text = text.strip()
    if not text:
        raise QueryError("the query is empty")
    step_text_list, label = _cut(text)
    step_list = []
    for each in step_text_list:
        step = _step_of(each, text)
        #  '**+G' IS '**' AND '+G': every place G holds, at any depth.
        if step.kind == DEEP and step.generic:
            step_list += [CStep(DEEP), CStep(GENERIC, "", step.generic,
                                             step.filter_tuple)]
        else:
            step_list.append(step)
    if label is not None and label != "*" \
       and not re.fullmatch(r"[A-Za-z0-9_*?]+", label):
        raise QueryError("'%s': ':%s' is no detail label -- '[A-Za-z0-9_]+' "
                         "or '*'" % (text, label))
    return CQuery(text, tuple(step_list), label)


def _cut(text):
    """RETURN: [0] list of str, the steps of 'text', each with its
    filters; [1] str, the label behind ':', None none. A '.' or ':'
    inside a filter cuts nothing."""
    part_list, depth, quote, begin, label = [], 0, None, 0, None
    i = 0
    while i < len(text):
        c = text[i]
        if quote:
            if c == quote: quote = None
        elif c in "\"'" and depth:
            quote = c
        elif c == "[":
            depth += 1
        elif c == "]":
            if depth == 0:
                raise QueryError("'%s': a ']' without its '['" % text)
            depth -= 1
        elif depth == 0 and c == ".":
            part_list.append(text[begin:i])
            begin = i + 1
        elif depth == 0 and c == ":":
            label = text[i + 1:]
            break
        i += 1
    if depth or quote:
        raise QueryError("'%s': a '[' without its ']'" % text)
    part_list.append(text[begin:i])
    return part_list, label


def _step_of(text, query):
    """RETURN: CStep, one step and its filters."""
    head, _, rest = text.partition("[")
    filter_list = []
    if rest:
        filter_list = [_filter_of(each, query)
                       for each in _filter_text_list("[" + rest, query)]
    if not head:
        raise QueryError("'%s': an empty step" % query)
    name, plus, generic = head.partition("+")
    if plus and not _WORD_RE.match(generic):
        raise QueryError("'%s': '+%s' is no generic feature's name"
                         % (query, generic))
    if name == "**":  return CStep(DEEP, "", generic, tuple(filter_list))
    if name == "*":   return CStep(ANY, "", generic, tuple(filter_list))
    if not name and plus:
        return CStep(GENERIC, "", generic, tuple(filter_list))
    if not _NAME_RE.match(name):
        raise QueryError("'%s': '%s' is no step -- a name '[A-Za-z0-9_]+' "
                         "('*', '?' a glob of it), '*', '**', '+G', "
                         "'name+G'" % (query, head))
    return CStep(NAME, name, generic, tuple(filter_list))


def _filter_text_list(text, query):
    """RETURN: list of str, the contents of the brackets '[a][b]' that
    'text' is."""
    result, depth, quote, begin = [], 0, None, 0
    for i, c in enumerate(text):
        if quote:
            if c == quote: quote = None
            continue
        if c in "\"'" and depth:
            quote = c
        elif c == "[":
            if depth == 0: begin = i + 1
            depth += 1
        elif c == "]":
            depth -= 1
            if depth == 0: result.append(text[begin:i])
        elif depth == 0:
            raise QueryError("'%s': '%s' stands behind a filter -- a step "
                             "ends with its filters" % (query, text[i:]))
    return result


def _filter_of(text, query):
    """RETURN: tuple, the filter 'text' as a logic tree whose atoms are
    ('word', w), ('key', k), ('compare', axis, op, value)."""
    from ..plan.label import parse_logic, LabelExprError
    try:
        return parse_logic(_filter_token_list(text, query), _atom_of,
                           ("OR",), "a condition")
    except LabelExprError as error:
        raise QueryError("'%s': [%s]: %s" % (query, text, error)) from error


def _filter_token_list(text, query):
    """RETURN: list of str, the tokens of a filter: brackets, keywords,
    and one token per atom -- 'axis op value' joined however blanks
    stand around the operator; a quoted value kept whole."""
    raw_list, i = [], 0
    while i < len(text):
        c = text[i]
        if c.isspace():
            i += 1
        elif c in "()":
            raw_list.append(c)
            i += 1
        else:
            begin, quote, depth = i, None, 0
            while i < len(text):
                c = text[i]
                if quote:
                    if c == quote: quote = None
                elif c in "\"'":
                    quote = c
                elif c == "[":
                    depth += 1
                elif c == "]":
                    depth -= 1
                elif depth <= 0 and (c.isspace() or c in "()"):
                    break
                i += 1
            if quote:
                raise QueryError("'%s': [%s]: a quote not closed"
                                 % (query, text))
            raw_list.append(text[begin:i])
    token_list = []
    for raw in raw_list:
        if token_list and token_list[-1] not in ("(", ")", "AND", "OR",
                                                 "NOT") \
           and raw not in ("(", ")") \
           and (raw[0] in _OP_CHARS or token_list[-1][-1] in _OP_CHARS):
            token_list[-1] += raw
        else:
            token_list.append(raw)
    return token_list


def _atom_of(token):
    """RETURN: tuple, one atom: ('word', w), ('key', k), ('compare',
    axis, op, value). Raises LabelExprError where the token is none."""
    from ..plan.label import LabelExprError
    if token.startswith("key=="):
        key = token[len("key=="):]
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            raise LabelExprError("'%s': a key follows '#', '[A-Za-z_]"
                                 "[A-Za-z0-9_]*'" % token)
        return ("key", key)
    found = _ATOM_RE.match(token)
    if found is not None:
        axis, op, value = found.groups()
        if value[:1] in _OP_CHARS:
            raise LabelExprError("'%s' is no comparison -- %s"
                                 % (token, " ".join(OPERATOR_TUPLE)))
        if not value:
            raise LabelExprError("'%s': no value behind '%s'" % (token, op))
        if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        return ("compare", axis, op, value)
    if "=" in token and "==" not in token and "!=" not in token:
        raise LabelExprError("'%s': '==' compares; '=' only assigns, in "
                             "'hwut.features.set'" % token)
    if token in STATE_WORD_SET:
        return ("word", token)
    from .suggestion import did_you_mean
    raise LabelExprError("'%s' is no condition -- a state word (%s), "
                         "'key==<key>' or '<axis> <op> <value>'%s"
                         % (token, ", ".join(sorted(STATE_WORD_SET)),
                            did_you_mean(token, sorted(STATE_WORD_SET))))


# -- answering -----------------------------------------------------------------

def _atom_list(tree, found):
    """RETURN: list, 'found' with every atom of a logic tree appended."""
    if tree[0] in ("and", "or"):
        _atom_list(tree[1], found)
        _atom_list(tree[2], found)
    elif tree[0] == "not":
        _atom_list(tree[1], found)
    else:
        found.append(tree)
    return found


def _atoms(query):
    """RETURN: list, every atom of every filter of 'query'."""
    found = []
    for step in query.step_tuple:
        for each in step.filter_tuple: _atom_list(each, found)
    return found


def state_needed_f(query):
    """RETURN: True, a filter of 'query' asks a state word -- the answer
    needs the runs; False, the tree alone answers it."""
    return any(atom[0] == "word" for atom in _atoms(query))


def _checked(query, tree):
    """RETURN: None. RAISES QueryError where a comparison names no axis,
    or does not fit its axis -- before any feature is looked at, so an
    empty answer never hides a wrong filter."""
    from .suggestion import did_you_mean
    for step in query.step_tuple:
        if step.generic and step.generic not in tree.generic_db:
            raise QueryError("'%s': '+%s' is no generic feature%s"
                             % (query.text, step.generic,
                                did_you_mean(step.generic,
                                             sorted(tree.generic_db))))
    for atom in _atoms(query):
        if atom[0] != "compare": continue
        _, name, op, value = atom
        axis = tree.axis_db.get(name)
        if axis is None:
            raise QueryError("'%s': '%s' is no axis -- %s%s"
                             % (query.text, name,
                                "axes: %s" % ", ".join(tree.axis_db)
                                if tree.axis_db else
                                "no FEATURES/ATTRIBUTES.conf defines one",
                                did_you_mean(name, list(tree.axis_db))))
        try:
            compared_f(axis, op, axis.default, value)
        except CompareError as error:
            raise QueryError("'%s': %s" % (query.text, error)) from error


def hit_tuple(query, tree, state_of=None):
    """
    RETURN: tuple of str, the implementation ids 'query' finds in 'tree'
            (feature_tree.CTree), in tree order, each once; empty where
            it finds none.

    'state_of(id)' answers a feature's CState (feature_view); needed only
    where 'state_needed_f(query)'.

    RAISES: QueryError: a plain id that names nothing (the nearest id
            named), an axis unknown or a comparison that does not fit
            it, a state word without 'state_of'.
    """
    _checked(query, tree)
    if state_needed_f(query) and state_of is None:
        raise QueryError("'%s': a state word needs the runs" % query.text)
    retired_f = any(atom == ("word", "retired") for atom in _atoms(query))
    walk = _Walk(tree, retired_f)
    step_list = list(query.step_tuple)
    #  ANCHORING (2.3): '+G' first matches at any depth, as '**' does.
    if step_list[0].kind == GENERIC: step_list.insert(0, CStep(DEEP))
    current = [None]                         # the top of FEATURES/
    for step in step_list:
        current = _stepped(walk, current, step)
        if step.filter_tuple:
            current = [each for each in current
                       if all(_holds(tree, each, f, state_of)
                              for f in step.filter_tuple)]
    if query.label is not None:
        detail_list = []
        for each in current:
            for child in walk.detail_tuple(each):
                if fnmatch.fnmatchcase(child.rpartition(":")[2],
                                       query.label):
                    detail_list.append(child)
        current = detail_list
    order = walk.order_db()
    result = sorted(set(each for each in current if each is not None),
                    key=lambda each: order.get(each, len(order)))
    if not result and query.plain_f():
        plain = query.plain_id()
        if plain not in tree.retired_set:
            from .feature_view import nearest_text
            raise QueryError("'%s' names no feature%s"
                             % (plain, nearest_text(tree, plain)))
    return tuple(result)


class _Walk:
    """The expanded tree as the steps walk it: the top, children (no
    details), details; retired features joined in where asked."""

    def __init__(self, tree, retired_f):
        self.tree = tree
        self.retired_child_db = {}
        if retired_f:
            for each in sorted(tree.retired_set):
                if ":" in each: continue
                parent = each.rpartition(".")[0] or None
                self.retired_child_db.setdefault(parent, []).append(each)

    def child_tuple(self, feature_id):
        """RETURN: tuple of str, the children of 'feature_id' (None: the
        roots), details apart."""
        if feature_id is None:
            live = self.tree.root_tuple
        else:
            live = tuple(each for each in self.tree.children_of(feature_id)
                         if ":" not in each[len(feature_id):])
        return live + tuple(each for each in
                            self.retired_child_db.get(feature_id, ())
                            if each not in live)

    def detail_tuple(self, feature_id):
        """RETURN: tuple of str, the details of 'feature_id'."""
        if feature_id is None: return ()
        live = tuple(each for each in self.tree.children_of(feature_id)
                     if ":" in each[len(feature_id):])
        retired = tuple(each for each in sorted(self.tree.retired_set)
                        if each.startswith(feature_id + ":")) \
                  if self.retired_child_db else ()
        return live + retired

    def generic_f(self, feature_id, generic):
        """RETURN: True, 'feature_id' derives from 'generic'."""
        from .feature_tree import _closure
        entry = self.tree.entry_db.get(feature_id)
        return entry is not None and generic in _closure(
            entry.generic_tuple, self.tree.generic_db)

    def order_db(self):
        """RETURN: dict, id -> its place in tree order; retired ids
        behind the live ones."""
        result = {each: i for i, each in enumerate(self.tree.entry_db)}
        for each in sorted(self.tree.retired_set):
            result.setdefault(each, len(result))
        return result


def _stepped(walk, current, step):
    """RETURN: list, the nodes one 'step' reaches from the nodes
    'current' (None the top)."""
    result = []
    for here in current:
        if step.kind == DEEP:
            #  '**' REACHES THE DETAILS too: they are features of the
            #  first grade (S-at), leaves below their feature.
            stack = [here]
            while stack:
                node = stack.pop()
                result.append(node)
                stack.extend(reversed(walk.child_tuple(node)
                                      + walk.detail_tuple(node)))
            continue
        for child in walk.child_tuple(here):
            name = child.rpartition(".")[2]
            if step.kind == NAME and not fnmatch.fnmatchcase(name, step.name):
                continue
            if step.generic and not walk.generic_f(child, step.generic):
                continue
            result.append(child)
    return [each for each in result if each is not None] \
           if step.kind != DEEP else result


def _holds(tree, feature_id, logic, state_of):
    """RETURN: bool, the filter 'logic' holds for 'feature_id' (None, the
    top, holds none)."""
    if feature_id is None: return False
    kind = logic[0]
    if kind == "and":
        return _holds(tree, feature_id, logic[1], state_of) \
               and _holds(tree, feature_id, logic[2], state_of)
    if kind == "or":
        return _holds(tree, feature_id, logic[1], state_of) \
               or _holds(tree, feature_id, logic[2], state_of)
    if kind == "not":
        return not _holds(tree, feature_id, logic[1], state_of)
    if kind == "key":
        return any(logic[1] in tree.entry_db[each].marks.key_tuple
                   for each in (feature_id,)
                   + tree.ancestor_tuple(feature_id)
                   if each in tree.entry_db)
    if kind == "compare":
        _, name, op, value = logic
        axis = tree.axis_db[name]
        return compared_f(axis, op, value_of(tree, feature_id, axis), value)
    word = logic[1]
    retired_f = feature_id in tree.retired_set
    if word == "retired": return retired_f
    if retired_f:         return False
    state = state_of(feature_id)
    if word in ("implemented", "open"):
        return state.implementation.lower() == word
    return state.verdict == word
