"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE PROCSITTER'S CONFIGURATION -- the per-call contract
         (exploration R-38, ruled 2026-12-01: procsitter is a module of
         hwut like every other, and its configuration stands here, in
         'engine/configuration/'; procsitter imports it).

Every member is a CAP the procsitter ENFORCES, or the environment
overlay it hands the call. A call's ENVIRONMENTAL needs -- network
reach, bound ports, writable paths beyond the work dir -- are NOT
here: ensuring them is the ORCHESTRATOR's job (it owns the
environment), ABOVE this level. The procsitter neither records nor
enforces them.
______________________________________________________________________________
"""
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class ProcsitterConfig:
    """THE PER-CALL CONTRACT: every field is a CAP the procsitter
    ENFORCES. Each field's explanation is its 'doc' metadata. A limit
    set to None is NO LIMIT: the author wrote 'none' (plan/50 PF-5b)."""
    max_wall_clock_sec: float | None = field(default=300.0, metadata={"doc":
        "the call's total lifetime, from launch to end, in seconds; "
        "bounds a call that is WORKING"})
    max_cpu_time_sec:  int | None = field(default=300, metadata={"doc":
        "CPU seconds of the whole process group (RLIMIT_CPU); a call "
        "that spins is caught here even where the wall clock has room"})
    max_memory_mb:     int | None = field(default=512, metadata={"doc":
        "resident set size of the whole process group in MB, watched; "
        "exceeding it ends the call"})
    max_pids:          int | None = field(default=32, metadata={"doc":
        "processes the call may hold at once (RLIMIT_NPROC): the "
        "fork-bomb cap"})
    max_file_size_mb:  int | None = field(default=10, metadata={"doc":
        "PER FILE (RLIMIT_FSIZE): one file the call writes may not grow "
        "past this many MB"})
    max_disk_mb:       int | None = field(default=100, metadata={"doc":
        "what the call HOLDS on disk in MB -- its scratch ground and the "
        "files it created under the work dir, walked over st_blocks; the "
        "many-files cap a per-file limit cannot catch; a sibling's files "
        "are not this call's (D-24)"})
    max_output_gap_sec: float | None = field(default=None, metadata={"doc":
        "SILENCE cap in seconds: no output on either production port for "
        "this long ends the call; measured from launch, reset by every "
        "chunk; bounds a call that is WAITING. Silence is what the wire "
        "hears: a block-buffered call is silent until it flushes. None: "
        "off"})
    min_free_disk_mb:   int   = field(default=128, metadata={"doc":
        "free-space FLOOR of the work dir's filesystem in MB, the same for "
        "every call on that disk; below it the call is not spawned, or is "
        "terminated, so the OS stays operable"})
    env:                dict  | None = field(default=None, metadata={"doc":
        "ENVIRONMENT OVERLAY merged over the parent's environment at "
        "spawn -- where the framework speaks to the application (e.g. "
        "R-70's 'HWUT_NO_TERMINAL'); None: inherited unchanged"})
    scratch_dir:        str   | None = field(default=None, metadata={"doc":
        "the call's SCRATCH GROUND: made empty before the spawn, exported "
        "as TMPDIR, TMP, TEMP, so what the call creates there is "
        "attributable to it; what still stands after exit is its "
        "leftovers ('ProcsitterResult.created_tuple'); None: the parent's "
        "temp ground, unobserved"})


@dataclass(frozen=True, slots=True)
class ConfigCaps:
    """THE CAPS THE PROCSITTER DOES NOT ENFORCE YET -- they wait on A-4,
    which gives procsitter a field for each. Until then a case that
    states one to confine is refused (exploration R-48), unless the run
    tolerates it ('--ignore=<cap>')."""
    file_handle_max_n:    int   | None = field(default=None, metadata={"doc":
        "open files the call may hold at once; None: unlimited"})
    network:              bool         = field(default=True, metadata={"doc":
        "whether the call may reach the network; True: it may"})
    write_directory_list: tuple | None = field(default=None, metadata={"doc":
        "the directories the call may write; None: the test source's "
        "directory and all below it, filled in when the case runs"})
