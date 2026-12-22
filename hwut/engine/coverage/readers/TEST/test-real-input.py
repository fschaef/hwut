#! /usr/bin/env python3
#
# @hwut {
#     title:      "Scenario coverage: every format has a real artefact, and every artefact reads"
#     choices {
#         every_format   { requirements: ["engine.coverage.readers.real_artefact_per_format"] }
#         every_artefact { requirements: ["engine.coverage.readers.real_artefact_per_format"] }
#         no_orphan      { requirements: ["engine.coverage.readers.real_artefact_per_format"] }
#         self_description { requirements: ["engine.coverage.readers.real_artefact_per_format"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*"] }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

SCENARIO COVERAGE (adm/DEVELOPMENT.txt), asked of the registry and the
material together. No instrument measures it, so this test asks the
two questions deliberately:

    every_format    For EVERY registered format -- asked of the
                    registry, never a list written here -- is there at
                    least one real artefact under REAL_PARSING_INPUT/
                    <format>/? A format registered tomorrow enters
                    this test tomorrow, and fails it until somebody
                    witnesses one.

    every_artefact  For every artefact that IS there: does the format
                    it is filed under actually READ it -- absorb at
                    least one point? An artefact a reader cannot parse
                    witnesses nothing. This is the check that would
                    have caught 'verilator/coverage.dat' holding
                    display glyphs where the tool writes control bytes:
                    the file stood there for weeks, and could not be
                    read by the reader it claimed to witness.

    self_description
                    Each format STATES the measures its reader seats
                    ('measure_tuple', coverage D-49), and the menu
                    markers of the converters rest on that statement
                    (D-50). Here it is held against the reader: one
                    REFERENCE artefact per format must yield EXACTLY
                    the stated measures -- a stated measure that does
                    not arrive would print '0/0' where nothing was
                    measured -- and every other artefact no more than
                    them. A test of hwut's own claim, not a feature
                    (ruled 2026-11-26): from a user's result an absent
                    measure and code without one cannot be told apart.

WHAT IS AN ARTEFACT, and what is the SOURCE beside it: a directory
holds both, so a reader author can see what produced what. Only files
the format's own 'suffix' names are asked to parse; the '.v', '.rb',
'.adb' beside them are provenance and are not.

EVERY FORMAT HAS A DIRECTORY HERE since 2026-11-26, when 'go' and
'luacov' were witnessed with the real tools (go 1.24.7, luacov 0.17.0
on lua 5.4). A format without one would stand in 'KNOWN_GAP_SET' and be
named below as a GAP, never hidden.
______________________________________________________________________________
"""
import os
import sys

import config                                                   # noqa: F401
from hwut.support.test_writing.python.hwut_runner import HwutRunner
from hwut.engine.coverage.readers.reader import registered_tuple, framework_of

REAL = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                    "REAL_PARSING_INPUT")


def _check(pair_list):
    """RETURN: True, every claim held; False, at least one did not."""
    ok = True
    for holds, claim in pair_list:
        print("  %s: %s" % ("OK  " if holds else "FAIL", claim))
        if not holds: ok = False
    return ok


def _verdict(ok, sentence):
    """RETURN: None. Prints the one closing line HWUT greps for."""
    print("%s: %s" % ("SUCCESS" if ok else "FAILURE", sentence))


#  FORMATS WITHOUT A REAL ARTEFACT, BY NAME. Stated here so the gap is
#  a fact the test knows and prints, not a silence. Closing one means
#  witnessing an artefact and deleting the name.
KNOWN_GAP_SET = frozenset()


def _artefacts_of(directory, suffix_tuple):
    """RETURN: list[str], the files under 'directory' the format's own
    suffixes name -- its artefacts, as distinct from the sources kept
    beside them."""
    if not os.path.isdir(directory): return []
    return sorted(name for name in os.listdir(directory)
                  if any(name.endswith(s) for s in suffix_tuple))


#  A FORMAT'S DIRECTORY IS ITS READER MODULE'S NAME -- 'cobertura',
#  'lcov', 'gcov' -- because that is what a reader author opens. The
#  format's own 'name' ('cobertura-xml', 'lcov-tracefile') names the
#  artefact kind and is what the record header carries; the module
#  name is where the reader lives. The two are joined through the
#  format object's class, which knows its module.
def _directory_of(fmt):
    """RETURN: str, the REAL_PARSING_INPUT subdirectory for this format
    -- the tail of its reader module's name."""
    return type(fmt).__module__.rsplit(".", 1)[-1]


def _artefact_suffix_tuple(fmt):
    """
    RETURN: tuple[str], what an artefact of this format is called --
            the format's own 'suffix' where it states one (the base-
            class walk collects by it), else what its reader's own
            'read' is known to look for.
    """
    suffix = getattr(fmt, "suffix", None)
    if suffix:
        return (suffix,) if isinstance(suffix, str) else tuple(suffix)
    #  Readers that keep their own 'read' (D-28: gcov, go, lcov, luacov,
    #  python_coverage) state no 'suffix'; their artefact kinds are
    #  fixed by the format and named here once.
    return {"lcov":            (".info",),
            "gcov":            (".gcov",),
            "go":              (".out",),
            "luacov":          (".out", ".report"),
            "python_coverage": (".json",)}.get(_directory_of(fmt), ())


def _format_db():
    """
    RETURN: dict, directory name -> (CCoverageFormat, suffix tuple,
            tuple of tool names), one entry per DISTINCT FORMAT --
            many tools write one format, and the criterion is per
            format. The registry is the source of truth for both.
    """
    db = {}
    for tool in registered_tuple():
        fmt = framework_of(tool).format
        key = _directory_of(fmt)
        if key not in db:
            db[key] = (fmt, _artefact_suffix_tuple(fmt), [])
        db[key][2].append(tool)
    return {k: (f, s, tuple(sorted(t))) for k, (f, s, t) in db.items()}


def test_every_format():
    """Every registered format has at least one real artefact."""
    pair_list = []
    db = _format_db()
    print("  %d tools registered, writing %d distinct formats"
          % (len(registered_tuple()), len(db)))
    for name, (fmt, suffix_tuple, tool_tuple) in sorted(db.items()):
        directory = os.path.join(REAL, name)
        found     = _artefacts_of(directory, suffix_tuple)
        tools     = ", ".join(tool_tuple)
        if name in KNOWN_GAP_SET:
            print("  gap : %-12s (%s) no real artefact -- tool not at "
                  "hand; witnesses against a constructed fixture"
                  % (name, tools))
            continue
        pair_list.append(
            (bool(found),
             "%-12s (%s): %s" % (name, tools,
                                 ", ".join(found) if found
                                 else "NO REAL ARTEFACT under %s/" % name)))
    _verdict(_check(pair_list),
             "every format outside the named gaps has a real artefact.")


def _absorbs(fmt, name, path):
    """
    RETURN: [0] bool, the format took at least one point from the file.
            [1] str,  what happened, for the report line.

    ONE FILE, BY THE FORMAT'S OWN SINGLE-FILE ROAD. Formats on the base
    walk (D-28) expose 'absorb'; the two that keep their own 'read' --
    'lcov' merges tracefiles, 'gcov' pairs annotations with '.gcda' --
    expose a per-file parser instead, and that is what is asked here.
    Both roads are the format's own; neither is a shortcut this test
    invented.
    """
    if name == "lcov":
        from hwut.engine.coverage.readers.lcov import count_db_of
        with open(path, encoding="utf-8", newline="") as fh:
            count_db = count_db_of(fh.read())
        return bool(count_db), "parsed %d file(s)" % len(count_db)
    if name == "gcov":
        from hwut.engine.coverage.readers.gcov import read_annotated
        with open(path, encoding="utf-8", newline="") as fh:
            source, line_db, _ = read_annotated(fh.read())
        #  THE 'Source:' HEADER MAY BE ABSOLUTE -- gcov writes the path
        #  the compiler saw, on the machine it ran on. That is a fact
        #  about the artefact and is what test-readers.py checks is
        #  made relative; here only the NAME is reported, so the
        #  recording machine's directory never enters an oracle.
        return (source is not None and bool(line_db),
                "annotates %s, %d line(s)"
                % (os.path.basename(source) if source else None,
                   len(line_db)))
    if name == "python_coverage":
        from hwut.auxiliary.remove_tree import remove_tree
        import shutil
        import tempfile
        from hwut.engine.coverage.readers.python_coverage import _json_path
        work_dir = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.dirname(_json_path(work_dir)))
            shutil.copy(path, _json_path(work_dir))
            record = fmt.read(work_dir, work_dir)
        finally:
            remove_tree(work_dir, ignore_errors=True)
        return (record is not None and bool(record.file_db),
                "read %d file(s)" % (len(record.file_db) if record else 0))
    if name in ("go", "luacov"):
        #  ONE ARTEFACT PER RUN: these formats keep their own 'read'
        #  over the artefact where the tool leaves it.
        measure_set = _measures_read(fmt, name, path, record_only=True)
        return (bool(measure_set),
                "read %d file(s)" % len(measure_set) if measure_set
                else "READ NOTHING")
    accumulator = fmt.empty() if hasattr(fmt, "empty") else {}
    fmt.absorb(accumulator, path)
    return bool(accumulator), ("absorbed" if accumulator
                               else "ABSORBED NOTHING")


def _all_files_of(directory):
    """RETURN: list[str], every file directly under 'directory'."""
    if not os.path.isdir(directory): return []
    return sorted(f for f in os.listdir(directory)
                 if os.path.isfile(os.path.join(directory, f)))


def test_no_orphan():
    """
    EVERY FILE UNDER A FORMAT'S DIRECTORY IS EITHER AN ARTEFACT (its
    format's own suffix, opened by 'every_artefact') OR NAMED
    PROVENANCE -- the source a real tool ran to produce an artefact
    beside it. A file that is neither is an ORPHAN: it satisfies
    nobody's suffix, so no test opens it, and it sits indistinguishable
    from provenance while proving nothing about the format it stands
    under. This is the gap 'every_artefact' cannot see by itself --
    that a file was witnessed says nothing about whether it was FILED
    where a reader would ever find it.
    """
    #  PROVENANCE SUFFIXES SEEN IN THIS DIRECTORY TODAY. Not a
    #  universal list of source-file extensions -- new ones are
    #  expected as more formats are witnessed -- but every file that is
    #  not an artefact must end in one of these, or it is unaccounted
    #  for by EITHER category.
    provenance_suffix_tuple = (
        ".v", ".vhdl", ".rb", ".cjs", ".mjs", ".ts", ".cpp", ".c",
        ".cob", ".d", ".f90", ".m", ".adb", ".vala", ".sh", ".py",
        ".go", ".lua", "go.mod")
    pair_list = []
    for name, (fmt, suffix_tuple, _tools) in sorted(_format_db().items()):
        if name in KNOWN_GAP_SET: continue
        directory  = os.path.join(REAL, name)
        artefact   = set(_artefacts_of(directory, suffix_tuple))
        orphan_list = [f for f in _all_files_of(directory)
                       if f not in artefact
                       and not f.endswith(provenance_suffix_tuple)]
        pair_list.append(
            (not orphan_list,
             "%-12s every file is an artefact or named provenance%s"
             % (name, "" if not orphan_list
                     else " -- ORPHAN: %s" % ", ".join(orphan_list))))
    _verdict(_check(pair_list),
             "nothing stands unaccounted for between the two categories.")


def test_every_artefact():
    """Every artefact filed under a format is readable by that format."""
    pair_list = []
    for name, (fmt, suffix_tuple, _tools) in sorted(_format_db().items()):
        directory = os.path.join(REAL, name)
        for artefact in _artefacts_of(directory, suffix_tuple):
            path = os.path.join(directory, artefact)
            try:
                absorbed, note = _absorbs(fmt, name, path)
            except Exception as error:                     # noqa: BLE001
                absorbed = False
                note     = "RAISED %s" % type(error).__name__
            pair_list.append((absorbed, "%-12s %-28s %s"
                                        % (name, artefact, note)))
    _verdict(_check(pair_list),
             "every real artefact is read by the format it is filed under.")


#  THE REFERENCE ARTEFACT per format directory: one real artefact that
#  carries every measure the format states (self_description).
REFERENCE_DB = {
    "cobertura":       "kcov-shell.xml",
    "gcov":            "c-classify.c.gcov",
    "ghdl_psl":        "psl.json",
    "jacoco":          "jacoco.xml",
    "go":              "cover.out",
    "lcov":            "llvm.info",
    "luacov":          "luacov.report.out",
    "python_coverage": "branches-a1.json",
    "simplecov":       ".resultset.json",
    "ucis":            "coverage.ucis.xml",
    "verilator":       "coverage.dat",
}


def _measures_read(fmt, name, path, record_only=False):
    """
    RETURN: tuple[str], sorted, the measures beside the lines that the
            format's own 'read' seats from the one artefact 'path' --
            placed where the tool leaves it, under 'OUT/COVERAGE';
            with 'record_only', the source files the record names
            instead.
    """
    from hwut.auxiliary.remove_tree import remove_tree
    import shutil
    import tempfile
    from hwut.engine.coverage.readers.reader import artifact_directory_of
    work_dir = tempfile.mkdtemp()
    try:
        if name == "python_coverage":
            from hwut.engine.coverage.readers.python_coverage import \
                _json_path
            target = _json_path(work_dir)
        else:
            target = os.path.join(artifact_directory_of(work_dir),
                                  os.path.basename(path))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copy(path, target)
        record = fmt.read(work_dir, work_dir)
    finally:
        remove_tree(work_dir, ignore_errors=True)
    if record is None: return ()
    if record_only: return tuple(sorted(record.file_db))
    return tuple(sorted({measure for entry in record.file_db.values()
                         for measure in (entry.measure_db or {})}))


def test_self_description():
    """The stated measures of each format against its real artefacts."""
    pair_list = []
    for name, (fmt, suffix_tuple, _) in sorted(_format_db().items()):
        stated = tuple(sorted(fmt.measure_tuple))
        if name in KNOWN_GAP_SET:
            print("  gap : %-15s states %s -- no real artefact, UNCHECKED"
                  % (name, list(stated) or "lines only"))
            continue
        reference = REFERENCE_DB.get(name)
        found     = _artefacts_of(os.path.join(REAL, name), suffix_tuple)
        pair_list.append((reference in found,
                          "%-15s reference '%s' stands" % (name, reference)))
        for artefact in found:
            got = _measures_read(fmt, name,
                                 os.path.join(REAL, name, artefact))
            if artefact == reference:
                pair_list.append((got == stated,
                                  "%-15s %-22s = stated %s"
                                  % (name, artefact, list(stated))))
            else:
                pair_list.append((set(got) <= set(stated),
                                  "%-15s %-22s within the stated"
                                  % (name, artefact)))
    _verdict(_check(pair_list),
             "every format reads what it says it can, from a real "
             "artefact.")


if __name__ == "__main__":
    HwutRunner(
        argv       = sys.argv,
        title      = "Scenario coverage of the real parsing input",
        choice_map = {
            "every_format":   test_every_format,
            "every_artefact": test_every_artefact,
            "no_orphan":      test_no_orphan,
            "self_description": test_self_description,
        }).run()
