#! /usr/bin/env python3
#
# @hwut {
#     title:    "hwut.support <language>: the support and its demonstration, written out and importable (E-217)"
#     #  each choice builds and runs a whole demonstration, twice
#     caps { toolbox { local { timeout_sec: 1800, cpu_sec: 7200, memory_mb: 8192, file_size_mb: 512, child_process_max_n: 512, disk_mb: 8192 },
#                      linux { timeout_sec: 1800, cpu_sec: 7200, memory_mb: 8192, file_size_mb: 512, child_process_max_n: 512, disk_mb: 8192 } } }
#     given { boxed: "$( %{call.python} test-support.py %{choice} )" }   # the whole test, where the language is
#     #  THE MAKE IT IMPORTABLE LINES ARE THE SYSTEM'S (intend/59 N-18): sh on
#     #  POSIX, PowerShell on Windows -- one line of either is the other.
#     tolerance { eq_pattern: ["(?:export [A-Za-z_][A-Za-z0-9_]*=|\\$env:[A-Za-z_][A-Za-z0-9_]* = )[^\\n]*",
#                              "(?:\\(cd \\S+ && npm install\\)|Push-Location \\S+; npm install; Pop-Location)",
#                              "rustc --edition 2021 [^\\n]*lib\\.rs\"?"] }
#     choices {
#         faces      { requirements: ["services.lib.support.faces"] }
#         refused    { requirements: ["services.lib.support.refused"] }
#         python     { requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         perl       { tools: ["python", "perl"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         c          { tools: ["python", "gcc"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         cpp        { tools: ["python", "gcc"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         java       { tools: ["python", "java"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         rust       { tools: ["python", "rustc"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         go         { tools: ["python", "go"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         node       { tools: ["python", "node"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         verilog    { tools: ["python", "verilator"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         vhdl       { tools: ["python", "ghdl"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         bash       { requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         powershell { tools: ["python", "pwsh"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"]
#                      caps { toolbox { linux { file_size_mb: 2097152 } } } }   # .NET maps a 2 TiB file (W^X), as the demonstration says
#         erlang     { tools: ["python", "erlang"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         guile      { tools: ["python", "guile"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         haskell    { tools: ["python", "ghc"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         prolog     { tools: ["python", "swipl"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         fortran    { tools: ["python", "gfortran"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         python-vterm { requirements: ["services.lib.support.written"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwut.support <language> <dir>' -- what it writes, what it says,
         and that what it says is enough.

    faces       'hwut.support' offers the languages of LANGUAGES.conf, each
                with a title and a demonstration; a word naming none is
                refused with the list.
    refused     a directory not empty, one word, three words. ('hwut.demo.
                python', retired, left the wheel on 2026-12-19, N-13.)
    python-vterm  the terminal demonstration of the python port (intend/59
                N-13): its own root announces and probes 'libvterm'.
    <language>  (1) the face writes '<dir>'; its words are shown with
                '<dir>' for the place. The written demonstration runs, its
                MAKE IT IMPORTABLE lines applied (most languages need none
                for it; node needs its 'npm install'). (2) Written again
                with its marked line pointing nowhere, every variable the
                MAKE IT IMPORTABLE lines set first unset, and only those lines
                applied, the demonstration runs again: the lines are all a
                test of one's own needs. 'nowhere' is a path in the test's
                own temporary directory, which is checked not to stand.
                'cases: ((N))' is what hwut selects there, 'RESULTS: ((N))
                ok' what passed or was not run on this system; a '##' line
                names what was not run (intend/59 N-34).
                THE WHOLE TEST RUNS WHERE THE LANGUAGE IS, in the container
                ('boxed' above; ruled 2026-12-24, spec/63 E-2): the tree it
                writes and the hwut that runs it find the language there as
                on a person's machine. Where no toolbox has it, the choice
                is skipped. Python and bash need nothing and run here.
                MEASURED before: with the tools of the host, three choices
                red and six skipped on one machine, others on the next.
______________________________________________________________________________
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

import config                                               # noqa: F401
HWUT = config.HWUT_DIRECTORY
BIN  = os.path.join(HWUT, "bin")
sys.path.insert(0, os.path.dirname(HWUT))
from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.services.lib.support import core                  # noqa: E402
from hwut.services._launch import face_argv, face_env       # noqa: E402
from hwut.auxiliary.shown_path import root_masked           # noqa: E402

EXPORT_RE = re.compile(r"\bexport\s+([A-Za-z_][A-Za-z0-9_]*)="
                       r"|\$env:([A-Za-z_][A-Za-z0-9_]*)\s*=")
WINDOWS_F = os.name == "nt"   # the lines are PowerShell's there (N-18)
RESULT_RE = re.compile(r"^RESULTS: (\d+) ok, (\d+) fail")
NOT_PROVIDED_RE  = re.compile(r"NOT PROVIDED(?:.*? missing \()?(.*?)\)?; (\d+) case\(s\) skipped")
NOT_ON_SYSTEM_RE = re.compile(r"(\d+) case\(s\) not run on this system")


def shown(text, place):
    """RETURN: str, 'text' with the path 'place' written as '<dir>', in
    every spelling (the system's, and '/' as hwut writes it)."""
    return root_masked(root_masked(text, os.path.abspath(place), "<dir>"),
                       place, "<dir>")


def set_names(line_list):
    """RETURN: list[str], the variables the MAKE IT IMPORTABLE lines set,
    sorted, once each."""
    return sorted(set(a or b for a, b in EXPORT_RE.findall("\n".join(line_list))))


def unset_line(name):
    """RETURN: str, the line that unsets 'name' in the system's shell."""
    return "Remove-Item Env:%s -ErrorAction SilentlyContinue" % name \
           if WINDOWS_F else "unset %s" % name


def results(test_dir, prologue=""):
    """
    RETURN: str, the RESULTS line of 'hwut --plain' in 'test_dir', its
            times cut off -- run by bash after 'prologue', with hwut's
            'bin/' first on PATH.
    """
    if WINDOWS_F:
        #  POWERSHELL, as a Windows user runs the lines (N-18); 'hwut' is
        #  started by its interpreter, the repository put on PYTHONPATH as
        #  a 'bin/' shim puts it (N-17).
        script = ("%s\nSet-Location '%s'\n"
                  "$env:PYTHONPATH = '%s' + $(if ($env:PYTHONPATH) "
                  "{ ';' + $env:PYTHONPATH })\n"
                  "& '%s' -m hwut.services._launch hwut --plain 2>&1"
                  % (prologue, test_dir, os.path.dirname(HWUT),
                     sys.executable))
        argv = [shutil.which("pwsh") or "powershell", "-NoProfile",
                "-Command", script]
        env  = dict(os.environ)
    else:
        script = "%s\ncd '%s' && hwut --plain 2>&1" % (prologue, test_dir)
        argv = ["bash", "-c", script]
        env  = dict(os.environ,
                    PATH=BIN + os.pathsep + os.environ.get("PATH", ""))
    done = subprocess.run(argv, capture_output=True, text=True, env=env)
    for line in done.stdout.splitlines():
        m = RESULT_RE.match(line)
        if not m: continue
        ok_n, fail_n = (int(x) for x in m.groups())
        not_run_list = not_run(done.stdout)
        #  NOT RUN HERE COUNTS WITH 'ok' (intend/59 N-34): the number is the
        #  same on every system, the cases left out are named in a comment,
        #  which the compare does not weigh (compare MANUAL, 'Comment').
        text = "RESULTS: ((%i)) ok, %i fail" % (ok_n + sum(n for n, _ in not_run_list),
                                                fail_n)
        for n, reason in not_run_list:
            text += "\n   ## not run here, %i: %s" % (n, reason)
        return text
    return "NO RESULTS -- %s" % (done.stdout + done.stderr).strip()[-400:]


def not_run(stdout):
    """
    RETURN: list of (int, str), per NOTE of a run's 'stdout' that says cases
            were not run on this system -- a tool not provided, a section
            '@OS.<SYSTEM> { skip }' -- their number and the reason it gives;
            empty where every case ran.
    """
    result = []
    for line in stdout.splitlines():
        m = NOT_PROVIDED_RE.search(line)
        if m: result.append((int(m.group(2)), m.group(1)))
        m = NOT_ON_SYSTEM_RE.search(line)
        if m: result.append((int(m.group(1)), "'@OS { skip }' in hwut.conf"))
    return result


def declared_n(test_dir):
    """RETURN: int, the number of cases hwut selects in 'test_dir' --
    'hwut.report.list', which runs none: the count stands apart from the
    run it is set against."""
    done = subprocess.run(face_argv("hwut.report.list"), cwd=test_dir,
                          capture_output=True, text=True, env=face_env())
    return len([line for line in done.stdout.splitlines() if line.strip()])


def face(*word_list, merged_f=False):
    """RETURN: CompletedProcess, 'hwut.support' run with 'word_list'.
    'merged_f': its talk -- the NOTE under MAKE IT IMPORTABLE -- stands in
    'stdout' where the face said it (intend/55 o-1: the splitter flushes
    stdout before every line of talk)."""
    #  THE INTERPRETER NAMED, no shim (intend/59 N-16, o-8).
    return subprocess.run(face_argv("hwut.support") + list(word_list),
                          stdout=subprocess.PIPE, text=True, env=face_env(),
                          stderr=subprocess.STDOUT if merged_f
                                 else subprocess.PIPE)


def test_faces():
    db = core.language_db(HWUT)
    demo_set = set(n for n in os.listdir(os.path.join(HWUT, "support", "demo"))
                   if os.path.isdir(os.path.join(HWUT, "support", "demo", n,
                                                 "TEST")))
    print("languages:  %i" % len(db))
    print("titled:     all: %s" % all(entry["title"] for entry in db.values()))
    print("a demonstration each: %s" % (set(db) <= demo_set))
    done = face("cobol", "x")
    print("hwut.support cobol <dir> -> exit %i" % done.returncode)
    #  A REFUSAL IS TALK, ON STDERR (intend/55 o-1).
    print("    %s" % done.stderr.splitlines()[0])
    print("    the list is the languages: %s"
          % (done.stderr.split("the languages: ")[-1].split(";")[0].strip()
             == ", ".join(db)))


def test_refused():
    root = tempfile.mkdtemp(prefix="hwut_support_refused_")
    try:
        with open(os.path.join(root, "x"), "w") as fh: fh.write("x\n")
        for word_list in (["python", root], ["python"],
                          ["python", root, "three"]):
            done = face(*word_list)
            print("hwut.support %s -> exit %i"
                  % (shown(" ".join(word_list), root), done.returncode))
            for line in done.stderr.splitlines()[:1]:   # talk (o-1)
                print("    %s" % shown(line, root))
    finally:
        remove_tree(root, ignore_errors=True)


def test_language(language):
    root = tempfile.mkdtemp(prefix="hwut_support_%s_" % language)
    try:
        place = os.path.join(root, "as-written")
        done  = face(language, place, merged_f=True)
        print("-- hwut.support %s <dir>   (exit %i)" % (language,
                                                       done.returncode))
        for line in done.stdout.splitlines():
            print("   %s" % shown(line, place))
        if done.returncode != 0: return
        print("   <dir>: %s" % " ".join(sorted(os.listdir(place))))
        bare    = os.path.join(root, "bare")
        nowhere = os.path.join(root, "hwut-support-not-here")
        assert not os.path.exists(nowhere)
        test, entry = core.written(language, bare, replacement=nowhere)
        print("   cases: ((%i))" % declared_n(os.path.join(place, "TEST")))
        print("-- as written, the MAKE IT IMPORTABLE lines applied")
        print("   %s" % results(os.path.join(place, "TEST"), "\n".join(
              l.replace("<dir>", os.path.abspath(place)) for l in entry["use"])))
        #  PATH is kept: without it nothing runs; the fallback is then the
        #  only other way to the support, and it points nowhere.
        name_set = [n for n in set_names(entry["use"]) if n != "PATH"]
        prologue = "\n".join([unset_line(n) for n in name_set]
                             + [l.replace("<dir>", os.path.abspath(bare))
                                for l in entry["use"]])
        print("-- the marked line pointing nowhere; unset: %s; then only the "
              "MAKE IT IMPORTABLE lines" % (" ".join(name_set) or "nothing"))
        print("   %s" % results(test, prologue))
        if language == "python":
            #  THE PACKAGE 'hwut' stays reachable, BEHIND the copy -- as it
            #  is where hwut is installed: the copy's 'hwucon' IS
            #  hwut's own, by the package name (ruled 2026-12-14). The
            #  source tree's 'support/' is on no path. MEASURED 2026-12-15:
            #  with PYTHONPATH unset alone, the check failed wherever hwut
            #  is reached by PYTHONPATH and not installed (the CI runner).
            probe = ("from hwut_runner import HwutRunner; import hwucon, "
                     "hwut_fsm, space_iterator, deterministic_random, "
                     "deterministic_timeline; print('the copy imports')")
            if WINDOWS_F:
                argv = [shutil.which("pwsh") or "powershell", "-NoProfile",
                        "-Command",
                        "%s\n$env:PYTHONPATH = $env:PYTHONPATH + ';%s'\n"
                        "Set-Location /\n& '%s' -c \"%s\""
                        % (prologue, os.path.dirname(HWUT), sys.executable,
                           probe)]
            else:
                argv = ["bash", "-c", "%s\nexport PYTHONPATH=\"$PYTHONPATH:%s\"\n"
                        "cd / && python3 -c \"%s\""
                        % (prologue, os.path.dirname(HWUT), probe)]
            check = subprocess.run(
                argv, capture_output=True, text=True,
                env={k: v for k, v in os.environ.items()
                     if k != "PYTHONPATH"})
            print("   %s" % (check.stdout.strip() or check.stderr.strip()[-300:]))
    finally:
        remove_tree(root, ignore_errors=True)


choice = sys.argv[1]
if   choice == "faces":   test_faces()
elif choice == "refused": test_refused()
else:                     test_language(choice)
print("<hwut-end>")
