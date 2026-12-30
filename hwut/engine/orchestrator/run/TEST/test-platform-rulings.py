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
#     .            iverilog at this machine; the place 'linux' with
#                  iverilog and ghdl
#     none/TEST    test-a.sh
#     both/        tools = [ iverilog ]          test-d.sh
#     linux/       tools = [ linux.ghdl ]        test-b.sh
#     xyz/         tools = [ xyz ]   -- nobody defines it
#     xyz/inner/   hwut.conf, inherits xyz
#
# Every run is '--exclude-toolbox linux'.
#
# A TOOL THAT NOBODY DEFINES REFUSES THE RUN WHERE A DIRECTORY STATES IT
# (ruled 2026-12-26, 22:22: "a tool that no one holds is a failed
# dependency"; intend/80 F-3). So it was before S-1c (P-2, P-5: 'no platform
# offers it'); between S-1c and F-3 it skipped what needs it, exit 4, "NOTE:
# no toolbox promises 'xyz'; 1 case(s) skipped, not booked" (spec/63 section
# 3 as it stood).
#
# CHOICES: directory, header, tools, requires, play;
#
# directory  xyz/ needs xyz, which nobody defines: REFUSED, exit 2, the
#            directory and the tool named; nothing is written, also with
#            '--exclude-dir xyz': a configuration that does not read governs
#            many. Defined, and linux/, whose toolbox is not taken, silent
#            (P-6): the rest runs.
# header     two test applications' headers each need a tool that nobody
#            defines: each header is an ERROR, its cases untested, the rest
#            runs, exit 2.
# tools      the tool that a header names stands in 'linux' alone: said, and
#            not taken (intend/85 law 6).
# requires   '--toolbox iverilog' selects the runs that require it --
#            both/TEST only (P-7), the other directories are not said;
#            beside a word that leaves nothing: EMPTY; the same tool named and
#            taken out again is refused; the words of before are refused, the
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

#  What the tools are; 'sh' answers for each of them.
TOOLBOX = """toolbox {
    iverilog { doc: "Of this machine.", probe: "sh" }
    linux { doc: "A place."
            toolbox { iverilog { probe: "sh", call: "env" }
                      ghdl     { probe: "sh", call: "env" }
                      execute  { probe: "sh", call: "env" } } }
}
"""
XYZ      = 'xyz { doc: "Tool xyz.", probe: "sh" }\n'
NO_LINUX = ["--exclude-toolbox", "linux"]


def tree():
    """RETURN: str, the root of a new tree as the PURPOSE draws it."""
    root = tempfile.mkdtemp(prefix="hwut_rulings_")
    conf_db = {"": "",
               "none/": "", "both/": 'tools: ["iverilog"]',
               "linux/": 'tools: ["linux.ghdl"]',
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
    defined(root)
    for where, name in test_db.items():
        test(root, where, name, 'title: "%s"%s' % (
             name, ', execute: "%( linux.ghdl ./%.sh )"'
                   if where == "linux/TEST" else ""))
    return root


def defined(root, more=""):
    """RETURN: None. 'HWUT_ROOT/toolbox.conf' as TOOLBOX, with the entries
    'more'."""
    with open(os.path.join(root, "HWUT_ROOT", "toolbox.conf"), "w") as fh:
        fh.write(TOOLBOX.replace("toolbox {\n", "toolbox {\n" + more, 1))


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
    defined(root, XYZ)
    run(root, NO_LINUX)


def test_header(root):
    """RETURN: None. Two applications' headers requiring a tool that nobody
    defines."""
    defined(root, XYZ)
    test(root, "none/TEST", "test-h.sh", 'title: "H", tools: ["qwe"]')
    test(root, "none/TEST", "test-k.sh",
         'title: "K", tools: ["qwe"], choices: ["one", "two"]',
         ("one", "two"))
    run(root, NO_LINUX)


def test_tools(root):
    """RETURN: None. A header needing a tool of a place by its bare name."""
    defined(root, XYZ)
    test(root, "none/TEST", "test-v.sh", 'title: "V", tools: ["ghdl"]')
    run(root, NO_LINUX)


def test_requires(root):
    """RETURN: None. '--toolbox <path>' as a wish word."""
    defined(root, XYZ)
    run(root, NO_LINUX + ["--toolbox", "iverilog"])
    run(root, NO_LINUX + ["--toolbox", "linux.ghdl"])
    run(root, NO_LINUX + ["--toolbox", "linux"])
    run(root, NO_LINUX + ["--tools=iverilog"])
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
