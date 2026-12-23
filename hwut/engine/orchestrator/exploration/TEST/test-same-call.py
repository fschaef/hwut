#! /usr/bin/env python3
#
# @hwut {
#     title:        "Two choices with the same 'execute' are refused"
#     requirements: ["engine.orchestrator.exploration.execute_stated"]
#     choices:      ["pasted", "blanks", "apart", "root", "stands"]
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A CALL COPIED, AND NEVER LOOKED AT AGAIN (R-112): a choice that
         makes another one's call runs, is accepted, stays green -- and
         tests what the other one tests. Refused where it is read.

CHOICES:

pasted   the same call in two choices, in three; two pairs in one test;
         '%' in it; filled by HWUCON from 'given'.
blanks   calls apart in whitespace alone, beside '$(' and ')' too.
apart    choices apart in caps or tolerance, one call: refused.
root     an 'execute' at the root over two choices, in a header, under
         'apps' and from 'app_defaults': one call for each, refused; one
         choice of its own beside one that inherits: it stands.
stands   calls that differ; choices without 'execute'; one choice; none.
______________________________________________________________________________
"""
import os
import sys
import tempfile

import config                                            # noqa: F401

from hwut.auxiliary.remove_tree import remove_tree
from hwut.engine.orchestrator.exploration.explorer import explore


def shown(label, header, conf=None, name="test-a.sh"):
    """RETURN: None. A directory with the one file 'name' -- '@hwut {
    <header> }' in it, none where 'header' is None -- and the 'hwut.conf'
    'conf', explored: its faults, or the call of every choice."""
    print("## %s" % label)
    directory = tempfile.mkdtemp(prefix="hwut_same_call_")
    try:
        with open(os.path.join(directory, name), "w") as handle:
            if header is None: handle.write("data\n")
            else: handle.write('@hwut { title: "T"\n%s }\n' % header)
        if conf is not None:
            with open(os.path.join(directory, "hwut.conf"), "w") as handle:
                handle.write(conf)
        result = explore(directory)
    finally:
        remove_tree(directory, ignore_errors=True)
    for fault in result.fault_list: print("    %s" % fault)
    for app in result.app_set:
        for choice, parameters in app.choice_db.items():
            print("    %s: %r" % (choice, parameters.execute))


def pasted():
    shown("twice", '    choices { fast { execute: "$( ./x --mode fast )" }\n'
                   '              slow { execute: "$( ./x --mode fast )" } }')
    shown("three times", '    choices { a { execute: "$( ./x 1 )" }\n'
                         '              b { execute: "$( ./x 1 )" }\n'
                         '              c { execute: "$( ./x 1 )" } }')
    shown("two pairs", '    choices { a { execute: "$( ./x 1 )" }\n'
                       '              b { execute: "$( ./x 2 )" }\n'
                       '              c { execute: "$( ./x 1 )" }\n'
                       '              d { execute: "$( ./x 2 )" } }')
    shown("'%' shown as the stem, the shared part in 'given'",
          '    build { framework: "make", target: "%.exe" }\n'
          '    given { run: $"./{build.target} --quiet" }\n'
          '    choices { fast { execute: $"$( {run} --mode fast )" }\n'
          '              slow { execute: $"$( {run} --mode fast )" } }')


def blanks():
    shown("apart in blanks alone",
          '    choices { a { execute: "$( ./x  --mode   slow )" }\n'
          '              b { execute: "$(./x --mode slow)" } }')
    shown("inside a quoted word",
          """    choices { a { execute: "$( ./x 'a  b' )" }\n"""
          """              b { execute: "$( ./x 'a b' )" } }""")


def apart():
    shown("apart in the tolerance alone",
          '    choices { a { execute: "$( ./x )" }\n'
          '              b { execute: "$( ./x )"\n'
          '                  tolerance { whitespace: false } } }')
    shown("apart in the caps alone",
          '    choices { a { execute: "$( ./x )" }\n'
          '              b { execute: "$( ./x )"\n'
          '                  caps { platform { local { timeout_sec: 5 } } } } }')


def root():
    shown("in a header", '    execute: "$( ./x )"\n'
                         '    choices: ["a", "b", "c"]')
    shown("under 'apps'", None,
          'hwut { apps { "a.txt" { title: "T"\n'
          '                        execute: "$( cat a.txt )"\n'
          '                        choices: ["a", "b"] } } }\n', "a.txt")
    shown("from 'app_defaults'", '    choices: ["a", "b"]',
          'hwut { app_defaults { execute: "$( ./x )" } }\n')
    shown("one choice states its own", '    execute: "$( ./x )"\n'
          '    choices { a { }\n'
          '              b { execute: "$( ./x --own )" } }')


def stands():
    shown("calls that differ",
          '    choices { fast { execute: "$( ./x --mode fast )" }\n'
          '              slow { execute: "$( ./x --mode slow )" } }')
    shown("no 'execute'", '    choices: ["a", "b"]')
    shown("one choice", '    execute: "$( ./x )"\n    choices: ["a"]')
    shown("no choice",  '    execute: "$( ./x )"')


if __name__ == "__main__":
    {"pasted": pasted, "blanks": blanks, "apart": apart, "root": root,
     "stands": stands}[sys.argv[1]]()
    print("<hwut-end>")
