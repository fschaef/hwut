"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE HOST -- where a toolbox really is (intend/63 H-3, H-16, H-19).
         A host is a WIRE, not a kind: how a command reaches the place.

    LocalHost   'local', the reserved name: this host, reached by system
                calls -- no ssh, no login. A command line is started as
                'auxiliary/command.py' starts every call (intend/65 C-1,
                C-2): its program resolved, no shell between.
    SshHost     every other host: the wire of 'ssh.py' -- the ssh options,
                the host key never accepted anew, the command run in 'root'
                there. It WRAPS an 'Ssh' object and rewrites nothing of it.

    ran(line, timeout)   (exit status, output) of the command line 'line'
                         where the host's work is
    found(name)          True, False: whether the program, or the
                         'library:<x>', is there. ASKED THERE; what cannot be
                         asked is not found, 'fault' says why
    where()              the host as a remedy names it

    lacking_on(host, ...)  what the probe of a tool misses on a host
______________________________________________________________________________
"""
import ctypes.util
import os
import shlex
import subprocess
import threading

from ...auxiliary import command

from .ssh import Ssh

#  THE RESERVED HOST NAME (H-16).
LOCAL = "local"

#  HOW LONG A COMMAND MAY TAKE WHERE THE CALLER SAYS NOTHING.
COMMAND_SEC = 120
#  A SHARED LIBRARY IN A PROBE: 'library:vterm' -- found by the system's
#  loader, or named by the variable 'HWUT_LIB<NAME>' ('HWUT_LIBVTERM').
LIBRARY_MARK = "library:"


def lacking_on(host, program_tuple, call, values=None):
    """
    RETURN: tuple of str, what the probe of a tool does not find on 'host':
            names of 'program_tuple'; the line 'call' of a probe that is a
            '$( )' and does not exit 0 there; why the host could not be
            asked. Empty, where the probe answers.
    """
    if call is not None:
        return () if host.ran(call, values=values)[0] == 0 else (call,)
    missing = tuple(name for name in program_tuple if not host.found(name))
    return (host.fault,) if missing and host.fault else missing


class HostWire:
    """One host of a run: its 'name' and the directory its work runs in
    there ('root'; None: the caller's working directory). 'fault' is why the
    last 'found' could not ask; None, where it could."""

    def __init__(self, name, root=None):
        self.name  = name
        self.root  = root
        self.fault = None

    def ran(self, line, timeout=COMMAND_SEC, values=None, said=None):
        """
        RETURN: (int, str), the exit status of the command line 'line'
                run where the host's work is, in its root, and its
                output, stderr included;
                (255, why), where it did not start, was refused, or took
                longer than 'timeout' seconds -- 'why' one line.

        'values' (CValues) fills the '%{...}' of the line; 'said', where
        given, takes every line of the output as it comes.
        """
        raise NotImplementedError

    def found(self, program):
        """
        RETURN: True, the program or library 'program' is there;
                False, it is not, or the host could not be asked.
        """
        raise NotImplementedError

    def where(self):
        """RETURN: str, the host as a remedy names it: "host '<name>'"."""
        return "host '%s'" % self.name


class LocalHost(HostWire):
    """'local': this host, reached by system calls (H-16)."""

    def __init__(self, root=None):
        super().__init__(LOCAL, root)

    def ran(self, line, timeout=COMMAND_SEC, values=None, said=None):
        """
        RETURN: (int, str), the exit status of the command line 'line'
                started here, in 'root', no shell between (intend/65),
                and its output, stderr after stdout;
                (255, why), where 'command' refused the line (shell
                syntax, no program found), the system refused the start,
                or it took longer than 'timeout' seconds.
        """
        cwd = self.root or None
        try:
            if said is not None:
                return _ran_aloud(command.argv(line, cwd or ".",
                                               values=values),
                                  cwd, timeout, said)
            done = command.run(line, cwd or ".", timeout=timeout,
                               values=values)
        except command.CommandRefused as refusal:
            return 255, str(refusal)
        except subprocess.TimeoutExpired:
            return 255, "'%s' took longer than %i s" % (line.strip(), timeout)
        except OSError as error:
            return 255, "'%s' did not start: %s" % (line.strip(),
                                                     error.strerror)
        return done.returncode, done.stdout + done.stderr

    def found(self, program):
        """
        RETURN: True, 'program' resolves here as a call of it would
                ('env.path' of the root's setup.conf, then PATH); a library,
                where the system's loader finds it;
                False, else.
        """
        if not program.startswith(LIBRARY_MARK):
            return command.resolve(program, self.root or ".") is not None
        library = program[len(LIBRARY_MARK):]
        return bool(os.environ.get("HWUT_LIB" + library.upper())
                    or ctypes.util.find_library(library))

    def where(self):
        """RETURN: str, '' -- a remedy names no place for this host."""
        return ""


class SshHost(HostWire):
    """Every other host: the wire of 'ssh.py' (H-19). 'spec' is what ssh
    needs -- 'host' ('user@machine'), 'root', and 'key', 'port',
    'system' where given; 'link' the wrapped 'Ssh' object."""

    def __init__(self, name, spec):
        super().__init__(name, spec.get("root"))
        self.link = Ssh(name, spec)

    def ran(self, line, timeout=COMMAND_SEC, values=None, said=None):
        """
        RETURN: (int, str), the exit status of 'line' run on the host, in
                'root' there, and its output -- the wire of today's ssh
                scripts ('Ssh._script_ran');
                (255, why), where ssh could not run it in 'timeout'
                seconds.

        THE FAR SIDE READS THE LINE AS ITS LOGIN SHELL DOES, as today's
        ssh scripts are read; its words are quoted where 'values' filled it.
        """
        if values is not None:
            line = shlex.join(command.filled_word_list(line, values))
        code, output = self.link._script_ran(line, timeout)
        if said is not None:
            for each in output.splitlines(): said(each)
        return code, output

    def found(self, program):
        """
        RETURN: True, 'program' is found there: 'command -v', on Windows
                'where', exits 0;
                False, else; so is a library, which no such call finds.

        MEASURED before (3e7a8442): None, which a tool's probe took for found:
        a tool missing on an ssh host passed.
        """
        self.fault = None
        if program.startswith(LIBRARY_MARK): return False
        link = self.link
        if not link.system: self.fault = link._asked_system()
        if self.fault is not None: return False
        code, output = link._ran(link.ssh_argv(
                           "where %s" % program if link.windows_f() else
                           "command -v %s" % shlex.quote(program)))
        if code == 255:
            self.fault = "%s: %s" % (self.where(), next(
                (line.strip() for line in reversed(output.splitlines())
                 if line.strip()), "no answer"))
        return code == 0

    def where(self):
        """RETURN: str, "host '<user@machine>'", as ssh scripts name it."""
        return self.link._script_where()


def _ran_aloud(argv, cwd, timeout, said):
    """RETURN: (int, str), the exit status of 'argv' run in 'cwd' and its
    output, stderr in its place, each line handed to 'said' as it comes.
    Raises subprocess.TimeoutExpired past 'timeout' seconds, the process
    ended."""
    line_list = []
    process   = subprocess.Popen(argv, cwd=cwd, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True,
                                 errors="replace")

    def read():
        """RETURN: None. Every line, until the output closes."""
        for line in process.stdout:
            line_list.append(line)
            said(line.rstrip("\n"))
    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    try:
        process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
        raise
    finally:
        reader.join(timeout=5)
    return process.returncode, "".join(line_list)
