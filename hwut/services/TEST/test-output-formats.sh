#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:    "Extra files by format: a run line and a book row per file"
#     requirements: ["services.run.file_lines"]
#     choices:  ["run", "report", "accept", "fail"]
# }
#
# ---------------------------------------------------------------------------
# The bank of formats through the faces (intend/52, ruled 2026-12-13; run
# O-64). A test writes 'result.json', 'data.csv' (keyed by its '#:' line)
# and 'x.bin' beside stdout:
#
# run     one line per extra file under its case, its comparator named; a
#         book row per file, '<choice>//<file>'; JSON keys reordered and a
#         number re-spelt pass, the CSV's rows reordered pass; then one
#         cell changed: the file's line fails, the case's AND fails, the
#         other files still judged.
# report  'hwut.report': the file rows under their case, the summary
#         counting cases; 'hwut.report.details' names the difference.
# accept  a candidate that does not parse in its format is refused.
# fail    '--fail' selects the CASE whose file row failed.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
export PYTHONPATH="$ROOT"
BIN="$ROOT/hwut/bin"
export PATH="$BIN:$PATH"
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/HWUT_ROOT" "$WORK/x/TEST"
echo 'hwut { }' | python3 -m hwut.support.test_writing.python.fixture_root "$WORK/HWUT_ROOT/setup.conf"
cd "$WORK/x/TEST"
shown() {
    sed -E "s|$WORK|\$WORK|g; s/[0-9]+\.[0-9]+ \[sec\]/<t> [sec]/g;
            s/ +\|\|[0-9]+$//; s/(by hwut\.[a-z]+), [0-9-]+ [0-9:]+/\1, <t>/"
}
page() {                # <json> <csv rows> <bin>
    cat > test-w.sh <<EOT
#! /bin/sh
# @hwut { title: "w", choices: ["a"], output: ["stdout", "result.json", "data.csv", "x.bin"] }
printf '%s' '$1' > result.json
printf '#: key=0\n$2' > data.csv
printf '$3' > x.bin
echo ok
echo "<hwut-end>"
EOT
    chmod +x test-w.sh
}
said() {                # <face> <args...>: its lines and its exit
    "$BIN/$1" "${@:2}" > "$WORK/said.txt" 2>&1 < /dev/null
    local status=$?
    echo "\$ $* [exit $status]" | shown
    shown < "$WORK/said.txt"
}
recorded() {
    page '{"a": 1.0, "b": [1, 2]}' '1,a\n2,b\n' 'z'
    "$BIN/hwut.play" test-w.sh a > /dev/null 2>&1
    "$BIN/hwut.accept" test-w.sh > /dev/null 2>&1
}

case "$1" in
    run)
        recorded
        page '{"b": [1, 2], "a": 1}' '2,b\n1,a\n' 'z'
        said hwut.run --plain | grep -E "^\\\$|END|^ +:|RESULTS"
        grep -v "^#" BOOK/book.csv
        cut -d';' -f1,2,4,8 BOOK/hwut-verdicts.csv  # the verdicts (B-35)
        page '{"b": [1, 2], "a": 1}' '2,c\n1,a\n' 'z'
        said hwut.run --plain | grep -E "^\\\$|END|^ +:|RESULTS"
        grep -v "^#" BOOK/book.csv
        cut -d';' -f1,2,4,8 BOOK/hwut-verdicts.csv ;;
    report)
        recorded
        page '{"b": [1, 2], "a": 1}' '2,c\n1,a\n' 'z'
        "$BIN/hwut.run" --plain > /dev/null 2>&1
        said hwut.report --plain | grep -E "^\\\$|test-w|//|\[(OK|FAIL)\]  |tests\)"
        said hwut.report.details test-w.sh a | grep -E "^\\\$|^(verdict|differs):"
        ;;
    accept)
        recorded
        page '{"a": 1,}' '1,a\n2,b\n' 'z'
        "$BIN/hwut.play" test-w.sh a > /dev/null 2>&1
        said hwut.accept --force test-w.sh a | grep -E "^\\\$|REFUSED|ACCEPTED" \
            | sed -E "s/does not parse -- .*/does not parse -- <the parser's words>/" ;;
    fail)
        recorded
        page '{"a": 1.0, "b": [1, 2]}' '1,a\n2,c\n' 'z'
        "$BIN/hwut.run" --plain > /dev/null 2>&1
        page '{"a": 1.0, "b": [1, 2]}' '1,a\n2,b\n' 'z'
        said hwut.run --plain --fail | grep -E "^\\\$|END|^ +:|RESULTS|EMPTY" ;;
esac
echo "<hwut-end>"
