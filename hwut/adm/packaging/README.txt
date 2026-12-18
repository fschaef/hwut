SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

adm/packaging -- BUILDING AND RELEASING hwut, AND PROVING A RELEASE
______________________________________________________________________________

    build.py              the wheel, the deb, the runtime image -- one file
                          list (FILE_TUPLE) for every installed form
    Containerfile         the runtime image
    release-key.sh        makes the key that signs a release's evidence
    release-verify.sh     checks a release's evidence, offline
    TEST/                 the pages of the above

Beside it, in 'adm/':

    requirements.lock     the reference environment: every Python package
                          pinned (intend/54 P-2); 'adm/lock.py' writes it,
                          and its pins into 'adm/container/Containerfile'
    container/            the dev image -- the 'linux' platform

and '.github/workflows/publish.yml', which a published release runs.


WHAT HAPPENS WHEN A RELEASE IS PUBLISHED (intend/54 P-1, P-3)
______________________________________________________________________________

GitHub runs 'publish.yml', two jobs, the second only when the first is
green:

    census   on ubuntu-24.04, Python 3.13 and the packages of the lock
             ('adm/lock.py --check' first), the directories of the 'linux'
             platform in the dev image:
               1. hwut.run, the normal pass and the meta pass;
               2. every record 'BOOK/<commit>.csv' SIGNED as it is written
                  -- the root's 'sign.record' runs 'ssh-keygen -Y sign'
                  with the private key from the secret HWUT_SIGN_KEY,
                  which lives on the runner for this step alone;
               3. 'hwut.verify --revision=<commit>';
               4. 'evidence-<version>.tar' attached to the release,
                  whatever the outcome: both passes' output and JSON
                  ('census-*.json' the structure alone, its talk in
                  'census-*.talk.txt'), 'hwut.about', 'hwut.verify',
                  'hwut.gate' ('gate.txt': go or no-go as the gate
                  reads it; a no-go stops the job, as a failing pass
                  does), and
                  'records.tar' with every record of the commit.
             A failed case, a platform not reached (exit 4), or -- where
             the secret is given -- a record not 'signed ok' fails the job.

    pypi     builds the wheel ('build.py wheel') and uploads it.

So a red census is no release, and every release carries its own proof.

A TRIAL (intend/54 o-2): 'Run workflow' on the Actions page
('workflow_dispatch') runs the census job alone on the branch chosen.
Nothing goes onto a release and nothing to PyPI; the evidence is the
run's artifact 'evidence'.


THE KEY: ONCE, BY 'release-key.sh'
______________________________________________________________________________

    adm/packaging/release-key.sh

needs 'ssh-keygen' (OpenSSH) and 'gh' (the GitHub CLI, logged in with
the right to set secrets). It

    1. makes an ed25519 pair in a private temporary directory;
    2. adds the PUBLIC half to 'HWUT_ROOT/allowed_signers', as
       'hwut-release' -- the name the root's 'sign.verify' asks for;
    3. sets the PRIVATE half as the repository secret HWUT_SIGN_KEY
       ('gh secret set') and deletes it: it exists nowhere else;
    4. writes the key's fingerprint into the top README.md;
    5. says what to commit: 'allowed_signers' and README.md.

'--no-secret' leaves the private half in a file beside the repository,
for a machine without 'gh': set the secret by hand, then delete the file.

THE FINGERPRINT IS THE ANCHOR. The public key is trusted because it is in
the repository; whoever could change the repository could change both the
records and the key. So the fingerprint is published apart from it --
README.md, the book -- and a reader compares it once:

    ssh-keygen -lf hwut/HWUT_ROOT/allowed_signers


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
    a page using it     'requires = ["libvterm"]': skipped where absent

A packager for another system names the library as that system's
package does; for Windows there is nothing to bring.


ROTATING THE KEY
______________________________________________________________________________

    adm/packaging/release-key.sh --rotate

adds a new pair beside the old one, replaces the secret, and adds the new
fingerprint under the old in README.md. The old line STAYS, UNBOUNDED:
old releases were signed with it, and an expiry ('valid-before' in the
past) makes ssh-keygen refuse every old signature today (measured,
OpenSSH 9.6). The old private half is gone with the secret it replaced.

Only where the old key LEAKED, delete its line from 'allowed_signers' by
hand: the records it signed then read 'signature broken' -- which is the
truth about them.


CHECKING A RELEASE, OFFLINE
______________________________________________________________________________

    adm/packaging/release-verify.sh <tag>
    adm/packaging/release-verify.sh <tag> --evidence evidence-<v>.tar

    1. takes 'evidence-<version>.tar' from the release ('gh release
       download'), or the file named -- then nothing reaches the network;
    2. checks the tag's tree out into a temporary worktree: the records
       speak of that commit, its 'allowed_signers' is the key;
    3. lays the records over it and runs THIS checkout's
       'hwut.verify --revision=<commit>' -- the release's records alone,
       each 'signed ok', or which is not and why;
    4. prints the census's RESULTS lines and the key's fingerprint, to
       compare with the published one; removes the worktree.

Exit 0: every record of the release is signed ok.

No step of signing or verifying reaches the network: 'ssh-keygen' works
with local files alone. 'gh' talks to GitHub to set the secret and to
download the evidence, and nothing else does.


ON A DESK
______________________________________________________________________________

Where HWUT_SIGN_KEY is not set, the root's 'sign.record' exits 0 and
prints nothing: records are written unsigned, by intent, without a NOTE
(intend/53 V-27). Only a release's records are evidence.
