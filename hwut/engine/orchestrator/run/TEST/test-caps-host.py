#! /usr/bin/env python3
#
# @hwut {
#     title:      "The limits of a case: the test states its own, the host its own, the larger counts"
#     choices {
#         rule      { requirements: ["engine.orchestrator.run.caps_of_a_host"] }
#         general   { requirements: ["engine.orchestrator.run.caps_of_a_host"] }
#         none      { requirements: ["engine.orchestrator.run.caps_of_a_host"] }
#         host      { requirements: ["engine.orchestrator.run.caps_of_a_host"] }
#         script    { requirements: ["engine.orchestrator.run.caps_of_a_host"] }
#         faults    { requirements: ["engine.orchestrator.run.caps_of_a_host"] }
#         gone      { requirements: ["engine.orchestrator.run.caps_of_a_host"] }
#         renovate  { requirements: ["engine.orchestrator.run.caps_of_a_host"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*"] }
# }
#
# PURPOSE: intend/85 laws 31 and 33 (Frank-Rene, 2026-12-29: "caps are not a
# matter of the toolbox they are a matter of the host"; "the larger counts").
# A test states its limits without a name in them, a host its own in the hosts
# file; field by field the larger holds. Both stand over 'HWUT_ROOT/setup.conf'.
#
# IT TAKES BACK plan/50 PF-5, PF-5c, D-114, D-115: 'caps { toolbox { <name> {
# } } }'. MEASURED before (main 4b097b2d): read, and the block of the case's
# toolbox held; 'caps' in a hosts file was "no key".
#
# THE TEST sleeps 2 s. A limit of 1 s kills it, one of 10 s does not.
#
# CHOICES: rule, general, none, host, script, faults, gone, renovate;
#
# rule    the arithmetic, no process: what a test, 'setup.conf' and a host
#         state, and what holds. 'none' is the largest; a given 'network'
#         counts; of two lists of directories both. A build that states a limit
#         of its own: the application's others stay.
# general 'setup.conf' 1 s: killed; the header 5 s over it: ok.
# none    'setup.conf' 1 s, the header 'none': no limit, ok;
#         'hwut.config.show' writes the limits, 'none' among them, without a
#         name.
# host    a hosts file, 'local' states 10 s: over the 1 s of
#         'setup.conf', ok; over the 1 s of the header, ok. It states 1 s: the
#         header's 10 s hold, ok; nothing but 'setup.conf''s 10 s: killed.
# script  'on_entry' sleeps 2 s under a 'script_caps' of 1 s: it is ended;
#         'local' states 10 s: it is not.
# faults  'caps' of a host that do not read.
# gone    'toolbox' and 'platform' in 'caps': refused, in a header, in
#         'hwut.conf', 'script_caps' and 'setup.conf', each with what to write.
# renovate 'hwut.renovate --apply' writes them without the name; where two
#         toolboxes say different things, it leaves them and says so.
import os
import re
import subprocess
import sys
import tempfile
import config                                                     # noqa F401
from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.engine.orchestrator.exploration.configuration_tree import (  # noqa E402
                                                     NO_LIMIT, Caps)
from hwut.support.test_writing.python import fixture_root   # noqa: E402

LEFT_LIST = []


def tree(header="", setup="", conf="", local=None):
    """RETURN: str, the root of a new tree: 'setup' what stands in 'hwut { }'
    of its setup.conf, 'conf' in that of 'TEST/hwut.conf' (none where empty);
    'TEST/test-slow.sh' (sleeps 2 s) with 'header' in its header; where 'local'
    is given, a 'hosts.conf' whose host 'local' states it."""
    root = tempfile.mkdtemp(prefix="hwut_caps_")
    LEFT_LIST.append(root)
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    os.makedirs(os.path.join(root, "TEST", "GOOD"))
    with fixture_root.opened(os.path.join(root, "HWUT_ROOT",
                                          "setup.conf")) as fh:
        fh.write("hwut { %s }\n" % setup)
    text_db = {"TEST/test-slow.sh":
                   '#!/bin/sh\n# @hwut { title: "Slow"\n%s# }\n'
                   'sleep 2; echo x; echo "<hwut-end>"\n'
                   % ("" if not header else "#   %s\n" % header),
               "TEST/GOOD/test-slow.sh.txt": "x\n<hwut-end>\n"}
    if conf: text_db["TEST/hwut.conf"] = "hwut { %s }\n" % conf
    if local is not None:
        text_db["hosts.conf"] = "hosts { local { %s } }\n" % local
    for name, text in text_db.items():
        with open(os.path.join(root, name), "w") as fh: fh.write(text)
    os.chmod(os.path.join(root, "TEST", "test-slow.sh"), 0o755)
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
                r"(END |RESULTS:|ERROR|REFUSED|FRAME|  *FRAME|"
                r"NOTE: (?!verdicts)|CONFIGURATION:|=> | {8}\S)", line):
            continue
        print("    %s" % line.rstrip())


def run(title, *option_tuple, **tree_db):
    """RETURN: None. 'hwut.run' over a new tree ('tree')."""
    print("-- %s" % title)
    word = ("../hosts.conf",) if "local" in tree_db else ()
    face(tree(**tree_db), "run", *word, "--plain", "--jobs=1",
         "--deterministic", *option_tuple)


def test_rule():
    """RETURN: None. See the head of this file."""
    def shown(caps):
        """RETURN: str, the limits that 'caps' state."""
        return ", ".join("%s %s" % pair for pair in caps.data().items()) \
               or "nothing"
    def setup(**field_db):
        """RETURN: Caps as 'HWUT_ROOT/setup.conf' states them."""
        return Caps(**field_db, general_set=frozenset(field_db))
    for title, general, test, host in (
            ("each its own", Caps(), Caps(timeout_sec=600.0, memory_mb=1024),
             Caps(timeout_sec=30.0, memory_mb=2048)),
            ("only the test", Caps(), Caps(timeout_sec=5.0), Caps()),
            ("only the host", Caps(), Caps(), Caps(timeout_sec=5.0)),
            ("setup.conf is under both", setup(timeout_sec=900.0, cpu_sec=9,
                                               disk_mb=7),
             Caps(cpu_sec=5), Caps(timeout_sec=30.0)),
            ("the test no limit", Caps(), Caps(timeout_sec=NO_LIMIT),
             Caps(timeout_sec=30.0)),
            ("the host no limit", Caps(), Caps(timeout_sec=5.0),
             Caps(timeout_sec=NO_LIMIT)),
            ("the host gives the network", Caps(), Caps(network=False),
             Caps(network=True)),
            ("the host does not", Caps(), Caps(), Caps(network=False)),
            ("directories", Caps(), Caps(write_directory_list=("a", "b")),
             Caps(write_directory_list=("b", "/scratch")))):
        whole = general.merged_with(test)
        print("%-26s setup.conf: %s; test: %s; host: %s\n%s=> %s"
              % (title, shown(general), shown(test), shown(host), " " * 27,
                 shown(whole.with_host(host))))
        assert Caps.of_data(host.data()) == host
    print("no data of limits: %s, %s" % (Caps.of_data({"speed": 1}),
                                         Caps.of_data(None)))
    test_build()


def test_build():
    """RETURN: None. The limits of a build that states its own."""
    from hwut.engine.orchestrator.exploration.tree_explorer import explore_tree
    from hwut.engine.orchestrator.plan.host_caps import tree_with_caps
    root = tree('caps { timeout_sec: 1200 }, build { framework: "make", '
                'target: "x.exe", caps { memory_mb: 100 } }')
    host = Caps(timeout_sec=900.0, memory_mb=300)
    print("a build that states memory_mb 100, its application timeout_sec "
          "1200; host: %s" % shown_text(host))
    for title, caps in (("no host", None), ("on the host", host)):
        found = tree_with_caps(explore_tree(root), caps)
        for _directory, result in found:
            app = result.app_set.app_db["test-slow.sh"]
            print("    %-12s the run: %s; the build: %s"
                  % (title, shown_text(app.root.caps),
                     shown_text(app.root.build.caps)))


def shown_text(caps):
    """RETURN: str, the limits that 'caps' state."""
    return ", ".join("%s %s" % pair for pair in caps.data().items())


def test_general():
    """RETURN: None. See the head of this file."""
    one = "app_defaults { caps { timeout_sec: 1 } }"
    run("setup.conf 1 s", setup=one)
    run("setup.conf 1 s, the header 5 s", setup=one,
        header="caps { timeout_sec: 5 }")


def test_none():
    """RETURN: None. See the head of this file."""
    one = "app_defaults { caps { timeout_sec: 1, memory_mb: 700 } }"
    run("setup.conf 1 s, the header 'none'", setup=one,
        header="caps { timeout_sec: null }")
    face(LEFT_LIST[-1], "config_show", "--no-default", "test-slow.sh")


def test_host():
    """RETURN: None. See the head of this file."""
    one, ten = "caps { timeout_sec: 1 }", "caps { timeout_sec: 10 }"
    run("setup.conf 1 s, local 10 s", setup="app_defaults { %s }" % one,
        local=ten)
    run("the header 1 s, local 10 s", header=one, local=ten)
    run("the header 10 s, local 1 s", header=ten, local=one)
    run("setup.conf 10 s, local 1 s", setup="app_defaults { %s }" % ten,
        local=one)


def test_script():
    """RETURN: None. See the head of this file."""
    conf = 'on_entry: "$( sleep 2 )", script_caps { timeout_sec: 1 }'
    run("script_caps 1 s, no host", conf=conf)
    run("script_caps 1 s, local 10 s", conf=conf,
        local="caps { timeout_sec: 10 }")


def test_faults():
    """RETURN: None. See the head of this file."""
    for caps in ("caps: 5", "caps { speed: 3 }", "caps { timeout_sec: -1 }",
                 "caps { toolbox { dev { timeout_sec: 1 } } }"):
        run(caps, local=caps)


def test_gone():
    """RETURN: None. See the head of this file."""
    old = "caps { toolbox { local { timeout_sec: 5 } } }"
    run("a header", header=old)
    run("a header, the older word", header=old.replace("toolbox", "platform"))
    run("hwut.conf", conf="app_defaults { %s }" % old)
    run("script_caps", conf="script_" + old)
    run("setup.conf", setup="app_defaults { %s }" % old)


def test_renovate():
    """RETURN: None. See the head of this file."""
    for title, header, conf in (
            ("one toolbox, in both files",
             "caps { toolbox { local { timeout_sec: 5 } }, cpu_sec: 9 }",
             "script_caps { platform { local { timeout_sec: 7 } } }"),
            ("two that say the same",
             "caps { toolbox { local { cpu_sec: 5 }, far { cpu_sec: 5 } } }",
             ""),
            ("two that do not",
             "caps { toolbox { local { cpu_sec: 5 }, far { cpu_sec: 6 } } }",
             "")):
        print("-- %s" % title)
        root = tree(header=header, conf=conf)
        face(root, "renovate", "--apply")
        for name in ("test-slow.sh", "hwut.conf"):
            path = os.path.join(root, "TEST", name)
            if not os.path.exists(path): continue
            with open(path) as fh:
                print("    %s: %s" % (name, next(
                    line for line in fh.read().splitlines()
                    if "caps" in line).strip()))
    face(root, "run", "--plain", "--jobs=1", "--deterministic")


if __name__ == "__main__":
    try:
        {"rule": test_rule, "general": test_general, "none": test_none,
         "host": test_host, "script": test_script, "faults": test_faults,
         "gone": test_gone, "renovate": test_renovate}[sys.argv[1]]()
    finally:
        for left in LEFT_LIST: remove_tree(left, ignore_errors=True)
    print("SUCCESS: the larger limit holds.")
    print("<hwut-end>")
