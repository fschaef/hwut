#! /usr/bin/env python3
#
# @hwut {
#     title:    "hwut.support <language>: the support and its demonstration, written out and importable (E-217)"
#     #  each choice builds and runs a whole demonstration
#     caps { timeout_sec: 1800, cpu_sec: 7200, memory_mb: 8192, file_size_mb: 512, child_process_max_n: 512, disk_mb: 8192 }
#     given { boxed: "%( dev.python test-support.py %{choice} )" }   # the whole test, where the language is
#     #  THE MAKE IT IMPORTABLE LINES ARE THE SYSTEM'S (intend/59 N-18): sh on
#     #  POSIX, PowerShell on Windows -- one line of either is the other.
#     tolerance { eq_pattern: ["(?:export [A-Za-z_][A-Za-z0-9_]*=|\\$env:[A-Za-z_][A-Za-z0-9_]* = )[^\\n]*",
#                              "(?:\\(cd \\S+ && npm install\\)|Push-Location \\S+; npm install; Pop-Location)",
#                              "rustc --edition 2021 [^\\n]*lib\\.rs\"?"] }
#     choices {
#         faces      { requirements: ["services.lib.support.faces"] }
#         refused    { requirements: ["services.lib.support.refused"] }
#         python     { requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         perl       { tools: ["dev.perl"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         c          { tools: ["dev.gcc"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         cpp        { tools: ["dev.gcc"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         java       { tools: ["dev.java"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         csharp     { tools: ["dev.dotnet"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         rust       { tools: ["dev.rustc"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         go         { tools: ["dev.go"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         node       { tools: ["dev.node"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         verilog_c_testbench { tools: ["dev.verilator"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         vhdl_c_testbench { tools: ["dev.ghdl"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         bash       { requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         powershell { tools: ["dev.pwsh"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"]
#                      caps { file_size_mb: 2097152 } }   # .NET maps a 2 TiB file (W^X), as the demonstration says
#         erlang     { tools: ["dev.erlang"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         guile      { tools: ["dev.guile"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         haskell    { tools: ["dev.ghc"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         prolog     { tools: ["dev.swipl"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         fortran    { tools: ["dev.gfortran"], execute: $"{boxed}", requirements: ["services.lib.support.written", "services.lib.support.importable"] }
#         python-vterm { requirements: ["services.lib.support.written"] }
#         bash-vterm   { requirements: ["services.lib.support.written"] }
#         c-vterm      { tools: ["dev.gcc"], execute: $"{boxed}", requirements: ["services.lib.support.written"] }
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
    python-vterm, bash-vterm, c-vterm
                the terminal demonstration of a port (intend/59 N-13): its
                own root announces and probes 'libvterm'. Every language has
                one; these three are run here -- one that needs nothing, one
                of the shell, one that is built.
    <language>  (1) the face writes '<dir>'; its words are shown with
                '<dir>' for the place. The written demonstration runs, its
                MAKE IT IMPORTABLE lines applied (most languages need none
                for it; node needs its 'npm install'). (2) Written again
                with its marked line pointing nowhere, every variable the
                MAKE IT IMPORTABLE lines set first unset, and only those lines
                applied, ONE CASE runs: the lines are all a test of one's own
                needs. 'nowhere' is a path in the test's own temporary
                directory, which is checked not to stand.
                THE ONE IS 'garage.* sizes' ('screen.* open' of a terminal
                demonstration): in most languages no other program of the
                demonstration uses the runner, and without the lines it is
                red -- but for Python's, which hwut itself brings along, and
                the terminal one in bash, which takes nothing. One case is enough, for the line is marked at ONE place
                (intend/91 V-12); (1) has run them all.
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
import json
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


def results(test_dir, prologue="", case=""):
    """
    RETURN: str, the RESULTS line of 'hwut --plain --jobs=1' in 'test_dir',
            its times cut off -- run by bash after 'prologue', with hwut's
            'bin/' first on PATH. 'case', "<file> <choice>": that one alone.

    ONE JOB, for this page holds one in the run that started it. MEASURED
    2026-12-25: without the word each language took every core for itself;
    eight at once on two cores, and 'garage.exe', 10 s alone, was cut at 60 s.
    """
    if WINDOWS_F:
        #  POWERSHELL, as a Windows user runs the lines (N-18); 'hwut' is
        #  started by its interpreter, the repository put on PYTHONPATH as
        #  a 'bin/' shim puts it (N-17).
        script = ("%s\nSet-Location '%s'\n"
                  "$env:PYTHONPATH = '%s' + $(if ($env:PYTHONPATH) "
                  "{ ';' + $env:PYTHONPATH })\n"
                  "& '%s' -m hwut.services._launch hwut --plain "
                  "--jobs=1 %s 2>&1"
                  % (prologue, test_dir, os.path.dirname(HWUT),
                     sys.executable, case))
        argv = [shutil.which("pwsh") or "powershell", "-NoProfile",
                "-Command", script]
        env  = dict(os.environ)
    else:
        script = "%s\ncd '%s' && hwut --plain --jobs=1 %s 2>&1" \
                 % (prologue, test_dir, case)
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
        if int(fail_n):
            for line in failed(test_dir): text += "\n   ## " + line
        return text
    return "NO RESULTS -- %s" % (done.stdout + done.stderr).strip()[-400:]


def failed(test_dir):
    """
    RETURN: list of str, per case that the last run in 'test_dir' failed its
            name and the reason ('hwut.report'); under the first that ran what
            differs ('hwut.diff'), 20 lines of it, and the head of a failed
            build's log.

    WHICH ONE, AND WHY: the count alone told nobody which of 27 it was, and
    the written demonstration is gone when the page ends (measured 2026-12-25:
    three censuses, three languages, each steady alone).
    """
    report = subprocess.run(face_argv("hwut.report")
                            + ["--fail", "--format=json"], cwd=test_dir,
                            capture_output=True, text=True, env=face_env())
    try:
        case_list = [case for entry in json.loads(report.stdout)
                                           ["directory_list"]
                     for case in entry["case_list"]]
    except (ValueError, KeyError):
        return ["failed: 'hwut.report' does not say: %s"
                % (report.stdout + report.stderr).strip()[-200:]]
    result = ["failed: %s -- %s" % (case["name"], case["message"])
              for case in case_list]
    for name in dict.fromkeys(case["file"] for case in case_list
                              if case["category"] == "build"):
        path = os.path.join(test_dir, "TMP", "build-%s.log" % name)
        if not os.path.isfile(path): continue
        with open(path, errors="replace") as fh:
            result += ["    " + line.rstrip() for line in fh][:4]
    ran = next((case for case in case_list if case["category"] != "build"),
               None)
    if ran is None: return result
    word_list = [word for word in (ran["file"], ran["choice"]) if word]
    done = subprocess.run(face_argv("hwut.diff") + word_list + ["--plain"],
                          cwd=test_dir, capture_output=True, text=True,
                          env=face_env())
    return result + ["    " + shown(line, os.path.dirname(test_dir))
                     for line in (done.stdout + done.stderr).splitlines()
                                 [:20]]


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


def declared(test_dir):
    """RETURN: list of str, "<file> <choice>" of every case hwut selects in
    'test_dir' -- 'hwut.report.list', which runs none: their number stands
    apart from the run it is set against."""
    done = subprocess.run(face_argv("hwut.report.list"), cwd=test_dir,
                          capture_output=True, text=True, env=face_env())
    return [line.strip().removeprefix("./") for line
            in done.stdout.splitlines() if line.strip()]


def case_on_support(case_list):
    """RETURN: str, the case of 'case_list' that stands on the support (see
    the head of this file). Raises StopIteration, where there is none: then
    the second pass would show nothing."""
    return next(case for case in case_list
                if re.match(r"garage\.\w+ sizes$|screen\.\w+ open$", case))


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
        case_list = declared(os.path.join(place, "TEST"))
        print("   cases: ((%i))" % len(case_list))
        print("-- as written, the MAKE IT IMPORTABLE lines applied")
        print("   %s" % results(os.path.join(place, "TEST"), "\n".join(
              l.replace("<dir>", os.path.abspath(place)) for l in entry["use"])))
        #  PATH is kept: without it nothing runs; the fallback is then the
        #  only other way to the support, and it points nowhere.
        name_set = [n for n in set_names(entry["use"]) if n != "PATH"]
        prologue = "\n".join([unset_line(n) for n in name_set]
                             + [l.replace("<dir>", os.path.abspath(bare))
                                for l in entry["use"]])
        case = case_on_support(case_list)
        print("-- the marked line pointing nowhere; unset: %s; then only the "
              "MAKE IT IMPORTABLE lines: %s"
              % (" ".join(name_set) or "nothing", case))
        print("   %s" % results(test, prologue, case))
        if language == "python":
            #  THE PACKAGE 'hwut' stays reachable, BEHIND the copy -- as it
            #  is where hwut is installed; 'hwucon' is the package that hwut
            #  requires. The source tree's 'support/' is on no path. MEASURED 2026-12-15:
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
