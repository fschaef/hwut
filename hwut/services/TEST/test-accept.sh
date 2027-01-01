#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:      "The hwut.accept face: promotion, and what it refuses."
#     choices {
#         ask         { requirements: ["services.accept.asks_with_reading"] }
#         bless       { requirements: ["services.accept.whole", "services.accept.refresh"] }
#         first       { requirements: ["services.accept.whole"] }
#         labels      { requirements: ["services.wish.label_silence"] }
#         merge       { requirements: ["services.accept.standing_left_alone", "services.accept.whole"] }
#         onedoor     { requirements: ["services.accept.standing_left_alone", "services.accept.merge_at_terminal"] }
#         opening     { requirements: ["services.interactive.first_nominal", "services.interactive.checklist", "services.interactive.session"] }
#         refresh     { requirements: ["services.accept.refresh"] }
#         stderr      { requirements: ["services.accept.stderr_refused", "services.accept.refusal_atomic"] }
#         sugar       { requirements: ["services.wish.short_form"] }
#         token       { requirements: ["services.accept.incomplete_refused", "services.accept.refusal_atomic"] }
#         interactive { requirements: ["services.interactive.session", "services.interactive.checklist", "services.accept.book_and_good"] }
#         unaccepted  { requirements: ["services.wish.unaccepted", "services.run.unaccepted_fails"] }
#     }
#     #  the run's TOTAL is wall time since the face began: this machine's,
#     #  not the page's subject
#     tolerance { eq_pattern: [", [0-9]+\\.[0-9]+ \\[sec\\] total"] }
# }
#
# ---------------------------------------------------------------------------
#
# THE 'hwut.accept' FACE, IN ITS NATURAL HABITAT: real runs record real
# candidates, then acceptance promotes them. What is under test:
#
#     bless      a candidate without a nominal becomes the FIRST pole
#     merge      a standing nominal is DETECTED and left alone;
#                '--force' overwrites it, said out loud
#     stderr     STDERR IS NEVER SUBJECT TO TESTING: it is never
#                promoted; where it SPOKE the accept OF THAT CHOICE is
#                REFUSED -- the clean ones beside it are blessed (B-10,
#                services E-243) -- until
#                the test's own block declares 'tolerance {
#                stderr_ignored = true }' (E-110, E-136) -- no switch
#                of this face tolerates it
#     sugar      the short form desugars into the wish's own '--glob'
#     ask        the interactive question shows the CANDIDATE and
#                anything but 'y' leaves the pole alone
#     refresh    E-165: the merge RUNS NOTHING -- a source edited after
#                its recording is merged as recorded; 'hwut.play' records
#                the edit, and the merge then shows it. MEASURED
#                2026-10-22 before (E-122): the merge ran the edited
#                source itself, with one 'RUN:' line.
#
# THE RECORDINGS ARE 'hwut.play''s (E-165): accept runs nothing, so the
# fixture plays every case it makes. The wall clock is masked; fixture
# paths are relative.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
RUN="python3 -m hwut.services.run"
ACCEPT="python3 -m hwut.services.accept"
PLAY="python3 -m hwut.services.lib.run.play"
WISHLIST="python3 -m hwut.services.lib.report.list"
export PYTHONPATH="$ROOT"

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

#  THE TREE'S BOUNDARY. Every face ASCENDS collecting 'hwut.conf'
#  until it meets this file; a tree without one is refused, so a
#  fixture states its own. Empty says only 'the tree ends here'.
mkdir -p HWUT_ROOT
printf 'hwut {\n}\n' | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf

mask() { sed -E 's/[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}/<when>/g; s/[0-9]{2}:[0-9]{2}:[0-9]{2}/hh:mm:ss/g'; }
record() {              # every case here gets its recording (E-165)
    $PLAY --all --plain --directory=tree/suite/TEST > /dev/null 2>&1
}

face() {                # <args...>  -- status, stdout
    $ACCEPT "$@" > out.txt 2> err.txt
    echo "STATUS: $?"
    echo "STDOUT {"
    mask < out.txt | sed 's/^/    /'
    echo "}"
    if [ -s err.txt ]; then
        echo "STDERR {"; mask < err.txt | sed 's/^/    /'; echo "}"
    fi
}

fixture() {             # one directory, one plain test, one two-choice
    rm -rf tree
    mkdir -p tree/suite/TEST
    printf 'hwut {\n    on_entry: "$(true)"\n    on_exit:  "$(true)"\n}\n' \
        > tree/suite/TEST/hwut.conf
    printf '#!/bin/bash\n# @hwut { title: "Ok" }\necho "steady line"\necho "<hwut-end>"\n' \
        > tree/suite/TEST/test-ok.sh
    printf '#!/bin/bash\n# @hwut { title: "Two"\n#        choices: ["a", "b"] }\necho "choice $1"\necho "<hwut-end>"\n' \
        > tree/suite/TEST/test-two.sh
    chmod +x tree/suite/TEST/*.sh
    $RUN --directory=tree --silent 2> /dev/null
    record
}

good() { ls tree/suite/TEST/GOOD/ 2>/dev/null | grep -v -e book.csv -e result_db; }

case "$1" in

bless)
    #  No nominal stands: every stdout candidate becomes the first
    #  pole; stderr is NEVER among them.
    fixture
    face --directory=tree/suite/TEST --force
    echo "GOOD holds:"
    good | sed 's/^/    /'
    ;;

merge)
    #  ONE FLAG (E-57): '--force' is 'do not ask' AND 'overwrite what
    #  stands' -- the two were one act once accept SHOWS a change
    #  instead of refusing it. A script that must never overwrite is
    #  'hwut.accept.new' (owed).
    #  A nominal stands: DETECTED, named, left alone -- status 1.
    #  '--force' overwrites the pole, said out loud -- status 0.
    fixture
    $ACCEPT --directory=tree/suite/TEST --force > /dev/null
    echo "== a second accept: the nominals stand =="
    face --directory=tree/suite/TEST --force
    echo "== --force =="
    face --directory=tree/suite/TEST --force
    ;;

stderr)
    #  STDERR IS NEVER SUBJECT TO TESTING. Where it SPOKE there is no
    #  default: refused by name with both remedies. THE TEST DECLARES
    #  IT ('tolerance { stderr_ignored: true }'), the retired flag is
    #  refused by name, and the re-run is green -- with a clean stain
    #  cell: tolerated stderr is no stain.
    fixture
    printf '#!/bin/bash\n# @hwut { title: "Ok" }\necho "steady line"\necho "a warning" >&2\necho "<hwut-end>"\n' \
        > tree/suite/TEST/test-ok.sh
    chmod +x tree/suite/TEST/test-ok.sh
    $RUN --directory=tree --silent 2> /dev/null
    record
    echo "== stderr spoke, no flag =="
    face --directory=tree/suite/TEST --force
    echo "== --stderr-tol: the flag is gone =="
    face --directory=tree/suite/TEST --force --stderr-tol | head -4
    echo "== the test declares it =="
    printf '#!/bin/bash\n# @hwut {\n#     title: "Ok"\n#     tolerance { stderr_ignored: true }\n# }\necho "steady line"\necho "a warning" >&2\necho "<hwut-end>"\n' \
        > tree/suite/TEST/test-ok.sh
    face --directory=tree/suite/TEST --force \
        | sed "s|'[^']*/test-ok.sh'|'<tree>/test-ok.sh'|"
    echo "== the declaration governs: the suite re-runs green =="
    $RUN --directory=tree --silent 2> /dev/null
    echo "run status: $?"
    echo "the book's stain cell: '$(grep "^test-ok.sh" tree/suite/TEST/BOOK/book.csv | cut -d';' -f5)'"
    ;;

labels)
    #  AN EXPLICIT TARGET DOMINATES THE SILENCE (disc-8): a face that
    #  names a run and then declines to bless it is the silent
    #  failure this feature exists to prevent, arriving from the
    #  other side.
    fixture
    python3 -m hwut.services.lib.labels.add meta \
        --glob "test-two.sh a" --directory=tree > /dev/null
    echo "== a BARE accept passes the silenced run by =="
    face --directory=tree/suite/TEST --force
    echo "GOOD holds:"
    good | sed 's/^/    /'
    echo "== NAMING it literally blesses it =="
    face --directory=tree/suite/TEST --force test-two.sh a
    echo "GOOD holds:"
    good | sed 's/^/    /'
    echo "== a GLOB wholly swallowed warns instead =="
    fixture
    python3 -m hwut.services.lib.labels.add meta \
        --glob "test-two.sh a" --directory=tree > /dev/null
    face --directory=tree/suite/TEST --force "test-two.s?" a
    echo "GOOD holds:"
    good | sed 's/^/    /'
    ;;

sugar)
    #  The short form is SUGAR over '--glob': the first word names
    #  files, every further word a choice. One selection language.
    fixture
    echo "== hwut.accept 'test-two.sh' a =="
    face --directory=tree/suite/TEST --force "test-two.sh" a
    echo "GOOD holds:"
    good | sed 's/^/    /'
    echo "== the same thing, spelled as the wish =="
    fixture
    face --directory=tree/suite/TEST --force --glob "test-two.sh a"
    echo "GOOD holds:"
    good | sed 's/^/    /'
    ;;

token)
    #  THE CLOSING TOKEN (R-70): a candidate whose stdout does not end
    #  in '<hwut-end>' never COMPLETED. REFUSED atomically -- nothing
    #  is promotable while one incomplete stream stands in the
    #  selection, and no flag bypasses.
    #  A CUT STREAM REACHES ACCEPT BY 'hwut.run' ONLY: 'hwut.play'
    #  records none (services E-184). So the case is blessed whole
    #  first, then cut, then run -- the run's recording is the
    #  incomplete candidate.
    fixture
    printf '#!/bin/bash\n# @hwut { title: "Cut" }\necho "half a line"\necho "<hwut-end>"\n' \
        > tree/suite/TEST/test-cut.sh
    chmod +x tree/suite/TEST/test-cut.sh
    record
    $ACCEPT --directory=tree/suite/TEST --whole test-cut.sh > /dev/null 2>&1
    sed -i.bak '/<hwut-end>/d' tree/suite/TEST/test-cut.sh && rm -f tree/suite/TEST/test-cut.sh.bak
    $RUN --directory=tree --silent > /dev/null 2>&1
    face --directory=tree/suite/TEST --force
    echo "GOOD holds:"
    good | sed 's/^/    /'
    ;;

ask)
    #  ACCEPT ASKS NOTHING (E-167): the answers on stdin are never
    #  read, every selected case is blessed at once, and '--dont-ask'
    #  is refused by name.
    fixture
    printf 'y\nn\n' | $ACCEPT --directory=tree/suite/TEST \
        > out.txt 2> /dev/null
    echo "STATUS: $?"
    mask < out.txt | sed 's/^/    /'
    echo "GOOD holds (all three, blessed, E-188):"
    good | sed 's/^/    /'
    echo "--- '--dont-ask' is gone"
    $ACCEPT --directory=tree/suite/TEST --dont-ask 2>&1 | sed 's/^/    /'
    echo "STATUS: ${PIPESTATUS[0]}"
    ;;

interactive)
    #  A CHANGE, accepted by hand (E-51): the checklist, one session
    #  per case, 't' takes the subject whole, 'q' leaves alone; a
    #  commit is an acceptance through the same three writes; the
    #  candidate stays as the run left it.
    fixture
    $ACCEPT --directory=tree/suite/TEST --force > /dev/null
    sed -i.bak 's/echo "choice \$1"/echo "changed choice $1"/' tree/suite/TEST/test-two.sh && rm -f tree/suite/TEST/test-two.sh.bak
    $RUN --directory=tree --silent 2> /dev/null
    INTERACTIVE="python3 -m hwut.services.lib.accept.interactive"
    echo "--- a plain accept refuses the change"
    $ACCEPT --directory=tree/suite/TEST --force > out.txt 2>&1; echo "STATUS: $?"
    grep -E 'merge required|first blessing' out.txt | sed 's/^/    /'
    echo "--- interactive: the checklist (both marked), 't' takes 'a', 'q' leaves 'b'"
    python3 -m hwut.support.test_writing.python.terminal_stdin '\nt\nq\n' $INTERACTIVE --directory=tree/suite/TEST --plain \
        > out.txt 2> ui.txt; echo "STATUS: $?"
    grep -E '^\s+\[|^=\[|accepted|blessed|left alone|ACCEPTED' ui.txt | sed 's/^/    /'
    echo "--- the nominal of 'a' is what the run printed; 'b' stands"
    cat tree/suite/TEST/GOOD/test-two.sh--a.txt tree/suite/TEST/GOOD/test-two.sh--b.txt | sed 's/^/    /'
    echo "--- the candidate stayed: the next run judges anew"
    #  A raw flow of three runs: '--deterministic --jobs=1' (display D-16).
    $RUN --directory=tree/suite/TEST --deterministic --jobs=1 2>&1 \
        | grep -E '\[OK\]|\[FAIL\]' | sed -E 's/ \.+/ /; s/^/    /'
    echo "--- the book notes the acceptance of 'a' only"
    grep -c 'test-two.sh;a;' tree/suite/TEST/BOOK/book.csv | sed 's/^/    a: /'
    ;;

refresh)
    #  THE MERGE WORKS ON THE RECORDING, AND RUNS NOTHING (E-165). An
    #  edited source is merged as it was recorded; 'hwut.play' records
    #  the edit, and the merge then shows it.
    fixture
    $ACCEPT --directory=tree/suite/TEST --force > /dev/null
    INTERACTIVE="python3 -m hwut.services.lib.accept.interactive"
    echo "--- the source edited, NO play: the merge reads the recording"
    sed -i.bak 's/echo "choice \$1"/echo "edited choice $1"/' tree/suite/TEST/test-two.sh && rm -f tree/suite/TEST/test-two.sh.bak
    python3 -m hwut.support.test_writing.python.terminal_stdin 'q\n' $INTERACTIVE --directory=tree/suite/TEST --console test-two.sh a \
        > out.txt 2> ui.txt; echo "STATUS: $?"
    grep -cE '^RUN:' ui.txt | sed 's/^/    RUN lines: /'
    grep -E '^[SN] |^NOTE' ui.txt | sed 's/^/    /'
    echo "--- the recording is what the old source printed"
    sed 's/^/    /' tree/suite/TEST/OUT/test-two.sh--a.txt
    echo "--- 'hwut.play' records the edit; the merge now shows it"
    $PLAY test-two.sh a --plain --directory=tree/suite/TEST > /dev/null 2>&1
    python3 -m hwut.support.test_writing.python.terminal_stdin 'q\n' $INTERACTIVE --directory=tree/suite/TEST --console test-two.sh a \
        > out.txt 2> ui.txt; echo "STATUS: $?"
    grep -cE '^RUN:' ui.txt | sed 's/^/    RUN lines: /'
    grep -E '^[SN] ' ui.txt | sed 's/^/    /'
    ;;

first)
    #  A FIRST ACCEPTANCE BLESSES THE RECORDING (E-188, which retired
    #  E-60's undecided mirror): what 'hwut.play' recorded becomes the
    #  nominal whole, and the next run is green.
    fixture
    printf 'y\n' | $ACCEPT --directory=tree/suite/TEST test-ok.sh \
        > out.txt 2> /dev/null
    echo "STATUS: $?"
    grep -E 'blessed|ACCEPTED' out.txt | sed 's/^/    /'
    echo "--- what stands in GOOD: the recording"
    sed 's/^/    | /' tree/suite/TEST/GOOD/test-ok.sh.txt
    echo "--- the next run"
    $RUN --directory=tree --plain test-ok.sh > out.txt 2> err.txt
    echo "STATUS: $?"
    grep -E '\[FAIL\]|\[OK\]|RESULTS' out.txt \
        | sed -E 's/ \.+ / /; s/, [0-9.]* \[sec\]//; s/^/    /'
    ;;

onedoor)
    #  ONE FACE (E-59). A change is MERGED by 'hwut.accept' itself where
    #  there is a terminal to merge in -- through the SAME engine
    #  'hwut.merge' runs, so the three writes and every
    #  refusal have one implementation. Off a terminal -- a pipe, a
    #  script, this suite -- it says 'merge required' as it always did.
    fixture
    $ACCEPT --directory=tree/suite/TEST --force > /dev/null 2>&1
    sed -i.bak 's/echo "choice \$1"/echo "changed choice $1"/' tree/suite/TEST/test-two.sh && rm -f tree/suite/TEST/test-two.sh.bak
    $RUN --directory=tree --silent 2> /dev/null
    echo "--- off a terminal: the refusal, and the way out"
    $ACCEPT --directory=tree/suite/TEST > out.txt 2>&1; echo "STATUS: $?"
    grep -E 'merge required|first blessing|hwut.merge' out.txt \
        | sed 's/^/    /'
    echo "--- the engine both doors call"
    python3 - <<'PYEOF' | sed 's/^/    /'
from hwut.services.lib.accept import engine
import hwut.services.lib.accept.interactive as face
import hwut.services.accept as plain
print("merge_text is the engine's:", face.merge_text is engine.merge_text)
print("the face calls run_sessions:", "run_sessions" in open(face.__file__).read())
print("hwut.accept calls it too   :", "run_sessions" in open(plain.__file__).read())
print("one refusal implementation :",
      open(plain.__file__).read().count("def refusal") == 0)
PYEOF
    ;;

opening)
    #  A FIRST ACCEPTANCE BY HAND (E-60). No nominal stands, and the
    #  session OPENS anyway -- on the candidate's shape, nothing
    #  decided. It is an ASPIRANT (B-14), so what the report says of
    #  it is BLESSED, not accepted: there was no pole to reconcile
    #  with. The checklist hands over ONE case per ask and marks what
    #  it handed over (E-65/E-67): '<enter>' takes the first, then the
    #  menu stands again with it marked. 't' takes the subject whole
    #  and commits it; 'q' leaves
    #  the case with NO nominal at all: nothing was written, so nothing
    #  half-decided lingers.
    fixture
    $RUN --directory=tree --silent 2> /dev/null
    INTERACTIVE="python3 -m hwut.services.lib.accept.interactive"
    echo "--- the checklist offers every case, nominal or not"
    python3 -m hwut.support.test_writing.python.terminal_stdin '\nt\n2\nq\nq\n' $INTERACTIVE --directory=tree/suite/TEST --plain \
        > out.txt 2> ui.txt; echo "STATUS: $?"
    grep -E '^\s+\[|^=\[|accepted|blessed|left alone|ACCEPTED' ui.txt | sed 's/^/    /'
    echo "--- 't' on test-ok.sh: the nominal is the candidate whole"
    sed 's/^/    | /' tree/suite/TEST/GOOD/test-ok.sh.txt
    echo "--- 'q' on test-two.sh a: no nominal was written"
    good | sed 's/^/    /'
    ;;

unaccepted)
    #  A NOMINAL WITH AN '##! unaccepted' REGION (C-9, O-25): the run
    #  reads 'unaccepted [FAIL]', counted with the failures; HINTS
    #  names it; and '--unaccepted' (E-58) selects what has NO nominal at
    #  all -- the same state at the grain of a whole case.
    fixture
    mkdir -p tree/suite/TEST/GOOD
    printf 'steady line\n##! unaccepted\nnobody looked here\n####\n<hwut-end>\n' \
        > tree/suite/TEST/GOOD/test-ok.sh.txt
    echo "--- the run: 'unaccepted [FAIL]', counted, named in HINTS"
    $RUN --directory=tree --plain > out.txt 2> err.txt
    echo "STATUS: $?"
    grep -E '\[FAIL\]|\[OK\]|RESULTS|unaccepted lines' out.txt \
        | sed -E 's/ \.+ / /; s/, [0-9.]* \[sec\]//; s/^/    /'
    echo "--- '--unaccepted' selects the cases with NO nominal: test-two.sh"
    $WISHLIST --directory=tree/suite/TEST --unaccepted | sed 's/^/    /'
    echo "--- accepting them, and nothing else, without a question"
    $ACCEPT --directory=tree/suite/TEST --unaccepted --force > out.txt 2>&1
    echo "STATUS: $?"
    grep -E 'blessed|ACCEPTED' out.txt | sed 's/^/    /'
    echo "--- test-ok.sh stands untouched, still unaccepted"
    grep -c 'unaccepted' tree/suite/TEST/GOOD/test-ok.sh.txt | sed 's/^/    regions: /'
    ;;

*)
    echo "unknown choice '$1'"
    exit 1 ;;
esac

echo "<hwut-end>"
