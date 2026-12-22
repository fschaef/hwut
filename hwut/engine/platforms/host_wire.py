"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE HOST -- where a platform really is (intend/63 H-3, H-16, H-19).
         A host is a WIRE, not a kind: how a command reaches the place.

    LocalHost   'local', the reserved name: this host, reached by system
                calls -- no ssh, no login. A command line is started as
                'auxiliary/command.py' starts every call (intend/65 C-1,
                C-2): its program resolved, no shell between.
    SshHost     every other host: today's wire of 'ssh.py' -- the ssh
                options, the host key never accepted anew, the command
                run in 'root' there. It WRAPS an 'Ssh' object and
                rewrites nothing of it.

    ran(line, timeout)   (exit status, output) of the command line 'line'
                         where the host's work is
    found(program)       whether a program can be started there: True,
                         False -- or None where this wire cannot ask here
                         and the host's daemon asks there (plan P-29)
    where()              the host as a remedy names it

Nobody calls these yet (intend/63 S-3a): the platform kinds stay the only
path. S-3b moves the callers.
______________________________________________________________________________
"""
import subprocess

from ...auxiliary import command

from .ssh import Ssh

#  THE RESERVED HOST NAME (H-16).
LOCAL = "local"

#  HOW LONG A COMMAND MAY TAKE WHERE THE CALLER SAYS NOTHING.
COMMAND_SEC = 120


class HostWire:
    """One host of a run: its 'name' and the directory its work runs in
    there ('root'; None: the caller's working directory)."""

    def __init__(self, name, root=None):
        self.name = name
        self.root = root

    def ran(self, line, timeout=COMMAND_SEC):
        """
        RETURN: (int, str), the exit status of the command line 'line'
                run where the host's work is, in its root, and its
                output, stderr included;
                (255, why), where it did not start, was refused, or took
                longer than 'timeout' seconds -- 'why' one line.
        """
        raise NotImplementedError

    def found(self, program):
        """
        RETURN: True, the program 'program' can be started on the host;
                False, it cannot;
                None, where this wire cannot ask from here.
        """
        raise NotImplementedError

    def where(self):
        """RETURN: str, the host as a remedy names it: "host '<name>'"."""
        return "host '%s'" % self.name


class LocalHost(HostWire):
    """'local': this host, reached by system calls (H-16)."""

    def __init__(self, root=None):
        super().__init__(LOCAL, root)

    def ran(self, line, timeout=COMMAND_SEC):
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
            done = command.run(line, cwd or ".", timeout=timeout)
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
                ('env.path' of the root's setup.conf, then PATH);
                False, else.
        """
        return command.resolve(program, self.root or ".") is not None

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

    def ran(self, line, timeout=COMMAND_SEC):
        """
        RETURN: (int, str), the exit status of 'line' run on the host, in
                'root' there, and its output -- the wire of today's ssh
                scripts ('Ssh._script_ran');
                (255, why), where ssh could not run it in 'timeout'
                seconds.

        THE FAR SIDE READS THE LINE AS ITS LOGIN SHELL DOES, as today's
        ssh scripts are read: the host's daemon takes that over in S-3b.
        """
        return self.link._script_ran(line, timeout)

    def found(self, program):
        """RETURN: None -- a host's programs are probed by its daemon,
        there (plan P-29), not over this wire."""
        return None

    def where(self):
        """RETURN: str, "host '<user@machine>'", as ssh scripts name it."""
        return self.link._script_where()
