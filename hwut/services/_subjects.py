"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE SUBJECTS OF A CASE, for the faces that carry or forget its
         records ('hwut.rename', 'hwut.remove').

A case has the subject 'stdout' and one subject per extra output file it
declares ('output: ["stdout", "result.json"]', run O-64). Each subject has
its own nominal, candidate and sidecars:

    GOOD/test-w.sh--a.txt                    stdout
    GOOD/test-w.sh--a.result.json            the file 'result.json'
    TMP/store/test-w.sh--a.result.json.when  its freshness stamp

MEASURED before (2026-12-25, on 2cdd8654): both faces knew 'stdout' alone.
'hwut.rename' left 'GOOD/test-w.sh.result.json' under the old name -- the
report said ok, the gate GO, the next run "no GOOD file"; 'hwut.remove'
left it standing, and the book's row of the file with it.

WHERE THE FILES' NAMES COME FROM. Not from the names in 'GOOD/': the key
cannot tell where a choice ends ('test--a.b.csv' is the file 'b.csv' of
choice 'a', or the file 'csv' of choice 'a.b'). Two records say it without
doubt, and both are asked:

    the book          a row per extra file a run met ('a//result.json')
    the declarations  the '@hwut' block of the application, the 'apps'
                      section of the directory's 'hwut.conf' -- at the
                      root and in EVERY choice

CANDIDATES, NOT CLAIMS: a caller takes of them what lies there. So a file
declared for another choice costs nothing, and a file whose declaration
was edited away is still reached through the book.
NOT REACHED: a file that was accepted, never run, and whose declaration is
gone -- no record names it. 'hwut.sanitize' finds its nominal as an orphan.
______________________________________________________________________________
"""
from pathlib import Path

from ..engine.orchestrator.exploration.reader import read_header, read_conf

#  THE SUBJECT EVERY CASE HAS; every other one is a declared output file.
STDOUT = "stdout"


def _spec_list(application_path_tuple, conf_path, test):
    """
    RETURN: list of TestAppSpec, what declares the application 'test': the
            '@hwut' block of the first of 'application_path_tuple' that
            stands, and the 'apps' section of the 'hwut.conf' at
            'conf_path'. Empty, where neither is read.
    """
    result = []
    for path in application_path_tuple:
        path = Path(path)
        if not path.is_file(): continue
        try:
            spec, _ = read_header(path.read_text(encoding="utf-8"), str(path))
        except (OSError, UnicodeDecodeError):
            spec = None
        if spec is not None: result.append(spec)
        break
    conf_path = Path(conf_path)
    if conf_path.is_file():
        try:
            _, app_db, _ = read_conf(conf_path.read_text(encoding="utf-8"),
                                     str(conf_path))
        except (OSError, UnicodeDecodeError):
            app_db = {}
        if app_db.get(test) is not None: result.append(app_db[test])
    return result


def declared_file_set(application_path_tuple, conf_path, test):
    """
    RETURN: set of str, every extra output file ANY declaration of the
            application 'test' names -- at the root and in every choice.
            Empty, where none is declared or nothing is read.

    'application_path_tuple' names where the application may stand, the
    likeliest first: for a rename the old name, then the new one, since
    the author may have moved the file already.
    """
    result = set()
    for spec in _spec_list(application_path_tuple, conf_path, test):
        for parameters in [spec.root_parameters] \
                          + list(spec.choice_db.values()):
            result.update(getattr(parameters, "output", None) or ())
    result.discard(STDOUT)
    return result


def subject_tuple(bookkeeper, test, choice_tuple, declared_set):
    """
    RETURN: tuple of str, the subjects whose records of the case may lie
            there: 'stdout' first, then every extra output file, sorted --
            those the book holds a row of for one of 'choice_tuple' (the
            case under each name it may bear), and 'declared_set'.
    """
    file_set = set(declared_set)
    for choice in choice_tuple:
        file_set.update(bookkeeper.file_name_tuple(test, choice))
    return (STDOUT,) + tuple(sorted(file_set))
