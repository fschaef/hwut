#! /usr/bin/env python3
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:   "HWUCON's contract: the names a program may take, and no module behind them"
#     choices: ["names", "inside", "ports"]
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE NAMES OF 'hwucon/__init__.py' ARE THE CONTRACT. HWUCON is on
         its way to a repository of its own (intend/67 o-10); from then on
         another project, hwut first, depends on these names and on nothing
         else. This page records them, so that one which goes, or changes
         its kind, moves a GOOD and is seen.

CHOICES: names    every name of the contract and what it is -- a function
                  with its arguments, or a class.
         inside   HWUCON's own modules take nothing from outside HWUCON but
                  the standard library: the package can be lifted out.
         ports    what the parser of each port names of hwut's test-writing
                  support beside it. A port that names nothing leaves with
                  its parser's files alone; what another names is what must
                  go along, or be cut, before HWUCON leaves.

What hwut takes of the contract is held on hwut's side: 'bottleneck' of
'hwut/auxiliary/TEST/test-hwucon_facade.py'.
______________________________________________________________________________
"""
import ast
import inspect
import os
import re
import sys

_cur = os.path.abspath(os.path.dirname(__file__))
while os.path.basename(_cur) != "hwut":
    _cur = os.path.dirname(_cur)
sys.path.insert(0, os.path.dirname(_cur))

from hwut.support.test_writing.python.hwut_runner import HwutRunner  # noqa: E402
from hwut import hwucon                                              # noqa: E402

PACKAGE = os.path.dirname(os.path.abspath(hwucon.__file__))


def test_names():
    """RETURN: None. Each name of the contract, in the order the package
    lists them, with its kind and, for a function, its arguments."""
    print("## the contract of 'hwucon': %d names" % len(hwucon.__all__))
    for name in hwucon.__all__:
        thing = getattr(hwucon, name, None)
        if thing is None:
            print("    %-14s MISSING" % name)
        elif inspect.isclass(thing):
            print("    %-14s class" % name)
        else:
            print("    %-14s function%s" % (name, inspect.signature(thing)))
    print("## each name stands once: %s"
          % (len(set(hwucon.__all__)) == len(hwucon.__all__)))


def foreign_import_list(path):
    """RETURN: list[str], the modules that the file at 'path' imports and
    that belong neither to the standard library nor to HWUCON itself."""
    with open(path, encoding="utf-8") as fh:
        tree = ast.parse(fh.read())
    result = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            name_list = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level: continue                # relative: HWUCON's own
            name_list = [node.module or ""]
        else:
            continue
        for name in name_list:
            if name.split(".")[0] not in sys.stdlib_module_names:
                result.add(name)
    return sorted(result)


def test_inside():
    """RETURN: None. For each module of the package, what it imports from
    outside the standard library and outside HWUCON."""
    name_list = sorted(name for name in os.listdir(PACKAGE)
                       if name.endswith(".py"))
    print("## modules of 'hwucon': %d" % len(name_list))
    clean_f = True
    for name in name_list:
        foreign_list = foreign_import_list(os.path.join(PACKAGE, name))
        clean_f = clean_f and not foreign_list
        print("    %-14s %s" % (name, ", ".join(foreign_list) or "nothing"))
    print("## the package takes nothing from outside itself: %s" % clean_f)


PORTS = os.path.join(_cur, "support", "test_writing")
#  WHAT A BUILD LEAVES beside the sources, as 'support/.gitignore' has it: a
#  second run on one tree finds 'erlang/hwucon.beam' of the first.
BUILT_SUFFIXES = (".beam", ".class", ".dyn_hi", ".dyn_o", ".exe", ".hi", ".mod",
                  ".o", ".pyc", ".rlib", ".so")
NOT_A_MODULE = ("README", "RATIONALE", "INTERNALS", "hwut", "Makefile", "go")


def port_file_db(port):
    """RETURN: (list[str], set[str]): the files of the parser of 'port' --
    those with 'hwucon' in their name, whatever the case -- as paths, and
    the stems of every other file and directory of the port's support."""
    parser_list, stem_set = [], set()
    top = os.path.join(PORTS, port)
    for directory, name_list, file_list in os.walk(top):
        #  What a run leaves is no file of the port: Python's cache holds
        #  'hwucon.cpython-*.pyc' once the port was imported.
        name_list[:] = sorted(n for n in name_list
                              if n not in ("TEST", "__pycache__"))
        file_list = [n for n in file_list if not n.endswith(BUILT_SUFFIXES)]
        for name in sorted(file_list) + name_list:
            stem = name.split(".")[0]
            if "hwucon" in name.lower():
                if name in file_list: parser_list.append(os.path.join(directory, name))
            elif stem not in NOT_A_MODULE and len(stem) > 3:
                stem_set.add(stem)
    return parser_list, stem_set


def test_ports():
    """RETURN: None. For each port, the modules of hwut's support that the
    files of its parser name, as whole words."""
    alone_n = 0
    port_list = sorted(name for name in os.listdir(PORTS)
                       if os.path.isdir(os.path.join(PORTS, name, "TEST"))
                          and port_file_db(name)[0])
    print("## ports with a parser: %d" % len(port_list))
    for port in port_list:
        parser_list, stem_set = port_file_db(port)
        text = ""
        for path in parser_list:
            with open(path, encoding="utf-8", errors="replace") as fh:
                text += fh.read()
        named_list = sorted(stem for stem in stem_set
                            if re.search(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])"
                                         % re.escape(stem), text))
        alone_n += not named_list
        print("    %-11s %d file(s): %s"
              % (port, len(parser_list), ", ".join(named_list) or "nothing"))
    print("## ports whose parser names nothing of hwut's support: %d of %d"
          % (alone_n, len(port_list)))


if __name__ == "__main__":
    HwutRunner(sys.argv, "HWUCON's contract;", {
        "names":  test_names,
        "inside": test_inside,
        "ports":  test_ports,
    }).run()
