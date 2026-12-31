#! /bin/bash
#
# @hwut {
#     title:   "Deploy: a plan node between the build and the tests"
#     choices: ["flashed", "failed", "absent", "unbuilt", "booked", "lenient"]
# }
#
# ---------------------------------------------------------------------------
# intend/26 o-40, o-41, o-47 (ruled 2026-11-06/07): 'deploy: "$( <command> )"'
# is 'deploy { flash: "$( <command> )" }'; the command runs directly, once per
# run, where the build ran; it is a plan node supported by the build and
# supporting the application's tests. A fake command stands for the flash;
# 'mode' says how it ends.
#
# flashed  exit 0: the deploy runs ONCE for two choices, before them; both
#          pass.
# failed   exit 1: 'deploy[test-b.sh]' fails, 'deploy failed' with its last
#          stderr line; both choices are 'unsupported', never run.
# absent   exit 77: a failed deploy like any other (intend/56 C-2, ruled
#          2026-12-16; run O-69) -- 'deploy failed' with its last stderr
#          line, the choices unsupported, exit 1. MEASURED before
#          (5f28917): 'no-device [SKIP]' on the deploy, '2 skip', NOTE
#          "platform 'local' NOT FUNCTIONAL (provide): a device not
#          reachable", exit 4.
# unbuilt  the build fails: the deploy and the choices are unsupported; the
#          deploy command never runs.
# booked   (plan/50 PF-4d; ruled 2026-12-08 (a); run O-42) the deploy
#          fails: both choices red AND booked failed, report
#          'deploy-failed'; 'hwut.run --fail' selects them. The build
#          broken likewise: 'build-failed'. MEASURED before (bundle 26):
#          the book kept the last green rows, '--fail' selected nothing.
# lenient  '--lenient=deploy' with the deploy failing, '--lenient=build'
#          with the build broken: the choices NOT EXECUTED -- no line, no
#          book row written (the green rows stand), counted 'untested', a
#          NOTE after RESULTS, exit 4. '--lenient=flash': refused, exit 2.
#          MEASURED before (bundle 26): '--lenient' refused as unknown.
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
printf 'hwut { ignore: ["mode", "flash.sh", "flashed.log", "Makefile", "app", "broken"] }\n' > hwut.conf
#  A failed build's line is make's, and make's words differ between
#  versions (O-30); that the line names its log is hwut's (O-38).
shown() {
    sed -E "s|$WORK|\$WORK|g; s/[0-9]+\.[0-9]+ \[sec\]/<t> [sec]/g; s/ +\|\|[0-9]+$//" |
    sed -E "s/build failed  \(.* \((TMP\/build-[^)]*)\)\)$/build failed  (<the build's line> (\1))/"
}

#  THE FAKE FLASH: says what it was asked, ends as 'mode' says.
cat > flash.sh <<'EOF'
#! /bin/bash
echo "flash $*" >> flashed.log
case "$(cat mode)" in
    0)  exit 0 ;;
    1)  echo "flash: verify failed at 0x0400" >&2; exit 1 ;;
    77) echo "serial: no device /dev/serial/by-id/usb-Altera_USB-Blaster" >&2
        exit 77 ;;
esac
EOF

#  THE TEST: built by make (its target 'app'), deployed, then run.
#  What is built is a script: the call names its interpreter, Windows starts
#  none by its '#!' (intend/59 o-15).
cat > Makefile <<'EOF'
app:
	@test ! -f broken
	@printf '#! /bin/bash\necho "row of $$1"\necho "<hwut-end>"\n' > app
	@chmod +x app
EOF
cat > test-b.sh <<'EOF'
#! /bin/bash
# @hwut { build { framework: "make", target: "app" }, deploy: "$( bash flash.sh uut.img )"
#         choices { x { execute: $"$( bash {build.target} x )" }
#                   y { execute: $"$( bash {build.target} y )" } } }
EOF

book() {         # test-b.sh's verdicts: choice, verdict, report -- as the
                 # bookkeeper answers them (the revision's record, B-35)
    python3 - <<'PY'
from hwut.engine.bookkeeper.api import Bookkeeper
bookkeeper = Bookkeeper(".")
for choice in ("x", "y"):
    entry = bookkeeper.result("test-b.sh", choice)
    if entry is not None and entry.get("verdict") is not None:
        print("    %s %s %s" % (choice, entry["verdict"].value,
                                entry.get("report")))
PY
}

run() {
    rm -f flashed.log
    #  THE CAPTURE STANDS OUTSIDE THE TEST DIRECTORY: inside it would be a
    #  wallflower (exploration R-102).
    "$BIN/hwut.run" --plain "$@" > ../out.txt 2>&1; status=$?
    grep -vE "^(=|-|DIR |DIRECTORIES|   TEST|\||$)" ../out.txt | shown
    echo "exit: $status"
    echo "flash calls: $(cat flashed.log 2>/dev/null | wc -l)"
}

#  THE NOMINAL, recorded with the device present.
echo 0 > mode
"$BIN/hwut.play" test-b.sh x --plain > /dev/null 2>&1
"$BIN/hwut.play" test-b.sh y --plain > /dev/null 2>&1
"$BIN/hwut.accept" test-b.sh > /dev/null 2>&1

case "$1" in
    flashed) echo 0  > mode; run ;;
    failed)  echo 1  > mode; run ;;
    absent)  echo 77 > mode; run ;;
    unbuilt) echo 0  > mode; rm -f app; touch broken; run ;;
    booked)
        echo 1 > mode
        "$BIN/hwut.run" --plain > /dev/null 2>&1
        echo "== deploy failed: the book"; book
        "$BIN/hwut.run" --plain --fail > ../out.txt 2>&1
        echo "== --fail: $(grep RESULTS ../out.txt | shown)"
        echo 0 > mode; rm -f app; touch broken
        "$BIN/hwut.run" --plain > /dev/null 2>&1
        echo "== build broken: the book"; book ;;
    lenient)
        echo 1 > mode
        echo "== --lenient=deploy, the deploy failing"; run --lenient=deploy
        echo "   the book"; book
        echo 0 > mode; rm -f app; touch broken
        echo "== --lenient=build, the build broken"; run --lenient=build
        echo "   the book"; book
        echo "== --lenient=flash"
        "$BIN/hwut.run" --plain --lenient=flash 2>&1 | head -1
        echo "exit: ${PIPESTATUS[0]}" ;;
    *)
        echo "unknown choice '$1'"; exit 1 ;;
esac
echo "<hwut-end>"
