#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:    "the directory's scripts: helpers around each test run, all supervised"
#     requirements: ["services.script_helpers_supervised"]
#     choices {
#         around    { }
#         play      { requirements: ["services.script_helpers_supervised", "services.play.runs_handlers"] }
#         caps      { }
#         execute   { }
#         misplaced { }
#         string    { requirements: ["engine.orchestrator.run.handler_runs_its_commands"] }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# TODO B-17, ruled 2026-10-19: 'on_before_test' and 'on_after_test' run a
# script before and after EACH test run, as 'on_entry' and 'on_exit' do
# around the directory -- helpers, NO VERDICT; an end other than exit 0
# is said, a FRAME line and a NOTE. EVERY script of a directory runs under
# the procsitter -- the frame, the helpers, the targets of 'hwut.execute'
# -- with the caps 'script_caps { }' of 'hwut.conf' states, in the words
# of 'caps { }'.
#
# around     the order the four scripts run in, the run told by
#            'HWUT_TEST' and 'HWUT_CHOICE'; one 'on_after_test' exiting 1:
#            said, the verdicts untouched.
# play       'hwut.play' runs the same four around the one case it plays
#            (E-207), told alike, and says the NOTE in the run's words.
#            MEASURED 2026-10-28 before: play ran none of them.
# caps       'script_caps { timeout_sec: 1 }': an 'on_entry' sleeping 5
#            is ended by the supervisor, said 'ended: wall clock
#            exceeded'; the tests run.
# execute    'hwut.execute': a target within its caps runs and speaks; one
#            past them is ended by the supervisor, FAILED by name.
#            MEASURED 2026-10-19 before: targets ran unsupervised.
# string     intend/65 (ruled 2026-12-21), intend/59 N-2: a handler is a
#            CALL '$( )' or a list of them, started without a shell.
#            Read with the directory: one stating no '$( )', or a call
#            holding shell syntax, is a fault there -- nothing of the
#            directory runs. A '${NAME}' stated nowhere is known only
#            when it runs: refused then, said; the tests run.
#            MEASURED before (72e6eaf): every handler ran as 'bash -c';
#            (cbf42dcf) a handler without '$( )' ran nothing, said.
# misplaced  a helper named at a tree level, above the test directory: a
#            fault, a local matter.
#
# A 'hwut.conf' THAT DOES NOT READ IS REFUSED BEFORE ANYTHING RUNS, exit 2
# (intend/80 o-9, ruled 2026-12-27; spec/63 D-68), in 'string' and in
# 'misplaced'. MEASURED before (main 1fe08ac7): the ERROR lines, 'spec
# [FAIL]' for every case under the file, exit 1.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
export PYTHONPATH="$ROOT"
BIN="$ROOT/hwut/bin"
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/sub/TEST"
cd "$WORK"
mkdir -p HWUT_ROOT
printf 'hwut {\n    language-setup { bash { extensions: [".sh"], interpreter: "$( bash )" } }\n}\n' \
       | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf
printf '#! /bin/bash\n# @hwut { title: "a", choices: ["x", "y"] }\necho "$1"; echo "<hwut-end>"\n' \
       > sub/TEST/test-a.sh
printf '#!/bin/bash\necho hello from the target\n' > sub/TEST/hello.sh
printf '#!/bin/bash\nsleep 5\n'                     > sub/TEST/slow.sh
chmod +x sub/TEST/*.sh
(cd sub/TEST && "$BIN/hwut.play" --all --plain > /dev/null 2>&1; "$BIN/hwut.accept" --whole > /dev/null 2>&1)
rm -f sub/TEST/log.txt

shown() {
    sed -E "s/[0-9]+\.[0-9]+ \[sec\]/<t> [sec]/g; s/, [0-9:]+$/, <t>/"
}
RUN="$BIN/hwut.run --jobs=1 --deterministic --no-colour"
case "$1" in
    around|play)
        cat > sub/TEST/hwut.conf <<'E'
hwut {
    on_entry:       "$(sh -c 'echo entry >> log.txt')"
    on_before_test: "$(sh -c 'echo before $0 $1 >> log.txt' ${HWUT_TEST} ${HWUT_CHOICE})"
    on_after_test:  ["$(sh -c 'echo after $HWUT_TEST $HWUT_CHOICE >> log.txt')", "$(sh -c 'test $HWUT_CHOICE != y || { echo no y wanted >&2; false; }')"]
    on_exit:        "$(sh -c 'echo exit >> log.txt')"
}
E
        if [ "$1" = around ]; then
            $RUN 2>&1 | shown
        else
            (cd sub/TEST && "$BIN/hwut.play" test-a.sh y --plain 2>&1) \
                | grep -E "^(NOTE|RECORDED)" | shown
        fi
        echo "== log.txt"; cat sub/TEST/log.txt ;;
    caps)
        cat > sub/TEST/hwut.conf <<'E'
hwut {
    on_entry:    "$(sleep 5)"
    script_caps { toolbox { local { timeout_sec: 1 } } }
}
E
        $RUN 2>&1 | shown ;;
    execute)
        cat > sub/TEST/hwut.conf <<'E'
hwut {
    script_caps { toolbox { local { timeout_sec: 1 } } }
    target { hello: "$( bash hello.sh )", slow: "$( bash slow.sh )" }
}
E
        "$BIN/hwut.execute" hello 2>&1; echo "STATUS: $?"
        "$BIN/hwut.execute" slow 2>&1;  echo "STATUS: $?" ;;
    string)
        cat > sub/TEST/hwut.conf <<'E'
hwut {
    on_entry:       "echo entry >> log.txt"
    on_before_test: ["$(sh -c 'echo before >> log.txt')", "$(echo x | cat)"]
}
E
        echo "--- off the scheme: a fault of the directory, nothing runs"
        $RUN 2>&1 | shown
        [ -e sub/TEST/log.txt ] && echo "a handler ran" || echo "no handler ran"
        cat > sub/TEST/hwut.conf <<'E'
hwut {
    on_before_test: "$(sh -c 'echo before >> log.txt')"
    on_exit:        "$(echo ${HWUT_NO_SUCH_NAME})"
}
E
        echo "--- a name stated nowhere: refused when it runs; the tests run"
        $RUN 2>&1 | shown
        [ -e sub/TEST/log.txt ] && echo "a handler ran" || echo "no handler ran" ;;
    misplaced)
        printf 'hwut {\n    on_before_test: "$(true)"\n}\n' > sub/hwut.conf
        $RUN 2>&1 | grep -E "ERROR|VOCABULARY" | shown ;;
esac
echo "<hwut-end>"
