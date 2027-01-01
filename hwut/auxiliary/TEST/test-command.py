#! /usr/bin/env python3
#
# @hwut {
#     title:    "A command line hwut runs: no shell, resolved by hwut, 'env { }'"
#     choices {
#         words     { requirements: ["auxiliary.command_without_shell"] }
#         refused   { requirements: ["auxiliary.command_without_shell"] }
#         resolve   { requirements: ["auxiliary.command_resolved_by_hwut"] }
#         python    { requirements: ["auxiliary.python_is_hwuts_own"] }
#         script    { requirements: ["auxiliary.script_started_by_its_first_line"] }
#         env       { requirements: ["auxiliary.env_block_of_root"] }
#         systems   { requirements: ["auxiliary.env_section_per_system"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'auxiliary/command' (intend/59 N-1 .. N-7).
         MEASURED before (72e6eaf): every command line of hwut's own ran
         as 'bash -c <line>'; on windows-latest that started the WSL
         placeholder ('System32/bash.exe') and no face got past
         'get_data'.

CHOICES:

words     a line split into words: blanks, both quotes, a backslash that
          is a character, '${NAME}' expanded inside its word.
refused   shell syntax, each sign by name; a quote left open; no word; a
          '${NAME}' stated nowhere; a program not found.
resolve   a bare name by 'env.path' before PATH, first match; a name
          with a separator from the directory the command runs in.
python    'python3' and 'python' are THE PYTHON THAT hwut RUNS WITH, not
          the first of that name on PATH (ruled 2027-01-01). MEASURED on
          'windows-latest': an environment made by 'python -m venv' holds
          'python.exe' and no 'python3.exe'; 'interpreter: "$( python3 )"'
          started the system's Python, which had no 'hwucon', and six
          cases of the demonstration's 'garage.py' ended 'no-session'.
          Here: a stand-in 'python3' first on PATH is not what hwut starts;
          one that 'env.path' of the project names is; a path written out
          is taken as written.
script    the words that start a file which states its interpreter in
          its first line alone. MEASURED before (2027-01-01,
          windows-latest): hwut handed the file itself to the system,
          which starts no file by its first line there; an hwut 1.0
          application asked '--hwut-info' read 'not a test application'
          ('test-interview.py procsitter'). Here, for Windows and for
          the other systems: '#! /usr/bin/env python3', a place written
          out, further words, a name that nothing bears, no first line.
env       'env { }' of a root: variables naming each other and the
          environment, 'path' made absolute; its faults, by position.
systems   a section per operating system in 'env { }' (C-4, 2026-12-17;
          C-5, 2026-12-20): the general values hold everywhere, a
          section '@OS.WINDOWS', '@OS.LINUX', '@OS.MACOS', '@OS.BSD',
          '@OS.QNX' states what is special there and wins, key by key --
          applied by the HWUCON parser for the system's variant (C-6);
          another system's section is left aside; a block in 'env', a
          lower-case 'windows { }' among them: refused, naming
          '@OS.WINDOWS'. The name and the variant hwut gives each system.
______________________________________________________________________________
"""
import os
import sys
import tempfile

import config                                            # noqa: F401

from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.auxiliary import command
from hwut.support.test_writing.python import stand_in  # noqa E402


def _said(action):
    """RETURN: None. What 'action()' answers, or its refusal, printed."""
    try:
        print("    %s" % (action(),))
    except command.CommandRefused as refusal:
        for i, line in enumerate(str(refusal).splitlines()):
            print("    %s%s" % ("REFUSED: " if i == 0 else "", line.strip()))


def _program(directory, name):
    """RETURN: str, an executable file 'name' made in 'directory' -- on
    every system (stand_in)."""
    return stand_in.program(directory, name, said=name)


def _root(env_text):
    """RETURN: str, a fresh root whose 'hwut { }' holds 'env_text'."""
    root = tempfile.mkdtemp(prefix="hwut-command-")
    os.makedirs(os.path.join(root, "HWUT_ROOT"))
    with open(os.path.join(root, "HWUT_ROOT", "setup.conf"), "w") as fh:
        fh.write("hwut {\n%s\n}\n" % env_text)
    return root


def words():
    env = command.CEnv((), {"TOOLS": "my tools"})
    for line in ("git rev-parse HEAD",
                 "  python3   adm/revision.py  ",
                 "tool \"a b\" 'c d' e\"f g\"h",
                 "C:\\tools\\x.exe \"C:\\Program Files\\y\" -v",
                 "tool ${TOOLS}/bin --name=${HWUT_TEST} '${TOOLS}'",
                 "tool ${EMPTY} end"):
        print("## %s" % line)
        _said(lambda: [command.expand(word, env, {"HWUT_TEST": "t.sh",
                                                  "EMPTY": ""})
                       for word in command.word_list(line)])


def refused():
    for line in ("git describe | cut -c1-8", "make && ./fixture open",
                 "echo x; echo y", "tool > out.txt", "tool < in.txt",
                 "tool $(other)", "tool `other`", "tool $HOME",
                 "ls *.c", "ls a?.c", "tool \"a b", "   "):
        print("## %s" % line)
        _said(lambda: command.word_list(line))
    print("## a name stated nowhere")
    _said(lambda: command.expand("${HWUT_NO_SUCH_NAME}/bin"))
    print("## a program not found")
    _said(lambda: command.argv("hwut-no-such-program x", os.getcwd(),
                               command.NO_ENV))


def resolve():
    base = tempfile.mkdtemp(prefix="hwut-command-")
    try:
        first  = os.path.join(base, "first")
        second = os.path.join(base, "second")
        for directory in (first, second): _program(directory, "tool")
        _program(second, "other")
        _program(os.path.join(base, "work", "sub"), "local")
        with open(os.path.join(first, "data"), "w") as fh: fh.write("x")
        env  = command.CEnv((first,), {})
        work = os.path.join(base, "work")
        def shown(label, name, env, path):
            answer = command.resolve(name, work, env, path)
            print("    %-34s %s" % (label, None if answer is None
                  else stand_in.shown(os.path.relpath(answer, base))))
        shown("env.path before PATH",        "tool",  env, second)
        shown("PATH where env.path has none", "other", env, second)
        shown("PATH alone",                  "tool",  command.NO_ENV, second)
        shown("nowhere",                     "tool",  command.NO_ENV, "")
        shown("a file that cannot be started", "data", env, "")
        shown("with a separator: from cwd",  "sub/local", env, second)
        shown("with a separator: never searched", "sub/tool", env, second)
        print("## run: the program started, no shell between")
        result = command.run("tool '| not a pipe'", work, env)
        print("    %s %r" % (result.returncode, result.stdout))
    finally:
        remove_tree(base, ignore_errors=True)


def python():
    base = tempfile.mkdtemp(prefix="hwut-command-")
    try:
        other   = os.path.join(base, "other")
        project = os.path.join(base, "project")
        for directory in (other, project):
            for name in ("python3", "python"): _program(directory, name)
        work = os.path.join(base, "work"); os.makedirs(work)
        def shown(label, name, env, path):
            answer = command.resolve(name, work, env, path)
            own_f  = answer is not None and os.path.samefile(answer,
                                                             sys.executable)
            print("    %-44s %s" % (label, "the Python that hwut runs with"
                  if own_f else None if answer is None
                  else stand_in.shown(os.path.relpath(answer, base))))
        for name in ("python3", "python"):
            print("## %s" % name)
            shown("another of that name first on PATH", name,
                  command.NO_ENV, other)
            shown("none of that name on PATH", name, command.NO_ENV, "")
            shown("'env.path' of the project names one", name,
                  command.CEnv((project,), {}), other)
        print("## written with a path: taken as written")
        shown("../other/python3", "../other/python3", command.NO_ENV, "")
        print("## another interpreter is searched as before")
        _program(other, "perl")
        shown("perl", "perl", command.NO_ENV, other)
    finally:
        remove_tree(base, ignore_errors=True)


def env():
    os.environ["HWUT_TEST_HOME"] = "/home/x"
    for label, text in (
        ("no env",        ""),
        ("variables and path",
         '    env { TOOLS: "${HWUT_TEST_HOME}/tools"\n'
         '          BIN:   "${TOOLS}/bin"\n'
         '          path:  ["adm/tools", "${BIN}"] }'),
        ("no block",      '    env: "x"'),
        ("path no list",  '    env { path: "adm/tools" }'),
        ("variable no string", '    env { N: 3 }'),
        ("a name stated nowhere", '    env { A: "${HWUT_NO_SUCH_NAME}" }'),
        ("a variable stated below its use",
         '    env { A: "${B}"\n          B: "x" }'),
        #  A FAULT OF THE PARSER IS NOT DROPPED (b259a74): the section of
        #  a system nobody declared was left out, the block read as whole.
        ("a section of no system",
         '    env { A: "x"\n          @OS.WINDOWZ { A: "y" } }')):
        root = _root(text)
        try:
            print("## %s" % label)
            try:
                answer = command.project_env(root)
                for directory in answer.path_tuple:
                    print("    path  %s" % (os.path.relpath(directory, os.path.realpath(root))
                          .replace(os.sep, "/")
                          if directory.startswith(os.path.realpath(root))
                          else os.path.splitdrive(directory)[1].replace(os.sep, "/")))
                for name, value in answer.variable_db.items():
                    print("    %-5s %s" % (name, value))
                if answer == command.NO_ENV: print("    (empty)")
            except command.CommandRefused as refusal:
                print("    REFUSED: %s" % refusal)
        finally:
            remove_tree(root, ignore_errors=True)


def systems():
    print("## the name of each system")
    for platform in ("linux", "win32", "cygwin", "darwin", "freebsd14",
                     "openbsd7", "netbsd", "dragonfly6", "qnx", "sunos5"):
        print("    %-12s %-8s %s" % (platform, command.system_name(platform),
                                     command.system_variant(platform)))
    text = ('    env { PYTHON: "python3"\n'
            '          TOOLS:  "tools"\n'
            '          BIN:    "${TOOLS}/bin"\n'
            '          EXE:    ""\n'
            '          path:   ["adm/tools"]\n'
            '          @OS.WINDOWS { PYTHON: "python"\n'
            '                     TOOLS:  "C:/tools"\n'
            '                     EXE:    ".exe" }\n'
            '          @OS.MACOS   { path: ["adm/tools", "adm/mac"] } }')
    for system in ("LINUX", "WINDOWS", "MACOS", "BSD"):
        root = _root(text)
        try:
            print("## on %s" % system)
            answer = command.project_env(root, system)
            for directory in answer.path_tuple:
                print("    path   %s" % os.path.relpath(
                          directory, os.path.realpath(root)).replace(os.sep, "/"))
            for name, value in answer.variable_db.items():
                print("    %-6s %s" % (name, value))
        finally:
            remove_tree(root, ignore_errors=True)
    for label, text in (
        ("a block in 'env'",
         '    env { tools { PYTHON: "python" } }'),
        ("a section written as before 2026-12-20, lower case",
         '    env { linux { PYTHON: "python3" } }'),
        ("a block, adapted by this system's section",
         '    env { deep { A: "x" }, @OS.LINUX { deep { A: "y" } } }')):
        root = _root(text)
        try:
            print("## %s" % label)
            try:
                command.project_env(root, "LINUX")
                print("    taken")
            except command.CommandRefused as refusal:
                print("    REFUSED: %s" % refusal)
        finally:
            remove_tree(root, ignore_errors=True)


def script():
    """RETURN: None. What 'script_argv' answers, by first line and system."""
    directory = tempfile.mkdtemp(prefix="hwut-command-")
    try:
        def shown(word):
            """RETURN: str, 'word' without what is this machine's."""
            if word == sys.executable or word == command.own_python("python3"):
                return "<hwut's Python>"
            if os.path.isabs(word) and os.path.dirname(word) != directory:
                #  The name, without what a program is called on Windows
                #  ('sh.EXE').
                name = os.path.basename(word)
                if os.name == "nt": name = os.path.splitext(name)[0]
                return "<on PATH>/%s" % name
            return word.replace(directory + os.sep, "<dir>/")
        for title, first in (
                ("'env' and a name",        "#! /usr/bin/env python3\n"),
                ("a place written out",     "#!/bin/sh\n"),
                ("further words",           "#! /usr/bin/env sh -e\n"),
                ("a name that nothing bears", "#! /opt/no-such-program-x\n"),
                ("no first line of the kind", "print(1)\n"),
                ("'env' and nothing",       "#! /usr/bin/env\n")):
            path = os.path.join(directory, "app")
            with open(path, "w") as fh: fh.write(first + "x\n")
            print("%s:" % title)
            for system, name in (("nt", "Windows"), ("posix", "elsewhere")):
                print("    %-10s %s" % (name, " ".join(
                    shown(w) for w in command.script_argv(path, directory,
                                                          system=system))))
        print("a file that is not there:")
        print("    Windows    %s" % " ".join(shown(w) for w in
              command.script_argv(os.path.join(directory, "gone"), directory,
                                  system="nt")))
    finally:
        remove_tree(directory, ignore_errors=True)


if __name__ == "__main__":
    {"script": script, "systems": systems, "words": words, "refused": refused,
     "resolve": resolve, "env": env, "python": python}[sys.argv[1]]()
    print("<hwut-end>")
