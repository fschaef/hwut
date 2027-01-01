"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE FILE BY WHICH A SERVICE RUNS hwut (spec/88 section 6; L-11, L-15):
         made of the template of the dialect and of 'service { }' of
         'HWUT_ROOT/setup.conf', and brought to its place in the repository.

    text  = text_of("github", service_conf, directory)
    place = place_of("github", project)          CServicePlace
    said  = brought(place.path, text)            E_FileState

    template/github.yml       -> <repository>/.github/workflows/hwut.yml
    template/jenkins.groovy   -> <repository>/Jenkinsfile.hwut

THE TEMPLATE IS THE FILE, its comments and its picture with it; only its gaps are
filled, '@[NAME]@'. A gap that stands alone in its line takes as many lines as it
needs, none too. WHICH CASES RUN AND HOW THEY ARE CUT is in no gap (6.6): that
comes with the request.

THE SAME CONFIGURATION AND THE SAME hwut MAKE THE SAME TEXT, on every machine.

A FILE OF THAT NAME WHICH hwut DID NOT WRITE is somebody's own: it is not
written over (6.7). hwut knows its own by the mark at its head.
______________________________________________________________________________
"""
import json
import os
import re
from dataclasses import dataclass
from enum        import Enum, auto

from .identity import identity

MARK           = "Written by hwut from HWUT_ROOT/setup.conf"
MARK_LINE_N    = 5              # so near to the head of the file it stands
PYTHON         = "3.13"         # the one that a runner of GitHub is given
PYTHON_LEAST   = "3.11"         # hwut's own, 'adm/requirement-list.txt'
PATH_DB        = {"github":  ".github/workflows/hwut.yml",
                  "jenkins": "Jenkinsfile.hwut"}
TEMPLATE_DB    = {"github":  "github.yml", "jenkins": "jenkins.groovy"}
NUMBER_DEFAULT = 2              # of hosts, where a start says none
#  The machines of GitHub, by the system asked for. Not '-latest': which that is
#  changes one day without a change of the file.
MACHINE_DB     = {"linux": "ubuntu-24.04", "windows": "windows-2025",
                  "macos": "macos-15"}
RUNNER_OS_DB   = {"linux": "Linux", "windows": "Windows", "macos": "macOS"}
#  What marks the top of a repository.
REPOSITORY_MARK_TUPLE = (".git", ".hg", ".svn")
_GAP_RE        = re.compile(r"@\[([A-Z_]+)\]@")


class E_FileState(Enum):
    """What 'brought' found: the file stood as it should; it was written, new
    or over one of hwut's; it is somebody's own, and was left."""
    SAME    = auto()
    WRITTEN = auto()
    FOREIGN = auto()


@dataclass(frozen=True)
class CServicePlace:
    """Where the file of a dialect stands: 'path', absolute; 'shown', from the
    top of the repository; 'directory', the project's from there, '.': at the
    top."""
    path:      str
    shown:     str
    directory: str


def place_of(dialect, project):
    """
    RETURN: CServicePlace, for the repository in which the directory 'project',
            that of 'HWUT_ROOT', stands; where no mark of a repository is above
            it, the project is taken for its top.
    """
    project = os.path.realpath(project)
    top     = project
    while not any(os.path.exists(os.path.join(top, mark))
                  for mark in REPOSITORY_MARK_TUPLE):
        above = os.path.dirname(top)
        if above == top:
            top = project
            break
        top = above
    return CServicePlace(
        path      = os.path.join(top, *PATH_DB[dialect].split("/")),
        shown     = PATH_DB[dialect],
        directory = os.path.relpath(project, top).replace(os.sep, "/"))


def text_of(dialect, service, directory):
    """
    RETURN: str, the file by which the service 'dialect' runs hwut for the
            project in 'directory' ('CServicePlace.directory'), as the
            CServiceConf 'service' wants it.
    """
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "template", TEMPLATE_DB[dialect]),
              encoding="utf-8") as handle:
        template = handle.read()
    return _filled(template, {"github":  _github_gap_db,
                              "jenkins": _jenkins_gap_db}[dialect](
                                  service, directory))


def brought(path, text):
    """RETURN: E_FileState; the file 'path' holds 'text', but for FOREIGN."""
    try:
        with open(path, encoding="utf-8", newline="") as handle:
            stands = handle.read()
    except FileNotFoundError:
        stands = None
    except UnicodeDecodeError:
        return E_FileState.FOREIGN
    if stands is not None:
        #  A checkout on Windows may have given the lines another end.
        if stands.replace("\r\n", "\n") == text: return E_FileState.SAME
        if not any(MARK in line
                   for line in stands.splitlines()[:MARK_LINE_N]):
            return E_FileState.FOREIGN
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    return E_FileState.WRITTEN


def _filled(template, gap_db):
    """RETURN: str, 'template' with the values of 'gap_db' in its gaps: a str
    within a line; a list of str in the place of a whole line, each as far to
    the right as the gap stood. Of an empty list the blank line after it goes,
    too."""
    line_list, skip_f = [], False
    for line in template.splitlines():
        if skip_f and not line.strip():
            skip_f = False
            continue
        skip_f = False
        alone  = _GAP_RE.fullmatch(line.strip())
        if alone is not None and isinstance(gap_db[alone.group(1)], list):
            value_list = gap_db[alone.group(1)]
            skip_f     = not value_list
            line_list += value_list
            continue
        line_list.append(_GAP_RE.sub(lambda match: gap_db[match.group(1)],
                                     line))
    return "\n".join(line_list) + "\n"


def _install_tuple(service, python):
    """RETURN: tuple of str, the command lines that bring hwut to a machine;
    'python', the word for the interpreter there."""
    return service.install_tuple \
           or ("%s -m pip install hwut==%s" % (python, identity()["version"]),)


def _indented(column, *line_tuple):
    """RETURN: list of str, 'line_tuple', each after 'column' blanks; an empty
    one stays empty."""
    return [" " * column + line if line else "" for line in line_tuple]


def _github_gap_db(service, directory):
    """RETURN: dict, gap -> value, for 'template/github.yml'."""
    start = service.github.start if service.github is not None else None
    start_list = []
    if start is not None and start.push_tuple:
        start_list += ["push:                                       # \"... by a "
                       "push to one of these\"",
                       "  branches: %s" % json.dumps(list(start.push_tuple))]
    if start is not None and start.schedule is not None:
        start_list += ["schedule:                                   # \"... by the "
                       "clock\": minute, hour,",
                       "  - cron: %-31s # day, month, day of the week, in UTC"
                       % json.dumps(start.schedule)]
    machine = "${{ inputs.SYSTEM == 'windows' && '%(windows)s' || " \
              "inputs.SYSTEM == 'macos' && '%(macos)s' || '%(linux)s' }}" \
              % MACHINE_DB
    install = ["- name: Get Python",
               "  uses: actions/setup-python@v5",
               "  with: { python-version: \"%s\" }" % PYTHON,
               "",
               "- name: Get hwut",
               "  working-directory: .                      # the top of the "
               "repository",
               "  run: |"]
    install += ["    " + line for line in _install_tuple(service, "python")]
    if service.faces is not None:
        install += ["    # hwut's commands stand here; what is written into the "
                    "file $GITHUB_PATH",
                    "    # is searched for commands in all later steps.",
                    "    echo \"$GITHUB_WORKSPACE/%s\" >> \"$GITHUB_PATH\""
                    % service.faces]
    prepare = []
    for system, call_tuple in sorted(service.prepare_db.items()):
        if prepare: prepare.append("")
        prepare += ["- name: Get what the tests need on %s"
                    % RUNNER_OS_DB[system],
                    "  if: ${{ runner.os == '%s' }}" % RUNNER_OS_DB[system],
                    "  working-directory: .",
                    "  run: |"] + ["    " + line for line in call_tuple]
    return {"OTHER_STARTS":    _indented(2, *start_list),
            "NUMBER_OF_HOSTS": str(NUMBER_DEFAULT if start is None
                                   else start.runner_n),
            "DIRECTORY":       json.dumps(directory),
            "MACHINE":         machine,
            "INSTALL":         _indented(6, *install),
            "PREPARE":         _indented(6, *prepare)}


def _jenkins_gap_db(service, directory):
    """RETURN: dict, gap -> value, for 'template/jenkins.groovy'."""
    conf  = service.jenkins
    start = conf.start if conf is not None else None
    other = [] if start is None or start.schedule is None else \
            ["triggers { cron(%s) }        // by the clock: minute, hour, day, "
             "month, day of the week" % _groovy(start.schedule)]

    def call_list(call_tuple, place):
        """RETURN: list of str, the lines of Groovy that run 'call_tuple' in
        the directory 'place' of the workspace."""
        return ["dir(%s) {" % _groovy(place)] \
               + ["  sh %s" % _groovy(line) for line in call_tuple] + ["}"]
    return {"OTHER_STARTS":    _indented(2, *other),
            "NUMBER_OF_HOSTS": str(NUMBER_DEFAULT if start is None
                                   else start.runner_n),
            "BRANCH":          _groovy("main" if conf is None
                                       else conf.branch)[1:-1],
            "DIRECTORY":       _groovy(directory)[1:-1].replace("$", "\\$")
                                                       .replace('"', '\\"'),
            "LABEL":           _groovy("" if conf is None or conf.label is None
                                       else conf.label),
            "FACES":           "" if service.faces is None else
                               "${env.WORKSPACE}/project/%s:" % service.faces,
            "PYTHON_LEAST":    PYTHON_LEAST,
            "INSTALL":         _indented(6, *call_list(
                                   _install_tuple(service, "python3"),
                                   "project")),
            "PREPARE":         _indented(16, *(
                                   [] if "linux" not in service.prepare_db
                                   else call_list(service.prepare_db["linux"],
                                                  "project")))}


def _groovy(text):
    """RETURN: str, 'text' as a string of Groovy in which nothing is
    replaced."""
    return "'%s'" % text.replace("\\", "\\\\").replace("'", "\\'")
