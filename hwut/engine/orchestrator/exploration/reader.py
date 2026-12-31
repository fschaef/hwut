"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: One file through the reading pipeline:

    extract -> parse -> validate -> plain record

The parser is that of the language, the package 'hwucon', reached through
'auxiliary/hwucon_facade.py'; it states its own faults. They are converted
here into the engine's, one for one, positions carried.

Faults are values; both a record and faults may come back from one file --
a header that parses but names an unknown key yields the record for the
keys that were good and a fault for the one that was not. Whether such a
record is usable is the explorer's call, not this reader's.
______________________________________________________________________________
"""
from ....auxiliary import hwucon_facade as hwucon

from .      import validator
from .fault import Fault, E_FaultKind, Position
from ....auxiliary.command import project_reading, system_reading
from dataclasses import replace


def read_header(text, file, directory=None):
    """
    RETURN: [0] TestAppSpec | None, the file's specification; None where
                the file carries no region or nothing usable.
            [1] list[Fault], every fault found; empty for a file that is
                simply not a test application.

    'directory' is where the file stands: it is read for the variants of
    the root above ('command.project_reading'); None, for this system's
    alone.
    """
    extract = hwucon.extract_hwucon_code(text)
    if extract is None: return None, _unclosed_fault_list(text, file)

    document, parse_faults = hwucon.read_head(extract, file,
                                              **_reading(directory))
    fault_list             = [_converted(f) for f in parse_faults]

    hwut_node = validator.document_hwut_node(document, file, fault_list)
    if hwut_node is None: return None, fault_list

    spec, more = validator.validate_header(hwut_node, file)
    fault_list.extend(more)
    return spec, fault_list


def _unclosed_fault_list(text, file):
    """
    RETURN: list[Fault], one fault where the head of 'text' opens '@hwut {'
                         and never closes it: the file is WRITTEN as a test
                         application and must not pass for a file that is
                         none (the list of errors, D-118);
            [],          the head holds no '@hwut {': no test application.
    """
    place = hwucon.unclosed_head(text)
    if place is None: return []
    return [Fault(kind     = E_FaultKind.SYNTAX, file = file,
                  position = Position(*place),
                  message  = "'@hwut {' is opened and never closed: '}' "
                             "missing")]


def _reading(directory, setup_f=False):
    """RETURN: dict, how a text of 'directory' is read; see 'read_header'."""
    return system_reading() if directory is None \
           else project_reading(directory, setup_f)


def read_conf(text, file, directory=None, setup_f=False):
    """
    RETURN: [0] DirectorySpec | None, the directory's own keys.
            [1] dict, source file name -> TestAppSpec (origin CONF).
            [2] list[Fault], every fault found.

    'directory' as in 'read_header'; 'setup_f': the text is the
    'HWUT_ROOT/setup.conf' of that directory.
    """
    document, parse_faults = hwucon.read_text(text, file,
                                              **_reading(directory, setup_f))
    fault_list             = [_converted(f) for f in parse_faults]

    hwut_node = validator.document_hwut_node(document, file, fault_list)
    if hwut_node is None: return None, {}, fault_list

    spec, app_db, more = validator.validate_conf(hwut_node, file)
    fault_list.extend(more)
    if spec is not None and spec.skip_db:
        fault = _plain_skip_fault(text, file,
                                  _reading(directory, setup_f))
        if fault is not None:
            fault_list.append(fault)
            spec = replace(spec, skip_db=None)
    return spec, app_db, fault_list


def _plain_skip_fault(text, file, reading):
    """
    RETURN: Fault, where 'skip' names a case in 'hwut { }' itself, outside
                   every '@OS.<SYSTEM> { }': it would hold on every
                   system, and a test that runs nowhere is no test
                   (intend/59 N-26); 'skip: []', the base a section
                   adapts, is none;
            None, else.
    """
    document, _fault_list = hwucon.read_text(text, file,
                                             **dict(reading,
                                                    variant_set=set()))
    node = validator.document_hwut_node(document, file, [])
    if node is None: return None
    for entry in node.entry_list:
        if entry.key != "skip": continue
        #  'skip: []' IS THE BASE a section adapts (HWUCON H-73).
        item_list = getattr(entry.node, "item_list", None)
        if item_list is not None and not item_list: continue
        return Fault(kind     = E_FaultKind.VOCABULARY, file = file,
                     position = entry.key_position,
                     message  = "'skip' names cases outside "
                                "'@OS.<SYSTEM> { }': it says what is not "
                                "run on ONE system -- 'skip: []' here, the "
                                "cases in that system's section")
    return None


def _converted(parse_fault):
    """
    RETURN: Fault, the parser's own fault record said in the engine's
            vocabulary; kind, file, position and message carried over.
    """
    return Fault(kind     = E_FaultKind[parse_fault.kind.name],
                 file     = parse_fault.file,
                 position = Position(parse_fault.position.line,
                                     parse_fault.position.column),
                 message  = parse_fault.message)
