"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: ANSWERS ON STDOUT, TALK ON STDERR (intend/55 o-1, ruled
         2026-12-15 (a)). What a face asserts about itself -- a refusal,
         a note, a hint, an error, the usage line -- is diagnostic output;
         POSIX gives it stderr. stdout holds only what was asked for, so a
         machine pipes and parses it.

THE FIRST WORD DECIDES (R3): a line whose first word is one of
TALK_WORD_TUPLE is talk, and so is every indented line right after it
(its '=> hwut.play', the rest of a usage). Every other line is answer.
The set is closed and printed by 'hwut.about --format json'.

ONE PLACE: the launcher puts the splitter in front of stdout before the
face's module is imported, so every 'print' and every 'write' of every
face passes it -- the 270 sites that say REFUSED: need no edit, and a
new one cannot forget the rule.

A MANUAL PAGE IS ANSWER, every line of it: '_core.man_page' says so
('answer_only') -- a page describes refusals, it is none.

THE ORDER IS KEPT where both streams reach one reader ('2>&1'): stdout
is flushed before a line of talk goes out, and stderr after it.
______________________________________________________________________________
"""
import os
import sys

#  THE FIRST WORDS OF TALK (R3): who must act -- the caller (REFUSED:,
#  NOT RECORDED:, EMPTY:, usage:), the environment (ERROR, FAULT:), the
#  tree's author (LINK ERROR), nobody (NOTE:, HINT, WARNING).
TALK_WORD_TUPLE = ("REFUSED", "NOT RECORDED", "EMPTY:", "ERROR", "FAULT:",
                   "LINK ERROR", "NOTE", "HINT", "WARNING", "usage:")


def talk_f(line):
    """RETURN: True, 'line' opens with a word of TALK_WORD_TUPLE -- as
    the word itself, followed by ':', a blank or the line's end; False,
    else."""
    for word in TALK_WORD_TUPLE:
        if not line.startswith(word): continue
        rest = line[len(word):len(word) + 1]
        if word.endswith(":") or rest in ("", ":", " ", "\n", "\r"):
            return True
    return False


class TalkSplitter:
    """
    A text stream standing for stdout: answer lines to 'answer', talk
    lines (and the indented lines right after one) to 'talk'. Whatever
    it does not define -- 'isatty', 'fileno', 'buffer', 'encoding' -- is
    the answer stream's own.
    """
    def __init__(self, answer, talk):
        self._answer  = answer
        self._talk    = talk
        self._pending = ""          # a line not yet ended
        self._talk_f  = False       # the last line ended was talk
        self._talk_gone_f = False   # stderr's reader hung up
        self._answer_only_f = False # a manual page is being written

    def __getattr__(self, name):
        return getattr(self._answer, name)

    def _stream_of(self, line):
        """RETURN: the stream 'line' belongs to; the state follows it."""
        if self._answer_only_f: return self._answer
        if talk_f(line):
            self._talk_f = True
        elif not (self._talk_f and line[:1] in (" ", "\t")):
            self._talk_f = False
        return self._talk if self._talk_f else self._answer

    def _emit(self, line):
        """RETURN: None. 'line' written where it belongs, the other
        stream flushed first so that a merged reader keeps the order."""
        stream = self._stream_of(line)
        if stream is self._talk:
            self._answer.flush()
            self._talk_written(line)
        else:
            self._answer.write(line)

    def _talk_written(self, line=""):
        """RETURN: None. 'line' on the talk stream, flushed. A reader of
        stderr that hung up ('2>&1 | head -1') ends the talk, not the
        face: the face's own exit stands -- what a broken pipe on the
        ANSWER does is the face's to say (E-55)."""
        if self._talk_gone_f: return
        try:
            if line: self._talk.write(line)
            self._talk.flush()
        except (BrokenPipeError, ValueError, OSError):
            self._talk_gone_f = True      # a stream not a TalkStream

    def write(self, text):
        """RETURN: int, the length of 'text', all of it taken."""
        self._pending += text
        while "\n" in self._pending:
            line, self._pending = self._pending.split("\n", 1)
            self._emit(line + "\n")
        return len(text)

    def writelines(self, line_iterable):
        """RETURN: None. Each piece written as by 'write'."""
        for line in line_iterable: self.write(line)

    def flush(self):
        """RETURN: None. A line not yet ended goes out as it stands -- a
        prompt before 'input()' -- and both streams are flushed."""
        if self._pending:
            line, self._pending = self._pending, ""
            self._emit(line)
        self._answer.flush()
        self._talk_written()


def answer_only():
    """RETURN: None. From here on every line on stdout is ANSWER, whatever
    its first word: a manual page was asked for, and all of it is what
    was asked for. MEASURED 2026-12-15: the '--help' of four faces
    ('hwut.accept.apply', 'hwut.config.ignore', 'hwut.sanitize.propose',
    'hwut.support') lost a paragraph opening 'REFUSED where ...' to
    stderr."""
    if isinstance(sys.stdout, TalkSplitter):
        sys.stdout._answer_only_f = True


class TalkStream:
    """
    A text stream standing for stderr. A reader that hung up ends the
    talk, not the face (intend/55 o-1): what is written after that goes
    nowhere, and the face's own exit stands. Whatever it does not define
    is stderr's own.
    """
    def __init__(self, stream):
        self._stream = stream
        self._gone_f = False

    def __getattr__(self, name):
        return getattr(self._stream, name)

    def _hung_up(self):
        """RETURN: None. The descriptor points at /dev/null from here:
        what the stream still holds would fail again at the
        interpreter's last flush and turn the exit into 120 (the Python
        documentation's own remedy for SIGPIPE)."""
        self._gone_f = True
        try:
            devnull = os.open(os.devnull, os.O_WRONLY)
            os.dup2(devnull, self._stream.fileno())
            os.close(devnull)
        except (OSError, ValueError, AttributeError):
            pass

    def write(self, text):
        """RETURN: int, the length of 'text', all of it taken."""
        if not self._gone_f:
            try:
                self._stream.write(text)
            except (BrokenPipeError, ValueError, OSError):
                self._hung_up()
        return len(text)

    def flush(self):
        """RETURN: None."""
        if self._gone_f: return
        try:
            self._stream.flush()
        except (BrokenPipeError, ValueError, OSError):
            self._hung_up()


def split_installed():
    """RETURN: TalkSplitter, standing in 'sys.stdout' from now on -- or
    the one standing there already. 'sys.stderr' is a TalkStream."""
    if not isinstance(sys.stderr, TalkStream):
        sys.stderr = TalkStream(sys.stderr)
    if not isinstance(sys.stdout, TalkSplitter):
        sys.stdout = TalkSplitter(sys.stdout, sys.stderr)
    return sys.stdout


#  ------------------------------------------------------------------------
#  NOTHING WAITS FOR A KEY (intend/55 o-7, ruled 2026-12-15 (a)): a face
#  that would ask, with no terminal to answer, refuses at once and names
#  the way that does not ask. An answer piped in by a machine is a guess.
#  ------------------------------------------------------------------------
#  The faces that ask, and their way without asking -- printed by
#  'hwut.about --format json'.
ASKING_FACE_DB = {
    "hwut.remove": "--dont-ask",
    "hwut.rename": "--dont-ask",
    "hwut.move":   "--dont-ask",
    "hwut.diff":   "--all",
    "hwut.merge":  "--force, or hwut.accept.propose and hwut.accept.apply",
    "hwut.play":   "name the choice, or --all",
}


def terminal_f():
    """RETURN: True, stdin is a terminal a person can answer at; False,
    else -- a pipe, a file, nothing."""
    from hwut.auxiliary.terminal import is_terminal   # not on a TAB's path
    try:
        return sys.stdin is not None and is_terminal(sys.stdin)
    except (AttributeError, ValueError, OSError):
        return False


def no_terminal_refusal(face):
    """RETURN: str, the refusal of 'face' where it would ask and no
    terminal can answer: what it would do, and the way that does not
    ask."""
    return "REFUSED: '%s' would ask, and no terminal is here to answer " \
           "-- %s" % (face, ASKING_FACE_DB[face])
