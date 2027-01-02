#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:    "The book writers' report of 2026-12-06/08: the small fixes (B-8 to B-41, F-13, F-14)"
#     requirements: ["services.book.defects_round_5"]
#     choices:  ["accept-clean", "accept-again", "eq-pattern",
#                 "output-missing", "signal", "exclude-typo", "pype-door",
#                 "ask-eof", "label-words", "orphan", "good-latin1",
#                 "cov-faces", "since-date", "busy-pid",
#                 "living-chdir", "blank-name", "control-shown",
#                 "exit-status", "exact-text", "orphan-lock",
#                 "invisible-shown"]
# }
#
# ---------------------------------------------------------------------------
#
# The book writers' BUGS-AND-REQUESTS of 2026-12-06 (rounds 1 to 7),
# measured on b1a59b7 + bundle 50, one choice per item fixed (services
# RATIONALE E-243):
#
# accept-clean    B-10: 'hwut.accept <test>' blesses the clean choices and
#                 refuses only the one whose stderr spoke, exit 1.
#                 MEASURED before: REFUSED, nothing blessed.
# accept-again    B-11: accepting a recording that already is the
#                 nominal says 'already GOOD', exit 0. MEASURED before:
#                 'merge required', exit 1.
# eq-pattern      B-30: an 'eq_pattern' that is no regular expression is
#                 refused where the header is read, with its position --
#                 play and run alike. MEASURED before: a traceback in
#                 'hwut.play --all'; the other choice never recorded.
#                 A HEADER THAT DOES NOT READ IS AN ERROR OF THE
#                 CONFIGURATION (intend/80 o-9, ruled 2026-12-27; spec/63
#                 D-68), here, in 'blank-name' and in 'exit-status': the
#                 run refuses the test by name, '[REFUSED]', and ends 2.
#                 MEASURED before (main 1fe08ac7): 'spec [FAIL]', exit 1.
#                 NO '[REFUSED]' ROW ANY MORE (ruled 2026-12-28; spec/63
#                 D-81, D-84): the file is one test run without a choice,
#                 untested -- the fault, one NOTE after RESULTS, exit 2.
# output-missing  B-35: a file of 'output' the test did not write is
#                 named. MEASURED before: "the run did not complete".
# signal          B-24: a death by signal is named, in the call's line
#                 and in NOT RECORDED. MEASURED before: 'exit -11' and
#                 "empty, or cut short".
# exclude-typo    B-22: a name mistyped is said: '--exclude-toolbox <typo>' is
#                 refused (intend/85 S-14; a NOTE before), '--exclude-host
#                 <typo>' takes nothing out, a NOTE. MEASURED before: not a
#                 word.
# pype-door       B-27: 'hwut.pype' names a script that does not stand;
#                 stdin reads as a file argument does, '\r\n' a line end.
#                 MEASURED before: the usage alone; 'x\r'.
# ask-eof         B-25: 'hwut.rename' and 'hwut.remove' whose question
#                 meets the end of the input refuse, naming
#                 '--dont-ask', exit 2. MEASURED before: 'nothing was
#                 renamed', exit 0.
# label-words     F-14: a lower-case 'not' is said to be read as a label,
#                 the operators named; a label is ASCII letters.
# orphan          B-28: a run of one test says another test's orphan
#                 book row as a NOTE and does not count it; the run of
#                 its own test counts it. MEASURED before: '1 fail'.
# good-latin1     B-20: a stdout GOOD that is not UTF-8 fails its case by
#                 name -- file, line, column, byte -- and the others run.
#                 MEASURED before (b1a59b7): a raw UnicodeDecodeError;
#                 with bundle 50: '[FAIL]' without a word.
# cov-faces       B-8, B-9: the converters take '--cov-dir'; 'to_humans'
#                 names a missing file and a file that is no record.
#                 MEASURED before: "unknown option '--cov-dir'";
#                 "[Errno 2] ..."; a zlib error.
# since-date      F-13: '--since' takes a date, '2026-12-01'; a date that
#                 is none is refused with the vocabulary.
# busy-pid        B-15: a directory held by a live run names its pid.
#                 MEASURED before: "held by a live process".
#                 (SIGTERM ends the tests within the launcher's forward
#                 delay -- measured on b1a59b7 + bundle 50, not B-15's.)
# living-chdir    B-45: a living application (Python, 'interactive =
#                 true') in a directory with a SPACE; its choice 'chdir'
#                 moves to '/', and the choice after it still answers --
#                 the sinks are absolute, a blank escaped on the wire
#                 (ruled 2026-12-13, run O-63). MEASURED before:
#                 'no-session [FAIL]' for the choice after it.
# blank-name      B-44 (ruled 2026-12-13): a test name with a blank is
#                 refused where the directory is read. MEASURED before:
#                 accepted, and 'hwut.play test-a b.sh' read 'b.sh' as
#                 the choice.
# control-shown   B-53 (ruled 2026-12-13): a control character is SHOWN
#                 as '␛u001b' (intend/62, run O-72; was '((\x1b))') by
#                 play, diff and details, never obeyed;
#                 the GOOD keeps it. MEASURED before: the reader's title
#                 set, the bell rung, the colours taken.
# exit-status     F-11 (a) (ruled 2026-12-13): a status after
#                 '<hwut-end>' the test does not mean fails 'exit-status';
#                 'exit: 3', 'exit: "any"' say it is meant; a number
#                 outside 0..255 is refused (none inside is reserved,
#                 intend/56). MEASURED before: '[OK]' for exit 1 and 3.
# exact-text      B-14 (ruled 2026-12-08): '((=01234))' is compared
#                 character by character on both sides; a bare number
#                 still compares by value. MEASURED before: 'zip 01234'
#                 equal to 'zip 1234'.
# orphan-lock     B-15 (b) (ruled 2026-12-13): a run killed by SIGKILL
#                 leaves its test running; the next run refuses, naming
#                 the orphan's pid, and runs once it is gone -- nothing
#                 killed by hwut. MEASURED before: the next run started
#                 beside the orphan, both writing one directory.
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
    python3 -m hwut.auxiliary.shown_path '$WORK' "$WORK" | sed -E "s|$WORK|\$WORK|g; s/[0-9]+\.[0-9]+ \[sec\]/<t> [sec]/g;
            s/ +\|\|[0-9]+$//; s/wall [0-9.]+s/wall <t>/;
            s/(by hwut\.[a-z]+), [0-9-]+ [0-9:]+/\1, <t>/;
            s/pid [0-9]+/pid <n>/; s/, [0-9:]+$/, <t>/;
            s/record ends in '.cover' \(.*\)$/record ends in '.cover' (<the decoder's words>)/"
    #  The decoder's words are zlib's, which differ between versions.
}
page() {                # <file> <header> <case body>
    printf '#! /bin/sh\n# @hwut { %s }\ncase "$1" in\n%s\nesac\necho "<hwut-end>"\n' \
           "$2" "$3" > "$1"
    chmod +x "$1"
}
pid_do() {              # kill|terminate|alive <pid>: a pid the system knows
    #  Git's bash on Windows signals its own pids only (intend/59 N-29):
    #  there Python acts; elsewhere the shell, as it always did.
    if [ ! -r /proc/$$/winpid ]; then
        case "$1" in
        kill)      kill -9 "$2" 2> /dev/null ;;
        terminate) kill "$2" ;;
        alive)     kill -0 "$2" 2> /dev/null ;;
        esac
        return
    fi
    python3 -c "
import sys, psutil
try:
    process = psutil.Process(int(sys.argv[2]))
    if sys.argv[1] == 'alive': sys.exit(0 if process.is_running() else 1)
    getattr(process, sys.argv[1])()
except psutil.NoSuchProcess:
    sys.exit(1)" "$1" "$2"
}

said() {                # <face> <args...>: its lines and its exit
    "$BIN/$1" "${@:2}" > "$WORK/said.txt" 2>&1 < /dev/null
    local status=$?
    echo "\$ $* [exit $status]" | shown
    shown < "$WORK/said.txt"
}

case "$1" in
    accept-clean)
        page test-s.sh 'title: "s", choices: ["a", "b"]' \
             'a) echo a;; b) echo b; echo err >&2;;'
        "$BIN/hwut.play" --all test-s.sh > /dev/null 2>&1
        said hwut.accept test-s.sh | grep -E "^\\\$|REFUSED|^    (test|blessed)|ACCEPTED"
        ls GOOD | grep -v book.csv ;;
    accept-again)
        page test-s.sh 'title: "s", choices: ["a"]' 'a) echo a;;'
        "$BIN/hwut.play" --all test-s.sh > /dev/null 2>&1
        "$BIN/hwut.accept" test-s.sh > /dev/null 2>&1
        said hwut.accept test-s.sh a | grep -E "^\\\$|ACCEPTED|^    " ;;
    eq-pattern)
        page test-p.sh 'title: "p", choices { a { tolerance { eq_pattern: ["("] } }, b { } }' \
             'a) echo a;; b) echo b;;'
        said hwut.play --all test-p.sh --plain | grep -E "^\\\$|FAULT|NOT PLAYED|Trace"
        said hwut.run --plain | grep -E "^\\\$|ERROR|REFUSED\]" ;;
    output-missing)
        page test-o.sh 'title: "o", output: ["stdout", "missing.log"]' '*) echo o;;'
        said hwut.play test-o.sh --plain | grep -E "^\\\$|RECORDED" ;;
    signal)
        page test-g.sh 'title: "g"' '*) echo before; kill -SEGV $$;;'
        said hwut.play test-g.sh --plain | grep -E "^\\\$|call\[0\]|RECORDED" ;;
    exclude-typo)
        page test-a.sh 'title: "a"' '*) echo a;;'
        said hwut.run --plain --exclude-toolbox nosuch | grep -E "^\\\$|NOTE|REFUSED"
        said hwut.run --plain --exclude-host nosuch | grep -E "^\\\$|NOTE|REFUSED" ;;
    pype-door)
        printf 'on: <else> => { print(repr(pype.line())) }\non: <eof> => ignore;\n' > r.pype
        printf 'x\r\ny\n' > in.txt
        "$BIN/hwut.pype" nope.pype < in.txt > "$WORK/said.txt" 2>&1
        echo "\$ hwut.pype nope.pype [exit $?]"; head -1 "$WORK/said.txt"
        echo "\$ hwut.pype r.pype < in.txt"
        "$BIN/hwut.pype" r.pype < in.txt ;;
    ask-eof)
        page test-e.sh 'title: "e"' '*) echo e;;'
        "$BIN/hwut.play" test-e.sh > /dev/null 2>&1
        "$BIN/hwut.accept" test-e.sh > /dev/null 2>&1
        said hwut.rename test-e.sh -to test-f.sh | grep -E "^\\\$|REFUSED|NOTE"
        said hwut.remove test-e.sh | grep -E "^\\\$|REFUSED|NOTE"
        ls GOOD | grep -v book.csv ;;
    label-words)
        page test-a.sh 'title: "a"' '*) echo a;;'
        said hwut.run --plain -l "not ok-1" | grep -E "^\\\$|REFUSED"
        said hwut.run --plain -l "a and b" | grep -E "^\\\$|REFUSED"
        said hwut.labels.create "ü" --pass | grep -E "^\\\$|REFUSED" ;;
    orphan)
        page test-n.sh 'title: "n", choices: ["n", "m"]' 'n) echo n;; m) echo m;;'
        page test-f.sh 'title: "f"' '*) echo f;;'
        "$BIN/hwut.play" --all test-n.sh > /dev/null 2>&1
        "$BIN/hwut.play" test-f.sh > /dev/null 2>&1
        "$BIN/hwut.accept" > /dev/null 2>&1
        "$BIN/hwut.run" --plain > /dev/null 2>&1
        page test-n.sh 'title: "n", choices: ["n"]' 'n) echo n;; m) echo m;;'
        said hwut.run --plain test-f.sh | grep -E "^\\\$|NOTE|FAIL\]|RESULTS"
        said hwut.run --plain test-n.sh | grep -E "^\\\$|NOTE|FAIL\]|RESULTS" ;;
    good-latin1)
        page test-e.sh 'title: "e", choices: ["x", "y"]' 'x) echo abc;; y) echo y;;'
        mkdir -p GOOD
        printf 'ab\377\n<hwut-end>\n' > GOOD/test-e.sh--x.txt
        printf 'y\n<hwut-end>\n'      > GOOD/test-e.sh--y.txt
        said hwut.run --plain | grep -E "^\\\$|END|test-e.sh  x|RESULTS" ;;
    cov-faces)
        printf 'x = 1\n' > calc.py
        said hwut.cov.conv.to_json --cov-dir "$WORK/nodir"
        said hwut.cov.conv.to_json --cov-dir="$WORK/nodir"
        said hwut.cov.conv.to_humans no-such.cover
        said hwut.cov.conv.to_humans calc.py ;;
    since-date)
        page test-a.sh 'title: "a"' '*) echo a;;'
        "$BIN/hwut.play" test-a.sh > /dev/null 2>&1
        "$BIN/hwut.accept" test-a.sh > /dev/null 2>&1
        "$BIN/hwut.run" --plain > /dev/null 2>&1
        said hwut.report --plain --since=2026-12-01 | grep -E "^\\\$|REFUSED|EMPTY|test-a"
        said hwut.report --plain --since=2999-01-01 | grep -E "^\\\$|REFUSED|EMPTY|test-a"
        said hwut.report --plain --since=2026-13-01 | grep -E "^\\\$|REFUSED" ;;
    busy-pid)
        page test-w.sh 'title: "w"' '*) sleep 5; echo w;;'
        mkdir -p GOOD; printf 'w\n<hwut-end>\n' > GOOD/test-w.sh.txt
        "$BIN/hwut.run" --plain > "$WORK/first.txt" 2>&1 &
        first=$!
        for i in $(seq 300); do grep -qs START "$WORK/first.txt" && break; sleep 0.1; done
        said hwut.run --plain | grep -E "^\\\$|DirectoryBusy"
        wait $first ;;
    living-chdir)
        mkdir -p "$WORK/odd dir/TEST"
        cd "$WORK/odd dir/TEST"
        #  THE PLACE AS PYTHON TAKES IT: in Git Bash of Windows '$ROOT' is
        #  '/d/a/...', no path to a Python there ('pwd -W' says 'D:/a/...';
        #  measured 2027-01-02: the three cases failed at their import).
        support=$(cd "$ROOT/hwut/support/test_writing/python" \
                  && { pwd -W 2> /dev/null || pwd; })
        cat > test-live.py <<EOT
#! /usr/bin/env python3
# @hwut { title: "live", interactive: true, choices: ["after", "chdir", "where"] }
import os, sys
sys.path.insert(0, "$support")
from hwut_runner import HwutRunner
def after(): print("still here")
def chdir(): os.chdir("/"); print("moved")
def where(): print("answered")
HwutRunner(sys.argv, "live",
           {"after": after, "chdir": chdir, "where": where}).run()
EOT
        chmod +x test-live.py
        "$BIN/hwut.play" --all test-live.py > /dev/null 2>&1
        "$BIN/hwut.accept" test-live.py > /dev/null 2>&1
        said hwut.run --plain --jobs=1 --deterministic | grep -E "^\\\$|END|RESULTS" ;;
    blank-name)
        printf '#! /bin/sh\n# @hwut { title: "b" }\necho b\necho "<hwut-end>"\n' \
               > "test-a b.sh"
        chmod +x "test-a b.sh"
        said hwut.run --plain | grep -E "^\\\$|ERROR|SKIP|UNTESTED\]" ;;
    control-shown)
        page test-c.sh 'title: "c"' '*) cat ctl.txt;;'
        printf 'title\033]0;X\007 red \033[31mR\033[0m bell\a\ttab\n' > ctl.txt
        said hwut.play test-c.sh --plain | grep -E "^\\\$| \| title"
        "$BIN/hwut.accept" test-c.sh > /dev/null 2>&1
        echo "--- the GOOD keeps the characters:"
        cat -v GOOD/test-c.sh.txt
        sed -i.bak 's/R/G/' ctl.txt && rm -f ctl.txt.bak
        "$BIN/hwut.run" --plain > /dev/null 2>&1
        said hwut.diff test-c.sh --plain | grep -E "^\\\$|^[SN ] .*title|^[SN] "
        said hwut.report.details test-c.sh | grep -E "^\\\$|^title" ;;
    invisible-shown)
        #  intend/62 o-1, ruled 2026-12-19 ("A"); run O-73. A U+202E
        #  (right-to-left override) turned the rest of the line backwards
        #  on the terminal; a U+200B (zero width space) was not seen.
        #  MEASURED before (261c812 + bundle 72): both printed raw.
        page test-v.sh 'title: "v"' '*) cat inv.txt;;'
        printf 'pay \342\200\256001 $\342\200\254 to\342\200\213me\n' > inv.txt
        said hwut.play test-v.sh --plain | grep -E "^\\\$| \| pay"
        "$BIN/hwut.accept" test-v.sh > /dev/null 2>&1
        echo "--- the GOOD keeps the characters:"
        od -An -c GOOD/test-v.sh.txt | head -2
        sed -i.bak 's/001/999/' inv.txt && rm -f inv.txt.bak
        "$BIN/hwut.run" --plain > /dev/null 2>&1
        said hwut.diff test-v.sh --plain | grep -E "^\\\$|^[SN] " ;;
    exit-status)
        page test-e.sh 'title: "e", choices { a { }, b { exit: 3 }, c { exit: "any" } }' \
             'a) echo a; echo "<hwut-end>"; exit $(cat code);;
b) echo b; echo "<hwut-end>"; exit 3;;
c) echo c; echo "<hwut-end>"; exit 5;;'
        echo 0 > code
        "$BIN/hwut.play" --all test-e.sh > /dev/null 2>&1
        "$BIN/hwut.accept" test-e.sh > /dev/null 2>&1
        echo 1 > code
        said hwut.run --plain --jobs=1 --deterministic | grep -E "^\\\$|END|exit|RESULTS"
        said hwut.play test-e.sh a --plain | grep -E "^\\\$|RECORDED"
        page test-f.sh 'title: "f", exit: 256' '*) echo f;;'
        said hwut.run --plain test-f.sh | grep -E "^\\\$|ERROR|REFUSED\]" ;;
    exact-text)
        page test-x.sh 'title: "x"' '*) cat data;;'
        printf 'zip ((=01234)) id 100\n' > data
        "$BIN/hwut.play" test-x.sh > /dev/null 2>&1
        "$BIN/hwut.accept" test-x.sh > /dev/null 2>&1
        for line in 'zip ((=01234)) id 1e2' 'zip ((=1234)) id 100' \
                    'zip ((=01234 )) id 100'; do
            printf '%s\n' "$line" > data
            printf '%-24s ' "$line"
            "$BIN/hwut.run" --plain 2>&1 | grep -E "^END" | shown
        done ;;
    orphan-lock)
        page test-s.sh 'title: "s"' '*) sleep $(cat t); echo s;;'
        echo 0 > t
        "$BIN/hwut.play" test-s.sh > /dev/null 2>&1
        "$BIN/hwut.accept" test-s.sh > /dev/null 2>&1
        echo 30 > t
        "$BIN/hwut.run" --plain > "$WORK/first.txt" 2>&1 &
        first=$!
        for i in $(seq 300); do [ -s TMP/lock/started.txt ] && break; sleep 0.1; done
        holder=$(python3 -c "import json; print(json.load(open('TMP/lock/holder.json'))['pid'])")
        orphan=$(awk '{print $1; exit}' TMP/lock/started.txt)
        #  THE RUN DIES AS A SIGKILL KILLS IT: its test lives on. The pids
        #  of 'holder.json' and 'started.txt' are the system's: Git's bash
        #  on Windows has pids of its own (intend/59 N-29), so Python ends
        #  and watches them.
        pid_do kill "$holder"; kill -9 "$first" 2> /dev/null
        wait "$first" 2> /dev/null
        while pid_do alive "$holder"; do sleep 0.1; done
        said hwut.run --plain | grep -E "^\\\$|DirectoryBusy"
        pid_do terminate "$orphan"
        while pid_do alive "$orphan"; do sleep 0.1; done
        echo 0 > t
        said hwut.run --plain | grep -E "^\\\$|DirectoryBusy|RESULTS" ;;
esac
echo "<hwut-end>"
