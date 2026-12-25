#! /usr/bin/env python3
#
# @hwut {
#     title:    "The revision a face works on: 'get_data' asked, failing closed"
#     choices {
#         read      { requirements: ["auxiliary.revision_from_get_data"] }
#         refused   { requirements: ["auxiliary.revision_fails_closed"] }
#         changes   { requirements: ["auxiliary.local_changes_detected",
#                                 "auxiliary.own_records_by_exact_place"] }
#         fixture   { requirements: ["test_writing_support.python.fixture_root"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'auxiliary/revision.obtain' (intend/53 V-4, V-5, V-19; exploration
         RATIONALE R-108, R-109).
         MEASURED before (2388850): no root carried 'get_data'; the key
         was unknown ("VOCABULARY: unknown key"), and no face could say
         which revision a verdict was measured on.

CHOICES:

read      a fixed value and a '$( ... )' command, run beside 'HWUT_ROOT/'.
refused   no 'get_data', a key missing, a command exiting non-zero, a
          revision that cannot name a file: each refused, by name.
changes   'local_changes_detect' printing lines: '+changes' -- except
          for lines naming hwut's own records, each by its exact place
          ('BOOK/book.csv', 'BOOK/hwut-verdicts.csv', 'GOOD/book.csv', the
          roster), which never count. Anything else below a 'BOOK/' does.
fixture   the one helper a test's fixture root is written through (V-20):
          the block entered into the first 'hwut {', a copied one
          replaced, a text without 'hwut {' left as it stands.
______________________________________________________________________________
"""
import os
import sys
import tempfile

import config                                            # noqa: F401

from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.auxiliary                          import revision
from hwut.support.test_writing.python      import fixture_root


def _tree(conf_text):
    """RETURN: str, a fresh tree: 'HWUT_ROOT/setup.conf' holding
    'conf_text' and an empty 'a/TEST' to ask from."""
    root = tempfile.mkdtemp(prefix="hwut-revision-")
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    os.makedirs(os.path.join(root, "a", "TEST"))
    with open(os.path.join(root, "HWUT_ROOT", "setup.conf"), "w") as fh:
        fh.write(conf_text)
    return root


def _get_data(revision_value, detect_value, hint="commit"):
    """RETURN: str, a root conf whose 'get_data' states the three values."""
    return ('hwut {\n    get_data { revision: "%s"\n'
            '               local_changes_detect: "%s"\n'
            '               local_changes_hint: "%s" }\n}\n'
            % (revision_value, detect_value, hint))


def _ask(label, conf_text):
    """RETURN: None. What 'obtain' answers for a tree holding 'conf_text'
    -- the revision named, the changed lines, the hint; or the refusal."""
    root = _tree(conf_text)
    try:
        print("## %s" % label)
        try:
            answer = revision.obtain(root)
            print("    revision   %s" % answer.name())
            for line in answer.changed_tuple:
                print("    changed    %s" % line)
            print("    hint       %s" % answer.hint)
        except revision.RevisionRefused as error:
            for line in str(error).splitlines():
                print("    %s" % line)
    finally:
        remove_tree(root)


def read():
    _ask("fixed", _get_data("r17", ""))
    _ask("command", _get_data("$(echo 4711)", "$(true)", "submit"))
    _ask("command runs beside HWUT_ROOT/",
         _get_data("$(ls -d HWUT_ROOT)", ""))


def refused():
    _ask("no get_data", "hwut {\n}\n")
    _ask("a key missing", 'hwut {\n    get_data { revision: "x" }\n}\n')
    _ask("an unknown key", _get_data("x", "").replace(
         "local_changes_hint", "local_changes_hint: \"y\"\n               author"))
    _ask("exit non-zero", _get_data("$(sh -c 'echo broken >&2; exit 3')", ""))
    #  NO SHELL BETWEEN (intend/59 N-2, N-4). MEASURED before (72e6eaf):
    #  'bash -c' ran the line; on Windows that was the WSL placeholder.
    _ask("shell syntax", _get_data("$(git describe | cut -c1-8)", ""))
    _ask("no program found", _get_data("$(hwut-no-such-program HEAD)", ""))
    _ask("two lines", _get_data("$(printf 'a\\nb')", ""))
    _ask("a slash", _get_data("feature/x", ""))
    _ask("detect fails", _get_data("x", "$(false)"))


def changes():
    _ask("a modified file and an untracked one",
         _get_data("x", "$(printf ' M src/a.c\\n?? new.c\\n')"))
    _ask("only hwut's own records",
         _get_data("x", "$(printf ' M a/TEST/BOOK/book.csv\\n"
                        "?? a/TEST/BOOK/hwut-verdicts.csv\\n"
                        " M a/TEST/GOOD/book.csv\\n"
                        " M HWUT_ROOT/directories.txt\\n')"))
    #  EACH BY ITS EXACT PLACE (intend/76 FS-1): what else stands below a
    #  'BOOK/' is a file like any other, and so is a 'BOOK/' named whole.
    _ask("below a 'BOOK/', and not hwut's",
         _get_data("x", "$(printf '?? lib/BOOK/m.py\\n?? a/TEST/BOOK/x.csv\\n"
                        "?? b/TEST/BOOK/\\n M a/TEST/BOOK/book.csv\\n')"))


def fixture():
    for label, text in (("empty block",      "hwut {\n}\n"),
                        ("one line",         "hwut { }\n"),
                        ("a key standing",   "#  c\nhwut {\n    title: \"t\"\n}\n"),
                        ("a copied get_data", _get_data("$(git rev-parse HEAD)",
                                                        "$(git status)")),
                        ("no hwut block",    "nothing = 1\n")):
        print("## %s" % label)
        for line in fixture_root.text_of(text).splitlines():
            print("    %s" % line)


if __name__ == "__main__":
    {"read":    read,
     "refused": refused,
     "changes": changes,
     "fixture": fixture}[sys.argv[1]]()
    print("<hwut-end>")
