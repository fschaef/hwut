"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A REMOTE HOST OVER SSH (spec/50 section 9; LISTS 4.1; U-32, U-58;
         plan/50 PF-6c, ruled 2026-12-10). The host's own tools, a packed
         daemon sent to it -- Python inside, nothing to install there --,
         the code to test brought by the entry's 'setup' script.

    platform: [ { name: "win-ci", kind: "ssh", host: "ci@win-ci",
                   root: "C:/work/proj",
                   setup: "git fetch -q && git checkout -q -f origin/main",
                   tools: ["msvc"] } ]

    keys     host      'user@machine' (required)
             root      where the tree stands on the host (required)
             key       the identity file hwut's key is in; 'port'; 'system'
                       ('windows-amd64'; asked of the host where absent)
             check, setup, launch, shutdown, teardown
                       the scripts every kind takes ('platform.py'), run
                       THERE, in 'root'. 'setup' is where the code to
                       test is brought (U-58): one particularity among
                       others, no key of its own (ruled 2026-12-10)

    check     'ssh -o BatchMode=yes -o StrictHostKeyChecking=yes host exit':
              the host answers, the key is taken, the host key known --
              NOT AVAILABLE, else (U-32: never a password, never a new
              host key accepted)
    setup     the host's system ('uname -sm', or Windows' '%OS%
              %PROCESSOR_ARCHITECTURE%'); 'root' made there where it is
              not; its packed daemon from the cache
              (daemon_cache.py; fetched from PyPI where missing) -- NOT
              PROVIDED where none is to be had; sent to
              '.hwut/daemon/<version>/' in the host's home where the copy
              there answers another sha256; then the entry's 'setup'
              there -- NOT PROVIDED where it fails
    launch    'ssh -T host <daemon> --self <name>'; the wire as for every
              host (daemon_talk.py)
    run_part  in 'root' there, the near run's command line
    shutdown  'platform.shutdown', the connection closed
    teardown  the entry's 'teardown' there, where it states one

WHAT STAYS THERE: the OUT files of the far runs -- the records come home
and are booked here, the OUT is the host's.
______________________________________________________________________________
"""
import subprocess

from .daemon_cache import daemon_of, program_name, sha256_of, system_of
from .daemon_talk  import DaemonTalk
from .platform     import (CStepResult, E_PlatformFailure, Platform,
                           program_path,
                           STEP_KEY_TUPLE)

KEY_TUPLE    = ("host", "root", "key", "port", "system") + STEP_KEY_TUPLE
REQUIRED     = ("host", "root")
#  HOW LONG ONE SSH COMMAND OF A STEP MAY TAKE; sending the daemon the
#  longer.
COMMAND_SEC  = 60
SEND_SEC     = 1800


class Ssh(DaemonTalk, Platform):
    """A remote host reached by ssh. 'system' is the host's, once setup
    found it; 'program' the daemon's path there, relative to its home."""
    KIND      = "ssh"
    KEY_TUPLE = KEY_TUPLE

    def __init__(self, name, spec, program_tuple=(), root=None):
        super().__init__(name, spec, program_tuple, root)
        self.system  = spec.get("system")
        self.program = None

    @classmethod
    def entry_faults(cls, name, spec):
        """
        RETURN: tuple of (str, str), one (key, text) per fault of an 'ssh'
                entry's own keys: a key not in 'KEY_TUPLE', a value that is
                no non-empty string ('port' may be a number), 'host' or
                'root' missing. Empty, where the entry reads.
        """
        fault_list = []
        for key, value in spec.items():
            if key in ("name", "kind", "tools"): continue
            if key not in KEY_TUPLE:
                fault_list.append((key, "platform '%s': key '%s' is not an "
                                        "'ssh' key -- %s"
                                        % (name, key, ", ".join(KEY_TUPLE))))
            elif key == "port" and isinstance(value, int): continue
            elif key in STEP_KEY_TUPLE: continue
            elif not isinstance(value, str) or not value.strip():
                fault_list.append((key, "platform '%s': key '%s' wants a "
                                        "text" % (name, key)))
        for key in REQUIRED:
            if key not in spec:
                fault_list.append(("kind", "platform '%s': key '%s' missing "
                                           "-- an 'ssh' host needs 'host' "
                                           "and 'root'" % (name, key)))
        return tuple(fault_list + cls.script_faults(name, spec))

    # -- ssh ------------------------------------------------------------
    def ssh_argv(self, *word_tuple, tty_f=False):
        """
        RETURN: list of str, 'ssh' with hwut's options -- never a password
                (BatchMode), never an unknown host key (StrictHostKey-
                Checking), the entry's key and port -- to the entry's host,
                running 'word_tuple' there.
        """
        argv = [program_path("ssh"), "-o", "BatchMode=yes",
                "-o", "StrictHostKeyChecking=yes"]
        if not tty_f:                 argv.append("-T")
        if self.spec.get("key"):      argv += ["-i", self.spec["key"]]
        if self.spec.get("port"):     argv += ["-p", str(self.spec["port"])]
        return argv + [self.spec["host"]] + list(word_tuple)

    def scp_argv(self, local, remote):
        """RETURN: list of str, 'scp' with the options of 'ssh_argv',
        'local' to the host's 'remote'."""
        argv = [program_path("scp"), "-q", "-o", "BatchMode=yes",
                "-o", "StrictHostKeyChecking=yes"]
        if self.spec.get("key"):  argv += ["-i", self.spec["key"]]
        if self.spec.get("port"): argv += ["-P", str(self.spec["port"])]
        return argv + [local, "%s:%s" % (self.spec["host"], remote)]

    def _ran(self, argv, timeout=COMMAND_SEC, stdin=None):
        """
        RETURN: (int, str), the exit status of 'argv' and its output,
                stderr included; (255, why) where it could not run or took
                longer than 'timeout' seconds.
        """
        try:
            done = subprocess.run(argv, stdin=stdin or subprocess.DEVNULL,
                                  stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True,
                                  errors="replace", timeout=timeout)
        except OSError as error:
            return 255, "'%s' did not start: %s" % (argv[0], error.strerror)
        except subprocess.TimeoutExpired:
            return 255, "'%s' took longer than %i s" % (argv[0], timeout)
        return done.returncode, done.stdout

    def windows_f(self):
        """RETURN: bool, True where the host is a Windows machine."""
        return bool(self.system) and self.system.startswith("windows")

    def in_root(self, command):
        """RETURN: str, 'command' run in the entry's 'root' on the host, in
        its shell's words ('cd /d' on Windows)."""
        return ("cd /d \"%s\" && %s" if self.windows_f() else
                "cd '%s' && %s") % (self.spec["root"], command)

    # -- the steps --------------------------------------------------------
    def _check(self):
        """
        RETURN: CStepResult, passed where the host answers ssh with the
                key, its host key known; failed NOT_AVAILABLE, else, the
                last line ssh said.
        """
        code, output = self._ran(self.ssh_argv("exit"))
        if code == 0: return CStepResult.passed()
        return CStepResult.failed(
            E_PlatformFailure.NOT_AVAILABLE,
            "host '%s' does not answer on ssh with the key, or its host key "
            "is not known: %s" % (self.spec["host"], _last(output)))

    def _setup(self, write=None, log=None):
        """
        RETURN: CStepResult, passed where the host's daemon of this hwut
                stands there (sent where it differed) and 'root' exists;
                failed NOT_PROVIDED, else -- what failed and the remedy.
                The entry's 'setup' runs after it (platform.py).
        """
        import hwut.adm.version as version
        if not self.system:
            fault = self._asked_system()
            if fault is not None: return _unprovided(fault)
        local, fault = daemon_of(version.string, self.system)
        if local is None: return _unprovided(fault)
        directory    = ".hwut/daemon/%s" % version.string
        self.program = "%s/%s" % (directory, program_name(self.system))
        code, output = self._ran(self.ssh_argv(self._program_word(),
                                               "--sha256"))
        if code != 0 or output.strip() != sha256_of(local):
            fault = self._sent(local, directory)
            if fault is not None: return _unprovided(fault)
        root = self.spec["root"]
        code, output = self._ran(self.ssh_argv(
                           'if not exist "%s" mkdir "%s"' % (root, root)
                           if self.windows_f() else "mkdir -p '%s'" % root))
        if code != 0:
            return _unprovided("'root' %s could not be made on host '%s': %s"
                               % (root, self.spec["host"], _last(output)))
        return CStepResult.passed()

    def _launch(self, instance):
        """RETURN: CStepResult, passed where the daemon started over ssh
        answered with this hwut's identity; NOT_LAUNCHABLE, else."""
        fault = self._started(self.ssh_argv(self._program_word(),
                                            "--self", self.name))
        if fault is None: return CStepResult.passed()
        return CStepResult.failed(E_PlatformFailure.NOT_LAUNCHABLE, fault)

    def _shutdown(self, instance):
        """RETURN: CStepResult, passed: the daemon told to end, the
        connection closed."""
        self._said_goodbye()
        return CStepResult.passed()

    def _script_ran(self, command, timeout):
        """RETURN: (int, str), the exit status and output of 'command'
        run on the host, in 'root' there; (255, why) where ssh could not
        run it in 'timeout' seconds."""
        return self._ran(self.ssh_argv(self.in_root(command)), timeout)

    def _script_where(self):
        """RETURN: str, "host '<host>'": a script runs there."""
        return "host '%s'" % self.spec["host"]

    def far_directory(self, directory):
        """RETURN: str, the entry's 'root': the tree's place there."""
        return self.spec["root"]

    # -- helpers ----------------------------------------------------------
    def _program_word(self):
        """RETURN: str, the daemon's path there as the host's shell takes
        it: relative to the home, backslashes on Windows."""
        return self.program.replace("/", "\\") if self.windows_f() \
               else self.program

    def _asked_system(self):
        """
        RETURN: None, where the host said what it is -- 'system' holds
                '<os>-<machine>'; str, else: why not.
        """
        code, output = self._ran(self.ssh_argv("uname -sm"))
        word_list = output.split()
        if code != 0 or len(word_list) != 2:
            code, output = self._ran(self.ssh_argv(
                               "echo %OS% %PROCESSOR_ARCHITECTURE%"))
            word_list = output.split()
        if code != 0 or len(word_list) != 2 or "%" in output:
            return ("host '%s' did not say what system it is ('uname -sm', "
                    "'%%OS%% %%PROCESSOR_ARCHITECTURE%%'); the entry may "
                    "state 'system' (e.g. 'windows-amd64')"
                    % self.spec["host"])
        self.system = system_of(*word_list)
        return None

    def _sent(self, local, directory):
        """RETURN: None, where the daemon 'local' stands in 'directory' of
        the host's home now, executable; str, else: why not."""
        make = ('if not exist "%s" mkdir "%s"' % ((directory.replace(
                    "/", "\\"),) * 2) if self.windows_f() else
                "mkdir -p '%s'" % directory)
        code, output = self._ran(self.ssh_argv(make))
        if code == 0:
            code, output = self._ran(self.scp_argv(local, self.program),
                                     timeout=SEND_SEC)
        if code == 0 and not self.windows_f():
            code, output = self._ran(self.ssh_argv("chmod +x '%s'"
                                                   % self.program))
        if code == 0: return None
        return "the daemon could not be sent to host '%s': %s" \
               % (self.spec["host"], _last(output))


def _last(output):
    """RETURN: str, the last line of 'output' with text; 'no output'."""
    return next((line.strip() for line in reversed(output.splitlines())
                 if line.strip()), "no output")


def _unprovided(text):
    """RETURN: CStepResult, failed NOT_PROVIDED with 'text'."""
    return CStepResult.failed(E_PlatformFailure.NOT_PROVIDED, text)
