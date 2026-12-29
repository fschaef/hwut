#! /usr/bin/env python3
#
# @hwut {
#     title:      "Caps per toolbox: 'caps { toolbox { <name> { ... } } }'"
#     choices {
#         root      { requirements: ["engine.orchestrator.run.caps_per_platform"] }
#         header    { requirements: ["engine.orchestrator.run.caps_per_platform"] }
#         other     { requirements: ["engine.orchestrator.run.caps_per_platform"] }
#         nested    { requirements: ["engine.orchestrator.run.caps_per_platform"] }
#         show      { requirements: ["engine.orchestrator.run.caps_per_platform"] }
#         none      { requirements: ["engine.orchestrator.run.caps_per_platform"] }
#         general   { requirements: ["engine.orchestrator.run.caps_per_platform"] }
#         unknown   { requirements: ["engine.orchestrator.run.caps_per_platform"] }
#         renovate  { requirements: ["engine.orchestrator.run.caps_per_platform"] }
#         elsewhere { requirements: ["engine.orchestrator.run.caps_per_platform"] }
#         served    { requirements: ["engine.orchestrator.run.caps_per_platform"] }
#         play      { requirements: ["engine.orchestrator.run.caps_per_platform"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*"] }
# }
#
# PURPOSE: plan/50 PF-5a, ruled 2026-12-09: 'caps' holds a region
# 'toolbox' of FREE NAMES (H-38: the name was 'platform'); a case that takes
# its tools from toolbox P runs under P's block
# over the general part, field by field; the chain merges each
# 'caps.toolbox.P.<cap>' as a key of its own.
#
# MEASURED BEFORE (bundle 29): 'platform' in 'caps' was "unknown cap
# 'platform'", the test refused.
#
# CHOICES: root, header, other, nested, show, none, general, unknown,
#          renovate, elsewhere, served, play;
#
# root    setup.conf: general timeout 1 s, 'toolbox.local' 10 s; a test
#         sleeping 2 s on local: ok -- the local block stands over the
#         general.
# header  the same root; the header's 'toolbox.local' 1 s: killed,
#         wall clock (cap 1.0 s) -- the nearer block wins.
# other   the header names 'board' only, which nobody defines: REFUSED, a
#         configuration error, by its place.
# nested  'toolbox' inside a toolbox's block: refused, by position.
#         A HEADER THAT DOES NOT READ IS AN ERROR OF THE CONFIGURATION
#         (intend/80 o-9, ruled 2026-12-27; spec/63 D-68): the test is refused by name, '[REFUSED]', no failure
#         is counted, exit 2. MEASURED before (main 1fe08ac7): 'spec
#         [FAIL]', "@hwut header does not parse", '0 ok, 1 fail', exit 1.
#         ONE TEST RUN WITHOUT A CHOICE, UNTESTED (ruled 2026-12-28, 19:26;
#         spec/63 D-81, D-84): the fault and one NOTE after RESULTS, '0 ok,
#         0 fail, 1 untested', no '[REFUSED]'; exit 2.
# show    'hwut.config.show' writes the region under 'caps'.
# none    (PF-5b) the root: general timeout 1 s, 'toolbox.local' 'none'
#         -- NO LIMIT for local: the 2 s test runs to its end, ok;
#         'hwut.config.show' writes 'none'. MEASURED before (bundle 30):
#         "'timeout_sec' is bound to nothing", the test refused.
# general (intend/85 laws 31, 33, spec/85 S-12) the header states 'caps {
#         timeout_sec: 5 }': a limit without a name holds wherever the case
#         runs -- the 2 s test ends, ok, over the 1 s of the root's general
#         part. MEASURED before (main cbf53f21, PF-5c): refused, "stands in
#         'HWUT_ROOT/setup.conf' alone => say it for a toolbox".
# unknown (PF-5c) setup.conf names a block 'nowhere', which no toolbox
#         is named: refused, a configuration error, by its place.
# renovate 'hwut.renovate --apply' writes 'toolbox' for the old word
#         'platform' in a header's caps; the run then reads it.
# elsewhere (intend/85 S-12) the header needs 'farcc', which only toolbox
#         'far' holds, and states a limit without a name: 'hwut.renovate
#         --apply' leaves it as it stands. MEASURED before (main cbf53f21):
#         moved under 'toolbox { far { } }'.
# served  (ruled 2026-12-24, D-114 (a)) the header needs 'farcc', which only
#         toolbox 'far' holds, and carries a block for 'local' and one for
#         'far': what serves the case decides, the other does not apply and
#         is not refused. 'far' 10 s, 'local' 1 s: ok; the other way round:
#         killed; for 'local' alone: the root's general 1 s, killed.
#         MEASURED before: the run refused, exit 2, all three times.
# play    'hwut.play' of the first of them shows the caps that hold, 'far''s,
#         and no others; (D-115) so for a block in 'hwut.conf'. MEASURED
#         before: it showed those of 'local'.
import os
import re
import subprocess
import sys
import tempfile
import config                                                     # noqa F401
from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.support.test_writing.python import fixture_root   # noqa: E402

ROOT_CONF = ("hwut {\n    app_defaults { caps { timeout_sec: 1\n"
             "        toolbox { local { timeout_sec: 10 } } } }\n}\n")


def tree(header_caps, root_conf=ROOT_CONF):
    """RETURN: str, the root of a new tree: 'ROOT_CONF' as its setup.conf,
    one TEST directory holding test-slow.sh (sleeps 2 s) whose header
    states 'header_caps' (nothing where empty)."""
    root = tempfile.mkdtemp(prefix="hwut_caps_")
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    with fixture_root.opened(os.path.join(root, "HWUT_ROOT", "setup.conf")) as fh:
        fh.write(root_conf)
    os.makedirs(os.path.join(root, "TEST", "GOOD"))
    with open(os.path.join(root, "TEST", "test-slow.sh"), "w") as fh:
        fh.write('#!/bin/sh\n# @hwut {\n#   title: "Slow"\n%s# }\n'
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
              "play": "hwut.services.lib.run.play",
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
                r"(START|END |SKIP |DONE |RESULTS:|ERROR|REFUSED|"
                r"NOTE: \d+ test file|CONFIGURATION:|=> | {8}\S)", line):
            continue
        if name == "play" and not (line.startswith("===")
                                   or "timeout_sec" in line
                                   or line.strip() in ("caps {", "toolbox {",
                                                       "local {", "far {")):
            continue
        print("    %s" % line.rstrip())


CASE_DB = {
    "root":   None,
    "header": "caps { toolbox { local { timeout_sec: 1 } } }",
    "other":  "caps { toolbox { board { timeout_sec: 1 } } }",
    "nested": "caps { toolbox { local { toolbox { x { cpu_sec: 1 } } } } }",
    "show":   "caps { toolbox { local { timeout_sec: 5 } } }",
    "none":   None,
    "general": "caps { timeout_sec: 5 }",
    "unknown": None,
    "renovate": "caps { platform { local { timeout_sec: 5 } } }",
    "elsewhere": 'tools: ["farcc"]\n#   caps { timeout_sec: 5 }',
}
SERVED_ROOT_CONF = ('hwut {\n    toolboxes { local: []\n'
                    '                far:   ["farcc"] }\n'
                    '    app_defaults { caps { timeout_sec: 1 } }\n}\n')


def served(caps, conf_caps=None):
    """RETURN: str, the root of a new tree whose test needs 'farcc' and
    states 'caps' in its header, 'conf_caps' in its directory's
    'hwut.conf'."""
    root = tree('tools: ["farcc"]%s' % (caps and "\n#   caps { toolbox { %s } }"
                                        % caps), SERVED_ROOT_CONF)
    with open(os.path.join(root, "HWUT_ROOT", "tools.conf"), "w") as fh:
        fh.write('farcc { doc: "The far cross compiler.", probe: "sh" }\n')
    if conf_caps is not None:
        with open(os.path.join(root, "TEST", "hwut.conf"), "w") as fh:
            fh.write("hwut { app_defaults { caps { toolbox { %s } } } }\n"
                     % conf_caps)
    return root


def test_served(name, option_tuple, block_iterable):
    """RETURN: None. The face 'name' over one tree per (header, hwut.conf) of
    'block_iterable', the caps blocks each states."""
    for header, conf in block_iterable:
        print("-- header: %s; hwut.conf: %s" % (header or "none",
                                                conf or "none"))
        root = served(header, conf)
        try:
            face(root, name, *option_tuple)
        finally:
            remove_tree(root, ignore_errors=True)

ELSEWHERE_ROOT_CONF = ('hwut {\n    toolboxes { local: []\n'
                       '                far:   ["farcc"] }\n}\n')
GENERAL_ROOT_CONF = "hwut {\n    app_defaults { caps { timeout_sec: 1 } }\n}\n"
UNKNOWN_ROOT_CONF = ("hwut {\n    app_defaults { caps { timeout_sec: 10\n"
                     "        toolbox { nowhere { timeout_sec: 1 } } } }\n}\n")
NONE_ROOT_CONF = ("hwut {\n    app_defaults { caps { timeout_sec: 1\n"
                  "        toolbox { local { timeout_sec: null } } } }\n}\n")

CHOICE = sys.argv[1]
ROOT = tree(CASE_DB.get(CHOICE),
            {"none": NONE_ROOT_CONF,
             "unknown": UNKNOWN_ROOT_CONF,
             "general": GENERAL_ROOT_CONF,
             "elsewhere": ELSEWHERE_ROOT_CONF}.get(CHOICE, ROOT_CONF))
if CHOICE == "elsewhere":
    with open(os.path.join(ROOT, "HWUT_ROOT", "tools.conf"), "w") as fh:
        fh.write('farcc { doc: "The far cross compiler.", probe: "sh" }\n')
try:
    if CHOICE == "served":
        test_served("run", ("--plain", "--jobs=1", "--deterministic"), (
            ("local { timeout_sec: 1 }, far { timeout_sec: 10 }", None),
            ("local { timeout_sec: 10 }, far { timeout_sec: 1 }", None),
            ("local { timeout_sec: 10 }", None)))
    elif CHOICE == "play":
        test_served("play", ("--plain", "test-slow.sh"), (
            ("local { timeout_sec: 7 }, far { timeout_sec: 10 }", None),
            ("", "local { timeout_sec: 7 }, far { timeout_sec: 10 }")))
    elif CHOICE == "elsewhere":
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
    remove_tree(ROOT, ignore_errors=True)
print("SUCCESS: the caps of a case are its toolbox's block over the "
      "general part.")
print("<hwut-end>")
