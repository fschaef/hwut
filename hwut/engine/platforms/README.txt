============================================================================
ENGINE/PLATFORMS -- WHERE TEST APPLICATIONS RUN
============================================================================

Status:  plan/50 PF-1; intend/63 S-4: the Platform class -- what is made
         ready for a run and ended after it --; on it a TOOL ('launched_
         tool.py': a container, a board, a licence) and a HOST of a hosts file
         ('host.py'). The steps of a tool are TASKS of the run plan (plan/50
         PF-3); those of a host are walked by its part of the run
         ('orchestrator/run/host_part.py'); 'hwut.play' walks those of a tool
         itself for its one application.
Layer:   ENGINE, beside the orchestrator. Imports nothing of the faces:
         the engine, the foundation ('auxiliary', 'adm') and the standard
         library, as adm/LAYERING.txt allows (TEST: choice 'imports').

    __init__.py     the names below, for the engine
    platform.py     Platform, E_PlatformStage, E_PlatformFailure,
                    CStepResult
    launched_tool.py LaunchedTool: an entry of 'toolbox.conf' with scripts, with
                    'jobs' or with a '$( )' as probe -- a container that
                    holds others, a board -- for one run: its own probe,
                    its scripts. WHAT IT HOLDS IS ASKED WHERE A CASE ENDS RED
                    ('functional'; spec/63 D-61), never at the launch; what
                    does not answer then stands in 'lacking_db'. 'asked()'
                    for who wants to know before ('hwut.play',
                    'hwut.tools.probe'); 'run_word()', what '%{run}' stands
                    for
    daemon_cache.py where a packed daemon comes from: the cache
                    <cache>/<version>/<system>/, PyPI's 'hwut-daemon'
    daemon_talk.py  DaemonTalk: the wire to a host's daemon, whatever
                    carries it
    link.py         Link: THE KIND OF A HOST, the base class -- what a host
                    is asked on its way up and down, whatever reaches it
    ssh.py          Ssh, the kind 'ssh': the calls of 'ssh' and 'scp' to one
                    host; its system asked, the packed daemon and 'root'
                    brought there
    host.py         Host: a host of a hosts file, on the wire of 'daemon_talk':
                    its bring-up, 'check_revision', its part, its way back;
                    LINK_DB, the class of each kind
    report.py       THE REPORT OF A HOST, AS A FILE ('<dir>/<host>.report':
                    a head line, then the lines of the wire): 'report_read'
                    -- of one that was cut, a case is reported where its end
                    stands; ReportLink, the link to a runner -- what
                    'link.py' asks, asked of the report. WHAT A RED CASE
                    PRINTED stands before its record, 'case.output'
                    (spec/88 4.2); a wire brings the same. The whole report
                    of a run has the same form
    reported_host.py  ReportedHost: a runner, which answers by a report and
                    stands in no hosts file (spec/88 3.1), walked
                    through the steps of 'host.py' -- nothing of it is
                    started. check: the report stands and is this host's;
                    setup: it is of this hwut and of the revision of the
                    run; active: its lines, to who hears a host
    identity.py     identity(): version and the sha256 over
                    engine/compare -- the near side and a daemon must
                    answer alike; RECORD_FORM, the form that a daemon and
                    a share file talk in -- a record, the plan of a host:
                    one of another form is not talked to
    service.py      Service: A SERVICE THAT RUNS hwut ELSEWHERE, a whole run
                    (intend/88), the base class -- which word checks out a
                    commit, 'start', 'state', 'cancel', 'fetch', the line by
                    which a person cancels. Every question answers (value,
                    fault), none raises, waits or asks twice; the token, read
                    from the dialect's variable, goes to the address of the
                    service alone. NO HOST: nothing of the plan reaches it
    service_github.py   ServiceGithub, GitHub Actions: GH_TOKEN
    service_jenkins.py  ServiceJenkins, a Jenkins: JENKINS_TOKEN
    service_file.py THE FILE BY WHICH A SERVICE RUNS hwut: 'text_of', made of
                    'template/<dialect>' and 'service { }' of
                    'HWUT_ROOT/setup.conf'; 'place_of', where it stands in the
                    repository; 'brought', written there, but never over a
                    file without hwut's mark. The names in a template -- jobs,
                    fields, the result -- are those its dialect asks for
    local_host.py   LocalHost: this host as the place of a tool -- how a
                    command line is started here ('ran') and how one asks
                    what is here ('found'); 'lacking_on': what the probe of
                    a tool misses. A LaunchedTool runs its scripts and
                    probes by one; on another host the daemon there does

ONE OBJECT, WALKED THROUGH ITS STEPS             # stage UNPREPARED

    step            from        to           fails as
    check()         any         (unchanged)  NOT AVAILABLE
    setup()         UNPREPARED  PREPARED     NOT PROVIDED
                                             (NOT RENEWED: PREPARED, with what
                                             stood before)
    launch(i)       PREPARED    ACTIVE       NOT LAUNCHABLE
    shutdown(i)     ACTIVE      PREPARED     NOT TERMINABLE
    teardown()      PREPARED    UNPREPARED   NOT REMOVABLE

Every step answers a CStepResult: 'good_f', 'failure' (the name above,
None where it passed), 'remedy' (one line: what is missing), 'log_path'.
A step taken from the wrong stage raises AssertionError naming the object,
the step and the stage; 'setup' wants a passed 'check' before it. A step that
fails leaves the stage. ACTIVE lasts until the last instance launched is
shut down. 'provided()' is check and then setup, for a caller that walks
the steps itself.

WHAT EACH STEP DOES. A script that exits other than 0 fails its step as the
step's name says, its exit and last line the remedy.

    tool        check     its own 'probe', on its host
                setup, launch, shutdown, teardown
                          the scripts of its entry in 'HWUT_ROOT/toolbox.conf',
                          here, in the project's root; the output of a
                          failed one in 'TMP/platform-<name>.log'
                functional
                          THE WAY OF A CASE, ASKED FROM THE TOP (intend/80
                          F-4) where a case that took a tool from it -- or
                          the build of that case -- ended red, before
                          anything is booked. First the tool itself: its
                          'alive' (where it states none, its own probe, being
                          a '$( )'). It does not answer: IT IS THE ROOT, NOT
                          FUNCTIONAL. Then the probes of the held tools that
                          this case took, and of no other -- a name is looked
                          for where the tool runs (PL-18). One is silent: THE
                          ROOT IS THAT TOOL -- the case is the platform's,
                          skipped, not booked, and so is every later case
                          and build of that tool, without running. All
                          answer: the failure is the test's
    host        check     it can be reached, as its kind reaches it (ssh: it
                          answers with hwut's key, its host key known)
                setup     the packed daemon, sent where its sha256 differs, and
                          started ('platform.ready' within
                          'HWUT_DAEMON_READY_SEC', 60 s; the same compare);
                          the host's 'setup'; 'check_revision'
                launch    the host's 'launch'
                run_part  THE PLAN of the host to the daemon ('plan.run');
                          its events and records answered back; three
                          heartbeats missed NOT FUNCTIONAL, and so a host
                          that did not take its plan ('plan.done' says why)
                shutdown  the host's 'shutdown'
                teardown  the host's 'teardown', then the daemon ends
                the scripts are those of the hosts file, run there in 'root',
                under the daemon

A HOST HAS A KIND (intend/78 K-1, K-3; spec/63 section 15): 'kind: "ssh"' in
the hosts file, 'ssh' where none is stated. One class per kind under 'Link'
answers six things -- 'fault_of_reach', 'fault_of_hwut', 'fault_of_root',
'sent', 'removed', 'daemon_argv' --, and 'Host' asks nothing else of it. A new
kind is a class in 'LINK_DB'; its 'KEY_TUPLE' names the keys of a host that it
alone reads, and the hosts file's reader takes them from there (TEST: 'kinds').

WHAT A CONTAINER'S TOOL CANNOT DO, said rather than hidden: a path outside
the mounted root does not exist in it; the caller's environment does not
reach the tool (its working directory does); stdin passes, a terminal does
not.

WHAT IS THE SAME ON BOTH SIDES OF THE WIRE: hwut, its compare, the revision
of the tree -- and THE PLAN: the daemon is handed the nodes of its host and
operates them (intend/82 H-2). It chooses nothing; it is told the tools
that the hosts file says it has, to place the cases of its plan as this side
placed them, and the limits that it states.

WHY:   RATIONALE.txt PL-12 to PL-15 (what spec/63 held in its sections 4,
       13, 14, 15); exploration R-119, run O-77, O-80.
SPEC:  adm/WORK/spec/50-platform.txt, sections 1 and 9.
PLAN:  adm/WORK/plan/50-platform.txt.
