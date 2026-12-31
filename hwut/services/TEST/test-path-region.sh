#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:    "A path the test marks: '((://<path>))' compares by its parts, on every system"
#     requirements: ["engine.compare.path_region"]
#     choices:  ["separators", "exact-around", "off"]
# }
#
# ---------------------------------------------------------------------------
#
# Ruled 2026-12-17 (intend/59 N-10; compare RATIONALE C-28): a test
# application that prints a path subject to the system prints it as
# '((://<path>))'. What stands between '((://' and '))' is compared by its
# parts: every run of '/' and '\' is one separator, on both sides. A GOOD
# recorded on Linux holds on Windows. MEASURED before (d108252,
# windows-latest): 49 failing cases differed in nothing but the separator
# of a path.
#
# separators    the GOOD with '/', the output with '\', '//', '\\', '/\'
#               mixed: equal; another part, a missing part: not.
# exact-around  only the marked text: 'a\.b' outside the marker stays
#               itself against 'a/.b'; a '\' in a word outside, too.
# off           where analogies are off ('analogy: []'), the marker is
#               plain text and the separators count.
#
# ---------------------------------------------------------------------------
BIN=$(cd "$(dirname "$0")/../../bin" && pwd)
export PATH="$BIN:$PATH"
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/HWUT_ROOT" "$WORK/x/TEST"
echo 'hwut { }' | python3 -m hwut.support.test_writing.python.fixture_root "$WORK/HWUT_ROOT/setup.conf"
cd "$WORK/x/TEST"
page() {                # <file> <header>: prints the file 'data' as it stands
    printf '#! /bin/sh\n# @hwut { %s }\ncat data\necho "<hwut-end>"\n' "$2" > "$1"
    chmod +x "$1"
}
recorded() {            # <line>: the nominal of test-p.sh is <line>
    printf '%s\n' "$1" > data
    rm -f GOOD/test-p.sh.txt
    "$BIN/hwut.play" test-p.sh > /dev/null 2>&1
    "$BIN/hwut.accept" test-p.sh > /dev/null 2>&1
    printf 'GOOD  %s\n' "$(head -1 GOOD/test-p.sh.txt)"
}
against() {             # <line>...: each as the output, and the verdict
    for line in "$@"; do
        printf '%s\n' "$line" > data
        verdict=$("$BIN/hwut.run" --plain 2>&1 | grep -E "^END" \
                  | grep -oE '\[(OK|FAIL)\]')
        printf '      %-44s %s\n' "$line" "$verdict"
    done
}

case "$1" in
    separators)
        page test-p.sh 'title: "p"'
        recorded 'file ((://GOOD/demo.py--basic.txt)) 12 bytes'
        against 'file ((://GOOD\demo.py--basic.txt)) 12 bytes' \
                'file ((://GOOD//demo.py--basic.txt)) 12 bytes' \
                'file ((://GOOD\/demo.py--basic.txt)) 12 bytes' \
                'file ((://GOOD\demo.py--other.txt)) 12 bytes' \
                'file ((://demo.py--basic.txt)) 12 bytes' \
                'file ((://OUT\demo.py--basic.txt)) 12 bytes'
        recorded 'root ((://C:\Users\x\TEST))'
        against 'root ((://C:/Users/x/TEST))' 'root ((://C:/Users/y/TEST))' ;;
    exact-around)
        page test-p.sh 'title: "p"'
        recorded 'regex a\.b at ((://a/b))'
        against 'regex a/.b at ((://a\b))' 'regex a\.b at ((://a\b))' ;;
    off)
        page test-p.sh 'title: "p", tolerance { analogy: [] }'
        recorded 'file ((://GOOD/demo.py))'
        against 'file ((://GOOD\demo.py))' 'file ((://GOOD/demo.py))' ;;
esac
echo "<hwut-end>"
