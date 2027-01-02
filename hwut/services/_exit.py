"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE EXIT STATUS LAW (E-1) -- one enum, every service face
         relates. What the shell, a Makefile and a CI step read as the
         whole verdict where nothing else is captured.

    OK        nothing refused, nothing failed
    FAULT     a fault was met, or a test failed; the face still
              printed what stands
    REFUSED   the command line cannot be READ: an unknown option, a
              malformed wish, a directory that does not exist --
              refused at the door, by name, with the usage line;
              or A CASE MAY NOT RUN: a cap in force for it cannot be
              enforced here and the root conf does not acknowledge it
              (E-135) -- whatever else passed
    EMPTY     the command line reads, and asks for NOTHING: a wish
              that selects no test, a directory holding no test
              application
    SIGPIPE   the unix convention 128+13: the reader hung up; the face
              went quiet instead of crashing
    SIGINT    the unix convention 128+2: the person pressed Ctrl-C
    SIGTERM   the unix convention 128+15: something asked the face to
              stop

A SIGNAL IS AN ENDING, NOT A CRASH (E-55). 'guarded()' wraps a face's
'main': a terminal signal leaves ONE LINE on stderr --

    hwut.run ended forcefully.

-- and the shell's own code. No traceback of any kind reaches the
person: what the interpreter would print is the face's INNARDS, and
the person did not ask to read them; they asked it to stop.

'IntEnum': 'sys.exit()' takes a member unchanged, and a standing
suite's 'status == 2' keeps holding while the faces migrate.
______________________________________________________________________________
"""
from enum import IntEnum
from hwut.auxiliary.shown_path import shown_path


class E_ExitCode(IntEnum):
    OK      = 0
    FAULT   = 1
    REFUSED = 2
    EMPTY   = 3
    #  A RUN NOT COMPLETE (spec/50 D-9; ruled 2026-12-08 (a)): a platform
    #  failed -- its setup, its launch, or while active -- and its cases
    #  were skipped, unbooked. It wins over FAULT (F-5): the result says
    #  less than was asked.
    INCOMPLETE = 4
    SIGPIPE = 141
    SIGINT  = 130
    SIGTERM = 143


DEBUG_KEYWORD = "--debug-exception"


def _debug_wanted_f(argument_tuple):
    """
    RETURN: bool, True where the guard is to stand aside -- the keyword
            stood in the command line, or 'VUT_DEBUG_EXCEPTION' says so.

            The keyword is CONSUMED where it stood: it is the GUARD'S
            word, not any face's, so no face declares it and none sees
            it. That is why it works everywhere at once, and why a face
            that knows nothing of it cannot refuse it.
    """
    import os
    import sys

    found_f = False
    for word_list in (sys.argv,) + tuple(each for each in argument_tuple
                                         if isinstance(each, list)):
        while DEBUG_KEYWORD in word_list:
            word_list.remove(DEBUG_KEYWORD)
            found_f = True
    if found_f: return True
    return os.environ.get("VUT_DEBUG_EXCEPTION") not in (None, "", "0")


def unraisable_file_name():
    """
    RETURN: str, the file where the teardown's unraisables are recorded:
            'hwut-unraisable-<user>.txt' in the temporary directory --
            outside every tree, one per person, so no run leaves a
            file in a tree and no person writes over another's.
    """
    import getpass
    import os
    import tempfile
    try:
        user = getpass.getuser()
    except Exception:
        user = str(os.getuid()) if hasattr(os, "getuid") else "user"
    return os.path.join(tempfile.gettempdir(), "hwut-unraisable-%s.txt" % user)


#  THE SIGNAL THAT ASKED THE FACE TO END, while its KeyboardInterrupt is
#  on the way to 'guarded' (None: none is).
_ENDING = {"signal": None}
RESTRIKE_SEC = 0.05


def _ending_struck_again(unraisable):
    """
    RETURN: True,  'unraisable' is the ending's own KeyboardInterrupt,
                   IGNORED by Python where it was raised -- and the signal
                   is sent to this process again, RESTRIKE_SEC later, from
                   a thread: by then the main thread has left the place
                   that ignores.
            False, else.

    THE ENDING MUST BE HEARD (MEASURED 2026-12-15, 'test-bubble.py
    sigterm', unstable 1 of 10 to 1 of 80): 'guarded' turns SIGTERM into a
    KeyboardInterrupt raised by the handler, wherever the main thread is.
    Inside a weakref callback or a '__del__' Python does not propagate an
    exception; it hands it to 'sys.unraisablehook' and goes on. The run
    was seen with the handler's frame in '_weakrefset._remove', called
    from asyncio's loop: the signal was spent, 'hwut.run' ran on, its
    tests and its container with it.
    """
    import os
    import threading
    signal_n = _ENDING["signal"]
    if signal_n is None or unraisable.exc_type is None \
       or not issubclass(unraisable.exc_type, KeyboardInterrupt):
        return False
    timer = threading.Timer(RESTRIKE_SEC,
                            lambda: _ENDING["signal"] is not None
                                    and os.kill(os.getpid(), signal_n))
    timer.daemon = True
    timer.start()
    return True


def unraisable_to_file(name):
    """
    RETURN: None. 'sys.unraisablehook' set so that what Python cannot
            raise -- a '__del__' failing, mostly in the teardown -- is
            APPENDED to 'unraisable_file_name()' with its traceback, and
            the first one of this process says so on stderr in one line:

                NOTE: <name>: an object failed to close at exit => "<file>"

    THE TRACEBACK IS EVIDENCE, NOT TALK (E-225): it is kept, but not on
    the person's command line, after the face's last line, where nobody
    can act on it. Where the file cannot be written, the line says so
    instead of naming it. The hook itself never raises.
    """
    import os
    import sys
    import traceback

    said = {"f": False}

    def hook(unraisable):
        """RETURN: None. One unraisable recorded; the NOTE said once. An
        ending Python ignored is no failing object: it strikes again."""
        try:
            if _ending_struck_again(unraisable): return
            file_name = unraisable_file_name()
            message   = unraisable.err_msg or "Exception ignored in"
            text_list = ["=== %s (pid %d): %s: %r\n"
                         % (name, os.getpid(), message, unraisable.object)]
            if unraisable.exc_type is not None:
                text_list.extend(traceback.format_exception(
                    unraisable.exc_type, unraisable.exc_value,
                    unraisable.exc_traceback))
            try:
                with open(file_name, "a", encoding="utf-8", newline="\n") as fh:
                    fh.write("".join(text_list))
                where = '=> "%s"' % shown_path(file_name)
            except OSError as error:
                where = "(not recorded: %s)" % error.strerror
            if not said["f"]:
                said["f"] = True
                sys.stderr.write("NOTE: %s: an object failed to close at "
                                 "exit %s\n" % (name, where))
                sys.stderr.flush()
        except Exception:  # noqa: S110 -- a hook that raised would print the traceback it exists to keep off the line
            pass

    sys.unraisablehook = hook


def guarded(name, main_f, *argument_tuple, **argument_db):
    """
    RETURN: int, what 'main_f' returns -- or the ending's own code
            where a terminal signal or a hung-up reader stopped it:
            SIGINT (Ctrl-C), SIGTERM, SIGPIPE.

    ONE LINE ON STDERR AND NOTHING ELSE where an ending stops the
    face -- the interpreter's own teardown noise included: '<name> ended forcefully.'.
    On every other ending the teardown's unraisables go to a file, said
    in one NOTE line ('unraisable_to_file', E-225). SIGTERM is turned into the same
    ending as Ctrl-C by a handler installed for the face's duration
    and RESTORED after it -- a face never leaves a handler behind for
    whatever runs next in the process.
    """
    import os
    import signal
    import sys

    #  '--debug-exception' (or VUT_DEBUG_EXCEPTION=1) STANDS THE GUARD
    #  ASIDE. E-55 turns a terminal signal into one quiet line, which is
    #  right for a person ending a face on purpose and WRONG for anybody
    #  trying to find out where a face is stuck: the KeyboardInterrupt
    #  is swallowed here, so 'PYTHONFAULTHANDLER' never fires and a hang
    #  cannot be inspected at all. With this said, the signal and its
    #  traceback go through untouched.
    #  ANSWERS ON STDOUT, TALK ON STDERR (intend/55 o-1) for a face run
    #  as 'python3 -m <module>' too, where the launcher stood nowhere.
    from ._streams import split_installed
    split_installed()

    debug_f = _debug_wanted_f(argument_tuple)
    if debug_f:
        #  ARMED FOR A FATAL SIGNAL TOO, so that a face wedged in C code
        #  -- a terminal read, a lock -- names its line as well.
        __import__("faulthandler").enable()
        #  THE LAUNCHER'S EARLY HANDLER ('_launch.ending_before_guard')
        #  stands aside too: the signal goes through untouched.
        try:
            signal.signal(signal.SIGTERM, signal.SIG_DFL)
        except (ValueError, OSError, AttributeError):
            pass
        return main_f(*argument_tuple, **argument_db)

    #  EVERY ENDING, NOT ONLY A FORCED ONE (E-225): a face that ends
    #  well still tears down its loop, and a transport outliving it
    #  printed 'Exception ignored in: ...' under 'RESULTS'. Installed
    #  here and left in place: the teardown comes after 'guarded'.
    unraisable_to_file(name)

    ending = {"code": E_ExitCode.SIGINT}

    def stop(signal_n, frame):
        """RETURN: never. The signal becomes the ending Ctrl-C is, and
        names itself: the shell reads 128 + the signal's own number."""
        ending["code"] = 128 + signal_n
        _ENDING["signal"] = signal_n     # '_ending_struck_again'
        #  AS Ctrl-C IS ANSWERED, by whoever answers it now. Where an
        #  event loop runs, that is asyncio's own handler: it CANCELS the
        #  main task and raises nothing here -- a KeyboardInterrupt
        #  raised into the loop's own code at any line left it waiting
        #  for tasks that could not end (MEASURED 2026-12-15: 'hwut.run'
        #  idle in '_cancel_all_tasks', 1 run of 300). Elsewhere it is
        #  Python's, which raises it.
        as_ctrl_c = signal.getsignal(signal.SIGINT)
        if callable(as_ctrl_c): as_ctrl_c(signal.SIGINT, frame)
        else:                   raise KeyboardInterrupt

    previous = None
    try:
        previous = signal.signal(signal.SIGTERM, stop)
    except (ValueError, OSError, AttributeError):
        pass                       # not the main thread, or no SIGTERM
    #  HOWEVER THE FACE WAS STARTED -- by its launcher or as a module
    #  ('python -m hwut.services...') -- it writes UTF-8 and ends a line
    #  with a line feed (MEASURED 2027-01-02 on windows-latest: a module
    #  wrote '\r\n' to stdout and '\n' into the file of its '-o';
    #  'test-sanitize.sh propose').
    from ._launch import utf8_streams
    utf8_streams()
    try:
        code = main_f(*argument_tuple, **argument_db)
        #  WHAT IS STILL TO BE WRITTEN, HERE: a reader that hung up is met
        #  inside this guard, not by the interpreter at its exit (MEASURED
        #  on Windows: exit 120 and its words on stderr).
        sys.stdout.flush()
        return code
    except KeyboardInterrupt:
        _ENDING["signal"] = None         # heard
        sys.stderr.write("%s ended forcefully.\n" % name)
        #  AND NOTHING AFTER IT EITHER: a loop torn down mid-flight
        #  leaves objects whose '__del__' raises while the interpreter
        #  shuts down, and Python prints those as 'Exception ignored
        #  in: ...' with a traceback -- after this line, where nobody
        #  can act on them. The unraisable hook is silenced for the
        #  remainder of a process that is already ending.
        sys.unraisablehook = lambda unraisable: None
        return ending["code"]
    except OSError as error:
        #  THE READER HUNG UP ('hwut.diff ... | head'): an ordinary
        #  ending. stdout is pointed at the void so the interpreter's
        #  own flush at exit cannot raise a second time. What says so
        #  differs by system ('reader_gone_f').
        from ..auxiliary.reader_gone import reader_gone_f
        if not reader_gone_f(error): raise
        try:
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        except OSError:
            pass
        return E_ExitCode.SIGPIPE
    finally:
        _ENDING["signal"] = None
        if previous is not None:
            #  A 'finally' must not raise over what it closes: restoring
            #  can fail only as 'signal.signal' fails -- ValueError, off
            #  the main thread -- and then nothing was installed either.
            try:                signal.signal(signal.SIGTERM, previous)
            except ValueError:  pass
