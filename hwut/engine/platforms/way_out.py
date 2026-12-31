"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE WAY OUT OF A RUN THAT IS BROKEN OFF: nothing of a tool is left.

A run that ends by itself walks 'shutdown' and 'teardown' as tasks of its
plan. A run that is broken off -- Ctrl-C, SIGTERM, a fault of hwut -- has
no plan left to walk. What its tools started is ended here, wherever each
stands (the list of errors, 2026-12-31, measured with podman by the agent of
intend/88):

    D-142   Ctrl-C while 'launch' starts the container: the step is waited
            for, then the container is shut down. Judged by its stage at
            the signal it was not ACTIVE, and stayed.
    D-143   a second Ctrl-C while the first is answered: not heard. The
            signals are ignored while this works, and what it starts
            inherits that; a 'shutdown' that the second signal ended left
            the container.
    D-144   'teardown' runs after 'shutdown': what 'setup' made for this
            run (an image tag of the run) does not stay.

It is bounded by the time limits of the scripts it starts
('platform.SCRIPT_SEC'); 'kill -9' ends hwut at any time.
______________________________________________________________________________
"""
import signal
import sys


def ended_by_force(platform_iterable, write=None):
    """
    RETURN: bool, True where nothing of the platforms 'platform_iterable'
            is left -- each waited for, shut down and torn down
            ('Platform.ended_by_force');
            False, where a step of one failed: each is said by 'write'
            (default: stderr), a line 'tool '<name>' <FAILURE>: <remedy>'.

    SIGINT and SIGTERM are ignored from here until the last step has
    ended, then answered again as they were before.
    """
    write       = write or sys.stderr.write
    previous_db = _signals_ignored()
    good_f      = True
    try:
        for platform in platform_iterable:
            for result in platform.ended_by_force():
                good_f = False
                write("tool '%s' %s: %s\n"
                      % (platform.name, result.failure.value, result.remedy))
    finally:
        for number, previous in previous_db.items():
            signal.signal(number, previous)
    return good_f


def _signals_ignored():
    """RETURN: dict, signal number -> the handler it had, of SIGINT and
    SIGTERM, both ignored now; empty, where this is not the main thread
    (only there a handler can be set) -- then they are answered as before."""
    result = {}
    for name in ("SIGINT", "SIGTERM"):
        number = getattr(signal, name, None)
        if number is None: continue
        try:
            result[number] = signal.signal(number, signal.SIG_IGN)
        except (ValueError, OSError):
            pass
    return result
