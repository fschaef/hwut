#! /usr/bin/env python3
#
# @hwut {
#     title:      "'hwut.merge' at a terminal: the merge door (E-88, E-167)"
#     requirements:   ["services.accept.merge_at_terminal"]
#     choices {
#         ask_no   { }
#         ask_quit { }
#         ask_save { }
#         cancel   { }
#         done     { }
#         realign  { }
#         short    { }
#         unbuilt  { requirements: ["services.accept.standing_left_alone"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

WHERE A NOMINAL STANDS AND THE CANDIDATE DIFFERS, the merge is
'hwut.merge's alone (E-167): at a terminal it hands the key to the merge
engine. Until 2026-10-23 'hwut.accept' opened the same door itself; the
door moved, these sessions with it. MEASURED (E-88): the call passed
'write' where the adapter belongs -- every merge through the door died
in a TypeError, and no suite reached the door.

The terminal is stood in for: the face's 'adapter_for' returns the keyed
display with its keys scripted, and the face is told it sits at a
terminal. Everything else is the real face on a real tree.

    done     'A' takes the whole subject, 'S' saves unasked: GOOD is
             written, the report says 'blessed' (E-89: no separate commit)
    cancel   'A', then 'Q' (or Ctrl-C): NOTHING is written, and the
             report says the screen was left -- not that there was none
    ask_save 'A', 's', 'y': asked, answered yes -- as 'done'
    ask_quit 'A', 'q', 'y': asked, answered yes -- as 'cancel'
    ask_no   'A', 'q' answered no, 's' answered no: the session goes on,
             and what ends it is the 'S' that follows
    short    'S' with nothing taken: GOOD stands as it stood, OUT differs
             from it, and THE BOOK SAYS SO -- the entry follows a check of
             OUT against the nominal, not the key (r-11c). THE REPORT SAYS
             SO TOO: 'saved [FAIL]', exit FAULT, not 'blessed' (f-8)
    realign  a take, 'g' (realign), then 'S': a SECOND round of the
             session -- MEASURED (E-90) to die in 'hwut.accept' comparing
             the round against a bound it never stated
    unbuilt  'hwut.accept' on the same key: it opens no session (E-167);
             'merge required', and the way out, '=> hwut.merge'
______________________________________________________________________________
"""
import io
import os
import sys
import tempfile
import subprocess
import contextlib

from   config import HwutRunner                                  # noqa F401,E402
from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.auxiliary import terminal                 # noqa E402
from hwut.services import accept                                # noqa: E402
from hwut.services.lib.accept import engine                     # noqa: E402
from hwut.services.lib.accept import interactive                # noqa: E402
from hwut.services.lib.viewers.keyed.driver import KeyedDisplay  # noqa: E402
from hwut.services.lib.viewers.keyed.act import E_Act           # noqa: E402
from hwut.support.test_writing.python import fixture_root   # noqa: E402

os.environ["HOME"] = tempfile.mkdtemp(prefix="hwut-home-")


def tree():
    """RETURN: str, a tree whose one test has a nominal ('value old')
               and a differing candidate ('value new')."""
    root = tempfile.mkdtemp(prefix="hwut-door-")
    directory = os.path.join(root, "suite", "TEST")
    os.makedirs(directory)
    os.makedirs(os.path.join(root, "HWUT_ROOT"), exist_ok=True)
    with fixture_root.opened(os.path.join(root, "HWUT_ROOT/setup.conf")) as fh:
        fh.write("hwut {\n}\n")
    app = os.path.join(directory, "test-v.sh")
    def write_app(word):
        with open(app, "w") as fh:
            fh.write('#!/bin/bash\n# @hwut { title: "V" }\n'
                     'echo "value %s"\necho "<hwut-end>"\n' % word)
        os.chmod(app, 0o755)
    face = lambda *a: subprocess.run([sys.executable, "-m"] + list(a),
                                     cwd=root, capture_output=True, text=True)
    write_app("old")
    #  THE FIRST RECORDING IS PLAY'S (services E-165): accept runs nothing.
    face("hwut.services.lib.run.play", "--all", "--plain",
         "--directory=suite/TEST")
    face("hwut.services.accept", "--directory=suite/TEST", "--force")
    write_app("new")
    face("hwut.services.run", "--directory=suite", "--silent")
    return root


class _Tty:
    """A stream that answers 'isatty' with True, and is the stream it
    wraps in every other respect."""
    def __init__(self, stream): self._stream = stream
    def isatty(self):           return True
    def __getattr__(self, name): return getattr(self._stream, name)


def door(act_list):
    """RETURN: None. 'hwut.accept' on the tree, at a stood-in terminal
               answering with 'act_list' (None: no session can be built)."""
    root  = tree()
    good  = os.path.join(root, "suite", "TEST", "GOOD", "test-v.sh.txt")
    print("  GOOD before : %s" % open(good).read().splitlines()[0])
    real_adapter_for = engine.adapter_for
    real_stdin, real_stderr = sys.stdin, sys.stderr
    def scripted(**_):
        if act_list is None: raise RuntimeError("no terminal to stand in for")
        return KeyedDisplay(act_script=list(act_list), color_f=False)
    engine.adapter_for = scripted
    #  ON WINDOWS hwut asks the console itself whether a stream is a
    #  terminal ('GetConsoleMode' of its handle): the stood-in terminal
    #  answers there too (MEASURED 2027-01-01: "'hwut.merge' would ask,
    #  and no terminal is here to answer", seven cases).
    real_console_f = terminal._console_f
    terminal._console_f = lambda file_descriptor: True
    line_list = []
    here = os.getcwd()
    try:
        os.chdir(root)
        if act_list is None:
            code = accept.main(["--directory=suite/TEST"],
                               write=line_list.append)
        else:
            #  'hwut.merge' says everything on stderr; its lines are
            #  collected as accept's were.
            captured = io.StringIO()
            sys.stdin, sys.stderr = _Tty(real_stdin), _Tty(captured)
            code = interactive.main(["--directory=suite/TEST", "--all"])
            line_list = captured.getvalue().splitlines()
    finally:
        os.chdir(here)
        engine.adapter_for = real_adapter_for
        terminal._console_f = real_console_f
        sys.stdin, sys.stderr = real_stdin, real_stderr
    print("  exit        : %s" % code.name)
    print("  GOOD after  : %s" % open(good).read().splitlines()[0])
    #  THE VERDICT, as the bookkeeper answers it -- from the revision's
    #  record since intend/53 (B-35), never by a column's position.
    from hwut.engine.bookkeeper.api import Bookkeeper
    entry = Bookkeeper(os.path.dirname(os.path.dirname(good))) \
            .result("test-v.sh", None)
    if entry is not None and entry.get("verdict") is not None:
        print("  book        : %s / %s" % (entry["verdict"].value,
                                         entry.get("report")))
    if code.name == "REFUSED":
        #  NO CHOICE EXPECTS A REFUSAL: what was said is the reason, whole
        #  (seven cases red on Windows, their reason filtered away).
        for line in line_list: print("  ! %s" % line)
    for line in line_list:
        if line.startswith(("    ", "The screen", "'<enter>'", "A nominal",
                            "ACCEPTED", "first blessing", "NOTE")):
            print("  | %s" % line)
    remove_tree(root, ignore_errors=True)


if __name__ == "__main__":
    try:
        HwutRunner(
            argv       = sys.argv,
            title      = "'hwut.merge' at a terminal: the merge door (E-88, E-167)",
            choice_map = {
                "done":    lambda: door([E_Act.TAKE_ALL, E_Act.DONE]),
                "cancel":  lambda: door([E_Act.TAKE_ALL, E_Act.CANCEL]),
                "realign": lambda: door([E_Act.TAKE_ALL, E_Act.REALIGN,
                                         E_Act.DONE]),
                "ask_save": lambda: door([E_Act.TAKE_ALL, E_Act.ASK_SAVE,
                                          E_Act.YES]),
                "ask_quit": lambda: door([E_Act.TAKE_ALL, E_Act.ASK_QUIT,
                                          E_Act.YES]),
                "ask_no":   lambda: door([E_Act.TAKE_ALL, E_Act.ASK_QUIT,
                                          E_Act.NO, E_Act.ASK_SAVE,
                                          E_Act.MOVE_DOWN, E_Act.DONE]),
                "short":    lambda: door([E_Act.DONE]),
                "unbuilt": lambda: door(None),
            }).run()
    finally:
        remove_tree(os.environ["HOME"], ignore_errors=True)
