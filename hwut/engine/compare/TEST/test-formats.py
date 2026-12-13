#! /usr/bin/env python3
#
# @hwut {
#     title      = "The bank of formats: an extra file compared as its format"
#     features   = ["engine.compare.formats"]
#     choices    = ["bank", "json", "csv", "csv-head", "ini", "xml", "program"]
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
________________________________________________________________________________
PURPOSE: 'formats.compare' -- the bank of formats of intend/52 (ruled
         2026-12-13; run O-64): each comparator on pairs that must be equal
         and pairs that must differ, the first difference said in the
         format's own terms.

CHOICES:
    bank      the extension decides, case ignored: which comparator each
              name gets.
    json      object keys unordered, arrays ordered, numbers by the
              tolerance (a JSON number only, never a string of digits), a
              file that does not parse.
    csv       RFC 4180 without a head: quotes holding the separator and a
              line end, doubled quotes, rows ordered, numeric cells by the
              tolerance.
    csv-head  the '#:' line: sep, record_sep, trim, header, key -- rows
              paired by the key, their order free; a word it does not take.
    ini       sections and keys unordered, comment lines dropped.
    xml       attributes unordered, children ordered, text trimmed,
              comments dropped, numeric text by the tolerance.
    program   per extension: comments removed (not inside a literal),
              whitespace shrunk -- 'flat' for C, 'lines' for Python.

Each line: the comparator's answer for one pair, 'equal' or the sentence.
________________________________________________________________________________
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "../../../../"))

from hwut.engine.compare.formats import compare, comparator_of   # noqa: E402


def said(name, subject, nominal, ratio=0.0):
    """RETURN: None. One pair's answer printed."""
    ok, sentence = compare(name, subject, nominal, ratio)
    #  THE PARSER'S WORDS ARE PYTHON'S, and differ between its versions
    #  (the determinism law): that it does not parse is the subject.
    if not ok and comparator_of(name) in ("json", "xml") \
       and "does not parse -- " in sentence and "given twice" not in sentence:
        sentence = sentence.split("does not parse -- ")[0] \
                   + "does not parse -- <the parser's words>"
    print("%-10s ratio %-5s %s" % (name, ratio,
                                   "equal" if ok else sentence))


def bank():
    for name in ("r.json", "R.JSON", "d.csv", "c.ini", "x.xml", "t.txt",
                 "m.c", "m.py", "q.sql", "m.hs", "f.bin", "noext",
                 "a.tar.gz"):
        print("%-10s -> %s" % (name, comparator_of(name)))


def json_choice():
    said("r.json", '{"a": 1.0, "b": [1, "x"]}', '{"b": [1, "x"], "a": 1}')
    said("r.json", '{"a": 1.01}', '{"a": 1}')
    said("r.json", '{"a": 1.01}', '{"a": 1}', 0.02)
    said("r.json", '{"a": "1"}', '{"a": 1}')
    said("r.json", '{"a": [1, 2]}', '{"a": [2, 1]}')
    said("r.json", '{"a": [1]}', '{"a": [1, 2]}')
    said("r.json", '{"a": {"b": true}}', '{"a": {"b": false}}')
    said("r.json", '{"a": 1,}', '{"a": 1}')
    said("r.json", '{"a": 1, "a": 2}', '{"a": 1}')


def csv_choice():
    said("d.csv", '1,"Smith, John",2.0\r\n', '1,"Smith, John",2\n')
    said("d.csv", '1,"two\nlines",x\n', '1,"two\nlines",x\n')
    said("d.csv", '"say ""hi""",1\n', '"say ""hi""",1\n')
    said("d.csv", '2,b\n1,a\n', '1,a\n2,b\n')
    said("d.csv", '1,a,x\n', '1,a\n')
    said("d.csv", '1,0.0101\n', '1,0.01\n', 0.05)
    said("d.csv", '1,"open\n', '1,open\n')


def csv_head():
    head = '#: key=0 sep=";" trim=true\n'
    said("d.csv", head + '2; b\n1; a\n', head + '1;a\n2;b\n')
    head = '#: key=id header=true\n'
    said("d.csv", head + 'id,v\n2,9\n1,1\n', head + 'id,v\n1,1\n2,8\n')
    said("d.csv", head + 'id,v\n1,1\n', head + 'id,v\n1,1\n2,8\n')
    head = '#: sep="\\t" record_sep="\\\\|"\n'
    said("d.csv", head + 'a\tb|c\td', head + 'a\tb|c\td')
    said("d.csv", '#: key=0\n1,a\n', '#: key=1\n1,a\n')
    said("d.csv", '#: colour=red\n1\n', '#: colour=red\n1\n')
    said("d.csv", '#: key=nope header=true\nid\n1\n',
         '#: key=nope header=true\nid\n1\n')


def ini_choice():
    said("c.ini", '[s]\nx = 1.0\n[t]\ny=a\n', '; c\n[t]\ny = a\n[s]\nx=1\n')
    said("c.ini", '[s]\nx = 2\n', '[s]\nx = 1\n')
    said("c.ini", '[s]\nx = 1\n', '[s]\nx = 1\nz = 0\n')
    said("c.ini", '[s]\nnot an entry\n', '[s]\nx = 1\n')


def xml_choice():
    said("x.xml", '<r b="2" a="1"><c>1.0</c> <!-- note --><d/></r>',
         '<r a="1" b="2">\n  <c> 1 </c>\n  <d/>\n</r>')
    said("x.xml", '<r><c>1</c></r>', '<r><c>1</c><c/></r>')
    said("x.xml", '<r><d/><c/></r>', '<r><c/><d/></r>')
    said("x.xml", '<r a="x"/>', '<r a="y"/>')
    said("x.xml", '<r><c>', '<r/>')


def program():
    said("m.c", 'int x=1; // note\n/* c */ char*s="// kept";',
         'int   x = 1;\nchar* s = "// kept";')
    said("m.c", 'char *s = "a  b";', 'char *s = "a b";')
    said("m.c", 'int  main ( void )', 'int main(void)')
    said("m.c", 'intmain()', 'int main()')
    said("m.py", 'def f():  # note\n    return "#x"   +  y\n\n',
         'def f():\n    return "#x" + y\n')
    said("m.py", 'def f():\n  return 1\n', 'def f():\n    return 1\n')
    said("m.py", 'x = """a # b\n  c"""\n', 'x = """a # b\n  c"""')
    said("m.sql", "select 'a--b' -- note\n", "select 'a--b'")
    said("m.hs", "f x = x {- a -} -- b\n", "f x = x")


CHOICE_DB = {"bank": bank, "json": json_choice, "csv": csv_choice,
             "csv-head": csv_head, "ini": ini_choice, "xml": xml_choice,
             "program": program}

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--hwut-info":
        print("The bank of formats: an extra file compared as its format;")
        print("CHOICES: %s;" % ", ".join(CHOICE_DB))
        sys.exit(0)
    CHOICE_DB[sys.argv[1]]()
    print("<hwut-end>")
