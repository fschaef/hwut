"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE DECLARED STATE OF THE FEATURES (spec/46-feature-tree-stage-2,
         section 1): the axes of 'HWUT_ROOT/FEATURES/ATTRIBUTES.conf' and
         the values of 'HWUT_ROOT/FEATURES/MATRIX.csv' that deviate from
         their defaults.

    read_axes(base, fault)                   -> dict, name -> CAxis
    read_matrix(base, axis_db, id_set, fault) -> CMatrix | None
    matrix_text(matrix)                      -> str, the file as written
    compared_f(axis, op, value, right)       -> bool  (raises CompareError)

    feature_attributes {
        review   { values  = ["open", "reviewed", "approved"]
                   default = "open" }
        approver { pattern = "[a-z][a-z .]*"   default = "" }
        progress { number  = { start = 0  end = 100  step = 10 }
                   default = 0 }
        date     { pattern = "[0-9]{4}-[0-9]{2}-[0-9]{2}"
                   comparator = "date_order.py"  default = "" }
    }

THREE TYPES, each a type of its own: ENUMERATION ('values'), STRING
('pattern', the WHOLE value matches), NUMBER ('number', each of 'start',
'end', 'step' may be left out: no bound; no step is floating point; with
a step a value is start -- 0 where none -- plus a whole multiple of it).
Exactly one of the three keys names an axis's type.

MATRIX.csv: the first row names the columns, 'feature' first; one row
per feature, keyed by its FULL implementation id (a detail
'<id>:<label>'); an empty cell is the default; ';' separates; blanks
around a cell are ignored. NO INHERITANCE: a row says nothing about any
other feature. '#' begins a comment line; a comment glued to a row (no
blank line between) travels with it when the file is written again.

Faults go to 'fault(code, path, message, remedy)': F-13 ATTRIBUTES.conf,
F-14 MATRIX.csv, F-15 MATRIX.csv without ATTRIBUTES.conf.
______________________________________________________________________________
"""
import importlib.util
import os
import re
from   dataclasses import dataclass, field
from   decimal     import Decimal, InvalidOperation

ATTRIBUTES_NAME = "ATTRIBUTES.conf"
MATRIX_NAME     = "MATRIX.csv"
FEATURE_COLUMN  = "feature"
BLOCK_NAME      = "feature_attributes"

ENUMERATION = "enumeration"
STRING      = "string"
NUMBER      = "number"

#  THE STATE WORDS of a query (spec 2.4) name no axis.
STATE_WORD_SET = frozenset(("implemented", "open", "retired",
                            "ok", "fail", "untested"))
OPERATOR_TUPLE = ("==", "!=", "<=", ">=", "<", ">")
AXIS_NAME_RE   = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")

_KIND_KEY_DB = {"values": ENUMERATION, "pattern": STRING, "number": NUMBER}


class CompareError(Exception):
    """A comparison that does not fit the axis: an operator its type does
    not have, a right side its type refuses. The text names the axis and
    its type."""


@dataclass(frozen=True)
class CAxis:
    """One axis of ATTRIBUTES.conf.

    'kind'         ENUMERATION, STRING or NUMBER
    'default'      the value of a feature without a cell, as text
    'value_tuple'  an enumeration's values, in written order
    'pattern'      a string's regular expression
    'start', 'end', 'step'   a number's range, Decimal or None
    'comparator'   a string's comparator script, relative to FEATURES/
    'less'         the script's 'less(a, b)', None where none is named
    """
    name:        str
    kind:        str
    default:     str
    value_tuple: tuple = ()
    pattern:     str = ""
    start:       Decimal | None = None
    end:         Decimal | None = None
    step:        Decimal | None = None
    comparator:  str = ""
    less:        object = field(default=None, compare=False)

    def definition_text(self):
        """RETURN: str, the axis as a reader of a fault needs it: 'review:
        one of open, reviewed, approved', 'approver: a string matching
        '...'', 'progress: a number from 0 to 100 in steps of 10'."""
        if self.kind == ENUMERATION:
            return "%s: one of %s" % (self.name, ", ".join(self.value_tuple))
        if self.kind == STRING:
            return "%s: a string matching '%s'" % (self.name, self.pattern)
        part_list = []
        if self.start is not None: part_list.append("from %s" % self.start)
        if self.end   is not None: part_list.append("to %s" % self.end)
        part_list.append("in steps of %s" % self.step if self.step
                         is not None else "floating point")
        return "%s: a number %s" % (self.name, " ".join(part_list))

    def refusal(self, text):
        """
        RETURN: str, why the axis refuses the value 'text' -- a phrase
                naming the value and what the axis takes
                None, the axis takes it ('' -- the default -- always).
        """
        if text == "": return None
        if self.kind == ENUMERATION:
            if text in self.value_tuple: return None
            return "'%s' is none of %s" % (text, ", ".join(self.value_tuple))
        if self.kind == STRING:
            if re.fullmatch(self.pattern, text): return None
            return "'%s' does not match '%s'" % (text, self.pattern)
        number = number_of(text)
        if number is None:
            return "'%s' is no number" % text
        if self.start is not None and number < self.start:
            return "%s lies below the start %s" % (text, self.start)
        if self.end is not None and number > self.end:
            return "%s lies above the end %s" % (text, self.end)
        if self.step is not None \
           and (number - (self.start or Decimal(0))) % self.step != 0:
            return "%s lies off the grid of %s plus a multiple of %s" \
                   % (text, self.start or 0, self.step)
        return None


@dataclass(frozen=True)
class CMatrix:
    """What MATRIX.csv states: its axis columns in written order, the
    values per implementation id (axis -> text; only the cells that are
    not empty), the comment lines glued to each row, and the comment
    lines that belong to no row ('head_tuple' above the column row,
    'loose_tuple' elsewhere)."""
    column_tuple: tuple
    row_db:       dict
    comment_db:   dict = field(default_factory=dict)
    head_tuple:   tuple = ()
    loose_tuple:  tuple = ()


def number_of(text):
    """RETURN: Decimal, the number 'text' spells (blanks around it
    ignored); None, it spells none -- or an infinity, or NaN."""
    try:
        number = Decimal(str(text).strip())
    except (InvalidOperation, ValueError):
        return None
    return number if number.is_finite() else None


def value_text(value):
    """RETURN: str, a scalar of ATTRIBUTES.conf as a cell would hold it:
    '' for nothing, 'true'/'false', numbers as written by Python."""
    if value is None:          return ""
    if isinstance(value, bool): return "true" if value else "false"
    return str(value)


# -- ATTRIBUTES.conf -----------------------------------------------------------

def read_axes(base, fault):
    """
    RETURN: dict, axis name -> CAxis in written order, what
            '<base>/FEATURES/ATTRIBUTES.conf' states; empty where the
            file does not stand or states faults (each given to 'fault'
            as F-13).
    """
    from ....support.test_writing.python import hwut_hocon
    from .unwrapper import plain_lines
    path = "FEATURES/" + ATTRIBUTES_NAME
    full = os.path.join(base, path)
    if not os.path.isfile(full): return {}
    with open(full, encoding="utf-8") as handle:
        text = handle.read()
    document, fault_list = hwut_hocon.parse(plain_lines(text), path)
    for each in fault_list:
        fault("F-13", path, "%s: %s" % (each.position, each.message))
    if fault_list: return {}
    result, n = {}, 0
    for entry in document.entry_list:
        if entry.key != BLOCK_NAME \
           or not isinstance(entry.node, hwut_hocon.ObjectNode):
            fault("F-13", path, "'%s': only '%s { ... }' stands here"
                  % (entry.key, BLOCK_NAME),
                  "%s { <axis> { values = [...]  default = ... } }"
                  % BLOCK_NAME)
            continue
        for item in entry.node.entry_list:
            n += 1
            axis = _axis_of(item, path, fault, hwut_hocon, base)
            if axis is not None: result[axis.name] = axis
    return result if len(result) == n else {}


def _axis_of(item, path, fault, hwut_hocon, base):
    """RETURN: CAxis, the axis 'item' of the block defines; None where it
    states a fault (given to 'fault')."""
    name  = item.key
    where = "%s: axis '%s'" % (path, name)
    if not AXIS_NAME_RE.match(name) or name in STATE_WORD_SET \
       or name == FEATURE_COLUMN:
        fault("F-13", path, "'%s' is no axis name: '[A-Za-z_][A-Za-z0-9_]*', "
              "none of %s" % (name, ", ".join(sorted(STATE_WORD_SET
                                                     | {FEATURE_COLUMN}))),
              "rename the axis")
        return None
    if not isinstance(item.node, hwut_hocon.ObjectNode):
        fault("F-13", path, "axis '%s' is no block" % name,
              "%s { values = [...]  default = ... }" % name)
        return None
    key_db = {each.key: each.node for each in item.node.entry_list}
    kind_list = [key for key in _KIND_KEY_DB if key in key_db]
    if len(kind_list) != 1:
        fault("F-13", path, "axis '%s' names %s type" % (
              name, "no" if not kind_list else "more than one"),
              "exactly one of 'values', 'pattern', 'number'")
        return None
    kind  = _KIND_KEY_DB[kind_list[0]]
    known = {kind_list[0], "default"} | ({"comparator"} if kind == STRING
                                         else set())
    for key in key_db:
        if key not in known:
            fault("F-13", path, "axis '%s': '%s' is no key of %s %s axis"
                  % (name, key, "an" if kind == ENUMERATION else "a", kind),
                  "keys: %s" % ", ".join(sorted(known)))
            return None
    default_node = key_db.get("default")
    if default_node is not None \
       and not isinstance(default_node, hwut_hocon.ScalarNode):
        fault("F-13", path, "axis '%s': 'default' is no single value" % name)
        return None
    default = value_text(default_node.value) if default_node else ""
    axis = None
    if kind == ENUMERATION:
        node = key_db["values"]
        if not isinstance(node, hwut_hocon.ListNode) or not node.item_list \
           or not all(isinstance(each, hwut_hocon.ScalarNode)
                      for each in node.item_list):
            fault("F-13", path, "axis '%s': 'values' is no list of values"
                  % name, "values = [\"a\", \"b\"]")
            return None
        value_tuple = tuple(value_text(each.value) for each in node.item_list)
        if len(set(value_tuple)) != len(value_tuple) or "" in value_tuple:
            fault("F-13", path, "axis '%s': a value stands twice or is "
                  "empty" % name)
            return None
        if any(";" in each for each in value_tuple):
            fault("F-13", path, "axis '%s': a value holds ';'" % name)
            return None
        axis = CAxis(name, kind, default, value_tuple)
    elif kind == STRING:
        node = key_db["pattern"]
        pattern = value_text(node.value) \
                  if isinstance(node, hwut_hocon.ScalarNode) else None
        try:
            re.compile(pattern or "")
        except re.error as error:
            fault("F-13", path, "axis '%s': the pattern '%s' does not "
                  "compile: %s" % (name, pattern, error))
            return None
        if pattern is None:
            fault("F-13", path, "axis '%s': 'pattern' is no string" % name)
            return None
        comparator, less = "", None
        if "comparator" in key_db:
            comparator = value_text(key_db["comparator"].value) \
                         if isinstance(key_db["comparator"],
                                       hwut_hocon.ScalarNode) else ""
            less, why = _less_of(base, comparator)
            if less is None:
                fault("F-13", path, "axis '%s': the comparator '%s' %s"
                      % (name, comparator, why),
                      "a Python file in FEATURES/ that defines "
                      "'less(a, b)'")
                return None
        axis = CAxis(name, kind, default, pattern=pattern,
                     comparator=comparator, less=less)
    else:
        node = key_db["number"]
        if not isinstance(node, hwut_hocon.ObjectNode):
            fault("F-13", path, "axis '%s': 'number' is no block" % name,
                  "number = { start = 0  end = 100  step = 10 }")
            return None
        bound_db = {}
        for each in node.entry_list:
            number = number_of(value_text(each.node.value)) \
                     if isinstance(each.node, hwut_hocon.ScalarNode) else None
            if each.key not in ("start", "end", "step") or number is None:
                fault("F-13", path, "axis '%s': 'number.%s' -- 'number' "
                      "holds 'start', 'end', 'step', each a number"
                      % (name, each.key))
                return None
            bound_db[each.key] = number
        start, end, step = (bound_db.get(key) for key in ("start", "end",
                                                          "step"))
        if start is not None and end is not None and start > end:
            fault("F-13", path, "axis '%s': start %s exceeds end %s"
                  % (name, start, end))
            return None
        if step is not None and step <= 0:
            fault("F-13", path, "axis '%s': a step of %s -- a step is "
                  "greater than 0" % (name, step))
            return None
        axis = CAxis(name, kind, default, start=start, end=end, step=step)
    #  AN ENUMERATION AND A NUMBER NAME THEIR DEFAULT (the first value
    #  as default is in intend/46's GRAVEYARD); a string's may be empty.
    why = axis.refusal(axis.default) if axis.default != "" \
          or kind == STRING else "is missing -- 'default = ...'"
    if why is not None:
        fault("F-13", where, "the default %s" % why, axis.definition_text())
        return None
    return axis


_less_db = {}


def _less_of(base, comparator):
    """RETURN: [0] callable, 'less' of the comparator script
    '<base>/FEATURES/<comparator>'; None where it cannot be had.
    [1] str, why not ('does not stand', 'does not load: ...', 'has no
    less')."""
    if not comparator or "/" in comparator.replace("\\", "/") \
       or not comparator.endswith(".py"):
        return None, "is no '<name>.py' in FEATURES/ itself"
    path = os.path.join(base, "FEATURES", comparator)
    if path in _less_db: return _less_db[path], ""
    if not os.path.isfile(path): return None, "does not stand"
    import sys
    #  NO '__pycache__/' in FEATURES/: it would read as a feature.
    written_f, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec   = importlib.util.spec_from_file_location(
                     "hwut_comparator_%i" % len(_less_db), path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    except Exception as error:      # the script's own fault, named
        return None, "does not load: %s" % error
    finally:
        sys.dont_write_bytecode = written_f
    less = getattr(module, "less", None)
    if not callable(less): return None, "has no function 'less'"
    _less_db[path] = less
    return less, ""


# -- MATRIX.csv ----------------------------------------------------------------

def read_matrix(base, axis_db, id_set, fault, dangling_list=None):
    """
    RETURN: CMatrix, what '<base>/FEATURES/MATRIX.csv' states, faults
            given to 'fault' (F-14; F-15 where no axis is defined)
            None, the file does not stand
    'id_set' holds every implementation id a row may name; a row naming
    another goes, as (MATRIX_NAME, id), to 'dangling_list' where one is
    given, else it is a fault.
    """
    path = "FEATURES/" + MATRIX_NAME
    full = os.path.join(base, path)
    if not os.path.isfile(full): return None
    if not axis_db:
        fault("F-15", path, "%s stands without %s" % (MATRIX_NAME,
                                                       ATTRIBUTES_NAME),
              "define the axes in FEATURES/%s, or remove %s"
              % (ATTRIBUTES_NAME, MATRIX_NAME))
        return CMatrix((), {})
    with open(full, encoding="utf-8") as handle:
        line_list = handle.read().splitlines()
    column_tuple, row_db, comment_db = None, {}, {}
    head, loose, pending = [], [], []
    for line_n, line in enumerate(line_list, 1):
        where = "%s:%i" % (path, line_n)
        if not line.strip():
            #  ABOVE THE COLUMN ROW a comment is the file's head.
            if column_tuple is None: head += pending + [line]
            else:                    loose += pending
            pending = []
            continue
        if line.lstrip().startswith("#"):
            pending.append(line)
            continue
        cell_list = [each.strip() for each in line.split(";")]
        if column_tuple is None:
            head += pending
            pending = []
            if cell_list[0] != FEATURE_COLUMN:
                fault("F-14", where, "the first column is '%s', not '%s'"
                      % (cell_list[0], FEATURE_COLUMN),
                      "%s ; %s" % (FEATURE_COLUMN, " ; ".join(axis_db)))
                return CMatrix((), {})
            column_tuple = tuple(cell_list[1:])
            for axis in column_tuple:
                if axis not in axis_db:
                    fault("F-14", where, "the column '%s' names no axis of "
                          "%s" % (axis, ATTRIBUTES_NAME),
                          "axes: %s" % ", ".join(axis_db))
            if len(set(column_tuple)) != len(column_tuple):
                fault("F-14", where, "a column stands twice")
            continue
        feature_id = cell_list[0]
        if len(cell_list) > len(column_tuple) + 1:
            fault("F-14", where, "%i cells, the columns are %i"
                  % (len(cell_list), len(column_tuple) + 1),
                  "a value holds no ';'")
            continue
        if feature_id not in id_set and dangling_list is not None:
            dangling_list.append((MATRIX_NAME, feature_id))
            pending = []
            continue
        if feature_id not in id_set:
            from .suggestion import did_you_mean
            fault("F-14", where, "'%s' names no implementation id%s"
                  % (feature_id, did_you_mean(feature_id, sorted(id_set))),
                  "hwut.features.rename follows a move; "
                  "hwut.sanitize.propose names the row to forget")
            continue
        if feature_id in row_db:
            fault("F-14", where, "'%s' has a row already" % feature_id,
                  "one row per feature")
            continue
        value_db = {}
        for axis, value in zip(column_tuple, cell_list[1:]):
            if not value or axis not in axis_db: continue
            why = axis_db[axis].refusal(value)
            if why is not None:
                fault("F-14", where, "%s: %s" % (axis, why),
                      axis_db[axis].definition_text())
                continue
            value_db[axis] = value
        row_db[feature_id] = value_db
        if pending: comment_db[feature_id] = tuple(pending)
        pending = []
    loose += pending
    while head and not head[-1].strip(): head.pop()
    return CMatrix(column_tuple or (), row_db, comment_db, tuple(head),
                   tuple(loose))


def matrix_text(matrix, axis_db):
    """RETURN: str, MATRIX.csv as hwut writes it: the head comments, the
    column row ('feature' and every axis of 'axis_db' that some row or
    the file's columns name, in the order of ATTRIBUTES.conf), the rows
    sorted by id, each after its glued comments; a row of defaults only
    is dropped, its comments with it; the loose comments last."""
    used = set(matrix.column_tuple)
    for value_db in matrix.row_db.values(): used |= set(value_db)
    column_list = [axis for axis in axis_db if axis in used]
    line_list   = list(matrix.head_tuple) + ([""] if matrix.head_tuple
                                             else [])
    width = max([len(FEATURE_COLUMN)] + [len(each) for each, value_db
                                         in matrix.row_db.items()
                                         if _deviating(value_db, axis_db)])
    line_list.append(_row_text(FEATURE_COLUMN, column_list, width))
    for feature_id in sorted(matrix.row_db):
        value_db = _deviating(matrix.row_db[feature_id], axis_db)
        if not value_db: continue
        line_list += list(matrix.comment_db.get(feature_id, ()))
        line_list.append(_row_text(feature_id, [value_db.get(axis, "")
                                                for axis in column_list],
                                   width))
    if matrix.loose_tuple:
        line_list += [""] + list(matrix.loose_tuple)
    return "\n".join(line_list) + "\n"


def _deviating(value_db, axis_db):
    """RETURN: dict, the cells of 'value_db' whose value is not their
    axis's default."""
    return {axis: value for axis, value in value_db.items()
            if value != "" and axis in axis_db
            and not _same(axis_db[axis], value, axis_db[axis].default)}


def _same(axis, left, right):
    """RETURN: True, the two values are one on 'axis' -- numbers by
    value, everything else by text."""
    if axis.kind == NUMBER:
        return number_of(left) == number_of(right) is not None \
               or left == right
    return left == right


def _row_text(first, cell_list, width):
    """RETURN: str, one row: the first cell padded to 'width', the others
    behind ' ; ', trailing blanks dropped."""
    return ("%-*s ; %s" % (width, first, " ; ".join(cell_list))).rstrip() \
           if cell_list else first


def value_of(tree, feature_id, axis):
    """RETURN: str, the value of 'axis' (a CAxis) for 'feature_id': its
    cell in MATRIX.csv, else the default."""
    matrix = tree.matrix
    if matrix is not None:
        value = matrix.row_db.get(feature_id, {}).get(axis.name, "")
        if value != "": return value
    return axis.default


# -- comparing -----------------------------------------------------------------

def compared_f(axis, op, value, right):
    """
    RETURN: bool, 'value' (a feature's) 'op' 'right' holds on 'axis'

    RAISES: CompareError, naming the axis and its type: an ordering
            operator on an enumeration, a value no enumeration holds, a
            right side no number on a number axis, a glob there; a
            comparator 'less' that raises (its message named).

    ENUMERATION '==' '!=' only. NUMBER all six, as numbers. STRING '=='
    '!=' with a glob on the right; the four orders by code point -- or by
    the axis's 'less(a, b)': a > b is less(b, a), a <= b not less(b, a),
    a >= b not less(a, b).
    """
    import fnmatch
    if op not in OPERATOR_TUPLE:
        raise CompareError("'%s' is no comparison -- %s"
                           % (op, " ".join(OPERATOR_TUPLE)))
    if axis.kind == ENUMERATION:
        if op not in ("==", "!="):
            raise CompareError("'%s %s %s': '%s' is an enumeration -- it "
                               "has '==' and '!=' only"
                               % (axis.name, op, right, axis.name))
        if right not in axis.value_tuple:
            raise CompareError("'%s %s %s': '%s' is none of %s"
                               % (axis.name, op, right, right,
                                  ", ".join(axis.value_tuple)))
        return (value == right) == (op == "==")
    if axis.kind == NUMBER:
        number = number_of(right)
        if number is None:
            why = "a glob" if set(right) & set("*?[") else "no number"
            raise CompareError("'%s %s %s': '%s' is a number axis -- '%s' "
                               "is %s" % (axis.name, op, right, axis.name,
                                          right, why))
        left = number_of(value)
        if left is None: return op == "!="
        return {"==": left == number, "!=": left != number,
                "<":  left <  number, ">":  left >  number,
                "<=": left <= number, ">=": left >= number}[op]
    if op in ("==", "!="):
        return fnmatch.fnmatchcase(value, right) == (op == "==")
    less = axis.less or (lambda a, b: a < b)
    try:
        if op == "<":  return bool(less(value, right))
        if op == ">":  return bool(less(right, value))
        if op == "<=": return not less(right, value)
        return not less(value, right)
    except Exception as error:
        raise CompareError("'%s %s %s': the comparator '%s' raised for "
                           "('%s', '%s'): %s"
                           % (axis.name, op, right, axis.comparator, value,
                              right, error)) from error
