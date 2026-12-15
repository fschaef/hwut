"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A COMMAND WITH A TERMINAL ON STDIN, THE ANSWERS TYPED INTO IT.

    python3 -m hwut.support.test_writing.python.terminal_stdin \\
            '<answers>' <command> [<argument>]...

A face that would ask a person refuses where no terminal is (intend/55
o-7): an answer piped in is a guess. A TEST of the asking itself plays
the person: this gives the command a pseudo-terminal on stdin and types
'<answers>' into it ('\\n' a line end, as printf reads it), then the end
of input. stdout and stderr stay what the caller made them -- a pipe, a
file -- so the page reads them as ever.

EXIT: the command's own.
______________________________________________________________________________
"""
import os
import sys


def typed(command_list, answers):
    """
    RETURN: int, the exit status of 'command_list' run with a terminal on
            its stdin, 'answers' typed into it and then the end of input;
            127, where the command cannot be started.
    """
    import pty
    import select
    import subprocess
    import termios
    master, slave = pty.openpty()
    #  NO ECHO: what is typed is not written back; the person's keys are
    #  not part of what the page reads.
    attribute = termios.tcgetattr(slave)
    attribute[3] &= ~termios.ECHO
    termios.tcsetattr(slave, termios.TCSANOW, attribute)
    try:
        process = subprocess.Popen(command_list, stdin=slave)
    except OSError as error:
        sys.stderr.write("terminal_stdin: %s\n" % error)
        return 127
    finally:
        os.close(slave)
    #  THE END OF INPUT is Ctrl-D at the start of a line.
    text = answers.encode().decode("unicode_escape")
    if text and not text.endswith("\n"): text += "\n"
    os.write(master, (text + "\x04").encode())
    while process.poll() is None:
        #  The terminal's own output side is drained, so it never fills.
        ready, _, _ = select.select([master], [], [], 0.05)
        if ready:
            try:
                os.read(master, 4096)
            except OSError:
                break
    code = process.wait()
    os.close(master)
    return code


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.stderr.write("usage: terminal_stdin '<answers>' <command> "
                         "[<argument>]...\n")
        sys.exit(2)
    sys.exit(typed(sys.argv[2:], sys.argv[1]))
