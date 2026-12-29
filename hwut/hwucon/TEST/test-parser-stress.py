#! /usr/bin/env python3
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:   "HWUCON's reference parser under stress: size, round trip, one fault each, blanks"
#     choices {
#         scale      {}
#         deep       {}
#         relations  {}
#         "variants" {}
#         growth     {}
#         order      {}
#         round-trip {}
#         one-fault  {}
#         blanks     {}
#         line-ends  {}
#     }
# }
#
"""
______________________________________________________________________________

PURPOSE: The reference parser ('hwut/hwucon/parser.py') challenged
         beyond the hand-written cases of its own pages
         ('support/test_writing/python/TEST/test-<subject>.py'): many
         texts, made by rule, each property counted. The ports are held
         to those pages by link; this one is the reference's alone.

CHOICES: scale       big texts end. The bound of 600 s is a safety net: it
                     stops what never ends and states nothing about speed
         deep        10 000 levels of every kind of nesting are read with 100
                     Python frames allowed: the parse keeps its own stack (ruled 2026-12-20) -- of
                     variant sections and relations too
         relations   every way a value relates to others, big: chains of
                     templates and expressions, list relations, names
                     found nowhere, names looked up from deep down, one
                     expression of many names or many lines, one that
                     never closes
         variants    every way a section works, big: many sections at a
                     level, one adapting many keys, many keys it may not
                     adapt, a chain of variant relations, many keys naming
                     their general value, many variants declared
         growth      WITHIN THE RANGE OF A CONFIGURATION every class above
                     grows linearly: read at n, 2n, 3n and 4n, the slope --
                     the work a further unit costs -- is constant; judged
                     by a region of 'compare'. Not a string's characters,
                     which C reads: no page states their growth
         order       ORDER IS A LIST'S, ACCESS IS AN OBJECT'S (README H-81):
                     every order of an object's members reads to the same
                     mapping, written order kept in the tree; a list in
                     another order is another value
         round-trip  random trees, written by 'hwucon.plain.written', read
                     back: the same tree, no fault, every position right
         one-fault   one mistake put into a clean text: one fault
         blanks      a blank is ' ' or TAB alone: every other character
                     that looks like one is named in a fault, in a key as in
                     a value (README H-83), and ends no line; a CR the caller
                     left in a line, a NUL and a ZERO WIDTH JOINER are parts
                     of a key
         line-ends   every line end is one -- CR LF, CR, LF -- a byte order
                     mark is no part of the text, UTF-16 is read by its mark

MEASURED before (2026-12-20, the stress that made this page):
    scale       10 000 entries 1.5 s, 100 000 beyond a minute: every
                key was looked up by a scan of its object ('ObjectNode.get').
    one-fault   'a: xx 1', '[1 zz]', '[k: 1]' said two faults; 'a: =1'
                bound null and said "after a value" of none read.
    blanks      a no-break space ended a bare value (Python's '\\s') and
                was named "''". In a key, until 2026-12-22, it was
                part of the key, and nothing was said.
    deep        some 330 levels raised RecursionError.
    line-ends   'hwucon.to.json' read a CR LF file as one fault a line; a
                byte order mark became part of the first key.

THE EQUIVALENCE CLASSES (2026-12-21): a class is one mechanism of the parser
whose cost may grow with one dimension of the text -- its size (scale), its
depth (deep), the relations between its values (relations), its variant
sections (variants). One text per class, made by rule. 'growth' reads each
at four sizes a configuration can have (T-26); what only shows beyond that
range is not looked for.

WHAT 'growth' CANNOT SEE (2026-12-22): it counts Python's instructions, and
what a C function does inside one of them -- a regular expression, a copy --
counts as one. A string's characters are read by one regular expression: the
count was 0 whatever the length, and a slow expression put there on purpose
left 'growth' green. 'scale' held that class by a bound of one second until
2026-12-26; ruled then: a bound makes no statement, it is a safety net. One
second of wall clock read the load of the machine. So no page states how the
reading of a string's characters grows; 'scale' says that it ends.

THE REGION. 'growth' prints counted instructions, which differ with every
change of the parser. It puts each class's points (size, slope of the step
to it, slope of the whole) into a region

    ##! point-cloud constraint={abs(y - z) < 0.05 * z + 1}
    200 1469.5 1482.8
    300 1489.5 1482.8
    400 1489.5 1482.8
    ####

so the GOOD file states the law and 'compare' judges each point by it; the
recorded numbers are never compared.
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
from hwut.hwucon import parser as _parser                         # noqa: E402
from hwut.hwucon.parser import ObjectNode, ListNode               # noqa: E402
from hwut.hwucon import plain                                     # noqa: E402

#  A SAFETY NET, NO STATEMENT (ruled 2026-12-25, 2026-12-26): the wall clock
#  stops a parse that never ends; it measures no speed. 100 000 entries take
#  about a second.
SCALE_BOUND_S = 600


class Hang(Exception):
    """A parse past its bound."""


def _alarmed(*_):
    raise Hang()


def lines(text):
    """RETURN: list[_SourceLine], 'text' parted at LF alone, numbered from 1:
    the lines as the INNER reader takes them. A CR then stays in its line,
    which no text handed to 'parse' can do -- the choices that ask what the
    reader does with one need it."""
    return [_parser._SourceLine(line, i, 0)
            for i, line in enumerate(text.split("\n"), start=1)]


def parse(source, file, *argument_list, **reading):
    """RETURN: what 'parse' returns. A text, bytes or a stream goes to it;
    lines made by 'lines' go to the inner reader."""
    if isinstance(source, list):
        return _parser._parse_lines(source, file, *argument_list, **reading)
    return _parser.parse(source, file, *argument_list, **reading)


def bounded_parse(text, bound_s, variant_set=None):
    """
    RETURN: (ObjectNode, list[ParseFault]), the parse of 'text', read for
            the variants of 'variant_set' where one is given.
            raises Hang, where it takes longer than 'bound_s'.
    """
    signal.signal(signal.SIGALRM, _alarmed)
    signal.setitimer(signal.ITIMER_REAL, bound_s)
    try:     return parse(lines(text), "f.hocon", variant_set)
    finally: signal.setitimer(signal.ITIMER_REAL, 0)


def plain_of(node):
    """RETURN: object, the annotated tree as plain data."""
    if isinstance(node, ObjectNode):
        return {entry.key: plain_of(entry.node) for entry in node.entry_list}
    if isinstance(node, ListNode):
        return [plain_of(item) for item in node.item_list]
    return node.value


# ---------------------------------------------------------------- scale
#  (label of the class, label at size n, text of size n): the classes of SIZE
SCALE_CLASS_LIST = [
    ("entries", lambda n: "%d entries" % n,
     lambda n: "\n".join("k%d: %d" % (i, i) for i in range(n))),
    ("members of one object", lambda n: "%d members of one object" % n,
     lambda n: "a {\n" + "\n".join("k%d: %d" % (i, i) for i in range(n))
               + "\n}"),
    ("paths into one object", lambda n: "%d paths into one object" % n,
     lambda n: "\n".join("a.k%d: %d" % (i, i) for i in range(n))),
    ("keys stated twice", lambda n: "%d keys stated twice" % (n // 2),
     lambda n: "\n".join("k%d: 1\nk%d: 2" % (i, i) for i in range(n // 2))),
    ("a list's items on one line", lambda n: "a list of %d items on one line" % (10 * n),
     lambda n: "a: [" + ",".join("1" for _ in range(10 * n)) + "]"),
    ("a string's characters", lambda n: "a string of %d characters" % (10 * n),
     lambda n: 'a: "' + "x" * (10 * n) + '"'),
    ("faults", lambda n: "%d faults" % n,
     lambda n: "\n".join("k%d: x" % i for i in range(n))),
]

#  READ BY C, NOT BY PYTHON: 'growth' would count nothing, and leaves them out.
C_CLASS_SET = {"a string's characters"}


def test_scale():
    """RETURN: None. Big texts end; SCALE_BOUND_S stops one that does not."""
    n = 100_000
    for name, label, maker in SCALE_CLASS_LIST:
        try:
            document, fault_list = bounded_parse(maker(n), SCALE_BOUND_S)
            print("%-36s ends; %d entries at the top, %d faults"
                  % (label(n), len(document.entry_list), len(fault_list)))
        except Hang:
            print("%-36s HANGS beyond %d s" % (label(n), SCALE_BOUND_S))


# ----------------------------------------------------------------- deep
#  (label, text of n levels, the variants it is read for): the classes of
#  DEPTH, read at DEPTH_N by 'deep' and at n and 4n by 'growth'
DEPTH_CLASS_LIST = [
    ("objects, one a line",
     lambda n: "a {\n" * n + "}\n" * n,
     None),
    ("objects on one line",
     lambda n: "a " + "{ a " * n + "{}" + "}" * n,
     None),
    ("lists on one line",
     lambda n: "a: " + "[" * n + "]" * n,
     None),
    ("lists and objects",
     lambda n: "a: [\n" + "{ a: [\n" * n + "1\n" + "] }\n" * n + "]\n",
     None),
    ("brackets of an expression",
     lambda n: 'a: !{ ' + "(" * n + "1" + ")" * n + ' }',
     None),
    ("signs of an expression",
     lambda n: 'a: !{ ' + "-" * n + "1" + ' }',
     None),
    ("objects never closed",
     lambda n: "a {\n" * n,
     None),
    ("lists never closed",
     lambda n: "a: " + "[" * n,
     None),
    ("a name 10 000 levels down",
     lambda n: "given {\n" + "a {\n" * n + 'x: "found"\n' + "}\n" * n
         + "}\nz: $\"{" + ".".join(["a"] * n) + '.x}"',
     None),
    ("list relation at the bottom",
     lambda n: _declared(2) + "b: [1]\n" + "a {\n" * n + "x: ~[ {b}, 2 ]\n"
         + "}\n" * n,
     None),
    ("section at the bottom",
     lambda n: _declared(2) + "a {\n" * n + "x: 1\n@OS.V0 { x: 2 }\n" + "}\n" * n,
     lambda n: {"OS.V0"}),
    ("section adapting all levels",
     lambda n: _declared(2) + "a {\n" * n + "x: 1\n" + "}\n" * n + "@OS.V0 {\n"
         + "a {\n" * n + "x: 2\n" + "}\n" * n + "}\n",
     lambda n: {"OS.V0"}),
    ("general value at the bottom",
     lambda n: _declared(2) + "a {\n" * n + "x: [1]\n@OS.V0 { x: ~[ {x}, 2 ] }\n"
         + "}\n" * n,
     lambda n: {"OS.V0"}),
]
DEPTH_N = 10_000
#  THE PROOF OF NO RECURSION: the interpreter allows this many frames while
#  a text of DEPTH_N levels is read (its default is 1 000). A parser that
#  called itself once per level could not get through.
FRAME_LIMIT = 100


def test_deep():
    """
    RETURN: None. DEPTH_N levels of each kind of nesting are read while the
            interpreter allows FRAME_LIMIT frames.
    """
    before = sys.getrecursionlimit()
    sys.setrecursionlimit(FRAME_LIMIT)
    try:
        for label, maker, names in DEPTH_CLASS_LIST:
            text = maker(DEPTH_N)
            try:
                document, fault_list = bounded_parse(
                    text, SCALE_BOUND_S, names(DEPTH_N) if names else None)
                bottom = _bottom(document)
                print("%-28s ends; %d faults%s"
                      % (label, len(fault_list),
                         "" if bottom is None else "; x = %s" % bottom))
            except Hang:
                print("%-28s HANGS beyond %d s" % (label, SCALE_BOUND_S))
            except RecursionError:
                print("%-28s RecursionError" % label)
    finally:
        sys.setrecursionlimit(before)


def _bottom(document):
    """RETURN: object, the value of the key 'x' at the end of the chain of
    objects 'a' -- plain; None where there is none."""
    node = document
    while isinstance(node, ObjectNode):
        x = node.get("x")
        if x is not None: return plain_of(x.node)
        a = node.get("a")
        if a is None: return None
        node = a.node
    return None


# ------------------------------------------------------ the classes
def _declared(m):
    """RETURN: str, a declaration of the variants OS.V0 .. OS.V<m-1>."""
    return "variants [ @OS [ %s ] ]\n" % ", ".join("V%d" % i for i in range(m))


#  (label, text of size n, the variants it is read for at size n)
RELATION_CLASS_LIST = [
    ("a chain of expressions",
     lambda n: "k0: 1\n" + "".join("k%d: !{ {k%d} + 1 }\n" % (i, i - 1)
                                   for i in range(1, n)), None),
    ("a chain of templates",
     lambda n: 'k0: "x"\n' + "".join('k%d: $"{k%d}"\n' % (i, i - 1)
                                     for i in range(1, n)), None),
    ("list relations on one list",
     lambda n: "b: [1, 2, 3]\n" + "".join("l%d: ~[ {b}, %d ]\n" % (i, i)
                                          for i in range(n)), None),
    ("names found nowhere",
     lambda n: "".join("k%d: !{ {nope%d} }\n" % (i, i) for i in range(n)),
     None),
    ("names looked up 200 levels down",
     lambda n: "top: 1\n" + "a {\n" * 200
               + "".join("x%d: !{ {top} }\n" % i for i in range(n))
               + "}\n" * 200, None),
    ("one expression of n names",
     lambda n: "a: 1\nb: !{ " + " + ".join("{a}" for _ in range(n)) + " }\n",
     None),
    ("one expression of n lines",
     lambda n: "a: !{ 0\n" + "+ 1\n" * n + "}\n", None),
    ("one expression never closed",
     lambda n: "a: !{ 1\n" + "b: 2\n" * n, None),
    ("one template of n names",
     lambda n: 'a: "x"\nb: $"' + "{a}" * n + '"\n', None),
    ("given keys named",
     lambda n: "given {\n" + "".join("g%d: %d\n" % (i, i) for i in range(n))
               + "}\n" + "".join("k%d: !{ {g%d} }\n" % (i, i)
                                 for i in range(n)), None),
]
VARIANT_CLASS_LIST = [
    ("sections at one level",
     lambda n: _declared(n) + "k: 1\n"
               + "".join("@OS.V%d { k: %d }\n" % (i, i) for i in range(n)),
     lambda n: {"OS.V%d" % (n - 1)}),
    ("one section adapting n keys",
     lambda n: _declared(2) + "".join("k%d: %d\n" % (i, i) for i in range(n))
               + "@OS.V0 {\n" + "".join("k%d: 0\n" % i for i in range(n))
               + "}\n", lambda n: {"OS.V0"}),
    ("one section, n keys nowhere stated",
     lambda n: _declared(2) + "k: 1\n@OS.V0 {\n"
               + "".join("u%d: 0\n" % i for i in range(n)) + "}\n",
     lambda n: {"OS.V0"}),
    ("a chain of variant relations",
     lambda n: _declared(n) + "k: 1\n@OS.V0 { k: 0 }\n"
               + "".join("@OS.V%d : @OS.V%d { }\n" % (i, i - 1)
                         for i in range(1, n)),
     lambda n: {"OS.V%d" % (n - 1)}),
    ("n keys naming their general value",
     lambda n: _declared(2) + "".join("k%d: [1]\n" % i for i in range(n))
               + "@OS.V0 {\n" + "".join("k%d: ~[ {k%d}, 2 ]\n" % (i, i)
                                       for i in range(n)) + "}\n",
     lambda n: {"OS.V0"}),
    ("n variants declared",
     lambda n: _declared(n) + "a: 1\n", None),
]
CLASS_SCALE_N = 20_000


def _read_classes(class_list):
    """RETURN: None. Every class of 'class_list' read at CLASS_SCALE_N:
    how many entries, how many faults -- or that it hangs."""
    n = CLASS_SCALE_N
    for label, maker, names in class_list:
        try:
            document, fault_list = bounded_parse(
                maker(n), SCALE_BOUND_S, names(n) if names else None)
            print("%-36s ends; %d entries at the top, %d faults"
                  % (label, len(document.entry_list), len(fault_list)))
        except Hang:
            print("%-36s HANGS beyond %d s" % (label, SCALE_BOUND_S))


def test_relations():
    """RETURN: None. Every class of relation, big."""
    _read_classes(RELATION_CLASS_LIST)


def test_variants():
    """RETURN: None. Every class of variant section, big."""
    _read_classes(VARIANT_CLASS_LIST)


# --------------------------------------------------------------- growth
#  LINEAR MEANS: THE SLOPE IS CONSTANT. Each class is read at n, 2n, 3n and
#  4n of its unit -- entries (and what counts like them) up to 400, levels
#  of nesting up to 40 -- and each step from one size to the next has a
#  slope: the work added, per unit added. What a text costs whatever its
#  size drops out of it.
GROWTH_N       = 100
GROWTH_DEPTH_N = 10
GROWTH_TUPLE   = (1, 2, 3, 4)
#  THE LAW, judged by 'compare', not by this page. A point is (x, y, z):
#  x -- the size a step ends at, y -- the slope of the step, z -- the slope
#  from the first size to the last. The '+ 1' is for work that does not
#  grow at all: there z is 0. A quadratic parse has the slopes 3, 5, 7
#  where z is 5.
GROWTH_LAW     = "abs(y - z) < 0.05 * z + 1"


def _work(text, names):
    """
    RETURN: int, the Python bytecode instructions one reading of 'text'
            executes: the parser's work, the same on every machine and
            under every load. What a C function does inside one
            instruction ('x in a_list', a regular expression) counts as
            one; 'scale' holds that by its bounds in seconds.
    """
    work = 0

    def trace(frame, event, _):
        nonlocal work
        frame.f_trace_opcodes = True
        frame.f_trace_lines   = False
        if event == "opcode": work += 1
        return trace

    before = sys.gettrace()
    sys.settrace(trace)
    try:
        bounded_parse(text, SCALE_BOUND_S, names)
    finally:
        sys.settrace(before)
    return work


def _point_list(maker, names, n):
    """
    RETURN: list[(int, float, float)], the points of one class that
            GROWTH_LAW judges, one per step between two sizes: the size the
            step ends at, the slope of the step, the slope of the whole.
    """
    size_list = [k * n for k in GROWTH_TUPLE]
    work_list = [_work(maker(size), names(size) if names else None)
                 for size in size_list]

    def slope(i, k):
        return (work_list[k] - work_list[i]) / (size_list[k] - size_list[i])

    whole = slope(0, len(size_list) - 1)
    return [(size_list[i], slope(i - 1, i), whole)
            for i in range(1, len(size_list))]


def test_growth():
    """
    RETURN: None. Every class of 'scale', 'relations', 'variants' and 'deep'
            but those of C_CLASS_SET read within the range of a
            configuration; each prints its points into a region of 'compare'
            that holds GROWTH_LAW.

    The numbers depend on the Python version and on every change of the
    parser; the region's constraint judges them, so no number of the GOOD
    file is compared.
    """
    class_list = [(name, maker, None, GROWTH_N) for name, _, maker
                  in SCALE_CLASS_LIST if name not in C_CLASS_SET] \
                 + [(name, maker, names, GROWTH_N) for name, maker, names
                    in RELATION_CLASS_LIST + VARIANT_CLASS_LIST] \
                 + [("depth: " + name.replace("10 000", "many"), maker,
                     names, GROWTH_DEPTH_N)
                    for name, maker, names in DEPTH_CLASS_LIST]
    #  THE FIRST COUNT OF A CLASS IS DISCARDED: Python 3.12 begins to report
    #  instructions of a function only once it has run traced.
    for _, maker, names, n in class_list:
        _work(maker(n), names(n) if names else None)
    for label, maker, names, n in class_list:
        print("%s:" % label)
        print("##! point-cloud constraint={%s}" % GROWTH_LAW)
        try:
            for point in _point_list(maker, names, n):
                print("%d %.1f %.1f" % point)
        except Hang:
            print("HANGS beyond %d s" % SCALE_BOUND_S)
        print("####")


def test_order():
    """RETURN: None. README H-81: every order of an object's members reads to
    one mapping, the written order kept in the tree; a list's order is part
    of its value."""
    member_list = ["a: 1", "b: \"x\"", "c: [1, 2]", "d { e: true }",
                   "f: !{ 2 * 3 }", "g: null"]
    r = random.Random(81)
    mapping_set, kept_n, fault_n = set(), 0, 0
    for _ in range(100):
        r.shuffle(member_list)
        document, fault_list = parse(lines("o { %s }" % ", ".join(member_list)),
                                     "f.hocon")
        fault_n += len(fault_list)
        o = document.entry_list[0].node
        mapping_set.add(repr(sorted(plain_of(o).items())))
        kept_n += [entry.key for entry in o.entry_list] \
                  == [member[0] for member in member_list]
    print("100 orders of 6 members: %d mapping, the written order kept "
          "in %d, %d faults" % (len(mapping_set), kept_n, fault_n))
    one, _ = parse(lines("l: [1, 2, 3]"), "f.hocon")
    two, _ = parse(lines("l: [3, 2, 1]"), "f.hocon")
    print("[1, 2, 3] and [3, 2, 1] are the same value: %s"
          % (plain_of(one) == plain_of(two)))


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
    "ZWSP": "\u200b", "ESC": "\x1b", "NUL": "\x00", "FS": "\x1c",
    "DEL": "\x7f", "PSEP": "\u2029", "ZWJ": "\u200d",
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
    string's, or named in a fault, or a letter of a key -- never dropped
    unsaid. None of them ends a line ('parse' parts the text)."""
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
        document, _ = parse("a: 1%s\nb: 2" % c, "f.hocon")
        print("    %-16s at line %d" % ("the next key",
              document.get("b").key_position.line))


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
        document, fault_list = parse(text, "f.hocon")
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
        document, fault_list = parse(data, "f.hocon")
        print("%-16s %r; %d faults" % (label, plain_of(document), len(fault_list)))
        for fault in fault_list: print("    %s" % fault)


if __name__ == "__main__":
    HwutRunner(sys.argv,
               "HWUCON's reference parser under stress: size, round trip, "
               "one fault each, blanks;", {
        "scale":      test_scale,
        "deep":       test_deep,
        "relations":  test_relations,
        "variants":   test_variants,
        "growth":     test_growth,
        "order":      test_order,
        "round-trip": test_round_trip,
        "one-fault":  test_one_fault,
        "blanks":     test_blanks,
        "line-ends":  test_line_ends,
    }).run()
