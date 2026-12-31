#! /usr/bin/env python3
#
# @hwut {
#     title:   "support/test_writing: every port answers for every GOOD file of the reference"
#     choices: ["python",
#               "bash", "c", "cpp", "csharp", "erlang", "fortran", "go", "guile", "haskell",
#               "java", "node", "perl", "powershell", "prolog", "rust",
#               "verilog_c_testbench", "vhdl_c_testbench",
#               "every-port"]
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A PORT THAT LAGS BEHIND THE REFERENCE SHOWS RED.

         The GOOD files of 'support/test_writing/python/TEST' say what a
         test-writing module does; a port is held to them by '.link'. A case
         that a port does not even declare is never run, never skipped and
         never reported -- the census stays green (asked 2026-12-22: "how can
         the census pass if 16 ports did not catch up?"). For every GOOD file
         of the reference, a port must

             declare   a choice of that name in the page of that name
             hold      a GOOD file for it that is a '.link'
             link      it to the reference's file, no other

         WHAT IT DOES NOT SAY: that the case passes. The port's own page says
         that, where the port's language is at hand.

CHOICES: <port>       one per port. All are linked to the GOOD file of
                      'python', the reference, which holds its own files: a
                      port in order prints what the reference prints.
         every-port   each directory of 'support/test_writing' that has a TEST
                      has a choice here -- a new port cannot be forgotten.
______________________________________________________________________________
"""
import os
import sys

_cur = os.path.abspath(os.path.dirname(__file__))
while os.path.basename(_cur) != "hwut":
    _cur = os.path.dirname(_cur)
sys.path.insert(0, os.path.dirname(_cur))

from hwut.engine.orchestrator.exploration import reader          # noqa: E402

PORT_DIR  = os.path.join(_cur, "support", "test_writing")
REFERENCE = "python"
#  WHAT THE REFERENCE HAS ALONE, each with its reason. A case stands here only
#  where a port CANNOT have it, never where it does not have it yet.
REFERENCE_ONLY_DB = {
    ("test-deterministic-random", "refused_wide"):
        "seeds beyond 32 bits, a negative count: VHDL's integers and C's "
        "sizes cannot hold them (T-28)",
}


def choices_of(path):
    """
    RETURN: set[str], the choices the '@hwut' header of the file 'path'
            declares; empty, where it has no header or no choices.
    """
    with open(path, encoding="utf-8") as fh:
        spec, _ = reader.read_header(fh.read(), path)
    return set(spec.choice_db or ()) if spec is not None else set()


def good_db(port):
    """
    RETURN: dict[(str, str), str], for each GOOD file of the port the path of
            that file. The key is (page without extension, choice):
            'test-hwut_fsm.c--masks.link' is ('test-hwut_fsm', 'masks').
    """
    good_dir = os.path.join(PORT_DIR, port, "TEST", "GOOD")
    result   = {}
    for name in sorted(os.listdir(good_dir)):
        case, extension = os.path.splitext(name)
        if extension not in (".txt", ".link") or "--" not in case: continue
        page, choice = case.split("--", 1)
        result[os.path.splitext(page)[0], choice] = os.path.join(good_dir, name)
    return result


def declared_set(port):
    """
    RETURN: set[(str, str)], every (page without extension, choice) that a
            page of the port declares.
    """
    test_dir = os.path.join(PORT_DIR, port, "TEST")
    return {(os.path.splitext(name)[0], choice)
            for name in sorted(os.listdir(test_dir))
            if name.startswith("test-")
            and os.path.splitext(name)[1] in SOURCE_EXTENSION_SET
            for choice in choices_of(os.path.join(test_dir, name))}


#  WHAT A PAGE IS WRITTEN IN: a build leaves 'test-x.exe' and the like beside
#  the pages, and those are no text.
SOURCE_EXTENSION_SET = {".py", ".sh", ".c", ".cpp", ".cs", ".erl", ".f90", ".go",
                        ".scm", ".hs", ".java", ".js", ".pl", ".ps1", ".pro",
                        ".rs", ".sv", ".vhd"}


def gap_list(port):
    """
    RETURN: list[str], what the port owes the reference, one line each,
            sorted by page and choice; empty, where it owes nothing.
    """
    reference_db = good_db(REFERENCE)
    own_db       = good_db(port)
    declared     = declared_set(port)
    result       = []
    for case, wanted in sorted(reference_db.items()):
        if port != REFERENCE and case in REFERENCE_ONLY_DB: continue
        shown = "%s %s" % case
        path  = own_db.get(case)
        if case not in declared:
            result.append("NOT DECLARED  %s" % shown)
        elif path is None:
            result.append("NO GOOD FILE  %s" % shown)
        elif port == REFERENCE:
            continue
        elif not path.endswith(".link"):
            result.append("NOT LINKED    %s: a GOOD file of its own" % shown)
        else:
            with open(path, encoding="utf-8") as fh: target = fh.read().strip()
            if os.path.normpath(os.path.join(os.path.dirname(path),
                                             target)) != wanted:
                result.append("LINKED ELSEWHERE  %s: %s" % (shown, target))
    return result


def test_port(port):
    """RETURN: None. The gaps of 'port' printed, or that there is none."""
    line_list = gap_list(port)
    print("every GOOD file of the reference has its case here:")
    for line in line_list: print("    " + line)
    print("    %s" % ("yes" if not line_list else "NO"))


def test_every_port():
    """RETURN: None. The ports without a choice here printed, and the
    choices without a port."""
    port_set   = {name for name in os.listdir(PORT_DIR)
                  if os.path.isdir(os.path.join(PORT_DIR, name, "TEST", "GOOD"))}
    choice_set = choices_of(os.path.abspath(__file__)) - {"every-port"}
    print("ports without a choice here: %s"
          % (" ".join(sorted(port_set - choice_set)) or "none"))
    print("choices without a port:      %s"
          % (" ".join(sorted(choice_set - port_set)) or "none"))


if __name__ == "__main__":
    if sys.argv[1] == "every-port": test_every_port()
    else:                           test_port(sys.argv[1])
    print("<hwut-end>")
