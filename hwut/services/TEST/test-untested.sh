#! /bin/bash
# @hwut {
#     title:   "A TEST directory without a test says why; RESULTS always stands"
#     choices: ["conf-broken", "conf-broken-empty", "wallflowers", "empty",
#                "apps-survive", "mixed"]
# }
# ---------------------------------------------------------------------------
# A TEST DIRECTORY HOLDING NOT ONE TEST (2026-12-01, r-10j gap, book D-81).
# MEASURED before (f2c4c41c): '[FAIL] 0/0' or '[OK] 0/0', no word of the
# cause, and no RESULTS line where nothing was counted (exit 1 or 3).
# Built, the MINIMUM of the session prompt; whether such a directory counts
# FAIL or a state of its own, and whether wallflowers are listed, stay open.
#
# conf-broken       a file without a header beside an 'hwut.conf' that does
#                   not read: HINT 'test files are configured either by an
#                   @hwut header or by hwut.conf; hwut.conf does not read
#                   (E-190) => <its fault>'. The file still counts as a
#                   wallflower (open question).
# conf-broken-empty the same conf, no file at all: the same HINT.
# wallflowers       a readable conf, a file without a header: the
#                   DUBIOUSITY -- 'none of the 1 file(s) here is either'.
# empty             no file, no conf: the dubiousity, 0 files.
# apps-survive      the conf carries a fault AND an 'apps' entry for the
#                   file: the entry is read, the case fails by E-190 --
#                   no HINT, a test stands.
# mixed             three directories -- broken, empty, good: a HINT each
#                   for the first two; RESULTS '1 ok, 0 fail'; exit 1.
#
# A 'hwut.conf' THAT DOES NOT READ IS REFUSED BEFORE ANYTHING RUNS, exit 2
# (intend/80 o-9, ruled 2026-12-27, "a"; spec/63 D-68): 'conf-broken',
# 'conf-broken-empty', 'apps-survive' and 'mixed' end there -- no HINT, no
# case counted, the good directory of 'mixed' not run. MEASURED before
# (main 1fe08ac7): the HINT "hwut.conf does not read (E-190) => <fault>",
# the directory '[FAIL] 0/0'; 'apps-survive': "its configuration does not
# read", '0 ok, 1 fail'; 'mixed': the good directory ran, '1 ok, 0 fail';
# exit 1 each.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
export PYTHONPATH="$ROOT"
RUN="python3 -m hwut.services.run --jobs=1 --deterministic --no-colour --plain"
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/HWUT_ROOT"
printf 'hwut {\n    language-setup { bash { extensions: [".sh"], interpreter: "$( bash )" } }\n}\n' \
       | python3 -m hwut.support.test_writing.python.fixture_root "$WORK/HWUT_ROOT/setup.conf"

shown() {               # stdin -> stdout: no machine-chosen word
    sed "s|$WORK|\$WORK|g; s/[0-9]*\.[0-9]* \[sec\]/<t> [sec]/g; \
         s/, [0-9:]*$/, <t>/" | grep -v "^ *$"
}
headerless() {          # <dir>: a test file nobody configures
    printf '#! /bin/bash\necho x\n' > "$1/test-x.sh"; chmod +x "$1/test-x.sh"
}
broken_conf() {         # <dir>: a conf that does not read
    printf 'hwut {\n    caps { timeout_sek: 1 }\n}\n' > "$1/hwut.conf"
}
in_test() {             # <dir>: run there, the tail and the status
    (cd "$1" && $RUN 2>&1 | shown | sed -n -E '/^=====|^REFUSED/,$p'
     echo "STATUS: ${PIPESTATUS[0]}")
}

T="$WORK/TEST"; mkdir -p "$T"
case "$1" in
    conf-broken)        headerless "$T"; broken_conf "$T"; in_test "$T" ;;
    conf-broken-empty)  broken_conf "$T"; in_test "$T" ;;
    wallflowers)        headerless "$T"; printf 'hwut {\n}\n' > "$T/hwut.conf"
                        in_test "$T" ;;
    empty)              in_test "$T" ;;
    apps-survive)
        headerless "$T"
        printf 'hwut {\n    apps { "test-x.sh" { choices: ["a"] } }\n    caps { timeout_sek: 1 }\n}\n' \
               > "$T/hwut.conf"
        in_test "$T" ;;
    mixed)
        rmdir "$T"
        mkdir -p "$WORK/broken/TEST" "$WORK/empty/TEST" "$WORK/good/TEST/GOOD"
        headerless "$WORK/broken/TEST"; broken_conf "$WORK/broken/TEST"
        printf '#! /bin/bash\n# @hwut {\n# }\necho x\necho "<hwut-end>"\n' \
               > "$WORK/good/TEST/test-g.sh"
        chmod +x "$WORK/good/TEST/test-g.sh"
        printf 'x\n<hwut-end>\n' > "$WORK/good/TEST/GOOD/test-g.sh.txt"
        in_test "$WORK" ;;
esac
echo "<hwut-end>"
