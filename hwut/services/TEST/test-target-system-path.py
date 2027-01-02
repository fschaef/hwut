#! /usr/bin/env python3
# @hwut {
#     title: "A word in the system's own spelling is read as a path"
#     requirements: [ "services.word_in_the_systems_spelling_is_a_path" ]
# }
# ---------------------------------------------------------------------------
# MEASURED before (2027-01-02, windows-latest): 'hwut.sanitize.apply' handed
# 'hwut.move' a word spelt with '\'. '_target.path_f' asked for '/' alone:
# the word was a bare test name in '.', nothing was moved, and the line of
# the move said '[DONE]' ('test-sanitize-scenarios.sh catalogue', s13).
#
# The page says the other system's separator to '_target' ('SEP') and asks
# the two functions every face reads its words with.
# ---------------------------------------------------------------------------
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__),
                                                "..", "..", "..")))
from hwut.services import _target   # noqa: E402

ok_f = True
for separator, word in (("/",  "old/TEST/test-far.sh"),
                        ("\\", "old\\TEST\\test-far.sh"),
                        ("\\", "old/TEST\\test-far.sh"),
                        ("\\", "test-far.sh"),
                        ("/",  "test-far.sh")):
    _target.SEP = separator
    path_f = _target.path_f(word)
    where, name_list = _target.split_words([word], ".")
    print("separator %r, word %r" % (separator, word))
    print("    a path: %s; directory %r, test %r"
          % ("yes" if path_f else "no", where.replace(os.sep, "/"),
             name_list[0]))
    wanted_f = "TEST" in word
    ok_f = ok_f and path_f == wanted_f and name_list[0] == "test-far.sh" \
           and where.replace(os.sep, "/") == ("old/TEST" if wanted_f else ".")
_target.SEP = os.sep
print("%s: a word is a path in the system's spelling and in hwut's."
      % ("SUCCESS" if ok_f else "FAILURE"))
print("<hwut-end>")
