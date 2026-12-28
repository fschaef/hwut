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
#         header-reports { requirements: ["services.report.unstood_one_law"] }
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
# header-known  the header of test-a1.sh does not parse, THE BOOK KNOWS
#               THE TEST (08:00: "a spec broken means, that a test app is
#               never accomplished, never built, not existing." "error of
#               configuration. if test existed before => all test runs
#               missing error."). The test is REFUSED by name -- no
#               failure --, what the book holds of it is said missing
#               ('no-app [FAIL]', "in book, no such test"), THE RUN GOES
#               ON (08:04) and ends with the configuration's exit, 2.
#               This takes back display D-63 / services E-181.
#               MEASURED before: 'spec [FAIL]', "@hwut header does not
#               parse" under HINTS, '3 ok, 1 fail', exit 1.
# header-new    the same of a test the book does not know: "if not only
#               configuration error" -- refused by name, every case
#               green, '4 ok, 0 fail, 1 refused', exit 2.
#               MEASURED before: 'spec [FAIL]', '4 ok, 1 fail', exit 1.
# header-abort  'header-known' under '--abort-on-first-fail' (08:04:
#               "except for may be given a '--pedantic' or '--fail-early'
#               option"): the error is known before anything runs, and
#               the run ends on it before anything does -- no case
#               starts, exit 2. MEASURED before: the option did not see
#               it; every other case ran, exit 1.
# header-reports  THE REPORTS ASK THE RUN'S FUNCTION, WITHOUT A SWITCH (spec/63
#               D-71, 2026-12-27; Frank-Rene, 21:53: "see whether similar
#               or same code is implemented twice! Why do they not rely
#               on the same mechanism?"). The tree of 'header-known' read
#               by 'hwut.report --fail', 'hwut.report.list --fail' and
#               'hwut.gate': the header 'spec', AND what the book holds
#               of the test said missing ('no-app', "in book, no such
#               test") as the run says it; the list names the file once;
#               the gate counts one case.
#               MEASURED before (main dbec2757): the reports said 'spec'
#               alone ('missing_f', "one fault, one failure"), the run
#               'no-app' beside it.
#               WHAT STILL DIFFERS, AND IS NOT BUILT (spec/63 o-22): the
#               run REFUSES the header and counts no failure for it; the
#               reports count 'spec [FAIL]'.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
export PYTHONPATH="$ROOT"
RUN="python3 -m hwut.services.run --no-colour --plain --deterministic --jobs=1"
PLAN="python3 -m hwut.services.plan"
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d)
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
    sed -i 's/choices: \["x", "y"\]/choices: ["x", "y"/' "$1"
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
    header-abort)
        break_header a/TEST/test-a1.sh
        ran "hwut.run --abort-on-first-fail" $RUN --abort-on-first-fail ;;
    header-reports)
        break_header a/TEST/test-a1.sh
        ran "hwut.report --fail"      python3 -m hwut.services.report --fail
        ran "hwut.report.list --fail" python3 -m hwut.services.lib.report.list --fail
        ran "hwut.gate"               python3 -m hwut.services.gate ;;
esac
echo "<hwut-end>"
