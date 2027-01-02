"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: IS ANOTHER hwut AT WORK ON WHAT IS READ HERE? (spec/88 3.16; ruled
         2027-01-02, 07:29)

    worker_tuple(path_iterable)     who holds which of these TEST directories
    worker_note(worker_tuple)       the NOTE of a face that shows
    watch = CBookWatch(directory)   before a face that JUDGES reads
    watch.fault()                   and after it: why its answer would not hold

NOBODY WHO READS TAKES THE LOCK, and nobody waits: a run is never refused
because somebody reads. A face that shows says so and goes on. A face that
judges, 'hwut.gate', refuses: a run may just now turn red what is green in the
book. That a run came in between is seen by the lock after the reading, and by
the files: they are others then.

The lock is that of ONE TEST directory ('auxiliary/directory_mutex.py'): runs in
other directories concern nobody. Where the system cannot say whether a process
lives there is no lock, and nobody is named.
______________________________________________________________________________
"""
import os

from ...auxiliary.directory_mutex import living_holder
from ...auxiliary.file_state      import file_state
from ...auxiliary.shown_path      import shown_path
from ...engine.bookkeeper         import roster
from ...engine.bookkeeper.bookkeeper      import book_path_of
from ...engine.bookkeeper.revision_record import path_of


def worker_tuple(path_iterable):
    """RETURN: tuple of (str, int), for each of the TEST directories
    'path_iterable' that another living process holds: the directory and the
    number of the process."""
    held_list = [(path, living_holder(path)) for path in path_iterable]
    return tuple((path, pid) for path, pid in held_list
                 if pid is not None and pid != os.getpid())


def worker_note(worker_tuple):
    """RETURN: str, the NOTE that the directories of 'worker_tuple', which are
    shown, are worked on; None, where none is."""
    if not worker_tuple: return None
    return "NOTE: %s; the verdicts there may still change" \
           % _said(worker_tuple)


class CBookWatch:
    """The books of the TEST directories below 'directory' -- those that the
    project knows to hold records --, as they stand at this instant."""

    def __init__(self, directory):
        self._path_tuple = _test_directories_of(directory)
        self._before     = self._looked()

    def _looked(self):
        """RETURN: (tuple, dict), who is at work now; per directory the state
        of its two files."""
        return (worker_tuple(self._path_tuple),
                {path: (file_state(book_path_of(path)),
                        file_state(path_of(path)))
                 for path in self._path_tuple})

    def fault(self):
        """RETURN: str, why what was read since does not hold: a run is at work,
        or was; None, where it holds."""
        workers, state_db = self._looked()
        workers = self._before[0] or workers
        if workers:
            return "%s: its verdicts may still change => again, when it has " \
                   "ended" % _said(workers)
        other_list = [path for path in self._path_tuple
                      if state_db[path] != self._before[1][path]]
        if other_list:
            return "the verdicts in '%s' have changed while they were read " \
                   "=> again" % _named(other_list[0])
        return None


def _test_directories_of(directory):
    """RETURN: tuple of str, the TEST directories at and below 'directory' that
    hold records, by the roster of its project."""
    here = os.path.realpath(directory)
    root = roster.root_of(here)
    if root is None: return ()
    path_list = [os.path.realpath(roster.directory_of(root, entry))
                 for entry in roster.entry_tuple(root)]
    return tuple(path for path in path_list
                 if path == here or path.startswith(os.path.join(here, "")))


def _said(worker_tuple):
    """RETURN: str, that a run is at work in the directories of
    'worker_tuple': the first, and how many more."""
    path, pid = worker_tuple[0]
    more_n    = len(worker_tuple) - 1
    return "a run is at work in '%s', pid %i%s" \
           % (_named(path), pid, ", and in %i more" % more_n if more_n else "")


def _named(path):
    """RETURN: str, the directory 'path' as it is reached from here."""
    return shown_path(os.path.relpath(path))
