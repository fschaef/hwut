#! /usr/bin/env python3
#
# @hwut {
#     title   = "Every field of every configuration class carries its 'doc'"
#     choices = ["every", "fault"]
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE EXPLANATION OF A PARAMETER LIVES IN ONE PLACE (ruled
         2026-12-01, completing r-10i): 'field(..., metadata={"doc":
         "..."})' on every field of every configuration class in
         'engine/configuration/'. A field without "doc" is a FAULT.

CHOICES: every, fault;

every   every module of the directory, every dataclass it declares: the
        fields and whether each carries a non-empty 'doc'. Then the
        verdict 'faults: 0', or the faults by class and field.
fault   the checker on a class missing one 'doc' and carrying one empty:
        both named. MEASURED before (f2c4c41c): explanations stood in
        class docstrings, ten different shapes, checked by nothing.
______________________________________________________________________________
"""
import dataclasses
import importlib
import os
import sys
from config import HwutRunner                                # noqa: F401

DIRECTORY = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def class_list():
    """RETURN: list of (module name, class), every dataclass a file of
    'engine/configuration/' declares, sorted by module then class."""
    result = []
    for name in sorted(os.listdir(DIRECTORY)):
        if not name.endswith(".py") or name.startswith("_"): continue
        module = importlib.import_module("hwut.engine.configuration.%s"
                                         % name[:-3])
        for each in vars(module).values():
            if isinstance(each, type) and dataclasses.is_dataclass(each) \
               and each.__module__ == module.__name__:
                result.append((name[:-3], each))
    return sorted(result, key=lambda pair: (pair[0], pair[1].__name__))


def fault_list(cls):
    """RETURN: list of str, the fields of 'cls' without a non-empty 'doc'
    metadata entry, each with the reason; empty where all carry one."""
    result = []
    for each in dataclasses.fields(cls):
        doc = each.metadata.get("doc")
        if doc is None:            result.append("%s: no 'doc'" % each.name)
        elif not str(doc).strip(): result.append("%s: empty 'doc'" % each.name)
    return result


def test_every():
    total = []
    for module, cls in class_list():
        print("%s.%s" % (module, cls.__name__))
        for each in dataclasses.fields(cls):
            print("    %-30s %s" % (each.name,
                                    "doc" if each.metadata.get("doc")
                                    else "-- NO DOC"))
        total += ["%s.%s.%s" % (module, cls.__name__, f)
                  for f in fault_list(cls)]
    print("faults: %d" % len(total))
    for each in total: print("    " + each)


def test_fault():
    @dataclasses.dataclass(frozen=True)
    class Broken:
        documented: int = dataclasses.field(default=1,
                                            metadata={"doc": "a number"})
        bare:       int = 2
        blank:      int = dataclasses.field(default=3, metadata={"doc": " "})
    for each in fault_list(Broken): print("fault: " + each)


if __name__ == "__main__":
    HwutRunner(sys.argv,
               "Every field of every configuration class carries its 'doc';",
               {"every": test_every, "fault": test_fault}).run()
