"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'service { }' OF 'HWUT_ROOT/setup.conf' (spec/88 section 6; L-11): what
         a service that runs hwut elsewhere has to be told of this project. The
         file by which it runs is made of it ('platforms/service_file.py').

    service {
        install: "$( python3 -m pip install -r hwut/adm/requirements.lock )"
        faces:   "hwut/bin"
        prepare { linux: ["$( sudo apt-get install -y zsh )"] }
        github  { repository: "fschaef/hwut"
                  start { push: ["main"], runners: 8 } }
        jenkins { url: "https://ci.example.org", job: "shop" }
    }

    install     how hwut comes to a machine there, a call or a list of them;
                not said: from PyPI, the version that runs here
    faces       the directory of 'hwut.run', from the top of the repository; not
                said: 'install' brings it on PATH
    prepare     what a machine that runs tests needs before, by its system:
                'linux', 'windows', 'macos'
    github      repository   '<owner>/<name>'
                url          of its interface; not said: GitHub's own
                start        what else starts a run: 'push', a list of
                             branches; 'schedule', a line of cron; and 'runners',
                             on how many, for such a start says no number
    jenkins     url, job     'team/shop' for a job in a folder
                label        the machines that may be taken; not said: any
                branch       checked out where nobody asks for a commit; not
                             said: 'main'
                start        'schedule' and 'runners'. What starts it at a push
                             is set in Jenkins, not in its file

THE CALLS RUN THERE, never here, at the top of the repository; '$( )' says that
it is a command line, as everywhere (intend/65). WHICH CASES RUN AND HOW THEY ARE
CUT is no key (6.6); WHERE HWUT_ROOT STANDS is none, hwut knows it (6.5); A TOKEN
is none: the environment holds it (L-13).
______________________________________________________________________________
"""
import re
from dataclasses import dataclass, field

from .fault import E_FaultKind, Fault

SYSTEM_TUPLE   = ("linux", "windows", "macos")
BRANCH_DEFAULT = "main"
RUNNER_MAX     = 256             # of one matrix of GitHub


@dataclass(frozen=True, slots=True)
class CServiceStart:
    """What starts a run besides 'hwut.run.indirect': 'push_tuple', the
    branches; 'schedule', a line of cron, None: no timetable; 'runner_n', the
    hosts of such a run."""
    runner_n:   int
    push_tuple: tuple = ()
    schedule:   str | None = None


@dataclass(frozen=True, slots=True)
class CGithubConf:
    """'service.github'; 'url', None: GitHub's own; 'start', None: nothing else
    starts a run."""
    repository: str
    url:        str | None = None
    start:      CServiceStart | None = None


@dataclass(frozen=True, slots=True)
class CJenkinsConf:
    """'service.jenkins'; 'label', None: any machine; 'start' as above."""
    url:    str
    job:    str
    label:  str | None = None
    branch: str = BRANCH_DEFAULT
    start:  CServiceStart | None = None


@dataclass(frozen=True, slots=True)
class CServiceConf:
    """'service { }': 'install_tuple' and, per system, 'prepare_db', the command
    lines as they stand inside '$( )'; 'faces', None: on PATH; 'github',
    'jenkins', None: not set up."""
    install_tuple: tuple = ()
    faces:         str | None = None
    prepare_db:    dict  = field(default_factory=dict)
    github:        CGithubConf  | None = None
    jenkins:       CJenkinsConf | None = None


def service_of(entry, file, fault_list):
    """
    RETURN: CServiceConf, what the entry 'service { }' of 'file' states, if
                          success;
            None, else -- every fault in 'fault_list', by its key.
    """
    before_n = len(fault_list)
    found_db = _read(entry, "service", file, fault_list,
                     install=_call_tuple, faces=_path, prepare=_prepare_db,
                     github=_github, jenkins=_jenkins)
    if len(fault_list) > before_n: return None
    return CServiceConf(**{{"install": "install_tuple",
                            "prepare": "prepare_db"}.get(key, key): value
                           for key, value in found_db.items()})


def _github(entry, path, file, fault_list):
    """RETURN: CGithubConf of 'service.github'; None, a fault recorded."""
    found_db = _read(entry, path, file, fault_list, ("repository",),
                     repository=_matching(r"[\w.-]+/[\w.-]+",
                                          "\"<owner>/<name>\""),
                     url=_URL,
                     start=_starting(push=_branch_tuple, schedule=_CRON,
                                     runners=_runner_n))
    return None if found_db is None else CGithubConf(**found_db)


def _jenkins(entry, path, file, fault_list):
    """RETURN: CJenkinsConf of 'service.jenkins'; None, a fault recorded."""
    found_db = _read(entry, path, file, fault_list, ("url", "job"),
                     url=_URL,
                     job=_matching(r"[^/\s][^/]*(/[^/]+)*",
                                   "\"shop\", or \"team/shop\" in a folder"),
                     label=_LINE, branch=_LINE,
                     start=_starting(schedule=_CRON, runners=_runner_n))
    return None if found_db is None else CJenkinsConf(**found_db)


def _starting(**reader_db):
    """RETURN: callable, the reader of a 'start { }' with the keys
    'reader_db'."""
    def start(entry, path, file, fault_list):
        """RETURN: CServiceStart; None, a fault recorded."""
        found_db = _read(entry, path, file, fault_list, ("runners",),
                         **reader_db)
        if found_db is None: return None
        if len(found_db) == 1:
            _fault(fault_list, file, entry, E_FaultKind.VOCABULARY,
                   "'%s' says on how many runners and not what starts it: %s"
                   % (path, ", ".join("'%s'" % key for key in reader_db
                                      if key != "runners")))
            return None
        return CServiceStart(runner_n   = found_db["runners"],
                             push_tuple = found_db.get("push", ()),
                             schedule   = found_db.get("schedule"))
    return start


def _prepare_db(entry, path, file, fault_list):
    """RETURN: dict, system -> tuple of command lines; None, a fault
    recorded."""
    return _read(entry, path, file, fault_list,
                 **dict.fromkeys(SYSTEM_TUPLE, _call_tuple))


def _read(entry, path, file, fault_list, wanted_tuple=(), **reader_db):
    """
    RETURN: dict, key -> what its reader of 'reader_db' made of it, for the keys
                  that the block 'entry' states; 'path' names it in a fault;
            None, where a fault was recorded: no block, an unknown key, one of
                  'wanted_tuple' missing, a value that its reader refused.
    """
    item_list = getattr(entry.node, "entry_list", None)
    known     = ", ".join("'%s'" % key for key in reader_db)
    if item_list is None:
        _fault(fault_list, file, entry, E_FaultKind.TYPE,
               "'%s' is a block: %s" % (path, known))
        return None
    before_n, found_db = len(fault_list), {}
    for item in item_list:
        inner = "%s.%s" % (path, item.key)
        if item.key not in reader_db:
            _fault(fault_list, file, item, E_FaultKind.VOCABULARY,
                   "'%s' is unknown: %s" % (inner, known))
            continue
        found_db[item.key] = reader_db[item.key](item, inner, file,
                                                 fault_list)
    for key in wanted_tuple:
        if key not in found_db:
            _fault(fault_list, file, entry, E_FaultKind.VOCABULARY,
                   "'%s' lacks '%s'" % (path, key))
    return found_db if len(fault_list) == before_n else None


def _matching(pattern, form):
    """RETURN: callable, the reader of a string that is 'pattern' as a whole;
    'form' says so to a person."""
    def text(entry, path, file, fault_list):
        """RETURN: str; None, a fault recorded."""
        value = getattr(entry.node, "value", None)
        if isinstance(value, str) and re.fullmatch(pattern, value):
            return value
        _fault(fault_list, file, entry, E_FaultKind.TYPE,
               "'%s' is %s" % (path, form))
        return None
    return text


_LINE = _matching(r"[^\x00-\x1f]*[^\x00-\x20][^\x00-\x1f]*", "one line of text")
_URL  = _matching(r"https?://[^\s@?#]+", "an address, \"https://...\", without "
                  "a user or a token")
_CRON = _matching(r"[^\s'\"]+( +[^\s'\"]+){4}",
                  "a line of cron, five fields: \"0 3 * * *\"")
_path = _matching(r"(?!/)(?!(.*/)?\.\.(/|$))[\w./+-]+",
                  "a directory below the top of the repository, \"hwut/bin\"")


def _runner_n(entry, path, file, fault_list):
    """RETURN: int, a number of runners; None, a fault recorded."""
    value = getattr(entry.node, "value", None)
    if type(value) is int and 1 <= value <= RUNNER_MAX: return value
    _fault(fault_list, file, entry, E_FaultKind.TYPE,
           "'%s' is a number from 1 to %i" % (path, RUNNER_MAX))
    return None


def _branch_tuple(entry, path, file, fault_list):
    """RETURN: tuple of str, names of branches; None, a fault recorded."""
    value_tuple = _string_tuple(entry)
    if value_tuple and all(re.fullmatch(r"[^\x00-\x20]+", value)
                           for value in value_tuple): return value_tuple
    _fault(fault_list, file, entry, E_FaultKind.TYPE,
           "'%s' is a list of branches: [\"main\"]" % path)
    return None


def _call_tuple(entry, path, file, fault_list):
    """RETURN: tuple of str, the command lines inside the calls that 'entry'
    lists; None, a fault recorded."""
    from ....auxiliary.hwucon_facade import call_line
    from .validator                  import COMMANDS, call_fault
    value_tuple = _string_tuple(entry)
    if not value_tuple:
        _fault(fault_list, file, entry, E_FaultKind.TYPE,
               "'%s' is a call, or a list of them: \"$( <program> "
               "<argument>... )\"" % path)
        return None
    for value in value_tuple:
        said = call_fault(path, value, COMMANDS)
        if said is None: continue
        _fault(fault_list, file, entry, E_FaultKind.TYPE, said)
        return None
    return tuple(call_line(value).strip() for value in value_tuple)


def _string_tuple(entry):
    """RETURN: tuple of str, the one string or the list of strings that 'entry'
    states; None, where it states something else."""
    node_list = getattr(entry.node, "item_list", None)
    if node_list is None: node_list = [entry.node]
    value_tuple = tuple(getattr(node, "value", None) for node in node_list)
    return value_tuple if all(isinstance(value, str)
                              for value in value_tuple) else None


def _fault(fault_list, file, entry, kind, text):
    """RETURN: None. The fault 'text' stands at the key of 'entry'."""
    fault_list.append(Fault(kind, file, entry.key_position, text))
