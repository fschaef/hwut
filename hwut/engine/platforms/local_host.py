"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THIS HOST, AS THE PLACE OF A TOOL (intend/63 H-16): how a command
         line is started here, and how one asks what is here.

    LocalHost   'local', the reserved name: this host, reached by system
                calls -- no ssh, no login. A command line is started as
                'auxiliary/command.py' starts every call (intend/65 C-1,
                C-2): its program resolved, no shell between.

        ran(line, timeout)   (exit status, output) of the command line 'line',
                             in 'root'
        found(name)          True, False: whether the program, or the
                             'library:<x>', is here

    lacking_on(host, ...)    what the probe of a tool misses there

ON ANOTHER HOST THE SAME CLASS DOES THE WORK: hwut's daemon runs there, and
'local' is that host to it (spec/63 section 14). So nothing asks for a tool
over a wire; how another host is reached is 'link.py'.
______________________________________________________________________________
"""
import ctypes.util
import os
import subprocess
import threading

from ...auxiliary import command

#  THE RESERVED HOST NAME (H-16).
LOCAL = "local"

#  HOW LONG A COMMAND MAY TAKE WHERE THE CALLER SAYS NOTHING.
COMMAND_SEC = 120
#  A SHARED LIBRARY IN A PROBE: 'library:vterm' -- found by the system's
#  loader, or named by the variable 'HWUT_LIB<NAME>' ('HWUT_LIBVTERM').
LIBRARY_MARK = "library:"
#  WHAT A FAILING PROBE PRINTED, in the words of the tool that is not there.
PROBE_SAYS   = "its probe says: "
#  THE EXIT STATUS by which 'ran' says that a call did not start.
REFUSED_CODE = 255


def lacking_on(host, program_tuple, call, values=None):
    """
    RETURN: tuple of str, what the probe of a tool does not find on 'host':
            names of 'program_tuple'; of a probe that is a '$( )' and does
            not exit 0 there, 'its probe says: <the first line it printed>'
            -- a probe may say WHY, a version that is too old and how a
            newer is had --, and the line 'call' where it printed nothing
            or did not start.
            Empty, where the probe answers.
    """
    if call is not None:
        code, text = host.ran(call, values=values)
        if code == 0: return ()
        #  255 IS hwut's OWN WORD ('ran'): the call did not start. What
        #  stands in 'text' then is no line of the probe.
        if code == REFUSED_CODE: return (call,)
        said = next((line.strip() for line in text.split("\n")
                     if line.strip()), None)
        return (call,) if said is None else (PROBE_SAYS + said,)
    return tuple(name for name in program_tuple if not host.found(name))


def lacking_text(lacking):
    """
    RETURN: str, what stands in the words of a tool that is not there:
            'its probe says: <line>' where the probe spoke; else 'not on
            PATH: <names>', or 'not found: ...' where a library or a call
            is among them (neither is looked for on PATH).
    """
    said_list = [each for each in lacking if each.startswith(PROBE_SAYS)]
    if said_list: return "; ".join(said_list)
    where = "not on PATH" if not any(" " in each or ":" in each
                                     for each in lacking) else "not found"
    return "%s: %s" % (where, ", ".join(lacking))


class LocalHost:
    """'local': this host, reached by system calls (H-16). 'root' is the
    directory that its work runs in; None: the caller's working directory."""

    def __init__(self, root=None):
        self.root = root

    def ran(self, line, timeout=COMMAND_SEC, values=None, said=None):
        """
        RETURN: (int, str), the exit status of the command line 'line'
                started here, in 'root', no shell between (intend/65),
                and its output, stderr after stdout;
                (255, why), where 'command' refused the line (shell
                syntax, no program found), the system refused the start,
                or it took longer than 'timeout' seconds -- 'why' one line.

        'values' (CValues) fills the '%{...}' of the line; 'said', where
        given, takes every line of the output as it comes.

        IN A SESSION OF ITS OWN. A Ctrl-C that is typed goes to every
        process of the terminal's foreground group; a step of a tool
        started in hwut's group is struck itself, whatever hwut has
        ignored -- podman sets the signal back. MEASURED before (the list
        of errors D-142, D-143, 2027-01-01, podman 4.9.3): 'podman run'
        struck 0.05 s in, the container stayed, 6 of 6; a second Ctrl-C
        ended 'podman rm -f', container and program stayed, 3 of 3.
        hwut answers the signal; the step runs to its end or its limit.
        """
        cwd = self.root or None
        try:
            if said is not None:
                return _ran_aloud(command.argv(line, cwd or ".",
                                               values=values),
                                  cwd, timeout, said)
            done = command.run(line, cwd or ".", timeout=timeout,
                               values=values, own_session_f=True)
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


def _ran_aloud(argv, cwd, timeout, said):
    """RETURN: (int, str), the exit status of 'argv' run in 'cwd' and its
    output, stderr in its place, each line handed to 'said' as it comes.
    Raises subprocess.TimeoutExpired past 'timeout' seconds, the process
    ended."""
    line_list = []
    process   = subprocess.Popen(argv, cwd=cwd, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True,
                                 errors="replace", start_new_session=True)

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
