"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A JSON, TOML, XML OR CSV DOCUMENT READ INTO THE PLAIN TREE -- the
         readers behind 'hwucon.from.json', 'hwucon.from.toml',
         'hwucon.from.xml' and 'hwucon.from.csv' (README section 15);
         'hocon.py' reads HOCON.

Each reader takes the text, the file's name for its messages and the
options of the command line, and returns

    [0] Obj, the tree; None where something was refused
    [1] list[Refused], everything HWUCON cannot hold, each naming the
        option that helps

A reader refuses; it never guesses. 'hwucon.from.xml' reads the document
'hwucon.to.xml' writes ('to.py') and no other: an XML document of another
shape has no one tree.
______________________________________________________________________________
"""
import csv
import datetime
import io
import json
import math
import re
import tomllib
import xml.etree.ElementTree as ElementTree

from .plain import (Obj, Refused, Table, INT64_MIN, INT64_MAX, RANGE_TEXT,
                    key_text, path_text)
from .to    import DELIMITER_DB


class _Reading:
    """What every reader shares: the options, and the refusals so far."""
    def __init__(self, file, option):
        """RETURN: _Reading for 'file' under 'option', nothing refused."""
        self.file, self.option, self.refused_list = file, option, []

    def refuse(self, message, hint=None):
        """RETURN: None. Notes one refusal, the file's name before it."""
        self.refused_list.append(Refused("%s: %s" % (self.file, message), hint))

    def number(self, value, path):
        """RETURN: object, the number as HWUCON holds it: an integer of 64
        bits, a finite float -- or what '--big-integer' and '--non-finite'
        make of one that is neither; None where it was refused."""
        if isinstance(value, bool): return value
        if isinstance(value, int) and not INT64_MIN <= value <= INT64_MAX:
            if self.option.big_integer == "float":  return float(value)
            if self.option.big_integer == "string": return str(value)
            self.refuse(
                "%s holds %i: beyond the 64-bit signed integers %s"
                % (path_text(path), value, RANGE_TEXT),
                "'--big-integer=float' writes %r, '--big-integer=string' "
                "writes \"%i\"" % (float(value), value))
            return None
        if isinstance(value, float) and not math.isfinite(value):
            name = "nan" if math.isnan(value) else \
                   "inf" if value > 0 else "-inf"
            if self.option.non_finite == "null":   return None
            if self.option.non_finite == "string": return name
            self.refuse(
                "%s holds %s: HWUCON has no float that is no number"
                % (path_text(path), name),
                "'--non-finite=null' writes null, '--non-finite=string' "
                "writes \"%s\"" % name)
            return None
        return value

    def tree(self, value, path):
        """RETURN: object, a document's value as plain data: every dict an
        Obj, every number through 'number'."""
        if isinstance(value, dict):
            return Obj((key, self.tree(member, path + (key,)))
                       for key, member in value.items())
        if isinstance(value, list):
            return [self.tree(item, path + (i,)) for i, item in enumerate(value)]
        if isinstance(value, (datetime.datetime, datetime.date, datetime.time)):
            if self.option.date == "string": return value.isoformat()
            self.refuse(
                "%s holds the date or time %s: HWUCON has strings, numbers, "
                "booleans and null" % (path_text(path), value.isoformat()),
                "'--date=string' writes \"%s\"" % value.isoformat())
            return None
        return self.number(value, path)

    def rooted(self, value):
        """RETURN: Obj, the document's outermost value as an object: itself,
        or under the key '--root' names; None where it is no object and no
        key was named."""
        if isinstance(value, dict): return value
        if self.option.root is not None: return Obj({self.option.root: value})
        self.refuse(
            "the document is %s, not an object: a HWUCON text is a set of "
            "keys" % ("a list" if isinstance(value, list) else "one value"),
            "'--root=<key>' writes it under that key")
        return None

    def result(self, tree):
        """RETURN: (tree, refusals); the tree None where one was refused."""
        return (None if self.refused_list else tree), self.refused_list


def json_tree(text, file, option):
    """RETURN: as the module's head says, for a JSON document. A key stated
    twice in one object is refused unless '--duplicate' says which holds."""
    reading = _Reading(file, option)

    def pairs(pair_list):
        """RETURN: dict of one JSON object's pairs, a key standing once."""
        result = {}
        for key, value in pair_list:
            if key in result:
                if option.duplicate is None:
                    reading.refuse(
                        "the key \"%s\" is stated twice in one object: JSON "
                        "does not say which holds, a HWUCON member stands "
                        "once" % key,
                        "'--duplicate=last' keeps the last, "
                        "'--duplicate=first' the first")
                if option.duplicate != "last": continue
            result[key] = value
        return result

    try:
        value = json.loads(text, object_pairs_hook=pairs)
    except json.JSONDecodeError as error:
        reading.refused_list.append(Refused("%s:%i:%i: no JSON: %s" % (
            file, error.lineno, error.colno, error.msg)))
        return reading.result(None)
    return reading.result(reading.rooted(reading.tree(value, ())))


def toml_tree(text, file, option):
    """RETURN: as the module's head says, for a TOML document. Its comments
    are not carried: the reader of TOML at hand gives none."""
    reading = _Reading(file, option)
    try:
        value = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        reading.refuse("no TOML: %s" % error)
        return reading.result(None)
    return reading.result(reading.tree(value, ()))


_XML_NAME_TEXT = "<string>, <integer>, <float>, <boolean>, <null/>, " \
                 "<object>, <list>"


def xml_tree(text, file, option):
    """RETURN: as the module's head says, for the XML document
    'hwucon.to.xml' writes."""
    reading = _Reading(file, option)
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError as error:
        reading.refused_list.append(Refused("%s:%i:%i: no XML: %s" % (
            file, error.position[0], error.position[1] + 1,
            str(error).split(": line ")[0])))
        return reading.result(None)
    if root.tag != "hwucon":
        reading.refuse(
            "the document's element is <%s>: 'hwucon.from.xml' reads the "
            "document 'hwucon.to.xml' writes, <hwucon> of <entry key=...> "
            "-- an XML document of another shape has no one tree" % root.tag)
        return reading.result(None)
    return reading.result(_xml_object(root, reading, ()))


def _xml_object(element, reading, path):
    """RETURN: Obj, the entries of '<hwucon>' or '<object>'."""
    result = Obj()
    for child in element:
        key = child.get("key")
        if child.tag != "entry" or key is None or len(child) != 1:
            reading.refuse(
                "%s: <%s> where an object holds <entry key=\"...\"> with "
                "one value each" % (path_text(path), child.tag))
            continue
        if key in result:
            reading.refuse("%s is stated twice" % path_text(path + (key,)))
            continue
        result[key] = _xml_value(child[0], reading, path + (key,))
    return result


def _xml_value(element, reading, path):
    """RETURN: object, the value the element states; None where it states
    none (refused)."""
    tag, text = element.tag, element.text or ""
    if tag == "object":  return _xml_object(element, reading, path)
    if tag == "list":
        return [_xml_value(child, reading, path + (i,))
                for i, child in enumerate(element)]
    if tag == "null":    return None
    if tag == "string":  return text
    if tag == "boolean" and text in ("true", "false"): return text == "true"
    try:
        if tag == "integer": return reading.number(int(text), path)
        if tag == "float":   return reading.number(float(text), path)
    except ValueError:
        pass
    if tag in ("boolean", "integer", "float"):
        reading.refuse("%s: '%s' is no %s" % (path_text(path), text, tag))
    else:
        reading.refuse("%s: <%s> is no value; the values are %s"
                       % (path_text(path), tag, _XML_NAME_TEXT))
    return None


#  WHAT A CELL OF A COLUMN WITH A TYPE MUST BE: (the pattern, its reading,
#  its name). The caller names the type; nothing is guessed.
_CELL_TYPE_DB = {
    "integer": (re.compile(r"[+-]?[0-9]+\Z"), int, "integer"),
    "float":   (re.compile(r"[+-]?([0-9]+\.?[0-9]*|\.[0-9]+)([eE][+-]?[0-9]+)?\Z"),
                float, "float"),
    "boolean": (re.compile(r"(true|false)\Z"), lambda text: text == "true",
                "'true' or 'false'"),
}


def csv_tree(text, file, option):
    """RETURN: as the module's head says, for a CSV document: a 'Table' under
    the key '--root' names, the first line its columns.

    A CELL IS TEXT, unless the caller names its column (ruled 2026-12-23):
    '01067' stays "01067". Nothing is guessed."""
    reading   = _Reading(file, option)
    reader    = csv.reader(io.StringIO(text, newline=""), strict=True,
                           delimiter=DELIMITER_DB[option.delimiter])
    line_list = []                          # (line it begins on, its cells)
    try:
        begin = 1
        for cell_list in reader:
            line_list.append((begin, cell_list or [""]))
            begin = reader.line_num + 1
    except csv.Error as error:
        reading.refuse("%i: no CSV: %s" % (reader.line_num, error))
        return reading.result(None)
    if not line_list:
        reading.refuse("the document is empty: its first line names the "
                       "columns")
        return reading.result(None)
    head    = line_list[0][1]
    type_db = _csv_type_db(head, reading)
    for i, name in enumerate(head):
        if name in head[:i]:
            reading.refuse("1: the column \"%s\" is stated twice: a HWUCON "
                           "member stands once" % name)
    if len(head) == 1 and (";" in head[0] or "\t" in head[0]):
        option.warning_list = [
            "%s: one column, %s: '--delimiter=semicolon' or '=tab' parts the "
            "cells there" % (file, key_text(head[0]))]
    row_list = []
    for line, cell_list in line_list[1:]:
        if len(cell_list) != len(head):
            reading.refuse("%i: cells: %i; columns the first line names: %i"
                           % (line, len(cell_list), len(head)),
                           None if option.delimiter or len(head) > 1 else
                           "'--delimiter=semicolon' or '=tab' parts the cells "
                           "there")
            continue
        row_list.append(Obj(
            (name, _csv_value(cell, type_db.get(name), reading, line, name))
            for name, cell in zip(head, cell_list)))
    if option.root is None:
        reading.refuse("a CSV document is a table without a name: a HWUCON "
                       "text is a set of keys",
                       "'--root=<key>' writes it under that key")
    return reading.result(Obj({option.root: Table(row_list, head)}))


def _csv_type_db(head, reading):
    """RETURN: dict[str, str], column -> 'integer', 'float' or 'boolean', as
    the command line names them; what it names and 'head' lacks, or names
    twice, is refused."""
    result = {}
    for kind in _CELL_TYPE_DB:
        for name_text in getattr(reading.option, kind) or ():
            for name in name_text.split(","):
                if name not in head:
                    reading.refuse("'--%s=%s': the columns are %s" % (
                        kind, name, ", ".join(map(key_text, head))))
                elif result.get(name, kind) != kind:
                    reading.refuse("'--%s=%s': the column is named '--%s' too"
                                   % (kind, name, result[name]))
                result.setdefault(name, kind)
    return result


def _csv_value(cell, kind, reading, line, name):
    """RETURN: object, the cell as HWUCON holds it: a string, or what 'kind'
    makes of it; None where it is empty and '--empty=null' says so, or where
    it was refused."""
    if kind is None: return cell
    if cell == "" and reading.option.empty == "null": return None
    pattern, value_of, what = _CELL_TYPE_DB[kind]
    if pattern.match(cell): return reading.number(value_of(cell), (name,))
    reading.refuse("%i: %s holds \"%s\", no %s" % (line, key_text(name), cell, what),
                   "'--empty=null' writes an empty cell of such a column as "
                   "null" if cell == "" else None)
    return None


READER_DB = {"json": json_tree, "toml": toml_tree, "xml": xml_tree,
             "csv": csv_tree}
