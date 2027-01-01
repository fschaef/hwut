#! /usr/bin/env python3
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:    "A failed build says what the compiler said: the hint, the log, play"
#     choices {
#         run  { requirements: ["engine.operations.build_log"] }
#         play { requirements: ["engine.operations.build_log"] }
#         ok   { requirements: ["engine.operations.build_log"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*"] }
# }
#
# PURPOSE: operations RATIONALE O-38 (B-49, 2026-12-12). A C test built by
# 'make', a typo in its source ('b.nod' for 'b.node').
#
# MEASURED BEFORE (b1a59b7 + bundle 48): the run said 'no-build [FAIL]'
# alone; 'hwut.play' the first of six stderr lines; the compiler's
# "has no member named 'nod'" stood in no file of the tree.
#
# CHOICES: run, play, ok;
#
# run   'hwut.run': the build's hint names the compiler's error line and
#       'TMP/build-test-list.c.log'; the log holds the command, its end,
#       and the error.
# play  'hwut.play': 'build said: <the error line> (TMP/build-...log)'.
# ok    the typo mended: the build passes, the case runs; the log stands,
#       the build's own (no error in it).
import os
import re
import stat
import subprocess
import sys
import tempfile
import config                                                     # noqa F401
from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.support.test_writing.python import fixture_root   # noqa: E402

SOURCE = ('/* @hwut { title: "t", choices: [ "add" ], build { framework: '
          '"make", target: "test-list.exe" } } */\n#include <stdio.h>\n'
          'struct item { int node; };\n'
          'int main(int c, char** v) { struct item b; b.%s = 1; '
          'printf("x\\n<hwut-end>\\n"); return 0; }\n')



def _removed(directory):
    """
    RETURN: None. 'directory' and all below it removed -- a book hwut
            made read-only (B-24) first made writable: Windows removes
            no read-only file (MEASURED 2026-12-17, windows-latest:
            'WinError 5' on 'BOOK/book.csv').
    """
    for base, _, file_list in os.walk(directory):
        for name in file_list:
            os.chmod(os.path.join(base, name), stat.S_IRUSR | stat.S_IWUSR)
    remove_tree(directory)

def tree(member):
    """RETURN: str, a tree's root; x/TEST/test-list.c setting 'member',
    its Makefile, its GOOD."""
    root = tempfile.mkdtemp(prefix="hwut_build_log_")
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    with fixture_root.opened(os.path.join(root, "HWUT_ROOT", "setup.conf")) as fh:
        fh.write("hwut { }\n")
    test_dir = os.path.join(root, "x", "TEST")
    os.makedirs(os.path.join(test_dir, "GOOD"))
    with open(os.path.join(test_dir, "test-list.c"), "w") as fh:
        fh.write(SOURCE % member)
    with open(os.path.join(test_dir, "Makefile"), "w") as fh:
        fh.write("test-list.exe: test-list.c\n\tgcc -o $@ $<\n")
    with open(os.path.join(test_dir, "GOOD", "test-list.c--add.txt"),
              "w") as fh:
        fh.write("x\n<hwut-end>\n")
    return root


def masked(line):
    """RETURN: str, 'line' without the machine's facts: the compiler's
    quotes and column, seconds, run-line columns."""
    line = line.replace("‘", "'").replace("’", "'")
    line = re.sub(r"\s+\|\|\d+$", "", line)
    line = re.sub(r"[0-9.]+ \[sec\].*$", "<t>", line)
    #  THE COMPILER'S WORDS ARE GCC'S, NOT THE BEHAVIOUR UNDER TEST: they
    #  differ between versions. That the error line is named, and where,
    #  is hwut's.
    line = re.sub(r"(test-list\.c:\d+):\d+: error: .*?( \(TMP/[^)]*\)\)?)?$",
                  r"\1:<col>: error: <the compiler's words>\2", line)
    return line.rstrip()


def face(root, module, *argument_list):
    """RETURN: str, the face's output; its exit printed."""
    done = subprocess.run([sys.executable, "-m", "hwut.services._launch",
                           module, *argument_list],
                          cwd=os.path.join(root, "x", "TEST"),
                          env=dict(os.environ, PYTHONPATH=os.path.dirname(
                              config.HWUT_DIRECTORY)),
                          capture_output=True, text=True, timeout=180)
    print("$ %s %s   [exit %i]" % (module.rsplit(".", 1)[-1],
                                   " ".join(argument_list), done.returncode))
    return done.stdout + done.stderr


def log(root):
    """RETURN: None. The build log's lines that say what happened."""
    path = os.path.join(root, "x", "TEST", "TMP", "build-test-list.c.log")
    if not os.path.exists(path):
        print("    TMP/build-test-list.c.log: (none)")
        return
    for line in open(path, encoding="utf-8"):
        #  THE LINE THAT NAMES A PLACE, 'error:' -- not a compiler's count
        #  of its errors (clang, which is 'gcc' on macOS: "1 error
        #  generated."; measured 2027-01-01).
        if line.startswith(("$", "#")) or "error:" in line:
            print("    log| %s" % masked(line))


CHOICE = sys.argv[1]
ROOT = tree("node" if CHOICE == "ok" else "nod")
try:
    if CHOICE in ("run", "ok"):
        text = face(ROOT, "hwut.services.run", "--plain")
        for line in text.splitlines():
            if re.match(r"(END |SKIP |RESULTS)|\s+build\[", line):
                print("    %s" % masked(line))
        log(ROOT)
    elif CHOICE == "play":
        text = face(ROOT, "hwut.services.lib.run.play", "test-list.c", "add")
        for line in text.splitlines():
            if line.startswith(("FAULT", "  build said")):
                print("    %s" % masked(line))
finally:
    _removed(ROOT)
print("SUCCESS: a failed build names the compiler's line and keeps the log.")
print("<hwut-end>")
