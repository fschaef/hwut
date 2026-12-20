"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A JSON, TOML OR XML DOCUMENT READ INTO THE PLAIN TREE -- the
         readers behind 'hwucon.from.json', 'hwucon.from.toml' and
         'hwucon.from.xml' (README section 15); 'hocon.py' reads HOCON.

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
import datetime
import json
import math
import tomllib
import xml.etree.ElementTree as ElementTree

from .plain import Obj, Refused, INT64_MIN, INT64_MAX, RANGE_TEXT, path_text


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


READER_DB = {"json": json_tree, "toml": toml_tree, "xml": xml_tree}
