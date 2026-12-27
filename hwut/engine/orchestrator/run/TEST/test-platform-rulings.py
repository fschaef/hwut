#! /usr/bin/env python3
#
# @hwut {
#     title:      "A tool nobody defines refuses the run, and so does one no toolbox promises"
#     choices {
#         directory { requirements: ["engine.orchestrator.run.bubble_refused"] }
#         header    { requirements: ["engine.orchestrator.run.bubble_refused"] }
#         tools     { requirements: ["engine.orchestrator.run.bubble_refused"] }
#         requires  { requirements: ["engine.orchestrator.run.bubble_decided"] }
#         play      { requirements: ["engine.orchestrator.run.bubble_play_decided"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*"] }
# }
#
# PURPOSE: the platform rulings of 2026-12-01 (platforms P-1..P-8,
# RATIONALE of engine/orchestrator/plan; supersede intend/45 R-6 here).
#
#     .            toolboxes { local: [iverilog]
#                              linux: [iverilog, ghdl] }
#     none/TEST    test-a.sh
#     both/        tools = [ iverilog ]          test-d.sh
#     linux/       tools = [ ghdl ]              test-b.sh
#     xyz/         tools = [ xyz ]   -- no toolbox holds it
#     xyz/inner/   hwut.conf, inherits xyz
#
# Every run is '--exclude-toolbox linux': S = {local}.
#
# A TOOL THAT NO TOOLBOX PROMISES REFUSES THE RUN, as one that nobody defines
# (ruled 2026-12-26, 22:22: "a tool that no one holds is a failed
# dependency"; intend/80 F-3). So it was before S-1c (P-2, P-5: 'no platform
# offers it'); between S-1c and F-3 it skipped what needs it, exit 4, "NOTE:
# no toolbox promises 'xyz'; 1 case(s) skipped, not booked" (spec/63 section
# 3 as it stood).
#
# CHOICES: directory, header, tools, requires, play;
#
# directory  xyz/ needs xyz, promised by no defined toolbox: REFUSED, exit
#            2, the case and the tool named -- xyz/inner/ inherits it;
#            nothing is written; '--exclude-dir xyz' runs the rest, exit 0;
#            linux/, whose toolbox is not taken, is silent (P-6).
# header     two test applications' headers each need a tool no toolbox
#            promises: REFUSED, one line per case; '--exclude <test>' runs
#            the rest.
# tools      'HWUT_ROOT/tools.conf' defines iverilog, ghdl, xyz; a header
#            needing vcs: REFUSED, nobody defines it (P-8).
# requires   '--tools=iverilog' selects the runs that need it --
#            both/TEST only (P-7); '--tools=ghdl' asks a tool no
#            toolbox taken holds: REFUSED; '--tools' bare and
#            '--tools=a,,b' refused as words; '--requires' refused, its
#            successor named.
# play       'hwut.play' in xyz/inner/TEST: REFUSED, the same words.
import os
import re
import subprocess
import sys
import tempfile
import config                                                     # noqa F401
from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.support.test_writing.python import fixture_root   # noqa: E402

LOCAL = 'local: ["iverilog"]'
LINUX = 'linux: ["iverilog", "ghdl"]'
#  What the tools are; 'sh' answers for each of them.
TOOL_NAMES = ("iverilog", "ghdl", "xyz", "qwe")
NO_LINUX = ["--exclude-toolbox", "linux"]


def tree():
    """RETURN: str, the root of a new tree as the PURPOSE draws it."""
    root = tempfile.mkdtemp(prefix="hwut_rulings_")
    conf_db = {"": "toolboxes { %s, %s }" % (LOCAL, LINUX),
               "none/": "", "both/": 'tools: ["iverilog"]',
               "linux/": 'tools: ["ghdl"]',
               "xyz/": 'tools: ["xyz"]', "xyz/inner/": ""}
    test_db = {"none/TEST": "test-a.sh", "both/TEST": "test-d.sh",
               "linux/TEST": "test-b.sh", "xyz/inner/TEST": "test-x.sh"}
    for where, text in conf_db.items():
        name = "HWUT_ROOT/setup.conf" if where == "" else "hwut.conf"
        path = os.path.join(root, where, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        body = "hwut {\n    %s\n}\n" % text
        with open(path, "w") as fh:
            fh.write(fixture_root.text_of(body) if where == "" else body)
    defined(root, TOOL_NAMES)
    for where, name in test_db.items():
        test(root, where, name, 'title: "%s"' % name)
    return root


def defined(root, name_tuple):
    """RETURN: None. 'HWUT_ROOT/tools.conf' defining 'name_tuple'."""
    with open(os.path.join(root, "HWUT_ROOT", "tools.conf"), "w") as fh:
        for name in name_tuple:
            fh.write('%s { doc: "Tool %s.", probe: "sh" }\n' % (name, name))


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
    """RETURN: None. A directory requiring a tool no toolbox holds."""
    run(root, NO_LINUX)
    written(root)
    run(root, NO_LINUX + ["--exclude-dir", "xyz"])


def test_header(root):
    """RETURN: None. Two applications' headers requiring a tool no
    platform offers."""
    test(root, "none/TEST", "test-h.sh", 'title: "H", tools: ["xyz"]')
    test(root, "none/TEST", "test-k.sh",
         'title: "K", tools: ["qwe"], choices: ["one", "two"]',
         ("one", "two"))
    run(root, NO_LINUX + ["--exclude-dir", "xyz"])
    written(root)
    run(root, NO_LINUX + ["--exclude-dir", "xyz", "--exclude", "test-h.sh",
                          "--exclude", "test-k.sh"])


def test_tools(root):
    """RETURN: None. 'HWUT_ROOT/tools.conf' binds a header's 'tools'."""
    test(root, "none/TEST", "test-v.sh", 'title: "V", tools: ["vcs"]')
    run(root, NO_LINUX + ["--exclude-dir", "xyz"])


def test_requires(root):
    """RETURN: None. '--tools=<tool>' as a wish word."""
    run(root, NO_LINUX + ["--exclude-dir", "xyz", "--tools=iverilog"])
    run(root, NO_LINUX + ["--exclude-dir", "xyz", "--tools=ghdl"])
    run(root, NO_LINUX + ["--tools"])
    run(root, NO_LINUX + ["--tools=a,,b"])
    run(root, NO_LINUX + ["--requires=iverilog"])


def test_play(root):
    """RETURN: None. 'hwut.play' in a directory that requires what no
    platform offers."""
    run(root, NO_LINUX + ["test-x.sh"], where="xyz/inner/TEST",
        face="hwut.services.lib.run.play")


if __name__ == "__main__":
    the_root = tree()
    try:
        {"directory": test_directory, "header": test_header,
         "tools": test_tools, "requires": test_requires,
         "play": test_play}[sys.argv[1]](the_root)
    finally:
        remove_tree(the_root)
    print("SUCCESS: said, the tool named; outside the wish silent.")
    print("<hwut-end>")
