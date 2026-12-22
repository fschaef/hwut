#! /usr/bin/env python3
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:    "stdout is UTF-8 by rule: a foreign byte is marked, never recorded, the case fails"
#     choices {
#         play { requirements: ["services.play.not_utf8"] }
#         run  { requirements: ["services.play.not_utf8"] }
#         fffd { requirements: ["services.play.not_utf8"] }
#         file { requirements: ["services.play.file_bytes"] }
#         locale { requirements: ["services.utf8_streams"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*"] }
# }
#
# PURPOSE: B-12 of the book writers' report, ruled 2026-12-08 ("Bei der
# Ausgabe UTF-8 vorschreiben ... also verbieten und markieren"); run
# RATIONALE O-60.
#
# 'locale' (intend/59 o-7, ruled 2026-12-18: "text is constrained to
# utf8"; services E-256): stdout's encoding set to cp1252, as a Windows
# pipe without UTF-8 mode has it; a test printing ESC and U+2500.
# MEASURED BEFORE (261c812 + bundle 71): UnicodeEncodeError, the face
# ended.
#
# MEASURED BEFORE (07afff0 + bundle 46): 'printf "a\377b"' was RECORDED
# with the byte stored as U+FFFD; '\376' and '\200' read the same and
# passed against it.
#
# CHOICES: play, run, fffd, file, locale;
#
# play  'hwut.play' of a test printing 'a\377b': the byte shown
#       '␛xff' where it stands (intend/62, run O-72); NOT RECORDED, the count, the line, the
#       column and the value named, the remedy; no candidate stored.
# run   'hwut.run' of the same test, its GOOD the plain text: the case
#       'not-utf8 [FAIL]', never compared, never booked as passed.
# fffd  a real U+FFFD the program prints is UTF-8: recorded as ever.
# file  a FILE subject ('output') that is not UTF-8 is its bytes (B-12
#       extra files, ruled (a) 2026-12-12; run O-61): recorded, accepted
#       and stored byte for byte, '\r\n' and NUL included; compared byte
#       for byte -- one byte changed fails; 'hwut.report.details' marks
#       the foreign bytes and names the first difference. A file whose
#       extension the bank of formats does not know is bytes WHATEVER
#       IT HOLDS (run O-62, O-64): 'data.dat' in UTF-8 keeps its '\r\n',
#       and '1.00' against '1.0' fails, though the values are equal.
#       A '.txt' file that is not UTF-8 is refused as stdout is (run
#       O-65, ruled 2026-12-13): NOT RECORDED, the byte named. A '.txt' file
#       in UTF-8 reads as text, as ever ('\r\n' is '\n').
#       MEASURED before (b1a59b7 + bundle 49): 'a\377b\r\nc\000d' stored
#       as 'a', U+FFFD, 'b\nc\000d'.
import os
import re
import subprocess
import sys
import tempfile
import config                                                     # noqa F401
from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.support.test_writing.python import fixture_root   # noqa: E402


def tree(body):
    """RETURN: str, a tree's root: x/TEST/test-u.sh printing 'body' (a
    printf format) and '<hwut-end>'."""
    root = tempfile.mkdtemp(prefix="hwut_not_utf8_")
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    with fixture_root.opened(os.path.join(root, "HWUT_ROOT", "setup.conf")) as fh:
        fh.write("hwut { }\n")
    test_dir = os.path.join(root, "x", "TEST")
    os.makedirs(os.path.join(test_dir, "GOOD"))
    path = os.path.join(test_dir, "test-u.sh")
    with open(path, "w") as fh:
        fh.write('#! /bin/sh\n# @hwut { title: "u" }\necho ok\n'
                 'printf "%s\\n"\necho "<hwut-end>"\n' % body)
    os.chmod(path, 0o755)
    return root


def face(root, module, *argument_list, variable_db=None):
    """RETURN: None. The face run in x/TEST, the variables 'variable_db'
    set besides: its exit and the lines that say what happened, the
    machine's facts masked."""
    done = subprocess.run([sys.executable, "-m", "hwut.services._launch",
                           module, *argument_list],
                          cwd=os.path.join(root, "x", "TEST"),
                          env=dict(os.environ, PYTHONPATH=os.path.dirname(
                              config.HWUT_DIRECTORY), **(variable_db or {})),
                          capture_output=True, timeout=120)
    text = (done.stdout + done.stderr).decode("utf-8", "backslashreplace")
    print("$ %s %s   [exit %i]" % (module.rsplit(".", 1)[-1],
                                   " ".join(argument_list), done.returncode))
    for line in text.splitlines():
        line = re.sub(r"\(digest: [^)]*\)", "(digest: <d>)", line)
        line = re.sub(r"\s+\|\|\d+$", "", line)
        line = re.sub(r"[0-9.]+ \[sec\].*$", "<t>", line)
        if re.match(r"\s+\d+ \||(NOT )?RECORDED|END |RESULTS", line):
            print("    %s" % line.rstrip())


def stored(root):
    """RETURN: None. The candidate files the store holds, named."""
    store = os.path.join(root, "x", "TEST", "OUT")
    name_list = sorted(os.listdir(store)) if os.path.isdir(store) else []
    print("    OUT/: %s" % (", ".join(name_list) or "(nothing)"))


def file_tree(byte_text):
    """RETURN: str, a tree's root: x/TEST/test-f.sh writing 'blob.bin'
    (a printf format, not UTF-8) and 'text.txt' (UTF-8, '\\r\\n'), both
    declared in 'output', and printing 'ok' and '<hwut-end>'."""
    root = tempfile.mkdtemp(prefix="hwut_not_utf8_")
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    with fixture_root.opened(os.path.join(root, "HWUT_ROOT", "setup.conf")) as fh:
        fh.write("hwut { }\n")
    test_dir = os.path.join(root, "x", "TEST")
    os.makedirs(os.path.join(test_dir, "GOOD"))
    write_file_test(test_dir, byte_text)
    return root


def write_file_test(test_dir, byte_text, number="1.0", txt="one\\r\\ntwo\\r\\n"):
    """RETURN: None. (Re)writes x/TEST/test-f.sh with 'byte_text' for
    'blob.bin' and 'number' in 'data.dat' (UTF-8, '\\r\\n')."""
    path = os.path.join(test_dir, "test-f.sh")
    with open(path, "w") as fh:
        fh.write('#! /bin/sh\n# @hwut { title: "f", '
                 'output: ["stdout", "blob.bin", "text.txt", "data.dat"] }\n'
                 "printf '%s' > blob.bin\n"
                 "printf '%s' > text.txt\n"
                 "printf 'n %s\\r\\n' > data.dat\n"
                 'echo ok\necho "<hwut-end>"\n' % (byte_text, txt, number))
    os.chmod(path, 0o755)


def stored_bytes(root, where, name):
    """RETURN: None. The bytes of x/TEST/<where>/test-f.sh.<name>, hex."""
    path = os.path.join(root, "x", "TEST", where, "test-f.sh.%s" % name)
    with open(path, "rb") as fh:
        print("    %s/%s: %s" % (where, name, fh.read().hex(" ")))


def details(root):
    """RETURN: None. The lines of 'hwut.report.details' that speak of
    the file subjects."""
    done = subprocess.run([sys.executable, "-m", "hwut.services._launch",
                           "hwut.services.lib.report.details", "test-f.sh"],
                          cwd=os.path.join(root, "x", "TEST"),
                          env=dict(os.environ, PYTHONPATH=os.path.dirname(
                              config.HWUT_DIRECTORY)),
                          capture_output=True, timeout=120)
    text = done.stdout.decode("utf-8", "backslashreplace")
    print("$ details test-f.sh   [exit %i]" % done.returncode)
    show_f = False
    for line in text.splitlines():
        if line.startswith("==["):
            show_f = "BLOB" in line or "TEXT" in line or "DATA" in line
        if line.startswith(("verdict:", "differs:")) or show_f:
            print("    %s" % line.replace("\0", "<NUL>").rstrip())


CHOICE = sys.argv[1]
if CHOICE == "file":
    ROOT = file_tree("a\\377b\\r\\nc\\000d")
    try:
        face(ROOT, "hwut.services.lib.run.play", "test-f.sh", "--plain")
        stored_bytes(ROOT, "OUT", "blob.bin")
        face(ROOT, "hwut.services.accept", "test-f.sh")
        stored_bytes(ROOT, "GOOD", "blob.bin")
        stored_bytes(ROOT, "GOOD", "text.txt")
        stored_bytes(ROOT, "GOOD", "data.dat")
        face(ROOT, "hwut.services.run", "--plain")
        print("--- 'data.dat': '1.00' where the GOOD has '1.0'")
        write_file_test(os.path.join(ROOT, "x", "TEST"),
                        "a\\377b\\r\\nc\\000d", "1.00")
        face(ROOT, "hwut.services.run", "--plain")
        details(ROOT)
        print("--- 'blob.bin': one byte changed")
        write_file_test(os.path.join(ROOT, "x", "TEST"),
                        "a\\376b\\r\\nc\\000d")
        face(ROOT, "hwut.services.run", "--plain")
        details(ROOT)
        #  A '.txt' FILE IS TEXT, AND TEXT IS UTF-8 (run O-65): refused as
        #  stdout is.
        print("--- 'text.txt' holding the byte 0xff")
        write_file_test(os.path.join(ROOT, "x", "TEST"),
                        "a\\376b\\r\\nc\\000d", txt="one\\377\\n")
        face(ROOT, "hwut.services.lib.run.play", "test-f.sh", "--plain")
    finally:
        remove_tree(ROOT)
    print("SUCCESS: a file subject not named '.txt', or not UTF-8, is "
          "its bytes.")
    print("<hwut-end>")
    sys.exit(0)

ROOT = tree({"fffd":   "a\\357\\277\\275b",
             "locale": "a\\033b \\342\\224\\200"}.get(CHOICE, "a\\377b"))
try:
    if CHOICE in ("play", "fffd"):
        face(ROOT, "hwut.services.lib.run.play", "test-u.sh", "--plain")
        stored(ROOT)
    elif CHOICE == "locale":
        #  THE LOCALE SAYS cp1252 (a Windows pipe without UTF-8 mode):
        #  hwut writes UTF-8 still -- '␛' and the test's own U+2500.
        face(ROOT, "hwut.services.lib.run.play", "test-u.sh", "--plain",
             variable_db={"PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"})
    elif CHOICE == "run":
        with open(os.path.join(ROOT, "x", "TEST", "GOOD", "test-u.sh.txt"),
                  "w") as fh:
            fh.write("ok\nab\n<hwut-end>\n")
        face(ROOT, "hwut.services.run", "--plain")
finally:
    remove_tree(ROOT)
print("SUCCESS: stdout that is not UTF-8 is never recorded, and fails.")
print("<hwut-end>")
