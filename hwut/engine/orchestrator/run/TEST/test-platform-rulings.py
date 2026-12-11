#! /usr/bin/env python3
#
# @hwut {
#     title      = "A tool no platform offers: a configuration error, refused before the run"
#     choices {
#         directory { features = ["engine.orchestrator.run.bubble_refused"] }
#         header    { features = ["engine.orchestrator.run.bubble_refused"] }
#         tools     { features = ["engine.orchestrator.run.bubble_refused"] }
#         requires  { features = ["engine.orchestrator.run.bubble_decided"] }
#         play      { features = ["engine.orchestrator.run.bubble_play_decided"] }
#     }
#     tolerance { eq_pattern = ["SUCCESS.*"] }
# }
#
# PURPOSE: the platform rulings of 2026-12-01 (platforms P-1..P-8,
# RATIONALE of engine/orchestrator/plan; supersede intend/45 R-6 here).
#
#     .            platform = [ { local tools = [iverilog] },
#                               { linux tools = [iverilog, ghdl] } ]
#     none/TEST    test-a.sh
#     both/        requires = [ iverilog ]          test-d.sh
#     linux/       requires = [ ghdl ]              test-b.sh
#     xyz/         requires = [ xyz ]   -- no platform offers it
#     xyz/inner/   hwut.conf, inherits xyz
#
# Every run is '--exclude-platform linux': S = {local}.
#
# MEASURED BEFORE (c062cd4): xyz/ was a NOTE '[PLATFORM not available]
# ... no platform holds it' and counted as 'directories not run'; a
# header requiring xyz was REFUSED per case and the run went on.
#
# CHOICES: directory, header, tools, requires, play;
#
# directory  xyz/ requires xyz, offered by no defined platform: REFUSED
#            before the run (P-2, P-5), 'CONFIGURATION:', the tool and the
#            hwut.conf that declares it -- xyz/inner/ inherits it and is
#            named by that same file; nothing written in any directory
#            (P-4). '--exclude-dir xyz' -- the way past -- runs the rest;
#            linux/, taken by no specified platform, is silent (P-6).
# header     two test applications' headers each require a tool no
#            platform offers: REFUSED before the run, each case named;
#            '--exclude <test>' runs the rest. (A choice states no
#            'requires': ruled 2026-12-08, plan P-25.)
# tools      'HWUT_ROOT/tools.rst' explains iverilog, ghdl, xyz; a header
#            requiring vcs: REFUSED, tools.rst does not explain it (P-8).
# requires   '--requires=iverilog' selects the runs that require it --
#            both/TEST only (P-7); '--requires=ghdl' asks a tool no
#            specified platform offers: REFUSED; '--requires' bare and
#            '--requires=a,,b' refused as words.
# play       'hwut.play' in xyz/inner/TEST: REFUSED, the same words.
import os
import re
import shutil
import subprocess
import sys
import tempfile
import config                                                     # noqa F401

LOCAL = '{ name = "local", tools = ["iverilog"] }'
LINUX = ('{ name = "linux", kind = "container", image = "hwut-dev", '
         'recipe = "Containerfile", tools = ["iverilog", "ghdl"] }')
NO_LINUX = ["--exclude-platform", "linux"]


def tree():
    """RETURN: str, the root of a new tree as the PURPOSE draws it."""
    root = tempfile.mkdtemp(prefix="hwut_rulings_")
    conf_db = {"": "platform = [ %s, %s ]" % (LOCAL, LINUX),
               "none/": "", "both/": 'requires = ["iverilog"]',
               "linux/": 'requires = ["ghdl"]',
               "xyz/": 'requires = ["xyz"]', "xyz/inner/": ""}
    test_db = {"none/TEST": "test-a.sh", "both/TEST": "test-d.sh",
               "linux/TEST": "test-b.sh", "xyz/inner/TEST": "test-x.sh"}
    for where, text in conf_db.items():
        name = "HWUT_ROOT/setup.conf" if where == "" else "hwut.conf"
        path = os.path.join(root, where, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            fh.write("hwut {\n    %s\n}\n" % text)
    for where, name in test_db.items():
        test(root, where, name, 'title = "%s"' % name)
    return root


def test(root, where, name, header, choice_tuple=()):
    """RETURN: None. The test 'name' in 'where', its '@hwut' header, its
    GOOD (one per choice)."""
    os.makedirs(os.path.join(root, where, "GOOD"), exist_ok=True)
    path = os.path.join(root, where, name)
    with open(path, "w") as fh:
        fh.write('#! /bin/sh\n# @hwut { %s }\necho "%s $1"\n'
                 'echo "<hwut-end>"\n' % (header, name))
    os.chmod(path, 0o755)
    for choice in choice_tuple or (None,):
        stem = name if choice is None else "%s--%s" % (name, choice)
        with open(os.path.join(root, where, "GOOD", stem + ".txt"),
                  "w") as fh:
            fh.write("%s %s\n<hwut-end>\n" % (name, choice or ""))


def run(root, word_list, where="", face="hwut.services.run"):
    """RETURN: None. 'hwut.run' (or 'face') with 'word_list' in 'where':
    its exit, the REFUSED block or the DIRECTORIES and RESULTS."""
    jobs = ["--jobs=1"] if face == "hwut.services.run" else []
    done = subprocess.run([sys.executable, "-m", face, "--plain"]
                          + jobs + word_list,
                          cwd=os.path.join(root, where),
                          env=dict(os.environ, PYTHONPATH=os.path.dirname(
                              config.HWUT_DIRECTORY)),
                          capture_output=True, text=True)
    print("$ %s%s %s   [exit %i]"
          % ("(%s) " % where if where else "",
             "hwut.run" if face == "hwut.services.run" else "hwut.play",
             " ".join(word_list), done.returncode))
    for line in (done.stdout + done.stderr).splitlines():
        if line.strip().startswith("usage:"): break     # the face's own
        if not line.strip() or line.startswith("=") or line.startswith("-") \
           or line.startswith("|") or "HINT" in line \
           or re.match(r"(DIR|START|END|NOTE  REGISTERED) ", line):
            continue                # the stream's order is the machine's
        line = re.sub(r", [0-9.]+ \[sec\].*$", "", line.replace(root, "<root>"))
        line = re.sub(r"\s+\d\d:\d\d:\d\d$", "", line)
        print("    %s" % line.rstrip())


def written(root):
    """RETURN: None. Says whether any OUT/, TMP/ or book stands anywhere."""
    found = sorted(os.path.relpath(os.path.join(d, n), root)
                   for d, dirs, files in os.walk(root)
                   for n in dirs + files
                   if n in ("OUT", "TMP") or n.endswith(".csv"))
    print("    written: %s" % (", ".join(found) or "nothing"))


def test_directory(root):
    """RETURN: None. A directory requiring a tool no platform offers."""
    run(root, NO_LINUX)
    written(root)
    run(root, NO_LINUX + ["--exclude-dir", "xyz"])


def test_header(root):
    """RETURN: None. Two applications' headers requiring a tool no
    platform offers."""
    test(root, "none/TEST", "test-h.sh", 'title = "H"  requires = ["xyz"]')
    test(root, "none/TEST", "test-k.sh",
         'title = "K"  requires = ["qwe"]  choices = ["one", "two"]',
         ("one", "two"))
    run(root, NO_LINUX + ["--exclude-dir", "xyz"])
    written(root)
    run(root, NO_LINUX + ["--exclude-dir", "xyz", "--exclude", "test-h.sh",
                          "--exclude", "test-k.sh"])


def test_tools(root):
    """RETURN: None. 'HWUT_ROOT/tools.rst' binds a header's 'requires'."""
    with open(os.path.join(root, "HWUT_ROOT", "tools.rst"), "w") as fh:
        fh.write("[[iverilog]]\n    the simulator\n[[ghdl]]\n    VHDL\n"
                 "[[xyz]]\n    offered by none\n")
    test(root, "none/TEST", "test-v.sh", 'title = "V"  requires = ["vcs"]')
    run(root, NO_LINUX + ["--exclude-dir", "xyz"])


def test_requires(root):
    """RETURN: None. '--requires=<tool>' as a wish word."""
    run(root, NO_LINUX + ["--exclude-dir", "xyz", "--requires=iverilog"])
    run(root, NO_LINUX + ["--exclude-dir", "xyz", "--requires=ghdl"])
    run(root, NO_LINUX + ["--requires"])
    run(root, NO_LINUX + ["--requires=a,,b"])


def test_play(root):
    """RETURN: None. 'hwut.play' in a directory that requires what no
    platform offers."""
    run(root, NO_LINUX + ["test-x.sh"], where="xyz/inner/TEST",
        face="hwut.services.lib.run.play")


if __name__ == "__main__":
    if "--hwut-info" in sys.argv:
        print("A tool no platform offers: a configuration error, refused "
              "before the run;")
        print("CHOICES: directory, header, tools, requires, play;")
        sys.exit(0)
    the_root = tree()
    try:
        {"directory": test_directory, "header": test_header,
         "tools": test_tools, "requires": test_requires,
         "play": test_play}[sys.argv[1]](the_root)
    finally:
        shutil.rmtree(the_root)
    print("SUCCESS: refused before the run, named; outside the wish silent.")
    print("<hwut-end>")
