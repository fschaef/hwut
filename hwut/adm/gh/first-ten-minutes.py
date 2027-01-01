#! /usr/bin/env python3
#  SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
"""
THE FIRST TEN MINUTES, AS A NEWCOMER HAS THEM (intend/59 N-13: "It is
important that the first ten minutes go well"). One empty environment, what
PyPI gives, and the commands a person types:

    pip install --pre hwut
    hwut.support <language> demo       the demonstration of a language
    cd demo/TEST && hwut --plain       every case of it
    a first test of one's own          from an empty directory to green

    first-ten-minutes.py <work directory> [--wheel <file>] [<language> ...]

'--wheel <file>' installs that wheel in place of PyPI's hwut: the walk of
a commit, before it is released.

Every command is started THROUGH THE SYSTEM'S SHELL, as typed ('cmd' on
Windows): what a person meets there is what is measured. No step ends the
walk; each is written as one row,

    <system> | <language> | <step> | <exit> | <seconds> | <what it said>

and under the table the last lines of every step that did not end as a first
run should. The exit is 1 where a step did not, 0 else.

Nothing of hwut is imported: this file runs where hwut is not yet.
"""
import os
import subprocess
import sys
import time
import venv

TAIL_N = 90         # lines shown of a step that did not end as it should
HEAD_N = 8          # lines shown of a stderr or a build's log

#  language -> (file of the first own test, its text, further files)
OWN_DB = {
    "python": ("test-hello.py",
               '# @hwut { title: "Hello" }\n'
               'print("hello")\n'
               'print("<hwut-end>")\n', {}),
    "bash":   ("test-hello.sh",
               '# @hwut { title: "Hello" }\n'
               'echo hello\n'
               'echo "<hwut-end>"\n', {}),
    "c":      ("test-hello.c",
               '/* @hwut { title: "Hello"\n'
               ' *         build { framework: "make", target: "%.exe" } } */\n'
               '#include <stdio.h>\n'
               'int main(void) { printf("hello\\n<hwut-end>\\n"); return 0; }\n',
               {"Makefile": "%.exe: %.c\n\t$(CC) -o $@ $<\n"}),
}


class Walk:
    """The rows of one walk, and where its commands find hwut."""

    def __init__(self, work):
        self.work     = os.path.abspath(work)
        self.system   = {"win32": "windows", "darwin": "macos"}.get(
                            sys.platform, "linux")
        self.row_list = []               # (language, step, exit, sec, said)
        self.bad_list = []               # (language, step, command, text)
        self.shown_list = []             # the same, of what was only shown
        self.env      = dict(os.environ)

    def environment_made(self):
        """RETURN: None. An empty environment stands in '<work>/env', and
        its programs come first on PATH, as after 'activate'."""
        home = os.path.join(self.work, "env")
        venv.create(home, with_pip=True)
        scripts = os.path.join(home, "Scripts" if os.name == "nt" else "bin")
        self.env["PATH"] = scripts + os.pathsep + self.env.get("PATH", "")
        self.env.pop("PYTHONPATH", None)
        self.env["VIRTUAL_ENV"] = home

    def step(self, language, name, command, cwd, good=(0,), said=None):
        """RETURN: (int, str), the exit and the output of 'command', typed
        into the system's shell in 'cwd'. One row is noted; the step is bad
        where its exit is none of 'good'."""
        start = time.time()
        try:
            done = subprocess.run(command, shell=True, cwd=cwd, env=self.env,
                                  stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, timeout=1800)
            code, text = done.returncode, done.stdout.decode("utf-8",
                                                             "replace")
        except subprocess.TimeoutExpired as raised:
            code = "timeout"
            text = (raised.stdout or b"").decode("utf-8", "replace")
        text = text.replace("\r\n", "\n")
        word = (said or _last_line)(text)
        self.row_list.append((language, name, code, time.time() - start,
                              word))
        if code not in good:
            self.bad_list.append((language, name, command, text))
        return code, text

    def evidence_shown(self, language, test_dir):
        """RETURN: None. What the red cases of 'test_dir' left stands under
        the table: the first lines of every case's stderr ('OUT/*.err') and
        of every build's log ('TMP/build-*.log'). No row, no judgement."""
        line_list = []
        for sub, tail in (("OUT", ".err"), ("TMP", ".log")):
            home = os.path.join(test_dir, sub)
            if not os.path.isdir(home): continue
            for name in sorted(os.listdir(home)):
                if not name.endswith(tail): continue
                with open(os.path.join(home, name), encoding="utf-8",
                          errors="replace") as fh:
                    text = fh.read().replace("\r\n", "\n").rstrip("\n")
                if not text: continue
                line_list += ["-- %s/%s:" % (sub, name)]
                line_list += text.split("\n")[:HEAD_N]
        self.shown_list.append((language, "what its red cases left", test_dir,
                                "\n".join(line_list)))

    def path_shown(self, language, test_dir):
        """RETURN: None. Where a bash finds 'hwut.pype' stands under the
        table: what it answers, typed into the system's shell, and the
        files 'hwut*' that the environment's program directory holds.
        No row, no judgement: a measurement for the system where the
        demonstration's 'protocol.sh' does not find the face (intend/59).
        MEASURED 2026-12-31 on 'windows-latest': neither 'hwut.pype' nor
        'hwut.pype.exe' is found with that directory first on PATH."""
        #  AND WHICH PYTHON HAS 'hwucon': the environment's 'python', or the
        #  'python3' that PATH finds (MEASURED 2027-01-01: the system's).
        asked = ("command -v hwut.pype; command -v hwut.pype.exe; "
                 "command -v hwut; command -v python; command -v python3; "
                 "for p in python python3; do $p -c 'import hwucon' "
                 "2> /dev/null; echo $p: import hwucon ended $?; done")
        done  = subprocess.run('bash -c "%s"' % asked, shell=True,
                               cwd=test_dir, env=self.env,
                               stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, timeout=300)
        home  = self.env["PATH"].split(os.pathsep)[0]
        text_list = ["-- typed: $ bash -c \"%s\"" % asked,
                     done.stdout.decode("utf-8", "replace")
                         .replace("\r\n", "\n").rstrip("\n"),
                     "-- the files 'hwut*' in %s:" % home,
                     " ".join(sorted(name for name in os.listdir(home)
                                     if name.lower().startswith("hwut")))]
        self.shown_list.append((language, "where a bash finds hwut.pype",
                                test_dir, "\n".join(text_list)))

    def printed(self):
        """RETURN: str, the table and, under it, what the bad steps said."""
        line_list = ["%s | %s | %s | %s | %.1f | %s"
                     % ((self.system,) + row[:3] + (row[3], row[4]))
                     for row in self.row_list]
        for language, name, command, text in self.bad_list:
            line_list += ["", "---- %s, %s, %s: $ %s"
                          % (self.system, language, name, command)]
            line_list += text.rstrip("\n").split("\n")[-TAIL_N:]
        for language, name, command, text in self.shown_list:
            line_list += ["", "---- %s, %s, %s: %s"
                          % (self.system, language, name, command), text]
        return "\n".join(line_list) + "\n"


def _last_line(text):
    """RETURN: str, the last line of 'text' that holds a word."""
    line_list = [line.strip() for line in text.split("\n") if line.strip()]
    return line_list[-1][:110] if line_list else ""


def _results_line(text):
    """RETURN: str, the line 'RESULTS: ...' of a run, without its seconds;
    else its first REFUSED, ERROR or FAULT line; else its last line."""
    line_list = [line.strip() for line in text.split("\n")]
    for line in line_list:
        if line.startswith("RESULTS:"):
            return ", ".join(part.strip() for part in line.split(",")
                             if "[sec]" not in part)
    for line in line_list:
        if line.startswith(("REFUSED", "ERROR", "FAULT")):
            return line[:110]
    return _last_line(text)


def _bash_major():
    """RETURN: int, the major version of the bash that is found on PATH;
    0, where none answers."""
    try:
        done = subprocess.run(["bash", "-c", "echo $BASH_VERSINFO"],
                              stdin=subprocess.DEVNULL, timeout=60,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return int(done.stdout.decode("ascii", "replace").strip() or 0)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return 0


def demonstration_walked(walk, language):
    """RETURN: None. 'hwut.support <language>' and the first run of what it
    wrote are noted in 'walk'."""
    home = os.path.join(walk.work, "demo-" + language)
    code, _ = walk.step(language, "hwut.support",
                        "hwut.support %s %s" % (language, home), walk.work)
    test_dir = os.path.join(home, "TEST")
    if code != 0 or not os.path.isdir(test_dir): return
    #  bash OLDER THAN 4 (macOS ships 3.2; intend/59 N-38): the cases of
    #  the bash demonstration are untested there, exit 4, and a NOTE says
    #  the version found and how a newer one is had. That is the outcome
    #  ruled; the walk installs no bash, as a newcomer has none.
    good = (4,) if language == "bash" and _bash_major() < 4 else (0,)
    code, _ = walk.step(language, "first run of the demonstration",
                        "hwut --plain", test_dir, good=good,
                        said=_results_line)
    if code != 0:
        walk.evidence_shown(language, test_dir)
        if os.name == "nt": walk.path_shown(language, test_dir)


def own_test_walked(walk, language):
    """RETURN: None. A first test of one's own, from an empty directory to
    green, is noted in 'walk': written, run (no boundary yet), the boundary
    placed as the refusal says, run (no GOOD yet), played, accepted, run."""
    name, text, extra_db = OWN_DB[language]
    home     = os.path.join(walk.work, "own-" + language)
    test_dir = os.path.join(home, "TEST")
    os.makedirs(test_dir)
    for file_name, content in dict(extra_db, **{name: text}).items():
        with open(os.path.join(test_dir, file_name), "w", newline="\n") as fh:
            fh.write(content)
    _, text = walk.step(language, "own: run in an empty directory",
                        "hwut --plain", test_dir, good=(2,),
                        said=_results_line)
    #  THE LINE THAT THE REFUSAL NAMES, typed as it stands, where it was
    #  said (intend/59, the boundary (a)); none named: the step is bad.
    line = next((each.split("=>", 1)[1].strip() for each in text.split("\n")
                 if "=> hwut.sanitize.root " in each), "exit 9")
    walk.step(language, "own: the line of the refusal", line, test_dir)
    walk.step(language, "own: run before a GOOD", "hwut --plain", test_dir,
              good=(1,), said=_results_line)
    walk.step(language, "own: hwut.play", "hwut.play %s --plain" % name,
              test_dir)
    walk.step(language, "own: hwut.accept", "hwut.accept %s" % name, test_dir)
    walk.step(language, "own: run, green", "hwut --plain", test_dir,
              said=_results_line)


def main(argv):
    """RETURN: int, 0 where every step ended as a first run should, 1 else,
    2 where the call names no work directory."""
    word_list = list(argv[1:])
    wheel = None
    if "--wheel" in word_list:
        at = word_list.index("--wheel")
        wheel = os.path.abspath(word_list[at + 1])
        del word_list[at:at + 2]
    if not word_list:
        sys.stderr.write("usage: first-ten-minutes.py <work directory> "
                         "[--wheel <file>] [<language> ...]\n")
        return 2
    walk = Walk(word_list[0])
    os.makedirs(walk.work, exist_ok=True)
    walk.environment_made()
    language_list = word_list[1:] or ["python", "c", "bash"]
    if wheel is None:
        walk.step("-", "pip install --pre hwut", "pip install --pre hwut",
                  walk.work)
    else:
        walk.step("-", "pip install <the wheel of this commit>",
                  'pip install "%s"' % wheel, walk.work)
    walk.step("-", "hwut.help", "hwut.help", walk.work)
    for language in language_list:
        demonstration_walked(walk, language)
    for language in language_list:
        own_test_walked(walk, language)
    text = walk.printed()
    sys.stdout.write(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write("```\n" + text + "```\n")
    return 1 if walk.bad_list else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
