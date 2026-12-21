#! /usr/bin/env python3
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:   "HWUCON's reference parser under stress: size, round trip, one fault each, blanks"
#     choices: ["scale", "deep", "round-trip", "one-fault", "blanks", "line-ends"]
# }
#
"""
______________________________________________________________________________

PURPOSE: The reference parser ('hwut/auxiliary/hwut_hocon.py') challenged
         beyond the hand-written cases of its own page
         ('support/test_writing/python/TEST/test-hwut_hocon.py'): many
         texts, made by rule, each property counted. The ports are held
         to that page by link; this one is the reference's alone.

CHOICES: scale       big texts end within a bound, and in linear time
         deep        100 000 levels of every kind of nesting are read: the
                     parse keeps its own stack (ruled 2026-12-20)
         round-trip  random trees, written by 'hwucon.plain.written', read
                     back: the same tree, no fault, every position right
         one-fault   one mistake put into a clean text: one fault
         blanks      a blank is ' ' or TAB alone: every other character
                     of the kind is part of a key or named in a fault
         line-ends   every line end is one -- CR LF, CR, LF -- a byte order
                     mark is no part of the text, UTF-16 is read by its mark

MEASURED before (2026-12-20, the stress that made this page):
    scale       10 000 entries 1.5 s, 100 000 beyond a minute: every
                key was looked up by a scan of its object ('ObjectNode.get').
    one-fault   'a: xx 1', '[1 zz]', '[k: 1]' said two faults; 'a: =1'
                bound null and said "after a value" of none read.
    blanks      a no-break space ended a bare value (Python's '\\s') and
                was named "''".
    deep        some 330 levels raised RecursionError.
    line-ends   'hwucon.to.json' read a CR LF file as one fault a line; a
                byte order mark became part of the first key.
______________________________________________________________________________
"""
import os
import sys

_cur = os.path.abspath(os.path.dirname(__file__))
while os.path.basename(_cur) != "hwut":
    _cur = os.path.dirname(_cur)
sys.path.insert(0, os.path.dirname(_cur))

import math                                                       # noqa: E402
import random                                                     # noqa: E402
import re                                                         # noqa: E402
import signal                                                     # noqa: E402

from hwut.support.test_writing.python.hwut_runner import HwutRunner  # noqa: E402
from hwut.auxiliary.hwut_hocon import (parse, SourceLine, ObjectNode,  # noqa: E402
                                       ListNode, source_lines, decoded)
from hwut.hwucon import plain                                     # noqa: E402

#  A BOUND NO LINEAR PARSE COMES NEAR: 100 000 entries take about a second.
SCALE_BOUND_S = 30


class Hang(Exception):
    """A parse past its bound."""


def _alarmed(*_):
    raise Hang()


def lines(text):
    """RETURN: list[SourceLine], 'text' line by line, numbered from 1."""
    return [SourceLine(line, i, 0)
            for i, line in enumerate(text.split("\n"), start=1)]


def bounded_parse(text, bound_s):
    """
    RETURN: (ObjectNode, list[ParseFault]), the parse of 'text'.
            raises Hang, where it takes longer than 'bound_s'.
    """
    signal.signal(signal.SIGALRM, _alarmed)
    signal.setitimer(signal.ITIMER_REAL, bound_s)
    try:     return parse(lines(text), "f.hocon")
    finally: signal.setitimer(signal.ITIMER_REAL, 0)


def plain_of(node):
    """RETURN: object, the annotated tree as plain data."""
    if isinstance(node, ObjectNode):
        return {entry.key: plain_of(entry.node) for entry in node.entry_list}
    if isinstance(node, ListNode):
        return [plain_of(item) for item in node.item_list]
    return node.value


# ---------------------------------------------------------------- scale
def test_scale():
    """RETURN: None. Big texts end within SCALE_BOUND_S."""
    n = 100_000
    case_list = [
        ("%d entries" % n,
         "\n".join("k%d: %d" % (i, i) for i in range(n))),
        ("%d members of one object" % n,
         "a {\n" + "\n".join("k%d: %d" % (i, i) for i in range(n)) + "\n}"),
        ("%d paths into one object" % n,
         "\n".join("a.k%d: %d" % (i, i) for i in range(n))),
        ("%d keys stated twice" % (n // 2),
         "\n".join("k%d: 1\nk%d: 2" % (i, i) for i in range(n // 2))),
        ("a list of %d items on one line" % (10 * n),
         "a: [" + ",".join("1" for _ in range(10 * n)) + "]"),
        ("a string of %d characters" % (10 * n),
         'a: "' + "x" * (10 * n) + '"'),
        ("%d faults" % n,
         "\n".join("k%d: x" % i for i in range(n))),
    ]
    for label, text in case_list:
        try:
            document, fault_list = bounded_parse(text, SCALE_BOUND_S)
            print("%-36s ends; %d entries at the top, %d faults"
                  % (label, len(document.entry_list), len(fault_list)))
        except Hang:
            print("%-36s HANGS beyond %d s" % (label, SCALE_BOUND_S))


# ----------------------------------------------------------------- deep
def test_deep():
    """RETURN: None. 100 000 levels of each kind of nesting are read."""
    n = 100_000
    case_list = [
        ("objects, one a line",
         "a {\n" * n + "}\n" * n),
        ("objects on one line",
         "a " + "{ a " * n + "{}" + "}" * n),
        ("lists on one line",
         "a: " + "[" * n + "]" * n),
        ("lists and objects",
         "a: [\n" + "{ a: [\n" * n + "1\n" + "] }\n" * n + "]\n"),
        ("brackets of an expression",
         'a: !{ ' + "(" * n + "1" + ")" * n + ' }'),
        ("signs of an expression",
         'a: !{ ' + "-" * n + "1" + ' }'),
        ("objects never closed",
         "a {\n" * n),
        ("lists never closed",
         "a: " + "[" * n),
        ("a name 100 000 levels down",
         "given {\n" + "a {\n" * n + 'x: "found"\n' + "}\n" * n
         + "}\nz: $\"{" + ".".join(["a"] * n) + '.x}"'),
    ]
    for label, text in case_list:
        try:
            document, fault_list = bounded_parse(text, SCALE_BOUND_S)
            print("%-28s ends; %d faults" % (label, len(fault_list)))
        except Hang:
            print("%-28s HANGS beyond %d s" % (label, SCALE_BOUND_S))
        except RecursionError:
            print("%-28s RecursionError" % label)


# ---------------------------------------------------------- round trip
KEY_TUPLE = (
    "a", "b c", "a.b", "-x", "x-", "true", "null", "given", "private", "include",
    "1", "\u00e4", "\U0001f600", "a/b", "a//b", "a#b", "a:b", "a=b", 'a"b',
    "a\\b", " a", "a ", "a\tb", "{", "[x]", "+", "-", "--", "$x", "!x",
    "x" * 300, "a,b", "a;b", "a$b", "a\u2003b", "\u2003", "a\x1bb",
    "include.x", "given.x")
STRING_TUPLE = (
    "", "x", '"', "\\", '"""', "\\n", "{", "}", "{x}", "$", "#", "//",
    "a\tb", "a\nb", "\u2028", "\U0001f600", "\r", "\x00", " ", "  lead",
    "trail  ", '\\"', 'a"""b', "\n\n")
INTEGER_TUPLE = (0, 1, -1, (1 << 63) - 1, -(1 << 63), 10**18, -10**18, 255)
FLOAT_TUPLE = (0.0, -0.0, 0.5, 1e16, 1e-7, 1.7976931348623157e308, 5e-324,
               -2.5e-300, 0.1, 1e22, 123456789.125)


def random_value(r, depth):
    """RETURN: object, a random value: an object or a list down to depth 4,
    else a scalar of every kind."""
    k = r.random()
    if depth < 4 and k < .15:
        return {r.choice(KEY_TUPLE) + str(i): random_value(r, depth + 1)
                for i in range(r.randint(0, 3))}
    if depth < 4 and k < .3:
        return [random_value(r, depth + 1) for _ in range(r.randint(0, 3))]
    return r.choice([None, True, False, r.choice(INTEGER_TUPLE),
                     r.choice(FLOAT_TUPLE),
                     r.choice(STRING_TUPLE) + r.choice(STRING_TUPLE),
                     r.randint(-(1 << 63), (1 << 63) - 1),
                     r.uniform(-1e6, 1e6)])


def random_tree(r):
    """RETURN: dict, a random document of up to five entries."""
    return {r.choice(KEY_TUPLE): random_value(r, 0)
            for _ in range(r.randint(0, 5))}


def same(a, b):
    """RETURN: bool, 'a' and 'b' are the same tree: types, order, the sign
    of a zero."""
    if isinstance(a, dict):
        return isinstance(b, dict) and list(a) == list(b) \
               and all(same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return isinstance(b, list) and len(a) == len(b) \
               and all(map(same, a, b))
    if isinstance(a, float):
        return isinstance(b, float) and a == b \
               and math.copysign(1, a) == math.copysign(1, b)
    return type(a) is type(b) and a == b


def position_right(kind, value, position, line_list):
    """RETURN: bool, 'position' points at where the key, list or value
    'value' begins in 'line_list'."""
    text = line_list[position.line - 1][position.column - 1:]
    if kind == "list": return text.startswith("[")
    if kind == "key":  return text.startswith('"') \
                              or text.startswith(value.split(".")[0][:1])
    return text[:1] in '"-+.0123456789tfn'


def walk(node, out):
    """RETURN: None. Every key, list and scalar of 'node' appended to 'out'
    as (kind, value, position)."""
    if isinstance(node, ObjectNode):
        for entry in node.entry_list:
            out.append(("key", entry.key, entry.key_position))
            walk(entry.node, out)
    elif isinstance(node, ListNode):
        out.append(("list", None, node.position))
        for item in node.item_list: walk(item, out)
    else:
        out.append(("scalar", node.value, node.position))


def test_round_trip():
    """RETURN: None. Random trees written and read back."""
    r = random.Random(7)
    tally = {"trees": 0, "with a fault": 0, "differ": 0,
             "positions": 0, "positions wrong": 0}
    example = {}
    for _ in range(2000):
        tree = random_tree(r)
        text = plain.written(plain.Obj(tree.items()))
        document, fault_list = bounded_parse(text, 5)
        tally["trees"] += 1
        if fault_list:
            tally["with a fault"] += 1
            example.setdefault("with a fault", text)
            continue
        if not same(tree, plain_of(document)):
            tally["differ"] += 1
            example.setdefault("differ", text)
        out = []
        walk(document, out)
        line_list = text.split("\n")
        for kind, value, position in out:
            tally["positions"] += 1
            if not position_right(kind, value, position, line_list):
                tally["positions wrong"] += 1
                example.setdefault("positions wrong", text)
    for key, n in tally.items():
        print("%-16s %d" % (key, n))
    for key, text in example.items():
        print("FIRST %s:\n%s" % (key.upper(), text))


# ------------------------------------------------------------ one fault
SIMPLE_RE = re.compile(r'^(\s*)((?:"(?:[^"\\]|\\.)*"|[^\s"{}\[\]:]+)): '
                       r'([^{}\[\]]*)$')
ITEM_RE   = re.compile(r'^(\s*)([^{}\[\]:]+)$')

#  One mistake each, put where an entry 'key: value' stands ...
ENTRY_MISTAKE_DB = {
    "a bare word before the value": "{k}: xx {v}",
    "'=' binds":                    "{k} = {v}",
    "'+=' binds":                   "{k} += {v}",
    "no value":                     "{k}:",
    "'yes'":                        "{k}: yes",
    "a substitution":               "{k}: ${{q}}",
    "a bare word after the value":  "{k}: {v} zz",
    "an escape that is none":       '{k}: "a\\q"',
    "an unterminated string":       '{k}: "abc',
    "an integer beyond 64 bits":    "{k}: 99999999999999999999",
    "a name that stands nowhere":   '{k}: $"{{nowhere}}"',
    "two values":                   "{k}: {v} {v}",
    "':' twice":                    "{k}:: {v}",
    "'=' before the value":         "{k}: ={v}",
    "a stray ']'":                  "{k}: {v} ]",
    "an unquoted phrase":           "{k}: hello world {v}",
}
#  ... a line of its own beside it ...
LINE_MISTAKE_DB = {
    "'include' bare":   "include: 1",
    "'+' in a key":     "c++: 1",
    "an empty name":    "a..b: 1",
    "a key alone":      "zz",
    "':' alone":        ": 1",
}
#  ... or an item of a list.
ITEM_MISTAKE_DB = {
    "an item: a bare word":       "xx",
    "an item: a bare word after": "{v} zz",
    "an item: an entry":          "k: {v}",
    "an item: two values":        "{v} {v}",
    "an item: 'yes'":             "yes",
    "an item: a substitution":    "${{q}}",
    "an item: ':' after":         "{v}:",
    "an item: '=' before":        "={v}",
    "an item: a phrase":          "hello world",
}


def test_one_fault():
    """RETURN: None. One mistake in a clean text says one fault."""
    r     = random.Random(5)
    tally = {}
    example = {}
    for _ in range(20000):
        text = plain.written(plain.Obj(random_tree(r).items()))
        line_list = text.rstrip("\n").split("\n")
        i     = r.randrange(len(line_list))
        entry = SIMPLE_RE.match(line_list[i])
        item  = ITEM_RE.match(line_list[i])
        if entry and r.random() < .7:
            name, pattern = r.choice(sorted(ENTRY_MISTAKE_DB.items()))
            line_list[i] = entry.group(1) + pattern.format(
                k=entry.group(2), v=entry.group(3).rstrip(","))
        elif item and not entry:
            name, pattern = r.choice(sorted(ITEM_MISTAKE_DB.items()))
            line_list[i] = item.group(1) + pattern.format(
                v=item.group(2).strip().rstrip(","))
        elif entry:
            name, line = r.choice(sorted(LINE_MISTAKE_DB.items()))
            line_list.insert(i, entry.group(1) + line)
        else:
            continue
        _document, fault_list = bounded_parse("\n".join(line_list), 5)
        n, one_n = tally.get(name, (0, 0))
        tally[name] = (n + 1, one_n + (len(fault_list) == 1))
        if len(fault_list) != 1:
            example.setdefault(name, (line_list[i], fault_list))
    for name in sorted(tally):
        n, one_n = tally[name]
        print("%-32s %4d of %4d say one fault" % (name, one_n, n))
    for name, (line, fault_list) in example.items():
        print("FIRST OTHER: %s -- %r" % (name, line))
        for fault in fault_list: print("    %s" % fault)


# --------------------------------------------------------------- blanks
#  Characters a reader may take for a blank, or that a file may carry.
FOREIGN_DB = {
    "CR": "\r", "FF": "\f", "VT": "\v", "NBSP": "\u00a0", "EMSP": "\u2003",
    "IDSP": "\u3000", "NEL": "\u0085", "LSEP": "\u2028", "BOM": "\ufeff",
    "ZWSP": "\u200b", "ESC": "\x1b", "NUL": "\x00",
}
PLACE_DB = {
    "before a key":     "{c}a: 1",
    "inside a key":     "a{c}b: 1",
    "after a key":      "a{c}: 1",
    "after ':'":        "a:{c}1",
    "after a value":    "a: 1{c}",
    "between items":    "a: [1,{c}2]",
    "inside a string":  'a: "x{c}y"',
}


def test_blanks():
    """RETURN: None. A blank is ' ' or TAB: every other character is a
    key's, a string's, or named in a fault -- never dropped unsaid."""
    for name, c in FOREIGN_DB.items():
        print("%s:" % name)
        for place, pattern in PLACE_DB.items():
            document, fault_list = bounded_parse(pattern.format(c=c), 5)
            if fault_list:
                said = "fault at column %d" % fault_list[0].position.column
                if len(fault_list) != 1: said += " (%d faults)" % len(fault_list)
            else:
                said = repr(plain_of(document)).replace(c, "<%s>" % name)
            print("    %-16s %s" % (place, said))


# ------------------------------------------------------------ line ends
def test_line_ends():
    """RETURN: None. Every line end is one; a byte order mark is no part of
    the text; UTF-16 is read by its mark."""
    for label, text in [
        ("LF",            "a: 1\nb {\n  c: 2\n}\n"),
        ("CR LF",         "a: 1\r\nb {\r\n  c: 2\r\n}\r\n"),
        ("CR alone",      "a: 1\rb {\r  c: 2\r}\r"),
        ("all three",     "a: 1\nb {\r\n  c: 2\r}\n"),
        ("a mark, CR LF", "\ufeffa: 1\r\nb {\r\n  c: 2\r\n}\r\n"),
    ]:
        document, fault_list = parse(source_lines(text), "f.hocon")
        print("%-14s %r; 'c' on line %d; %d faults"
              % (label, plain_of(document),
                 document.get("b").node.get("c").key_position.line,
                 len(fault_list)))
    for label, data in [
        ("UTF-8",            "a: 1\r\nb: \"\u00e4\"\r\n".encode("utf-8")),
        ("UTF-8 with mark",  "\ufeffa: 1\nb: \"\u00e4\"\n".encode("utf-8")),
        ("UTF-16 LE, mark",  b"\xff\xfe" + "a: 1\r\nb: \"\u00e4\"\r\n".encode("utf-16-le")),
        ("UTF-16 BE, mark",  b"\xfe\xff" + "a: 1\r\nb: \"\u00e4\"\r\n".encode("utf-16-be")),
        ("no text",          b"a: \xff\xfe\x00"),
    ]:
        try:
            document, fault_list = parse(source_lines(decoded(data)), "f.hocon")
            print("%-16s %r; %d faults" % (label, plain_of(document), len(fault_list)))
        except UnicodeDecodeError:
            print("%-16s UnicodeDecodeError" % label)


if __name__ == "__main__":
    HwutRunner(sys.argv,
               "HWUCON's reference parser under stress: size, round trip, "
               "one fault each, blanks;", {
        "scale":      test_scale,
        "deep":       test_deep,
        "round-trip": test_round_trip,
        "one-fault":  test_one_fault,
        "blanks":     test_blanks,
        "line-ends":  test_line_ends,
    }).run()
