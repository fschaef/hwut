"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE COOKED TREE WRITTEN IN ANOTHER FORMAT -- the writers behind
         'hwucon.to.json', 'hwucon.to.toml', 'hwucon.to.xml' and
         'hwucon.to.hocon' and 'hwucon.to.csv' (README section 15).

Each writer takes the plain tree of 'plain.cooked' and the options of the
command line and returns the text. What the format cannot hold raises
'plain.Refused', naming the option that helps.

THE XML DOCUMENT is this module's own: XML has no objects, lists or types,
so each is an element --

    <hwucon>                                  the outermost object
      <entry key="title"><string>T</string></entry>
      <entry key="caps"><object> <entry .../> </object></entry>
      <entry key="list"><list><integer>1</integer><null/></list></entry>
    </hwucon>

    <string> <integer> <float> <boolean> <null/> <object> <list>

and 'hwucon.from.xml' reads exactly this document back.
______________________________________________________________________________
"""
import csv
import io
import json
import re

from .plain import Obj, Refused, key_text, path_text, scalar_text, written

#  WHAT A DOUBLE HOLDS EXACTLY: the integers JSON's readers agree on.
_DOUBLE_EXACT   = 2**53
_TOML_BARE_RE   = re.compile(r"[A-Za-z0-9_-]+\Z")


# ----------------------------------------------------------------------- json

def json_text(tree, option):
    """
    RETURN: str, 'tree' as a JSON document, two blanks a level, keys in
            written order.
    RAISES: Refused, for an integer beyond +-2**53 where '--big-integer'
            does not say how it is written.
    """
    return json.dumps(_json_ready(tree, option, ()), indent=2,
                      ensure_ascii=False) + "\n"


def _json_ready(tree, option, path):
    """RETURN: object, 'tree' with every integer JSON's readers would round
    treated as '--big-integer' says."""
    if isinstance(tree, dict):
        return {key: _json_ready(value, option, path + (key,))
                for key, value in tree.items()}
    if isinstance(tree, list):
        return [_json_ready(item, option, path + (i,))
                for i, item in enumerate(tree)]
    if isinstance(tree, int) and not isinstance(tree, bool) \
       and abs(tree) > _DOUBLE_EXACT:
        if option.big_integer is None:
            raise Refused(
                "%s holds %i: JSON writes it exactly, but a reader that "
                "keeps numbers as doubles (JavaScript, jq) rounds beyond "
                "+-%i" % (path_text(path), tree, _DOUBLE_EXACT),
                "'--big-integer=number' writes %i, '--big-integer=string' "
                "writes \"%i\"" % (tree, tree))
        if option.big_integer == "string": return str(tree)
    return tree


# ----------------------------------------------------------------------- toml

def toml_text(tree, option):
    """
    RETURN: str, 'tree' as a TOML document: of every object its values
            first, then its objects as tables '[a.b]' (TOML's own order);
            an object inside a list as an inline table.
    RAISES: Refused, for a 'null' where '--null' does not say what becomes
            of it: TOML has none.
    """
    line_list = []
    _toml_table(_toml_ready(tree, option, ()), (), line_list)
    return "".join(line + "\n" for line in line_list)


_OMITTED = object()


def _toml_ready(tree, option, path):
    """RETURN: object, 'tree' without 'null': left out or written "null",
    as '--null' says."""
    if isinstance(tree, dict):
        result = {}
        for key, value in tree.items():
            ready = _toml_ready(value, option, path + (key,))
            if ready is not _OMITTED: result[key] = ready
        return result
    if isinstance(tree, list):
        ready_list = [_toml_ready(item, option, path + (i,))
                      for i, item in enumerate(tree)]
        return [ready for ready in ready_list if ready is not _OMITTED]
    if tree is None:
        if option.null is None:
            raise Refused(
                "%s holds null: TOML has no value for nothing"
                % path_text(path),
                "'--null=omit' leaves the entry out, '--null=string' "
                "writes \"null\"")
        return _OMITTED if option.null == "omit" else "null"
    return tree


def _toml_key(key):
    """RETURN: str, the key as TOML states it: bare or in quotes."""
    return key if _TOML_BARE_RE.match(key) else _toml_string(key)


def _toml_string(text):
    """RETURN: str, a TOML basic string."""
    def escaped(c):
        """RETURN: str, the character as a basic string holds it."""
        if c in '"\\': return "\\" + c
        if c in "\b\t\n\f\r": return "\\" + "btnfr"["\b\t\n\f\r".index(c)]
        if ord(c) < 0x20 or ord(c) == 0x7F: return "\\u%04X" % ord(c)
        return c
    return '"%s"' % "".join(escaped(c) for c in text)


def _toml_value(value):
    """RETURN: str, the value on one line: a scalar, an array, an inline
    table."""
    if isinstance(value, dict):
        return "{%s}" % ", ".join("%s = %s" % (_toml_key(k), _toml_value(v))
                                   for k, v in value.items())
    if isinstance(value, list):
        return "[%s]" % ", ".join(_toml_value(item) for item in value)
    if isinstance(value, bool): return "true" if value else "false"
    if isinstance(value, str):  return _toml_string(value)
    return repr(value)


def _toml_table(tree, path, line_list):
    """RETURN: None. The table at 'path' appended to 'line_list': its
    header (none for the root), its values, then its tables."""
    table_list = [(k, v) for k, v in tree.items() if isinstance(v, dict)]
    value_list = [(k, v) for k, v in tree.items() if not isinstance(v, dict)]
    if path and (value_list or not table_list):
        if line_list: line_list.append("")
        line_list.append("[%s]" % ".".join(_toml_key(k) for k in path))
    for key, value in value_list:
        line_list.append("%s = %s" % (_toml_key(key), _toml_value(value)))
    for key, value in table_list:
        _toml_table(value, path + (key,), line_list)


# ------------------------------------------------------------------------ xml

def _xml_writable_f(c):
    """RETURN: bool, XML 1.0 admits the character in a document."""
    n = ord(c)
    return n in (0x9, 0xA, 0xD) or 0x20 <= n <= 0xD7FF \
           or 0xE000 <= n <= 0xFFFD or n >= 0x10000


def _xml_text(text, option, path, attribute_f=False):
    """
    RETURN: str, 'text' as XML character data -- as an attribute's value
            under 'attribute_f'; a carriage return, and in an attribute a
            tab and a line feed, as character references, so that a reader
            gives back what was written.
    RAISES: Refused, for a character XML 1.0 admits nowhere, where
            '--unwritable' does not say what becomes of it.
    """
    result = []
    for c in text:
        if not _xml_writable_f(c):
            if option.unwritable is None:
                raise Refused(
                    "%s holds the character U+%04X, which XML 1.0 admits "
                    "nowhere, not even as a reference"
                    % (path_text(path), ord(c)),
                    "'--unwritable=drop' leaves it out, '--unwritable=mark' "
                    "writes U+FFFD in its place")
            if option.unwritable == "mark": result.append("\uFFFD")
        elif c in "&<>": result.append({"&": "&amp;", "<": "&lt;", ">": "&gt;"}[c])
        elif c == '"' and attribute_f:              result.append("&quot;")
        elif c == "\r" or attribute_f and c in "\t\n": result.append("&#%i;" % ord(c))
        else: result.append(c)
    return "".join(result)


def xml_text(tree, option):
    """
    RETURN: str, 'tree' as the XML document of this module's head.
    RAISES: Refused, for a character XML 1.0 admits nowhere.
    """
    line_list = ['<?xml version="1.0" encoding="UTF-8"?>', "<hwucon>"]
    _xml_entries(tree, option, (), "  ", line_list)
    line_list.append("</hwucon>")
    return "".join(line + "\n" for line in line_list)


def _xml_entries(tree, option, path, lead, line_list):
    """RETURN: None. One '<entry key=...>' per entry of the object."""
    for key, value in tree.items():
        head = '%s<entry key="%s">' % (lead, _xml_text(key, option, path + (key,), True))
        _xml_value(head, "</entry>", value, option, path + (key,), lead, line_list)


def _xml_value(head, tail, value, option, path, lead, line_list):
    """RETURN: None. The element of 'value' appended between 'head' and
    'tail': on one line for a scalar, over several for an object or list."""
    if isinstance(value, dict):
        if not value:
            line_list.append(head + "<object/>" + tail)
            return
        line_list.append(head + "<object>")
        _xml_entries(value, option, path, lead + "  ", line_list)
        line_list.append(lead + "</object>" + tail)
    elif isinstance(value, list):
        if not value:
            line_list.append(head + "<list/>" + tail)
            return
        line_list.append(head + "<list>")
        for i, item in enumerate(value):
            _xml_value(lead + "  ", "", item, option, path + (i,),
                       lead + "  ", line_list)
        line_list.append(lead + "</list>" + tail)
    elif value is None:           line_list.append(head + "<null/>" + tail)
    elif isinstance(value, bool): line_list.append("%s<boolean>%s</boolean>%s" % (head, "true" if value else "false", tail))
    elif isinstance(value, int):  line_list.append("%s<integer>%i</integer>%s" % (head, value, tail))
    elif isinstance(value, float): line_list.append("%s<float>%r</float>%s" % (head, value, tail))
    else: line_list.append("%s<string>%s</string>%s" % (head, _xml_text(value, option, path), tail))


# ---------------------------------------------------------------------- hocon

def hocon_text(tree, option):
    """RETURN: str, 'tree' as a HOCON document. A cooked HWUCON text IS
    HOCON but for the control characters HWUCON has no escape for: they are
    written '\\uXXXX' here. HOCON knows no folded table: none is written."""
    del option
    return _HOCON_CONTROL_RE.sub(lambda m: "\\u%04X" % ord(m.group()),
                                 written(tree, fold_f=False))


_HOCON_CONTROL_RE = re.compile("[\x00-\x08\x0B-\x1F\x7F-\x9F]")


# ------------------------------------------------------------------------ csv

DELIMITER_DB = {None: ",", "comma": ",", "semicolon": ";", "tab": "\t"}


def csv_text(tree, option):
    """
    RETURN: str, the one table of 'tree' as a CSV document: its keys in the
            first line, an element a line.
    RAISES: Refused, for a tree that holds no table or several, for elements
            that differ in their keys, for a cell that is a list, an object
            or null.
    """
    key, value  = _csv_table(tree, option)
    named_f     = isinstance(value, dict)
    row_list    = list(value.values()) if named_f else value
    column_list = list(row_list[0])
    if named_f:
        if option.row_name is None:
            raise Refused(
                "%s: its elements have names (%s, ...), and CSV has columns "
                "only" % (key_text(key), key_text(next(iter(value)))),
                "'--row-name=<column>' writes them into a column of that name")
        if option.row_name in column_list:
            raise Refused("%s: the elements state a '%s' already"
                          % (key_text(key), option.row_name),
                          "'--row-name=<column>' takes another name")
    name_list = list(value) if named_f else range(len(value))
    result    = io.StringIO()
    writer    = csv.writer(result, delimiter=DELIMITER_DB[option.delimiter],
                           lineterminator="\n")
    writer.writerow([option.row_name] * named_f + column_list)
    for name, row in zip(name_list, row_list):
        writer.writerow([name] * named_f
                        + [_csv_cell(row[column], option, (key, name, column))
                           for column in column_list])
    return result.getvalue()


def _csv_table(tree, option):
    """RETURN: (str, object), the key '--root' names, or the only one, and
    what it holds: elements of one kind.
    RAISES: Refused, it holds none."""
    if option.root is None and len(tree) != 1:
        raise Refused(
            "the text states %i keys: a CSV document is one table" % len(tree),
            "'--root=<key>' names the one to write")
    key = next(iter(tree)) if option.root is None else option.root
    if key not in tree:
        raise Refused("no key %s stands in the text" % key_text(key))
    value    = tree[key]
    row_list = list(value.values()) if isinstance(value, dict) else \
               value if isinstance(value, list) else []
    if not row_list or not all(isinstance(row, Obj) and row for row in row_list):
        raise Refused("%s is no table: it holds something else than objects "
                      "of one kind" % key_text(key))
    for i, row in enumerate(row_list):
        name = list(value)[i] if isinstance(value, dict) else i
        lack = [c for c in row_list[0] if c not in row]
        more = [c for c in row if c not in row_list[0]]
        if lack or more:
            raise Refused(
                "%s %s '%s' where the first element does%s: a table has the "
                "same keys in every element"
                % (path_text((key, name)), "lacks" if lack else "states",
                   (lack or more)[0], "" if lack else " not"))
    return key, value


def _csv_cell(value, option, path):
    """RETURN: str, the scalar as a CSV cell: a string as it is, any other as
    HWUCON states it.
    RAISES: Refused, for what a cell cannot hold."""
    if isinstance(value, (dict, list)):
        raise Refused("%s holds %s: a cell of CSV holds one value"
                      % (path_text(path),
                         "a list" if isinstance(value, list) else "an object"))
    if value is None:
        if option.null == "empty": return ""
        if option.null != "string":
            raise Refused("%s holds null: CSV has no value for nothing"
                          % path_text(path),
                          "'--null=empty' leaves the cell empty, "
                          "'--null=string' writes \"null\"")
    return value if isinstance(value, str) else scalar_text(value)


WRITER_DB = {"json": json_text, "toml": toml_text, "xml": xml_text,
             "hocon": hocon_text, "csv": csv_text}
