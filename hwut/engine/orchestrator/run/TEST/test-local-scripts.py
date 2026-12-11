#! /usr/bin/env python3
#
# @hwut {
#     title      = "'local' is a platform like every other: its entry's step scripts"
#     choices {
#         steps    { features = ["engine.platforms.step_scripts"] }
#         failing  { features = ["engine.platforms.step_scripts"] }
#         none     { features = ["engine.platforms.step_scripts"] }
#         keys     { features = ["engine.platforms.step_scripts"] }
#     }
#     tolerance { eq_pattern = ["SUCCESS.*"] }
# }
#
# PURPOSE: run RATIONALE O-57 (ruled 2026-12-10: "il ne faut pas
# d'exception pour local ... Local, c'est une plateforme comme tous les
# autres. Sauf que peut-être les scripts sont vides"). 'local' takes the
# step scripts every kind takes (O-56), run here, in the project's root; a
# test naming no platform is bound to it.
#
# MEASURED BEFORE (07afff0 + bundle 42): '{ name = "local", setup = ... }'
# was refused -- "platform 'local' takes 'tools' alone" -- and no step of
# 'local' was ever planned.
#
# CHOICES: steps, failing, none, keys;
#
# steps    every step a script appending its name to 'steps.log': check,
#          setup, launch, shutdown, teardown in that order of first
#          appearance (a check may be asked any number of times, U-75);
#          the case ok, exit 0; 'hwut.plan' draws the platform's line.
# failing  'setup' exits 2: NOT PROVIDED, the case skipped, not booked,
#          the NOTE, exit 4 (the platform's, O-43).
# none     no script: no step planned -- 'hwut.plan' draws no platform
#          line; the case ok, exit 0. Empty scripts change nothing.
# keys     'kind' in the 'local' entry: a fault at its key, the keys
#          'local' knows named; the case not run ('spec' FAIL), exit 1 --
#          as every entry's fault (exploration test-platform.py).
import os
import re
import shutil
import subprocess
import sys
import tempfile
import config                                                     # noqa F401

STEP_TUPLE = ("check", "setup", "launch", "shutdown", "teardown")


def tree(entry):
    """RETURN: str, a new tree's root: 'local' with the keys 'entry', one
    test t/TEST/test-t.sh whose nominal stands."""
    root = tempfile.mkdtemp(prefix="hwut_local_scripts_")
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    with open(os.path.join(root, "HWUT_ROOT", "setup.conf"), "w") as fh:
        fh.write('hwut {\n    platform = [ { name = "local"%s } ]\n}\n'
                 % (", " + entry if entry else ""))
    test_dir = os.path.join(root, "t", "TEST")
    os.makedirs(os.path.join(test_dir, "GOOD"))
    path = os.path.join(test_dir, "test-t.sh")
    with open(path, "w") as fh:
        fh.write('#! /bin/sh\n# @hwut { title = "t" }\necho here\n'
                 'echo "<hwut-end>"\n')
    os.chmod(path, 0o755)
    with open(os.path.join(test_dir, "GOOD", "test-t.sh.txt"), "w") as fh:
        fh.write("here\n<hwut-end>\n")
    return root


def face(root, module, argv=()):
    """RETURN: int, the exit of 'hwut.<module>' in 'root'; its lines that
    say what happened shown, machine facts stripped."""
    environment = dict(os.environ,
                       PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY))
    done = subprocess.run([sys.executable, "-m", "hwut.services.%s" % module]
                          + list(argv), cwd=root, env=environment,
                          capture_output=True, text=True, timeout=180)
    print("$ hwut.%s %s  [exit %i]" % (module, " ".join(argv),
                                       done.returncode))
    for line in (done.stdout + done.stderr).splitlines():
        line = line.replace(root, "<root>")
        line = re.sub(r"\s+\|\|\d+$", "", line)
        line = re.sub(r"\d+\.\d+ \[sec\].*$", "<t>", line.rstrip())
        if re.match(r"(END |SKIP |RESULTS:|NOTE: |REFUSED|ERROR |FAULT |"
                    r"\s+platform )", line):
            print("    %s" % line)
    return done.returncode


def logged(root):
    """RETURN: None. The steps 'steps.log' holds, in order of first
    appearance, shown."""
    path = os.path.join(root, "steps.log")
    step_list = open(path).read().split() if os.path.exists(path) else []
    print("    steps.log, first seen: %s"
          % (" ".join(dict.fromkeys(step_list)) or "(none)"))


def case(entry, plan_f=False):
    """RETURN: None. A tree with 'local' as 'entry' says, run (and
    planned, where 'plan_f'); removed after."""
    root = tree(entry)
    try:
        if plan_f: face(root, "plan")
        face(root, "run", ["--plain"])
        logged(root)
    finally:
        shutil.rmtree(root)


if "--hwut-info" in sys.argv:
    print("'local' is a platform like every other: its entry's step "
          "scripts;")
    print("CHOICES: steps, failing, none, keys;")
    sys.exit(0)

choice = sys.argv[1]
if choice == "steps":
    case(", ".join('%s = "echo %s >> steps.log"' % (step, step)
                   for step in STEP_TUPLE), plan_f=True)
elif choice == "failing":
    case('setup = "echo no compiler; exit 2"')
elif choice == "none":
    case("", plan_f=True)
elif choice == "keys":
    case('kind = "container"')
print("SUCCESS: 'local' runs its entry's scripts as every platform does.")
print("<hwut-end>")
