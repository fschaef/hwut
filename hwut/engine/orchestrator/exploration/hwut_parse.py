"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: The 'hwut.parse' service (R-29). It checks the syntax, resolves the
         defaults, and prints the complete configuration as a tree.

    hwut.parse <source file>    scan for the trigger, extract, print
    hwut.parse                  act as the explorer: 'hwut.conf' first,
                                then the files of the directory
    --no-default                drop every value nobody stated, leaving
                                what somebody chose
    --provenance                name the place of every stated value --
                                the file and the line it stands on
    --gnu                       name it in the GNU error format,
                                'file:line:column', which an editor
                                jumps to

What it shows is what the framework READ -- not what was written, which the
author can read himself.
______________________________________________________________________________
"""
import os

from .          import finder
from .          import reader
from .explorer  import explore
from .printer   import app_text, value_text
from ....auxiliary.hwucon_facade import key_text


def text_of_file(directory, name, no_default_f=False,
                 provenance_f=False, gnu_f=False, verbose_f=False,
                 doc_f=False):
    """
    RETURN: [0] str, the file's specification as a tree; '' where the
                file carries no specification.
            [1] list[Fault], every fault met.
    """
    path = os.path.join(directory, name)
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        content = fh.read()

    spec, fault_list = reader.read_header(content, name, directory)
    #  A specification that carries a fault yields NO tree: exploration
    #  refuses it rather than guessing at it, and the service shows what
    #  exploration will do, not more.
    if spec is None or fault_list: return "", fault_list

    from .explorer import _resolve
    governing, conf_fault_list = _governing_of(directory)
    return app_text(_resolve(spec, governing, directory),
                    no_default_f, provenance_f, gnu_f, verbose_f,
                    doc_f), \
           fault_list + conf_fault_list


def _governing_of(directory):
    """
    RETURN: [0] DirectorySpec, what governs a file in 'directory': the
                root's word folded down ('_inherited_of'), then the
                directory's OWN 'hwut.conf' folded in over it -- exactly
                what exploration applies ('explore()' reads that conf
                itself, which is why the climb leaves it out).
                None where no 'HWUT_ROOT/setup.conf' stands above.
            [1] list[Fault], what the climbed confs and the directory's
                own conf got wrong. A conf's fault is the author's to
                see; this face does not drop it.
    """
    from .tree_explorer import ascended_spec, inherited_spec, RootConfMissing
    try:                      spec, fault_list = ascended_spec(directory)
    except RootConfMissing:   return None, []
    fault_list = list(fault_list)
    text = finder.conf_text(directory)
    if text is not None:
        own, _app_db, own_fault_list = reader.read_conf(text, finder.CONF_NAME,
                                                        directory)
        fault_list.extend(own_fault_list)
        if own is not None: spec = inherited_spec(spec, own)
    return spec, fault_list


def _inherited_of(directory):
    """
    RETURN: DirectorySpec, the root's word folded down to 'directory'
            ('tree_explorer.ascended_spec') -- so that 'language-setup'
            reaches a single-directory reading (R-73).
            None where no 'HWUT_ROOT/setup.conf' stands above: 'hwut.show'
            works on a bare directory, and reads it bare.
    """
    from .tree_explorer import ascended_spec, RootConfMissing
    try:                      return ascended_spec(directory)[0]
    except RootConfMissing:   return None


def text_of_directory(directory,
                      no_default_f=False, provenance_f=False,
                      gnu_f=False, verbose_f=False, doc_f=False):
    """
    RETURN: [0] str, every test application of the directory as a tree.
            [1] list[Fault], every fault met.

    The order is the explorer's: 'hwut.conf' first, then the files.
    """
    from .tree_explorer import ascended_spec, RootConfMissing
    try:                      inherited, climb_fault_list = ascended_spec(directory)
    except RootConfMissing:   inherited, climb_fault_list = None, []
    result = explore(directory, inherited=inherited)
    text_list = []

    spec = result.app_set.directory_spec
    stated = [(name, getattr(spec, name))
              for name in ("on_entry", "on_exit", "ignore", "collision",
                           "dependency")
              if getattr(spec, name)]
    if stated:
        #  IN THE SPECIFICATION LANGUAGE, as every application below it
        #  (X-PRINTED): each line pastes into a configuration section.
        text_list.append("%s {" % key_text(finder.CONF_NAME))
        for name, value in stated:
            text_list.extend(_directory_line_list(name, value))
        text_list.append("}")
        text_list.append("")

    for app in result.app_set:
        text_list.append(app_text(app, no_default_f,
                                  provenance_f, gnu_f, verbose_f, doc_f))
        text_list.append("")

    for case in sorted(result.app_set.misdep_set,
                       key=lambda c: (c[0], c[1] or "")):
        text_list.append("%s %s   [MISDEP]"
                         % (case[0], "-" if case[1] is None else case[1]))

    return "\n".join(text_list), list(climb_fault_list) + list(result.fault_list)


def _directory_line_list(name, value):
    """
    RETURN: list[str], a directory key as 'hwut.conf' writes it, indented
            one level: 'name: value', and 'dependency' as its scope of
            quoted targets. A target prints as it is written ('test-a.py
            one'), values through the one printer of values.
    """
    if isinstance(value, dict):
        line_list = ["    %s {" % name]
        for target, needed in sorted(value.items(), key=str):
            line_list.append("        %s: %s"
                             % (value_text(str(target)),
                                value_text([str(x) for x in needed])))
        return line_list + ["    }"]
    #  A CHAIN OF ONE CALL prints as the string it was written as
    #  (intend/65): '"$( make )"', not '["$( make )"]'.
    if name in ("on_entry", "on_exit") and len(value) == 1:
        value = value[0]
    if isinstance(value, tuple):
        value = [str(item) for item in value]
    return ["    %s: %s" % (name, value_text(value))]
