#! /usr/bin/env python3
#
# @hwut {
#     title:      "HWUCON parser: faults"
#     choices {
#         refused    { requirements: ["test_writing_support.python.hwucon_refused_by_name"] }
#         unclosed   { requirements: ["test_writing_support.python.hwucon_faults_are_values"] }
#         faults     { requirements: ["test_writing_support.python.hwucon_faults_are_values", "test_writing_support.python.hwucon_duplicate_key"] }
#         room       { requirements: ["test_writing_support.python.hwucon_faults_are_values"] }
#         fuzz       { requirements: ["test_writing_support.python.hwucon_faults_are_values"] }
#     }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: FAULTS, the one subject of this page: what no other subject owns -- what
         is refused by name, what was left unclosed, the general faults, and
         typos that neither hang nor raise. The faults of a subject stand
         with their subject.
         One page of seven (ruled 2026-12-25: tests are grouped by
         subject, in every language); every port of the parser answers
         for it, choice for choice, held against its GOOD files by '.link'.

CHOICES: refused, unclosed, faults, room, fuzz;

DESCRIPTION:

refused    'include', '${...}' and '+=' -- each refused BY NAME, never
           silently misread.

unclosed   a list whose ']' was forgotten before the object's '}', and
           a stray character in a list: the parse ENDS and says so once.
           It looped for ever, and a test header with the typo hung
           every face that explored its directory.

faults     duplicate keys, unterminated strings, unmatched and missing
           braces; the parse completes and reports them all at once.

room       THE ROOM FOR FAULTS IS THE CALLER'S TO GIVE (ruled 2026-12-29,
           "optional to early abort"): with none given every fault is
           collected; with N the reading stops at the N-th, and there is
           no document.

fuzz       TYPOS DO NOT HANG AND DO NOT RAISE: valid headers, each edited
           by one to four random insertions, deletions and duplications
           of the characters HWUCON reads ('deterministic_random', fixed
           seed); every parse must END within a bound and answer faults,
           never an exception. Only the counts are recorded. Measured
           before the fix of 'unclosed': 49 of 400 hung.
______________________________________________________________________________
"""
import sys
from config import HwutRunner                                # noqa: F401

from hwut.support.test_writing.python import hwucon as _module
from hwut.support.test_writing.python.hwucon import (parse, ListNode, ObjectNode)


def banner(label):
    """RETURN: None. Section heading."""
    print()
    print("--- %s ---" % label)


def show(node, indent=0):
    """RETURN: None. Prints the annotated tree, positions included."""
    pad = "    " * indent
    if isinstance(node, ObjectNode):
        print("%s{ at %s" % (pad, node.position))
        for entry in node.entry_list:
            print("%s  key '%s' at %s ->"
                  % (pad, entry.key, entry.key_position))
            show(entry.node, indent + 1)
        print("%s}" % pad)
    elif isinstance(node, ListNode):
        print("%s[ at %s" % (pad, node.position))
        for item in node.item_list:
            show(item, indent + 1)
        print("%s]" % pad)
    else:
        print("%s%r (%s) at %s"
              % (pad, node.value, type(node.value).__name__,
                 node.position))


def run(label, text, variant_set=None):
    """RETURN: None. Parses 'text' -- for 'variant_set', where one is
    given -- and prints tree and faults."""
    banner(label)
    document, fault_list = parse(
        text, "f.hocon", variant_set)
    show(document)
    for fault in fault_list:
        print("FAULT %s" % fault)


def test_refused():
    """RETURN: None. The three constructs that do not exist here; the
    key "include" in quotes, which is a key like any other."""
    run("refused, each by name",
        'include "other.conf"\n'
        '"include": "a.conf"\n'
        'a: ${outside.value}\n'
        'b += appended\n'
            'd: survives\n')


def test_faults():
    """RETURN: None. Faults accumulate; the parse completes; a fault
    inside an object on one line leaves its brace to the object."""
    run("faults accumulate",
        'a: 1\n'
        'a: 2\n'
        'b: "unterminated\n'
        '}\n'
        'c {\n'
        '    d: 3\n')
    #  A FAULT IN AN OBJECT ON ONE LINE LEAVES ITS BRACE to the object
    #  (reported 2026-12-20): MEASURED before, 'a { c++: 1 }' said the
    #  right fault and then "unterminated object: '}' missing" -- the
    #  recovery stepped to the next line, the brace with it.
    run("a fault inside an object on one line: one fault each",
        'a { c++: 1 }\n'
        'b { c = 1 }\n'
        'd { e: 1 f: 2 }\n'
        'g { h: ${x} }\n'
        'i { j { k: 1 x } }\n'
        'l: [1, ${y}, 2]\n'
        'm: 1 }\n'
        'n: 2\n')
    #  ONE MISTAKE, ONE FAULT, NAMED AS IT STANDS (measured 2026-12-20 by
    #  a mutation stress: each line one mistake). MEASURED before: 'a'
    #  and 'b' said two faults, the rest of the line read as a value;
    #  'c' the key as an item, then ':'; 'd' and 'e' bound null and said
    #  "after a value" of none; 'f' "found ''" of a form feed -- the
    #  token ended at Python's '\s', not at the grammar's blank (a
    #  no-break space alike: hwucon/TEST/test-parser-stress.py 'blanks').
    run("one mistake, one fault: an unquoted string is one",
        'a: xx 1\n'
        'b: [1 zz, 2]\n'
        'c: [k: 1]\n'
        'd: =1\n'
        'e:\f1\n'
        'f: [1,\f 2]\n'
        'g: yes please\n'
        'h: 99999999999999999999 x\n'
        'i: [xx yy, 2]\n'
        'j: 3\n')


def test_unclosed():
    """RETURN: None. A list whose ']' was forgotten ENDS: the brace
    closes the object, the fault is said once -- it once looped for
    ever, and a test header with the typo hung every face that read
    it."""
    run("a list closed by the object's brace",
        '"@hwut" { title: "B", choices: [ }\n'
        'after: 1\n')
    run("a stray character in a list",
        'a: [1, ; 2]\n')


FUZZ_SEED_TUPLE = (
    '"@hwut" {\n'
    '    title:    "T"\n'
    '    choices:  ["a", "b"]\n'
    '    tolerance { eq_pattern: ["x.*"] }\n'
    '    n:        -1.5e3\n'
    '    f:        true\n'
    '}\n',
    'hwut {\n'
    '    target     { clean: "./c.sh" }\n'
    '    dependency { "a.py": ["b.py one"] }\n'
    '    ignore:     ["x"]   // comment\n'
    '    # comment\n'
    '}\n')


#  WHAT A TYPO IS MADE OF: the characters HWUCON gives meaning to, a few
#  that it refuses by name, and some ordinary ones.
FUZZ_ALPHABET = tuple('{}[]",=:#/\\$ \n\t-+.eE0a') \
                + ('"""', '${', '//', '+=')


FUZZ_INPUT_N  = 3000


FUZZ_BOUND_S  = 60               # no parse comes near it: it only ends one that never would


def mutated(stream, text):
    """RETURN: str, 'text' edited by one to four random insertions,
               deletions and duplications of a short stretch."""
    for _ in range(stream.next_int(1, 4)):
        i = stream.next_int(0, len(text))
        match stream.next_int(0, 2):
            case 0: text = text[:i] + stream.select(FUZZ_ALPHABET) + text[i:]
            case 1: text = text[:i] + text[i + 1:]
            case _:
                j = stream.next_int(0, len(text))
                text = text[:i] + text[j:j + 5] + text[i:]
    return text


def test_fuzz():
    """RETURN: None. Every mutated header ends and answers faults."""
    import signal
    from hwut.support.test_writing.python.deterministic_random import \
        DeterministicStream

    class Hang(Exception):
        """A parse past FUZZ_BOUND_S."""

    def alarmed(*_):
        raise Hang()

    signal.signal(signal.SIGALRM, alarmed)
    stream  = DeterministicStream(4711)
    tally   = {"clean": 0, "with faults": 0, "hang": 0, "exception": 0}
    example = {}
    for _ in range(FUZZ_INPUT_N):
        text = mutated(stream, stream.select(FUZZ_SEED_TUPLE))
        try:
            signal.setitimer(signal.ITIMER_REAL, FUZZ_BOUND_S)
            _document, fault_list = parse(text, "f.hocon")
            signal.setitimer(signal.ITIMER_REAL, 0)
            tally["with faults" if fault_list else "clean"] += 1
        except Hang:
            tally["hang"] += 1
            example.setdefault("hang", text)
        except Exception as error:                        # noqa: BLE001
            signal.setitimer(signal.ITIMER_REAL, 0)
            tally["exception"] += 1
            example.setdefault("exception",
                               "%s: %s\n%s" % (type(error).__name__,
                                               error, text))
    banner("%d mutated headers" % FUZZ_INPUT_N)
    for key, n in tally.items():
        print("    %-12s %d" % (key, n))
    for key, text in example.items():
        print("FIRST %s:\n%s" % (key.upper(), text))


ROOM_TEXT = ('a: 1\n'
             'b = 2\n'
             'c: yes\n'
             'd: [1, ${x}]\n'
             'e: 5\n')


def test_room():
    """RETURN: None. The room for faults is the caller's to give: with
    none given every fault is collected; with N the reading stops at the
    N-th, and there is no document."""
    for room in (None, 1, 2, 3, 9):
        banner("room for %s" % ("every fault" if room is None
                                else "%d" % room))
        if room is None: document, fault_list = parse(ROOM_TEXT, "f.hocon")
        else:            document, fault_list = parse(ROOM_TEXT, "f.hocon",
                                                      fault_max=room)
        for fault in fault_list:
            print("FAULT %s" % fault)
        print("entries: %d" % len(document.entry_list))


if __name__ == "__main__":
    HwutRunner(sys.argv, "HWUCON parser: faults;", {
        "refused":    test_refused,
        "unclosed":   test_unclosed,
        "faults":     test_faults,
        "room":       test_room,
        "fuzz":       test_fuzz,
    }).run()
