#! /bin/bash
#
# @hwut {
#     title:   "No exit status is reserved: 77 is behaviour"
#     choices: ["unreachable", "other-status", "meant-77"]
# }
#
# ---------------------------------------------------------------------------
# intend/56 (ruled 2026-12-16: "77 is a special protocol for specific
# tests. We do not want that. A test app may return any other code." --
# "A test app should not judge the platform."; run O-69). Every status
# is the test's to state ('exit', run O-68); whether a platform is there
# is said by the platform's 'check'.
#
# unreachable   a test recorded with its device present, then run with the
#               device gone, on 'local', no platform declared: it writes
#               to stderr and exits 77 -- BEHAVIOUR: red ('stderr'),
#               booked, the run's exit 1 (intend/56 K-2; the remedy is a
#               platform with a 'check').
#               MEASURED before (5f28917): 'no-device [SKIP]', '1 skip',
#               NOTE "platform 'local' NOT FUNCTIONAL (provide): a device
#               not reachable (...)", exit 4.
# other-status  a test that exits 3 with its rows and states 'exit: 3':
#               compared as ever -- it passes. A status it does not state
#               fails 'exit-status' (F-11, run O-68).
# meant-77      the same with 77: 'exit: 77' is a status like any other.
#               MEASURED before (5f28917): refused, "'exit' is a status
#               0..255, or "any" -- 77 is reserved: the device is not
#               reachable".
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
printf 'hwut { ignore: ["board"] }\n' > hwut.conf
shown() {
    sed -E "s|$WORK|\$WORK|g; s/[0-9]+\.[0-9]+ \[sec\]/<t> [sec]/g; s/ +\|\|[0-9]+$//"
}

case "$1" in
    unreachable)
        cat > test-b.sh <<'EOF'
#! /bin/bash
# @hwut { choices: ["x"] }
echo "## agent: proto 1"
if [ ! -f "$(dirname "$0")/board" ]; then
    echo "serial: no device /dev/serial/by-id/usb-Altera_USB-Blaster" >&2
    exit 77
fi
echo "0304 007"
echo "<hwut-end>"
EOF
        chmod +x test-b.sh
        touch board
        "$BIN/hwut.play" test-b.sh x --plain > /dev/null 2>&1
        "$BIN/hwut.accept" test-b.sh x > /dev/null 2>&1
        echo "== the device present"
        "$BIN/hwut.run" --plain 2>&1 | grep -E "^END|RESULTS" | shown
        rm board
        echo "== the device gone"
        "$BIN/hwut.run" --plain > out.txt 2>&1; status=$?
        grep -E "^END|RESULTS|NOTE: platform|no-device|not reachable" out.txt | shown
        echo "exit: $status" ;;
    other-status)
        printf '#! /bin/bash\n# @hwut { choices { x { exit: 3 } } }\necho "rows"\necho "<hwut-end>"\nexit 3\n' > test-s.sh
        chmod +x test-s.sh
        "$BIN/hwut.play" test-s.sh x --plain > /dev/null 2>&1
        "$BIN/hwut.accept" test-s.sh x > /dev/null 2>&1
        "$BIN/hwut.run" --plain > out.txt 2>&1; status=$?
        grep -E "^END|RESULTS" out.txt | shown
        echo "exit: $status" ;;
    meant-77)
        printf '#! /bin/bash\n# @hwut { choices { x { exit: 77 } } }\necho "rows"\necho "<hwut-end>"\nexit 77\n' > test-s.sh
        chmod +x test-s.sh
        "$BIN/hwut.play" test-s.sh x --plain > /dev/null 2>&1
        "$BIN/hwut.accept" test-s.sh x > /dev/null 2>&1
        "$BIN/hwut.run" --plain > out.txt 2>&1; status=$?
        grep -E "^END|RESULTS|ERROR|reserved" out.txt | shown
        echo "exit: $status" ;;
    *)
        echo "unknown choice '$1'"; exit 1 ;;
esac
echo "<hwut-end>"
