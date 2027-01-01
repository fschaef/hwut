#! /usr/bin/env python3
#
# @hwut {
#     title:   "The census that hwut spreads itself: its runners, its workflow (spec/63 S-5c, spec/88 S-3)"
#     choices {
#         runners  { requirements: ["adm.census_hosts_stand"] }
#         workflow { requirements: ["adm.census_hosts_stand"] }
#         red      { requirements: ["adm.gh_red_of_report"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHAT '.github/workflows/census-hosts.yml' STANDS ON, ASKED OF THE
         TREE. The workflow runs on GitHub alone; what it calls is here, and
         a face or an option that is renamed here would break it there
         without a red case.

CHOICES: runners, workflow, red;

runners   the word 'RUNNERS' of the workflow, read by hwut's own reader for
          this root: it reads; every runner answers by a report -- nothing
          of it is started from the job that collects; every runner
          provides every tool of 'HWUT_ROOT/toolbox.conf'; a case that needs
          none goes to a runner too, and no case is left to the job that
          collects. How many runners there are is not said: more or fewer
          is a word of the workflow and no change of a nominal.
          MEASURED before (main 9afcf359): 1891 of 3344 cases needed no
          tool and ran in the job that collects, 10 to 17 minutes long.
workflow  every face that the workflow calls stands in 'bin/'; every option
          that it passes to a face stands in the help of that face; no
          hosts file is named to a face; its three jobs
          are 'plan', 'host' and 'collect', each needing the one before.
          The durations of the last run (spec/88 3.11): the file that the
          cut reads is the one that the last job writes, and its key is
          the same where it is kept and where it is fetched.
red       'adm/gh/red-of-report.py': the workflow calls it; of a report with
          three records, one of them red, it names that one and has
          'hwut.diff' say it in its directory (a stand-in here, which says
          how and where it was called); a report without a red record; a
          file that is no report; no word.
          MEASURED before (2026-12-29, 'census-hosts' of 94b140e9): a case
          red on a host was a name in the log of 'collect', and what it
          had printed was to be read nowhere.
______________________________________________________________________________
"""
import os
import re
import subprocess
import sys

HERE     = os.path.dirname(os.path.abspath(__file__))
HWUT     = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.dirname(HWUT))
from hwut.engine.orchestrator.exploration.hosts_conf import HostsRefused  # noqa E402
from hwut.engine.orchestrator.exploration.tools_conf import tool_db_of     # noqa E402
from hwut.engine.platforms                           import LOCAL         # noqa E402
from hwut.services.lib                               import hosts_word    # noqa E402
from hwut.services._launch      import face_argv, face_env        # noqa E402

WORKFLOW = os.path.join(os.path.dirname(HWUT), ".github", "workflows",
                        "census-hosts.yml")


def said(sentence, good_f):
    """RETURN: None. 'sentence', and whether it holds."""
    print("  %-62s %s" % (sentence, "yes" if good_f else "NO"))


def test_runners():
    """RETURN: None. See the head of this file."""
    with open(WORKFLOW, encoding="utf-8") as handle:
        found = re.search(r"^  RUNNERS:\s*(\S+)\s*$", handle.read(),
                          re.MULTILINE)
    said("the workflow states its runners", found is not None)
    if found is None: return
    try:
        hosts = hosts_word.runners_said(found.group(1), HWUT)
    except HostsRefused as refused:
        print("REFUSED: %s" % refused)
        return
    tool_set = set(tool_db_of(HWUT)[0].path_tuple())
    name_tuple = tuple(host.name for host in hosts.host_tuple)
    said("they read as runners of this root", bool(name_tuple))
    said("every runner answers by a report",
         hosts.reported_tuple() == name_tuple)
    said("every runner provides every tool of the toolbox",
         all(set(hosts.tools_of(name)) == tool_set for name in name_tuple))
    said("a case that needs no tool goes to a runner",
         hosts.toolless_tuple == name_tuple)
    said("nothing is left to the job that collects",
         not hosts.tools_of(LOCAL) and LOCAL not in hosts.toolless_tuple)


def command_list():
    """RETURN: list of (str, list of str), per call of a face in a 'run' of
    the workflow: the face ('hwut.plan') and the options passed to it."""
    found = []
    for line in open(WORKFLOW, encoding="utf-8"):
        if line.lstrip().startswith("#"): continue
        for match in re.finditer(r"bin/(hwut[.\w]*)([^|>;\n]*)", line):
            found.append((match.group(1),
                          re.findall(r"(?<![\w-])--[a-z][a-z-]*",
                                     match.group(2))))
    return found


def help_of(face):
    """RETURN: str, what '<face> --help' says, the face started as on every
    system ('face_argv', intend/59 N-17); None where no such face stands."""
    argv = face_argv(face)
    if argv is None: return None
    done = subprocess.run(argv + ["--help"], capture_output=True, text=True,
                          timeout=600,   # a wall clock stops what never ends
                          env=face_env())
    return done.stdout + done.stderr


def test_workflow():
    """RETURN: None. See the head of this file."""
    text = open(WORKFLOW, encoding="utf-8").read()
    option_db = {}
    for face, option_list in command_list():
        option_db.setdefault(face, set()).update(option_list)
    for face in sorted(option_db):
        help_text = help_of(face)
        if help_text is None:
            print("  %-28s NO SUCH FACE in 'bin/'" % face)
            continue
        missing = sorted(option for option in option_db[face]
                         if option not in help_text)
        print("  %-28s %s" % (face, "stands%s" % (
              "; its help does not know: %s" % ", ".join(missing)
              if missing else "".join(", with %s" % option
                                      for option in sorted(option_db[face])))))
    said("no hosts file is named to a face",
         not re.search(r"bin/hwut[.\w]*[^|>;\n]*\.conf|^\s*HOSTS:", text,
                       re.MULTILINE))
    durations  = set(re.findall(r'--durations="\$RUNNER_TEMP/([^"]*)"', text))
    cache_list = re.findall(r"actions/cache/(\w+)@.*?path: \$\{\{ runner\.temp "
                            r"\}\}/(\S+).*?key: (.*?)\n", text, re.DOTALL)
    said("the durations read are the whole report that was kept",
         [name for name, _, _ in cache_list] == ["restore", "save"]
         and {path for _, path, _ in cache_list} == durations
         and len({key for _, _, key in cache_list}) == 1)
    text     = text[text.index("\njobs:\n"):]
    job_list = re.findall(r"^  (\w[\w-]*):\s*$", text, re.MULTILINE)
    needs_db = dict(re.findall(r"^  (\w[\w-]*):\s*\n\s+needs:\s*(.+)$", text,
                               re.MULTILINE))
    print("  its jobs: %s" % ", ".join(
          "%s%s" % (job, " (needs %s)" % needs_db[job] if job in needs_db
                    else "") for job in job_list))


def record(test, choice, ok_f):
    """RETURN: str, a line of a report: the record of the case 'test'
    'choice' of 'one/TEST', its stdout agreeing with the nominal or not."""
    import json
    return json.dumps({"kind": "platform.record", "directory": "one/TEST",
                       "test": test, "choice": choice,
                       "subjects": {"stdout": ok_f}}) + "\n"


def test_red():
    """RETURN: None. See the head of this file."""
    import shutil
    import tempfile
    text = open(WORKFLOW, encoding="utf-8").read()
    said("the workflow calls it for the report of a host",
         "adm/gh/red-of-report.py" in text)
    root = tempfile.mkdtemp(prefix="hwut_red_")
    os.makedirs(os.path.join(root, "bin"))
    os.makedirs(os.path.join(root, "one", "TEST"))
    with open(os.path.join(root, "bin", "hwut.diff"), "w") as handle:
        handle.write('#! /bin/sh\necho "    hwut.diff $* -- in $(basename '
                     '$(dirname $PWD))/$(basename $PWD)"\n')
    os.chmod(os.path.join(root, "bin", "hwut.diff"), 0o755)
    head = '{"kind": "report.head", "host": "r1"}\n'
    done = '{"kind": "plan.done", "exit": 0}\n'
    for name, body in (
            ("red.report",   head + record("test-a.sh", "x", True)
                             + record("test-a.sh", "y", False)
                             + record("test-b.sh", None, False) + done),
            ("green.report", head + record("test-a.sh", "x", True) + done),
            ("none.report",  "no JSON\n")):
        with open(os.path.join(root, name), "w") as handle: handle.write(body)
    script = os.path.join(HWUT, "adm", "gh", "red-of-report.py")
    for word_list in (["red.report"], ["green.report"], ["none.report"],
                      ["absent.report"], []):
        ran = subprocess.run([sys.executable, script] + word_list, cwd=root,
                             capture_output=True, text=True, timeout=600)
        print("$ red-of-report.py %s   [exit %i]"
              % (" ".join(word_list), ran.returncode))
        for line in (ran.stdout + ran.stderr).splitlines():
            print("    %s" % line.split(": Expecting")[0]
                               .split(": [Errno")[0])
    shutil.rmtree(root)


if __name__ == "__main__":
    {"runners": test_runners, "workflow": test_workflow,
     "red": test_red}[sys.argv[1]]()
    print("<hwut-end>")
