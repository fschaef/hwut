#! /usr/bin/env python3
#
# @hwut {
#     title:    "The facade between HWUCON and hwut: one door, heads, '%'"
#     choices {
#         text        { requirements: ["auxiliary.conf_read_through_facade"] }
#         file        { requirements: ["auxiliary.conf_read_through_facade"] }
#         head        { requirements: ["auxiliary.conf_read_through_facade"] }
#         table       { requirements: ["auxiliary.conf_read_through_facade"] }
#         variables   { requirements: ["auxiliary.variables_filled_at_access"] }
#         bottleneck  { requirements: ["auxiliary.conf_read_through_facade"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'auxiliary/hwucon_facade' (spec/63 section 2, S-0a; intend/63
         H-36).
         MEASURED before (9e9b1475): nine modules of the engine, the faces
         and the foundation imported 'hwucon.parser', and made the lines
         of a text in two ways.

CHOICES:

text        'read_text': a document; a fault at its place; a variant that
            the reading names, with and without it; one nobody declares.
file        'read_file': as the text; a byte order mark, UTF-16, line ends
            of Windows; the name in a fault; bytes that are no text; no
            such file.
head        'extract_hwucon_code' and 'read_head': the comment leader is
            taken off; a fault stands where the source file has it; a head
            deeper than Python's stack.
table       a head that takes a list out of a symbol table: its own places
            are of the source file, the table's items keep theirs.
variables   '%' and '%%' in a 'CText': raw, filled, and that it is not
            shown as a text by accident.
bottleneck  every module of the tree is parsed: who imports of 'hwucon',
            the suites, the ports of 'support/' and 'hwucon' itself apart;
            what else would go round the facade.
______________________________________________________________________________
"""
import ast
import os
import sys
import tempfile

import config                                            # noqa: F401

from hwut.auxiliary.remove_tree import remove_tree
from hwut.auxiliary import hwucon_facade as facade

_CONF = """hwut {
    title: "A page"
    caps { timeout_sec: 20 }
    @OS.ONE { caps { timeout_sec: 5 } }
}
"""
_DECLARATION = "variants [ @OS [ ONE, TWO ] ]"


def _shown(node, depth=1):
    """RETURN: None. The tree below 'node', printed, each value with its
    place."""
    for entry in node.entry_list:
        inner = entry.node
        place = "%i:%i" % (entry.key_position.line,
                           entry.key_position.column)
        if isinstance(inner, facade.ObjectNode):
            print("%s%s {   (%s)" % ("    " * depth, entry.key, place))
            _shown(inner, depth + 1)
        elif isinstance(inner, facade.ListNode):
            print("%s%s: list of %i   (%s)"
                  % ("    " * depth, entry.key, len(inner.item_list),
                     place))
        else:
            print("%s%s: %r   (%s)"
                  % ("    " * depth, entry.key, inner.value, place))


def _answer(sentence, action):
    """RETURN: None. What 'action()' answers, or the exception, printed
    below 'sentence'."""
    print("## %s" % sentence)
    try:
        document, fault_list = action()
    except (ValueError, OSError) as error:
        print("    RAISED %s" % type(error).__name__)
        return
    _shown(document)
    for fault in fault_list: print("    FAULT %s" % fault)


def text():
    given = [facade.givens(facade.read_text(_DECLARATION, "<given>")[0])]
    _answer("a text", lambda: facade.read_text(_CONF, "x.conf", given=given))
    _answer("the same, read for '@OS.ONE'",
            lambda: facade.read_text(_CONF, "x.conf", given=given,
                                     variant_set={"OS.ONE"}))
    _answer("a variant that nobody declares",
            lambda: facade.read_text(_CONF, "x.conf", given=given,
                                     variant_set={"OS.THREE"}))
    _answer("a key without a value",
            lambda: facade.read_text('a: 1\nb:\n', "x.conf"))
    _answer("nothing", lambda: facade.read_text("", "x.conf"))


def file():
    work = tempfile.mkdtemp(prefix="hwut-facade-")
    try:
        path = os.path.join(work, "x.conf")
        line = 'a: "gr\u00fcn"\nb: 2\n'
        for sentence, content in (
            ("UTF-8",                         line.encode("utf-8")),
            ("UTF-8 with a byte order mark",  line.encode("utf-8-sig")),
            ("UTF-16 with a byte order mark", line.encode("utf-16")),
            ("line ends of Windows",
             line.replace("\n", "\r\n").encode("utf-8")),
            ("a fault, the file under its own name", b"a: 1\nb:\n"),
            ("bytes that are no text",        b"a: \"\xff\xfe\xfd\"\n")):
            with open(path, "wb") as handle: handle.write(content)
            _answer(sentence, lambda: facade.read_file(path, "x.conf"))
        _, fault_list = _written_and_read(path)
        print("## a fault, no name given: it carries the path")
        print("    %s" % all(path in str(fault) for fault in fault_list))
        os.remove(path)
        _answer("no such file", lambda: facade.read_file(path))
    finally:
        remove_tree(work, ignore_errors=True)


def _written_and_read(path):
    """RETURN: (document, fault list) of a faulty file at 'path', no name
    given."""
    with open(path, "wb") as handle: handle.write(b"b:\n")
    return facade.read_file(path)


_HEAD = """#! /usr/bin/env bash
#  @hwut {
#      title: "A page"
#      caps  { timeout_sec: }
#  }
echo
"""


def head():
    print("## the source")
    for i, line in enumerate(_HEAD.splitlines(), start=1):
        print("    %i  %s" % (i, line))
    extract = facade.extract_hwucon_code(_HEAD)
    print("## what is taken out: line, characters taken off, text")
    for line, line_n, offset in extract.line_list():
        print("    %i  %i  |%s|" % (line_n, offset, line))
    print("## the way back")
    for place in ((1, 1), (2, 5), (99, 1)):
        print("    %i:%i -> %i:%i" % (place + extract.place(*place)))
    _answer("the head", lambda: facade.read_head(extract, "test-a.sh"))
    level_n = 900
    deep = facade.extract_hwucon_code(
        "# @hwut {\n# a " + "{ a " * level_n + ": 1"
        + " }" * level_n + "\n# }")
    node = facade.read_head(deep, "deep")[0]
    count_n = 0
    while isinstance(node, facade.ObjectNode):
        node, count_n = node.entry_list[0].node, count_n + 1
    print("## %i levels deep, the innermost at %s" % (count_n, node.position))
    print("## a source without a head: %r"
          % facade.extract_hwucon_code("int main() { }\n"))


def table():
    handed = facade.givens(facade.read_text(
        "\n\n\ngiven { FLAGS: [ \"-Wall\", \"-g\" ] }\n", "setup.conf")[0])
    extract = facade.extract_hwucon_code(
        "//  @hwut {\n//      flags: ~[ {FLAGS}, \"-c\" ]\n//  }\n")
    document, _ = facade.read_head(extract, "test-a.c", given=[handed])
    flags = document.get("hwut").node.get("flags")
    print("## 'flags: ~[ {FLAGS}, \"-c\" ]', FLAGS from line 4 of setup.conf")
    print("    flags    %s" % flags.key_position)
    for item in flags.node.item_list:
        print("    %-8s %s" % (item.value, item.position))


def variables():
    values = facade.CValues.of_source("sub/test-parse.c")
    print("## CValues.of_source('sub/test-parse.c'): stem %r" % values.stem)
    print("## raw -> filled")
    for raw in ("make", "%.exe", "obj/%/%.o", "100%%", "%%%", "%%%%",
                "./% $HOME"):
        written = facade.CText(raw)
        print("    %-14r %-30r variable: %s"
              % (written.raw, written.filled(values), written.variable_f()))
    print("## two of the same text are equal: %s"
          % (facade.CText("%.exe") == facade.CText("%.exe")))
    print("## a CText is no str: %s"
          % (not isinstance(facade.CText("x"), str)))
    print("## in a record it is shown as written: %r" % facade.CText("%.exe"))
    print("## put into a text as it is")
    try:
        print("    %s" % facade.CText("%.exe"))
    except TypeError as error:
        print("    RAISED TypeError: %s" % error)


def bottleneck():
    base    = os.path.dirname(os.path.dirname(
                                  os.path.abspath(facade.__file__)))
    door_db = {}                 # module of 'hwucon' -> importers
    head_list = []               # importers of 'hwucon_head'
    count_n = 0
    for directory, name_list, file_list in os.walk(base):
        at = os.path.relpath(directory, base).replace(os.sep, "/")
        name_list[:] = sorted(
            name for name in name_list
            if name not in ("TEST", "TMP", "__pycache__")
               and not (at == "." and name in ("hwucon", "support")))
        for name in sorted(file_list):
            if not name.endswith(".py"): continue
            shown = name if at == "." else "%s/%s" % (at, name)
            with open(os.path.join(directory, name), encoding="utf-8") as fh:
                tree = ast.parse(fh.read())
            count_n += 1
            if _head_import_f(tree): head_list.append(shown)
            for module in sorted(_hwucon_import_set(tree)):
                door_db.setdefault(module, []).append(shown)
    print("## modules read: %s" % ("many" if count_n > 100 else count_n))
    for module in sorted(door_db):
        print("## who imports '%s'" % module)
        for shown in door_db[module]: print("    %s" % shown)
    print("## who imports 'auxiliary/hwucon_head'")
    for shown in head_list: print("    %s" % shown)
    print("## how a text becomes lines is not handed on: %s"
          % (not any(hasattr(facade, name) for name in
                     ("parse", "_parse_lines", "_source_lines", "_decoded",
                      "_SourceLine"))))
    taken_list = _taken_name_list()
    import hwucon as contract
    print("## the door takes %d names of the package" % len(taken_list))
    for name in taken_list:
        print("    %-14s in the contract: %s"
              % (name, name in contract.__all__))


def _taken_name_list():
    """RETURN: list[str], the names the door takes from the package 'hwucon',
    sorted: every '<alias>.<name>' in its source, '<alias>' being what the
    door imports the package as."""
    with open(facade.__file__, encoding="utf-8") as fh:
        tree = ast.parse(fh.read())
    alias_set = {alias.asname or alias.name
                 for node in ast.walk(tree)
                 if isinstance(node, (ast.Import, ast.ImportFrom))
                 for alias in node.names if alias.name == "hwucon"}
    return sorted({node.attr for node in ast.walk(tree)
                   if isinstance(node, ast.Attribute)
                      and isinstance(node.value, ast.Name)
                      and node.value.id in alias_set})


def _head_import_f(tree):
    """RETURN: bool, True where 'tree' imports 'hwucon_head'."""
    return any("hwucon_head" in "%s.%s" % (getattr(node, "module", ""),
                                           alias.name)
               for node in ast.walk(tree)
               if isinstance(node, (ast.Import, ast.ImportFrom))
               for alias in node.names)


def _hwucon_import_set(tree):
    """RETURN: set[str], the modules of 'hwucon' that 'tree' imports, at
    whatever depth of the module the import stands: 'hwucon.parser'."""
    result = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            path_list = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            path_list = ["%s.%s" % (node.module or "", alias.name)
                         for alias in node.names]
        else:
            continue
        for path in path_list:
            part_list = path.split(".")
            if part_list[0] == "hwut": part_list = part_list[1:]
            if part_list[0] == "":     part_list = part_list[1:]
            if part_list and part_list[0] == "hwucon":
                result.add(".".join(part_list[:2]))
    return result


if __name__ == "__main__":
    {"text": text, "file": file, "head": head, "table": table,
     "variables": variables,
     "bottleneck": bottleneck}[sys.argv[1]]()
    print("<hwut-end>")
