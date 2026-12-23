#! /usr/bin/env python3
#
# @hwut {
#     title:        "Variants: one configuration, read for what '--variant' selects"
#     requirements: ["engine.orchestrator.exploration.variant_groups_declared", "engine.orchestrator.exploration.variant_selected"]
#     choices:      ["declared", "selected", "refused", "vocabulary"]
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE VARIANTS ARE HWUCON'S (exploration R-113, intend/68). The root
         declares them, any configuration below adapts itself in
         '@OPT.O3 { }', '--variant=OPT.O3' says what is read.

         MEASURED before: 'variant_group { }' was merged over a
         configuration already read. '{build.target}' in a call was filled
         by then: 'o3' built 'x-O3.exe', the call started 'x.exe' -- and
         was green where an older 'x.exe' lay there.

CHOICES:

declared    the root's declaration reaches the header, the 'hwut.conf' and
            the root's own 'app_defaults'; with no variant selected every
            section reads as if it did not stand. An inner root is
            governed by its own declaration.
selected    what is read for '--variant=OPT.O3', for two namespaces, in
            either order: the target, the CALL that names it, the caps. Two
            choices that a variant gives one call are refused.
refused     a name without namespace; one nobody declares; two of one
            namespace; another system than this one; a selection where the
            root declares nothing, or no root stands.
vocabulary  'variant_group' names its successor, wherever it stands; an
            undeclared section, a key the object does not state.
______________________________________________________________________________
"""
import os
import re
import sys
import tempfile

import config                                            # noqa: F401

from hwut.auxiliary import command
from hwut.auxiliary.remove_tree import remove_tree
from hwut.engine.orchestrator.exploration.tree_explorer import \
                                                     explore_tree_stream

DECLARATION = "variants [ @OPT [ O0, O3 ], @LOAD [ SLOW ] ]\n"

SETUP = DECLARATION + """hwut {
    app_defaults { caps { timeout_sec: 30
                          @LOAD.SLOW { timeout_sec: 600 } } }
}
"""

HEADER = """/* @hwut {
 *     title: "Shop"
 *     build { framework: "make", target: "%.exe"
 *             @OPT.O3 { target: "%-O3.exe" } }
 *     choices { fast { execute: $"$( ./{build.target} --mode fast )" }
 *               slow { execute: $"$( ./{build.target} --mode slow )" } }
 * } */
"""


def shown(label, file_db, variant="", start="."):
    """RETURN: None. The tree of 'file_db' walked from 'start' for '--variant=<variant>':
    the refusal, or the faults and what each choice came to."""
    print("## %s%s" % (label, "  --variant=%s" % variant if variant else ""))
    work = os.path.realpath(tempfile.mkdtemp(prefix="hwut_variant_"))
    fault_list = []
    try:
        for name, content in file_db.items():
            path = os.path.join(work, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as handle: handle.write(content)
        try:
            command.variants_selected(variant, os.path.join(work, start))
        except command.VariantRefused as refusal:
            print("    REFUSED: %s" % refusal)
            return
        for directory, result in explore_tree_stream(
                                     os.path.join(work, start), fault_list):
            for app in result.app_set:
                for choice, p in app.choice_db.items():
                    print("    %s/%s %s: target %s, timeout %s, execute %s"
                          % (directory, app.source_file, choice,
                             p.build.target.raw if p.build else None,
                             p.caps.timeout_sec if p.caps else None,
                             p.execute.raw if p.execute else None))
            fault_list.extend(result.fault_list)
        for fault in fault_list:
            print("    %s" % re.sub(r"OS\.\w+", "OS.*", str(fault)))
        note = command.variants_idle_note()
        if note is not None: print("    %s" % note)
    finally:
        remove_tree(work, ignore_errors=True)


def declared():
    tree = {"HWUT_ROOT/setup.conf": SETUP, "TEST/test-shop.c": HEADER}
    shown("header and root", tree)
    shown("'hwut.conf'", {
        "HWUT_ROOT/setup.conf": SETUP,
        "TEST/hwut.conf": 'hwut { app_defaults { build { framework: "make"\n'
                          '    target: "%.exe"\n'
                          '    @OPT.O3 { target: "%-O3.exe" } } } }\n',
        "TEST/test-a.c": '/* @hwut { title: "A" } */\n'}, "OPT.O3")
    inner = {"HWUT_ROOT/setup.conf": SETUP,
             "TEST/test-shop.c": HEADER,
             "inner/HWUT_ROOT/setup.conf":
                 "variants [ @MODE [ SAFE ] ]\nhwut { }\n",
             "inner/TEST/test-i.c":
                 '/* @hwut { title: "I"\n'
                 '     build { framework: "make", target: "i.exe"\n'
                 '             @MODE.SAFE { target: "safe.exe" } } } */\n'}
    shown("an inner root declares its own", inner, "MODE.SAFE", "inner")
    shown("... and the outer one's are not its", inner, "OPT.O3", "inner")


def selected():
    tree = {"HWUT_ROOT/setup.conf": SETUP, "TEST/test-shop.c": HEADER}
    for variant in ("OPT.O3", "OPT.O0", "OPT.O3,LOAD.SLOW",
                    "LOAD.SLOW, OPT.O3"):
        shown("the shop", tree, variant)
    shown("one call for two choices, under the variant alone", {
        "HWUT_ROOT/setup.conf": SETUP,
        "TEST/test-shop.c": HEADER.replace(
            '--mode slow )"', '--mode slow )"\n'
            ' *                      @OPT.O3 { execute: '
            '$"$( ./{build.target} --mode fast )" }')}, "OPT.O3")


def refused():
    tree = {"HWUT_ROOT/setup.conf": SETUP, "TEST/test-shop.c": HEADER}
    other = "OS.LINUX" if os.name == "nt" else "OS.WINDOWS"
    for variant in ("O3", "OPT.O9", "opt.o3", "OPT", "OPT.O0,OPT.O3"):
        shown("the shop", tree, variant)
    print("## another system")
    try:
        command.variants_selected(other, ".")
        print("    taken")
    except command.VariantRefused as refusal:
        print("    REFUSED: %s" % re.sub(r"'OS\.\w+'", "'OS.*'", str(refusal)))
    shown("nothing declared",
          {"HWUT_ROOT/setup.conf": "hwut { }\n"}, "OPT.O3")


def vocabulary():
    struck = "hwut { variant_group { opt { o3 { build { target: \"x\" } } } } }\n"
    shown("'variant_group' in the root", {
        "HWUT_ROOT/setup.conf": struck,
        "TEST/test-a.c": '/* @hwut { title: "A", build { framework: "make", target: "a" } } */\n'})
    shown("'variant_group' in a 'hwut.conf'", {
        "HWUT_ROOT/setup.conf": "hwut { }\n", "TEST/hwut.conf": struck,
        "TEST/test-a.c": '/* @hwut { title: "A", build { framework: "make", target: "a" } } */\n'})
    shown("a section nobody declares", {
        "HWUT_ROOT/setup.conf": SETUP,
        "TEST/test-a.c": '// @hwut { title: "A"\n'
                         '//     @OPT.O33 { title: "B" } }\n'})
    shown("a key the object does not state", {
        "HWUT_ROOT/setup.conf": SETUP,
        "TEST/test-a.c": '// @hwut { title: "A"\n'
                         '//     @OPT.O3 { deploy: "$( flash )" } }\n'})


if __name__ == "__main__":
    {"declared": declared, "selected": selected, "refused": refused,
     "vocabulary": vocabulary}[sys.argv[1]]()
    print("<hwut-end>")
