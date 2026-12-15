#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title    = "hwut.gate: may the revision be released?"
#     choices {
#         go        { features = ["services.gate.answer"] }
#         fail      { features = ["services.gate.answer"] }
#         untested  { features = ["services.gate.answer"] }
#         named     { features = ["services.gate.answer"] }
#         broken    { features = ["services.gate.records"] }
#         unsigned  { features = ["services.gate.records"] }
#         changes   { features = ["services.gate.changes"] }
#         json      { features = ["services.gate.json"] }
#         refused   { features = ["services.gate.answer"] }
#     }
# }
#
# ---------------------------------------------------------------------------
# THE GATE (intend/55 o-8, ruled 2026-12-15; RATIONALE E-254). MEASURED
# before: no face answered "may R be released" by its exit -- the
# report's exit is its own work (E-252), and 'hwut.verify --revision'
# judges signature and context alone (E-249).
#
# The fixture signs as test-verify.sh does: sha256 of the signed bytes.
#
# go        every case passed on r1, the record signed: GO, exit 0
# fail      one case's output moved, run again: NO-GO, exit 1, the case
#           named with its reason
# untested  the revision of now is r2, never run: NO-GO, exit 4
# named     the same tree, '--revision=r1': GO, exit 0
# broken    a row of the record edited: 'signature broken', NO-GO, exit 1
#           -- not refused (o-8 (a))
# unsigned  a root without 'sign': the record unsigned, GO; a root that
#           states 'sign' and whose record went unsigned: NO-GO
# changes   'local_changes_detect' names a file: the record is
#           'r1+changes', NO-GO, exit 1
# json      the no-go of 'fail' as one document
# refused   an unknown word, a second directory, an empty '--revision=':
#           exit 2; a directory without cases: exit 3
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
export PYTHONPATH="$ROOT"
RUN="$ROOT/hwut/bin/hwut.run --jobs=1 --deterministic --no-colour --plain"
GATE="$ROOT/hwut/bin/hwut.gate"
ACCEPT="$ROOT/hwut/bin/hwut.accept"
PLAY="$ROOT/hwut/bin/hwut.play"
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

SIGN_BLOCK='    sign {
        record: "$(sha256sum | cut -c1-64)"
        verify: "$(test $(sha256sum | cut -c1-64) = $(cat $HWUT_SIGNATURE))"
    }'
NO_KEY_BLOCK='    sign {
        record: "$(true)"
        verify: "$(true)"
    }'

conf() {                # <revision> <sign block> [<changes>] -- the root
    mkdir -p HWUT_ROOT
    {
        echo 'hwut {'
        echo '    get_data {'
        echo "        revision:             \"\$(echo $1)\""
        echo "        local_changes_detect: \"$3\""
        echo '        local_changes_hint:   "commit it"'
        echo '    }'
        [ -n "$2" ] && echo "$2"
        echo '    language-setup { bash { extensions = [".sh"] interpreter = "bash" } }'
        echo '}'
    } > HWUT_ROOT/setup.conf
}

tree() {                # a TEST directory, two cases, accepted, run
    mkdir -p TEST
    cat > TEST/test-a.sh <<'EOF'
#! /bin/bash
# @hwut { title = "a" choices = ["x", "y"] }
echo "case $1"
echo "<hwut-end>"
EOF
    (cd TEST && for c in x y; do
                    $PLAY test-a.sh $c > /dev/null 2>&1
                    $ACCEPT test-a.sh $c > /dev/null 2>&1
                done
                $RUN > /dev/null 2>&1)
}

face() {                # <args...> -- the gate from TEST: status, stdout,
                        # stderr apart
    (cd TEST && $GATE "$@" > "$WORK/out.txt" 2> "$WORK/err.txt"
     echo "STATUS: $?")
    sed 's/^/    /' < "$WORK/out.txt" \
        | sed -E 's/"hwut": "[^"]*"/"hwut": "<version>"/'
    [ -s "$WORK/err.txt" ] && sed 's/^/    stderr: /' < "$WORK/err.txt"
    return 0
}

case "$1" in
go)
    conf r1 "$SIGN_BLOCK"; tree
    face
    ;;
fail|json)
    conf r1 "$SIGN_BLOCK"; tree
    sed -i 's/echo "case \$1"/echo "case $1, moved"/' TEST/test-a.sh
    (cd TEST && $RUN test-a.sh y > /dev/null 2>&1)
    if [ "$1" = fail ]; then face; else face --format json; fi
    ;;
untested|named)
    conf r1 "$SIGN_BLOCK"; tree
    conf r2 "$SIGN_BLOCK"
    if [ "$1" = untested ]; then face; else face --revision=r1; fi
    ;;
broken)
    conf r1 "$SIGN_BLOCK"; tree
    sed -i '3s/;true;/;false;/' TEST/BOOK/r1.csv
    face
    ;;
unsigned)
    echo "## no 'sign' in the root"
    conf r1 ""; tree
    face
    rm -rf TEST HWUT_ROOT
    echo "## 'sign' stated, the record went unsigned"
    conf r1 "$NO_KEY_BLOCK"; tree
    face
    ;;
changes)
    conf r1 "$SIGN_BLOCK" '$(echo M TEST/test-a.sh)'; tree
    face
    ;;
refused)
    conf r1 "$SIGN_BLOCK"; tree
    mkdir -p TEST/void
    face --bogus
    face . ..
    face --revision=
    face void
    ;;
esac
echo "<hwut-end>"
