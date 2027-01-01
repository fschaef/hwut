#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:    "The book writers' D-63 onwards and the defect list on a52f2a3 (R1, ND-, Q2, S8)"
#     requirements: ["services.book.defects_round_2"]
#     caps { file_size_mb: 64 }    # 'build-caps' nests a build that writes 12 MB
#     choices:  ["header-once", "pipe-quiet", "units-written", "exponent-law",
#                 "zero-law", "play-neighbour", "play-cut-short",
#                 "play-no-launch", "propose-ignore", "runner-words",
#                 "demo-documents", "play-menu", "accept-first",
#                 "laws-all", "conf-unread", "unit-algebra", "law-names",
#                 "genomics", "link-bits", "swarm-units",
#                 "pype-header", "law-constant", "cov-remedy",
#                 "pype-effect-fault", "bubble-note", "move-one-base",
#                 "move-no-empty", "currencies", "build-makefile",
#                 "build-caps"]
# }
#
# ---------------------------------------------------------------------------
#
# The book writers' D-63 to D-65 (2026-10-24, note b) and the open-defect
# list measured on a52f2a3, one choice per fixed item (services E-180 to
# E-191; compare C-22):
#
# header-once     D-63: a test the book records whose header is then
#                 refused fails ONCE, 'spec [FAIL]'; run, 'hwut.report'
#                 and 'hwut.report.list' agree, the run's HINTS name the
#                 header; mended, it is green against its old GOOD.
#                 MEASURED before: 'spec [FAIL]' and 'no-app [FAIL]' ("in
#                 book, no such test"), RESULTS '1 fail' beside two lines.
#                 TAKEN BACK FOR THE RUN (intend/80 o-9, ruled 2026-12-27,
#                 08:00: "a spec broken means, that a test app is ... not
#                 existing." "if test existed before => all test runs
#                 missing error"; spec/63 D-68): the header is an error of
#                 the configuration -- the test refused by name, no
#                 failure --, and what the book holds of it is MISSING,
#                 'no-app [FAIL]'; '1 fail, 1 refused'. MEASURED before
#                 (main 1fe08ac7): the run said 'spec [FAIL]', "@hwut
#                 header does not parse", '0 ok, 1 fail'.
#                 A RESULT IS OK, FAIL OR UNTESTED (ruled 2026-12-28, 10:08:
#                 "So UNTESTED, if a book entry already exists."; spec/63
#                 D-81): what 'BOOK/book.csv' holds of the file is
#                 UNTESTED -- '0 ok, 0 fail, 1 untested' in the run, 'spec
#                 [UNTESTED]' in the report; nothing failed, '--fail' names
#                 nothing, '--untested' the case. MEASURED before (main
#                 0c6bb8b7): '[REFUSED]' and 'no-app [FAIL]', '0 ok, 1 fail,
#                 1 refused'; the report 'spec [FAIL]' and 'no-app [FAIL]',
#                 '0 ok, 2 fail'.
#                 THE REPORTS ASK THE SAME FUNCTION WITHOUT A SWITCH (spec/63
#                 D-71, 2026-12-27; Frank-Rene, 21:53: "Why do they not
#                 rely on the same mechanism?"): 'hwut.report' says the
#                 book's row missing too, 'no-app [FAIL]' beside 'spec
#                 [FAIL]', '2 fail'; 'hwut.report.list --fail' names the
#                 file once. MEASURED before (main dbec2757): the report
#                 said 'spec [FAIL]' alone, '1 fail'. WHAT STILL DIFFERS:
#                 the run REFUSES the header and counts no failure for
#                 it, the report counts it -- a fork, spec/63 o-22.
# pipe-quiet      D-64: 'hwut.pype ... | head -1' ends quietly, exit 141,
#                 for a script, a system, and '--draw --svg'. MEASURED
#                 before: 'pype: [Errno 32] Broken pipe', exit 1.
# units-written   D-65, ND9, ND11: '--units' lists only spellings a line
#                 can write and the reader binds back ('um', 'angstrom',
#                 'delta_degC', '°C'); 'quantity(degC)' does not match a
#                 'delta_degC' line; '--units M' (molar) is refused by
#                 name ('cM' was, until it became a centimorgan, E-194).
#                 MEASURED before: 38 of 470 listed spellings unwritable
#                 ('μm', 'Å', 'Δ°C', '%', 'mcd' = microday); a
#                 DimensionalityError; a traceback over an empty max().
# exponent-law    R1: 'x <= 1e-9' and 'x <= 1E-9' are numbers: 2e-16
#                 holds, 2e-6 breaks. MEASURED before: read as
#                 'quantity("1 e")-9' (the elementary charge), every
#                 value broke it; '1E-9' refused the directory.
# zero-law        ND13: a bare 0 against a law with a unit is refused as
#                 every bare number is ('x == 0 s'); '0 s' holds it, and
#                 a law over plain numbers takes plain 0. MEASURED
#                 before: a bare 0 blessed under 'x == 0 s' (pint's own
#                 exception for zero).
# play-neighbour  Q2: 'hwut.play' plays a test beside one whose header
#                 does not parse, names the other NOT PLAYED; '--all'
#                 plays the readable ones and exits 1; the unreadable
#                 one named alone is refused. MEASURED before: 'nothing
#                 played' for the whole directory.
# play-cut-short  ND6, ND3: a stream without '<hwut-end>' is shown and
#                 NOT recorded, exit 1; one killed by its cap names the
#                 cap. MEASURED before: 'RECORDED', exit 0, no cause.
# play-no-launch  ND2: an application that does not launch is a FAULT,
#                 exit 1, as the help says. MEASURED before: 'EMPTY',
#                 exit 3.
# propose-ignore  ND5: 'hwut.accept.propose' proposes no line inside a
#                 '##! ignore' region. MEASURED before: the ignored line
#                 proposed beside the real difference.
# runner-words    ND4, S8, E-189: a choice-less 'hwut_runner' application
#                 runs on '-' and refuses any other word by saying it has
#                 no choices; an application with choices called bare
#                 refuses, naming them and 'hwut.play', exit 1 -- the
#                 menu is play's. MEASURED before: "choice '-' not
#                 available. available: -."; a menu read from stdin
#                 that exited 0 or 255 on a bad answer.
# demo-documents  ND1: the requirement file 'hwut.support python' writes points
#                 at documents that stand -- every relative path made
#                 absolute from where it was written -- and the copy
#                 runs green. MEASURED before: 18 paths pointed nowhere.
#                 Since spec 43 the copy's doc file holds the one promise
#                 of the demonstration, 'demo-python' (T-k); since
#                 intend/44 the blocks of the prototypes it aggregates,
#                 '+cover' and the five below it, and of their members.
# play-menu       E-189 (ruled 2026-10-24): 'hwut.play' of an application
#                 with several choices, none named, asks on the terminal
#                 -- index or name; a word that selects nothing, or the
#                 end of input, plays nothing; without a terminal the
#                 refusal stands. Driven through a pseudo-terminal.
# accept-first    N10, E-188 (ruled 2026-10-24, (a)): play, look, a bare
#                 'hwut.accept' blesses the recording whole; the run is
#                 green. MEASURED before: 'ACCEPTED 1 of 1 / undecided',
#                 the GOOD a '--?--' mirror, the run red.
# laws-all        M3, U-4, compare C-22 (ruled 2026-10-25): two laws broken
#                 and a line differing besides. The run's verdict stops
#                 where the equivalence check bails out ('[FAIL]', nothing
#                 more); 'hwut.diff' marks BROKEN under both laws;
#                 'hwut.accept' names both. MEASURED before: the diff drew
#                 '~((n: 9))~' as tolerated, no BROKEN; accept named "n < 5"
#                 alone.
# conf-unread     ND7, E-190 (ruled 2026-10-25, (a)): a configuration file
#                 that does not read fails every case it governs -- the
#                 directory at and below it -- 'spec [FAIL]', not run; a
#                 sibling directory runs. Root file, a parent's 'hwut.conf'
#                 and a TEST directory's own. 'hwut.play' and 'hwut.accept'
#                 refuse, exit 1. MEASURED before: 'caps' at the root of
#                 'HWUT_ROOT/setup.conf' -- play recorded under the default cap
#                 and said nothing, accept blessed, the run said '1 ok'.
#                 THE RUN REFUSES NOW, BEFORE ANYTHING RUNS, exit 2 (intend/80
#                 o-9, ruled 2026-12-27, "a"; spec/63 D-68): each fault
#                 with its file, no case counted, the sibling directory
#                 not run either. 'hwut.report.list', 'hwut.play' and
#                 'hwut.accept' say what they said. MEASURED before (main
#                 1fe08ac7): the ERROR line, 'spec [FAIL]' for each case
#                 under the file, the sibling's cases '[OK]', exit 1.
#                 THE REPORTS SAY 'UNTESTED' (ruled 2026-12-28; spec/63
#                 D-81): 'hwut.report.list --fail' names no case under the
#                 file, '--untested' every one that 'BOOK/book.csv' holds.
#                 MEASURED before (main 0c6bb8b7): '--fail' named them.
# unit-algebra    ND12, E-191 (ruled 2026-10-25, (a)): a unit-less number in
#                 a law fails where it meets a quantity ('t > 0' over
#                 -5 degC: "write its unit"); an absolute temperature in
#                 arithmetic fails by name; pint's algebra otherwise --
#                 a difference of readings is a delta_degC, speed x time a
#                 length, force = mass x acceleration. pype keeps readings
#                 and differences apart; information is a dimension of its
#                 own (ND10, E-192): '10 GHz' is no data rate, '90 degree'
#                 no size. MEASURED before: the frost check
#                 't > 0' over -5 degC blessed (268.15 K > 0); 't * 2' over
#                 20 degC computed in kelvin; '5 delta_degC' bound as 5 K.
# law-names       E-193 (ruled 2026-10-26, (a)): what a law's words mean.
#                 A binding named like a constant of the namespace ('e',
#                 'pi') is refused by name -- a law read it as Euler's
#                 number. An exponent is a number of magnitude at most 64
#                 ('10 ** 10 ** 10' held the run for good). A glued product
#                 '10 m*force' takes the longest unit pint knows; where the
#                 swallowed word is a binding ('2 kg*a', 'a' = annum) the
#                 refusal says so. Two units that do not compare are said
#                 with their dimensions. MEASURED before: ((e: 30 J)) under
#                 'e < 3' compared 2.718; '10 m*force' was no unit.
# genomics        ND14, E-194 (ruled 2026-10-26, (a)): 'bp' is a base pair,
#                 a sequence length ('kbp', 'Mbp', 'Gbp'); 'cM' a
#                 centimorgan, a genetic distance. MEASURED before:
#                 '1200 bp' bound pint's big point, 0.423 m, under
#                 'quantity(length)' -- and held 'n < 1 m'; '5 cM' bound
#                 centimolar.
# link-bits       E-195 (ruled 2026-10-26, (i)): 'kb', 'Mb', 'Gb' are kilo-,
#                 mega-, gigabits, as a link speed writes them. MEASURED
#                 before: '100 Mb/s' bound megabarn per second, '1 Gb/s'
#                 gilbert per second -- no data rate.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
export PYTHONPATH="$ROOT"
BIN="$ROOT/hwut/bin"
export PATH="$BIN:$PATH"
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/TEST"
cd "$WORK"
mkdir -p HWUT_ROOT
printf 'hwut {\n    language-setup { bash { extensions: [".sh"], interpreter: "$( bash )" } }\n}\n' \
       | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf
cd TEST
shown() {
    python3 -m hwut.auxiliary.shown_path '$WORK' "$WORK" | sed -E "s|$WORK|\$WORK|g; s/[0-9]+\.[0-9]+ \[sec\]/<t> [sec]/g; s/, [0-9:]+$/, <t>/;
            s/\(digest: [A-Za-z0-9_-]+\)/(digest: <tag>)/; s/wall [0-9.]+s/wall <t>s/;
            s/ +\|\|[0-9]+$//"
    #  ' ||N' ends a run line: how many runs stood at that instant -- the
    #  recording machine's cores, not the subject (determinism law).
}
record() {              # every case here recorded by play (E-165)
    "$BIN/hwut.play" --all --plain > /dev/null 2>&1
}
page() {                # <file> <header> <body lines...>
    local file=$1 header=$2; shift 2
    { echo '#! /bin/bash'; echo "# @hwut { $header }"; printf '%s\n' "$@"
      echo 'echo "<hwut-end>"'; } > $file
    chmod +x $file
}
law() {                 # <law> <value printed>: accept says blessed or refused
    page test-law.sh "tolerance { constraints: [\"$1\"] }" "echo \"v = ((x: $2))\""
    rm -rf GOOD OUT
    "$BIN/hwut.play" test-law.sh --plain > /dev/null 2>&1
    printf '%-14s over %-8s : ' "$1" "$2"
    if "$BIN/hwut.accept" --whole test-law.sh > /dev/null 2>&1; then echo "blessed"
    else                                                          echo "refused"; fi
}

case "$1" in
    header-once)
        page test-h.sh 'choices: ["x"]' 'echo "hello"'
        record
        "$BIN/hwut.accept" --whole > /dev/null 2>&1
        sed -i.bak 's/choices: \["x"\]/choices: ["x"/' test-h.sh && rm -f test-h.sh.bak
        echo "== the header no longer parses"
        "$BIN/hwut.run" --plain 2>&1 | grep -E "FAIL\]|REFUSED\]|UNTESTED\]|header|BOOK|no such|^RESULTS" | shown
        echo "== hwut.report"
        "$BIN/hwut.report" 2>&1 | grep -E "FAIL\]|UNTESTED\]|header|no such|^RESULTS"
        echo "== hwut.report.list --fail"
        "$BIN/hwut.report.list" --fail
        echo "== hwut.report.list --untested"
        "$BIN/hwut.report.list" --untested
        echo "== mended"
        sed -i.bak 's/\["x" }/["x"] }/' test-h.sh && rm -f test-h.sh.bak
        "$BIN/hwut.run" --plain 2>&1 | grep -E "^END|^RESULTS" | shown ;;
    pipe-quiet)
        printf 'on: <else> => { print(pype.line()) }\non: <eof> => ignore;\n' > a.pype
        printf -- '--> a.pype\na.pype --> b.pype\n' > s.pypes
        cp a.pype b.pype
        { echo "--> a.pype"; for i in $(seq 0 299); do echo "a.pype --> n$i.pype"; done; } > big.pypes
        for i in $(seq 0 299); do cp a.pype n$i.pype; done
        seq 1 200000 > in.txt
        for words in "a.pype in.txt" "s.pypes in.txt" "--draw --svg big.pypes"; do
            "$BIN/hwut.pype" $words 2> err.txt | head -1 | cut -c1-12 > /dev/null
            echo "$words: exit ${PIPESTATUS[0]}, stderr $(wc -c < err.txt) byte(s)"
        done ;;
    units-written)
        echo "== --units length: the spellings a line writes"
        "$BIN/hwut.pype" --units length | grep -E "^(um|angstrom|μm|Å) " | sort
        echo "== --units temperature"
        "$BIN/hwut.pype" --units temperature | grep -E "^(°C|delta_degC|degC|Δ°C) " | sort
        #  A DIFFERENCE IS ITS OWN TYPE (E-191).
        echo "== --units temperature_difference"
        "$BIN/hwut.pype" --units temperature_difference | grep -E "^(delta_degC|Δ°C) " | sort
        echo "== every listed spelling, bound back through the reader"
        python3 - <<'EOF'
import re
from hwut.auxiliary import units as U
row_list = U.unit_tuple()
bad_list = []
for unit, type_name in row_list:
    try:
        assert re.fullmatch(U.UNIT_WORD_SRC, unit)
        U.bound_value("1 " + unit, type_name)
    except Exception:
        bad_list.append(unit)
print("unwritable:", bad_list or "none")
EOF
        echo "== quantity(degC) over a difference"
        printf 'on: <t = quantity(degC)> => { print("abs", t) }\non: <else> => { print("other:", pype.line()) }\non: <eof> => ignore;\n' > d.pype
        printf '20 degC\n5 delta_degC\n' | "$BIN/hwut.pype" d.pype 2>&1
        echo "exit ${PIPESTATUS[1]}"
        echo "== --units M"
        "$BIN/hwut.pype" --units M 2>&1; echo "exit $?" ;;
    exponent-law)
        law "x <= 1e-9" "2e-16"
        law "x <= 1e-9" "2e-6"
        law "x <= 1E-9" "2e-16"
        law "x < 1e-9 s" "2e-16 s" ;;
    zero-law)
        law "x == 0 s" "0"
        law "x == 0 s" "0 s"
        law "x > 5 ms" "0"
        law "x >= 0"   "0"
        law "x < 5"    "3" ;;
    play-neighbour)
        page test-bad.sh 'choices: ["x" }'
        page test-ok.sh  'choices: ["x"]' 'echo "hi"'
        echo "== hwut.play test-ok.sh x"
        "$BIN/hwut.play" test-ok.sh x --plain > o.txt 2>&1; echo "exit $?"
        grep -E "^FAULT|^NOT PLAYED|^RECORDED|^nothing" o.txt | shown
        rm -rf OUT
        echo "== hwut.play --all"
        "$BIN/hwut.play" --all --plain > o.txt 2>&1; echo "exit $?"
        grep -E "^FAULT|^NOT PLAYED|^RECORDED|^nothing" o.txt | shown
        echo "== hwut.play test-bad.sh x"
        "$BIN/hwut.play" test-bad.sh x --plain > o.txt 2>&1; echo "exit $?"
        grep -E "^FAULT|^NOT PLAYED|^RECORDED|^nothing" o.txt | shown ;;
    play-cut-short)
        { echo '#! /bin/bash'; echo '# @hwut { choices: ["x"] }'; echo 'echo "half"'; } > test-cut.sh
        page test-slow.sh 'choices: ["x"], caps { timeout_sec: 1 }' 'echo "before"' 'sleep 5'
        chmod +x test-cut.sh
        for t in test-cut.sh test-slow.sh; do
            echo "== hwut.play $t x"
            "$BIN/hwut.play" $t x --plain > o.txt 2>&1; echo "exit $?"
            grep -E "containment|REPORT|RECORDED" o.txt | shown
        done
        ls OUT 2>/dev/null || echo "OUT: nothing recorded" ;;
    play-no-launch)
        page test-n.sh 'choices: ["x"], execute: "$( /no/such/program )"'
        "$BIN/hwut.play" test-n.sh x --plain > o.txt 2>&1; echo "exit $?"
        grep -E "^FAULT|^EMPTY|REPORT|RECORDED" o.txt | shown ;;
    propose-ignore)
        page test-i.sh 'choices: ["x"]' 'echo "a"' 'echo "##! ignore"' \
             'echo "noise ${N:-1}"' 'echo "####"' 'echo "b ${B:-1}"'
        record
        "$BIN/hwut.accept" --whole > /dev/null 2>&1
        N=2 B=2 "$BIN/hwut.run" --plain > /dev/null 2>&1
        "$BIN/hwut.accept.propose" -o p.txt > /dev/null 2>&1; echo "exit $?"
        grep -v "^#  " p.txt ;;
    runner-words)
        cat > one.py <<'EOF'
import sys
from hwut.support.test_writing.python.hwut_runner import HwutRunner
HwutRunner(sys.argv, "one;", {None: lambda: print("the one")}).run()
EOF
        cat > two.py <<'EOF'
import sys
from hwut.support.test_writing.python.hwut_runner import HwutRunner
HwutRunner(sys.argv, "two;", {"a": lambda: print("A"), "b": lambda: print("B")}).run()
EOF
        #  THE APPLICATION'S OWN CLOSING TOKEN is shown as '<end>': this
        #  page's stream has one closing line, its last (R-70).
        for words in "one.py -" "one.py x" "two.py c" "two.py"; do
            echo "== $words"
            python3 $words < /dev/null | sed 's/^<hwut-end>$/<end>/'
            echo "exit ${PIPESTATUS[0]}"
        done ;;
    play-menu)
        page test-two.sh 'choices: ["a", "b"]' 'echo "I am $1"'
        #  A TERMINAL IS WHAT THE MENU NEEDS: a pseudo-terminal runs the
        #  face, and the answer is typed once the prompt stands.
        cat > "$WORK/console.py" <<'PY'
import os, pty, sys
answer, argv = sys.argv[1], sys.argv[2:]
pid, fd = pty.fork()
if pid == 0:
    os.execvp(argv[0], argv)
out, sent = b"", False
while True:
    try:    data = os.read(fd, 4096)
    except OSError: break
    if not data: break
    out += data
    if not sent and b"> " in out:
        os.write(fd, b"\x04" if answer == "EOF" else (answer + "\n").encode())
        sent = True
_, status = os.waitpid(pid, 0)
#  THE END OF INPUT, ECHOED: the terminal of macOS writes '^D' and steps
#  back over it; Linux's writes nothing (measured 2027-01-01).
out = out.replace(b"^D\x08\x08", b"")
sys.stdout.write(out.decode(errors="replace").replace("\r", ""))
print("exit %d" % os.waitstatus_to_exitcode(status))
PY
        for answer in 1 a x EOF; do
            echo "== answer '$answer'"
            python3 -I "$WORK/console.py" "$answer" "$BIN/hwut.play" test-two.sh --plain \
                | grep -E "^Select|^\([0-9]\)|^> |REFUSED|I am|^RECORDED|^exit" | shown
        done
        echo "== no terminal"
        "$BIN/hwut.play" test-two.sh --plain < /dev/null 2>&1 | grep REFUSED
        echo "exit ${PIPESTATUS[0]}" ;;
    accept-first)
        page test-f.sh 'choices: ["c"]' 'echo "hello"'
        "$BIN/hwut.play" test-f.sh c --plain 2>&1 | grep "^RECORDED" | shown
        "$BIN/hwut.accept" test-f.sh c 2>&1 | grep -E "ACCEPTED|blessed|undecided"
        echo "exit ${PIPESTATUS[0]}"
        echo "== GOOD"; sed "s/^<hwut-end>$/<end>/" GOOD/test-f.sh--c.txt
        "$BIN/hwut.run" --plain 2>&1 | grep -E "^END|^RESULTS" | shown ;;
    demo-documents)
        "$BIN/hwut.support" python "$WORK/demo" > /dev/null 2>&1; echo "exit $?"
        #  SINCE spec/47 2.5: the copy carries no feature directory and no
        #  file of ids; its 'TEST/hwut.conf' names 'p', so the copied
        #  headers' '$p.<member>' resolve as at home -- and, no file of ids
        #  standing, none is judged.
        ls "$WORK/demo/HWUT_ROOT"
        sed -n '/names/p' "$WORK/demo/TEST/hwut.conf"
        ( cd "$WORK/demo" && "$BIN/hwut.requirements.report" > /dev/null 2>&1; echo "report exit $?" )
        #  The run's verdicts are the machine's (the screen choices need a
        #  terminal library); the links are the copy's: none in error.
        ( cd "$WORK/demo/TEST" && "$BIN/hwut" --plain 2>&1 | grep -c "^LINK ERROR" \
            | sed 's/$/ link error(s) in the run/' ) ;;
    laws-all)
        page test-two.sh 'choices: ["x"], tolerance { constraints: ["n < 5", "m < 5"] }' \
             'echo "head ${H:-a}"' 'echo "n = ((n: ${N:-3}))"' 'echo "m = ((m: ${M:-3}))"'
        record
        "$BIN/hwut.accept" test-two.sh x > /dev/null 2>&1
        echo "== hwut.run: line 1 differs, n and m break their laws"
        N=9 M=9 H=b "$BIN/hwut.run" --plain 2>&1 | grep -E "^END|constraint \"" | shown
        echo "== hwut.diff"
        "$BIN/hwut.diff" test-two.sh x 2>&1 | grep -E "^S |BROKEN"
        echo "== hwut.accept of that recording, no nominal standing"
        rm -rf GOOD/test-two.sh--x.txt
        "$BIN/hwut.accept" test-two.sh x 2>&1 | grep -E "^REFUSED|constraint \""
        echo "exit ${PIPESTATUS[0]}" ;;
    conf-unread)
        mkdir -p "$WORK/a/TEST" "$WORK/z/TEST"
        cd "$WORK/a/TEST"; page test-c.sh 'choices: ["x", "y"]' 'echo "c $1"'
        record; "$BIN/hwut.accept" > /dev/null 2>&1
        cd "$WORK/z/TEST"; page test-c.sh 'choices: ["x", "y"]' 'echo "c $1"'
        record; "$BIN/hwut.accept" > /dev/null 2>&1
        cd "$WORK"
        probe() {
            echo "== hwut.run"
            #  '--deterministic': two choices of 'z/TEST' run here, and
            #  which of two concurrent runs ENDS first is no fact of the
            #  subject (O-30). MEASURED 2026-12-07: without it the END
            #  line read 'x' in one pass and 'y' in the next.
            "$BIN/hwut.run" --plain --deterministic > o.txt 2>&1; echo "exit $?"
            grep -E "^ERROR|^REFUSED|^ {9}(CONFIGURATION:|=> )|FAIL\]|^END|configuration does not read|^RESULTS" o.txt \
                | grep -v "^ *[|+']" | shown
            echo "== hwut.report.list --fail"; "$BIN/hwut.report.list" --fail
            echo "== hwut.report.list --untested"; "$BIN/hwut.report.list" --untested
            echo "== hwut.play a/TEST"
            ( cd a/TEST && "$BIN/hwut.play" test-c.sh x --plain 2>&1 \
                  | grep -E "^FAULT|^nothing|^RECORDED" | shown
              echo "exit ${PIPESTATUS[0]}" )
            echo "== hwut.accept --directory=a/TEST"
            "$BIN/hwut.accept" --directory=a/TEST 2>&1 | grep -E "^FAULT|^REFUSED" | shown
            echo "exit ${PIPESTATUS[0]}"
        }
        unknown='hwut {\n    no_such_key: 1\n}\n'
        echo "######## a/hwut.conf: unknown key"
        printf "$unknown" > a/hwut.conf; probe; rm a/hwut.conf
        echo "######## a/TEST/hwut.conf: unknown key"
        printf "$unknown" > a/TEST/hwut.conf; probe; rm a/TEST/hwut.conf
        echo "######## HWUT_ROOT/setup.conf: 'caps' at the root"
        sed -i.bak 's/^}$/    caps { timeout_sec: 1 }\
}/' HWUT_ROOT/setup.conf && rm -f HWUT_ROOT/setup.conf.bak
        probe ;;
    unit-algebra)
        judged() {      # <law> <line printed>: blessed, or the refusal's reason
            page test-u.sh "tolerance { constraints: [\"$1\"] }" "echo \"$2\""
            rm -rf GOOD OUT
            "$BIN/hwut.play" test-u.sh --plain > /dev/null 2>&1
            printf '%-24s over %-34s : ' "$1" "$2"
            #  THE REFUSAL'S CONSTRAINT LINE: its reason after ' -- ', or 'broken'.
            "$BIN/hwut.accept" test-u.sh > o.txt 2>&1 && echo "blessed" \
                || grep -m1 '^    constraint ' o.txt \
                   | sed -E -e 's/.*, line [0-9]+ -- (.*)$/refused: \1/' -e t -e 's/.*/refused: broken/'
        }
        judged "t > 0"                  "frost ((t: -5 degC))"
        judged "t > 0 degC"             "frost ((t: -5 degC))"
        judged "t * 2 < 100 degC"       "warm ((t: 20 degC))"
        judged "t2 - t1 < 5 delta_degC" "rise ((t1: 20 degC)) to ((t2: 23 degC))"
        judged "t2 - t1 < 2 delta_degC" "rise ((t1: 20 degC)) to ((t2: 23 degC))"
        judged "v * t < 10 m"           "run ((v: 2 m/s)) for ((t: 4 s))"
        judged "f == m * a"             "((f: 6 N)) = ((m: 2 kg)) x ((a: 3 m/s**2))"
        judged "x < 2 * y"              "((x: 9 ms)) against ((y: 5 ms))"
        judged "x / y > 2"              "((x: 10 ms)) over ((y: 2 s))"
        judged "x < 5"                  "plain ((x: 3))"
        #  INFORMATION IS A DIMENSION OF ITS OWN (ND10, E-192).
        judged "r >= 100 MB/s"          "rate ((r: 1 Gbit/s))"
        judged "r >= 100 MB/s"          "rate ((r: 10 GHz))"
        judged "n < 1 MB"               "size ((n: 7))"
        echo "== pype: readings and differences apart"
        printf '%s\n' 'on: <t = quantity(temperature)> => { print("reading", t) }' \
               'on: <d = quantity(temperature_difference)> => { print("difference", d) }' \
               'on: <b = quantity(data)> => { print("bytes", b) }' \
               'on: <else> => { print("other:", pype.line()) }' 'on: <eof> => ignore;' > q.pype
        printf '20 degC\n5 delta_degC\n300 K\n3 MB\n90 degree\n' | "$BIN/hwut.pype" q.pype ;;
    law-names)
        judged() {      # <law> <line printed>: blessed, or the refusal's reason
            page test-u.sh "tolerance { constraints: [\"$1\"] }" "echo \"$2\""
            rm -rf GOOD OUT
            "$BIN/hwut.play" test-u.sh --plain > p.txt 2>&1
            printf '%-22s over %-34s : ' "$1" "$2"
            if grep -q '^FAULT' p.txt; then
                grep -m1 '^FAULT' p.txt | sed -E "s/.*: '[^']*': //; s/^/play: /"
                return
            fi
            "$BIN/hwut.accept" test-u.sh > o.txt 2>&1 && echo "blessed" \
                || grep -m1 -E '^    (constraint|binding) ' o.txt \
                   | sed -E -e 's/.*, line [0-9]+ -- (.*)$/refused: \1/' -e t -e 's/.*/refused: broken/'
        }
        judged "x < 3"                  "((e: 30 J)) and ((x: 1))"
        judged "e < 3"                  "((e: 30 J))"
        judged "x < 10 ** 10 ** 10"     "((x: 1))"
        judged "x ** 2 < 10 m**2"       "((x: 3 m))"
        judged "s < 3 m*s"              "((s: 2 kg))"
        judged "v * t == 10 m*force"    "((v: 2 m/s)) ((t: 5 s)) ((force: 1))"
        judged "f == 2 kg*a"            "((f: 6 N)) with ((a: 3 m/s**2))"
        judged "f == 2 kg*a"            "((a: 3 m/s**2)) with ((f: 6 N))"
        judged "f == 2 kg * a"          "((f: 6 N)) with ((a: 3 m/s**2))"
        judged "x < 10 m"               "((x: 3 kg))" ;;
    genomics)
        judged() {      # <law> <line printed>: blessed, or the refusal's reason
            page test-g.sh "tolerance { constraints: [\"$1\"] }" "echo \"$2\""
            rm -rf GOOD OUT
            "$BIN/hwut.play" test-g.sh --plain > /dev/null 2>&1
            printf '%-12s over %-28s : ' "$1" "$2"
            "$BIN/hwut.accept" test-g.sh > o.txt 2>&1 && echo "blessed" \
                || grep -m1 '^    constraint ' o.txt \
                   | sed -E -e 's/.*, line [0-9]+ -- (.*)$/refused: \1/' -e t -e 's/.*/refused: broken/'
        }
        judged "n < 2 kbp"   "insert ((n: 1200 bp))"
        judged "n < 1 kbp"   "insert ((n: 1200 bp))"
        judged "n < 1 m"     "insert ((n: 1200 bp))"
        judged "g > 3 Gbp"   "genome ((g: 3100 Mbp))"
        judged "d <= 50 cM"  "map ((d: 12.5 cM))"
        judged "d < 1 cm"    "map ((d: 12.5 cM))"
        judged "x < 1 m"     "((x: 1200 big_point))"
        echo "== pype: what a line binds"
        printf '%s\n' 'on: <n = quantity(sequence_length)> => { print("sequence", n) }' \
               'on: <d = quantity(genetic_distance)> => { print("distance", d) }' \
               'on: <x = quantity(length)> => { print("length", x) }' \
               'on: <else> => { print("other:", pype.line()) }' 'on: <eof> => ignore;' > g.pype
        printf '1200 bp\n2 kbp\n5 cM\n5 cm\n12 pp\n' | "$BIN/hwut.pype" g.pype
        echo "== --units sequence_length";  "$BIN/hwut.pype" --units sequence_length
        echo "== --units genetic_distance"; "$BIN/hwut.pype" --units genetic_distance ;;
    link-bits)
        judged() {      # <law> <line printed>: blessed, or the refusal's reason
            page test-b.sh "tolerance { constraints: [\"$1\"] }" "echo \"$2\""
            rm -rf GOOD OUT
            "$BIN/hwut.play" test-b.sh --plain > /dev/null 2>&1
            printf '%-14s over %-28s : ' "$1" "$2"
            "$BIN/hwut.accept" test-b.sh > o.txt 2>&1 && echo "blessed" \
                || grep -m1 '^    constraint ' o.txt \
                   | sed -E -e 's/.*, line [0-9]+ -- (.*)$/refused: \1/' -e t -e 's/.*/refused: broken/'
        }
        judged "r >= 10 MB/s"  "throughput ((r: 100 Mb/s))"
        judged "r >= 20 MB/s"  "throughput ((r: 100 Mb/s))"
        judged "r == 1000 Mb/s" "link ((r: 1 Gb/s))"
        judged "n < 1 kB"      "frame ((n: 6 kb))"
        judged "n < 1 kB"      "frame ((n: 9 kb))"
        echo "== pype: what a line binds"
        printf '%s\n' 'on: <r = quantity(MB/s)> => { print("rate", r) }' \
               'on: <n = quantity(data)> => { print("data", n) }' \
               'on: <else> => { print("other:", pype.line()) }' 'on: <eof> => ignore;' > b.pype
        printf '100 Mb/s\n1 Gb/s\n64 kb/s\n3 kb\n2 Mbit\n' | "$BIN/hwut.pype" b.pype ;;
    swarm-units)
        #  RQ-7 (rest), services E-198: 'pood' and 'ppb', one reading each.
        #  MEASURED before (pint 0.26.2): both undefined.
        judged() {      # <law> <line printed>: blessed, or the refusal's reason
            page test-s.sh "tolerance { constraints: [\"$1\"] }" "echo \"$2\""
            rm -rf GOOD OUT
            "$BIN/hwut.play" test-s.sh --plain > /dev/null 2>&1
            printf '%-14s over %-24s : ' "$1" "$2"
            "$BIN/hwut.accept" test-s.sh > o.txt 2>&1 && echo "blessed" \
                || grep -m1 '^    constraint ' o.txt \
                   | sed -E -e 's/.*, line [0-9]+ -- (.*)$/refused: \1/' -e t -e 's/.*/refused: broken/'
        }
        judged "m < 50 kg"     "sack ((m: 3 pood))"
        judged "m < 40 kg"     "sack ((m: 3 pood))"
        judged "m < 50 m"      "sack ((m: 3 pood))"
        judged "c < 1 ppm"     "lead ((c: 500 ppb))"
        judged "c < 1 ppm"     "lead ((c: 1500 ppb))"
        echo "== pype: what a line binds"
        printf '%s\n' 'on: <m = quantity(mass)> => { print("mass", m) }' \
               'on: <c = quantity(ppm)> => { print("ppm", c) }' \
               'on: <else> => { print("other:", pype.line()) }' 'on: <eof> => ignore;' > s.pype
        printf '3 pood\n500 ppb\n2 ppm\n7\n' | "$BIN/hwut.pype" s.pype ;;
    pype-header)
        #  Book D-71 (services E-199): a test naming 'pype = ...' in its
        #  header is ended by its SCRIPT (R-70), not by the application.
        #  MEASURED before: "NOT RECORDED: the stream did not end with
        #  '<hwut-end>'" -- E-184 read the raw stream.
        printf '%s\n' 'on: <else> => { print("seen:", pype.line()) }' \
               'on: <eof> => { print("<hwut-end>") }' > ends.pype
        printf '%s\n' 'on: <else> => { print("seen:", pype.line()) }' \
               'on: <eof> => ignore;' > mute.pype
        for script in ends mute; do
            { echo '#! /bin/bash'; echo "# @hwut { pype: \"$script.pype\" }"
              echo 'for w in request grant grant; do echo "$w"; done'; } > test-$script.sh
            chmod +x test-$script.sh
            echo "== hwut.play test-$script.sh   (script $script.pype)"
            "$BIN/hwut.play" test-$script.sh --plain > o.txt 2>&1; echo "exit $?"
            grep -E "^(NOT )?RECORDED" o.txt | shown
        done
        "$BIN/hwut.accept" test-ends.sh > /dev/null 2>&1; echo "accept exit $?"
        "$BIN/hwut.run" test-ends.sh --plain 2>&1 | grep RESULTS | shown ;;
    law-constant)
        #  Book D-72 (services E-199): a law whose only name is a constant.
        #  MEASURED before: "names no variable -- it constrains nothing".
        for law in "e > 1 J" "pi > 3" "2 > 1"; do
            page test-k.sh "tolerance { constraints: [\"$law\"] }" 'echo "energy ((e: 30 J))"'
            "$BIN/hwut.play" test-k.sh --plain 2>&1 | grep -o "REFUSED: .*"
        done ;;
    cov-remedy)
        #  Book D-73 (services E-201), moved by coverage D-46: the
        #  language names ONE tool, and every refusal names it. A tool
        #  the machine lacks: 'install it', no other tried; a list, or a
        #  tool hwut does not drive: refused when the conf is read. Per
        #  case since D-47: the case is not measurable, its reason a NOTE.
        #  MEASURED before D-46: "looked for 'coverage', 'slipcover',
        #  'trace' -- read by this build: 'coverage' => install it".
        #  A PATH THAT HOLDS NOTHING: the face and the test's interpreter are
        #  named by their own path, no program stands in for another (ruled
        #  2026-12-25: mocks, no wrappers; E-197 for why no link).
        mkdir -p "$WORK/nothing"
        PYTHON=$(command -v python3)
        mkdir -p "$WORK/HWUT_ROOT"
        printf '#! /usr/bin/env python3\n# @hwut { choices: ["x"] }\nprint("hi")\nprint("<hwut-end>")\n' > test-a.py
        chmod +x test-a.py
        printf 'hwut {\n}\n' | python3 -m hwut.support.test_writing.python.fixture_root "$WORK/HWUT_ROOT/setup.conf"
        "$BIN/hwut.play" test-a.py x --plain > /dev/null 2>&1   # a nominal:
        "$BIN/hwut.accept" test-a.py x > /dev/null 2>&1        # the case runs
        for tool in '"coverage"' '["coverage", "slipcover"]' '"gcovr"' '"nosuch"'; do
            printf 'hwut {\n    language-setup { python { extensions: [".py"], interpreter: "$( %s )"\n        coverage: %s } }\n}\n' "$PYTHON" "$tool" | python3 -m hwut.support.test_writing.python.fixture_root "$WORK/HWUT_ROOT/setup.conf"
            echo "== coverage = $tool, no tool on PATH"
            PATH="$WORK/nothing" "$PYTHON" -m hwut.services._launch hwut.cov.run --plain --dont-ask 2>&1 \
                | grep -E "^ERROR|NOT MEASURABLE|not measurable \[" \
                | sed -E "s/this build knows .*/this build knows .../" | shown
        done ;;
    pype-effect-fault)
        #  services E-201: an effect that raises is one line -- the
        #  script's line, the exception, the input line -- not hwut's
        #  frames. MEASURED before: a Python traceback of eight frames.
        printf 'on: <entry> => {\n    n = 0\n}\non: "x" => {\n    n += 1\n    y = 1 / (n - 2)\n}\non: <else> => ignore;\non: <eof> => ignore;\n' > div.pype
        printf 'x\nx\nx\n' | "$BIN/hwut.pype" div.pype 2>&1; echo "exit $?"
        printf 'on: "x" => { pype.nosuch() }\non: <else> => ignore;\non: <eof> => ignore;\n' > bad.pype
        echo x | "$BIN/hwut.pype" bad.pype 2>&1; echo "exit $?" ;;
    bubble-note)
        #  Book D-76 (services E-203): a face that MAINTAINS a root's own
        #  files names each inner bubble it does not enter (E-200).
        #  MEASURED before: 'nothing to register below '.'' and an empty
        #  proposal, 'editor/' unnamed.
        #  SINCE E-220 (2026-11-03) and spec 43 (T-m): 'editor/' has no
        #  tree of its own, so the one above spans it -- the report
        #  judges its links, no NOTE; the other faces still name it.
        mkdir -p "$WORK/editor/TEST"
        mkdir -p "$WORK/editor/HWUT_ROOT"
        python3 -m hwut.support.test_writing.python.fixture_root "$WORK/editor/HWUT_ROOT/setup.conf" < "$WORK/HWUT_ROOT/setup.conf"
        page "$WORK/editor/TEST/test-e.sh" 'requirements: ["empty"], choices: ["x"]' 'echo "$1"'
        page test-t.sh 'choices: ["x"]' 'echo "$1"'
        cd "$WORK"
        printf 'reqif_id ; (requirement)\nempty ;\n' > HWUT_ROOT/requirement_db.csv
        echo "== hwut.requirements.report";     "$BIN/hwut.requirements.report" 2>&1 | shown
        echo "== hwut.sanitize.propose";    "$BIN/hwut.sanitize.propose" -o f.txt 2>&1 | shown
        echo "== hwut.renovate";            "$BIN/hwut.renovate" 2>&1 | shown
        echo "== hwut.sanitize.root editor"; "$BIN/hwut.sanitize.root" editor 2>&1 | shown ;;
    move-one-base|move-no-empty)
        #  Book D-75 (move-one-base): a move across directories writes every
        #  path from where hwut was called. MEASURED before: "in
        #  'world/TEST':" over 'test-a.sh -> formation/TEST/test-a.sh', and a
        #  'git mv' hint that failed where it was typed.
        #  Book D-74 (move-no-empty): a moved test whose feature stays in the
        #  source (still linked there) writes no requirement file into the
        #  target. MEASURED before: an empty 'hwut-features.conf', and
        #  'hwut.features.register' gave the target an id for no feature.
        #  SINCE spec 43 (t-1) a move touches no requirement file at all: the
        #  moved test links the same id, wherever it stands.
        mkdir -p "$WORK/world/TEST" "$WORK/formation/TEST"
        for t in a b; do
            page "$WORK/world/TEST/test-$t.sh" 'requirements: ["same_seed"], choices: ["x"]' 'echo "$1"'
        done
        cd "$WORK"
        printf 'reqif_id ; (requirement)\nsame_seed ;\n' > HWUT_ROOT/requirement_db.csv
        ( cd world/TEST && record && "$BIN/hwut.accept" --whole > /dev/null 2>&1 )
        ids() { sed -E 's/[A-Za-z0-9_-]{8}:same_seed/<id>:same_seed/g'; }
        if [ "$1" = move-one-base ]; then
            echo "== hwut.move world/TEST/test-a.sh formation/TEST/  (answered 'n')"
            python3 -m hwut.support.test_writing.python.terminal_stdin 'n\n' "$BIN/hwut.move" world/TEST/test-a.sh formation/TEST/ 2>&1 | shown
            #  The block of what was done, in the preview's one base (D-75,
            #  rest). MEASURED before: 'GOOD/test-a.sh--x.txt ->
            #  formation/TEST/GOOD/test-a.sh--x.txt'.
            echo "== the same, answered 'y': what was done"
            python3 -m hwut.support.test_writing.python.terminal_stdin 'y\n' "$BIN/hwut.move" world/TEST/test-a.sh formation/TEST/ 2>&1 \
                | sed -n '/^Proceed/,$p' | sed 1d | ids | shown
        else
            mv world/TEST/test-a.sh formation/TEST/
            echo "== hwut.move --dont-ask"
            "$BIN/hwut.move" world/TEST/test-a.sh formation/TEST/test-a.sh --dont-ask 2>&1 \
                | grep -E "requirement|written" | ids | shown
            echo "== formation/TEST holds"; ls formation/TEST | grep -Ev "^(GOOD|OUT|TMP)$"
            echo "== the moved test links"; sed -n 2p formation/TEST/test-a.sh | ids
            echo "== hwut.requirements.report"; "$BIN/hwut.requirements.report" 2>&1 | shown
        fi ;;
    build-makefile)
        #  Book D-80: a 'make' build runs where its Makefile stands. In the
        #  test directory: there, as the author runs it by hand, and the
        #  executable is launched from there. Placed by the author in
        #  'BUILD/<file>/': there, as before (E-210).
        #  MEASURED before: "make: *** No rule to make target
        #  'test-thrust.exe'" -- make called in an empty 'BUILD/test-thrust.c/'.
        cat > test-thrust.c <<'END'
/* @hwut { choices: ["short"]
           build { framework: "make", target: "%.exe" } } */
#include <stdio.h>
int main(int argc, char** argv) { printf("thrust %s\n<hwut-end>\n", argv[1]); return 0; }
END
        printf 'test-thrust.exe: test-thrust.c\n\tcc -o test-thrust.exe test-thrust.c\n' > Makefile
        printf 'hwut {\n    ignore: ["Makefile", "test-thrust.exe"]\n}\n' > hwut.conf
        echo "== the Makefile in the test directory"
        "$BIN/hwut.play" test-thrust.c short --plain 2>&1 | grep -E "^ *[0-9]+ \||RECORDED|FAULT" | shown
        echo "== built where it stands: test-thrust.exe $(test -x test-thrust.exe && echo here || echo absent)"
        rm -f test-thrust.exe Makefile; rm -rf BUILD OUT TMP
        mkdir -p BUILD/test-thrust.c
        printf 'test-thrust.exe: ../../test-thrust.c\n\tcc -o test-thrust.exe ../../test-thrust.c\n' \
               > BUILD/test-thrust.c/Makefile
        echo "== the Makefile placed in BUILD/test-thrust.c/"
        "$BIN/hwut.play" test-thrust.c short --plain 2>&1 | grep -E "^ *[0-9]+ \||RECORDED|FAULT" | shown
        echo "== built where it stands: $(ls BUILD/test-thrust.c | grep exe)" ;;
    build-caps)
        #  E-212: 'build { caps { ... } }' caps the BUILD alone, folded onto
        #  the application's caps; the runs keep theirs. MEASURED before: the
        #  build scope's caps were parsed and never read -- a build writing
        #  a file above the default 10 MB cap (Go's runtime archive on a cold
        #  cache) failed 'file too large' whatever the build scope said.
        printf 'test-big.exe: test-big.c\n\thead -c 12000000 /dev/zero > big.bin\n\tcc -o test-big.exe test-big.c\n' > Makefile
        printf 'hwut {\n    ignore: ["Makefile", "test-big.exe", "big.bin"]\n}\n' > hwut.conf
        big() {         # <build scope>: the header, then what 'hwut.play' says
            printf '/* @hwut { choices: ["short"]\n           build { framework: "make", target: "%%.exe"%s } } */\n' "$1" > test-big.c
            printf '#include <stdio.h>\nint main(int argc, char** argv) { printf("big %%s\\n<hwut-end>\\n", argv[1]); return 0; }\n' >> test-big.c
            rm -rf BUILD OUT TMP test-big.exe big.bin
            "$BIN/hwut.play" test-big.c short --plain 2>&1 | grep -E "^ *[0-9]+ \||RECORDED|FAULT" | shown
        }
        echo "== a build writing 12 MB, the default caps (10 MB per file)"
        big ""
        echo "== the same, 'build { caps { file_size_mb: 20 } }'"
        big ", caps { file_size_mb: 20 }" ;;
    currencies)
        #  E-206 (RQ-7, ruled 2026-10-29): EUR, USD, GBP, CHF, JPY, each a
        #  dimension of its own, no conversion. MEASURED before: all five
        #  undefined -- '((p: 9.99 EUR))' bound no quantity.
        judged() {      # <law> <line printed>: blessed, or the refusal's reason
            page test-c.sh "tolerance { constraints: [\"$1\"] }" "echo \"$2\""
            rm -rf GOOD OUT
            "$BIN/hwut.play" test-c.sh --plain > /dev/null 2>&1
            printf '%-16s over %-24s : ' "$1" "$2"
            "$BIN/hwut.accept" test-c.sh > o.txt 2>&1 && echo "blessed" \
                || grep -m1 '^    constraint ' o.txt \
                   | sed -E -e 's/.*, line [0-9]+ -- (.*)$/refused: \1/' -e t -e 's/.*/refused: broken/'
        }
        judged "p < 10 EUR"      "price ((p: 9.99 EUR))"
        judged "p < 10 EUR"      "price ((p: 10.50 EUR))"
        judged "p < 10 USD"      "price ((p: 9.99 EUR))"
        judged "p < 2 kEUR"      "budget ((p: 1500 EUR))"
        judged "p < 1000"        "price ((p: 9.99 CHF))"
        echo "== pype: what a line binds"
        printf '%s\n' 'on: <p = quantity(EUR)> => { print("EUR", p) }' \
               'on: <q = quantity(JPY)> => { print("JPY", q) }' \
               'on: <else> => { print("other:", pype.line()) }' 'on: <eof> => ignore;' > c.pype
        printf '9.99 EUR\n2 kEUR\n1200 JPY\n5 USD\n' | "$BIN/hwut.pype" c.pype ;;
    *)
        echo "unknown choice '$1'"; exit 1 ;;
esac
echo "<hwut-end>"
