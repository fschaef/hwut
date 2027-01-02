==============================================================================
services -- THE COMMAND LINE FACES
==============================================================================

One file per face; each exports 'main(argv, write) -> int'. 'argv' is the
command line WITHOUT the program's own name; 'write' takes one line at a
time and is 'print' where none is given, so a test drives a face without a
process. Every face answers '--help' with its full documentation and takes
'--directory=<path>', reading the current directory else.

EXIT STATUS, common to every face -- ONE enum, 'E_ExitCode'
('_exit.py'); every face returns its members and nothing else:

    0  OK       nothing refused, nothing failed -- for a QUERY (report,
                report.*, diff, plan, features.report, about): it
                answered, whatever it reports (intend/55 o-6)
    1  FAULT    a test failed (run, accept), 'hwut.gate' says no-go, or
                a face could not do its own work; the face still
                printed what stands
    2  REFUSED  the command line cannot be READ: an unknown option, a
                malformed wish, a directory that does not exist --
                refused at the door, by name, with the usage line
    3  EMPTY    the command line reads, and asks for NOTHING: a wish
                that selects no test, a tree holding no test directory
    4  INCOMPLETE  a platform failed (setup, launch, or while active)
                and its cases were skipped, unbooked -- 'hwut.run';
                wins over FAULT (spec/50 D-9, F-5). '[UNTESTED]' in a
                report is its answer, not its exit (intend/55 o-6);
                'hwut.gate' exits 4 where a case untested on the
                revision is all that blocks it (o-8)
  141  SIGPIPE  the unix convention 128+13: the reader hung up; the
                face went quiet instead of crashing

THE MACHINE CONTRACT (intend/55), kept by every face:

    stdout      the ANSWER alone; refusals, NOTE, HINT, ERROR, usage on
                STDERR -- the first word decides ('_streams.py'), so a
                pipe holds only what was asked for (o-1)
    --format json
                the answer as ONE structure on the faces that answer a
                question (o-2): "format": 1, "face", "hwut"; "reason"
                and "category" words of closed lists, the prose in
                "text" (o-3); every time under "volatile" (o-4)
    no key      a face that would ask, with no terminal, refuses at once
                and names its way without asking (o-7)
    hwut.about --format json
                the contract itself, read from the tables the faces use:
                the faces, the exits, the words, the streams (o-5)
    hwut.gate   THE ONE FACE WHOSE ANSWER IS ITS EXIT: may the revision
                be released? (o-8) -- see 'gate.py'

The faces:

    hwut.config.show   (lib/config/show.py)
                 what the framework READ: the configuration as a tree,
                 syntax checked, defaults resolved. One file's, or the
                 whole directory's. '--no-default' drops what nobody
                 stated; '--provenance' names the place of every stated
                 value; '--gnu' names it as 'file:line:column'. The
                 printed form is the specification language itself and
                 can be read back (R-50).

    hwut.tools.list          (lib/tools/list.py)
    hwut.tools.dependencies  (lib/tools/dependencies.py)
    hwut.tools.probe         (lib/tools/probe.py)
                 the tools of 'HWUT_ROOT/toolbox.conf', by their paths
                 (intend/63 H-39). 'list': where a tool is, its call,
                 and, with a hosts file, who provides it; it starts
                 nothing.
                 'dependencies': which test runs need which tool and who
                 states the need; '--runs' the other way round; under NO
                 PLACE the runs that nothing can serve -- a tool that is
                 not defined, tools of two places. Those
                 REFUSE 'hwut.run', 'hwut.plan' and 'hwut.play' (intend/80
                 F-3); this face starts nothing and lists them. 'probe':
                 what answers now; a tool that holds others is launched
                 for it, and shut down. Names of tools narrow each.

    hwut.plan    (plan.py)
                 what the framework INTENDS: the plan the ORCHESTRATOR
                 makes of the tree below the directory -- the one
                 'hwut.run' would run --, drawn as a tree: a launched
                 tool's steps, each directory's tasks in the run's order under
                 what supports them, a living application as one
                 process, the exclusion sets (plan/50 P-3). The
                 selection keywords state the wish: '--fail', '--pass',
                 '--since=<point>', '--until=<point>', '--toolbox <path>'
                 (what requires that tool, or anything in that
                 namespace), '--host <name>', '--glob <target>'
                 (several times, OR'ed among themselves;
                 kinds AND'ed). A point is a span ('2h') or an anchor
                 ('yesterday', 'last-week', 'monday', 'january'),
                 reckoned in UTC. The plan is printed, never read back:
                 to replay is to re-determine (plan/RATIONALE, P-4).
                 The Bookkeeper is made here and handed down, only
                 where the wish asks the base.
                 '--tree' says the same in a word; '--tree=json' gives
                 the tree as data, in the envelope of 'lib/machine.py'.
                 WITH A HOSTS FILE AND '--json=<file>' (spec/88 3.6) it
                 WRITES THE CUT of the run among the hosts and starts
                 nothing: ONE FILE, 'lib/plan_file.py'. "hosts" holds,
                 under the name of every host with a case, THE PLAN of
                 its share as data (intend/82 H-2) and the toolboxes it
                 needs -- what a wire hands the same host; a workflow
                 loops over these names. "here" is the share of this
                 host, "no_place" the cases that no host may take,
                 "refused" those that run nowhere, each with its reason.
                 The rule is 'engine/orchestrator/plan/share.py''s;
                 '--durations=<file>', the whole report of an earlier
                 run, has it weigh by time (spec/88 3.11), and divide
                 a test that is heavier than an even share (3.13). Exit
                 4 where a case has no place, 3 where no case is another
                 host's. WITH '--runners=<name>:<n>' in the place of the
                 hosts file (spec/88 3.1): n hosts, all alike, every
                 case to one of them. "directory" says where the run was
                 asked for, below the top of the project: who reads the
                 file goes there. The file stands OUTSIDE THE TREE:
                 in it, it is a change, and no report is booked on that.

    hwut.run.indirect  (lib/run/indirect.py)
                 A RUN ON THE MACHINES OF A SERVICE (spec/88), 'github' or
                 'jenkins', of the commit that stands here, on
                 '--runners=<n>' of them. The service runs 'hwut.plan',
                 'hwut.run.remote_agent' and 'hwut.run --plan' there, by
                 the file that 'service { }' of 'HWUT_ROOT/setup.conf'
                 makes ('engine/platforms/service_file.py'); this face
                 starts it, watches it ('engine/platforms/service.py') and
                 plays its whole report back ('lib/run/playback.py').
                 HOW LONG THE TESTS TOOK goes along ('lib/run/
                 desk_durations.py'), and the cut there weighs by it; what
                 they took there is noted here, in 'TMP/hwut-traces.csv'.
                 NO PLAN IS MADE HERE. The words of the wish travel as
                 typed, a wishlist as its text; words that ask an earlier
                 verdict, a duration or a host are refused. So are, before
                 the start, each with the line to write: no token in the
                 environment, files that differ from the commit, a
                 workflow file that is not as the configuration makes it
                 (it is written), a commit that is not pushed. Ctrl-C
                 cancels the run there; a second one leaves it. The exit
                 is that of the run there; 4 where the service gives no
                 result.

    hwut.run.remote_agent  (lib/run/remote_agent.py)
                 A HOST'S SHARE, RUN WHERE NO WIRE REACHES IN (spec/63
                 S-5b2): a CI runner, a machine behind a firewall. It
                 is told which host it is, takes from '--plan=<file>'
                 what stands under that name -- 'hwut.plan --json' wrote
                 it --, OPERATES THAT PLAN with the toolboxes that it
                 names; it selects nothing, and is refused where the
                 file has nothing for it -- and
                 BOOKS NOTHING: one file '<reports>/<host>.report'
                 holds a head line (host, toolboxes, revision, hwut,
                 form of a record) and the lines an ssh host would say
                 on its wire, each record as data. The exit says
                 whether the report is WHOLE, not what the cases said:
                 0, red cases or not; 4 where a case could not be run;
                 2 where nothing was run, and no report is left. A
                 report that stands is never written over. The run
                 that books reads the reports ('hwut.run --plan=<file>
                 --reports=<dir>').

    hwut.run     (run.py)
                 what the framework RUNS: the live tree run. Explores
                 below the root, applies the same wish as 'hwut.plan',
                 dispatches through the real test-run dispatcher, and
                 renders the event stream live in the tier-1 console
                 form (display/plain.py). Four tiers ('--verbose',
                 '--plain', '--quiet', '--silent') and a colour
                 decision ('--colour', '--no-colour') govern the
                 rendering. '--no-store' suppresses recording; '--jobs'
                 bounds parallel work per directory.
                 WITH '--plan=<file>' (spec/63 o-24 (a), D-87; spec/88
                 3.9) THE CUT AMONG THE HOSTS IS READ, NOT MADE: every
                 host has what the file says under its name ('hwut.plan
                 --json' wrote it).
                 BESIDE A HOSTS FILE: of the cases that this run asks
                 for. Refused ('lib/hosts_word.py with_plan'): no plan
                 file, a share of no host of the hosts file, one that
                 does not read -- and, by the run itself, a cut that
                 leaves a case of this run to nobody.
                 WITHOUT A HOSTS FILE (spec/88 3.3), for a plan of
                 '--runners', the file says the runners AND THE CASES OF
                 THE RUN, and this is the run THAT BOOKS WHAT THEY
                 REPORTED: none is started; '<directory>/<runner>.report'
                 of '--reports=<directory>' is asked what a host would
                 have been asked, and its records are booked here, 'env'
                 '<toolbox>,<runner>'. No case runs here; a selection
                 beside the plan is refused. Refused too before anything
                 is read ('with_reports'): a plan without '--reports', no
                 directory, a report of no runner of the plan;
                 '--reports' beside a hosts file, whose hosts are all
                 started from here.
                 WITH '--whole-report=<file>' (spec/88 4.1) the run stands
                 beside the book in one file, of the form of a host's
                 report ('lib/run/whole_report.py'): its events, its
                 records as they were booked, what a red case printed,
                 its exit. Without the last line the file was cut. It
                 stands OUTSIDE THE TREE.
                 THE WAY BACK (spec/88 S-6), 'lib/run/playback.py': a
                 whole report shown by this face's display and booked by
                 its bookkeeper, in another clone: no plan, no test run.
                 'hwut.run.indirect' calls it.

    hwut.accept  (accept.py, accept_first.py, accept_adapt.py,
                  _accept_common.py)
                 ONE FACE (E-59), switching on whether this is a FIRST
                 acceptance -- no nominal stands -- or an ADAPTATION of
                 a standing GOOD. The author chooses no face and no
                 flag. 'accept_first' builds what a first acceptance
                 records; 'accept_adapt' reads what stands;
                 '_accept_common' holds what BOTH rely on --
                 classification, the closing-token rule, the reading of
                 a candidate -- because the atomic refusal spans the
                 whole SELECTION and neither half may own it.

                 A FIRST ACCEPTANCE BLESSES THE RECORDING (E-188):
                 the one 'hwut.play' showed -- with '--digest' the very
                 one. The looking is play's:

                     hwut.play <app>            run, look, again,
                     hwut.accept <app>          until it is right

                 '--whole', '--as-is' and '--force' ARE ONE ACT
                 (E-109): the recording overwrites a STANDING nominal,
                 instead of the merge. What an overwrite replaces is an
                 earlier acceptance: a GOOD file cannot exist without
                 this face.

                 WHAT ACCEPTANCE MEANS, exactly: a row in 'book.csv'
                 AND a file in 'GOOD/' --
                 at least '##! unaccepted', its fillers, '####' and
                 the closing token. Never one without the other. That
                 the two agree is 'hwut.sanitize.propose --books' business
                 (E-41), not any face's: a nominal the book lacks, a
                 book that says ASPIRANT beside a standing nominal --
                 each named, none removable by unlink. WHEN a nominal
                 was accepted is git's to say, not the book's (B-25).

                 A CHANGE IS 'hwut.merge's ALONE (E-167): accept names
                 the key '=> hwut.merge', and '--force' still
                 overwrites. ACCEPT ASKS NOTHING: it blesses what the
                 words select, at once -- undoing it is git's.
                 '--dont-ask' is refused by name.
                 '--digest=<tag>' (E-168) blesses only the recording
                 'hwut.play' named 'RECORDED: <file> (digest: <tag>)';
                 another is refused. One case on the command line; a
                 wishlist gives each literal line its own tag.

                 PROMOTION: a recorded candidate becomes the NOMINAL,
                 the pole every later run is judged against --
                 'Store.accept()' is the only way a nominal comes to
                 exist, and this face is the only thing that calls
                 it. Selection is the wish; a positional short form
                 desugars into '--glob'. A standing nominal is a
                 CHANGE and 'hwut.merge's business: detected, named,
                 left alone unless '--force' says otherwise.
                 STDERR IS NEVER SUBJECT TO TESTING: never promoted;
                 where it spoke, refused unless the test's own block
                 declares 'tolerance { stderr_ignored: true }'
                 (E-136). A stdout candidate whose last line is
                 not '<hwut-end>' is refused outright: an incomplete
                 stream is never promotable, and no flag bypasses.
                 THE UPDATE CHECK stands before every other: a
                 recording whose mtime is older than the test file's
                 is refused, by name, and the test is named to be
                 re-run. One file is consulted -- the application --
                 not what it reads.
                 A BARE 'hwut.accept' WALKS THE TREE, as 'hwut.run'
                 does; '--directory=<path>' reads one directory.
                 IT RUNS NOTHING (E-165): it blesses the RECORDING
                 'hwut.play' or 'hwut.run' left, says which face made
                 it and when ('RECORDING: ...'), and adds a HINT where
                 the test's source changed since. A case with no
                 recording is refused. '--force-run' is gone.
                 It does not read a file of targets: that is
                 'hwut.accept.apply'.

    hwut.accept.propose
                 (lib/accept/propose.py)
                 BLESSES NOTHING, RUNS NOTHING. Reads what stands and
                 writes the differing cases as a file to hand back to
                 'hwut.accept -f'. Its whole content is a list of
                 REPLACEMENTS:

                     # TEST RUN: <dir>/<test-app> <choice>
                     # -- [4711] OUT:  "<what the run produced>"
                     #    [4712] OUT:  "<and the next, if it differs>"
                     # => [4721] GOOD: "<what stands today>"
                     #    [4722] GOOD: "<and the next>"
                     <dir>/<test-app> <choice>

                 ACCEPT THIS AND THE 'OUT' LINE BECOMES THE NOMINAL,
                 in place of the line in brackets; nothing else in
                 the nominal moves. An empty 'OUT' is a nominal line
                 that GOES; an empty bracket a line that ARRIVES. A
                 line that agrees does not appear at all.

                     SUBJECT                 NOMINAL
                       Hans was a nice man.    Hans was a Nazi.
                       Berta was his bride.    Berta was his bride.
                       Frederik was a baker.   Frederik was a maker.

                     # TEST RUN: suite/TEST/story.sh
                     # -- [1] OUT:  "Hans was a nice man."
                     # => [1] GOOD: "Hans was a Nazi."
                     # -- [3] OUT:  "Frederik was a baker."
                     # => [3] GOOD: "Frederik was a maker."
                     suite/TEST/story.sh

                 Both sides are QUOTED and start at ONE column, so
                 space at either end is visible; the text shown is
                 THE FILE'S OWN LINE, not the engine's compared cell
                 -- what becomes the nominal is what you see. A case
                 over the bound gets ONE line and no target:

                     DIFF(suite/TEST/big.sh choice) > 5 lines

                 '-o <file>' IS REQUIRED and takes the proposal; what
                 CANNOT be proposed goes to STDOUT, one line each, so
                 the file holds nothing but what can be blessed and is
                 handed back unedited save for the targets refused.

                 THE WISH NARROWS, IT DOES NOT DECIDE. Every word
                 'hwut.accept' takes is taken here and means the same.
                 '--fail' is SUPERFLUOUS -- a proposal is by
                 construction about what differs -- and misleading: it
                 selects on the BOOK's last verdict, a memory, where
                 the proposal is a measurement taken now. Edit a
                 nominal by hand and the book still says the case
                 passed; '--fail' then hides a real difference.

                 THE PLACES ARE THE COMPARE ENGINE'S. Two lines are
                 one place where 'compare.associate' pairs them under
                 that choice's own tolerances; a difference the run
                 holds EQUIVALENT is never proposed. '<n>' bounds the
                 PAIRS, not the bytes: a case with more is named as a
                 comment alone, never as a target -- a difference
                 nobody read is not one to bless in bulk. ONLY A
                 DIVERGENCE IS PROPOSED -- the four 'not-equivalent-*'
                 verdicts; every other names a run that BROKE, and
                 what it left is wreckage, not a pole. Two further
                 cases are silent: no candidate (nothing ran, nothing
                 to judge) and no nominal (a first blessing is
                 deliberate, E-41).

    hwut.accept.apply
                 (lib/accept/apply.py)
                 blesses the targets a file names, one per line,
                 '<dir>/<test-app> <choice>'. A line's PATH is
                 separated from its NAME, so a target is matched in
                 ITS directory and nowhere else; '#' and blank lines
                 are skipped, which is how a reader vetoes, and which
                 makes 'hwut.accept.propose's output this face's
                 input unedited. The word is the tree's own:
                 'hwut.sanitize.propose' and 'hwut.sanitize.apply'.
                 IT REPORTS TWO SECTIONS, 'EXECUTION:' and 'REPORT:',
                 in the style a run's report wears, closing on
                 'Accepted <n>/<m>'. Grouped by directory as a run
                 groups, a test application written once however many
                 of its choices stand below it; the verdict
                 RIGHT-ALIGNED and alone in carrying colour -- green
                 '[DONE]', red '[ERROR]' -- then one sentence per
                 failure, in the shape of a run's HINTS. Every
                 line of the file is answered, a target that matched
                 nothing included. The refresh is silent here.

                 IT ASKS NOTHING; '--force' is implicit: the file cannot exist unless somebody read
                 the change -- propose writes no target it has not
                 shown, line by line -- and the reader deleted what he
                 refused. THE READING IS THE CONSENT, and the EDITING
                 is the answer to every per-key question, given in
                 advance and in writing.

    hwut.remove  (remove.py)
                 '<test>' forgets a test whole, '<test> <choice>' one
                 choice of it -- the words every face reads (E-53); a
                 path enters its directory ('_target.py'). Nominals,
                 candidates and every sidecar, the book entry with its
                 stain, the register id retired. NOT touched: the
                 application, its 'hwut.conf', 'OUT/'. Asks first
                 unless '--dont-ask'. A test not in the book is not an
                 error. SEVERAL AT ONCE is 'hwut.remove.propose' and
                 'hwut.remove.apply'.

    hwut.remove.propose
                 (lib/remove/propose.py)
                 REMOVES NOTHING. Walks the tree and writes, as a file
                 to read, every test run whose record has lost its
                 ground -- 'app absent', 'choice not offered' -- the
                 reason in a few words above each target (an
                 ASPIRANT, a book entry with no nominal, is never
                 proposed, E-126); where the absent
                 application stands ELSEWHERE in the tree the reason
                 says 'possibly moved to <there>', so a directory
                 split is not mistaken for a death. The judgement is
                 'hwut.sanitize's ('orphans'), through its own
                 functions: an application that stands but cannot be
                 explored is UNREACHABLE, never proposed. WHERE A TEST
                 OF THAT NAME STANDS ELSEWHERE the note says
                 ', possibly moved to <dir>' -- the same base-name map
                 'adm/rescue_goods.py' uses for stranded nominals,
                 built here from exploration -- and the answer is
                 probably to carry the history across rather than
                 forget it. '-o <file>'
                 is required; a directory whose exploration faulted is
                 named on stdout and not judged.

    hwut.remove.apply
                 (lib/remove/apply.py)
                 forgets what such a file names through 'hwut.remove',
                 one case per call, handing it '--dont-ask' -- the
                 reading was the consent (E-126). Reports as
                 'hwut.accept.apply' does, closing on 'Forgotten n/m'.

    hwut.sanitize.propose
                 (lib/sanitize/propose.py)
                 ACTS ON NOTHING. Walks the tree and writes what it
                 accumulated as COMMANDS, '<command> <concerned
                 entity>', to '-o <file>' or to stdout: stale sessions,
                 dead locks, 'OUT/', orphans, disagreeing books,
                 nominals that break their own constraints, and --
                 asked for by name -- the transient roots and a
                 project's targets. Issues of one kind stand in
                 adjacent lines under ONE comment, the problem and what
                 its command heals; an empty line separates the kinds.
                 What cannot be proposed goes to stderr as 'NOTE:'.
                 Every scenario it reports, and the controls it must
                 not, stand on one page: 'TEST/test-sanitize-scenarios.sh'
                 (E-129).

    hwut.sanitize.apply
                 (lib/sanitize/apply.py)
                 does every command such a file still holds, in order;
                 '#' before a line is the veto. The file is read whole
                 first: a line that spells no command refuses it, and
                 nothing is done. Every command JUDGES AGAIN before it
                 acts. Reports as 'hwut.accept.apply' does, closing on
                 'Done n/m'.

    hwut.sanitize.<command>  (lib/sanitize/<command>.py)
                 ONE FACE PER COMMAND (ruled 2026-11-29, replacing
                 E-125's 'hwut.sanitize <command>') does ONE line of a
                 proposal: 'remove' (a session, a dead lock, 'OUT/',
                 'TMP/'), 'forget' (an orphan, through 'hwut.remove'),
                 'move', 'book' (the standing nominal entered as
                 accepted), 'remark' (constraint findings written into
                 the nominal), 'unlink_good' (a GOOD case's broken link),
                 'rename' (a link to an old id, through
                 'hwut.requirements.rename'), 'unlink_requirement' (a header's
                 link to no requirement id), 'ignore', 'run' (a project's
                 target), 'root'. The requirement tree's 'feature', 'retire',
                 'matrix_forget' are hwurq's (spec/47 3.4). Refused where
                 the tree no longer finds
                 the entity insane (E-125). The judgement is
                 'sanitize.py''s, one function per aspect.
    hwut.sanitize  (sanitize.py)
                 alone does nothing: it refuses and names the faces,
                 and the face a former spelling ('hwut.sanitize forget
                 ...') meant.

    (adm/bundle.sh)
                 '--app <name>' bundles ONE FACE whole -- its module,
                 its launchers, its tests and their GOOD files, plus
                 everything it imports ('--deps', implied). The
                 documents of every directory touched come BY DEFAULT
                 ('--no-doc' to leave them): work that changes a
                 component maintains its documents, and a bundle that
                 omitted them would invite them to drift.

    hwut.rename  (rename.py)
                 '<app> -to <app'>' renames a test whole; '<app>
                 <choice> -to <choice'>' one choice of it; '<app> -to
                 <path>/<app'>' renames AND carries the test into
                 '<path>'; a fresh name that is an existing directory
                 means INTO it, the name unchanged. '-to' is a keyword;
                 the words before it, one or two, say app or choice. A
                 choice never crosses a directory. The app word may be
                 a path ('_target.py'); '--directory' names the
                 source. What follows: nominals, candidates, sidecars,
                 the error witness, the coverage record, the book
                 entry, the register entry, the labels ('_follow.py',
                 last). WITHIN a directory the register keeps the id.
                 ACROSS one the source register retires it, the
                 target issues a fresh one, the book entry is given up
                 by the source and adopted by the target
                 ('Bookkeeper.adopt'), and the coverage record is
                 re-seated under the fresh id through coverage's
                 'seated'. A fresh name standing in the target's book
                 OR register is refused before anything moves. NOT
                 TOUCHED, NOT EDITED: the application file, its
                 '@hwut' block, any 'hwut.conf' apps section -- READ
                 AND SAID instead, as NOTE lines before 'Proceed?':
                 the application under the old name (git mv it), a
                 block or section still declaring the old choice or
                 name (edit it), a file under neither name; a file
                 under BOTH names is refused. '--no-warning' drops
                 the notes, '--silent' everything but a refusal or a
                 fault. Asks first unless '--dont-ask'. Exit status per
                 E-1.

    hwut.move    (move.py)
                 '<app> <app'>' is 'hwut.rename <app> -to <app'>',
                 word for word; two words, no more.

    _complete.py THE COMPLETER (E-151): 'hwut --command-line-complete
                 <shell> "<line>"', checked at the top of 'run.py'
                 before anything else is imported. Imports 'os', 're'
                 and '_complete_db' -- the table that
                 '_complete_setup.py' ('hwut --command-line-setup')
                 writes from every face's parser and byte-compiles;
                 generated, never tracked. 'shell/hwut.bash' is bash's
                 side. doc/HOWTO-COMPLETION.txt.

    _target.py   A TEST NAMED BY PATH ENTERS ITS DIRECTORY. A bare
                 word 'a/TEST/keep.sh' whose directory part is literal
                 (no '*', '?', '[') means: enter 'a/TEST', perform
                 'keep.sh' there, one directory explored -- '..' and
                 absolute paths included -- on every face that takes
                 test words ('entered()': run, plan, report.list, report,
                 accept, play, show, remove, rename,
                 move, stability, cov.run). A directory
                 part carrying a glob metacharacter is a wish glob
                 with a path member (E-15), over the tree below, and
                 so is every '--glob' argument. A relative path is
                 read against '--directory' where one was said; an
                 absolute path stands on its own and must lie within
                 it. Two words naming two directories are refused, as
                 is an absolute path outside '--directory'.

    hwut.diff    (diff.py)
                 'SUBJECT NOMINAL': how two files compare (the VERDICT
                 view). 'FILE' without an '@hwut' block: how compare
                 READS it. Otherwise THE STORE FORM: the wish, a test,
                 a test and a choice, a path word entering its
                 directory ('_target.py'), '--directory' for one
                 directory, the tree below the cwd else; every
                 selected case whose stdout candidate is not
                 equivalent to its nominal -- compare's engine, the
                 choice's own setup, judged NOW -- is shown, one
                 banner each. A case NAMED -- a test, a test and a
                 choice, a '--glob' -- is shown equivalent or not
                 ('NOTE  <case>: equivalent to its nominal -- shown, as
                 it was named'); a walk shows only what differs (E-227).
                 '--subject FILE' ('-' stdin) judges a file made by hand
                 as a named case's output, under its GOOD and its
                 tolerance. More than one: a CHECKLIST first
                 ('lib/checklist.py': a number works that case,
                 '<enter>' the first unhandled -- printed beside its
                 number -- 'n' the next page, 'q' quits; '[X]' says
                 HANDLED, and the menu is re-entered until nothing is
                 left); '--all' skips it.
                 '-y' two columns, subject LEFT, nominal RIGHT
                 ('viewers/tui.py'); '--width N'. Rendering on stdout;
                 exit 0 equivalent, 1 shown differing, 2 unusable, 3
                 no case selected. Display only; the merge is
                 'hwut.merge's.

    the merge engine   (lib/accept/engine.py)
                 THE SESSION LOOP, the three writes of an acceptance
                 (E-41) and every refusal, in ONE implementation. Both
                 doors call it, so a rule about promotion cannot hold
                 at one and not the other. 'adapter_for' picks the
                 tier; 'run_sessions' holds one session per key;
                 'refusal' asks 'hwut.accept's own questions; 'report'
                 prints the block both doors print.

    the keyed session   (lib/viewers/keyed/)
                 THE MERGE WITH KEYS (E-61), a viewer tier reached
                 where stderr is a terminal. Subject left, nominal
                 right; TWO CURSORS, and Tab decides which pane the
                 movement keys drive -- a MODE SWITCH FOR A SUBSET of
                 the keymap, since the takes, undo, realign and the
                 leaving acts mean the same in either pane.

                 THREE TAKES, each with its own scope, so no marked
                 range ever crosses a region border: Enter, the marked
                 subject range into the marked nominal range; 'a', this
                 region into its associated region; 'A', the complete
                 subject over the complete nominal. Copying is always
                 line-wise, left to right; text is altered by 'e' --
                 GOOD becomes an editable text, <F5> ends the edit and
                 re-aligns, <Esc> discards it -- or by <F6> ('c-e'),
                 GOOD in $EDITOR. A take inside an 'unaccepted' region
                 SPLITS it and an emptied region is REMOVED, framing
                 and all; no region of any other kind is ever CUT, on
                 either side.

                 THE TARGET is derived from the alignment and TRACKS
                 the subject range while VIRGIN; entry never latches it,
                 modification does. 'z' asks compare again and the
                 banner counts takes since it did. A round that changed
                 nothing -- 'z' before a take, an editor that changed
                 nothing or failed -- stays on the screen.

                 THE TOLERANCE PANE (intend 21): <F5> covers GOOD with
                 the tolerance the session holds IN MEMORY -- every key
                 of 'tolerance { }', '# default' where compare's own,
                 and under each key, commented, the PROPOSALS this
                 round's differences give ('proposal.py'): numbers, and
                 for 'eq_pattern' two alternatives, by class and by edit
                 operations. <F5> again reads the text with the header's
                 own reader and, where it changed, TRIES it: the next
                 round aligns under it. <Esc> closes the pane discarding
                 what was typed. A text the reader refuses keeps the
                 pane open, the fault in the foot. In the pane the lower
                 of two lines of one key stands, so an uncommented
                 proposal replaces the key above it. <F6> ('c-e') edits
                 the pane in $EDITOR. In both editing panes 'c-z'/'c-y'
                 are the text's undo and redo, a stack apart from the
                 merge's ('u'/'c-z', 'r'/'c-y').
                 THE FOOT is left-aligned, function keys first; undo and
                 redo are lit where something can be undone or redone,
                 grey where not (E-121).
                 At the end, a changed tolerance is printed to copy and
                 ASKED about ('lib/accept/keep.py'), in the checklist's
                 idiom: [1] TMP/<test>--<choice>.tolerance.conf, [2] into
                 the test's '@hwut { }' header, <enter> omit -- after a
                 cancel only [1] or <enter>.

                 THE SEAM: 'prompt_toolkit' owns the Windows, the
                 scrolling and the search; VUT owns the merge state --
                 'state.py' and 'reduce(state, act) -> state', pure, no
                 terminal -- because the derived target, the latch, the
                 whole-range take and the split are RULINGS, and a
                 ruling belongs in a module that can state it. Key ->
                 act is ONE TABLE ('keymap.py') and the bindings are
                 generated from it. Where the import fails, 'driver_for'
                 hands back the TUI tier and the line-based session
                 runs: a merge is NEVER hard-failed for a missing
                 import.

    hwut.merge   (lib/accept/interactive.py)
                 the cases a wish selects whose stdout candidate is
                 not equivalent to its nominal (measured now, as
                 'hwut.diff'; a NAMED case opens equivalent or not,
                 and a commit without a change leaves it alone, E-227),
                 the checklist, then ONE SESSION PER
                 CASE on stderr: the view ('-y' two columns), then
                 [t]ake the subject whole, [e]dit the nominal,
                 [c]ommit the nominal as it stands, [q]uit. COMMIT IS
                 THE ACCEPTANCE: 'store.accept', the register, the
                 book's acceptance note -- 'hwut.accept's three
                 writes. Refused at commit in 'hwut.accept's words: a
                 stained choice, a text without the closing token,
                 stderr that spoke undeclared (E-136). The candidate
                 STAYS as the run left it: a partial acceptance is
                 visible at the next run. E-51's NAME for the engine
                 above; 'hwut.accept' reaches the same loop. A case
                 with NO nominal is now this face's too (E-60): it
                 opens on the mirror of the recording. It runs nothing
                 (E-165): what it merges is what 'hwut.play' or
                 'hwut.run' recorded.

    hwut.cov.run   (lib/cov/run.py)
                 the coverage run (coverage D-38, D-42): the wish's
                 cases run by their coverage tool, every record gathered
                 into '-o <directory>'; no verdict, no book. Rendered as
                 a run is, in its own vocabulary ([REC] / [NO REC]).
    hwut.cov.conv.to_humans   (lib/cov/conv/to_humans.py)
                 a coverage file in its text spelling, on stdout; '--to
                 binary' for the way back. Either record version.
    hwut.cov.conv.to_lcov     (lib/cov/conv/to_lcov.py)
                 the output directory as one lcov tracefile, lossy as
                 coverage D-43 states; '-o FILE' or stdout.
    hwut.cov.conv.to_html     (lib/cov/conv/to_html.py)
                 the output directory as pages: an index over the
                 sources and measures, and per source every line
                 coloured with its points and the test runs that
                 executed it (coverage D-44).
    hwut.cov.conv.to_cobertura, to_jacoco, to_json, to_tex, to_pdf
                 (lib/cov/conv/to_<format>.py) the same directory as a
                 Cobertura or JaCoCo XML report, as lossless JSON, as a
                 LaTeX document of macros under 'hwut-coverage.sty'
                 ('--style FILE' for a reader's package, '--body-only'
                 for \input), and that document compiled (coverage
                 D-45). EVERY CONVERTER IS A VISITOR over the one fold
                 ('lib/cov/summary.py', 'lib/cov/visitor.py'); one
                 command line for all ('lib/cov/conv/_face.py').
    hwut.about         (about.py)
                 the version ('adm/version.py', the one place it
                 stands), the licence and the home; then where this
                 installation stands, its Python and its platform.
                 '--version' is the version alone, one bare line. It
                 needs no tree (E-138).
    hwut.affected      (affected.py)
                 a change (a unified diff) in, the test runs that
                 executed it out, as wishlist lines: read from the
                 output directory of 'hwut.cov.run'. Shallow wiring over
                 the coverage component's face ('coverage/affected.py').
    hwut.cov.formats   (lib/cov/formats.py)
                 the table of tools and formats this build reads,
                 generated from the registry (coverage D-13).
                 One family (E-133); 'hwut.run.cov' is gone, no alias.

    hwut.dev.podman.build, .pull, .enter, .clean   (lib/dev/podman/)
                 the development container (E-134): the image from
                 'adm/container/Containerfile', by hand; the same one
                 fetched, which is what a run calls; and a shell or one
                 command inside it over the host's tree, mounted
                 read-write at its own path; '.clean' removes the images of
                 older recipes.

    hwut.help    (help.py)
                 reads the books as 'hwut.report' does and explains each
                 failure that is not a plain deviation from GOOD, once:
                 its word before '[FAIL]', its phrase, how many cases,
                 and how it is resolved, one case named as the example.
                 The explanations stand in 'engine/display/failure.py'
                 (display D-34). Exit 3 where nothing is to explain.
                 'hwut.run' and 'hwut.report' point to it where such a
                 failure stands.

    hwut.report.details   (lib/report/details.py)
                 the pack of a test -- metadata head, source, GOOD,
                 OUT with the cadence inside, coverage where a record
                 was harvested -- for handing to another pair of
                 eyes. The words are the wish's ('_cases.py'): every
                 selected case is packed in turn, one pack each, walk
                 order; '-r' verbatim; '--no-coverage'. Stdout; exit 3
                 where nothing is selected.

    _exit.py     THE EXIT STATUS LAW (E-1) and THE GUARD (E-55). One
                 enum every face relates to: OK, FAULT, REFUSED,
                 EMPTY, SIGPIPE 141, SIGINT 130, SIGTERM 143.
                 'guarded(name, main)' wraps every face's entry point:
                 a terminal signal leaves ONE line on stderr,
                 '<face> ended forcefully.', the shell's own 128+n
                 code, and no traceback -- the interpreter's teardown
                 noise silenced with it. On every other ending the
                 teardown's unraisables are appended to
                 'hwut-unraisable-<user>.txt' in the temporary
                 directory, and one NOTE line names it (E-225).

    _launch.py   EVERY FACE STARTS HERE: a shim of 'bin/' runs 'python3
                 -m hwut.services._launch <module>', an installed face's
                 entry point lands in 'main()'. The module runs as
                 '__main__', in a forked child, under THE URGENCY
                 REACTION (E-224). A face that cannot run says so on
                 stderr -- '<face> cannot run: <problem>.', the
                 '<hwut-system>' block of 'lib/system_report.py' (os,
                 python, pip, hwut, on PATH, cores, failed, missing),
                 and the line saying to pass that block to an AI
                 assistant:

                     Python older than the list's minimum   status 1
                     a census module absent                 status 1
                     killed by SEGV, ABRT, BUS, ILL, FPE    the Python
                                                            stack, then
                                                            the same
                                                            signal
                     no 'python3' ('_no_python.sh')         status 127

                 NOTHING ELSE CHANGES: exit statuses pass as given
                 (130, 141, 143 are endings, not crashes); a signal the
                 group delivers reaches the face once; one sent to the
                 launcher alone is passed on after two seconds; any
                 other death by signal is passed on unreported.
                 'hwut.help' prints the same block under its notice.

    _cases.py    THE STORE-READING BLOCK every such face runs between
                 its words and its work: entered path, the climb, the
                 wish with its targets, the labels view, the selection
                 (one directory under '--directory', the tree
                 otherwise), the cases grouped by directory;
                 'differing_keys' measures each case's stdout
                 candidate against its nominal with compare's
                 'is_equivalent' under the choice's setup. THE
                 CHECKLIST IS NOT HERE: 'lib/checklist.py' owns the
                 menu and the marks, shared by every face that offers
                 a list.

    hwut.pype    (pype.py)
                 the pype LINE-MATCHING FILTER, as a face. The language
                 -- parser, modes, trace, usage line -- lives in
                 'services/lib/pype' and is tested there;
                 this face owns the DOOR: '--help' on stdout, 0; no
                 argument naming an existing script, or a dangling
                 '--pype-dir', refused with the usage, 2; a script that
                 does not parse, 1; 'sys.exit(n)' inside a python block
                 leaves untouched. Every other option is handed to the
                 interpreter unread. A '#! /usr/bin/env hwut.pype'
                 she-bang line reaches it by PATH.

    hwut.execute  (target.py)
                 one USER-DEFINED TARGET run over every directory that
                 binds targets (E-7):

                     hwut.execute <option-list> <target> <passed-through>

                 A directory takes part where its 'hwut.conf' carries a
                 'target { }' binding; definition is membership.
                 A target is a CALL (intend/65): '$( <program>
                 <argument>... )', or a list of them -- a chain, run in
                 order until one exits non-zero; no file is started by
                 its '#!'. Everything after the target name is appended
                 to its FIRST call, argv-style, untouched. TWO PHASES:
                 phase one settles the plan and a refusal there costs
                 zero executions; per directory the target is bound and
                 the program of its first call found ('env.path', PATH).

                 '-i, --ignore' turns any refusal of a directory into a
                 skip; '--default="$( <call> )"' fills absence; '-q,
                 --quiet' drops the per-directory output recording.
                 Phase two executes, each directory under its
                 DirectoryLock, cwd the directory itself, environment
                 inherited unchanged. TARGETS ARE NOT TESTS: exit codes
                 are reported, never deciding -- the face answers 0 iff
                 phase one accepted and every planned call was started;
                 3 where no directory binds any target.

A fault does not withhold the output: a directory with one broken header
prints the fault, then the tree or the plan of what stands, and answers 1.


THE CONSOLIDATION: every command line face lives HERE -- one door for
the tool, under ONE NAMING LAW:

    hwut.<name>  <=>  hwut/services/<name>.py  ('-' <=> '_')
                      ('python3 -m hwut.services.<name>')
    its launcher <=>  hwut/bin/hwut.<name>
    its suite    <=>  TEST/test-<name>.py or TEST/test-<name>.sh

A DOTTED NAME IS A PACKAGE (disc-8): a family of faces on one subject
shares a package, the dot in the launcher naming the directory:

    hwut.<p>.<name>  <=>  hwut/services/<p>/<name>.py
    its launcher     <=>  hwut/bin/hwut.<p>.<name>
    its suite        <=>  hwut/services/<p>/TEST/test-<name>.sh (or .py)

Every plain '<name>.py' in this directory IS a service; a module that
is NOT a service is underscore-prefixed ('_core.py', '_config.py' --
private helpers of the operations faces). 'lib/config/show.py' and
'plan.py' face the orchestrator; 'diff.py' and 'lib/report/details.py'
face
the operations component. 'stability.py' faces NO component: it runs
'run.py' repeatedly and reads what the Bookkeeper kept -- a face over
a face, which is where a question about SEVERAL runs belongs.
'list.py' faces the exploration alone: it selects and prints, and
runs nothing. 'pype.py' faces 'services/lib/pype': the
interpreter is test-writing support, and the face is the tool's door to
it. 'play.py' runs ONE choice and renders the reading of
what it produced under that test's own setup; it judges nothing and
records nothing. The faces that take a wish also take its SHORT FORM --
'hwut.run test-app.sh one', bare words as targets. '_follow.py' is the one place a renamed or removed name
reaches the records at the tree's boundary; the rename and removal
faces call it last. 'labels/' is the first dotted family:
'hwut.labels.create', '.add', '.remove', '.list' and '.query' -- five
acts on 'HWUT_ROOT/labels.txt', the file of the tree's SETS OF RUNS, in the
'HWUT_ROOT/' at the boundary. What a label 'x/<name>' names is EXCLUSIVE:
it runs only where '--label' names that label, or its file is named
literally (plan P-39). 'good/' is the second:
'hwut.good.link', '.link.show', '.isolate' and '.rebase' -- the acts on
LINKED NOMINALS, a '.link' in GOOD/ in place of a case's '.txt'
(bookkeeper B-32, E-209). 'remove.py' (and its choice form) faces the Bookkeeper
and the register, and runs nothing either. A healing face on a stored subject reads
the Bookkeeper; its run-fallback re-enters the orchestrator -- a face
importing both sides sits above both, which is here.
