SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

adm/packaging -- BUILDING AND RELEASING hwut, AND PROVING A RELEASE
______________________________________________________________________________

    build.py              the wheel, the deb, the runtime image -- one file
                          list (FILE_TUPLE) for every installed form
    Containerfile         the runtime image
    release-verify.sh     checks a release's evidence, offline
    TEST/                 the pages of the above

Beside it, in 'adm/':

    requirements.lock     the reference environment: every Python package
                          pinned (intend/54 P-2); 'adm/lock.py' writes it,
                          and its pins into 'adm/container/Containerfile'
    container/            the dev image -- 'dev' of 'HWUT_ROOT/toolbox.conf'

and '.github/workflows/publish.yml', which a published release runs.


WHAT HAPPENS WHEN A RELEASE IS PUBLISHED (intend/54 P-1, P-3)
______________________________________________________________________________

GitHub runs 'publish.yml', two jobs, the second only when the first is
green:

    census   on ubuntu-24.04, Python 3.13 and the packages of the lock
             ('adm/lock.py --check' first), the tools of 'dev' in the dev
             image:
               1. hwut.run, every case, once; then 'hwut.run --label
                  x/release', what only a release asks: each form of
                  hwut installed from nothing ('TEST/test-install.sh');
               2. every TEST directory's 'BOOK/hwut-verdicts.csv'
                  written, each line naming the commit, the hwut that
                  judged and a check (intend/75);
               3. 'hwut.verify --revision=<commit>';
               4. 'evidence-<version>.tar' attached to the release,
                  whatever the outcome: the run's output ('census.txt', and
                  'release.txt' of the second) and JSON
                  ('census.json' the structure alone, its talk in
                  'census.talk.txt'), 'hwut.about', 'hwut.verify',
                  'hwut.gate' ('gate.txt': go or no-go as the gate
                  reads it; a no-go stops the job, as a red run
                  does), and
                  'records.tar' with every verdict file
                  ('release-records.sh'; 'records.txt' their count).
             A failed case, a place not reached (exit 4), a verdict
             file not 'ok', or NO verdict file at all fails the job. NO KEY STANDS IN THE JOB: hwut signs
             nothing (intend/58).

    pypi     builds the wheel ('build.py wheel') and uploads it.

So a red census is no release, and every release carries its own proof.

A TRIAL (intend/54 o-2): 'Run workflow' on the Actions page
('workflow_dispatch') runs the census job alone on the branch chosen.
Nothing goes onto a release and nothing to PyPI; the evidence is the
run's artifact 'evidence'.


WHAT A PACKAGE REQUIRES, AND WHERE
______________________________________________________________________________

The wheel's dependencies and the Debian package's 'Depends' are read off
'adm/requirement-list.txt' ('services/lib/requirements.py'), never
restated. A row may name the systems it holds on ('census@linux,macos,
bsd,qnx', intend/59 N-12): 'libvterm' is such a row. It serves the test
writing support's 'hwut_vterm' alone -- hwut itself never loads it -- and
'hwut_vterm' needs a POSIX pseudo-terminal, which Windows has not. So:

    Debian 'Depends'    libvterm0 (the row holds on Linux)
    wheel               no library: a wheel carries none
    hwut.help           names libvterm as missing on Linux, macOS, BSD,
                        QNX; on Windows it does not look for it
    a page using it     'tools: ["libvterm"]': skipped where absent

A packager for another system names the library as that system's
package does; for Windows there is nothing to bring.


CHECKING A RELEASE, OFFLINE
______________________________________________________________________________

    adm/packaging/release-verify.sh <tag>
    adm/packaging/release-verify.sh <tag> --evidence evidence-<v>.tar

    1. takes 'evidence-<version>.tar' from the release ('gh release
       download'), or the file named -- then nothing reaches the network;
    2. checks the tag's tree out into a temporary worktree: the verdicts
       speak of that commit;
    3. lays the verdict files of 'records.tar' over it and runs THIS
       checkout's 'hwut.verify --revision=<commit>' -- each file 'ok', or
       which is not and why;
    4. prints the census's RESULTS lines; removes the worktree.

Exit 0: every verdict file of the release is ok.

EVIDENCE OF A RELEASE MADE BEFORE intend/75 holds records
'BOOK/<commit>.csv'. This hwut reads none: the script refuses such
evidence, exit 2, and names the script of the release's own tag.

WHAT 'ok' PROVES: the lines are what the census wrote, unchanged and in
place -- against accident. Not against intent: the check's formula is
public (intend/58 K-1). Whoever needs that proof signs the evidence
outside hwut, with a key of their own.


