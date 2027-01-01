"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

WHOSE A NEW FILE IS, where several calls share one work directory.

The disk cap counts what THE CALL holds (D-24): its scratch ground whole,
and what is new below the work directory since it started. "New since it
started" is the call's own only while it is alone there. MEASURED
2027-01-01 (D-149): a call that slept, cap 10 MB, beside a call that
wrote 30 MB into the same directory, was ended 'FAIL_DISK_USAGE_EXCEEDED'
-- on GitHub a case of the Verilog demonstration, twice, while its
neighbour's build stood in the directory.

THE RULE. What appears below a work directory is the call's own where no
other call can have made it: none that runs there now, and none that
ended there since this call last looked, is without it in what stood
when it began. What two calls can have made is charged to neither. It is
decided once, when a call first sees the path, and stays so.

    call A  |---------------------------|       a.bin: A alone -> A's
    call B        |-----------|                 b.obj: A and B -> nobody's
                    ^ b.obj appears
    call C                        |--------|    b.obj stood when C began

WHAT THIS GIVES UP: a call that writes without end beside a neighbour is
no longer stopped by the disk cap for what it writes into the shared
directory. Its file-size cap, its wall clock and the floor of free space
('min_free_disk_mb') still stop it; its scratch ground is always its own.

One ledger per work directory, kept while a call runs there; for the
calls of this process (hwut starts the calls of a directory from one).
______________________________________________________________________________
"""
import threading
import time

_LOCK = threading.Lock()
_DB   = {}          # work directory (str) -> _CShared


class _CShared:
    """What the calls of one work directory share."""
    __slots__ = ("active_db", "ended_list", "owner_db")

    def __init__(self):
        self.active_db  = {}    # call -> [standing before, last look]
        self.ended_list = []    # (when it ended, standing before)
        self.owner_db   = {}    # path -> call, or None: nobody's


def begun(work_dir, call, standing_before):
    """RETURN: None. The call 'call' (any object, by identity) runs in
    'work_dir' from now on; 'standing_before' is what stood there when it
    began."""
    with _LOCK:
        shared = _DB.setdefault(str(work_dir), _CShared())
        shared.active_db[call] = [standing_before, time.monotonic()]


def ended(work_dir, call):
    """RETURN: None. The call 'call' runs in 'work_dir' no longer. The
    ledger of a directory in which no call runs is dropped."""
    with _LOCK:
        shared = _DB.get(str(work_dir))
        if shared is None: return
        entry = shared.active_db.pop(call, None)
        if not shared.active_db:
            del _DB[str(work_dir)]
        elif entry is not None:
            shared.ended_list.append((time.monotonic(), entry[0]))


def looked(work_dir, call):
    """RETURN: None. 'call' has walked 'work_dir' to its end: what
    appears from now on is judged against the calls since this moment."""
    with _LOCK:
        shared = _DB.get(str(work_dir))
        if shared is not None and call in shared.active_db:
            shared.active_db[call][1] = time.monotonic()


def own_f(work_dir, call, path):
    """
    RETURN: True,  the path 'path' (below 'work_dir', absent from what
                   stood when 'call' began) is the call's own: no other
                   call can have made it. Also for a call that was never
                   said to have 'begun' -- it is then taken to be alone.
            False, it is another call's, or nobody's: two calls can have
                   made it.
    """
    with _LOCK:
        shared = _DB.get(str(work_dir))
        if shared is None or call not in shared.active_db: return True
        if path in shared.owner_db: return shared.owner_db[path] is call
        since = shared.active_db[call][1]
        other_f = any(path not in standing
                      for other, (standing, _) in shared.active_db.items()
                      if other is not call) \
               or any(path not in standing
                      for when, standing in shared.ended_list
                      if when >= since)
        shared.owner_db[path] = None if other_f else call
        return not other_f
