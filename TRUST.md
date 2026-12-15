# Why HWUT can be trusted — and where it cannot

This page is for someone who has to justify confidence in a verification tool,
under ISO 26262-8 §11 (tool confidence level) or DO-330. It lists what HWUT
claims about itself and the evidence for each claim, and it ends with what HWUT
does not detect. Every number below was measured on 2026-12-14, on `2388850` plus
bundle `fs4` (version `2.0.0a2`), in a Linux sandbox, using the local platform
only. Where a claim has no test, the page says so.

The page does not classify HWUT for your project. The tool confidence level
depends on your use case, on how a tool error would show, and on how you would
detect it. Those are your decisions.

---

## 1. HWUT is tested with itself

| What                                                  | Measured                                     |
|-------------------------------------------------------|----------------------------------------------|
| TEST directories (`HWUT_ROOT/directories.txt`)        | 72                                           |
| cases in a full run (`hwut.run --plain`)              | 1534                                         |
| files in `GOOD/` (nominals and their sidecars)        | 2629                                         |
| census, clean extraction, normal pass                 | 1467 ok, 56 fail, 11 skip                    |
| census, clean extraction, meta pass (`--glob 'test-*'`) | 1404 ok, 52 fail, 78 skip                  |

**The suite is not green in this sandbox.** Three of the failures were defects of
the bundle; they are mended and their pages pass again. The other **53** were also
red on pristine `2388850` in the same sandbox:

- **30:** the library `libvterm` is missing here. The terminal pages fail, and
  every help page that lists missing tools gains a line.
- **2:** the shells `powershell` and `zsh` are missing (`test-complete.py`).
- **21:** not explained by anything missing on this machine:
  - `services/lib/support/TEST/test-support.py`, 17 choices;
  - `test-launchers.sh answer`;
  - `test-help-pages.sh shape`;
  - `test-help.sh explain`;
  - `test-book-defects-8.sh busy-pid`.

  Until each of these is read on the reference machine, treat it as an open
  defect of the tree.

**The release census** (`.github/workflows/publish.yml`, intend/54):

- **The reference environment:** the release runner (ubuntu-24.04,
  Python 3.13), the packages pinned in `hwut/adm/requirements.lock`, and,
  for the directories of the `linux` platform, the image that
  `hwut/adm/container/Containerfile` builds. That image holds libvterm.
- **Every release** runs the normal and the meta pass there, signs the
  records, and attaches `evidence-<version>.tar` to the release: both
  passes' output and JSON, `hwut.about`, `hwut.verify`, and every
  `BOOK/<commit>.csv`.
- **A red case is no release.** The upload to PyPI needs the census job.
  A failed case, an unreached platform (exit 4), or a record that is not
  `signed ok` stops it.

The workflow has not yet run: GitHub alone runs it. Until the 21
unexplained failures above are read, it stops every release.

## 2. A verdict is deterministic

- **What decides a verdict.** Only two things: the GOOD file and the subject's
  output, compared under rules the GOOD file and the test's header state. A
  verdict depends on no clock, host or order of execution.
- **The law for nominals** (`hwut/doc/HOWTO-HWUT-BRAINSTORM.txt`, ruled
  2026-09-21, O-30): content in GOOD must be deterministic and depend only on the
  behaviour under investigation.
- **What may vary is named and bounded.** It is given in writing in the GOOD
  file or the header, never inferred. The means:
  - numeric ratio;
  - whitespace;
  - equivalence patterns;
  - analogies;
  - regions (potpourri, ignore, table, point-cloud);
  - constraints.

  They are specified in `hwut/engine/compare/DOC/SEMANTICS.txt`, with examples
  in `hwut/engine/compare/MANUAL.txt`.
- **`hwut.play <test> <choice>` prints the effective tolerance of a case**, each
  default marked `# default`. The tolerance applied can be read, not guessed.
- **Instability is measured, not assumed.**
  - `hwut.run.stability <test> [<choice>] --repeat=N` repeats a case and stains
    it when its verdict flips.
  - A stained case is not run as green.
  - Pages: `services/TEST/test-stability.sh`, `services/TEST/test-report.sh`
    `stain`.
- **Evidence across censuses.** Three clean-extraction censuses agree on the
  failure set: pristine `2388850`, bundle `fs3`, and bundle `fs4` (once its three
  defects were mended). The one exception is named:
  `engine/orchestrator/run/TEST/test-bubble.py sigterm`, unstable 1 of 10 on
  pristine `2388850` (`hwut.run.stability --repeat=10`). It is a known flake, not
  yet mended.

## 3. It fails closed

Each entry is a case where something is missing, unread or cannot be enforced.
HWUT fails or refuses; it never passes. Each is shown by a page that is green in
the census above.

| What is wrong | What HWUT does | Page (choice) |
|---|---|---|
| no GOOD file for a case | `no GOOD file [FAIL]` | `engine/display/TEST/test-plain.py` (words) |
| GOOD file not UTF-8 | `GOOD not UTF-8 [FAIL]` | `engine/display/TEST/test-plain.py` (words) |
| a GOOD file the book never registered | `not in book [FAIL]`, exit 1 | `services/TEST/test-report.sh` (not_in_book) |
| a GOOD carrying `##! unaccepted` | ASPIRANT, not run as green | `engine/bookkeeper/TEST/test-unaccepted.py` (booked) |
| the test's header does not read | `spec [FAIL]` | `services/TEST/test-book-defects-5.sh` (header-once) |
| `hwut.conf` does not read | `spec [FAIL]` for every case of it, exit 1 | `services/TEST/test-book-defects-5.sh` (conf-unread) |
| a directory in the roster that is gone | `in roster, no such directory`, exit 1 | `services/TEST/test-roster.sh` (gone) |
| a cap that cannot be enforced on the platform | `uncapped [FAIL]`, not run | `services/TEST/test-run-uncapped.sh` (refused) |
| a test that hangs | ended by the wall clock, `FAIL_WALL_CLOCK_EXCEEDED` | `engine/procsitter/TEST/test-procsitter_limits.py` (wall_clock) |
| a platform that cannot be reached | its cases skipped, unbooked, exit 4 | `engine/orchestrator/run/TEST/test-ssh-host.py` (absent) |
| no `get_data` in `HWUT_ROOT/setup.conf` | every face refuses, exit 2 | `auxiliary/TEST/test-revision.py` (refused) |
| a case with no verdict on the revision read | `[UNTESTED]`, never `[FAIL]` and never `[OK]`; exit 4 | `services/TEST/test-verdict-record.sh` (untested) |
| a stream not ending in `<hwut-end>` | `NOT RECORDED`: never stored as if whole | `services/TEST/test-play.sh` (silent) |
| a stained case (verdict flipped over repeats) | `unstable [FAIL]` | `services/TEST/test-report.sh` (stain) |

## 4. The comparison rules are specified

- **Specification:** `hwut/engine/compare/DOC/SEMANTICS.txt` (719 lines). It is
  the authoritative text.
- **For authors:** `hwut/engine/compare/MANUAL.txt`. **Design:**
  `hwut/engine/compare/ARCHITECTURE.txt`. **Rulings:**
  `hwut/engine/compare/RATIONALE.txt`.
- **Two engines must agree.** A fast judge (`is_equivalent`) and the associating
  lawyer (`associate`) are held against each other on deterministically
  generated inputs. The page is `engine/compare/TEST/test-consistency-fuzz.py`,
  with four choices:
  - consistency;
  - reflexive (300/300);
  - metamorphic;
  - constraints.

  A second page is `engine/compare/TEST/test-equivalence-vs-association.py`.

## 5. The version is named

- **The source of truth:** `hwut/adm/version.py`; it now says `2.0.0a2`.
- **Releases:** on PyPI as pre-releases `2.0.0a1` and `2.0.0a2`
  (`pip index versions hwut --pre`).
- **The version a run used is written beside its verdicts.**
  - Every record of a revision, `TEST/BOOK/<revision>.csv`, opens with
    `# hwut=<version>`.
  - The JSON of `hwut.report` carries `"hwut"` and `"revision"`.
  - A record written by another version is not mixed: the next write keeps only
    what this version measured (bookkeeper B-35).
- **The revision under test is named:** `get_data` in `HWUT_ROOT/setup.conf`,
  and `NOTE: verdicts for revision=<R>` after every run and report.
- **Release proof:** `hwut.report --revision=<R>` exits 0 only when every
  selected case was measured on R and stood.
- **The installation is identified:** `hwut.about` prints a digest over the
  installed sources:

  ```
  sources    476 files, sha256 318015fddc570dc7
  ```

- **hwut's own release records are signed by CI.** The private key is the
  repository's secret `HWUT_SIGN_KEY`; the public half is
  `hwut/HWUT_ROOT/allowed_signers`. Compare its fingerprint
  (`ssh-keygen -lf hwut/HWUT_ROOT/allowed_signers`) with the one published
  in `README.md`. Signing and verifying use local files only; hwut never
  reaches the network. `hwut/adm/packaging/release-key.sh` makes and rotates
  the key; `hwut/adm/packaging/release-verify.sh <tag>` checks a release's
  evidence offline. On a desk without the key, records are unsigned by
  intent, without a NOTE.
- **The record binds its context and can be signed.** Its first line names
  the version, the installation's digest, the revision and the directory:

  ```
  # hwut=2.0.0a2 sources=318015fddc570dc7 revision=2406afd dir=services/TEST sig=...
  ```

  Where the root states `sign { record: "$(...)" verify: "$(...)" }`, the
  root's own command (for example `ssh-keygen -Y sign`) signs that line and
  every row. hwut holds no key. `hwut.verify` checks every record, old
  revisions included, without a checkout, and exits 0 only where every
  record is `signed ok`. It reports a row edited by hand, a record copied
  under another revision's name, and a record moved to another directory
  (`services/TEST/test-verify.sh`).

**Limits of this section:**

- A signature proves that a holder of the key wrote the record. Where the key
  sits on a developer's machine, that developer can sign anything. Keep it
  where only CI reaches it.
- A clean record whose revision name lies is not caught. The defence is
  `local_changes_detect`, which sends a run on changed files to
  `TMP/BOOK/<revision>+changes.csv`, never evidence.
- The wheel bounds dependencies from below only (`>=`): a user's
  environment is his. The reference environment is pinned in
  `hwut/adm/requirements.lock`, and `hwut.about` lists the version of each
  package it loaded, ending in `lock  equal` or each difference. For
  qualified use, install from the lock (`pip install -r
  hwut/adm/requirements.lock`) and keep the `hwut.about` page with the
  evidence.

## 6. What HWUT does not detect

- **A wrong GOOD file.** HWUT judges against what a person accepted. A wrong
  picture, once blessed, passes on every run. Acceptance is a human act; the
  configuration management system dates it (B-25). The review of a GOOD file is
  the user's.
- **A tolerance that is too loose.** An equivalence pattern, an ignore region,
  `stderr_ignored`, or a numeric ratio hides exactly what it was written to
  hide. `hwut.play` shows it; HWUT does not judge whether it is justified.
- **Behaviour that is not printed.** HWUT sees the process boundary: stdout,
  named files, exit code, stderr. An effect the test application does not
  print is not tested.
- **A case that is not written.** Feature links (`hwut.features.report`) show
  which features a run claims to cover. They show neither whether those runs
  suffice, nor whether a requirement exists that has no feature.
- **A flake in one run.** One run gives one verdict. Instability is found only
  by `hwut.run.stability` or by repeated censuses.
- **Local changes with no CM to report them.** The revision and its changes come
  from the commands in `get_data`, which are the user's own. With a hand-named
  revision (`"LUCA"`), local changes cannot be detected.
- **Coverage is not a verdict.** The coverage faces (`hwut.cov.*`) report what ran, not that it ran
  correctly.
- **The suite's own blind spots.** That a full census is green is asserted
  by the release workflow, not by a page. That a record's `hwut=` and
  `sources=` equal the installed ones is asserted by
  `services/TEST/test-verdict-record.sh` (tool).
