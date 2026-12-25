"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: SSH TO A HOST (spec/63 section 14; U-32, U-58): the calls of 'ssh' and
         'scp', and what every host needs before hwut can work on it -- it
         answers, its system is known, hwut's packed daemon stands there,
         'root' exists. 'host.py' walks a host through its steps with it,
         'host_wire.py' asks for a tool with it.

    spec     host      what ssh is given: a name of '~/.ssh/config', a
                       machine, 'user@machine'
             root      where the project stands on the host
             key       the identity file; 'port'; 'system' ('windows-amd64';
                       asked of the host where absent)

    fault_of_login()   'ssh -o BatchMode=yes -o StrictHostKeyChecking=yes
                       host exit': the host answers, the key is taken, the
                       host key known. Never a password, never a new host key
                       accepted (U-32)
    fault_of_daemon()  the host's system ('uname -sm', or Windows' '%OS%
                       %PROCESSOR_ARCHITECTURE%'); its packed daemon from the
                       cache (daemon_cache.py); sent to
                       '.hwut/daemon/<version>/' in the host's home where the
                       copy there answers another sha256
    fault_of_root()    'root' made there where it is not

WHAT STAYS THERE: the OUT files of the far runs -- the records come home
and are booked here, the OUT is the host's.
______________________________________________________________________________
"""
import subprocess

from .daemon_cache import daemon_of, program_name, sha256_of, system_of
from .platform     import program_path

#  HOW LONG ONE SSH COMMAND OF A STEP MAY TAKE; sending the daemon the
#  longer.
COMMAND_SEC  = 60
SEND_SEC     = 1800


class Ssh:
    """A host reached by ssh. 'system' is the host's, once it was asked;
    'program' the daemon's path there, relative to its home."""

    def __init__(self, name, spec):
        self.name    = name
        self.spec    = spec
        self.system  = spec.get("system")
        self.program = None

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

    # -- what a host needs -------------------------------------------------
    def fault_of_login(self):
        """RETURN: None, where the host answers ssh with the key, its host key
        known; str, else: the last line ssh said."""
        code, output = self._ran(self.ssh_argv("exit"))
        if code == 0: return None
        return "'%s' does not answer on ssh with the key, or its host key " \
               "is not known: %s" % (self.spec["host"], _last(output))

    def fault_of_daemon(self):
        """RETURN: None, where the daemon of this hwut stands on the host now,
        sent where it differed; str, else: what failed and the remedy."""
        import hwut.adm.version as version
        if not self.system:
            fault = self._asked_system()
            if fault is not None: return fault
        local, fault = daemon_of(version.string, self.system)
        if local is None: return fault
        directory    = ".hwut/daemon/%s" % version.string
        self.program = "%s/%s" % (directory, program_name(self.system))
        code, output = self._ran(self.ssh_argv(self.program_word(),
                                               "--sha256"))
        if code == 0 and output.strip() == sha256_of(local): return None
        fault = self.sent(local, directory, self.program)
        return None if fault is None else "the daemon %s" % fault

    def fault_of_root(self):
        """RETURN: None, where 'root' stands on the host now; str, else."""
        root = self.spec["root"]
        code, output = self._ran(self.ssh_argv(
                           'if not exist "%s" mkdir "%s"' % (root, root)
                           if self.windows_f() else "mkdir -p '%s'" % root))
        if code == 0: return None
        return "'root' %s could not be made on host '%s': %s" \
               % (root, self.spec["host"], _last(output))

    def _script_ran(self, command, timeout):
        """RETURN: (int, str), the exit status and output of 'command'
        run on the host, in 'root' there; (255, why) where ssh could not
        run it in 'timeout' seconds."""
        return self._ran(self.ssh_argv(self.in_root(command)), timeout)

    def _script_where(self):
        """RETURN: str, "host '<host>'": a script runs there."""
        return "host '%s'" % self.spec["host"]

    # -- helpers ----------------------------------------------------------
    def program_word(self):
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
                    "'%%OS%% %%PROCESSOR_ARCHITECTURE%%')"
                    % self.spec["host"])
        self.system = system_of(*word_list)
        return None

    def sent(self, local, directory, target):
        """RETURN: None, where the file 'local' stands at 'target' in
        'directory' of the host's home now, executable; str, else: why
        not."""
        make = ('if not exist "%s" mkdir "%s"' % ((directory.replace(
                    "/", "\\"),) * 2) if self.windows_f() else
                "mkdir -p '%s'" % directory)
        code, output = self._ran(self.ssh_argv(make))
        if code == 0:
            code, output = self._ran(self.scp_argv(local, target),
                                     timeout=SEND_SEC)
        if code == 0 and not self.windows_f():
            code, output = self._ran(self.ssh_argv("chmod +x '%s'" % target))
        if code == 0: return None
        return "could not be sent to host '%s': %s" % (self.spec["host"],
                                                       _last(output))


    def removed(self, directory):
        """RETURN: None. 'directory' of the host's home is gone; where that
        failed, it stays."""
        self._ran(self.ssh_argv(
            'rmdir /s /q "%s"' % directory.replace("/", "\\")
            if self.windows_f() else "rm -rf '%s'" % directory))


def _last(output):
    """RETURN: str, the last line of 'output' with text; 'no output'."""
    return next((line.strip() for line in reversed(output.splitlines())
                 if line.strip()), "no output")
