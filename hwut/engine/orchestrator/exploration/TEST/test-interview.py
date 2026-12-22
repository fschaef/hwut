#! /usr/bin/env python3
#
# @hwut {
#     title:      "hwut 1.0's answer: read for renovate, never by a walk"
#     choices {
#         block      { requirements: ["engine.orchestrator.exploration.interview_read"] }
#         memo       { requirements: ["engine.orchestrator.exploration.untriggered_file_silent"] }
#         procsitter { requirements: ["engine.orchestrator.exploration.interview_read"] }
#         relic      { requirements: ["engine.orchestrator.exploration.info_dat_not_read"] }
#         silence    { requirements: ["engine.orchestrator.exploration.interview_read"] }
#     }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: hwut 1.0'S ANSWER, READ FOR 'hwut.renovate' ONLY (O-66). An hwut
         1.0 test application carries no 'hwut' trigger, because it
         predates the trigger; it answered '--hwut-info'. That option is
         deprecated: no walk asks it, and a file neither carrier speaks
         for is SILENT. The reader stands beside renovate
         ('services/lib/renovate/deprecated_hwut_interview.py').

CHOICES: block, silence, procsitter, memo, relic;

DESCRIPTION:

block       every line 'HwutRunner' emits, read into a specification:
            the title, 'CHOICES:', 'HAPPY:' (zero or more), 'SAME;' and
            'INTERACTIVE;'. A choice-less application emits no
            'CHOICES:' line and yields the single 'None' choice. A line
            the block carries beyond these is passed over in silence.

silence     every way of failing to be a test application yields no
            specification and NO FAULT: an answer that is no block, an
            empty answer, and a runner reporting that the file did not
            answer at all.

The runner is a parameter here: what is under test is the reading of the
answer, not the running of a process. The procsitter call is built
('_procsitter_runner', the 'procsitter' choice); no walk interviews.
______________________________________________________________________________
"""
import os
import sys
import tempfile
import config                                                       # noqa: F401

from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.support.test_writing.python.hwut_runner import HwutRunner
from hwut.services.lib.renovate.deprecated_hwut_interview import (specification_of,
                                                        interview)


def banner(label):
    """RETURN: None. Section heading."""
    print()
    print("--- %s ---" % label)


def show(spec):
    """RETURN: None. Prints what an interview yielded."""
    if spec is None:
        print("not a test application")
        return
    print("title '%s'" % spec.title)
    stated = ["%s=%r" % (name, getattr(spec.root_parameters, name))
              for name in spec.root_parameters.__dataclass_fields__
              if getattr(spec.root_parameters, name) is not None]
    print("root: %s" % ("  ".join(stated) if stated else "(nothing)"))
    print("choices: %s"
          % ", ".join("-" if c is None else c
                      for c in sorted(spec.choice_db,
                                      key=lambda c: (c is None, c or ""))))


def test_block():
    """RETURN: None. Every line the info block carries."""
    banner("a full block")
    show(specification_of("My Title;\n"
                          "CHOICES: alpha, beta;\n"
                          "HAPPY: [0-9]+;\n"
                          "HAPPY: 0x[0-9a-f]+;\n"
                          "SAME;\n"
                          "INTERACTIVE;\n", "otto-von-bismarck.bas"))

    banner("a choice-less application")
    show(specification_of("Solitary;\nINTERACTIVE;\n", "old.sh"))

    banner("the least a block can be")
    show(specification_of("Bare;\n", "old.sh"))

    banner("a line beyond the block is passed over in silence")
    show(specification_of("My Title;\n"
                          "CHOICES: one;\n"
                          "FUTURE-KEYWORD: whatever;\n"
                          "warning: deprecated flag\n"
                          "INTERACTIVE;\n", "old.bas"))


def test_silence():
    """RETURN: None. Failing to be a test application is not a fault."""
    banner("an answer that is no block")
    show(specification_of("bash: --hwut-info: unknown option\n", "x.sh"))

    banner("an empty answer")
    show(specification_of("", "x.sh"))

    banner("keywords but no title")
    show(specification_of("CHOICES: one, two;\nSAME;\n", "x.sh"))


def test_procsitter():
    """RETURN: None. THE REAL CALL, under the real procsitter: an hwut
    1.0 application answers and is read; a file that answers nothing
    is not a test application; a file that HANGS is capped and is not
    one either -- and none of the three is a fault.

    THE CAP IS NOT TIMED HERE. That it bites is what matters; how long
    it took is the machine's, and a GOOD holding it would be a lie.
    """
    import stat
    directory = tempfile.mkdtemp()
    try:
        def put(name, text, executable_f=True):
            path = os.path.join(directory, name)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)
            if executable_f:
                os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC
                                                     | stat.S_IXGRP
                                                     | stat.S_IXOTH)

        put("old-app.py",
            "#! /usr/bin/env python3\n"
            "import sys\n"
            "if '--hwut-info' in sys.argv:\n"
            "    print('An hwut 1.0 application;')\n"
            "    print('CHOICES: alpha, beta;')\n"
            "    sys.exit(0)\n"
            "print('ran')\n")
        put("mute.py",
            "#! /usr/bin/env python3\n"
            "import sys\n"
            "sys.exit(0)\n")
        put("angry.py",
            "#! /usr/bin/env python3\n"
            "import sys\n"
            "sys.exit(3)\n")
        put("notes.txt", "not a program at all\n", executable_f=False)

        for name in ("old-app.py", "mute.py", "angry.py", "notes.txt"):
            spec = interview(directory, name)
            if spec is None:
                print("%-12s -> not a test application" % name)
            else:
                print("%-12s -> '%s'  choices: %s"
                      % (name, spec.title,
                         ", ".join(sorted(k for k in spec.choice_db
                                          if k is not None)) or "none"))
    finally:
        remove_tree(directory, ignore_errors=True)


def test_memo():
    """RETURN: None. THE INTERVIEW IS NO CARRIER (X-SILENT, O-66): a
    walk asks NOTHING, whatever a file would have answered, and a file
    no carrier speaks for is SILENT -- named once by the run, no
    application and no fault. The reader lives on beside 'hwut.renovate',
    and there X-INTERVIEW's memo still holds: the second round asks
    nothing, a changed file is asked again."""
    import stat, time
    from hwut.engine.orchestrator.exploration import explorer, finder
    from hwut.services.lib.renovate import deprecated_hwut_interview as hwut_info_interview
    directory = tempfile.mkdtemp()
    try:
        def put(name, text, executable_f=True):
            path = os.path.join(directory, name)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)
            if executable_f:
                os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
            return path
        app = put("old-app.py", "#! /usr/bin/env python3\nimport sys\n"
                  "if '--hwut-info' in sys.argv:\n"
                  "    print('An hwut 1.0 application;'); print('CHOICES: a, b;')\n")
        put("helper.py", "print('a helper, not a test')\n", executable_f=False)
        put("notes.log", "just a log\n", executable_f=False)
        put("script.sh", "#! /bin/sh\necho nothing\n")
        asked = []
        real = hwut_info_interview._procsitter_runner
        def counting(path, caps):
            asked.append(os.path.basename(path)); return real(path, caps)
        hwut_info_interview._procsitter_runner = counting
        try:
            asked.clear()
            result = explorer.explore(directory)
            print("  a plain walk: asked %s" % sorted(asked))
            print("  ... and the files are SILENT: %s"
                  % list(result.app_set.silent_tuple))
            def ask_all():
                for name in sorted(os.listdir(directory)):
                    if os.path.isfile(os.path.join(directory, name)):
                        interview(directory, name)
            for round_n in (1, 2):
                asked.clear()
                ask_all()
                print("  round %i of the reader: asked %s"
                      % (round_n, sorted(asked)))
            print("  memo file stands under TMP/: %s"
                  % os.path.isfile(hwut_info_interview.memo_path(directory)))
            print("  ... and not beside the tests: %s"
                  % (not os.path.exists(os.path.join(
                         directory, hwut_info_interview.MEMO_FILE_NAME))))
            time.sleep(1.1)
            with open(app, "a") as handle: handle.write("# changed\n")
            asked.clear()
            ask_all()
            print("  after a change to old-app.py: asked %s" % sorted(asked))
            print("  TMP/ is never walked into: %s"
                  % ("TMP" in getattr(finder, "REFUSED_NAME_GLOB_TUPLE", ())
                     or not any(n.startswith("TMP") for n in
                                finder.candidate_list(directory)[0])))
        finally:
            hwut_info_interview._procsitter_runner = real
    finally:
        remove_tree(directory, ignore_errors=True)


def test_relic():
    """RETURN: None. X-INFO-DAT: 'hwut-info.dat' is hwut 1.0's and is
    NOT READ. The directory's title is 'title' in its 'hwut.conf';
    'hwut.renovate' (todo-1) carries a relic's first line there. A
    directory holding only the relic states no title."""
    from hwut.services.report import directory_title
    from hwut.engine.orchestrator.exploration import reader
    directory = tempfile.mkdtemp()
    try:
        def put(name, text):
            with open(os.path.join(directory, name), "w",
                      encoding="utf-8") as handle: handle.write(text)
        print("  a relic alone:")
        put("hwut-info.dat", "The Old Title\n-------------\nand notes\n")
        print("    title: %r" % directory_title(directory))
        print("  'title' in 'hwut.conf' -- what renovate writes:")
        put("hwut.conf", 'hwut {\n    title: "The Comparison Engine"\n}\n')
        print("    title: %r" % directory_title(directory))
        print("  a conf without a title:")
        put("hwut.conf", 'hwut {\n}\n')
        print("    title: %r" % directory_title(directory))
        print("  the key is validated like any other:")
        spec, _, fault_list = reader.read_conf(
            'hwut {\n    title: 17\n}\n', "hwut.conf")
        for fault in fault_list: print("    %s" % fault)
    finally:
        remove_tree(directory, ignore_errors=True)


if __name__ == "__main__":
    HwutRunner(sys.argv,
               "The interview: hwut 1.0 answers, and is read;", {
        "block":      test_block,
        "memo":       test_memo,
        "relic":      test_relic,
        "silence":    test_silence,
        "procsitter": test_procsitter,
    }).run()
