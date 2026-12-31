#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:    "hwut.run: an error of the configuration is no failure of a test"
#     choices {
#         conf          { requirements: ["services.run.configuration_unread_refused"] }
#         root-conf     { requirements: ["services.run.configuration_unread_refused"] }
#         header-known  { requirements: ["services.run.header_unread_is_configuration"] }
#         header-new    { requirements: ["services.run.header_unread_is_configuration"] }
#         header-abort  { requirements: ["services.run.header_unread_is_configuration"] }
#         header-open-new   { requirements: ["services.run.header_unread_is_configuration"] }
#         header-open-known { requirements: ["services.run.header_unread_is_configuration"] }
#         header-excluded   { requirements: ["services.run.header_unread_is_configuration"] }
#         name-not-utf8     { requirements: ["services.run.header_unread_is_configuration"] }
#         no-test           { requirements: ["services.run.header_unread_is_configuration"] }
#         unknown-extension { requirements: ["services.run.header_unread_is_configuration"] }
#         header-reports { requirements: ["services.report.unstood_one_law"] }
#         conf-reports  { requirements: ["services.report.unstood_one_law"] }
#         header-new-reports { requirements: ["services.report.unstood_one_law"] }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# THE CLASS 'configuration' OF intend/80 (o-9, ruled 2026-12-27; spec/63
# D-68). Two directories, 'a/TEST' (test-a1.sh with the choices x and y,
# test-a2.sh) and 'b/TEST' (test-b1.sh), every case green and booked. Then
# one file is broken.
#
# conf          'a/TEST/hwut.conf' does not read ("a", 07:35: "REFUSED
#               before anything runs, exit 2, the file and line named").
#               'hwut.run' and 'hwut.plan': REFUSED, each fault with its
#               file as from where hwut is called, exit 2; NOTHING RUNS, 'b/TEST'
#               neither -- its verdict line is the one of before.
#               MEASURED before (main 1fe08ac7): 'hwut.run' said the
#               faults, 'spec [FAIL]' for each case under the file,
#               'b/TEST' ran, '1 ok, 3 fail', exit 1; 'hwut.plan' said
#               the faults, planned 'b/TEST', exit 0.
# root-conf     'HWUT_ROOT/setup.conf' does not read. 'hwut.plan':
#               REFUSED, exit 2. MEASURED before: the fault three times,
#               "RUN PLAN: 0 task(s)", exit 0. ('hwut.run' refused it
#               before, by the reading of the revision; unchanged.)
# A RESULT IS OK, FAIL OR UNTESTED (ruled 2026-12-28, 10:01; spec/63 D-81):
# what 'BOOK/book.csv' holds under a file that does not read is UNTESTED,
# with the why (10:08: "So UNTESTED, if a book entry already exists. if
# not, play and accept cannot operate.").
#
# header-known  the header of test-a1.sh does not parse, 'BOOK/book.csv'
#               HOLDS ITS CASES x and y. The fault with file and line; x
#               and y UNTESTED -- '2 ok, 0 fail, 2 untested', nothing
#               failed, nothing booked, the directory '[OK] 1/1' --, one
#               NOTE after RESULTS; THE RUN GOES ON (2026-12-27, 08:04) and
#               ends with the configuration's exit, 2.
#               MEASURED before (main 0c6bb8b7): 'DONE test-a1.sh
#               [REFUSED]', 'SKIP test-a1.sh no-app [FAIL]', the directory
#               '[FAIL] 1/2', the block 'REFUSED -- not run', '2 ok, 1
#               fail, 1 refused', exit 2.
# header-new    the same of a test that 'BOOK/book.csv' does not hold: ONE
#               TEST RUN WITHOUT A CHOICE, UNTESTED (ruled 19:26: "the
#               hindering is that we cannot claim a choice, so we note the
#               test run as without choice."; spec/63 D-84) -- the fault,
#               the NOTE, '4 ok, 0 fail, 1 untested', exit 2.
#               MEASURED before (main 0c6bb8b7): '[REFUSED]', '4 ok, 0
#               fail, 1 refused', exit 2.
# header-open-new    a NEW test whose '@hwut {' is never closed (the list of
#               errors, D-118; ruled 2026-12-28, 19:36: "it will block"): a
#               file that opens '@hwut {' is written as a test, whether or
#               not its brace closes. As 'header-new': the fault with file
#               and line, ONE TEST RUN UNTESTED, exit 2; the gate NO-GO.
#               MEASURED before (main 62441451): no line of it at all, '4
#               ok, 0 fail', exit 0, and the gate GO.
# header-open-known  the same of test-a1.sh, which 'BOOK/book.csv' holds:
#               as 'header-known', x and y UNTESTED.
#               MEASURED before (main 62441451): 'SKIP test-a1.sh x ...
#               no-app [FAIL]', twice.
# header-excluded  A FILE LEFT OUT IS NOT ASKED FOR (the list of errors,
#               D-136): 'header-new' and 'header-known' under '--exclude
#               <file>' -- no ERROR of the file, no result, not counted;
#               the exit is the rest's, 0.
#               MEASURED before (main 62441451): the file's ERROR, '1
#               untested' (new) and '2 untested' (known), exit 2, as
#               without the option.
# name-not-utf8  A FILE NAME THAT IS NOT UTF-8 (D-135; 'sh ./x.exe' run on a
#               compiled program leaves one): the file is a wallflower,
#               listed with its bytes escaped; the verdicts stand, exit 0.
#               MEASURED before (main 62441451): 'UnicodeEncodeError' after
#               RESULTS, a traceback, exit 1.
# no-test       A TEST DIRECTORY WITHOUT A TEST, AND NO WISH (D-108): the HINT
#               'TEST directories without a test' says it; nothing is said
#               of a wish, for none was stated.
#               MEASURED before (main 62441451): 'NOTE the selection is
#               empty: no test case answers the wish' above it.
# unknown-extension  A FILE NO LANGUAGE NAMES, ITS HEADER SOUND (D-133): the
#               ERROR line says the cause and its three remedies; the NOTE
#               after RESULTS says 'not taken as a test'.
#               MEASURED before (main 62441451): 'header not read (ERROR
#               above)', and the header reads.
# header-abort  'header-known' under '--abort-on-first-fail' (2026-12-27,
#               08:04): the error is known before anything runs, and the
#               run ends on it before anything does -- no case starts,
#               all four untested, exit 2.
#               MEASURED before: '0 ok, 1 fail, 2 untested, 1 refused'.
# header-reports  THE REPORTS ASK THE RUN'S FUNCTION, WITHOUT A SWITCH
#               (spec/63 D-71, 2026-12-27, 21:53: "see whether similar or
#               same code is implemented twice!"). The tree of
#               'header-known' read by 'hwut.report', 'hwut.report.list'
#               and 'hwut.gate': x and y 'spec [UNTESTED]', the why under
#               HINTS and on the gate's line; '--fail' names none of them,
#               '--untested' both; the gate: no-go, 'untested: 2', exit 4.
#               MEASURED before (main 0c6bb8b7): 'spec [FAIL]' and 'no-app
#               [FAIL]', '2 ok, 2 fail'; the gate 'failed: 1', exit 1.
# conf-reports  the tree of 'conf' read by the same three (14:07: "a case
#               with a verdict on R whose file does not read now is
#               'UNTESTED' with the why"): the three cases that 'a/TEST/
#               BOOK/book.csv' holds are 'spec [UNTESTED]', "its
#               configuration does not read"; 'b/TEST' as it is booked;
#               the gate: no-go, 'untested: 3', exit 4.
#               MEASURED before: 'spec [FAIL]' three times, '1 ok, 3
#               fail'; the gate 'failed: 3', exit 1.
# header-new-reports  the tree of 'header-new' read by the three reports:
#               'test-new.sh', one row without a choice, 'spec [UNTESTED]';
#               '--untested' names the file; the gate: no-go, 'untested:
#               1', exit 4. THEN THE HEADER IS MENDED: the list names its
#               choices x and y, the row without a choice is gone --
#               nothing was booked under it.
#               MEASURED before (main 0c6bb8b7): 'spec [FAIL]'; the gate
#               'failed: 1', exit 1.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
export PYTHONPATH="$ROOT"
RUN="python3 -m hwut.services.run --no-colour --plain --deterministic --jobs=1"
PLAN="python3 -m hwut.services.plan"
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/HWUT_ROOT" "$WORK/a/TEST" "$WORK/b/TEST"
cd "$WORK"

printf 'hwut {\n    language-setup { bash { extensions: [".sh"], interpreter: "$( bash )" } }\n}\n' \
    | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf
printf './a/TEST\n./b/TEST\n' > HWUT_ROOT/directories.txt
page() {                # <file> <header's keys> <what it prints>
    printf '#! /bin/bash\n# @hwut { %s }\necho "%s $1"\necho "<hwut-end>"\n' "$2" "$3" > "$1"
    chmod +x "$1"
}
page a/TEST/test-a1.sh 'title: "one", choices: ["x", "y"]' one
page a/TEST/test-a2.sh 'title: "two"'                      two
page b/TEST/test-b1.sh 'title: "three"'                    three
for d in a b; do
    ( cd $d/TEST
      python3 -m hwut.services.lib.run.play --all --plain > /dev/null 2>&1
      python3 -m hwut.services.accept --whole            > /dev/null 2>&1 )
done
$RUN > /dev/null 2>&1

shown() {               # stdin -> stdout: no machine-chosen word
    python3 -m hwut.auxiliary.shown_path '$WORK' "$WORK" \
    | sed "s|$WORK|\$WORK|g; s/[0-9]*\.[0-9]* \[sec\]/<t> [sec]/g; s/, [0-9:]*$/, <t>/; s/ *||[0-9]*$//; s/[0-9]*y[0-9]*m[0-9]*d [0-9]*h[0-9]*$/<when>/" \
    | grep -v "wallflower\|hwut.sanitize\|^NOTE: verdicts for"
}
ran() {                 # <face> ...: what it says, and its exit
    echo "\$ $1"; shift
    "$@" 2>&1 | shown; echo "[exit ${PIPESTATUS[0]}]"
}
times_of() {            # the instant in the verdict line of b/TEST's case
    cut -d';' -f9 b/TEST/BOOK/hwut-verdicts.csv | tail -1
}
break_header() {        # <file>: its list of choices loses the ']'
    sed -i.bak 's/choices: \["x", "y"\]/choices: ["x", "y"/' "$1" && rm -f "$1".bak
}

open_header() {         # <file>: its '@hwut {' loses the closing brace
    sed -i.bak '2s/ }$//' "$1" && rm -f "$1".bak
}

reports() {             # what the three reports say of the tree as it stands
    ran "hwut.report"                 python3 -m hwut.services.report
    ran "hwut.report.list --fail"     python3 -m hwut.services.lib.report.list --fail
    ran "hwut.report.list --untested" python3 -m hwut.services.lib.report.list --untested
    ran "hwut.gate"                   python3 -m hwut.services.gate
}

case "$1" in
    conf)
        printf 'hwut {\n    nonsense_key: 5\n' > a/TEST/hwut.conf
        BEFORE=$(times_of)
        ran "hwut.run"  $RUN
        ran "hwut.plan" $PLAN
        [ "$BEFORE" = "$(times_of)" ] && echo "b/TEST: its verdict line is the one of before" ;;
    root-conf)
        printf 'hwut {\n    language-setup { bash { extensions: [".sh"]\n' > HWUT_ROOT/setup.conf
        ran "hwut.plan" $PLAN ;;
    header-known)
        break_header a/TEST/test-a1.sh
        ran "hwut.run" $RUN ;;
    header-new)
        page a/TEST/test-new.sh 'title: "new", choices: ["x", "y"]' new
        break_header a/TEST/test-new.sh
        ran "hwut.run" $RUN ;;
    header-open-new)
        page a/TEST/test-new.sh 'title: "new"' new
        open_header a/TEST/test-new.sh
        ran "hwut.run"  $RUN
        ran "hwut.gate" python3 -m hwut.services.gate ;;
    header-open-known)
        open_header a/TEST/test-a1.sh
        ran "hwut.run"  $RUN
        ran "hwut.gate" python3 -m hwut.services.gate ;;
    header-excluded)
        page a/TEST/test-new.sh 'title: "new", choices: ["x", "y"]' new
        break_header a/TEST/test-new.sh
        ran "hwut.run --exclude test-new.sh" $RUN --exclude test-new.sh
        rm a/TEST/test-new.sh
        break_header a/TEST/test-a1.sh
        ran "hwut.run --exclude test-a1.sh" $RUN --exclude test-a1.sh ;;
    name-not-utf8)
        touch "a/TEST/$(printf '\001\240')"
        ran "hwut.run" $RUN
        echo "the list of wallflowers in a/TEST:"
        grep -v "^#" a/TEST/TMP/wallflowers.txt | sed 's/^/    /' ;;
    no-test)
        mkdir -p c/TEST; printf './c/TEST\n' >> HWUT_ROOT/directories.txt
        (cd c/TEST && ran "hwut.run" $RUN) ;;
    unknown-extension)
        printf '# @hwut { title: "an unknown extension" }\necho x\n' > a/TEST/c.xyz
        ran "hwut.run" $RUN | grep -v "^START\|^END\|^DIR" ;;
    header-abort)
        break_header a/TEST/test-a1.sh
        ran "hwut.run --abort-on-first-fail" $RUN --abort-on-first-fail ;;
    header-reports)
        break_header a/TEST/test-a1.sh
        reports ;;
    header-new-reports)
        page a/TEST/test-new.sh 'title: "new", choices: ["x", "y"]' new
        break_header a/TEST/test-new.sh
        reports
        sed -i.bak 's/choices: \["x", "y" }/choices: ["x", "y"] }/' a/TEST/test-new.sh && rm -f a/TEST/test-new.sh.bak
        echo "--- the header mended"
        ran "hwut.report.list" python3 -m hwut.services.lib.report.list ;;
    conf-reports)
        printf 'hwut {\n    nonsense_key: 5\n' > a/TEST/hwut.conf
        reports ;;
esac
echo "<hwut-end>"
