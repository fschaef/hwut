#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title      = "The diff service face: the diff convention, on stdout."
#     features   = ["services.diff.two_files"]
#     choices {
#         differing      { features = ["services.diff.two_files", "services.diff.side_by_side"] }
#         reading        { features = ["services.diff.reading_view"] }
#         tolerated      { features = ["services.diff.two_files", "services.diff.setup_options"] }
#         "side-by-side" { features = ["services.diff.side_by_side"] }
#         stderr         { features = ["services.diff.stains_said"] }
#         "stderr-alone" { features = ["services.diff.stains_said"] }
#         stains         { features = ["services.diff.stains_said"] }
#         regions        { features = ["services.diff.two_files", "services.diff.side_by_side"] }
#         store          { features = ["services.diff.store_form", "services.interactive.checklist", "services.path.word_enters"] }
#         named          { features = ["services.diff.named_shown", "services.diff.subject_file"] }
#     }
#     tolerance { eq_pattern = ["SUCCESS.*"] }
# }
#
# ---------------------------------------------------------------------------
#
# THE DIFF SERVICE, IN ITS NATURAL HABITAT. The shell asks, the
# service answers by the DIFF CONVENTION -- so it composes where diff
# composes ('if hwut.diff A B; then ...'):
#
#     hwut.diff SUBJECT NOMINAL      the VERDICT view
#     hwut.diff FILE                 the READING view
#
#     EXIT 0    equivalent (or: a reading was displayed)
#     EXIT 1    at least one differing pair
#     EXIT 2    the request itself was unusable
#
# THE RENDERING IS THE PRODUCT: it goes to stdout; stderr stays silent.
# What the rows and marks look like is the renderer's own affair,
# tested at interaction/TEST -- here they are shown as the shell
# receives them.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
#  --console (E-79): the suite writes into a pipe and wants the TEXT rendering,
#  and says so, instead of being told so by a NOTE on every page.
DIFF="python3 -m hwut.services.lib.run.diff --console"
export PYTHONPATH="$ROOT"

case "$1" in
    --hwut-info)
        echo "The diff service face: the diff convention, on stdout.;"
        echo "CHOICES: differing, tolerated, reading, side-by-side, regions, store, stderr, stderr-alone, stains, named;"
        echo "HAPPY: SUCCESS.*;"
        exit 0 ;;
esac

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

#  THE TREE'S BOUNDARY. Every face ASCENDS collecting 'hwut.conf'
#  until it meets this file; a tree without one is refused, so a
#  fixture states its own. Empty says only 'the tree ends here'.
mkdir -p HWUT_ROOT
printf 'hwut {\n}\n' > HWUT_ROOT/setup.conf

printf 'alpha\nvalue 3.140\n' > subject.txt
printf 'alpha\nvalue 3.141\n' > nominal.txt


store_fixture() {       # a suite: two-choice app, run, accepted; then changed and re-run
    mkdir -p tree/suite/TEST/GOOD
    printf 'hwut {\n    on_entry = "true"\n    on_exit  = "true"\n}\n' > tree/suite/TEST/hwut.conf
    printf '#!/bin/bash\n# @hwut { title = "Two"  choices = ["one", "two"] }\necho "line for $1"\necho "<hwut-end>"\n' > tree/suite/TEST/test-app.sh
    printf '#!/bin/bash\n# @hwut { title = "Steady" }\necho "steady"\necho "<hwut-end>"\n' > tree/suite/TEST/test-b.sh
    chmod +x tree/suite/TEST/*.sh
    python3 -m hwut.services.run --directory=tree --silent
    ( cd tree/suite/TEST && python3 -m hwut.services.lib.run.play --all --plain > /dev/null 2>&1; python3 -m hwut.services.accept --force > /dev/null 2>&1 )
    sed -i 's/echo "line for \$1"/echo "changed line for $1"/' tree/suite/TEST/test-app.sh
    python3 -m hwut.services.run --directory=tree --silent
}

show() {                # <file>  -- stdout as the shell received it
    echo "REACTION  stdout {"
    sed 's/^/              /' "$1"
    echo "          }"
}

case "$1" in

differing)
    #  3.140 against 3.141, no tolerance granted: a differing pair.
    echo "STIMULUS  subject.txt: alpha, value 3.140"
    echo "          nominal.txt: alpha, value 3.141"
    echo "          hwut.diff --console subject.txt nominal.txt --plain"
    $DIFF subject.txt nominal.txt --plain > out.txt 2> err.txt
    code=$?
    show out.txt
    echo "          exit code : $code"
    echo "          stderr    : $(wc -c < err.txt) bytes"
    echo
    echo "Exit 1 says 'they differ' the way diff says it, and the"
    echo "rendering says WHERE -- on stdout, because it is the product."
    echo "SUCCESS: a difference answers 1, spoken on the product channel."
    ;;

regions)
    #  THE BOOK'S D-13 TO D-15, each a pair of files the run judges
    #  without a fault: a surplus line beside analogies in a potpourri;
    #  a '##' comment line inside a table; a table row that drifts.
    printf '##! potpourri\none ((0x5))\ntwo ((0x6))\nthree ((0x7))\n####\n' > s1.txt
    printf '##! potpourri\none ((0x1))\ntwo ((0x2))\n####\n'                > n1.txt
    printf '##! table\n## t  x  v\n1  2  3\n4  5  7\n####\n'                 > s2.txt
    printf '##! table\n## t  x  v\n1  2  3\n4  5  6\n####\n'                 > n2.txt
    printf '##! table\n0.1 1.000 2.000\n0.5 2.314 5.657\n0.9 3.000 4.000\n####\n' > s3.txt
    printf '##! table\n0.1 1.000 2.000\n0.5 2.339 5.755\n0.9 3.000 4.000\n####\n' > n3.txt
    for i in 1 2 3; do
        echo "STIMULUS  hwut.diff --console s$i.txt n$i.txt --plain"
        $DIFF s$i.txt n$i.txt --plain > out.txt 2> err.txt
        code=$?
        show out.txt
        echo "          exit code : $code"
        echo "          stderr    : $(wc -c < err.txt) bytes"
        echo
    done
    echo "The surplus line stands alone, its neighbours keep their"
    echo "analogies; the comment line is filler, in its place on both"
    echo "sides; the drifted row stands beside the row it differs from."
    echo "SUCCESS: three differing pairs, no traceback."
    ;;

tolerated)
    #  The SAME streams, one flag wider: '--numeric 0.01'. The verdict
    #  flips; the machinery does not.
    echo "STIMULUS  the same streams,"
    echo "          hwut.diff --console subject.txt nominal.txt --plain --numeric 0.01"
    $DIFF subject.txt nominal.txt --plain --numeric 0.01 \
             > out.txt 2> err.txt
    code=$?
    show out.txt
    echo "          exit code : $code"
    echo
    echo "What was a difference is now a tolerance, and the marks say"
    echo "so; the SETUP changed the verdict, never the machinery."
    echo "SUCCESS: under the widened setup the same streams answer 0."
    ;;

reading)
    #  ONE argument asks the other question: how does compare READ this
    #  stream? Fed against itself, so only interpretation shows.
    echo "STIMULUS  hwut.diff --console subject.txt --plain      (one argument)"
    $DIFF subject.txt --plain > out.txt 2> err.txt
    code=$?
    show out.txt
    echo "          exit code : $code"
    echo
    echo "No second door: the one association serves both questions,"
    echo "and a displayed reading is a success by the convention."
    echo "SUCCESS: one argument asks the reading; the answer is 0."
    ;;

side-by-side)
    #  TWO COLUMNS, subject LEFT, nominal RIGHT -- the direction a
    #  merge goes. The gutter says the relation; a wide line wraps.
    printf 'alpha\nvalue 3.140\nonly in subject\nsame ((token)) here\na line wide enough to wrap around the column it is given, so the continuation rows show\n' > s.txt
    printf 'alpha\nvalue 3.141\nsame ((other)) here\ninserted in nominal\na line wide enough to wrap around the column it is given, so the continuation rows show\n' > n.txt
    echo "STIMULUS  hwut.diff --console s.txt n.txt --plain --side-by-side --width 80"
    $DIFF s.txt n.txt --plain --side-by-side --width 80 > out.txt 2> err.txt
    code=$?
    show out.txt
    echo "          exit code : $code"
    echo
    echo "STIMULUS  the same, --numeric 0.01: the pair is tolerated, gutter '~'"
    $DIFF s.txt n.txt --plain -y --width 80 --numeric 0.01 > out.txt 2> err.txt
    sed -n '/^--\[/,/^====/p' out.txt | sed 's/^/              /'
    echo
    echo "Subject left, nominal right: what the author reads is what he"
    echo "will merge, left into right. ' ' equal, '~' tolerated, '|'"
    echo "differing, '>' subject only, '<' nominal only."
    echo "SUCCESS: one row per aligned pair, two columns, the gutter speaks."
    ;;

store)
    #  THE STORE FORM (E-50): the wish, the verdict measured now, the
    #  checklist, the view per case.
    store_fixture
    echo "STIMULUS  hwut.diff --console --directory=tree/suite/TEST --all --plain -y --width 70"
    $DIFF --directory=tree/suite/TEST --all --plain -y --width 70 > out.txt 2> err.txt
    code=$?
    show out.txt
    echo "          exit code : $code"
    echo
    echo "STIMULUS  the checklist: 'printf 2\\n' picks case 2 and goes"
    printf '2\n' | $DIFF --directory=tree/suite/TEST --plain > out.txt 2> err.txt
    echo "          exit code : $?"
    echo "          stderr (the checklist) {"; sed 's/^/              /' err.txt; echo "          }"
    grep -E '^=\[' out.txt | sed 's/^/          shown: /'
    echo
    echo "STIMULUS  a path word enters the directory: hwut.diff tree/suite/TEST/test-app.sh one"
    $DIFF tree/suite/TEST/test-app.sh one --plain > out.txt 2> err.txt
    echo "          exit code : $?"
    grep -E '^=\[|^[SN] ' out.txt | sed 's/^/              /'
    echo
    echo "STIMULUS  named and equivalent: test-b.sh (shown, E-227)"
    $DIFF tree/suite/TEST/test-b.sh --plain > out.txt 2> err.txt
    echo "          exit code : $?   stderr: $(cat err.txt)"
    echo
    echo "The store answers the wish; compare's engine says what differs,"
    echo "now; the checklist lets the author pick; the view is the same."
    echo "SUCCESS: one selection language on the diff face too."
    ;;

named)
    #  A NAMED CASE IS SHOWN, EQUIVALENT OR NOT (E-227, 2026-11-15): "globs
    #  or specific tests are an expression of 'i want to see that
    #  specifically'"; a walk implies '--fail'. '--subject FILE' judges a
    #  file made by hand as the case's output. MEASURED before: a named
    #  equivalent case answered 'nothing differs' and showed nothing.
    store_fixture
    cd tree/suite/TEST
    echo "STIMULUS  a walk: hwut.diff (test-b.sh equivalent, test-app.sh differs)"
    $DIFF --all --plain > ../../../out.txt 2> ../../../err.txt
    echo "          exit code : $?"
    grep -E '^=\[' ../../../out.txt | sed 's/^/          shown: /'
    echo
    echo "STIMULUS  named: hwut.diff test-b.sh"
    $DIFF test-b.sh --plain > ../../../out.txt 2> ../../../err.txt
    echo "          exit code : $?"
    sed 's/^/          stderr: /' ../../../err.txt
    grep -E '^=\[|^ +[0-9]|^[SN] ' ../../../out.txt | sed 's/^/              /'
    echo
    echo "STIMULUS  a glob: hwut.diff --glob 'test-*.sh' --all"
    $DIFF --glob 'test-*.sh' --all --plain > ../../../out.txt 2> ../../../err.txt
    echo "          exit code : $?"
    grep -E '^=\[' ../../../out.txt | sed 's/^/          shown: /'
    echo
    echo "STIMULUS  a file by hand: hwut.diff test-b.sh --subject by-hand.txt"
    printf 'unsteady\n<hwut-end>\n' > by-hand.txt
    $DIFF test-b.sh --subject by-hand.txt --plain > ../../../out.txt 2> ../../../err.txt
    echo "          exit code : $?"
    grep -E '^=\[|^ +[0-9]|^[SN] ' ../../../out.txt | sed 's/^/              /'
    echo
    echo "STIMULUS  '--subject' with no case named"
    $DIFF --subject by-hand.txt --plain > ../../../out.txt 2> ../../../err.txt
    echo "          exit code : $?"
    sed 's/^/          stderr: /' ../../../err.txt
    echo
    echo "STIMULUS  hwut.merge test-b.sh --force: named, equivalent"
    before=$(cat GOOD/test-b.sh.txt)
    python3 -m hwut.services.lib.accept.interactive test-b.sh --force < /dev/null > ../../../out.txt 2> ../../../err.txt
    echo "          exit code : $?"
    grep -E 'ACCEPTED|left alone' ../../../err.txt ../../../out.txt | sed 's/^[^:]*:/          /'
    [ "$before" = "$(cat GOOD/test-b.sh.txt)" ] && echo "          GOOD/test-b.sh.txt unchanged"
    echo
    echo "SUCCESS: a named case is shown; a walk shows what differs."
    ;;

stderr)
    #  THE STDERR STAIN IS MENTIONED (E-136) by the faces that VIEW a
    #  case: stderr spoke and nothing tolerates it -- said, with the
    #  line that declares it, in the same words by 'hwut.diff' and
    #  'hwut.merge'; the book's stain cell holds
    #  'stderr-untolerated'. TOLERATED STDERR IS NO STAIN: nothing is
    #  said and the cell is clean.
    mkdir -p tree/suite/TEST/GOOD
    noisy() {           # <stdout line> <tolerance line or ''>
        printf '#!/bin/bash\n# @hwut {\n#     title = "Noisy"\n%b# }\necho "%s"\necho "a diagnostic" >&2\necho "<hwut-end>"\n' \
               "$2" "$1" > tree/suite/TEST/test-noisy.sh
        chmod +x tree/suite/TEST/test-noisy.sh
    }
    DECLARED='#     tolerance { stderr_ignored = true }\n'
    noisy "first line" "$DECLARED"
    ( cd tree/suite/TEST && python3 -m hwut.services.lib.run.play --all --plain > /dev/null 2>&1; python3 -m hwut.services.accept --force > /dev/null 2>&1 )
    noisy "changed line" "$DECLARED"
    python3 -m hwut.services.run --directory=tree --silent
    stain() { echo "          the book's stain: '$(grep '^test-noisy.sh' tree/suite/TEST/GOOD/book.csv | cut -d';' -f5)'"; }
    echo "STIMULUS  stderr tolerated, stdout changed: hwut.diff"
    $DIFF tree/suite/TEST/test-noisy.sh --plain > out.txt 2> err.txt
    echo "          exit code : $?"
    echo "          NOTE lines: $(grep -c '^NOTE' err.txt)"
    stain
    echo
    noisy "changed line" ""
    python3 -m hwut.services.run --directory=tree --silent
    echo "STIMULUS  the tolerance withdrawn, run: hwut.diff"
    $DIFF tree/suite/TEST/test-noisy.sh --plain > out.txt 2> err.txt
    echo "          exit code : $?"
    grep "^NOTE" err.txt | sed 's/^/          /'
    echo "STIMULUS  the same case: hwut.merge --console --all"
    python3 -m hwut.services.lib.accept.interactive tree/suite/TEST/test-noisy.sh \
            --console --all --plain < /dev/null > out.txt 2> err.txt
    grep "^NOTE" err.txt | sed 's/^/          /'
    stain
    echo
    noisy "changed line" "$DECLARED"
    python3 -m hwut.services.run --directory=tree --silent
    echo "STIMULUS  tolerated again, run: the stain is gone"
    stain
    echo
    echo "SUCCESS: the stain is said where the case is viewed."
    ;;

stderr-alone)
    #  A CASE THAT FAILS ON STDERR ALONE (E-141): its stdout is
    #  equivalent to its nominal, so there is no difference to show --
    #  and the run calls it failed. The viewing faces SAY it, with the
    #  text and the file, and do not answer 'nothing differs'.
    mkdir -p tree/suite/TEST/GOOD
    noisy() {           # <tolerance line or ''> <lines on stderr>
        printf '#!/bin/bash\n# @hwut {\n#     title = "Noisy"\n%b# }\necho "steady"\nfor i in $(seq %s); do echo "diagnostic $i" >&2; done\necho "<hwut-end>"\n' \
               "$1" "$2" > tree/suite/TEST/test-noisy.sh
        chmod +x tree/suite/TEST/test-noisy.sh
    }
    DECLARED='#     tolerance { stderr_ignored = true }\n'
    said() { sed 's/^/          /' err.txt; }
    noisy "$DECLARED" 2
    ( cd tree/suite/TEST && python3 -m hwut.services.lib.run.play --all --plain > /dev/null 2>&1; python3 -m hwut.services.accept --force > /dev/null 2>&1 )
    echo "STIMULUS  stderr tolerated, stdout as accepted: hwut.diff"
    $DIFF tree/suite/TEST/test-noisy.sh --plain > out.txt 2> err.txt
    echo "          exit code : $?"
    said
    echo
    noisy "" 2
    python3 -m hwut.services.run --directory=tree --silent
    echo "STIMULUS  the tolerance withdrawn, stdout as accepted: hwut.run"
    python3 -m hwut.services.run --directory=tree --plain --no-colour --jobs=1 --deterministic \
        | grep -E '^(END|      :)' | sed 's/^/          /'
    echo "STIMULUS  hwut.diff"
    $DIFF tree/suite/TEST/test-noisy.sh --plain > out.txt 2> err.txt
    echo "          exit code : $?"
    said
    echo "STIMULUS  hwut.merge --console --all"
    python3 -m hwut.services.lib.accept.interactive tree/suite/TEST/test-noisy.sh \
            --console --all --plain < /dev/null > out.txt 2> err.txt
    echo "          exit code : $?"
    said
    echo
    noisy "" 13
    python3 -m hwut.services.run --directory=tree --silent
    echo "STIMULUS  thirteen lines on stderr: hwut.diff"
    $DIFF tree/suite/TEST/test-noisy.sh --plain > out.txt 2> err.txt
    echo "          exit code : $?"
    said
    echo
    echo "SUCCESS: a case that fails on stderr alone is said, never 'nothing differs'."
    ;;

stains)
    #  EVERY STAIN OF THE BOOK IS EXPOSED by the two faces that view a
    #  case (E-141). The repetition stain keeps a case from being run
    #  at all: equivalent, it is said in a 'STAIN:' line and the face
    #  exits 1; differing, it is said in a 'NOTE:' before the view.
    store_fixture
    stained() {         # <test> <choice or ''> -- convicted over 4 repeats
        python3 -c "
import sys
from hwut.engine.bookkeeper.api import Bookkeeper
Bookkeeper('tree/suite/TEST').note_stain(sys.argv[1], sys.argv[2] or None, 4, [True, False, True, False])" "$1" "$2"
    }
    said() { grep -E '^(STAIN|NOTE: test|no stdout|nothing)' err.txt | sed 's/^/          /'; }
    stained test-b.sh ""
    stained test-app.sh one
    echo "          the book: $(grep -c ';4 repeat;' tree/suite/TEST/GOOD/book.csv) row(s) hold '4 repeat'"
    echo "STIMULUS  an equivalent case, stained: hwut.diff"
    ( cd tree/suite/TEST && $DIFF test-b.sh --plain > ../../../out.txt 2> ../../../err.txt
      echo "          exit code : $?" )
    said
    echo "STIMULUS  the same: hwut.merge"
    ( cd tree/suite/TEST && python3 -m hwut.services.lib.accept.interactive test-b.sh \
            --console --all --plain < /dev/null > ../../../out.txt 2> ../../../err.txt
      echo "          exit code : $?" )
    said
    echo
    echo "STIMULUS  a differing case, stained: hwut.diff"
    ( cd tree/suite/TEST && $DIFF test-app.sh one --plain > ../../../out.txt 2> ../../../err.txt
      echo "          exit code : $?" )
    said
    echo "STIMULUS  the same: hwut.merge"
    ( cd tree/suite/TEST && python3 -m hwut.services.lib.accept.interactive test-app.sh one \
            --console --all --plain < /dev/null > ../../../out.txt 2> ../../../err.txt )
    said
    echo
    echo "STIMULUS  a differing case that is clean: hwut.diff"
    ( cd tree/suite/TEST && $DIFF test-app.sh two --plain > ../../../out.txt 2> ../../../err.txt
      echo "          exit code : $?" )
    echo "          STAIN or NOTE lines: $(grep -cE '^(STAIN|NOTE: test)' err.txt)"
    echo
    echo "SUCCESS: a stain is said by every face that views the case."
    ;;

*)
    echo "unknown choice: '$1'" >&2
    exit 1 ;;
esac

echo "<hwut-end>"
