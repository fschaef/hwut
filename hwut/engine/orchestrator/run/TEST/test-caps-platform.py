#! /usr/bin/env python3
#
# @hwut {
#     title      = "Caps per platform: 'caps { platform { <name> { ... } } }'"
#     choices {
#         root      { features = ["engine.orchestrator.run.caps_per_platform"] }
#         header    { features = ["engine.orchestrator.run.caps_per_platform"] }
#         other     { features = ["engine.orchestrator.run.caps_per_platform"] }
#         nested    { features = ["engine.orchestrator.run.caps_per_platform"] }
#         show      { features = ["engine.orchestrator.run.caps_per_platform"] }
#         none      { features = ["engine.orchestrator.run.caps_per_platform"] }
#         general   { features = ["engine.orchestrator.run.caps_per_platform"] }
#         unknown   { features = ["engine.orchestrator.run.caps_per_platform"] }
#         renovate  { features = ["engine.orchestrator.run.caps_per_platform"] }
#         elsewhere { features = ["engine.orchestrator.run.caps_per_platform"] }
#     }
#     tolerance { eq_pattern = ["SUCCESS.*"] }
# }
#
# PURPOSE: plan/50 PF-5a, ruled 2026-12-09: 'caps' holds a region
# 'platform' of FREE NAMES; a case on platform P runs under P's block
# over the general part, field by field; the chain merges each
# 'caps.platform.P.<cap>' as a key of its own.
#
# MEASURED BEFORE (bundle 29): 'platform' in 'caps' was "unknown cap
# 'platform'", the test refused.
#
# CHOICES: root, header, other, nested, show, none, general, unknown,
#          renovate, elsewhere;
#
# root    setup.conf: general timeout 1 s, 'platform.local' 10 s; a test
#         sleeping 2 s on local: ok -- the local block stands over the
#         general.
# header  the same root; the header's 'platform.local' 1 s: killed,
#         wall clock (cap 1.0 s) -- the nearer block wins.
# other   the header names 'board' only: REFUSED, a configuration error
#         -- a header's caps name the platform its test runs on, 'local'
#         here (PF-5c, ruled 2026-12-09); said once for every such case,
#         the repair and 'hwut.help' named (run O-58). MEASURED before (bundle 31): the
#         local case kept the root's local 10 s, ok.
# nested  'platform' inside a platform's block: refused, by position.
# show    'hwut.config.show' writes the region under 'caps'.
# none    (PF-5b) the root: general timeout 1 s, 'platform.local' 'none'
#         -- NO LIMIT for local: the 2 s test runs to its end, ok;
#         'hwut.config.show' writes 'none'. MEASURED before (bundle 30):
#         "'timeout_sec' is bound to nothing", the test refused.
# general (PF-5c) the header states 'caps { timeout_sec = 5 }': a general
#         cap outside HWUT_ROOT/setup.conf, refused at its place with the
#         remedy. MEASURED before (bundle 31): accepted.
# unknown (PF-5c) setup.conf names a block 'nowhere', which no platform
#         definition names: refused, a configuration error, by its place.
# renovate (PF-5c) 'hwut.renovate --apply' moves a header's general caps
#         under 'platform { local { } }'; the run then reads it.
# elsewhere (run O-58, ruled 2026-12-11) the header requires 'farcc',
#         which only platform 'far' announces: 'hwut.renovate --apply'
#         moves its general caps under 'platform { far { } }' -- the
#         platform the test runs on by the definitions. MEASURED before
#         (07afff0 + bundle 44): 'left to you ... names requires' here,
#         and a 'requires' inherited from a hwut.conf above went
#         unseen: the caps landed under 'local' (39 refusals on the
#         author's machine).
import os
import re
import shutil
import subprocess
import sys
import tempfile
import config                                                     # noqa F401

ROOT_CONF = ("hwut {\n    app_defaults { caps { timeout_sec = 1\n"
             "        platform { local { timeout_sec = 10 } } } }\n}\n")


def tree(header_caps, root_conf=ROOT_CONF):
    """RETURN: str, the root of a new tree: 'ROOT_CONF' as its setup.conf,
    one TEST directory holding test-slow.sh (sleeps 2 s) whose header
    states 'header_caps' (nothing where empty)."""
    root = tempfile.mkdtemp(prefix="hwut_caps_")
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    with open(os.path.join(root, "HWUT_ROOT", "setup.conf"), "w") as fh:
        fh.write(root_conf)
    os.makedirs(os.path.join(root, "TEST", "GOOD"))
    with open(os.path.join(root, "TEST", "test-slow.sh"), "w") as fh:
        fh.write('#!/bin/sh\n# @hwut {\n#   title = "Slow"\n%s# }\n'
                 'sleep 2; echo x; echo "<hwut-end>"\n'
                 % ("" if not header_caps else "#   %s\n" % header_caps))
    os.chmod(os.path.join(root, "TEST", "test-slow.sh"), 0o755)
    with open(os.path.join(root, "TEST", "GOOD", "test-slow.sh.txt"),
              "w") as fh:
        fh.write("x\n<hwut-end>\n")
    return root


def face(root, name, *argument_list):
    """RETURN: None. The face 'name' in the TEST directory: its exit and
    its lines, the root's path and the seconds masked."""
    module = {"run": "hwut.services.run",
              "renovate": "hwut.services.renovate",
              "config_show": "hwut.services.lib.config.show"}[name]
    done = subprocess.run([sys.executable, "-m", "hwut.services._launch",
                           module, *argument_list],
                          cwd=os.path.join(root, "TEST"),
                          env=dict(os.environ, PYTHONPATH=os.path.dirname(
                              config.HWUT_DIRECTORY)),
                          capture_output=True, text=True)
    print("$ hwut.%s %s   [exit %i]" % (name.replace("_", "."),
                                        " ".join(argument_list),
                                        done.returncode))
    for line in (done.stdout + done.stderr).splitlines():
        line = line.replace(root, "<root>")
        line = re.sub(r"\d+\.\d+ \[sec\].*$", "<t>", line)
        line = re.sub(r"ran \d+\.\d+ s", "ran <t> s", line)
        line = re.sub(r"\s+\|\|\d+$", "", line)
        if name == "run" and not re.match(
                r"(START|END |SKIP |RESULTS:|ERROR|REFUSED| {8}\S)", line):
            continue
        print("    %s" % line.rstrip())


CASE_DB = {
    "root":   None,
    "header": "caps { platform { local { timeout_sec = 1 } } }",
    "other":  "caps { platform { board { timeout_sec = 1 } } }",
    "nested": "caps { platform { local { platform { x { cpu_sec = 1 } } } } }",
    "show":   "caps { platform { local { timeout_sec = 5 } } }",
    "none":   None,
    "general": "caps { timeout_sec = 5 }",
    "unknown": None,
    "renovate": "caps { timeout_sec = 5 }",
    "elsewhere": 'requires = ["farcc"]\n#   caps { timeout_sec = 5 }',
}
ELSEWHERE_ROOT_CONF = ('hwut {\n    platform = [ { name = "local" }\n'
                       '                 { name = "far", kind = "board", '
                       'check = "true",\n'
                       '                   tools = ["farcc"] } ]\n}\n')
UNKNOWN_ROOT_CONF = ("hwut {\n    app_defaults { caps { timeout_sec = 10\n"
                     "        platform { nowhere { timeout_sec = 1 } } } }\n}\n")
NONE_ROOT_CONF = ("hwut {\n    app_defaults { caps { timeout_sec = 1\n"
                  "        platform { local { timeout_sec = none } } } }\n}\n")

if "--hwut-info" in sys.argv:
    print("Caps per platform: 'caps { platform { <name> { ... } } }';")
    print("CHOICES: root, header, other, nested, show, none, general, "
          "unknown, renovate, elsewhere;")
    sys.exit(0)

CHOICE = sys.argv[1]
ROOT = tree(CASE_DB[CHOICE],
            {"none": NONE_ROOT_CONF,
             "unknown": UNKNOWN_ROOT_CONF,
             "elsewhere": ELSEWHERE_ROOT_CONF}.get(CHOICE, ROOT_CONF))
if CHOICE == "elsewhere":
    with open(os.path.join(ROOT, "HWUT_ROOT", "tools.rst"), "w") as fh:
        fh.write("[[farcc]]\n    The far cross compiler.\n")
try:
    if CHOICE == "elsewhere":
        face(ROOT, "renovate", "--apply")
        with open(os.path.join(ROOT, "TEST", "test-slow.sh")) as fh:
            print("    test-slow.sh, line 5: %s" % fh.read().split("\n")[4])
    elif CHOICE == "renovate":
        face(ROOT, "renovate", "--apply")
        with open(os.path.join(ROOT, "TEST", "test-slow.sh")) as fh:
            print("    test-slow.sh, line 4: %s" % fh.read().split("\n")[3])
        face(ROOT, "run", "--plain", "--jobs=1", "--deterministic")
    elif CHOICE == "none":
        face(ROOT, "run", "--plain", "--jobs=1", "--deterministic")
        face(ROOT, "config_show", "--no-default", "test-slow.sh")
    elif CHOICE == "show":
        face(ROOT, "config_show", "--no-default", "test-slow.sh")
    else:
        face(ROOT, "run", "--plain", "--jobs=1", "--deterministic")
finally:
    shutil.rmtree(ROOT, ignore_errors=True)
print("SUCCESS: the caps of a case are its platform's block over the "
      "general part.")
print("<hwut-end>")
