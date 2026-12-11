#! /usr/bin/env python3
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title    = "Caps for another platform: one line in the run, every file in hwut.help, healed by hwut.sanitize.move_caps"
#     choices {
#         grouped  { features = ["services.sanitize.caps"] }
#         help     { features = ["services.sanitize.caps"] }
#         propose  { features = ["services.sanitize.caps"] }
#         apply    { features = ["services.sanitize.caps"] }
#         several  { features = ["services.sanitize.caps"] }
#         refused  { features = ["services.sanitize.caps"] }
#     }
#     tolerance { eq_pattern = ["SUCCESS.*"] }
# }
#
# PURPOSE: run RATIONALE O-58 (ruled 2026-12-11): "that is a case where a
# single note would be appropriate mentioning one case and hwut.help
# elaborate"; "would that not be a job for 'hwut.sanitize'"; "(a) of
# course, we cannot run with a configuration that is not functional".
#
# THE TREE: platforms 'local' and 'far' (a board announcing 'farcc');
# a/TEST requires 'farcc' in its hwut.conf -- its tests run on 'far' --
# and its two headers and its hwut.conf state caps for 'local', its
# 'script_caps' too. b/TEST holds one test on 'local' and one requiring
# 'farcc', its hwut.conf caps for 'board'.
#
# MEASURED BEFORE (07afff0 + bundle 44, the author's machine): one
# CONFIGURATION line per case, 39 of them; nothing proposed a repair.
#
# CHOICES: grouped, help, propose, apply, several, refused;
#
# grouped  'hwut.run' in a/: REFUSED, exit 2, ONE line -- the first case,
#          'and 1 more', the repair and 'hwut.help' named.
# help     'hwut.help''s section CAPS FOR ANOTHER PLATFORM for a/ --
#          what it means, how it is healed, every file. Asked of the
#          section itself ('help.caps_line_list'): the face first checks
#          the machine's requirements, which a sandbox may lack.
# propose  'hwut.sanitize.propose --caps' at the root: one 'move_caps
#          <file> far' per carrier of a/; b/'s hwut.conf on stderr, left
#          to the author (its tests run on 'local' and 'far').
# apply    the proposal applied: the caps under 'far', 'script_caps'
#          still under 'local' (O-45); proposed again: nothing; the run
#          in a/ is no longer refused for caps.
# several  'hwut.sanitize.move_caps b/TEST/hwut.conf far': REFUSED, its
#          tests run on several platforms.
# refused  'hwut.sanitize.move_caps a/TEST/test-one.sh local': REFUSED,
#          its tests run on 'far', not 'local'.
import os
import re
import shutil
import subprocess
import sys
import tempfile
import config                                                     # noqa F401
sys.path.insert(0, os.path.dirname(config.HWUT_DIRECTORY))

ROOT_CONF = ('hwut {\n    platform = [ { name = "local" }\n'
             '                 { name = "far", kind = "board", '
             'check = "true",\n                   tools = ["farcc"] } ]\n}\n')
A_CONF = ('hwut {\n    requires    = ["farcc"]\n'
          '    script_caps { platform { local { timeout_sec = 20 } } }\n'
          '    app_defaults { caps { platform { local { timeout_sec = 30 '
          '} } } }\n}\n')
B_CONF = ('hwut {\n    app_defaults { caps { platform { board { '
          'timeout_sec = 30 } } } }\n}\n')


def test_file(path, extra=""):
    """RETURN: None. A shell test at 'path' printing 'x', its header
    stating 'extra' beside its title."""
    with open(path, "w") as fh:
        fh.write('#!/bin/sh\n# @hwut {\n#   title = "T"\n%s# }\n'
                 'echo x; echo "<hwut-end>"\n'
                 % ("#   %s\n" % extra if extra else ""))
    os.chmod(path, 0o755)


def tree():
    """RETURN: str, the root of the tree the PURPOSE draws."""
    root = tempfile.mkdtemp(prefix="hwut_sanitize_caps_")
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    with open(os.path.join(root, "HWUT_ROOT", "setup.conf"), "w") as fh:
        fh.write(ROOT_CONF)
    with open(os.path.join(root, "HWUT_ROOT", "tools.rst"), "w") as fh:
        fh.write("[[farcc]]\n    The far cross compiler.\n")
    for sub, conf in (("a", A_CONF), ("b", B_CONF)):
        os.makedirs(os.path.join(root, sub, "TEST", "GOOD"))
        with open(os.path.join(root, sub, "TEST", "hwut.conf"), "w") as fh:
            fh.write(conf)
    a = os.path.join(root, "a", "TEST")
    test_file(os.path.join(a, "test-one.sh"),
              "caps { platform { local { timeout_sec = 5 } } }")
    test_file(os.path.join(a, "test-two.sh"),
              "caps { platform { local { memory_mb = 512 } } }")
    b = os.path.join(root, "b", "TEST")
    test_file(os.path.join(b, "test-here.sh"))
    test_file(os.path.join(b, "test-far.sh"), 'requires = ["farcc"]')
    return root


def face(root, where, module, *argument_list):
    """RETURN: None. The face 'module' run in 'root'/'where': its exit and
    its lines, the root's path masked."""
    done = subprocess.run([sys.executable, "-m", "hwut.services._launch",
                           module, *argument_list],
                          cwd=os.path.join(root, where),
                          env=dict(os.environ, PYTHONPATH=os.path.dirname(
                              config.HWUT_DIRECTORY)),
                          capture_output=True, text=True, timeout=300)
    print("$ %s %s   [exit %i]" % (module.rsplit(".", 1)[-1],
                                   " ".join(argument_list),
                                   done.returncode))
    for line in (done.stdout + done.stderr).splitlines():
        line = line.replace(root, "<root>")
        line = re.sub(r"\d+\.\d+ \[sec\].*$", "<t>", line)
        line = re.sub(r"\s+\|\|\d+$", "", line)
        print("    %s" % line.rstrip())


def caps_lines(root, path):
    """RETURN: None. The lines of 'path' that state caps, shown."""
    with open(os.path.join(root, path)) as fh:
        for line in fh:
            if "caps" in line: print("    %s: %s" % (path, line.strip()))


SANITIZE = "hwut.services.lib.sanitize."

if "--hwut-info" in sys.argv:
    print("Caps for another platform: one line in the run, every file in "
          "hwut.help, healed by hwut.sanitize.move_caps;")
    print("CHOICES: grouped, help, propose, apply, several, refused;")
    sys.exit(0)

CHOICE = sys.argv[1]
ROOT = tree()
try:
    if CHOICE == "grouped":
        face(ROOT, "a/TEST", "hwut.services.run", "--plain")
    elif CHOICE == "help":
        from hwut.services.help import CAPS_HEADING_STR, caps_line_list
        print(CAPS_HEADING_STR)
        for line in caps_line_list(os.path.join(ROOT, "a", "TEST")):
            print(("    " + line) if line else "")
    elif CHOICE == "propose":
        face(ROOT, ".", SANITIZE + "propose", "--caps")
    elif CHOICE == "apply":
        with open(os.path.join(ROOT, "heal.txt"), "w") as fh:
            subprocess.run([sys.executable, "-m", "hwut.services._launch",
                            SANITIZE + "propose", "--caps"], cwd=ROOT,
                           stdout=fh, stderr=subprocess.DEVNULL,
                           env=dict(os.environ, PYTHONPATH=os.path.dirname(
                               config.HWUT_DIRECTORY)))
        face(ROOT, ".", SANITIZE + "apply", "heal.txt")
        for path in ("a/TEST/hwut.conf", "a/TEST/test-one.sh",
                     "a/TEST/test-two.sh"):
            caps_lines(ROOT, path)
        face(ROOT, ".", SANITIZE + "propose", "--caps")
        face(ROOT, "a/TEST", "hwut.services.plan")
    elif CHOICE == "several":
        face(ROOT, ".", SANITIZE + "move_caps", "b/TEST/hwut.conf", "far")
    elif CHOICE == "refused":
        face(ROOT, ".", SANITIZE + "move_caps", "a/TEST/test-one.sh",
             "local")
finally:
    shutil.rmtree(ROOT)
print("SUCCESS: caps for another platform are said once and healed.")
print("<hwut-end>")
