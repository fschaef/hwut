#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:    "The machine contract (intend/55): streams, structure, exits, no key"
#     requirements: ["services.machine.contract"]
#     choices:  ["streams", "structure", "words", "query-exit",
#                 "no-terminal", "about", "affected", "counts"]
# }
#
# ---------------------------------------------------------------------------
#
# The rules of intend/55, ruled 2026-12-15, one choice each. MEASURED on
# f21dbd6 before: 57 faces printed a refusal on stdout, 'hwut.run' its
# NOTE lines among the results (o-1); two faces answered as structure,
# with two spellings (o-2); 'category' was prose (o-3); a time stood
# among the verdict fields (o-4); nothing described the contract (o-5);
# 'hwut.report' and 'hwut.diff' exited 1 over a failure they reported
# (o-6); 'hwut.remove' and 'hwut.rename' read stdin without a terminal
# (o-7).
#
# streams      a refusal and the NOTE lines on stderr; stdout holds the
#              answer alone (o-1)
# structure    every face of the contract answers '--format json' with
#              "format": 1, "face", "hwut"; the run's cases (o-2).
#              'hwut.affected' reads a coverage tree: see 'affected'.
# words        "category" a word, its prose in "text"; the report's time
#              under "volatile" (o-3, o-4)
# query-exit   report and diff exit 0 over a failure; the run exits 1
#              (o-6)
# no-terminal  remove, rename, diff, merge refuse at once without a
#              terminal, naming the way that does not ask (o-7)
# about        'hwut.about --format json': the faces, the exits, the
#              words, the streams (o-5)
# affected     'hwut.affected --format json' after a real 'hwut.cov.run':
#              the runs as one document, the note on stderr; a change
#              nobody executed answers "runs": [] and exits 3; a refusal
#              leaves stdout empty (o-1, o-2). Added 2026-12-15: the face
#              answered as structure and no page showed it.
# counts       the run's structure says the three numbers of its closing
#              line (R5; a result is ok, fail or untested, 2026-12-28): a
#              run that '--abort-on-first-fail' ended before two of its
#              three cases. MEASURED before: the text "2 untested", the
#              structure "untested_n": 0 -- it counted its rows, and a case
#              that never began has none.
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
page() {                # <file> <header> <case body>
    printf '#! /bin/sh\n# @hwut { %s }\ncase "$1" in\n%s\nesac\necho "<hwut-end>"\n' \
           "$2" "$3" > "$1"
    chmod +x "$1"
}
streams() {             # <face> <args...>: its exit, stdout and stderr apart
    "$BIN/$1" "${@:2}" > "$WORK/out.txt" 2> "$WORK/err.txt" < /dev/null
    local status=$?
    echo "\$ $* [exit $status]"
    #  THE FIRST LINES BY awk: 'head -0' is refused by the head of macOS and
    #  BSD ("illegal line count -- 0", measured 2027-01-01).
    sed 's/^/  out| /' "$WORK/out.txt" | awk -v n="${LINE_N:-6}" 'NR <= n'
    sed 's/^/  err| /' "$WORK/err.txt" | awk -v n="${LINE_N:-6}" 'NR <= n'
}
fields() {              # python expression over 'd', the JSON on stdin
    python3 -c "import json,sys; d=json.load(sys.stdin); print($1)"
}
red_tree() {            # one test, two choices, 'b' failing
    page test-a.sh 'title: "a", choices: ["a", "b"]' 'a) echo a;; b) cat b.txt;;'
    echo b > b.txt
    "$BIN/hwut.play" --all test-a.sh > /dev/null 2>&1
    "$BIN/hwut.accept" test-a.sh > /dev/null 2>&1
    echo B > b.txt
    "$BIN/hwut.run" --plain > /dev/null 2>&1
}

case "$1" in
    streams)
        red_tree
        streams hwut.play --no-such-word
        LINE_N=2 streams hwut.diff --no-such-word
        streams hwut.report --format xml
        "$BIN/hwut.run" --plain > "$WORK/out.txt" 2> "$WORK/err.txt"
        echo "\$ hwut.run --plain: NOTE lines on stdout $(grep -c '^NOTE' "$WORK/out.txt"), on stderr $(grep -c '^NOTE' "$WORK/err.txt")" ;;
    structure)
        red_tree
        for face in "hwut.run" "hwut.report" "hwut.report.list" \
                    "hwut.diff" "hwut.report.details test-a.sh b" \
                    "hwut.requirements.report" "hwut.about" \
                    "hwut.accept.propose -o $WORK/p.txt"; do
            $BIN/$face --format json < /dev/null 2> /dev/null \
            | fields "'%-22s format=%s face=%s' % ('${face%% *}', d['format'], d['face'])"
        done
        #  ITS OWN WORD, the same envelope (spec/88 3.9).
        "$BIN/hwut.plan" --tree=json 2> /dev/null \
        | fields "'%-22s format=%s face=%s' % ('hwut.plan', d['format'], d['face'])"
        "$BIN/hwut.run" --format json 2> /dev/null \
        | fields "'\n'.join('%s %s %s %s' % (c['name'], c['verdict'], c['reason'], c['category']) for c in d['case_list'])"
        streams hwut.requirements.report --json=x.json ;;
    words)
        red_tree
        "$BIN/hwut.report" --format json \
        | fields "'\n'.join('%s: category=%s text=%s volatile=%s' % (c['name'], c['category'], c['text'], sorted(c['volatile'])) for r in d['directory_list'] for c in r['case_list'])" ;;
    query-exit)
        red_tree
        LINE_N=0 streams hwut.report
        LINE_N=0 streams hwut.diff --all --plain
        LINE_N=0 streams hwut.run --plain ;;
    no-terminal)
        red_tree
        page test-c.sh 'title: "c", choices: ["c"]' 'c) cat b.txt;;'
        "$BIN/hwut.play" test-c.sh > /dev/null 2>&1
        echo c > b.txt; "$BIN/hwut.accept" test-c.sh > /dev/null 2>&1
        echo C > b.txt; "$BIN/hwut.run" --plain > /dev/null 2>&1
        LINE_N=2 streams hwut.diff --plain
        LINE_N=1 streams hwut.merge test-a.sh b
        streams hwut.remove test-a.sh b | grep -E "^\\\$|REFUSED"
        streams hwut.rename test-a.sh -to test-z.sh | grep -E "^\\\$|REFUSED" ;;
    about)
        "$BIN/hwut.about" --format json \
        | fields "'\n'.join(['format %s face %s' % (d['format'], d['face']),
                             'streams %s' % d['streams'],
                             'exits ' + ' '.join('%s=%s' % (e['status'], e['name']) for e in d['exits']),
                             'talk ' + ' '.join(d['talk_words']),
                             'categories ' + ' '.join(d['categories']),
                             'asks ' + ' '.join(sorted(f['name'] for f in d['faces'] if f['asks'])),
                             'json ' + ' '.join(sorted(f['name'] for f in d['faces'] if f['format_json'])),
                             'reasons %s, faces %s' % ('exit-status' in d['reasons'], 'hwut.run' in [f['name'] for f in d['faces']])])" ;;
    counts)
        page test-c.sh 'title: "c", choices: ["a", "b", "c"]' 'a) cat a.txt;; *) echo $1;;'
        echo a > a.txt
        "$BIN/hwut.play" --all test-c.sh > /dev/null 2>&1
        "$BIN/hwut.accept" test-c.sh > /dev/null 2>&1
        echo A > a.txt
        ended="--abort-on-first-fail --deterministic --jobs=1"
        "$BIN/hwut.run" --plain $ended 2> /dev/null | grep '^RESULTS' \
        | sed -E 's/, [0-9.]+ \[sec\].*//'
        "$BIN/hwut.run" --format json $ended 2> /dev/null \
        | fields "'pass_n=%s fail_n=%s untested_n=%s; rows: %s' % (d['pass_n'], d['fail_n'], d['untested_n'], ', '.join('%s %s' % (c['name'], c['verdict']) for c in d['case_list']))" ;;
    affected)
        python3 -m hwut.support.test_writing.python.fixture_root \
                "$WORK/HWUT_ROOT/setup.conf" < "$BIN/../HWUT_ROOT/setup.conf"
        cp "$BIN/../HWUT_ROOT/toolbox.conf" "$WORK/HWUT_ROOT/"
        printf '%s\n' '#! /usr/bin/env python3' '# @hwut { title: "m", choices { first { }, second { } } }' \
               'import sys' 'def one():' '    print("one")' 'def two():' '    print("two")' \
               'one() if sys.argv[1] == "first" else two()' 'print("<hwut-end>")' > test-m.py
        chmod +x test-m.py
        "$BIN/hwut.play" --all test-m.py --plain > /dev/null 2>&1
        "$BIN/hwut.accept" --force test-m.py > /dev/null 2>&1
        "$BIN/hwut.cov.run" --dont-ask --plain --jobs=1 > /dev/null 2>&1
        change() { printf -- '--- a/test-m.py\n+++ b/test-m.py\n@@ -%s,1 +%s,1 @@\n-x\n+y\n' "$1" "$1"; }
        asked() {       # <line>: the document's fields, the exit, the talk
            change "$1" | "$BIN/hwut.affected" --format json > "$WORK/out.txt" 2> "$WORK/err.txt"
            echo "exit $?; stderr $(grep -c '' "$WORK/err.txt") line(s), NOTE on stdout $(grep -c 'NOTE' "$WORK/out.txt")"
            fields "'format=%s face=%s runs=%s' % (d['format'], d['face'], d['runs'])" < "$WORK/out.txt"
        }
        echo "--- a change in 'one'"
        asked "$(grep -n 'print("one")' test-m.py | cut -d: -f1)"
        echo "--- a change in a line nobody executes"
        asked 2
        echo "--- a directory that holds no coverage"
        mkdir empty
        change 2 | "$BIN/hwut.affected" --format json --cov-dir empty > "$WORK/out.txt" 2> "$WORK/err.txt"
        echo "exit $?; stdout $(grep -c '' "$WORK/out.txt") line(s)"
        sed 's/^/  err| /' "$WORK/err.txt" ;;
esac
echo "<hwut-end>"
