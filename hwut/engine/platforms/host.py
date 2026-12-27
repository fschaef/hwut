"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A HOST OF A HOSTS FILE, WALKED THROUGH ITS STEPS (spec/63 section 14;
         D-32, D-35): the steps of a tool, asked of a host.

    check      the host can be reached, as its kind reaches it   NOT AVAILABLE
               ('link.py'; by ssh: it answers, the key is
               taken, the host is known)
    setup      1 hwut's daemon, sent where it differs, and       NOT PROVIDED
                 started; it compares as this hwut does (U-61)
               2 the host's 'setup' -- it brings the code
               3 'check_revision': 'root' there holds the
                 revision of this run
    launch     the host's 'launch'                               NOT LAUNCHABLE
    active     its part of the run ('daemon_talk.py run_part')   NOT FUNCTIONAL
    shutdown   the host's 'shutdown'                             NOT TERMINABLE
    teardown   the host's 'teardown'; the daemon ends            NOT REMOVABLE

THE SCRIPTS OF THE HOST RUN UNDER THE DAEMON, as hwut starts every '$( )': the
program itself, no shell between, in 'root'. '%{script.<file>}' stands beside
the hosts file; it is sent to '.hwut/script/<run>/' in the host's home, and
removed there at the end.

A HOST HAS A KIND (intend/78 K-1): 'LINK_DB' holds the class of each, 'ssh'
where a host states none. What differs from kind to kind is behind 'self.link'.

THE SAME REVISION OR NOTHING: what is asked there are the calls that answered
here ('get_data { }'), not those of the tree there. A revision named by hand
-- 'LUCA' -- has no call: nothing is checked. LOCAL CHANGES HERE can stand
nowhere else: the host is not taken.
______________________________________________________________________________
"""
import os
from dataclasses import dataclass

from .daemon_talk   import DaemonTalk
from .github_action import GithubAction
from .launched_tool import run_word
from .platform      import (CStepResult, E_PlatformFailure, Platform,
                            SCRIPT_SEC, SCRIPT_SEC_DB)
from .ssh           import Ssh

#  THE KINDS OF A HOST, by their word in a hosts file; the one of a host that
#  states none.
LINK_DB          = {Ssh.KIND: Ssh, GithubAction.KIND: GithubAction}
KIND_DEFAULT     = Ssh.KIND

SCRIPT_DIRECTORY = ".hwut/script"
SILENT           = "it fell silent"


@dataclass(frozen=True, slots=True)
class CRevisionAsked:
    """The revision of a run, and how it was asked."""
    revision:          str               # '%{revision}'
    get_revision:      str  | None = None    # the call that answered it, as
                                             # written; None: named by hand
    has_local_changes: str  | None = None    # the call that says whether
                                             # files differ from it
    changed_f:         bool = False      # they do, here


def kind_key_db():
    """RETURN: dict, per kind of host -- its word in a hosts file -- the keys
    of a host that this kind alone reads."""
    return {kind: link.KEY_TUPLE for kind, link in LINK_DB.items()}


def live_f(kind):
    """RETURN: bool, True where a wire leads to a host of the kind 'kind'
    (None: the one of a host that states none): it is started from here.
    False: it answers by a report."""
    return LINK_DB[kind or KIND_DEFAULT].live_f


class Host(DaemonTalk, Platform):
    """The host 'spec' (a CHost) of a hosts file in 'script_directory', for one
    run of the project at 'root', whose revision is 'asked'
    (CRevisionAsked)."""
    KIND = "host"

    def __init__(self, spec, root, asked, script_directory="."):
        Platform.__init__(self, spec.name, {}, os.path.abspath(root))
        self.host     = spec
        self.asked    = asked
        self.far_root = spec.root or self.root
        self.link     = LINK_DB[spec.kind or KIND_DEFAULT](spec, self.far_root)
        self._script_directory = script_directory
        self._sent_f           = False     # files of '%{script.<file>}' stand
                                           # there

    def job_n(self):
        """RETURN: int, 'jobs' of the host; None, where it states none: its
        cores."""
        return self.host.jobs

    # -- the steps ---------------------------------------------------------
    def _check(self):
        """RETURN: CStepResult, passed where the host can be reached."""
        fault = self.link.fault_of_reach()
        if fault is None: return CStepResult.passed()
        return CStepResult.failed(E_PlatformFailure.NOT_AVAILABLE, fault)

    def _setup(self, write=None, log=None):
        """RETURN: CStepResult, passed where the daemon answers, the host's
        'setup' ended well and 'root' there holds this run's revision; the
        daemon has ended again, else."""
        for step in (self._fault_of_changes, self.link.fault_of_hwut,
                     self.link.fault_of_root, self._fault_of_files,
                     self._fault_of_start,
                     lambda: self._fault_of_scripts("setup"),
                     self._fault_of_revision):
            fault = step()
            if fault is None: continue
            self._left()
            return CStepResult.failed(E_PlatformFailure.NOT_PROVIDED, fault)
        return CStepResult.passed()

    def _launch(self, instance):
        """RETURN: CStepResult, what the host's 'launch' came to."""
        return self._stepped("launch", E_PlatformFailure.NOT_LAUNCHABLE)

    def _shutdown(self, instance):
        """RETURN: CStepResult, what the host's 'shutdown' came to."""
        return self._stepped("shutdown", E_PlatformFailure.NOT_TERMINABLE)

    def _teardown(self):
        """RETURN: CStepResult, what the host's 'teardown' came to; the daemon
        has ended."""
        result = self._stepped("teardown", E_PlatformFailure.NOT_REMOVABLE)
        self._left()
        return result

    def _left(self):
        """RETURN: None. The daemon there has ended; the files that this run
        sent for its scripts are gone."""
        self._said_goodbye()
        if self._sent_f: self.link.removed(self._sent_directory())
        self._sent_f = False

    def _sent_directory(self):
        """RETURN: str, where the files of this run stand there, below the
        home."""
        return "%s/%s" % (SCRIPT_DIRECTORY, run_word())

    def _stepped(self, step, failure):
        """RETURN: CStepResult, passed where the scripts of 'step' ended well;
        failed 'failure', else."""
        fault = self._fault_of_scripts(step)
        return CStepResult.passed() if fault is None \
               else CStepResult.failed(failure, fault)

    # -- what a step asks --------------------------------------------------
    def _fault_of_changes(self):
        """RETURN: str, why no other host can hold what is measured here: the
        files differ from the revision; None, where they do not."""
        if not self.asked.changed_f: return None
        return "local changes here stand on no other host => commit"

    def _fault_of_files(self):
        """RETURN: None, where the files that the scripts name stand there
        now; str, else."""
        directory = self._sent_directory()
        for name in self.host.sent_file_tuple():
            self._sent_f = True
            fault = self.link.sent(os.path.join(self._script_directory, name),
                                   directory, "%s/%s" % (directory, name))
            if fault is not None: return "'%s' %s" % (name, fault)
        return None

    def _fault_of_start(self):
        """RETURN: None, where the daemon answered; str, else."""
        return self._started(self.link.daemon_argv("--self", self.name))

    def _fault_of_scripts(self, step):
        """RETURN: None, where every line of the step 'step' exited 0 there,
        one after another; str, else: the first that did not."""
        value_db = {"root":     self.far_root, "run": run_word(),
                    "revision": self.asked.revision}
        value_db.update({"script." + name: "~/%s/%s"
                         % (self._sent_directory(), name)
                         for name in self.host.sent_file_tuple()})
        for line in self.host.script_tuple(step):
            answer = self.asked_there(
                {"kind": "host.script", "line": line.raw, "root": self.far_root,
                 "value_db": value_db,
                 "timeout": SCRIPT_SEC_DB.get(step, SCRIPT_SEC)},
                "host.script-done")
            if answer is None: return SILENT
            if answer.get("code") == 0: continue
            return "'%s' exited %s: %s" \
                   % (line.raw, answer.get("code"), _last(str(answer.get("output") or "")))
        return None

    def _fault_of_revision(self):
        """RETURN: None, where 'root' there holds the revision of this run, or
        none can be asked; str, else: what it holds."""
        if self.asked.get_revision is None: return None
        answer = self.asked_there(
            {"kind": "check_revision", "root": self.far_root,
             "revision":          self.asked.revision,
             "get_revision":      self.asked.get_revision,
             "has_local_changes": self.asked.has_local_changes},
            "check_revision-done")
        if answer is None: return SILENT
        if answer.get("found") == self.asked.revision: return None
        return "'root' %s %s, here %s => push it, and the host's 'setup' in " \
               "the hosts file fetches it" \
               % (self.far_root,
                  "holds revision %s" % answer["found"] if answer.get("found")
                  else "does not say its revision (%s)" % answer.get("why"),
                  self.asked.revision)

    def far_directory(self, directory):
        """RETURN: str, where 'directory' of the project stands there."""
        relative = os.path.relpath(os.path.abspath(directory), self.root)
        return self.far_root if relative == "." \
               else "%s/%s" % (self.far_root.rstrip("/"),
                               relative.replace(os.sep, "/"))


def _last(output):
    """RETURN: str, the last line of 'output' with text; 'no output'."""
    return next((line.strip() for line in reversed(output.splitlines())
                 if line.strip()), "no output")
