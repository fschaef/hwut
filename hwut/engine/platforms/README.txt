============================================================================
ENGINE/PLATFORMS -- WHERE TEST APPLICATIONS RUN
============================================================================

Status:  plan/50 PF-1, PF-C: the Platform class, 'local' and 'container'
         on it; a container is a TOOLBOX (U-60): the applications run
         here, the tools they call in the container. In a run the steps
         are TASKS of the run plan (plan/50 PF-3): the check also
         before the run (a platform not available refuses it), setup,
         launch and shutdown when the scheduler starts them; 'hwut.play'
         walks them itself for its one application.
Layer:   ENGINE, beside the orchestrator. Imports nothing of the faces:
         the engine, the foundation ('auxiliary', 'adm') and the standard
         library, as adm/LAYERING.txt allows (TEST: choice 'imports').

    __init__.py     of(name, spec), entry_faults(name, spec), keys(kind),
                    kind_tuple(), LOCAL
    platform.py     Platform, E_PlatformStage, E_PlatformFailure,
                    CStepResult
    local.py        Local: every step passes, nothing laid over
    container.py    Container: podman or docker as a toolbox -- the
                    image built from its recipe where it does not stand,
                    started idle with the project's root mounted at its
                    own path, one stand-in per program of its tools;
                    also 'engine' and 'root_of', which 'hwut.dev.podman.*'
                    take from here; 'role' -- "toolbox" (default)
                    or "host"
    board.py        Board: hardware in the loop -- no step of its own,
                    the entry's scripts alone ('check' required); one
                    job ('job_n'); its tools this machine's (run O-49)
    daemon_cache.py where a packed daemon comes from: the cache
                    <cache>/<version>/<system>/, PyPI's 'hwut-daemon'
    daemon_talk.py  DaemonTalk: the wire to a host's daemon, whatever
                    carries it
    ssh.py          Ssh: a remote host over ssh -- daemon sent, the
                    entry's scripts run there, part run there, booked
                    here (run O-50, O-56)
    host.py,        Host: a container with 'role: "host"' as a REMOTE
                    HOST -- a daemon inside runs the cases bound to it
                    (spec/50 section 9; run O-48)
    identity.py     identity(): version and the sha256 over
                    engine/compare -- the near side and a daemon must
                    answer alike
    host_wire.py    LocalHost, SshHost: the HOST of intend/63 -- a wire,
                    not a kind: 'local' by system calls, every other
                    host by the ssh wire of 'ssh.py' (S-3a: no caller yet)
    tool_instance.py ToolInstance: a tool on a host -- probe, 'at_once',
                    its '$( )' scripts once per run, no shell between;
                    KindTool: a board's or a container's work wrapped
                    (S-3a: no caller yet)

A PLATFORM IS ONE OBJECT, WALKED THROUGH ITS STEPS

    platform = platforms.of(name, spec, program_tuple, root)
                                                # stage UNPREPARED

    step            from        to           fails as
    check()         any         (unchanged)  NOT AVAILABLE
    setup()         UNPREPARED  PREPARED     NOT PROVIDED
    launch(i)       PREPARED    ACTIVE       NOT LAUNCHABLE
    shutdown(i)     ACTIVE      PREPARED     NOT TERMINABLE
    teardown()      PREPARED    UNPREPARED   NOT REMOVABLE

Every step answers a CStepResult: 'good_f', 'failure' (the name above,
None where it passed), 'remedy' (one line: what is missing), 'log_path'.
A step taken from the wrong stage raises AssertionError naming platform,
step and stage; 'setup' wants a passed 'check' before it. A step that
fails leaves the stage. ACTIVE lasts until the last instance launched is
shut down. 'provided()' is check and then setup, for a caller that walks
the steps itself.

A PLATFORM'S PARTICULARITIES ARE SCRIPTS (run O-56): every platform,
'local' included (O-57), takes one command per step in its entry, the step's name as the
key -- 'check', 'setup', 'launch', 'shutdown', 'teardown'. Check, setup
and launch run theirs after the kind's own step, where it passed;
shutdown and teardown before it. A script runs where the platform's work
is: on an ssh host, in its 'root' there; for 'local', a board and a
container, here, in the project's root. A platform whose entry states no
script -- 'local' by default -- has no step planned: its steps pass. Exit other than 0 fails the step as its name
says, the command's exit and last line the remedy, its output in
'TMP/platform-<name>.log'. A 'check' script is asked any number of
times, at any stage (U-75): it states whether the platform can be had and
changes nothing. The table below is each kind's own step.

    container   check     the engine on PATH and the image standing, or
                          a recipe file to build it from
                setup     the image built where the check saw none --
                          check and setup ask the engine for the image
                          ONCE
                launch    the container started, idle: the root mounted at
                          its own path and the working directory, the user
                          kept, HOME at /tmp; a stand-in per program in
                          '<tmp>/hwut-<platform>-<pid>-<instance>/':
                            exec <engine> exec -i -w "$PWD" <container> \
                                 <program> "$@"
                shutdown  the container removed, the stand-ins with it
                teardown  nothing
    host        check, setup  as 'container'
                launch    the container started, then the daemon in it
                          ('exec -i'); 'platform.ready' awaited
                          ('HWUT_DAEMON_READY_SEC', 60 s) and its
                          identity compared: another one NOT LAUNCHABLE
                run_part  the near command line to the daemon; its events
                          and records answered back; three heartbeats
                          missed NOT FUNCTIONAL
                shutdown  'platform.shutdown', the daemon ended, the
                          container removed
    board       every     nothing of its own: the entry's scripts alone,
                step      'check' required; its tools are probed here
    ssh         check     the host answers ssh with hwut's key, its host
                          key known
                setup     the host's system, 'root' made there, the
                          packed daemon sent where its sha256 differs;
                          the code to test is the 'setup' script's
                launch    the daemon started over ssh
                shutdown  the daemon told to end, the connection closed
    local       nothing of its own: its entry's scripts alone, none
                by default (O-57); a test naming no platform is its

'env_overlay(instance)' is what an application of the platform runs
under: for a container, PATH led by the stand-ins' directory. The
orchestrator lays it over every call of such an application -- build,
deploy, execute -- and over nothing else.

WHAT A STAND-IN CANNOT DO, said rather than hidden: a path outside the
mounted root does not exist in the container; the caller's environment
does not reach the tool (its working directory does); stdin passes, a
terminal does not. A tool's probe ('HWUT_ROOT/tools.rst') is not run in
the container yet: a declared tool is taken as there.

'is_ready()' (PF-3) stands on every platform: the base answers from
'check' -- the kind's and the entry's script; a container adds its image
still to build (run O-58: a board and an ssh host had none, and
'hwut.help' crashed on them).

SPEC:  adm/WORK/spec/50-platform.txt, section 1; adm/WORK/spec/42-
       platforms.txt, sections 4 (the services) and 5 (the stream).
PLAN:  adm/WORK/plan/50-platform.txt.
